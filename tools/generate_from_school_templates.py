# -*- coding: utf-8 -*-
"""严格使用学校模板样式生成规则卡、需求说明书和 4 人分工表。"""
from copy import deepcopy
from pathlib import Path
import re
from docx import Document
from docx.table import Table
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT
from docx.shared import Cm, Pt, RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

from assignment_data import PROJECT_NAME, VERSION, RULE_DATE, RULES, CONSTRAINTS, CASES, PROTOTYPES
from school_narrative import (
    OVERVIEW_SECTIONS, RULE_IMPACTS, ROLE_PARAGRAPHS, CONSTRAINT_INTRO,
    STATE_PARAGRAPHS, STUDENT_FUNCTIONS, AI_FUNCTION, ADMIN_FUNCTIONS,
    FUNCTION_COMMON, TEST_PARAGRAPHS, NFR_PARAGRAPHS, PROTOTYPE_PARAGRAPHS,
)

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
TEMPLATES = DOCS / "templates"
DARK = "0F172A"
BODY = "1E293B"
BLUE = "1D4ED8"
HEADER_FILL = "EFF3FA"
ALT_FILL = "F8FAFC"
MUTED = "64748B"
COURSE_NAME = "专业基础实践"
INSTRUCTOR = "惠勇"
COLLEGE = "计算机学院"
MAJOR = "软件工程"
CLASS_NAME = "软件工程A班"
GROUP_NAME = "第10086组"
MEMBERS = [
    ("李瀛环", "2024030202070", "组长", "进度与集成；规则卡；项目概述与业务约束", "8"),
    ("范宸嘉", "2024030202025", "组员", "权限矩阵；验收用例；非功能指标与测试", "8"),
    ("刘敏煌", "2024030202088", "组员", "小程序 6 页与后台 6 页原型；AI 找位交互", "8"),
    ("林安庆", "2024030202078", "组员", "Git 仓库；README；规则参考实现与验证", "8"),
]


def set_run(run, font="宋体", size=12, bold=False, color=BODY):
    run.font.name = font
    run._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), font)
    run.font.size = Pt(size)
    run.bold = bold
    run.font.color.rgb = RGBColor.from_string(color)


def clear_paragraph(paragraph):
    for child in list(paragraph._p):
        if child.tag != qn("w:pPr"):
            paragraph._p.remove(child)


def replace_paragraph(paragraph, text, font="宋体", size=12, bold=False, color=BODY):
    clear_paragraph(paragraph)
    run = paragraph.add_run(text)
    set_run(run, font, size, bold, color)
    return paragraph


def add_para(doc, text, size=12, bold=False, color=BODY, indent=True, style="Normal", space_after=6):
    p = doc.add_paragraph(style=style)
    p.paragraph_format.line_spacing = 1.45
    p.paragraph_format.space_after = Pt(space_after)
    if indent:
        p.paragraph_format.first_line_indent = Cm(0.74)
    run = p.add_run(text)
    set_run(run, "宋体", size, bold, color)
    return p


def add_heading(doc, text, level=2):
    # 学校模板只有 Heading 1/2；三级标题用 Normal 加直接格式，避免改变模板样式表。
    style = "Heading 1" if level == 1 else "Heading 2" if level == 2 else "Normal"
    p = doc.add_paragraph(style=style)
    p.paragraph_format.keep_with_next = True
    p.paragraph_format.space_before = Pt(12 if level < 3 else 8)
    p.paragraph_format.space_after = Pt(7 if level < 3 else 4)
    p.paragraph_format.first_line_indent = Cm(0)
    run = p.add_run(text)
    set_run(run, "黑体", 16 if level == 1 else 12.5 if level == 2 else 12, True, DARK if level == 1 else BLUE)
    return p


def set_shading(cell, fill):
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = tc_pr.find(qn("w:shd"))
    if shd is None:
        shd = OxmlElement("w:shd")
        tc_pr.append(shd)
    shd.set(qn("w:fill"), fill)


def set_cell(cell, text, size=9, bold=False, header=False, color=None, align=WD_ALIGN_PARAGRAPH.LEFT):
    paragraphs = cell.paragraphs
    p = paragraphs[0]
    for extra in paragraphs[1:]:
        cell._tc.remove(extra._p)
    replace_paragraph(p, str(text), "黑体" if header else "宋体", size, bold or header, color or (BLUE if header else BODY))
    p.alignment = align
    p.paragraph_format.line_spacing = 1.1
    p.paragraph_format.space_after = Pt(1)
    p.paragraph_format.space_before = Pt(1)
    p.paragraph_format.first_line_indent = Cm(0)
    cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER if header else WD_CELL_VERTICAL_ALIGNMENT.TOP
    set_shading(cell, HEADER_FILL if header else "FFFFFF")


def resize_rows(table, target):
    while len(table.rows) > target:
        table._tbl.remove(table.rows[-1]._tr)
    while len(table.rows) < target:
        table._tbl.append(deepcopy(table.rows[-1]._tr))


def repeat_header(row):
    tr_pr = row._tr.get_or_add_trPr()
    node = OxmlElement("w:tblHeader")
    node.set(qn("w:val"), "true")
    tr_pr.append(node)


def prevent_split(row):
    tr_pr = row._tr.get_or_add_trPr()
    tr_pr.append(OxmlElement("w:cantSplit"))


def add_template_table(doc, prototype, headers, rows, widths=None, font_size=8.5, no_split=True):
    tbl = deepcopy(prototype._tbl)
    body = doc._element.body
    body.insert(len(body) - 1, tbl)
    table = Table(tbl, doc._body)
    resize_rows(table, len(rows) + 1)
    table.autofit = False
    repeat_header(table.rows[0])
    for i, header in enumerate(headers):
        set_cell(table.rows[0].cells[i], header, font_size, True, True, align=WD_ALIGN_PARAGRAPH.CENTER)
        if widths:
            table.rows[0].cells[i].width = Cm(widths[i])
    for ri, values in enumerate(rows, start=1):
        if no_split:
            prevent_split(table.rows[ri])
        for ci, value in enumerate(values):
            set_cell(table.rows[ri].cells[ci], value, font_size)
            if widths:
                table.rows[ri].cells[ci].width = Cm(widths[ci])
            if ri % 2 == 0:
                set_shading(table.rows[ri].cells[ci], ALT_FILL)
    add_para(doc, "", size=6, indent=False, space_after=1)
    return table


def clear_body(doc):
    body = doc._element.body
    for child in list(body):
        if child.tag != qn("w:sectPr"):
            body.remove(child)


def set_core(doc, title):
    doc.core_properties.title = f"{PROJECT_NAME}—{title}"
    doc.core_properties.subject = "专业基础实践作业一"
    doc.core_properties.author = f"{CLASS_NAME}{GROUP_NAME}：{'、'.join(member[0] for member in MEMBERS)}"
    doc.core_properties.keywords = "智约,业务规则,需求说明书,权限,验收用例,AI找位"


def generate_rule_card():
    doc = Document(TEMPLATES / "模板-业务规则卡.docx")
    set_core(doc, "业务规则卡确认单")
    replace_paragraph(doc.paragraphs[0], "附件 A　业务规则卡确认单", "黑体", 16, True, DARK)
    replace_paragraph(doc.paragraphs[1], "对应作业：作业一　填写时点：第 1 周课上当场填写　小组人数：4 人", "宋体", 12, False, BODY)
    basic = doc.tables[0]
    values = [CLASS_NAME, GROUP_NAME, PROJECT_NAME, "2026 年 11 月 22 日"]
    for row, value in zip(basic.rows[1:], values):
        set_cell(row.cells[1], value, 11)
    params = doc.tables[1]
    chosen = ["30", "2", "允许紧邻", "7", "15", "3"]
    units = ["分钟", "小时（120 分钟）", "间隔 0 分钟，半开区间", "天（168 小时）", "分钟", "次，停 7 天"]
    for row, value, unit in zip(params.rows[1:], chosen, units):
        set_cell(row.cells[2], value, 11, True, color=BLUE, align=WD_ALIGN_PARAGRAPH.CENTER)
        set_cell(row.cells[3], unit, 10)
    replace_paragraph(doc.paragraphs[5], "本组选择“允许紧邻”：10:00—11:00 与 11:00—12:00 可以同时存在。统一采用半开区间 [start,end)，重叠判定为 new.start<old.end 且 old.start<new.end，严格不等。", "宋体", 11, False, BODY)
    replace_paragraph(doc.paragraphs[6], "六项参数已展开为 C-01～C-14 约束并配置验收用例；规则值自小组确认之日起生效，学期内不得更换，补充解释不得暗中改变边界。", "宋体", 11, False, BODY)
    signatures = doc.tables[2]
    resize_rows(signatures, 5)
    for i, row in enumerate(signatures.rows[1:]):
        set_cell(row.cells[0], MEMBERS[i][2], 10)
        set_cell(row.cells[1], MEMBERS[i][0], 10)
        set_cell(row.cells[2], MEMBERS[i][1], 10)
        set_cell(row.cells[3], "【本人签字】", 10)
    replace_paragraph(doc.paragraphs[9], "本组共 4 人。姓名、学号须与《小组分工与贡献表》一致，并由本人签字确认。", "宋体", 10.5, False, MUTED)
    output = DOCS / "01_业务规则卡确认单.docx"
    doc.save(output)
    return output


def generate_contribution():
    doc = Document(TEMPLATES / "模板-小组分工与贡献.docx")
    set_core(doc, "小组分工与贡献表")
    replace_paragraph(doc.paragraphs[1], "「智约」项目　小组分工与贡献表", "黑体", 16, True, DARK)
    replace_paragraph(doc.paragraphs[2], "对应作业：作业一首次提交，作业四更新终版　用途：计算个人系数　小组人数：4 人", "宋体", 12, False, BODY)
    members = MEMBERS
    table = doc.tables[0]
    resize_rows(table, 5)
    for row, (name, student_id, role, duty, hours) in zip(table.rows[1:], members):
        values = [name, student_id, role, duty, hours]
        for ci, value in enumerate(values):
            set_cell(row.cells[ci], value, 9)
    replace_paragraph(doc.paragraphs[4], "说明：李瀛环、范宸嘉、刘敏煌、林安庆的计划贡献基线各 25%，计划投入均为 8 小时/周。该比例只表示当前计划分工，不替代作业四按可复现 Git 数据、匿名互评和教师考核形成的个人系数。", "宋体", 10.5, False, MUTED)
    git_table = doc.tables[1]
    resize_rows(git_table, 5)
    for row, (name, _student_id, _role, duty, _hours) in zip(git_table.rows[1:], members):
        values = [name, "", "", duty, "作业四按 Git 复现"]
        for ci, value in enumerate(values):
            set_cell(row.cells[ci], value, 9)
    peer = doc.tables[2]
    resize_rows(peer, 5)
    for row, (name, *_rest) in zip(peer.rows[1:], members):
        for ci, value in enumerate([name, "", "", "", ""]):
            set_cell(row.cells[ci], value, 9)
    coefficient = doc.tables[3]
    resize_rows(coefficient, 5)
    for row, (name, *_rest) in zip(coefficient.rows[1:], members):
        for ci, value in enumerate([name, "教师填写", "教师填写", "教师填写", "教师填写"]):
            set_cell(row.cells[ci], value, 9)
    replace_paragraph(doc.paragraphs[9], "当前仅填写作业一的分工与负责模块。提交次数、增删行数和互评分须在作业四由真实证据生成，并保留统计命令与提交哈希。", "宋体", 10.5, False, MUTED)
    replace_paragraph(doc.paragraphs[10], "四位成员确认：姓名和学号与规则卡一致，职责调整须保留版本记录。", "宋体", 10.5, False, MUTED)
    replace_paragraph(doc.paragraphs[12], "以上四行仅预留教师考核空间，学生不填写个人系数。", "宋体", 10.5, False, MUTED)
    output = DOCS / "03_小组分工与贡献表.docx"
    doc.save(output)
    return output


def generate_requirements():
    doc = Document(TEMPLATES / "模板-需求说明书.docx")
    prototypes = list(doc.tables)
    clear_body(doc)
    set_core(doc, "需求说明书")
    p = doc.add_paragraph(style="Normal")
    replace_paragraph(p, f"{PROJECT_NAME}　需求说明书", "黑体", 16, True, DARK)
    add_para(doc, "对应作业：作业一　课程：专业基础实践　指导教师：惠勇　版本：V1.0　小组人数：4 人", bold=True, indent=False)
    add_template_table(doc, prototypes[0], ["项目", "内容", "项目", "内容"], [
        ["学院/专业", f"{COLLEGE}／{MAJOR}", "班级/小组", f"{CLASS_NAME}／{GROUP_NAME}"],
        ["小组成员", "李瀛环2024030202070、范宸嘉2024030202025、刘敏煌2024030202088、林安庆2024030202078", "提交日期", RULE_DATE],
    ], [2.2, 5.1, 2.2, 5.1], 9.5)
    add_para(doc, "文档说明：本文按学校模板规定的 7 章和附录组织。约束、权限和用例均与附件 A 的本组规则一致；原型单独收录于 docs/04_低保真原型.pdf，正文同时说明全部页面及跳转关系。", 10.5, color=MUTED, indent=False)

    add_heading(doc, "1 项目概述", 2)
    for title, paragraphs in OVERVIEW_SECTIONS:
        add_heading(doc, title, 3)
        for text in paragraphs:
            add_para(doc, text)
    add_heading(doc, "1.1 规则卡参数", 3)
    for text in RULE_IMPACTS:
        add_para(doc, text)
    add_template_table(doc, prototypes[0], ["编号", "参数", "本组冻结值", "实现影响摘要"], [
        [r["id"], r["name"], r["value"], r["definition"]] for r in RULES
    ], [1.3, 3.0, 4.0, 6.3], 8.5)

    add_heading(doc, "2 角色与权限", 2)
    for text in ROLE_PARAGRAPHS:
        add_para(doc, text)
    permission_rows = [
        ["本人预约记录", "本人（读写）", "本场地（读/审批）", "全院（读）", "学生只能操作本人记录，状态由流程改变"],
        ["他人预约记录", "不可见", "本场地（读，脱敏）", "全院（读）", "越权返回 FORBIDDEN，不泄露目标详情"],
        ["个人信息（基础资料）", "本人（读/部分写）", "本场地（履约必要）", "全院（读）", "密码、令牌和二维码密钥任何角色不可见"],
        ["手机号", "本人（可见）", "本场地（脱敏）", "全院（脱敏）", "必须单列；导出同样脱敏"],
        ["场地与开放时段", "全院（读公开信息）", "本场地（读写）", "全院（读写）", "内部维修备注不对学生公开"],
        ["利用率统计", "本人（仅个人统计）", "本场地（读）", "全院（读/导出）", "场地与全院统计对学生不可见"],
        ["操作日志", "不可见", "本场地（读）", "全院（读）", "仅追加，不可修改或删除"],
        ["信用分与爽约记录", "本人（读）", "本场地（读/处理申诉）", "全院（读/管理）", "申诉流程见第 3、4 章"],
    ]
    add_template_table(doc, prototypes[3], ["数据对象", "学生", "场地管理员", "学院管理员", "说明"], permission_rows,
                       [2.6, 2.5, 3.2, 3.1, 3.2], 8)

    add_heading(doc, "3 业务约束", 2)
    for text in CONSTRAINT_INTRO:
        add_para(doc, text)
    add_heading(doc, "3.1 约束条目表", 3)
    constraint_rows = [[c["id"], c["name"], c["trigger"], c["rule"], c["action"], c["cases"]] for c in CONSTRAINTS]
    add_template_table(doc, prototypes[1], ["编号", "约束名称", "触发条件", "判定规则", "系统行为", "对应用例"], constraint_rows,
                       [1.0, 1.7, 3.0, 3.8, 3.7, 1.4], 7.2)
    add_heading(doc, "3.2 约束与用例对应表", 3)
    add_template_table(doc, prototypes[1], ["编号", "约束名称", "覆盖重点", "对应正常/边界", "对应异常/并发/权限", "用例编号"], [
        [c["id"], c["name"], "触发、表达式、系统行为", "验证合法路径或等于边界", "验证拒绝、回滚、越权或状态保护", c["cases"]] for c in CONSTRAINTS
    ], [1.1, 2.2, 3.1, 3.1, 3.6, 1.5], 7.8)
    add_heading(doc, "3.3 状态机与错误处理", 3)
    for text in STATE_PARAGRAPHS:
        add_para(doc, text)

    add_heading(doc, "4 功能需求", 2)
    add_heading(doc, "4.1 学生端 6 页", 3)
    for title, text in STUDENT_FUNCTIONS:
        add_heading(doc, title, 3)
        add_para(doc, text, indent=False)
    add_heading(doc, "AI 找位助手（嵌入 MP-01／MP-02）", 3)
    add_para(doc, AI_FUNCTION)
    add_heading(doc, "4.2 管理端 6 模块", 3)
    for title, text in ADMIN_FUNCTIONS:
        add_heading(doc, title, 3)
        add_para(doc, text, indent=False)
    add_heading(doc, "4.3 共通输入、处理与异常", 3)
    for text in FUNCTION_COMMON:
        add_para(doc, text)

    add_heading(doc, "5 验收用例", 2)
    for text in TEST_PARAGRAPHS:
        add_para(doc, text)
    add_heading(doc, "5.1 用例执行表", 3)
    priority = {"TC-08": "中", "TC-18": "中"}
    case_rows = []
    for case_id, category, title, precondition, steps, expected, _constraints in CASES:
        case_rows.append([case_id, category, f"【{title}】{precondition}", steps, expected, priority.get(case_id, "高")])
    add_template_table(doc, prototypes[4], ["用例编号", "类型", "前置条件", "操作步骤", "预期结果", "优先级"], case_rows,
                       [1.3, 1.2, 3.8, 3.4, 3.8, 1.1], 7.4)
    add_heading(doc, "5.2 指定边界覆盖核对", 3)
    boundary_rows = [
        ["时隙首尾相接 1", "TC-06", "10:00—11:00 后接 11:00—12:00", "允许，old.end=new.start", "高", "半开区间"],
        ["时隙首尾相接 2", "TC-07", "10:00—11:00 与 10:30—11:30", "409 / SLOT_CONFLICT", "高", "正长度重叠"],
        ["跨天", "TC-08", "23:00—次日 01:00", "400 / CROSS_DAY_DISABLED", "中", "24 小时场地也拒绝"],
        ["最小粒度不整除", "TC-09", "10:00—10:45", "400 / INVALID_GRANULARITY", "高", "45 mod 30≠0"],
        ["超最长时长", "TC-10", "08:00—10:30", "400 / DURATION_TOO_LONG", "高", "150>120 分钟"],
        ["超出预约窗口", "TC-11", "start=T0+7 天+30 分钟", "400 / BOOKING_WINDOW_EXCEEDED", "高", "显示最晚可约时刻"],
        ["维护窗口内", "TC-12", "维护 13:00—15:00，新约 14:00—15:00", "409 / MAINTENANCE_CONFLICT", "高", "无订单写入"],
        ["结束早于开始", "TC-13", "11:00—10:30", "400 / INVALID_TIME_RANGE", "高", "服务端独立校验"],
    ]
    add_template_table(doc, prototypes[4], ["必含边界", "用例", "测试数据", "预期结果", "优先级", "判定备注"], boundary_rows,
                       [2.2, 1.2, 4.0, 3.6, 1.1, 2.5], 7.8)

    add_heading(doc, "6 非功能需求", 2)
    for title, paragraphs in NFR_PARAGRAPHS:
        add_heading(doc, title, 3)
        for text in paragraphs:
            add_para(doc, text)
    nfr_rows = [
        ["NFR-P01", "性能", "100 并发查询，P95≤1.5 秒，错误率<0.1%", "持续 5 分钟压测并保留脚本"],
        ["NFR-P02", "性能/一致性", "10 并发竞争仅 1 单成功；1000 条到期任务≤60 秒", "数据库计数、响应与任务日志"],
        ["NFR-S01", "安全", "五类越权场景拦截率 100%", "直接调用 API 并检查审计日志"],
        ["NFR-S02", "安全", "HTTPS；无明文密码/令牌/完整手机号泄露", "配置检查、日志与导出检查"],
        ["NFR-U01", "可用性", "主要预约≤5 步；5 名新用户至少 4 人独立完成", "任务观察与失败步骤记录"],
        ["NFR-U02", "可用性", "AI 超时 2 秒降级；普通流程不受模型故障影响", "故障注入与 360px 页面检查"],
    ]
    add_template_table(doc, prototypes[0], ["编号", "类别", "可度量目标", "验证方法"], nfr_rows, [2.0, 2.4, 6.2, 4.0], 8.3)

    add_heading(doc, "7 原型说明", 2)
    for text in PROTOTYPE_PARAGRAPHS:
        add_para(doc, text)
    prototype_rows = [[pid, name, platform, purpose] for pid, name, platform, purpose in PROTOTYPES]
    add_template_table(doc, prototypes[0], ["页面编号", "页面名称", "端", "页面目标与跳转依据"], prototype_rows,
                       [2.0, 3.0, 1.6, 8.0], 8.3)

    add_heading(doc, "附录 参考资料", 2)
    references = [
        "Git 仓库（公开在线）：https://github.com/dli894673-wq/campus-venue-reservation；本地可克隆地址：file:///C:/Users/Lenovo/Desktop/惠勇/campus-venue-reservation；默认分支 main。2026-12-10 已创建 GitHub 仓库并推送完整历史；远程 PR 和四位成员的远程协作／克隆权限未逐一验证，真实提交哈希作为核验证据。",
        "原型文件：docs/04_低保真原型.pdf；可编辑源文件：docs/04_低保真原型.docx；逐页 PNG：docs/prototypes/。本地预览启动后地址为 http://127.0.0.1:8000，仅用于本机展示，不是课程要求的公有云正式地址。",
        "学校模板：《模板-业务规则卡》《模板-需求说明书》《模板-小组分工与贡献》。课程参考：《专业基础实践》PPT，重点落实三角色、学生端 6 页、管理端 6 模块、AI 找位及其降级边界、Git 可复现和量化验收。",
        "规则与实现参考：同仓库 backend/venue_rules.py、backend/reservation_api.py 和对应测试。11 个规则测试与 34 个后端 HTTP 测试在本地验证通过，小程序到本地 SQLite 后端另有 12 个联调场景；这些证据不替代第 5 章 22 条完整验收，也不表示 Vue 管理端、公有云部署、真机或微信发布已经完成。",
        "已填信息：专业基础实践、惠勇、计算机学院软件工程、软件工程A班、第10086组，四位成员姓名与学号均已填写。本人签字及后续正式部署地址仍待补；公开 GitHub 仓库已创建，四位成员的远程协作与克隆权限未逐一验证。计划贡献基线各 25%，Git 贡献与互评在作业四按真实证据填写。",
    ]
    for text in references:
        add_para(doc, text, indent=False)
    output = DOCS / "02_需求说明书.docx"
    doc.save(output)
    return output


def main():
    for path in (generate_rule_card(), generate_requirements(), generate_contribution()):
        print(path.relative_to(ROOT))


if __name__ == "__main__":
    main()
