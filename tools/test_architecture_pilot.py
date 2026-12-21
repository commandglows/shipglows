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
            f"privateIdentifier{n}" for n in range(30)
        )
        with patch.object(pilot, "sources", side_effect=[
            [("app/lib/foo.dart", body)], [("app/lib/bar.dart", body)]
        ]):
            pilot.enrich(Path("."), registry)
        self.assertEqual(len(registry["audit"]["reuse_candidates"]), 1)
        self.assertEqual(len(package["references"]), 2)
        self.assertNotIn("privateIdentifier", str(registry))
        self.assertIn("playback", package["keywords"])
