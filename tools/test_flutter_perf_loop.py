import json
from datetime import timedelta
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools import flutter_perf_loop as loop
from tools.test_shipglows_flutter_audit import sample


class LoopTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.app = Path(tmp.name) / "pilot/app"
        (self.app / "lib").mkdir(parents=True)
        (self.app / "lib/main.dart").touch()
        (self.app / "pubspec.yaml").write_text("flutter:\n  sdk: flutter\n")
        self.path = Path(tmp.name) / "audit.json"
        self.session = dict(flutterDevice="windows", status="running", flutterMode="profile",
                            flutterEnvironment="dev", startedAtUtc="2026-12-19T12:10:48.4756769Z")
        self.registry = {"projects": [{"path": str(self.app), "sessions": [self.session]}]}
        self.revision = "abcdef01"
        self.slow = 1
        self.calls = []
        self.ready = True
        self.count = 3

    def capture(self, app, folder, hz, launch):
        self.calls.append(launch)
        for i in range(self.count):
            record = sample(project="pilot", device=loop.DEVICE, scenario="window-resize",
                            revision=self.revision, launch_id=launch, hz=hz,
                            measured_at=(loop.audit.utc_now() - timedelta(seconds=3-i)).isoformat(),
                            first_useful_ms=300, slow_frames=self.slow)
            (folder / f"{i}.json").write_text(json.dumps(record))

    def tick(self, manual=False, hz=100):
        with patch.object(loop.audit, "_git_revision", return_value=self.revision):
            return loop.run_project(self.app, self.path, self.registry, hz, manual,
                                    self.capture, lambda *_: self.ready)

    def row(self):
        return json.loads(self.path.read_text())["apps"][0]

    def test_profile_only_idempotent_and_manual(self):
        for key, wrong in (("flutterEnvironment","prd"), ("status","stopped"),
                           ("flutterDevice","android"), ("flutterMode","debug")):
            with patch.dict(self.session, {key: wrong}):
                self.assertEqual(self.tick(), "waiting")
        self.assertFalse(self.calls)
        self.assertEqual(self.tick(), "measured")
        self.assertEqual(self.calls, ["1797682248475676"])
        self.assertEqual(self.tick(), "current")
        self.assertEqual(self.tick(manual=True), "measured")
        self.assertEqual(self.row()["measurement"]["startup_pairs"], 1)

    def test_changed_revision_rejects_old_session_and_rescan_keeps_alert(self):
        self.tick()
        self.revision = "abcdef02"
        self.ready = False
        self.assertEqual(self.tick(), "rebuild")
        self.assertEqual(self.row()["status"], "stale")
        self.ready = True
        self.assertEqual(self.tick(manual=True), "rebuild")
        self.session["startedAtUtc"] = "2026-12-19T12:12:00Z"
        self.slow = 9
        self.tick()
        self.assertEqual(self.row()["regression"]["previous"], 1)
        self.assertEqual(self.row()["status"], "partial")
        with patch.object(loop.audit, "_git_revision", return_value=self.revision):
            snap, _ = loop.audit.build_snapshot(self.app, None)
            loop.audit.persist(snap, self.path)
        self.assertEqual(self.row()["regression"]["current"], 9)
        self.assertEqual(len(self.row()["history"]), 1)

    def test_three_distinct_launches_and_incomplete_batch(self):
        for i in range(3):
            self.session["startedAtUtc"] = f"2026-12-19T12:1{i}:00Z"
            self.assertEqual(self.tick(), "measured")
        self.assertEqual(self.row()["status"], "measured")
        old = self.path.read_bytes()
        self.count = 2
        self.assertEqual(self.tick(manual=True), "invalid")
        self.assertEqual(self.path.read_bytes(), old)
        self.count = 3
        self.tick(manual=True,hz=60)
        self.assertEqual(self.row()["measurement"]["startup_pairs"], 1)
