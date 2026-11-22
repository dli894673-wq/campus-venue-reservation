// 仅用于预约幂等键，不作为身份凭证或安全随机数。
function createRequestId() {
  const random = () => Math.floor((1 + Math.random()) * 0x10000).toString(16).slice(1);
  return `${Date.now().toString(16)}-${random()}-${random()}-${random()}-${random()}`;
}

module.exports = { createRequestId };
