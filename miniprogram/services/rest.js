const { request, ensureSession } = require('../utils/request');
const config = require('../config/index');

function init() { return Promise.resolve(); }
function getVenues() { return request({ path: '/api/venues' }); }
function getAvailability(venueId, date, durationMinutes) {
  return request({ path: `/api/venues/${venueId}/slots`, data: { date, durationMinutes } });
}
function createBooking(data) { return request({ path: '/api/reservations', method: 'POST', data }); }
function listReservations() { return request({ path: '/api/reservations', data: { mine: 1 } }); }
function cancel(id, reason) { return request({ path: `/api/reservations/${id}/cancel`, method: 'POST', data: { reason } }); }
function checkIn(id, code) { return request({ path: `/api/reservations/${id}/check-in`, method: 'POST', data: { code } }); }
function appeal(id, reason) { return request({ path: `/api/reservations/${id}/appeals`, method: 'POST', data: { reason } }); }
function getCredit() { return request({ path: '/api/credit/me' }); }
function aiQuery(text) {
  return request({ path: '/api/ai/slot-query', method: 'POST', data: { text }, timeout: config.aiTimeout });
}

module.exports = { init, ensureSession, getVenues, getAvailability, createBooking, listReservations, cancel, checkIn, appeal, getCredit, aiQuery };
