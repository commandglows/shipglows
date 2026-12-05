from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from tools.code_context_graph import build_graph
from tools.context_capsule import build_capsule, evaluate_selection, write_evaluation
from tools.context_receipt import ReceiptError, validate_read_receipt


class ContextCapsuleTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)
        (self.root / "api.py").write_text(
            "def status():\n    query = 'SELECT * FROM content_assets'\n    return query\n",
            encoding="utf-8",
        )
        (self.root / "client.dart").write_text(
            "class StatusClient { Future<void> load() async { await dio.get('/api/status/content'); } }\n",
            encoding="utf-8",
        )
        self.graph = build_graph(self.root)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def test_capsule_is_bounded_deterministic_and_explainable(self) -> None:
        first = build_capsule(
            self.graph,
            task="Check content assets status",
            accepted_outcome="Identify the owning status surfaces.",
            explicit_seeds=["content_assets", "/api/status/content"],
            max_items=8,
        )
        second = build_capsule(
            self.graph,
            task="Check content assets status",
            accepted_outcome="Identify the owning status surfaces.",
            explicit_seeds=["content_assets", "/api/status/content"],
            max_items=8,
        )

        self.assertEqual(json.dumps(first, sort_keys=True), json.dumps(second, sort_keys=True))
        self.assertLessEqual(len(first["evidence"]), 8)
        self.assertTrue(all(item["reasons"] for item in first["evidence"]))
        self.assertTrue(all(item["certainty"] == "evidence_backed" for item in first["evidence"]))
        self.assertNotIn("Check content assets status", json.dumps(first))
        reason_text = json.dumps([item["reasons"] for item in first["evidence"]])
        self.assertNotIn("content_assets", reason_text)
        self.assertNotIn("assets", reason_text)

    def test_missing_seed_and_truncation_stay_visible(self) -> None:
        capsule = build_capsule(
            self.graph,
            task="missing owner",
            accepted_outcome="Find it.",
            explicit_seeds=["does-not-exist", "content_assets"],
            max_items=1,
        )

        self.assertTrue(capsule["gaps"])
        self.assertTrue(capsule["bounds"]["truncated"])

    def test_evaluation_contains_only_aggregate_counts(self) -> None:
        capsule = build_capsule(
            self.graph,
            task="content assets",
            accepted_outcome="Find owner.",
            explicit_seeds=["content_assets"],
        )
        result = evaluate_selection(capsule, expected_paths=["api.py"])

        self.assertEqual(1.0, result["recall"])
        self.assertNotIn("expected_paths", result)
        self.assertNotIn("evidence", result)

        output = self.root / "evaluation.json"
        write_evaluation(output, result)
        persisted = output.read_text(encoding="utf-8")
        self.assertNotIn("api.py", persisted)
        self.assertNotIn("content_assets", persisted)

    def test_unsupported_language_coverage_is_explicit(self) -> None:
        (self.root / "extension.rb").write_text("SECRET_BODY = 'not indexed'\n", encoding="utf-8")
        capsule = build_capsule(
            build_graph(self.root), task="extension", accepted_outcome="Find extension owner.", explicit_seeds=[]
        )

        gap = next(item for item in capsule["gaps"] if item["kind"] == "unsupported_languages")
        self.assertEqual(["rb"], gap["languages"])
        self.assertNotIn("SECRET_BODY", json.dumps(capsule))
        receipt = capsule["read_receipt"]
        self.assertEqual("context_partial", receipt["verdict"])
        self.assertTrue(all("value" not in item and "body" not in item for item in receipt["served"] + receipt["withheld"]))
        validate_read_receipt(capsule)
        broken = dict(capsule)
        broken.pop("read_receipt")
        with self.assertRaises(ReceiptError) as missing:
            validate_read_receipt(broken)
        self.assertEqual("missing_receipt", missing.exception.code)
        leaked = dict(capsule)
        leaked["read_receipt"] = {
            "served": [{"pointer": "extension.rb", "state": "evidence_backed", "reason": "selected", "body": "SECRET_BODY"}],
            "withheld": [],
            "verdict": "context_partial",
        }
        with self.assertRaises(ReceiptError) as body:
            validate_read_receipt(leaked)
        self.assertEqual("receipt_contains_body", body.exception.code)
        fallback = next(item for item in capsule["evidence"] if item["path"] == "extension.rb")
        self.assertIn("targeted_filename_fallback", fallback["reasons"])

    def test_zone_memory_blocking_invariants_and_typescript_indexing(self) -> None:
        (self.root / "runner.ts").write_text("export function runApi() { return true; }\n", encoding="utf-8")
        graph = build_graph(self.root)
        memories = [
            {
                "id": "never-bypass-auth",
                "title": "Never bypass auth",
                "severity": "blocking",
                "status": "active",
                "touches": ["runner.ts", "*.py"],
                "source_path": "shipglows_data/memory/never-bypass-auth.md",
                "decided": ["Always run authenticationGuard"],
                "ruled_out": ["Skipping checks in local mode"],
                "watch_out": ["Ensure tenantId is bound"],
            },
            {
                "id": "unrelated-ui",
                "title": "Unrelated UI note",
                "severity": "guidance",
                "status": "active",
                "touches": ["ui/**"],
                "source_path": "shipglows_data/memory/unrelated-ui.md",
                "decided": ["Use theme tokens"],
                "ruled_out": [],
                "watch_out": [],
            },
        ]
        capsule = build_capsule(
            graph,
            task="Update runApi",
            accepted_outcome="Keep auth intact",
            explicit_seeds=["runner.ts"],
            zone_memories=memories,
        )
        self.assertIn("blocking_invariant:never-bypass-auth", capsule["constraints"])
        self.assertEqual(1, len(capsule["zone_memory"]))
        self.assertEqual("never-bypass-auth", capsule["zone_memory"][0]["id"])
        served_pointers = {item["pointer"] for item in capsule["read_receipt"]["served"]}
        self.assertIn("shipglows_data/memory/never-bypass-auth.md", served_pointers)
        self.assertNotIn("shipglows_data/memory/unrelated-ui.md", served_pointers)
        validate_read_receipt(capsule)


if __name__ == "__main__":
    unittest.main()
