const test = require('node:test');
const assert = require('node:assert/strict');
const rules = require('../utils/rules');

const now = new Date(2026, 10, 22, 8, 0, 0);
const base = { date: '2026-11-23', start: '10:00', end: '11:00' };

test('合法 60 分钟预约通过', () => {
  const result = rules.validateBooking(base, now);
  assert.equal(result.ok, true);
  assert.equal(result.durationMinutes, 60);
});

test('45 分钟不满足 30 分钟粒度', () => {
  assert.equal(rules.validateBooking({ ...base, end: '10:45' }, now).code, 'INVALID_GRANULARITY');
});

test('150 分钟超过 120 分钟上限', () => {
  assert.equal(rules.validateBooking({ ...base, start: '08:00', end: '10:30' }, now).code, 'DURATION_TOO_LONG');
});

test('结束不晚于开始返回时间错误', () => {
  assert.equal(rules.validateBooking({ ...base, start: '11:00', end: '10:30' }, now).code, 'INVALID_TIME_RANGE');
});

test('开始时间已到或已过', () => {
  assert.equal(rules.validateBooking({ date: '2026-11-22', start: '08:00', end: '09:00' }, now).code, 'START_TIME_PASSED');
});

test('168 小时右边界允许，超过后拒绝', () => {
  assert.equal(rules.validateBooking({ date: '2026-11-29', start: '08:00', end: '09:00' }, now).ok, true);
  assert.equal(rules.validateBooking({ date: '2026-11-29', start: '08:30', end: '09:30' }, now).code, 'BOOKING_WINDOW_EXCEEDED');
});

test('半开区间允许首尾相接并识别重叠', () => {
  const a = rules.validDateTime(base.date, '10:00');
  const b = rules.validDateTime(base.date, '11:00');
  const c = rules.validDateTime(base.date, '12:00');
  const d = rules.validDateTime(base.date, '10:30');
  assert.equal(rules.overlaps(a, b, b, c), false);
  assert.equal(rules.overlaps(a, c, d, b), true);
});

test('签到窗口左边界包含、右边界不包含', () => {
  const start = rules.validDateTime(base.date, '10:00');
  assert.equal(rules.canCheckIn(start, 'APPROVED', new Date(2026, 10, 23, 9, 45)).ok, true);
  assert.equal(rules.canCheckIn(start, 'APPROVED', new Date(2026, 10, 23, 10, 15)).code, 'CHECKIN_EXPIRED');
  assert.equal(rules.canCheckIn(start, 'PENDING', new Date(2026, 10, 23, 10, 0)).code, 'INVALID_STATE_TRANSITION');
});

test('开始 15 分钟后未签到自动爽约', () => {
  const start = rules.validDateTime(base.date, '10:00');
  assert.equal(rules.shouldAutoNoShow(start, 'APPROVED', false, new Date(2026, 10, 23, 10, 14)), false);
  assert.equal(rules.shouldAutoNoShow(start, 'APPROVED', false, new Date(2026, 10, 23, 10, 15)), true);
  assert.equal(rules.shouldAutoNoShow(start, 'CHECKED_IN', true, new Date(2026, 10, 23, 10, 15)), false);
});
