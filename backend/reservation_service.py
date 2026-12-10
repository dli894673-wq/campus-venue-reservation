"""SQLite business service for the reservation REST prototype.

Only Python's standard library is used.  Every write transaction is IMMEDIATE and
30-minute occupancy rows have a database uniqueness constraint, so a SELECT
followed by INSERT can never be the sole conflict-protection mechanism.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import queue
import re
import secrets
import sqlite3
import threading
import time as monotonic_time
import urllib.error
import urllib.parse
import urllib.request
from contextlib import contextmanager
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path

from backend.venue_rules import (
    BOOKING_WINDOW,
    CHECK_IN_EARLY,
    CHECK_IN_LATE,
    GRANULARITY_MINUTES,
    MAX_DURATION_MINUTES,
    BookingError,
    overlaps,
    validate_booking,
)

SHANGHAI = timezone(timedelta(hours=8), "Asia/Shanghai")
TIME_ZONE = "Asia/Shanghai"
AI_TIMEOUT_SECONDS = 2.0
OCCUPYING_STATUSES = ("PENDING", "APPROVED", "CHECKED_IN")
RESERVATION_STATUSES = OCCUPYING_STATUSES + (
    "REJECTED", "CANCELLED", "NO_SHOW", "COMPLETED",
)
HTTP_ERROR_STATUS = {
    "VALIDATION_ERROR": 400,
    "INVALID_TIME_RANGE": 400,
    "INVALID_GRANULARITY": 400,
    "DURATION_TOO_LONG": 400,
    "CROSS_DAY_DISABLED": 400,
    "OUTSIDE_OPENING_HOURS": 400,
    "START_TIME_PASSED": 400,
    "BOOKING_WINDOW_EXCEEDED": 400,
    "CAPACITY_EXCEEDED": 400,
    "QR_INVALID": 400,
    "UNAUTHORIZED": 401,
    "TOKEN_EXPIRED": 401,
    "FORBIDDEN": 403,
    "BOOKING_SUSPENDED": 403,
    "VENUE_NOT_FOUND": 404,
    "RESERVATION_NOT_FOUND": 404,
    "SLOT_CONFLICT": 409,
    "MAINTENANCE_CONFLICT": 409,
    "VENUE_CLOSED": 409,
    "INVALID_STATE_TRANSITION": 409,
    "CANCEL_NOT_ALLOWED": 409,
    "CHECKIN_NOT_OPEN": 409,
    "CHECKIN_EXPIRED": 409,
    "APPEAL_WINDOW_EXPIRED": 409,
    "APPEAL_ALREADY_EXISTS": 409,
    "IDEMPOTENCY_KEY_REUSED": 409,
    "RATE_LIMITED": 429,
    "INTERNAL_ERROR": 500,
    "SERVICE_UNAVAILABLE": 503,
}


class ApiError(Exception):
    """A stable API failure; internal details are never exposed to clients."""

    def __init__(self, code, message, *, details=None, retry_after_seconds=None):
        super().__init__(message)
        self.code = code
        self.status = HTTP_ERROR_STATUS[code]
        self.message = message
        self.details = details
        self.retry_after_seconds = retry_after_seconds


def validation(field, reason):
    return ApiError(
        "VALIDATION_ERROR", "请求参数不符合要求",
        details=[{"field": field, "reason": reason}],
    )


def format_time(value):
    """Return the canonical contract representation, always explicitly +08:00."""
    if value.tzinfo is None:
        raise ValueError("business datetimes must be timezone-aware")
    timespec = "microseconds" if value.microsecond else "seconds"
    return value.astimezone(SHANGHAI).isoformat(timespec=timespec)


def parse_time(value, field="startAt"):
    if not isinstance(value, str) or not value.strip():
        raise validation(field, "必须是非空 ISO 8601 字符串")
    text = value.strip()
    if not re.search(r"\+08:00$", text):
        raise ApiError("INVALID_TIME_RANGE", f"{field} 必须显式使用 +08:00 偏移")
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        raise ApiError("INVALID_TIME_RANGE", f"{field} 不是有效的 ISO 8601 时刻") from None
    if parsed.tzinfo is None or parsed.utcoffset() != timedelta(hours=8):
        raise ApiError("INVALID_TIME_RANGE", f"{field} 必须显式使用 +08:00 偏移")
    return parsed.astimezone(SHANGHAI)


def parse_date(value, field="date"):
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value.strip()):
        raise validation(field, "必须使用 YYYY-MM-DD")
    try:
        return date.fromisoformat(value.strip())
    except ValueError:
        raise validation(field, "不是有效自然日") from None


def require_string(body, field, maximum, minimum=1):
    value = body.get(field)
    if not isinstance(value, str):
        raise validation(field, "必须是字符串")
    value = value.strip()
    if not minimum <= len(value) <= maximum:
        raise validation(field, f"长度须为 {minimum}—{maximum} 字符")
    return value


def require_integer(value, field):
    if isinstance(value, bool) or not isinstance(value, int):
        raise validation(field, "必须是整数")
    return value


def validate_duration(value):
    value = require_integer(value, "durationMinutes")
    if value > MAX_DURATION_MINUTES:
        raise ApiError("DURATION_TOO_LONG", "单次最长 120 分钟")
    if value < GRANULARITY_MINUTES or value % GRANULARITY_MINUTES:
        raise ApiError("INVALID_GRANULARITY", "时长须为 30—120 分钟且按 30 分钟对齐")
    return value


def new_id(prefix):
    return f"{prefix}_{secrets.token_hex(16)}"


def token_hash(token):
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def mask_phone(value):
    compact = re.sub(r"[\s-]", "", value)
    if compact.startswith("+86"):
        compact = compact[3:]
    if not re.fullmatch(r"1[3-9]\d{9}", compact):
        raise validation("contactPhone", "须为合法的中国大陆手机号，可带 +86 前缀")
    return compact, f"{compact[:3]}****{compact[-4:]}"


def _json_object(text, what="请求体"):
    try:
        value = json.loads(text)
    except (json.JSONDecodeError, TypeError):
        raise validation(what, "必须是有效 JSON") from None
    if not isinstance(value, dict):
        raise validation(what, "必须是 JSON 对象")
    return value


class QRCodec:
    """Versioned, short-lived HMAC-SHA256 QR credentials.

    No unsigned or client-asserted venue/user field is accepted by check-in.
    """

    def __init__(self, secret):
        self.secret = secret.encode("utf-8") if isinstance(secret, str) else secret

    @staticmethod
    def _encode(raw):
        return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")

    @staticmethod
    def _decode(text):
        try:
            return base64.b64decode(
                text + "=" * (-len(text) % 4), altchars=b"-_", validate=True,
            )
        except (ValueError, TypeError):
            raise ApiError("QR_INVALID", "二维码凭证无效") from None

    def issue(self, reservation, user_id, now, ttl_seconds=300):
        if not self.secret or len(self.secret) < 32:
            raise ApiError("SERVICE_UNAVAILABLE", "签到二维码 HMAC 密钥未安全配置")
        claims = {
            "v": 1,
            "rid": reservation["id"],
            "uid": user_id,
            "vid": reservation["venueId"] if "venueId" in reservation else reservation["venue_id"],
            "iat": format_time(now),
            "exp": format_time(now + timedelta(seconds=ttl_seconds)),
            "nonce": secrets.token_urlsafe(12),
        }
        payload = self._encode(json.dumps(
            claims, ensure_ascii=False, separators=(",", ":"), sort_keys=True,
        ).encode("utf-8"))
        signature = self._encode(hmac.new(self.secret, payload.encode("ascii"), hashlib.sha256).digest())
        return f"{payload}.{signature}"

    def verify(self, credential, now):
        if not self.secret or len(self.secret) < 32:
            raise ApiError("SERVICE_UNAVAILABLE", "签到二维码 HMAC 密钥未安全配置")
        try:
            payload, supplied_signature = credential.split(".")
            expected = self._encode(hmac.new(
                self.secret, payload.encode("ascii"), hashlib.sha256,
            ).digest())
            if not hmac.compare_digest(supplied_signature, expected):
                raise ApiError("QR_INVALID", "二维码签名无效")
            claims = _json_object(self._decode(payload).decode("utf-8"), "qrPayload")
        except ApiError as error:
            if error.code == "QR_INVALID":
                raise
            raise ApiError("QR_INVALID", "二维码凭证无效") from None
        except (ValueError, UnicodeDecodeError, TypeError):
            raise ApiError("QR_INVALID", "二维码凭证无效") from None
        if claims.get("v") != 1 or not all(
            isinstance(claims.get(key), str) and claims[key]
            for key in ("rid", "uid", "vid", "exp", "nonce")
        ):
            raise ApiError("QR_INVALID", "二维码字段无效")
        try:
            expires_at = parse_time(claims["exp"], "qrPayload.exp")
        except ApiError:
            raise ApiError("QR_INVALID", "二维码有效期无效") from None
        if now >= expires_at:
            raise ApiError("QR_INVALID", "二维码已过期")
        return claims


class AIInvalidOutputError(ValueError):
    """The external AI response was not a JSON object in the expected envelope."""


class HttpAICaller:
    """Optional external AI adapter; it receives no token or user identifier."""

    def __init__(self, url, api_key=None):
        self.url = url
        self.api_key = api_key

    def __call__(self, preferences, candidates):
        body = json.dumps({
            # Raw natural-language text never leaves this service: users could
            # accidentally paste tokens, phone numbers or other secrets into it.
            "date": preferences["date"],
            "durationMinutes": preferences["durationMinutes"],
            "preferredVenueIds": preferences["preferredVenueIds"],
            "candidates": [
                {key: item[key] for key in ("venueId", "venueName", "startAt", "endAt")}
                for item in candidates
            ],
        }, ensure_ascii=False).encode("utf-8")
        headers = {"Content-Type": "application/json; charset=utf-8"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        request = urllib.request.Request(self.url, data=body, headers=headers, method="POST")
        with urllib.request.urlopen(request, timeout=AI_TIMEOUT_SECONDS) as response:
            raw = response.read(65537)
        if len(raw) > 65536:
            raise AIInvalidOutputError("AI response too large")
        try:
            result = json.loads(raw.decode("utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError):
            raise AIInvalidOutputError("AI response is not UTF-8 JSON") from None
        if not isinstance(result, dict):
            raise AIInvalidOutputError("AI response is not an object")
        return result


class ReservationService:
    def __init__(
        self, database_path, *, clock=None, token_ttl_seconds=7200,
        allow_dev_login=False, wechat_appid=None, wechat_appsecret=None,
        qr_secret=None, idempotency_secret=None, ai_caller=None, database_timeout=10.0,
    ):
        self.database_path = str(database_path)
        self.clock = clock or (lambda: datetime.now(SHANGHAI))
        self.token_ttl_seconds = int(token_ttl_seconds)
        if self.token_ttl_seconds <= 0:
            raise ValueError("token_ttl_seconds must be positive")
        self.allow_dev_login = bool(allow_dev_login)
        self.wechat_appid = wechat_appid
        self.wechat_appsecret = wechat_appsecret
        self.qr_codec = QRCodec(qr_secret)
        self.idempotency_secret = (
            idempotency_secret.encode("utf-8")
            if isinstance(idempotency_secret, str) else idempotency_secret
        )
        if not self.idempotency_secret or len(self.idempotency_secret) < 32:
            raise ValueError("idempotency_secret must contain at least 32 bytes")
        self.ai_caller = ai_caller
        self.database_timeout = float(database_timeout)
        if self.database_path != ":memory:":
            Path(self.database_path).expanduser().resolve().parent.mkdir(parents=True, exist_ok=True)
        self._initialize_database()

    def now(self):
        value = self.clock()
        if value.tzinfo is None:
            raise ValueError("injected clock must return an aware datetime")
        return value.astimezone(SHANGHAI)

    def connect(self):
        # A connection belongs to one request/thread.  No sqlite connection is
        # shared between HTTP worker threads.
        connection = sqlite3.connect(
            self.database_path, timeout=self.database_timeout,
            isolation_level=None, check_same_thread=True,
        )
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute(f"PRAGMA busy_timeout = {int(self.database_timeout * 1000)}")
        return connection

    @contextmanager
    def write_transaction(self):
        connection = self.connect()
        try:
            connection.execute("BEGIN IMMEDIATE")
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    @contextmanager
    def read_connection(self):
        connection = self.connect()
        try:
            yield connection
        finally:
            connection.close()

    def _initialize_database(self):
        with self.read_connection() as connection:
            connection.execute("PRAGMA journal_mode = WAL")
            connection.execute("PRAGMA synchronous = NORMAL")
            connection.executescript("""
                CREATE TABLE IF NOT EXISTS users (
                    id TEXT PRIMARY KEY,
                    display_name TEXT NOT NULL,
                    role TEXT NOT NULL CHECK (role IN ('STUDENT','VENUE_ADMIN','COLLEGE_ADMIN')),
                    active INTEGER NOT NULL DEFAULT 1,
                    wechat_openid TEXT UNIQUE,
                    dev_login_code TEXT UNIQUE,
                    credit_score INTEGER NOT NULL DEFAULT 100 CHECK (credit_score BETWEEN 0 AND 100),
                    credit_updated_at TEXT NOT NULL,
                    suspended_from TEXT,
                    suspended_until TEXT,
                    suspension_reason TEXT,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS venues (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    location TEXT NOT NULL,
                    capacity INTEGER NOT NULL CHECK (capacity > 0),
                    facilities_json TEXT NOT NULL,
                    open_time TEXT NOT NULL,
                    close_time TEXT NOT NULL,
                    status TEXT NOT NULL CHECK (status IN ('OPEN','CLOSED')),
                    requires_approval INTEGER NOT NULL DEFAULT 1
                );
                CREATE TABLE IF NOT EXISTS maintenance_windows (
                    id TEXT PRIMARY KEY,
                    venue_id TEXT NOT NULL REFERENCES venues(id),
                    start_at TEXT NOT NULL,
                    end_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS maintenance_venue_interval
                    ON maintenance_windows(venue_id, start_at, end_at);
                CREATE TABLE IF NOT EXISTS reservations (
                    id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL REFERENCES users(id),
                    venue_id TEXT NOT NULL REFERENCES venues(id),
                    venue_name TEXT NOT NULL,
                    start_at TEXT NOT NULL,
                    end_at TEXT NOT NULL,
                    purpose TEXT NOT NULL,
                    attendee_count INTEGER NOT NULL,
                    contact_phone_masked TEXT,
                    status TEXT NOT NULL CHECK (status IN (
                        'PENDING','APPROVED','CHECKED_IN','REJECTED',
                        'CANCELLED','NO_SHOW','COMPLETED'
                    )),
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    approved_at TEXT,
                    rejected_at TEXT,
                    cancelled_at TEXT,
                    cancel_reason TEXT,
                    check_in_at TEXT,
                    no_show_at TEXT,
                    version INTEGER NOT NULL DEFAULT 1,
                    client_request_id TEXT NOT NULL,
                    request_hash TEXT NOT NULL,
                    UNIQUE(user_id, client_request_id)
                );
                CREATE INDEX IF NOT EXISTS reservations_user_start
                    ON reservations(user_id, start_at DESC, id DESC);
                CREATE INDEX IF NOT EXISTS reservations_status_start
                    ON reservations(status, start_at);
                CREATE TABLE IF NOT EXISTS occupancy_slots (
                    venue_id TEXT NOT NULL REFERENCES venues(id),
                    slot_start TEXT NOT NULL,
                    reservation_id TEXT NOT NULL REFERENCES reservations(id) ON DELETE CASCADE,
                    PRIMARY KEY(venue_id, slot_start)
                ) WITHOUT ROWID;
                CREATE INDEX IF NOT EXISTS occupancy_reservation
                    ON occupancy_slots(reservation_id);
                CREATE TABLE IF NOT EXISTS access_tokens (
                    token_hash TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL REFERENCES users(id),
                    created_at TEXT NOT NULL,
                    expires_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS access_tokens_expiry ON access_tokens(expires_at);
                CREATE TABLE IF NOT EXISTS media_objects (
                    id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL REFERENCES users(id),
                    media_type TEXT NOT NULL,
                    size_bytes INTEGER NOT NULL,
                    status TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS appeals (
                    id TEXT PRIMARY KEY,
                    reservation_id TEXT NOT NULL UNIQUE REFERENCES reservations(id),
                    user_id TEXT NOT NULL REFERENCES users(id),
                    reason TEXT NOT NULL,
                    evidence_json TEXT NOT NULL,
                    status TEXT NOT NULL CHECK (status IN ('PENDING','APPROVED','REJECTED')),
                    created_at TEXT NOT NULL,
                    reviewed_at TEXT,
                    review_comment TEXT
                );
                CREATE TABLE IF NOT EXISTS credit_changes (
                    id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL REFERENCES users(id),
                    delta INTEGER NOT NULL CHECK (delta != 0),
                    balance_after INTEGER NOT NULL CHECK (balance_after BETWEEN 0 AND 100),
                    reason TEXT NOT NULL CHECK (reason IN (
                        'NO_SHOW','COMPLETION','APPEAL_REVERSAL','MANUAL_ADJUSTMENT'
                    )),
                    reservation_id TEXT REFERENCES reservations(id),
                    appeal_id TEXT REFERENCES appeals(id),
                    created_at TEXT NOT NULL
                );
                CREATE UNIQUE INDEX IF NOT EXISTS one_no_show_charge
                    ON credit_changes(reservation_id) WHERE reason = 'NO_SHOW';
                CREATE INDEX IF NOT EXISTS credit_user_created
                    ON credit_changes(user_id, created_at DESC, id DESC);
                CREATE TABLE IF NOT EXISTS audit_logs (
                    id TEXT PRIMARY KEY,
                    actor_user_id TEXT,
                    action TEXT NOT NULL,
                    reservation_id TEXT,
                    created_at TEXT NOT NULL,
                    details_json TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS outbox_events (
                    id TEXT PRIMARY KEY,
                    event_type TEXT NOT NULL,
                    reservation_id TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    payload_json TEXT NOT NULL
                );
            """)

    def seed_development_data(self):
        """Idempotently insert explicit local-only users, venues and maintenance."""
        now = self.now()
        now_text = format_time(now)
        day = now.date() + timedelta(days=1)
        maintenance_start = datetime.combine(day, time(13, 0), SHANGHAI)
        maintenance_end = maintenance_start + timedelta(hours=1)
        with self.write_transaction() as connection:
            users = (
                ("usr_dev_student", "开发学生", "dev-student", "STUDENT"),
                ("usr_dev_peer", "开发同学", "dev-peer", "STUDENT"),
                ("usr_dev_venue_admin", "开发场地管理员", "dev-venue-admin", "VENUE_ADMIN"),
            )
            for user_id, display_name, dev_code, role in users:
                connection.execute("""
                    INSERT OR IGNORE INTO users(
                        id, display_name, role, active, dev_login_code,
                        credit_score, credit_updated_at, created_at
                    ) VALUES (?, ?, ?, 1, ?, 100, ?, ?)
                """, (user_id, display_name, role, dev_code, now_text, now_text))
            venues = (
                ("ven_dev_room", "创新研讨室", "学生活动中心 201", 8,
                 ["投影", "白板"]),
                ("ven_dev_lab", "共享实验室", "实验楼 305", 20,
                 ["电源", "实验台"]),
            )
            for venue_id, name, location, capacity, facilities in venues:
                connection.execute("""
                    INSERT OR IGNORE INTO venues(
                        id, name, location, capacity, facilities_json,
                        open_time, close_time, status, requires_approval
                    ) VALUES (?, ?, ?, ?, ?, '08:00', '22:00', 'OPEN', 1)
                """, (venue_id, name, location, capacity,
                      json.dumps(facilities, ensure_ascii=False)))
            connection.execute("""
                INSERT OR IGNORE INTO maintenance_windows(
                    id, venue_id, start_at, end_at
                ) VALUES ('mnt_dev_room_daily', 'ven_dev_room', ?, ?)
            """, (format_time(maintenance_start), format_time(maintenance_end)))

    # ---- Authentication -------------------------------------------------

    def _wechat_code2session(self, code):
        if not self.wechat_appid or not self.wechat_appsecret:
            raise ApiError("SERVICE_UNAVAILABLE", "微信登录依赖未完整配置")
        query = urllib.parse.urlencode({
            "appid": self.wechat_appid,
            "secret": self.wechat_appsecret,
            "js_code": code,
            "grant_type": "authorization_code",
        })
        url = f"https://api.weixin.qq.com/sns/jscode2session?{query}"
        request = urllib.request.Request(url, method="GET")
        try:
            with urllib.request.urlopen(request, timeout=5) as response:
                raw = response.read(16385)
            result = _json_object(raw.decode("utf-8"), "微信响应")
        except (urllib.error.URLError, TimeoutError, OSError, UnicodeDecodeError, ApiError):
            raise ApiError("SERVICE_UNAVAILABLE", "微信登录服务暂时不可用") from None
        if len(raw) > 16384:
            raise ApiError("SERVICE_UNAVAILABLE", "微信登录响应无效")
        error_code = result.get("errcode", 0)
        if error_code == 45011:
            raise ApiError("RATE_LIMITED", "微信登录请求过于频繁", retry_after_seconds=60)
        if error_code in (40029, 40163, 40226):
            raise ApiError("UNAUTHORIZED", "微信登录凭证无效")
        if error_code or not isinstance(result.get("openid"), str) or not result["openid"]:
            raise ApiError("SERVICE_UNAVAILABLE", "微信登录服务暂时不可用")
        return result["openid"]

    def login(self, body):
        if any(key in body for key in ("role", "userId", "creditScore", "suspension")):
            raise validation("body", "不得声明角色、用户、信用或停权状态")
        code = require_string(body, "code", 4096)
        if self.wechat_appid or self.wechat_appsecret:
            openid = self._wechat_code2session(code)
            where, identity = "wechat_openid = ?", openid
        elif self.allow_dev_login:
            if not code.startswith("dev:"):
                raise ApiError("UNAUTHORIZED", "本地开发登录凭证无效")
            where, identity = "dev_login_code = ?", code[4:]
        else:
            raise ApiError("SERVICE_UNAVAILABLE", "微信登录未配置；本地开发登录默认关闭")
        now = self.now()
        with self.write_transaction() as connection:
            user = connection.execute(
                f"SELECT * FROM users WHERE {where} AND active = 1", (identity,),
            ).fetchone()
            if user is None:
                raise ApiError("UNAUTHORIZED", "登录凭证无效或账号未绑定")
            access_token = secrets.token_urlsafe(32)
            expires_at = now + timedelta(seconds=self.token_ttl_seconds)
            connection.execute("""
                INSERT INTO access_tokens(token_hash, user_id, created_at, expires_at)
                VALUES (?, ?, ?, ?)
            """, (token_hash(access_token), user["id"], format_time(now), format_time(expires_at)))
            return {
                "accessToken": access_token,
                "tokenType": "Bearer",
                "expiresIn": self.token_ttl_seconds,
                "expiresAt": format_time(expires_at),
                "user": {
                    "id": user["id"], "displayName": user["display_name"], "role": user["role"],
                },
            }

    def authenticate(self, authorization):
        if not isinstance(authorization, str) or not authorization.startswith("Bearer "):
            raise ApiError("UNAUTHORIZED", "请提供 Bearer token")
        token = authorization[7:]
        if not token or token != token.strip() or any(char.isspace() for char in token):
            raise ApiError("UNAUTHORIZED", "Bearer token 格式无效")
        now = self.now()
        with self.read_connection() as connection:
            row = connection.execute("""
                SELECT t.expires_at, u.*
                FROM access_tokens t JOIN users u ON u.id = t.user_id
                WHERE t.token_hash = ?
            """, (token_hash(token),)).fetchone()
            if row is None:
                raise ApiError("UNAUTHORIZED", "访问令牌无效")
            if now >= parse_time(row["expires_at"], "expiresAt"):
                raise ApiError("TOKEN_EXPIRED", "访问令牌已过期，请重新登录")
            if not row["active"]:
                raise ApiError("FORBIDDEN", "账号已停用")
            return dict(row)

    @staticmethod
    def _require_student(user):
        if user["role"] != "STUDENT":
            raise ApiError("FORBIDDEN", "仅学生账号可执行此操作")

    @staticmethod
    def _require_venue_admin(user):
        if user["role"] not in ("VENUE_ADMIN", "COLLEGE_ADMIN"):
            raise ApiError("FORBIDDEN", "仅场地管理员或学院管理员可执行此操作")

    # ---- Object mapping and automatic state transitions ----------------

    @staticmethod
    def _venue_object(row):
        return {
            "id": row["id"], "name": row["name"], "location": row["location"],
            "capacity": row["capacity"], "facilities": json.loads(row["facilities_json"]),
            "openTime": row["open_time"], "closeTime": row["close_time"],
            "status": row["status"], "granularityMinutes": GRANULARITY_MINUTES,
            "minDurationMinutes": GRANULARITY_MINUTES,
            "maxDurationMinutes": MAX_DURATION_MINUTES,
            "requiresApproval": bool(row["requires_approval"]),
        }

    @staticmethod
    def _reservation_object(row):
        return {
            "id": row["id"], "venueId": row["venue_id"], "venueName": row["venue_name"],
            "startAt": row["start_at"], "endAt": row["end_at"], "timeZone": TIME_ZONE,
            "purpose": row["purpose"], "attendeeCount": row["attendee_count"],
            "contactPhoneMasked": row["contact_phone_masked"], "status": row["status"],
            "createdAt": row["created_at"], "updatedAt": row["updated_at"],
            "approvedAt": row["approved_at"], "rejectedAt": row["rejected_at"],
            "cancelledAt": row["cancelled_at"], "cancelReason": row["cancel_reason"],
            "checkInAt": row["check_in_at"], "noShowAt": row["no_show_at"],
            "version": row["version"],
        }

    @staticmethod
    def _audit(connection, action, now, *, actor=None, reservation_id=None, details=None):
        connection.execute("""
            INSERT INTO audit_logs(id, actor_user_id, action, reservation_id, created_at, details_json)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (new_id("aud"), actor, action, reservation_id, format_time(now),
              json.dumps(details or {}, ensure_ascii=False, separators=(",", ":"))))

    @staticmethod
    def _outbox(connection, event_type, reservation_id, now):
        connection.execute("""
            INSERT INTO outbox_events(id, event_type, reservation_id, created_at, payload_json)
            VALUES (?, ?, ?, ?, ?)
        """, (new_id("evt"), event_type, reservation_id, format_time(now),
              json.dumps({"reservationId": reservation_id}, separators=(",", ":"))))

    @staticmethod
    def _rolling_no_show_count(connection, user_id, as_of):
        since = as_of - timedelta(days=30)
        return connection.execute("""
            SELECT COUNT(*) AS count
            FROM reservations r
            LEFT JOIN appeals a ON a.reservation_id = r.id
            WHERE r.user_id = ? AND r.status = 'NO_SHOW'
              AND r.no_show_at >= ? AND r.no_show_at <= ?
              AND (a.status IS NULL OR a.status != 'APPROVED')
        """, (user_id, format_time(since), format_time(as_of))).fetchone()["count"]

    def _apply_credit(self, connection, user_id, requested_delta, reason,
                      event_time, reservation_id=None, appeal_id=None):
        user = connection.execute(
            "SELECT credit_score FROM users WHERE id = ?", (user_id,),
        ).fetchone()
        old_score = user["credit_score"]
        new_score = max(0, min(100, old_score + requested_delta))
        actual_delta = new_score - old_score
        if actual_delta == 0:
            return
        event_text = format_time(event_time)
        connection.execute("""
            UPDATE users SET credit_score = ?, credit_updated_at = ? WHERE id = ?
        """, (new_score, event_text, user_id))
        connection.execute("""
            INSERT INTO credit_changes(
                id, user_id, delta, balance_after, reason,
                reservation_id, appeal_id, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (new_id("crd"), user_id, actual_delta, new_score, reason,
              reservation_id, appeal_id, event_text))

    def _mark_no_show(self, connection, reservation, now):
        no_show_at = parse_time(reservation["start_at"]) + CHECK_IN_LATE
        changed = connection.execute("""
            UPDATE reservations
            SET status = 'NO_SHOW', no_show_at = ?, updated_at = ?, version = version + 1
            WHERE id = ? AND status = 'APPROVED' AND check_in_at IS NULL
        """, (format_time(no_show_at), format_time(now), reservation["id"]))
        if changed.rowcount != 1:
            return False
        connection.execute("DELETE FROM occupancy_slots WHERE reservation_id = ?", (reservation["id"],))
        self._apply_credit(
            connection, reservation["user_id"], -10, "NO_SHOW", no_show_at,
            reservation_id=reservation["id"],
        )
        count = self._rolling_no_show_count(connection, reservation["user_id"], no_show_at)
        if count >= 3:
            until = no_show_at + timedelta(days=7)
            current = connection.execute("""
                SELECT suspended_until FROM users WHERE id = ?
            """, (reservation["user_id"],)).fetchone()
            current_until = current["suspended_until"]
            if current_until is None or parse_time(current_until) < until:
                connection.execute("""
                    UPDATE users SET suspended_from = ?, suspended_until = ?,
                        suspension_reason = '滚动30天内至少3次有效爽约'
                    WHERE id = ?
                """, (format_time(no_show_at), format_time(until), reservation["user_id"]))
        self._audit(connection, "AUTO_NO_SHOW", now,
                    reservation_id=reservation["id"], details={"noShowAt": format_time(no_show_at)})
        self._outbox(connection, "RESERVATION_NO_SHOW", reservation["id"], now)
        return True

    def _mark_completed(self, connection, reservation, now):
        changed = connection.execute("""
            UPDATE reservations SET status = 'COMPLETED', updated_at = ?, version = version + 1
            WHERE id = ? AND status = 'CHECKED_IN'
        """, (format_time(now), reservation["id"]))
        if changed.rowcount != 1:
            return False
        connection.execute("DELETE FROM occupancy_slots WHERE reservation_id = ?", (reservation["id"],))
        self._apply_credit(
            connection, reservation["user_id"], 1, "COMPLETION",
            parse_time(reservation["end_at"]), reservation_id=reservation["id"],
        )
        self._audit(connection, "AUTO_COMPLETED", now, reservation_id=reservation["id"])
        self._outbox(connection, "RESERVATION_COMPLETED", reservation["id"], now)
        return True

    def _process_due(self, connection, now, exclude_reservation_id=None):
        parameters = [format_time(now - CHECK_IN_LATE)]
        exclusion = ""
        if exclude_reservation_id:
            exclusion = " AND id != ?"
            parameters.append(exclude_reservation_id)
        due_no_shows = connection.execute(f"""
            SELECT * FROM reservations
            WHERE status = 'APPROVED' AND start_at <= ? {exclusion}
            ORDER BY start_at, id
        """, parameters).fetchall()
        parameters = [format_time(now)]
        exclusion = ""
        if exclude_reservation_id:
            exclusion = " AND id != ?"
            parameters.append(exclude_reservation_id)
        due_completions = connection.execute(f"""
            SELECT * FROM reservations
            WHERE status = 'CHECKED_IN' AND end_at <= ? {exclusion}
            ORDER BY end_at, id
        """, parameters).fetchall()
        # Credit is a business-time ledger, not a query-processing-time ledger.
        # Process both event kinds in actual event order; otherwise a later NO_SHOW
        # followed by an earlier COMPLETION can cross the 0/100 clamp incorrectly
        # and move credit_updated_at backwards. Equal times use deterministic order.
        events = [
            (parse_time(row["start_at"]) + CHECK_IN_LATE, 0, row["id"], "no_show", row)
            for row in due_no_shows
        ] + [
            (parse_time(row["end_at"]), 1, row["id"], "completion", row)
            for row in due_completions
        ]
        for _event_time, _kind_order, _id, event_kind, reservation in sorted(
            events, key=lambda item: (item[0], item[1], item[2]),
        ):
            if event_kind == "no_show":
                self._mark_no_show(connection, reservation, now)
            else:
                self._mark_completed(connection, reservation, now)

    # ---- Venues and slots ----------------------------------------------

    def list_venues(self, user, *, keyword=None, open_only=False, page=1, page_size=20):
        clauses, parameters = [], []
        if keyword:
            clauses.append("(name LIKE ? ESCAPE '\\' OR location LIKE ? ESCAPE '\\')")
            escaped = keyword.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            parameters.extend((f"%{escaped}%", f"%{escaped}%"))
        if open_only:
            clauses.append("status = 'OPEN'")
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        with self.read_connection() as connection:
            total = connection.execute(
                f"SELECT COUNT(*) AS count FROM venues {where}", parameters,
            ).fetchone()["count"]
            rows = connection.execute(f"""
                SELECT * FROM venues {where} ORDER BY id LIMIT ? OFFSET ?
            """, (*parameters, page_size, (page - 1) * page_size)).fetchall()
            return {
                "items": [self._venue_object(row) for row in rows],
                "page": page, "pageSize": page_size, "total": total,
            }

    @staticmethod
    def _venue_or_404(connection, venue_id):
        venue = connection.execute("SELECT * FROM venues WHERE id = ?", (venue_id,)).fetchone()
        if venue is None:
            raise ApiError("VENUE_NOT_FOUND", "场地不存在或不可见")
        return venue

    @staticmethod
    def _slot_intervals(start, end):
        current = start
        while current < end:
            yield format_time(current)
            current += timedelta(minutes=GRANULARITY_MINUTES)

    def _slots_in_transaction(self, connection, venue, day, duration, now):
        opening = time.fromisoformat(venue["open_time"])
        closing = time.fromisoformat(venue["close_time"])
        day_start = datetime.combine(day, time(0, 0), SHANGHAI)
        next_day = day_start + timedelta(days=1)
        maintenance = connection.execute("""
            SELECT start_at, end_at FROM maintenance_windows
            WHERE venue_id = ? AND start_at < ? AND end_at > ?
        """, (venue["id"], format_time(next_day), format_time(day_start))).fetchall()
        maintenance = [(parse_time(row["start_at"]), parse_time(row["end_at"])) for row in maintenance]
        occupied = {
            row["slot_start"] for row in connection.execute("""
                SELECT o.slot_start
                FROM occupancy_slots o
                JOIN reservations r ON r.id = o.reservation_id
                WHERE o.venue_id = ? AND o.slot_start >= ? AND o.slot_start < ?
                  AND NOT (
                      r.status = 'APPROVED' AND r.check_in_at IS NULL AND r.start_at <= ?
                  )
                  AND NOT (r.status = 'CHECKED_IN' AND r.end_at <= ?)
            """, (
                venue["id"], format_time(day_start), format_time(next_day),
                format_time(now - CHECK_IN_LATE), format_time(now),
            )).fetchall()
        }
        items = []
        cursor = datetime.combine(day, opening, SHANGHAI)
        close_at = datetime.combine(day, closing, SHANGHAI)
        while cursor + timedelta(minutes=duration) <= close_at:
            end = cursor + timedelta(minutes=duration)
            if venue["status"] != "OPEN":
                status, reason = "CLOSED", "场地当前关闭"
            elif any(overlaps(cursor, end, start_m, end_m) for start_m, end_m in maintenance):
                status, reason = "MAINTENANCE", "该时段有场地维护"
            elif any(slot in occupied for slot in self._slot_intervals(cursor, end)):
                status, reason = "OCCUPIED", "该时段已有占用预约"
            elif cursor <= now or cursor > now + BOOKING_WINDOW:
                status, reason = "OUTSIDE_BOOKING_WINDOW", "不在可预约时间窗口"
            else:
                status, reason = "AVAILABLE", None
            items.append({
                "startAt": format_time(cursor), "endAt": format_time(end),
                "status": status, "reason": reason,
            })
            cursor += timedelta(minutes=GRANULARITY_MINUTES)
        return items

    def get_slots(self, user, venue_id, day, duration_minutes):
        duration_minutes = validate_duration(duration_minutes)
        now = self.now()
        with self.write_transaction() as connection:
            self._process_due(connection, now)
            venue = self._venue_or_404(connection, venue_id)
            items = self._slots_in_transaction(connection, venue, day, duration_minutes, now)
            return {
                "venueId": venue_id, "date": day.isoformat(),
                "durationMinutes": duration_minutes, "timeZone": TIME_ZONE,
                "generatedAt": format_time(now), "items": items,
            }

    # ---- Reservation creation, listing and cancellation -----------------

    def create_reservation(self, user, body):
        self._require_student(user)
        forbidden = {
            "status", "approvedAt", "rejectedAt", "checkInAt", "noShowAt",
            "creditScore", "suspension", "role", "userId", "canBook",
        }
        if forbidden.intersection(body):
            raise validation("body", "不得提交状态、审批、身份、信用或授权字段")
        venue_id = require_string(body, "venueId", 100)
        start = parse_time(body.get("startAt"), "startAt")
        end = parse_time(body.get("endAt"), "endAt")
        purpose = require_string(body, "purpose", 200)
        attendee_count = require_integer(body.get("attendeeCount"), "attendeeCount")
        client_request_id = require_string(body, "clientRequestId", 100)
        normalized_phone, masked_phone = None, None
        if body.get("contactPhone") is not None:
            raw_phone = body["contactPhone"]
            if not isinstance(raw_phone, str) or not raw_phone.strip():
                raise validation("contactPhone", "必须是非空手机号字符串")
            normalized_phone, masked_phone = mask_phone(raw_phone.strip())
        normalized = {
            "venueId": venue_id, "startAt": format_time(start), "endAt": format_time(end),
            "purpose": purpose, "attendeeCount": attendee_count,
            "contactPhone": normalized_phone, "clientRequestId": client_request_id,
        }
        request_hash = hmac.new(
            self.idempotency_secret,
            json.dumps(normalized, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        now = self.now()
        try:
            with self.write_transaction() as connection:
                previous = connection.execute("""
                    SELECT * FROM reservations WHERE user_id = ? AND client_request_id = ?
                """, (user["id"], client_request_id)).fetchone()
                if previous is not None:
                    if not hmac.compare_digest(previous["request_hash"], request_hash):
                        raise ApiError("IDEMPOTENCY_KEY_REUSED", "同一 clientRequestId 不能用于不同创建内容")
                    return self._reservation_object(previous)
                self._process_due(connection, now)
                current_user = connection.execute(
                    "SELECT * FROM users WHERE id = ? AND active = 1", (user["id"],),
                ).fetchone()
                if current_user is None or current_user["role"] != "STUDENT":
                    raise ApiError("FORBIDDEN", "账号不可创建预约")
                suspended_from = current_user["suspended_from"]
                suspended_until = current_user["suspended_until"]
                if (suspended_from and suspended_until
                        and parse_time(suspended_from) <= now < parse_time(suspended_until)):
                    raise ApiError("BOOKING_SUSPENDED", "账号处于停权期，暂不能创建预约")
                venue = self._venue_or_404(connection, venue_id)
                if venue["status"] != "OPEN":
                    raise ApiError("VENUE_CLOSED", "场地当前不可预约")
                try:
                    validate_booking(
                        start, end, now,
                        opening=time.fromisoformat(venue["open_time"]),
                        closing=time.fromisoformat(venue["close_time"]),
                    )
                except BookingError as error:
                    raise ApiError(error.code, error.message) from None
                if attendee_count < 1 or attendee_count > venue["capacity"]:
                    raise ApiError("CAPACITY_EXCEEDED", f"使用人数须为 1—{venue['capacity']}")
                maintenance = connection.execute("""
                    SELECT 1 FROM maintenance_windows
                    WHERE venue_id = ? AND start_at < ? AND end_at > ? LIMIT 1
                """, (venue_id, format_time(end), format_time(start))).fetchone()
                if maintenance:
                    raise ApiError("MAINTENANCE_CONFLICT", "预约与维护窗口重叠")
                slots = list(self._slot_intervals(start, end))
                placeholders = ",".join("?" for _ in slots)
                conflict = connection.execute(f"""
                    SELECT 1 FROM occupancy_slots
                    WHERE venue_id = ? AND slot_start IN ({placeholders}) LIMIT 1
                """, (venue_id, *slots)).fetchone()
                if conflict:
                    raise ApiError("SLOT_CONFLICT", "该时段已被占用，请重新选择")
                reservation_id = new_id("res")
                created = format_time(now)
                connection.execute("""
                    INSERT INTO reservations(
                        id, user_id, venue_id, venue_name, start_at, end_at,
                        purpose, attendee_count, contact_phone_masked, status,
                        created_at, updated_at, version, client_request_id, request_hash
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'PENDING', ?, ?, 1, ?, ?)
                """, (reservation_id, user["id"], venue_id, venue["name"],
                      format_time(start), format_time(end), purpose, attendee_count,
                      masked_phone, created, created, client_request_id, request_hash))
                try:
                    connection.executemany("""
                        INSERT INTO occupancy_slots(venue_id, slot_start, reservation_id)
                        VALUES (?, ?, ?)
                    """, [(venue_id, slot, reservation_id) for slot in slots])
                except sqlite3.IntegrityError:
                    raise ApiError("SLOT_CONFLICT", "该时段已被并发请求占用") from None
                self._audit(connection, "RESERVATION_CREATED", now,
                            actor=user["id"], reservation_id=reservation_id,
                            details={"venueId": venue_id, "startAt": format_time(start)})
                self._outbox(connection, "RESERVATION_CREATED", reservation_id, now)
                row = connection.execute(
                    "SELECT * FROM reservations WHERE id = ?", (reservation_id,),
                ).fetchone()
                return self._reservation_object(row)
        except sqlite3.OperationalError as error:
            if "locked" in str(error).lower() or "busy" in str(error).lower():
                raise ApiError("SERVICE_UNAVAILABLE", "数据库繁忙，请稍后重试") from None
            raise

    def list_reservations(self, user, *, status=None, from_at=None, to_at=None,
                          page=1, page_size=20):
        self._require_student(user)
        now = self.now()
        clauses, parameters = ["user_id = ?"], [user["id"]]
        if status:
            clauses.append("status = ?")
            parameters.append(status)
        if from_at:
            clauses.append("start_at >= ?")
            parameters.append(format_time(from_at))
        if to_at:
            clauses.append("start_at < ?")
            parameters.append(format_time(to_at))
        where = " AND ".join(clauses)
        with self.write_transaction() as connection:
            self._process_due(connection, now)
            total = connection.execute(
                f"SELECT COUNT(*) AS count FROM reservations WHERE {where}", parameters,
            ).fetchone()["count"]
            rows = connection.execute(f"""
                SELECT * FROM reservations WHERE {where}
                ORDER BY start_at DESC, id DESC LIMIT ? OFFSET ?
            """, (*parameters, page_size, (page - 1) * page_size)).fetchall()
            return {
                "items": [self._reservation_object(row) for row in rows],
                "page": page, "pageSize": page_size, "total": total,
            }

    def _owned_reservation(self, connection, reservation_id, user):
        row = connection.execute(
            "SELECT * FROM reservations WHERE id = ?", (reservation_id,),
        ).fetchone()
        if row is None:
            raise ApiError("RESERVATION_NOT_FOUND", "预约不存在")
        if row["user_id"] != user["id"]:
            raise ApiError("FORBIDDEN", "无权操作他人预约")
        return row

    def cancel_reservation(self, user, reservation_id, body):
        self._require_student(user)
        reason = require_string(body, "reason", 200)
        now = self.now()
        with self.write_transaction() as connection:
            self._process_due(connection, now, exclude_reservation_id=reservation_id)
            reservation = self._owned_reservation(connection, reservation_id, user)
            if reservation["status"] not in ("PENDING", "APPROVED"):
                raise ApiError("INVALID_STATE_TRANSITION", "当前预约状态不可取消")
            if now >= parse_time(reservation["start_at"]):
                raise ApiError("CANCEL_NOT_ALLOWED", "预约已开始，不能取消")
            changed = connection.execute("""
                UPDATE reservations
                SET status = 'CANCELLED', cancelled_at = ?, cancel_reason = ?,
                    updated_at = ?, version = version + 1
                WHERE id = ? AND status IN ('PENDING','APPROVED')
            """, (format_time(now), reason, format_time(now), reservation_id))
            if changed.rowcount != 1:
                raise ApiError("INVALID_STATE_TRANSITION", "预约状态已变化，请刷新")
            connection.execute("DELETE FROM occupancy_slots WHERE reservation_id = ?", (reservation_id,))
            self._audit(connection, "RESERVATION_CANCELLED", now,
                        actor=user["id"], reservation_id=reservation_id)
            self._outbox(connection, "RESERVATION_CANCELLED", reservation_id, now)
            row = connection.execute(
                "SELECT * FROM reservations WHERE id = ?", (reservation_id,),
            ).fetchone()
            return self._reservation_object(row)

    # ---- Venue-admin review and short-lived QR issuance -----------------

    def review_reservation(self, user, reservation_id, decision, body):
        self._require_venue_admin(user)
        now = self.now()
        if decision == "APPROVE" and body:
            raise validation("body", "审批通过接口只接受空 JSON 对象")
        reason = require_string(body, "reason", 500) if decision == "REJECT" else None
        with self.write_transaction() as connection:
            self._process_due(connection, now)
            reservation = connection.execute(
                "SELECT * FROM reservations WHERE id = ?", (reservation_id,),
            ).fetchone()
            if reservation is None:
                raise ApiError("RESERVATION_NOT_FOUND", "预约不存在")
            if reservation["status"] != "PENDING":
                raise ApiError("INVALID_STATE_TRANSITION", "仅待审批预约可执行审批或驳回")
            if decision == "APPROVE":
                if now >= parse_time(reservation["start_at"]):
                    raise ApiError("INVALID_STATE_TRANSITION", "预约已开始，不能再审批")
                venue = self._venue_or_404(connection, reservation["venue_id"])
                if venue["status"] != "OPEN":
                    raise ApiError("VENUE_CLOSED", "场地当前关闭，不能审批")
                maintenance = connection.execute("""
                    SELECT 1 FROM maintenance_windows
                    WHERE venue_id = ? AND start_at < ? AND end_at > ? LIMIT 1
                """, (reservation["venue_id"], reservation["end_at"], reservation["start_at"])).fetchone()
                if maintenance:
                    raise ApiError("MAINTENANCE_CONFLICT", "预约与维护窗口重叠，不能审批")
                changed = connection.execute("""
                    UPDATE reservations SET status = 'APPROVED', approved_at = ?,
                        updated_at = ?, version = version + 1
                    WHERE id = ? AND status = 'PENDING'
                """, (format_time(now), format_time(now), reservation_id))
                action, event_type = "RESERVATION_APPROVED", "RESERVATION_APPROVED"
            else:
                changed = connection.execute("""
                    UPDATE reservations SET status = 'REJECTED', rejected_at = ?,
                        updated_at = ?, version = version + 1
                    WHERE id = ? AND status = 'PENDING'
                """, (format_time(now), format_time(now), reservation_id))
                action, event_type = "RESERVATION_REJECTED", "RESERVATION_REJECTED"
            if changed.rowcount != 1:
                raise ApiError("INVALID_STATE_TRANSITION", "预约状态已变化，请刷新")
            if decision == "REJECT":
                connection.execute(
                    "DELETE FROM occupancy_slots WHERE reservation_id = ?", (reservation_id,),
                )
            self._audit(
                connection, action, now, actor=user["id"], reservation_id=reservation_id,
                details={"reason": reason} if reason is not None else {},
            )
            self._outbox(connection, event_type, reservation_id, now)
            row = connection.execute(
                "SELECT * FROM reservations WHERE id = ?", (reservation_id,),
            ).fetchone()
            return self._reservation_object(row)

    def issue_checkin_qr(self, user, reservation_id, body):
        self._require_venue_admin(user)
        if body:
            raise validation("body", "二维码签发接口只接受空 JSON 对象")
        now = self.now()
        late = False
        with self.write_transaction() as connection:
            self._process_due(connection, now, exclude_reservation_id=reservation_id)
            reservation = connection.execute(
                "SELECT * FROM reservations WHERE id = ?", (reservation_id,),
            ).fetchone()
            if reservation is None:
                raise ApiError("RESERVATION_NOT_FOUND", "预约不存在")
            if reservation["status"] != "APPROVED":
                raise ApiError("INVALID_STATE_TRANSITION", "仅已审批预约可签发签到二维码")
            start = parse_time(reservation["start_at"])
            if now < start - CHECK_IN_EARLY:
                raise ApiError("CHECKIN_NOT_OPEN", "签到尚未开放，不能签发二维码")
            if now >= start + CHECK_IN_LATE:
                self._mark_no_show(connection, reservation, now)
                late = True
            else:
                expires_at = now + timedelta(seconds=300)
                credential = self.qr_codec.issue(reservation, reservation["user_id"], now)
                self._audit(
                    connection, "CHECKIN_QR_ISSUED", now, actor=user["id"],
                    reservation_id=reservation_id,
                )
                result = {
                    "reservationId": reservation_id,
                    "qrPayload": credential,
                    "expiresAt": format_time(expires_at),
                }
        if late:
            raise ApiError("CHECKIN_EXPIRED", "签到窗口已结束，预约已按规则处理为爽约")
        return result

    # ---- Check-in, no-show appeals and credit ---------------------------

    def check_in(self, user, reservation_id, body):
        self._require_student(user)
        credential = require_string(body, "qrPayload", 4096)
        now = self.now()
        late = False
        with self.write_transaction() as connection:
            self._process_due(connection, now, exclude_reservation_id=reservation_id)
            reservation = self._owned_reservation(connection, reservation_id, user)
            start = parse_time(reservation["start_at"])
            if reservation["status"] != "APPROVED":
                raise ApiError("INVALID_STATE_TRANSITION", "仅已审批预约可签到")
            if now < start - CHECK_IN_EARLY:
                raise ApiError("CHECKIN_NOT_OPEN", "签到尚未开放")
            if now >= start + CHECK_IN_LATE:
                self._mark_no_show(connection, reservation, now)
                late = True
            else:
                claims = self.qr_codec.verify(credential, now)
                if claims["uid"] != user["id"]:
                    raise ApiError("FORBIDDEN", "二维码身份与当前账号不匹配")
                if claims["rid"] != reservation_id or claims["vid"] != reservation["venue_id"]:
                    raise ApiError("QR_INVALID", "二维码与预约或场地不匹配")
                changed = connection.execute("""
                    UPDATE reservations
                    SET status = 'CHECKED_IN', check_in_at = ?, updated_at = ?,
                        version = version + 1
                    WHERE id = ? AND status = 'APPROVED' AND check_in_at IS NULL
                """, (format_time(now), format_time(now), reservation_id))
                if changed.rowcount != 1:
                    raise ApiError("INVALID_STATE_TRANSITION", "预约状态已变化，请刷新")
                self._audit(connection, "RESERVATION_CHECKED_IN", now,
                            actor=user["id"], reservation_id=reservation_id)
                self._outbox(connection, "RESERVATION_CHECKED_IN", reservation_id, now)
                row = connection.execute(
                    "SELECT * FROM reservations WHERE id = ?", (reservation_id,),
                ).fetchone()
                result = self._reservation_object(row)
        if late:
            raise ApiError("CHECKIN_EXPIRED", "签到窗口已结束，预约已按规则处理为爽约")
        return result

    def create_appeal(self, user, reservation_id, body):
        self._require_student(user)
        reason = require_string(body, "reason", 1000)
        media_ids = body.get("evidenceMediaIds", [])
        if not isinstance(media_ids, list) or len(media_ids) > 3:
            raise validation("evidenceMediaIds", "须为最多 3 个媒体 ID 的数组")
        normalized_media = []
        for index, media_id in enumerate(media_ids):
            if not isinstance(media_id, str) or not media_id.strip() or len(media_id.strip()) > 100:
                raise validation(f"evidenceMediaIds[{index}]", "须为 1—100 字符媒体 ID")
            normalized_media.append(media_id.strip())
        if len(set(normalized_media)) != len(normalized_media):
            raise validation("evidenceMediaIds", "媒体 ID 不得重复")
        now = self.now()
        with self.write_transaction() as connection:
            self._process_due(connection, now)
            reservation = self._owned_reservation(connection, reservation_id, user)
            if reservation["status"] != "NO_SHOW" or not reservation["no_show_at"]:
                raise ApiError("INVALID_STATE_TRANSITION", "仅爽约预约可申诉")
            existing = connection.execute(
                "SELECT id FROM appeals WHERE reservation_id = ?", (reservation_id,),
            ).fetchone()
            if existing:
                raise ApiError("APPEAL_ALREADY_EXISTS", "该预约已有申诉")
            no_show_at = parse_time(reservation["no_show_at"])
            if not no_show_at <= now < no_show_at + timedelta(hours=48):
                raise ApiError("APPEAL_WINDOW_EXPIRED", "已超过 48 小时申诉窗口")
            for media_id in normalized_media:
                media = connection.execute("""
                    SELECT media_type, size_bytes FROM media_objects
                    WHERE id = ? AND user_id = ? AND status = 'READY'
                """, (media_id, user["id"])).fetchone()
                if (media is None or media["media_type"] not in ("image/jpeg", "image/png")
                        or not 0 < media["size_bytes"] <= 10 * 1024 * 1024):
                    raise validation("evidenceMediaIds", "媒体不存在、非本人所有或类型/大小不受信任")
            appeal_id = new_id("apl")
            created = format_time(now)
            connection.execute("""
                INSERT INTO appeals(
                    id, reservation_id, user_id, reason, evidence_json,
                    status, created_at, reviewed_at, review_comment
                ) VALUES (?, ?, ?, ?, ?, 'PENDING', ?, NULL, NULL)
            """, (appeal_id, reservation_id, user["id"], reason,
                  json.dumps(normalized_media, ensure_ascii=False), created))
            self._audit(connection, "APPEAL_CREATED", now,
                        actor=user["id"], reservation_id=reservation_id,
                        details={"appealId": appeal_id})
            return {
                "id": appeal_id, "reservationId": reservation_id, "reason": reason,
                "evidenceMediaIds": normalized_media, "status": "PENDING",
                "createdAt": created, "reviewedAt": None, "reviewComment": None,
            }

    def get_credit(self, user):
        self._require_student(user)
        now = self.now()
        with self.write_transaction() as connection:
            self._process_due(connection, now)
            account = connection.execute(
                "SELECT * FROM users WHERE id = ?", (user["id"],),
            ).fetchone()
            suspended_from = account["suspended_from"]
            suspended_until = account["suspended_until"]
            active = bool(
                suspended_from and suspended_until
                and parse_time(suspended_from) <= now < parse_time(suspended_until)
            )
            changes = connection.execute("""
                SELECT * FROM credit_changes WHERE user_id = ?
                ORDER BY created_at DESC, id DESC LIMIT 20
            """, (user["id"],)).fetchall()
            return {
                "userId": user["id"], "score": account["credit_score"],
                "scoreUpdatedAt": account["credit_updated_at"],
                "rollingNoShow": {
                    "windowDays": 30,
                    "count": self._rolling_no_show_count(connection, user["id"], now),
                    "asOf": format_time(now),
                },
                "suspension": {
                    "active": active,
                    "suspendedFrom": suspended_from if suspended_from else None,
                    "suspendedUntil": suspended_until if suspended_until else None,
                    "reason": account["suspension_reason"],
                },
                "recentChanges": [{
                    "id": row["id"], "delta": row["delta"],
                    "balanceAfter": row["balance_after"], "reason": row["reason"],
                    "reservationId": row["reservation_id"], "appealId": row["appeal_id"],
                    "createdAt": row["created_at"],
                } for row in changes],
            }

    def get_statistics(self, user):
        """Return an owner-scoped reservation snapshot after due-state processing."""
        self._require_student(user)
        now = self.now()
        with self.write_transaction() as connection:
            self._process_due(connection, now)
            rows = connection.execute("""
                SELECT status, start_at, end_at FROM reservations WHERE user_id = ?
            """, (user["id"],)).fetchall()
            by_status = {status: 0 for status in RESERVATION_STATUSES}
            completed_minutes = 0
            active_reservations = 0
            for row in rows:
                by_status[row["status"]] += 1
                if row["status"] in OCCUPYING_STATUSES and parse_time(row["end_at"]) > now:
                    active_reservations += 1
                if row["status"] == "COMPLETED":
                    completed_minutes += int(
                        (parse_time(row["end_at"]) - parse_time(row["start_at"])).total_seconds() // 60
                    )
            account = connection.execute(
                "SELECT credit_score FROM users WHERE id = ?", (user["id"],),
            ).fetchone()
            return {
                "userId": user["id"],
                "asOf": format_time(now),
                "totalReservations": len(rows),
                "byStatus": by_status,
                "activeReservations": active_reservations,
                "completedMinutes": completed_minutes,
                "rollingNoShow": {
                    "windowDays": 30,
                    "count": self._rolling_no_show_count(connection, user["id"], now),
                    "asOf": format_time(now),
                },
                "creditScore": account["credit_score"],
            }

    # ---- AI read-only candidate assistance ------------------------------

    def _rule_candidates(self, user, query, day, duration, preferred_venue_ids):
        now = self.now()
        # The AI endpoint is strictly read-only. _slots_in_transaction logically
        # ignores occupancy whose NO_SHOW/completion is already due, so AI sees the
        # same candidates as ordinary slots without using AI to mutate business state.
        with self.read_connection() as connection:
            if preferred_venue_ids:
                venues = [self._venue_or_404(connection, item) for item in preferred_venue_ids]
            else:
                venues = connection.execute("SELECT * FROM venues ORDER BY id").fetchall()
            candidates = []
            for venue in venues:
                for slot in self._slots_in_transaction(connection, venue, day, duration, now):
                    if slot["status"] != "AVAILABLE":
                        continue
                    candidates.append({
                        "venueId": venue["id"], "venueName": venue["name"],
                        "startAt": slot["startAt"], "endAt": slot["endAt"],
                        "explanation": (
                            f"符合 {day.isoformat()}、{duration} 分钟偏好的真实空档快照；"
                            "仍需重新查询空档并由创建预约事务校验。"
                        ),
                    })
                    if len(candidates) == 20:
                        return candidates, now
            return candidates, now

    @staticmethod
    def _validate_ai_output(output, real_candidates):
        if not isinstance(output, dict) or not isinstance(output.get("candidates"), list):
            raise ValueError("invalid AI structure")
        if not isinstance(output.get("explanation"), str) or not output["explanation"].strip():
            raise ValueError("invalid AI explanation")
        if len(output["explanation"]) > 1000 or len(output["candidates"]) > 20:
            raise ValueError("invalid AI size")
        by_key = {
            (item["venueId"], item["startAt"], item["endAt"]): item
            for item in real_candidates
        }
        seen = set()
        validated = []
        for candidate in output["candidates"]:
            if not isinstance(candidate, dict):
                raise ValueError("invalid AI candidate")
            key = tuple(candidate.get(field) for field in ("venueId", "startAt", "endAt"))
            explanation = candidate.get("explanation")
            if (key not in by_key or key in seen or not isinstance(explanation, str)
                    or not explanation.strip() or len(explanation) > 500):
                raise ValueError("AI invented or repeated a candidate")
            seen.add(key)
            original = by_key[key]
            validated.append({
                "venueId": original["venueId"], "venueName": original["venueName"],
                "startAt": original["startAt"], "endAt": original["endAt"],
                # AI can select/reorder candidates, but its prose is not trusted
                # to claim booking, approval, permission or availability outcomes.
                "explanation": original["explanation"],
            })
        explanation = (
            f"外部 AI 仅从服务端提供的 {len(real_candidates)} 个真实候选中完成筛选／排序，"
            f"本次返回 {len(validated)} 个。候选不代表已预约、已审批或已获授权；"
            "请核对后通过普通预约接口提交，最终状态以服务端事务结果为准。"
        )
        return validated, explanation

    def _call_ai(self, preferences, candidates):
        if self.ai_caller is None:
            return None, "AI_UNAVAILABLE", 0
        result_queue = queue.Queue(maxsize=1)

        def invoke():
            try:
                result_queue.put(("OK", self.ai_caller(preferences, candidates)))
            except Exception as error:  # the worker must not leak details to clients
                result_queue.put(("ERROR", error))

        started = monotonic_time.monotonic()
        worker = threading.Thread(target=invoke, name="reservation-ai-call", daemon=True)
        worker.start()
        try:
            kind, value = result_queue.get(timeout=AI_TIMEOUT_SECONDS)
        except queue.Empty:
            return None, "AI_TIMEOUT", 2000
        elapsed = min(2000, max(0, int((monotonic_time.monotonic() - started) * 1000)))
        if kind == "ERROR":
            if isinstance(value, TimeoutError):
                reason = "AI_TIMEOUT"
            elif isinstance(value, AIInvalidOutputError):
                reason = "AI_INVALID_OUTPUT"
            else:
                reason = "AI_UNAVAILABLE"
            return None, reason, elapsed
        try:
            return self._validate_ai_output(value, candidates), None, elapsed
        except (ValueError, TypeError, KeyError):
            return None, "AI_INVALID_OUTPUT", elapsed

    def ai_slot_query(self, user, body):
        self._require_student(user)
        if any(key in body for key in (
            "userId", "studentId", "role", "creditScore", "suspension",
            "accessToken", "token", "contactPhone", "reservations", "canBook",
        )):
            raise validation("body", "AI 请求不得包含身份、授权、信用或预约记录字段")
        query = require_string(body, "query", 500)
        day = parse_date(body["date"]) if body.get("date") is not None else self.now().date() + timedelta(days=1)
        duration = validate_duration(body["durationMinutes"]) if body.get("durationMinutes") is not None else 60
        preferred = body.get("preferredVenueIds", [])
        if not isinstance(preferred, list) or len(preferred) > 20:
            raise validation("preferredVenueIds", "须为最多 20 个场地 ID 的数组")
        preferred_ids = []
        for index, venue_id in enumerate(preferred):
            if not isinstance(venue_id, str) or not venue_id.strip() or len(venue_id.strip()) > 100:
                raise validation(f"preferredVenueIds[{index}]", "须为 1—100 字符场地 ID")
            venue_id = venue_id.strip()
            if venue_id not in preferred_ids:
                preferred_ids.append(venue_id)
        candidates, generated = self._rule_candidates(user, query, day, duration, preferred_ids)
        preferences = {
            "date": day.isoformat(), "durationMinutes": duration,
            "preferredVenueIds": preferred_ids,
        }
        ai_result, degrade_reason, elapsed = self._call_ai(preferences, candidates)
        if degrade_reason is None:
            selected, explanation = ai_result
            return {
                "candidates": selected, "explanation": explanation,
                "degraded": False, "degradeReason": None, "source": "AI",
                "generatedAt": format_time(generated), "aiElapsedMs": elapsed,
            }
        explanations = {
            "AI_UNAVAILABLE": "外部 AI 服务未配置或暂不可用",
            "AI_TIMEOUT": "外部 AI 服务超过 2 秒预算",
            "AI_INVALID_OUTPUT": "外部 AI 输出未通过真实候选结构校验",
        }
        return {
            "candidates": candidates,
            "explanation": (
                f"{explanations[degrade_reason]}，已降级为确定性规则候选。"
                f"按 {day.isoformat()}、{duration} 分钟条件查询到 {len(candidates)} 个候选；"
                "候选不代表已预约或已获授权，提交时仍需正式接口重新校验。"
            ),
            "degraded": True, "degradeReason": degrade_reason, "source": "RULE_FALLBACK",
            "generatedAt": format_time(generated), "aiElapsedMs": elapsed,
        }
