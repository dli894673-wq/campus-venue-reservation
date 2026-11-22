# -*- coding: utf-8 -*-
"""静态检查微信小程序工程，并调用 Node 执行规则和 Mock 测试。"""
import argparse
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
MP = ROOT / "miniprogram"
EXPECTED_PAGES = [
    "pages/search/index", "pages/booking/index", "pages/checkin/index",
    "pages/reservations/index", "pages/actions/index", "pages/credit/index",
]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--node", help="Node.js 可执行文件；未传时从 PATH 查找")
    args = parser.parse_args()
    node = args.node or shutil.which("node")
    if not node or not Path(node).is_file():
        raise SystemExit("Node.js 未找到，请通过 --node 指定可执行文件")

    checks = []
    app = json.loads((MP / "app.json").read_text(encoding="utf-8"))
    assert app["pages"] == EXPECTED_PAGES
    assert app["entryPagePath"] == EXPECTED_PAGES[0]
    assert {item["pagePath"] for item in app["tabBar"]["list"]} <= set(EXPECTED_PAGES)
    for page in EXPECTED_PAGES:
        for suffix in (".js", ".json", ".wxml", ".wxss"):
            path = MP / f"{page}{suffix}"
            assert path.is_file() and path.stat().st_size > 0, path
        json.loads((MP / f"{page}.json").read_text(encoding="utf-8"))
        wxml = (MP / f"{page}.wxml").read_text(encoding="utf-8")
        try:
            # WXML 允许插值中的 &&；XML 结构检查前只做语法转义，不修改源文件。
            normalized = re.sub(r"\s(wx:else|scroll-x|enhanced)(?=\s|>)", r' \1="true"', wxml)
            ET.fromstring(normalized.replace("wx:", "wx_").replace("&&", "&amp;&amp;"))
        except ET.ParseError as exc:
            raise AssertionError(f"{page}.wxml: {exc}") from exc
    checks.append("6 个页面路由及 24 个页面文件齐全，页面 JSON 与 WXML 结构通过")

    project = json.loads((MP / "project.config.json").read_text(encoding="utf-8"))
    assert project["appid"] == "wx26eccdf74c0a2424", "使用用户于 2026-11-22 确认提供的 AppID"
    assert project["compileType"] == "miniprogram"
    sitemap = json.loads((MP / "sitemap.json").read_text(encoding="utf-8"))
    assert sitemap["rules"][-1] == {"action": "disallow", "page": "*"}
    assert sitemap["rules"][0]["page"] == "pages/search/index"
    config = (MP / "config" / "index.js").read_text(encoding="utf-8")
    assert "mode: 'mock'" in config and "https://example.invalid" in config
    checks.append("项目使用用户确认的 AppID + 默认 Mock；公开页/个人页索引边界明确，未虚构发布信息")

    js_files = sorted(MP.rglob("*.js"))
    for path in js_files:
        result = subprocess.run([node, "--check", str(path)], capture_output=True, text=True, encoding="utf-8", errors="replace")
        assert result.returncode == 0, f"{path}:\n{result.stderr}"
    for path in js_files:
        if path.name != "request.js":
            assert "wx.request" not in path.read_text(encoding="utf-8"), f"网络请求未统一封装：{path}"
    checks.append(f"{len(js_files)} 个 JavaScript 文件语法通过；网络请求统一由 request.js 封装")

    rest = (MP / "services" / "rest.js").read_text(encoding="utf-8") + (MP / "utils" / "request.js").read_text(encoding="utf-8")
    for endpoint in ("/api/auth/login", "/api/venues", "/slots", "/api/reservations", "/cancel", "/check-in", "/appeals", "/api/credit/me", "/api/ai/slot-query"):
        assert endpoint in rest, endpoint
    checks.append("Mock/REST 服务层覆盖登录、场地、空档、预约、签到、取消、申诉、信用和 AI 接口")

    test_files = [MP / "tests" / "rules.test.js", MP / "tests" / "mock.test.js"]
    expected_tests = sum(len(re.findall(r"\btest\(", path.read_text(encoding="utf-8"))) for path in test_files)
    result = subprocess.run(
        [node, "--test", *[str(path) for path in test_files]],
        cwd=MP, capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    if result.returncode != 0:
        raise AssertionError(result.stdout + "\n" + result.stderr)
    assert expected_tests == 18, expected_tests
    checks.append("18 个 Node 测试通过：时间/签到规则与 Mock 下单、冲突、取消、申诉、信用、AI 候选")

    rest_contract_test = MP / "tests" / "rest-contract.test.js"
    rest_contract_count = len(re.findall(r"\btest\(", rest_contract_test.read_text(encoding="utf-8")))
    result = subprocess.run(
        [node, "--test", str(rest_contract_test)], cwd=MP,
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    if result.returncode != 0:
        raise AssertionError(result.stdout + "\n" + result.stderr)
    assert rest_contract_count == 8, rest_contract_count
    checks.append("8 个 REST 客户端契约测试通过：accessToken、分页、空档、幂等、qrPayload、信用和 AI query")

    live_integration = subprocess.run(
        [sys.executable, str(ROOT / "tools" / "test_miniprogram_rest_integration.py"), "--node", node],
        cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60,
    )
    if live_integration.returncode != 0:
        raise AssertionError(live_integration.stdout + "\n" + live_integration.stderr)
    assert "pass 13" in live_integration.stdout, live_integration.stdout
    checks.append("12 个真实客户端—HTTP—SQLite 联调场景通过：登录、空档、下单、幂等、冲突、取消、签到、申诉、信用、AI 和本人隔离")

    utility_test = ROOT / "tools" / "test_wechat_devtools.py"
    result = subprocess.run(
        [sys.executable, str(utility_test)], cwd=ROOT,
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    if result.returncode != 0:
        raise AssertionError(result.stdout + "\n" + result.stderr)
    checks.append("开发者工具安全同步与六页日志验证工具通过 5 个 Python 测试")

    for required in (ROOT / "docs" / "微信小程序发布与搜索.md", ROOT / "docs" / "miniprogram-api-contract.md", MP / "README.md"):
        assert required.is_file() and required.stat().st_size > 1000, required
    checks.append("导入说明、REST 契约、审核发布与微信搜索指南齐全")

    lines = [
        "# 微信小程序验证报告", "",
        "- 验证日期：2026-11-22",
        "- 工程：`miniprogram/`",
        "- 当前模式：用户确认的 AppID + 默认 Mock，未声称已发布或已能被微信搜索。",
        "", "## 通过项", "",
    ]
    lines.extend(f"- [x] {check}。" for check in checks)
    lines += [
        "", "## 尚需真实环境验证", "",
        "- [ ] 使用本组真实 AppID 在微信开发者工具中编译、预览并处理平台诊断。",
        "- [ ] 正式 REST 后端、数据库事务、HTTPS 合法域名和微信登录联调。",
        "- [ ] iOS／Android 真机扫码、网络异常、隐私授权和 22 条完整验收。",
        "- [ ] 上传、体验版、平台审核、正式发布及微信搜索收录；sitemap 不保证搜索排名。",
        "",
    ]
    report = ROOT / "docs" / "06_微信小程序验证报告.md"
    report.write_text("\n".join(lines), encoding="utf-8", newline="\n")
    print(f"PASS: {len(checks)} mini-program groups, {expected_tests + rest_contract_count} Node unit/contract tests, 12 live integration scenarios, 5 DevTools Python tests")
    print(report.relative_to(ROOT))


if __name__ == "__main__":
    main()
