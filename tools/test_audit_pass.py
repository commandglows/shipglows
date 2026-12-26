"""Exercise direct skill indexing through its actual command and cadence reader."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from tools.audit_cadence_status import calculate_audit_status

ROOT = Path(__file__).resolve().parents[1]
REFS = ROOT / "skills/references"
MATRIX = REFS / "audit-cadence-matrix.json"


class AuditPassTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.project = Path(tmp.name).resolve()
        subprocess.run(["git", "init", "-q", "-b", "main", str(self.project)], check=True)
        self.log = self.project / "shipglows_data/workflow/AUDIT_LOG.md"

    def record(self, *args, domain="experience", run="review-1", skill="008-sg-customer",
               result="healthy", ok=True):
        reply = subprocess.run(
            [sys.executable, "-B", str(ROOT / "tools/audit_pass.py"), "--root", str(self.project),
             "--skill", skill, "--run-id", run, "--domain", domain, "--surface", "app",
             "--result", result, "--scope", "Navigation", "--issues", "0", *args],
            capture_output=True, encoding="utf-8")
        self.assertEqual(reply.returncode == 0, ok, reply.stderr or reply.stdout)
        if ok:
            return json.loads(reply.stdout)["id"]

    def status(self, domain="experience"):
        return next(v for v in calculate_audit_status(MATRIX, self.log) if v["id"] == domain)

    def test_complete_followed_by_partial_then_verified_on_same_day(self):
        full = ["--coverage", "complete", "--verified"]
        self.record(*full)
        first = self.log.read_bytes()
        self.record(*full)
        self.assertEqual(first, self.log.read_bytes())
        part = self.record("--coverage", "partial", "--remaining", "Keyboard", result="unknown", run="review-2")
        self.assertEqual("partial", self.status()["state"])
        self.assertEqual(date.today().isoformat(), self.status()["last_audit"])
        self.record(*full, "--resolves", part, run="review-3")
        self.assertEqual("current", self.status()["state"])
        self.assertEqual(3, self.log.read_text(encoding="utf-8").count("audit:"))
        self.assertFalse((self.project / "AUDIT_LOG.md").exists())

    def test_conflict_and_unmapped_review_do_not_reset_another_topic(self):
        partial = self.record("--coverage", "partial", "--remaining", "Keyboard", result="unknown")
        before = self.log.read_bytes()
        self.record("--coverage", "complete", "--verified", ok=False)
        self.record("--coverage", "complete", "--verified", "--resolves", partial,
                    domain="design", skill="006-sg-design", run="different", ok=False)
        self.assertEqual(before, self.log.read_bytes())
        self.record("--coverage", "complete", "--verified", domain="unclassified",
                    skill="602-sg-platform-parity", run="parity")
        self.assertEqual("partial", self.status()["state"])
        self.assertEqual("never-run", self.status("design")["state"])

    def test_invalid_claims_leave_no_log(self):
        self.record("--coverage", "complete", ok=False)
        self.record("--coverage", "complete", "--verified", result="unknown", ok=False)
        self.record("--coverage", "partial", "--remaining", "Check", ok=False)
        self.record("--coverage", "partial", result="unknown", ok=False)
        self.record("--coverage", "complete", "--verified", domain="invented", ok=False)
        self.record("--coverage", "partial", "--remaining", "test | overall: A", result="unknown", ok=False)
        self.record("--coverage", "partial", "--remaining", "token=abcabcabcabc", result="unknown", ok=False)
        self.assertFalse(self.log.exists())

    def test_parallel_first_pass_on_empty_project(self):
        def run(index):
            self.record("--coverage", "partial", "--remaining", f"Check {index}",
                        result="unknown", run=f"parallel-{index}")
        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(run, range(8)))
        self.assertEqual(8, len(self.status()["remaining"]))

    def test_parallel_owners_preserve_each_other_and_legacy_history(self):
        self.log.parent.mkdir(parents=True)
        original = b"# Old\r\n| Date | SEO |\r\n| 2026-01-02 | B |\r\n"
        self.log.write_bytes(original)
        definitions = json.loads((REFS / "health-dimensions.json").read_text(encoding="utf-8"))["dimensions"]
        jobs = [(d["audit_invocation"].split()[0], key) for d in definitions for key in d["cadence_domains"]]
        def run(job):
            skill, domain = job
            self.record("--coverage", "complete", "--verified", domain=domain, skill=skill)
        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(run, jobs))
        self.assertTrue(self.log.read_bytes().startswith(original))
        self.assertEqual(len(jobs), self.log.read_bytes().count(b"audit:"))
        for skill, domain in jobs:
            self.assertEqual("current", self.status(domain)["state"])
            self.assertIn("reporting-contract.md", (ROOT / "skills" / skill / "SKILL.md").read_text(encoding="utf-8"))
        self.assertIn("audit-pass.md", (REFS / "reporting-contract.md").read_text(encoding="utf-8"))
        gate = (REFS / "audit-pass.md").read_text(encoding="utf-8")
        for marker in ("operational-record-format.md", "tools/audit_pass.py", "Explicit read-only",
                       "runner verdict only", "Never double-write", "Only the consolidating owner"):
            self.assertIn(marker, gate)
