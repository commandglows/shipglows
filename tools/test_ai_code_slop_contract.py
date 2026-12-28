#!/usr/bin/env python3
"""Contract checks for AI code slop probe signals, cross-cutting rules, and language playbooks."""

from __future__ import annotations

from pathlib import Path
import unittest

from tools.code_antipattern_probe import run_scan

ROOT = Path(__file__).resolve().parents[1]


def _read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


class AiCodeSlopContractTests(unittest.TestCase):
    def test_cross_cutting_playbooks_cover_ai_code_slop_and_slopsquatting(self) -> None:
        required = {
            "skills/references/code-antipattern-audit-playbook.md": (
                "ai_code_slop",
                "elision_or_chat_artifact",
                "useless_catch_rethrow",
                "conditional_empty_object_spread",
                "redundant_boolean_expression",
                "mutable_default_argument",
                "unguarded_inline_import",
                "wildcard_barrel_reexport",
                "undisposed_flutter_controller",
                "strip-ai-slop",
                "remove-wildcard-barrel",
                "dispose-controller",
            ),
            "skills/references/clean-code-quality-contract.md": (
                "useless_catch_rethrow",
                "restated docstrings",
                "hedge-word theater",
                "ASCII section-banner walls",
                "backward-compatibility shims",
                "wildcard barrel files",
                "weakened strict assertions",
                "anti-slopsquatting",
            ),
            "skills/references/implementation-excellence-preflight.md": (
                "ai_code_slop",
                "Keep diffs surgical",
                "anti-slopsquatting",
            ),
            "skills/references/adversarial-code-review-playbook.md": (
                "ai_code_slop",
                "slopsquatting",
                "useless_catch_rethrow",
                "weakened test assertions",
                "internal wildcard barrel files",
                "strip-ai-slop",
            ),
            "skills/references/code-and-test-tidy-playbook.md": (
                "ai_code_slop",
                "Never weaken strict test assertions",
            ),
            "skills/010-sg-technical/references/dependency-audit-playbook.md": (
                "Slopsquatting / hallucinated package check",
                "official registry",
            ),
            "skills/102-sg-start/references/implementation-and-proof.md": (
                "ai_code_slop",
                "speculative shims",
            ),
            "skills/106-sg-fix/references/bug-fix-workflow.md": (
                "ai_code_slop",
                "surgical",
            ),
            "skills/001-sg-build/references/build-delivery-route.md": (
                "ai_code_slop",
            ),
        }
        for rel, markers in required.items():
            text = _read(rel)
            for marker in markers:
                with self.subTest(path=rel, marker=marker):
                    self.assertIn(marker, text)

    def test_language_playbooks_and_specialist_roles_cover_ai_slop(self) -> None:
        playbooks = {
            "skills/references/flutter-engineering-playbook.md": (
                "layout-wrapper pyramids",
                "SizedBox.shrink()",
                "TextEditingController",
                "dispose()",
                "setState(() {})",
            ),
            "skills/references/astro-site-playbook.md": (
                "hardcoded content or mock arrays",
                "wildcard barrels",
                "conditional empty-object spreads",
                "glassmorphism blobs",
            ),
            "skills/references/convex-engineering-playbook.md": (
                "v.any()",
                "ConvexError",
                'Doc<"table">',
                "Infer<typeof validator>",
            ),
            "skills/references/python-engineering-playbook.md": (
                "inline imports",
                "mutable default arguments",
                "hasattr",
                "getattr",
                "nested `try`",
                "asyncio.run()",
                "echo docstrings",
            ),
        }
        for rel, markers in playbooks.items():
            text = _read(rel)
            for marker in markers:
                with self.subTest(path=rel, marker=marker):
                    self.assertIn(marker, text)

        roles = {
            "skills/references/operator-roles/flutter-specialist.md": ("undisposed controllers", "SizedBox.shrink()"),
            "skills/references/operator-roles/dart-specialist.md": ("rethrow", "echo comments"),
            "skills/references/operator-roles/astro-specialist.md": ("hardcoded frontmatter arrays", "wildcard barrel"),
            "skills/references/operator-roles/typescript-specialist.md": ("wildcard `export *` barrels", "compatibility shims"),
            "skills/references/operator-roles/vue-specialist.md": ("watchEffect", "computed()"),
            "skills/references/operator-roles/convex-specialist.md": ("v.any()", "ConvexError"),
            "skills/references/operator-roles/python-specialist.md": ("inline imports", "mutable default arguments"),
        }
        for rel, markers in roles.items():
            text = _read(rel)
            with self.subTest(path=rel, role_status="draft"):
                self.assertIn("status: draft", text)
            for marker in markers:
                with self.subTest(path=rel, marker=marker):
                    self.assertIn(marker, text)

    def test_probe_self_scan_has_zero_ai_code_slop(self) -> None:
        result = run_scan(ROOT, paths=["tools/code_antipattern_probe.py"])
        self.assertEqual(0, result["summary"]["ai_code_slop"], result["ai_guardrails"]["ai_code_slop"])


if __name__ == "__main__":
    unittest.main()
