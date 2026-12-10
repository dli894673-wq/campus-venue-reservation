"""Real-HTTP integration tests for the reservation REST prototype.

All databases are temporary, all business time is injected, and QR HMAC keys are
generated randomly at test runtime rather than committed to the repository.
"""
from __future__ import annotations

import hashlib
import hmac
import http.client
import json
import secrets
import threading
import time
import unittest
import urllib.error
import urllib.parse
import urllib.request
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from tempfile import TemporaryDirectory

from backend.reservation_api import make_server
from backend.reservation_service import HttpAICaller, SHANGHAI, ReservationService, format_time


class MutableClock:
    def __init__(self, value):
        self.value = value
        self.lock = threading.Lock()

    def __call__(self):
        with self.lock:
            return self.value

    def set(self, value):
        with self.lock:
            self.value = value


class ReservationAPIIntegrationTest(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = TemporaryDirectory()
        self.database_path = f"{self.temporary_directory.name}/reservation-test.sqlite3"
        self.clock = MutableClock(datetime(2026, 11, 22, 8, 0, tzinfo=SHANGHAI))
        # Runtime entropy only: no test HMAC key is persisted in source or on disk.
        self.qr_secret = secrets.token_urlsafe(48)
        self.service = ReservationService(
            self.database_path,
            clock=self.clock,
            token_ttl_seconds=365 * 24 * 3600,
            allow_dev_login=True,
            qr_secret=self.qr_secret,
            idempotency_secret=secrets.token_urlsafe(48),
            database_timeout=10,
        )
        self.service.seed_development_data()
        self.server = make_server(self.service, "127.0.0.1", 0)
        self.server_thread = threading.Thread(
            target=lambda: self.server.serve_forever(poll_interval=0.01), daemon=True,
        )
        self.server_thread.start()
        host, port = self.server.server_address[:2]
        self.base_url = f"http://{host}:{port}"
        self.student = self.login("dev:dev-student")
        self.peer = self.login("dev:dev-peer")
        self.token = self.student["accessToken"]
        self.day = datetime(2026, 11, 23, tzinfo=SHANGHAI)

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.server_thread.join(timeout=2)
        self.temporary_directory.cleanup()

    def api(self, method, path, body=None, *, token="DEFAULT", timeout=10):
        headers = {"Accept": "application/json"}
        data = None
        if method != "GET":
            data = json.dumps(body if body is not None else {}, ensure_ascii=False).encode("utf-8")
            headers["Content-Type"] = "application/json; charset=utf-8"
        if token == "DEFAULT":
            token = self.token
        if token:
            headers["Authorization"] = f"Bearer {token}"
        request = urllib.request.Request(
            self.base_url + path, data=data, headers=headers, method=method,
        )
        try:
            response = urllib.request.urlopen(request, timeout=timeout)
        except urllib.error.HTTPError as error:
            response = error
        with response:
            raw = response.read()
            status = response.status
        payload = json.loads(raw.decode("utf-8"))
        self.assertEqual({"code", "message", "data"}, set(payload))
        self.assertIsInstance(payload["message"], str)
        if 200 <= status < 300:
            self.assertEqual("OK", payload["code"])
        else:
            self.assertNotEqual("OK", payload["code"])
            self.assertIn("requestId", payload["data"])
        return status, payload

    def login(self, code):
        status, response = self.api("POST", "/api/auth/login", {"code": code}, token=None)
        self.assertEqual(200, status)
        return response["data"]

    def assert_error(self, expected_status, expected_code, response):
        status, payload = response
        self.assertEqual(expected_status, status, payload)
        self.assertEqual(expected_code, payload["code"], payload)
        self.assertIsInstance(payload["data"]["requestId"], str)

    def booking_body(self, start=None, end=None, **overrides):
        start = start or self.day.replace(hour=9)
        end = end or start + timedelta(hours=1)
        body = {
            "venueId": "ven_dev_room",
            "startAt": format_time(start),
            "endAt": format_time(end),
            "purpose": "小组研讨",
            "attendeeCount": 2,
            "contactPhone": "13800138000",
            "clientRequestId": str(uuid.uuid4()),
        }
        body.update(overrides)
        return body

    def create_booking(self, start=None, end=None, *, token="DEFAULT", **overrides):
        response = self.api(
            "POST", "/api/reservations", self.booking_body(start, end, **overrides),
            token=token,
        )
        self.assertEqual(201, response[0], response[1])
        return response[1]["data"]

    def approve(self, reservation):
        """Prepare an APPROVED fixture; no public approval endpoint is invented."""
        with self.service.write_transaction() as connection:
            changed = connection.execute("""
                UPDATE reservations SET status = 'APPROVED', approved_at = ?,
                    updated_at = ?, version = version + 1
                WHERE id = ? AND status = 'PENDING'
            """, (format_time(self.clock()), format_time(self.clock()), reservation["id"]))
            self.assertEqual(1, changed.rowcount)

    def qr(self, reservation, user=None, ttl_seconds=300):
        user = user or self.student
        return self.service.qr_codec.issue(reservation, user["user"]["id"], self.clock(), ttl_seconds)

    def test_login_issues_opaque_hashed_token_and_dev_mode_is_explicit(self):
        self.assertEqual("Bearer", self.student["tokenType"])
        self.assertEqual(365 * 24 * 3600, self.student["expiresIn"])
        self.assertTrue(self.student["expiresAt"].endswith("+08:00"))
        self.assertEqual("STUDENT", self.student["user"]["role"])
        self.assertNotIn("openid", json.dumps(self.student))
        self.assertGreaterEqual(len(self.student["accessToken"]), 32)
        with self.service.read_connection() as connection:
            stored = connection.execute("SELECT token_hash FROM access_tokens").fetchall()
            raw_tokens = [self.student["accessToken"], self.peer["accessToken"]]
            self.assertTrue(all(row["token_hash"] not in raw_tokens for row in stored))
            self.assertTrue(all(len(row["token_hash"]) == 64 for row in stored))
        self.assert_error(401, "UNAUTHORIZED", self.api(
            "POST", "/api/auth/login", {"code": "dev:not-a-user"}, token=None,
        ))
        self.service.allow_dev_login = False
        self.assert_error(503, "SERVICE_UNAVAILABLE", self.api(
            "POST", "/api/auth/login", {"code": "dev:dev-student"}, token=None,
        ))
        self.service.allow_dev_login = True
        self.service.wechat_appid = "incomplete-configuration"
        self.assert_error(503, "SERVICE_UNAVAILABLE", self.api(
            "POST", "/api/auth/login", {"code": "dev:dev-student"}, token=None,
        ))
        self.service.wechat_appid = None

    def test_authentication_rejects_missing_invalid_and_expired_tokens(self):
        self.assert_error(401, "UNAUTHORIZED", self.api("GET", "/api/venues", token=None))
        self.assert_error(401, "UNAUTHORIZED", self.api("GET", "/api/venues", token="not-valid"))
        self.clock.set(self.clock() + timedelta(days=366))
        self.assert_error(401, "TOKEN_EXPIRED", self.api("GET", "/api/venues"))

    def test_venue_list_filters_pagination_and_validation(self):
        status, response = self.api("GET", "/api/venues")
        self.assertEqual(200, status)
        data = response["data"]
        self.assertEqual(2, data["total"])
        self.assertEqual(20, data["pageSize"])
        venue = data["items"][0]
        self.assertEqual(30, venue["granularityMinutes"])
        self.assertEqual(30, venue["minDurationMinutes"])
        self.assertEqual(120, venue["maxDurationMinutes"])
        self.assertTrue(venue["requiresApproval"])
        status, response = self.api("GET", "/api/venues?keyword=" + urllib.parse.quote("实验"))
        self.assertEqual(1, response["data"]["total"])
        status, response = self.api("GET", "/api/venues?page=1&pageSize=1&openOnly=true")
        self.assertEqual(1, len(response["data"]["items"]))
        self.assert_error(400, "VALIDATION_ERROR", self.api("GET", "/api/venues?pageSize=51"))
        self.assert_error(400, "VALIDATION_ERROR", self.api("GET", "/api/venues?openOnly=1"))

    def test_slots_show_half_open_occupancy_maintenance_and_no_private_details(self):
        reservation = self.create_booking()
        query = "date=2026-11-23&durationMinutes=60"
        status, response = self.api("GET", f"/api/venues/ven_dev_room/slots?{query}")
        self.assertEqual(200, status)
        data = response["data"]
        self.assertEqual("Asia/Shanghai", data["timeZone"])
        self.assertEqual("2026-11-23", data["date"])
        by_start = {item["startAt"]: item for item in data["items"]}
        self.assertEqual("OCCUPIED", by_start[format_time(self.day.replace(hour=9))]["status"])
        self.assertEqual("OCCUPIED", by_start[format_time(self.day.replace(hour=8, minute=30))]["status"])
        self.assertEqual("AVAILABLE", by_start[format_time(self.day.replace(hour=10))]["status"])
        self.assertEqual("MAINTENANCE", by_start[format_time(self.day.replace(hour=13))]["status"])
        self.assertEqual("MAINTENANCE", by_start[format_time(self.day.replace(hour=12, minute=30))]["status"])
        serialized = json.dumps(data, ensure_ascii=False)
        self.assertNotIn(reservation["purpose"], serialized)
        self.assertNotIn("13800138000", serialized)
        self.assertNotIn("contactPhone", serialized)
        old_items = [item for item in data["items"] if item["startAt"].startswith("2026-11-22")]
        self.assertEqual([], old_items)
        self.assert_error(400, "INVALID_GRANULARITY", self.api(
            "GET", "/api/venues/ven_dev_room/slots?date=2026-11-23&durationMinutes=20",
        ))
        self.assert_error(400, "DURATION_TOO_LONG", self.api(
            "GET", "/api/venues/ven_dev_room/slots?date=2026-11-23&durationMinutes=150",
        ))
        self.assert_error(404, "VENUE_NOT_FOUND", self.api(
            "GET", "/api/venues/not-found/slots?date=2026-11-23&durationMinutes=60",
        ))

    def test_create_returns_full_pending_reservation_and_masks_phone(self):
        reservation = self.create_booking()
        self.assertEqual("PENDING", reservation["status"])
        self.assertEqual("Asia/Shanghai", reservation["timeZone"])
        self.assertEqual("138****8000", reservation["contactPhoneMasked"])
        self.assertEqual(1, reservation["version"])
        self.assertTrue(reservation["startAt"].endswith("+08:00"))
        self.assertNotIn("13800138000", json.dumps(reservation))
        with self.service.read_connection() as connection:
            row = connection.execute(
                "SELECT contact_phone_masked FROM reservations WHERE id = ?", (reservation["id"],),
            ).fetchone()
            self.assertEqual("138****8000", row[0])
            occupancy = connection.execute(
                "SELECT COUNT(*) FROM occupancy_slots WHERE reservation_id = ?", (reservation["id"],),
            ).fetchone()[0]
            self.assertEqual(2, occupancy)

    def test_idempotency_digest_is_keyed_and_does_not_expose_phone_by_bruteforce(self):
        reservation = self.create_booking(clientRequestId="hmac-phone-privacy-fixture")
        with self.service.read_connection() as connection:
            row = connection.execute(
                "SELECT * FROM reservations WHERE id = ?", (reservation["id"],),
            ).fetchone()
        normalized = {
            "venueId": row["venue_id"], "startAt": row["start_at"], "endAt": row["end_at"],
            "purpose": row["purpose"], "attendeeCount": row["attendee_count"],
            "contactPhone": "13800138000", "clientRequestId": row["client_request_id"],
        }
        serialized = json.dumps(
            normalized, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
        ).encode("utf-8")
        unkeyed = hashlib.sha256(serialized).hexdigest()
        keyed = hmac.new(self.service.idempotency_secret, serialized, hashlib.sha256).hexdigest()
        self.assertNotEqual(unkeyed, row["request_hash"])
        self.assertEqual(keyed, row["request_hash"])

    def test_create_enforces_offset_time_granularity_duration_and_window(self):
        cases = []
        body = self.booking_body()
        body["startAt"] = "2026-11-23T09:00:00"
        cases.append(("INVALID_TIME_RANGE", body))
        body = self.booking_body(startAt="2026-11-23T01:00:00+00:00", endAt="2026-11-23T02:00:00+00:00")
        cases.append(("INVALID_TIME_RANGE", body))
        cases.append(("INVALID_TIME_RANGE", self.booking_body(
            start=self.day.replace(hour=10), end=self.day.replace(hour=10),
        )))
        cases.append(("CROSS_DAY_DISABLED", self.booking_body(
            start=self.day.replace(hour=21, minute=30),
            end=self.day.replace(hour=23, minute=30) + timedelta(hours=1),
        )))
        cases.append(("INVALID_GRANULARITY", self.booking_body(
            start=self.day.replace(hour=9, minute=15), end=self.day.replace(hour=10, minute=15),
        )))
        cases.append(("DURATION_TOO_LONG", self.booking_body(
            start=self.day.replace(hour=8), end=self.day.replace(hour=10, minute=30),
        )))
        cases.append(("OUTSIDE_OPENING_HOURS", self.booking_body(
            start=self.day.replace(hour=7, minute=30), end=self.day.replace(hour=8, minute=30),
        )))
        cases.append(("START_TIME_PASSED", self.booking_body(
            start=self.clock(), end=self.clock() + timedelta(hours=1),
        )))
        cases.append(("BOOKING_WINDOW_EXCEEDED", self.booking_body(
            start=self.clock() + timedelta(days=7, minutes=30),
            end=self.clock() + timedelta(days=7, minutes=90),
        )))
        for expected, body in cases:
            with self.subTest(expected=expected):
                self.assert_error(400, expected, self.api("POST", "/api/reservations", body))
        boundary = self.clock() + timedelta(days=7)
        reservation = self.create_booking(start=boundary, end=boundary + timedelta(hours=1))
        self.assertEqual(format_time(boundary), reservation["startAt"])

    def test_create_enforces_capacity_maintenance_and_closed_venue(self):
        self.assert_error(400, "CAPACITY_EXCEEDED", self.api(
            "POST", "/api/reservations", self.booking_body(attendeeCount=9),
        ))
        self.assert_error(400, "CAPACITY_EXCEEDED", self.api(
            "POST", "/api/reservations", self.booking_body(attendeeCount=0),
        ))
        self.assert_error(409, "MAINTENANCE_CONFLICT", self.api(
            "POST", "/api/reservations", self.booking_body(
                start=self.day.replace(hour=13), end=self.day.replace(hour=14),
            ),
        ))
        with self.service.write_transaction() as connection:
            connection.execute("UPDATE venues SET status = 'CLOSED' WHERE id = 'ven_dev_room'")
        self.assert_error(409, "VENUE_CLOSED", self.api(
            "POST", "/api/reservations", self.booking_body(),
        ))

    def test_adjacent_creation_succeeds_and_real_overlap_conflicts(self):
        first = self.create_booking()
        adjacent = self.create_booking(
            start=self.day.replace(hour=10), end=self.day.replace(hour=11),
        )
        self.assertNotEqual(first["id"], adjacent["id"])
        self.assert_error(409, "SLOT_CONFLICT", self.api(
            "POST", "/api/reservations", self.booking_body(
                start=self.day.replace(hour=9, minute=30),
                end=self.day.replace(hour=10, minute=30),
            ),
        ))
        with self.service.read_connection() as connection:
            self.assertEqual(2, connection.execute("SELECT COUNT(*) FROM reservations").fetchone()[0])
            self.assertEqual(4, connection.execute("SELECT COUNT(*) FROM occupancy_slots").fetchone()[0])

    def test_idempotent_retry_and_key_reuse(self):
        body = self.booking_body()
        first = self.api("POST", "/api/reservations", body)
        retry = self.api("POST", "/api/reservations", body)
        self.assertEqual(201, first[0])
        self.assertEqual(201, retry[0])
        self.assertEqual(first[1]["data"]["id"], retry[1]["data"]["id"])
        changed = dict(body, purpose="不同用途")
        self.assert_error(409, "IDEMPOTENCY_KEY_REUSED", self.api(
            "POST", "/api/reservations", changed,
        ))
        with self.service.read_connection() as connection:
            self.assertEqual(1, connection.execute("SELECT COUNT(*) FROM reservations").fetchone()[0])

    def test_mine_is_mandatory_and_owner_data_is_isolated(self):
        own = self.create_booking()
        other = self.create_booking(
            start=self.day.replace(hour=11), end=self.day.replace(hour=12),
            token=self.peer["accessToken"],
        )
        own_list = self.api("GET", "/api/reservations?mine=1")[1]["data"]
        self.assertEqual([own["id"]], [item["id"] for item in own_list["items"]])
        peer_list = self.api(
            "GET", "/api/reservations?mine=1", token=self.peer["accessToken"],
        )[1]["data"]
        self.assertEqual([other["id"]], [item["id"] for item in peer_list["items"]])
        self.assert_error(400, "VALIDATION_ERROR", self.api("GET", "/api/reservations"))
        self.assert_error(400, "VALIDATION_ERROR", self.api("GET", "/api/reservations?mine=0"))
        self.assert_error(400, "VALIDATION_ERROR", self.api(
            "GET", "/api/reservations?mine=1&userId=usr_dev_peer",
        ))
        self.assert_error(403, "FORBIDDEN", self.api(
            "POST", f"/api/reservations/{own['id']}/cancel", {"reason": "越权"},
            token=self.peer["accessToken"],
        ))
        self.assert_error(404, "RESERVATION_NOT_FOUND", self.api(
            "POST", "/api/reservations/res_not_found/cancel", {"reason": "不存在"},
        ))
        filtered = self.api("GET", "/api/reservations?mine=1&status=CANCELLED")[1]["data"]
        self.assertEqual(0, filtered["total"])

    def test_cancel_releases_occupancy_and_enforces_time_and_state(self):
        reservation = self.create_booking()
        cancelled = self.api(
            "POST", f"/api/reservations/{reservation['id']}/cancel", {"reason": "计划调整"},
        )
        self.assertEqual(200, cancelled[0])
        self.assertEqual("CANCELLED", cancelled[1]["data"]["status"])
        self.assertEqual("计划调整", cancelled[1]["data"]["cancelReason"])
        replacement = self.create_booking()
        self.assertNotEqual(reservation["id"], replacement["id"])
        self.assert_error(409, "INVALID_STATE_TRANSITION", self.api(
            "POST", f"/api/reservations/{reservation['id']}/cancel", {"reason": "重复取消"},
        ))
        started = self.create_booking(
            start=self.day.replace(hour=14), end=self.day.replace(hour=15),
        )
        self.clock.set(self.day.replace(hour=14))
        self.assert_error(409, "CANCEL_NOT_ALLOWED", self.api(
            "POST", f"/api/reservations/{started['id']}/cancel", {"reason": "太晚"},
        ))

    def test_complete_http_flow_with_admin_approval_qr_checkin_and_statistics(self):
        admin = self.login("dev:dev-venue-admin")
        self.assertEqual("VENUE_ADMIN", admin["user"]["role"])
        reservation = self.create_booking()
        self.assert_error(403, "FORBIDDEN", self.api(
            "POST", f"/api/admin/reservations/{reservation['id']}/approve", {},
        ))
        approved = self.api(
            "POST", f"/api/admin/reservations/{reservation['id']}/approve", {},
            token=admin["accessToken"],
        )[1]["data"]
        self.assertEqual("APPROVED", approved["status"])
        self.assertIsNotNone(approved["approvedAt"])
        self.assertEqual(2, approved["version"])
        self.assert_error(409, "CHECKIN_NOT_OPEN", self.api(
            "POST", f"/api/admin/reservations/{reservation['id']}/check-in-qr", {},
            token=admin["accessToken"],
        ))
        self.clock.set(self.day.replace(hour=8, minute=45))
        self.assert_error(403, "FORBIDDEN", self.api(
            "POST", f"/api/admin/reservations/{reservation['id']}/check-in-qr", {},
        ))
        qr = self.api(
            "POST", f"/api/admin/reservations/{reservation['id']}/check-in-qr", {},
            token=admin["accessToken"],
        )[1]["data"]
        self.assertEqual(reservation["id"], qr["reservationId"])
        self.assertEqual(
            format_time(self.day.replace(hour=8, minute=50)), qr["expiresAt"],
        )
        checked_in = self.api("POST", f"/api/reservations/{reservation['id']}/check-in", {
            "qrPayload": qr["qrPayload"],
        })[1]["data"]
        self.assertEqual("CHECKED_IN", checked_in["status"])
        self.assert_error(409, "INVALID_STATE_TRANSITION", self.api(
            "POST", f"/api/reservations/{reservation['id']}/check-in",
            {"qrPayload": qr["qrPayload"]},
        ))
        self.clock.set(self.day.replace(hour=10))
        statistics = self.api("GET", "/api/statistics/me")[1]["data"]
        self.assertEqual(1, statistics["byStatus"]["COMPLETED"])
        self.assertEqual(60, statistics["completedMinutes"])
        self.assertEqual(0, statistics["activeReservations"])
        self.assertEqual(100, statistics["creditScore"])

    def test_admin_rejection_releases_occupancy_and_cannot_be_repeated(self):
        admin = self.login("dev:dev-venue-admin")
        reservation = self.create_booking(
            start=self.day.replace(hour=11), end=self.day.replace(hour=12),
        )
        rejected = self.api(
            "POST", f"/api/admin/reservations/{reservation['id']}/reject",
            {"reason": "场地临时另有安排"}, token=admin["accessToken"],
        )[1]["data"]
        self.assertEqual("REJECTED", rejected["status"])
        self.assertIsNotNone(rejected["rejectedAt"])
        self.assertEqual(2, rejected["version"])
        with self.service.read_connection() as connection:
            self.assertEqual(0, connection.execute(
                "SELECT COUNT(*) FROM occupancy_slots WHERE reservation_id = ?",
                (reservation["id"],),
            ).fetchone()[0])
            audit = connection.execute(
                "SELECT details_json FROM audit_logs WHERE reservation_id = ? AND action = 'RESERVATION_REJECTED'",
                (reservation["id"],),
            ).fetchone()
            self.assertIn("场地临时另有安排", audit["details_json"])
        self.create_booking(start=self.day.replace(hour=11), end=self.day.replace(hour=12))
        self.assert_error(409, "INVALID_STATE_TRANSITION", self.api(
            "POST", f"/api/admin/reservations/{reservation['id']}/reject",
            {"reason": "重复驳回"}, token=admin["accessToken"],
        ))

    def test_check_in_window_qr_identity_duplicate_and_occupancy(self):
        reservation = self.create_booking(start=self.day.replace(hour=9), end=self.day.replace(hour=9, minute=30))
        self.approve(reservation)
        self.clock.set(self.day.replace(hour=8, minute=44))
        self.assert_error(409, "CHECKIN_NOT_OPEN", self.api(
            "POST", f"/api/reservations/{reservation['id']}/check-in", {"qrPayload": self.qr(reservation)},
        ))
        self.clock.set(self.day.replace(hour=8, minute=45))
        checked = self.api(
            "POST", f"/api/reservations/{reservation['id']}/check-in", {"qrPayload": self.qr(reservation)},
        )
        self.assertEqual(200, checked[0], checked[1])
        self.assertEqual("CHECKED_IN", checked[1]["data"]["status"])
        self.assertEqual(format_time(self.clock()), checked[1]["data"]["checkInAt"])
        self.assert_error(409, "INVALID_STATE_TRANSITION", self.api(
            "POST", f"/api/reservations/{reservation['id']}/check-in", {"qrPayload": self.qr(reservation)},
        ))
        self.assert_error(409, "SLOT_CONFLICT", self.api(
            "POST", "/api/reservations", self.booking_body(
                start=self.day.replace(hour=9), end=self.day.replace(hour=9, minute=30),
            ),
        ))
        other = self.create_booking(
            start=self.day.replace(hour=10), end=self.day.replace(hour=10, minute=30),
        )
        self.approve(other)
        self.clock.set(self.day.replace(hour=9, minute=45))
        wrong_identity = self.qr(other, user=self.peer)
        self.assert_error(403, "FORBIDDEN", self.api(
            "POST", f"/api/reservations/{other['id']}/check-in", {"qrPayload": wrong_identity},
        ))
        expired = self.qr(other, ttl_seconds=-1)
        self.assert_error(400, "QR_INVALID", self.api(
            "POST", f"/api/reservations/{other['id']}/check-in", {"qrPayload": expired},
        ))
        self.assert_error(400, "QR_INVALID", self.api(
            "POST", f"/api/reservations/{other['id']}/check-in", {"qrPayload": "unsigned.payload"},
        ))

    def test_late_check_in_becomes_no_show_and_releases_without_double_charge(self):
        reservation = self.create_booking()
        self.approve(reservation)
        self.clock.set(self.day.replace(hour=9, minute=15))
        self.assert_error(409, "CHECKIN_EXPIRED", self.api(
            "POST", f"/api/reservations/{reservation['id']}/check-in", {"qrPayload": self.qr(reservation)},
        ))
        credit = self.api("GET", "/api/credit/me")[1]["data"]
        self.assertEqual(90, credit["score"])
        self.assertEqual(1, credit["rollingNoShow"]["count"])
        self.assertEqual(-10, credit["recentChanges"][0]["delta"])
        listed = self.api("GET", "/api/reservations?mine=1")[1]["data"]["items"][0]
        self.assertEqual("NO_SHOW", listed["status"])
        self.assertEqual(format_time(self.day.replace(hour=9, minute=15)), listed["noShowAt"])
        self.assertEqual(90, self.api("GET", "/api/credit/me")[1]["data"]["score"])
        with self.service.read_connection() as connection:
            self.assertEqual(0, connection.execute(
                "SELECT COUNT(*) FROM occupancy_slots WHERE reservation_id = ?", (reservation["id"],),
            ).fetchone()[0])
            self.assertEqual(1, connection.execute(
                "SELECT COUNT(*) FROM credit_changes WHERE reservation_id = ? AND reason = 'NO_SHOW'",
                (reservation["id"],),
            ).fetchone()[0])

    def test_no_show_appeal_is_single_pending_and_does_not_reverse_credit(self):
        first = self.create_booking()
        second = self.create_booking(start=self.day.replace(hour=11), end=self.day.replace(hour=12))
        self.approve(first)
        self.approve(second)
        self.clock.set(self.day.replace(hour=9, minute=15))
        self.api("GET", "/api/reservations?mine=1")
        appeal = self.api(
            "POST", f"/api/reservations/{first['id']}/appeals",
            {"reason": "已按时到场，现场扫码设备故障", "evidenceMediaIds": []},
        )
        self.assertEqual(201, appeal[0], appeal[1])
        self.assertEqual("PENDING", appeal[1]["data"]["status"])
        self.assertIsNone(appeal[1]["data"]["reviewedAt"])
        self.assertEqual(90, self.api("GET", "/api/credit/me")[1]["data"]["score"])
        reservation = self.api("GET", "/api/reservations?mine=1&status=NO_SHOW")[1]["data"]["items"][0]
        self.assertEqual("NO_SHOW", reservation["status"])
        self.assert_error(409, "APPEAL_ALREADY_EXISTS", self.api(
            "POST", f"/api/reservations/{first['id']}/appeals", {"reason": "重复申诉"},
        ))
        self.clock.set(self.day.replace(hour=12, minute=15))
        self.api("GET", "/api/reservations?mine=1")
        self.assert_error(400, "VALIDATION_ERROR", self.api(
            "POST", f"/api/reservations/{second['id']}/appeals",
            {"reason": "伪造外部证据", "evidenceMediaIds": ["https://example.invalid/a"]},
        ))
        self.clock.set(self.day.replace(hour=12, minute=15) + timedelta(hours=48))
        self.assert_error(409, "APPEAL_WINDOW_EXPIRED", self.api(
            "POST", f"/api/reservations/{second['id']}/appeals", {"reason": "超过窗口"},
        ))

    def test_third_no_show_suspends_booking_and_existing_records_remain(self):
        reservations = [
            self.create_booking(start=self.day.replace(hour=hour), end=self.day.replace(hour=hour + 1))
            for hour in (8, 9, 10)
        ]
        existing = self.create_booking(start=self.day.replace(hour=12), end=self.day.replace(hour=13))
        for reservation in reservations:
            self.approve(reservation)
        self.clock.set(self.day.replace(hour=10, minute=15))
        credit = self.api("GET", "/api/credit/me")[1]["data"]
        self.assertEqual(70, credit["score"])
        self.assertEqual(3, credit["rollingNoShow"]["count"])
        self.assertTrue(credit["suspension"]["active"])
        self.assertEqual(
            format_time(self.day.replace(hour=10, minute=15) + timedelta(days=7)),
            credit["suspension"]["suspendedUntil"],
        )
        self.assert_error(403, "BOOKING_SUSPENDED", self.api(
            "POST", "/api/reservations", self.booking_body(
                start=self.day.replace(hour=14), end=self.day.replace(hour=15),
            ),
        ))
        statuses = {item["id"]: item["status"] for item in self.api(
            "GET", "/api/reservations?mine=1",
        )[1]["data"]["items"]}
        self.assertEqual("PENDING", statuses[existing["id"]])
        appeal = self.api(
            "POST", f"/api/reservations/{reservations[-1]['id']}/appeals", {"reason": "申请复核"},
        )
        self.assertEqual(201, appeal[0])
        after_appeal = self.api("GET", "/api/credit/me")[1]["data"]
        self.assertEqual(70, after_appeal["score"])
        self.assertTrue(after_appeal["suspension"]["active"])

    def test_checked_in_completion_adds_one_credit_once(self):
        missed = self.create_booking()
        completed = self.create_booking(start=self.day.replace(hour=10), end=self.day.replace(hour=11))
        self.approve(missed)
        self.approve(completed)
        self.clock.set(self.day.replace(hour=9, minute=15))
        self.api("GET", "/api/credit/me")
        self.clock.set(self.day.replace(hour=9, minute=45))
        checked = self.api(
            "POST", f"/api/reservations/{completed['id']}/check-in", {"qrPayload": self.qr(completed)},
        )
        self.assertEqual(200, checked[0])
        self.clock.set(self.day.replace(hour=11))
        credit = self.api("GET", "/api/credit/me")[1]["data"]
        self.assertEqual(91, credit["score"])
        reasons = [change["reason"] for change in credit["recentChanges"]]
        self.assertEqual(1, reasons.count("COMPLETION"))
        self.assertEqual(91, self.api("GET", "/api/credit/me")[1]["data"]["score"])
        completed_row = self.api("GET", "/api/reservations?mine=1&status=COMPLETED")[1]["data"]["items"][0]
        self.assertEqual(completed["id"], completed_row["id"])

    def test_due_credit_events_use_business_time_order_at_score_boundary(self):
        completed = self.create_booking(start=self.day.replace(hour=9), end=self.day.replace(hour=10))
        missed = self.create_booking(start=self.day.replace(hour=11), end=self.day.replace(hour=12))
        self.approve(completed)
        self.approve(missed)
        self.clock.set(self.day.replace(hour=8, minute=45))
        self.api("POST", f"/api/reservations/{completed['id']}/check-in", {
            "qrPayload": self.qr(completed),
        })
        with self.service.write_transaction() as connection:
            connection.execute(
                "UPDATE users SET credit_score = 100 WHERE id = ?", (self.student["user"]["id"],),
            )
        # At 11:15 both are due. Completion at 10:00 must be considered first;
        # processing NO_SHOW first would incorrectly finish at 91 instead of 90.
        self.clock.set(self.day.replace(hour=11, minute=15))
        credit = self.api("GET", "/api/credit/me")[1]["data"]
        self.assertEqual(90, credit["score"])
        self.assertEqual(format_time(self.day.replace(hour=11, minute=15)), credit["scoreUpdatedAt"])
        self.assertEqual("NO_SHOW", credit["recentChanges"][0]["reason"])
        self.assertEqual(90, credit["recentChanges"][0]["balanceAfter"])
        self.assertFalse(any(change["reason"] == "COMPLETION" for change in credit["recentChanges"]))

    def test_due_credit_events_use_business_time_order_at_zero_boundary(self):
        completed = self.create_booking(start=self.day.replace(hour=9), end=self.day.replace(hour=10))
        missed = self.create_booking(start=self.day.replace(hour=11), end=self.day.replace(hour=12))
        self.approve(completed)
        self.approve(missed)
        self.clock.set(self.day.replace(hour=8, minute=45))
        self.api("POST", f"/api/reservations/{completed['id']}/check-in", {
            "qrPayload": self.qr(completed),
        })
        with self.service.write_transaction() as connection:
            connection.execute(
                "UPDATE users SET credit_score = 0 WHERE id = ?", (self.student["user"]["id"],),
            )
        self.clock.set(self.day.replace(hour=11, minute=15))
        credit = self.api("GET", "/api/credit/me")[1]["data"]
        self.assertEqual(0, credit["score"])
        self.assertEqual(format_time(self.day.replace(hour=11, minute=15)), credit["scoreUpdatedAt"])
        self.assertEqual("NO_SHOW", credit["recentChanges"][0]["reason"])
        self.assertEqual(0, credit["recentChanges"][0]["balanceAfter"])
        self.assertTrue(any(change["reason"] == "COMPLETION" for change in credit["recentChanges"]))

    def test_ai_ignores_due_no_show_occupancy_without_mutating_state(self):
        reservation = self.create_booking()
        self.approve(reservation)
        self.clock.set(self.day.replace(hour=9, minute=16))
        body = {
            "query": "找一小时研讨空间", "date": "2026-11-23",
            "durationMinutes": 60, "preferredVenueIds": ["ven_dev_room"],
        }
        status, response = self.api("POST", "/api/ai/slot-query", body)
        self.assertEqual(200, status)
        self.assertIn(
            format_time(self.day.replace(hour=9, minute=30)),
            [candidate["startAt"] for candidate in response["data"]["candidates"]],
        )
        with self.service.read_connection() as connection:
            row = connection.execute(
                "SELECT status FROM reservations WHERE id = ?", (reservation["id"],),
            ).fetchone()
            self.assertEqual("APPROVED", row["status"], "AI 查询不得代替状态任务写库")
        slots = self.api(
            "GET", "/api/venues/ven_dev_room/slots?date=2026-11-23&durationMinutes=60",
        )[1]["data"]["items"]
        by_start = {item["startAt"]: item for item in slots}
        self.assertEqual("AVAILABLE", by_start[format_time(self.day.replace(hour=9, minute=30))]["status"])

    def test_sqlite_busy_on_non_create_path_is_retryable_503(self):
        self.service.database_timeout = 0.05
        holder = self.service.connect()
        holder.execute("BEGIN IMMEDIATE")
        try:
            self.assert_error(503, "SERVICE_UNAVAILABLE", self.api("GET", "/api/credit/me"))
        finally:
            holder.rollback()
            holder.close()
            self.service.database_timeout = 10

    def test_fractional_from_to_filters_preserve_half_open_semantics(self):
        self.create_booking()
        boundary = urllib.parse.quote("2026-11-23T09:00:00.500+08:00", safe="")
        from_result = self.api("GET", f"/api/reservations?mine=1&from={boundary}")[1]["data"]
        to_result = self.api("GET", f"/api/reservations?mine=1&to={boundary}")[1]["data"]
        self.assertEqual(0, from_result["total"])
        self.assertEqual(1, to_result["total"])

    def test_oversized_json_integer_is_validation_error_not_500(self):
        raw = b'{"code":' + b"9" * 5000 + b"}"
        request = urllib.request.Request(
            self.base_url + "/api/auth/login", data=raw, method="POST",
            headers={"Content-Type": "application/json; charset=utf-8"},
        )
        try:
            response = urllib.request.urlopen(request, timeout=5)
        except urllib.error.HTTPError as error:
            response = error
        with response:
            payload = json.loads(response.read().decode("utf-8"))
            self.assertEqual(400, response.status)
        self.assertEqual("VALIDATION_ERROR", payload["code"])
        self.assertEqual({"code", "message", "data"}, set(payload))

    def test_head_and_options_never_return_default_html_errors(self):
        host, port = self.server.server_address[:2]
        for method in ("HEAD", "OPTIONS"):
            with self.subTest(method=method):
                connection = http.client.HTTPConnection(host, port, timeout=5)
                try:
                    connection.request(method, "/api/venues")
                    response = connection.getresponse()
                    body = response.read()
                    self.assertEqual(400, response.status)
                    self.assertIn("application/json", response.getheader("Content-Type"))
                    if method == "HEAD":
                        self.assertEqual(b"", body)
                    else:
                        payload = json.loads(body.decode("utf-8"))
                        self.assertEqual("VALIDATION_ERROR", payload["code"])
                        self.assertEqual({"code", "message", "data"}, set(payload))
                finally:
                    connection.close()

    def test_owner_statistics_cover_status_activity_duration_no_show_and_isolation(self):
        completed = self.create_booking(start=self.day.replace(hour=9), end=self.day.replace(hour=10))
        missed = self.create_booking(start=self.day.replace(hour=11), end=self.day.replace(hour=12))
        cancelled = self.create_booking(start=self.day.replace(hour=14), end=self.day.replace(hour=15))
        self.create_booking(start=self.day.replace(hour=15), end=self.day.replace(hour=16))
        self.approve(completed)
        self.approve(missed)
        self.clock.set(self.day.replace(hour=8, minute=45))
        self.api("POST", f"/api/reservations/{completed['id']}/check-in", {
            "qrPayload": self.qr(completed),
        })
        self.api("POST", f"/api/reservations/{cancelled['id']}/cancel", {"reason": "计划调整"})
        self.clock.set(self.day.replace(hour=11, minute=15))
        status, response = self.api("GET", "/api/statistics/me")
        self.assertEqual(200, status)
        data = response["data"]
        self.assertEqual(self.student["user"]["id"], data["userId"])
        self.assertEqual(4, data["totalReservations"])
        self.assertEqual({
            "PENDING": 1, "APPROVED": 0, "CHECKED_IN": 0, "REJECTED": 0,
            "CANCELLED": 1, "NO_SHOW": 1, "COMPLETED": 1,
        }, data["byStatus"])
        self.assertEqual(1, data["activeReservations"])
        self.assertEqual(60, data["completedMinutes"])
        self.assertEqual(1, data["rollingNoShow"]["count"])
        self.assertEqual(30, data["rollingNoShow"]["windowDays"])
        self.assertEqual(90, data["creditScore"])
        self.assertEqual(format_time(self.clock()), data["asOf"])
        peer = self.api("GET", "/api/statistics/me", token=self.peer["accessToken"])[1]["data"]
        self.assertEqual(0, peer["totalReservations"])
        self.assertEqual(100, peer["creditScore"])
        self.assert_error(400, "VALIDATION_ERROR", self.api(
            "GET", "/api/statistics/me?userId=usr_dev_peer",
        ))

    def test_real_http_ai_adapter_happy_path_is_structured_and_private(self):
        captured = {}

        class AIHandler(BaseHTTPRequestHandler):
            def do_POST(self):
                raw = self.rfile.read(int(self.headers["Content-Length"]))
                payload = json.loads(raw.decode("utf-8"))
                captured["body"] = payload
                captured["authorization"] = self.headers.get("Authorization")
                first = payload["candidates"][0]
                result = {
                    "candidates": [dict(first, explanation="外部服务不可信文案")],
                    "explanation": "外部服务可能错误声称已经预约",
                }
                encoded = json.dumps(result, ensure_ascii=False).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(encoded)))
                self.end_headers()
                self.wfile.write(encoded)

            def log_message(self, *args):
                pass

        ai_server = ThreadingHTTPServer(("127.0.0.1", 0), AIHandler)
        ai_server.daemon_threads = True
        ai_thread = threading.Thread(target=ai_server.serve_forever, daemon=True)
        ai_thread.start()
        try:
            host, port = ai_server.server_address[:2]
            self.service.ai_caller = HttpAICaller(
                f"http://{host}:{port}/ai", "local-test-ai-key",
            )
            status, response = self.api("POST", "/api/ai/slot-query", {
                "query": f"找一小时场地 Bearer {self.token} 联系13800138000",
                "date": "2026-11-23", "durationMinutes": 60,
                "preferredVenueIds": ["ven_dev_room"],
            })
        finally:
            ai_server.shutdown()
            ai_server.server_close()
            ai_thread.join(timeout=2)
        self.assertEqual(200, status)
        data = response["data"]
        self.assertFalse(data["degraded"])
        self.assertIsNone(data["degradeReason"])
        self.assertEqual("AI", data["source"])
        self.assertLessEqual(data["aiElapsedMs"], 2000)
        self.assertEqual("Bearer local-test-ai-key", captured["authorization"])
        outbound = json.dumps(captured["body"], ensure_ascii=False)
        self.assertNotIn(self.token, outbound)
        self.assertNotIn("13800138000", outbound)
        self.assertNotIn("query", captured["body"])
        self.assertNotIn("userId", captured["body"])
        self.assertEqual("2026-11-23", captured["body"]["date"])
        self.assertEqual(60, captured["body"]["durationMinutes"])
        self.assertIn("不代表已预约、已审批或已获授权", data["explanation"])
        self.assertNotIn("外部服务可能错误声称已经预约", json.dumps(data, ensure_ascii=False))
        self.assertEqual(0, self.api("GET", "/api/reservations?mine=1")[1]["data"]["total"])

    def test_ai_unconfigured_returns_only_real_candidates_with_explicit_fallback(self):
        body = {
            "query": "明天找一个一小时研讨空间", "date": "2026-11-23",
            "durationMinutes": 60, "preferredVenueIds": ["ven_dev_room"],
        }
        status, response = self.api("POST", "/api/ai/slot-query", body)
        self.assertEqual(200, status)
        data = response["data"]
        self.assertTrue(data["degraded"])
        self.assertEqual("AI_UNAVAILABLE", data["degradeReason"])
        self.assertEqual("RULE_FALLBACK", data["source"])
        self.assertEqual(0, data["aiElapsedMs"])
        self.assertIn("降级", data["explanation"])
        self.assertGreater(len(data["candidates"]), 0)
        self.assertLessEqual(len(data["candidates"]), 20)
        for candidate in data["candidates"]:
            self.assertEqual({"venueId", "venueName", "startAt", "endAt", "explanation"}, set(candidate))
            self.assertNotIn("canBook", candidate)
            self.assertTrue(candidate["startAt"].endswith("+08:00"))
        slots = self.api(
            "GET", "/api/venues/ven_dev_room/slots?date=2026-11-23&durationMinutes=60",
        )[1]["data"]["items"]
        available = {(item["startAt"], item["endAt"]) for item in slots if item["status"] == "AVAILABLE"}
        self.assertTrue(all((item["startAt"], item["endAt"]) in available for item in data["candidates"]))
        self.assert_error(404, "VENUE_NOT_FOUND", self.api(
            "POST", "/api/ai/slot-query", dict(body, preferredVenueIds=["not-found"]),
        ))
        self.assert_error(400, "VALIDATION_ERROR", self.api(
            "POST", "/api/ai/slot-query", dict(body, userId="usr_dev_peer"),
        ))

    def test_ai_two_second_timeout_falls_back_instead_of_writing(self):
        def slow_ai(preferences, candidates):
            time.sleep(2.25)
            return {"candidates": [], "explanation": "迟到响应"}

        self.service.ai_caller = slow_ai
        started = time.monotonic()
        status, response = self.api(
            "POST", "/api/ai/slot-query",
            {"query": "明天一小时", "date": "2026-11-23", "durationMinutes": 60},
            timeout=5,
        )
        elapsed = time.monotonic() - started
        self.assertEqual(200, status)
        self.assertTrue(response["data"]["degraded"])
        self.assertEqual("AI_TIMEOUT", response["data"]["degradeReason"])
        self.assertEqual("RULE_FALLBACK", response["data"]["source"])
        self.assertEqual(2000, response["data"]["aiElapsedMs"])
        self.assertGreaterEqual(elapsed, 1.8)
        self.assertLess(elapsed, 3.0)
        self.assertGreater(len(response["data"]["candidates"]), 0)
        self.assertEqual(0, self.api("GET", "/api/reservations?mine=1")[1]["data"]["total"])

    def test_ai_invalid_output_is_rejected_and_valid_output_cannot_invent_slots(self):
        invented = {
            "candidates": [{
                "venueId": "ven_dev_room", "venueName": "伪造",
                "startAt": "2026-11-23T09:00:00+08:00",
                "endAt": "2026-11-23T10:00:00+08:00", "explanation": "虚构候选",
            }],
            "explanation": "包含未经规则查询支持的候选",
        }
        # 09:00 is first made unavailable, so an AI response naming it is invalid.
        self.create_booking()
        self.service.ai_caller = lambda preferences, candidates: invented
        status, response = self.api(
            "POST", "/api/ai/slot-query",
            {"query": "明天一小时", "date": "2026-11-23", "durationMinutes": 60,
             "preferredVenueIds": ["ven_dev_room"]},
        )
        self.assertEqual(200, status)
        self.assertEqual("AI_INVALID_OUTPUT", response["data"]["degradeReason"])
        self.assertTrue(all(item["startAt"] != "2026-11-23T09:00:00+08:00"
                            for item in response["data"]["candidates"]))

        def valid_ai(preferences, candidates):
            self.assertNotIn("accessToken", json.dumps(preferences))
            first = candidates[0]
            return {
                "candidates": [dict(first, explanation="仅重排并解释真实候选")],
                "explanation": "已从服务端真实候选中选择，不代表预约成功",
            }

        self.service.ai_caller = valid_ai
        status, response = self.api(
            "POST", "/api/ai/slot-query",
            {"query": "明天一小时", "date": "2026-11-23", "durationMinutes": 60,
             "preferredVenueIds": ["ven_dev_room"]},
        )
        self.assertEqual(200, status)
        self.assertFalse(response["data"]["degraded"])
        self.assertEqual("AI", response["data"]["source"])
        self.assertIsNone(response["data"]["degradeReason"])
        self.assertNotEqual("2026-11-23T09:00:00+08:00", response["data"]["candidates"][0]["startAt"])

    def test_ai_raw_query_secrets_are_never_forwarded(self):
        captured = {}

        def capture_ai(preferences, candidates):
            captured["preferences"] = preferences
            first = candidates[0]
            return {
                "candidates": [dict(first, explanation="用户原始文本不可信")],
                "explanation": "外部解释也不应被直接背书",
            }

        self.service.ai_caller = capture_ai
        secret_query = f"请找场地 Bearer {self.token} 联系13800138000"
        status, response = self.api("POST", "/api/ai/slot-query", {
            "query": secret_query, "date": "2026-11-23", "durationMinutes": 60,
            "preferredVenueIds": ["ven_dev_room"],
        })
        self.assertEqual(200, status)
        self.assertFalse(response["data"]["degraded"])
        forwarded = json.dumps(captured["preferences"], ensure_ascii=False)
        self.assertNotIn(self.token, forwarded)
        self.assertNotIn("13800138000", forwarded)
        self.assertNotIn("query", captured["preferences"])

    def test_ai_misleading_booking_claims_are_replaced_by_server_explanations(self):
        self.service.ai_caller = lambda preferences, candidates: {
            "candidates": [dict(candidates[0], explanation="已预约成功，无需审批")],
            "explanation": "预约已确认，不用再提交",
        }
        status, response = self.api("POST", "/api/ai/slot-query", {
            "query": "明天一小时", "date": "2026-11-23", "durationMinutes": 60,
            "preferredVenueIds": ["ven_dev_room"],
        })
        self.assertEqual(200, status)
        self.assertFalse(response["data"]["degraded"])
        self.assertEqual("AI", response["data"]["source"])
        rendered = json.dumps(response["data"], ensure_ascii=False)
        self.assertNotIn("已预约成功，无需审批", rendered)
        self.assertNotIn("预约已确认，不用再提交", rendered)
        self.assertIn("不代表已预约、已审批或已获授权", response["data"]["explanation"])
        self.assertIn("仍需重新查询空档", response["data"]["candidates"][0]["explanation"])
        self.assertEqual(0, self.api("GET", "/api/reservations?mine=1")[1]["data"]["total"])

    def test_ten_thread_overlap_race_has_exactly_one_winner(self):
        barrier = threading.Barrier(10)

        def compete(index):
            body = self.booking_body(
                start=self.day.replace(hour=14), end=self.day.replace(hour=15),
                clientRequestId=f"race-{index}-{uuid.uuid4()}",
            )
            barrier.wait(timeout=10)
            return self.api("POST", "/api/reservations", body, timeout=15)

        with ThreadPoolExecutor(max_workers=10) as executor:
            responses = list(executor.map(compete, range(10)))
        statuses = [response[0] for response in responses]
        self.assertEqual(1, statuses.count(201), responses)
        self.assertEqual(9, statuses.count(409), responses)
        for response in responses:
            if response[0] == 409:
                self.assertEqual("SLOT_CONFLICT", response[1]["code"], response)
        with self.service.read_connection() as connection:
            self.assertEqual(1, connection.execute("""
                SELECT COUNT(*) FROM reservations
                WHERE venue_id = 'ven_dev_room' AND start_at = ? AND status = 'PENDING'
            """, (format_time(self.day.replace(hour=14)),)).fetchone()[0])
            self.assertEqual(2, connection.execute("""
                SELECT COUNT(*) FROM occupancy_slots WHERE venue_id = 'ven_dev_room' AND slot_start >= ?
            """, (format_time(self.day.replace(hour=14)),)).fetchone()[0])
            self.assertEqual(1, connection.execute(
                "SELECT COUNT(*) FROM audit_logs WHERE action = 'RESERVATION_CREATED'",
            ).fetchone()[0])


if __name__ == "__main__":
    unittest.main()
