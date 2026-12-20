#!/usr/bin/env python3
"""Unit tests for tools.mutation_check on isolated temporary files."""

from __future__ import annotations

import hashlib
import tempfile
import unittest
from pathlib import Path

from tools import mutation_check as mc


class MutationCheckTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_unique_match_required_and_crlf_preserved(self) -> None:
        sample = b"def f():\r\n    return True\r\n"
        mutated = mc.apply_single_replacement(sample, "    return True", "    return False")
        self.assertEqual(mutated, b"def f():\r\n    return False\r\n")

        dup = b"x = True\ny = True\n"
        with self.assertRaisesRegex(ValueError, "exactly once"):
            mc.apply_single_replacement(dup, "True", "False")

        with self.assertRaisesRegex(ValueError, "exactly once"):
            mc.apply_single_replacement(sample, "missing", "other")

    def test_dry_run_never_mutates_files(self) -> None:
        target = self.root / "guard.py"
        original = b"if True:\n    raise ValueError('blocked')\n"
        target.write_bytes(original)
        mut = mc.Mutation("m1", "test", "guard.py", "drop guard", "if True:", "if False:", "unused")

        report = mc.run_mutations(self.root, [mut], dry_run=True)
        self.assertTrue(report["ok"])
        self.assertEqual(report["stage"], "dry-run")
        self.assertEqual(target.read_bytes(), original)

    def test_killed_and_survived_detection_and_restoration_on_exception(self) -> None:
        target = self.root / "guard.py"
        original = b"def check(x):\n    if x < 0:\n        return False\n    return True\n"
        original_sha = hashlib.sha256(original).hexdigest()
        target.write_bytes(original)
        mut = mc.Mutation("m1", "test", "guard.py", "allow negative", "if x < 0:", "if False:", "fake.test")

        # Killed
        killed_report = mc.run_mutations(
            self.root, [mut], skip_baseline=True, runner=lambda m, r, t: 1
        )
        self.assertTrue(killed_report["ok"])
        self.assertEqual(killed_report["killed"], 1)
        self.assertEqual(killed_report["survived"], 0)
        self.assertEqual(hashlib.sha256(target.read_bytes()).hexdigest(), original_sha)

        # Survived
        surv_report = mc.run_mutations(
            self.root, [mut], skip_baseline=True, runner=lambda m, r, t: 0
        )
        self.assertFalse(surv_report["ok"])
        self.assertEqual(surv_report["survived"], 1)
        self.assertEqual(hashlib.sha256(target.read_bytes()).hexdigest(), original_sha)

        # Byte-exact restoration guaranteed even if runner crashes
        def exploding_runner(_m: str, _r: Path, _t: float) -> int:
            self.assertIn(b"if False:", target.read_bytes())
            raise RuntimeError("boom")

        with self.assertRaisesRegex(RuntimeError, "boom"):
            mc.run_mutations(self.root, [mut], skip_baseline=True, runner=exploding_runner)
        self.assertEqual(target.read_bytes(), original)
        self.assertEqual(hashlib.sha256(target.read_bytes()).hexdigest(), original_sha)


if __name__ == "__main__":
    unittest.main()
