# REST 后端与小程序客户端联调报告

## 范围与结论

- 初次验证日期：2026-11-22；2026-12-10 补充统计、管理员审批／二维码和 AI HTTP 正常路径验证。
- 范围：实际 `miniprogram/services/rest.js`、`miniprogram/utils/request.js` → 本机真实 HTTP 服务 → SQLite；不是仅测试通用 HTTP 客户端，也不是 Mock。
- 后端完整测试：45 项通过，其中 11 项规则单元测试、34 项真实 HTTP 集成测试。
- 小程序单元／契约测试：26 项通过；实际客户端联调：12 个业务场景通过（Node 输出含父测试为 13/13）。
- 并发证据：10 个线程竞争同一场地的重叠时段，恰好 1 个 `201`，其余 9 个为 `SLOT_CONFLICT`，数据库只保留一个占用。
- 本结论仅适用于本地测试环境，不代表 HTTPS 部署、真实微信登录、真机、审核、发布或搜索收录完成。

## 可重复命令

```powershell
py -3 -m unittest discover -s backend -p "test_*.py" -v
py -3 tools/test_miniprogram_rest_integration.py
py -3 tools/validate_miniprogram.py
```

联调脚本使用临时目录、临时 SQLite、随机 QR HMAC 密钥和可变业务时钟。测试结束后停止 HTTP 服务并清理临时文件；不在源码中保存 token、AppSecret、二维码密钥或运行数据库。

## 实际客户端联调场景

| # | 场景 | 实际结果 |
|---:|---|---|
| 1 | `wx.login` → 服务端登录 → `accessToken` → Bearer 场地分页 | 通过 |
| 2 | 空档 `data.items` 转换为页面 `slots` | 通过，保留半开区间和服务端状态 |
| 3 | 创建预约 | 通过，返回 `PENDING`，手机号仅显示掩码 |
| 4 | 相同 `clientRequestId` 重放 | 通过，返回同一预约，不重复占用 |
| 5 | 新幂等键提交重叠时段 | 通过，服务端返回 `409 SLOT_CONFLICT` |
| 6 | 本人预约列表 | 通过，包含脱敏视图，不包含完整手机号 |
| 7 | 开始前取消并释放占用 | 通过，再次查询该时段可约 |
| 8 | HMAC `qrPayload` 在有效窗口内签到 | 通过，状态为 `CHECKED_IN` |
| 9 | 本人 `NO_SHOW` 订单提交申诉 | 通过，申诉状态为 `PENDING` |
| 10 | 信用快照与滚动爽约事件 | 通过，转换为页面所需视图，未用分数代替停权次数 |
| 11 | AI `query` 未配置外部服务时降级 | 通过，返回真实规则候选，不直接创建预约 |
| 12 | 切换另一开发身份 | 通过，本人列表隔离；操作他人预约返回契约规定的 `403 FORBIDDEN` |

## 本轮修复与验证记录

1. REST 客户端统一改用契约字段 `accessToken`、`qrPayload`、`query`；创建预约发送 `startAt/endAt/attendeeCount/contactPhone/clientRequestId`。
2. 在 REST 适配层统一转换场地分页、空档、预约、信用和 AI 候选视图，页面无需依赖服务端私有字段；Mock 行为保持不变。
3. 提交预约页在创建时生成并保留幂等 ID；请求工具处理 token 过期时间与 401 清理。
4. 联调运行器初次因 Windows GBK 无法打印 Node 的 `▶` 而中断，改为 UTF-8 输出后重跑；这不是业务通过证据。
5. 最后一项首次断言误把“他人预约”预期写成 404，按契约修正为实际且正确的 `403 FORBIDDEN` 后重跑，未放宽服务端权限检查。

## 独立安全复核与追加回归

独立只读审查后，又修复并加入测试：信用事件按业务时刻排序（含 0/100 分双向边界）、AI 只读忽略到期占用、手机号幂等摘要改为独立密钥 HMAC、原始 AI query 不外发、外部 AI 文案由服务端安全重写、非创建路径 SQLite busy 返回 503、超大 JSON 整数返回 400、小数秒 `[from,to)` 不截断、HEAD/OPTIONS 不再返回默认 HTML。该轮新增测试与原有测试合计 41 项全部通过；2026-12-10 新功能扩展后的最新总数为 45 项。申诉审核仍不属于本次十项学生端契约，未用直接 SQL 修改状态冒充申诉闭环。

## 2026-12-10 完整闭环与交付扩展

- 新增 `GET /api/statistics/me`；`test_owner_statistics_cover_status_activity_duration_no_show_and_isolation` 覆盖七状态计数、完成分钟、滚动爽约、信用和另一账号隔离。
- 新增管理员审批、驳回及短期二维码签发 HTTP API；`test_complete_http_flow_with_admin_approval_qr_checkin_and_statistics` 不直接 SQL 审批，完整走通创建、审批、签发、签到、完成和统计；`test_admin_rejection_releases_occupancy_and_cannot_be_repeated` 验证释放与重复驳回。
- 新增 `test_real_http_ai_adapter_happy_path_is_structured_and_private`：由本机模拟 AI HTTP 服务验证真实 `HttpAICaller` 请求／响应、Bearer 密钥头、候选结构和隐私，不把模拟供应商写成真实外部联调。
- 新增面向答辩的 `docs/api.md`、`docs/database-design.md`、`docs/ai-log.md`，README 增加架构、环境变量和排错。最新后端 45 项通过，学校文档同步更新为 11 个规则测试＋34 个 HTTP 测试。

## 后端边界

- 已实现：11 个学生端接口及 3 个管理员接口，共 14 个；SQLite 独立连接、`BEGIN IMMEDIATE`、30 分钟唯一占用槽、幂等创建、本人隔离、取消释放、管理员审批／驳回、动态二维码签发与验证、自动爽约／完成、申诉、信用、停权、本人统计、审计与 Outbox 记录、AI 两秒降级及 HTTP 正常路径。
- 真实微信路径只在配置 `WECHAT_APPID` / `WECHAT_APPSECRET` 后调用 `code2session`；本次使用显式开启的本机开发登录码，不冒充真实微信登录成功。
- 尚无 Vue 管理界面、管理员列表／场地配置界面、申诉审核接口、媒体上传、独立状态调度器、Outbox 外部投递、生产限流监控或外部 AI 供应商联调。本机 AI HTTP 模拟正常路径不代表真实供应商验收。
- AppID `wx26eccdf74c0a2424` 已由用户提供；生产仍需配置服务端 AppSecret、绑定微信用户、部署 HTTPS 合法域名并完成真机与平台流程。
