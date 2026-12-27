#!/usr/bin/env python3
"""Contract and scenario-first regression tests for responsive layout doctrine."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import unittest


ROOT = Path(__file__).resolve().parents[1]
PLAYBOOK = ROOT / "skills/references/responsive-layout-composition-playbook.md"
PREFLIGHT = ROOT / "skills/references/implementation-excellence-preflight.md"

WIRED_FILES = (
    "skills/references/implementation-excellence-preflight.md",
    "skills/references/design-system-token-contract.md",
    "skills/006-sg-design/SKILL.md",
    "skills/006-sg-design/references/design-reference-index.md",
    "skills/006-sg-design/references/design-lifecycle-routing.md",
    "skills/006-sg-design/references/design-audit-playbook.md",
    "skills/006-sg-design/references/reference-driven-frontend-playbook.md",
    "skills/001-sg-build/references/build-readiness-route.md",
    "skills/008-sg-customer/SKILL.md",
    "skills/102-sg-start/references/implementation-and-proof.md",
    "skills/103-sg-verify/references/verification-security-ui-runtime.md",
    "skills/108-sg-browser/references/browser-proof-playbook.md",
    "skills/references/astro-site-playbook.md",
    "skills/references/flutter-quality-playbook.md",
    "skills/references/landing-page-experience-coherence.md",
)


def normalized(path: Path) -> str:
    return " ".join(path.read_text(encoding="utf-8").split())


class ResponsiveLayoutCompositionContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.raw = PLAYBOOK.read_text(encoding="utf-8")
        cls.text = " ".join(cls.raw.split())

    def test_metadata_lint_and_token_budget(self) -> None:
        proc = subprocess.run(
            [sys.executable, str(ROOT / "tools/shipglows_metadata_lint.py"), str(PLAYBOOK)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
        self.assertEqual(proc.returncode, 0, f"{proc.stdout}\n{proc.stderr}")
        est_tokens = (len(self.raw.replace("\r\n", "\n")) + 3) // 4
        self.assertLess(est_tokens, 5000, f"Playbook estimated tokens {est_tokens} must stay < 5000")

    def test_architecture_bands_and_primitives(self) -> None:
        for marker in (
            "@container",
            "container-type: inline-size",
            "cqi",
            "cqb",
            "MediaQuery.sizeOf",
            "LayoutBuilder",
            "320",
            "390",
            "768",
            "1024",
            "1366",
            "1440",
            "Stack",
            "Cluster",
            "Switcher",
            "Sidebar",
            "Subgrid",
            "Reel",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.text)

    def test_defensive_css_flutter_and_french_resilience(self) -> None:
        for marker in (
            "flex-wrap: wrap",
            "min-inline-size: 0",
            "minmax(0, 1fr)",
            "minmax(min(100%",
            "100dvh",
            "100svh",
            "overflow-x: clip",
            "overflow-x: hidden",
            "position: sticky",
            "scrollbar-gutter: stable",
            "text-wrap: balance",
            "tabular-nums",
            "100vw",
            "Wrap",
            "SliverGridDelegateWithMaxCrossAxisExtent",
            "ConstrainedBox",
            "PageStorageKey",
            "flutter_screenutil",
            "French",
            "+25–30%",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.text)

    def test_pressure_scenarios_and_primary_sources(self) -> None:
        for scenario in (
            "RLC-WRAP-DEFAULT",
            "RLC-INTERMEDIATE-VIEWPORTS",
            "RLC-CARD-SUBGRID-AND-ORPHANS",
            "RLC-NO-HIDDEN-OVERFLOW-MASK",
            "RLC-FRENCH-LONG-COPY",
            "RLC-FLUTTER-WRAP-AND-CONSTRAINTS",
            "RLC-MULTI-VIEWPORT-PROOF",
        ):
            with self.subTest(scenario=scenario):
                self.assertIn(scenario, self.text)

        for domain in (
            "developer.chrome.com",
            "w3.org",
            "developer.mozilla.org",
            "every-layout.dev",
            "defensivecss.dev",
            "web.dev",
            "m3.material.io",
            "docs.flutter.dev",
        ):
            with self.subTest(domain=domain):
                self.assertIn(domain, self.text)

    def test_all_fifteen_owners_and_references_are_wired(self) -> None:
        self.assertEqual(len(WIRED_FILES), 15)
        for rel in WIRED_FILES:
            with self.subTest(path=rel):
                content = normalized(ROOT / rel)
                self.assertIn("responsive-layout-composition-playbook.md", content)
        self.assertIn("IEP-FRONTEND-RESPONSIVE-COMPOSITION", normalized(PREFLIGHT))

    def test_resource_resolver_resolves_shared_playbook(self) -> None:
        proc = subprocess.run(
            [
                sys.executable,
                str(ROOT / "tools/resource_resolver.py"),
                "--get",
                "shared:responsive-layout-composition-playbook",
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
        self.assertEqual(proc.returncode, 0, f"{proc.stdout}\n{proc.stderr}")
        payload = json.loads(proc.stdout)
        text = json.dumps(payload)
        self.assertIn("responsive-layout-composition-playbook.md", text)


if __name__ == "__main__":
    unittest.main()
