# -*- coding: utf-8 -*-
"""生成按最新通知调整的 12 页、PPT 5 分钟答辩版本。"""
from __future__ import annotations

from pathlib import Path

from pptx import Presentation
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.dml.color import RGBColor
from pptx.util import Inches, Pt

from generate_defense_ppt import (
    NAVY, NAVY2, BLUE, CYAN, CORAL, GOLD, GREEN, PAPER, WHITE, INK, MUTED, LINE,
    LIGHT_RED, LIGHT_GREEN, LIGHT_BLUE, FONT, MONO,
    add_text, box, rule, card, styled_table, add_notes,
)

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "docs" / "15_答辩PPT_5分钟.pptx"
IMAGES = ROOT / "docs" / "evidence" / "defense"


def slide_base(prs, index, section, title, timer):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = RGBColor.from_string(PAPER)
    add_text(slide, 0.62, 0.22, 8.8, 0.27, section.upper(), size=10, bold=True, color=BLUE)
    add_text(slide, 0.62, 0.50, 11.3, 0.64, title, size=27, bold=True, color=NAVY)
    rule(slide, 0.62, 1.17, 12.1, LINE, 0.025)
    box(slide, 11.30, 0.31, 1.40, 0.37, fill=NAVY)
    add_text(slide, 11.31, 0.355, 1.38, 0.25, timer, size=10, bold=True, color=WHITE, align=PP_ALIGN.CENTER, margin=0)
    add_text(slide, 0.62, 7.13, 8.9, 0.2, "智约校园共享空间预约平台  |  第10086组", size=8.5, color=MUTED)
    add_text(slide, 11.98, 7.12, 0.72, 0.2, f"{index:02d}/12", size=8.5, color=MUTED, align=PP_ALIGN.RIGHT)
    return slide


def picture(slide, name, left, top, width=None, height=None):
    path = IMAGES / name
    if not path.is_file():
        raise FileNotFoundError(path)
    kwargs = {}
    if width is not None:
        kwargs["width"] = Inches(width)
    if height is not None:
        kwargs["height"] = Inches(height)
    return slide.shapes.add_picture(str(path), Inches(left), Inches(top), **kwargs)


def compact_card(slide, left, top, width, height, title, body, *, color=BLUE, fill=WHITE,
                 title_size=15, body_size=10.4):
    box(slide, left, top, width, height, fill=fill, line=LINE)
    rule(slide, left + 0.18, top + 0.15, 0.44, color, 0.055)
    add_text(slide, left + 0.18, top + 0.26, width - 0.36, 0.30, title, size=title_size, bold=True, color=NAVY)
    add_text(slide, left + 0.18, top + 0.62, width - 0.36, height - 0.68, body,
             size=body_size, color=INK, spacing=1.0)


def build():
    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)

    # 1 cover
    s = prs.slides.add_slide(prs.slide_layouts[6])
    s.background.fill.solid()
    s.background.fill.fore_color.rgb = RGBColor.from_string(NAVY)
    for x, y, d, color in [(9.25, -1.0, 4.4, NAVY2), (10.8, 4.6, 3.0, BLUE), (10.05, 5.95, 2.0, CYAN)]:
        shape = s.shapes.add_shape(1, Inches(x), Inches(y), Inches(d), Inches(d))
        shape.fill.solid()
        shape.fill.fore_color.rgb = RGBColor.from_string(color)
        shape.line.fill.background()
    add_text(s, 0.72, 0.68, 8.5, 0.35, "专业基础实践 · 最终答辩", size=14, bold=True, color=CYAN)
    add_text(s, 0.72, 1.44, 9.4, 1.3, "「智约」校园共享\n空间预约平台", size=40, bold=True, color=WHITE, spacing=0.95)
    rule(s, 0.74, 3.62, 1.25, CYAN, 0.075)
    add_text(s, 0.74, 4.02, 9.6, 0.86, "一套规则清晰、接口可验、异常可降级的\n校园公共空间预约系统", size=19, color=WHITE, spacing=1.08)
    add_text(s, 0.75, 5.43, 9.6, 0.42, "PPT 讲解 5 分钟  +  代码与运行演示 5 分钟", size=15, bold=True, color=GOLD)
    add_text(s, 0.75, 5.94, 9.4, 0.35, "第10086组  |  李瀛环 · 范宸嘉 · 刘敏煌 · 林安庆", size=12.5, color="D7E1F0")
    add_text(s, 0.75, 6.38, 9.4, 0.32, "GitHub: github.com/dli894673-wq/campus-venue-reservation", size=10.5, color="A9BBD5", font=MONO)
    add_notes(s, "0:00–0:15（15秒）。只报项目、组号和双 5 分钟安排，不逐项念目录。")

    # 2 project and rules
    s = slide_base(prs, 2, "01 项目与规则 · 35s", "项目做了什么？六项规则卡是什么？", "0:15–0:50")
    add_text(s, 0.60, 1.32, 12.0, 0.54, "学生查空档下单，管理员审批并发码，学生扫码签到，系统自动完成/爽约并沉淀信用。AI 只做找位候选与解释，不写业务状态。", size=15, bold=True, color=INK)
    rules = [("30′", "时隙粒度"), ("30–120′", "单次时长"), ("0′", "相邻间隔"), ("168h", "预约窗口"), ("[−15,+15)", "签到窗口"), ("3次/7天", "爽约停权")]
    for i, (big, label) in enumerate(rules):
        col, row = i % 3, i // 3
        x, y = 0.62 + col * 4.15, 2.12 + row * 2.10
        box(s, x, y, 3.84, 1.68, fill=WHITE, line=LINE)
        add_text(s, x + 0.18, y + 0.18, 3.4, 0.50, big, size=27, bold=True, color=BLUE)
        add_text(s, x + 0.18, y + 0.86, 3.3, 0.30, label, size=14, bold=True, color=NAVY)
    add_text(s, 0.68, 6.45, 11.8, 0.30, "规则冻结在 2026-11-22；后续改实现不改参数。真实代码见 backend/venue_rules.py 与 miniprogram/utils/rules.js。", size=11.5, color=MUTED)
    add_notes(s, "0:15–0:50（35秒）。先用一句话说闭环，再一次性报六项规则；强调规则已冻结、边界都有测试。")

    # 3 code structure screenshot
    s = slide_base(prs, 3, "02 代码结构与调用关系 · 截图", "代码结构：客户端到规则的四层调用链", "0:50–1:25")
    picture(s, "code_structure.png", 0.66, 1.33, width=11.95)
    add_text(s, 0.68, 6.35, 11.8, 0.54, "看截图：页面 → api.js → rest.js/request.js；路由 → service → VenueRules → SQLite。AI 调用单独收敛在 HttpAICaller，不写业务状态。", size=12.5, bold=True, color=NAVY)
    add_notes(s, "0:50–1:25（35秒）。按截图从上到下讲调用链，指到三个入口：services/rest.js、reservation_api._post、reservation_service.create_reservation；强调 AI 不写库。")

    # 4 create reservation
    s = slide_base(prs, 4, "03 关键函数截图 · 输入/输出", "create_reservation：输入校验 → 幂等 → 写事务", "1:25–2:05")
    picture(s, "create_transaction.png", 0.58, 1.35, width=7.45)
    add_text(s, 0.62, 5.55, 7.35, 0.25, "截图：backend/reservation_service.py:925—957（真实源码）", size=9, color=MUTED)
    compact_card(s, 8.30, 1.36, 4.32, 1.58, "输入", "user（由 Bearer token 解出）\nbody：venueId, startAt/endAt,\npurpose, attendeeCount, clientRequestId", color=CYAN, body_size=10.6)
    compact_card(s, 8.30, 3.08, 4.32, 1.66, "关键逻辑", "BEGIN IMMEDIATE\n幂等键/摘要重放检查\n到期处理 → 角色/停权\nvenue 校验 → 规则 → 容量", color=BLUE, body_size=10.6)
    compact_card(s, 8.30, 4.88, 4.32, 1.70, "输出/错误", "成功：完整 Reservation（PENDING）\nApiError：稳定 code/message\n重复键不同内容：\nIDEMPOTENCY_KEY_REUSED", color=GREEN, body_size=10.6)
    add_notes(s, "1:25–2:05（40秒）。只讲上半段：参数从哪来、为什么在事务里查幂等、到期处理和停权复验，最后返回统一 Reservation 或稳定错误码。")

    # 5 slot guard and checkin
    s = slide_base(prs, 5, "03 关键函数截图 · 唯一占用/签到", "第二道防线：唯一占用槽 + 条件更新", "2:05–2:40")
    picture(s, "slot_guard.png", 0.50, 1.31, width=6.20)
    picture(s, "checkin.png", 6.70, 1.31, width=6.10)
    add_text(s, 0.56, 5.25, 6.0, 0.25, "reservation_service.py:958—997 · 同一事实：slots 唯一", size=9.5, bold=True, color=BLUE, align=PP_ALIGN.CENTER)
    add_text(s, 6.73, 5.25, 6.0, 0.25, "reservation_service.py:1172—1206 · 签到窗口与状态条件", size=9.5, bold=True, color=BLUE, align=PP_ALIGN.CENTER)
    box(s, 0.67, 5.78, 11.86, 0.76, fill=LIGHT_BLUE, line=None)
    add_text(s, 0.86, 5.93, 11.5, 0.43, "并发：10 线程竞争同一重叠区间，恰好 1 个 201、9 个 SLOT_CONFLICT；数据库只有一个占用 | 条件 UPDATE + 409 防重复操作", size=12.2, bold=True, color=BLUE)
    add_notes(s, "2:05–2:40（35秒）。左图讲 slots 唯一键兜底；右图讲签到窗口左闭右开、二维码绑定关系、WHERE status=APPROVED 与重复操作拒绝。")

    # 6 AI code
    s = slide_base(prs, 6, "04 AI 生成代码 · 截图", "AI 生成代码：只发白名单，不让模型写库", "2:40–3:15")
    picture(s, "ai_code.png", 0.56, 1.32, width=7.22)
    add_text(s, 0.62, 5.58, 7.1, 0.25, "截图：backend/reservation_service.py:255—288（真实源码）", size=9, color=MUTED)
    compact_card(s, 8.16, 1.37, 4.46, 1.38, "AI 初版的问题", "原始 query 直接外发\n外部 explanation 被当业务事实\n测试只查候选，不查出站秘密", color=CORAL, fill=LIGHT_RED, body_size=10.2)
    compact_card(s, 8.16, 2.88, 4.46, 1.46, "返工后的边界", "白名单：date / duration / venue / candidates\n原始 query、token、手机号不外发", color=GREEN, fill=LIGHT_GREEN, body_size=10.2)
    compact_card(s, 8.16, 4.47, 4.46, 1.74, "回归测试", "test_ai_raw_query_secrets_are_never_forwarded\ntest_ai_misleading_booking_claims_are_replaced\n_by_server_explanations", color=BLUE, body_size=9.5)
    add_text(s, 0.68, 5.98, 7.0, 0.35, "2 秒超时 / 非法输出 → 明确降级；外部候选必须再由创建事务校验", size=11.5, bold=True, color=CORAL)
    add_notes(s, "2:40–3:15（35秒）。展示实际 HttpAICaller 的白名单 JSON，说明 AI 初版把 query 外发、信任文案，后来用测试和边界修复；模型没有业务写权限。")

    # 7 backend tests
    s = slide_base(prs, 7, "05 关键测试截图 · 后端", "结果截图：45 项后端测试全部通过", "3:15–3:50")
    picture(s, "tests_backend.png", 0.72, 1.37, width=11.80)
    facts = [("45 / 45", "后端测试", "11 规则 + 34 HTTP"), ("100%", "自动化通过", "本地本机实测"), ("1 / 10", "并发成功", "9 个冲突")]
    for i, (value, label, sub) in enumerate(facts):
        x = 0.72 + i * 4.05
        box(s, x, 5.15, 3.62, 1.13, fill=WHITE, line=LINE)
        add_text(s, x + 0.15, 5.27, 3.25, 0.36, value, size=21, bold=True, color=BLUE)
        add_text(s, x + 1.48, 5.31, 1.85, 0.23, label, size=11, bold=True, color=NAVY)
        add_text(s, x + 0.15, 5.77, 3.25, 0.22, sub, size=9.5, color=MUTED)
    add_notes(s, "3:15–3:50（35秒）。不要逐行念测试名；点出完整 HTTP 闭环、管理员驳回、AI 隐私/误导文案、10 线程并发和最后 45/45 OK。")

    # 8 defense demo
    s = slide_base(prs, 8, "05 关键测试截图 · 边界现场", "现场边界：11 个断言，一条命令可复跑", "3:50–4:15")
    picture(s, "tests_defense_demo.png", 0.60, 1.31, width=8.25)
    add_text(s, 0.62, 4.65, 8.1, 0.25, "真实命令：py -3 tools/defense_demo.py（纯规则，不写数据库）", size=9, color=MUTED)
    card(s, 9.10, 1.38, 3.57, 2.05, "边界语义", "相邻：end==start 不重叠\n窗口：now+168h 允许\n签到：[start-15, start+15)\n自动爽约：start+15min", color=BLUE, fill=LIGHT_BLUE, body_size=11.2)
    card(s, 9.10, 3.60, 3.57, 1.80, "为什么通过", "严格不等：start_a < end_b\n且 start_b < end_a\n左闭右开与窗口判断\n完全可解释、可重复。", color=GREEN, fill=LIGHT_GREEN, body_size=11.2)
    add_text(s, 0.64, 5.45, 12.0, 0.32, "现场演示顺序：相邻 → 45/150 分钟 → 168h 右边界 → 签到左右边界 → 自动爽约；讲解每个 PASS 的业务原因。", size=11.4, bold=True, color=NAVY)
    add_notes(s, "3:50–4:15（25秒）。现场运行 `py -3 tools/defense_demo.py`；不需要等数据库，显示11/11通过，解释一条最难的半开区间。")

    # 9 client evidence
    s = slide_base(prs, 9, "05 关键测试截图 · 客户端与联调", "结果截图：真实客户端—HTTP—SQLite 联调", "4:15–4:35")
    picture(s, "tests_client.png", 0.82, 1.33, width=11.55)
    fields = [("26", "Node 单元/契约"), ("12", "真实客户端场景"), ("5", "开发者工具辅助"), ("0", "外部 AI 供应商验收")]
    for i, (value, label) in enumerate(fields):
        x = 0.78 + i * 3.02
        box(s, x, 4.63, 2.72, 1.12, fill=WHITE, line=LINE)
        add_text(s, x + 0.16, 4.75, 2.35, 0.45, value, size=24, bold=True, color=CORAL if i == 3 else BLUE)
        add_text(s, x + 0.16, 5.28, 2.38, 0.25, label, size=10.5, color=NAVY)
    add_text(s, 0.72, 6.14, 11.8, 0.32, "诚实边界：本地/模拟证据 ≠ 生产部署；真实外部 AI 供应商和非本组成员体验验收仍需单独完成。", size=11.4, bold=True, color=CORAL)
    add_notes(s, "4:15–4:35（20秒）。读截图中的 PASS 汇总，说明0外部AI验收不是失败项而是未做项，不伪造上线结论。")

    # 10 perturbation for demo
    s = slide_base(prs, 10, "06 交给现场演示 · 参数扰动", "参数扰动：代码位置与表结构要这样答", "4:35–4:50")
    styled_table(s, 0.58, 1.30, 12.12, 4.62,
                 ["扰动", "代码位置", "小程序同步", "表结构/测试"],
                 [
                     ["30→20 分钟", "venue_rules.py:4\nservice.py:830/876", "utils/rules.js:2\nconfig/index.js:9", "改枚举与槽数据；重跑对齐/相邻/并发"],
                     ["120→90 分钟", "venue_rules.py:5\nvalidate_booking", "utils/rules.js:3", "改消息/API 输出/边界测试"],
                     ["168h→72h", "venue_rules.py:6", "utils/rules.js:4", "窗口右边界测试"],
                     ["±15→±10 分钟", "venue_rules.py:7-8\nservice.py:1178/1180", "utils/rules.js:5-6", "签到 L/R 边界与自动爽约"],
                     ["30天/3次/7天", "service.py:674-733（当前硬编码）", "config/index.js:15-17", "先抽常量；信用/停权/统计回归"],
                 ], [2.2, 4.15, 3.0, 3.3], font_size=10.4)
    add_text(s, 0.66, 6.16, 11.86, 0.32, "表结构：六项既有参数通常不改字段；粒度变化需重建占用槽；新增“每日预约上限”等才需新增字段/表。", size=11.5, bold=True, color=NAVY)
    add_notes(s, "4:35–4:50（15秒）。这是给5分钟现场演示的交接：先指出常量、客户端重复配置、硬编码停权阈值，下一页进入代码演示。")

    # 11 demo handoff
    s = slide_base(prs, 11, "现场演示 · 5 minutes", "接下来 5 分钟：代码修改 + 手机运行", "4:50–5:00")
    stages = [
        ("1:30", "打开代码", "打开 6 个关键文件，先讲调用链", CYAN),
        ("1:30", "参数扰动", "改 30→20 / 120→90 / ±15→±10 / 168→72，运行 defense_demo", GOLD),
        ("1:30", "运行演示", "笔记本：DevTools 六页 + 本地服务；手机：扫码进入当前版本（Mock 展示）", BLUE),
        ("0:30", "收口", "展示真实限制：测试通过 ≠ 云部署；参数改动后需迁移与回归", GREEN),
    ]
    for i, (duration, title, body, color) in enumerate(stages):
        x = 0.60 + i * 3.06
        box(s, x, 1.46, 2.84, 3.40, fill=WHITE, line=LINE)
        add_text(s, x + 0.18, 1.63, 2.45, 0.32, duration, size=17, bold=True, color=color)
        add_text(s, x + 0.18, 2.10, 2.45, 0.37, title, size=15, bold=True, color=NAVY)
        add_text(s, x + 0.18, 2.70, 2.48, 1.45, body, size=11.2, color=INK)
    box(s, 0.68, 5.31, 11.92, 1.04, fill=LIGHT_BLUE, line=None)
    add_text(s, 0.90, 5.47, 11.5, 0.75,
             "现场命令：py -3 tools/defense_demo.py  |  py -3 backend/reservation_api.py --database backend/dev.sqlite3 --seed\n"
             "手机：使用微信开发者工具刷新预览二维码；当前为测试号，非本组成员权限受限，不冒充正式体验版。", size=11.7, bold=True, color=NAVY)
    add_notes(s, "4:50–5:00（10秒）。PPT结束，立刻切到代码/运行演示；准备顺序见 docs/16_答辩代码与运行演示手册.md。")

    # 12 appendix
    s = slide_base(prs, 12, "备用 · 不计时", "代码索引与现场命令（Q&A 备用）", "备用")
    card(s, 0.62, 1.38, 6.0, 4.75, "关键函数/文件", "venue_rules.py:4-8\n  validate_booking / can_check_in\n\nreservation_service.py:894\n  create_reservation\nreservation_service.py:1167\n  check_in\nreservation_service.py:255/1438\n  HttpAICaller / ai_slot_query\n\nreservation_api.py:196/260\n  _get / _post 路由分发", color=BLUE, body_size=12.0, mono=True)
    card(s, 6.85, 1.38, 5.82, 4.75, "现场命令", "py -3 tools/defense_demo.py\npy -3 -m unittest discover -s backend -p \"test_*.py\" -v\npy -3 tools/validate_miniprogram.py --node <node>\n\n手机演示前：\n1. 启动本地服务（仅演示 REST）\n2. 刷新 DevTools 预览二维码\n3. 手机扫码进入并展示 6 页\n\n限制：当前测试号/无云服务器；不声称\n生产 URL、体验版非成员通过或审核发布。", color=GREEN, fill=LIGHT_GREEN, body_size=11.7, mono=True)
    add_notes(s, "Q&A 备用，不计入 5 分钟。被问到具体行号或参数扰动时直接指读；若现场时间不足，只演示 defense_demo 与 create_reservation 的写事务。")

    prs.core_properties.title = "智约校园共享空间预约平台 5分钟答辩（含代码演示交接）"
    prs.core_properties.subject = "专业基础实践新版答辩：PPT 5分钟 + 代码与运行演示5分钟"
    prs.core_properties.author = "第10086组"
    prs.save(OUTPUT)
    return OUTPUT


def validate(path):
    prs = Presentation(path)
    assert len(prs.slides) == 12
    all_text = []
    notes = []
    pictures = 0
    for index, slide in enumerate(prs.slides, 1):
        texts = []
        for shape in slide.shapes:
            if shape.shape_type == 13:
                pictures += 1
            if shape.has_text_frame:
                texts.append(shape.text_frame.text)
            if shape.has_table:
                for row in shape.table.rows:
                    for cell in row.cells:
                        texts.append(cell.text)
            if index != 1:
                assert shape.left >= 0 and shape.top >= 0, (index, shape.name)
                assert shape.left + shape.width <= prs.slide_width + 1000, (index, shape.name, "right")
                assert shape.top + shape.height <= prs.slide_height + 1000, (index, shape.name, "bottom")
        all_text.append("\n".join(texts))
        note = slide.notes_slide.notes_text_frame.text if slide.has_notes_slide else ""
        notes.append(note)
        assert note.strip(), index
    text = "\n".join(all_text) + "\n" + "\n".join(notes)
    for term in ["PPT 讲解 5 分钟", "30", "168", "代码结构", "create_reservation", "check_in", "HttpAICaller", "45 / 45", "11/11", "scene"]:
        if term == "scene":
            continue
        assert term in text, term
    assert pictures >= 8, pictures
    for interval in ("0:00–0:15", "0:15–0:50", "0:50–1:25", "1:25–2:05", "2:05–2:40", "2:40–3:15", "3:15–3:50", "3:50–4:15", "4:15–4:35", "4:35–4:50", "4:50–5:00"):
        assert interval in text, interval
    return {"slides": 12, "pictures": pictures, "notes": len(notes), "time": "5 minutes"}


if __name__ == "__main__":
    output = build()
    print(validate(output))
    print(output)
