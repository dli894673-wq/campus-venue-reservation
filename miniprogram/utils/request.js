const config = require('../config/index');

class ApiError extends Error {
  constructor(code, message, status = 0) {
    super(message);
    this.code = code || 'NETWORK_ERROR';
    this.status = status;
  }
}

function rawRequest(options) {
  return new Promise((resolve, reject) => {
    wx.request({
      url: `${config.apiBaseUrl}${options.path}`,
      method: options.method || 'GET',
      data: options.data || {},
      timeout: options.timeout || config.requestTimeout,
      header: Object.assign({ 'Content-Type': 'application/json' }, options.header || {}),
      success(response) {
        const payload = response.data || {};
        if (response.statusCode >= 200 && response.statusCode < 300 && payload.code === 'OK') {
          resolve(payload.data);
          return;
        }
        reject(new ApiError(payload.code || 'HTTP_ERROR', payload.message || `请求失败（${response.statusCode}）`, response.statusCode));
      },
      fail(error) {
        reject(new ApiError('NETWORK_ERROR', error.errMsg || '网络不可用，请稍后重试'));
      }
    });
  });
}

let loginPromise = null;
function ensureSession() {
  const cached = wx.getStorageSync('zhiyue_token');
  const expiresAt = wx.getStorageSync('zhiyue_token_expires_at');
  if (cached && (!expiresAt || Date.parse(expiresAt) > Date.now() + 5000)) return Promise.resolve(cached);
  if (cached) {
    wx.removeStorageSync('zhiyue_token');
    wx.removeStorageSync('zhiyue_token_expires_at');
  }
  if (loginPromise) return loginPromise;
  loginPromise = new Promise((resolve, reject) => {
    wx.login({
      success(loginResult) {
        if (!loginResult.code) {
          reject(new ApiError('LOGIN_FAILED', '未获得微信登录凭证'));
          return;
        }
        rawRequest({ path: '/api/auth/login', method: 'POST', data: { code: loginResult.code } })
          .then(session => {
            if (!session || !session.accessToken) throw new ApiError('LOGIN_FAILED', '服务端未返回访问令牌');
            wx.setStorageSync('zhiyue_token', session.accessToken);
            wx.setStorageSync('zhiyue_token_expires_at', session.expiresAt || '');
            resolve(session.accessToken);
          })
          .catch(reject);
      },
      fail() { reject(new ApiError('LOGIN_FAILED', '微信登录失败，请重试')); }
    });
  }).finally(() => { loginPromise = null; });
  return loginPromise;
}

function request(options) {
  if (options.auth === false) return rawRequest(options);
  return ensureSession().then(token => rawRequest(Object.assign({}, options, {
    header: Object.assign({ Authorization: `Bearer ${token}` }, options.header || {})
  }))).catch(error => {
    if (error && error.status === 401) {
      wx.removeStorageSync('zhiyue_token');
      wx.removeStorageSync('zhiyue_token_expires_at');
    }
    throw error;
  });
}

module.exports = { ApiError, request, ensureSession };
