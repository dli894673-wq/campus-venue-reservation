"""规则参考实现的冒烟单元测试；不替代 22 条完整验收用例。"""
import unittest
from datetime import datetime, timedelta

from backend.venue_rules import (
    BookingError, assert_no_conflict, can_check_in, overlaps,
    should_auto_no_show, validate_booking,
)


class VenueRulesTest(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 11, 22, 8, 0)
        self.day = datetime(2026, 11, 23)

    def assert_error(self, code, start, end, **kwargs):
        with self.assertRaises(BookingError) as ctx:
            validate_booking(start, end, self.now, **kwargs)
        self.assertEqual(code, ctx.exception.code)

    def test_valid_booking(self):
        validate_booking(self.day.replace(hour=9), self.day.replace(hour=10), self.now)

    def test_granularity_not_divisible(self):
        self.assert_error("INVALID_GRANULARITY", self.day.replace(hour=10), self.day.replace(hour=10, minute=45))

    def test_duration_over_120_minutes(self):
        self.assert_error("DURATION_TOO_LONG", self.day.replace(hour=8), self.day.replace(hour=10, minute=30))

    def test_adjacent_slots_do_not_overlap(self):
        self.assertFalse(overlaps(self.day.replace(hour=10), self.day.replace(hour=11), self.day.replace(hour=11), self.day.replace(hour=12)))

    def test_real_overlap_is_rejected(self):
        with self.assertRaises(BookingError) as ctx:
            assert_no_conflict(
                self.day.replace(hour=10, minute=30), self.day.replace(hour=11, minute=30),
                [(self.day.replace(hour=10), self.day.replace(hour=11), "APPROVED")],
            )
        self.assertEqual("SLOT_CONFLICT", ctx.exception.code)

    def test_cross_day_rejected_even_for_24h_venue(self):
        self.assert_error(
            "CROSS_DAY_DISABLED", self.day.replace(hour=23),
            self.day.replace(hour=23) + timedelta(hours=2), allow_24h=True,
        )

    def test_booking_window_right_boundary_is_allowed(self):
        start = self.now + timedelta(days=7)
        validate_booking(start, start + timedelta(hours=1), self.now)

    def test_booking_window_exceeded(self):
        start = self.now + timedelta(days=7, minutes=30)
        self.assert_error("BOOKING_WINDOW_EXCEEDED", start, start + timedelta(hours=1))

    def test_maintenance_conflict(self):
        with self.assertRaises(BookingError) as ctx:
            assert_no_conflict(
                self.day.replace(hour=14), self.day.replace(hour=15), [],
                [(self.day.replace(hour=13), self.day.replace(hour=15))],
            )
        self.assertEqual("MAINTENANCE_CONFLICT", ctx.exception.code)

    def test_end_before_start(self):
        self.assert_error("INVALID_TIME_RANGE", self.day.replace(hour=11), self.day.replace(hour=10, minute=30))

    def test_check_in_and_auto_release_boundary(self):
        start = self.day.replace(hour=10)
        self.assertTrue(can_check_in(start, start - timedelta(minutes=15)))
        self.assertTrue(can_check_in(start, start + timedelta(minutes=14, seconds=59)))
        self.assertFalse(can_check_in(start, start + timedelta(minutes=15)))
        self.assertFalse(should_auto_no_show(start, start + timedelta(minutes=14, seconds=59)))
        self.assertTrue(should_auto_no_show(start, start + timedelta(minutes=15)))


if __name__ == "__main__":
    unittest.main()
