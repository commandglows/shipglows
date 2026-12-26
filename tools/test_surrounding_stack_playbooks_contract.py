#!/usr/bin/env python3
"""Contract checks across the 6 surrounding-stack documentation lots (late 2026)."""

from __future__ import annotations

from pathlib import Path
import unittest

from tools import shipglows_metadata_lint


ROOT = Path(__file__).resolve().parents[1]

METADATA_FILES = (
    ROOT / "shipglows_data/technical/external-platforms/typescript.md",
    ROOT / "shipglows_data/technical/external-platforms/vue.md",
    ROOT / "skills/references/operator-roles/typescript-specialist.md",
    ROOT / "skills/references/operator-roles/vue-specialist.md",
    ROOT / "shipglows_data/technical/external-platforms/convex.md",
    ROOT / "shipglows_data/technical/external-platforms/clerk.md",
    ROOT / "shipglows_data/technical/external-platforms/stripe-managed-payments.md",
    ROOT / "shipglows_data/workflow/playbooks/stripe-payments-commerce-playbook.md",
    ROOT / "shipglows_data/technical/external-platforms/python.md",
    ROOT / "skills/references/webextension-api-contract.md",
    ROOT / "skills/references/browser-extension-lab.md",
    ROOT / "skills/references/obsidian-plugin-workflow.md",
    ROOT / "shipglows_data/technical/external-platforms/tauri.md",
    ROOT / "shipglows_data/technical/external-platforms/README.md",
)


def _read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


class SurroundingStackPlaybooksContractTests(unittest.TestCase):
    def test_metadata_lint_passes_on_all_touched_artifacts(self) -> None:
        for path in METADATA_FILES:
            with self.subTest(path=str(path.relative_to(ROOT))):
                fields, initial_errors = shipglows_metadata_lint.read_frontmatter(path)
                errors = shipglows_metadata_lint.validate(path, fields, initial_errors)
                self.assertEqual([], errors, f"{path}: {errors}")

    def test_lot1_typescript_and_vue_baselines(self) -> None:
        ts = _read("shipglows_data/technical/external-platforms/typescript.md")
        for marker in ("7.1", "typescript6", "vue-tsc", "verbatimModuleSyntax", "Security Notes"):
            self.assertIn(marker, ts, marker)

        vue = _read("shipglows_data/technical/external-platforms/vue.md")
        for marker in ("3.5.48", "useTemplateRef", "useId", "onWatcherCleanup", "client:interact", "Security Notes"):
            self.assertIn(marker, vue, marker)

    def test_lot2_convex_baseline_and_no_react_client(self) -> None:
        convex = _read("shipglows_data/technical/external-platforms/convex.md")
        for marker in ("1.52.0", "signJwt", "no-time-or-random-in-queries", "allowedTools", "ai-files disable"):
            self.assertIn(marker, convex, marker)
        self.assertNotIn("ConvexReactClient", convex)

        tooling = _read("skills/109-sg-auth-debug/references/convex-tooling.md")
        for marker in ("1.52.0", "signJwt", "no-time-or-random-in-queries", "ai-files disable"):
            self.assertIn(marker, tooling, marker)

    def test_lot3_clerk_baseline_and_no_react_quickstart(self) -> None:
        clerk = _read("shipglows_data/technical/external-platforms/clerk.md")
        for marker in ("RSA-3072", "4 KB", "@clerk/astro", "poppy.json", "shipglows_clerk_auth", "3.38.0"):
            self.assertIn(marker, clerk, marker)
        self.assertNotIn("React SDK overview", clerk)

        auth_clerk = _read("skills/109-sg-auth-debug/references/clerk.md")
        self.assertIn("shipglows_clerk_auth", auth_clerk)
        self.assertIn("RSA-3072", auth_clerk)

        astro_clerk = _read("skills/109-sg-auth-debug/references/astro-clerk.md")
        self.assertIn("prerender = false", astro_clerk)
        self.assertIn("RSA-3072", astro_clerk)

    def test_lot4_stripe_managed_payments_ga_and_rules(self) -> None:
        stripe = _read("shipglows_data/technical/external-platforms/stripe-managed-payments.md")
        for marker in ("39 countries", "txcd_10105001", "managed_payments: { enabled: true }", "tax_behavior: inclusive", "custom_text"):
            self.assertIn(marker, stripe, marker)

        playbook = _read("shipglows_data/workflow/playbooks/stripe-payments-commerce-playbook.md")
        for marker in ("39 countries", "mobile_application", "txcd_10105001", "customer_update"):
            self.assertIn(marker, playbook, marker)

    def test_lot5_python_315_and_uv(self) -> None:
        py = _read("shipglows_data/technical/external-platforms/python.md")
        for marker in ("3.15", "PEP 686", "lazy import", "frozendict", "uv.lock", "ruff"):
            self.assertIn(marker, py, marker)

    def test_lot6_wxt_obsidian_and_tauri(self) -> None:
        webext = _read("skills/references/webextension-api-contract.md")
        self.assertIn("disabled: true", webext)
        self.assertNotIn("It is not an installed `s extension-lab` command", webext)

        lab = _read("skills/references/browser-extension-lab.md")
        self.assertIn("WXT `0.21.5`", lab)

        obsidian = _read("skills/references/obsidian-plugin-workflow.md")
        for marker in ("1.16.0", "registerEvent", "onunload()"):
            self.assertIn(marker, obsidian, marker)

        tauri = _read("shipglows_data/technical/external-platforms/tauri.md")
        for marker in ("Capabilities", "Permissions", "Scopes", "IPC", "Freshness Gate Use", "Security Notes"):
            self.assertIn(marker, tauri, marker)

        readme = _read("shipglows_data/technical/external-platforms/README.md")
        self.assertIn("- `tauri.md`", readme)


if __name__ == "__main__":
    unittest.main()
