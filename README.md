# 「智约」校园共享空间预约平台

《专业基础实践》课程项目，任课教师惠勇，计算机学院软件工程专业软件工程A班，第10086组。

**GitHub 公开仓库：** [dli894673-wq/campus-venue-reservation](https://github.com/dli894673-wq/campus-venue-reservation)

本仓库包含学校模板文档、12 页低保真原型、学生端 6 页原生微信小程序，以及可本地运行的 SQLite REST 后端。核心 HTTP 闭环为：**登录 → 场地／空档查询 → 学生预约 → 管理员审批 → 管理员签发动态二维码 → 学生签到 → 自动完成／爽约 → 信用与统计**。另提供 AI 找位 HTTP 适配器、2 秒超时降级和真实客户端联调。

> **交付边界**：本地代码、文档和自动测试可运行；这不等于生产部署。HTTPS 合法域名、真实微信 `code2session` 联调、真机验收、微信审核发布与搜索收录仍未完成。Vue 3 管理端、申诉审核、媒体上传、独立调度器和外部通知投递不在本次已实现范围内，不能用测试夹具或 Mock 冒充这些能力。

## 1. 本次交付物清单

| 要求 | 对应内容 |
|---|---|
| 含 `.git` 的全部代码 | 完整仓库目录；提交历史、分支和配置均保留在 `.git/` |
| 更新版 README | 本文件，含架构图、目录、启动、环境变量、测试与排错 |
| 接口文档 | [API 参数与响应示例](docs/api.md)，覆盖预约、查询、签到、取消、统计及 AI；详细约束见[冻结契约](docs/miniprogram-api-contract.md) |
| 数据库设计说明 | [database-design.md](docs/database-design.md)，含 ER 图、表结构、索引、枚举和事务 |
| AI 使用日志 | [ai-log.md](docs/ai-log.md)，37 条真实记录，含任务、提示词要点、采纳／驳回、问题和证据 |
| 学校模板作业 | [业务规则卡](docs/01_业务规则卡确认单.docx)、[需求说明书](docs/02_需求说明书.docx)、[分工与贡献表](docs/03_小组分工与贡献表.docx) |
| 原型 | [12 页低保真原型 PDF](docs/04_低保真原型.pdf)及[可编辑 DOCX](docs/04_低保真原型.docx) |
| 验证证据 | [文档验证](docs/05_验证报告.md)、[小程序验证](docs/06_微信小程序验证报告.md)、[REST 联调报告](docs/08_REST后端与客户端联调报告.md) |
| 上线审查工作稿 | [上线记录单](docs/09_上线记录单.docx)、[部署与初始化数据记录](docs/10_部署与初始化数据记录.docx)、[体验版验收记录](docs/体验版验收记录.md)；真实证据与待补截图位分开标记 |
| 最终实践报告 | [Word](docs/11_专业基础实践报告.docx)／[PDF](docs/11_专业基础实践报告.pdf)／[单文件 HTML 版](docs/13_专业基础实践报告.html)，32 页、约 10,500 字，含 AI 帮倒忙与 4 人手写反思区 |
| 新版答辩 PPT | [15_答辩PPT_5分钟.pptx](docs/15_答辩PPT_5分钟.pptx)，12 页、8 张真实代码/测试截图，配 5 分钟讲解备注 |
| 旧版答辩 PPT | [12_答辩PPT_第10086组.pptx](docs/12_答辩PPT_第10086组.pptx)，14 页、9 分钟，保留作历史版本 |
| 代码与运行演示手册 | [16_5分钟代码与运行演示手册](docs/16_5分钟代码与运行演示手册.md)，参数扰动补丁、笔记本/手机步骤与备用方案 |
| 答辩词 | [17_答辩词.docx](docs/17_答辩词.docx)／[PDF](docs/17_答辩词.pdf)／[Markdown](docs/17_答辩词.md)，逐页口播、动作提示、追问回答与超时策略 |
| 软件成果展示 | [14_小程序成果展示.html](docs/14_小程序成果展示.html)，单文件交互 Mock，支持三角色、六类页面与五步流程演示 |
| 源码归档 | Git 标签 `a5-archive`、独立 ZIP 与[数据库导出](database/export/zhiyue-demo.sql) |

AI 日志中的“提示词要点”是实际交互的摘要，不冒充逐字原文；本地 Mock、自动测试和模拟 AI HTTP 服务均不等于真实外部服务验收。

## 2. 架构图

```mermaid
flowchart LR
    subgraph Client[客户端]
        MP[微信原生小程序\n6 个学生端页面]
        Preview[静态原型预览]
    end

    subgraph Server[Python 标准库 HTTP 服务]
        API[reservation_api.py\n路由/鉴权/统一 JSON]
        Service[reservation_service.py\n业务事务/状态机/信用/统计]
        QR[QRCodec\nHMAC 动态二维码]
        AI[HttpAICaller\n2 秒预算/结构校验]
        PreviewSvc[app.py\n静态原型预览]
        API --> Service
        Service --> QR
        Service --> AI
    end

    DB[(SQLite\nWAL + BEGIN IMMEDIATE\n唯一时隙占用)]
    Admin[场地／学院管理员\n审批/驳回/签发二维码]
    External[可选外部 AI HTTP 服务]
    Fallback[确定性规则候选\nAI 不可用时的降级]

    MP -->|wx.request / Bearer| API
    Preview -->|独立预览服务| PreviewSvc
    Admin -->|管理员 Bearer| API
    Service --> DB
    AI -->|最少结构化偏好/真实候选| External
    AI -.失败/超时/非法输出.-> Fallback
    Fallback --> Service
```

关键取舍：

- **SQLite 唯一占用槽**而不是仅靠“先查再插”：将每个预约拆为 30 分钟槽，`(venue_id, slot_start)` 主键保证并发重叠最多一个事务提交。
- **服务端为唯一权威**：权限、时间窗口、状态、信用和统计均不采用客户端声明。
- **AI 只有只读找位能力**：原始 query 不外发；外部 AI 只能筛选真实候选，解释由服务端安全生成，最终仍走普通预约事务。
- **每请求独立数据库连接**：使用 WAL、`BEGIN IMMEDIATE` 和 busy timeout；锁冲突返回可重试的 503，而不是伪造成功。

## 3. 目录说明

```text
campus-venue-reservation/
├── .git/                         # 完整本地 Git 配置、对象、分支和提交历史
├── miniprogram/                  # 微信小程序 6 页、Mock/REST 服务层
│   ├── pages/                    # search/booking/checkin/reservations/actions/credit
│   ├── services/                 # api.js 切换 Mock/REST，rest.js 适配契约
│   ├── utils/                    # 请求、token、幂等 ID 等
│   ├── tests/                    # 规则、REST 契约与真实客户端联调用例
│   └── project.config.json       # 已填写用户确认的 AppID
├── backend/
│   ├── app.py                    # 独立静态原型预览/健康检查服务
│   ├── reservation_api.py        # REST HTTP 入口、路由和统一错误响应
│   ├── reservation_service.py    # SQLite 建表、业务事务、二维码、信用、统计、AI
│   ├── venue_rules.py            # 六项冻结规则参考实现
│   └── test_*.py                 # 规则与真实 HTTP 集成测试
├── frontend/                     # 静态预览与 12 张原型图
├── database/export/              # SQLite 文本导出、manifest 与恢复说明
├── docs/
│   ├── miniprogram-api-contract.md
│   ├── database-design.md
│   ├── ai-log.md
│   ├── 01_业务规则卡确认单.docx / .pdf
│   ├── 02_需求说明书.docx / .pdf
│   ├── 03_小组分工与贡献表.docx / .pdf
│   ├── 04_低保真原型.docx / .pdf
│   └── templates/                # 学校模板只读副本
├── docs/11_专业基础实践报告.docx/.pdf  # 最终报告（32 页、含 4 人手写区）
├── docs/12_答辩PPT_第10086组.pptx/.pdf  # 历史 14 页 9 分钟版本
├── docs/15_答辩PPT_5分钟.pptx/.pdf       # 新版 12 页 5 分钟答辩
├── docs/16_5分钟代码与运行演示手册.md     # 代码/手机演示与参数扰动
├── deploy/                       # Windows / POSIX 预览启动脚本
├── tools/                        # 文档/PPT生成、数据库导出、联调和交付验证脚本
├── .gitignore                    # 排除密钥、运行数据库、缓存和临时文件
└── README.md
```

## 4. 环境要求

| 用途 | 要求 |
|---|---|
| REST 后端及 Python 测试 | Python 3.10+；只用标准库，无需 `pip install` |
| 小程序规则／REST 测试 | Node.js 18+（提供 `node:test`） |
| 小程序界面 | 微信开发者工具，导入 `miniprogram/` |
| 文档再生成（可选） | `tools/requirements.txt`；日常运行无需安装 |
| 文档转 PDF（可选） | LibreOffice／LibreOffice Kit；已有 PDF 无需重复导出 |

## 5. 启动步骤

### 5.1 启动完整 REST 后端（Windows）

在仓库根目录打开 PowerShell：

```powershell
# 仅本机开发显式开启；生产必须关闭并使用真实微信登录。
$env:RESERVATION_ALLOW_DEV_LOGIN = "1"
$env:QR_HMAC_SECRET = py -3 -c "import secrets; print(secrets.token_urlsafe(48))"
$env:IDEMPOTENCY_HMAC_SECRET = py -3 -c "import secrets; print(secrets.token_urlsafe(48))"

py -3 backend/reservation_api.py `
  --database "$env:TEMP\campus-reservation-dev.sqlite3" `
  --bind 127.0.0.1 --port 8001 --seed
```

看到 `Reservation REST API: http://127.0.0.1:8001` 即启动成功。`--seed` 只写开发数据，不会自动开启开发登录。macOS／Linux 将 `py -3` 换成 `python3`，并自行设置等价环境变量。

开发账号：

| 角色 | 开发登录 `code` | 用途 |
|---|---|---|
| 学生 | `dev:dev-student` | 预约、查询、签到、取消、申诉、信用、统计、AI |
| 另一学生 | `dev:dev-peer` | 验证本人数据隔离 |
| 场地管理员 | `dev:dev-venue-admin` | 审批／驳回、在签到窗口内签发 5 分钟动态二维码 |

登录和查询示例：

```powershell
$login = Invoke-RestMethod -Method Post `
  -Uri "http://127.0.0.1:8001/api/auth/login" `
  -ContentType "application/json; charset=utf-8" `
  -Body '{"code":"dev:dev-student"}'
$headers = @{ Authorization = "Bearer $($login.data.accessToken)" }
Invoke-RestMethod -Uri "http://127.0.0.1:8001/api/venues" -Headers $headers
```

管理员登录只需将 `code` 换成 `dev:dev-venue-admin`，并使用管理员 token 调用管理接口。二维码只允许在 `[start-15min,start+15min)` 内签发；完整字段和示例见接口文档。

> `http://127.0.0.1:8001` 仅用于本机开发，不是微信生产合法域名。随机生成的开发密钥应在需要复用同一数据库时保持不变；更换 QR 密钥后旧二维码会失效，更换幂等密钥后历史幂等摘要不可按旧密钥重放，正式环境应使用稳定密钥管理。

### 5.2 导入微信小程序

1. 在微信开发者工具中选择“导入项目”，目录选择本仓库的 `miniprogram/`。
2. AppID 已填写为用户确认的 `wx26eccdf74c0a2424`。
3. 默认 `miniprogram/config/index.js` 使用 `mode: "mock"`，便于展示界面，**不代表真实后端验收**。
4. 本地／生产 REST 联调时改为 `mode: "rest"`，设置 `apiBaseUrl`；生产必须使用真实 HTTPS 合法域名，并关闭后端开发登录。
5. 详细操作见[小程序说明](miniprogram/README.md)和[发布与搜索指南](docs/微信小程序发布与搜索.md)。

### 5.3 可选：静态原型预览

```powershell
py -3 backend/app.py --port 8000
```

访问 <http://127.0.0.1:8000>；健康检查为 `/api/health`，规则参数为 `/api/rules`。该服务与完整 REST 后端 `reservation_api.py` 相互独立。

## 6. 环境变量清单

| 环境变量 | 默认值 | 是否必需 | 说明 |
|---|---|---|---|
| `RESERVATION_ALLOW_DEV_LOGIN` | 未设置 | 本地开发需设为 `1` | 仅允许回环地址；生产不得开启 |
| `RESERVATION_DATABASE` | `backend/reservation.sqlite3` | 否 | SQLite 路径；命令行 `--database` 优先 |
| `RESERVATION_TOKEN_TTL_SECONDS` | `7200` | 否 | 随机会话有效秒数；数据库只保存 token 哈希 |
| `QR_HMAC_SECRET` | 未设置 | 签到必需 | 至少 32 字节，签发／校验动态二维码 |
| `IDEMPOTENCY_HMAC_SECRET` | 未设置 | **启动必填** | 至少 32 字节；保护预约幂等请求摘要 |
| `WECHAT_APPID` | 未设置 | 真实微信登录必需 | 与 AppSecret 同时配置；AppID 可公开 |
| `WECHAT_APPSECRET` | 未设置 | 真实微信登录必需 | 只放服务端环境，禁止提交或发给前端 |
| `AI_SERVICE_URL` | 未设置 | 否 | 外部 AI HTTP JSON 接口；未配置时明确规则降级 |
| `AI_SERVICE_API_KEY` | 未设置 | 否 | 外部 AI Bearer 密钥，只保存在服务端 |

真实 AppSecret、QR／幂等／AI 密钥、访问 token、SQLite 数据及 `-wal`/`-shm` 文件均不得提交 Git。

## 7. 接口分组

完整参数、响应示例和错误码表见[接口文档](docs/api.md)；状态机与冻结约束见[详细契约](docs/miniprogram-api-contract.md)。

| 分组 | 方法与路径 | 功能 |
|---|---|---|
| 登录 | `POST /api/auth/login` | 换取不透明 Bearer token |
| 查询 | `GET /api/venues` | 场地关键词、开放状态和分页 |
| 查询 | `GET /api/venues/{id}/slots` | 30 分钟空档、占用、维护和窗口状态 |
| 预约 | `POST /api/reservations` | 创建 `PENDING`，唯一时隙防并发冲突，支持幂等 |
| 查询 | `GET /api/reservations?mine=1` | 仅本人列表，状态／时间／分页过滤 |
| 取消 | `POST /api/reservations/{id}/cancel` | 本人开始前取消并原子释放占用 |
| 审批 | `POST /api/admin/reservations/{id}/approve` | 管理员将待审批订单改为已审批 |
| 驳回 | `POST /api/admin/reservations/{id}/reject` | 管理员驳回并释放占用 |
| 签到 | `POST /api/admin/reservations/{id}/check-in-qr` | 管理员在签到窗口内签发短期二维码 |
| 签到 | `POST /api/reservations/{id}/check-in` | 学生提交 `qrPayload`，服务端校验并签到 |
| 申诉 | `POST /api/reservations/{id}/appeals` | 爽约后 48 小时内提交一次待审核申诉 |
| 统计 | `GET /api/statistics/me` | 本人七状态数量、有效预约、完成分钟、30 天爽约、信用分 |
| 统计 | `GET /api/credit/me` | 本人信用、停权和最近变动明细 |
| AI | `POST /api/ai/slot-query` | 真实候选筛选；2 秒超时／非法输出明确降级 |

## 8. 测试与完整闭环验证

在仓库根目录执行：

```powershell
# 11 个规则测试 + 34 个真实 HTTP 集成测试，共 45 项
py -3 -m unittest discover -s backend -p "test_*.py" -v

# 实际小程序 REST 客户端 → 本地 HTTP 服务 → SQLite，12 个业务场景
py -3 tools/test_miniprogram_rest_integration.py

# 小程序规则、契约、真实联调与开发者工具辅助检查
py -3 tools/validate_miniprogram.py

# 学校文档结构、PDF、规则与后端测试
py -3 tools/validate_assignment.py
```

真实 HTTP 集成测试包含一条不直接 SQL 审批的完整主流程：学生创建、管理员审批、管理员签发二维码、学生签到、到期完成和本人统计。另有 10 线程竞争同一重叠时段，验证恰好一个 `201`、其余为 `409 SLOT_CONFLICT`。AI 同时覆盖未配置、2 秒超时、非法／虚构候选、原始秘密不外发、误导文案不背书，以及本机真实 HTTP 模拟服务的正常 `source=AI` 路径。

这些测试使用临时数据库和注入时钟，不会污染开发数据库；本地模拟 AI 不代表已与真实模型供应商联调。

## 9. 六项冻结业务规则

| 参数 | 基线值 | 关键口径 |
|---|---|---|
| 最小预约粒度 | 30 分钟 | 起止按整点／半点对齐，时长为 30 的整数倍 |
| 单次时长 | 30—120 分钟 | 服务端创建事务重验 |
| 相邻时段 | 0 分钟 | 半开区间 `[start,end)`，首尾相等不冲突 |
| 提前预约窗口 | 7 天／168 小时 | `now < start ≤ now+168h` |
| 未签到自动释放 | 开始后 15 分钟 | `NO_SHOW`、释放占用并扣 10 分 |
| 爽约停权 | 30 天内 3 次，停权 7 天 | 停权期间禁止新预约，已有预约不自动取消 |

默认开放 08:00—22:00，不跨自然日；签到窗口 `[start-15min,start+15min)`；完成加 1 分，信用分限制在 0—100。完整定义以需求说明书、规则卡和 `backend/venue_rules.py` 为准。

## 10. 常见错误排查

| 现象 | 原因 | 处理 |
|---|---|---|
| 启动报 `idempotency_secret must contain at least 32 bytes` | 未设置必填幂等密钥 | 按 5.1 设置 `IDEMPOTENCY_HMAC_SECRET` 后重启 |
| 登录返回 `503 SERVICE_UNAVAILABLE` | 未配置微信且未显式开启开发登录 | 本地设置 `RESERVATION_ALLOW_DEV_LOGIN=1`，使用 `--seed` 和正确 dev code |
| 签到返回 `503` | 未配置安全 QR 密钥 | 设置至少 32 字节的 `QR_HMAC_SECRET`；不要接受无签名二维码 |
| `401 UNAUTHORIZED` | 缺少／错误 token，或 dev code 错误 | 重新登录，使用 `Authorization: Bearer <accessToken>` |
| `401 TOKEN_EXPIRED` | 会话已过期 | 重新调用登录接口，不要延长客户端本地时间绕过 |
| `403 FORBIDDEN` | 非本人资源或学生调用管理员接口 | 换用正确本人／管理员 token；不要传 `userId` 切换范围 |
| `403 BOOKING_SUSPENDED` | 账号处于有效停权期 | 查看 `GET /api/credit/me`；客户端不能自行解除 |
| `409 SLOT_CONFLICT` | 时段已被占用或并发竞争失败 | 重新查询 slots，换时段后用新的业务提交；网络重试保留原幂等键 |
| `409 CHECKIN_NOT_OPEN` / `CHECKIN_EXPIRED` | 不在签到窗口 | 按服务器时间，在开始前 15 分钟至开始后 15 分钟内签发并签到 |
| `409 IDEMPOTENCY_KEY_REUSED` | 同一幂等键对应不同预约内容 | 新业务更换 `clientRequestId`；不要复用旧键 |
| 数据库繁忙返回 `503` | SQLite 锁竞争 | 稍后重试；不要复制正在写入的数据库／WAL 当作备份 |
| 端口被占用 | 8000／8001 已被其他进程使用 | 使用 `--port 8002` 等空闲端口，并同步客户端地址 |
| 小程序提示域名不合法 | 正式环境不允许 HTTP／未备案域名 | 本地仅开发者工具使用开发设置；真机／发布配置真实 HTTPS 合法域名 |
| AI 返回 `AI_UNAVAILABLE` | 未配置或外部服务不可用 | 这是明确的规则降级；需要正常 AI 路径时配置 `AI_SERVICE_URL`／密钥并核对接口协议 |
| AI 返回 `AI_TIMEOUT` / `AI_INVALID_OUTPUT` | 外部服务超过 2 秒或输出不合规 | 使用规则候选，检查外部服务延迟和 JSON 结构；不会直接创建预约 |
| `node` 不是命令 | 未安装或未加入 PATH | 安装 Node.js 18+，或向联调脚本传 `--node <node.exe 路径>` |
| DOCX/PDF 内容不一致 | 修改 DOCX 后未重新导出 PDF | 重新导出并运行 `validate_assignment.py` |

## 11. Git 仓库与复现

- 本地路径：`C:\Users\Lenovo\Desktop\惠勇\campus-venue-reservation`
- 本地 URL：`file:///C:/Users/Lenovo/Desktop/惠勇/campus-venue-reservation`
- 默认分支：`main`
- **GitHub 公开仓库**：https://github.com/dli894673-wq/campus-venue-reservation
- 本地交付仍保留完整 `.git`；在线仓库地址与本地 Git 地址均已明确区分。
- 四位成员的 GitHub 协作权限和远程克隆尚未逐一验证，不虚构 PR 或多人协作记录。
- 分支策略：`main` 主干加短生命周期功能分支，例如 `feat/s1-slot-model`、`fix/booking-window-boundary`；合并前运行完整测试。

```powershell
# 检查交付包中的 Git 历史
git log --oneline --decorate -10
git status --short --branch

# 从 GitHub 克隆
git clone https://github.com/dli894673-wq/campus-venue-reservation.git

# 或从本地仓库再克隆
git clone "C:\Users\Lenovo\Desktop\惠勇\campus-venue-reservation"
```

生成完整提交包（要求当前 `main` 工作区干净，Git／Node 可用）：

```powershell
py -3 tools/package_submission.py
# 如命令不在 PATH：显式传 --git <git.exe> --node <node.exe>
```

脚本在仓库旁生成 `campus-venue-reservation-submit.zip`，ZIP 根目录为 `campus-venue-reservation/`，包含 `.git` 和历史对象。它会检查 CRC、必要文件和运行产物，再解压执行 `git fsck`、45 项后端测试、26 项 Node 测试、12 个真实客户端联调场景及 5 项开发者工具辅助测试。已有同名文件时会拒绝覆盖，可显式提供新的 `--output` 文件名。

当前提交作者使用小组名称 `第10086组` 和保留的无效邮箱 `course-project@example.invalid`，不冒充个人真实邮箱。后续协作可在当前仓库设置真实姓名与邮箱。学校要求本人签字、实际贡献统计或教师评分时，仍须由相应人员完成，不能由 AI 代签或虚构。

## 12. 学校文档与再生成

三份学校文档由 `tools/generate_from_school_templates.py` 按 `docs/templates/` 中的只读模板副本生成。日常运行不需要再生成；只有修改课程数据、原型或生成脚本时才执行：

```powershell
py -3 -m pip install -r tools/requirements.txt
py -3 tools/generate_prototypes.py
py -3 tools/generate_documents.py
py -3 tools/validate_assignment.py
```

重新生成 DOCX 后必须同步导出 PDF。学校 DOCX/PDF 已做内容与结构检查，但人工视觉复核和本人签字仍需提交人完成；自动检查不能代替打开 Word／WPS／PDF 阅读器检查排版。

更多记录：

- [会议纪要](docs/会议纪要/2026-11-22-需求与小程序启动纪要.md)（签名待补）
- [模板与工程评审记录](docs/评审记录/2026-11-22-模板与工程验证记录.md)
- [微信开发者工具实测](docs/07_微信开发者工具实测记录.md)
- [提交前待补信息](docs/提交前待补信息.md)

## 13. 最终答辩与源码归档（a5-archive）

- 实践报告：[Word](docs/11_专业基础实践报告.docx) / [PDF](docs/11_专业基础实践报告.pdf) / [离线 HTML](docs/13_专业基础实践报告.html)。基于学校 `.doc` 模板生成，保留封面、目录和教师评分页；正文 32 页，含 7 章、AI 帮倒忙及 4 页独立手写反思区。HTML 为自包含单文件，可离线打开、打印或导出 PDF。
- 新版答辩（按最新通知）：[12 页 5 分钟 PPT](docs/15_答辩PPT_5分钟.pptx) + [5 分钟代码与运行演示手册](docs/16_5分钟代码与运行演示手册.md) + [逐页答辩词](docs/17_答辩词.docx)。PPT 内含代码结构、关键函数、AI 代码和测试结果截图；讲解后进入独立 5 分钟参数扰动与手机演示。
- 历史 9 分钟答辩：[14 页版本](docs/12_答辩PPT_第10086组.pptx)保留供追溯，不再作为现场版本。
- 软件成果展示：[小程序交互式 HTML 展示](docs/14_小程序成果展示.html)，可在浏览器内演示学生、场地管理员、学院管理员的页面与状态流转；数据为内存 Mock，刷新重置。
- 现场边界演示：`py -3 tools/defense_demo.py`，11 个规则边界断言，不写数据库。
- 数据库导出：[zhiyue-demo.sql](database/export/zhiyue-demo.sql) 与 [manifest](database/export/zhiyue-demo.manifest.json)，由当前 SQLite 服务和开发种子实际生成。
- 归档标签：`a5-archive`；归档 ZIP 保留 `.git`、全部源码文档和数据库文本导出。

```powershell
py -3 tools/defense_demo.py
py -3 tools/generate_practice_report.py
powershell -ExecutionPolicy Bypass -File tools/finalize_practice_report.ps1
py -3 tools/generate_defense_ppt.py
py -3 tools/generate_defense_screenshots.py
py -3 tools/generate_defense_ppt_5min.py
py -3 tools/generate_html_report.py
py -3 tools/export_database.py
git tag -n a5-archive
```

报告中的个人反思必须由四位成员本人手写并签名；答辩前打印后核对页眉、目录、表格和装订，不得把 AI 或打印文字填入反思区。数据库导出是 SQLite 本地归档，不是云 MySQL 的生产备份。
