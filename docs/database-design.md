# 数据库设计（当前 SQLite 原型）

## 1. 文档范围与实现结论

本文依据以下两个文件的实际实现整理：

- [backend/reservation_service.py](../backend/reservation_service.py)：建表 SQL、索引、连接、事务、认证、预约状态流转、信用账本、审计和 Outbox 落库。
- [backend/venue_rules.py](../backend/venue_rules.py)：30 分钟粒度、预约时长、预约窗口、半开区间重叠和签到窗口规则。

**当前实现是仅使用 Python 标准库 `sqlite3` 的单机 SQLite 原型，不是 MySQL 设计，也不代表已经存在真实生产部署。** 本文将数据库强制约束与 Python 业务规则分开描述；代码中未出现的调度器、消息消费者、高可用集群、对象存储和生产运维体系均不视为已经实现。

模式初始化使用 `CREATE TABLE IF NOT EXISTS` / `CREATE INDEX IF NOT EXISTS`，共 **11 张业务表、7 个显式命名索引**。数据库文件路径由 `ReservationService(database_path=...)` 传入，本文不假定某个固定文件名。

## 2. 架构、SQLite、WAL 与事务基础

### 2.1 连接模型

- 每次 `connect()` 创建一个新的 SQLite 连接，设置 `isolation_level=None`，即由服务显式控制事务；连接不跨 HTTP 工作线程共享，`check_same_thread=True`。
- 每个连接都执行 `PRAGMA foreign_keys = ON`，因此通过本服务连接执行的写入会检查外键。
- `sqlite3.connect(..., timeout=database_timeout)` 与 `PRAGMA busy_timeout` 使用同一配置，默认均为 **10 秒**。锁等待不是无限等待，超时后仍可能得到 `database is locked` / `busy`。
- 普通 `read_connection()` 不显式开启事务。同一读操作中的多条 SQL 不应被理解为必然共享一个可重复读快照。
- 业务写入统一经过 `write_transaction()`：开启新连接，执行 `BEGIN IMMEDIATE`，正常退出时 `COMMIT`，任何异常时 `ROLLBACK`，最后关闭连接。
- 建表初始化是独立过程：它在初始化连接上设置 PRAGMA 并执行 `executescript`，不能等同于带版本号的迁移系统。

### 2.2 WAL 的实际配置与边界

初始化时执行：

```sql
PRAGMA journal_mode = WAL;
PRAGMA synchronous = NORMAL;
```

其含义和限制如下：

1. 对文件型 SQLite 数据库，WAL 通常允许读者读取一致的旧快照，同时由一个写者写入；**WAL 不允许多个写者并发提交**。读事务、检查点和 `-wal` / `-shm` 文件需要纳入运维管理。
2. `journal_mode=WAL` 是数据库级持久属性，但不能把该说法套用到 `:memory:` 等不支持 WAL 的目标。
3. `synchronous=NORMAL` 是**连接级设置**，这里只设置在初始化连接上。后续 `connect()` 没有重复设置它，因此不能声称所有业务连接都统一运行于 `NORMAL`；它们的实际持久化级别取决于 SQLite 默认配置。
4. 若在 WAL + `synchronous=NORMAL` 的连接上写入，断电或操作系统崩溃时可能丢失最近已提交事务，但仍应保持数据库结构一致；进程崩溃、操作系统崩溃和断电的风险并不相同。
5. 直接复制正在写入的主数据库文件可能漏掉 WAL 中的已提交页。在线备份应使用 SQLite Backup API 或受控的 SQLite 备份机制，而不是任意复制三个文件。
6. `:memory:` 不适合作为本服务多连接设计的持久化配置：每个新连接都会看到独立的内存数据库，初始化连接关闭后，其内容不会自然共享给后续连接。

### 2.3 为什么使用 `BEGIN IMMEDIATE`

`BEGIN IMMEDIATE` 在事务开始时就取得写事务资格，而不是等第一条 `INSERT` / `UPDATE` 才升级为写事务。结合 WAL，它产生以下效果：

- 同一数据库的写事务被串行化；后到的写者等待或超时，读者通常仍可读取 WAL 快照。
- 创建预约中的“查询幂等记录／处理到期状态／检查维护和空档／插入预约及占用槽／写审计和 Outbox”不会被另一个本服务写事务插入到检查与写入之间。
- 它降低了 `SELECT` 后再 `INSERT` 的竞态，但**唯一约束仍是最终防线**，因为数据库必须能拒绝任何绕过预检或来自其他写入方的重复占用。

创建预约会把锁相关的 `sqlite3.OperationalError` 映射为 `SERVICE_UNAVAILABLE`；HTTP 分发层也集中捕获其他入口的 SQLite `OperationalError` 并返回 503。当前没有自动重试或指数退避，客户端只能依据语义稍后重试。

## 3. Mermaid ER 图

实线关系对应已声明外键；虚线关系只表示字段的逻辑关联，`audit_logs` 和 `outbox_events` 没有声明这些外键。

```mermaid
erDiagram
    users ||--o{ reservations : "reservations.user_id"
    venues ||--o{ reservations : "reservations.venue_id"
    venues ||--o{ maintenance_windows : "maintenance_windows.venue_id"
    venues ||--o{ occupancy_slots : "occupancy_slots.venue_id"
    reservations ||--o{ occupancy_slots : "occupancy_slots.reservation_id"
    users ||--o{ access_tokens : "access_tokens.user_id"
    users ||--o{ media_objects : "media_objects.user_id"
    reservations ||--o| appeals : "appeals.reservation_id UNIQUE"
    users ||--o{ appeals : "appeals.user_id"
    users ||--o{ credit_changes : "credit_changes.user_id"
    reservations |o--o{ credit_changes : "credit_changes.reservation_id 可空"
    appeals |o--o{ credit_changes : "credit_changes.appeal_id 可空"
    users |o..o{ audit_logs : "actor_user_id 逻辑关联，可空"
    reservations |o..o{ audit_logs : "reservation_id 逻辑关联，可空"
    reservations |o..o{ outbox_events : "reservation_id 逻辑关联"
```

外键缺失不会造成“自动补充索引”：SQLite 不会自动为每个外键子列建立查询索引，现有索引见第 6 节。

## 4. 逐表字段设计

以下“整数布尔”只是 SQLite `INTEGER` 语义；除明确写出的 `CHECK` 外，数据库不会自动把取值限制为 `0/1`。所有时间字段均为 `TEXT`，应用写入规范见第 8 节。

### 4.1 `users`：账号、角色、信用与停权（12 字段）

| 字段 | 类型 | 空值／默认 | 约束与含义 |
|---|---|---|---|
| `id` | TEXT | 主键；SQL 未另写 `NOT NULL` | 用户 ID，主键。SQLite 行表中 `TEXT PRIMARY KEY` 不等于 `INTEGER PRIMARY KEY` 别名，服务始终使用非空 ID。 |
| `display_name` | TEXT | NOT NULL | 展示名称。 |
| `role` | TEXT | NOT NULL | `CHECK` 限定 `STUDENT`、`VENUE_ADMIN`、`COLLEGE_ADMIN`。 |
| `active` | INTEGER | NOT NULL，默认 `1` | 账号是否启用；登录和认证按真值判断，数据库未限制只能为 `0/1`。 |
| `wechat_openid` | TEXT | 可空，`UNIQUE` | 微信身份标识；当前按原值保存，属于敏感身份关联数据。多个 `NULL` 不冲突。 |
| `dev_login_code` | TEXT | 可空，`UNIQUE` | 本地开发登录代码；当前按原值保存，多个 `NULL` 不冲突。 |
| `credit_score` | INTEGER | NOT NULL，默认 `100` | 当前信用分，`CHECK (credit_score BETWEEN 0 AND 100)`。 |
| `credit_updated_at` | TEXT | NOT NULL | 信用分最后业务变更时间。 |
| `suspended_from` | TEXT | 可空 | 停权开始时刻。 |
| `suspended_until` | TEXT | 可空 | 停权结束时刻。 |
| `suspension_reason` | TEXT | 可空 | 停权原因文本。 |
| `created_at` | TEXT | NOT NULL | 账号创建时刻。 |

停权是否有效由应用按 `suspended_from <= now < suspended_until` 判断；数据库没有要求三个停权字段同时为空或同时非空。

### 4.2 `venues`：场地主数据（9 字段）

| 字段 | 类型 | 空值／默认 | 约束与含义 |
|---|---|---|---|
| `id` | TEXT | 主键 | 场地 ID。 |
| `name` | TEXT | NOT NULL | 场地名称；预约创建时还会复制到预约快照。 |
| `location` | TEXT | NOT NULL | 位置描述。 |
| `capacity` | INTEGER | NOT NULL | 容纳人数，`CHECK (capacity > 0)`。 |
| `facilities_json` | TEXT | NOT NULL | 设施 JSON；应用读取时 `json.loads`，数据库没有 JSON 有效性约束。 |
| `open_time` | TEXT | NOT NULL | 当日开放时间，应用用 `time.fromisoformat` 解析；开发种子为 `08:00`。 |
| `close_time` | TEXT | NOT NULL | 当日关闭时间；开发种子为 `22:00`，数据库未校验其与开放时间的关系。 |
| `status` | TEXT | NOT NULL | `CHECK` 限定 `OPEN`、`CLOSED`。 |
| `requires_approval` | INTEGER | NOT NULL，默认 `1` | 映射为 API 的 `requiresApproval` 布尔值；数据库未限制只能为 `0/1`。 |

### 4.3 `maintenance_windows`：维护窗口（4 字段）

| 字段 | 类型 | 空值／默认 | 约束与含义 |
|---|---|---|---|
| `id` | TEXT | 主键 | 维护窗口 ID。 |
| `venue_id` | TEXT | NOT NULL | 外键引用 `venues(id)`。 |
| `start_at` | TEXT | NOT NULL | 维护开始时刻，包含边界。 |
| `end_at` | TEXT | NOT NULL | 维护结束时刻，不包含边界。 |

数据库未强制 `start_at < end_at`，重叠判断由应用完成。

### 4.4 `reservations`：预约主记录与幂等记录（21 字段）

| 字段 | 类型 | 空值／默认 | 约束与含义 |
|---|---|---|---|
| `id` | TEXT | 主键 | 预约 ID，服务生成 `res_` 加随机值。 |
| `user_id` | TEXT | NOT NULL | 外键引用 `users(id)`，预约所有者。 |
| `venue_id` | TEXT | NOT NULL | 外键引用 `venues(id)`。 |
| `venue_name` | TEXT | NOT NULL | 创建时的场地名称快照，不随场地改名自动更新。 |
| `start_at` | TEXT | NOT NULL | 预约开始时刻，包含边界。 |
| `end_at` | TEXT | NOT NULL | 预约结束时刻，不包含边界。 |
| `purpose` | TEXT | NOT NULL | 用途；创建入口要求去首尾空白后 1—200 字符。 |
| `attendee_count` | INTEGER | NOT NULL | 使用人数；应用限制 `1..venue.capacity`，表内没有对应 `CHECK`。 |
| `contact_phone_masked` | TEXT | 可空 | 仅保存脱敏手机号，不保存原始手机号。 |
| `status` | TEXT | NOT NULL | 七种预约状态，见第 7 节。 |
| `created_at` | TEXT | NOT NULL | 创建时刻。 |
| `updated_at` | TEXT | NOT NULL | 最近一次状态更新处理时刻。 |
| `approved_at` | TEXT | 可空 | 审批时刻；由 `review_reservation(..., decision='APPROVE')` 在审批事务中写入。 |
| `rejected_at` | TEXT | 可空 | 驳回时刻；由 `review_reservation(..., decision='REJECT')` 在驳回事务中写入。 |
| `cancelled_at` | TEXT | 可空 | 取消时刻。 |
| `cancel_reason` | TEXT | 可空 | 取消原因，创建取消请求时要求 1—200 字符。 |
| `check_in_at` | TEXT | 可空 | 实际签到处理时刻。 |
| `no_show_at` | TEXT | 可空 | 爽约业务事件时刻，即 `start_at + 15 分钟`，不是任务扫描时刻。 |
| `version` | INTEGER | NOT NULL，默认 `1` | 成功状态变更时由服务加一；当前更新并未以客户端提供的版本做通用 CAS 校验。 |
| `client_request_id` | TEXT | NOT NULL | 客户端幂等键；与 `user_id` 组成唯一约束。 |
| `request_hash` | TEXT | NOT NULL | 规范化创建内容的 HMAC-SHA256 十六进制摘要，不是明文手机号哈希。 |

表级约束为 `UNIQUE(user_id, client_request_id)`。表内没有 `CHECK (start_at < end_at)` 或时间格式约束，这些依赖创建事务中的应用校验。

### 4.5 `occupancy_slots`：30 分钟占用槽（3 字段）

| 字段 | 类型 | 空值／默认 | 约束与含义 |
|---|---|---|---|
| `venue_id` | TEXT | NOT NULL | 外键引用 `venues(id)`；复合主键的一部分。 |
| `slot_start` | TEXT | NOT NULL | 一个 30 分钟槽的开始时刻；复合主键的一部分。 |
| `reservation_id` | TEXT | NOT NULL | 外键引用 `reservations(id)`，`ON DELETE CASCADE`。 |

`PRIMARY KEY(venue_id, slot_start)` 加 `WITHOUT ROWID` 是防重复占用的核心：同一场地同一槽只能属于一个预约。槽表按主键组织存储，不另设代理 `id`。

### 4.6 `access_tokens`：访问令牌哈希（4 字段）

| 字段 | 类型 | 空值／默认 | 约束与含义 |
|---|---|---|---|
| `token_hash` | TEXT | 主键 | 原始 Bearer token 的 SHA-256 十六进制摘要；原值不落库。 |
| `user_id` | TEXT | NOT NULL | 外键引用 `users(id)`。 |
| `created_at` | TEXT | NOT NULL | 签发时刻。 |
| `expires_at` | TEXT | NOT NULL | 过期时刻；认证条件为 `now < expires_at`。 |

### 4.7 `media_objects`：申诉媒体元数据（5 字段）

| 字段 | 类型 | 空值／默认 | 约束与含义 |
|---|---|---|---|
| `id` | TEXT | 主键 | 媒体对象 ID。 |
| `user_id` | TEXT | NOT NULL | 外键引用 `users(id)`，用于本人所有权校验。 |
| `media_type` | TEXT | NOT NULL | 媒体 MIME 类型；表内无枚举约束。 |
| `size_bytes` | INTEGER | NOT NULL | 字节数；表内无正数或上限约束。 |
| `status` | TEXT | NOT NULL | 上传状态；表内无枚举约束，申诉只信任 `READY`。 |

该表只描述元数据，不包含媒体二进制、存储键、校验和或病毒扫描结果。申诉时应用仅接受本人、`READY`、`image/jpeg` / `image/png` 且 `0 < size_bytes <= 10 MiB` 的对象。

### 4.8 `appeals`：爽约申诉（9 字段）

| 字段 | 类型 | 空值／默认 | 约束与含义 |
|---|---|---|---|
| `id` | TEXT | 主键 | 申诉 ID。 |
| `reservation_id` | TEXT | NOT NULL，`UNIQUE` | 外键引用 `reservations(id)`；一个预约最多一条申诉。 |
| `user_id` | TEXT | NOT NULL | 外键引用 `users(id)`；创建时还必须等于预约所有者。 |
| `reason` | TEXT | NOT NULL | 申诉理由；创建入口要求 1—1000 字符。 |
| `evidence_json` | TEXT | NOT NULL | 媒体 ID 数组 JSON；应用限制最多 3 个且不重复。 |
| `status` | TEXT | NOT NULL | `CHECK` 限定 `PENDING`、`APPROVED`、`REJECTED`。 |
| `created_at` | TEXT | NOT NULL | 申诉创建时刻。 |
| `reviewed_at` | TEXT | 可空 | 审核时刻。 |
| `review_comment` | TEXT | 可空 | 审核意见。 |

所检查服务文件只实现创建 `PENDING` 申诉，没有审核状态更新路径。

### 4.9 `credit_changes`：信用分变更账本（8 字段）

| 字段 | 类型 | 空值／默认 | 约束与含义 |
|---|---|---|---|
| `id` | TEXT | 主键 | 信用变更 ID。 |
| `user_id` | TEXT | NOT NULL | 外键引用 `users(id)`。 |
| `delta` | INTEGER | NOT NULL | 实际变化量，`CHECK (delta != 0)`；经过 0—100 截断后无实际变化则不记账。 |
| `balance_after` | INTEGER | NOT NULL | 变更后余额，`CHECK (balance_after BETWEEN 0 AND 100)`。 |
| `reason` | TEXT | NOT NULL | `NO_SHOW`、`COMPLETION`、`APPEAL_REVERSAL`、`MANUAL_ADJUSTMENT`。 |
| `reservation_id` | TEXT | 可空 | 外键引用 `reservations(id)`，数据库未要求特定原因必须填写。 |
| `appeal_id` | TEXT | 可空 | 外键引用 `appeals(id)`，数据库未要求特定原因必须填写。 |
| `created_at` | TEXT | NOT NULL | 业务事件时间，不总是扫描／处理时间。 |

部分唯一索引 `one_no_show_charge` 防止同一预约重复记录 `NO_SHOW` 扣分；`COMPLETION` 等其他原因没有同等形式的部分唯一索引。

### 4.10 `audit_logs`：审计事件（6 字段）

| 字段 | 类型 | 空值／默认 | 约束与含义 |
|---|---|---|---|
| `id` | TEXT | 主键 | 审计事件 ID。 |
| `actor_user_id` | TEXT | 可空 | 操作者 ID；**未声明外键**，自动事件可为空。 |
| `action` | TEXT | NOT NULL | 动作名称；无数据库枚举约束。 |
| `reservation_id` | TEXT | 可空 | 关联预约 ID；**未声明外键**。 |
| `created_at` | TEXT | NOT NULL | 审计记录处理时刻。 |
| `details_json` | TEXT | NOT NULL | 附加 JSON，无 JSON 有效性或内容模式约束。 |

当前 `action` 写入值包括 `RESERVATION_CREATED`、`RESERVATION_APPROVED`、`RESERVATION_REJECTED`、`RESERVATION_CANCELLED`、`CHECKIN_QR_ISSUED`、`RESERVATION_CHECKED_IN`、`RESERVATION_NO_SHOW`、`RESERVATION_COMPLETED`、`APPEAL_SUBMITTED`；枚举由应用约定，数据库没有 CHECK。

### 4.11 `outbox_events`：事务事件暂存（5 字段）

| 字段 | 类型 | 空值／默认 | 约束与含义 |
|---|---|---|---|
| `id` | TEXT | 主键 | 事件 ID，服务生成 `evt_` 加随机值。 |
| `event_type` | TEXT | NOT NULL | 事件类型；无数据库枚举约束。 |
| `reservation_id` | TEXT | NOT NULL | 关联预约 ID；**未声明外键**。 |
| `created_at` | TEXT | NOT NULL | 事件入库时刻。 |
| `payload_json` | TEXT | NOT NULL | 当前写入 `{"reservationId":"..."}`，无 JSON 有效性约束。 |

当前 `event_type` 写入值包括 `RESERVATION_CREATED`、`RESERVATION_APPROVED`、`RESERVATION_REJECTED`、`RESERVATION_CANCELLED`、`RESERVATION_CHECKED_IN`、`RESERVATION_NO_SHOW`、`RESERVATION_COMPLETED`；数据库无 CHECK。没有 `published_at`、`attempts`、`next_retry_at`、租约、错误或消费者游标字段，因此它还不是完整的可靠投递状态机。

## 5. 主键、唯一约束与外键总表

### 5.1 所有主键和唯一性规则

| 表 | 主键 | 额外唯一约束／唯一索引 |
|---|---|---|
| `users` | `id` | `wechat_openid` 唯一；`dev_login_code` 唯一，二者均可空。 |
| `venues` | `id` | 无。 |
| `maintenance_windows` | `id` | 无。 |
| `reservations` | `id` | `(user_id, client_request_id)` 唯一。 |
| `occupancy_slots` | `(venue_id, slot_start)`，`WITHOUT ROWID` | 无额外表级唯一约束。 |
| `access_tokens` | `token_hash` | 无。 |
| `media_objects` | `id` | 无。 |
| `appeals` | `id` | `reservation_id` 唯一。 |
| `credit_changes` | `id` | 部分唯一索引 `(reservation_id) WHERE reason='NO_SHOW'`。 |
| `audit_logs` | `id` | 无。 |
| `outbox_events` | `id` | 无。 |

对普通行表中的 `TEXT PRIMARY KEY` 和表内 `UNIQUE`，SQLite 会维护内部自动索引，名称通常为 `sqlite_autoindex_<表名>_<序号>`；这些名称是实现细节，不应作为稳定接口依赖。`occupancy_slots` 的复合主键由 `WITHOUT ROWID` 表结构本身实现。上表与第 6 节合起来覆盖全部主键、唯一约束和显式索引。

还需注意 SQLite 的历史兼容行为：普通行表中未显式声明 `NOT NULL` 的非 `INTEGER PRIMARY KEY`，并不总能等价于 SQL 标准的严格非空主键。本模式的业务 ID 均由服务以非空值生成或使用；若允许绕过服务直接写库，应另行补充严格约束，不能只依赖 `TEXT PRIMARY KEY` 字样。

SQLite 唯一约束通常允许多个 `NULL` 参与唯一键而不互相冲突；因此可空的微信、开发登录字段以及部分唯一索引的可空预约字段不能被理解为“必须有值”。

### 5.2 所有已声明外键

| 子表．字段 | 引用 | 删除行为 |
|---|---|---|
| `maintenance_windows.venue_id` | `venues(id)` | 未指定，默认 `NO ACTION`。 |
| `reservations.user_id` | `users(id)` | 默认 `NO ACTION`。 |
| `reservations.venue_id` | `venues(id)` | 默认 `NO ACTION`。 |
| `occupancy_slots.venue_id` | `venues(id)` | 默认 `NO ACTION`。 |
| `occupancy_slots.reservation_id` | `reservations(id)` | `ON DELETE CASCADE`。 |
| `access_tokens.user_id` | `users(id)` | 默认 `NO ACTION`。 |
| `media_objects.user_id` | `users(id)` | 默认 `NO ACTION`。 |
| `appeals.reservation_id` | `reservations(id)` | 默认 `NO ACTION`。 |
| `appeals.user_id` | `users(id)` | 默认 `NO ACTION`。 |
| `credit_changes.user_id` | `users(id)` | 默认 `NO ACTION`。 |
| `credit_changes.reservation_id` | `reservations(id)` | 默认 `NO ACTION`。 |
| `credit_changes.appeal_id` | `appeals(id)` | 默认 `NO ACTION`。 |

`audit_logs.actor_user_id`、`audit_logs.reservation_id` 和 `outbox_events.reservation_id` 只是逻辑关联。绕过本服务连接的直接 SQL 若没有自行开启 `PRAGMA foreign_keys`，也不能假定外键会被执行。

## 6. 所有显式索引

| 索引名 | 表与列 | 唯一性／条件 | 当前用途与说明 |
|---|---|---|---|
| `maintenance_venue_interval` | `maintenance_windows(venue_id, start_at, end_at)` | 非唯一 | 支持按场地和时间窗口查维护冲突；数据库仍只做重叠查询，没有排除约束。 |
| `reservations_user_start` | `reservations(user_id, start_at DESC, id DESC)` | 非唯一 | 支持本人预约按开始时间和 ID 倒序分页。 |
| `reservations_status_start` | `reservations(status, start_at)` | 非唯一 | 支持按状态、开始时间扫描，例如到期待爽约记录。 |
| `occupancy_reservation` | `occupancy_slots(reservation_id)` | 非唯一 | 支持按预约删除／查找占用槽，也辅助级联删除的子行定位。 |
| `access_tokens_expiry` | `access_tokens(expires_at)` | 非唯一 | 可用于过期令牌清理；所检查文件没有实际清理任务。 |
| `one_no_show_charge` | `credit_changes(reservation_id)` | **唯一部分索引**，`WHERE reason = 'NO_SHOW'` | 防止同一预约重复产生爽约扣分账本。 |
| `credit_user_created` | `credit_changes(user_id, created_at DESC, id DESC)` | 非唯一 | 支持本人信用变更按业务时间和 ID 倒序查询。 |

没有显式覆盖 `audit_logs`、`outbox_events`、`media_objects`、`appeals` 的查询索引，除了其主键／唯一约束产生的内部索引。待完成扫描 `CHECKED_IN` 且按 `end_at` 排序时，现有 `reservations_status_start` 也不是 `(status, end_at)` 的替代。

## 7. 关键枚举与状态流转

### 7.1 数据库直接强制的枚举

| 字段 | 允许值 | 说明 |
|---|---|---|
| `users.role` | `STUDENT`、`VENUE_ADMIN`、`COLLEGE_ADMIN` | 创建预约、签到、申诉和信用查询要求 `STUDENT`。 |
| `venues.status` | `OPEN`、`CLOSED` | 只有 `OPEN` 可创建预约。 |
| `reservations.status` | `PENDING`、`APPROVED`、`CHECKED_IN`、`REJECTED`、`CANCELLED`、`NO_SHOW`、`COMPLETED` | 前三个为占用状态。 |
| `appeals.status` | `PENDING`、`APPROVED`、`REJECTED` | 已批准申诉不计入滚动有效爽约数。 |
| `credit_changes.reason` | `NO_SHOW`、`COMPLETION`、`APPEAL_REVERSAL`、`MANUAL_ADJUSTMENT` | 当前文件实际调用扣分 `NO_SHOW` 和加分 `COMPLETION`；另外两种只是已定义原因。 |

### 7.2 仅由应用解释、数据库未限定的取值

| 字段／输出 | 当前取值或约定 |
|---|---|
| `users.active`、`venues.requires_approval` | 应用按整数布尔解释；无 `CHECK (value IN (0,1))`。 |
| `media_objects.status` | 申诉只信任 `READY`；表内无状态枚举。 |
| `media_objects.media_type` | 申诉只信任 `image/jpeg`、`image/png`。 |
| 空档查询输出 `status` | `AVAILABLE`、`CLOSED`、`MAINTENANCE`、`OCCUPIED`、`OUTSIDE_BOOKING_WINDOW`；不是表字段。 |
| `audit_logs.action` | 本文件出现 `RESERVATION_CREATED`、`RESERVATION_CANCELLED`、`RESERVATION_CHECKED_IN`、`AUTO_NO_SHOW`、`AUTO_COMPLETED`、`APPEAL_CREATED`。 |
| `outbox_events.event_type` | 本文件出现 `RESERVATION_CREATED`、`RESERVATION_CANCELLED`、`RESERVATION_CHECKED_IN`、`RESERVATION_NO_SHOW`、`RESERVATION_COMPLETED`。 |

### 7.3 本服务文件实际实现的状态变更

| 原状态 | 新状态 | 条件与副作用 |
|---|---|---|
| 无记录 | `PENDING` | 创建成功即插入全部占用槽；`PENDING` 已阻挡其他重叠预约。 |
| `PENDING` / `APPROVED` | `CANCELLED` | 必须本人操作且 `now < start_at`；删除占用槽，写审计和 Outbox。 |
| `APPROVED` | `CHECKED_IN` | 本人、有效二维码且位于签到窗口；条件更新要求未签到，写审计和 Outbox。 |
| `APPROVED` | `NO_SHOW` | 到 `start_at + 15 分钟` 仍未签到；删除占用槽，信用分最多扣 10，可能停权，写审计和 Outbox。 |
| `CHECKED_IN` | `COMPLETED` | `now >= end_at`；删除占用槽，信用分最多加 1，写审计和 Outbox。 |

`review_reservation` 已实现受 `VENUE_ADMIN`／`COLLEGE_ADMIN` 角色保护的审批和驳回：仅 `PENDING` 可处理；审批重验未开始、场地开放和维护冲突，驳回原子释放占用并把原因写入审计。两者都使用条件更新、递增版本并写审计和 Outbox。当前没有 Vue 管理界面或管理员预约列表接口。

所有上述状态更新都使用带原状态条件的 `UPDATE`，并检查影响行数；`BEGIN IMMEDIATE` 将这些检查与副作用放在同一写事务中。`version` 随成功状态变更增加。

## 8. 时间格式、区间语义与必要业务规则

### 8.1 存储和比较

- 业务时区固定为 `Asia/Shanghai`，偏移固定 `+08:00`。`parse_time` 拒绝不带该显式偏移的输入。
- 应用通过 `format_time` 写入 ISO 8601 文本；有微秒时写 6 位微秒，否则写到秒，始终带 `+08:00`。
- 在全部由该函数规范化、偏移一致的前提下，文本可按时间顺序比较。数据库没有 `CHECK` 保证外部写入也遵守格式，不能对任意手工文本作同样假设。
- 预约、维护窗口均采用**半开区间 `[start, end)`**。重叠条件为 `start_a < end_b AND start_b < end_a`；首尾相等不算重叠，因此一个预约的结束可以等于另一个预约的开始。
- 预约 `[10:00, 11:00)` 生成 `10:00`、`10:30` 两个占用槽，槽的开始时刻与预约使用相同的规范化时间文本。

### 8.2 创建预约规则

| 规则 | 精确语义 |
|---|---|
| 时间先后 | `end > start`。 |
| 自然日 | 开始和结束必须在同一自然日；当前不允许跨日。 |
| 开放时间 | 默认／种子开放时段为 `08:00—22:00`；实际使用场地字段，要求 `start >= open_at` 且 `end <= close_at`，结束等于关闭时刻允许。 |
| 对齐 | 起止时间的秒和微秒必须为零，分钟必须按 30 分钟对齐，时长也必须为 30 分钟整数倍。 |
| 时长 | 30—120 分钟，含两个端点。 |
| 开始时刻 | 必须 `start > now`；等于当前时刻也拒绝。 |
| 预约窗口 | 允许 `start <= now + 7 天`，只有严格超过 7 天才拒绝。 |
| 场地状态 | 必须为 `OPEN`。 |
| 人数 | `1 <= attendee_count <= venue.capacity`。 |
| 维护冲突 | 任一 `[maintenance.start, maintenance.end)` 与预约半开区间重叠即拒绝。 |
| 停权 | `suspended_from <= now < suspended_until` 时拒绝创建。 |

空档查询只是快照，输出 `AVAILABLE` 不代表预约已创建或审批成功；最终仍以创建事务中的检查和占用槽插入为准。AI 候选同样只是筛选／排序结果，不会直接创建预约。

### 8.3 签到、爽约、完成、申诉和信用

| 规则 | 精确语义 |
|---|---|
| 签到窗口 | `[start_at - 15 分钟, start_at + 15 分钟)`，且状态必须为 `APPROVED`。在开始提前 15 分钟时开放，在迟到 15 分钟整即关闭。 |
| 二维码有效期 | `now >= exp` 即无效；签发默认 TTL 为 300 秒。 |
| 爽约判定 | `APPROVED`、未签到且 `now >= start_at + 15 分钟`。`no_show_at` 记录 `start_at + 15 分钟`。 |
| 完成判定 | `CHECKED_IN` 且 `now >= end_at`；没有单独的 `completed_at` 字段，信用账本使用 `end_at` 作为业务事件时间。 |
| 取消边界 | 只有 `PENDING` / `APPROVED` 且 `now < start_at` 可取消；开始整点不可取消。 |
| 申诉窗口 | 仅 `NO_SHOW`，且 `[no_show_at, no_show_at + 48 小时)`；到 48 小时整即过期，一个预约最多一条申诉。 |
| 爽约扣分 | 请求值 `-10`，信用分截断到 `[0,100]`，只记录实际非零变化。 |
| 完成加分 | 请求值 `+1`，同样截断到 `[0,100]`。 |
| 滚动爽约 | 查询 `as_of - 30 天 <= no_show_at <= as_of`，首尾均包含；排除存在 `APPROVED` 申诉的预约。 |
| 自动停权 | 有效爽约数达到 3 次，从最近一次爽约业务时刻起停权 7 天；若已有更晚的 `suspended_until`，不会缩短。 |

到期爽约和完成并非由本文所见的数据库触发器执行，而是在若干服务入口中调用 `_process_due` 懒处理。多个事件按业务事件时间排序，同刻按事件类型次序和 ID 确定顺序，避免信用分截断结果因扫描顺序而倒退。

## 9. 手机号、Token、二维码与幂等 HMAC 隐私

### 9.1 手机号

- 输入可带 `+86`，空白和连字符会被移除；规范化后必须匹配中国大陆手机号规则 `1[3-9]` 加 9 位数字。
- `reservations` 只有 `contact_phone_masked`，保存形式为前三位、`****`、后四位，例如 `138****8000`。
- 规范化原始手机号参与创建请求的 HMAC 计算，使联系电话变化能被幂等内容比较发现；**原始手机号没有写入预约表**。
- 脱敏值仍属于个人信息，且 HMAC 不是用于展示或联系用户的可逆加密。日志、导出和备份仍需按敏感数据控制。

### 9.2 Bearer token 与其他身份字段

- 登录生成 `secrets.token_urlsafe(32)` 高熵随机令牌，原值只在登录响应中返回，数据库只保存 SHA-256 十六进制 `token_hash`。
- 默认有效期 7200 秒，可配置为正数；认证按哈希等值查找，并要求 `now < expires_at`、账号 `active`。
- 对高熵随机令牌保存 SHA-256 与对低熵口令直接做无盐哈希不同；这里不能把令牌方案描述成口令存储方案。
- 本文件没有显式注销／撤销、过期行清理或令牌轮换实现。`wechat_openid` 和 `dev_login_code` 则以原值存储，备份和查询权限必须覆盖这些字段。

### 9.3 签到二维码 HMAC

- 格式为 `base64url(payload).base64url(HMAC-SHA256)`，签名比较使用 `hmac.compare_digest`。
- 签发内容包含版本、预约 ID、用户 ID、场地 ID、签发时间、过期时间和随机 `nonce`；业务签到还核对当前用户、预约和场地。
- 密钥至少 32 字节，由构造参数注入。二维码默认短期有效，原二维码没有存入上述数据表。
- Base64URL **不是加密**：payload 中的 ID 和时间可被读取，HMAC 提供完整性和真实性，不提供机密性。
- `nonce` 没有独立持久化重放表；重复签到的主要业务防线是预约状态条件更新。不能宣称已实现通用的一次性凭证撤销或跨操作重放缓存。

### 9.4 幂等请求 HMAC

- 服务要求 `idempotency_secret` 至少 32 字节。
- HMAC 输入为规范化 JSON：场地、规范化起止时间、用途、人数、规范化手机号或 `null`、`clientRequestId`；键排序且使用紧凑分隔符。
- 存储的是带服务器密钥的 HMAC-SHA256，而不是原始内容或无密钥哈希，可降低对低熵手机号等字段进行离线猜测的风险。
- 唯一键按 `(user_id, client_request_id)` 隔离用户。同键同 HMAC 返回已有预约，同键不同 HMAC 返回 `IDEMPOTENCY_KEY_REUSED`。
- 密钥轮换会影响旧请求摘要的重新计算和比较；当前文件未实现多版本密钥或历史摘要迁移。密钥由外部安全配置管理，不会随 SQLite 数据库备份自动备份。

## 10. 防并发重复预约机制

防重复预约和幂等重试是两个互补但不同的机制。

### 10.1 时段防重：以槽主键为最终防线

创建事务的关键顺序为：

1. `BEGIN IMMEDIATE`，使本服务写事务串行化。
2. 处理已到期状态，使不再有效的占用槽在同一事务中释放。
3. 校验账号、停权、场地、开放时间、时长、预约窗口、人数和维护冲突。
4. 预查目标 `slot_start` 是否已存在于 `occupancy_slots`，存在则返回 `SLOT_CONFLICT`。
5. 插入 `PENDING` 预约，再批量插入每个 30 分钟占用槽。
6. 若并发或其他写入方造成 `(venue_id, slot_start)` 冲突，数据库主键拒绝插入；服务把相应 `sqlite3.IntegrityError` 转为 `SLOT_CONFLICT`，上下文管理器回滚整个事务，先前插入的预约也不会残留。
7. 只有预约、全部槽、审计和 Outbox 都成功后才提交。

因此，即使预查因为未来代码变更或其他写入路径而不足，**同场地同槽的主键仍是不可绕过的数据库约束**。相邻但不重叠的预约使用不同槽集合，可以共存。

维护窗口没有数据库级时间排除约束，维护冲突依赖同一写事务中的重叠查询；新增维护窗口的管理写入也必须遵守等价事务规则，才能保持完整业务不变量。

### 10.2 请求防重：用户范围内的幂等键

- `(user_id, client_request_id)` 唯一约束防止同一用户同一请求键插入多张预约主记录。
- 事务开始时先查已有记录；HMAC 一致则直接返回，不重复插槽、不重复写 Outbox。
- 同一键但内容变化会被拒绝，避免客户端误用幂等键创建不同预约。
- 不同用户可使用相同 `client_request_id`；不同用户或不同键的相同预约内容仍由占用槽主键解决时段冲突。

## 11. 事务与 Outbox 边界

### 11.1 主要事务边界

| 操作 | 同一事务内的数据库工作 | 备注 |
|---|---|---|
| 登录 | 查用户、生成并插入令牌哈希 | 微信远程交换发生在写事务之前；无 Outbox。 |
| 创建预约 | 幂等读取、到期处理、全部规则检查、预约与槽写入、审计、Outbox | 任一步失败整体回滚。 |
| 管理员审批 | 角色／状态／场地／维护检查、条件更新、审计、Outbox | 仅 `PENDING` 可通过，重复审批失败。 |
| 管理员驳回 | 角色／状态检查、条件更新、删槽、原因审计、Outbox | 驳回与释放占用原子生效。 |
| 管理员签发签到二维码 | 角色／状态／窗口检查、HMAC 签发、签发审计 | 凭证不落库，签发不等于签到。 |
| 取消预约 | 到期处理（排除当前预约）、所有权和状态检查、条件更新、删槽、审计、Outbox | 开始时间判断和更新在同一写事务。 |
| 签到 | 到期处理（排除当前预约）、二维码和状态校验、条件更新、审计、Outbox | 迟到路径先提交爽约处理，再在事务外返回 `CHECKIN_EXPIRED` 错误；该错误不会撤销已提交爽约。 |
| 创建申诉 | 到期处理、所有权／48 小时／媒体检查、插入申诉、审计 | 当前不写 Outbox，也没有审核提交路径。 |
| 空档、本人预约列表、信用查询、本人统计 | 通过写事务先处理到期状态，再查询 | 名称上像只读 API，但可能修改预约、信用、审计和 Outbox；统计使用同一事务快照。 |
| AI 空档辅助 | 只读快照中逻辑忽略已到期占用，随后调用外部 AI 或规则降级 | 不通过 AI 调用修改业务状态；候选不是创建结果。 |

自动爽约会原子地完成状态条件更新、删槽、信用账本、可能的停权、审计和 Outbox；自动完成会原子地完成状态更新、删槽、信用账本、审计和 Outbox。信用用户行与信用账本必须同事务提交，避免余额和流水不一致。

### 11.2 Outbox 目前保证什么、不保证什么

`_outbox` 使用当前业务事务的同一连接插入事件，因此：

- 业务提交成功时，事件记录与其在同一提交点可见；业务回滚时，事件也回滚。
- 当前 payload 只含预约 ID，消费者即使存在也应重新读取受授权的最新状态，而不是把 payload 当作完整历史快照。
- **没有看到消息发布器、消费者、重试、轮询、租约、确认、死信或清理实现。** 因而当前只保证“事务性事件意图落库”，不保证任何外部通知已经发送，更不保证端到端 exactly-once。
- 若未来增加中继，应使用中继与消费者的幂等键、至少一次投递语义、可恢复游标和重试状态，避免把“数据库提交”误称为“外部副作用已提交”。

## 12. 备份、恢复演练与本地只读验证

以下命令是供本地操作者复制使用的示例，**本次编写文档没有执行这些命令，也没有运行写数据库的测试**。请把示例路径替换为实际路径。备份和恢复演练会按命令明确创建新文件；验证脚本对源数据库使用只读 URI 和 `PRAGMA query_only=ON`，不调用任何业务写接口。

### 12.1 在线一致性备份（Python SQLite Backup API）

在 PowerShell 中设置源文件和尚不存在的备份文件路径：

```powershell
$env:DB_PATH = "C:\path\to\reservation.db"
$env:BACKUP_PATH = "C:\path\to\reservation-backup.db"
@'
import os
import sqlite3
from pathlib import Path

src = Path(os.environ["DB_PATH"]).expanduser().resolve()
dst = Path(os.environ["BACKUP_PATH"]).expanduser().resolve()
if not src.is_file():
    raise SystemExit(f"源数据库不存在: {src}")
if not dst.parent.is_dir():
    raise SystemExit(f"备份目录不存在: {dst.parent}")
if dst.exists():
    raise SystemExit(f"拒绝覆盖已有备份: {dst}")

source = sqlite3.connect(src.as_uri() + "?mode=ro", uri=True)
target = sqlite3.connect(dst)
try:
    source.execute("PRAGMA query_only=ON")
    source.backup(target)
finally:
    target.close()
    source.close()
print(f"已创建一致性备份: {dst}")
'@ | python -
```

Backup API 会把 WAL 中已提交内容纳入一致备份。不要把该过程简化成服务运行时的 `Copy-Item` 主文件复制，也不要在备份前随意删除 `-wal` / `-shm`。数据库备份不包含 HMAC 密钥、微信配置或媒体二进制；这些需要各自受控的备份策略。

### 12.2 备份或现有数据库的只读完整性验证

将 `DB_PATH` 指向待检查文件。脚本检查 11 张表、7 个显式索引、完整性、外键、异常占用状态和主键重复；所有连接均为只读。

```powershell
$env:DB_PATH = "C:\path\to\reservation-backup.db"
@'
import os
import sqlite3
from pathlib import Path

path = Path(os.environ["DB_PATH"]).expanduser().resolve()
if not path.is_file():
    raise SystemExit(f"数据库不存在: {path}")

expected_tables = {
    "users", "venues", "maintenance_windows", "reservations",
    "occupancy_slots", "access_tokens", "media_objects", "appeals",
    "credit_changes", "audit_logs", "outbox_events",
}
expected_indexes = {
    "maintenance_venue_interval", "reservations_user_start",
    "reservations_status_start", "occupancy_reservation",
    "access_tokens_expiry", "one_no_show_charge", "credit_user_created",
}

con = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)
try:
    con.execute("PRAGMA query_only=ON")
    con.execute("PRAGMA foreign_keys=ON")
    tables = {
        row[0] for row in con.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        )
    }
    indexes = {
        row[0] for row in con.execute(
            "SELECT name FROM sqlite_master WHERE type='index'"
        )
    }
    integrity = [row[0] for row in con.execute("PRAGMA integrity_check")]
    foreign_keys = list(con.execute("PRAGMA foreign_key_check"))
    duplicate_slots = list(con.execute("""
        SELECT venue_id, slot_start, COUNT(*)
        FROM occupancy_slots
        GROUP BY venue_id, slot_start
        HAVING COUNT(*) > 1
    """))
    stale_slots = list(con.execute("""
        SELECT o.venue_id, o.slot_start, o.reservation_id, r.status
        FROM occupancy_slots o
        LEFT JOIN reservations r ON r.id = o.reservation_id
        WHERE r.id IS NULL
           OR r.status NOT IN ('PENDING', 'APPROVED', 'CHECKED_IN')
    """))
    journal_mode = con.execute("PRAGMA journal_mode").fetchone()[0]
finally:
    con.close()

assert expected_tables <= tables, f"缺表: {sorted(expected_tables - tables)}"
assert expected_indexes <= indexes, f"缺索引: {sorted(expected_indexes - indexes)}"
assert integrity == ["ok"], f"完整性失败: {integrity}"
assert not foreign_keys, f"外键异常: {foreign_keys}"
assert not duplicate_slots, f"重复占用槽: {duplicate_slots}"
assert not stale_slots, f"非占用状态仍占槽: {stale_slots}"
print(f"只读验证通过: {path}")
print(f"journal_mode={journal_mode}; tables={len(expected_tables)}; explicit_indexes={len(expected_indexes)}")
'@ | python -
```

`journal_mode` 此处只报告、不强行断言为 `wal`，以免把内存或特殊测试目标误判为生产文件。`foreign_keys=ON` 只影响本次检查连接；它不会追溯修复历史上绕过外键写入的数据。

### 12.3 不覆盖当前库的恢复演练

以下命令把已验证备份恢复为一个**不存在的新文件**，再只读检查它。它不会自动切换服务，也不会覆盖当前数据库。

```powershell
$env:BACKUP_PATH = "C:\path\to\reservation-backup.db"
$env:RESTORE_PATH = "C:\path\to\reservation-restored.db"
@'
import os
import shutil
import sqlite3
from pathlib import Path

src = Path(os.environ["BACKUP_PATH"]).expanduser().resolve()
dst = Path(os.environ["RESTORE_PATH"]).expanduser().resolve()
if not src.is_file():
    raise SystemExit(f"备份不存在: {src}")
if not dst.parent.is_dir():
    raise SystemExit(f"恢复目录不存在: {dst.parent}")
if dst.exists():
    raise SystemExit(f"拒绝覆盖已有恢复文件: {dst}")

with src.open("rb") as reader, dst.open("xb") as writer:
    shutil.copyfileobj(reader, writer)

con = sqlite3.connect(dst.as_uri() + "?mode=ro", uri=True)
try:
    con.execute("PRAGMA query_only=ON")
    con.execute("PRAGMA foreign_keys=ON")
    integrity = [row[0] for row in con.execute("PRAGMA integrity_check")]
    foreign_keys = list(con.execute("PRAGMA foreign_key_check"))
finally:
    con.close()
assert integrity == ["ok"], integrity
assert not foreign_keys, foreign_keys
print(f"恢复演练文件验证通过: {dst}")
'@ | python -
```

真正切换前必须停止所有本服务写入进程，保留旧主库及 WAL 相关文件作为回退材料，验证恢复文件后再把服务的 `database_path` 指向它。不要一边让旧进程写库一边替换文件，也不要把恢复演练描述成已验证的生产灾难恢复。

### 12.4 两个后端源文件的静态语法检查

该命令只读取并解析 Python 源文件，不导入服务、不初始化数据库，也不生成 `pyc`：

```powershell
@'
import ast
from pathlib import Path

for name in ("backend/reservation_service.py", "backend/venue_rules.py"):
    ast.parse(Path(name).read_text(encoding="utf-8"), filename=name)
    print(f"语法解析通过: {name}")
'@ | python -
```

## 13. 尚未实现的生产边界

以下是根据所检查代码能够明确的边界，不是对真实部署现状的反向断言：

1. **数据库与部署形态**：当前只有本地 SQLite 原型；没有 MySQL、客户端／服务器数据库、跨节点写扩展、只读副本、故障转移或生产高可用证据。WAL 仍只有一个写者，并依赖本地文件系统锁与可靠存储。
2. **模式演进**：只有幂等 `CREATE IF NOT EXISTS`，没有模式版本表、迁移顺序、字段变更、回填、回滚和版本兼容策略。已有库新增约束也不会因简单 `IF NOT EXISTS` 自动重建。
3. **持久化配置一致性**：WAL 在初始化设置；`synchronous=NORMAL` 未在后续每个连接设置。生产前需明确每个连接的同步级别、文件系统／断电语义、WAL 检查点和磁盘耗尽处理。
4. **锁与重试**：默认 10 秒忙等不是无限可用性保证；没有统一的分级重试、指数退避、抖动、重试预算和全入口锁错误映射。
5. **定时状态推进**：自动爽约／完成由服务入口懒触发，没有独立调度器、持续工作进程或多实例抢占协议。无人访问时，不能假定状态会在边界瞬间被外部观察者看到已推进。
6. **管理和申诉审核边界**：已有管理员审批／驳回／二维码签发 API；仍没有 Vue 管理界面、管理员列表／场地配置接口、申诉审核、信用撤销或人工调整接口。
7. **Outbox 可靠性**：只有同事务插入；没有中继、发布状态、重试、顺序、租约、毒消息／死信、归档、消费者幂等和端到端监控。
8. **认证生命周期**：没有令牌注销、撤销列表、过期清理、设备管理、密钥版本和平滑轮换；二维码没有独立的持久化一次性 `nonce` 重放存储。
9. **隐私与合规**：手机号只在预约表脱敏，但 OpenID、开发登录代码、用户／预约 ID、申诉理由、审计详情及备份仍可能敏感；未看到字段级加密、保留期限、删除权工作流、访问审计导出或密钥管理系统。
10. **媒体供应链**：只有元数据与创建申诉时的有限校验；没有实际上传、内容嗅探、校验和、病毒扫描、对象存储、访问签名 URL、孤儿对象清理或加密生命周期证据。
11. **数据库不变量仍有缺口**：预约和维护的 `start_at < end_at`、ISO 格式、媒体大小／类型／状态、布尔 `0/1`、JSON 有效性、审计动作和事件类型没有完整数据库 `CHECK`。人数、媒体归属等关键不变量主要依赖应用事务。
12. **查询与数据增长**：没有过期令牌、审计、Outbox、媒体和历史预约的归档／清理策略；部分查询缺少针对性索引，例如 `(status, end_at)`、审计查询和 Outbox 轮询。数据增长后的计划需用真实工作负载评估，而非盲目加索引。
13. **备份不等于灾备**：单文件 Backup API 和本地恢复演练不等于异地副本、不可变备份、加密、密钥托管、恢复点／恢复时间目标或定期生产恢复演练。
14. **可观测性与运维**：未看到指标、结构化安全日志、告警、 tracing、容量管理、连接／锁等待监控、备份失败告警或服务级健康降级体系。

在上述边界被明确设计、实现和验证之前，应将本文所有保证限定为：**当前单文件 SQLite 原型在既有代码路径上的约束和事务行为**。
