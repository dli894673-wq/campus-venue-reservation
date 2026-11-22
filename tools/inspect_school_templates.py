# -*- coding: utf-8 -*-
"""读取学校 DOCX 模板的结构与关键格式，输出 JSON 供精确填版。"""
from pathlib import Path
import json
from docx import Document
from docx.oxml.ns import qn

WORKSPACE = Path(__file__).resolve().parents[2]
OUT = WORKSPACE / ".template-analysis"
OUT.mkdir(exist_ok=True)


def emu_to_cm(value):
    return round(value.cm, 3) if value is not None else None


def run_info(run):
    rpr = run._element.rPr
    east_asia = None
    if rpr is not None and rpr.rFonts is not None:
        east_asia = rpr.rFonts.get(qn("w:eastAsia"))
    return {
        "text": run.text,
        "bold": run.bold,
        "italic": run.italic,
        "font": run.font.name,
        "eastAsia": east_asia,
        "sizePt": run.font.size.pt if run.font.size else None,
        "color": str(run.font.color.rgb) if run.font.color and run.font.color.rgb else None,
    }


def paragraph_info(p, index=None):
    return {
        "index": index,
        "style": p.style.name if p.style else None,
        "text": p.text,
        "alignment": str(p.alignment),
        "runs": [run_info(r) for r in p.runs],
    }


def cell_info(cell):
    tc_pr = cell._tc.tcPr
    shd = tc_pr.find(qn("w:shd")) if tc_pr is not None else None
    grid_span = tc_pr.find(qn("w:gridSpan")) if tc_pr is not None else None
    vmerge = tc_pr.find(qn("w:vMerge")) if tc_pr is not None else None
    return {
        "text": cell.text,
        "widthCm": emu_to_cm(cell.width),
        "shading": shd.get(qn("w:fill")) if shd is not None else None,
        "gridSpan": grid_span.get(qn("w:val")) if grid_span is not None else None,
        "vMerge": vmerge.get(qn("w:val")) if vmerge is not None else None,
        "paragraphs": [paragraph_info(p, i) for i, p in enumerate(cell.paragraphs)],
    }


def inspect(path):
    doc = Document(path)
    result = {
        "file": str(path),
        "size": path.stat().st_size,
        "paragraphs": [paragraph_info(p, i) for i, p in enumerate(doc.paragraphs)],
        "tables": [],
        "sections": [],
        "inlineShapes": len(doc.inline_shapes),
        "styles": [s.name for s in doc.styles],
    }
    for ti, table in enumerate(doc.tables):
        result["tables"].append({
            "index": ti,
            "style": table.style.name if table.style else None,
            "rows": len(table.rows),
            "cols": len(table.columns),
            "rowCells": [[cell_info(cell) for cell in row.cells] for row in table.rows],
        })
    for si, section in enumerate(doc.sections):
        result["sections"].append({
            "index": si,
            "orientation": str(section.orientation),
            "pageWidthCm": emu_to_cm(section.page_width),
            "pageHeightCm": emu_to_cm(section.page_height),
            "marginsCm": [emu_to_cm(section.top_margin), emu_to_cm(section.right_margin), emu_to_cm(section.bottom_margin), emu_to_cm(section.left_margin)],
            "header": [paragraph_info(p, i) for i, p in enumerate(section.header.paragraphs)],
            "footer": [paragraph_info(p, i) for i, p in enumerate(section.footer.paragraphs)],
        })
    return result


def main():
    for path in sorted(WORKSPACE.glob("模板-*.docx")):
        data = inspect(path)
        output = OUT / f"{path.stem}.json"
        output.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8", newline="\n")
        print(f"{path.name}: paragraphs={len(data['paragraphs'])}, tables={len(data['tables'])}, shapes={data['inlineShapes']}, sections={len(data['sections'])}, report={output}")


if __name__ == "__main__":
    main()
