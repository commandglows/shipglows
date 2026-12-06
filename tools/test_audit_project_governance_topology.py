from __future__ import annotations

import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from tools.audit_project_governance_topology import audit


class GovernanceTopologyAuditTests(unittest.TestCase):
    def project(self) -> tuple[tempfile.TemporaryDirectory[str], Path]:
        temp = tempfile.TemporaryDirectory()
        root = Path(temp.name)
        (root / "shipglows_data").mkdir()
        return temp, root

    def test_compliant_single_corpus(self) -> None:
        temp, root = self.project()
        self.addCleanup(temp.cleanup)
        report = audit(root)
        self.assertEqual(report.status, "compliant")
        self.assertEqual(report.migration_sources, [])

    def test_detects_root_and_nested_legacy_corpora_together(self) -> None:
        temp, root = self.project()
        self.addCleanup(temp.cleanup)
        (root / "shipflow_data").mkdir()
        (root / "site" / "shipflow_data").mkdir(parents=True)
        report = audit(root)
        self.assertEqual(report.status, "migration-required")
        self.assertEqual(report.migration_sources, ["shipflow_data", "site/shipflow_data"])

    def test_detects_all_legacy_root_files_without_explicit_arguments(self) -> None:
        temp, root = self.project()
        self.addCleanup(temp.cleanup)
        (root / "BUSINESS.md").write_text("legacy", encoding="utf-8")
        (root / "TASKS.md").write_text("legacy", encoding="utf-8")
        report = audit(root)
        self.assertEqual(report.migration_sources, ["BUSINESS.md", "TASKS.md"])

    def test_detects_legacy_root_governance_directories(self) -> None:
        temp, root = self.project()
        self.addCleanup(temp.cleanup)
        (root / "research").mkdir()
        (root / "specs").mkdir()
        report = audit(root)
        self.assertEqual(report.status, "migration-required")
        self.assertEqual(report.migration_sources, ["research", "specs"])

    def test_root_workflow_directories_require_canonical_migration(self) -> None:
        temp, root = self.project()
        self.addCleanup(temp.cleanup)
        for name in ("bugs", "docs"):
            (root / name).mkdir()
        report = audit(root)
        self.assertEqual(report.status, "migration-required")
        self.assertEqual(report.migration_sources, ["bugs", "docs"])

    def test_root_bug_trackers_require_canonical_migration(self) -> None:
        temp, root = self.project()
        self.addCleanup(temp.cleanup)
        (root / "BUGS.md").write_text("legacy", encoding="utf-8")
        (root / "TEST_LOG.md").write_text("legacy", encoding="utf-8")
        report = audit(root)
        self.assertEqual(report.status, "migration-required")
        self.assertEqual(report.migration_sources, ["BUGS.md", "TEST_LOG.md"])

    def test_root_archive_requires_canonical_migration(self) -> None:
        temp, root = self.project()
        self.addCleanup(temp.cleanup)
        (root / "archive").mkdir()
        report = audit(root)
        self.assertEqual(report.status, "migration-required")
        self.assertEqual(report.migration_sources, ["archive"])

    def test_accepts_exact_agents_symlink_and_rejects_regular_file(self) -> None:
        temp, root = self.project()
        self.addCleanup(temp.cleanup)
        (root / "AGENT.md").write_text("entry", encoding="utf-8")
        try:
            (root / "AGENTS.md").symlink_to("AGENT.md")
        except OSError as error:
            if getattr(error, "winerror", None) == 1314:
                self.skipTest("Windows symlink privilege is unavailable")
            raise
        self.assertEqual(audit(root).status, "compliant")
        (root / "AGENTS.md").unlink()
        (root / "AGENTS.md").write_text("duplicate", encoding="utf-8")
        self.assertIn("AGENTS.md (must be a symlink to AGENT.md)", audit(root).migration_sources)

    def test_nested_canonical_corpus_in_standalone_git_repo_is_exception(self) -> None:
        temp, root = self.project()
        self.addCleanup(temp.cleanup)
        nested = root / "site"
        (nested / ".git").mkdir(parents=True)
        (nested / "shipglows_data").mkdir()
        report = audit(root)
        self.assertEqual(report.status, "compliant")
        self.assertEqual(report.standalone_exceptions, ["site/shipglows_data"])

    def test_nested_canonical_corpus_without_git_boundary_requires_migration(self) -> None:
        temp, root = self.project()
        self.addCleanup(temp.cleanup)
        (root / "site" / "shipglows_data").mkdir(parents=True)
        report = audit(root)
        self.assertEqual(report.status, "migration-required")
        self.assertEqual(report.migration_sources, ["site/shipglows_data"])

    def test_generated_output_is_hygiene_signal_not_migration(self) -> None:
        temp, root = self.project()
        self.addCleanup(temp.cleanup)
        (root / "dist-site").mkdir()
        report = audit(root)
        self.assertEqual(report.status, "compliant")
        self.assertEqual(report.hygiene_signals, ["dist-site"])

    def git(self, root: Path, *args: str, stdin: str | None = None) -> str:
        return subprocess.run(
            ["git", "-C", str(root), *args],
            input=stdin,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()

    def git_project(self) -> tuple[tempfile.TemporaryDirectory[str], Path]:
        if shutil.which("git") is None:
            self.skipTest("git is unavailable")
        temp, root = self.project()
        self.addCleanup(temp.cleanup)
        self.git(root, "init", "-q")
        self.git(root, "config", "core.symlinks", "false")
        return temp, root

    def test_git_ignored_local_copies_are_not_migration_sources(self) -> None:
        _, root = self.git_project()
        (root / ".gitignore").write_text("/.csr-*/\n", encoding="utf-8")
        (root / ".csr-scratch" / "shipglows_data").mkdir(parents=True)
        report = audit(root)
        self.assertEqual(report.status, "compliant")
        self.assertEqual(report.migration_sources, [])

    def test_declared_snapshot_corpora_are_not_migration_sources(self) -> None:
        _, root = self.git_project()
        (root / ".gitattributes").write_text(
            "tools/fixtures/** shipglows-governance-snapshot\n", encoding="utf-8"
        )
        (root / "tools" / "fixtures" / "case" / "frozen" / "shipglows_data").mkdir(parents=True)
        self.assertEqual(audit(root).status, "compliant")

    def test_undeclared_fixture_corpus_still_requires_migration(self) -> None:
        temp, root = self.project()
        self.addCleanup(temp.cleanup)
        (root / "tools" / "fixtures" / "case" / "shipglows_data").mkdir(parents=True)
        report = audit(root)
        self.assertEqual(report.status, "migration-required")
        self.assertEqual(report.migration_sources, ["tools/fixtures/case/shipglows_data"])

    def test_agents_symlink_recorded_in_git_index_is_accepted_without_os_symlink(self) -> None:
        _, root = self.git_project()
        (root / "AGENT.md").write_text("entry", encoding="utf-8")
        (root / "AGENTS.md").write_text("AGENT.md", encoding="utf-8")
        blob = self.git(root, "hash-object", "-w", "--stdin", stdin="AGENT.md")
        self.git(root, "update-index", "--add", "--cacheinfo", f"120000,{blob},AGENTS.md")
        self.assertEqual(audit(root).status, "compliant")

    def test_agents_git_symlink_to_wrong_target_still_requires_migration(self) -> None:
        _, root = self.git_project()
        (root / "AGENTS.md").write_text("OTHER.md", encoding="utf-8")
        blob = self.git(root, "hash-object", "-w", "--stdin", stdin="OTHER.md")
        self.git(root, "update-index", "--add", "--cacheinfo", f"120000,{blob},AGENTS.md")
        self.assertIn(
            "AGENTS.md (points to OTHER.md, expected AGENT.md)", audit(root).migration_sources
        )

    def test_missing_canonical_corpus_requires_review(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            report = audit(Path(temp))
        self.assertEqual(report.status, "review-required")

    def test_compact_root_instructions_stay_compliant_and_oversized_require_review(self) -> None:
        temp, root = self.project()
        self.addCleanup(temp.cleanup)
        (root / "AGENT.md").write_text("# AGENT\n\nShort routing entrypoint.\n", encoding="utf-8")
        (root / "CLAUDE.md").write_text("# CLAUDE\n\n- Rule 1\n", encoding="utf-8")
        self.assertEqual(audit(root).status, "compliant")

        (root / "CLAUDE.md").write_text("\n".join(f"- rule {i}" for i in range(505)), encoding="utf-8")
        report_lines = audit(root)
        self.assertEqual(report_lines.status, "review-required")
        self.assertTrue(any("CLAUDE.md exceeds client context budget" in item for item in report_lines.review_items))

        (root / "CLAUDE.md").write_text("# CLAUDE\n", encoding="utf-8")
        (root / "AGENT.md").write_text("x" * 12050, encoding="utf-8")
        report_chars = audit(root)
        self.assertEqual(report_chars.status, "review-required")
        self.assertTrue(any("AGENT.md exceeds client context budget" in item for item in report_chars.review_items))


if __name__ == "__main__":
    unittest.main()
