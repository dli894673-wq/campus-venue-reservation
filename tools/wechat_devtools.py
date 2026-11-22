# -*- coding: utf-8 -*-
"""安全同步小程序到开发者工具项目，并核验六页官方加载日志。"""
import argparse
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import re
import shutil
import sys

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "miniprogram"
RUNTIME_FILES = ("app.js", "app.json", "app.wxss", "sitemap.json")
RUNTIME_DIRS = ("config", "pages", "services", "utils")
PAGES = (
    "pages/booking/index",
    "pages/checkin/index",
    "pages/reservations/index",
    "pages/actions/index",
    "pages/credit/index",
    "pages/search/index",
)
SHANGHAI = timezone(timedelta(hours=8))
LOG_TIME = re.compile(r"^\[(?P<time>\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})(?:\.\d+)?(?:\+08:00)?\]")
PROJECT_ERROR = re.compile(r"SyntaxError|ReferenceError|TypeError|WXML.*(?:error|fail)|compile.*(?:fail|error)", re.I)


def _json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def _resolved(path):
    return Path(path).expanduser().resolve()


def _validate_target(target):
    target = _resolved(target)
    if not target.is_dir() or not (target / "project.config.json").is_file():
        raise ValueError(f"不是有效的开发者工具项目目录：{target}")
    if target == ROOT or target in ROOT.parents or ROOT in target.parents:
        raise ValueError("目标必须位于仓库之外，且不得是仓库父目录")
    return target


def sync_project(target_path, backup_path=None):
    """备份后复制白名单运行文件；不删除目标中的任何模板文件。"""
    target = _validate_target(target_path)
    old_project = _json(target / "project.config.json")
    appid = old_project.get("appid")
    if not isinstance(appid, str) or not appid.strip():
        raise ValueError("目标 project.config.json 缺少 appid")
    if backup_path is None:
        stamp = datetime.now(SHANGHAI).strftime("%Y%m%d-%H%M%S-%f")
        backup = target.with_name(f"{target.name}.zhiyue-backup-{stamp}")
    else:
        backup = _resolved(backup_path)
    if backup == target or target in backup.parents:
        raise ValueError("备份目录必须位于目标项目之外")
    if backup.exists():
        raise ValueError(f"备份目录已存在，拒绝覆盖：{backup}")
    shutil.copytree(target, backup)

    for name in RUNTIME_FILES:
        shutil.copy2(SOURCE / name, target / name)
    for name in RUNTIME_DIRS:
        shutil.copytree(SOURCE / name, target / name, dirs_exist_ok=True)

    project = _json(SOURCE / "project.config.json")
    project["appid"] = appid
    project["description"] = "智约本地测试副本；AppID 保留自目标模板，归属与发布权限须另行核实"
    if old_project.get("libVersion"):
        project["libVersion"] = old_project["libVersion"]
    ignored = {(item.get("type"), item.get("value")) for item in project.setdefault("packOptions", {}).setdefault("ignore", [])}
    for kind, value in (
        ("folder", "miniprogram"), ("folder", "typings"),
        ("file", "package.json"), ("file", "tsconfig.json"),
    ):
        if (kind, value) not in ignored:
            project["packOptions"]["ignore"].append({"type": kind, "value": value})
    (target / "project.config.json").write_text(
        json.dumps(project, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    mismatches = check_project(target)
    if mismatches:
        raise RuntimeError(f"同步后校验失败：{mismatches}")
    return {"status": "synchronized", "target": str(target), "backup": str(backup), "appidPreserved": True}


def check_project(target_path):
    """返回与仓库不一致的运行文件相对路径；不修改任何文件。"""
    target = _validate_target(target_path)
    mismatches = []
    files = [SOURCE / name for name in RUNTIME_FILES]
    for name in RUNTIME_DIRS:
        files.extend(path for path in (SOURCE / name).rglob("*") if path.is_file())
    for source in files:
        relative = source.relative_to(SOURCE)
        destination = target / relative
        if not destination.is_file() or source.read_bytes() != destination.read_bytes():
            mismatches.append(relative.as_posix())
    return mismatches


def verify_log(log_path, since_text):
    """要求六页均在 since 之后启动，并拒绝相同时段的项目编译/运行错误。"""
    path = _resolved(log_path)
    if not path.is_file():
        raise ValueError(f"日志不存在：{path}")
    since = datetime.fromisoformat(since_text.replace("Z", "+00:00"))
    if since.tzinfo is None:
        since = since.replace(tzinfo=SHANGHAI)
    found = {}
    errors = []
    current_time = None
    for line_number, line in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
        match = LOG_TIME.match(line)
        if match:
            current_time = datetime.strptime(match.group("time"), "%Y-%m-%d %H:%M:%S").replace(tzinfo=SHANGHAI)
        if current_time is None or current_time < since:
            continue
        for page in PAGES:
            if f"appservice load, component {{ comps: [ '{page}' ] }}" in line:
                found.setdefault(page, {"line": line_number, "time": current_time.isoformat()})
        if PROJECT_ERROR.search(line):
            errors.append({"line": line_number, "text": line.strip()})
    missing = [page for page in PAGES if page not in found]
    if missing or errors:
        raise ValueError(json.dumps({"missingPages": missing, "errors": errors}, ensure_ascii=False))
    return {"status": "passed", "since": since.isoformat(), "pages": found, "projectErrors": 0}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    sync = commands.add_parser("sync", help="备份并同步到指定开发者工具项目")
    sync.add_argument("--target", required=True)
    sync.add_argument("--backup")
    check = commands.add_parser("check", help="只检查目标与仓库运行文件是否一致")
    check.add_argument("--target", required=True)
    log = commands.add_parser("verify-log", help="验证指定时间后的六页 AppService 加载记录")
    log.add_argument("--log", required=True)
    log.add_argument("--since", required=True, help="ISO 8601；不带偏移时按 Asia/Shanghai")
    args = parser.parse_args(argv)
    try:
        if args.command == "sync":
            result = sync_project(args.target, args.backup)
        elif args.command == "check":
            mismatches = check_project(args.target)
            if mismatches:
                raise ValueError(json.dumps({"mismatches": mismatches}, ensure_ascii=False))
            result = {"status": "matched", "target": str(_resolved(args.target)), "mismatches": []}
        else:
            result = verify_log(args.log, args.since)
    except (ValueError, RuntimeError, OSError, json.JSONDecodeError) as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
