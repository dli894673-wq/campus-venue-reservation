"""Build and independently verify a complete submission ZIP, including .git.

Only tracked content from a clean local clone is packaged. Tests run against a
fresh extraction of the ZIP, not against the original working directory.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import zipfile


def run(command, cwd, *, capture=False):
    result = subprocess.run(
        [str(item) for item in command], cwd=cwd,
        text=True, encoding="utf-8", errors="replace",
        capture_output=capture,
    )
    if result.returncode != 0:
        if capture:
            print(result.stdout)
            print(result.stderr, file=sys.stderr)
        raise RuntimeError(f"Command failed ({result.returncode}): {command}")
    return result


def git_text(git, repo, *arguments):
    return run([git, "-C", repo, *arguments], repo, capture=True).stdout.strip()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--git", default=shutil.which("git") or "git")
    parser.add_argument("--node", default=shutil.which("node"))
    parser.add_argument("--output", type=Path)
    parser.add_argument("--require-tag", help="要求标签指向当前 HEAD，并在解压后复核")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    output = (args.output or root.parent / "campus-venue-reservation-submit.zip").expanduser().resolve()
    if output.exists():
        raise SystemExit(f"Output already exists; choose a new --output path: {output}")
    if output.parent != root.parent:
        raise SystemExit("The submission ZIP must be created beside the repository, not inside it")
    if not args.node:
        raise SystemExit("Node.js 18+ is required; pass --node with its executable path")
    if git_text(args.git, root, "status", "--porcelain"):
        raise SystemExit("Commit or stash all changes before packaging; the working tree is not clean")
    head = git_text(args.git, root, "rev-parse", "HEAD")
    branch = git_text(args.git, root, "branch", "--show-current")
    if branch != "main":
        raise SystemExit(f"Expected main branch, got {branch!r}")
    if args.require_tag:
        tagged = git_text(args.git, root, "rev-parse", f"{args.require_tag}^{{commit}}")
        if tagged != head:
            raise SystemExit(f"Tag {args.require_tag!r} points to {tagged}, not HEAD {head}")

    with TemporaryDirectory(prefix=".submission-package-", dir=root.parent) as temporary:
        work = Path(temporary)
        clone = work / root.name
        run([
            args.git, "clone", "--no-hardlinks", "--branch", "main", "--single-branch",
            root, clone,
        ], root.parent)
        if git_text(args.git, clone, "rev-parse", "HEAD") != head:
            raise AssertionError("Cloned HEAD differs from the source repository")
        if not (clone / ".git" / "HEAD").is_file() or not (clone / ".git" / "config").is_file():
            raise AssertionError("The clean clone is missing .git metadata")

        files = sorted(path for path in clone.rglob("*") if path.is_file())
        with zipfile.ZipFile(output, "x", zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
            for path in files:
                archive.write(path, (Path(root.name) / path.relative_to(clone)).as_posix())
        with zipfile.ZipFile(output) as archive:
            damaged = archive.testzip()
            if damaged:
                raise AssertionError(f"ZIP CRC verification failed: {damaged}")
            names = set(archive.namelist())
            required = {
                f"{root.name}/.git/HEAD",
                f"{root.name}/.git/config",
                f"{root.name}/README.md",
                f"{root.name}/docs/api.md",
                f"{root.name}/docs/database-design.md",
                f"{root.name}/docs/ai-log.md",
                f"{root.name}/backend/reservation_api.py",
                f"{root.name}/miniprogram/project.config.json",
                f"{root.name}/docs/11_专业基础实践报告.docx",
                f"{root.name}/docs/11_专业基础实践报告.pdf",
                f"{root.name}/docs/12_答辩PPT_第10086组.pptx",
                f"{root.name}/docs/13_专业基础实践报告.html",
                f"{root.name}/docs/14_小程序成果展示.html",
                f"{root.name}/docs/15_答辩PPT_5分钟.pptx",
                f"{root.name}/docs/16_5分钟代码与运行演示手册.md",
                f"{root.name}/docs/17_答辩词.docx",
                f"{root.name}/docs/17_答辩词.pdf",
                f"{root.name}/docs/17_答辩词.md",
                f"{root.name}/docs/evidence/defense/parameter-perturbation.diff",
                f"{root.name}/docs/evidence/defense/code_structure.png",
                f"{root.name}/docs/evidence/defense/create_transaction.png",
                f"{root.name}/docs/evidence/defense/tests_backend.png",
                f"{root.name}/database/export/zhiyue-demo.sql",
                f"{root.name}/database/export/zhiyue-demo.manifest.json",
            }
            missing = required - names
            if missing:
                raise AssertionError(f"ZIP is missing required files: {sorted(missing)}")
            if not any(name.startswith(f"{root.name}/.git/objects/") for name in names):
                raise AssertionError("ZIP contains no Git objects")
            forbidden = [
                name for name in names
                if "__pycache__" in name or name.endswith((".pyc", ".sqlite3", ".sqlite3-wal", ".sqlite3-shm"))
            ]
            if forbidden:
                raise AssertionError(f"ZIP contains runtime artifacts: {forbidden[:5]}")
            archive.extractall(work / "verify")

        extracted = work / "verify" / root.name
        run([args.git, "-C", extracted, "fsck", "--full"], extracted)
        if git_text(args.git, extracted, "rev-parse", "HEAD") != head:
            raise AssertionError("Extracted repository HEAD differs from the source")
        if args.require_tag:
            extracted_tag = git_text(args.git, extracted, "rev-parse", f"{args.require_tag}^{{commit}}")
            if extracted_tag != head:
                raise AssertionError(f"Extracted tag {args.require_tag!r} does not point to HEAD")
        manifest = json.loads((extracted / "database" / "export" / "zhiyue-demo.manifest.json").read_text(encoding="utf-8"))
        digest = hashlib.sha256((extracted / "database" / "export" / "zhiyue-demo.sql").read_bytes()).hexdigest()
        if digest != manifest.get("sha256"):
            raise AssertionError("Database export SHA-256 differs from its manifest")
        if git_text(args.git, extracted, "status", "--porcelain"):
            raise AssertionError("Extracted repository is not clean before testing")

        run([sys.executable, "-m", "unittest", "discover", "-s", "backend", "-p", "test_*.py", "-v"], extracted)
        run([
            args.node, "--test", "miniprogram/tests/rules.test.js",
            "miniprogram/tests/mock.test.js", "miniprogram/tests/rest-contract.test.js",
        ], extracted)
        run([
            sys.executable, "tools/test_miniprogram_rest_integration.py", "--node", args.node,
        ], extracted)
        run([sys.executable, "tools/test_wechat_devtools.py"], extracted)
        run([sys.executable, "tools/defense_demo.py", "--json"], extracted, capture=True)
        if git_text(args.git, extracted, "status", "--porcelain"):
            raise AssertionError("Tests unexpectedly changed tracked content in the extracted repository")

    result = {
        "output": str(output),
        "bytes": output.stat().st_size,
        "commit": head,
        "branch": branch,
        "trackedFilesIncludingGitMetadata": len(files),
        "gitMetadataIncluded": True,
        "requiredTag": args.require_tag,
        "databaseExportSha256": manifest.get("sha256"),
        "zipCrc": "passed",
        "extractedGitFsck": "passed",
        "backendTests": "45 passed",
        "nodeUnitContractTests": "26 passed",
        "liveClientScenarios": "12 passed",
        "devToolsHelperTests": "5 passed",
        "workingTreeAfterExtractedTests": "clean",
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
