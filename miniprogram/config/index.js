// 本地演示：mode='mock'；真机/发布：mode='rest'，并配置已加入合法域名的 HTTPS 地址。
module.exports = {
  mode: 'mock',
  apiBaseUrl: 'https://example.invalid',
  requestTimeout: 8000,
  aiTimeout: 2000,
  mockLatency: 120,
  rules: {
    granularityMinutes: 30,
    maxDurationMinutes: 120,
    adjacentGapMinutes: 0,
    bookingWindowHours: 168,
    checkInBeforeMinutes: 15,
    autoReleaseAfterMinutes: 15,
    rollingNoShowDays: 30,
    noShowThreshold: 3,
    suspensionDays: 7,
    appealWindowHours: 48
  }
};
