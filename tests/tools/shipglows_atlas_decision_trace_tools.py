#!/usr/bin/env python3
"""Regression tests for the read-only Atlas decision-trace validator (Task 11, ATLAS-026..032)."""

from __future__ import annotations

import builtins
import contextlib
import hashlib
import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock


ROOT = Path(__file__).resolve().parents[2]
TOOL = ROOT / "tools/shipglows_atlas_decision_trace.py"
_spec = importlib.util.spec_from_file_location("shipglows_atlas_decision_trace", TOOL)
trace = importlib.util.module_from_spec(_spec)
sys.modules["shipglows_atlas_decision_trace"] = trace
_spec.loader.exec_module(trace)

BUSINESS = "shipglows_data/business/business.md"
PRODUCT = "shipglows_data/business/product.md"
SPEC = "shipglows_data/workflow/specs/trace-demo.md"
PROOF = "shipglows_data/workflow/test-checklists/trace-demo.md"
ATLAS = "shipglows_data/workflow/atlas/approved-surfaces.json"
SPEC_ID = "spec.trace-demo"

BUSINESS_MD = """# Business

## Decision Trace

| ID | Décision | État | Amont | Aval | Preuve |
| --- | --- | --- | --- | --- | --- |
| `goal.reduce-handoff-loss` | Réduire la perte au passage de relais | confirmed | not_applicable: racine business | `need.resume-without-reexplaining` | entretien opératrice 2026-08-02 |
"""

PRODUCT_MD = """# Product

## Decision Trace

| ID | Décision | État | Amont | Aval | Preuve |
| --- | --- | --- | --- | --- | --- |
| `need.resume-without-reexplaining` | Reprendre sans reconstruire le contexte | confirmed | `goal.reduce-handoff-loss` | `journey.resume-existing-work` | entretien |
| `journey.resume-existing-work` | Reprendre un chantier existant | confirmed | `need.resume-without-reexplaining` | `moment.recover-current-state`, `capability.recover-current-context` | entretien |
| `moment.recover-current-state` | Retrouver l'état courant | confirmed | `journey.resume-existing-work` | `capability.recover-current-context` | `proof.product-trace-valid-chain` |
| `capability.recover-current-context` | Retrouver le contexte courant | confirmed | `journey.resume-existing-work`, `moment.recover-current-state` | `context.resume-work`, `workflow.chantier-status` | `proof.product-trace-valid-chain` |
"""

SPEC_MD = f"""---
artifact: spec
scope: trace-demo
---
# Demo

## Product Decision Trace

- customer_outcome: Reprendre un chantier sans tout réexpliquer
- affected_ids: `context.resume-work`, `workflow.chantier-status`
- before_after: not_applicable: premier cadrage
- preserved_invariants: aucun écrasement du sens confirmé
- proof_ids: `proof.product-trace-valid-chain`
"""

PROOF_MD = f"""# Preuves

| ID | Test | covers_ids |
| --- | --- | --- |
| `proof.product-trace-valid-chain` | chaîne valide | `moment.recover-current-state`, `capability.recover-current-context`, `context.resume-work`, `workflow.chantier-status`, `{SPEC_ID}` |
"""


def atlas_json() -> dict:
    return {
        "format_version": "2.0", "project": "demo",
        "surfaces": [{"surface_id": "workflow.chantier-status", "upstream_ids": ["capability.recover-current-context"], "spec_ids": [SPEC_ID], "status": "planned"}],
        "functions": [{"function_id": "context.resume-work", "upstream_ids": ["capability.recover-current-context"], "spec_ids": [SPEC_ID]}],
    }


def corpus() -> dict[str, str]:
    return {BUSINESS: BUSINESS_MD, PRODUCT: PRODUCT_MD, SPEC: SPEC_MD, PROOF: PROOF_MD, ATLAS: json.dumps(atlas_json())}


def tree_hash(root: Path) -> dict[str, str]:
    return {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(root.rglob("*")) if p.is_file()}


class TraceCase(unittest.TestCase):
    def make(self, overrides: dict[str, str | None] | None = None, base: dict[str, str] | None = None) -> Path:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name)
        files = dict(corpus() if base is None else base)
        files.update(overrides or {})
        for rel, text in files.items():
            if text is None:
                continue
            path = root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        return root

    def test_product_contract_in_dedicated_folder(self):
        root = self.make({PRODUCT: None, "shipglows_data/product/product.md": PRODUCT_MD})
        report = self.report(root, code=0)
        self.assertEqual(report["summary"]["conflict"], 0)
        self.assertEqual(report["summary"]["gap"], 0)

    def run_tool(self, root: Path, *extra: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run([sys.executable, str(TOOL), "--project-root", str(root), *extra], text=True, capture_output=True, check=False)

    def report(self, root: Path, *extra: str, code: int | None = None) -> dict:
        result = self.run_tool(root, *extra)
        if code is not None:
            self.assertEqual(result.returncode, code, result.stderr + result.stdout)
        return json.loads(result.stdout)

    def codes(self, report: dict, severity: str | None = None) -> set[str]:
        return {d["code"] for d in report["diagnostics"] if severity in (None, d["severity"])}


class DecisionTraceTests(TraceCase):
    def test_atlas_026_valid_distributed_chain_ac39_ac40_ac45(self) -> None:
        root = self.make()
        report = self.report(root, "--trace", "goal.reduce-handoff-loss", code=0)
        self.assertEqual(report["verdict"], "clear", report["diagnostics"])
        self.assertEqual(report["summary"]["conflict"] + report["summary"]["orphan"] + report["summary"]["gap"], 0)
        out = root.parent / f"{root.name}-index.json"
        self.addCleanup(lambda: out.unlink(missing_ok=True))
        self.report(root, "--index-output", str(out), code=0)
        index = json.loads(out.read_text(encoding="utf-8"))
        self.assertTrue(any(c[0] == "goal.reduce-handoff-loss" and c[-1] == "proof.product-trace-valid-chain" for c in index["chains"]))
        self.assertIn("goal.reduce-handoff-loss", trace.traverse(index, "proof.product-trace-valid-chain", "upstream"))
        self.assertIn("proof.product-trace-valid-chain", trace.traverse(index, "goal.reduce-handoff-loss", "downstream"))
        self.assertIn("proof.product-trace-valid-chain", report["trace"]["downstream"])
        self.assertIn(SPEC_ID, trace.traverse(index, "proof.product-trace-valid-chain", "upstream"))  # proof -> requirement via covers_ids

    def test_atlas_027_broken_adjacent_reference_ac42(self) -> None:
        broken = PRODUCT_MD.replace("`moment.recover-current-state`, `capability.recover-current-context` | entretien", "`capability.does-not-exist`, `capability.recover-current-context` | entretien")
        root = self.make({PRODUCT: broken})
        report = self.report(root, code=2)
        hit = [d for d in report["diagnostics"] if d["code"] == "missing-reference"]
        self.assertTrue(hit and hit[0]["severity"] == "conflict" and hit[0]["blocks"])
        self.assertEqual((hit[0]["file"], hit[0]["section"], hit[0]["scope"]), (PRODUCT, "Decision Trace", "journey.resume-existing-work"))
        self.assertIsNotNone(hit[0]["line"])
        self.assertIn("journey.resume-existing-work", report["blocking_scopes"])
        self.assertNotIn("goal.reduce-handoff-loss", report["blocking_scopes"])  # only the touched scope blocks

    def test_atlas_027_missing_reciprocal_link_is_a_gap_not_a_block(self) -> None:
        root = self.make({PRODUCT: PRODUCT_MD.replace("`moment.recover-current-state`, `capability.recover-current-context` | entretien", "`moment.recover-current-state` | entretien")})
        report = self.report(root, code=0)
        self.assertIn("missing-reciprocal-link", self.codes(report, "gap"))
        self.assertEqual(report["verdict"], "review")

    def test_atlas_028_duplicate_semantic_id_and_invalid_grammar_ac42(self) -> None:
        duplicate = PRODUCT_MD + "| `need.resume-without-reexplaining` | doublon | confirmed | `goal.reduce-handoff-loss` | `journey.resume-existing-work` | x |\n| `need.Bad_Slug` | x | confirmed | `goal.reduce-handoff-loss` | `journey.resume-existing-work` | x |\n| `need.007` | x | confirmed | `goal.reduce-handoff-loss` | `journey.resume-existing-work` | x |\n| `goal_underscore` | x | confirmed | not_applicable: r | `need.resume-without-reexplaining` | x |\n"
        atlas = atlas_json(); atlas["functions"].append({"function_id": "workflow.chantier-status", "upstream_ids": ["capability.recover-current-context"], "spec_ids": [SPEC_ID]})
        root = self.make({PRODUCT: duplicate, ATLAS: json.dumps(atlas)})
        report = self.report(root, code=2)
        duplicates = {d["scope"] for d in report["diagnostics"] if d["code"] == "duplicate-id"}
        self.assertEqual(duplicates, {"need.resume-without-reexplaining", "workflow.chantier-status"})  # also across surface/function
        grammar = [d for d in report["diagnostics"] if d["code"] == "invalid-id-grammar"]
        self.assertEqual(len(grammar), 3)

    def test_atlas_029_superseded_history_ac43(self) -> None:
        old = "| `need.resume-without-reexplaining` | Reprendre sans reconstruire le contexte | confirmed | `goal.reduce-handoff-loss` | `journey.resume-existing-work` | entretien |"
        self.assertIn(old, PRODUCT_MD)
        header = "| ID | Décision | État | Amont | Aval | Preuve | superseded_by |\n| --- | --- | --- | --- | --- | --- | --- |\n"
        rows = [line + " |" for line in PRODUCT_MD.splitlines() if line.startswith("| `")]
        rows = [r.replace("| confirmed |", "| superseded |", 1) + " `need.resume-with-summary` |" if "`need.resume-without-reexplaining`" in r.split("|")[1] else r for r in rows]
        rows.append("| `need.resume-with-summary` | Reprendre avec un résumé | confirmed | `goal.reduce-handoff-loss` | `journey.resume-existing-work` | décision 2026-09-01 | not_applicable: courant |")
        product = "# Product\n\n## Decision Trace\n\n" + header + "\n".join(rows) + "\n"
        root = self.make({PRODUCT: product})
        report = self.report(root, code=0)
        self.assertEqual(report["summary"]["conflict"] + report["summary"]["orphan"], 0, report["diagnostics"])
        self.assertIn("references-superseded", self.codes(report, "warning"))  # old links are flagged for verification, never rewritten
        # a superseded decision without a replacement link asks for exactly that
        missing = product.replace(" `need.resume-with-summary` |\n", " |\n", 1)
        self.assertIn("superseded-without-replacement", self.codes(self.report(self.make({PRODUCT: missing})), "gap"))
        # baseline: silent removal/rename, ID reuse and a rewritten prior statement are conflicts
        index_path = root.parent / f"{root.name}-previous.json"
        self.addCleanup(lambda: index_path.unlink(missing_ok=True))
        previous = {"kind": trace.KIND_INDEX, "nodes": {"need.old-name": {"state": "confirmed"}, "need.resume-with-summary": {"state": "superseded"}, "need.resume-without-reexplaining": {"state": "confirmed", "statement_digest": "0" * 64}}}
        index_path.write_text(json.dumps(previous), encoding="utf-8")
        report = self.report(root, "--previous-index", str(index_path), code=2)
        self.assertTrue({"id-removed-or-renamed", "superseded-id-reused", "superseded-statement-rewritten"} <= self.codes(report, "conflict"))

    def test_atlas_030_proof_back_link_coverage_ac45(self) -> None:
        uncovered = PROOF_MD.replace("`moment.recover-current-state`, `capability.recover-current-context`, ", "`moment.recover-current-state`, ")
        report = self.report(self.make({PROOF: uncovered}), code=0)
        self.assertIn("uncovered-proof", self.codes(report, "gap"))
        self.assertIn("proof-back-link-missing", self.codes(report, "gap"))  # capability expects the proof, proof does not cover it
        report = self.report(self.make({PROOF: PROOF_MD.replace(f"`{SPEC_ID}`", "`capability.nonexistent`")}), code=2)
        self.assertIn("missing-reference", self.codes(report, "conflict"))
        orphan_proof = PROOF_MD + "| `proof.floating` | x | not_applicable: reserved |\n"
        self.assertEqual(self.report(self.make({PROOF: orphan_proof}), code=0)["summary"]["orphan"], 0)
        empty_proof = PROOF_MD + "| `proof.floating` | x |  |\n"
        self.assertIn("orphan-node", self.codes(self.report(self.make({PROOF: empty_proof}), code=2), "orphan"))

    def test_atlas_031_progressive_legacy_migration_ac46(self) -> None:
        legacy = {BUSINESS: "# Business\n\nProse historique.\n", PRODUCT: "# Product\n\nProse historique.\n", SPEC: "---\nartifact: spec\nscope: old-spec\n---\n# Old\n\nSans trace.\n"}
        root = self.make(legacy, base={})
        before = tree_hash(root)
        report = self.report(root, code=0)
        self.assertEqual(tree_hash(root), before)
        self.assertFalse(report["trace_found"])
        self.assertEqual(report["verdict"], "review")
        self.assertEqual(report["summary"]["legacy_files"], 3)
        self.assertEqual(report["summary"]["conflict"] + report["summary"]["orphan"], 0)
        self.assertIn("atlas-absent", self.codes(report, "warning"))
        # legacy Atlas without upstream_ids/spec_ids: scoped gap, never an orphan block, never an invented ID
        atlas = {"format_version": "2.0", "project": "p", "surfaces": [{"surface_id": "home.hero"}], "functions": []}
        report = self.report(self.make({ATLAS: json.dumps(atlas)}, base={}), code=0)
        self.assertIn("legacy-unmaterialized", self.codes(report, "gap"))
        self.assertEqual(report["summary"]["orphan"], 0)

    def test_atlas_032_generated_index_is_not_authority(self) -> None:
        root = self.make()
        out = root.parent / f"{root.name}-index.json"
        self.addCleanup(lambda: out.unlink(missing_ok=True))
        before = tree_hash(root)
        self.report(root, "--index-output", str(out), code=0)
        index = json.loads(out.read_text(encoding="utf-8"))
        self.assertIs(index["generated"], True); self.assertIs(index["authoritative"], False)
        self.assertEqual(tree_hash(root), before)
        # refused inside the scanned corpus: no write, exit 1
        inside = root / "shipglows_data/workflow/specs/index.json"
        result = self.run_tool(root, "--index-output", str(inside))
        self.assertEqual(result.returncode, 1); self.assertFalse(inside.exists())
        # an index smuggled into the corpus is ignored: its fake nodes never resolve references
        fake = dict(index); fake["proofs"] = [{"proof_id": "proof.fake", "covers_ids": ["capability.recover-current-context"]}]
        smuggled = root / "extra/index.json"; smuggled.parent.mkdir(); smuggled.write_text(json.dumps(fake), encoding="utf-8")
        report = self.report(root, "--include", "extra/*.json", code=0)
        self.assertIn("derived-index-ignored", self.codes(report, "warning"))
        self.assertNotIn("proof.fake", json.dumps(report["diagnostics"]))
        self.assertEqual(report["summary"]["nodes"], index["nodes"].__len__())

    def test_ac42_orphan_and_forbidden_cycle(self) -> None:
        orphan = PRODUCT_MD + "| `capability.floating` | Sans parent | confirmed |  | `context.resume-work` | `proof.product-trace-valid-chain` |\n"
        report = self.report(self.make({PRODUCT: orphan}), code=2)
        self.assertEqual([d["scope"] for d in report["diagnostics"] if d["severity"] == "orphan"], ["capability.floating"])
        cyc = PRODUCT_MD.replace("| `need.resume-without-reexplaining` | Reprendre sans reconstruire le contexte | confirmed | `goal.reduce-handoff-loss` | `journey.resume-existing-work` |", "| `need.resume-without-reexplaining` | Reprendre sans reconstruire le contexte | confirmed | `goal.reduce-handoff-loss`, `journey.resume-existing-work` | `journey.resume-existing-work` |")
        report = self.report(self.make({PRODUCT: cyc}), code=2)
        self.assertIn("forbidden-cycle", self.codes(report, "conflict"))

    def test_ac42_unknown_decision_is_a_gap_and_hypothesis_never_blocks(self) -> None:
        hypo = PRODUCT_MD + "| `need.maybe` | Hypothèse | hypothesis |  | unknown | evidence faible |\n"
        report = self.report(self.make({PRODUCT: hypo}), code=0)
        self.assertEqual(report["summary"]["orphan"], 0)
        self.assertIn("unknown-link", self.codes(report, "gap"))

    def test_ac44_spec_trace_section_must_be_complete(self) -> None:
        thin = SPEC_MD.split("- customer_outcome")[0] + "- affected_ids: `context.resume-work`\n"
        report = self.report(self.make({SPEC: thin}), code=0)
        gaps = [d for d in report["diagnostics"] if d["code"] == "spec-trace-incomplete"]
        self.assertEqual(len(gaps), 3)  # customer_outcome, preserved_invariants, proof_ids
        self.assertIn("spec-before-after-missing", self.codes(report, "warning"))
        self.assertTrue(all(d["file"] == SPEC and d["section"] == "Product Decision Trace" for d in gaps))

    def test_ac41_atlas_json_carries_no_markdown_narrative(self) -> None:
        atlas = atlas_json(); atlas["surfaces"][0]["notes"] = "## Narrative\n\n| a | b |\n| --- | --- |"
        report = self.report(self.make({ATLAS: json.dumps(atlas)}), code=0)
        self.assertIn("atlas-narrative-markdown", self.codes(report, "warning"))

    def test_fenced_examples_in_docs_are_not_nodes(self) -> None:
        fenced = "# Doc\n\n```markdown\n| ID | Décision | État | Amont | Aval | Preuve |\n| --- | --- | --- | --- | --- | --- |\n| `need.example` | x | confirmed | `goal.nope` | `journey.nope` | x |\n```\n"
        report = self.report(self.make({"docs/notes.md": fenced}), "--include", "docs/*.md", code=0)
        self.assertEqual(self.codes(report) - {"legacy-unmaterialized"}, set(), report["diagnostics"])
        self.assertNotIn("need.example", json.dumps(report["diagnostics"]))

    def test_read_only_structural_guarantee(self) -> None:
        root = self.make()
        before = tree_hash(root)
        modes: list[str] = []
        real_open = builtins.open

        def spy(file, mode="r", *args, **kwargs):
            modes.append(mode)
            return real_open(file, mode, *args, **kwargs)

        with mock.patch("builtins.open", spy), mock.patch.object(os, "replace", side_effect=AssertionError("write attempted")), \
                mock.patch.object(Path, "write_text", side_effect=AssertionError("write attempted")), mock.patch.object(Path, "write_bytes", side_effect=AssertionError("write attempted")), \
                mock.patch.object(tempfile, "NamedTemporaryFile", side_effect=AssertionError("write attempted")):
            result = trace.run(root, None, [])
        self.assertTrue(modes and set(modes) == {"rb"}, modes)
        self.assertEqual(result["report"]["verdict"], "clear")
        self.assertEqual(tree_hash(root), before)
        broken = self.make({PRODUCT: PRODUCT_MD.replace("`goal.reduce-handoff-loss` | `journey", "`goal.missing` | `journey", 1)})
        snapshot = tree_hash(broken)
        self.report(broken, code=2)
        self.assertEqual(tree_hash(broken), snapshot)  # a blocking run still rewrites nothing

    def test_absent_corpus_reports_no_trace_without_crashing(self) -> None:
        root = self.make(base={})
        report = self.report(root, code=0)
        self.assertFalse(report["trace_found"]); self.assertEqual(report["summary"]["nodes"], 0)
        bad = self.run_tool(root, "--trace", "goal.nope")
        self.assertEqual(bad.returncode, 1)


if __name__ == "__main__":
    unittest.main()
