const config = require('./config/index');
const api = require('./services/api');

App({
  globalData: {
    name: '智约·校园空间',
    mode: config.mode,
    rules: config.rules,
    session: null
  },

  onLaunch() {
    // Mock 仅用于开发者工具演示；正式发布必须切换 rest 并完成服务端鉴权。
    if (config.mode === 'mock') {
      api.init();
    }
  }
});
