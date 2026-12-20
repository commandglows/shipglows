import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools import semantic_rank
from tools.memory_search import search_memory
from tools.context_capsule import _match_zone_memories
from tools.evaluate_memory_search import evaluate


class MemorySearchTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.rules = self.root / "shipglows_data/memory"
        self.rules.mkdir(parents=True)

    def add(self, name, title, status="active", severity="guidance"):
        (self.rules / f"{name}.md").write_text(f"""---
id: {name}
title: "{title}"
status: {status}
severity: {severity}
touches:
  - "ui/**"
author: test
created: "2026-12-19"
updated: "2026-12-19"
source_conversation: "sensitive-ref"
source_message: "private-message-ref"
---
## Decided
- {title}
""", encoding="utf-8")

    def test_scoped_results_and_legacy_evidence(self):
        self.add("motion", "Les animations trop rapides me donnent le mal de mer")
        self.add("old", "Mouvements", "superseded")
        self.add("secret", "Mouvements password=example45678")
        query = "Améliore les mouvements de cette illustration"
        result = search_memory(self.root, query)
        self.assertEqual(["motion"], [m["id"] for m in result["matches"]])
        self.assertNotIn("private-message-ref", str(result))
        self.assertEqual(result["skipped"], 1)
        self.assertFalse(search_memory(self.root, query, ["server/api.py"])["matches"])
        with self.assertRaises(ValueError):
            search_memory(self.root, query, ["../other"])
        self.assertFalse(search_memory(self.root.parent / "empty", query)["matches"])

    def test_missing_model_and_mandatory_rules(self):
        self.add("safe", "Preserve human approval", severity="blocking")
        self.add("guide", "Animation douce")
        with patch.object(semantic_rank, "CACHE", self.root):
            result = search_memory(self.root, "Animation douce", ["ui/index.ts"])
            self.assertEqual("lexical", result["mode"])
            self.assertEqual(["safe", "guide"], [m["id"] for m in result["matches"]])

    def test_capsule_keeps_invariants_first(self):
        entries = [dict(id=i, title=t, touches=["*"], severity=s) for i,t,s in [
            ("a", "Couleur", "guidance"), ("b", "Animation", "guidance"), ("c", "Sécurité", "blocking")]]
        self.assertEqual(["c", "b", "a"], [e["id"] for e in _match_zone_memories(entries, [], "animation")])

    def test_benchmark(self):
        if semantic_rank._model() is None:
            self.skipTest("Install the pinned local vectors to evaluate embeddings")
        self.assertGreater(evaluate()["correct"], evaluate(True)["correct"])
        self.assertEqual(evaluate()["wrong"], 0)
