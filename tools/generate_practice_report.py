# -*- coding: utf-8 -*-
"""生成《专业基础实践》最终实践报告。

以学校提供的实践报告模板为准，保留封面、自动目录和教师评分页，替换正文。
不代写个人反思，每位成员保留一整页手写区域。
"""
from __future__ import annotations

from copy import deepcopy
from pathlib import Path
import re

from docx import Document
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
TEMPLATE = DOCS / "templates" / "模板-实践报告.docx"
OUTPUT = DOCS / "11_专业基础实践报告.docx"
BLUE = "1F4E78"
TEAM = [
    ("李瀛环", "2024030202070"),
    ("范宸嘉", "2024030202025"),
    ("刘敏煌", "2024030202088"),
    ("林安庆", "2024030202078"),
]


def set_run_font(run, name="Microsoft YaHei", size=10.5, bold=False, color=None):
    run.font.name = name
    run._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), name)
    run.font.size = Pt(size)
    run.bold = bold
    if color:
        run.font.color.rgb = RGBColor.from_string(color)


def shade(cell, color):
    tc_pr = cell._tc.get_or_add_tcPr()
    node = tc_pr.find(qn("w:shd"))
    if node is None:
        node = OxmlElement("w:shd")
        tc_pr.append(node)
    node.set(qn("w:fill"), color)


def shade_paragraph(paragraph, color="F3F4F6"):
    node = OxmlElement("w:shd")
    node.set(qn("w:fill"), color)
    paragraph._p.get_or_add_pPr().append(node)


def paragraph(doc, text, *, style=None, bold=False, size=10.5, align=None):
    p = doc.add_paragraph(style=style)
    if align is not None:
        p.alignment = align
    p.paragraph_format.space_after = Pt(4)
    set_run_font(p.add_run(text), size=size, bold=bold)
    return p


def bullets(doc, items):
    for item in items:
        p = paragraph(doc, f"• {item}")
        p.paragraph_format.left_indent = Cm(0.55)
        p.paragraph_format.first_line_indent = Cm(-0.3)


def numbered(doc, items):
    for index, item in enumerate(items, 1):
        p = paragraph(doc, f"{index}. {item}")
        p.paragraph_format.left_indent = Cm(0.55)
        p.paragraph_format.first_line_indent = Cm(-0.3)


def code(doc, text):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(2)
    p.paragraph_format.space_after = Pt(5)
    shade_paragraph(p)
    run = p.add_run(text)
    set_run_font(run, "Consolas", 8)
    return p


def table(doc, headers, rows, widths=None):
    t = doc.add_table(rows=1, cols=len(headers))
    t.style = "Table Grid"
    t.autofit = False
    for i, header in enumerate(headers):
        cell = t.rows[0].cells[i]
        cell.text = str(header)
        shade(cell, BLUE)
        cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
        for run in cell.paragraphs[0].runs:
            set_run_font(run, "Microsoft YaHei", 8.5, True, "FFFFFF")
    for row in rows:
        cells = t.add_row().cells
        for i, value in enumerate(row):
            cells[i].text = str(value)
            cells[i].vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            for p in cells[i].paragraphs:
                for run in p.runs:
                    set_run_font(run, "Microsoft YaHei", 8.5)
    if widths:
        total = sum(widths)
        if total > 14.5:
            widths = [width * 14.5 / total for width in widths]
        for row in t.rows:
            for i, width in enumerate(widths):
                row.cells[i].width = Cm(width)
    doc.add_paragraph()
    return t


def caption(doc, text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_run_font(p.add_run(text), "Microsoft YaHei", 9, False, "666666")


def image(doc, relative, text, width=11.5):
    path = DOCS / relative
    if not path.is_file():
        return
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.add_run().add_picture(str(path), width=Cm(width))
    caption(doc, text)


def build_body(template):
    doc = Document(template)
    for child in list(doc.element.body):
        if child.tag == qn("w:sectPr"):
            continue
        doc.element.body.remove(child)
    style = doc.styles["Normal"]
    style.font.name = "Microsoft YaHei"
    style._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")
    style.font.size = Pt(10.5)
    style.paragraph_format.line_spacing = 1.22
    style.paragraph_format.space_after = Pt(4)
    doc.styles["Heading 1"].paragraph_format.page_break_before = True

    # 第 1 章
    doc.add_heading("第1章 项目概述", 1)
    doc.add_heading("1.1 项目背景与选题理由", 2)
    paragraph(doc, "校园公共空间存在信息分散、预约靠人工登记、临时爽约难以追溯等问题。学生往往需要到现场确认教室或活动室是否空闲，管理员则需要人工核对时间段、审批申请、提醒签到和处理爽约。项目“智约校园共享空间预约平台”把场地开放时间、预约审批、动态二维码签到、取消与申诉、信用记录和统计汇总放到同一套可核验的业务流程中，目标不是做一个演示页面，而是形成可运行、可测试、可复现的工程。")
    paragraph(doc, "选题的第二个理由是规则明确且边界密集。一个看似简单的预约动作同时涉及 30 分钟粒度、30—120 分钟时长、相邻时段、半开区间、168 小时窗口、签到窗口、自动爽约和滚动停权。如果这些边界只写在文档里，前后端各自实现，很容易出现“页面可以点、接口却返回冲突”的问题。因此本项目把规则卡参数做成可执行校验，用自动测试固定行为，并把 AI 限定在“筛选和排序已有候选”的范围内，不允许它创建预约或改变业务状态。")
    paragraph(doc, "第三，项目刻意保留可复现证据。仓库同时保存源码、测试、数据库设计、接口契约、AI 使用记录、小程序日志验证、部署审查文档和 Git 历史。报告中的结论均能回到具体文件、函数、测试或提交；尚未完成的云端部署也会明确标记，不用 Mock、开发预览码或截图占位冒充线上验收。")

    doc.add_heading("1.2 项目目标与范围", 2)
    paragraph(doc, "总体目标是完成从学生查询空档到信用统计的闭环，并保留管理员审批与二维码签发能力。最小闭环为：登录后查询场地与空档，提交预约并占用时隙，管理员审批或驳回，管理员在签到窗口内签发动态二维码，学生扫码签到，到期后由服务自动完成或爽约，信用、预约列表和本人统计随之更新。关键状态包括 PENDING、APPROVED、CHECKED_IN，以及终态 REJECTED、CANCELLED、NO_SHOW、COMPLETED。")
    table(doc, ["范围", "已实现并验证", "未实现或未部署", "证据位置"], [
        ["学生端", "6 页原生小程序；Mock/REST 服务层；查询、预约、签到、取消、申诉、信用", "真实微信 code2session、真机正式验收、审核发布", "miniprogram/、docs/06"],
        ["REST 后端", "14 个接口；Bearer；幂等；审批；二维码；统计；审计与 Outbox", "云端生产实例、MySQL 适配", "backend/reservation_api.py"],
        ["AI 找位", "规则候选；2 秒超时降级；HTTP 适配器；隐私和误导文案防护", "真实外部 AI 供应商生产验收", "backend/reservation_service.py"],
        ["管理端", "审批/驳回/二维码 API；六模块低保真原型", "生产管理前端构建、Nginx 实际部署", "frontend/、docs/04"],
        ["发布材料", "GitHub、开发版本上传、体验版设置、审查 Word 文档", "非本组成员体验版复验、提交审核", "docs/evidence/、docs/09"],
    ], [2.4, 7.1, 5.5, 3.2])
    paragraph(doc, "需要特别区分“代码范围”和“生产范围”。Flask、Django、Vue 管理端和云 MySQL 并未被伪装成已完成：当前后端使用 Python 标准库和 SQLite，管理端只有原型与 API，云服务器缺失。报告第 6 章会给出实测结果与未完成边界，第 7 章给出后续整改顺序。")

    doc.add_heading("1.3 项目章程（含约束、假设、风险）", 2)
    table(doc, ["项目要素", "具体内容"], [
        ["交付对象", "课程评审教师、同组答辩成员、后续接手的开发同学"],
        ["成功标准", "规则边界可验证；关键功能可本地运行；测试可重复；证据可追溯；报告能让他人重建"],
        ["时间约束", "课程周期内分阶段提交；必须在答辩前完成报告、PPT、归档 tag 与 ZIP"],
        ["资源约束", "没有云服务器、正式小程序主体或真实支付资源；不能把不可获得的线上条件写成已完成"],
        ["技术假设", "Python 3.11+；Node.js 18+；SQLite 可写；Windows 本地使用 PowerShell；时间统一 Asia/Shanghai"],
        ["安全假设", "密钥只在本机或部署环境变量，不进入 Git；开发登录只允许回环地址"],
        ["主要风险", "前后端规则漂移；并发超卖；时间边界误判；AI 返回越权或误导内容；密钥泄露；证据与代码不一致"],
    ], [4.0, 14.0])
    paragraph(doc, "风险应对分别落在四道防线：第一，用规则单元测试固定 30 分钟粒度、168 小时和签到边界；第二，用 BEGIN IMMEDIATE 写事务和 (venue_id, slot_start) 唯一约束防止并发超卖；第三，鉴权由服务端 token 决定，客户端不能传入 userId 查看他人数据；第四，AI 读不到原始 query，只接收结构化偏好和真实候选，候选仍必须经过创建事务重新校验。")

    doc.add_heading("1.4 团队组织与分工", 2)
    table(doc, ["成员", "学号", "计划主责", "交叉复核"], [
        ["李瀛环", "2024030202070", "需求、内容与隐私；文档结构与规则跟踪", "与范宸嘉检查页面、声明与实际行为"],
        ["范宸嘉", "2024030202025", "测试与验收；真机/体验版与证据整理", "复核上传、测试结果和部署证据"],
        ["刘敏煌", "2024030202088", "小程序页面与版本；开发者工具操作", "由范宸嘉复核上传结果，不独自确认"],
        ["林安庆", "2024030202078", "REST 后端、数据库事务、Git 与复现", "与刘敏煌联调接口，不接受仅 Mock 结果"],
    ], [2.4, 3.5, 7.5, 4.6])
    paragraph(doc, "上述是计划分工，不冒充作业四的真实积分或互评结果。Git 提交作者使用小组身份，报告不把某一成员写成所有代码的唯一作者。实际协作证据包括 2026-11-22 的线上文字讨论、需求冻结、本地新克隆验证、GitHub 推送以及 2026-12-10 的规则、文档和上线审查材料迭代。")

    # 第 2 章
    doc.add_heading("第2章 需求分析", 1)
    doc.add_heading("2.1 规则卡参数", 2)
    paragraph(doc, "六项规则在 2026-11-22 冻结，后续修复改变实现方式但不改变规则参数。规则卡是本项目最重要的输入，因为它决定了哪些时间可以预约、哪些冲突必须拒绝、何时签到有效以及何时触发停权。")
    table(doc, ["参数", "冻结取值", "可判定语义", "落点"], [
        ["时隙粒度", "30 分钟", "起止分钟和时长均能被 30 整除", "venue_rules.py:4；utils/rules.js:2"],
        ["单次时长", "30—120 分钟", "小于30或大于120拒绝；边界值允许", "venue_rules.py:4-5"],
        ["相邻间隔", "0 分钟", "前一个 endAt 等于后一个 startAt 时允许", "overlaps: start_a < end_b and start_b < end_a"],
        ["预约窗口", "now < start ≤ now+168h", "开始时间已过或超过7天拒绝", "BOOKING_WINDOW"],
        ["签到窗口", "[start-15min, start+15min)", "左闭右开，15分钟边界严格", "can_check_in"],
        ["爽约与停权", "30天内3次，停权7天", "达到3次有效爽约后设置 suspended_until", "_rolling_no_show_count、_mark_no_show"],
    ], [2.8, 3.6, 7.5, 5.2])
    paragraph(doc, "规则参数不仅用于后端。小程序在提交前做交互提示，服务端在创建时做最终裁决，数据库以唯一占用槽兜底。若三者不一致，测试会暴露问题；因此规则变更必须同时修改两端常量、数据库迁移策略、种子数据、测试和文档。")

    doc.add_heading("2.2 角色与权限", 2)
    table(doc, ["角色", "可以做什么", "不能做什么", "服务端依据"], [
        ["学生 STUDENT", "本人场地/空档查询、预约、取消、签到、申诉、看信用与统计", "查看他人订单、批准预约、签发二维码", "token 中的 user.id 与 role"],
        ["场地管理员 VENUE_ADMIN", "在权限场地内审批、驳回、签发签到二维码", "冒充学生创建或查看他人数据", "管理员角色与预约状态/场地检查"],
        ["学院管理员 COLLEGE_ADMIN", "学院范围管理、统计与审计（接口已保留角色）", "绕过状态机直接改写预约", "角色校验与服务条件更新"],
        ["系统任务", "到期自动完成、未签到自动爽约、信用写入、Outbox", "代替管理员审批", "每次请求内的同一写事务"],
    ], [3.2, 7.2, 4.2, 3.8])
    paragraph(doc, "权限实现遵循“资源属于当前用户”的原则。登录响应不返回 openid、session_key 或 AppSecret；Bearer token 以不可逆摘要存储；本人列表、信用和统计均不接受 userId 查询参数。访问他人预约统一返回 403 FORBIDDEN，而不是把对象隐藏成 404，满足契约中对稳定错误码的要求。")

    doc.add_heading("2.3 业务约束", 2)
    numbered(doc, [
        "预约必须使用 Asia/Shanghai 时区并显式带 +08:00；开始与结束必须为同一自然日。",
        "预约开始时间必须晚于服务器当前时刻，且不得晚于 now+168 小时；窗口右端点允许。",
        "预约区间按 [startAt,endAt) 解释；相邻时段不重叠，真实重叠和维护窗口冲突必须拒绝。",
        "创建立即占用时隙；仅 PENDING、APPROVED、CHECKED_IN 占用。取消、拒绝、爽约、完成后释放。",
        "重复创建必须带 clientRequestId；同一用户同一键且内容相同返回首次结果，内容不同为 409。",
        "管理员只能处理 PENDING；审批再次检查未开始、开放状态和维护冲突；驳回必须释放占用并记录原因。",
        "扫码凭证绑定预约、本人、场地、随机数和过期时间；签发后 5 分钟有效，签到仍受原窗口限制。",
        "提交申诉不能直接返分或解除停权；本次没有实现申诉审核，不用 SQL 改状态冒充完成。",
    ])
    paragraph(doc, "这些约束通过三层方式实现：输入层做格式和字段检查，业务层按状态条件更新，数据库层用唯一索引和外键保证一致性。尤其是状态更新必须带 WHERE id=? AND status=?，否则两个并发请求都可能认为自己成功。")

    doc.add_heading("2.4 功能需求", 2)
    table(doc, ["模块", "主要功能", "接口/页面", "验证重点"], [
        ["认证", "微信开发登录/生产 login、token 过期", "POST /api/auth/login", "缺失/非法/过期 token"],
        ["查询", "场地的分页、空档状态、本人预约过滤", "GET /api/venues、slots、reservations", "半开区间、本人隔离"],
        ["预约", "创建、幂等、冲突、取消、审批", "POST /api/reservations、/cancel、/admin/...", "并发、状态、维护"],
        ["签到", "动态二维码签发和校验", "/check-in-qr、/check-in", "身份、过期、重复签到"],
        ["信用", "爽约、完成、申诉、滚动停权", "credit/me、appeals、statistics/me", "30天窗口和0/100边界"],
        ["AI", "自然语言找位、候选解释、降级", "POST /api/ai/slot-query", "不泄露 query、不创建预约"],
    ], [2.3, 5.3, 5.5, 4.0])

    doc.add_heading("2.5 验收用例", 2)
    paragraph(doc, "课程需求说明书中设计了 22 条验收用例，自动化测试不把它声称为“已在正式云系统全部通过”。本项目实际可复核的证据是：11 个规则单元测试、34 个真实 HTTP 集成测试（合计 45 项后端测试）、26 个 Node 单元/契约测试、12 个真实客户端—本地 HTTP/SQLite 联调场景和 5 个开发者工具辅助测试。下面列出与核心规则直接对应的代表用例。")
    table(doc, ["用例", "输入或操作", "预期", "实际证据"], [
        ["TC-01", "60 分钟、30 分钟对齐、未来时段", "创建成功，状态 PENDING", "test_valid_booking"],
        ["TC-02", "45 分钟", "INVALID_GRANULARITY", "test_granularity_not_divisible"],
        ["TC-03", "150 分钟", "DURATION_TOO_LONG", "test_duration_over_120_minutes"],
        ["TC-04", "前一单 10:00—11:00，新单 11:00—12:00", "允许，overlaps=False", "test_real_overlap_is_rejected"],
        ["TC-05", "开始时间等于 now/超过168h", "拒绝且错误码稳定", "test_start_time_and_booking_window"],
        ["TC-06", "签到窗口左边界/右边界", "左闭右开，右边界后爽约", "test_check_in_and_auto_release_boundary"],
        ["TC-07", "10线程竞争同一重叠区间", "恰好1个成功，其余冲突", "test_ten_thread_overlap_race_has_exactly_one_winner"],
        ["TC-08", "管理员审批、签到、完成、统计完整HTTP流程", "整条链路成功", "test_complete_http_flow_with_admin_approval_qr_checkin_and_statistics"],
    ], [1.7, 5.7, 4.8, 6.2])

    doc.add_heading("2.6 非功能性需求", 2)
    bullets(doc, [
        "可维护性：业务规则集中在 venue_rules.py，服务层通过常量引用，测试按错误码断言；接口错误码稳定，前端不依赖内部异常文本。",
        "安全性：手机号仅展示脱敏值；数据库不保存 AppSecret、二维码密钥或幂等 HMAC 密钥；校验请求大小、路径 ID、JSON 类型和权限。",
        "可用性：SQLite 锁冲突返回可重试 503；AI 超时 2 秒进入确定性规则降级；管理端和接口有统一的 JSON 包。",
        "可复现性：README 记录启动、测试、环境变量、排错和 Git 命令；GitHub 仓库保留历史；归档包保留 .git、数据库导出和验证结果。",
        "可观测性边界：当前审计和 Outbox 在数据库落库，但没有独立调度器、消息消费者、监控告警和云备份；不能把数据库记录称为已发送通知。",
    ])

    doc.add_heading("2.7 原型说明", 2)
    paragraph(doc, "学生端有找空档、提交预约、扫码签到、我的预约、取消与申诉、信用分 6 页；管理端有场地与时段、预约审批、用户与角色、爽约名单、利用率统计、操作日志 6 个模块。原型的作用是固定交互和权限边界，不把静态 PNG 当成上线截图。")
    image(doc, "frontend/prototype/MP-01.png", "图 2-1 学生端找空档低保真原型")
    image(doc, "frontend/prototype/AD-02.png", "图 2-2 管理端预约审批低保真原型")

    # 第 3 章
    doc.add_heading("第3章 系统设计", 1)
    doc.add_heading("3.1 总体架构设计", 2)
    paragraph(doc, "系统采用原生微信小程序客户端、REST 服务和 SQLite 数据库的分层结构。小程序页面只负责展示和用户交互，services/api.js 统一选择 Mock 或 REST，services/rest.js 负责契约转换，utils/request.js 负责 token、请求头、超时和 401 清理。后端由 reservation_api.py 负责 HTTP 路由和统一错误包，reservation_service.py 负责权限、状态机、事务和审计，venue_rules.py 负责纯规则函数。")
    table(doc, ["层", "输入", "输出", "关键职责"], [
        ["页面层", "用户点击、表单、扫码结果", "统一页面视图", "不直接拼 token、不伪造状态"],
        ["服务层", "页面意图、config.mode", "API 数据或 Mock 数据", "字段命名转换、错误标准化"],
        ["HTTP 层", "Method、Path、JSON、Bearer", "{code,message,data}", "路由、鉴权、读请求、异常映射"],
        ["业务层", "user、body、reservationId", "状态变化或 ApiError", "事务、所有权、规则复验、Outbox"],
        ["数据层", "SQL", "SQLite 行", "外键、唯一占用槽、WAL、显式事务"],
    ], [2.7, 5.2, 4.7, 5.8])
    paragraph(doc, "这种划分的取舍是“少依赖、可审计”。没有引入 web 框架和 ORM，HTTP 和 SQL 都显式可见，便于课程答辩逐行解释；代价是迁移到 MySQL、复杂分页、连接池和监控需要额外工作，报告第 3.5 节和 6.3 节会把这一代价说明白。")

    doc.add_heading("3.2 数据库与数据设计", 2)
    paragraph(doc, "数据库共有 11 张表、86 个字段、7 个显式索引，并通过外键和唯一约束保证关键不变量。 reservations 保存预约主记录，occupancy_slots 保存以 30 分钟为粒度的占用槽，主键或唯一约束为 (venue_id, slot_start)；该设计使“先 SELECT 后 INSERT”的检查不能成为唯一防线。")
    table(doc, ["表", "用途", "关键字段/约束"], [
        ["users", "人员、角色、信用、停权", "role CHECK；credit_score 0—100；wechat_openid/dev_login_code 唯一"],
        ["venues", "场地、容量、开放时间、状态", "capacity>0；status OPEN/CLOSED；requires_approval"],
        ["maintenance_windows", "场地维护", "venue_id 外键；start_at/end_at 区间"],
        ["reservations", "预约主记录与状态历史", "user_id/venue_id 外键；(user_id,client_request_id) 唯一"],
        ["occupancy_slots", "占用槽", "(venue_id,slot_start) 唯一；reservation_id 外键"],
        ["access_tokens", "Bearer token 摘要", "只存哈希和过期时间，不存明文 token"],
        ["media_objects", "媒体元数据", "不保存二进制；身份与合规状态需校验"],
        ["appeals", "爽约申诉", "reservation_id 唯一；48 小时窗口；当前不审核"],
        ["credit_changes", "信用流水", "delta、balance_after；部分唯一防重复爽约扣分"],
        ["audit_logs", "追加审计", "action、details_json；无业务外键但记录对象 ID"],
        ["outbox_events", "事务事件意图", "只保证同事务落库，尚无外部消费者"],
    ], [3.4, 5.1, 9.5])
    paragraph(doc, "时间统一以 TEXT 保存显式 +08:00 ISO 8601。这样跨平台可读、过滤简单，缺点是数据库侧不能像原生 timestamp 一样自动做时区转换，因此服务端必须严格验证偏移和边界。生产化到 MySQL 后应保持同一契约，并补上迁移脚本、备份恢复和数据库用户权限。")

    doc.add_heading("3.3 接口与交互设计", 2)
    paragraph(doc, "统一响应包为 {code,message,data}。成功码使用 OK，错误保留 VALIDATION_ERROR、SLOT_CONFLICT、FORBIDDEN、CHECKIN_EXPIRED 等稳定业务码。除登录外必须带 Authorization: Bearer；所有时间显式 +08:00；创建必须带 clientRequestId。共有 14 个 HTTP 操作，接口文档列出了参数、示例和错误表。")
    table(doc, ["分组", "数量", "代表操作", "前端交互"], [
        ["登录与查询", "5", "login、venues、slots、本人列表", "找空档页、我的预约页"],
        ["预约与取消", "2", "create、cancel", "提交预约页、取消与申诉页"],
        ["管理员", "3", "approve、reject、check-in-qr", "管理端原型与测试"],
        ["签到与申诉", "2", "check-in、appeals", "扫码签到页、申诉页"],
        ["信用与AI", "3", "credit/me、statistics/me、ai/slot-query", "信用页、找空档辅助"],
    ], [3.4, 1.5, 7.0, 6.1])
    paragraph(doc, "接口设计有两个容易混淆的点。第一，查询空档返回的可用状态只是快照，真正创建时必须在事务中重查；第二，AI 只能返回候选和排序解释，不能直接调用创建接口。测试分别覆盖了“空档显示可用但并发创建失败”和“AI返回看似可预约、数据库不新增预约”的情况。")

    doc.add_heading("3.4 核心流程与关键逻辑", 2)
    numbered(doc, [
        "学生点击创建：客户端校验格式并生成 clientRequestId；请求进入服务端后先校验 token 和角色。",
        "服务端开启 BEGIN IMMEDIATE：先查同用户幂等记录，再处理到期完成/爽约，再检查场地、窗口、时段、容量和停权。",
        "事务内插入 reservations、occupancy_slots、audit_logs 与 outbox_events；任何一步失败整体回滚。",
        "管理员审批：确认 PENDING、now<startAt、场地开放且无维护冲突；条件更新为 APPROVED。",
        "签到：管理员在 [start-15min,start+15min) 签发 5 分钟 HMAC 凭证；学生提交凭证，服务端校验绑定关系、窗口和状态。",
        "到期批处理：在写事务中把到期 APPROVED 标为 NO_SHOW 或 COMPLETED，写信用、审计和 Outbox；统计读取前也执行同一处理。",
    ])
    code(doc, "# 时间重叠的唯一参考表达式：严格不等，不把 end 与 start 相等视为重叠\nreturn start_a < end_b and start_b < end_a\n\n# 并发防线\nBEGIN IMMEDIATE\nINSERT INTO occupancy_slots(venue_id, slot_start, reservation_id) ...\nUNIQUE(venue_id, slot_start)")

    doc.add_heading("3.5 技术选型与部署方案", 2)
    table(doc, ["选择", "对比方案", "选择理由", "代价/边界"], [
        ["原生小程序", "uni-app/Taro", "课程要求 WXML/WXSS/CommonJS；无构建链也能打开", "跨端复用弱，服务层需自行封装"],
        ["Python 标准库", "Flask/Django", "依赖少、接口和 SQL 可逐行解释", "手写路由、连接池和监控需补"],
        ["SQLite + WAL", "MySQL/云数据库", "本地实测可运行、单文件易复现", "不满足最终作业的云 MySQL 要求；锁写单机边界"],
        ["唯一占用槽", "只靠 SELECT 预检", "数据库约束可拒绝绕过预检的并发写入", "行数更多，粒度变更需迁移/重建"],
        ["AI 仅筛选候选", "AI 自动下单/自动改状态", "可降级、可审计、避免模型幻觉变成业务事实", "智能体验有限，需要规则候选充足"],
    ], [3.1, 4.1, 6.2, 5.0])
    paragraph(doc, "部署目标是云服务器上的 MySQL、REST 服务、Nginx 与管理后台，同域 /api 反代并要求子路由刷新回退 index.html。当前实际部署仅为本地回环服务；没有云服务器，因此证书、云数据库、Nginx 和对象存储未验收。部署文档中的配置是目标模板，不是已执行证明。")

    # 第 4 章
    doc.add_heading("第4章 关键技术实现", 1)
    paragraph(doc, "本章解释四个答辩中最容易被追问的点：并发、时间规则、状态与鉴权、AI 边界。每个点都给出输入、输出、关键逻辑和验证方式。")
    doc.add_heading("4.1 并发防超卖：先抢占资格，再用唯一键兜底", 2)
    paragraph(doc, "create_reservation(self, user, body) 的输入是当前用户和已解析的创建参数，输出是预约视图。它先检查身份和字段，再使用 write_transaction() 开启 BEGIN IMMEDIATE。事务中的作用不只是“查询是否有冲突”，还包括幂等读取、到期状态处理、规则和场地检查、写入预约和占用槽、写审计和 Outbox。由于写资格在事务开始时取得，两个同重叠时段的请求不能同时通过检查；即使有绕过的写入方，occupancy_slots 的唯一键仍会拒绝第二份占用。")
    paragraph(doc, "测试用 10 个线程同时请求同一场地同一重叠区间，结果恰好一个 201，其余 9 个 SLOT_CONFLICT，数据库仅有一份占用。这个测试验证的是本地 SQLite 事务语义；迁移 MySQL 后必须重新跑同一类并发测试，确认隔离级别、死锁重试和唯一键行为，不能直接沿用结论。")
    doc.add_heading("4.2 时间和时区：显式 +08:00 + 半开区间", 2)
    paragraph(doc, "parse_time(value) 只接受带 +08:00 的 ISO 8601 字符串，format_time(value) 输出规范偏移并按微秒决定是否保留小数秒。validate_booking 的输入是 aware datetime，输出为成功或 BookingError；它依次判断 end>start、同一自然日、开放时间、30 分钟对齐、最大时长、开始已过和 168 小时窗口。overlaps() 的表达式只有 start_a < end_b and start_b < end_a，因此前一个结束等于后一个开始时返回 False。")
    paragraph(doc, "时区不是“看服务器本地时间”。服务端把操作时刻转换到 Asia/Shanghai，签到窗口以 startAt 加减偏移计算，自动爽约在 start+15min 触发；API 返回的每个时间都带 +08:00。Windows 的 PowerShell 启动命令与 Linux 云环境必须保持同一业务时区，部署文档要求记录服务器时区但业务规则不依赖系统默认时区。")
    doc.add_heading("4.3 状态机、权限和幂等", 2)
    paragraph(doc, "状态修改使用条件 UPDATE，成功条件是 rowcount==1。例如签到只允许 APPROVED 且在窗口内，重复签到不会被当成第二次成功；自动爽约也带 status='APPROVED' 和 check_in_at IS NULL 条件，学生签到与自动任务竞争时只有一条路径成功。管理员接口先检查角色，再检查 PENDING，审批时再检查 startAt/场地/维护，驳回在同一事务中释放占用。")
    paragraph(doc, "幂等键 clientRequestId 由客户端为一次业务操作生成，重试保持相同，新业务必须更换。服务端对本人和键唯一查找，并比较规范化内容摘要；相同内容直接返回原记录，不重复写槽和 Outbox；相同键不同内容返回 409 IDEMPOTENCY_KEY_REUSED。手机号参与摘要时使用独立 HMAC 密钥，数据库读取者不能仅靠掩码和普通哈希枚举恢复手机号。")
    doc.add_heading("4.4 AI 边界：候选可筛选，事实由服务端生成", 2)
    paragraph(doc, "ai_slot_query(self, user, body) 先用真实场地的可用候选构建列表，再把日期、时长、偏好和候选的标识/时间发给 HttpAICaller；原始 query、Bearer token、手机号、用户 ID、信用和完整预约不发送到外部。HttpAICaller 的超时为 2 秒，出现网络故障、HTTP 错误、超大响应、非法 JSON 或非法候选时进入确定性规则降级，并在 data.degraded/degradeReason/source 中明确标记。")
    paragraph(doc, "外部返回的文案由服务端重写，AI 不能声称“已预约”“无需审批”或“保证可用”。即使候选 ID 合法，候选也只是一份快照，最终创建必须重新经过事务。现有 AI 正常路径测试使用本机模拟 HTTP 服务验证协议与隐私，不代表真实外部供应商已经验收。")

    # 第 5 章
    doc.add_heading("第5章 AI帮倒忙", 1)
    paragraph(doc, "本章使用本项目实际发生的一次隐私与可信度返工。说明先区分证据口径：本次 AI 原始对话在会话日志中以任务摘要保存，不能把后来整理的文本冒充逐字聊天记录；下面引用的是实际记录的目标、代码行为和修复方向，并保留真实测试名称。")
    doc.add_heading("5.1 原始对话", 2)
    paragraph(doc, "当时的用户目标是“完成从预约到 AI 接入的完整闭环，功能完整、可用性强”，同时要求服务端掌握候选、AI 不能直接创建预约。AI 初版实现把用户 query 与结构字段一起发给外部 AI，并直接采用外部返回的解释文本。这个方案表面聪明：保留自然语言上下文的细节，解释也更像人话；实际上把用户误贴在 query 中的 token、手机号和自由文本秘密外发，还把“已预约成功”等模型文案当成系统事实。")
    code(doc, '请求目标（记录摘要）：\n"AI 只做找位辅助，候选由服务端生成，不能让模型直接创建预约。"\n\n初版发送示意：\n{"query": "<用户原始输入，可能含 token/手机号>",\n "date": "2026-11-23", "durationMinutes": 60}\n\n初版还直接使用：\nexplanation = ai_result["explanation"]')
    doc.add_heading("5.2 发现过程", 2)
    paragraph(doc, "复核和回归测试发现两个问题。第一，AI 适配器的测试曾只检查“有没有带 Authorization”和“候选是否存在”，没有捕获出站 payload；将 query 故意写成包含 token、手机号和自然语言后，测试发现原始文本会离开服务。第二，模拟外部 AI 返回“已为您预约成功，无需审批”时，如果后端原样透传解释，用户会以为数据库已经下单，但预约表没有新记录。")
    paragraph(doc, "暴露问题的不是页面截图，而是两个可重复的自动测试：test_ai_raw_query_secrets_are_never_forwarded 捕获真实出站偏好，检查 token、手机号和 query 不出现；test_ai_misleading_booking_claims_are_replaced_by_server_explanations 检查响应不含误导句、数据库没有新增预约。它们把“看起来安全”变成了“可以证明没有发送”。")
    doc.add_heading("5.3 改前改后", 2)
    paragraph(doc, "修复不是简单加一个黑名单字段，而是把内部自然语言输入和外部 AI 输入彻底分开：服务端消化 query，外部只接收去标识化结构和真实候选；候选解释和总说明由服务端模板生成。以下是依据真实修复整理的前后对照，符号表示接口契约和返回行为的变化，不冒充 Git 原始行级 patch。")
    code(doc, '- payload = {"query": raw_query, "date": date,\n-            "durationMinutes": duration}\n+ payload = {"date": date, "durationMinutes": duration,\n+            "preferredVenueIds": preferred_ids,\n+            "candidates": real_candidates}\n\n- explanation = ai_result["explanation"]\n- candidates = ai_result["candidates"]\n+ selected, explanation = ai_result\n+ candidates = server_filtered_real_candidates(selected)\n+ explanation = server_safe_explanation(candidates)\n\n# 回归：45 项后端测试中的 AI 正常 HTTP、降级、隐私和误导文案测试全部通过')
    paragraph(doc, "修复后，AI 的职责缩小为“从服务端给定候选中选择和排序”。它仍然可以提供有价值的排序，但不能扩大权限、不能产生新的场地、不能改变状态、不能成为审批或下单的权威来源。降级时 source 明确为 RULE_FALLBACK，degraded 为 true，前端不把 AI 故障误写成永久无场地。")
    doc.add_heading("5.4 沉淀为约束", 2)
    numbered(doc, [
        "外部 AI 的输入必须由白名单构建，默认不发送原始自然语言；对自由文本中的秘密做“不外发”而不是只做“禁止字段”检查。",
        "外部 AI 只能返回真实候选 ID 的筛选/重排；模型文案必须由服务端重写，禁止成为预约事实。",
        "所有候选都要回到创建事务重新验证；AI 调用失败时用 2 秒超时和明确降级，不能静默卡住或误报成功。",
        "新增 AI 能力先写隐私/误导回归测试，再检查正常路径和真实供应商联调；本地模拟 HTTP 通过不等于生产供应商通过。",
    ])

    # 第 6 章
    doc.add_heading("第6章 部署与测试", 1)
    doc.add_heading("6.1 测试过程", 2)
    paragraph(doc, "测试分为规则、HTTP、客户端、小程序日志和文档五层。规则层不依赖 HTTP，直接验证时间区间与状态条件；HTTP 层启动临时服务器、真实 SQLite 文件和随机测试密钥，覆盖鉴权、路由、事务、错误包和并发；客户端层用 Node 检查 REST 字段转换；联调层让实际 miniprogram/services/rest.js 经 HTTP 访问后端；文档层检查学校模板、图片、PDF、JSON 示例和日志字段。")
    code(doc, "# 在仓库根目录运行\npy -3 -m unittest discover -s backend -p \"test_*.py\" -v\npy -3 tools/test_miniprogram_rest_integration.py\npy -3 tools/validate_miniprogram.py\npy -3 tools/validate_assignment.py")
    table(doc, ["测试层", "命令", "结果", "覆盖"], [
        ["后端", "unittest discover backend", "45/45 通过", "11 规则 + 34 HTTP"],
        ["Node 单元/契约", "node --test miniprogram/tests/*.test.js", "26/26 通过", "规则、Mock、REST 视图"],
        ["客户端联调", "test_miniprogram_rest_integration.py", "12 场景通过", "登录→查询→创建→签到→信用"],
        ["开发者工具辅助", "test_wechat_devtools.py", "5/5 通过", "同步、六页日志、错误判定"],
        ["文档交付", "validate_assignment.py", "12 组检查通过", "模板、API、数据库、AI 日志"],
    ], [3.2, 7.2, 4.1, 4.0])
    doc.add_heading("6.2 测试结论", 2)
    paragraph(doc, "本地实测数据为：后端 45/45（通过率 100%），Node 26/26，真实客户端场景 12/12，辅助测试 5/5；文档自动检查 12 组通过。并发压测是 10 线程同时创建同一重叠区间，恰好 1 个成功、9 个冲突，数据库只有 1 个占用；这不是百万级压力测试，不能把它写成高并发生产容量结论。")
    table(doc, ["运行状态", "实际证据", "结论"], [
        ["本地端到端", "45 项后端和 12 个联调通过", "核心规则和接口闭环真实可运行"],
        ["小程序开发版本", "官方 CLI 上传 0.1.0 成功，包 65,382 字节", "上传链路通过"],
        ["体验版", "用户在公众平台确认设为体验版", "版本设置通过；体验版二维码未归档"],
        ["非本组成员", "扫描开发预览二维码提示无权限", "预览码权限限制，不能冒充体验版失败/通过"],
        ["线上生产", "无云服务器；没有管理后台公网 URL", "未部署，证书/白名单/备份/反代未有证据"],
    ], [3.1, 7.4, 7.1])
    doc.add_heading("6.3 系统部署", 2)
    paragraph(doc, "当前可复现部署是本地回环服务。将 mode 设为 rest 前必须先把 apiBaseUrl 改成真实且已配置合法域名的 HTTPS 地址；当前仓库默认 mode='mock'、apiBaseUrl='https://example.invalid'，这是为了防止误把未部署地址发给用户。生产目标需要云服务器、MySQL 8、管理前端构建、Nginx 同域 /api、HTTPS、缓存和备份恢复；由于没有云服务器，本次不把这些目标写成已经执行。")
    code(doc, '# 本地启动示例：密钥必须是环境变量，不是仓库明文\n$env:RESERVATION_ALLOW_DEV_LOGIN = "1"\n$env:QR_HMAC_SECRET = "<至少32字节随机值>"\n$env:IDEMPOTENCY_HMAC_SECRET = "<至少32字节独立随机值>"\npy -3 backend/reservation_api.py --database backend/dev.sqlite3 --seed\n# 另开终端运行小程序开发者工具，默认 Mock 不依赖此服务')
    paragraph(doc, "完整目标部署、环境变量、MySQL 备份恢复、Nginx 配置、证书、白名单和截图占位见 docs/10_部署与初始化数据记录.docx；上线记录单和已知证据状态见 docs/09_上线记录单.docx与docs/体验版验收记录.md。那些文档中的目标命令必须实际执行后才能勾选，不能用本报告的本地结果替代。")
    paragraph(doc, "长期保存的源码归档使用 Git 标签 a5-archive 与独立 ZIP；ZIP 保留 .git 历史并包含数据库导出文件。归档文件用于课程答辩后复现，不把未执行的云部署、未取得的证书或未通过的审核写入“已完成”字段。")

    # 第 7 章
    doc.add_heading("第7章 项目总结与反思", 1)
    doc.add_heading("7.1 项目过程总结（时间线、里程碑、主要困难与解决）", 2)
    table(doc, ["日期/阶段", "里程碑", "主要困难", "解决方式"], [
        ["2026-11-22", "分析模板、课程 PPT、确定规则卡与需求", "初版通用文档不符合学校模板；管理原型模块不全", "读取 DOCX 模板结构后重写；补齐用户/审计模块"],
        ["2026-11-22", "原生小程序六页、Mock 与规则参考实现", "中文人数解析、相邻区间误判", "改用解析测试和半开区间；把边界挂用例"],
        ["之后", "REST 契约、SQLite 服务、14 接口和集成测试", "前后端字段、状态、时区、幂等差异", "统一字段和错误包；真实客户端联调；唯一占用槽"],
        ["2026-12-10", "管理员审批/二维码、统计、AI HTTP 正常路径", "测试夹具替代真实流程；AI 隐私和文案风险", "新增 HTTP 测试；服务端重写 AI 说明；隐私回归"],
        ["2026-12-10", "GitHub、上传审查文档、体验版设置", "CLI 直连超时、非成员预览权限、缺云资源", "系统代理授权；明确预览限制；记录未完成边界"],
    ], [2.6, 5.3, 5.2, 4.9])
    paragraph(doc, "最难的不是写一个能返回成功 JSON 的接口，而是证明边界在不同入口仍然一致。规则单元测试能快速发现纯函数错误，真实 HTTP 测试能发现鉴权、事务、错误码和客户端字段的差异；后者让项目从“本地能跑”变成“能说明为什么可以跑”。另一类困难是证据边界：AI 日志、测试报告、学校文档、云部署状态会随代码变化而过时，需要每次扩展后回写，而不是只保留第一次截图。")

    doc.add_heading("7.2 团队协作与分工评价（互评结果、协作模式）", 2)
    paragraph(doc, "团队采用“讨论冻结规则、按切片实现、交叉复核、证据回写”的协作模式。规则一旦冻结，不能因为后端实现困难而偷偷改参数；接口变化先改契约和测试，再改客户端；上传、发布或云端结论必须由实际操作者确认，其他人复核，不把计划贡献当作真实贡献。2026-11-22 的线上微信群文字讨论形成了需求和启动纪要，后续文档以真实提交和测试结果更新。")
    paragraph(doc, "分工评价以职责完成情况为准，不虚构互评分数。李瀛环负责内容、隐私和模板落实；范宸嘉负责测试、体验版与验收证据；刘敏煌负责小程序页面和版本；林安庆负责 REST、数据库事务与复现。实际 Git 提交以小组身份记录，因此报告中不把某一个人的贡献写成不可核验的个人积分。")

    doc.add_heading("7.3 对课程设计与 AI 使用规范的建议", 2)
    bullets(doc, [
        "规则卡应同时给出可执行伪代码和边界样例，而不只给自然语言参数；这样前后端不必各自解释同一句话。",
        "AI 使用日志应记录“产出、验证、失败、返工”而不是只记录聊天截图；提示词原文保存要考虑隐私和会话导出限制，无法还原时明确说明摘要口径。",
        "部署证据应与代码提交绑定：同一提交对应 URL、二维码、截图、证书、备份和测试输出，避免答辩时出现“截图是旧版本”。",
        "课程可以要求一次真实的失败演示和修复回归，鼓励学生说明 AI 帮倒忙的案例，而不是只展示成功页面。",
        "无条件同学的线下复现应与线上验收分开评分；不能用 Mock 伪装提交审核，也不能因没有云资源否定本地工程能力。",
    ])

    doc.add_heading("7.4 个人反思报告（每位成员独立撰写签名）", 2)
    paragraph(doc, "以下四页留给四位成员本人用蓝/黑笔独立手写，不得由 AI 代写、打印或代签。每页包含姓名、学号、手写正文区和本人签名/日期；建议结合本人负责的切片写一个具体问题、一次 AI 建议、验证方式和个人收获。教师评分时以手写原件和签名判断，不以本打印说明代替。")
    doc.add_page_break()
    for index, (name, student_id) in enumerate(TEAM, 1):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        set_run_font(p.add_run(f"个人反思报告（{['一','二','三','四'][index-1]}）"), "Microsoft YaHei", 16, True, BLUE)
        p2 = doc.add_paragraph()
        p2.alignment = WD_ALIGN_PARAGRAPH.CENTER
        set_run_font(p2.add_run(f"姓名：{name}　　学号：{student_id}　　日期：____年__月__日"), "Microsoft YaHei", 11)
        reflection_table = doc.add_table(rows=1, cols=1)
        reflection_table.style = "Table Grid"
        cell = reflection_table.rows[0].cells[0]
        cell.width = Cm(14.5)
        p3 = cell.paragraphs[0]
        set_run_font(p3.add_run("本人手写区（建议不少于300字，须真实、具体，不得代写）"), "Microsoft YaHei", 10, False, "666666")
        for _ in range(18):
            cell.add_paragraph(" ")
        # 给单元格一个较大的最小高度，保证一页有足够书写空间。
        tr_pr = reflection_table.rows[0]._tr.get_or_add_trPr()
        tr_height = OxmlElement("w:trHeight")
        tr_height.set(qn("w:val"), "11200")
        tr_height.set(qn("w:hRule"), "atLeast")
        tr_pr.append(tr_height)
        p4 = doc.add_paragraph()
        p4.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        set_run_font(p4.add_run("本人签名：__________________　　日期：______年__月__日"), "Microsoft YaHei", 11)
        if index < 4:
            doc.add_page_break()
    return doc


def assemble(template):
    main = Document(template)
    # 原模板每章通过分节符另起页；替换正文后保留这一阅读习惯。
    main.styles["Heading 1"].paragraph_format.page_break_before = True
    body_paragraphs = list(main.paragraphs)
    start = next(p for p in body_paragraphs if p.text.strip().startswith("第1章 项目概述"))
    teacher = next(p for p in body_paragraphs if p.text.strip() == "教师评分")
    teacher_el = teacher._p
    keep_before_teacher = teacher_el.getprevious()
    if keep_before_teacher is not None and keep_before_teacher.find(".//" + qn("w:sectPr")) is not None:
        anchor = keep_before_teacher
    else:
        anchor = teacher_el
    # 删除模板第1章到教师评分之间的正文和示例。
    children = list(main.element.body)
    start_index = children.index(start._p)
    anchor_index = children.index(anchor)
    for child in children[start_index:anchor_index]:
        if child.getparent() is main.element.body:
            main.element.body.remove(child)

    # 模板中的旧目录项指向被替换的样例正文。删除旧缓存，改为一个真正的 TOC 域，
    # 由 Word 更新时按新标题重新生成目录；不让旧书签或旧页码残留。
    for p in list(main.paragraphs):
        if p.style.name.lower().startswith("toc"):
            element = p._p
            element.getparent().remove(element)
    toc_title = next(p for p in main.paragraphs if p.text.strip() == "目录")
    toc_field_paragraph = main.add_paragraph()
    fld = OxmlElement("w:fldSimple")
    fld.set(qn("w:instr"), r'TOC \o "1-3" \h \z \u')
    placeholder_run = OxmlElement("w:r")
    placeholder_text = OxmlElement("w:t")
    placeholder_text.text = "打开文档后更新目录"
    placeholder_run.append(placeholder_text)
    fld.append(placeholder_run)
    toc_field_paragraph._p.append(fld)
    toc_title._p.addnext(toc_field_paragraph._p)
    body = build_body(template)
    for child in list(body.element.body):
        if child.tag == qn("w:sectPr"):
            continue
        anchor.addprevious(deepcopy(child))
    # 模板在最后的评分表之后遗留了空段落，打印时会产生空白尾页。只保留
    # 最后的 sectPr，删除表格后的空段落。
    body_children = list(main.element.body)
    last_table_index = max(i for i, child in enumerate(body_children) if child.tag == qn("w:tbl"))
    for trailing in body_children[last_table_index + 1:]:
        if trailing.tag == qn("w:p") and not "".join(trailing.itertext()).strip():
            main.element.body.remove(trailing)
    # 请求 Word 打开时更新域；最终脚本还会显式调用 TOC/Field.Update。
    settings = main.settings.element
    update = settings.find(qn("w:updateFields"))
    if update is None:
        update = OxmlElement("w:updateFields")
        settings.append(update)
    update.set(qn("w:val"), "true")
    return main


def validate(doc):
    text = "\n".join(p.text for p in doc.paragraphs)
    for table in doc.tables:
        for row in table.rows:
            text += "\n" + "\n".join(cell.text for cell in row.cells)
    chinese = len(re.findall(r"[\u4e00-\u9fff]", text))
    assert chinese >= 6000, chinese
    for term in ("AI帮倒忙", "5.1 原始对话", "5.2 发现过程", "5.3 改前改后", "5.4 沉淀为约束", "7.4 个人反思报告", "李瀛环", "2024030202078", "BEGIN IMMEDIATE", "a5-archive"):
        assert term in text, term
    assert text.count("本人手写区") >= 4
    assert "课程设计报告" in text
    return {"chineseCharacters": chinese, "paragraphs": len(doc.paragraphs), "tables": len(doc.tables)}


def main():
    if not TEMPLATE.is_file():
        raise FileNotFoundError(TEMPLATE)
    doc = assemble(TEMPLATE)
    doc.save(OUTPUT)
    result = validate(Document(OUTPUT))
    print(result)
    print(OUTPUT)


if __name__ == "__main__":
    main()
