#!/usr/bin/env python3
"""Contract checks for 303-sg-resume live catch-up (point / catchup) mode."""

from __future__ import annotations

from pathlib import Path
import re
import unittest

from tools.skill_invocation_check import check


ROOT = Path(__file__).resolve().parents[1]
RESUME_SKILL = ROOT / "skills" / "303-sg-resume" / "SKILL.md"
CATCHUP_PLAYBOOK = ROOT / "skills" / "303-sg-resume" / "references" / "catchup-playbook.md"
ENTRYPOINT_ROUTING = ROOT / "skills" / "references" / "entrypoint-routing.md"
EXPERT_CATALOG = ROOT / "skills" / "302-sg-help" / "references" / "help-modes-expert-catalog.md"


class ResumeCatchupContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.skill_text = RESUME_SKILL.read_text(encoding="utf-8").replace("\r\n", "\n")
        cls.playbook_text = CATCHUP_PLAYBOOK.read_text(encoding="utf-8").replace("\r\n", "\n")
        cls.routing_text = ENTRYPOINT_ROUTING.read_text(encoding="utf-8").replace("\r\n", "\n")
        cls.expert_catalog_text = EXPERT_CATALOG.read_text(encoding="utf-8").replace("\r\n", "\n")

    def test_skill_preserves_default_recap_and_budget(self) -> None:
        self.assertLessEqual(len(self.skill_text), 9000)
        desc_match = re.search(r'^description:\s*"([^"]+)"$', self.skill_text, re.MULTILINE)
        self.assertIsNotNone(desc_match)
        description = desc_match.group(1)
        self.assertLessEqual(len(description), 120)
        self.assertEqual(1, description.count("."))

        for marker in (
            "Context Capsule",
            "Do not regenerate",
            "## Speed Rules",
            "point | catchup",
            "references/catchup-playbook.md",
            "#nolocal",
            "706-continue",
        ):
            self.assertIn(marker, self.skill_text)

    def test_catchup_playbook_enforces_safety_and_single_thread_flow(self) -> None:
        for marker in (
            "#nolocal",
            "main",
            "without assuming worktrees or pull requests exist",
            "read-only",
            "Obsolète / Déjà réglé (à ranger)",
            "Utile (à continuer)",
            "Pourquoi ce fil existe",
            "Où on en est (vs état réel)",
            "Ce qu'il reste",
            "Prochaine étape recommandée",
            "explicit confirmation",
            "t3_thread_organize",
            "never by port, process name, or wildcard",
            "dirty files",
            "706-continue",
        ):
            self.assertIn(marker, self.playbook_text)

    def test_invocations_and_aliases_resolve_to_303_sg_resume(self) -> None:
        for command in ("shipglows point", "shipglows catchup", "shipglows resume"):
            result = check(command)
            self.assertEqual("valid", result["status"], f"{command}: {result}")
            self.assertEqual("sg-planning", result["public_owner"], command)
            self.assertEqual("resume", result["mode"], command)
            self.assertEqual("303-sg-resume", result["selected_internal_engine"], command)

        for command in ("303-sg-resume", "303-sg-resume point", "303-sg-resume catchup"):
            direct = check(command)
            self.assertEqual("valid", direct["status"], f"{command}: {direct}")
            self.assertEqual("303-sg-resume", direct["resolved_skill"], command)

    def test_routing_and_expert_help_expose_catchup_mode(self) -> None:
        self.assertIn("faire le point", self.routing_text)
        self.assertIn("skills/303-sg-resume/references/catchup-playbook.md", self.routing_text)
        self.assertIn("`shipglows point` (`catchup`) -> `sg-planning resume` -> `303-sg-resume`", self.expert_catalog_text)
        self.assertIn("`303-sg-resume` — default | court | ultra-court | point | catchup", self.expert_catalog_text)


if __name__ == "__main__":
    unittest.main()
