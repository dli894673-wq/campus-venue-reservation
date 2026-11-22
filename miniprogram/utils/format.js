const STATUS = {
  PENDING: { text: '待审批', tone: 'warning' },
  APPROVED: { text: '已审批', tone: 'primary' },
  CHECKED_IN: { text: '已签到', tone: 'success' },
  COMPLETED: { text: '已完成', tone: 'success' },
  REJECTED: { text: '已驳回', tone: 'muted' },
  CANCELLED: { text: '已取消', tone: 'muted' },
  NO_SHOW: { text: '已爽约', tone: 'danger' }
};

function pad(value) {
  return String(value).padStart(2, '0');
}

function today(date = new Date()) {
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
}

function dateFromKey(dateKey) {
  const [year, month, day] = dateKey.split('-').map(Number);
  return new Date(year, month - 1, day, 12, 0, 0, 0);
}

function addDays(dateKey, amount) {
  const date = dateFromKey(dateKey);
  date.setDate(date.getDate() + amount);
  return today(date);
}

function combine(dateKey, time) {
  const [year, month, day] = dateKey.split('-').map(Number);
  const [hour, minute] = time.split(':').map(Number);
  return new Date(year, month - 1, day, hour, minute, 0, 0);
}

function displayDate(dateKey) {
  const [year, month, day] = dateKey.split('-');
  return `${year}年${Number(month)}月${Number(day)}日`;
}

function displayDateTime(date) {
  return `${today(date)} ${pad(date.getHours())}:${pad(date.getMinutes())}`;
}

function decorate(reservation) {
  return Object.assign({}, reservation, {
    statusText: (STATUS[reservation.status] || {}).text || reservation.status,
    statusTone: (STATUS[reservation.status] || {}).tone || 'muted',
    displayDate: displayDate(reservation.date),
    timeRange: `${reservation.start}—${reservation.end}`,
    canCancel: ['PENDING', 'APPROVED'].includes(reservation.status) && new Date() < combine(reservation.date, reservation.start),
    canCheckIn: reservation.status === 'APPROVED',
    canAppeal: reservation.status === 'NO_SHOW'
  });
}

module.exports = { STATUS, pad, today, addDays, combine, displayDate, displayDateTime, decorate };
