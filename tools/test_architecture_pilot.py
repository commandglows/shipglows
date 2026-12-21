"""Regression cases for the local architecture pilot."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools import architecture_pilot as pilot, shared_capabilities as sc


class PilotTests(unittest.TestCase):
    def test_status_requires_an_explicit_declaration(self):
        self.assertEqual(pilot.declared_status("# Example (experimental)"), "experimental")
        self.assertEqual(pilot.declared_status("Status: deprecated"), "deprecated")
        self.assertEqual(pilot.declared_status("# Active demos"), "unknown")
        registry = {"capabilities": [{"id": "a", "name": "old", "lifecycle": "archived"}]}
        self.assertEqual(sc.search_capabilities(registry, "test")["matches"], [])

    def test_development_edges_do_not_propagate(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            old = root / "legacy-engine"
            old.mkdir()
            (old / "README.md").write_text("# Former (archived)")
            for name in ("helpers", "widget"):
                package = root / "sample-engine" / name
                package.mkdir(parents=True)
                manifest = f"name: {name}\n"
                if name == "widget":
                    manifest += "dev_dependencies:\n  helpers: any\n"
                (package / "pubspec.yaml").write_text(manifest)
            registry = sc.scan_workspace(root)
            self.assertEqual(registry["audit"]["archived_engines"], ["legacy-engine"])
            result = sc.compute_impact(registry, "helpers")["results"][0]
            self.assertEqual(result["direct_dependent_capabilities"], [])
            self.assertEqual(result["development_dependents"], ["sample-engine:dart:widget"])

    def test_dev_dependencies_are_visible(self):
        manifest = sc.parse_pubspec_fields(
            "name: example\ndependencies:\n  app: any\ndev_dependencies:\n"
            "  helpers:\n    path: ../helpers\ndependency_overrides:\n  mock: any\n"
        )
        self.assertEqual(set(manifest["dependencies"]), {"app", "helpers"})
        self.assertEqual(manifest["dependencies"]["helpers"]["scope"], "dev_dependencies")

    def test_renamed_candidates_are_evidence_only(self):
        package = {"id": "test", "name": "shipglows_audio", "keywords": []}
        registry = {"projects": [{"slug": slug, "consumed_capabilities": ["test"]}
                                 for slug in pilot.PILOT[:2]],
                    "capabilities": [package], "audit": {}}
        body = "import 'package:shipglows_audio/a.dart'; " + " ".join(
            f"privateIdentifier{n}();" for n in range(30)
        )
        with patch.object(pilot, "sources", side_effect=[
            [("app/lib/foo.dart", body)], [("app/lib/bar.dart", body)]
        ]):
            pilot.enrich(Path("."), registry)
        self.assertEqual(len(registry["audit"]["reuse_candidates"]), 1)
        self.assertEqual(len(package["references"]), 2)
        self.assertNotIn("privateIdentifier", str(registry))
        self.assertIn("playback", package["keywords"])

    def test_false_matches_and_reordered_calls(self):
        code = "prepare(); decode(); convert(); validate(); persist();"
        self.assertFalse(pilot.signature(f"// {code}\n/* {code} */ print('{code}');"))
        a = pilot.signature(code)
        b = pilot.signature("persist(); validate(); convert(); decode(); prepare();")
        self.assertFalse(pilot.suggest({"a/ui.dart": (a, set()), "b/ui.dart": (b, set())}, set()))
        self.assertFalse(pilot.suggest({"a/one.dart": (a, set()), "a/two.dart": (a, set())}, set()))

    def test_decisions_expire_if_evidence_changes_or_disappears(self):
        pair = ("a/one.dart", "b/two.dart")
        evidence = dict.fromkeys(pair, "original")
        entry = dict(package="shared", date="2026-12-21", choice="keep", why="reason",
                     review="review", evidence=evidence)
        cap = dict(name="shared", used_by_projects=["a", "b"])
        registry = {"capabilities": [cap]}
        reviewed, alerts = pilot.apply_decisions(registry, [entry], evidence)
        self.assertEqual((reviewed, alerts), ({pair}, []))
        calls = pilot.signature("prepare(); decode(); convert(); validate(); persist();")
        self.assertFalse(pilot.suggest(dict.fromkeys(pair, (calls, set())), reviewed))
        for changed in ({}, dict.fromkeys(pair, "modified")):
            reviewed, alerts = pilot.apply_decisions(registry, [entry], changed)
            self.assertFalse(reviewed)
            self.assertIn("réexaminer", alerts[0])
        cap["used_by_projects"] = ["a"]
        reviewed, alerts = pilot.apply_decisions(registry, [entry], evidence)
        self.assertFalse(reviewed)
        self.assertIn("dépendance absente", alerts[0])

    def test_flutter_drawing_is_not_a_shared_feature(self):
        drawing = pilot.signature("paint(); moveTo(); lineTo(); moveTo(); lineTo(); drawPath(); shouldRepaint();")
        self.assertFalse(pilot.suggest(dict.fromkeys(("a/board.dart", "b/chart.dart"), (drawing, set())), set()))

    def test_shared_contract_needs_two_names_and_common_dependency(self):
        pair = ("a/settings.dart", "b/panel.dart")
        rows = dict.fromkeys(pair, (set(), {"shipglows_sync"}))
        classes = dict.fromkeys(pair, {"SettingsSyncPanel", "SettingsSyncGate"})
        self.assertEqual(len(pilot.suggest(rows, set(), classes)), 1)
        self.assertFalse(pilot.suggest(rows, {pair}, classes))
        rows[pair[0]] = (set(), set())
        self.assertFalse(pilot.suggest(rows, set(), classes))
