const RULES = {
  granularityMinutes: 30,
  maxDurationMinutes: 120,
  bookingWindowHours: 168,
  checkInBeforeMinutes: 15,
  autoReleaseAfterMinutes: 15,
  occupyingStatuses: ['PENDING', 'APPROVED', 'CHECKED_IN']
};

function minutes(time) {
  const parts = String(time).split(':').map(Number);
  if (parts.length !== 2 || parts.some(Number.isNaN)) return NaN;
  return parts[0] * 60 + parts[1];
}

function timeText(total) {
  return `${String(Math.floor(total / 60)).padStart(2, '0')}:${String(total % 60).padStart(2, '0')}`;
}

function validDateTime(dateKey, time) {
  const [year, month, day] = String(dateKey).split('-').map(Number);
  const [hour, minute] = String(time).split(':').map(Number);
  const value = new Date(year, month - 1, day, hour, minute, 0, 0);
  const valid = value.getFullYear() === year && value.getMonth() === month - 1 && value.getDate() === day && value.getHours() === hour && value.getMinutes() === minute;
  return valid ? value : null;
}

function failure(code, message) {
  return { ok: false, code, message };
}

function validateBooking(input, now = new Date()) {
  const startAt = validDateTime(input.date, input.start);
  const endAt = validDateTime(input.date, input.end);
  if (!startAt || !endAt) return failure('INVALID_TIME_RANGE', '请输入有效的日期和起止时间');
  if (endAt <= startAt) return failure('INVALID_TIME_RANGE', '结束时间必须晚于开始时间');

  const startMinute = minutes(input.start);
  const endMinute = minutes(input.end);
  if (startMinute < 8 * 60 || endMinute > 22 * 60) {
    return failure('OUTSIDE_OPENING_HOURS', '默认开放时间为 08:00—22:00，以场地配置为准');
  }
  const duration = (endAt - startAt) / 60000;
  if (startMinute % RULES.granularityMinutes !== 0 || endMinute % RULES.granularityMinutes !== 0 || duration % RULES.granularityMinutes !== 0) {
    return failure('INVALID_GRANULARITY', '起止时间及时长须按 30 分钟对齐');
  }
  if (duration > RULES.maxDurationMinutes) return failure('DURATION_TOO_LONG', `单次最长 120 分钟，当前 ${duration} 分钟`);
  if (duration < RULES.granularityMinutes) return failure('INVALID_GRANULARITY', '单次预约至少 30 分钟');
  if (startAt <= now) return failure('START_TIME_PASSED', '开始时间已到或已过');
  if (startAt > new Date(now.getTime() + RULES.bookingWindowHours * 3600000)) {
    return failure('BOOKING_WINDOW_EXCEEDED', '只能预约未来 168 小时内的时段');
  }
  return { ok: true, code: 'OK', startAt, endAt, durationMinutes: duration };
}

function overlaps(startA, endA, startB, endB) {
  return startA < endB && startB < endA;
}

function canCheckIn(startAt, status, now = new Date()) {
  const openAt = new Date(startAt.getTime() - RULES.checkInBeforeMinutes * 60000);
  const closeAt = new Date(startAt.getTime() + RULES.autoReleaseAfterMinutes * 60000);
  if (status !== 'APPROVED') return { ok: false, code: 'INVALID_STATE_TRANSITION', message: '当前状态不可签到' };
  if (now < openAt) return { ok: false, code: 'CHECKIN_NOT_OPEN', message: '签到尚未开放，最早可提前 15 分钟' };
  if (now >= closeAt) return { ok: false, code: 'CHECKIN_EXPIRED', message: '签到已截止，请查看订单状态或提交申诉' };
  return { ok: true, code: 'OK' };
}

function shouldAutoNoShow(startAt, status, checkedIn, now = new Date()) {
  return status === 'APPROVED' && !checkedIn && now >= new Date(startAt.getTime() + RULES.autoReleaseAfterMinutes * 60000);
}

module.exports = { RULES, minutes, timeText, validDateTime, validateBooking, overlaps, canCheckIn, shouldAutoNoShow };
