const config = require('../config/index');
const mock = require('./mock');
const rest = require('./rest');

// 页面只依赖本模块；切换 Mock/REST 时不修改任何页面代码。
module.exports = config.mode === 'mock' ? mock : rest;
