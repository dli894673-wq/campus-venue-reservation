const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const http = require('node:http');
const https = require('node:https');
const { URL } = require('node:url');

const fixture = JSON.parse(fs.readFileSync(process.env.ZHIYUE_INTEGRATION_FIXTURE, 'utf8'));
const config = require('../config/index');
config.apiBaseUrl = process.env.ZHIYUE_TEST_BASE_URL;
const rest = require('../services/rest');

const storage = Object.create(null);
let loginCode = 'dev:dev-student';
global.wx = {
  getStorageSync(key) { return storage[key] || ''; },
  setStorageSync(key, value) { storage[key] = value; },
  removeStorageSync(key) { delete storage[key]; },
  login({ success, fail }) {
    queueMicrotask(() => loginCode ? success({ code: loginCode }) : fail({ errMsg: 'login:fail' }));
  },
  request(options) {
    const url = new URL(options.url);
    if ((options.method || 'GET') === 'GET') {
      for (const [key, value] of Object.entries(options.data || {})) {
        if (value !== undefined && value !== null) url.searchParams.set(key, String(value));
      }
    }
    const method = options.method || 'GET';
    const body = method === 'GET' ? null : JSON.stringify(options.data || {});
    const headers = Object.assign({}, options.header || {});
    if (body !== null) headers['Content-Length'] = Buffer.byteLength(body);
    const transport = url.protocol === 'https:' ? https : http;
    const request = transport.request({
      hostname: url.hostname, port: url.port,
      path: `${url.pathname}${url.search}`, method, headers,
    }, response => {
      const chunks = [];
      response.on('data', chunk => chunks.push(chunk));
      response.on('end', () => {
        try {
          const text = Buffer.concat(chunks).toString('utf8');
          options.success({ statusCode: response.statusCode, data: JSON.parse(text) });
        } catch (error) { options.fail({ errMsg: `response parse: ${error.message}` }); }
      });
    });
    request.on('error', error => options.fail({ errMsg: error.message }));
    request.setTimeout(options.timeout || 8000, () => request.destroy(new Error('request timeout')));
    if (body !== null) request.write(body);
    request.end();
  }
};

function clearSession() {
  wx.removeStorageSync('zhiyue_token');
  wx.removeStorageSync('zhiyue_token_expires_at');
}

function bookingInput(requestId) {
  return {
    venueId: 'ven_dev_room', date: fixture.createSlot.date,
    start: fixture.createSlot.start, end: fixture.createSlot.end,
    purpose: '真实客户端集成测试', capacity: 2, phone: '13800138000', clientRequestId: requestId,
  };
}

test('实际小程序 REST 客户端与本地 HTTP/SQLite 后端端到端联调', async t => {
  let created;
  let beforeAiCount;

  await t.test('wx.login → accessToken → 本人场地分页', async () => {
    const token = await rest.ensureSession();
    assert.ok(token.length >= 32);
    const venues = await rest.getVenues();
    assert.ok(venues.some(venue => venue.id === 'ven_dev_room'));
  });

  await t.test('空档 items 转为页面 slots，目标时段可约', async () => {
    const result = await rest.getAvailability('ven_dev_room', fixture.date, 60);
    const slot = result.slots.find(item => item.start === fixture.createSlot.start);
    assert.equal(slot.available, true);
    assert.equal(slot.date, fixture.date);
  });

  await t.test('真实创建预约并保留契约视图字段', async () => {
    created = await rest.createBooking(bookingInput('live-client-stable-1'));
    assert.equal(created.status, 'PENDING');
    assert.equal(created.start, '10:00');
    assert.equal(created.phone, '138****8000');
    assert.equal(JSON.stringify(created).includes('13800138000'), false);
  });

  await t.test('相同幂等键重放返回同一预约', async () => {
    const replay = await rest.createBooking(bookingInput('live-client-stable-1'));
    assert.equal(replay.id, created.id);
  });

  await t.test('重叠时段由服务端拒绝而不是客户端自判', async () => {
    await assert.rejects(
      () => rest.createBooking(Object.assign(bookingInput('live-client-conflict'), { start: '10:30', end: '11:30' })),
      error => error.code === 'SLOT_CONFLICT' && error.status === 409,
    );
  });

  await t.test('本人预约列表包含脱敏视图和既有测试状态', async () => {
    const items = await rest.listReservations();
    assert.ok(items.some(item => item.id === created.id));
    assert.ok(items.some(item => item.id === fixture.checkin.id));
    assert.ok(items.some(item => item.id === fixture.noShowId && item.status === 'NO_SHOW'));
    assert.equal(JSON.stringify(items).includes('13800138000'), false);
  });

  await t.test('取消在服务端释放占用', async () => {
    const cancelled = await rest.cancel(created.id, '客户端集成测试取消');
    assert.equal(cancelled.status, 'CANCELLED');
    const result = await rest.getAvailability('ven_dev_room', fixture.date, 60);
    assert.equal(result.slots.find(item => item.start === '10:00').available, true);
  });

  await t.test('HMAC qrPayload 在真实签到窗口内签到', async () => {
    const result = await rest.checkIn(fixture.checkin.id, fixture.checkin.qrPayload);
    assert.equal(result.status, 'CHECKED_IN');
    assert.ok(result.checkInAt.endsWith('+08:00'));
  });

  await t.test('真实 NO_SHOW 订单通过客户端提交申诉', async () => {
    const result = await rest.appeal(fixture.noShowId, '客户端集成测试：申请人工复核');
    assert.equal(result.status, 'PENDING');
    assert.equal(result.reservationId, fixture.noShowId);
  });

  await t.test('信用接口转换为滚动爽约和事件视图', async () => {
    const result = await rest.getCredit();
    assert.equal(result.validNoShows, 1);
    assert.equal(result.threshold, 3);
    assert.ok(result.events.some(event => event.reservationId === fixture.noShowId));
  });

  await t.test('AI query 明确降级且不直接创建预约', async () => {
    const before = await rest.listReservations();
    beforeAiCount = before.length;
    const result = await rest.aiQuery('十一点后两个人讨论', { date: fixture.date, durationMinutes: 60 });
    assert.equal(result.degraded, true);
    assert.equal(result.source, 'RULE_FALLBACK');
    assert.equal(result.date, fixture.date);
    assert.ok(Array.isArray(result.candidates));
    assert.ok(result.candidates.every(candidate => candidate.canBook === undefined));
    const after = await rest.listReservations();
    assert.equal(after.length, beforeAiCount);
  });

  await t.test('切换另一微信开发身份后严格隔离本人数据', async () => {
    clearSession();
    loginCode = 'dev:dev-peer';
    const peerItems = await rest.listReservations();
    assert.equal(peerItems.length, 0);
    await assert.rejects(
      () => rest.checkIn(fixture.checkin.id, fixture.checkin.qrPayload),
      error => error.code === 'FORBIDDEN' && error.status === 403,
    );
  });
});
