const config = require('../config/index');
const rules = require('../utils/rules');
const format = require('../utils/format');

const STORAGE_KEY = 'zhiyue_mock_v2';
const USER_ID = 'S01';
let cache = null;

function error(code, message, status = 400) {
  const value = new Error(message);
  value.code = code;
  value.status = status;
  return value;
}

function clone(value) {
  return JSON.parse(JSON.stringify(value));
}

function seed() {
  const tomorrow = format.addDays(format.today(), 1);
  const yesterday = format.addDays(format.today(), -1);
  return {
    version: 2,
    seedDate: format.today(),
    venues: [
      { id: 'V01', name: '笃行楼 A101 研讨间', capacity: 6, open: '08:00', close: '22:00', features: ['安静', '讨论', '电源'], maintenance: [] },
      { id: 'V02', name: '博雅楼 B201 自习室', capacity: 30, open: '08:00', close: '22:00', features: ['安静', '自习'], maintenance: [] },
      { id: 'V03', name: '明德楼 C305 活动室', capacity: 20, open: '08:00', close: '22:00', features: ['讨论', '投影'], maintenance: [{ date: tomorrow, start: '13:00', end: '15:00', reason: '设备维护' }] }
    ],
    reservations: [
      { id: 'R-DEMO-1', userId: USER_ID, venueId: 'V01', venueName: '笃行楼 A101 研讨间', date: tomorrow, start: '10:00', end: '11:00', purpose: '课程项目讨论', capacity: 4, phone: '13800000000', status: 'APPROVED', checkedIn: false },
      { id: 'R-DEMO-2', userId: USER_ID, venueId: 'V02', venueName: '博雅楼 B201 自习室', date: yesterday, start: '10:00', end: '11:00', purpose: '自习', capacity: 1, phone: '13800000000', status: 'COMPLETED', checkedIn: true },
      { id: 'R-DEMO-3', userId: USER_ID, venueId: 'V01', venueName: '笃行楼 A101 研讨间', date: yesterday, start: '14:00', end: '15:00', purpose: '小组讨论', capacity: 3, phone: '13800000000', status: 'NO_SHOW', checkedIn: false },
      { id: 'R-OTHER-1', userId: 'S02', venueId: 'V01', venueName: '笃行楼 A101 研讨间', date: tomorrow, start: '09:00', end: '10:00', status: 'APPROVED', checkedIn: false },
      { id: 'R-OTHER-2', userId: 'S03', venueId: 'V01', venueName: '笃行楼 A101 研讨间', date: tomorrow, start: '13:00', end: '14:00', status: 'PENDING', checkedIn: false },
      { id: 'R-OTHER-3', userId: 'S02', venueId: 'V02', venueName: '博雅楼 B201 自习室', date: tomorrow, start: '15:00', end: '16:00', status: 'CHECKED_IN', checkedIn: true }
    ],
    appeals: [],
    creditEvents: [
      { id: 'E-DEMO-1', reservationId: 'R-DEMO-3', type: 'NO_SHOW', title: '爽约扣分', delta: -10, createdAt: `${yesterday}T15:00:00+08:00` },
      { id: 'E-DEMO-2', reservationId: 'R-DEMO-2', type: 'COMPLETED', title: '正常完成', delta: 1, createdAt: `${yesterday}T11:00:00+08:00` },
      { id: 'E-DEMO-0', reservationId: '', type: 'INITIAL', title: '初始信用分', delta: 0, createdAt: `${yesterday}T08:00:00+08:00` }
    ]
  };
}

function save() {
  wx.setStorageSync(STORAGE_KEY, cache);
}

function addCreditEvent(reservation, type, title, delta) {
  const suffix = `${type}:${reservation.id}`;
  if (cache.creditEvents.some(event => event.uniqueKey === suffix)) return;
  cache.creditEvents.unshift({
    id: `E-${Date.now()}-${cache.creditEvents.length}`,
    uniqueKey: suffix,
    reservationId: reservation.id,
    type,
    title,
    delta,
    createdAt: new Date().toISOString()
  });
}

function sync() {
  const now = new Date();
  cache.reservations.forEach(reservation => {
    if (reservation.userId !== USER_ID) return;
    const startAt = format.combine(reservation.date, reservation.start);
    const endAt = format.combine(reservation.date, reservation.end);
    if (rules.shouldAutoNoShow(startAt, reservation.status, reservation.checkedIn, now)) {
      reservation.status = 'NO_SHOW';
      addCreditEvent(reservation, 'NO_SHOW', '超时未签到，自动记爽约', -10);
    } else if (reservation.status === 'CHECKED_IN' && now >= endAt) {
      reservation.status = 'COMPLETED';
      addCreditEvent(reservation, 'COMPLETED', '正常完成', 1);
    }
  });
}

function load() {
  if (cache) {
    sync();
    save();
    return cache;
  }
  cache = wx.getStorageSync(STORAGE_KEY) || seed();
  if (cache.seedDate !== format.today()) cache = seed();
  sync();
  save();
  return cache;
}

function reply(data) {
  return new Promise(resolve => setTimeout(() => resolve(clone(data)), config.mockLatency));
}

function reject(value) {
  return new Promise((resolve, rejectPromise) => setTimeout(() => rejectPromise(value), config.mockLatency));
}

function init() {
  load();
  return Promise.resolve();
}

function getVenues() {
  return reply(load().venues);
}

function availabilityInternal(venueId, date, durationMinutes) {
  const state = load();
  const venue = state.venues.find(item => item.id === venueId);
  if (!venue) throw error('VENUE_NOT_FOUND', '场地不存在或已下架', 404);
  const duration = Number(durationMinutes);
  const slots = [];
  for (let start = rules.minutes(venue.open); start + duration <= rules.minutes(venue.close); start += 30) {
    const startText = rules.timeText(start);
    const endText = rules.timeText(start + duration);
    const startAt = format.combine(date, startText);
    const endAt = format.combine(date, endText);
    const validation = rules.validateBooking({ date, start: startText, end: endText });
    let available = validation.ok;
    let reason = available ? '' : '不可约';
    if (!validation.ok && ['START_TIME_PASSED', 'BOOKING_WINDOW_EXCEEDED'].includes(validation.code)) reason = '超范围';
    const maintenance = venue.maintenance.find(item => item.date === date && rules.overlaps(startAt, endAt, format.combine(date, item.start), format.combine(date, item.end)));
    if (available && maintenance) {
      available = false;
      reason = '维护';
    }
    const occupied = state.reservations.some(item => item.venueId === venueId && item.date === date && rules.RULES.occupyingStatuses.includes(item.status) && rules.overlaps(startAt, endAt, format.combine(date, item.start), format.combine(date, item.end)));
    if (available && occupied) {
      available = false;
      reason = '已约';
    }
    slots.push({ venueId, venueName: venue.name, date, start: startText, end: endText, available, reason });
  }
  return { date, venueId, venueName: venue.name, durationMinutes: duration, slots };
}

function getAvailability(venueId, date, durationMinutes) {
  try {
    return reply(availabilityInternal(venueId, date, durationMinutes));
  } catch (value) {
    return reject(value);
  }
}

function creditInternal() {
  const state = load();
  const now = new Date();
  const rollingStart = now.getTime() - 30 * 86400000;
  const noShowEvents = state.creditEvents.filter(event => event.type === 'NO_SHOW' && new Date(event.createdAt).getTime() >= rollingStart);
  const score = Math.max(0, Math.min(100, 80 + state.creditEvents.reduce((sum, event) => sum + event.delta, 0)));
  let suspendedUntil = null;
  if (noShowEvents.length >= 3) {
    const third = noShowEvents.map(event => new Date(event.createdAt)).sort((a, b) => a - b)[2];
    const candidate = new Date(third.getTime() + 7 * 86400000);
    if (candidate > now) suspendedUntil = candidate.toISOString();
  }
  return {
    score,
    initialScore: 80,
    validNoShows: noShowEvents.length,
    threshold: 3,
    suspended: Boolean(suspendedUntil),
    suspendedUntil,
    events: state.creditEvents
  };
}

function createBooking(input) {
  try {
    const state = load();
    const credit = creditInternal();
    if (credit.suspended) return reject(error('ACCOUNT_SUSPENDED', '账号处于停权期，请查看恢复时刻', 409));
    const venue = state.venues.find(item => item.id === input.venueId);
    if (!venue) return reject(error('VENUE_NOT_FOUND', '场地不存在或已下架', 404));
    const validation = rules.validateBooking(input);
    if (!validation.ok) return reject(error(validation.code, validation.message));
    const capacity = Number(input.capacity);
    if (!input.purpose || !input.purpose.trim()) return reject(error('INVALID_PURPOSE', '请填写预约用途'));
    if (!Number.isInteger(capacity) || capacity < 1 || capacity > venue.capacity) return reject(error('INVALID_CAPACITY', `人数应为 1—${venue.capacity}`));
    if (!/^1\d{10}$/.test(input.phone || '')) return reject(error('INVALID_PHONE', '请输入 11 位联系电话'));
    const startAt = validation.startAt;
    const endAt = validation.endAt;
    const maintenance = venue.maintenance.find(item => item.date === input.date && rules.overlaps(startAt, endAt, format.combine(input.date, item.start), format.combine(input.date, item.end)));
    if (maintenance) return reject(error('MAINTENANCE_CONFLICT', '预约与维护窗口重叠', 409));
    const conflict = state.reservations.some(item => item.venueId === input.venueId && item.date === input.date && rules.RULES.occupyingStatuses.includes(item.status) && rules.overlaps(startAt, endAt, format.combine(input.date, item.start), format.combine(input.date, item.end)));
    if (conflict) return reject(error('SLOT_CONFLICT', '该时段已被占用，请重新选择', 409));
    const reservation = {
      id: `R-${Date.now()}`,
      userId: USER_ID,
      venueId: venue.id,
      venueName: venue.name,
      date: input.date,
      start: input.start,
      end: input.end,
      purpose: input.purpose.trim(),
      capacity,
      phone: input.phone,
      status: 'PENDING',
      checkedIn: false,
      createdAt: new Date().toISOString()
    };
    state.reservations.unshift(reservation);
    save();
    return reply(reservation);
  } catch (value) {
    return reject(value);
  }
}

function listReservations() {
  const items = load().reservations
    .filter(item => item.userId === USER_ID)
    .sort((a, b) => format.combine(b.date, b.start) - format.combine(a.date, a.start));
  return reply(items);
}

function findOwn(id) {
  const reservation = load().reservations.find(item => item.id === id && item.userId === USER_ID);
  if (!reservation) throw error('RESERVATION_NOT_FOUND', '预约不存在或不属于当前账号', 404);
  return reservation;
}

function cancel(id, reason) {
  try {
    const reservation = findOwn(id);
    if (!['PENDING', 'APPROVED'].includes(reservation.status)) return reject(error('INVALID_STATE_TRANSITION', '当前状态不可取消', 409));
    if (new Date() >= format.combine(reservation.date, reservation.start)) return reject(error('CANCEL_TOO_LATE', '预约开始后不可取消', 409));
    reservation.status = 'CANCELLED';
    reservation.cancelReason = reason || '用户主动取消';
    reservation.cancelledAt = new Date().toISOString();
    save();
    return reply(reservation);
  } catch (value) {
    return reject(value);
  }
}

function checkIn(id, code) {
  try {
    const reservation = findOwn(id);
    if (!code || !code.startsWith(`ZHIYUE:${reservation.venueId}:`)) return reject(error('QR_INVALID', '二维码无效或不属于本场地', 409));
    const result = rules.canCheckIn(format.combine(reservation.date, reservation.start), reservation.status);
    if (!result.ok) return reject(error(result.code, result.message, 409));
    reservation.status = 'CHECKED_IN';
    reservation.checkedIn = true;
    reservation.checkedInAt = new Date().toISOString();
    save();
    return reply(reservation);
  } catch (value) {
    return reject(value);
  }
}

function appeal(id, reason) {
  try {
    const reservation = findOwn(id);
    if (reservation.status !== 'NO_SHOW') return reject(error('INVALID_STATE_TRANSITION', '仅爽约记录可以申诉', 409));
    if (new Date() > format.combine(reservation.date, reservation.end).getTime() + 48 * 3600000) return reject(error('APPEAL_WINDOW_EXCEEDED', '已超过爽约后 48 小时申诉期限'));
    if (load().appeals.some(item => item.reservationId === id)) return reject(error('APPEAL_ALREADY_EXISTS', '该预约已有申诉记录', 409));
    if (!reason || !reason.trim()) return reject(error('INVALID_APPEAL_REASON', '请填写申诉理由'));
    const item = { id: `A-${Date.now()}`, reservationId: id, reason: reason.trim(), status: 'PENDING', createdAt: new Date().toISOString() };
    cache.appeals.unshift(item);
    save();
    return reply(item);
  } catch (value) {
    return reject(value);
  }
}

function getCredit() {
  return reply(creditInternal());
}

function aiQuery(text) {
  try {
    const input = String(text || '');
    if (!input.trim()) return reject(error('INVALID_AI_QUERY', '请输入时间、人数或场地偏好'));
    const state = load();
    let date = format.addDays(format.today(), 1);
    if (input.includes('今天')) date = format.today();
    if (input.includes('后天')) date = format.addDays(format.today(), 2);
    let durationMinutes = 60;
    if (/两小时|2\s*小时|120\s*分钟/.test(input)) durationMinutes = 120;
    if (/半小时|30\s*分钟/.test(input)) durationMinutes = 30;
    if (/90\s*分钟|一个半小时/.test(input)) durationMinutes = 90;
    const chineseNumbers = { 一: 1, 二: 2, 两: 2, 三: 3, 四: 4, 五: 5, 六: 6, 七: 7, 八: 8, 九: 9, 十: 10, 十一: 11, 十二: 12 };
    const capacityMatch = input.match(/(\d{1,2}|[一二两三四五六七八九十]{1,3})\s*(?:个人|人)/);
    const capacity = capacityMatch ? (/^\d+$/.test(capacityMatch[1]) ? Number(capacityMatch[1]) : chineseNumbers[capacityMatch[1]]) : 1;
    const timeMatch = input.match(/(上午|下午|晚上|早上)?\s*(\d{1,2}|[一二两三四五六七八九十]{1,3})\s*[点:：]/);
    let startAfter = null;
    if (timeMatch) {
      let hour = /^\d+$/.test(timeMatch[2]) ? Number(timeMatch[2]) : chineseNumbers[timeMatch[2]];
      if (['下午', '晚上'].includes(timeMatch[1]) && hour < 12) hour += 12;
      startAfter = rules.timeText(hour * 60);
    }
    const candidates = [];
    state.venues.forEach(venue => {
      if (venue.capacity < capacity) return;
      if (input.includes('安静') && !venue.features.includes('安静')) return;
      const result = availabilityInternal(venue.id, date, durationMinutes);
      result.slots.filter(slot => slot.available && (!startAfter || slot.start >= startAfter)).forEach(slot => {
        if (candidates.length < 3) candidates.push(Object.assign({}, slot, { reason: `符合 ${durationMinutes} 分钟、${capacity} 人条件，建议确认后提交` }));
      });
    });
    return reply({ date, durationMinutes, capacity, preference: input.includes('安静') ? '安静' : '', candidates, notice: 'Mock 使用确定性关键词解析，不代表已接入大语言模型。' });
  } catch (value) {
    return reject(value);
  }
}

function resetDemo() {
  cache = seed();
  save();
  return Promise.resolve();
}

module.exports = { init, getVenues, getAvailability, createBooking, listReservations, cancel, checkIn, appeal, getCredit, aiQuery, resetDemo };
