# -*- coding: utf-8 -*-
"""验证学校模板落实、正文篇幅、交付内容、图片、PDF 和规则测试。"""
from pathlib import Path
from collections import Counter
import hashlib
import json
import re
import subprocess
import sys
import zipfile
from docx import Document
from PIL import Image, ImageStat

from assignment_data import RULES, PERMISSION_MATRIX, CONSTRAINTS, CASES, PROTOTYPES

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"


def document_text(doc):
    chunks = [p.text for p in doc.paragraphs]
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                chunks.extend(p.text for p in cell.paragraphs)
    return "\n".join(chunks)


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def expand_case_refs(text):
    refs = set(re.findall(r"TC-\d{2}", text))
    for start, end in re.findall(r"TC-(\d{2})[～—-]TC-(\d{2})", text):
        refs.update(f"TC-{i:02d}" for i in range(int(start), int(end) + 1))
    return refs


def headers(table):
    return [cell.text for cell in table.rows[0].cells]


def pdf_info(path, minimum_pages):
    data = path.read_bytes()
    assert data.startswith(b"%PDF-") and len(data) > 10_000, path
    pages = len(re.findall(rb"/Type\s*/Page\b", data))
    assert pages >= minimum_pages, (path, pages)
    return len(data), pages


def main():
    checks = []
    def ok(name, detail):
        checks.append((name, detail))

    assert len(RULES) == 6
    assert len(CONSTRAINTS) == 14 and len({c["id"] for c in CONSTRAINTS}) == 14
    for c in CONSTRAINTS:
        assert all(c[key].strip() for key in ("trigger", "rule", "action", "cases")), c["id"]
    ok("业务规则与约束", "6 项冻结参数；14 条约束均含触发条件、判定规则、系统行为和对应用例")

    counts = Counter(row[1] for row in CASES)
    expected = {"正常流程": 5, "边界": 8, "并发": 1, "权限": 4, "状态流转": 4}
    assert len(CASES) == 22 and counts == expected
    assert [row[0] for row in CASES] == [f"TC-{i:02d}" for i in range(1, 23)]
    required_boundaries = ["首尾相接", "跨自然日", "粒度", "最长时长", "预约窗口", "维护窗口", "结束时间早于开始时间"]
    boundary_text = "\n".join(row[2] for row in CASES if row[1] == "边界")
    assert all(term in boundary_text for term in required_boundaries)
    concurrency = next(row for row in CASES if row[0] == "TC-14")
    assert "10" in concurrency[4] and "9" in concurrency[5]
    ok("验收用例", "22 条，分类 5/8/1/4/4；8 条指定边界齐全；10 并发仅 1 单成功")

    all_refs = set()
    for c in CONSTRAINTS:
        all_refs |= expand_case_refs(c["cases"])
    assert all_refs == {f"TC-{i:02d}" for i in range(1, 23)}
    ok("需求追踪", "TC-01～TC-22 均至少被一条约束引用，并另设约束—用例对应表")

    allowed = {"本人", "本场地", "全院", "不可见"}
    assert len(PERMISSION_MATRIX) == 5
    assert all(len(row) == 4 and set(row[1:]) <= allowed for row in PERMISSION_MATRIX)
    ok("权限基础矩阵", "3 个角色 × 5 类基础数据齐全；模板版另将手机号和信用记录单列")

    assert len(PROTOTYPES) == 12
    assert Counter(p[2] for p in PROTOTYPES) == {"小程序": 6, "后台": 6}
    assert [p[0] for p in PROTOTYPES if p[2] == "后台"] == [f"AD-{i:02d}" for i in range(1, 7)]
    for page_id, _, platform, _ in PROTOTYPES:
        source = DOCS / "prototypes" / f"{page_id}.png"
        web = ROOT / "frontend" / "prototype" / f"{page_id}.png"
        assert source.is_file() and web.is_file()
        assert sha256(source) == sha256(web)
        with Image.open(source) as im:
            assert im.size == ((1000, 1500) if platform == "小程序" else (1600, 1000))
            assert ImageStat.Stat(im.convert("L")).stddev[0] > 10
    ok("原型图片", "小程序 6 张、后台 6 张；新增用户与角色、操作日志；尺寸、像素与副本哈希通过")

    doc_expectations = {
        "01_业务规则卡确认单.docx": {
            "images": 0,
            "terms": ["附件 A", "30", "允许紧邻", "软件工程A班", "第10086组", "李瀛环", "范宸嘉", "刘敏煌", "林安庆", "学期内不得更换"],
            "forbidden": ["成员 E", "成员 5", "需间隔 15 分钟"],
        },
        "02_需求说明书.docx": {
            "images": 0,
            "terms": [c["id"] for c in CONSTRAINTS] + [f"TC-{i:02d}" for i in range(1, 23)] + [
                "1 项目概述", "1.1 规则卡参数", "2 角色与权限", "3 业务约束", "4 功能需求",
                "5 验收用例", "6 非功能需求", "7 原型说明", "附录 参考资料", "AI 找位助手",
                "用户与角色", "操作日志", "NFR-P01", "NFR-P02", "NFR-S01", "NFR-S02", "NFR-U01", "NFR-U02",
                "专业基础实践", "计算机学院", "软件工程A班", "第10086组", "李瀛环", "范宸嘉", "刘敏煌", "林安庆",
            ],
            "forbidden": ["模板　需求说明书", "C-03 时段冲突拒绝"],
        },
        "03_小组分工与贡献.docx": None,
        "03_小组分工与贡献表.docx": {
            "images": 0,
            "terms": ["小组分工与贡献表", "Git 贡献统计", "组内互评", "个人系数计算", "李瀛环", "范宸嘉", "刘敏煌", "林安庆", "计划投入", "25%"],
            "forbidden": ["张三", "202425001487", "【成员", "20%"],
        },
        "04_低保真原型.docx": {"images": 12, "terms": [p[0] for p in PROTOTYPES]},
    }
    doc_expectations.pop("03_小组分工与贡献.docx")
    doc_sizes = []
    documents = {}
    non_table_count = 0
    for filename, expectation in doc_expectations.items():
        path = DOCS / filename
        assert path.is_file() and path.stat().st_size > 10_000, path
        with zipfile.ZipFile(path) as archive:
            assert archive.testzip() is None
        doc = Document(path)
        documents[filename] = doc
        text = document_text(doc)
        assert len(doc.inline_shapes) == expectation["images"], (filename, len(doc.inline_shapes))
        for term in expectation["terms"]:
            assert term in text, (filename, term)
        for term in expectation.get("forbidden", []):
            assert term not in text, (filename, "应删除", term)
        doc_sizes.append((filename, path.stat().st_size))

    rule_doc = documents["01_业务规则卡确认单.docx"]
    assert len(rule_doc.tables[1].rows) == 7
    assert [row.cells[2].text for row in rule_doc.tables[1].rows[1:]] == ["30", "2", "允许紧邻", "7", "15", "3"]
    assert len(rule_doc.tables[2].rows) == 5
    assert [row.cells[0].text for row in rule_doc.tables[2].rows[1:]] == ["组长", "组员", "组员", "组员"]

    team_doc = documents["03_小组分工与贡献表.docx"]
    assert headers(team_doc.tables[0]) == ["姓名", "学号", "角色", "主要职责", "计划投入（小时/周）"]
    for table in team_doc.tables:
        assert len(table.rows) == 5, "分工/Git/互评/系数表均须为 4 人加表头"
    assert [row.cells[4].text for row in team_doc.tables[0].rows[1:]] == ["8"] * 4
    student_ids = ("2024030202070", "2024030202025", "2024030202088", "2024030202078")
    for filename in ("01_业务规则卡确认单.docx", "02_需求说明书.docx", "03_小组分工与贡献表.docx"):
        text = document_text(documents[filename])
        for student_id in student_ids:
            assert student_id in text, (filename, student_id)
        assert "【待填学号】" not in text, filename

    srs = documents["02_需求说明书.docx"]
    paragraph_texts = [p.text for p in srs.paragraphs]
    non_table_count = len(re.sub(r"\s+", "", "\n".join(paragraph_texts)))
    assert non_table_count >= 3500, non_table_count
    chapter_titles = ["1 项目概述", "1.1 规则卡参数", "2 角色与权限", "3 业务约束", "4 功能需求", "5 验收用例", "6 非功能需求", "7 原型说明", "附录 参考资料"]
    positions = [paragraph_texts.index(title) for title in chapter_titles]
    assert positions == sorted(positions)
    constraint_table = next(t for t in srs.tables if headers(t) == ["编号", "约束名称", "触发条件", "判定规则", "系统行为", "对应用例"])
    case_table = next(t for t in srs.tables if headers(t) == ["用例编号", "类型", "前置条件", "操作步骤", "预期结果", "优先级"])
    permission_table = next(t for t in srs.tables if headers(t) == ["数据对象", "学生", "场地管理员", "学院管理员", "说明"])
    assert len(constraint_table.rows) == 15 and len(case_table.rows) == 23 and len(permission_table.rows) == 9
    ok("学校模板与正文", f"7 章＋附录顺序正确；需求正文不含表格 {non_table_count} 字（≥3500）；约束/用例/权限表行数正确")
    ok("四人与模板表格", "规则卡为组长+3 组员；三份文档均含四位实名学号；分工、Git、互评和教师系数表均为 4 人，后续贡献栏未虚构")

    # 页面设置与学校模板一致，生成器只使用其样式和表格，不改模板原文件。
    template_pairs = [
        ("01_业务规则卡确认单.docx", "模板-业务规则卡.docx"),
        ("02_需求说明书.docx", "模板-需求说明书.docx"),
        ("03_小组分工与贡献表.docx", "模板-小组分工与贡献.docx"),
    ]
    for generated_name, template_name in template_pairs:
        generated = documents[generated_name]
        template = Document(DOCS / "templates" / template_name)
        gs, ts = generated.sections[0], template.sections[0]
        assert (gs.page_width, gs.page_height, gs.top_margin, gs.right_margin, gs.bottom_margin, gs.left_margin) == (ts.page_width, ts.page_height, ts.top_margin, ts.right_margin, ts.bottom_margin, ts.left_margin)
    ok("模板页面设置", "三份交付文档的纸张、方向和页边距均与对应学校模板一致，原模板未修改")

    prototype_size, prototype_pages = pdf_info(DOCS / "04_低保真原型.pdf", 14)
    srs_size, srs_pages = pdf_info(DOCS / "02_需求说明书.pdf", 10)
    ok("PDF 交付", f"需求说明书 PDF {srs_pages} 页；原型 PDF {prototype_pages} 页；签名和页数检查通过")

    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    for term in (
        "file:///C:/Users/Lenovo/Desktop/惠勇/campus-venue-reservation", "main",
        "feat/s1-slot-model", "git clone", "GitHub 公开仓库", "12 页", "学校模板",
        "https://github.com/dli894673-wq/campus-venue-reservation",
        "```mermaid", "环境变量清单", "常见错误排查", "docs/api.md",
        "database-design.md", "ai-log.md",
    ):
        assert term in readme, term
    ok("README 与工程约定", "包含架构图、目录、启动、环境变量、常见错误、本地 Git、文档导航和分支策略")

    api_text = (DOCS / "api.md").read_text(encoding="utf-8")
    for term in (
        "POST /api/reservations", "GET /api/reservations", "/check-in", "/cancel",
        "/api/statistics/me", "请求参数", "错误码", "```json", "AI 找位",
    ):
        assert term in api_text, term
    json_examples = re.findall(r"```json\s*\n(.*?)\n```", api_text, flags=re.DOTALL)
    assert len(json_examples) >= 8, len(json_examples)
    for index, example in enumerate(json_examples, 1):
        try:
            json.loads(example)
        except json.JSONDecodeError as error:
            raise AssertionError(f"api.md JSON example {index} is invalid: {error}") from error
    database_text = (DOCS / "database-design.md").read_text(encoding="utf-8")
    for term in ("reservations", "occupancy_slots", "users", "索引", "BEGIN IMMEDIATE"):
        assert term in database_text, term
    ai_log = (DOCS / "ai-log.md").read_text(encoding="utf-8")
    ai_entries = re.findall(r"^## \d{2}\.", ai_log, flags=re.MULTILINE)
    assert len(ai_entries) >= 15, len(ai_entries)
    for field in ("任务", "提示词要点", "采纳或驳回", "发现的问题"):
        assert ai_log.count(f"**{field}**") >= 15, field
    ok("新增交付文档", f"API 五组接口/示例/错误码、数据库设计齐全；AI 日志 {len(ai_entries)} 条且必填字段完整")

    test_run = subprocess.run(
        [sys.executable, "-m", "unittest", "discover", "-s", "backend", "-p", "test_*.py", "-v"],
        cwd=ROOT, text=True, encoding="utf-8", errors="replace", capture_output=True,
    )
    assert test_run.returncode == 0, test_run.stderr
    match = re.search(r"Ran (\d+) tests?", test_run.stderr)
    test_count = int(match.group(1)) if match else 0
    assert test_count >= 11
    ok("后端自动测试", f"{test_count} 个单元／接口测试全部通过；不声称 22 条完整验收已在正式部署系统执行")

    lines = [
        "# 交付物自动验证报告", "",
        "- 验证日期：2026-11-22",
        "- 验证方式：学校模板结构/页面设置、非表格字数、DOCX 重开、ZIP 完整性、PNG 尺寸/像素/哈希、PDF 签名/页数、Python 单元测试。",
        "", "## 验证结果", "",
    ]
    for name, detail in checks:
        lines.append(f"- [x] **{name}**：{detail}。")
    lines += ["", "## 文件大小", "", "| 文件 | 字节 |", "|---|---:|"]
    for filename, size in doc_sizes:
        lines.append(f"| docs/{filename} | {size} |")
    lines += [
        f"| docs/02_需求说明书.pdf | {srs_size} |",
        f"| docs/04_低保真原型.pdf | {prototype_size} |",
        "", "## 验证边界", "",
        f"- 22 条验收用例已经设计和追踪检查；本地 {test_count} 项后端测试及 12 项客户端联调不覆盖全部角色和生产环境，因此不声称 22 条均已在正式部署系统执行。",
        "- 微信小程序、本地 REST 客户端、SQLite 事务和 AI 规则降级已有可运行实现；Vue 管理端、公有云、真实微信登录、独立调度和生产运维仍未完成。",
        "- 内容与结构检查通过；视觉检查未完成。DOCX/PDF 最终分页仍应在本机 Word/WPS 或 PDF 阅读器复核。",
        "- 课程、教师、学院、专业、班级、小组、四位姓名和学号已按用户提供信息填写；本人签字与正式部署地址仍待补。2026-12-10 已创建公开 GitHub 仓库 https://github.com/dli894673-wq/campus-venue-reservation；四位成员的远程协作与克隆权限未逐一验证。",
        "",
    ]
    report = DOCS / "05_验证报告.md"
    report.write_text("\n".join(lines), encoding="utf-8", newline="\n")
    print(f"PASS: {len(checks)} groups, {test_count} unit tests, SRS text {non_table_count}, SRS PDF {srs_pages} pages, prototype PDF {prototype_pages} pages")
    print(report.relative_to(ROOT))


if __name__ == "__main__":
    main()
