"""Runnable HTTP entry point for the contract-based reservation REST prototype.

Run from the repository root, for example:
    py -3 backend/reservation_api.py --database backend/dev.sqlite3 --seed

The original backend/app.py preview server is intentionally independent.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sqlite3
import sys
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

if __package__ in (None, ""):
    # Direct execution sets sys.path to backend/, while package imports need the
    # repository root for backend.venue_rules.
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.reservation_service import (  # noqa: E402
    ApiError,
    HttpAICaller,
    ReservationService,
    new_id,
    parse_date,
    parse_time,
    validation,
)

MAX_BODY_BYTES = 65536


def _json_request_object(raw):
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise validation("body", "请求体必须使用 UTF-8") from None
    try:
        value = json.loads(text)
    except (json.JSONDecodeError, ValueError, RecursionError):
        raise validation("body", "请求体必须是有效 JSON") from None
    if not isinstance(value, dict):
        raise validation("body", "请求体必须是 JSON 对象")
    return value


def _one(query, name, *, required=False):
    values = query.get(name)
    if values is None:
        if required:
            raise validation(name, "缺少必填查询参数")
        return None
    if len(values) != 1:
        raise validation(name, "查询参数不得重复")
    return values[0]


def _positive_query_integer(value, field, maximum=None):
    if value is None:
        return None
    if not re.fullmatch(r"[0-9]{1,9}", value):
        raise validation(field, "必须是正整数")
    number = int(value)
    if number < 1 or (maximum is not None and number > maximum):
        bound = f"且不得超过 {maximum}" if maximum is not None else ""
        raise validation(field, f"必须是正整数{bound}")
    return number


def _pagination(query):
    page = _positive_query_integer(_one(query, "page"), "page") or 1
    page_size = _positive_query_integer(_one(query, "pageSize"), "pageSize", 50) or 20
    return page, page_size


def _duration_query(value):
    if value is None or not re.fullmatch(r"-?[0-9]{1,9}", value):
        raise validation("durationMinutes", "必须是整数分钟")
    return int(value)


class ReservationHTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, address, service):
        self.service = service
        super().__init__(address, ReservationRequestHandler)


class ReservationRequestHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "CampusReservation/1.0"

    def log_request(self, code="-", size="-"):
        # Do not emit query strings, login codes, AI text, or authorization data.
        return

    def log_error(self, format, *args):
        return

    def log_message(self, format, *args):
        return

    @property
    def service(self):
        return self.server.service

    def _send(self, status, code, message, data):
        body = json.dumps(
            {"code": code, "message": message, "data": data},
            ensure_ascii=False, separators=(",", ":"),
        ).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Connection", "close")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)
        self.close_connection = True

    def _success(self, data, status=200, message="请求成功"):
        self._send(status, "OK", message, data)

    def _failure(self, error):
        context = {"requestId": new_id("req")}
        if error.details is not None:
            context["details"] = error.details
        if error.retry_after_seconds is not None:
            context["retryAfterSeconds"] = error.retry_after_seconds
        self._send(error.status, error.code, error.message, context)

    def _dispatch(self, callback):
        try:
            callback()
        except ApiError as error:
            self._failure(error)
        except sqlite3.OperationalError:
            self._failure(ApiError(
                "SERVICE_UNAVAILABLE", "数据库暂时不可用，请稍后重试", retry_after_seconds=1,
            ))
        except (BrokenPipeError, ConnectionResetError):
            self.close_connection = True
        except Exception as error:
            # Keep exception type for local diagnostics, but never expose stack,
            # SQL, request data or secrets to the HTTP client.
            request_id = new_id("req")
            print(f"reservation API internal error requestId={request_id} type={type(error).__name__}", file=sys.stderr)
            self._send(500, "INTERNAL_ERROR", "服务器内部错误", {"requestId": request_id})

    def _body(self):
        content_type = self.headers.get("Content-Type", "").split(";", 1)[0].strip().lower()
        if content_type != "application/json":
            raise validation("Content-Type", "必须为 application/json; charset=utf-8")
        length = self.headers.get("Content-Length")
        if length is None or not re.fullmatch(r"[0-9]{1,9}", length):
            raise validation("Content-Length", "必须提供有效请求体长度")
        size = int(length)
        if size <= 0 or size > MAX_BODY_BYTES:
            raise validation("body", f"请求体大小须为 1—{MAX_BODY_BYTES} 字节")
        return _json_request_object(self.rfile.read(size))

    def _user(self):
        return self.service.authenticate(self.headers.get("Authorization"))

    @staticmethod
    def _path_id(value):
        try:
            decoded = urllib.parse.unquote(value, errors="strict")
        except UnicodeDecodeError:
            raise validation("id", "路径 ID 编码无效") from None
        if not decoded or len(decoded) > 100 or "/" in decoded:
            raise validation("id", "路径 ID 无效")
        return decoded

    def _query(self):
        try:
            return urllib.parse.parse_qs(
                urllib.parse.urlsplit(self.path).query,
                keep_blank_values=True, max_num_fields=50,
            )
        except ValueError:
            raise validation("query", "查询参数过多或格式无效") from None

    def do_GET(self):
        self._dispatch(self._get)

    def _get(self):
        path = urllib.parse.urlsplit(self.path).path
        query = self._query()
        user = self._user()
        if path == "/api/venues":
            keyword = _one(query, "keyword")
            if keyword is not None:
                keyword = keyword.strip()
                if len(keyword) > 50:
                    raise validation("keyword", "最长 50 字符")
                keyword = keyword or None
            open_only = _one(query, "openOnly")
            if open_only not in (None, "true", "false"):
                raise validation("openOnly", "只能是 true 或 false")
            page, page_size = _pagination(query)
            self._success(self.service.list_venues(
                user, keyword=keyword, open_only=open_only == "true",
                page=page, page_size=page_size,
            ))
            return
        match = re.fullmatch(r"/api/venues/([^/]+)/slots", path)
        if match:
            venue_id = self._path_id(match.group(1))
            day = parse_date(_one(query, "date", required=True))
            duration = _duration_query(_one(query, "durationMinutes", required=True))
            self._success(self.service.get_slots(user, venue_id, day, duration))
            return
        if path == "/api/reservations":
            if any(key in query for key in ("userId", "studentId")):
                raise validation("mine", "本人列表不接受 userId/studentId 切换数据范围")
            if _one(query, "mine", required=True) != "1":
                raise validation("mine", "只能为字面量 1")
            status = _one(query, "status")
            if status is not None:
                from backend.reservation_service import RESERVATION_STATUSES
                if status not in RESERVATION_STATUSES:
                    raise validation("status", "不是有效预约状态")
            from_value = _one(query, "from")
            to_value = _one(query, "to")
            from_at = parse_time(from_value, "from") if from_value is not None else None
            to_at = parse_time(to_value, "to") if to_value is not None else None
            if from_at and to_at and from_at >= to_at:
                raise ApiError("INVALID_TIME_RANGE", "from 必须早于 to")
            page, page_size = _pagination(query)
            self._success(self.service.list_reservations(
                user, status=status, from_at=from_at, to_at=to_at,
                page=page, page_size=page_size,
            ))
            return
        if path == "/api/statistics/me":
            if query:
                raise validation("query", "本人统计接口不接受查询参数")
            self._success(self.service.get_statistics(user))
            return
        if path == "/api/credit/me":
            if any(key in query for key in ("userId", "studentId")):
                raise validation("query", "本人信用接口不接受 userId/studentId")
            self._success(self.service.get_credit(user))
            return
        raise validation("path", "接口路径或方法不支持")

    def do_POST(self):
        self._dispatch(self._post)

    def _post(self):
        path = urllib.parse.urlsplit(self.path).path
        if path == "/api/auth/login":
            self._success(self.service.login(self._body()), message="登录成功")
            return
        user = self._user()
        if path == "/api/reservations":
            self._success(self.service.create_reservation(user, self._body()), status=201, message="预约创建成功")
            return
        match = re.fullmatch(r"/api/admin/reservations/([^/]+)/approve", path)
        if match:
            reservation_id = self._path_id(match.group(1))
            self._success(self.service.review_reservation(
                user, reservation_id, "APPROVE", self._body(),
            ), message="审批通过")
            return
        match = re.fullmatch(r"/api/admin/reservations/([^/]+)/reject", path)
        if match:
            reservation_id = self._path_id(match.group(1))
            self._success(self.service.review_reservation(
                user, reservation_id, "REJECT", self._body(),
            ), message="已驳回预约")
            return
        match = re.fullmatch(r"/api/admin/reservations/([^/]+)/check-in-qr", path)
        if match:
            reservation_id = self._path_id(match.group(1))
            self._success(self.service.issue_checkin_qr(
                user, reservation_id, self._body(),
            ), message="签到二维码签发成功")
            return
        match = re.fullmatch(r"/api/reservations/([^/]+)/cancel", path)
        if match:
            reservation_id = self._path_id(match.group(1))
            self._success(self.service.cancel_reservation(user, reservation_id, self._body()), message="取消成功")
            return
        match = re.fullmatch(r"/api/reservations/([^/]+)/check-in", path)
        if match:
            reservation_id = self._path_id(match.group(1))
            self._success(self.service.check_in(user, reservation_id, self._body()), message="签到成功")
            return
        match = re.fullmatch(r"/api/reservations/([^/]+)/appeals", path)
        if match:
            reservation_id = self._path_id(match.group(1))
            self._success(self.service.create_appeal(user, reservation_id, self._body()), status=201, message="申诉提交成功")
            return
        if path == "/api/ai/slot-query":
            self._success(self.service.ai_slot_query(user, self._body()), message="候选查询成功")
            return
        raise validation("path", "接口路径或方法不支持")

    def _unsupported_method(self):
        self._dispatch(lambda: (_ for _ in ()).throw(validation("method", "接口路径或方法不支持")))

    do_PUT = _unsupported_method
    do_PATCH = _unsupported_method
    do_DELETE = _unsupported_method
    do_OPTIONS = _unsupported_method
    do_HEAD = _unsupported_method


def make_server(service, bind="127.0.0.1", port=0):
    return ReservationHTTPServer((bind, port), service)


def service_from_environment(database_path, *, clock=None):
    ai_url = os.environ.get("AI_SERVICE_URL")
    ai_caller = HttpAICaller(ai_url, os.environ.get("AI_SERVICE_API_KEY")) if ai_url else None
    try:
        token_ttl = int(os.environ.get("RESERVATION_TOKEN_TTL_SECONDS", "7200"))
    except ValueError:
        raise ValueError("RESERVATION_TOKEN_TTL_SECONDS 必须是正整数") from None
    return ReservationService(
        database_path,
        clock=clock,
        token_ttl_seconds=token_ttl,
        allow_dev_login=os.environ.get("RESERVATION_ALLOW_DEV_LOGIN") == "1",
        wechat_appid=os.environ.get("WECHAT_APPID"),
        wechat_appsecret=os.environ.get("WECHAT_APPSECRET"),
        qr_secret=os.environ.get("QR_HMAC_SECRET"),
        idempotency_secret=os.environ.get("IDEMPOTENCY_HMAC_SECRET"),
        ai_caller=ai_caller,
    )


def main(argv=None):
    parser = argparse.ArgumentParser(description="校园共享空间预约 REST 后端原型（SQLite/标准库）")
    parser.add_argument("--bind", default="127.0.0.1", help="监听地址，默认仅 127.0.0.1")
    parser.add_argument("--port", type=int, default=8001, help="监听端口，默认 8001")
    parser.add_argument(
        "--database", default=os.environ.get("RESERVATION_DATABASE", "backend/reservation.sqlite3"),
        help="SQLite 数据库路径，也可用 RESERVATION_DATABASE 配置",
    )
    parser.add_argument("--seed", action="store_true", help="显式写入本地开发种子；不会自动开启开发登录")
    args = parser.parse_args(argv)
    if not 0 <= args.port <= 65535:
        parser.error("--port 必须在 0—65535 之间")
    if (os.environ.get("RESERVATION_ALLOW_DEV_LOGIN") == "1"
            and args.bind not in ("127.0.0.1", "::1", "localhost")):
        parser.error("开发登录仅允许绑定本机回环地址")
    service = service_from_environment(args.database)
    if args.seed:
        service.seed_development_data()
    server = make_server(service, args.bind, args.port)
    host, port = server.server_address[:2]
    print(f"Reservation REST API: http://{host}:{port}", flush=True)
    print(f"SQLite: {Path(args.database).resolve()}", flush=True)
    if service.allow_dev_login and not (service.wechat_appid or service.wechat_appsecret):
        print("本地开发登录已显式开启；生产环境必须关闭并使用真实微信 code2session。", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
