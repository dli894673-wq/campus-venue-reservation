# -*- coding: utf-8 -*-
"""生成可归档的 SQLite 数据库导出（schema + development seed）。

导出文件是文本 SQL，不包含密钥、token 或运行数据库二进制。它用于课程归档
和本地复现，不能冒充生产的 MySQL 数据库导出。
"""
from __future__ import annotations

import argparse
from datetime import datetime
import hashlib
import json
from pathlib import Path
import secrets
import sqlite3
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.reservation_service import ReservationService, SHANGHAI  # noqa: E402


TABLES = (
    "users", "venues", "maintenance_windows", "reservations", "occupancy_slots",
    "access_tokens", "media_objects", "appeals", "credit_changes",
    "audit_logs", "outbox_events",
)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "database" / "export" / "zhiyue-demo.sql")
    args = parser.parse_args(argv)
    output = args.output.expanduser().resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    fixed = datetime(2026, 12, 15, 12, 0, tzinfo=SHANGHAI)
    with TemporaryDirectory(prefix="zhiyue-export-") as temporary:
        database_path = Path(temporary) / "zhiyue-demo.sqlite3"
        service = ReservationService(
            database_path,
            clock=lambda: fixed,
            qr_secret=secrets.token_hex(32),
            idempotency_secret=secrets.token_hex(32),
            allow_dev_login=True,
        )
        service.seed_development_data()
        connection = sqlite3.connect(database_path)
        try:
            dump = "\n".join(connection.iterdump()) + "\n"
            counts = {table: connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] for table in TABLES}
        finally:
            connection.close()
    output.write_text(dump, encoding="utf-8", newline="\n")
    digest = hashlib.sha256(output.read_bytes()).hexdigest()
    manifest = {
        "format": "SQLite text dump",
        "databaseEngine": "SQLite (local development archive; not the required cloud MySQL)",
        "seed": "ReservationService.seed_development_data()",
        "generatedAt": fixed.isoformat(),
        "sourceFile": output.name,
        "sha256": digest,
        "tableCounts": counts,
        "containsSecrets": False,
        "limitations": [
            "Contains the local development seed only.",
            "No production data, cloud database dump, password or HMAC key.",
            "Current seed has fewer venues and no 10 historical reservations; that gap is not hidden.",
        ],
    }
    manifest_path = output.with_suffix(".manifest.json")
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"output": str(output), "manifest": str(manifest_path), "sha256": digest, "counts": counts}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
