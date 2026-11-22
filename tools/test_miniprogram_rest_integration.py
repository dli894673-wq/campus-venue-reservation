"""Run the actual Mini Program REST client against a real local HTTP backend."""
from __future__ import annotations

import argparse
import json
import secrets
import shutil
import subprocess
import sys
import threading
from datetime import datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.reservation_api import make_server  # noqa: E402
from backend.reservation_service import ReservationService, SHANGHAI, format_time  # noqa: E402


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


def reservation_body(start, end, request_id):
    return {
        "venueId": "ven_dev_room",
        "startAt": format_time(start),
        "endAt": format_time(end),
        "purpose": "客户端集成测试",
        "attendeeCount": 2,
        "contactPhone": "13800138000",
        "clientRequestId": request_id,
    }


def approve(service, reservation):
    with service.write_transaction() as connection:
        changed = connection.execute(
            """UPDATE reservations SET status='APPROVED', approved_at=?, updated_at=?,
               version=version+1 WHERE id=? AND status='PENDING'""",
            (format_time(service.now()), format_time(service.now()), reservation["id"]),
        )
        if changed.rowcount != 1:
            raise RuntimeError("failed to prepare APPROVED integration fixture")


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--node", default=shutil.which("node"), help="Node.js 18+ executable")
    args = parser.parse_args()
    if not args.node:
        parser.error("Node.js 18+ is required; pass --node")

    with TemporaryDirectory(prefix="zhiyue-client-integration-") as temporary:
        clock = MutableClock(datetime(2026, 11, 22, 8, 0, tzinfo=SHANGHAI))
        service = ReservationService(
            Path(temporary) / "integration.sqlite3", clock=clock,
            allow_dev_login=True, qr_secret=secrets.token_urlsafe(48),
            idempotency_secret=secrets.token_urlsafe(48),
        )
        service.seed_development_data()
        session = service.login({"code": "dev:dev-student"})
        user = session["user"]

        checkin = service.create_reservation(user, reservation_body(
            datetime(2026, 11, 23, 9, 0, tzinfo=SHANGHAI),
            datetime(2026, 11, 23, 10, 0, tzinfo=SHANGHAI),
            "fixture-checkin-20261123",
        ))
        approve(service, checkin)
        no_show = service.create_reservation(user, reservation_body(
            datetime(2026, 11, 22, 9, 0, tzinfo=SHANGHAI),
            datetime(2026, 11, 22, 10, 0, tzinfo=SHANGHAI),
            "fixture-no-show-20261122",
        ))
        approve(service, no_show)

        clock.set(datetime(2026, 11, 22, 9, 16, tzinfo=SHANGHAI))
        materialized = service.list_reservations(user, page=1, page_size=50)
        no_show_view = next(item for item in materialized["items"] if item["id"] == no_show["id"])
        if no_show_view["status"] != "NO_SHOW":
            raise RuntimeError("failed to materialize NO_SHOW integration fixture")

        clock.set(datetime(2026, 11, 23, 8, 50, tzinfo=SHANGHAI))
        qr_payload = service.qr_codec.issue(checkin, user["id"], clock())
        fixture = {
            "date": "2026-11-23",
            "createSlot": {"date": "2026-11-23", "start": "10:00", "end": "11:00"},
            "checkin": {"id": checkin["id"], "qrPayload": qr_payload},
            "noShowId": no_show["id"],
        }
        fixture_path = Path(temporary) / "fixture.json"
        fixture_path.write_text(json.dumps(fixture), encoding="utf-8")

        server = make_server(service, "127.0.0.1", 0)
        thread = threading.Thread(target=lambda: server.serve_forever(poll_interval=0.01), daemon=True)
        thread.start()
        host, port = server.server_address[:2]
        try:
            import os
            environment = os.environ.copy()
            environment.update({
                "ZHIYUE_TEST_BASE_URL": f"http://{host}:{port}",
                "ZHIYUE_INTEGRATION_FIXTURE": str(fixture_path),
            })
            result = subprocess.run(
                [args.node, "--test", str(ROOT / "miniprogram" / "tests" / "rest-live-integration.js")],
                cwd=ROOT, env=environment, text=True, encoding="utf-8", errors="replace",
                capture_output=True, timeout=60,
            )
            sys.stdout.write(result.stdout)
            sys.stderr.write(result.stderr)
            if result.returncode != 0:
                raise SystemExit(result.returncode)
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)

    print("PASS: actual Mini Program REST client ↔ real HTTP backend ↔ SQLite")


if __name__ == "__main__":
    main()
