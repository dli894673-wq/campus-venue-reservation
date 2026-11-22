# -*- coding: utf-8 -*-
"""把模板/PPT检查 JSON 转成便于审阅的纯文字摘要。"""
from pathlib import Path
import json

ROOT = Path(__file__).resolve().parents[2]
ANALYSIS = ROOT / ".template-analysis"


def unique(items):
    result = []
    for item in items:
        value = item.strip()
        if value and value not in result:
            result.append(value)
    return result


def main():
    for path in ANALYSIS.glob("模板-*.json"):
        data = json.loads(path.read_text(encoding="utf-8"))
        lines = [f"# {path.stem}", "", "## 段落"]
        lines += [f"- {p['index']}: {p['text']}" for p in data["paragraphs"]]
        for table in data["tables"]:
            lines += ["", f"## 表 {table['index']}（{table['rows']} 行 × {table['cols']} 列）"]
            for ri, row in enumerate(table["rowCells"]):
                lines.append(f"- R{ri}: " + " || ".join(cell["text"].replace("\n", " / ") for cell in row))
        out = ANALYSIS / f"{path.stem}-摘要.md"
        out.write_text("\n".join(lines), encoding="utf-8", newline="\n")
        print(out)
    ppt_path = ANALYSIS / "专业基础实践.pptx.json"
    data = json.loads(ppt_path.read_text(encoding="utf-8"))
    lines = ["# 专业基础实践 PPT 文字摘要", ""]
    for slide in data["slides"]:
        lines += [f"## Slide {slide['slide']}", ""]
        texts = []
        for shape in slide["shapes"]:
            texts += [p["text"] for p in shape["text"]]
            if "table" in shape:
                texts += [" | ".join(row) for row in shape["table"]]
        lines += [f"- {text}" for text in unique(texts)]
        lines.append("")
    out = ANALYSIS / "专业基础实践-摘要.md"
    out.write_text("\n".join(lines), encoding="utf-8", newline="\n")
    print(out)


if __name__ == "__main__":
    main()
