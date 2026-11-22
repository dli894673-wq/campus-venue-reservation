const api = require('../../services/api');
const format = require('../../utils/format');

Page({
  data: {
    reservationId: '', reservation: null, loading: true,
    cancelReason: '行程安排有变', appealReason: '',
    submitting: false, error: '', notice: ''
  },

  onLoad(options) { this.setData({ reservationId: options.id || '' }); },
  onShow() { this.load(); },
  onCancelReason(event) { this.setData({ cancelReason: event.detail.value }); },
  onAppealReason(event) { this.setData({ appealReason: event.detail.value }); },

  async load() {
    this.setData({ loading: true, error: '' });
    try {
      const items = await api.listReservations();
      const item = items.find(value => value.id === this.data.reservationId);
      if (!item) throw new Error('预约不存在或不属于当前账号');
      this.setData({ reservation: format.decorate(item), loading: false });
    } catch (error) {
      this.setData({ loading: false, error: error.message || '订单加载失败' });
    }
  },

  confirmCancel() {
    wx.showModal({
      title: '确认取消预约？',
      content: '取消后时段立即释放，本操作不能撤销。',
      confirmText: '确认取消',
      confirmColor: '#B42318',
      success: result => { if (result.confirm) this.cancel(); }
    });
  },

  async cancel() {
    this.setData({ submitting: true, error: '', notice: '' });
    try {
      const reservation = await api.cancel(this.data.reservationId, this.data.cancelReason);
      this.setData({ submitting: false, reservation: format.decorate(reservation), notice: '预约已取消，时段已经释放。' });
    } catch (error) {
      this.setData({ submitting: false, error: `${error.code || 'ERROR'}：${error.message}` });
    }
  },

  async submitAppeal() {
    if (!this.data.appealReason.trim()) return this.setData({ error: '请填写申诉理由' });
    this.setData({ submitting: true, error: '', notice: '' });
    try {
      const result = await api.appeal(this.data.reservationId, this.data.appealReason);
      this.setData({ submitting: false, notice: `申诉已提交，工单号：${result.id}。请等待管理员审核。` });
    } catch (error) {
      this.setData({ submitting: false, error: `${error.code || 'ERROR'}：${error.message}` });
    }
  },

  goList() { wx.switchTab({ url: '/pages/reservations/index' }); }
});
