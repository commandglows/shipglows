#!/usr/bin/env python3
"""Unit tests for tools/editorial_slop_probe.py."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class EditorialSlopProbeTests(unittest.TestCase):
    def _run_cli(self, project: Path, *argv: str) -> tuple[int, dict]:
        proc = subprocess.run(
            [sys.executable, str(ROOT / "tools" / "editorial_slop_probe.py"), "--project-root", str(project), "--format", "json", *argv],
            text=True,
            encoding="utf-8",
            capture_output=True,
            check=False,
        )
        payload = json.loads(proc.stdout) if proc.stdout.strip() else {"error": proc.stderr}
        return proc.returncode, payload

    def test_scan_detects_bilingual_slop_and_respects_exclusions(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            doc = project / "article.md"
            doc.write_text(
                "\n".join(
                    [
                        "---",
                        "title: Dans le monde en constante évolution — seamless demo",
                        "---",
                        "",
                        "# Real Feature Guide",
                        "",
                        "Dans le monde en constante évolution, il faut agir.",
                        "Ce produit offre des résultats 100% garanti sans aucun effort.",
                        "In today's fast-paced world, let's dive into a game-changer tool.",
                        "It's not just faster — it's cutting-edge for teams.",
                        "En conclusion, il est clair que l'outil fonctionne.",
                        "Premier point — deuxième — troisième — trop de tirets.",
                        "",
                        "<!-- editorial-anti-slop: allow Legal verbatim quote -->",
                        "Ce texte cite un slogan legacy : révolutionner votre quotidien.",
                        "",
                        "Voici du code inline `In today's fast-paced world seamless` ignoré.",
                        "",
                        "```markdown",
                        "Dans le monde en constante évolution — 100% garanti.",
                        "```",
                        "",
                    ]
                ),
                encoding="utf-8",
            )

            # fail-on=never exits 0 while returning structured findings.
            code, res = self._run_cli(project, "scan", "article.md")
            self.assertEqual(0, code, res)
            cats = {f["category"] for f in res["findings"]}
            self.assertEqual(
                {
                    "ai_opener",
                    "unsubstantiated_claim",
                    "buzzword_cliche",
                    "antithesis_tic",
                    "hedge_filler",
                    "em_dash_overuse",
                },
                cats,
            )
            # Frontmatter, allowlist line, inline code, and fenced code must NOT appear.
            matched_lines = {f["line"] for f in res["findings"]}
            self.assertNotIn(2, matched_lines)
            self.assertNotIn(15, matched_lines)
            self.assertNotIn(17, matched_lines)
            self.assertNotIn(20, matched_lines)

            # fail-on=high returns exit 1 when high findings exist.
            code_high, _ = self._run_cli(project, "scan", "article.md", "--fail-on", "high")
            self.assertEqual(1, code_high)

            # Clean concrete prose passes with 0 findings even under --fail-on any.
            clean = project / "clean.md"
            clean.write_text(
                "# Sync Notes\n\nLocal edits synchronize over HTTPS using signed deltas with explicit conflict prompts.\n",
                encoding="utf-8",
            )
            code_clean, res_clean = self._run_cli(project, "scan", "clean.md", "--fail-on", "any")
            self.assertEqual(0, code_clean, res_clean)
            self.assertEqual(0, res_clean["finding_count"])

    def test_diff_flags_only_newly_added_prose_and_blocks_traversal(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            post = project / "post.md"
            post.write_text(
                "---\ntitle: Legacy post\n---\n\nDans le monde en constante évolution, historique.\n\nParagraphe neutre.\n",
                encoding="utf-8",
            )
            for cmd in (
                ("init",),
                ("config", "user.email", "slop@example.test"),
                ("config", "user.name", "Slop Tests"),
                ("add", "."),
                ("commit", "-m", "baseline"),
            ):
                proc = subprocess.run(["git", "-C", str(project), *cmd], text=True, capture_output=True, check=False)
                self.assertEqual(0, proc.returncode, proc.stderr)

            # Edit only line 7 cleanly -> diff must report 0 findings even though line 5 is legacy slop.
            post.write_text(
                "---\ntitle: Legacy post\n---\n\nDans le monde en constante évolution, historique.\n\nParagraphe vérifiable avec exemple concret.\n",
                encoding="utf-8",
            )
            code, res = self._run_cli(project, "diff", "--base", "HEAD", "--fail-on", "any")
            self.assertEqual(0, code, res)
            self.assertEqual(0, res["finding_count"])

            # Add new slop line -> diff catches only line 9.
            post.write_text(
                "---\ntitle: Legacy post\n---\n\nDans le monde en constante évolution, historique.\n\nParagraphe vérifiable.\nNouvelle phrase 100% garanti.\n",
                encoding="utf-8",
            )
            code2, res2 = self._run_cli(project, "diff", "--base", "HEAD", "--fail-on", "high")
            self.assertEqual(1, code2)
            self.assertEqual(1, res2["finding_count"])
            self.assertEqual(8, res2["findings"][0]["line"])

            # Traversal rejected cleanly.
            code_esc, err = self._run_cli(project, "scan", "../outside.md")
            self.assertEqual(1, code_esc)
            self.assertEqual("path_escape", err.get("error_code"))

    def test_diff_rejects_option_injection_refs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            post = project / "post.md"
            post.write_text("# Clean\n\nConcrete prose.\n", encoding="utf-8")
            for cmd in (
                ("init",),
                ("config", "user.email", "slop@example.test"),
                ("config", "user.name", "Slop Tests"),
                ("add", "."),
                ("commit", "-m", "baseline"),
            ):
                proc = subprocess.run(["git", "-C", str(project), *cmd], text=True, capture_output=True, check=False)
                self.assertEqual(0, proc.returncode, proc.stderr)

            code_base, err_base = self._run_cli(project, "diff", "--base=--upload-pack=evil")
            self.assertEqual(1, code_base)
            self.assertEqual("invalid_git_ref", err_base.get("error_code"))

            code_head, err_head = self._run_cli(project, "diff", "--base", "HEAD", "--head=--upload-pack=evil")
            self.assertEqual(1, code_head)
            self.assertEqual("invalid_git_ref", err_head.get("error_code"))


if __name__ == "__main__":
    unittest.main()
