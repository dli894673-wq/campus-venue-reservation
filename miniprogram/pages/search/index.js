const api = require('../../services/api');
const config = require('../../config/index');
const format = require('../../utils/format');

Page({
  data: {
    isMock: config.mode === 'mock',
    venues: [],
    venueIndex: 0,
    date: format.addDays(format.today(), 1),
    durations: [30, 60, 90, 120],
    durationIndex: 1,
    slots: [],
    searched: false,
    loading: false,
    error: '',
    aiText: '',
    aiCandidates: [],
    aiNotice: '',
    aiFallback: false
  },

  onLoad() {
    api.init();
    this.loadVenues();
  },

  async loadVenues() {
    try {
      const venues = await api.getVenues();
      this.setData({ venues });
      if (venues.length) await this.search();
    } catch (error) {
      this.setData({ error: error.message || '场地加载失败' });
    }
  },

  onVenueChange(event) {
    this.setData({ venueIndex: Number(event.detail.value) }, () => this.search());
  },
  onDateChange(event) {
    this.setData({ date: event.detail.value }, () => this.search());
  },
  onDurationChange(event) {
    this.setData({ durationIndex: Number(event.detail.value) }, () => this.search());
  },
  onAiInput(event) { this.setData({ aiText: event.detail.value }); },

  async search() {
    const { venues, venueIndex, date, durations, durationIndex } = this.data;
    if (!venues.length) return;
    this.setData({ loading: true, error: '', searched: false });
    try {
      const result = await api.getAvailability(venues[venueIndex].id, date, durations[durationIndex]);
      this.setData({ slots: result.slots, searched: true, loading: false });
    } catch (error) {
      this.setData({ loading: false, error: error.message || '空档查询失败', slots: [] });
    }
  },

  selectSlot(event) {
    const slot = this.data.slots[event.currentTarget.dataset.index];
    if (!slot || !slot.available) return;
    this.goBooking(slot);
  },

  goBooking(slot) {
    wx.navigateTo({
      url: `/pages/booking/index?venueId=${slot.venueId}&date=${slot.date}&start=${slot.start}&end=${slot.end}`
    });
  },

  selectCandidate(event) {
    const candidate = this.data.aiCandidates[event.currentTarget.dataset.index];
    if (candidate) this.goBooking(candidate);
  },

  async runAi() {
    const text = this.data.aiText.trim();
    if (!text) {
      wx.showToast({ title: '请先描述时间和需求', icon: 'none' });
      return;
    }
    this.setData({ loading: true, error: '', aiCandidates: [], aiNotice: '', aiFallback: false });
    try {
      const result = await api.aiQuery(text, {
        date: this.data.date,
        durationMinutes: this.data.durations[this.data.durationIndex]
      });
      const durationIndex = Math.max(0, this.data.durations.indexOf(result.durationMinutes));
      this.setData({
        loading: false,
        aiCandidates: result.candidates,
        aiNotice: result.notice || 'AI 只解释数据库返回的候选，最终可约性由预约接口重检。',
        aiFallback: false,
        date: result.date,
        durationIndex
      });
    } catch (error) {
      this.setData({
        loading: false,
        aiFallback: true,
        error: `AI 暂不可用，已切换普通查询：${error.message || '服务超时'}`
      });
      await this.search();
    }
  },

  onShareAppMessage() {
    return { title: '智约·校园共享空间空档查询', path: '/pages/search/index' };
  }
});
