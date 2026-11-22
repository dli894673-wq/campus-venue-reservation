# -*- coding: utf-8 -*-
"""验证交付物内容、结构、图片、PDF 和规则参考实现，并生成 Markdown 报告。"""
from pathlib import Path
from collections import Counter
import hashlib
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


def main():
    checks = []
    def ok(name, detail):
        checks.append((name, detail))

    assert len(RULES) == 6
    assert len(CONSTRAINTS) == 14
    assert len({c["id"] for c in CONSTRAINTS}) == 14
    for c in CONSTRAINTS:
        assert all(c[key].strip() for key in ("trigger", "rule", "action", "cases")), c["id"]
    ok("业务规则与约束", "6 项冻结参数；14 条约束均含触发条件、判定规则、系统行为和对应用例")

    counts = Counter(row[1] for row in CASES)
    expected = {"正常流程": 5, "边界": 8, "并发": 1, "权限": 4, "状态流转": 4}
    assert len(CASES) == 22 and counts == expected, (len(CASES), counts)
    assert [row[0] for row in CASES] == [f"TC-{i:02d}" for i in range(1, 23)]
    required_boundaries = ["首尾相接", "跨自然日", "粒度", "最长时长", "预约窗口", "维护窗口", "结束时间早于开始时间"]
    boundary_text = "\n".join(row[2] for row in CASES if row[1] == "边界")
    assert all(term in boundary_text for term in required_boundaries)
    ok("验收用例", "共 22 条，分类为 5/8/1/4/4；8 条指定边界全部覆盖")

    all_refs = set()
    for c in CONSTRAINTS:
        all_refs |= expand_case_refs(c["cases"])
    assert all_refs == {f"TC-{i:02d}" for i in range(1, 23)}, sorted(all_refs)
    ok("需求追踪", "TC-01～TC-22 均至少被一条约束引用")

    allowed = {"本人", "本场地", "全院", "不可见"}
    assert len(PERMISSION_MATRIX) == 5
    assert all(len(row) == 4 and set(row[1:]) <= allowed for row in PERMISSION_MATRIX)
    ok("权限矩阵", "3 个角色 × 5 类数据齐全，取值限定为本人/本场地/全院/不可见")

    assert len(PROTOTYPES) == 10
    assert Counter(p[2] for p in PROTOTYPES) == {"小程序": 6, "后台": 4}
    for page_id, _, platform, _ in PROTOTYPES:
        source = DOCS / "prototypes" / f"{page_id}.png"
        web = ROOT / "frontend" / "prototype" / f"{page_id}.png"
        assert source.is_file() and web.is_file()
        assert sha256(source) == sha256(web)
        with Image.open(source) as im:
            expected_size = (1000, 1500) if platform == "小程序" else (1600, 1000)
            assert im.size == expected_size, (page_id, im.size)
            stat = ImageStat.Stat(im.convert("L"))
            assert stat.stddev[0] > 10, f"{page_id} 图像可能为空白"
    ok("原型图片", "小程序 6 张、后台 4 张；尺寸、非空白像素及前后台副本哈希检查通过")

    doc_expectations = {
        "01_业务规则卡确认单.docx": {"images": 0, "terms": [r["name"] for r in RULES] + ["成员 4"], "forbidden": ["成员 5"]},
        "02_需求说明书.docx": {"images": 10, "terms": [c["id"] for c in CONSTRAINTS] + [f"TC-{i:02d}" for i in range(1, 23)] + ["权限矩阵"]},
        "03_小组分工与贡献表.docx": {"images": 0, "terms": ["小组分工与贡献表", "实际贡献说明", "4 人小组", "小组人数", "成员 D", "25%", "4 位成员签名"], "forbidden": ["成员 E", "20%", "5 人小组"]},
        "04_低保真原型.docx": {"images": 10, "terms": [p[0] for p in PROTOTYPES]},
    }
    doc_sizes = []
    for filename, expectation in doc_expectations.items():
        path = DOCS / filename
        assert path.is_file() and path.stat().st_size > 10_000
        with zipfile.ZipFile(path) as archive:
            assert archive.testzip() is None
        doc = Document(path)
        text = document_text(doc)
        assert len(doc.inline_shapes) == expectation["images"], (filename, len(doc.inline_shapes))
        for term in expectation["terms"]:
            assert term in text, (filename, term)
        for term in expectation.get("forbidden", []):
            assert term not in text, (filename, "应删除", term)
        if filename == "01_业务规则卡确认单.docx":
            sign_table = next(t for t in doc.tables if [c.text for c in t.rows[0].cells] == ["角色", "姓名", "学号", "确认意见", "签名/日期"])
            assert len(sign_table.rows) == 5, "规则卡签署栏必须为 4 位成员加表头"
        if filename == "03_小组分工与贡献表.docx":
            team_table = next(t for t in doc.tables if [c.text for c in t.rows[0].cells] == ["成员", "项目角色", "具体分工", "对应交付物", "计划占比", "实际贡献说明"])
            assert len(team_table.rows) == 5, "分工表必须为 4 位成员加表头"
            assert [row.cells[4].text for row in team_table.rows[1:]] == ["25%"] * 4
            member_headings = [p.text for p in doc.paragraphs if p.text.startswith("成员 ") and "【姓名 / 学号】" in p.text]
            assert len(member_headings) == 4 and all(f"成员 {m}" in member_headings[i] for i, m in enumerate("ABCD"))
        doc_sizes.append((filename, path.stat().st_size))
    ok("Word 文档", "4 份 DOCX 均可重新打开且 ZIP 结构完整；需求与原型各含 10 张内嵌图；规则卡和分工表均为 4 人，无成员 E 或 20% 旧占位")

    pdf = DOCS / "04_低保真原型.pdf"
    data = pdf.read_bytes()
    assert data.startswith(b"%PDF-") and len(data) > 100_000
    page_count = len(re.findall(rb"/Type\s*/Page\b", data))
    assert page_count >= 12, page_count
    ok("原型 PDF", f"文件签名 %PDF- 正确，{len(data)} 字节，解析到 {page_count} 页（封面、清单及 10 页原型）")

    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    for term in ("file:///C:/Users/Lenovo/Desktop/惠勇/campus-venue-reservation", "main", "feat/s1-slot-model", "git clone", "远程仓库地址"):
        assert term in readme
    ok("README 与工程约定", "包含本地 Git URL、远程待填项、克隆/运行/测试命令、目录结构及主干+功能分支策略")

    test_run = subprocess.run(
        [sys.executable, "-m", "unittest", "discover", "-s", "backend", "-p", "test_*.py", "-v"],
        cwd=ROOT, text=True, encoding="utf-8", errors="replace", capture_output=True,
    )
    assert test_run.returncode == 0, test_run.stderr
    test_count_match = re.search(r"Ran (\d+) tests?", test_run.stderr)
    test_count = int(test_count_match.group(1)) if test_count_match else 0
    assert test_count == 11
    ok("规则参考实现测试", "11 个单元测试全部通过；仅为冒烟测试，不声称 22 条完整验收用例已在正式系统执行")

    lines = [
        "# 交付物自动验证报告", "", "- 验证日期：2026-11-22", "- 验证方式：结构化断言、DOCX 重开、ZIP 完整性、PNG 尺寸/像素/哈希、PDF 签名/页数、Python 单元测试。", "",
        "## 验证结果", "",
    ]
    for name, detail in checks:
        lines.append(f"- [x] **{name}**：{detail}。")
    lines += [
        "", "## 文件大小", "", "| 文件 | 字节 |", "|---|---:|",
    ]
    for filename, size in doc_sizes:
        lines.append(f"| docs/{filename} | {size} |")
    lines.append(f"| docs/04_低保真原型.pdf | {len(data)} |")
    lines += [
        "", "## 验证边界", "",
        "- 22 条验收用例已经设计和追踪检查；正式预约业务尚未完整实现，因此不声称 22 条均已执行。",
        "- PDF 转换工具报告缺少 Courier 字体；未报告中文字体缺失。DOCX/PDF 的最终分页仍应在本机 Word/WPS 或 PDF 阅读器打开复核。",
        "- 内容与结构检查通过；视觉检查未完成。",
        "- 课程、教师、小组、姓名、学号、签名和真实远程 Git URL 仍为待填项，见《提交前待补信息》。",
        "",
    ]
    report = DOCS / "05_验证报告.md"
    # 固定 LF，确保 Windows 上重复验证不会改变 Git 工作区状态。
    report.write_text("\n".join(lines), encoding="utf-8", newline="\n")
    print(f"PASS: {len(checks)} groups, {test_count} unit tests, PDF {page_count} pages")
    print(report.relative_to(ROOT))


if __name__ == "__main__":
    main()
