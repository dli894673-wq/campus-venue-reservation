# -*- coding: utf-8 -*-
"""答辩现场边界用例：只跑纯规则，不写数据库、不依赖网络。"""
from __future__ import annotations

import argparse
from datetime import datetime, timedelta
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from backend.venue_rules import (  # noqa: E402
    BOOKING_WINDOW,
    CHECK_IN_EARLY,
    CHECK_IN_LATE,
    BookingError,
    can_check_in,
    overlaps,
    should_auto_no_show,
    validate_booking,
)
from backend.reservation_service import SHANGHAI  # noqa: E402


def expect_error(fn, expected):
    try:
        fn()
    except BookingError as error:
        return error.code == expected, error.code
    return False, "NO_ERROR"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    now = datetime(2026, 12, 15, 8, 0, tzinfo=SHANGHAI)
    start = now + timedelta(days=1, hours=1)
    results = []

    def record(name, passed, actual):
        results.append({"name": name, "passed": bool(passed), "actual": actual})

    record("相邻 [09:00,10:00) 与 [10:00,11:00) 不重叠", not overlaps(
        start, start + timedelta(hours=1), start + timedelta(hours=1), start + timedelta(hours=2)), "overlaps=False")
    record("真实重叠 [09:00,10:00) 与 [09:30,10:30)", overlaps(
        start, start + timedelta(hours=1), start + timedelta(minutes=30), start + timedelta(minutes=90)), "overlaps=True")
    for minutes, should_pass in ((30, True), (120, True), (45, False), (150, False)):
        end = start + timedelta(minutes=minutes)
        if should_pass:
            validate_booking(start, end, now)
            actual = "accepted"
            passed_case = True
        else:
            expected = "INVALID_GRANULARITY" if minutes == 45 else "DURATION_TOO_LONG"
            ok, actual = expect_error(lambda: validate_booking(start, end, now), expected)
            if not ok:
                raise AssertionError((minutes, actual))
            passed_case = True
        record(f"时长 {minutes} 分钟", passed_case, actual)
    boundary = datetime(2026, 12, 22, 8, 0, tzinfo=SHANGHAI)
    validate_booking(boundary, boundary + timedelta(minutes=30), now)
    record("预约窗口右边界 now+168h 允许", boundary == now + BOOKING_WINDOW, "accepted")
    beyond = boundary + timedelta(minutes=30)
    ok, actual = expect_error(lambda: validate_booking(beyond, beyond + timedelta(minutes=30), now), "BOOKING_WINDOW_EXCEEDED")
    record("超过 now+168h 拒绝", ok, actual)
    record("签到左边界 start-15min 允许", can_check_in(start, start - CHECK_IN_EARLY, "APPROVED"), "ok=True")
    record("签到右边界 start+15min 排除", not can_check_in(start, start + CHECK_IN_LATE, "APPROVED"), "ok=False")
    record("start+15min 未签到自动爽约", should_auto_no_show(start, start + CHECK_IN_LATE, "APPROVED", False), "noShow=True")

    passed = sum(1 for item in results if item["passed"])
    payload = {"passed": passed, "total": len(results), "results": results}
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print("智约现场边界用例（纯规则演示）")
        print("=" * 36)
        for item in results:
            print(f"[{'PASS' if item['passed'] else 'FAIL'}] {item['name']} -> {item['actual']}")
        print("-" * 36)
        print(f"结果：{passed}/{len(results)} 通过")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
