# 「智约」校园共享空间预约平台

课程项目仓库，包含六项业务规则卡、14 条编号约束、三角色权限矩阵、22 条验收用例、12 页低保真原型、学生端 6 页微信小程序，以及可本地运行的 SQLite REST 后端。三份提交文档已按学校模板生成，并落实《专业基础实践》PPT 的管理端 6 模块和 AI 找位边界。

> 当前范围：学校文档、原型、原生微信小程序、Mock/REST 客户端适配和本地 SQLite REST 后端均已有可运行实现与自动测试。`backend/app.py` 仍是独立原型预览服务，预约接口位于 `backend/reservation_api.py`。本地实现不等于生产部署；HTTPS 合法域名、真实微信登录、真机验收、审核发布、搜索收录、Vue 3 管理端和独立调度器仍未完成。

## 1. 课程与小组信息

| 项目 | 内容 |
|---|---|
| 课程 | 专业基础实践 |
| 任课教师 | 惠勇 |
| 学院 / 专业 / 班级 | 计算机学院 / 软件工程 / 软件工程A班 |
| 小组 | 第10086组 |

| 成员 | 学号 | 计划角色与主要职责 | 计划投入 | 计划贡献基线 |
|---|---|---|---:|---:|
| 李瀛环 | 2024030202070 | 组长；进度与集成、规则卡、项目概述与业务约束 | 8 小时/周 | 25% |
| 范宸嘉 | 2024030202025 | 组员；权限矩阵、验收用例、非功能指标与测试 | 8 小时/周 | 25% |
| 刘敏煌 | 2024030202088 | 组员；小程序与后台原型、AI 找位交互 | 8 小时/周 | 25% |
| 林安庆 | 2024030202078 | 组员；Git 仓库、README、规则参考实现与验证 | 8 小时/周 | 25% |

以上 25% 是当前计划分工基线，不代替作业四的真实 Git 统计、组内互评和教师个人系数。四位学号已按用户提供信息填写，本人签字仍需补齐；会议纪要和评审记录分别保存在 `docs/会议纪要/`、`docs/评审记录/`，后者只引用真实检查与提交。

## 2. Git 仓库地址

- **本地仓库路径**：`C:\Users\Lenovo\Desktop\惠勇\campus-venue-reservation`
- **本地 Git URL**：`file:///C:/Users/Lenovo/Desktop/惠勇/campus-venue-reservation`
- **默认主干分支**：`main`
- **远程仓库要求**：按 2026-11-22 用户确认，本次不要求创建远程仓库，也不要求填写远程 URL、PR 链接或验证四位成员的远程克隆权限。

当前以真实本地提交哈希和本地新克隆验证作为核验证据，不填写虚构远程地址。

本地初始提交使用明确的小组占位作者。正式协作前请设置真实身份（仅当前仓库）：

```powershell
git config user.name "<真实姓名>"
git config user.email "<真实邮箱>"
```

### 克隆

```powershell
# 从当前本地仓库克隆（Windows）
git clone "C:\Users\Lenovo\Desktop\惠勇\campus-venue-reservation"

cd campus-venue-reservation
git switch main
```

## 3. 本地运行

要求：Python 3.10 或更高版本。运行预览服务和单元测试不需要安装第三方 Python 包。

### 微信小程序工程

- 源码目录：`miniprogram/`，可直接导入微信开发者工具。
- 已填写用户确认的小程序 AppID：`wx26eccdf74c0a2424`；默认仍使用本地 Mock，仅用于界面与规则演示，不等于已接入正式预约后端。
- 真机/发布前必须将 `config/index.js` 切换为 `rest`，并配置已加入合法域名的 HTTPS API；不得把 Mock 数据作为正式服务上传。
- 导入方法见[微信小程序说明](miniprogram/README.md)，审核与搜索步骤见[发布与搜索指南](docs/微信小程序发布与搜索.md)，后端接口见[REST 契约](docs/miniprogram-api-contract.md)。

### 本地 SQLite REST 后端

```powershell
# 仅本机开发显式开启；生产必须关闭并使用真实微信 code2session。
$env:RESERVATION_ALLOW_DEV_LOGIN = "1"
$env:QR_HMAC_SECRET = py -3 -c "import secrets; print(secrets.token_urlsafe(48))"
$env:IDEMPOTENCY_HMAC_SECRET = py -3 -c "import secrets; print(secrets.token_urlsafe(48))"
py -3 backend/reservation_api.py --database "$env:TEMP\campus-reservation-dev.sqlite3" --bind 127.0.0.1 --port 8001 --seed
```

开发登录码为 `dev:dev-student` / `dev:dev-peer`。默认只监听回环地址，完整配置、二维码和部署边界见[后端说明](backend/README.md)。上述 HTTP 地址不能直接作为微信正式合法域名。

### Windows 原型预览

```powershell
py -3 backend/app.py --port 8000
# 也可以执行：./deploy/start.ps1
```

### macOS / Linux

```bash
python3 backend/app.py --port 8000
# 也可以执行：sh deploy/start.sh
```

启动后访问：

- 原型预览：<http://127.0.0.1:8000>
- 健康检查：<http://127.0.0.1:8000/api/health>
- 规则参数：<http://127.0.0.1:8000/api/rules>

停止服务：在运行终端按 `Ctrl+C`。

### 规则测试

在仓库根目录运行：

```powershell
py -3 -m unittest discover -s backend -p "test_*.py" -v
```

当前包含 11 个规则单元测试和 30 个真实 HTTP 后端集成测试，共 41 项，覆盖时间边界、鉴权、本人隔离、幂等、事务冲突、签到、爽约、申诉、信用和 AI 降级。`tools/test_miniprogram_rest_integration.py` 另运行实际小程序 REST 客户端到本地后端的 12 个联调场景。它们不替代需求说明书中的 22 条完整验收或真机／生产验收。

```powershell
py -3 tools/test_miniprogram_rest_integration.py
py -3 tools/validate_miniprogram.py
```

## 4. 六项冻结业务规则

| 参数 | 基线值 | 关键口径 |
|---|---|---|
| 最小预约粒度 | 30 分钟 | 起止按整点/半点对齐，时长为 30 的整数倍 |
| 单次最长时长 | 120 分钟 | 30≤end-start≤120 分钟 |
| 相邻时段 | 0 分钟 | 半开区间 `[start,end)`，首尾相等不冲突 |
| 提前预约窗口 | 7 天 / 168 小时 | `now<start≤now+168h` |
| 未签到自动释放 | 开始后 15 分钟 | 到时无有效签到则 `NO_SHOW`、释放并扣 10 分 |
| 爽约停权 | 30 天内 3 次，停权 7 天 | 停权期间禁止新预约，已有预约不自动取消 |

补充口径：默认开放 08:00—22:00；不得跨自然日；维护窗口禁约；签到窗口 `[start-15min,start+15min)`。完整定义以需求说明书和规则卡为准。

## 5. 交付物导航

| 交付物 | 文件 |
|---|---|
| 业务规则卡确认单 | [docs/01_业务规则卡确认单.docx](docs/01_业务规则卡确认单.docx) |
| 需求说明书 DOCX（学校模板） | [docs/02_需求说明书.docx](docs/02_需求说明书.docx) |
| 需求说明书 PDF | [docs/02_需求说明书.pdf](docs/02_需求说明书.pdf) |
| 小组分工与贡献表 | [docs/03_小组分工与贡献表.docx](docs/03_小组分工与贡献表.docx) |
| 原型截图 PDF | [docs/04_低保真原型.pdf](docs/04_低保真原型.pdf) |
| 原型可编辑源文档 | [docs/04_低保真原型.docx](docs/04_低保真原型.docx) |
| 提交前待补信息 | [docs/提交前待补信息.md](docs/提交前待补信息.md) |
| 文档与规则自动验证 | [docs/05_验证报告.md](docs/05_验证报告.md) |
| 微信小程序验证 | [docs/06_微信小程序验证报告.md](docs/06_微信小程序验证报告.md) |
| 微信开发者工具实测 | [docs/07_微信开发者工具实测记录.md](docs/07_微信开发者工具实测记录.md) |
| REST 后端与客户端联调 | [docs/08_REST后端与客户端联调报告.md](docs/08_REST后端与客户端联调报告.md) |
| 会议纪要（讨论信息已整理，签名待补） | [docs/会议纪要/2026-11-22-需求与小程序启动纪要.md](docs/会议纪要/2026-11-22-需求与小程序启动纪要.md) |
| 真实提交与工程评审记录 | [docs/评审记录/2026-11-22-模板与工程验证记录.md](docs/评审记录/2026-11-22-模板与工程验证记录.md) |

需求说明书按学校模板的 **7 章＋附录**编排，不含表格正文不少于 3500 字，包含权限矩阵、C-01～C-14、约束—用例对应表、TC-01～TC-22、学生端 6 页、管理端 6 模块、6 条可度量非功能需求、AI 找位与降级流程。原型 PDF 单独提供 12 页页面截图。学校原模板保存在 `docs/templates/`，未修改用户提供的原文件。

## 6. 目录结构

```text
campus-venue-reservation/
├── miniprogram/              # 微信小程序 6 页、Mock/REST 服务层与规则测试
├── frontend/                 # 前端静态预览与 12 张原型图
│   ├── prototype/
│   ├── index.html
│   ├── app.js
│   └── styles.css
├── backend/                  # 原型预览、SQLite REST 后端、规则与 HTTP 测试
│   ├── app.py
│   ├── reservation_api.py
│   ├── reservation_service.py
│   ├── venue_rules.py
│   └── test_*.py
├── docs/                     # 规则卡、需求 DOCX/PDF、分工、原型 PDF/PNG、验证报告
│   ├── prototypes/
│   └── templates/            # 三份学校模板的只读副本，供可复现填版
├── deploy/                   # Windows / POSIX 启动脚本
├── tools/                    # 文档生成、原型生成、结构验证脚本
├── .gitignore
└── README.md
```

前端、后端、文档、部署脚本已分离。小程序通过 `services/api.js` 切换 Mock/REST；本地 REST 后端已实现鉴权、SQLite 事务、唯一占用约束和契约接口。生产部署仍需独立调度、运维监控、管理端审核接口及真实微信账号联调。

## 7. 分支策略

采用 **main 主干 + 短生命周期功能分支**：

- `main`：始终保持可运行、文档可打开、测试通过；禁止直接提交和强制推送。
- `feat/s1-slot-model`：时段与规则模型。
- `feat/s2-booking-flow`：预约、审批、取消状态流。
- `feat/s3-checkin-credit`：扫码签到、爽约和信用分。
- `docs/s1-requirements`：需求或原型文档修订。
- `fix/booking-window-boundary`：明确修复一个问题。

命名统一使用小写英文和短横线：`feat/s<迭代号>-<功能>`、`fix/<问题>`、`docs/<主题>`。

### 标准流程

```powershell
git switch main
git pull --ff-only origin main       # 配置远程后执行
git switch -c feat/s1-slot-model

# 修改后运行测试和文档结构检查
py -3 -m unittest discover -s backend -p "test_*.py" -v

git add <明确文件>
git commit -m "feat: implement slot model"
git push -u origin feat/s1-slot-model
```

随后创建 Pull Request / Merge Request，由至少 1 名非作者成员评审；确认测试通过、约束与用例同步更新后再合并。合并后删除已合入功能分支，不在功能分支上长期堆积无关修改。若本地尚未配置远程，可省略 `pull/push`，但不能省略测试与评审。

### 提交信息约定

使用 `feat / fix / docs / test / refactor / chore: 简短说明`，例如：

- `docs: define six frozen booking rules`
- `test: cover adjacent slot boundaries`
- `fix: reject overlapping maintenance window`

一次提交只做一类内聚修改；不要提交密钥、个人信息、临时 Office 文件或 `__pycache__`。

## 8. 文档与原型再生成（可选）

日常预览不需要此步骤。只有修改 `tools/assignment_data.py` 或原型生成脚本时才需要：

```powershell
py -3 -m pip install -r tools/requirements.txt
py -3 tools/generate_prototypes.py
py -3 tools/generate_documents.py
py -3 tools/validate_assignment.py
```

前三份提交文档由 `tools/generate_from_school_templates.py` 按 `docs/templates/` 中的学校模板填充，`tools/generate_documents.py` 会调用该模板生成器并同时制作原型源文档。`02_需求说明书.pdf` 和 `04_低保真原型.pdf` 分别由同名 DOCX 导出；重新生成 DOCX 后必须同步重新导出 PDF，再运行验证，避免源文档和 PDF 不一致。

## 9. 提交前必须完成

1. 课程、教师、学院、专业、班级、第10086组、四位姓名和学号已填写；本人签字仍须分别完成，不得代签。
2. 六项参数已于 2026-11-22 经全组确认，后续不得更换。
3. 按 4 人实际职责和每周计划小时填写分工表；Git 贡献、组内互评和个人系数分别留到作业四和教师考核，不虚构数据，也不把计划 25% 当作最终贡献。
4. 本次不要求远程仓库 URL、PR 或远程克隆权限；保留真实本地提交并验证本地 `git clone`。正式发布仍需补充实际 HTTPS 后端地址和微信发布证据。
5. 不得删除学校模板的 7 章＋附录、管理端 6 模块或后续考核表；提交前检查 DOCX/PDF 内容与结构，并在 Word/WPS 或 PDF 阅读器完成人工视觉复核。
