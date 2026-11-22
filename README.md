# 「智约」校园共享空间预约平台

课程项目需求与原型仓库，包含六项业务规则卡、14 条编号约束、三角色权限矩阵、22 条验收用例、12 页低保真原型，以及可运行的工程预览骨架。三份提交文档已按学校模板生成，并落实《专业基础实践》PPT 的管理端 6 模块和 AI 找位边界。

> 当前范围：需求分析、原型和工程准备。`backend/app.py` 是原型预览/健康检查服务，不是已经完成的正式预约后端。AI 找位、微信小程序、Vue 3 管理端、公有云和数据库事务属于后续实现目标。

## 1. Git 仓库地址

- **本地仓库路径**：`C:\Users\Lenovo\Desktop\惠勇\campus-venue-reservation`
- **本地 Git URL**：`file:///C:/Users/Lenovo/Desktop/惠勇/campus-venue-reservation`
- **默认主干分支**：`main`
- **远程仓库地址**：`【待填写真实 Git URL，例如课程 GitLab / GitHub 仓库】`

未提供远程地址，因此本文件不虚构链接。创建远程仓库后执行：

```powershell
git remote add origin "<你的真实远程仓库URL>"
git push -u origin main
```

如远程已存在，应先执行 `git remote -v`；仅在地址错误时用 `git remote set-url origin "<真实URL>"` 修正。

本地初始提交使用明确的小组占位作者。正式协作前请设置真实身份（仅当前仓库）：

```powershell
git config user.name "<真实姓名>"
git config user.email "<真实邮箱>"
```

### 克隆

```powershell
# 从当前本地仓库克隆（Windows）
git clone "C:\Users\Lenovo\Desktop\惠勇\campus-venue-reservation"

# 或从小组远程仓库克隆（填写后使用）
git clone "<你的真实远程仓库URL>"
cd campus-venue-reservation
git switch main
```

## 2. 本地运行

要求：Python 3.10 或更高版本。运行预览服务和单元测试不需要安装第三方 Python 包。

### Windows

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

当前包含 11 个冒烟单元测试，覆盖合法预约、粒度不整除、超时长、相邻/重叠、跨天、预约窗口、维护冲突、时间先后以及签到/自动释放边界。它们不替代需求说明书中的 22 条完整验收用例。

## 3. 六项冻结业务规则

| 参数 | 基线值 | 关键口径 |
|---|---|---|
| 最小预约粒度 | 30 分钟 | 起止按整点/半点对齐，时长为 30 的整数倍 |
| 单次最长时长 | 120 分钟 | 30≤end-start≤120 分钟 |
| 相邻时段 | 0 分钟 | 半开区间 `[start,end)`，首尾相等不冲突 |
| 提前预约窗口 | 7 天 / 168 小时 | `now<start≤now+168h` |
| 未签到自动释放 | 开始后 15 分钟 | 到时无有效签到则 `NO_SHOW`、释放并扣 10 分 |
| 爽约停权 | 30 天内 3 次，停权 7 天 | 停权期间禁止新预约，已有预约不自动取消 |

补充口径：默认开放 08:00—22:00；不得跨自然日；维护窗口禁约；签到窗口 `[start-15min,start+15min)`。完整定义以需求说明书和规则卡为准。

## 4. 交付物导航

| 交付物 | 文件 |
|---|---|
| 业务规则卡确认单 | [docs/01_业务规则卡确认单.docx](docs/01_业务规则卡确认单.docx) |
| 需求说明书 DOCX（学校模板） | [docs/02_需求说明书.docx](docs/02_需求说明书.docx) |
| 需求说明书 PDF | [docs/02_需求说明书.pdf](docs/02_需求说明书.pdf) |
| 小组分工与贡献表 | [docs/03_小组分工与贡献表.docx](docs/03_小组分工与贡献表.docx) |
| 原型截图 PDF | [docs/04_低保真原型.pdf](docs/04_低保真原型.pdf) |
| 原型可编辑源文档 | [docs/04_低保真原型.docx](docs/04_低保真原型.docx) |
| 提交前待补信息 | [docs/提交前待补信息.md](docs/提交前待补信息.md) |
| 自动验证结果 | [docs/05_验证报告.md](docs/05_验证报告.md) |

需求说明书按学校模板的 **7 章＋附录**编排，不含表格正文不少于 3500 字，包含权限矩阵、C-01～C-14、约束—用例对应表、TC-01～TC-22、学生端 6 页、管理端 6 模块、6 条可度量非功能需求、AI 找位与降级流程。原型 PDF 单独提供 12 页页面截图。学校原模板保存在 `docs/templates/`，未修改用户提供的原文件。

## 5. 目录结构

```text
campus-venue-reservation/
├── frontend/                 # 前端静态预览与 12 张原型图
│   ├── prototype/
│   ├── index.html
│   ├── app.js
│   └── styles.css
├── backend/                  # 后端预览服务、规则参考实现与测试
│   ├── app.py
│   ├── venue_rules.py
│   └── test_venue_rules.py
├── docs/                     # 规则卡、需求 DOCX/PDF、分工、原型 PDF/PNG、验证报告
│   ├── prototypes/
│   └── templates/            # 三份学校模板的只读副本，供可复现填版
├── deploy/                   # Windows / POSIX 启动脚本
├── tools/                    # 文档生成、原型生成、结构验证脚本
├── .gitignore
└── README.md
```

前端、后端、文档、部署脚本已分离。正式开发时，可在 `frontend/` 下拆分 `miniprogram/` 与 `admin/`，在 `backend/` 中增加鉴权、数据库、事务和 API 模块。

## 6. 分支策略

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

## 7. 文档与原型再生成（可选）

日常预览不需要此步骤。只有修改 `tools/assignment_data.py` 或原型生成脚本时才需要：

```powershell
py -3 -m pip install -r tools/requirements.txt
py -3 tools/generate_prototypes.py
py -3 tools/generate_documents.py
py -3 tools/validate_assignment.py
```

前三份提交文档由 `tools/generate_from_school_templates.py` 按 `docs/templates/` 中的学校模板填充，`tools/generate_documents.py` 会调用该模板生成器并同时制作原型源文档。`02_需求说明书.pdf` 和 `04_低保真原型.pdf` 分别由同名 DOCX 导出；重新生成 DOCX 后必须同步重新导出 PDF，再运行验证，避免源文档和 PDF 不一致。

## 8. 提交前必须完成

1. 将三份学校模板文档中的“待填写/待填”字段替换为真实班级、组号、姓名和学号，指导教师“惠勇”来自课程 PPT。
2. 小组讨论确认六项参数；规则一旦确认，学期内不得更换。
3. 按 4 人实际职责和每周计划小时填写分工表；Git 贡献、组内互评和个人系数分别留到作业四和教师考核，不虚构数据，也不再使用百分比占位。
4. 将本 README 的远程仓库占位替换为真实 URL，并确认 `git clone` 可获取全部文件；正式课程验收还需补充可访问的公有云地址。
5. 不得删除学校模板的 7 章＋附录、管理端 6 模块或后续考核表；提交前检查 DOCX/PDF 分页。
