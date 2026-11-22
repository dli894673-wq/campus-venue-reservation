const { request, ensureSession } = require('../utils/request');
const config = require('../config/index');
const { createRequestId } = require('../utils/request-id');

const SLOT_REASON = {
  OCCUPIED: '该时段已有占用预约',
  MAINTENANCE: '场地维护中',
  CLOSED: '场地未开放',
  OUTSIDE_BOOKING_WINDOW: '超出 168 小时预约窗口'
};

function timePart(value) { return String(value).slice(11, 16); }
function datePart(value) { return String(value).slice(0, 10); }
function isoAt(date, time) { return `${date}T${time}:00+08:00`; }

function normalizeReservation(reservation) {
  return Object.assign({}, reservation, {
    date: datePart(reservation.startAt),
    start: timePart(reservation.startAt),
    end: timePart(reservation.endAt),
    capacity: reservation.attendeeCount,
    phone: reservation.contactPhoneMasked || '未提供'
  });
}

function normalizeCredit(data) {
  const titles = {
    NO_SHOW: '有效爽约', COMPLETION: '正常完成',
    APPEAL_REVERSAL: '申诉通过返还', MANUAL_ADJUSTMENT: '人工调整'
  };
  const suspension = data.suspension || {};
  const rolling = data.rollingNoShow || {};
  return Object.assign({}, data, {
    validNoShows: rolling.count || 0,
    threshold: config.rules.noShowThreshold,
    suspended: Boolean(suspension.active),
    suspendedUntil: suspension.suspendedUntil || null,
    events: (data.recentChanges || []).map(event => Object.assign({}, event, {
      type: event.reason,
      title: titles[event.reason] || event.reason
    }))
  });
}

function normalizeCandidate(candidate) {
  return Object.assign({}, candidate, {
    date: datePart(candidate.startAt),
    start: timePart(candidate.startAt),
    end: timePart(candidate.endAt),
    reason: candidate.explanation
  });
}

function init() { return Promise.resolve(); }
async function getVenues() {
  const data = await request({ path: '/api/venues', data: { openOnly: true, pageSize: 50 } });
  return data.items;
}
async function getAvailability(venueId, date, durationMinutes) {
  const data = await request({ path: `/api/venues/${venueId}/slots`, data: { date, durationMinutes } });
  return Object.assign({}, data, {
    slots: data.items.map(item => Object.assign({}, item, {
      venueId: data.venueId,
      date: data.date,
      start: timePart(item.startAt),
      end: timePart(item.endAt),
      available: item.status === 'AVAILABLE',
      reason: item.reason || SLOT_REASON[item.status] || '当前不可预约'
    }))
  });
}
function createBooking(data) {
  const payload = {
    venueId: data.venueId,
    startAt: data.startAt || isoAt(data.date, data.start),
    endAt: data.endAt || isoAt(data.date, data.end),
    purpose: data.purpose,
    attendeeCount: data.attendeeCount || data.capacity,
    contactPhone: data.contactPhone || data.phone,
    clientRequestId: data.clientRequestId || createRequestId()
  };
  return request({ path: '/api/reservations', method: 'POST', data: payload }).then(normalizeReservation);
}
async function listReservations() {
  const data = await request({ path: '/api/reservations', data: { mine: 1, pageSize: 50 } });
  return data.items.map(normalizeReservation);
}
function cancel(id, reason) {
  return request({ path: `/api/reservations/${id}/cancel`, method: 'POST', data: { reason } }).then(normalizeReservation);
}
function checkIn(id, qrPayload) {
  return request({ path: `/api/reservations/${id}/check-in`, method: 'POST', data: { qrPayload } }).then(normalizeReservation);
}
function appeal(id, reason) {
  return request({ path: `/api/reservations/${id}/appeals`, method: 'POST', data: { reason } });
}
async function getCredit() { return normalizeCredit(await request({ path: '/api/credit/me' })); }
async function aiQuery(text, options = {}) {
  const data = await request({
    path: '/api/ai/slot-query', method: 'POST', timeout: config.aiTimeout,
    data: Object.assign({ query: text }, options)
  });
  const candidates = data.candidates.map(normalizeCandidate);
  const first = candidates[0];
  const durationMinutes = options.durationMinutes || (first
    ? (new Date(first.endAt).getTime() - new Date(first.startAt).getTime()) / 60000 : 60);
  return Object.assign({}, data, {
    candidates,
    date: first ? first.date : options.date,
    durationMinutes,
    notice: data.explanation || 'AI 只解释候选，最终可约性由预约接口重检。'
  });
}

module.exports = {
  init, ensureSession, getVenues, getAvailability, createBooking, listReservations,
  cancel, checkIn, appeal, getCredit, aiQuery,
  _contract: { isoAt, normalizeReservation, normalizeCredit, normalizeCandidate }
};
