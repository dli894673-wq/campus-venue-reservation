const api = require('../../services/api');
const format = require('../../utils/format');

Page({
  data: {
    reservationId: '', reservation: null, candidates: [],
    code: '', loading: true, submitting: false, error: '', success: null
  },

  onLoad(options) {
    this.setData({ reservationId: options.id || '' });
  },
  onShow() { this.load(); },

  async load() {
    this.setData({ loading: true, error: '' });
    try {
      const items = (await api.listReservations()).map(format.decorate);
      const reservation = items.find(item => item.id === this.data.reservationId) || null;
      this.setData({
        reservation,
        candidates: reservation ? [] : items.filter(item => item.status === 'APPROVED'),
        loading: false
      });
    } catch (error) {
      this.setData({ loading: false, error: error.message || '预约加载失败' });
    }
  },

  select(event) {
    const reservation = this.data.candidates.find(item => item.id === event.currentTarget.dataset.id);
    this.setData({ reservationId: reservation.id, reservation, candidates: [], error: '', success: null });
  },
  onCode(event) { this.setData({ code: event.detail.value }); },

  scan() {
    wx.scanCode({
      onlyFromCamera: false,
      scanType: ['qrCode'],
      success: result => this.setData({ code: result.result, error: '' }),
      fail: error => {
        if (!String(error.errMsg || '').includes('cancel')) {
          wx.showToast({ title: '请使用手动输入完成演示', icon: 'none' });
        }
      }
    });
  },

  async submit() {
    if (!this.data.reservation) return;
    if (!this.data.code.trim()) return this.setData({ error: '请扫码或输入二维码内容' });
    this.setData({ submitting: true, error: '' });
    try {
      const result = await api.checkIn(this.data.reservationId, this.data.code.trim());
      this.setData({ submitting: false, success: result, reservation: format.decorate(result) });
    } catch (error) {
      this.setData({ submitting: false, error: `${error.code || 'ERROR'}：${error.message || '签到失败'}` });
    }
  },

  openActions() { wx.navigateTo({ url: `/pages/actions/index?id=${this.data.reservationId}` }); },
  goList() { wx.switchTab({ url: '/pages/reservations/index' }); }
});
