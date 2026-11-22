const api = require('../../services/api');
const rules = require('../../utils/rules');
const { createRequestId } = require('../../utils/request-id');

Page({
  data: {
    venueId: '', venueName: '', capacityLimit: 0,
    date: '', start: '', end: '',
    purpose: '', capacity: '1', phone: '', clientRequestId: '',
    submitting: false, error: '', success: null
  },

  onLoad(options) {
    this.setData({
      venueId: options.venueId || '',
      date: options.date || '',
      start: options.start || '',
      end: options.end || '',
      clientRequestId: createRequestId()
    });
    this.loadVenue();
  },

  async loadVenue() {
    try {
      const venues = await api.getVenues();
      const venue = venues.find(item => item.id === this.data.venueId);
      if (!venue) throw new Error('场地不存在或已下架');
      this.setData({ venueName: venue.name, capacityLimit: venue.capacity });
    } catch (error) {
      this.setData({ error: error.message });
    }
  },

  onPurpose(event) { this.setData({ purpose: event.detail.value }); },
  onCapacity(event) { this.setData({ capacity: event.detail.value }); },
  onPhone(event) { this.setData({ phone: event.detail.value }); },

  async submit() {
    const input = {
      venueId: this.data.venueId,
      date: this.data.date,
      start: this.data.start,
      end: this.data.end,
      purpose: this.data.purpose,
      capacity: Number(this.data.capacity),
      phone: this.data.phone,
      clientRequestId: this.data.clientRequestId
    };
    const validation = rules.validateBooking(input);
    if (!validation.ok) return this.setData({ error: validation.message });
    if (!input.purpose.trim()) return this.setData({ error: '请填写预约用途' });
    if (!Number.isInteger(input.capacity) || input.capacity < 1 || input.capacity > this.data.capacityLimit) {
      return this.setData({ error: `人数应为 1—${this.data.capacityLimit}` });
    }
    if (!/^1\d{10}$/.test(input.phone)) return this.setData({ error: '请输入 11 位联系电话' });

    this.setData({ submitting: true, error: '' });
    try {
      const reservation = await api.createBooking(input);
      this.setData({ submitting: false, success: reservation });
    } catch (error) {
      this.setData({ submitting: false, error: `${error.code || 'ERROR'}：${error.message || '提交失败'}` });
      if (['SLOT_CONFLICT', 'MAINTENANCE_CONFLICT'].includes(error.code)) {
        wx.showModal({ title: '时段已变化', content: '请返回空档查询重新选择。', showCancel: false });
      }
    }
  },

  viewReservations() { wx.switchTab({ url: '/pages/reservations/index' }); },
  backSearch() { wx.switchTab({ url: '/pages/search/index' }); }
});
