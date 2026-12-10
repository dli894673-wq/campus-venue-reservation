# 智约 REST API 文档

> 本文是本地可运行接口的参数与示例手册；完整冻结语义见 [miniprogram-api-contract.md](./miniprogram-api-contract.md)。示例中的 ID、token、二维码、时刻和 AI 耗时仅用于说明 JSON 结构，不是生产数据或真实联调证据。

- 本地基础地址：`http://127.0.0.1:8001`
- 请求体：UTF-8 JSON，`Content-Type: application/json; charset=utf-8`
- 除登录外均需请求头：`Authorization: Bearer <accessToken>`
- 时间：显式 `+08:00` 的 ISO 8601；自然日：`YYYY-MM-DD`；时区：`Asia/Shanghai`
- 预约与维护均使用半开区间 `[startAt,endAt)`。
- 学生列表、信用和统计只使用 token 对应的本人身份，不能用 `userId`／`studentId` 切换范围。

## 1. 统一响应与错误码

所有正常响应体和非 HEAD 错误响应体顶层均为：

```json
{
  "code": "OK",
  "message": "请求成功",
  "data": {}
}
```

失败示例：

```json
{
  "code": "SLOT_CONFLICT",
  "message": "该时段已被占用，请重新选择",
  "data": {
    "requestId": "req_example"
  }
}
```

`VALIDATION_ERROR` 的 `data.details` 可包含 `{field,reason}`；临时不可用可包含 `retryAfterSeconds`。HEAD 按 HTTP 语义无响应体，但状态与 `Content-Type` 仍为 JSON 错误，不返回默认 HTML。

| HTTP | 稳定错误码 | 含义 |
|---:|---|---|
| 400 | `VALIDATION_ERROR` | JSON、字段、路径、方法、分页或查询参数错误 |
| 400 | `INVALID_TIME_RANGE` | 时间格式、偏移或区间无效 |
| 400 | `INVALID_GRANULARITY` | 未按 30 分钟对齐或时长小于 30 分钟 |
| 400 | `DURATION_TOO_LONG` | 超过 120 分钟 |
| 400 | `CROSS_DAY_DISABLED` | 起止跨自然日 |
| 400 | `OUTSIDE_OPENING_HOURS` | 超出开放时间 |
| 400 | `START_TIME_PASSED` | 开始时间已到或已过 |
| 400 | `BOOKING_WINDOW_EXCEEDED` | 超出 168 小时预约窗口 |
| 400 | `CAPACITY_EXCEEDED` | 人数不在 1 至场地容量之间 |
| 400 | `QR_INVALID` | 二维码伪造、过期、无效或场地不匹配 |
| 401 | `UNAUTHORIZED` | 未登录、凭证无效或账号未绑定 |
| 401 | `TOKEN_EXPIRED` | token 过期，应重新登录 |
| 403 | `FORBIDDEN` | 非本人资源、角色不符或二维码身份不符 |
| 403 | `BOOKING_SUSPENDED` | 停权期间创建预约 |
| 404 | `VENUE_NOT_FOUND` | 场地不存在 |
| 404 | `RESERVATION_NOT_FOUND` | 预约不存在 |
| 409 | `SLOT_CONFLICT` | 与占用预约重叠或并发抢占失败 |
| 409 | `MAINTENANCE_CONFLICT` | 与维护窗口重叠 |
| 409 | `VENUE_CLOSED` | 场地关闭，不能创建或审批 |
| 409 | `INVALID_STATE_TRANSITION` | 当前状态不允许目标操作或重复操作 |
| 409 | `CANCEL_NOT_ALLOWED` | 已到／超过开始时间，不能取消 |
| 409 | `CHECKIN_NOT_OPEN` | 尚未到 `start-15min` |
| 409 | `CHECKIN_EXPIRED` | 已到／超过 `start+15min` |
| 409 | `APPEAL_WINDOW_EXPIRED` | 超过 48 小时申诉窗口 |
| 409 | `APPEAL_ALREADY_EXISTS` | 同一预约已有申诉 |
| 409 | `IDEMPOTENCY_KEY_REUSED` | 同一幂等键对应不同创建内容 |
| 429 | `RATE_LIMITED` | 依赖限流；当前含微信特定限流映射，生产全局限流未部署 |
| 500 | `INTERNAL_ERROR` | 未预期错误，不回显堆栈、SQL 或秘密 |
| 503 | `SERVICE_UNAVAILABLE` | 数据库／微信／密钥等暂时不可用，可按语义重试 |

AI 自身超时、未配置或输出非法通常返回 **200 + OK + 明确降级数据**，不会把规则候选伪装成 AI 结果。

## 2. 登录：`POST /api/auth/login`

### 请求参数

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `code` | string | 是 | 微信当次临时 code；本地开发使用 `dev:dev-student`、`dev:dev-peer` 或 `dev:dev-venue-admin` |

```json
{
  "code": "dev:dev-student"
}
```

### 成功 `200`

```json
{
  "code": "OK",
  "message": "登录成功",
  "data": {
    "accessToken": "example-not-a-real-token",
    "tokenType": "Bearer",
    "expiresIn": 7200,
    "expiresAt": "2026-11-23T10:00:00+08:00",
    "user": {
      "id": "usr_dev_student",
      "displayName": "开发学生",
      "role": "STUDENT"
    }
  }
}
```

不返回 `openid`、`session_key` 或 AppSecret。本地开发登录只在显式开启且绑定回环地址时可用。

## 3. 查询接口组

### 3.1 场地列表：`GET /api/venues`

| Query | 类型 | 必填 | 说明 |
|---|---|---|---|
| `keyword` | string | 否 | 名称／位置模糊查询，最长 50 字符 |
| `openOnly` | boolean | 否 | `true` 时仅开放场地 |
| `page` | integer | 否 | 默认 1 |
| `pageSize` | integer | 否 | 默认 20，最大 50 |

示例：`GET /api/venues?keyword=研讨&openOnly=true&page=1&pageSize=20`

```json
{
  "code": "OK",
  "message": "请求成功",
  "data": {
    "items": [
      {
        "id": "ven_dev_room",
        "name": "创新研讨室",
        "location": "学生活动中心 201",
        "capacity": 8,
        "facilities": ["投影", "白板"],
        "openTime": "08:00",
        "closeTime": "22:00",
        "status": "OPEN",
        "granularityMinutes": 30,
        "minDurationMinutes": 30,
        "maxDurationMinutes": 120,
        "requiresApproval": true
      }
    ],
    "page": 1,
    "pageSize": 20,
    "total": 1
  }
}
```

### 3.2 空档查询：`GET /api/venues/{venueId}/slots`

| 参数 | 位置 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| `venueId` | path | string | 是 | 场地 ID |
| `date` | query | string | 是 | Asia/Shanghai 自然日 |
| `durationMinutes` | query | integer | 是 | 30／60／90／120 |

示例：`GET /api/venues/ven_dev_room/slots?date=2026-11-23&durationMinutes=60`

```json
{
  "code": "OK",
  "message": "请求成功",
  "data": {
    "venueId": "ven_dev_room",
    "date": "2026-11-23",
    "durationMinutes": 60,
    "timeZone": "Asia/Shanghai",
    "generatedAt": "2026-11-22T08:00:00+08:00",
    "items": [
      {
        "startAt": "2026-11-23T09:00:00+08:00",
        "endAt": "2026-11-23T10:00:00+08:00",
        "status": "AVAILABLE",
        "reason": null
      },
      {
        "startAt": "2026-11-23T13:00:00+08:00",
        "endAt": "2026-11-23T14:00:00+08:00",
        "status": "MAINTENANCE",
        "reason": "该时段有场地维护"
      }
    ]
  }
}
```

`status` 为 `AVAILABLE`、`OCCUPIED`、`MAINTENANCE`、`CLOSED` 或 `OUTSIDE_BOOKING_WINDOW`。`AVAILABLE` 不锁位，创建时仍须事务重验。

### 3.3 本人预约列表：`GET /api/reservations?mine=1`

| Query | 类型 | 必填 | 说明 |
|---|---|---|---|
| `mine` | string | 是 | 只能为字面量 `1` |
| `status` | string | 否 | 七种预约状态之一 |
| `from` / `to` | string | 否 | 按 `startAt` 落在 `[from,to)` 过滤，支持小数秒且不会静默截断 |
| `page` / `pageSize` | integer | 否 | 通用分页 |

```json
{
  "code": "OK",
  "message": "请求成功",
  "data": {
    "items": [
      {
        "id": "res_example",
        "venueId": "ven_dev_room",
        "venueName": "创新研讨室",
        "startAt": "2026-11-23T09:00:00+08:00",
        "endAt": "2026-11-23T10:00:00+08:00",
        "timeZone": "Asia/Shanghai",
        "purpose": "课程项目讨论",
        "attendeeCount": 4,
        "contactPhoneMasked": "138****8000",
        "status": "PENDING",
        "createdAt": "2026-11-22T08:00:00+08:00",
        "updatedAt": "2026-11-22T08:00:00+08:00",
        "approvedAt": null,
        "rejectedAt": null,
        "cancelledAt": null,
        "cancelReason": null,
        "checkInAt": null,
        "noShowAt": null,
        "version": 1
      }
    ],
    "page": 1,
    "pageSize": 20,
    "total": 1
  }
}
```

## 4. 预约接口组

### 4.1 创建预约：`POST /api/reservations`

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `venueId` | string | 是 | 目标场地 |
| `startAt` / `endAt` | string | 是 | 同一自然日，30 分钟粒度，30—120 分钟，满足开放及 168 小时窗口 |
| `purpose` | string | 是 | 1—200 字符 |
| `attendeeCount` | integer | 是 | 1 至场地容量 |
| `contactPhone` | string | 否 | 经授权提交；数据库和响应只保留掩码 |
| `clientRequestId` | string | 是 | 1—100 字符；同一次网络重试保持不变，新业务必须更换 |

```json
{
  "venueId": "ven_dev_room",
  "startAt": "2026-11-23T09:00:00+08:00",
  "endAt": "2026-11-23T10:00:00+08:00",
  "purpose": "课程项目讨论",
  "attendeeCount": 4,
  "contactPhone": "13800138000",
  "clientRequestId": "client-example-0001"
}
```

成功 `201`，`data` 为完整 Reservation，初始 `status=PENDING`、`version=1`。示例核心响应：

```json
{
  "code": "OK",
  "message": "预约创建成功",
  "data": {
    "id": "res_example",
    "venueId": "ven_dev_room",
    "venueName": "创新研讨室",
    "startAt": "2026-11-23T09:00:00+08:00",
    "endAt": "2026-11-23T10:00:00+08:00",
    "timeZone": "Asia/Shanghai",
    "purpose": "课程项目讨论",
    "attendeeCount": 4,
    "contactPhoneMasked": "138****8000",
    "status": "PENDING",
    "createdAt": "2026-11-22T08:00:00+08:00",
    "updatedAt": "2026-11-22T08:00:00+08:00",
    "approvedAt": null,
    "rejectedAt": null,
    "cancelledAt": null,
    "cancelReason": null,
    "checkInAt": null,
    "noShowAt": null,
    "version": 1
  }
}
```

创建立即占用时隙。服务端在 `BEGIN IMMEDIATE` 事务内重验规则，并通过 `(venue_id,slot_start)` 唯一约束防止并发重叠；相同本人、相同幂等键和相同规范化内容返回首次结果，相同键不同内容返回 `409 IDEMPOTENCY_KEY_REUSED`。

### 4.2 管理员审批／驳回

仅 `VENUE_ADMIN` 或 `COLLEGE_ADMIN`：

- `POST /api/admin/reservations/{id}/approve`：空 JSON `{}`；仅 `PENDING`、未开始、场地开放且无维护冲突时通过。
- `POST /api/admin/reservations/{id}/reject`：`{"reason":"驳回原因"}`，原因 1—500 字符；释放占用并将原因写入审计。

审批成功 `200` 的 `data.status=APPROVED`，并设置 `approvedAt`、递增 `version`；驳回成功为 `REJECTED` 和 `rejectedAt`。学生调用返回 `403 FORBIDDEN`，重复审批／驳回返回 `409 INVALID_STATE_TRANSITION`。

```json
{
  "code": "OK",
  "message": "审批通过",
  "data": {
    "id": "res_example",
    "status": "APPROVED",
    "approvedAt": "2026-11-22T08:05:00+08:00",
    "version": 2
  }
}
```

> 上例为节省篇幅只展示管理员操作后应重点核对的字段；实际 `data` 与创建接口一样返回完整 Reservation，而不是只返回这四个字段。

## 5. 签到接口组

### 5.1 管理员签发二维码：`POST /api/admin/reservations/{id}/check-in-qr`

仅管理员，请求体为空 JSON `{}`。仅 `APPROVED` 且当前位于 `[start-15min,start+15min)` 时签发。二维码使用 HMAC-SHA256，绑定预约、本人、场地、随机数和 5 分钟过期时间。

```json
{
  "code": "OK",
  "message": "签到二维码签发成功",
  "data": {
    "reservationId": "res_example",
    "qrPayload": "example-payload.example-signature",
    "expiresAt": "2026-11-23T08:50:00+08:00"
  }
}
```

### 5.2 学生签到：`POST /api/reservations/{id}/check-in`

| 参数 | 位置 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| `id` | path | string | 是 | 本人预约 ID |
| `qrPayload` | body | string | 是 | 扫码取得的完整动态凭证，1—4096 字符 |

```json
{
  "qrPayload": "example-payload.example-signature"
}
```

成功 `200` 后 `status=CHECKED_IN`，`checkInAt` 由服务端写入，`version` 递增。重复签到返回 `409`，不允许客户端提交 `checkInAt` 或自报场地／用户。

```json
{
  "code": "OK",
  "message": "签到成功",
  "data": {
    "id": "res_example",
    "status": "CHECKED_IN",
    "checkInAt": "2026-11-23T08:46:00+08:00",
    "version": 3
  }
}
```

> 同样，实际响应包含完整 Reservation。到期完成、爽约和信用变更由服务端事务处理；签到与自动爽约通过状态条件更新竞争，不能同时成功。

## 6. 取消接口组：`POST /api/reservations/{id}/cancel`

| 参数 | 位置 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| `id` | path | string | 是 | 本人预约 ID |
| `reason` | body | string | 是 | 1—200 字符真实取消原因 |

```json
{
  "reason": "课程安排调整"
}
```

仅本人、`PENDING`／`APPROVED` 且服务器 `now < startAt` 可取消。成功 `200` 后状态为 `CANCELLED`，同事务释放全部占用槽、写审计和 Outbox：

```json
{
  "code": "OK",
  "message": "取消成功",
  "data": {
    "id": "res_example",
    "status": "CANCELLED",
    "cancelledAt": "2026-11-22T08:10:00+08:00",
    "cancelReason": "课程安排调整",
    "version": 2
  }
}
```

实际仍返回完整 Reservation。他人预约返回 `403`；不存在返回 `404`；已开始返回 `CANCEL_NOT_ALLOWED`；重复取消返回 `INVALID_STATE_TRANSITION`。

## 7. 统计接口组

### 7.1 本人预约统计：`GET /api/statistics/me`

无请求体、无 Query，尤其不接受 `userId`／`studentId`。统计前先物化到期完成／爽约，再在同一事务中读取本人快照。

```json
{
  "code": "OK",
  "message": "请求成功",
  "data": {
    "userId": "usr_dev_student",
    "asOf": "2026-11-23T11:15:00+08:00",
    "totalReservations": 4,
    "byStatus": {
      "PENDING": 1,
      "APPROVED": 0,
      "CHECKED_IN": 0,
      "REJECTED": 0,
      "CANCELLED": 1,
      "NO_SHOW": 1,
      "COMPLETED": 1
    },
    "activeReservations": 1,
    "completedMinutes": 60,
    "rollingNoShow": {
      "windowDays": 30,
      "count": 1,
      "asOf": "2026-11-23T11:15:00+08:00"
    },
    "creditScore": 90
  }
}
```

- `byStatus` 固定包含全部七种状态，即使计数为 0。
- `activeReservations`：`PENDING`／`APPROVED`／`CHECKED_IN` 且 `endAt > asOf` 的数量。
- `completedMinutes`：已完成预约的计划 `endAt-startAt` 总和，不冒充实际门禁时长。
- `rollingNoShow`：与信用规则一致的滚动 30 天有效爽约；审核通过的申诉是否撤销仍属未实现的审核边界，不能提前假设。

### 7.2 信用统计：`GET /api/credit/me`

无请求体、无用户 ID 参数。返回信用分、停权、滚动爽约和最近最多 20 条变动。

```json
{
  "code": "OK",
  "message": "请求成功",
  "data": {
    "userId": "usr_dev_student",
    "score": 90,
    "scoreUpdatedAt": "2026-11-23T11:15:00+08:00",
    "rollingNoShow": {
      "windowDays": 30,
      "count": 1,
      "asOf": "2026-11-23T11:15:00+08:00"
    },
    "suspension": {
      "active": false,
      "suspendedFrom": null,
      "suspendedUntil": null,
      "reason": null
    },
    "recentChanges": [
      {
        "id": "crd_example",
        "delta": -10,
        "balanceAfter": 90,
        "reason": "NO_SHOW",
        "reservationId": "res_example",
        "appealId": null,
        "createdAt": "2026-11-23T11:15:00+08:00"
      }
    ]
  }
}
```

## 8. 申诉：`POST /api/reservations/{id}/appeals`

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `reason` | string | 是 | 1—1000 字符 |
| `evidenceMediaIds` | string[] | 否 | 最多 3 个本人、受信任、合规的媒体 ID；不是任意外部 URL |

```json
{
  "reason": "已按时到场，现场扫码设备故障",
  "evidenceMediaIds": []
}
```

成功 `201`：

```json
{
  "code": "OK",
  "message": "申诉提交成功",
  "data": {
    "id": "apl_example",
    "reservationId": "res_example",
    "reason": "已按时到场，现场扫码设备故障",
    "evidenceMediaIds": [],
    "status": "PENDING",
    "createdAt": "2026-11-23T12:00:00+08:00",
    "reviewedAt": null,
    "reviewComment": null
  }
}
```

仅本人 `NO_SHOW` 且 `[noShowAt,noShowAt+48h)` 内可提交一次。**本次未实现申诉审核**；提交不会直接撤销爽约、返分或解除停权，测试不会用直接 SQL 修改申诉状态冒充审核完成。

## 9. AI 找位：`POST /api/ai/slot-query`

### 请求参数

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `query` | string | 是 | 1—500 字符自然语言需求；仅服务端使用，原始文本不发给外部 AI |
| `date` | string | 否 | 偏好日期，缺省为服务端明天 |
| `durationMinutes` | integer | 否 | 30／60／90／120，缺省 60 |
| `preferredVenueIds` | string[] | 否 | 最多 20 个场地 ID，不扩大权限 |

```json
{
  "query": "明天找一个一小时研讨空间",
  "date": "2026-11-23",
  "durationMinutes": 60,
  "preferredVenueIds": ["ven_dev_room"]
}
```

正常外部 AI 路径成功 `200`：

```json
{
  "code": "OK",
  "message": "候选查询成功",
  "data": {
    "candidates": [
      {
        "venueId": "ven_dev_room",
        "venueName": "创新研讨室",
        "startAt": "2026-11-23T09:00:00+08:00",
        "endAt": "2026-11-23T10:00:00+08:00",
        "explanation": "符合日期和时长的真实空档快照；仍需重新查询并由创建事务校验。"
      }
    ],
    "explanation": "AI 仅筛选服务端真实候选；候选不代表已预约、已审批或已获授权。",
    "degraded": false,
    "degradeReason": null,
    "source": "AI",
    "generatedAt": "2026-11-22T08:00:00+08:00",
    "aiElapsedMs": 120
  }
}
```

外部服务只收到结构化日期、时长、偏好场地和真实候选，不收到原始 query、Bearer token、用户 ID、手机号、信用或完整预约记录。AI 只能选择／重排候选，外部解释不会原样背书，任何候选都不能直接下单。

未配置、超过 2 秒、请求失败或输出非法时仍返回 `200 + OK`，但明确降级：

```json
{
  "code": "OK",
  "message": "候选查询成功",
  "data": {
    "candidates": [],
    "explanation": "外部 AI 服务未配置或暂不可用，已降级为确定性规则候选；候选不代表已预约。",
    "degraded": true,
    "degradeReason": "AI_UNAVAILABLE",
    "source": "RULE_FALLBACK",
    "generatedAt": "2026-11-22T08:00:00+08:00",
    "aiElapsedMs": 0
  }
}
```

`degradeReason` 为 `AI_UNAVAILABLE`、`AI_TIMEOUT`、`AI_INVALID_OUTPUT` 或 `null`。空数组示例只说明结构；实际规则有候选时会返回真实候选，不会把 AI 故障写成“永久无场地”。

## 10. 本地验收对应关系

| 验证点 | 自动化证据 |
|---|---|
| 完整预约主流程 | `test_complete_http_flow_with_admin_approval_qr_checkin_and_statistics` |
| 并发重叠最多一单 | `test_ten_thread_overlap_race_has_exactly_one_winner` |
| 取消释放占用 | `test_cancel_releases_occupancy_and_enforces_time_and_state` |
| 签到窗口、身份和重复签到 | `test_check_in_window_qr_identity_duplicate_and_occupancy` |
| 统计及本人隔离 | `test_owner_statistics_cover_status_activity_duration_no_show_and_isolation` |
| AI 正常 HTTP 路径和隐私 | `test_real_http_ai_adapter_happy_path_is_structured_and_private` |
| AI 两秒超时降级 | `test_ai_two_second_timeout_falls_back_instead_of_writing` |
| AI 不虚构候选／不谎称预约 | `test_ai_invalid_output_is_rejected_and_valid_output_cannot_invent_slots`、`test_ai_misleading_booking_claims_are_replaced_by_server_explanations` |

这些证据来自本地临时 HTTP/SQLite 服务；生产部署、真实微信和真实 AI 供应商仍需单独验收。
