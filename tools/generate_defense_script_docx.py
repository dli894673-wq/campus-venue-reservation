# -*- coding: utf-8 -*-
"""把 docs/17_答辩词.md 排成可直接打印的 Word 答辩词。"""
from __future__ import annotations

from pathlib import Path
import re

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "docs" / "17_答辩词.md"
OUTPUT = ROOT / "docs" / "17_答辩词.docx"
BLUE = "1F4E78"
CYAN = "147D8B"
GOLD = "9A5B00"
GRAY = "5F6B7A"


def font(run, name="Microsoft YaHei", size=10.5, bold=False, color=None, italic=False):
    run.font.name = name
    run._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), name)
    run.font.size = Pt(size)
    run.bold = bold
    run.italic = italic
    if color:
        run.font.color.rgb = RGBColor.from_string(color)


def shade(element, color):
    node = OxmlElement("w:shd")
    node.set(qn("w:fill"), color)
    element.append(node)


def inline_runs(paragraph, text, *, size=10.5, color=None):
    """Convert simple **bold** and `code` markup into styled runs."""
    pattern = re.compile(r"(\*\*.*?\*\*|`.*?`)")
    for part in pattern.split(text):
        if not part:
            continue
        if part.startswith("**") and part.endswith("**"):
            run = paragraph.add_run(part[2:-2])
            font(run, size=size, bold=True, color=color)
        elif part.startswith("`") and part.endswith("`"):
            run = paragraph.add_run(part[1:-1])
            font(run, "Consolas", size - 0.5, color=color)
        else:
            run = paragraph.add_run(part)
            font(run, size=size, color=color)


def page_number(paragraph):
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run()
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instruction = OxmlElement("w:instrText")
    instruction.set(qn("xml:space"), "preserve")
    instruction.text = " PAGE "
    separate = OxmlElement("w:fldChar")
    separate.set(qn("w:fldCharType"), "separate")
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    run._r.extend([begin, instruction, separate, end])
    font(run, size=9, color=GRAY)


def parse_markdown():
    lines = SOURCE.read_text(encoding="utf-8").splitlines()
    blocks = []
    in_code = False
    code = []
    for line in lines:
        if line.startswith("```"):
            if in_code:
                blocks.append(("code", "\n".join(code)))
                code = []
                in_code = False
            else:
                in_code = True
            continue
        if in_code:
            code.append(line)
            continue
        if line.startswith("### "):
            blocks.append(("h2", line[4:].strip()))
        elif line.startswith("## "):
            blocks.append(("h1", line[3:].strip()))
        elif line.startswith("# "):
            blocks.append(("title", line[2:].strip()))
        elif line.startswith("> "):
            blocks.append(("quote", line[2:].strip()))
        elif line.startswith("- "):
            blocks.append(("bullet", line[2:].strip()))
        elif line.startswith("[[动作]]"):
            blocks.append(("action", line))
        elif line.strip():
            blocks.append(("p", line.strip()))
    return blocks


def build():
    doc = Document()
    section = doc.sections[0]
    section.page_width, section.page_height = Cm(21), Cm(29.7)
    section.top_margin, section.bottom_margin = Cm(1.9), Cm(1.8)
    section.left_margin, section.right_margin = Cm(2.0), Cm(2.0)
    style = doc.styles["Normal"]
    style.font.name = "Microsoft YaHei"
    style._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")
    style.font.size = Pt(10.5)
    style.paragraph_format.line_spacing = 1.28
    style.paragraph_format.space_after = Pt(6)
    for name, size in (("Heading 1", 18), ("Heading 2", 14), ("Title", 26)):
        s = doc.styles[name]
        s.font.name = "Microsoft YaHei"
        s._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")
        s.font.size = Pt(size)
        s.font.color.rgb = RGBColor.from_string(BLUE)
    footer = section.footer.paragraphs[0]
    font(footer.add_run("智约校园共享空间预约平台 · 第10086组 · 新版 5＋5 分钟答辩词  |  "), size=8.5, color=GRAY)
    page_number(footer)

    blocks = parse_markdown()
    first_title = True
    for kind, text in blocks:
        if kind == "title":
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            font(p.add_run(text), size=25, bold=True, color=BLUE)
            p.paragraph_format.space_before = Pt(72)
            p.paragraph_format.space_after = Pt(16)
        elif kind == "h1":
            if text != "使用说明":
                doc.add_page_break()
            doc.add_heading(text, 1)
        elif kind == "h2":
            doc.add_heading(text, 2)
        elif kind == "quote":
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Cm(0.55)
            p.paragraph_format.right_indent = Cm(0.25)
            p.paragraph_format.space_before = Pt(4)
            p.paragraph_format.space_after = Pt(10)
            shade(p._p.get_or_add_pPr(), "EAF3FF")
            inline_runs(p, text, size=11, color="1E3A5F")
        elif kind == "action":
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Cm(0.35)
            inline_runs(p, text, size=9.5, color=CYAN)
        elif kind == "bullet":
            p = doc.add_paragraph(style="List Bullet")
            inline_runs(p, text, size=10.2)
        elif kind == "code":
            p = doc.add_paragraph()
            shade(p._p.get_or_add_pPr(), "F3F4F6")
            run = p.add_run(text)
            font(run, "Consolas", 8.5)
            p.paragraph_format.space_after = Pt(7)
        else:
            p = doc.add_paragraph()
            inline_runs(p, text)
            if text in ("**口播**", "**追问时使用，不主动讲**", "**口播**"):
                p.paragraph_format.space_after = Pt(2)

    doc.core_properties.title = "智约新版答辩词（5分钟PPT+5分钟演示）"
    doc.core_properties.author = "第10086组"
    doc.save(OUTPUT)
    return OUTPUT


def validate():
    doc = Document(OUTPUT)
    text = "\n".join(p.text for p in doc.paragraphs)
    assert "第11页" in text and "第12页" in text
    assert "第一部分：PPT 讲解 5 分钟" in text
    assert "第二部分：代码与运行演示 5 分钟" in text
    for term in ("0:00–0:45", "0:45–2:20", "2:20–4:15", "4:15–5:00", "HttpAICaller", "git worktree"):
        assert term in text, term
    return {"paragraphs": len(doc.paragraphs), "characters": len(text)}


if __name__ == "__main__":
    print(build())
    print(validate())
