const api = require('../../services/api');
const format = require('../../utils/format');

const FILTERS = [
  { key: 'ALL', text: '全部' },
  { key: 'PENDING', text: '待审批' },
  { key: 'APPROVED', text: '已审批' },
  { key: 'CHECKED_IN', text: '已签到' },
  { key: 'COMPLETED', text: '已完成' },
  { key: 'NO_SHOW', text: '爽约' }
];

Page({
  data: { filters: FILTERS, active: 'ALL', items: [], filtered: [], loading: true, error: '' },

  onShow() { this.load(); },
  onPullDownRefresh() {
    this.load().finally(() => wx.stopPullDownRefresh());
  },

  async load() {
    this.setData({ loading: true, error: '' });
    try {
      const items = (await api.listReservations()).map(format.decorate);
      this.setData({ items, loading: false });
      this.applyFilter();
    } catch (error) {
      this.setData({ loading: false, error: error.message || '预约加载失败', items: [], filtered: [] });
    }
  },

  changeFilter(event) {
    this.setData({ active: event.currentTarget.dataset.key }, () => this.applyFilter());
  },

  applyFilter() {
    const { items, active } = this.data;
    this.setData({ filtered: active === 'ALL' ? items : items.filter(item => item.status === active) });
  },

  openCheckIn(event) {
    wx.navigateTo({ url: `/pages/checkin/index?id=${event.currentTarget.dataset.id}` });
  },
  openActions(event) {
    wx.navigateTo({ url: `/pages/actions/index?id=${event.currentTarget.dataset.id}` });
  },
  goSearch() { wx.switchTab({ url: '/pages/search/index' }); }
});
