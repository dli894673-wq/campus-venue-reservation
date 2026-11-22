const test = require('node:test');
const assert = require('node:assert/strict');
const config = require('../config/index');
const rest = require('../services/rest');
const { createRequestId } = require('../utils/request-id');

config.apiBaseUrl = 'https://contract.test';

const reservation = {
  id: 'R1', venueId: 'V01', venueName: '研讨间 A',
  startAt: '2026-11-23T10:00:00+08:00', endAt: '2026-11-23T11:00:00+08:00',
  timeZone: 'Asia/Shanghai', purpose: '课程讨论', attendeeCount: 2,
  contactPhoneMasked: '138****8000', status: 'PENDING', version: 1
};

function installWx(handler) {
  const storage = Object.create(null);
  const calls = [];
  global.wx = {
    getStorageSync(key) { return storage[key] || ''; },
    setStorageSync(key, value) { storage[key] = value; },
    removeStorageSync(key) { delete storage[key]; },
    login({ success }) { queueMicrotask(() => success({ code: 'local-contract-code' })); },
    request(options) {
      calls.push(options);
      queueMicrotask(() => {
        try {
          const response = handler(options);
          options.success({ statusCode: response.status || 200, data: response.payload });
        } catch (error) { options.fail({ errMsg: error.message }); }
      });
    }
  };
  return { calls, storage };
}

function loginPayload() {
  return {
    payload: {
      code: 'OK', message: '登录成功',
      data: {
        accessToken: 'contract-token', tokenType: 'Bearer', expiresIn: 3600,
        expiresAt: '2099-01-01T00:00:00+08:00',
        user: { id: 'U1', displayName: '测试学生', role: 'STUDENT' }
      }
    }
  };
}

function ok(data) { return { payload: { code: 'OK', message: '成功', data } }; }

test('时间、预约视图与幂等 ID 转换符合契约', () => {
  assert.equal(rest._contract.isoAt('2026-11-23', '10:00'), '2026-11-23T10:00:00+08:00');
  const view = rest._contract.normalizeReservation(reservation);
  assert.equal(view.date, '2026-11-23');
  assert.equal(view.start, '10:00');
  assert.equal(view.end, '11:00');
  assert.equal(view.capacity, 2);
  assert.equal(view.phone, '138****8000');
  assert.notEqual(createRequestId(), createRequestId());
  assert.ok(createRequestId().length <= 100);
});

test('登录使用 accessToken，场地分页解包并携带 Bearer', async () => {
  const { calls } = installWx(options => {
    if (options.url.endsWith('/api/auth/login')) return loginPayload();
    assert.equal(options.header.Authorization, 'Bearer contract-token');
    return ok({ items: [{ id: 'V01', name: '研讨间 A' }], page: 1, pageSize: 50, total: 1 });
  });
  const venues = await rest.getVenues();
  assert.equal(venues.length, 1);
  assert.equal(venues[0].id, 'V01');
  assert.equal(calls[0].data.code, 'local-contract-code');
});

test('空档 items 转换为页面 slots 并保留半开区间状态', async () => {
  installWx(options => {
    if (options.url.endsWith('/api/auth/login')) return loginPayload();
    return ok({
      venueId: 'V01', date: '2026-11-23', durationMinutes: 60,
      items: [{ startAt: reservation.startAt, endAt: reservation.endAt, status: 'AVAILABLE', reason: null }]
    });
  });
  const result = await rest.getAvailability('V01', '2026-11-23', 60);
  assert.equal(result.slots[0].available, true);
  assert.equal(result.slots[0].start, '10:00');
  assert.equal(result.slots[0].venueId, 'V01');
});

test('创建预约发送契约字段和调用方稳定幂等键', async () => {
  let payload;
  installWx(options => {
    if (options.url.endsWith('/api/auth/login')) return loginPayload();
    payload = options.data;
    assert.equal(options.method, 'POST');
    return { status: 201, payload: { code: 'OK', message: '创建成功', data: reservation } };
  });
  const result = await rest.createBooking({
    venueId: 'V01', date: '2026-11-23', start: '10:00', end: '11:00',
    purpose: '课程讨论', capacity: 2, phone: '13800138000', clientRequestId: 'stable-request-1'
  });
  assert.deepEqual(payload, {
    venueId: 'V01', startAt: reservation.startAt, endAt: reservation.endAt,
    purpose: '课程讨论', attendeeCount: 2, contactPhone: '13800138000', clientRequestId: 'stable-request-1'
  });
  assert.equal(result.date, '2026-11-23');
});

test('预约列表只返回本人分页 items 的视图对象', async () => {
  installWx(options => {
    if (options.url.endsWith('/api/auth/login')) return loginPayload();
    assert.equal(options.data.mine, 1);
    return ok({ items: [reservation], page: 1, pageSize: 50, total: 1 });
  });
  const items = await rest.listReservations();
  assert.equal(items.length, 1);
  assert.equal(items[0].timeRange, undefined);
  assert.equal(items[0].start, '10:00');
});

test('签到发送 qrPayload 而非客户端自报场地或旧 code 字段', async () => {
  let payload;
  installWx(options => {
    if (options.url.endsWith('/api/auth/login')) return loginPayload();
    payload = options.data;
    return ok(Object.assign({}, reservation, { status: 'CHECKED_IN', checkInAt: reservation.startAt }));
  });
  const result = await rest.checkIn('R1', 'signed-dynamic-qr');
  assert.deepEqual(payload, { qrPayload: 'signed-dynamic-qr' });
  assert.equal(result.status, 'CHECKED_IN');
});

test('信用快照转换为滚动爽约、停权和页面事件', async () => {
  installWx(options => {
    if (options.url.endsWith('/api/auth/login')) return loginPayload();
    return ok({
      userId: 'U1', score: 70,
      rollingNoShow: { windowDays: 30, count: 1, asOf: reservation.startAt },
      suspension: { active: false, suspendedFrom: null, suspendedUntil: null, reason: null },
      recentChanges: [{ id: 'C1', delta: -10, balanceAfter: 70, reason: 'NO_SHOW', reservationId: 'R1', createdAt: reservation.startAt }]
    });
  });
  const result = await rest.getCredit();
  assert.equal(result.validNoShows, 1);
  assert.equal(result.threshold, 3);
  assert.equal(result.suspended, false);
  assert.equal(result.events[0].type, 'NO_SHOW');
  assert.equal(result.events[0].title, '有效爽约');
});

test('AI 发送 query 和偏好，仅返回候选解释及普通预约视图', async () => {
  let payload;
  installWx(options => {
    if (options.url.endsWith('/api/auth/login')) return loginPayload();
    payload = options.data;
    return ok({
      candidates: [{ venueId: 'V01', venueName: '研讨间 A', startAt: reservation.startAt, endAt: reservation.endAt, explanation: '符合人数与时段偏好' }],
      explanation: 'AI 暂不可用，已按规则降级。', degraded: true,
      degradeReason: 'AI_UNAVAILABLE', source: 'RULE_FALLBACK', generatedAt: reservation.startAt, aiElapsedMs: 0
    });
  });
  const result = await rest.aiQuery('明天两个人讨论', { date: '2026-11-23', durationMinutes: 60 });
  assert.deepEqual(payload, { query: '明天两个人讨论', date: '2026-11-23', durationMinutes: 60 });
  assert.equal(result.candidates[0].start, '10:00');
  assert.equal(result.candidates[0].reason, '符合人数与时段偏好');
  assert.equal(result.candidates[0].canBook, undefined);
  assert.equal(result.date, '2026-11-23');
  assert.equal(result.durationMinutes, 60);
  assert.equal(result.degraded, true);
});
