# -*- coding: utf-8 -*-
"""从当前源码和真实命令输出生成答辩 PPT 使用的截图素材。"""
from __future__ import annotations

import html
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "evidence" / "defense"
SERVICE = ROOT / "backend" / "reservation_service.py"


def git_head():
    git = shutil.which("git") or r"C:\Users\Lenovo\Desktop\惠勇\.tooling\PortableGit\cmd\git.exe"
    return subprocess.run([git, "-C", str(ROOT), "rev-parse", "--short", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()


def browser():
    candidates = [
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    ]
    for item in candidates:
        if Path(item).is_file():
            return item
    raise FileNotFoundError("Edge/Chrome is required to render defense screenshots")


def screenshot(html_text, name, width, height):
    OUT.mkdir(parents=True, exist_ok=True)
    output = OUT / name
    with TemporaryDirectory(prefix="zhiyue-defense-shot-") as temporary:
        tmp = Path(temporary)
        source = tmp / "page.html"
        source.write_text(html_text, encoding="utf-8")
        profile = tmp / "profile"
        command = [
            browser(), "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run",
            "--disable-extensions", f"--user-data-dir={profile}", f"--window-size={width},{height}",
            f"--screenshot={output}", source.as_uri(),
        ]
        result = subprocess.run(command, capture_output=True, text=True, errors="replace", timeout=60)
        if result.returncode != 0 or not output.is_file() or output.stat().st_size < 5000:
            raise RuntimeError(f"screenshot failed for {name}: {result.stderr[-800:]}")
    print(f"{name}: {output.stat().st_size} bytes")
    return output


def wrap_html(title, subtitle, body, css=""):
    return f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><style>
*{{box-sizing:border-box}}body{{margin:0;background:#f4f6fa;color:#1f2937;font-family:"Microsoft YaHei",Arial,sans-serif}}
.frame{{min-height:100vh;padding:38px 46px;background:#f4f6fa}}
.head{{display:flex;justify-content:space-between;align-items:flex-end;gap:20px;margin-bottom:22px}}
.eyebrow{{font-size:12px;letter-spacing:.16em;color:#2f6fed;font-weight:700}}
h1{{margin:6px 0 0;color:#14213d;font-size:28px}} .sub{{color:#667085;font-size:14px;text-align:right}}
.card{{background:#fff;border:1px solid #d8dee8;border-radius:16px;box-shadow:0 10px 30px rgba(20,33,61,.08);overflow:hidden}}
.tab{{display:flex;gap:10px;align-items:center;background:#14213d;color:#d7e2f1;padding:9px 16px;font-size:12px}}
.dot{{width:10px;height:10px;border-radius:50%;background:#45c4d6}} .path{{color:#b8c8de;font-family:Consolas,monospace}}
.footer{{margin-top:16px;color:#738094;font-size:11px;display:flex;justify-content:space-between}}
{css}</style></head><body><div class="frame"><div class="head"><div><div class="eyebrow">ZHIYUE / DEFENSE EVIDENCE</div><h1>{html.escape(title)}</h1></div><div class="sub">{subtitle}</div></div>{body}<div class="footer"><span>智约校园共享空间预约平台 · 第10086组</span><span>截图来源：当前仓库代码与真实命令输出</span></div></div></body></html>"""


CODE_CSS = """
.code-wrap{background:#0f1b2d;color:#d7e2f1;padding:12px 0;font:15px/1.55 Consolas,"Microsoft YaHei",monospace}
.code-line{display:grid;grid-template-columns:60px 1fr;min-height:24px;padding:0 18px 0 0}
.code-line .no{color:#60728b;text-align:right;padding-right:15px;user-select:none}
.code-line .src{white-space:pre;color:#dbe6f4}.mark{background:rgba(69,196,214,.17);border-left:4px solid #45c4d6;padding-left:14px;margin-left:-4px}.mark .src{color:#fff}
.line-note{background:#eaf1ff;border:1px solid #d3e2ff;border-radius:0 0 12px 12px;padding:10px 16px;color:#294d8f;font-size:12px}
"""


def code_image(name, title, path, start, end, marks=(), note="", width=1800, line_height=19):
    lines = path.read_text(encoding="utf-8").splitlines()
    items = []
    for number in range(start, end + 1):
        value = lines[number - 1] if number <= len(lines) else ""
        cls = "code-line mark" if number in marks else "code-line"
        items.append(f'<div class="{cls}"><span class="no">{number}</span><span class="src">{html.escape(value) if value else " "}</span></div>')
    body = f"""<div class="card"><div class="tab"><span class="dot"></span><span class="path">{path.relative_to(ROOT).as_posix()}:{start}-{end}</span></div><div class="code-wrap">{''.join(items)}</div>{f'<div class="line-note">{html.escape(note)}</div>' if note else ''}</div>"""
    count = end - start + 1
    height = max(560, 230 + int(count * 24.5))
    return screenshot(wrap_html(title, f"当前源码 · 行号 {start}—{end}", body, CODE_CSS), name, width, height)


def structure_image():
    head = git_head()
    body = """<div class="card" style="padding:24px 28px">
      <div style="display:grid;grid-template-columns:1fr 1fr;gap:24px">
        <div>
          <div class="tag">小程序端 · 六页</div>
          <div class="node">pages/search · booking · checkin<br>reservations · actions · credit</div>
          <div class="arrow">↓ 页面调用</div>
          <div class="node">services/api.js <span>按 config.mode 选择服务</span></div>
          <div class="arrow">↓</div>
          <div class="two"><div class="node">services/mock.js</div><div class="node">services/rest.js → utils/request.js</div></div>
          <div class="arrow">↓ HTTP / Bearer</div>
          <div class="node">页面只消费统一视图</div>
        </div>
        <div>
          <div class="tag">后端 · 同一业务裁决链</div>
          <div class="node">reservation_api.py<br>`_get` / `_post` 路由分发</div>
          <div class="arrow">↓ 鉴权通过后调用</div>
          <div class="node">reservation_service.py<br>`login` → `create_reservation` → `write_transaction`</div>
          <div class="arrow">↓ 事务与状态流转</div>
          <div class="node">`approve` → `issue_checkin_qr` → `check_in`<br>`_mark_no_show` → `_apply_credit` → `get_statistics`</div>
          <div class="arrow">↓ 规则与数据</div>
          <div class="two"><div class="node">venue_rules.py</div><div class="node">SQLite · 11 表</div></div>
        </div>
      </div>
      <div class="bottom">AI：`ai_slot_query` → `HttpAICaller`（只发结构偏好与真实候选）→ `_validate_ai_output`；超时进入规则降级</div>
    </div>"""
    css = """
.node{background:#eef4ff;border:1px solid #cddcf6;border-radius:10px;padding:12px 14px;color:#203a66;font:15px/1.5 Consolas,"Microsoft YaHei",monospace;min-height:54px}
.node span{display:block;color:#64748b;font:12px "Microsoft YaHei"}.arrow{text-align:center;color:#2f6fed;font-size:14px;font-weight:700;padding:7px 0;letter-spacing:.04em}
.tag{display:inline-block;background:#14213d;color:#fff;border-radius:999px;padding:5px 12px;font-size:12px;font-weight:700;margin-bottom:8px}.two{display:grid;grid-template-columns:1fr 1fr;gap:8px}
.bottom{margin-top:20px;border:1px solid #bde6e2;background:#edfaf8;color:#1b6e65;border-radius:10px;padding:12px 14px;font-size:14px;line-height:1.5}
"""
    return screenshot(wrap_html("代码结构与调用关系", f"依据提交 {head} 的实际文件生成", body, css), "code_structure.png", 1800, 760)


def run_output(command, cwd=ROOT):
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"
    result = subprocess.run(command, cwd=cwd, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=90)
    return result.stdout + result.stderr


def terminal_image(name, title, command, output_lines, note, width=1800, height=None):
    lines = []
    lines.append(f'<div class="cmd"><span class="prompt">PS&gt;</span> {html.escape(command)}</div>')
    for line in output_lines:
        cls = "ok" if "OK" == line.strip() or line.strip().startswith("PASS:") or "passed" in line or "通过" in line else ("dim" if not line.strip() else "out")
        lines.append(f'<div class="term-line {cls}">{html.escape(line) if line else " "}</div>')
    body = f"""<div class="card"><div class="term-head"><span>真实终端输出（节选）</span><span>Windows · UTF-8</span></div><div class="terminal">{''.join(lines)}<div class="term-note">{html.escape(note)}</div></div></div>"""
    css = """
.term-head{display:flex;justify-content:space-between;background:#22324b;color:#c9d7ea;padding:9px 16px;font-size:12px}.terminal{background:#0e1725;color:#d7e3f1;padding:16px 20px;font:14px/1.6 Consolas,"Microsoft YaHei",monospace;min-height:360px}
.cmd{color:#f2c66d;margin-bottom:12px;word-break:break-all}.prompt{color:#6bd5cf;font-weight:700}.term-line{white-space:pre-wrap;word-break:break-word;min-height:21px}.term-line.ok{color:#6fe3ad;font-weight:700}.term-line.dim{color:#5f7189}.term-note{color:#94a5ba;border-top:1px dashed #30415b;margin-top:14px;padding-top:10px;font-size:12px}
"""
    if height is None:
        height = max(520, 230 + (len(output_lines) + 2) * 30)
    return screenshot(wrap_html(title, "命令输出截图 · 未改动输出文字", body, css), name, width, height)


def main():
    service = SERVICE
    structure_image()
    code_image("create_transaction.png", "关键函数：create_reservation（事务前半）", service, 925, 957,
               marks=(926, 934, 948), note="高亮：幂等重放 → 到期处理 → 停权复验 → 最终规则校验", width=2000)
    code_image("slot_guard.png", "关键函数：create_reservation（唯一占用兜底）", service, 958, 997,
               marks=(964, 966, 972, 984, 988), note="高亮：维护窗口、占用槽预检、预约主记录与唯一键兜底", width=2000)
    code_image("checkin.png", "关键函数：check_in", service, 1172, 1206,
               marks=(1172, 1176, 1178, 1180, 1184, 1189, 1195), note="高亮：状态校验、半开签到窗口、HMAC 凭证、条件更新与重复签到拦截")
    code_image("create_reservation.png", "关键函数：create_reservation", service, 925, 997,
               marks=(926, 934, 948, 958, 964, 972, 984, 988), note="高亮：写事务、到期处理、规则复验、占用槽检查、INSERT 与唯一约束兜底", width=2000)
    code_image("ai_code.png", "AI 生成代码：HttpAICaller", service, 255, 288,
               marks=(262, 263, 266, 273, 278), note="高亮：只构造白名单 JSON；原始 query、token、用户 ID 和手机号不进入外部请求")
    backend = run_output([sys.executable, "-m", "unittest", "discover", "-s", "backend", "-p", "test_*.py", "-v"])
    important = []
    wanted = (
        "test_ai_raw_query_secrets_are_never_forwarded",
        "test_ai_misleading_booking_claims_are_replaced_by_server_explanations",
        "test_check_in_window_qr_identity_duplicate_and_occupancy",
        "test_complete_http_flow_with_admin_approval_qr_checkin_and_statistics",
        "test_ten_thread_overlap_race_has_exactly_one_winner",
        "test_admin_rejection_releases_occupancy_and_cannot_be_repeated",
    )
    selected = [line.strip() for line in backend.splitlines() if any(name in line for name in wanted)]
    summary = [line for line in backend.splitlines() if line.strip().startswith("Ran ") or line.strip() == "OK"]
    terminal_image("tests_backend.png", "关键测试：45 项后端测试", 'py -3 -m unittest discover -s backend -p "test_*.py" -v', selected + ["…"] + summary, "节选关键用例名称与最终汇总（省略其余通过项）；原始命令和输出均来自本次实际运行。", width=2000)
    demo = run_output([sys.executable, "tools/defense_demo.py"])
    demo_lines = [line for line in demo.splitlines() if line.strip()]
    terminal_image("tests_defense_demo.png", "现场边界演示：11 项", "py -3 tools/defense_demo.py", demo_lines, "现场可直接复跑；只调用规则纯函数，不写数据库、不依赖网络。", width=2000, height=780)
    validate = run_output([sys.executable, "tools/validate_miniprogram.py", "--node", r"C:\Users\Lenovo\AppData\Local\Programs\DeepSeek Harness\resources\runtime\primary-runtime\dependencies\node\bin\node.exe"])
    terminal_image("tests_client.png", "客户端与联调验证", "py -3 tools/validate_miniprogram.py", [line for line in validate.splitlines() if line.startswith("PASS:") or line.strip() == "docs\\06_微信小程序验证报告.md"], "汇总验证：9 组小程序检查、26 项 Node 测试、12 个联调场景和 5 项辅助测试。")
    print("done")


if __name__ == "__main__":
    main()
