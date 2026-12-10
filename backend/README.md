# 后端说明

本目录包含两个互不替代的服务：

- `app.py`：原有的原型预览/健康检查服务，提供 `/api/health` 和 `/api/rules`，保持不修改。
- `reservation_api.py`：按 `docs/miniprogram-api-contract.md` 和 `docs/api.md` 实现的本地 REST 后端原型。仅使用 Python 标准库和 SQLite，不安装第三方依赖。
- `reservation_service.py`：鉴权、二维码、业务状态、事务、信用和 AI 降级的内部服务层。
- `venue_rules.py`：冻结业务规则的参考实现，REST 服务复用其时间校验和半开区间语义。
- `test_venue_rules.py`、`test_reservation_api.py`：规则单元测试与真实 HTTP 集成测试。

## 1. 已实现接口

所有成功和失败响应的顶层均严格为 `{code,message,data}`。除登录外均要求 `Authorization: Bearer <accessToken>`。

| 操作 | 成功状态 | 说明 |
|---|---:|---|
| `POST /api/auth/login` | 200 | 返回契约字段 `accessToken`、`tokenType`、`expiresIn`、`expiresAt`、`user` |
| `GET /api/venues` | 200 | 关键词、开放状态和分页查询 |
| `GET /api/venues/{id}/slots` | 200 | 30 分钟网格、占用/维护/关闭/预约窗口状态 |
| `POST /api/reservations` | 201 | 创建本人 `PENDING` 预约并立即占用，支持 `clientRequestId` 幂等 |
| `GET /api/reservations?mine=1` | 200 | 仅本人预约，支持状态、时间范围和分页过滤 |
| `POST /api/reservations/{id}/cancel` | 200 | 本人、开始前取消，并在事务内释放占用 |
| `POST /api/admin/reservations/{id}/approve` | 200 | 管理员审批待处理预约，校验角色、场地、维护和开始时间 |
| `POST /api/admin/reservations/{id}/reject` | 200 | 管理员填写原因并驳回，原子释放占用 |
| `POST /api/admin/reservations/{id}/check-in-qr` | 200 | 管理员在签到窗口内签发 5 分钟 HMAC 动态二维码 |
| `POST /api/reservations/{id}/check-in` | 200 | 请求字段为 `qrPayload`，校验 HMAC 动态凭证及签到窗口 |
| `POST /api/reservations/{id}/appeals` | 201 | 本人爽约订单 48 小时内最多一次 `PENDING` 申诉 |
| `GET /api/statistics/me` | 200 | 本人七状态数量、有效预约、完成分钟、滚动爽约和信用分 |
| `GET /api/credit/me` | 200 | 本人信用、滚动 30 天爽约、停权和最近变动 |
| `POST /api/ai/slot-query` | 200 | 请求字段为 `query`，只返回真实候选及解释，不创建预约 |

请求体字段严格采用冻结契约：登录响应是 `accessToken`，签到是 `qrPayload`，AI 是 `query`；不增加旧客户端的 `token`、`code`（签到）或 `text` 兼容别名。列表使用契约分页对象，空档位于响应 `data.items`。

## 2. 本地显式开发运行

要求 Python 3.10 或更高版本。在仓库根目录执行：

```powershell
# 开发登录默认关闭，必须显式开启；密钥仅写入当前进程环境，不写入仓库。
$env:RESERVATION_ALLOW_DEV_LOGIN = "1"
$env:QR_HMAC_SECRET = py -3 -c "import secrets; print(secrets.token_urlsafe(48))"
$env:IDEMPOTENCY_HMAC_SECRET = py -3 -c "import secrets; print(secrets.token_urlsafe(48))"

# --seed 只写开发种子，不会隐式开启开发登录。数据库路径可替换。
py -3 backend/reservation_api.py `
  --database "$env:TEMP\campus-reservation-dev.sqlite3" `
  --bind 127.0.0.1 --port 8001 --seed
```

默认监听地址仅为 `127.0.0.1`，默认端口为 `8001`，默认数据库为 `backend/reservation.sqlite3`。也可通过 `RESERVATION_DATABASE` 配置路径。开发登录开启时，服务拒绝绑定非回环地址。

幂等开发种子包含：

- 学生 `usr_dev_student` / 开发登录码 `dev:dev-student`；
- 另一学生 `usr_dev_peer` / 开发登录码 `dev:dev-peer`，用于本人隔离测试；
- 场地管理员 `usr_dev_venue_admin` / 开发登录码 `dev:dev-venue-admin`，用于审批、驳回和二维码签发；
- 场地 `ven_dev_room`、`ven_dev_lab`；
- `ven_dev_room` 在种子生成次日 13:00—14:00 的维护窗口。

登录和查询示例：

```powershell
$login = Invoke-RestMethod -Method Post `
  -Uri "http://127.0.0.1:8001/api/auth/login" `
  -ContentType "application/json; charset=utf-8" `
  -Body '{"code":"dev:dev-student"}'
$headers = @{ Authorization = "Bearer $($login.data.accessToken)" }
Invoke-RestMethod -Uri "http://127.0.0.1:8001/api/venues" -Headers $headers
```

`QR_HMAC_SECRET` 至少 32 字节，只用于受信任服务端签发/校验二维码。动态载荷包含预约、场地、预约本人、随机数和短期过期时间，使用 HMAC-SHA256；未配置安全密钥时签发或签到返回 `503 SERVICE_UNAVAILABLE`，不会退化为接受未签名凭证。管理员可通过 `POST /api/admin/reservations/{id}/check-in-qr` 在签到窗口内签发；部分边界测试也通过内部 `QRCodec.issue` 构造凭证，测试密钥均在运行时随机生成。

原预览服务仍可独立运行：

```powershell
py -3 backend/app.py --port 8000
```

## 3. 登录与环境配置

### 本地开发登录

- `RESERVATION_ALLOW_DEV_LOGIN=1`：显式允许种子用户的 `dev:` 登录码。
- 未设置该变量时，不会伪造本地正式会话；未配置微信时登录返回 `503 SERVICE_UNAVAILABLE`。
- 一旦设置任一微信配置，登录走微信配置校验，不会静默回退到开发登录。

### 真实微信登录

部署版本必须同时配置：

- `WECHAT_APPID`
- `WECHAT_APPSECRET`
- 关闭 `RESERVATION_ALLOW_DEV_LOGIN`

服务端通过 HTTPS 调用微信 `jscode2session`，不返回 `openid`、`session_key` 或 AppSecret。微信 `openid` 必须由受信任的账号绑定流程预先关联到 `users.wechat_openid`；未绑定账号返回 `401 UNAUTHORIZED`。本原型没有提供公开注册或伪造微信身份的旁路。

其他配置：

| 环境变量 | 默认值 | 用途 |
|---|---|---|
| `RESERVATION_TOKEN_TTL_SECONDS` | `7200` | 随机会话有效秒数；数据库仅保存 token 的 SHA-256 哈希 |
| `QR_HMAC_SECRET` | 未配置 | 动态二维码 HMAC 密钥，至少 32 字节 |
| `IDEMPOTENCY_HMAC_SECRET` | 未配置（必填） | 预约幂等请求摘要的独立 HMAC 密钥，至少 32 字节，不与数据库一起保存 |
| `AI_SERVICE_URL` | 未配置 | 可选外部 AI HTTP JSON 服务；未配置时明确返回 `AI_UNAVAILABLE` 降级 |
| `AI_SERVICE_API_KEY` | 未配置 | 可选外部 AI Bearer 密钥，只存在于服务端环境 |
| `RESERVATION_DATABASE` | `backend/reservation.sqlite3` | SQLite 文件路径，CLI `--database` 优先 |

不得提交真实 AppSecret、QR/AI 密钥、token、SQLite 运行数据或 WAL 文件。

## 4. 事务、时间与隐私语义

- 每个 HTTP 工作线程使用独立 SQLite 连接；启用外键、WAL 和 busy timeout，不跨线程共享连接。
- 所有写操作使用 `BEGIN IMMEDIATE`。除事务内冲突检查外，`occupancy_slots` 对 `(venue_id, slot_start)` 有数据库主键约束，每 30 分钟半开区间占用一行。因此并发重叠创建最多一单提交，失败事务不会留下预约、占用、审计或 Outbox 残片。
- `PENDING`、`APPROVED`、`CHECKED_IN` 写入占用槽；取消、爽约和完成原子释放。状态条件更新与版本递增避免重复加扣分。
- 创建、取消、签到、爽约、完成和申诉的审计与必要的 Outbox 记录在同一事务内提交。Outbox 尚未连接外部通知发送器。
- 时间只接受并返回显式 `+08:00` 的 ISO 时刻，自然日固定按 `Asia/Shanghai`。创建事务内重验 30 分钟粒度、30—120 分钟、08:00—22:00、不跨日、`now < startAt <= now+168h`、容量、维护、占用、停权和场地状态。
- 创建幂等键按“本人 + `clientRequestId`”唯一；规范化请求体不同则返回 `409 IDEMPOTENCY_KEY_REUSED`。请求摘要使用独立服务端密钥的 HMAC-SHA256，数据库不保存完整手机号，也不能用掩码和未加盐 SHA-256 离线枚举还原。
- 手机号仅用于经授权提交的可选联系方式，数据库和响应只保留掩码。slots 与 AI 不返回他人预约或手机号。`mine=1` 强制使用 token 身份，`userId`/`studentId` 不能切换范围。
- 申诉证据只接受受信任 `media_objects` 中属于本人、状态有效且类型/大小合规的 ID；任意外部 URL 或未知媒体会被拒绝。本原型未实现媒体上传接口。

爽约和完成由服务端在预约列表、slots、创建、取消、签到、申诉或信用路径中按注入/服务器时钟原子物化。`noShowAt` 固定为 `startAt+15min`，避免延迟处理延长 48 小时申诉窗口。AI 路径保持只读，不触发这些状态写入。后续部署应增加独立调度器定时执行相同事务，而不是依赖后续请求触发。

## 5. AI 两秒降级边界

未配置 `AI_SERVICE_URL` 时直接返回：

- HTTP 200、`code=OK`；
- `degraded=true`、`degradeReason=AI_UNAVAILABLE`、`source=RULE_FALLBACK`、`aiElapsedMs=0`；
- 来自真实 slots 规则的候选和明确降级解释。

配置外部服务后，服务端只发送去标识化的结构化日期、时长、场地偏好及已经由规则查询得到的候选；原始 `query` 不外发，防止用户误贴 token 或手机号造成泄露。也不会发送 token、用户 ID、信用、停权或完整预约记录。AI 阶段硬等待预算为 2,000 ms；超时、不可用、非 JSON/结构非法或虚构候选分别降级为 `AI_TIMEOUT`、`AI_UNAVAILABLE`、`AI_INVALID_OUTPUT`。AI 只能选择／重排真实候选，外部解释不会原样返回，服务端统一生成“未预约、未审批、仍需事务校验”的安全说明；最终仍须调用普通创建接口。

## 6. 测试

在仓库根目录运行完整后端测试：

```powershell
py -3 -m unittest discover -s backend -p "test_*.py" -v
```

当前共 45 项后端测试：11 个规则单元测试、34 个真实 HTTP 集成测试。覆盖登录/鉴权、token 过期、场地和空档、本人隔离、创建与幂等、全部时间边界、相邻可约、维护/重叠冲突、管理员审批/驳回、动态二维码签发、签到、自动爽约、完成、申诉、信用/停权、本人统计，以及 AI 未配置/超时/非法输出降级和真实 HTTP 适配器正常路径。完整主流程测试不直接 SQL 审批。另有 10 线程同时竞争同一场地同一重叠区间，验证恰好一个 201、其余均为 `SLOT_CONFLICT` 且数据库只有一个占用。

所有业务时间由可变注入时钟控制；只有 AI 超时测量使用单调时钟，不依赖当前真实日期。每个测试使用独立临时数据库和运行时随机 QR 密钥。

真实小程序客户端联调：

```powershell
py -3 tools/test_miniprogram_rest_integration.py
```

该脚本启动临时 HTTP 服务与 SQLite，再由 Node.js 加载实际 `miniprogram/services/rest.js` 和 `utils/request.js`，执行 12 个业务场景（Node 测试计数含父测试为 13）：登录、空档、创建、幂等、冲突、本人列表、取消、签到、申诉、信用、AI 降级和另一账号隔离。它不依赖 Mock，也不连接外部网络。

## 7. 尚未部署或联调的范围

本交付是可本地运行、可测试的正式语义**原型**，不是已经部署的生产系统：

- 用户已提供 AppID `wx26eccdf74c0a2424`，但未提供云服务器、HTTPS 证书、微信合法 request 域名或 AppSecret；未做微信 `code2session` 真机联调、上传、审核或发布。
- 已提供管理员审批、驳回和动态二维码签发的 HTTP API，但没有 Vue 管理界面、管理员列表／场地配置界面、申诉审核接口或独立定时任务。部分边界测试夹具仍直接准备 `APPROVED` 状态；完整主流程另有真实管理员 HTTP 审批测试。申诉提交不会直接返分或解除停权。
- 未实现媒体上传、Outbox 外部通知投递、生产级限流、监控和密钥管理服务。
- 外部 AI 服务需按实际供应商协议适配并联调；本机模拟 HTTP 服务的正常 AI 路径已有自动测试，但不代表真实模型供应商验收。未配置时只承诺上述确定性规则降级。
- 小程序已按同一冻结契约完成 REST 适配及本地 HTTP/SQLite 联调，但仍需 HTTPS 合法域名配置、真实微信登录与真机验收，不能以本地测试替代。
