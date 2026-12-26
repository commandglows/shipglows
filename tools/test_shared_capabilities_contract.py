#!/usr/bin/env python3
"""Contract tests verifying CLI, unified schema catalog, MCP, and skill wiring for shared capabilities."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from cli.contract.schema_catalog import COMMAND_SPECS, static_read_only


class SharedCapabilitiesContractTests(unittest.TestCase):
    def test_doctrine_reference_and_skill_wiring(self) -> None:
        gate = REPO_ROOT / "skills" / "references" / "shared-capabilities-reuse-gate.md"
        self.assertTrue(gate.is_file())
        gate_text = gate.read_text(encoding="utf-8")
        for needle in (
            "Build-vs-Reuse Gate",
            "Cross-Repo Impact Gate",
            "DRY Drift",
            "Never hand-edit",
            "shared_capabilities_search",
            "shared_capabilities_impact",
            "package_health",
            "quality_alerts",
            "shared-engines",
            "Read-Only Domain Batches",
            "package_kind",
            "critical_code",
            "data_bank",
            "security_audit_required",
        ):
            self.assertIn(needle, gate_text)

        wired_files = (
            "skills/references/private-data-repo-contract.md",
            "skills/references/implementation-excellence-preflight.md",
            "skills/100-sg-spec/references/spec-intake-and-investigation.md",
            "skills/306-sg-scaffold/references/scaffold-discovery-playbook.md",
            "skills/102-sg-start/references/implementation-and-proof.md",
            "skills/301-sg-context/SKILL.md",
            "skills/002-sg-maintain/SKILL.md",
            "skills/003-sg-bug/SKILL.md",
            "skills/005-sg-ship/SKILL.md",
            "skills/006-sg-design/SKILL.md",
            "skills/010-sg-technical/SKILL.md",
            "skills/101-sg-ready/SKILL.md",
            "skills/103-sg-verify/SKILL.md",
            "skills/106-sg-fix/SKILL.md",
            "skills/205-sg-veille/SKILL.md",
            "skills/302-sg-help/SKILL.md",
            "skills/400-sg-audit/SKILL.md",
            "skills/708-sg-blitz/SKILL.md",
            "skills/709-sg-auto/SKILL.md",
            "skills/900-shipglows-core/SKILL.md",
        )
        for rel in wired_files:
            content = (REPO_ROOT / rel).read_text(encoding="utf-8")
            with self.subTest(file=rel):
                self.assertTrue(
                    "shared-capabilities-reuse-gate.md" in content or "capabilities/" in content,
                    f"{rel} does not reference shared capabilities gate",
                )

        reg = (REPO_ROOT / "skills" / "references" / "skill-invocation-registry.json").read_text(encoding="utf-8")
        profiles = json.loads(reg)["activation_profiles"]["skills"]
        for rel in wired_files:
            owner = Path(rel).parts[1]
            if owner in profiles:
                with self.subTest(profile=owner):
                    profile = profiles[owner]
                    self.assertEqual(profile["gates"][gate.stem], [gate.relative_to(REPO_ROOT).as_posix()])
                    self.assertNotIn(gate.relative_to(REPO_ROOT).as_posix(), profile["baseline"])

    def test_cli_windows_unix_parity_and_devserver_isolation(self) -> None:
        sh = (REPO_ROOT / "cli" / "shipglows.sh").read_text(encoding="utf-8")
        self.assertIn('"capabilities"', sh)
        self.assertIn("tools/shared_capabilities.py", sh)

        ps1 = (REPO_ROOT / "cli" / "windows" / "shipglows.ps1").read_text(encoding="utf-8")
        self.assertIn("'capabilities'", ps1)
        self.assertIn("'shared-capabilities'", ps1)

        devserver = (REPO_ROOT / "cli" / "windows" / "shipglows-devserver.ps1").read_text(encoding="utf-8")
        self.assertIn("'shared-capabilities'", devserver)
        self.assertIn("shared_capabilities.py", devserver)
        # Ensure `s capabilities` DevServer snapshot handler is NOT shadowed
        self.assertNotIn("-eq 'capabilities'", devserver)

        runtime_files = json.loads((REPO_ROOT / "cli" / "windows" / "ShipGlows.RuntimeFiles.json").read_text(encoding="utf-8"))
        self.assertIn("shared_capabilities.py", runtime_files["tools"])

    def test_schema_catalog_and_runner_expose_three_read_only_ops(self) -> None:
        by_op = {spec.operation_id: spec for spec in COMMAND_SPECS}
        for op_id in ("capabilities.search", "capabilities.impact", "capabilities.audit"):
            self.assertIn(op_id, by_op)
            spec = by_op[op_id]
            self.assertTrue(static_read_only(spec), f"{op_id} must be statically read-only")
            self.assertEqual(spec.execution_target["script"], "tools/shared_capabilities.py")

        audit_spec = by_op["capabilities.audit"]
        audit_props = audit_spec.input_schema["properties"]
        for opt in ("engine", "severity", "category", "kind"):
            self.assertIn(opt, audit_props)

        runner = (REPO_ROOT / "cli" / "contract" / "runner.py").read_text(encoding="utf-8")
        for op_id in ("capabilities.search", "capabilities.impact", "capabilities.audit"):
            self.assertIn(f'op == "{op_id}"', runner)
        for flag in ('"--engine=', '"--severity=', '"--category=', '"--kind='):
            self.assertIn(flag.strip('"'), runner)

    def test_codebase_mcp_registers_shared_capabilities_tools(self) -> None:
        server = (REPO_ROOT / "tools" / "codebase-mcp" / "server.py").read_text(encoding="utf-8")
        self.assertIn('name="shared_capabilities_search"', server)
        self.assertIn('name="shared_capabilities_impact"', server)


if __name__ == "__main__":
    unittest.main()
