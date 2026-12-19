import json
from datetime import datetime, timezone
from pathlib import Path
import tempfile
import unittest
from tools import shipglows_flutter_audit as audit


NOW = datetime(2026, 12, 19, 12, tzinfo=timezone.utc)


def sample(**changes):
    value = {
        "schema": audit.SAMPLE_SCHEMA, "mode": "profile", "platform": "windows", "device": "desktop",
        "scenario": "resize", "hz": 60, "measured_at": "2026-12-19T11:00:00Z", "launch_id": "launch-a",
        "first_frame_ms": 100, "first_useful_ms": None, "frames": 100, "slow_frames": 2,
        "build_p95_ms": 1.0, "raster_p95_ms": 2.0, "span_p95_ms": 3.0, "duration_ms": 5000,
        "project": "sample-app", "revision": "abcdef0123456789",
    }
    value.update(changes)
    return value


class FlutterAuditTests(unittest.TestCase):
    def test_strict_validation_rejects_bad_schema_future_and_negative_metric(self):
        with self.assertRaises(audit.AuditError):
            audit.validate_sample({"schema": "wrong"}, NOW)
        with self.assertRaises(audit.AuditError):
            audit.validate_sample(sample(measured_at="2027-01-01T00:00:00Z"), NOW)
        with self.assertRaises(audit.AuditError):
            audit.validate_sample(sample(build_p95_ms=-1), NOW)

    def test_aggregation_requires_one_context_revision_and_separate_launches(self):
        three = [sample(launch_id=f"launch-{i}", first_frame_ms=x, slow_frames=i) for i, x in enumerate((90, 100, 130))]
        measured = audit.aggregate(three, None, NOW)
        self.assertEqual(measured["runs"], 3)
        self.assertEqual(measured["launches"], 3)
        self.assertEqual(measured["first_frame_ms"], 100)
        self.assertEqual(measured["slow_percent"], 1.0)
        self.assertIsNone(audit.aggregate(three + [sample(revision="fedcba9876543210")], None, NOW))
        self.assertIsNone(audit.aggregate(three + [sample(scenario="scroll")], None, NOW))
        self.assertIsNone(audit.aggregate(three, "fedcba9876543210", NOW))

    def test_duplicate_samples_do_not_inflate_run_or_launch_count(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            for name in ("a.json", "b.json"):
                (folder / name).write_text(json.dumps(sample()), encoding="utf-8")
            records, errors = audit.collect_samples(folder, NOW)
            self.assertFalse(errors)
            self.assertEqual(len(records["sample-app"]), 1)

    def test_repeated_gestures_do_not_multiply_startup_measurements(self):
        records = [sample(measured_at=f"2026-12-19T11:0{i}:00Z", first_useful_ms=120) for i in range(3)]
        records.append(sample(launch_id="second", first_frame_ms=200))
        result = audit.aggregate(records, records[0]["revision"], NOW)
        self.assertEqual(result["first_frame_ms"], 150)
        self.assertEqual(result["startup_pairs"], 1)
        self.assertEqual(result["runs"], 4)

    def test_separate_startup_capture_cannot_change_resize_statistics(self):
        gesture = sample(first_frame_ms=None)
        start = sample(launch_id="other", slow_frames=99, first_frame_ms=500)
        current = audit.aggregate([gesture], gesture["revision"], NOW, [start])
        self.assertEqual(current["first_frame_ms"], 500)
        self.assertEqual(current["runs"], 1)
        self.assertEqual(current["slow_percent"], 2)
        self.assertIsNone(audit.aggregate([gesture], gesture["revision"], NOW, [sample(device="new")]))

    def test_debug_missing_and_invalid_measurements(self):
        for changes in (dict(mode="debug"), dict(hz=None), dict(raster_p95_ms=float("nan"))):
            with self.assertRaises(audit.AuditError):
                audit.validate_sample(sample(**changes), NOW)

    def test_stale_is_rejected(self):
        with self.assertRaisesRegex(audit.AuditError, "stale"):
            audit.validate_sample(sample(measured_at="2026-11-01T00:00:00Z"), NOW)

    def test_discovery_only_finds_real_app_layout_and_ignores_demos(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for rel in ("real/app", "package/example/app", "demos/showcase/app"):
                app = root / rel
                (app / "lib").mkdir(parents=True)
                (app / "pubspec.yaml").write_text("dependencies:\n  flutter:\n    sdk: flutter\n", encoding="utf-8")
                (app / "lib/main.dart").touch()
            found = audit.discover_apps(root)
            self.assertEqual([p.relative_to(root).as_posix() for p in found], ["real/app"])

    def test_single_app_update_preserves_other_apps(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "history.json"
            prior = {"project": "other", "status": "unmeasured"}
            audit.persist({"schema": audit.AUDIT_SCHEMA, "apps": [prior]}, path)
            audit.persist({"schema": audit.AUDIT_SCHEMA, "apps": [{"project": "current"}]},
                          path, partial_scan=True)
            saved = next(x for x in json.loads(path.read_text())["apps"] if x["project"] == "other")
            self.assertEqual({k: saved[k] for k in prior}, prior)
            self.assertIn("history", saved)
            self.assertIsNone(saved["regression"])

    def test_inventory_removes_missing_apps_and_rejects_corrupt_history(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "history.json"
            prior_measurement = {"revision": "abcdef0", "runs": 3}
            path.write_text(json.dumps({"schema": audit.AUDIT_SCHEMA, "apps": [
                {"project": "other"}, {"project": "current", "measurement": prior_measurement, "status": "measured"}
            ]}), encoding="utf-8")
            audit.persist({"schema": audit.AUDIT_SCHEMA, "apps": [{"project": "current"}]}, path)
            saved = json.loads(path.read_text())["apps"]
            self.assertEqual({x["project"] for x in saved}, {"current"})
            self.assertEqual(next(x for x in saved if x["project"] == "current")["measurement"], prior_measurement)
            path.write_text("{broken", encoding="utf-8")
            with self.assertRaises(audit.AuditError):
                audit.persist({"schema": audit.AUDIT_SCHEMA, "apps": []}, path)

    def test_persist_keeps_bounded_deduplicated_history_and_detects_priority_regression(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "history.json"
            baseline = {"revision": "abcdef0", "measured_at": "2026-12-18T10:00:00Z", "runs": 3,
                        "startup_pairs": 3, "platform": "windows", "device": "desktop", "scenario": "resize",
                        "duration_ms": 5000, "hz": 60, "slow_percent": 1, "build_p95_ms": 10,
                        "raster_p95_ms": 20, "first_useful_ms": 400}
            current = {**baseline, "revision": "abcdef1", "measured_at": "2026-12-19T10:00:00Z",
                       "slow_percent": 7, "build_p95_ms": 30}
            audit.persist({"schema": audit.AUDIT_SCHEMA, "apps": [{"project": "app", "measurement": baseline, "status": "measured"}]}, path)
            audit.persist({"schema": audit.AUDIT_SCHEMA, "apps": [{"project": "app", "measurement": current, "status": "measured"}]}, path)
            saved = json.loads(path.read_text(encoding="utf-8"))["apps"][0]
            self.assertEqual(saved["history"], [baseline])
            self.assertEqual(saved["regression"], {"metric": "slow_percent", "previous": 1, "current": 7,
                                                     "baseline_revision": "abcdef0"})

    def test_regression_requires_comparable_context_and_minimum_runs(self):
        baseline = {"revision": "abcdef0", "measured_at": "2026-12-18T10:00:00Z", "runs": 3,
                    "startup_pairs": 3, "platform": "windows", "device": "desktop", "scenario": "resize",
                    "duration_ms": 5000, "hz": 60, "slow_percent": 1, "build_p95_ms": 10,
                    "raster_p95_ms": 20, "first_useful_ms": 400}
        for changes in ({"device": "other"}, {"runs": 2}, {"duration_ms": 1000}):
            current = {**baseline, "revision": "abcdef1", "slow_percent": 10, **changes}
            self.assertIsNone(audit._regression(current, [baseline], "measured"))
        self.assertIsNone(audit._regression({**baseline, "revision": "abcdef1", "slow_percent": 10},
                                            [baseline], "stale"))


if __name__ == "__main__":
    unittest.main()
