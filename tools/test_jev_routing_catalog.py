#!/usr/bin/env python3
"""Unit tests for ShipGlows Core Jev Block 2 routing catalog validator."""

from __future__ import annotations

import copy
import json
import unittest

from tools.validate_jev_routing_catalog import DEFAULT_CATALOG_PATH, validate_routing_catalog


class JevRoutingCatalogValidatorTests(unittest.TestCase):
    def setUp(self) -> None:
        self.catalog = json.loads(DEFAULT_CATALOG_PATH.read_text(encoding="utf-8"))

    def test_canonical_catalog_is_valid(self) -> None:
        self.assertEqual(validate_routing_catalog(self.catalog), [])

    def test_rejects_lightweight_safety_floor(self) -> None:
        mutated = copy.deepcopy(self.catalog)
        mutated["safety_floors"][0]["min_tier"] = "lightweight"
        errors = validate_routing_catalog(mutated)
        self.assertTrue(any("min_tier" in err for err in errors))

    def test_rejects_disabled_human_gate(self) -> None:
        mutated = copy.deepcopy(self.catalog)
        mutated["safety_floors"][0]["preserve_human_gate"] = False
        errors = validate_routing_catalog(mutated)
        self.assertTrue(any("preserve_human_gate" in err for err in errors))

    def test_rejects_forbidden_provider_or_authority_key(self) -> None:
        mutated = copy.deepcopy(self.catalog)
        mutated["intent_routes"][0]["bypass_approval"] = True
        errors = validate_routing_catalog(mutated)
        self.assertTrue(any("Forbidden authority/provider key" in err for err in errors))

    def test_rejects_secret_in_catalog_text(self) -> None:
        mutated = copy.deepcopy(self.catalog)
        mutated["description"] = "Routing catalog with leaked sk-testsecret1234567890"
        errors = validate_routing_catalog(mutated)
        self.assertTrue(any("Potential secret" in err for err in errors))

    def test_rejects_missing_canonical_profile(self) -> None:
        mutated = copy.deepcopy(self.catalog)
        mutated["agent_profiles"] = mutated["agent_profiles"][:-1]
        errors = validate_routing_catalog(mutated)
        self.assertTrue(any("agent_profiles must declare exactly" in err for err in errors))


if __name__ == "__main__":
    unittest.main()
