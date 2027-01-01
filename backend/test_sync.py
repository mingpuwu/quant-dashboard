"""离线验证全站同步。运行 python -m unittest discover -s backend -p test_sync.py"""

import json
import subprocess
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import app


class SyncTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.data = Path(tmp.name)
        self.calls = []
        self.files = {script: files for _, script, files in app.BASE_TASKS + app.DOMESTIC_TASKS + app.GLOBAL_TASKS}
        for key, value in (
            ("DATA_DIR", self.data),
            ("opend_reachable", lambda: True),
            ("sync_state", {"running": False, "last": None}),
            ("run_script", self.fake_script),
        ):
            mock = patch.object(app, key, value)
            mock.start()
            self.addCleanup(mock.stop)

    def fake_script(self, script, workdir):
        self.calls.append(script)
        for filename in self.files[script]:
            content = '{"asof":"2026-12-21"}' if filename.endswith(".json") else "time,close\n2026-12-21,1\n"
            (workdir / filename).write_text(content, encoding="utf-8")
        return 0, ""

    def test_all_tasks_once_in_dependency_order(self):
        self.assertEqual(app.perform_sync(), {})
        self.assertCountEqual(self.calls, self.files)
        self.assertLess(self.calls.index("fetch_sentiment.py"), self.calls.index(app.SMALLCAP_SCRIPT))
        self.assertLess(self.calls.index(app.SMALLCAP_SCRIPT), self.calls.index(app.FACTOR_SCRIPT))
        self.assertLess(self.calls.index("fetch_global_indices.py"), self.calls.index("fetch_bubble.py"))
        self.assertFalse((self.data / app.PORTFOLIO_JSON.name).exists())

    def test_failure_timeout_and_retry_are_isolated(self):
        old = self.data / app.SENTIMENT_JSON.name
        old.write_text('{"asof":"2026-12-18"}')

        def fetch(script, workdir):
            if script == "fetch_global_macro.py":
                raise subprocess.TimeoutExpired(script, 1)
            if script == "fetch_sentiment.py":
                (workdir / old.name).write_text("{")
                return 1, "bad data"
            if script == app.SMALLCAP_SCRIPT:
                self.assertEqual(json.loads((workdir / old.name).read_text())["asof"], "2026-12-18")
                self.assertFalse((self.data / app.KLINE_CSV.name).exists())
            if script == "fetch_style_flow.py" and script not in self.calls:
                self.calls.append(script)
                return 1, "connection reset"
            return self.fake_script(script, workdir)

        with patch.object(app, "run_script", fetch), patch.object(app.time, "sleep"):
            self.assertEqual(set(app.perform_sync()), {"市场情绪", "利率通胀"})
        self.assertEqual(self.calls.count("fetch_style_flow.py"), 2)
        self.assertEqual(json.loads(old.read_text())["asof"], "2026-12-18")
        self.assertTrue((self.data / app.FACTOR_JSON.name).exists())

    def test_opend_offline_does_not_block_other_sources(self):
        with patch.object(app, "opend_reachable", return_value=False):
            errors = app.perform_sync()
        self.assertEqual(set(errors), {"市场日线", "风格资金", "市场情绪", "国家队"})
        self.assertIn("fetch_global_indices.py", self.calls)
        self.assertIn(app.FACTOR_SCRIPT, self.calls)

    def test_missing_smallcap_output_keeps_previous_factor(self):
        old = self.data / app.FACTOR_JSON.name
        old.write_text("previous")

        def fetch(script, workdir):
            if script == app.SMALLCAP_SCRIPT:
                return 0, ""
            return self.fake_script(script, workdir)

        with patch.object(app, "run_script", fetch):
            self.assertEqual(set(app.perform_sync()), {"小盘异动", "因子体检"})
        self.assertNotIn(app.FACTOR_SCRIPT, self.calls)
        self.assertEqual(old.read_text(), "previous")

    def test_bubble_reports_missing_us_output_without_discarding_china(self):
        old = self.data / app.BUBBLE_US_JSON.name
        old.write_text('{"asof":"2026-12-18"}')

        def fetch(script, workdir):
            result = self.fake_script(script, workdir)
            if script == "fetch_bubble.py":
                (workdir / old.name).unlink()
            return result

        with patch.object(app, "run_script", fetch):
            self.assertEqual(set(app.perform_sync()), {"美股泡沫"})
        self.assertEqual(json.loads(old.read_text())["asof"], "2026-12-18")
        self.assertEqual(json.loads((self.data / app.BUBBLE_JSON.name).read_text())["asof"], "2026-12-21")

    def test_status_is_stable_until_next_completion(self):
        app.sync_worker("启动")
        first = app.sync_status()["last"]
        self.assertFalse(first["errors"])
        self.assertTrue(first["finished_at"])
        self.assertEqual(first, app.sync_status()["last"])
        app.sync_worker("手动")
        self.assertNotEqual(first["id"], app.sync_status()["last"]["id"])

    def test_manual_and_auto_share_job_and_release_after_error(self):
        release = threading.Event()

        def fail():
            release.wait(3)
            raise RuntimeError("test")

        with patch.object(app, "perform_sync", side_effect=fail) as run, patch.object(app.traceback, "print_exc"):
            try:
                self.assertTrue(app.start_sync("启动")["running"])
                self.assertTrue(app.sync_all()["running"])
                self.assertTrue(app.start_sync("定时")["running"])
                self.assertIsNone(app.sync_status()["last"])
            finally:
                release.set()
            deadline = time.monotonic() + 3
            while app.sync_status()["running"] and time.monotonic() < deadline:
                time.sleep(0.01)
            run.assert_called_once()
            self.assertFalse(app.sync_status()["running"])
            self.assertEqual(app.sync_status()["last"]["errors"], {"全站": "test"})
