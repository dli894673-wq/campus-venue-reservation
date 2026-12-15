# -*- coding: utf-8 -*-
"""生成 14 页、9 分钟答辩 PPT。所有内容可编辑，备注包含时间和讲稿要点。"""
from __future__ import annotations

from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "docs" / "12_答辩PPT_第10086组.pptx"
NAVY = "14213D"
NAVY2 = "1E3A5F"
BLUE = "2F6FED"
CYAN = "45C4D6"
CORAL = "E76F51"
GOLD = "F2B84B"
GREEN = "2A9D8F"
PAPER = "F7F5EF"
WHITE = "FFFFFF"
INK = "1F2937"
MUTED = "6B7280"
LINE = "D9DEE7"
LIGHT_RED = "FDECE8"
LIGHT_GREEN = "E6F5F1"
LIGHT_BLUE = "EAF1FF"
FONT = "Microsoft YaHei"
MONO = "Consolas"


def rgb(value):
    return RGBColor.from_string(value)


def set_font(run, size=18, bold=False, color=INK, font=FONT, italic=False):
    run.font.name = font
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.italic = italic
    run.font.color.rgb = rgb(color)


def add_text(slide, left, top, width, height, text, *, size=18, bold=False, color=INK, font=FONT,
             align=PP_ALIGN.LEFT, valign=MSO_ANCHOR.TOP, margin=0.04, spacing=1.0, italic=False):
    box = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = box.text_frame
    tf.clear()
    tf.word_wrap = True
    tf.margin_left = Inches(margin)
    tf.margin_right = Inches(margin)
    tf.margin_top = Inches(margin)
    tf.margin_bottom = Inches(margin)
    tf.vertical_anchor = valign
    lines = str(text).split("\n")
    for i, line in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.line_spacing = spacing
        run = p.add_run()
        run.text = line
        set_font(run, size, bold, color, font, italic)
    return box


def box(slide, left, top, width, height, fill=WHITE, line=None, radius=True, line_width=1.0):
    shape_type = MSO_SHAPE.ROUNDED_RECTANGLE if radius else MSO_SHAPE.RECTANGLE
    shape = slide.shapes.add_shape(shape_type, Inches(left), Inches(top), Inches(width), Inches(height))
    shape.fill.solid()
    shape.fill.fore_color.rgb = rgb(fill)
    if line:
        shape.line.color.rgb = rgb(line)
        shape.line.width = Pt(line_width)
    else:
        shape.line.fill.background()
    if radius:
        try:
            shape.adjustments[0] = 0.08
        except IndexError:
            pass
    return shape


def rule(slide, left, top, width, color=BLUE, height=0.035):
    shape = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(left), Inches(top), Inches(width), Inches(height))
    shape.fill.solid()
    shape.fill.fore_color.rgb = rgb(color)
    shape.line.fill.background()


def add_slide(prs, index, section, title, timer, dark=False):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = rgb(NAVY if dark else PAPER)
    if dark:
        return slide
    add_text(slide, 0.62, 0.25, 7.8, 0.28, section.upper(), size=10, bold=True, color=BLUE)
    add_text(slide, 0.62, 0.54, 10.7, 0.62, title, size=28, bold=True, color=NAVY)
    rule(slide, 0.62, 1.19, 12.1, LINE, 0.025)
    # timer pill
    pill = box(slide, 11.35, 0.34, 1.35, 0.38, fill=NAVY, radius=True)
    add_text(slide, 11.38, 0.375, 1.29, 0.27, timer, size=10, bold=True, color=WHITE, align=PP_ALIGN.CENTER, margin=0)
    add_text(slide, 0.62, 7.13, 8.8, 0.2, "智约 · 校园共享空间预约平台  |  第10086组", size=9, color=MUTED)
    add_text(slide, 12.0, 7.12, 0.7, 0.2, f"{index:02d}/14", size=9, color=MUTED, align=PP_ALIGN.RIGHT)
    return slide


def add_notes(slide, text):
    slide.notes_slide.notes_text_frame.text = text


def card(slide, left, top, width, height, title, body, *, color=BLUE, fill=WHITE,
         title_size=17, body_size=14, mono=False):
    box(slide, left, top, width, height, fill=fill, line=LINE)
    rule(slide, left + 0.20, top + 0.22, 0.48, color, 0.055)
    add_text(slide, left + 0.20, top + 0.35, width - 0.40, 0.38, title, size=title_size, bold=True, color=NAVY)
    add_text(slide, left + 0.20, top + 0.86, width - 0.40, height - 1.0, body,
             size=body_size, color=INK, font=MONO if mono else FONT, spacing=1.05)


def code_panel(slide, left, top, width, height, title, code, *, color=BLUE, fill=WHITE):
    box(slide, left, top, width, height, fill=fill, line=LINE)
    add_text(slide, left + 0.18, top + 0.14, width - 0.36, 0.28, title, size=12, bold=True, color=color)
    panel = box(slide, left + 0.16, top + 0.5, width - 0.32, height - 0.66, fill="F3F4F6", line=None, radius=False)
    add_text(slide, left + 0.28, top + 0.62, width - 0.56, height - 0.88, code,
             size=11.5, color=INK, font=MONO, spacing=1.05)


def styled_table(slide, left, top, width, height, headers, rows, col_widths, font_size=11):
    table_shape = slide.shapes.add_table(len(rows) + 1, len(headers), Inches(left), Inches(top), Inches(width), Inches(height))
    table = table_shape.table
    total = sum(col_widths)
    for i, value in enumerate(headers):
        cell = table.cell(0, i)
        cell.text = value
        cell.fill.solid()
        cell.fill.fore_color.rgb = rgb(NAVY2)
        cell.margin_left = Inches(0.08)
        cell.margin_right = Inches(0.06)
        cell.margin_top = Inches(0.04)
        cell.margin_bottom = Inches(0.04)
        cell.vertical_anchor = MSO_ANCHOR.MIDDLE
        for p in cell.text_frame.paragraphs:
            for run in p.runs:
                set_font(run, font_size, True, WHITE)
    for ri, row in enumerate(rows, 1):
        for ci, value in enumerate(row):
            cell = table.cell(ri, ci)
            cell.text = str(value)
            cell.fill.solid()
            cell.fill.fore_color.rgb = rgb(WHITE if ri % 2 else "EEF3F9")
            cell.margin_left = Inches(0.08)
            cell.margin_right = Inches(0.06)
            cell.margin_top = Inches(0.035)
            cell.margin_bottom = Inches(0.035)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            for p in cell.text_frame.paragraphs:
                for run in p.runs:
                    set_font(run, font_size, False, INK)
    for ci, cw in enumerate(col_widths):
        table.columns[ci].width = Inches(width * cw / total)
    return table


def build():
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)

    # 1 cover
    s = prs.slides.add_slide(prs.slide_layouts[6])
    s.background.fill.solid()
    s.background.fill.fore_color.rgb = rgb(NAVY)
    # geometry
    for x, y, d, color in [(9.3, -1.0, 4.4, NAVY2), (11.0, 4.6, 3.0, BLUE), (10.1, 5.9, 2.0, CYAN)]:
        shape = s.shapes.add_shape(MSO_SHAPE.OVAL, Inches(x), Inches(y), Inches(d), Inches(d))
        shape.fill.solid()
        shape.fill.fore_color.rgb = rgb(color)
        shape.line.fill.background()
    add_text(s, 0.72, 0.72, 7.8, 0.4, "专业基础实践 · 最终答辩", size=14, bold=True, color=CYAN)
    add_text(s, 0.72, 1.55, 9.4, 1.35, "「智约」校园共享\n空间预约平台", size=42, bold=True, color=WHITE, spacing=0.95)
    rule(s, 0.74, 3.78, 1.25, CYAN, 0.075)
    add_text(s, 0.74, 4.12, 9.9, 1.0, "一句开场：把“查询—预约—审批—签到—统计”做成一条\n可验证、可降级、可复现的闭环。", size=20, color=WHITE, spacing=1.1)
    add_text(s, 0.75, 5.65, 8.7, 0.42, "第10086组  |  李瀛环 · 范宸嘉 · 刘敏煌 · 林安庆", size=13, color="D7E1F0")
    add_text(s, 0.75, 6.15, 8.7, 0.40, "GitHub: github.com/dli894673-wq/campus-venue-reservation", size=11, color="A9BBD5", font=MONO)
    add_text(s, 11.25, 6.78, 1.25, 0.28, "14 页 / 9 分钟", size=10, color="D7E1F0", align=PP_ALIGN.RIGHT)
    add_notes(s, "0:00–0:20。开场只说项目一句话和六项规则卡参数，不逐页念目录。")

    # 2 one sentence and rules
    s = add_slide(prs, 2, "01 Opening · 1 min", "一句话 + 六项规则卡", "0:20–1:00")
    add_text(s, 0.58, 1.32, 12.0, 0.55, "学生查空档并下单，管理员审批并发码，学生签到；系统按半开时间与状态机自动完成/爽约，最终形成信用与统计。", size=17, bold=True, color=INK)
    rules = [
        ("30", "分钟", "最小粒度", "起止与时长都对齐"),
        ("30–120", "分钟", "单次时长", "少于30/超过120拒绝"),
        ("0", "分钟", "相邻间隔", "首尾相接允许"),
        ("168", "小时", "预约窗口", "now < start ≤ now+168h"),
        ("±15", "分钟", "签到窗口", "[start-15, start+15)"),
        ("3 / 7", "次 / 天", "爽约停权", "30天内3次，停7天"),
    ]
    for i, (big, unit, label, sub) in enumerate(rules):
        x = 0.60 + (i % 3) * 4.18
        y = 2.12 + (i // 3) * 2.18
        box(s, x, y, 3.86, 1.80, fill=WHITE, line=LINE)
        add_text(s, x + 0.18, y + 0.15, 2.4, 0.55, big, size=30, bold=True, color=BLUE)
        add_text(s, x + 2.35, y + 0.28, 1.25, 0.3, unit, size=10, color=MUTED)
        add_text(s, x + 0.18, y + 0.84, 3.4, 0.3, label, size=15, bold=True, color=NAVY)
        add_text(s, x + 0.18, y + 1.22, 3.42, 0.38, sub, size=11, color=MUTED)
    add_notes(s, "0:20–1:00。把六项规则卡一次性说清；强调规则冻结，后续修复不能偷改参数。")

    # 3 problem
    s = add_slide(prs, 3, "02 技术难点 · 3 min", "问题：两个请求都“看到空闲”，谁先写入？", "1:00–1:45")
    card(s, 0.60, 1.40, 3.88, 2.25, "请求 A", "09:00 查空档\nAVAILABLE\n校验通过", color=GREEN, fill=LIGHT_GREEN, body_size=16)
    card(s, 4.73, 1.40, 3.88, 2.25, "请求 B", "09:00 查空档\nAVAILABLE\n校验通过", color=GREEN, fill=LIGHT_GREEN, body_size=16)
    card(s, 8.86, 1.40, 3.88, 2.25, "结果", "如果只靠 SELECT 预检\n两条都能 INSERT\n=> 同一时段双预约", color=CORAL, fill=LIGHT_RED, body_size=15)
    add_text(s, 0.66, 3.98, 12.0, 0.34, "问题不在“查询慢”，而在检查与写入之间没有原子边界。", size=18, bold=True, color=NAVY)
    code_panel(s, 0.72, 4.55, 5.85, 2.0, "错误直觉", "SELECT COUNT(*) FROM occupancy_slots\nWHERE venue_id=? AND slot_start=?;  -- 0\n-- 另一个事务同样得到 0\nINSERT INTO reservations ...;")
    code_panel(s, 6.75, 4.55, 5.85, 2.0, "我们需要的防线", "写事务先取得资格\n+ 业务检查\n+ 唯一占用键最终兜底\n+ 失败整体回滚", color=GREEN, fill=LIGHT_GREEN)
    add_notes(s, "1:00–1:45。用两个请求的时间线解释竞态；不要只背“加锁”，要说明为什么 SELECT 后 INSERT 不可靠。")

    # 4 options
    s = add_slide(prs, 4, "02 技术难点 · 方案对比", "方案对比：四种方案，最后选了 D", "1:45–2:30")
    styled_table(s, 0.62, 1.38, 12.08, 4.55,
                 ["方案", "优点", "关键失败／代价", "结论"],
                 [
                     ["A. 只做 SELECT 预检", "实现最快", "两个事务同时看到 0，仍然双写", "淘汰"],
                     ["B. 只用 BEGIN IMMEDIATE", "本地串行化写入", "绕过预检的其他写入方仍可能冲突", "不够"],
                     ["C. Redis/外部锁", "服务扩展灵活", "新增依赖、故障恢复与释放语义；当前无云资源", "缓用"],
                     ["D. BEGIN IMMEDIATE\n+ 占用槽唯一键", "检查与写入同事务，数据库兜底", "粒度/时区变更需迁移；本地 SQLite 不能直接套用云结论", "采用"],
                 ],
                 [2.4, 3.0, 4.6, 1.5], font_size=12)
    box(s, 0.72, 5.98, 11.9, 0.68, fill=LIGHT_BLUE, line=None)
    add_text(s, 0.92, 6.14, 11.45, 0.32, "最终选择：D（SQLite 本机验证）  |  迁移 MySQL 后重新验证隔离级别、唯一键与并发", size=15, bold=True, color=BLUE)
    add_notes(s, "1:45–2:30。讲清 A/B/C 的反例与代价；不把 SQLite 的 BEGIN IMMEDIATE 语义直接说成 MySQL 结论。")

    # 5 architecture
    s = add_slide(prs, 5, "02 技术难点 · 模块调用", "架构：页面只负责交互，事实由服务端裁决", "2:30–3:15")
    box(s, 0.68, 1.42, 12.0, 1.03, fill=LIGHT_BLUE, line=None)
    add_text(s, 0.92, 1.57, 11.45, 0.35, "小程序 6 页  →  services/api.js  →  services/rest.js / mock.js  →  utils/request.js", size=15, bold=True, color=NAVY)
    add_text(s, 0.92, 1.98, 11.45, 0.30, "页面不拼接 token；Mock 与 REST 只切换服务层，不改变规则卡", size=11, color=MUTED)
    layers = [
        ("HTTP", "reservation_api.py", "路由 · Bearer · JSON 包 · 异常映射", "统一入口", CYAN),
        ("业务", "reservation_service.py", "事务 · 状态机 · 权限 · 审批 · 信用 · Outbox", "唯一裁决", BLUE),
        ("规则", "venue_rules.py", "半开区间 · 粒度 · 预约窗口 · 签到窗口", "纯函数", GOLD),
        ("数据", "SQLite / 11 表", "WAL · 外键 · 唯一占用槽 · 审计", "一致性", GREEN),
    ]
    for i, (tag, name, desc, note, color) in enumerate(layers):
        y = 2.78 + i * 0.93
        box(s, 0.68, y, 12.0, 0.76, fill=WHITE, line=LINE)
        box(s, 0.68, y, 1.12, 0.76, fill=color, line=None, radius=False)
        add_text(s, 0.72, y + 0.18, 1.02, 0.32, tag, size=15, bold=True, color=WHITE, align=PP_ALIGN.CENTER)
        add_text(s, 2.02, y + 0.13, 3.25, 0.32, name, size=15, bold=True, color=NAVY, font=MONO)
        add_text(s, 5.2, y + 0.15, 5.95, 0.32, desc, size=12.5, color=INK)
        add_text(s, 10.85, y + 0.17, 1.5, 0.28, note, size=11, bold=True, color=color, align=PP_ALIGN.RIGHT)
    add_notes(s, "2:30–3:15。按调用顺序讲模块，强调 reservation_service 是唯一业务裁决点，页面和 AI 都不能直接改状态。")

    # 6 inputs outputs
    s = add_slide(prs, 6, "02 技术难点 · 关键函数", "关键函数：create_reservation 的输入、输出、逻辑", "3:15–4:00")
    card(s, 0.60, 1.38, 3.82, 4.85, "输入", "IMPORT:\n  user（token 解出）\n  body:\n    venueId\n    startAt / endAt\n    purpose / attendeeCount\n    clientRequestId\n\n规则、角色、时区、字段\n都在这里先校验", color=CYAN, body_size=12.5)
    card(s, 4.70, 1.38, 4.0, 4.85, "事务内逻辑", "1. 查本人幂等记录\n2. 处理到期完成/爽约\n3. 重查场地/维护/窗口\n4. 检查容量与停权\n5. INSERT reservation\n6. INSERT occupancy slots\n7. 审计 + Outbox\n8. COMMIT", color=BLUE, body_size=12.5)
    card(s, 9.03, 1.38, 3.72, 4.85, "输出", "成功: 201\n{code:OK, data: Reservation}\n\n业务失败: ApiError\nSLOT_CONFLICT\nMAINTENANCE_CONFLICT\nINVALID_STATE_TRANSITION\n...\n\n前端只消费统一视图", color=GREEN, body_size=12.5)
    add_text(s, 0.7, 6.38, 11.9, 0.38, "验证：真实 HTTP 测试 + 10 线程并发测试；任何一步异常，事务整体回滚。", size=15, bold=True, color=NAVY)
    add_notes(s, "3:15–4:00。不要逐行念代码，围绕输入/输出/状态条件解释为什么这样防并发和保持错误契约。")

    # 7 AI bad original
    s = add_slide(prs, 7, "03 AI 帮倒忙 · 1 min", "AI 帮倒忙：既省了上下文，又制造了泄密风险", "4:00–4:30")
    add_text(s, 0.63, 1.36, 12.0, 0.4, "任务意图（真实会话摘要）：让 AI 找位，但不能让它创建预约。", size=17, bold=True, color=INK)
    code_panel(s, 0.66, 1.98, 6.03, 4.33, "AI 初版：把 query 一起发给外部", '{"query": "用户原始输入\\n可能含 token/手机号",\n "date": "2026-11-23",\n "durationMinutes": 60}', color=CORAL, fill=LIGHT_RED)
    code_panel(s, 6.92, 1.98, 5.80, 4.33, "表面看起来合理", "• 自然语言上下文更完整\n• 模型可以直接给出文案解释\n• 测试只检查了候选和 Authorization\n\n但：\n  query 可能含秘密\n  外部解释可能是“已预约”", color=CORAL, fill=WHITE)
    add_text(s, 0.68, 6.55, 11.8, 0.35, "真正的返工不是“把 query 删掉”，而是重新划清：内部输入 ≠ 外部 AI 输入。", size=14, bold=True, color=CORAL)
    add_notes(s, "4:00–4:30。说明原始会话日志只保留任务摘要，展示的是实际修复前后的数据契约，不冒充逐字聊天截图。")

    # 8 AI diff
    s = add_slide(prs, 8, "03 AI 帮倒忙 · 改前改后", "从外发原始 query，改成服务端白名单事实", "4:30–5:00")
    code_panel(s, 0.58, 1.34, 5.95, 3.72, "改前（问题）", '- payload = {"query": raw_query,\n-            "date": date,\n-            "durationMinutes": duration}\n- explanation = ai_result["explanation"]', color=CORAL, fill=LIGHT_RED)
    code_panel(s, 6.80, 1.34, 5.95, 3.72, "改后（约束）", '+ payload = {"date": date,\n+            "durationMinutes": duration,\n+            "preferredVenueIds": preferred_ids,\n+            "candidates": real_candidates}\n+ explanation = server_safe_explanation(candidates)', color=GREEN, fill=LIGHT_GREEN)
    box(s, 0.60, 5.39, 12.1, 1.21, fill=LIGHT_BLUE, line=None)
    add_text(s, 0.82, 5.53, 11.65, 0.95,
             "回归证据：test_ai_raw_query_secrets_are_never_forwarded\n"
             "test_ai_misleading_booking_claims_are_replaced_by_server_explanations\n"
             "AI 只能筛选真实候选；原始 query 不外发；外部文案不被当成预约事实。", size=12.5, color=NAVY, font=MONO)
    add_notes(s, "4:30–5:00。现场指向两个测试名和一个边界：模型可排序，但不能有权限、不能写库、不能制造事实。")

    # 9 data
    s = add_slide(prs, 9, "04 数据 · 1 min", "数据：45/45 通过，但压力结论有边界", "5:00–5:30")
    metrics = [("45 / 45", "后端测试", "11 规则 + 34 HTTP", BLUE), ("26 / 26", "Node 测试", "规则 / Mock / 契约", CYAN),
               ("12 / 12", "客户端联调", "真实 REST→SQLite", GREEN), ("1 / 10", "并发成功数", "同一重叠区间只有 1 个", GOLD)]
    for i, (value, label, sub, color) in enumerate(metrics):
        x = 0.60 + i * 3.10
        box(s, x, 1.42, 2.85, 1.55, fill=WHITE, line=LINE)
        add_text(s, x + 0.14, 1.59, 2.55, 0.46, value, size=25, bold=True, color=color)
        add_text(s, x + 0.14, 2.12, 2.55, 0.28, label, size=13, bold=True, color=NAVY)
        add_text(s, x + 0.14, 2.48, 2.55, 0.26, sub, size=10.3, color=MUTED)
    styled_table(s, 0.62, 3.42, 12.08, 2.25,
                 ["信号", "结果", "能说明什么", "不能说明什么"],
                 [
                     ["测试通过率", "全部通过", "规则与本地 HTTP 一致性", "真实生产、真实微信、真实外部 AI"],
                     ["10 线程竞争", "1 成功 / 9 冲突", "本地事务与唯一键拦截", "百万级容量或 MySQL 结论"],
                     ["开发版本上传", "0.1.0 / 65,382 字节", "CLI 上传链路可用", "体验版非成员通过或审核通过"],
                 ],
                 [2.1, 3.1, 3.9, 3.4], font_size=11)
    add_text(s, 0.68, 6.05, 11.8, 0.36, "线上诚实状态：有开发上传与体验版设置，无云服务器、无管理后台公网 URL；非成员扫预览码提示无权限。", size=13, bold=True, color=CORAL)
    add_notes(s, "5:00–5:30。先报本地通过率，再主动说不能外推的生产边界；这比夸大上线数据更可审计。")

    # 10 online evidence
    s = add_slide(prs, 10, "04 数据 · 线上运行情况", "线上证据：真实做了什么，缺什么", "5:30–6:00")
    styled_table(s, 0.62, 1.38, 12.05, 4.40,
                 ["检查项", "真实结果", "证据／边界"],
                 [
                     ["微信开发者工具", "已登录，CLI HTTP 端口可用", "islogin=true；项目 matched"],
                     ["开发版本上传", "0.1.0 上传成功，65,382 字节", "CLI upload 返回成功"],
                     ["体验版设置", "用户确认已设置", "体验版二维码尚未归档"],
                     ["非本组成员", "扫开发预览码无权限", "预览码≠体验版；未记成体验通过"],
                     ["云后端 / 管理后台", "未部署", "没有云服务器，不能伪造公网 URL"],
                     ["MySQL / 对象存储", "未部署 / 未上传", "当前 SQLite；无证书、备份、反代截图"],
                 ],
                 [2.65, 4.45, 5.3], font_size=12.5)
    add_text(s, 0.68, 6.08, 11.8, 0.36, "答辩原则：本地通过 ≠ 云端通过；预览码 ≠ 体验版；开发上传 ≠ 审核发布。", size=15, bold=True, color=CORAL)
    add_notes(s, "5:30–6:00。把状态表逐项说清，不把未完成项藏起来；说明为何不提交 Mock 版本审核。")

    # 11 perturbation 1
    s = add_slide(prs, 11, "05 参数扰动 · 2 min", "换一张规则卡：先改常量，再改行为与测试", "6:00–7:00")
    styled_table(s, 0.60, 1.34, 12.1, 4.66,
                 ["参数扰动示例", "后端文件 / 函数", "小程序文件 / 常量", "数据库与测试动作"],
                 [
                     ["30 分钟 → 20 分钟", "venue_rules.py:4\nservice.py:830/876", "utils/rules.js:2\nconfig/index.js:9", "占用槽按新粒度重建；重跑相邻/对齐测试"],
                     ["最长 120 → 90 分钟", "venue_rules.py:5\nvalidate_booking", "utils/rules.js:3", "消息、枚举、创建 HTTP 测试"],
                     ["168h → 72h", "venue_rules.py:6\nvalidate_booking", "utils/rules.js:4", "窗口边界与空档生成测试"],
                     ["签到 ±15 → ±10 分钟", "venue_rules.py:7-8\ncheck_in / _mark_no_show", "utils/rules.js:5-6", "左闭右开、自动爽约并发测试"],
                     ["30 天 3 次 → 60 天 2 次", "service.py:674-733\n必须抽成常量", "config/index.js:15-17", "信用、停权与统计回归"],
                 ],
                 [3.1, 3.75, 2.85, 3.35], font_size=11.2)
    add_text(s, 0.66, 6.14, 11.85, 0.38, "当前发现：部分规则在小程序 config 与 utils 中重复，后端停权阈值/窗口仍写死在 service；这是可修改性风险。", size=12.5, bold=True, color=CORAL)
    add_notes(s, "6:00–7:00。按表从上到下解释“常量→函数→客户端→测试”，特别指出重复配置和硬编码位置，不假装只改一行。")

    # 12 perturbation 2
    s = add_slide(prs, 12, "05 参数扰动 · 表结构", "准确回答：哪些要改表，哪些只是代码？", "7:00–8:00")
    card(s, 0.60, 1.38, 3.83, 4.92, "六项既有参数变化", "通常不改表字段：\n\n• start_at/end_at 仍是 TEXT\n• occupancy_slots 用 slot_start\n  存具体起点\n• 状态枚举不因时长/窗口变\n\n但必须：\n  清空或重建占用槽\n  重算 seed 与历史数据\n  重跑并发唯一键测试", color=GREEN, fill=LIGHT_GREEN, body_size=12.5)
    card(s, 4.70, 1.38, 3.84, 4.92, "确实需要改表的情况", "• 新增“每人每天最多 N 次”\n  → 建议 user_booking_limits\n    或 users.daily_limit 字段\n• 开放时间按星期/节假日不同\n  → venue_opening_rules 表\n• 签到必须照片/媒体证据\n  → media_objects 关联\n    reservation_id 或 appeal_id", color=BLUE, fill=LIGHT_BLUE, body_size=12.5)
    card(s, 8.84, 1.38, 3.84, 4.92, "必须能指出的文件", "backend/venue_rules.py\n  validate_booking / can_check_in\n\nbackend/reservation_service.py\n  create_reservation\n  _mark_no_show\n  _rolling_no_show_count\n  check_in / issue_checkin_qr\n\nbackend/schema/数据库迁移\nminiprogram/utils/rules.js\nfrontend 页面只消费视图", color=GOLD, fill="FFF8E7", body_size=11.5, mono=True)
    add_notes(s, "7:00–8:00。这是参数扰动评分点：先说不需要改表的既有参数，再说新增规则要改哪个表和字段，最后精确说出文件/函数。")

    # 13 summary
    s = add_slide(prs, 13, "06 总结 · 1 min", "如果重做，先改这三件事", "8:00–9:00")
    items = [("01", "规则单一来源", "把粒度、时长、窗口、签到、停权全部集中到一个规则配置文件，由后端下发、客户端读取，禁止三处复制。", BLUE),
             ("02", "生产化优先做成可验证链路", "先完成 MySQL 迁移、云端部署、Nginx 同域和备份恢复，再上传体验版；不用 Mock 冒充实测。", GREEN),
             ("03", "证据与提交绑定", "每个上线结论绑定 commit、URL、截图、测试输出和日期；占位图不能出现在最终勾选证据里。", CORAL)]
    for i, (num, title, body, color) in enumerate(items):
        x = 0.62 + i * 4.18
        box(s, x, 1.48, 3.86, 3.62, fill=WHITE, line=LINE)
        add_text(s, x + 0.22, 1.70, 1.0, 0.5, num, size=26, bold=True, color=color)
        add_text(s, x + 0.22, 2.32, 3.35, 0.68, title, size=17, bold=True, color=NAVY)
        add_text(s, x + 0.22, 3.10, 3.35, 1.55, body, size=13, color=INK, spacing=1.08)
    box(s, 0.66, 5.43, 11.88, 1.18, fill=LIGHT_BLUE, line=None)
    add_text(s, 0.90, 5.62, 11.35, 0.88, "最后一句：我们已经把“能跑”做成了“有规则、有测试、有证据”；下一步是把“有证据”变成“云端可复现”。\n报告 32 页 / PPT 14 页 / 源码 tag a5-archive + 数据库导出", size=14, bold=True, color=NAVY, spacing=1.05)
    add_notes(s, "8:00–9:00。用三件事收束，明确下一步不是口号，而是规则单一来源、生产化验证、证据绑定。")

    # 14 appendix
    s = add_slide(prs, 14, "Q&A · 备用页", "现场运行与代码索引", "备用 / 不计入 9 分钟")
    code_panel(s, 0.60, 1.38, 6.2, 3.25, "边界演示 / 回归命令", 'py -3 tools/defense_demo.py\npy -3 -m unittest discover -s backend -p "test_*.py" -v\npy -3 tools/test_miniprogram_rest_integration.py')
    code_panel(s, 7.0, 1.38, 5.72, 3.25, "关键行索引", 'venue_rules.py:4-8  六项最小参数\nvenue_rules.py:21 overlaps 半开区间\nservice.py:894 create_reservation\nservice.py:674 _rolling_no_show_count\nservice.py:1438 ai_slot_query\nminiprogram/utils/rules.js:1-8 RULES', color=BLUE)
    box(s, 0.64, 4.94, 12.0, 1.35, fill=WHITE, line=LINE)
    add_text(s, 0.86, 5.11, 11.55, 1.0,
             "可现场追加：① 把 30 改为 20，指出需重新生成占用槽与测试；② 把签到右边界设为 start+15，现场运行边界用例；\n"
             "③ 说明 AI 仍然只能选择真实候选；④ 展示报告第 4 章与附件 45 项测试、Git tag a5-archive。", size=13, color=INK, spacing=1.12)
    add_notes(s, "Q&A 备用，不计入 9 分钟。现场演示先跑 defense_demo；参数扰动问题直接翻到第 11—12 页的表格指读。")

    # ensure metadata
    prs.core_properties.title = "智约校园共享空间预约平台 9分钟答辩"
    prs.core_properties.subject = "专业基础实践最终答辩"
    prs.core_properties.author = "第10086组"
    prs.save(OUTPUT)
    return OUTPUT


def validate(path):
    prs = Presentation(path)
    assert len(prs.slides) == 14, len(prs.slides)
    all_text = []
    note_text = []
    for index, slide in enumerate(prs.slides, 1):
        texts = []
        for shape in slide.shapes:
            if shape.has_text_frame:
                texts.append(shape.text_frame.text)
            if shape.has_table:
                for row in shape.table.rows:
                    for cell in row.cells:
                        texts.append(cell.text)
        joined = "\n".join(texts)
        all_text.append(joined)
        notes = slide.notes_slide.notes_text_frame.text if slide.has_notes_slide else ""
        note_text.append(notes)
        assert notes.strip(), f"slide {index} has no notes"
        for shape in slide.shapes:
            if index == 1:  # decorative ovals may intentionally bleed off-canvas
                continue
            assert shape.left >= 0 and shape.top >= 0, (index, shape.name)
            assert shape.left + shape.width <= prs.slide_width + 1000, (index, shape.name, "right")
            assert shape.top + shape.height <= prs.slide_height + 1000, (index, shape.name, "bottom")
    joined_all = "\n".join(all_text)
    for term in ("30", "168", "AI 帮倒忙", "45 / 45", "10 线程", "a5-archive", "1 成功 / 9 冲突"):
        assert term in joined_all, term
    timing_starts = ["0:00–0:20", "0:20–1:00", "1:00–1:45", "1:45–2:30", "2:30–3:15", "3:15–4:00", "4:00–4:30", "4:30–5:00", "5:00–5:30", "5:30–6:00", "6:00–7:00", "7:00–8:00", "8:00–9:00"]
    for term in timing_starts:
        assert any(term in text for text in all_text) or any(term in text for text in note_text), term
    return {"slides": len(prs.slides), "notes": len(note_text), "size": f"{prs.slide_width}x{prs.slide_height}"}


if __name__ == "__main__":
    output = build()
    print(validate(output))
    print(output)
