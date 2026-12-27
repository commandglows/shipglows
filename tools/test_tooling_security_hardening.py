#!/usr/bin/env python3
"""Deferred security and reliability regression tests for ShipGlows CLI and tooling."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from cli.contract.runner import _build_python_args, invoke_operation  # noqa: E402
from cli.contract.schema_catalog import resolve_command_spec  # noqa: E402
from cli.environment import core as env_core  # noqa: E402
from cli.environment import windows_tauri_backend as win_tauri  # noqa: E402


class RunnerSecurityHardeningTests(unittest.TestCase):
    def test_build_python_args_prevents_option_injection(self) -> None:
        search_spec = resolve_command_spec("web.search")
        search_args, _ = _build_python_args(search_spec, {"queries": ["--evil-flag"]})
        self.assertIn("--query=--evil-flag", search_args)

        doc_spec = resolve_command_spec("doc.inspect")
        doc_args, _ = _build_python_args(doc_spec, {"file": "-flag.md", "sections": ["-sec"]})
        self.assertEqual(doc_args[-2:], ["--", "-flag.md"])
        self.assertIn("--section=-sec", doc_args)

        wf_start_spec = resolve_command_spec("workflow.start")
        wf_args, _ = _build_python_args(wf_start_spec, {"goal": "-not-a-flag", "dry_run": True})
        self.assertIn("--dry-run", wf_args)
        self.assertEqual(wf_args[-2:], ["--", "-not-a-flag"])

        wf_status_spec = resolve_command_spec("workflow.status")
        status_args, _ = _build_python_args(wf_status_spec, {"run_id": "-h"})
        self.assertEqual(status_args[-2:], ["--", "-h"])

    def test_invoke_operation_handles_missing_cwd_and_oserror(self) -> None:
        with patch("cli.contract.runner._managed_pwsh_path", return_value=sys.executable), \
                patch("cli.contract.runner._build_windows_ps_args", return_value=(["status"], str(ROOT / "missing-dir-xyz"))):
            env, rc = invoke_operation("stack.scan", {"project": str(ROOT)})
            self.assertEqual(rc, 1)
            self.assertEqual(env["error"]["code"], "INVALID_PARAM")

        with patch("cli.contract.runner._run_with_timeout", side_effect=OSError("boom")):
            env, rc = invoke_operation("workflow.catalog", {})
            self.assertEqual(rc, 1)
            self.assertEqual(env["error"]["code"], "UNAVAILABLE")
            self.assertFalse(env["error"]["details"]["outcome_unknown"])

        with patch("cli.contract.runner._run_with_timeout", side_effect=OSError("broken pipe")):
            env_wr, rc_wr = invoke_operation(
                "doc.apply",
                {"file": "README.md", "base_sha256": "a" * 64, "ops_file": "ops.json"},
            )
            self.assertEqual(rc_wr, 1)
            self.assertEqual(env_wr["error"]["code"], "UNAVAILABLE")
            self.assertTrue(env_wr["error"]["details"]["outcome_unknown"])


class EnvironmentSecurityHardeningTests(unittest.TestCase):
    def test_bounded_native_files_skips_windows_junctions(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            junction_dir = root / "linked"
            junction_dir.mkdir()
            (junction_dir / "package.json").write_text("{}", encoding="utf-8")
            (root / "package.json").write_text("{}", encoding="utf-8")

            orig = env_core._is_reparse_or_symlink

            def fake_reparse(path: Path) -> bool:
                if path == junction_dir:
                    return True
                return orig(path)

            with patch.object(env_core, "_is_reparse_or_symlink", side_effect=fake_reparse):
                found = env_core._bounded_native_files(root)
            self.assertEqual(found, [root / "package.json"])

    def test_redact_masks_non_http_uris_stripe_keys_and_pem_blocks(self) -> None:
        fake_sk = "sk_live_" + "1234567890abcdef"
        fake_pem = "-----BEGIN EC PRIVATE KEY-----\nMHcCAQEEI\n-----END EC PRIVATE KEY-----"
        cleaned = env_core.redact({
            "pg": "postgresql://svc:pgsecret@db.local:5432/app",
            "redis": "redis://:redispass@cache.local:6379/0",
            "stripe": f"error with {fake_sk}",
            "pem": fake_pem,
        })
        serialized = json.dumps(cleaned)
        for secret in ("pgsecret", "redispass", fake_sk, "MHcCAQEEI"):
            self.assertNotIn(secret, serialized)
        self.assertIn("[REDACTED]", serialized)

    def test_resolve_project_reference_blocks_reserved_ads_and_del(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for bad in ("CON", "sub/NUL.txt", "file.txt:ads", "bad\x7fname.json"):
                with self.subTest(reference=bad):
                    with self.assertRaises(env_core.ContractError):
                        env_core.resolve_project_reference(root, bad)

    def test_resolve_managed_powershell_rejects_symlink_before_resolve(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            profile = Path(tmp)
            pwsh_dir = profile / ".shipglows" / "toolchains" / "powershell" / "7.6.5" / "win-x64"
            pwsh_dir.mkdir(parents=True)
            real_pwsh = pwsh_dir / "pwsh.exe"
            real_pwsh.write_bytes(b"MZ")
            link_pwsh = profile / "link_pwsh.exe"
            try:
                os.symlink(real_pwsh, link_pwsh)
            except OSError as exc:
                self.skipTest(f"OS does not permit symlinks without elevation: {exc}")
            with patch.dict(os.environ, {"USERPROFILE": str(profile), "SHIPGLOWS_MANAGED_PWSH": ""}):
                resolved = win_tauri.resolve_managed_powershell(str(link_pwsh))
            self.assertEqual(resolved, str(real_pwsh.resolve()))

            # Directly passing only the symlink with no fallback must return empty string.
            with patch.dict(os.environ, {"USERPROFILE": str(profile), "SHIPGLOWS_MANAGED_PWSH": ""}), \
                    patch.object(win_tauri, "_registry_managed_powershell", return_value=""), \
                    patch.object(win_tauri, "_fallback_managed_powershell", return_value=""):
                self.assertEqual(win_tauri.resolve_managed_powershell(str(link_pwsh)), "")


class CrossPlatformStaticGuardTests(unittest.TestCase):
    def test_windows_disk_hygiene_invariants(self) -> None:
        text = (ROOT / "cli" / "windows" / "ShipGlows.DiskHygiene.psm1").read_text(encoding="utf-8")
        self.assertIn("System.IO.EnumerationOptions", text)
        self.assertIn("Test-SgHasReparseAncestor", text)
        self.assertIn("Remove-SgSafeDirectoryTree", text)
        self.assertNotIn("Remove-Item -LiteralPath $full -Recurse -Force", text)
        self.assertIn("if ($null -ne $measured.Sum)", text)

    def test_api_proxy_invariants(self) -> None:
        text = (ROOT / "cli" / "windows" / "ShipGlows.ApiProxy.cjs").read_text(encoding="utf-8")
        self.assertIn("parseRequestUrl", text)
        self.assertIn("isInsideRoot", text)
        self.assertIn("Object.create(null)", text)
        self.assertIn("FORBIDDEN_PUBLIC_ENV_NAMES", text)
        self.assertIn("WINDOWS_RESERVED_DEVICE_NAMES", text)
        self.assertIn("req.pause();", text)
        self.assertNotIn("req.destroy();", text)
        self.assertIn("/[\\r\\n]/.test(key)", text)

    def test_codex_mcp_invariants(self) -> None:
        text = (ROOT / "cli" / "windows" / "ShipGlows.CodexMcp.psm1").read_text(encoding="utf-8")
        self.assertIn("Assert-SgNotReparsePoint", text)
        self.assertIn("[\\x00-\\x1f\\x7f]", text)
        self.assertIn("[regex]::Replace($value, '\\\\([\\\\\"])', '$1')", text)

    def test_secret_run_invariants(self) -> None:
        text = (ROOT / "cli" / "windows" / "ShipGlows.SecretRun.ps1").read_text(encoding="utf-8")
        self.assertIn("Format-SgWin32Arg", text)
        self.assertIn("$PSVersionTable.PSVersion.Major -ge 6", text)
        self.assertIn("$blockedEnvNames", text)
        self.assertIn("$resolvedSecretsFile", text)
        self.assertIn("[\\r\\n\\0]", text)

    def test_bash_secret_storage_invariants(self) -> None:
        text = (ROOT / "cli" / "lib" / "07-selection-secrets-logging-validation.sh").read_text(encoding="utf-8")
        self.assertIn('ENVIRON["SHIPGLOWS_SECRET_VALUE"]', text)
        self.assertNotIn('awk -v key="$key" -v value="$value"', text)
        self.assertIn('Refusing symlinked secrets path', text)
        self.assertIn("printf '%s\\n' \"${line#*=}\"", text)

    def test_sync_skills_ps1_invariants(self) -> None:
        text = (ROOT / "tools" / "shipglows_sync_skills.ps1").read_text(encoding="utf-8")
        self.assertIn("$Item.Directory.FullName", text)
        self.assertIn("[IO.File]::Replace($tempManifest, $manifestPath", text)
        self.assertIn("Refusing to update Gemini skills manifest through a symlink or junction", text)


if __name__ == "__main__":
    unittest.main()
