#!/usr/bin/env python3
"""Contract tests for the machine-readable Cockpit health-dimension table.

`skills/references/health-dimensions.json` is the single source read by the
ShipGlows app runner: Cockpit dimension -> audit cadence domain(s) -> audit
invocation. These tests keep it aligned with the prose owners and make every
known gap explicit instead of silent.
"""

import json
from pathlib import Path
import re
import unittest

from tools.skill_invocation_check import check


ROOT = Path(__file__).resolve().parents[1]
TABLE = ROOT / "skills" / "references" / "health-dimensions.json"
MATRIX = ROOT / "skills" / "references" / "audit-cadence-matrix.json"
ROUTING = ROOT / "skills" / "400-sg-audit" / "references" / "audit-scope-and-routing.md"
VERDICT = ROOT / "skills" / "references" / "audit-verdict-contract.md"

# Same bounds as the app runner's reader (runner/src/health/dimensionCatalog.ts).
ID_PATTERN = re.compile(r"^[a-z][a-z0-9-]{0,31}$")
INVOCATION_PATTERN = re.compile(r"^[0-9]{3}-[a-z0-9]+(?:-[a-z0-9]+)*(?: [a-z0-9]+(?:-[a-z0-9]+)*){0,5}$")
MAX_DIMENSIONS = 32

# Invocations the invocation grammar cannot accept today. Each entry is a known,
# reported divergence: the test fails when one is fixed (remove it here) and when
# a new one appears (fix the table or the grammar).
KNOWN_INVOCATION_GAPS = {
    "tech": "missing_mode",  # bare `010-sg-technical`: the grammar requires a mode
    "seo": "missing_schema",  # `406-sg-seo` has no invocation schema yet
    "production": "missing_schema",  # `405-sg-prod` has no invocation schema yet
}


def load_table() -> dict:
    return json.loads(TABLE.read_text(encoding="utf-8"))


class HealthDimensionsContractTests(unittest.TestCase):
    def test_table_shape_is_strict(self) -> None:
        table = load_table()
        self.assertEqual(
            {"schema_version", "policy", "dimensions", "cadence_domains_without_dimension"},
            set(table),
        )
        self.assertEqual("1.0", table["schema_version"])
        dimensions = table["dimensions"]
        self.assertTrue(1 <= len(dimensions) <= MAX_DIMENSIONS)
        for item in dimensions:
            self.assertEqual({"id", "audit_invocation", "cadence_domains"}, set(item), item)
            self.assertRegex(item["id"], ID_PATTERN)
            self.assertRegex(item["audit_invocation"], INVOCATION_PATTERN)
            self.assertLessEqual(len(item["audit_invocation"]), 120)
            self.assertTrue(item["cadence_domains"], item["id"])
        ids = [item["id"] for item in dimensions]
        self.assertEqual(len(ids), len(set(ids)))

    def test_routing_table_matches_the_machine_readable_table(self) -> None:
        routing = ROUTING.read_text(encoding="utf-8")
        section = routing.split("## Health Dimensions", 1)[1].split("## Read-Only Cell Contract", 1)[0]
        prose = re.findall(r"^\| `([^`]+)` \| `([^`]+)` \|$", section, flags=re.MULTILINE)
        machine = [(item["id"], item["audit_invocation"]) for item in load_table()["dimensions"]]
        self.assertEqual(machine, prose)
        self.assertIn("skills/references/health-dimensions.json", section)

    def test_verdict_contract_names_only_published_dimensions(self) -> None:
        ids = {item["id"] for item in load_table()["dimensions"]}
        verdict = VERDICT.read_text(encoding="utf-8")
        named = set(re.findall(r'"dimension":"([a-z0-9-]+)"', verdict))
        named |= set(re.findall(r"`([a-z0-9-]+)` dimension", verdict))
        marketing = verdict.split("distinct verdict dimensions", 1)[1].split("rather than", 1)[0]
        named |= set(re.findall(r"`([a-z0-9-]+)`", marketing))
        self.assertTrue({"seo", "experience", "content", "copywriting", "gtm"} <= named, named)
        self.assertEqual(set(), named - ids)

    def test_every_cadence_domain_is_mapped_or_declared_without_dimension(self) -> None:
        table = load_table()
        matrix_ids = [item["id"] for item in json.loads(MATRIX.read_text(encoding="utf-8"))["domains"]]
        mapped = [domain for item in table["dimensions"] for domain in item["cadence_domains"]]
        without = table["cadence_domains_without_dimension"]
        self.assertEqual(len(mapped), len(set(mapped)), "a cadence domain feeds one dimension only")
        self.assertEqual(set(), set(mapped) & set(without))
        self.assertEqual(set(matrix_ids), set(mapped) | set(without))

    def test_invocations_follow_the_grammar_except_known_gaps(self) -> None:
        gaps = {}
        for item in load_table()["dimensions"]:
            result = check(item["audit_invocation"])
            if result["status"] != "valid":
                gaps[item["id"]] = result.get("error")
        self.assertEqual(KNOWN_INVOCATION_GAPS, gaps)


if __name__ == "__main__":
    unittest.main()
