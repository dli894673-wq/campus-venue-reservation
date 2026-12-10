# 微信小程序后端 REST API 契约

> **状态：本地实现与联调已完成，生产部署未完成。** `backend/reservation_api.py` 和 `reservation_service.py` 已实现本文 14 项接口，45 项后端测试及 12 项实际小程序客户端—本地 HTTP/SQLite 联调通过。`backend/app.py` 仍是独立原型预览服务。上述证据不代表生产 HTTPS、真实微信 `code2session`、真机、审核或发布已经完成。
>
> 本文冻结客户端与后续服务端之间的字段和边界；实现前如有变更，应由 4 人小组评审并同步修改客户端、服务端和测试，不得仅靠 mock 静默改变语义。

## 1. 传输、地址与统一返回

### 1.1 基本要求

- 路径前缀为 `/api`，生产环境只使用已配置为微信 `request` 合法域名的真实 HTTPS 服务；本文不提供也不暗示任何真实域名。
- 请求和响应均为 UTF-8 JSON。有请求体时使用 `Content-Type: application/json; charset=utf-8`；成功和错误响应也使用 JSON。
- 路径参数和下文未标注为可选的字段均为必填。字符串先去除首尾空白；空字符串不满足必填要求。
- ID 均为服务端生成的不透明字符串，客户端不得根据格式推断用户身份、学号或数据库自增序号。
- 数组顺序在对应接口中说明；分页接口默认 `page=1`、`pageSize=20`，`pageSize` 最大 50。
- 除 `POST /api/auth/login` 外，本文所有接口都必须鉴权。学生数据以 token 对应的服务端用户身份为准，禁止通过请求体或查询参数指定其他 `userId` 越权读取。

### 1.2 统一响应包

**所有 HTTP 响应均包含且顶层只使用以下三个字段：**

| 字段 | 类型 | 含义 |
|---|---|---|
| `code` | string | 成功固定为 `"OK"`；失败为第 4 节定义的稳定错误码。客户端分支必须依据它，不得解析 `message` |
| `message` | string | 面向用户或开发者的可读说明，可优化文案，不作为程序判断条件 |
| `data` | object / array / null | 成功时为本接口规定的数据；失败时为 `null` 或错误上下文，不得省略 |

成功示例（仅示意数据结构，不是真实服务响应）：

```json
{
  "code": "OK",
  "message": "查询成功",
  "data": {
    "items": [],
    "page": 1,
    "pageSize": 20,
    "total": 0
  }
}
```

错误示例：

```json
{
  "code": "SLOT_CONFLICT",
  "message": "该时段已被占用，请重新选择",
  "data": {
    "requestId": "req_01J...",
    "details": []
  }
}
```

错误 `data` 如非 `null`，结构为：

| 字段 | 类型 | 必填 | 含义 |
|---|---|---|---|
| `requestId` | string | 是 | 服务端请求追踪 ID，用于排障；不能包含 token 或个人信息 |
| `details` | array | 否 | 字段错误列表，元素为 `{ "field": string, "reason": string }`；不得回显密码、完整 token 等秘密 |
| `retryAfterSeconds` | integer | 否 | 限流或临时不可用时的建议等待秒数 |

### 1.3 Bearer token

除登录外，每个请求携带：

```http
Authorization: Bearer <accessToken>
```

- `accessToken` 是登录成功后由服务端签发的不透明字符串，不能由客户端伪造或将微信 `code` 当作长期 token。
- 服务端必须校验签名/有效性、过期时间、账号状态和必要权限。缺少、格式错误、无效 token 返回 `401 UNAUTHORIZED`，过期返回 `401 TOKEN_EXPIRED`。
- 已认证但无资源权限返回 `403 FORBIDDEN`；创建预约时处于停权期返回 `403 BOOKING_SUSPENDED`。
- token 不得写入 URL、页面参数、日志、AI 提示词或 Git。HTTPS 不替代服务端鉴权和本人/场地数据范围过滤。

## 2. 时间、区间与业务状态

### 2.1 Asia/Shanghai 与 ISO 8601

- 所有业务时间以 **`Asia/Shanghai`（UTC+8）**判定，服务器当前时间 `now` 为唯一权威；客户端时钟只用于展示。
- 请求中的时刻字段（`startAt`、`endAt` 等）采用 ISO 8601 且必须显式携带偏移，统一使用 `+08:00`，例如 `2026-11-23T09:00:00+08:00`。不得发送无偏移的本地时刻。
- 响应时刻同样使用带 `+08:00` 的 ISO 8601；数据库可规范化存储，但不得丢失时区语义。
- 仅表示自然日的 `date` 使用 `YYYY-MM-DD`，并解释为 Asia/Shanghai 的自然日；它不是 UTC 日期。
- `durationMinutes` 为整数分钟。所有时间边界、预约窗口、签到窗口、停权和申诉期限均由服务端计算。

### 2.2 半开区间与占用状态

预约和维护区间统一为 **半开区间 `[startAt, endAt)`**：包含开始，不包含结束。两个区间重叠的充要条件为：

```text
a.startAt < b.endAt && b.startAt < a.endAt
```

因此 10:00—11:00 与 11:00—12:00 不冲突；10:00—11:00 与 10:30—11:30 冲突。

| 预约状态 | 含义 | 是否占用场地 |
|---|---|---|
| `PENDING` | 待审批 | 是 |
| `APPROVED` | 已审批 | 是 |
| `CHECKED_IN` | 已签到 | 是 |
| `REJECTED` | 已驳回 | 否 |
| `CANCELLED` | 已取消 | 否 |
| `NO_SHOW` | 已爽约 | 否 |
| `COMPLETED` | 已完成 | 否 |

维护窗口无论是否存在预约都禁止重叠。合法状态流转为：

```text
PENDING    -> APPROVED | REJECTED | CANCELLED
APPROVED   -> CHECKED_IN | CANCELLED | NO_SHOW
CHECKED_IN -> COMPLETED
```

其余状态为终态。申诉单独留痕，不篡改历史预约的 `NO_SHOW` 状态。空档接口的 `AVAILABLE` 只是查询时刻的提示，不是可约承诺，也不能绕过创建事务。

### 2.3 核心时间规则

后续实现应与现有业务规则保持一致：30 分钟粒度，单次 30—120 分钟，默认开放 08:00—22:00，不跨自然日，`now < startAt <= now + 168h`。签到窗口为 `[startAt-15min, startAt+15min)`；到 `startAt+15min` 仍未有效签到的 `APPROVED` 订单由服务端处理为 `NO_SHOW`。

取消要求本人、`PENDING`/`APPROVED` 且 `now < startAt`。爽约申诉窗口为 `[noShowAt, noShowAt+48h)`，每个预约最多一次。滚动 30 天内第 3 次有效爽约触发 7 天停权；停权区间按 `[suspendedFrom, suspendedUntil)` 处理，已有预约不自动取消。

## 3. 通用对象

### 3.1 `Venue`

| 字段 | 类型 | 含义 |
|---|---|---|
| `id` | string | 场地 ID |
| `name` | string | 场地名称 |
| `location` | string | 展示位置 |
| `capacity` | integer | 可容纳人数，正整数 |
| `facilities` | string[] | 设施标签，可为空数组 |
| `openTime` / `closeTime` | string | 默认开放/结束时间，`HH:mm`，按 Asia/Shanghai 解释 |
| `status` | string | `OPEN` 或 `CLOSED`；具体维护冲突仍由 slots/创建接口判断 |
| `granularityMinutes` | integer | 当前为 30 |
| `minDurationMinutes` / `maxDurationMinutes` | integer | 当前为 30 / 120 |
| `requiresApproval` | boolean | 是否需审批；当前创建流程为 `true`，创建后为 `PENDING` |

### 3.2 `Reservation`

| 字段 | 类型 | 含义 |
|---|---|---|
| `id` | string | 预约 ID |
| `venueId` / `venueName` | string | 场地 ID / 展示名称快照 |
| `startAt` / `endAt` | string | ISO 8601 起止时刻，半开区间 |
| `timeZone` | string | 固定为 `Asia/Shanghai` |
| `purpose` | string | 预约用途 |
| `attendeeCount` | integer | 使用人数 |
| `contactPhoneMasked` | string / null | 脱敏联系方式；任何列表均不返回完整手机号 |
| `status` | string | 第 2.2 节状态之一 |
| `createdAt` / `updatedAt` | string | 创建/最近更新时间 |
| `approvedAt` / `rejectedAt` | string / null | 审批通过/驳回时间；未发生为 `null` |
| `cancelledAt` / `cancelReason` | string / null | 取消时间/原因；未取消为 `null` |
| `checkInAt` | string / null | 有效签到时间，未签到为 `null` |
| `noShowAt` | string / null | 服务端判定爽约时间，非爽约为 `null` |
| `version` | integer | 服务端状态版本，每次状态变更递增；客户端不能借此直接改状态 |

创建、查询、取消和签到响应中的预约均使用这一对象，避免各页面自定义相互矛盾的状态字段。

### 3.3 分页对象

```text
{ items, page, pageSize, total }
```

- `items`：对应对象数组；`page`、`pageSize`：实际生效的正整数；`total`：符合过滤条件的非负整数总数。
- 预约列表默认按 `startAt` 降序，再以 `id` 降序保证稳定顺序；场地列表按服务端固定排序并以 `id` 作为稳定次序。

## 4. HTTP 状态与稳定错误码

| HTTP | `code` | 使用场景 |
|---:|---|---|
| 400 | `VALIDATION_ERROR` | JSON、字段、分页或查询参数格式错误；`details` 指出字段 |
| 400 | `INVALID_TIME_RANGE` | 结束不晚于开始、时间偏移缺失或格式合法但区间无效 |
| 400 | `INVALID_GRANULARITY` | 起止/时长未按 30 分钟对齐，或时长小于 30 分钟 |
| 400 | `DURATION_TOO_LONG` | 超过 120 分钟 |
| 400 | `CROSS_DAY_DISABLED` | 起止不在同一 Asia/Shanghai 自然日 |
| 400 | `OUTSIDE_OPENING_HOURS` | 超出场地开放时间 |
| 400 | `START_TIME_PASSED` | 创建时 `startAt <= now` |
| 400 | `BOOKING_WINDOW_EXCEEDED` | `startAt > now + 168h` |
| 400 | `CAPACITY_EXCEEDED` | 人数超过容量或不符合场地限制 |
| 400 | `QR_INVALID` | 二维码无效、伪造、过期或与预约场地不匹配 |
| 401 | `UNAUTHORIZED` | 未提供 token、格式错误、token 无效或登录凭证无效 |
| 401 | `TOKEN_EXPIRED` | token 已过期，客户端应重新登录 |
| 403 | `FORBIDDEN` | 已认证但非本人资源、角色不符、二维码身份不匹配或超出授权数据范围 |
| 403 | `BOOKING_SUSPENDED` | 创建预约时处于有效停权期；不影响查看已有记录 |
| 404 | `VENUE_NOT_FOUND` | 场地不存在或已不可见 |
| 404 | `RESERVATION_NOT_FOUND` | 预约不存在 |
| 409 | `SLOT_CONFLICT` | 与占用状态预约重叠，或并发事务抢占失败 |
| 409 | `MAINTENANCE_CONFLICT` | 与维护窗口重叠 |
| 409 | `VENUE_CLOSED` | 场地在目标时间关闭或不可预约 |
| 409 | `INVALID_STATE_TRANSITION` | 当前状态不允许目标操作，包括重复取消/签到等 |
| 409 | `CANCEL_NOT_ALLOWED` | 状态虽允许展示但已到/超过开始时间等，不满足取消条件 |
| 409 | `CHECKIN_NOT_OPEN` | `now < startAt-15min` |
| 409 | `CHECKIN_EXPIRED` | `now >= startAt+15min`，不得迟到补签 |
| 409 | `APPEAL_WINDOW_EXPIRED` | 已超过 48 小时申诉窗口 |
| 409 | `APPEAL_ALREADY_EXISTS` | 该预约已有申诉，重复提交不成功 |
| 409 | `IDEMPOTENCY_KEY_REUSED` | 同一 `clientRequestId` 被用于不同创建内容 |
| 429 | `RATE_LIMITED` | 登录、创建、签到或 AI 等触发限流；可带 `retryAfterSeconds` |
| 500 | `INTERNAL_ERROR` | 未预期服务端错误；不得泄露堆栈、SQL 或个人数据 |
| 503 | `SERVICE_UNAVAILABLE` | 依赖服务或规则降级本身不可用，可安全重试的读操作可稍后重试 |

未匹配的业务失败不得返回 `code: "OK"`。客户端遇到未知错误码应展示通用失败并保留 `requestId`，不得因无法识别就当作成功。AI 单独超时优先按第 14 节返回 **200 + OK + 降级结果**，不是用 500 假装规则候选。

## 5. `POST /api/auth/login`

使用微信临时登录凭证换取本系统会话。**无需 Bearer token。**

### 请求体

| 字段 | 类型 | 必填 | 约束 |
|---|---|---|---|
| `code` | string | 是 | 当次 `wx.login` 取得的临时凭证，只能按微信规则使用，不能写入日志 |

不接收客户端声明的 `role`、`userId`、信用分或停权状态；这些均由服务端确定。手机号不属于本登录请求的隐式收集字段。

### 成功 `200 OK`

| `data` 字段 | 类型 | 含义 |
|---|---|---|
| `accessToken` | string | 后续 Bearer token |
| `tokenType` | string | 固定为 `Bearer` |
| `expiresIn` | integer | 从响应时刻起的有效秒数，正整数 |
| `expiresAt` | string | ISO 8601 过期时刻 |
| `user` | object | `{ id, displayName, role }`；`id` 为系统用户 ID，`displayName` 为展示名，`role` 为 `STUDENT` / `VENUE_ADMIN` / `COLLEGE_ADMIN` |

不返回微信 `openid`、会话密钥、AppSecret 或完整手机号。

### 特定错误

- `401 UNAUTHORIZED`：临时登录凭证无效、已使用或无法绑定账号；响应不区分可枚举的账号细节。
- `503 SERVICE_UNAVAILABLE`：微信登录依赖暂时不可用，不能由客户端伪造本地正式会话。

## 6. `GET /api/venues`

查询当前用户可查看的场地。需要 Bearer token。

### Query

| 字段 | 类型 | 必填 | 约束 |
|---|---|---|---|
| `keyword` | string | 否 | 名称/位置模糊查询，最长 50 字符 |
| `openOnly` | boolean | 否 | `true` 时只返回 `status=OPEN`，不代表所有时段均可约 |
| `page` / `pageSize` | integer | 否 | 使用通用分页规则 |

### 成功 `200 OK`

`data` 为分页对象，`items` 元素为完整 `Venue`。即使 `openOnly=true`，后续仍需查询 slots 并在创建事务中检查维护与占用。

### 错误

通用 `400`、`401`、`403`、`429`、`500`、`503`。

## 7. `GET /api/venues/{venueId}/slots?date&durationMinutes`

查询某场地、某自然日和指定时长下的候选起止区间。需要 Bearer token。

### 路径与 Query

| 字段 | 位置 | 类型 | 必填 | 约束 |
|---|---|---|---|---|
| `venueId` | path | string | 是 | 场地 ID |
| `date` | query | string | 是 | `YYYY-MM-DD`，Asia/Shanghai 自然日 |
| `durationMinutes` | query | integer | 是 | 30—120 且为 30 的整数倍 |

### 成功 `200 OK`

| `data` 字段 | 类型 | 含义 |
|---|---|---|
| `venueId` | string | 实际查询场地 |
| `date` | string | 实际查询自然日 |
| `durationMinutes` | integer | 实际生效时长 |
| `timeZone` | string | 固定 `Asia/Shanghai` |
| `generatedAt` | string | 服务端生成该快照的时刻 |
| `items` | Slot[] | 按 `startAt` 升序的候选区间 |

`Slot` 字段：

| 字段 | 类型 | 含义 |
|---|---|---|
| `startAt` / `endAt` | string | 带 `+08:00` 的候选半开区间，`endAt-startAt=durationMinutes` |
| `status` | string | `AVAILABLE`、`OCCUPIED`、`MAINTENANCE`、`CLOSED`、`OUTSIDE_BOOKING_WINDOW` 之一 |
| `reason` | string / null | 可公开的原因；`AVAILABLE` 时为 `null`，不得填写其他预约人的姓名、用途或手机号 |

候选起点按 30 分钟网格生成。维护优先于普通占用展示；占用判断包含 `PENDING`、`APPROVED`、`CHECKED_IN`。不得向学生返回造成占用的他人预约对象。

`AVAILABLE` 不保留时段。客户端提交前可重新查询，但创建接口仍必须在事务中重验。

### 错误

`400 VALIDATION_ERROR` / `INVALID_GRANULARITY` / `DURATION_TOO_LONG`、`401`、`403`、`404 VENUE_NOT_FOUND`、`429`、`500`、`503`。

## 8. `POST /api/reservations`

创建本人预约。需要 Bearer token，且必须使用与学生表单相同的规则校验；AI 结果也调用本接口，没有专用绕过通道。

### 请求体

| 字段 | 类型 | 必填 | 约束 |
|---|---|---|---|
| `venueId` | string | 是 | 目标场地 |
| `startAt` / `endAt` | string | 是 | 带 `+08:00` 的 ISO 8601，同一自然日且满足全部时间规则 |
| `purpose` | string | 是 | 1—200 字符，仅用于预约管理，不能包含无关敏感信息 |
| `attendeeCount` | integer | 是 | 1 至场地容量 |
| `contactPhone` | string | 否 | 仅在实际业务确有需要且用户已授权时提交；服务端按合法手机号格式校验并最小化保存 |
| `clientRequestId` | string | 是 | 客户端为一次用户提交生成的 UUID，1—100 字符；网络重试保持相同，新一次业务提交必须更换 |

不得接收 `status`、审批结果、信用分、停权状态、签到时间或由 AI 给出的 `canBook`。这些字段即使被注入也必须拒绝或忽略，并由服务端独立计算。

### 成功 `201 Created`

`data` 为完整 `Reservation`，初始状态为 `PENDING`。`code` 仍为 `OK`。创建即占用区间，等待审批不等于不占位。

同一用户以相同 `clientRequestId` 和相同规范化请求体重试时，返回首次创建的预约，不重复占用或通知；相同键但请求体不同返回 `409 IDEMPOTENCY_KEY_REUSED`。

### 事务与冲突（必须实现）

1. 在**同一数据库事务**中重新校验用户角色、停权、场地状态、开放时间、预约窗口、时长/粒度、容量、维护和占用冲突；不得信任 slots 或 AI 的旧结果。
2. 使用可串行化等效的锁、范围排除约束或等效机制，保证同一 `venueId` 的任意重叠占用区间最多一个事务提交。仅“先 SELECT 无冲突再 INSERT”不合格。
3. 多个并发请求竞争时，最多一个返回 `201`，其余回滚并返回 `409 SLOT_CONFLICT`；维护冲突返回 `409 MAINTENANCE_CONFLICT`。数据库不得留下重复占用或孤立日志。
4. 状态写入、占用、必要的通知 Outbox 和审计日志保持原子一致。相同幂等请求的合法重试不视为冲突。

### 其他错误

`400` 时间/字段/容量错误、`401`、`403 FORBIDDEN` / `BOOKING_SUSPENDED`、`404 VENUE_NOT_FOUND`、`409 VENUE_CLOSED`、`429`、`500`、`503`。

## 9. `GET /api/reservations?mine=1`

只查询 token 对应的本人预约。需要 Bearer token。

### Query

| 字段 | 类型 | 必填 | 约束 |
|---|---|---|---|
| `mine` | string/integer | 是 | 只能为字面量 `1`；缺失或其他值返回 `400`，不得退化为查询全部用户 |
| `status` | string | 否 | 单个第 2.2 节状态；未传表示全部状态 |
| `from` / `to` | string | 否 | 带 `+08:00` 的 ISO 8601；同时提供时 `from < to`，按 `startAt` 落在 `[from,to)` 过滤 |
| `page` / `pageSize` | integer | 否 | 使用通用分页规则 |

服务端必须忽略或拒绝任何额外 `userId`/`studentId` 过滤，不得以此切换本人范围。管理员跨场地查询不属于本接口。

### 成功 `200 OK`

`data` 为分页对象，`items` 为完整 `Reservation` 数组，只包含本人记录。手机号仍为脱敏值，申诉内容不通过此列表暴露给他人。

### 错误

`400 VALIDATION_ERROR` / `INVALID_TIME_RANGE`、`401`、`403`、`429`、`500`、`503`。

## 10. `POST /api/reservations/{id}/cancel`

取消本人预约。需要 Bearer token。

### 路径与请求体

| 字段 | 位置 | 类型 | 必填 | 约束 |
|---|---|---|---|---|
| `id` | path | string | 是 | 预约 ID |
| `reason` | body | string | 是 | 1—200 字符，记录真实取消原因 |

### 成功 `200 OK`

`data` 为更新后的完整 `Reservation`，`status=CANCELLED`，并包含 `cancelledAt`、`cancelReason`。

### 原子性与错误

- 仅本人、`PENDING`/`APPROVED` 且服务器 `now < startAt` 可取消。
- 在同一事务中使用原状态条件更新、释放占用并写审计日志；状态已被其他请求改变时不得重复释放或通知。
- 他人预约：`403 FORBIDDEN`；不存在：`404 RESERVATION_NOT_FOUND`。
- 已到/超过开始时间：`409 CANCEL_NOT_ALLOWED`；重复取消或其他非法状态：`409 INVALID_STATE_TRANSITION`。
- 另有 `400`、`401`、`429`、`500`、`503`。

## 11. `POST /api/reservations/{id}/check-in`

使用动态二维码为本人预约签到。需要 Bearer token。

### 路径与请求体

| 字段 | 位置 | 类型 | 必填 | 约束 |
|---|---|---|---|---|
| `id` | path | string | 是 | 预约 ID |
| `qrPayload` | body | string | 是 | 扫码得到的完整不透明动态凭证，1—4096 字符；不是客户端自报的场地 ID |

客户端可展示本地扫码时间，但服务端不得用它决定签到是否有效，也不得接收客户端指定的 `checkInAt`。

### 成功 `200 OK`

`data` 为更新后的完整 `Reservation`，`status=CHECKED_IN`，`checkInAt` 为服务端落库时刻。

### 原子性与错误

- 仅本人、`APPROVED`、动态二维码有效且与预约/场地/身份匹配，并满足 `startAt-15min <= now < startAt+15min`。
- 签到更新与自动爽约任务必须以状态条件更新形成原子竞争，最多一方成功；不得同时出现有效签到和重复扣分。
- 过早：`409 CHECKIN_NOT_OPEN`；过晚：`409 CHECKIN_EXPIRED`；错误/过期/错场地二维码：`400 QR_INVALID`；他人预约或身份不匹配：`403 FORBIDDEN`。
- 状态不符或重复签到：`409 INVALID_STATE_TRANSITION`；不存在：`404 RESERVATION_NOT_FOUND`。
- 另有 `400 VALIDATION_ERROR`、`401`、`429`、`500`、`503`。

## 12. `POST /api/reservations/{id}/appeals`

对本人 `NO_SHOW` 预约提交一次申诉。需要 Bearer token。

### 路径与请求体

| 字段 | 位置 | 类型 | 必填 | 约束 |
|---|---|---|---|---|
| `id` | path | string | 是 | 预约 ID |
| `reason` | body | string | 是 | 1—1000 字符，说明事实与理由 |
| `evidenceMediaIds` | body | string[] | 否 | 0—3 个由本系统受信任上传流程签发的媒体 ID；媒体上传接口另定，不能传任意外部 URL 让服务端抓取 |

证据不得包含无关人员隐私。服务端应校验媒体归属、类型、大小和访问范围，申诉与证据均不对其他学生公开。

### 成功 `201 Created`

| `data` 字段 | 类型 | 含义 |
|---|---|---|
| `id` | string | 申诉 ID |
| `reservationId` | string | 对应预约 ID |
| `reason` | string | 申诉理由 |
| `evidenceMediaIds` | string[] | 已关联媒体 ID |
| `status` | string | 初始固定 `PENDING`；后续审核状态为 `APPROVED` / `REJECTED` |
| `createdAt` | string | 提交时刻 |
| `reviewedAt` / `reviewComment` | string / null | 审核时间/意见；提交时均为 `null` |

### 边界与错误

- 仅本人、预约为 `NO_SHOW`、`noShowAt <= now < noShowAt+48h` 且尚无申诉时创建。
- 提交申诉只创建 `PENDING` 申诉，**不直接撤销爽约、不返还信用分、不解除停权**。后续由有权限审核人处理；审核通过时才在事务中撤销有效爽约标记、返还 10 分并重算停权，历史预约仍保留 `NO_SHOW`。
- 重复：`409 APPEAL_ALREADY_EXISTS`；超时：`409 APPEAL_WINDOW_EXPIRED`；状态不符：`409 INVALID_STATE_TRANSITION`；他人：`403 FORBIDDEN`；不存在：`404 RESERVATION_NOT_FOUND`。
- 另有 `400`、`401`、`429`、`500`、`503`。

## 13. `GET /api/credit/me`

查询本人信用与停权快照。需要 Bearer token。

无请求体、无用户 ID 参数。

### 成功 `200 OK`

| `data` 字段 | 类型 | 含义 |
|---|---|---|
| `userId` | string | token 对应的本人用户 ID |
| `score` | integer | 当前信用分，0—100 |
| `scoreUpdatedAt` | string | 最近信用变动时刻；无变动时为账号初始化时刻 |
| `rollingNoShow` | object | `{ windowDays: 30, count, asOf }`；`count` 为截至 `asOf` 的滚动 30 天有效爽约次数 |
| `suspension` | object | 见下表，始终返回，未停权时也有对象 |
| `recentChanges` | CreditChange[] | 最近最多 20 条本人信用变动，按 `createdAt` 降序、`id` 降序 |

`suspension`：

| 字段 | 类型 | 含义 |
|---|---|---|
| `active` | boolean | 服务端 `now` 是否处于有效停权区间 |
| `suspendedFrom` / `suspendedUntil` | string / null | 停权起止，半开区间；未停权且无需展示历史时为 `null` |
| `reason` | string / null | 可展示的停权原因 |

`CreditChange`：

| 字段 | 类型 | 含义 |
|---|---|---|
| `id` | string | 信用变动 ID |
| `delta` | integer | 正/负变化值，不为 0 |
| `balanceAfter` | integer | 本次变动后的分数，0—100 |
| `reason` | string | `NO_SHOW`、`COMPLETION`、`APPEAL_REVERSAL` 或 `MANUAL_ADJUSTMENT` |
| `reservationId` / `appealId` | string / null | 关联对象；无关联时为 `null` |
| `createdAt` | string | 变动时刻 |

信用分不替代爽约次数停权规则。正常完成每次加 1 分、有效爽约扣 10 分、分数限制在 0—100，以及申诉通过返还 10 分均须由服务端事务和审计保证，客户端不能提交 `delta`。

### 错误

通用 `401`、`403`、`429`、`500`、`503`。

## 14. `POST /api/ai/slot-query`

以自然语言辅助找位。需要 Bearer token。**AI 只生成候选和解释，不直接判定可约、用户权限或停权状态，也不执行任何写操作。**

### 请求体

| 字段 | 类型 | 必填 | 约束 |
|---|---|---|---|
| `query` | string | 是 | 1—500 字符的自然语言需求，例如偏好日期、时长和场地类型 |
| `date` | string | 否 | 已明确的偏好日期，`YYYY-MM-DD`，按 Asia/Shanghai 解释 |
| `durationMinutes` | integer | 否 | 已明确的偏好时长，30—120 且为 30 的整数倍 |
| `preferredVenueIds` | string[] | 否 | 0—20 个偏好场地 ID；只作为筛选提示，不扩大用户权限 |

不得传入 `userId`、`role`、信用分、停权状态、token、手机号或完整预约记录。服务端用户身份仅来自 Bearer token。`query` 是不可信输入，不能通过提示词让模型调用管理功能或修改数据。

### 成功 `200 OK`（包括 AI 已降级）

| `data` 字段 | 类型 | 含义 |
|---|---|---|
| `candidates` | Candidate[] | 0—20 个候选，按服务端推荐顺序；空数组表示本次未找到候选，不等于永久无场地 |
| `explanation` | string | 对偏好解析、候选理由或降级情况的简要说明，不得写成预约已确认 |
| `degraded` | boolean | 是否使用规则降级 |
| `degradeReason` | string / null | `AI_TIMEOUT`、`AI_UNAVAILABLE`、`AI_INVALID_OUTPUT` 或 `null`；正常时为 `null` |
| `source` | string | 整体来源：`AI` 或 `RULE_FALLBACK` |
| `generatedAt` | string | 服务端生成时刻 |
| `aiElapsedMs` | integer | AI 阶段实际耗时；未调用或调用前失败时为 0，最大不超过超时预算的计时口径 |

`Candidate`：

| 字段 | 类型 | 含义 |
|---|---|---|
| `venueId` / `venueName` | string | 候选场地 ID / 名称 |
| `startAt` / `endAt` | string | 候选半开区间，带 `+08:00` |
| `explanation` | string | 为什么符合偏好；只解释候选，不断言最终可约或已获权限 |

候选不是预约，不占用时段，也不包含 `canBook: true`、审批结论、角色授权、信用/停权判断。客户端可据此跳转普通预约确认页，但仍须重新调用 slots，最终由 `POST /api/reservations` 的事务决定结果。

### 2 秒超时与强制降级

1. 服务端给 AI 调用设置 **2,000 ms 硬超时**；超时、服务不可用或输出未通过结构校验时，立即使用与正常空档查询相同的确定性规则生成候选。
2. 降级成功仍返回 `200`、`code=OK`，设置 `degraded=true`、对应 `degradeReason`、`source=RULE_FALLBACK`，并在 `explanation` 明确说明已降级。不得把 AI 超时写成“没有可约场地”。
3. 小程序配置的 `aiTimeout=2000` 是客户端等待预算，网络耗时可能使客户端先超时。客户端本地超时时应停止等待并使用普通规则查询降级；迟到的 AI 响应不得覆盖更新后的用户条件。
4. 若确定性规则查询也失败，才返回相应的 `503 SERVICE_UNAVAILABLE` 或其他真实错误，不能伪造空候选或成功。
5. AI 模型不得直接访问审批、取消、签到、申诉、信用修改等写能力；提示词、工具描述和返回内容均不能成为授权依据。服务端可用确定性规则过滤明显非法候选，但最终占用与权限仍以正式接口为准。
6. 对外部 AI 服务只发送完成找位所需的最少、去标识化结构化偏好和真实候选；原始 `query` 不外发，外部解释不原样返回，由服务端生成非授权性说明。实际使用情况必须与隐私保护指引一致，密钥只保存在服务端。

### 错误

`400 VALIDATION_ERROR` / `INVALID_GRANULARITY` / `DURATION_TOO_LONG`、`401`、`403`、`404 VENUE_NOT_FOUND`（显式偏好场地不存在时）、`429`、`500`、`503`。AI 单独故障优先降级，不直接返回 500。

## 15. `GET /api/statistics/me`

查询本人预约统计快照。需要学生 Bearer token，无请求体、无 Query；不接受 `userId`／`studentId`。完整请求／响应示例见 [api.md](./api.md) 第 7 节。

服务端先在与后续读取相同的事务中物化到期完成／爽约，再返回：

| `data` 字段 | 类型 | 含义 |
|---|---|---|
| `userId` | string | token 对应的本人用户 ID |
| `asOf` | string | 统计快照时刻，显式 `+08:00` |
| `totalReservations` | integer | 本人全部预约记录数 |
| `byStatus` | object | 固定包含 `PENDING`、`APPROVED`、`CHECKED_IN`、`REJECTED`、`CANCELLED`、`NO_SHOW`、`COMPLETED` 七个非负整数 |
| `activeReservations` | integer | 三种占用状态且 `endAt > asOf` 的本人预约数 |
| `completedMinutes` | integer | 已完成预约的计划时长总和；不是门禁实测时长 |
| `rollingNoShow` | object | 与信用接口一致的 `{windowDays:30,count,asOf}` |
| `creditScore` | integer | 同一事务中的本人当前信用分 |

错误：无参数时仍可能发生通用 `401`、`403`、`503`；携带任何 Query 返回 `400 VALIDATION_ERROR`。统计不改变本人数据范围，也不返回他人预约。

## 16. 管理员审批、驳回与动态二维码

以下接口仅允许 `VENUE_ADMIN` 或 `COLLEGE_ADMIN`，学生调用返回 `403 FORBIDDEN`。完整示例见 [api.md](./api.md) 第 4—5 节。

### 16.1 `POST /api/admin/reservations/{id}/approve`

请求体只能为空 JSON `{}`。仅目标预约存在、状态为 `PENDING`、服务器 `now < startAt`、场地开放且无维护冲突时，使用条件更新改为 `APPROVED`，写 `approvedAt`、递增 `version`，并在同事务写审计和 Outbox。成功 `200` 返回完整 Reservation；状态不符或重复审批为 `409 INVALID_STATE_TRANSITION`。

### 16.2 `POST /api/admin/reservations/{id}/reject`

请求体为 `{ "reason": "1—500 字符驳回原因" }`。仅 `PENDING` 可驳回；成功 `200` 后为 `REJECTED`，写 `rejectedAt`、递增版本、释放占用，并将原因写入审计。重复驳回、审批后再驳回均返回 `409 INVALID_STATE_TRANSITION`。

### 16.3 `POST /api/admin/reservations/{id}/check-in-qr`

请求体只能为空 JSON `{}`。仅 `APPROVED` 且服务器当前时刻位于 `[startAt-15min,startAt+15min)` 时签发，返回：

| `data` 字段 | 类型 | 含义 |
|---|---|---|
| `reservationId` | string | 目标预约 |
| `qrPayload` | string | HMAC-SHA256 动态凭证，绑定预约、预约本人、场地、随机数和过期时刻 |
| `expiresAt` | string | 签发后 300 秒；签到仍须同时满足原签到窗口 |

学生不能签发。过早为 `CHECKIN_NOT_OPEN`，过晚按规则物化爽约后返回 `CHECKIN_EXPIRED`，状态不符为 `INVALID_STATE_TRANSITION`，未配置安全密钥为 `SERVICE_UNAVAILABLE`。二维码签发不等于签到，学生仍须调用第 11 节接口。

## 17. 后续后端验收要点

实现本契约后至少补充以下自动化和真机联调，不以 mock 测试替代：

- 所有成功/失败响应都有 `{code,message,data}`，成功为 `OK`，HTTP 状态与稳定错误码匹配。
- 缺失/过期 token、越权访问、停权创建、`mine` 缺失及伪造 `userId` 均被服务端正确处理。
- 无偏移时间被拒绝；跨天、粒度、时长、168 小时、开放时间和 Asia/Shanghai 边界通过测试。
- 首尾相接不冲突，任意正长度重叠冲突；维护窗口和三种占用状态均生效。
- 至少 10 个并发创建同场地重叠区间，最多一个 `201`，其余为 `409 SLOT_CONFLICT`，数据库只有一条占用记录。
- 取消/签到/自动爽约/完成的状态条件更新原子生效，重复请求不重复释放、加扣分或通知。
- 申诉提交不直接改信用或停权；审核通过后的信用返还和停权重算有独立事务与审计。
- AI 只返回候选和解释，2 秒超时能降级，且任何 AI 候选都不能绕过普通创建接口重新校验。
- 手机号仅按授权与最小必要原则处理，预约列表、slots、日志和 AI 请求不泄露他人或完整敏感信息。
