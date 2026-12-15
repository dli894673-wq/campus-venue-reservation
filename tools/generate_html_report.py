# -*- coding: utf-8 -*-
"""从最终实践报告 DOCX 生成可离线打开、可打印的单文件 HTML 作业版。"""
from __future__ import annotations

import base64
from html import escape
from pathlib import Path
import re

from docx import Document
from docx.oxml.ns import qn
from docx.table import Table
from docx.text.paragraph import Paragraph

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "docs" / "11_专业基础实践报告.docx"
OUTPUT = ROOT / "docs" / "13_专业基础实践报告.html"
TEAM = [
    ("李瀛环", "2024030202070"),
    ("范宸嘉", "2024030202025"),
    ("刘敏煌", "2024030202088"),
    ("林安庆", "2024030202078"),
]


def image_data_uri(doc, paragraph):
    blips = paragraph._p.xpath(".//a:blip")
    parts = []
    for blip in blips:
        rid = blip.get(qn("r:embed"))
        blob = doc.part.related_parts[rid].blob
        parts.append("data:image/png;base64," + base64.b64encode(blob).decode("ascii"))
    return parts


def paragraph_text(paragraph):
    return paragraph.text.replace("\r\n", "\n").replace("\r", "\n").strip()


def is_code(paragraph):
    runs = paragraph.runs
    if not runs:
        return False
    return all((run.font.name or "").lower() == "consolas" for run in runs if run.text.strip())


def table_html(table):
    rows = []
    for row_index, row in enumerate(table.rows):
        cells = []
        tag = "th" if row_index == 0 else "td"
        for cell in row.cells:
            text = escape(cell.text.strip()).replace("\n", "<br>")
            cells.append(f"<{tag}>{text}</{tag}>")
        rows.append("<tr>" + "".join(cells) + "</tr>")
    if not rows:
        return ""
    return (
        '<div class="table-wrap"><table>'
        "<thead>" + rows[0] + "</thead>"
        "<tbody>" + "".join(rows[1:]) + "</tbody></table></div>"
    )


def reflection_cards():
    cards = []
    for index, (name, student_id) in enumerate(TEAM, 1):
        cards.append(f"""<section class="handwrite-card" id="reflection-{index}">
          <div class="handwrite-head">
            <div>
              <span class="eyebrow">7.4 / 本人手写区</span>
              <h2>个人反思报告（{'一二三四'[index - 1]}）</h2>
            </div>
            <div class="identity">姓名：{name}<span>学号：{student_id}</span><span>日期：____年__月__日</span></div>
          </div>
          <p class="handwrite-note">请本人用蓝／黑笔独立手写，建议不少于 300 字；不得由 AI 代写、打印或代签。结合本人负责的切片，写一个具体问题、一次 AI 建议、验证方式和个人收获。</p>
          <div class="writing-lines" aria-label="{name} 手写区"></div>
          <div class="signature">本人签名：____________________　　日期：______年__月__日</div>
        </section>""")
    return "".join(cards)


def build():
    if not SOURCE.is_file():
        raise FileNotFoundError(SOURCE)
    doc = Document(SOURCE)
    body_parts = []
    toc_entries = []
    started = False
    stopped_for_reflection = False
    heading_id = 0
    elements = list(doc.element.body)

    for index, element in enumerate(elements):
        if element.tag == qn("w:p"):
            p = Paragraph(element, doc)
            text = paragraph_text(p)
            if not started:
                if p.style.name == "Heading 1" and text.startswith("第1章"):
                    started = True
                else:
                    continue
            if stopped_for_reflection:
                continue
            if text.startswith("个人反思报告（一）"):
                stopped_for_reflection = True
                continue
            # 图片单独输出；使用 dpi 无关的 data URI，离线可打印。
            images = image_data_uri(doc, p)
            if images:
                caption = ""
                if index + 1 < len(elements) and elements[index + 1].tag == qn("w:p"):
                    next_p = Paragraph(elements[index + 1], doc)
                    if paragraph_text(next_p).startswith("图 "):
                        caption = paragraph_text(next_p)
                for position, image in enumerate(images):
                    body_parts.append(
                        f'<figure class="figure"><img src="{image}" alt="{escape(caption or "报告插图")}">'
                        + (f"<figcaption>{escape(caption)}</figcaption>" if caption and position == 0 else "")
                        + "</figure>"
                    )
                continue
            if index > 0 and index - 1 >= 0 and elements[index - 1].tag == qn("w:p"):
                # 图注已由图片分支消费，不再重复输出。
                previous_p = Paragraph(elements[index - 1], doc)
                if image_data_uri(doc, previous_p) and text.startswith("图 "):
                    continue
            if not text:
                continue
            if p.style.name == "Heading 1":
                heading_id += 1
                anchor = f"chapter-{heading_id}"
                body_parts.append(f'<h1 class="chapter" id="{anchor}">{escape(text)}</h1>')
                toc_entries.append((1, anchor, text))
            elif p.style.name == "Heading 2":
                heading_id += 1
                anchor = f"section-{heading_id}"
                body_parts.append(f'<h2 id="{anchor}">{escape(text)}</h2>')
                toc_entries.append((2, anchor, text))
            elif is_code(p):
                body_parts.append(f'<pre class="code"><code>{escape(text)}</code></pre>')
            elif text.startswith("• "):
                body_parts.append(f'<p class="bullet"><span>•</span> {escape(text[2:])}</p>')
            elif re.match(r"^\d+\. ", text) and len(text) < 800:
                body_parts.append(f'<p class="numbered">{escape(text)}</p>')
            else:
                body_parts.append(f"<p>{escape(text)}</p>")
        elif element.tag == qn("w:tbl") and started and not stopped_for_reflection:
            body_parts.append(table_html(Table(element, doc)))

    body_html = "\n".join(body_parts)
    toc_html = "\n".join(
        f'<a class="toc-level-{level}" href="#{anchor}">{escape(text)}</a>'
        for level, anchor, text in toc_entries
    )
    html = HTML_TEMPLATE.replace("__TOC__", toc_html).replace("__BODY__", body_html).replace(
        "__REFLECTIONS__", reflection_cards()
    )
    OUTPUT.write_text(html, encoding="utf-8", newline="\n")
    chinese = len(re.findall(r"[\u4e00-\u9fff]", html))
    assert chinese > 6000, chinese
    assert html.count('class="handwrite-card"') == 4
    assert "第7章 项目总结与反思" in html
    assert "AI帮倒忙" in html
    assert "@media print" in html
    print({"file": str(OUTPUT), "bytes": OUTPUT.stat().st_size, "chineseCharacters": chinese,
           "headings": len(toc_entries), "handwriteAreas": 4})


HTML_TEMPLATE = r"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="generator" content="智约第10086组实践报告">
<title>智约校园共享空间预约平台｜专业基础实践报告</title>
<style>
:root{--navy:#14213d;--navy2:#1e3a5f;--blue:#2f6fed;--cyan:#2a9d8f;--coral:#c65d46;--paper:#f7f5ef;--ink:#1f2937;--muted:#657083;--line:#d8dee8;--white:#fff;--code:#f2f4f8}
*{box-sizing:border-box}html{scroll-behavior:smooth}body{margin:0;color:var(--ink);font-family:"Microsoft YaHei","PingFang SC",Arial,sans-serif;line-height:1.85;background:var(--paper)}
a{color:var(--blue)}button{font:inherit}
.topbar{position:sticky;top:0;z-index:30;display:flex;align-items:center;justify-content:space-between;gap:16px;padding:12px 24px;background:rgba(20,33,61,.96);color:#fff;backdrop-filter:blur(8px);box-shadow:0 2px 12px rgba(0,0,0,.14)}
.brand{font-weight:700;letter-spacing:.04em}.topbar .actions{display:flex;flex-wrap:wrap;gap:8px}.topbar button,.topbar a{display:inline-flex;align-items:center;border:1px solid rgba(255,255,255,.35);border-radius:999px;padding:6px 12px;background:transparent;color:#fff;text-decoration:none;font-size:13px;cursor:pointer}.topbar button:hover,.topbar a:hover{background:rgba(255,255,255,.12)}
.layout{display:grid;grid-template-columns:250px minmax(0,1fr);gap:28px;max-width:1420px;margin:0 auto;padding:28px 24px 64px}
.sidebar{position:sticky;top:76px;height:max-content;padding:18px;border:1px solid var(--line);border-radius:16px;background:var(--white);box-shadow:0 6px 24px rgba(20,33,61,.06)}
.sidebar h2{font-size:13px;margin:0 0 12px;color:var(--muted);letter-spacing:.08em}.toc{display:grid;gap:5px;max-height:calc(100vh - 130px);overflow:auto;padding-right:3px}.toc a{padding:5px 10px;border-radius:8px;text-decoration:none;color:var(--ink);font-size:13px;line-height:1.45}.toc a:hover{background:#edf3ff;color:var(--blue)}.toc a.toc-level-1{font-weight:700;color:var(--navy);margin-top:4px}.toc a.toc-level-2{padding-left:23px;color:#445066}
main{min-width:0}.paper{max-width:920px;margin:0 auto;background:var(--white);box-shadow:0 14px 44px rgba(20,33,61,.1);border:1px solid #e5e7eb;border-radius:8px;overflow:hidden}
.cover{padding:68px 60px 54px;color:#fff;background:linear-gradient(135deg,#14213d 0%,#1e3a5f 65%,#285c83 100%);position:relative;overflow:hidden}.cover:after{content:"";position:absolute;right:-100px;top:-90px;width:360px;height:360px;border-radius:50%;background:rgba(69,196,214,.16)}.cover:before{content:"";position:absolute;right:80px;bottom:-150px;width:280px;height:280px;border-radius:50%;background:rgba(47,111,237,.22)}
.eyebrow{font-size:12px;font-weight:700;letter-spacing:.18em;text-transform:uppercase;color:#7fe3e9}.cover .eyebrow{color:#77e0e7}.cover h1{font-size:42px;line-height:1.25;margin:24px 0 16px;max-width:680px;position:relative;z-index:1}.cover .subtitle{font-size:18px;color:#d9e4f4;margin:0 0 32px}.cover .rule{width:72px;height:5px;background:#45c4d6;margin-bottom:32px}.pill-row{display:flex;flex-wrap:wrap;gap:9px;position:relative;z-index:1}.pill{border:1px solid rgba(255,255,255,.28);background:rgba(255,255,255,.08);border-radius:999px;padding:5px 11px;font-size:12px;color:#e8eef8}
.cover-meta{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px;margin-top:34px;position:relative;z-index:1}.cover-meta div{padding:12px 14px;border:1px solid rgba(255,255,255,.18);border-radius:10px;background:rgba(255,255,255,.06)}.cover-meta small{display:block;color:#9fb0ca;font-size:11px;margin-bottom:3px}.cover-meta strong{font-size:14px}
.front-note{margin:0;padding:16px 60px;background:#fff8e7;border-bottom:1px solid #f1dfb2;color:#7c5315;font-size:13px}.paper-body{padding:48px 60px 60px}
.paper-body p{margin:0 0 12px;text-align:justify;text-indent:2em}.paper-body p.bullet,.paper-body p.numbered{text-indent:0;padding-left:12px}.paper-body p.bullet span.color{color:var(--blue)}.paper-body h1.chapter{font-size:26px;line-height:1.35;color:var(--navy);margin:46px 0 22px;padding-bottom:12px;border-bottom:2px solid var(--navy);scroll-margin-top:84px}.paper-body h1.chapter:first-child{margin-top:0}.paper-body h2{font-size:19px;color:var(--navy2);margin:28px 0 12px;padding-left:12px;border-left:4px solid var(--blue);scroll-margin-top:84px}.paper-body table{width:100%;border-collapse:collapse;font-size:12px;line-height:1.55;text-align:left}.table-wrap{margin:14px 0 20px;overflow-x:auto;border:1px solid var(--line);border-radius:8px}.paper-body th{background:var(--navy2);color:#fff;padding:9px 10px;font-weight:700;border:1px solid #526a87}.paper-body td{padding:8px 10px;border:1px solid var(--line);vertical-align:top}.paper-body tbody tr:nth-child(even){background:#f2f6fb}.paper-body pre.code{margin:12px 0 16px;padding:14px 16px;background:var(--code);border-left:4px solid var(--blue);border-radius:6px;overflow:auto;font:12px/1.6 Consolas,"Courier New",monospace;white-space:pre;color:#253142}.paper-body code{font-family:Consolas,"Courier New",monospace}.figure{margin:22px auto;text-align:center}.figure img{max-width:86%;height:auto;border:1px solid var(--line);border-radius:6px;box-shadow:0 4px 20px rgba(20,33,61,.09)}.figure figcaption{margin-top:8px;color:var(--muted);font-size:12px}
.reflection-intro{margin-top:28px}.handwrite-card{margin:32px 0;padding:28px 30px;border:1px solid var(--line);border-radius:13px;background:#fff;box-shadow:0 8px 28px rgba(20,33,61,.06);break-inside:avoid}.handwrite-head{display:flex;justify-content:space-between;align-items:flex-start;gap:22px;border-bottom:2px solid var(--navy);padding-bottom:14px}.handwrite-head h2{margin:5px 0 0;font-size:24px;color:var(--navy);border:0;padding:0}.identity{display:grid;text-align:right;gap:3px;font-size:13px;white-space:nowrap}.handwrite-note{margin:13px 0 14px;text-indent:0;font-size:12px;color:#6b5a38;background:#fff8e7;border-radius:7px;padding:9px 12px}.writing-lines{height:520px;border:1px solid #cbd5e1;border-radius:5px;background:repeating-linear-gradient(to bottom,transparent 0,transparent 35px,#e5eaf0 35px,#e5eaf0 36px)}.signature{text-align:right;margin-top:12px;font-size:13px}
.report-footer{max-width:920px;margin:24px auto 0;color:var(--muted);font-size:12px;text-align:center}.backtop{position:fixed;right:22px;bottom:22px;width:44px;height:44px;border-radius:50%;background:var(--navy);color:#fff;display:grid;place-items:center;text-decoration:none;box-shadow:0 4px 18px rgba(20,33,61,.25);z-index:20}
.focus{outline:3px solid #f6c85f;outline-offset:4px;background:#fffbea!important}
@media(max-width:1050px){.layout{display:block;padding:18px 14px 48px}.sidebar{position:static;margin-bottom:18px}.toc{max-height:320px}.paper-body{padding:34px 28px 42px}.cover{padding:48px 28px 40px}.front-note{padding:14px 28px}.handwrite-head{display:block}.identity{text-align:left;margin-top:10px}.writing-lines{height:440px}}
@media(max-width:620px){.cover h1{font-size:30px}.cover-meta{grid-template-columns:1fr}.topbar{padding:10px 12px;align-items:flex-start}.brand{font-size:13px;max-width:40%}.layout{padding:10px 8px 36px}.paper-body{padding:26px 18px 32px}.paper-body h1.chapter{font-size:22px}.paper-body h2{font-size:17px}.handwrite-card{padding:20px 16px}.topbar .actions a{display:none}}
@media print{
  @page{size:A4;margin:18mm 17mm}
  body{background:#fff;font-size:10.5pt;line-height:1.65}
  .topbar,.sidebar,.backtop,.report-footer,.no-print{display:none!important}
  .layout{display:block;max-width:none;margin:0;padding:0}
  .paper{max-width:none;margin:0;border:0;border-radius:0;box-shadow:none;overflow:visible}
  .cover{padding:36mm 0 22mm;background:#fff;color:#111;border-bottom:2px solid #111;min-height:255mm;position:relative;overflow:visible}
  .cover:before,.cover:after{display:none}.cover .eyebrow{color:#333}.cover h1{color:#111;font-size:32pt;max-width:170mm}.cover .subtitle{color:#333}.cover .rule{background:#111}.pill{color:#333;border-color:#777;background:#fff}.cover-meta div{border-color:#888;background:#fff}.cover-meta small{color:#555}.cover-meta strong{color:#111}
  .front-note{background:#fff8e7;padding:10px 0;border:0;color:#533c14;font-size:9pt}
  .paper-body{padding:0;margin:0}
  .paper-body h1.chapter{break-before:page;break-after:avoid;font-size:20pt;margin-top:0;border-bottom:1pt solid #111;color:#111}
  .paper-body h2{break-after:avoid;font-size:14pt;color:#111;border-left-color:#111}
  .paper-body p{orphans:3;widows:3;font-size:10.5pt}
  .paper-body table{font-size:8.5pt}.paper-body th{background:#e6e9ef!important;color:#111!important;border:0.5pt solid #777}.table-wrap{border:0.5pt solid #777;border-radius:0}.paper-body td{border:0.5pt solid #999}.paper-body tbody tr:nth-child(even){background:#f5f5f5}
  .paper-body pre.code{font-size:8.2pt;background:#f1f1f1;border:0.5pt solid #bbb;border-left:3pt solid #333;border-radius:0;color:#111}
  .figure{break-inside:avoid}.figure img{box-shadow:none;max-width:75%;border:0.5pt solid #999}.figure figcaption{color:#333}
  .handwrite-card{break-before:page;margin:0;padding:4mm 0;border:0;border-radius:0;box-shadow:none;break-inside:avoid;height:auto}
  .handwrite-head{border-bottom:1pt solid #111;padding-bottom:4mm}.handwrite-head h2{font-size:18pt;margin:2mm 0 0;border:0;padding:0;color:#111}.identity{font-size:10pt}.handwrite-note{font-size:8.5pt;background:#fff9e8;border:0.5pt solid #d6c48d;color:#4f3c16;padding:2mm 3mm}
  .writing-lines{height:178mm;border:0.5pt solid #888;background:repeating-linear-gradient(to bottom,transparent 0,transparent 9.3mm,#dfe3e8 9.3mm,#dfe3e8 9.5mm);-webkit-print-color-adjust:exact;print-color-adjust:exact}.signature{font-size:10pt;margin-top:4mm}
  a{color:#111;text-decoration:none}
}
</style>
</head>
<body>
<header class="topbar no-print">
  <div class="brand">智约 · 专业基础实践报告</div>
  <div class="actions">
    <button onclick="window.print()">打印 / 导出 PDF</button>
    <a href="11_专业基础实践报告.docx" download>下载 Word 版</a>
    <a href="11_专业基础实践报告.pdf" target="_blank" rel="noopener">打开 PDF 版</a>
    <a href="https://github.com/dli894673-wq/campus-venue-reservation" target="_blank" rel="noopener">GitHub 源码</a>
  </div>
</header>
<div class="layout">
  <aside class="sidebar no-print" aria-label="报告目录">
    <h2>目录 / CONTENTS</h2>
    <nav class="toc">__TOC__</nav>
  </aside>
  <main>
    <article class="paper" id="top">
      <section class="cover">
        <div class="eyebrow">电子科技大学中山学院 · 专业基础实践</div>
        <h1>「智约」校园共享<br>空间预约平台</h1>
        <p class="subtitle">专业基础实践报告 · 第10086组</p>
        <div class="rule"></div>
        <div class="pill-row">
          <span class="pill">32 页 Word 正式版</span>
          <span class="pill">正文约 1.05 万中文字符</span>
          <span class="pill">AI 帮倒忙真实返工</span>
          <span class="pill">4 人独立手写反思</span>
          <span class="pill">45 项后端测试</span>
        </div>
        <div class="cover-meta">
          <div><small>指导教师</small><strong>惠勇</strong></div>
          <div><small>学院 / 班级</small><strong>计算机学院 · 软件工程A班</strong></div>
          <div><small>学期</small><strong>2026—2027 学年第 1 学期</strong></div>
        </div>
        <div class="cover-meta">
          <div><small>李瀛环</small><strong>2024030202070</strong></div>
          <div><small>范宸嘉</small><strong>2024030202025</strong></div>
          <div><small>刘敏煌</small><strong>2024030202088</strong></div>
        </div>
        <div class="cover-meta">
          <div><small>林安庆</small><strong>2024030202078</strong></div>
          <div><small>项目</small><strong>智约校园共享空间预约平台</strong></div>
          <div><small>GitHub</small><strong>dli894673-wq/campus-venue-reservation</strong></div>
        </div>
      </section>
      <p class="front-note"><strong>使用说明：</strong>本文件为最终 Word 报告的离线 HTML 版，可直接双击打开。点击“打印 / 导出 PDF”可用浏览器打印；第 7.4 节四页必须由本人手写反思并签名。页面按真实完成情况书写，云端部署、MySQL、对象存储和体验版非成员验收尚未完成，未用 Mock 或占位图冒充。</p>
      <div class="paper-body">
        __BODY__
        __REFLECTIONS__
      </div>
    </article>
    <footer class="report-footer">智约校园共享空间预约平台 · 第10086组 · HTML 自包含离线版 · 请勿将空白个人反思区视为已完成</footer>
  </main>
</div>
<a class="backtop no-print" href="#top" aria-label="返回顶部">↑</a>
<script>
// 目录点击后短暂标示位置，方便老师审查；不依赖任何外网或第三方库。
document.querySelectorAll('.toc a').forEach(function(link){
  link.addEventListener('click', function(){
    var target=document.querySelector(link.getAttribute('href'));
    if(!target) return;
    target.classList.remove('focus');
    setTimeout(function(){target.classList.add('focus');},250);
    setTimeout(function(){target.classList.remove('focus');},1600);
  });
});
</script>
</body>
</html>
"""


if __name__ == "__main__":
    build()
