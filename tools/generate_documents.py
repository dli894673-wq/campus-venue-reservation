# -*- coding: utf-8 -*-
"""生成课程作业 DOCX：规则卡、需求说明书、分工表和原型图源文档。"""
from pathlib import Path
from collections import Counter
from docx import Document
from docx.enum.section import WD_ORIENT, WD_SECTION
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.shared import Cm, Inches, Pt, RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.enum.style import WD_STYLE_TYPE

from assignment_data import (
    PROJECT_NAME, VERSION, RULE_DATE, TEST_CLOCK, RULES, ASSUMPTIONS,
    PERMISSION_MATRIX, PERMISSION_DETAILS, CONSTRAINTS, CASES, PROTOTYPES,
    VALIDATION_ORDER,
)
from generate_from_school_templates import (
    generate_rule_card as generate_rule_card_from_template,
    generate_requirements as generate_requirements_from_template,
    generate_contribution as generate_contribution_from_template,
)

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
IMAGES = DOCS / "prototypes"
BLUE = "3157B7"
LIGHT_BLUE = "EAF0FB"
PALE_BLUE = "F4F7FC"
GRAY = "F1F3F6"
DARK = "20293A"
MUTED = "657085"
YELLOW = "FFF2CC"
WHITE = "FFFFFF"
RED = "B42318"


def set_cell_shading(cell, fill):
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = tc_pr.find(qn("w:shd"))
    if shd is None:
        shd = OxmlElement("w:shd")
        tc_pr.append(shd)
    shd.set(qn("w:fill"), fill)


def set_cell_margins(cell, top=80, start=100, bottom=80, end=100):
    tc = cell._tc
    tc_pr = tc.get_or_add_tcPr()
    tc_mar = tc_pr.first_child_found_in("w:tcMar")
    if tc_mar is None:
        tc_mar = OxmlElement("w:tcMar")
        tc_pr.append(tc_mar)
    for m, v in (("top", top), ("start", start), ("bottom", bottom), ("end", end)):
        node = tc_mar.find(qn(f"w:{m}"))
        if node is None:
            node = OxmlElement(f"w:{m}")
            tc_mar.append(node)
        node.set(qn("w:w"), str(v))
        node.set(qn("w:type"), "dxa")


def set_repeat_table_header(row):
    tr_pr = row._tr.get_or_add_trPr()
    tbl_header = OxmlElement("w:tblHeader")
    tbl_header.set(qn("w:val"), "true")
    tr_pr.append(tbl_header)


def set_row_cant_split(row):
    tr_pr = row._tr.get_or_add_trPr()
    cant_split = OxmlElement("w:cantSplit")
    tr_pr.append(cant_split)


def set_repeat_heading(paragraph):
    p_pr = paragraph._p.get_or_add_pPr()
    keep_next = OxmlElement("w:keepNext")
    p_pr.append(keep_next)


def set_run_font(run, name="微软雅黑", size=None, bold=None, color=None):
    run.font.name = name
    run._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), name)
    if size is not None:
        run.font.size = Pt(size)
    if bold is not None:
        run.bold = bold
    if color:
        run.font.color.rgb = RGBColor.from_string(color)


def add_page_number(paragraph):
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run("第 ")
    set_run_font(run, size=9, color=MUTED)
    fld = OxmlElement("w:fldSimple")
    fld.set(qn("w:instr"), "PAGE")
    paragraph._p.append(fld)
    run = paragraph.add_run(" 页")
    set_run_font(run, size=9, color=MUTED)


def configure_section(section, landscape=False):
    if landscape:
        section.orientation = WD_ORIENT.LANDSCAPE
        section.page_width, section.page_height = Cm(29.7), Cm(21.0)
        section.left_margin = section.right_margin = Cm(1.35)
        section.top_margin = section.bottom_margin = Cm(1.35)
    else:
        section.orientation = WD_ORIENT.PORTRAIT
        section.page_width, section.page_height = Cm(21.0), Cm(29.7)
        section.left_margin = section.right_margin = Cm(2.0)
        section.top_margin = section.bottom_margin = Cm(1.8)
    section.header_distance = Cm(0.7)
    section.footer_distance = Cm(0.7)
    section.header.is_linked_to_previous = True
    section.footer.is_linked_to_previous = True


def setup_document(title):
    doc = Document()
    configure_section(doc.sections[0])
    styles = doc.styles
    normal = styles["Normal"]
    normal.font.name = "微软雅黑"
    normal._element.rPr.rFonts.set(qn("w:eastAsia"), "微软雅黑")
    normal.font.size = Pt(10.5)
    normal.paragraph_format.line_spacing = 1.3
    normal.paragraph_format.space_after = Pt(5)
    for name, size, color in [("Title", 26, DARK), ("Heading 1", 18, BLUE), ("Heading 2", 14, DARK), ("Heading 3", 11.5, BLUE)]:
        style = styles[name]
        style.font.name = "微软雅黑"
        style._element.rPr.rFonts.set(qn("w:eastAsia"), "微软雅黑")
        style.font.size = Pt(size)
        style.font.bold = True
        style.font.color.rgb = RGBColor.from_string(color)
        style.paragraph_format.space_before = Pt(12)
        style.paragraph_format.space_after = Pt(7)
        style.paragraph_format.keep_with_next = True
    if "Small Note" not in [s.name for s in styles]:
        st = styles.add_style("Small Note", WD_STYLE_TYPE.PARAGRAPH)
        st.font.name = "微软雅黑"
        st._element.rPr.rFonts.set(qn("w:eastAsia"), "微软雅黑")
        st.font.size = Pt(9)
        st.font.color.rgb = RGBColor.from_string(MUTED)
        st.paragraph_format.line_spacing = 1.15
        st.paragraph_format.space_after = Pt(4)
    header = doc.sections[0].header.paragraphs[0]
    header.text = f"{PROJECT_NAME}  |  {title}  |  {VERSION}"
    header.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    for run in header.runs:
        set_run_font(run, size=8.5, color=MUTED)
    add_page_number(doc.sections[0].footer.paragraphs[0])
    doc.core_properties.title = f"{PROJECT_NAME}—{title}"
    doc.core_properties.subject = "课程作业：业务规则、需求、原型与工程准备"
    doc.core_properties.author = "课程项目小组（成员信息待填写）"
    doc.core_properties.keywords = "场地预约,业务规则,验收用例,权限矩阵,低保真原型"
    return doc


def add_text(doc, text, bold=False, color=None, size=None, align=None, style=None):
    p = doc.add_paragraph(style=style)
    if align is not None:
        p.alignment = align
    r = p.add_run(text)
    set_run_font(r, size=size, bold=bold, color=color)
    return p


def add_bullets(doc, items, level=0):
    for item in items:
        p = doc.add_paragraph()
        p.paragraph_format.left_indent = Cm(0.5 + 0.5*level)
        p.paragraph_format.first_line_indent = Cm(-0.35)
        r = p.add_run("• " + item)
        set_run_font(r, size=10.5)


def add_note(doc, text, label="说明"):
    table = doc.add_table(rows=1, cols=1)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    cell = table.cell(0, 0)
    set_cell_shading(cell, PALE_BLUE)
    set_cell_margins(cell, 110, 140, 110, 140)
    p = cell.paragraphs[0]
    r = p.add_run(f"{label}：")
    set_run_font(r, size=9.5, bold=True, color=BLUE)
    r = p.add_run(text)
    set_run_font(r, size=9.5, color=DARK)
    doc.add_paragraph().paragraph_format.space_after = Pt(0)


def add_table(doc, headers, rows, widths=None, font_size=9, header_fill=BLUE, no_split=True):
    table = doc.add_table(rows=1, cols=len(headers))
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    hdr = table.rows[0]
    set_repeat_table_header(hdr)
    for i, value in enumerate(headers):
        cell = hdr.cells[i]
        cell.text = str(value)
        set_cell_shading(cell, header_fill)
        cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
        set_cell_margins(cell)
        if widths:
            cell.width = widths[i]
        for p in cell.paragraphs:
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.space_after = Pt(0)
            for r in p.runs:
                set_run_font(r, size=font_size, bold=True, color=WHITE)
    for ridx, row in enumerate(rows):
        cells = table.add_row().cells
        if no_split:
            set_row_cant_split(table.rows[-1])
        for i, value in enumerate(row):
            cell = cells[i]
            cell.text = str(value)
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            set_cell_margins(cell)
            if widths:
                cell.width = widths[i]
            if ridx % 2 == 1:
                set_cell_shading(cell, "F8FAFD")
            for p in cell.paragraphs:
                p.paragraph_format.space_after = Pt(0)
                p.paragraph_format.line_spacing = 1.12
                for r in p.runs:
                    set_run_font(r, size=font_size, color=DARK)
    return table


def add_cover(doc, title, subtitle, doc_code):
    for _ in range(3):
        doc.add_paragraph()
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(PROJECT_NAME)
    set_run_font(r, size=19, bold=True, color=BLUE)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(28)
    r = p.add_run(title)
    set_run_font(r, size=30, bold=True, color=DARK)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(subtitle)
    set_run_font(r, size=13, color=MUTED)
    doc.add_paragraph()
    meta = [
        ["文档编号", doc_code, "版本", VERSION],
        ["课程名称", "【待填写】", "任课教师", "【待填写】"],
        ["学院/专业", "【待填写】", "小组名称", "【待填写】"],
        ["小组成员", "【待填写姓名与学号】", "文档日期", RULE_DATE],
    ]
    table = add_table(doc, ["项目", "内容", "项目", "内容"], meta, [Cm(2.5), Cm(5.0), Cm(2.5), Cm(5.0)], 10)
    for row in table.rows[1:]:
        for idx in (1, 3):
            if "待填写" in row.cells[idx].text:
                set_cell_shading(row.cells[idx], YELLOW)
    doc.add_paragraph()
    add_note(doc, "黄色单元格为提交前必须补齐的信息；本材料未虚构姓名、学号、课程或远程仓库地址。", "提交提示")
    doc.add_page_break()


def add_document_control(doc, requirement_refs=""):
    doc.add_heading("文档控制", level=1)
    add_table(doc, ["版本", "日期", "状态", "变更说明"], [[VERSION, RULE_DATE, "小组待确认", "首次形成规则、约束、用例与原型基线"]], [Cm(2), Cm(3), Cm(3), Cm(8)], 9.5)
    add_text(doc, "适用范围：" + (requirement_refs or "本课程项目的需求分析、原型评审与后续开发。"))
    add_text(doc, "时间口径：所有用例中的 T0 为受控测试时刻 " + TEST_CLOCK + "；实际执行时可整体平移。")


def generate_rule_card():
    doc = setup_document("业务规则卡确认单")
    add_cover(doc, "业务规则卡确认单", "六项核心参数基线 · 学期内冻结", "BR-CARD-001")
    add_document_control(doc, "用于确认六项业务规则及其可执行口径，并作为需求说明书和验收用例的唯一规则基线。")
    doc.add_heading("1. 确认声明", level=1)
    add_note(doc, "本组确认以下六项参数在学期内不更换。若实现中发现歧义，只能补充解释或修正文档错误，不改变参数值；任何变更须先取得课程教师书面同意并同步更新全部约束和用例。", "冻结约定")
    doc.add_heading("2. 六项业务规则卡", level=1)
    rows = [[r["id"], r["name"], r["value"], r["definition"], r["example"], r["constraints"]] for r in RULES]
    add_table(doc, ["编号", "参数", "确认值", "可执行定义", "示例", "约束"], rows,
              [Cm(1.1), Cm(2.0), Cm(2.4), Cm(5.0), Cm(4.1), Cm(1.8)], 8.2)
    doc.add_heading("3. 补充统一口径（不改变六项参数）", level=1)
    add_bullets(doc, ASSUMPTIONS)
    doc.add_heading("4. 边界示例确认", level=1)
    examples = [
        ["最小粒度", "09:00—09:30", "通过", "30 分钟且起止对齐"],
        ["最小粒度", "09:00—09:45", "拒绝", "45 mod 30≠0 / INVALID_GRANULARITY"],
        ["最长时长", "08:00—10:00", "通过", "D=120，等于上限"],
        ["最长时长", "08:00—10:30", "拒绝", "D=150 / DURATION_TOO_LONG"],
        ["相邻时段", "已有 10:00—11:00；新约 11:00—12:00", "通过", "old.end=new.start，半开区间不重叠"],
        ["预约窗口", "start=now+168h", "通过", "窗口右边界包含"],
        ["自动释放", "now=start+15min 且未签到", "记爽约", "释放、扣 10 分并通知"],
        ["爽约停权", "30 天内第 3 次有效爽约", "停权 7 天", "已有预约不自动取消"],
    ]
    add_table(doc, ["规则", "测试数据", "结论", "判定依据"], examples, [Cm(2.2), Cm(6.2), Cm(2.2), Cm(5.6)], 8.8)
    doc.add_heading("5. 小组确认签署", level=1)
    sign_rows = []
    for i in range(1, 5):
        sign_rows.append([f"成员 {i}", "【待填写】", "【待填写】", "已阅读并同意（待签）", "【待填写】"])
    add_table(doc, ["角色", "姓名", "学号", "确认意见", "签名/日期"], sign_rows,
              [Cm(2), Cm(3), Cm(3.5), Cm(4.5), Cm(3.2)], 9)
    add_text(doc, "组长（待签）：________________    场地管理员代表（待签）：________________    日期：____年__月__日")
    add_note(doc, "提交学习通前，请按学校模板调整封面字段，并将所有“待填写/待签”替换为真实信息。", "最终检查")
    path = DOCS / "01_业务规则卡确认单.docx"
    doc.save(path)
    return path


def generate_requirements():
    doc = setup_document("需求说明书")
    add_cover(doc, "需求说明书", "约束条目 · 权限矩阵 · 22 条验收用例 · 12 页原型", "SRS-001")
    add_document_control(doc, "覆盖学院公共场地预约的空档查询、下单、审批、签到、取消、爽约、申诉、信用分、统计和审计。")
    doc.add_heading("目录（静态）", level=1)
    toc = ["1 项目概述", "2 业务规则与统一口径", "3 角色与数据范围", "4 约束条目化（C-01～C-14）", "5 验收用例清单（TC-01～TC-22）", "6 状态机与错误码", "7 低保真原型", "8 需求追踪与验收检查"]
    add_bullets(doc, toc)

    doc.add_heading("1. 项目概述", level=1)
    doc.add_heading("1.1 背景与目标", level=2)
    add_text(doc, "系统面向学院公共研讨间、自习室和活动室，解决空档信息不透明、重复预约、签到失约和场地利用统计困难等问题。目标是以统一时间规则、服务端数据权限和可审计状态流转支撑预约全流程。")
    doc.add_heading("1.2 建设范围", level=2)
    add_bullets(doc, [
        "学生小程序：空档查询、预约下单、扫码签到、我的预约、取消与申诉、信用分。",
        "管理后台：场地与时段、预约审批、利用率统计、爽约名单；场地管理员限本场地，学院管理员限本学院。",
        "本期不包含：支付、门禁硬件直接控制、跨学院共享、复杂排课同步；接口可预留但不在本次验收范围。",
    ])
    doc.add_heading("1.3 角色与成功标准", level=2)
    add_table(doc, ["角色", "核心目标", "主要限制"], [
        ["学生", "查到真实空档、完成预约与签到、管理本人记录", "仅本人数据；停权期间不能创建新预约"],
        ["场地管理员", "维护授权场地、审批预约、处理本场地爽约", "不得查看或操作其他场地业务数据"],
        ["学院管理员", "监督全院场地、查看全院统计和审计日志", "敏感字段默认脱敏，导出留痕"],
    ], [Cm(3), Cm(7), Cm(6.2)], 9.2)

    doc.add_heading("2. 业务规则与统一口径", level=1)
    add_text(doc, "六项参数取自《业务规则卡确认单》，版本 " + VERSION + "，学期内冻结。")
    rows = [[r["id"], r["name"], r["value"], r["constraints"]] for r in RULES]
    add_table(doc, ["编号", "参数", "基线值", "对应约束"], rows, [Cm(1.5), Cm(4), Cm(6.7), Cm(4)], 9.2)
    doc.add_heading("2.1 补充口径", level=2)
    add_bullets(doc, ASSUMPTIONS)
    doc.add_heading("2.2 服务端校验顺序", level=2)
    add_text(doc, "同一请求同时违反多项规则时，按以下顺序返回首个错误；并发写入前仍需在事务内重检，避免“先查后写”竞态。")
    add_table(doc, ["顺序", "校验阶段"], [[i+1, v] for i, v in enumerate(VALIDATION_ORDER)], [Cm(2), Cm(14.2)], 9.5)

    doc.add_heading("3. 角色与数据范围", level=1)
    add_text(doc, "矩阵中的范围是可见与可操作的最大边界；具体字段仍按最小必要原则脱敏。")
    add_table(doc, ["数据类别", "学生", "场地管理员", "学院管理员"], PERMISSION_MATRIX,
              [Cm(4), Cm(4), Cm(4.2), Cm(4)], 10)
    doc.add_heading("3.1 字段级可见性与禁止事项", level=2)
    detail_rows = [[r[0], "学生：" + r[1], "场地管理员：" + r[2], "学院管理员：" + r[3], r[4]] for r in PERMISSION_DETAILS]
    add_table(doc, ["数据", "学生", "场地管理员", "学院管理员", "共同限制"], detail_rows,
              [Cm(1.5), Cm(3.4), Cm(4.0), Cm(3.6), Cm(3.7)], 8.1)
    add_note(doc, "“全院”仅指本学院，不代表全校；“本场地”仅指管理员授权表中的 venue_id 集合。所有列表、详情、统计和导出均在服务端执行同一数据范围过滤。", "权限实现")

    doc.add_heading("4. 约束条目化", level=1)
    add_text(doc, "共 14 条约束。每条均包含触发条件、可计算判定规则、违反或命中时的具体系统行为，以及对应用例编号。")
    for c in CONSTRAINTS:
        doc.add_heading(f'{c["id"]}  {c["name"]}', level=2)
        table = doc.add_table(rows=4, cols=2)
        table.style = "Table Grid"
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        table.autofit = False
        labels = ["要素 1｜触发条件", "要素 2｜判定规则", "要素 3｜系统行为", "要素 4｜对应用例"]
        values = [c["trigger"], c["rule"], c["action"], c["cases"]]
        for i, (label, value) in enumerate(zip(labels, values)):
            set_row_cant_split(table.rows[i])
            left, right = table.rows[i].cells
            left.width, right.width = Cm(3.4), Cm(12.8)
            left.text, right.text = label, value
            set_cell_shading(left, LIGHT_BLUE if i < 3 else "E8F5E9")
            for cell in (left, right):
                set_cell_margins(cell, 90, 120, 90, 120)
                cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.TOP
            for r in left.paragraphs[0].runs:
                set_run_font(r, size=9, bold=True, color=BLUE if i < 3 else "287A46")
            for p in right.paragraphs:
                p.paragraph_format.line_spacing = 1.15
                p.paragraph_format.space_after = Pt(0)
                for r in p.runs:
                    set_run_font(r, size=9.2, color=DARK, bold=(i == 3))

    # 用例采用横向页面，保证前置条件、步骤和预期结果完整可读。
    section = doc.add_section(WD_SECTION.NEW_PAGE)
    configure_section(section, landscape=True)
    doc.add_heading("5. 验收用例清单", level=1)
    counts = Counter(row[1] for row in CASES)
    add_text(doc, f'共 {len(CASES)} 条：正常流程 {counts["正常流程"]}、边界 {counts["边界"]}、并发 {counts["并发"]}、权限 {counts["权限"]}、状态流转 {counts["状态流转"]}。')
    add_note(doc, "D=T0+1 天（自然日）；V01 默认开放 08:00—22:00；V24 是专用于隔离跨天规则的 24 小时测试场地。除用例特别说明外，预约均在提前窗口内、无停权、无冲突，学生使用本人账号。", "统一前置条件")
    doc.add_heading("5.1 用例执行表", level=2)
    headers = ["用例编号", "类别", "用例名称", "前置条件", "操作步骤/测试数据", "预期结果（含错误码）", "约束"]
    widths = [Cm(1.55), Cm(1.55), Cm(2.7), Cm(5.0), Cm(5.0), Cm(6.3), Cm(2.2)]
    add_table(doc, headers, CASES, widths, 7.8, no_split=True)
    doc.add_heading("5.2 八条边界用例覆盖核对", level=2)
    boundary_check = [
        ["时隙首尾相接 1", "TC-06", "10:00—11:00 后接 11:00—12:00，允许"],
        ["时隙首尾相接 2", "TC-07", "10:00—11:00 与 10:30—11:30 实际重叠，拒绝"],
        ["跨天", "TC-08", "23:00—次日 01:00，拒绝 CROSS_DAY_DISABLED"],
        ["最小粒度不整除", "TC-09", "45 分钟，拒绝 INVALID_GRANULARITY"],
        ["超最长时长", "TC-10", "150 分钟，拒绝 DURATION_TOO_LONG"],
        ["超出预约窗口", "TC-11", "start>now+168h，拒绝 BOOKING_WINDOW_EXCEEDED"],
        ["维护窗口内", "TC-12", "与维护区间相交，拒绝 MAINTENANCE_CONFLICT"],
        ["结束早于开始", "TC-13", "end<start，拒绝 INVALID_TIME_RANGE"],
    ]
    add_table(doc, ["必含边界", "用例", "判定摘要"], boundary_check, [Cm(6), Cm(3), Cm(15)], 9)

    doc.add_heading("6. 状态机与错误码", level=1)
    doc.add_heading("6.1 预约状态定义", level=2)
    status_rows = [
        ["PENDING", "待审批", "是", "学生提交成功；可审批、驳回或开始前取消"],
        ["APPROVED", "已审批", "是", "审批通过；可签到、开始前取消或到期记爽约"],
        ["CHECKED_IN", "已签到", "是", "有效扫码成功；结束后自动完成"],
        ["COMPLETED", "已完成", "否", "终态；正常完成加 1 信用分"],
        ["CANCELLED", "已取消", "否", "终态；时段释放，不扣分"],
        ["REJECTED", "已驳回", "否", "终态；审批不通过，时段释放"],
        ["NO_SHOW", "已爽约", "否", "终态；释放、扣 10 分；申诉单独建单，不改写历史状态"],
    ]
    add_table(doc, ["状态", "含义", "占用场地", "进入/退出说明"], status_rows, [Cm(3), Cm(2.5), Cm(2.5), Cm(16)], 8.8)
    add_text(doc, "合法主流程：PENDING → APPROVED → CHECKED_IN → COMPLETED。分支：PENDING → REJECTED/CANCELLED；APPROVED → CANCELLED/NO_SHOW。其余流转统一拒绝。", bold=True, color=BLUE)
    doc.add_heading("6.2 统一错误码", level=2)
    error_rows = [
        ["INVALID_GRANULARITY", "400", "起止或时长未按 30 分钟对齐", "重新选择整点/半点"],
        ["DURATION_TOO_LONG", "400", "时长超过 120 分钟", "显示当前时长并缩短"],
        ["INVALID_TIME_RANGE", "400", "end≤start", "重新选择先后顺序"],
        ["CROSS_DAY_DISABLED", "400", "start/end 不在同一自然日", "拆分同日时段"],
        ["OUTSIDE_OPENING_HOURS", "400", "超出场地开放时间", "显示开放时间"],
        ["BOOKING_WINDOW_EXCEEDED", "400", "start>now+168h", "显示最晚可约时刻"],
        ["START_TIME_PASSED", "400", "start≤now", "重新选择未来时段"],
        ["SLOT_CONFLICT", "409", "与同场地占用预约重叠", "推荐最近 3 个空档"],
        ["MAINTENANCE_CONFLICT", "409", "与维护窗口重叠", "显示维护时间"],
        ["CHECKIN_NOT_OPEN / CHECKIN_EXPIRED", "409", "签到过早或过晚", "显示有效签到窗口"],
        ["BOOKING_SUSPENDED", "403", "处于爽约停权期", "显示恢复时刻"],
        ["FORBIDDEN", "403", "角色或数据范围越权", "不泄露目标数据并审计"],
        ["INVALID_STATE_TRANSITION", "409", "非法或重复状态流转", "提示刷新，不重复副作用"],
    ]
    add_table(doc, ["错误码", "HTTP", "触发含义", "页面行为"], error_rows, [Cm(6), Cm(1.6), Cm(8.5), Cm(8)], 8.3)

    # 原型恢复纵向，每页一张图。
    section = doc.add_section(WD_SECTION.NEW_PAGE)
    configure_section(section, landscape=False)
    doc.add_heading("7. 低保真原型", level=1)
    add_text(doc, "原型覆盖小程序 6 页和后台 6 页。以下图片同时收录于独立的《04_低保真原型.pdf》，便于逐页评审。")
    for idx, (page_id, name, platform, purpose) in enumerate(PROTOTYPES):
        if idx > 0:
            doc.add_page_break()
        doc.add_heading(f"7.{idx+1}  {page_id}  {name}（{platform}）", level=2)
        add_text(doc, "页面目标：" + purpose, style="Small Note")
        image_path = IMAGES / f"{page_id}.png"
        if platform == "小程序":
            doc.add_picture(str(image_path), width=Cm(11.3))
        else:
            doc.add_picture(str(image_path), width=Cm(16.5))
        doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
        caption = doc.add_paragraph(f"图 {idx+1}  {page_id}—{name}（灰度线框 + 单一强调色，非最终视觉稿）")
        caption.alignment = WD_ALIGN_PARAGRAPH.CENTER
        for r in caption.runs:
            set_run_font(r, size=8.5, color=MUTED)

    doc.add_page_break()
    doc.add_heading("8. 需求追踪与验收检查", level=1)
    trace_rows = [[r["name"], r["value"], r["constraints"], "；".join(c["cases"] for c in CONSTRAINTS if c["id"] in r["constraints"])] for r in RULES]
    # 合并重复用例引用，保持简洁。
    for row in trace_rows:
        refs = []
        for token in row[3].replace("～", "—").split("、"):
            if token and token not in refs:
                refs.append(token)
        row[3] = "、".join(refs)
    add_table(doc, ["规则卡参数", "冻结值", "约束", "主要验证用例"], trace_rows,
              [Cm(3), Cm(4.8), Cm(2.6), Cm(5.8)], 8.7)
    doc.add_heading("8.1 交付前检查清单", level=2)
    checklist = [
        "[x] 六项规则均有可计算表达式、系统错误码和对应用例。",
        "[x] 权限矩阵包含三角色 × 五类数据，并补充字段级可见范围。",
        f"[x] 用例共 {len(CASES)} 条，分类数量满足 5/8/1/4/4。",
        "[x] 八条指定边界逐项覆盖；首尾相接按 0 分钟和半开区间判定。",
        "[x] 小程序 6 页、后台 6 页原型齐全。",
        "[ ] 已按学校模板补齐课程、教师、小组、姓名、学号并签署确认。",
        "[ ] README 已填入真实远程 Git 仓库地址，小组分工已按实际贡献确认。",
    ]
    add_bullets(doc, checklist)
    add_note(doc, "文档内容检查通过不等于已完成学习通提交。请小组核对规则后签字，并按真实贡献填写分工表。", "提交边界")
    path = DOCS / "02_需求说明书.docx"
    doc.save(path)
    return path


def generate_contribution():
    doc = setup_document("小组分工与贡献表")
    add_cover(doc, "小组分工与贡献表", "任务分解 · 交付责任 · 实际贡献确认", "TEAM-001")
    add_document_control(doc, "记录本项目规则分析、需求编写、原型、工程准备、验证和整合的责任分工。")
    add_note(doc, "本表按 4 人小组编制，每人 25% 仅为计划分工，不是对真实贡献的事实认定。提交前须按实际工作修改贡献说明和占比，4 位成员共同确认并签字。", "重要")
    doc.add_heading("1. 小组信息", level=1)
    add_table(doc, ["项目", "内容"], [
        ["课程/班级", "【待填写】"], ["小组名称", "【待填写】"], ["小组人数", "4 人"], ["组长及联系方式", "【待填写】"],
        ["项目仓库", "本地：campus-venue-reservation；远程地址：【待填写真实 Git URL】"],
        ["统计周期", "2026-11-22 至【待填写】"],
    ], [Cm(4), Cm(12.2)], 9.5)
    doc.add_heading("2. 分工与贡献表（提交前按实际修改）", level=1)
    rows = [
        ["成员 A\n【姓名/学号】", "组长/需求负责人", "组织规则讨论；编写规则卡与 C-01～C-05；维护需求基线并统筹整合", "规则卡、需求第 1/2/4 章", "25%", "【待填写实际完成情况】"],
        ["成员 B\n【姓名/学号】", "权限与测试负责人", "设计权限矩阵；编写 C-06～C-14；整理 22 条用例与覆盖核对", "矩阵、约束、用例清单", "25%", "【待填写实际完成情况】"],
        ["成员 C\n【姓名/学号】", "原型与交互负责人", "制作小程序 6 页和后台 6 页；统一页面规则、状态与交互说明", "MP-01～MP-06、AD-01～AD-06、原型 PDF", "25%", "【待填写实际完成情况】"],
        ["成员 D\n【姓名/学号】", "工程与质量负责人", "建立目录、README 和分支约定；运行测试；检查文档并整合提交", "仓库、README、验证记录", "25%", "【待填写实际完成情况】"],
    ]
    add_table(doc, ["成员", "项目角色", "具体分工", "对应交付物", "计划占比", "实际贡献说明"], rows,
              [Cm(2.5), Cm(2.6), Cm(4.4), Cm(2.8), Cm(1.5), Cm(2.4)], 8.2)
    add_text(doc, "合计：100%（4 人计划值各 25%；如实际贡献不同，须同步调整每行并保持合计 100%）。", bold=True, color=RED)
    doc.add_heading("3. 个人贡献记录（每人一段）", level=1)
    for member in "ABCD":
        doc.add_heading(f"成员 {member}：【姓名 / 学号】", level=2)
        add_table(doc, ["记录项", "待填写内容"], [
            ["完成的任务与工作量", "【列出本人实际完成的文档章节、用例编号、原型页码、代码或验证工作】"],
            ["关键贡献/解决的问题", "【例如：统一半开区间口径、补充并发用例、修复权限越权场景】"],
            ["协作证据", "【会议纪要日期、评审记录、提交哈希或 Pull Request 编号】"],
            ["自评与组长确认", "本人自评：____%；组长确认：____%；签名：________"],
        ], [Cm(4), Cm(12.2)], 9)
    doc.add_heading("4. 协作与版本记录", level=1)
    add_table(doc, ["日期", "活动/会议", "参与人", "结论或产出", "证据链接/提交哈希"], [
        [RULE_DATE, "规则卡与需求基线讨论", "【待填写】", "确定 30 分钟、120 分钟、0 间隔、7 天、15 分钟、3 次停权 7 天", "【待填写】"],
        ["【待填写】", "原型评审", "【待填写】", "【待填写】", "【待填写】"],
        ["【待填写】", "用例评审与仓库检查", "【待填写】", "【待填写】", "【待填写】"],
    ], [Cm(2.5), Cm(3.3), Cm(2.7), Cm(5.1), Cm(2.6)], 8.5)
    doc.add_heading("5. 全员确认", level=1)
    add_text(doc, "我们确认本表反映实际分工和贡献，未由未参与者代签；如后续发生实质调整，将保留版本记录并由全员再次确认。")
    add_text(doc, "4 位成员签名：________________ / ________________ / ________________ / ________________")
    add_text(doc, "组长签名：________________    教师复核（如需）：________________    日期：____年__月__日")
    path = DOCS / "03_小组分工与贡献表.docx"
    doc.save(path)
    return path


def generate_prototype_doc():
    doc = setup_document("低保真原型")
    add_cover(doc, "低保真原型", "小程序 6 页 + 管理后台 6 页", "UI-WIREFRAME-001")
    add_document_control(doc, "用于需求评审的页面结构、信息层级与关键交互说明，不代表最终视觉设计。")
    doc.add_heading("原型页面清单", level=1)
    rows = [[pid, name, platform, purpose] for pid, name, platform, purpose in PROTOTYPES]
    add_table(doc, ["页面编号", "页面名称", "端", "页面目标"], rows, [Cm(2), Cm(3), Cm(2), Cm(9.2)], 9)
    add_note(doc, "关键统一口径：30 分钟粒度；最长 120 分钟；相邻 0 分钟；提前 168 小时；签到窗口 [start-15min,start+15min)；30 天内 3 次有效爽约停权 7 天。", "原型规则")
    for idx, (page_id, name, platform, purpose) in enumerate(PROTOTYPES):
        doc.add_page_break()
        doc.add_heading(f"{page_id}  {name}", level=1)
        add_text(doc, f"端：{platform}    页面目标：{purpose}", style="Small Note")
        image_path = IMAGES / f"{page_id}.png"
        doc.add_picture(str(image_path), width=Cm(11.5 if platform == "小程序" else 16.5))
        doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
        captions = {
            "MP-01": "交互：选择日期/场地→点选起止时隙→去预约；占用与维护不可选。",
            "MP-02": "交互：填写用途→确认规则→提交；成功后生成 PENDING，失败显示具体错误码与建议。",
            "MP-03": "交互：扫描动态码→校验本人/场地/状态/时间→CHECKED_IN；过晚提示 CHECKIN_EXPIRED。",
            "MP-04": "交互：按状态筛选本人订单；待审批/已审批可取消，已审批可进入签到。",
            "MP-05": "交互：选择取消原因并确认释放；爽约申诉单独建单，48 小时内一次。",
            "MP-06": "交互：查看信用变动、有效爽约次数和停权截止时刻；不展示他人记录。",
            "AD-01": "交互：管理员仅维护授权场地；维护窗口与预约冲突时禁止创建或审批。",
            "AD-02": "交互：查看详情和校验结果→通过/驳回；操作写日志并通知学生。",
            "AD-03": "交互：配置角色和场地授权→保存并写日志；权限范围由服务端令牌与授权表确定。",
            "AD-04": "交互：查看有效爽约与停权期限→处理申诉；通过后撤销有效标记并重算停权。",
            "AD-05": "交互：按权限范围筛选与导出；分子分母口径一致，敏感字段脱敏。",
            "AD-06": "交互：按权限范围检索审计事件→查看请求详情或脱敏导出；日志仅追加不可删除。",
        }
        add_note(doc, captions[page_id], "关键交互")
    path = DOCS / "04_低保真原型.docx"
    doc.save(path)
    return path


# 兼容旧脚本中“按函数名调用”的方式：公开函数同样指向学校模板实现，避免误生成旧版。
generate_rule_card = generate_rule_card_from_template
generate_requirements = generate_requirements_from_template
generate_contribution = generate_contribution_from_template


def main():
    # 前三份交付物始终使用学校模板；旧函数仅保留作历史参考，不参与再生成。
    outputs = [
        generate_rule_card_from_template(),
        generate_requirements_from_template(),
        generate_contribution_from_template(),
        generate_prototype_doc(),
    ]
    for output in outputs:
        print(output.relative_to(ROOT))


if __name__ == "__main__":
    main()
