#!/usr/bin/env python3
"""Unit and integration tests for tools/pre_commit_security_gate.py."""

from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools import pre_commit_security_gate as gate


def _git(cwd: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", "-C", str(cwd), "-c", "core.hooksPath=.git/hooks-disabled", *args],
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    return proc.stdout.strip()


def _init_repo(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)
    _git(path, "init", "-b", "main")
    _git(path, "config", "user.email", "test@example.com")
    _git(path, "config", "user.name", "Test User")
    (path / "README.md").write_text("init\n", encoding="utf-8")
    _git(path, "add", "README.md")
    _git(path, "commit", "-m", "init")


class PreCommitSecurityGateTests(unittest.TestCase):
    def test_sensitive_filenames_and_safe_exceptions(self) -> None:
        for bad in (
            ".env",
            ".env.local",
            ".env.production",
            "apps/web/.env",
            "certs/server.pem",
            "keys/signing.key",
            "secrets/cert.p12",
            "ssh/id_ed25519",
            "config/google-service-account.json",
            "creds/api-credentials.json",
        ):
            self.assertTrue(gate.is_sensitive_filename(bad), bad)

        for good in (
            ".env.example",
            ".env.sample",
            ".env.template",
            "app/.env.example",
            "secrets/dev.sops.env",
            "secrets/prod.sops.yaml",
            "fixtures/.env.local",
            "tests/fixtures/credentials.json",
            "src/index.ts",
        ):
            self.assertFalse(gate.is_sensitive_filename(good), good)

    def test_hardcoded_secrets_and_client_env_vars(self) -> None:
        secret_val = "SuperSecretEncryptionKeyValue9988"
        diff = (
            "diff --git a/src/crypto.ts b/src/crypto.ts\n"
            "+++ b/src/crypto.ts\n"
            "@@ -0,0 +1,4 @@\n"
            f'+export const ENCRYPTION_KEY = "{secret_val}";\n'
            '+const k = "sk-proj-RealLookingToken1234567890abcd";\n'
            "+const pub = import.meta.env.PUBLIC_ENCRYPTION_KEY;\n"
            "+const sup = import.meta.env.VITE_SERVICE_ROLE_KEY;\n"
            "diff --git a/app/lib/config.dart b/app/lib/config.dart\n"
            "+++ b/app/lib/config.dart\n"
            "@@ -0,0 +1,1 @@\n"
            "+const k = String.fromEnvironment('ENCRYPTION_KEY');\n"
        )
        findings = gate.scan_staged_diff(["src/crypto.ts", "app/lib/config.dart"], diff)
        sub_signals = {f.sub_signal for f in findings}
        self.assertIn("hardcoded_secret_or_encryption_key_literal", sub_signals)
        self.assertIn("live_provider_token_prefix", sub_signals)
        self.assertIn("web_public_env_secret", sub_signals)
        self.assertIn("flutter_define_secret", sub_signals)

        # Privacy boundary: raw secret values must never appear in serialized findings or formatted text
        payload = {"status": "blocked", "staged_files": 2, "findings": [f.to_dict() for f in findings]}
        rendered = json.dumps(payload) + gate.format_text(payload)
        self.assertNotIn(secret_val, rendered)
        self.assertNotIn("RealLookingToken1234567890abcd", rendered)

    def test_allowed_public_keys_placeholders_and_suppressions(self) -> None:
        diff = (
            "diff --git a/src/public.ts b/src/public.ts\n"
            "+++ b/src/public.ts\n"
            "@@ -0,0 +1,6 @@\n"
            "+const clerk = import.meta.env.PUBLIC_CLERK_PUBLISHABLE_KEY;\n"
            "+const anon = import.meta.env.VITE_SUPABASE_ANON_KEY;\n"
            "+const turnstile = import.meta.env.NEXT_PUBLIC_SITE_KEY;\n"
            '+const placeholder = { ENCRYPTION_KEY: "your_encryption_key_here" };\n'
            '+const ok = { ENCRYPTION_KEY: "intentional-nonprod-test-key" }; // sg-security-ok: nonprod-fixture\n'
            "+// const ENCRYPTION_KEY = 'commented-out-literal-example';\n"
            "diff --git a/app/lib/audio_config.dart b/app/lib/audio_config.dart\n"
            "+++ b/app/lib/audio_config.dart\n"
            "@@ -0,0 +1,1 @@\n"
            "+const freesound = String.fromEnvironment('FREESOUND_API_KEY');\n"
        )
        findings = gate.scan_staged_diff(["src/public.ts", "app/lib/audio_config.dart"], diff)
        self.assertEqual(findings, [])

    def test_shipglows_secret_prefixes_blocked_and_entity_ids_allowed(self) -> None:
        fake_sg_live = "sg_live_" + "AbCdEf1234567890"
        fake_sg_hook = "sg_hook_" + "ZyXwVu9876543210"
        fake_opr = "opr_live_" + "1234abcd"
        pem_hdr = "-----BEGIN " + "OPENSSH PRIVATE KEY-----"
        diff = (
            "diff --git a/src/tokens.ts b/src/tokens.ts\n"
            "+++ b/src/tokens.ts\n"
            "@@ -0,0 +1,7 @@\n"
            f'+const a = "{fake_sg_live}";\n'
            f'+const b = "{fake_sg_hook}";\n'
            f'+const c = "{fake_opr}";\n'
            f'+const d = "{pem_hdr}";\n'
            '+const taskId = "task_01JXYZ1234567890ABCDEF";\n'
            '+const feedbackId = "fb_01JXYZ1234567890ABCDEF";\n'
            '+const shortHint = "sg_live_short";\n'
        )
        findings = gate.scan_staged_diff(["src/tokens.ts"], diff)
        self.assertEqual(len(findings), 4, findings)
        self.assertEqual(
            {f.sub_signal for f in findings},
            {"live_provider_token_prefix", "private_key_block"},
        )
        self.assertEqual([f.line for f in findings], [1, 2, 3, 4])
        rendered = json.dumps([f.to_dict() for f in findings])
        for secret in (fake_sg_live, fake_sg_hook, fake_opr, pem_hdr):
            self.assertNotIn(secret, rendered)

    def test_real_git_repo_staged_only_delta_and_bypass(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"
            _init_repo(repo)

            # Commit an existing untouched line using --no-verify equivalent (direct git commit)
            src = repo / "src"
            src.mkdir()
            app_ts = src / "app.ts"
            app_ts.write_text('const OLD_KEY = "legacy_preexisting_secret_value";\nexport const ok = 1;\n', encoding="utf-8")
            _git(repo, "add", "src/app.ts")
            _git(repo, "commit", "-m", "baseline")

            # Modify only an unrelated clean line: untouched pre-existing secret line is NOT re-flagged
            app_ts.write_text('const OLD_KEY = "legacy_preexisting_secret_value";\nexport const ok = 2;\n', encoding="utf-8")
            _git(repo, "add", "src/app.ts")
            rc, payload = gate.run_check(repo)
            self.assertEqual(rc, 0, payload)

            # Now stage a new hardcoded ENCRYPTION_KEY and a .env file -> blocked
            app_ts.write_text(
                'const OLD_KEY = "legacy_preexisting_secret_value";\n'
                'export const ENCRYPTION_KEY = "RealAppSecretKey123456";\n',
                encoding="utf-8",
            )
            (repo / ".env").write_text("OPENAI_API_KEY=sk-proj-fake\n", encoding="utf-8")
            _git(repo, "add", "src/app.ts", ".env")
            rc, payload = gate.run_check(repo)
            self.assertEqual(rc, 1)
            signals = {item["signal"] for item in payload["findings"]}
            self.assertIn("staged_sensitive_file", signals)
            self.assertIn("hardcoded_secret_or_encryption_key", signals)
            self.assertNotIn("RealAppSecretKey123456", json.dumps(payload) + gate.format_text(payload))

            # Explicit bypass env var passes with notice
            prev = os.environ.get(gate.BYPASS_ENV)
            os.environ[gate.BYPASS_ENV] = "verified incident recovery"
            try:
                rc, bypass_payload = gate.run_check(repo)
                self.assertEqual(rc, 0)
                self.assertEqual(bypass_payload["status"], "bypassed")
                self.assertIn("BYPASS active", gate.format_text(bypass_payload))
            finally:
                if prev is None:
                    os.environ.pop(gate.BYPASS_ENV, None)
                else:
                    os.environ[gate.BYPASS_ENV] = prev


if __name__ == "__main__":
    unittest.main()
