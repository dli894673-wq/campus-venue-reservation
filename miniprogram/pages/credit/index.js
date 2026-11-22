const api = require('../../services/api');

Page({
  data: {
    score: 80, validNoShows: 0, threshold: 3, progress: 0,
    suspended: false, suspendedText: '', events: [], loading: true, error: ''
  },

  onShow() { this.load(); },

  async load() {
    this.setData({ loading: true, error: '' });
    try {
      const result = await api.getCredit();
      const events = result.events.map(event => ({
        ...event,
        displayTime: String(event.createdAt).slice(0, 16).replace('T', ' '),
        deltaText: event.delta > 0 ? `+${event.delta}` : String(event.delta),
        tone: event.delta > 0 ? 'success-text' : event.delta < 0 ? 'danger-text' : 'muted'
      }));
      this.setData({
        score: result.score,
        validNoShows: result.validNoShows,
        threshold: result.threshold,
        progress: Math.min(100, result.validNoShows / result.threshold * 100),
        suspended: result.suspended,
        suspendedText: result.suspendedUntil ? String(result.suspendedUntil).slice(0, 16).replace('T', ' ') : '',
        events,
        loading: false
      });
    } catch (error) {
      this.setData({ loading: false, error: error.message || '信用记录加载失败' });
    }
  },

  openAppeal(event) {
    wx.navigateTo({ url: `/pages/actions/index?id=${event.currentTarget.dataset.id}` });
  }
});
