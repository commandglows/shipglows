#!/usr/bin/env python3
"""Scenario tests for deterministic audit-cadence status."""

from datetime import date
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from tools.audit_cadence_status import calculate_audit_status


MATRIX = {
    "schema_version": "1.0",
    "domains": [
        {
            "id": "security",
            "label": "Security",
            "max_age_days": 30,
            "priority": 1,
            "aliases": ["security"],
            "event_triggers": ["auth change"],
        },
        {
            "id": "dependencies",
            "label": "Dependencies",
            "max_age_days": 14,
            "priority": 2,
            "aliases": ["deps", "dependency"],
            "event_triggers": ["lockfile change"],
        },
        {
            "id": "seo",
            "label": "SEO",
            "max_age_days": 30,
            "priority": 3,
            "aliases": ["seo"],
            "event_triggers": ["public route change"],
        },
    ],
}


class AuditCadenceStatusTests(unittest.TestCase):
    def write_fixture(self, root: Path, body: str) -> tuple[Path, Path]:
        matrix = root / "matrix.json"
        audit_log = root / "AUDIT_LOG.md"
        matrix.write_text(json.dumps(MATRIX), encoding="utf-8")
        audit_log.write_text(body, encoding="utf-8")
        return matrix, audit_log

    def test_partial_pass_cannot_renew_or_erase_a_deadline(self):
        with TemporaryDirectory() as tmp:
            matrix, log = self.write_fixture(Path(tmp),
                "audit: SEO | date: 2026-08-01 | next_due: 2026-08-10 | domain: seo\n"
                "audit: Blitz | date: 2026-08-12 | domain: seo | coverage: partial | verification: pending | remaining: mobile\n"
                "audit: Blitz | date: 2026-08-13 | domain: security | coverage: partial\n")
            def status():
                return {v["id"]: v for v in calculate_audit_status(matrix, log, date(2026, 8, 15))}
            result = status()
            self.assertEqual("2026-08-01", result["seo"]["last_audit"])
            self.assertEqual("2026-08-12", result["seo"]["last_pass"])
            self.assertEqual("2026-08-10", result["seo"]["next_due"])
            self.assertEqual("overdue", result["seo"]["state"])
            self.assertEqual(["mobile"], result["seo"]["remaining"])
            self.assertEqual("partial", result["security"]["state"])
            self.assertIsNone(result["security"]["last_audit"])
            with log.open("a") as out:
                out.write("audit: SEO | date: 2026-08-14 | domain: seo | coverage: complete | verification: verified\n")
            self.assertEqual("current", status()["seo"]["state"])
            self.assertEqual([], status()["seo"]["remaining"])

    def test_recent_and_overdue_records_are_classified(self) -> None:
        with TemporaryDirectory() as tmp:
            matrix, audit_log = self.write_fixture(
                Path(tmp),
                "# Audit Log\n\n"
                "audit: Security review | date: 2026-08-10 | domain: security\n"
                "audit: Dependency health | date: 2026-07-01 | domain: dependencies\n",
            )
            result = calculate_audit_status(matrix, audit_log, date(2026, 8, 21))
            by_id = {item["id"]: item for item in result}
            self.assertEqual("current", by_id["security"]["state"])
            self.assertEqual("overdue", by_id["dependencies"]["state"])
            self.assertEqual("never-run", by_id["seo"]["state"])

    def test_legacy_table_and_alias_records_are_understood(self) -> None:
        with TemporaryDirectory() as tmp:
            matrix, audit_log = self.write_fixture(
                Path(tmp),
                "# Audit Log\n\n"
                "| Date | Scope | SEO | Deps |\n"
                "| --- | --- | --- | --- |\n"
                "| 2026-08-01 | project | B | — |\n"
                "audit: Dependency health for site | date: 2026-08-15 | overall: B\n",
            )
            result = calculate_audit_status(matrix, audit_log, date(2026, 8, 21))
            by_id = {item["id"]: item for item in result}
            self.assertEqual("2026-08-01", by_id["seo"]["last_audit"])
            self.assertEqual("2026-08-15", by_id["dependencies"]["last_audit"])

    def test_domain_inference_uses_audit_title_not_issue_text(self) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            extended = dict(MATRIX)
            extended["domains"] = [
                *MATRIX["domains"],
                {
                    "id": "translation",
                    "label": "Translation",
                    "max_age_days": 30,
                    "priority": 4,
                    "aliases": ["translate", "translation", "locale"],
                    "event_triggers": ["locale change"],
                },
                {
                    "id": "reliability",
                    "label": "Reliability",
                    "max_age_days": 30,
                    "priority": 5,
                    "aliases": ["reliability"],
                    "event_triggers": ["incident"],
                },
            ]
            matrix = root / "matrix.json"
            audit_log = root / "AUDIT_LOG.md"
            matrix.write_text(json.dumps(extended), encoding="utf-8")
            audit_log.write_text(
                "audit: Translate public site | date: 2026-08-10 | overall: accepted "
                "| issues: agent contract reliability | scope: site\n",
                encoding="utf-8",
            )
            result = calculate_audit_status(matrix, audit_log, date(2026, 8, 21))
            by_id = {item["id"]: item for item in result}
            self.assertEqual("2026-08-10", by_id["translation"]["last_audit"])
            self.assertIsNone(by_id["reliability"]["last_audit"])

    def test_event_trigger_becomes_first_actionable_audit(self) -> None:
        with TemporaryDirectory() as tmp:
            matrix, audit_log = self.write_fixture(
                Path(tmp),
                "audit: Security review | date: 2026-08-20 | domain: security\n"
                "audit: Dependency review | date: 2026-08-20 | domain: dependencies\n"
                "audit: SEO review | date: 2026-08-20 | domain: seo\n",
            )
            result = calculate_audit_status(
                matrix, audit_log, date(2026, 8, 21), triggered_domains={"security"}
            )
            self.assertEqual("security", result[0]["id"])
            self.assertEqual("event-triggered", result[0]["state"])

    def test_missing_log_keeps_every_domain_actionable(self) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            matrix = root / "matrix.json"
            matrix.write_text(json.dumps(MATRIX), encoding="utf-8")
            result = calculate_audit_status(matrix, root / "missing.md", date(2026, 8, 21))
            self.assertTrue(all(item["state"] == "never-run" for item in result))

    def test_canonical_matrix_tracks_experience_domain_by_alias_and_explicit_domain(self) -> None:
        matrix = Path(__file__).resolve().parents[1] / "skills/references/audit-cadence-matrix.json"
        with TemporaryDirectory() as tmp:
            audit_log = Path(tmp) / "AUDIT_LOG.md"
            audit_log.write_text(
                "# Audit Log\n\n"
                "audit: Experience practicality review | date: 2026-12-01 | overall: B | scope: app\n",
                encoding="utf-8",
            )
            result = calculate_audit_status(matrix, audit_log, date(2026, 12, 9))
            by_id = {item["id"]: item for item in result}
            self.assertIn("experience", by_id)
            self.assertEqual("2026-12-01", by_id["experience"]["last_audit"])
            self.assertEqual("current", by_id["experience"]["state"])

            audit_log.write_text(
                "# Audit Log\n\n"
                "audit: UX check | date: 2026-09-01 | domain: experience | overall: B\n",
                encoding="utf-8",
            )
            overdue = {item["id"]: item for item in calculate_audit_status(matrix, audit_log, date(2026, 12, 9))}
            self.assertEqual("overdue", overdue["experience"]["state"])

    def test_canonical_matrix_tracks_copywriting_distinctly_from_copy_and_gtm(self) -> None:
        matrix = Path(__file__).resolve().parents[1] / "skills/references/audit-cadence-matrix.json"
        with TemporaryDirectory() as tmp:
            audit_log = Path(tmp) / "AUDIT_LOG.md"
            audit_log.write_text(
                "# Audit Log\n\n"
                "audit: Landing persuasion check | date: 2026-12-02 | domain: copywriting | overall: B\n"
                "audit: Copy clarity review | date: 2026-11-20 | domain: copy-editorial | overall: A\n",
                encoding="utf-8",
            )
            result = calculate_audit_status(matrix, audit_log, date(2026, 12, 10))
            by_id = {item["id"]: item for item in result}
            self.assertIn("copywriting", by_id)
            self.assertEqual("2026-12-02", by_id["copywriting"]["last_audit"])
            self.assertEqual("2026-11-20", by_id["copy-editorial"]["last_audit"])
            self.assertEqual("never-run", by_id["gtm-funnel"]["state"])

    def test_canonical_matrix_tracks_shared_engines_90_day_and_triggered(self) -> None:
        matrix = Path(__file__).resolve().parents[1] / "skills/references/audit-cadence-matrix.json"
        with TemporaryDirectory() as tmp:
            audit_log = Path(tmp) / "AUDIT_LOG.md"
            audit_log.write_text(
                "# Audit Log\n\n"
                "audit: Shared engines review | date: 2026-11-01 | domain: shared-engines | overall: B\n",
                encoding="utf-8",
            )
            current = {item["id"]: item for item in calculate_audit_status(matrix, audit_log, date(2026, 12, 26))}
            self.assertIn("shared-engines", current)
            self.assertEqual(90, current["shared-engines"]["max_age_days"])
            self.assertEqual("current", current["shared-engines"]["state"])

            overdue = {item["id"]: item for item in calculate_audit_status(matrix, audit_log, date(2027, 2, 15))}
            self.assertEqual("overdue", overdue["shared-engines"]["state"])

            triggered = calculate_audit_status(
                matrix, audit_log, date(2026, 12, 26), triggered_domains={"shared-engines"}
            )
            self.assertEqual("shared-engines", triggered[0]["id"])
            self.assertEqual("event-triggered", triggered[0]["state"])

            audit_log.write_text(
                "# Audit Log\n\n"
                "audit: Briques partagees check | date: 2026-12-01 | overall: B\n",
                encoding="utf-8",
            )
            by_alias = {item["id"]: item for item in calculate_audit_status(matrix, audit_log, date(2026, 12, 26))}
            self.assertEqual("2026-12-01", by_alias["shared-engines"]["last_audit"])


if __name__ == "__main__":
    unittest.main()
