# -*- coding: utf-8 -*-
import json
from pathlib import Path
import tempfile
import unittest

import wechat_devtools as devtools


class SyncTests(unittest.TestCase):
    def test_sync_preserves_appid_backup_and_marker(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            target = root / "target"
            target.mkdir()
            (target / "project.config.json").write_text(
                json.dumps({"appid": "wx-template-not-for-release", "libVersion": "trial"}),
                encoding="utf-8",
            )
            (target / "keep.txt").write_text("template marker", encoding="utf-8")
            result = devtools.sync_project(target, root / "backup")
            self.assertTrue(Path(result["backup"]).is_dir())
            self.assertEqual((target / "keep.txt").read_text(encoding="utf-8"), "template marker")
            project = json.loads((target / "project.config.json").read_text(encoding="utf-8"))
            self.assertEqual(project["appid"], "wx-template-not-for-release")
            self.assertEqual(project["libVersion"], "trial")
            self.assertEqual(devtools.check_project(target), [])

            (target / "app.json").write_text("{}", encoding="utf-8")
            self.assertIn("app.json", devtools.check_project(target))
            devtools.sync_project(target, root / "backup-2")
            self.assertEqual(devtools.check_project(target), [])

    def test_sync_rejects_repository_target(self):
        with self.assertRaises(ValueError):
            devtools.sync_project(devtools.ROOT, devtools.ROOT.parent / "forbidden-backup")


class LogTests(unittest.TestCase):
    def _write_log(self, root, pages, extra=""):
        path = root / "devtools.log"
        lines = [
            f"[2026-11-22 13:53:{17 + index:02d}.000+08:00] backend stdout: "
            f"appservice load, component {{ comps: [ '{page}' ] }}"
            for index, page in enumerate(pages)
        ]
        if extra:
            lines.append("[2026-11-22 13:53:59.000+08:00] " + extra)
        path.write_text("\n".join(lines), encoding="utf-8")
        return path

    def test_log_requires_and_finds_all_six_pages(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = self._write_log(Path(temporary), devtools.PAGES)
            result = devtools.verify_log(path, "2026-11-22T13:53:00+08:00")
            self.assertEqual(result["status"], "passed")
            self.assertEqual(len(result["pages"]), 6)
            self.assertEqual(result["projectErrors"], 0)

    def test_log_rejects_missing_page(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = self._write_log(Path(temporary), devtools.PAGES[:-1])
            with self.assertRaisesRegex(ValueError, "missingPages"):
                devtools.verify_log(path, "2026-11-22T13:53:00+08:00")

    def test_log_rejects_project_error(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = self._write_log(Path(temporary), devtools.PAGES, "ReferenceError: demo is not defined")
            with self.assertRaisesRegex(ValueError, "ReferenceError"):
                devtools.verify_log(path, "2026-11-22T13:53:00+08:00")


if __name__ == "__main__":
    unittest.main()
