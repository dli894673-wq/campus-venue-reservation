const test = require('node:test');
const assert = require('node:assert/strict');

const storage = new Map();
global.wx = {
  getStorageSync(key) { return storage.get(key) || ''; },
  setStorageSync(key, value) { storage.set(key, JSON.parse(JSON.stringify(value))); }
};

const config = require('../config/index');
config.mockLatency = 0;
const mock = require('../services/mock');
const format = require('../utils/format');

function tomorrow() { return format.addDays(format.today(), 1); }
function booking(overrides = {}) {
  return Object.assign({
    venueId: 'V02', date: tomorrow(), start: '16:00', end: '17:00',
    purpose: '单元测试讨论', capacity: 2, phone: '13800000000'
  }, overrides);
}

test.beforeEach(async () => { await mock.resetDemo(); });

test('Mock 提供 3 个场地和空档', async () => {
  assert.equal((await mock.getVenues()).length, 3);
  const result = await mock.getAvailability('V01', tomorrow(), 60);
  assert.ok(result.slots.length > 0);
  assert.ok(result.slots.some(slot => slot.available));
  assert.ok(result.slots.some(slot => !slot.available && slot.reason === '已约'));
});

test('紧邻已有结束时段可下单且初始为 PENDING', async () => {
  const result = await mock.createBooking(booking());
  assert.equal(result.status, 'PENDING');
  assert.equal(result.start, '16:00');
});

test('相同重叠时段第二次创建返回 SLOT_CONFLICT', async () => {
  await mock.createBooking(booking());
  await assert.rejects(mock.createBooking(booking()), error => error.code === 'SLOT_CONFLICT');
});

test('45 分钟下单返回粒度错误', async () => {
  await assert.rejects(mock.createBooking(booking({ end: '16:45' })), error => error.code === 'INVALID_GRANULARITY');
});

test('取消后释放时段且不能重复取消', async () => {
  const created = await mock.createBooking(booking());
  const cancelled = await mock.cancel(created.id, '测试取消');
  assert.equal(cancelled.status, 'CANCELLED');
  await assert.rejects(mock.cancel(created.id), error => error.code === 'INVALID_STATE_TRANSITION');
});

test('信用分按初始 80、完成 +1、爽约 -10 计算', async () => {
  const credit = await mock.getCredit();
  assert.equal(credit.score, 71);
  assert.equal(credit.validNoShows, 1);
  assert.equal(credit.suspended, false);
});

test('错误二维码被拒绝', async () => {
  await assert.rejects(mock.checkIn('R-DEMO-1', 'ZHIYUE:V02:wrong'), error => error.code === 'QR_INVALID');
});

test('爽约申诉只能提交一次', async () => {
  const appeal = await mock.appeal('R-DEMO-3', '现场签到设备故障');
  assert.equal(appeal.status, 'PENDING');
  await assert.rejects(mock.appeal('R-DEMO-3', '重复提交'), error => error.code === 'APPEAL_ALREADY_EXISTS');
});

test('AI Mock 解析中文下午时间并返回真实候选', async () => {
  const result = await mock.aiQuery('明天下午三点，两个人，安静一点');
  assert.equal(result.capacity, 2);
  assert.equal(result.durationMinutes, 60);
  assert.ok(result.candidates.length > 0 && result.candidates.length <= 3);
  assert.ok(result.candidates.every(candidate => candidate.start >= '15:00' && candidate.available));
});
