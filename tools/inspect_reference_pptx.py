# -*- coding: utf-8 -*-
"""提取参考 PPT 的逐页文字、表格、图表与备注，不修改原文件。"""
from pathlib import Path
import json
from pptx import Presentation

WORKSPACE = Path(__file__).resolve().parents[2]
SOURCE = WORKSPACE / "专业基础实践.pptx"
OUT = WORKSPACE / ".template-analysis" / "专业基础实践.pptx.json"
OUT.parent.mkdir(exist_ok=True)


def shape_text(shape):
    if not getattr(shape, "has_text_frame", False):
        return []
    result = []
    for pi, paragraph in enumerate(shape.text_frame.paragraphs):
        result.append({
            "index": pi,
            "level": paragraph.level,
            "text": paragraph.text,
            "runs": [{
                "text": r.text,
                "bold": r.font.bold,
                "sizePt": r.font.size.pt if r.font.size else None,
                "font": r.font.name,
            } for r in paragraph.runs],
        })
    return result


def main():
    prs = Presentation(SOURCE)
    data = {"file": str(SOURCE), "slideCount": len(prs.slides), "widthCm": prs.slide_width.cm, "heightCm": prs.slide_height.cm, "slides": []}
    for si, slide in enumerate(prs.slides, start=1):
        item = {"slide": si, "layout": slide.slide_layout.name, "shapes": [], "notes": ""}
        for zi, shape in enumerate(slide.shapes):
            entry = {
                "z": zi,
                "name": shape.name,
                "type": str(shape.shape_type),
                "leftCm": round(shape.left.cm, 3),
                "topCm": round(shape.top.cm, 3),
                "widthCm": round(shape.width.cm, 3),
                "heightCm": round(shape.height.cm, 3),
                "text": shape_text(shape),
            }
            if getattr(shape, "has_table", False):
                entry["table"] = [[cell.text for cell in row.cells] for row in shape.table.rows]
            if getattr(shape, "has_chart", False):
                chart = shape.chart
                entry["chart"] = {
                    "type": str(chart.chart_type),
                    "series": [{"name": s.name, "values": list(s.values)} for s in chart.series],
                }
            item["shapes"].append(entry)
        if slide.has_notes_slide:
            item["notes"] = "\n".join(s.text for s in slide.notes_slide.shapes if getattr(s, "has_text_frame", False) and s.text)
        data["slides"].append(item)
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8", newline="\n")
    print(f"slides={len(prs.slides)}, report={OUT}")
    for slide in data["slides"]:
        texts = []
        for shape in slide["shapes"]:
            texts.extend(p["text"] for p in shape["text"] if p["text"].strip())
            if "table" in shape:
                texts.extend(" | ".join(row) for row in shape["table"])
        print(f"--- Slide {slide['slide']} ---")
        print("\n".join(texts))


if __name__ == "__main__":
    main()
