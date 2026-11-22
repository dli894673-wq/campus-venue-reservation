"""核心业务规则的可执行参考实现；仅用于需求验证与后续开发起点。"""
from datetime import datetime, time, timedelta

GRANULARITY_MINUTES = 30
MAX_DURATION_MINUTES = 120
BOOKING_WINDOW = timedelta(days=7)
CHECK_IN_EARLY = timedelta(minutes=15)
CHECK_IN_LATE = timedelta(minutes=15)
OCCUPYING_STATUSES = {"PENDING", "APPROVED", "CHECKED_IN"}


class BookingError(ValueError):
    """带稳定业务错误码的规则校验异常。"""

    def __init__(self, code, message):
        super().__init__(message)
        self.code = code
        self.message = message


def overlaps(start_a, end_a, start_b, end_b):
    """半开区间 [start,end) 是否重叠；首尾相等返回 False。"""
    return start_a < end_b and start_b < end_a


def validate_booking(start, end, now, opening=time(8, 0), closing=time(22, 0), allow_24h=False):
    """按需求说明书校验顺序验证时间；成功时返回 None，失败抛 BookingError。"""
    if end <= start:
        raise BookingError("INVALID_TIME_RANGE", "结束时间必须晚于开始时间")
    if start.date() != end.date():
        raise BookingError("CROSS_DAY_DISABLED", "预约开始和结束必须在同一自然日")
    if not allow_24h:
        open_at = datetime.combine(start.date(), opening, tzinfo=start.tzinfo)
        close_at = datetime.combine(start.date(), closing, tzinfo=start.tzinfo)
        if start < open_at or end > close_at:
            raise BookingError("OUTSIDE_OPENING_HOURS", f"开放时间为 {opening:%H:%M}—{closing:%H:%M}")

    duration = end - start
    aligned = (
        start.second == 0 and start.microsecond == 0
        and end.second == 0 and end.microsecond == 0
        and start.minute % GRANULARITY_MINUTES == 0
        and end.minute % GRANULARITY_MINUTES == 0
        and duration.total_seconds() % (GRANULARITY_MINUTES * 60) == 0
    )
    if not aligned:
        raise BookingError("INVALID_GRANULARITY", "起止时间及时长须按 30 分钟对齐")
    duration_minutes = duration.total_seconds() / 60
    if duration_minutes > MAX_DURATION_MINUTES:
        raise BookingError("DURATION_TOO_LONG", f"单次最长 120 分钟，当前 {duration_minutes:g} 分钟")
    if duration_minutes < GRANULARITY_MINUTES:
        raise BookingError("INVALID_GRANULARITY", "单次预约至少 30 分钟")
    if start <= now:
        raise BookingError("START_TIME_PASSED", "开始时间已到或已过")
    if start > now + BOOKING_WINDOW:
        raise BookingError("BOOKING_WINDOW_EXCEEDED", "预约开始时间超出 7 天预约窗口")


def assert_no_conflict(start, end, existing_reservations, maintenance_windows=()):
    """existing_reservations 元素为 (start, end, status)；维护窗口为 (start, end)。"""
    for other_start, other_end in maintenance_windows:
        if overlaps(start, end, other_start, other_end):
            raise BookingError("MAINTENANCE_CONFLICT", "预约与维护窗口重叠")
    for other_start, other_end, status in existing_reservations:
        if status in OCCUPYING_STATUSES and overlaps(start, end, other_start, other_end):
            raise BookingError("SLOT_CONFLICT", "预约与已有占用时段重叠")


def can_check_in(start, now, status="APPROVED"):
    """签到窗口 [start-15min, start+15min)，且订单必须已审批。"""
    return status == "APPROVED" and start - CHECK_IN_EARLY <= now < start + CHECK_IN_LATE


def should_auto_no_show(start, now, status="APPROVED", checked_in=False):
    """到 start+15min 仍未有效签到时自动爽约。"""
    return status == "APPROVED" and not checked_in and now >= start + CHECK_IN_LATE
