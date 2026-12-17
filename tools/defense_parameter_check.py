# -*- coding: utf-8 -*-
"""答辩参数扰动辅助检查：在内存中切换规则常量，对比同一请求的判定。

仅用于现场说明“规则卡参数变化会影响哪些判断”。真实修改需要同步代码、
数据库占用槽、前端规则和测试；本脚本不写入仓库文件，也不修改数据库。
"""
from __future__ import annotations

import sys
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import backend.venue_rules as rules  # noqa: E402
from backend.reservation_service import SHANGHAI  # noqa: E402


def outcome(fn):
    try:
        fn()
        return "ACCEPT"
    except rules.BookingError as error:
        return error.code


def evaluate(granularity, maximum, hours, early, late):
    original = (
        rules.GRANULARITY_MINUTES, rules.MAX_DURATION_MINUTES, rules.BOOKING_WINDOW,
        rules.CHECK_IN_EARLY, rules.CHECK_IN_LATE,
    )
    try:
        rules.GRANULARITY_MINUTES = granularity
        rules.MAX_DURATION_MINUTES = maximum
        rules.BOOKING_WINDOW = timedelta(hours=hours)
        rules.CHECK_IN_EARLY = timedelta(minutes=early)
        rules.CHECK_IN_LATE = timedelta(minutes=late)
        now = datetime(2026, 12, 15, 8, 0, tzinfo=SHANGHAI)
        start = datetime(2026, 12, 16, 10, 0, tzinfo=SHANGHAI)
        rows = [
            ("10:20—11:00 时长40分钟", outcome(lambda: rules.validate_booking(start.replace(hour=10, minute=20), start.replace(hour=11, minute=0), now))),
            ("10:00—12:00 时长120分钟", outcome(lambda: rules.validate_booking(start, start.replace(hour=12, minute=0), now))),
            ("now+72h 原新规则分界", outcome(lambda: rules.validate_booking(now + timedelta(hours=72), now + timedelta(hours=73), now))),
            ("now+168h 原规则右边界", outcome(lambda: rules.validate_booking(now + timedelta(hours=168), now + timedelta(hours=169), now))),
            ("签到左边界 start-10min", str(rules.can_check_in(start, start - timedelta(minutes=10), "APPROVED"))),
            ("签到右边界 start+10min", str(rules.can_check_in(start, start + timedelta(minutes=10), "APPROVED"))),
        ]
        return rows
    finally:
        (
            rules.GRANULARITY_MINUTES, rules.MAX_DURATION_MINUTES, rules.BOOKING_WINDOW,
            rules.CHECK_IN_EARLY, rules.CHECK_IN_LATE,
        ) = original


def main():
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--current", action="store_true", help="打印当前源码实际生效的规则，不切换常量")
    args = parser.parse_args()
    if args.current:
        hours = int(rules.BOOKING_WINDOW.total_seconds() // 3600)
        rows = evaluate(rules.GRANULARITY_MINUTES, rules.MAX_DURATION_MINUTES, hours,
                        int(rules.CHECK_IN_EARLY.total_seconds() // 60),
                        int(rules.CHECK_IN_LATE.total_seconds() // 60))
        print(f"当前源码规则：{rules.GRANULARITY_MINUTES}分钟 / 最长{rules.MAX_DURATION_MINUTES}分钟 / "
              f"{hours}h / 签到±{int(rules.CHECK_IN_EARLY.total_seconds() // 60)}分钟")
        print("=" * 72)
        for name, result in rows:
            print(f"{name:28} 实际={result}")
        return
    original = evaluate(30, 120, 168, 15, 15)
    changed = evaluate(20, 90, 72, 10, 10)
    print("规则卡参数扰动对比（纯规则；不写数据库）")
    print("原规则：30分钟 / 最长120分钟 / 168h / 签到±15分钟")
    print("新规则：20分钟 / 最长90分钟 / 72h / 签到±10分钟")
    print("=" * 72)
    for (name, before), (_, after) in zip(original, changed):
        print(f"{name:28} 原={before:22} 新={after}")
    print("=" * 72)
    print("注意：真实改动要同步 Backend 常量/提示、客户端 config+rules、占用槽迁移和全部测试断言。")


if __name__ == "__main__":
    main()
