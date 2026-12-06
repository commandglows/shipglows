#!/usr/bin/env python3
"""Unit and integration tests for tools/security_pattern_probe.py."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools import security_pattern_probe as probe


def _write(root: Path, rel: str, content: str) -> Path:
    target = root / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")
    return target


def _git(root: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", "-C", str(root), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    return proc.stdout.strip()


class SecurityPatternProbeTests(unittest.TestCase):
    def _scan_one(self, rel: str, content: str) -> tuple[list[dict], list[dict]]:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write(root, rel, content)
            payload = probe.run_scan(root, paths=[rel])
            return payload["findings"], payload["suppressed"]

    def test_01_shell_command_injection_tp_and_sn(self) -> None:
        for rel, bad in (
            ("api/runner.py", "import subprocess\ndef run(cmd):\n    return subprocess.run(cmd, shell=True)\n"),
            ("api/sysrun.py", "import os\ndef run(cmd):\n    return os.system(cmd)\n"),
            ("api/exec.ts", "import { exec } from 'node:child_process';\nexport function f(x: string) { return exec(`ls ${x}`); }\n"),
            ("scripts/open.ps1", 'cmd /c start "" "$oauth_url"\n'),
        ):
            findings, _ = self._scan_one(rel, bad)
            self.assertTrue(any(f["signal"] == "shell_command_injection" and f["severity"] == "critical" for f in findings), rel)

        for rel, good in (
            ("api/runner.py", "import subprocess\ndef run(arg):\n    return subprocess.run(['ls', arg], shell=False)\n"),
            ("api/exec.ts", "import { execFile } from 'node:child_process';\nexport function f(x: string) { return execFile('ls', [x]); }\n"),
            ("scripts/open.ps1", "Start-Process -- $env:SHIPGLOWS_OAUTH_URL\n"),
        ):
            findings, _ = self._scan_one(rel, good)
            self.assertEqual([f for f in findings if f["signal"] == "shell_command_injection"], [], rel)

    def test_02_git_option_injection_tp_and_sn(self) -> None:
        for rel, bad in (
            ("api/git_sync.py", "import subprocess\ndef clone_it(url, dest):\n    subprocess.run(['git', 'clone', url, dest])\n"),
            ("api/git_cfg.py", "import subprocess\ndef status_it(opt):\n    subprocess.run(['git', '-c', opt, 'status'])\n"),
            ("scripts/clone.sh", 'git clone "$repo_url" "$dest_dir"\n'),
        ):
            findings, _ = self._scan_one(rel, bad)
            self.assertTrue(any(f["signal"] == "git_option_injection" and f["severity"] == "critical" for f in findings), rel)

        for rel, good in (
            ("api/git_sync.py", "import subprocess\ndef clone_it(url, dest):\n    subprocess.run(['git', 'clone', '--', url, dest])\n"),
            ("scripts/clone.sh", 'git clone -- "$repo_url" "$dest_dir"\n'),
        ):
            findings, _ = self._scan_one(rel, good)
            self.assertEqual([f for f in findings if f["signal"] == "git_option_injection"], [], rel)

    def test_03_unconfined_path_access_tp_and_sn(self) -> None:
        bad_py = "from pathlib import Path\ndef read_repo(local_repo_path: str):\n    return Path(local_repo_path).read_text()\n"
        good_py = (
            "from pathlib import Path\nBASE = Path('/srv/repos').resolve()\n"
            "def read_repo(local_repo_path: str):\n    p = Path(local_repo_path).resolve()\n"
            "    if not p.is_relative_to(BASE): raise ValueError('escape')\n    return p.read_text()\n"
        )
        findings, _ = self._scan_one("api/repo_service.py", bad_py)
        self.assertTrue(any(f["signal"] == "unconfined_path_access" and f["severity"] == "critical" for f in findings))
        findings_good, _ = self._scan_one("api/repo_service.py", good_py)
        self.assertEqual([f for f in findings_good if f["signal"] == "unconfined_path_access"], [])

    def test_04_ssrf_unvalidated_fetch_tp_and_sn(self) -> None:
        bad_py = "import requests\ndef preview(target_url: str):\n    return requests.get(target_url)\n"
        bad_ts = "export async function fetchPreview(url: string) {\n  return fetch(url);\n}\n"
        good_py = (
            "import requests\ndef is_safe_url(u: str) -> bool:\n    return u.startswith('https://example.com/')\n"
            "def preview(target_url: str):\n    assert is_safe_url(target_url)\n    return requests.get(target_url)\n"
        )
        good_const = "import requests\ndef health():\n    return requests.get('https://api.example.com/health')\n"
        for rel, code in (("api/preview.py", bad_py), ("convex/actions.ts", bad_ts)):
            findings, _ = self._scan_one(rel, code)
            self.assertTrue(any(f["signal"] == "ssrf_unvalidated_fetch" for f in findings), rel)
        for rel, code in (("api/preview.py", good_py), ("api/health.py", good_const)):
            findings, _ = self._scan_one(rel, code)
            self.assertEqual([f for f in findings if f["signal"] == "ssrf_unvalidated_fetch"], [], rel)

    def test_05_unsafe_html_sink_tp_and_sn(self) -> None:
        for rel, bad in (
            ("src/components/Card.astro", "<div set:html={userBio} />\n"),
            ("src/components/Rich.vue", '<template><div v-html="bio"></div></template>\n'),
            ("src/ui/render.ts", "export function show(el: HTMLElement, html: string) { el.innerHTML = html; }\n"),
        ):
            findings, _ = self._scan_one(rel, bad)
            self.assertTrue(any(f["signal"] == "unsafe_html_sink" for f in findings), rel)

        for rel, good in (
            ("src/components/Card.astro", "<div set:html={sanitizeHtml(userBio)} />\n"),
            ("src/ui/render.ts", 'export function clear(el: HTMLElement) { el.innerHTML = ""; }\n'),
        ):
            findings, _ = self._scan_one(rel, good)
            self.assertEqual([f for f in findings if f["signal"] == "unsafe_html_sink"], [], rel)

    def test_06_remote_image_autoload_tp_and_sn(self) -> None:
        bad = "Widget buildTicket(String md) => MarkdownBody(data: md);\n"
        good = "Widget buildTicket(String md) => MarkdownBody(data: md, imageBuilder: _blockedImageBuilder);\n"
        findings, _ = self._scan_one("lib/support/ticket_viewer.dart", bad)
        self.assertTrue(any(f["signal"] == "remote_image_autoload" for f in findings))
        findings_good, _ = self._scan_one("lib/support/ticket_viewer.dart", good)
        self.assertEqual([f for f in findings_good if f["signal"] == "remote_image_autoload"], [])

    def test_07_fail_open_security_catch_tp_and_sn(self) -> None:
        bad_dart = "Future<bool> isUnlocked() async {\n  try {\n    return await checkPin();\n  } catch (_) {\n    return true;\n  }\n}\n"
        good_dart = "Future<bool> isUnlocked() async {\n  try {\n    return await checkPin();\n  } catch (_) {\n    return false;\n  }\n}\n"
        bad_py = "def verify_pin(pin):\n    try:\n        return check(pin)\n    except Exception:\n        return True\n"
        good_py = "def verify_pin(pin):\n    try:\n        return check(pin)\n    except Exception:\n        return False\n"
        for rel, code in (("lib/services/app_lock.dart", bad_dart), ("services/auth_verify.py", bad_py)):
            findings, _ = self._scan_one(rel, code)
            self.assertTrue(any(f["signal"] == "fail_open_security_catch" for f in findings), rel)
        for rel, code in (("lib/services/app_lock.dart", good_dart), ("services/auth_verify.py", good_py)):
            findings, _ = self._scan_one(rel, code)
            self.assertEqual([f for f in findings if f["signal"] == "fail_open_security_catch"], [], rel)

    def test_08_shared_secure_storage_wipe_tp_and_sn(self) -> None:
        bad1 = "final storage = const FlutterSecureStorage();\nFuture<void> clear() => storage.deleteAll();\n"
        bad2 = "final storage = FlutterSecureStorage(aOptions: AndroidOptions(resetOnError: true));\n"
        good = "final storage = const FlutterSecureStorage();\nFuture<void> clear() => storage.delete(key: 'session_token');\n"
        for bad in (bad1, bad2):
            findings, _ = self._scan_one("lib/session_store.dart", bad)
            self.assertTrue(any(f["signal"] == "shared_secure_storage_wipe" for f in findings))
        findings_good, _ = self._scan_one("lib/session_store.dart", good)
        self.assertEqual([f for f in findings_good if f["signal"] == "shared_secure_storage_wipe"], [])

    def test_09_client_trusted_identity_or_email_entitlement_tp_and_sn(self) -> None:
        bad_meta = "export function isAdmin(user: any) { return user.unsafeMetadata?.role === 'admin'; }\n"
        good_meta = "export function isAdmin(user: any) { return user.publicMetadata?.role === 'admin'; }\n"
        bad_convex = "export const getNote = query({\n  args: { userId: v.string() },\n  handler: async (ctx, args) => ctx.db.get(args.userId),\n});\n"
        good_convex = "export const getNote = query({\n  args: { noteId: v.id('notes') },\n  handler: async (ctx, args) => { const id = await ctx.auth.getUserIdentity(); return id; },\n});\n"
        bad_email = "export function grantByEmail(user: any) { return db.query('subs').withIndex('by_email', q => q.eq('email', user.email)); }\n"
        good_email = "export function grantByEmail(user: any) { if (!user.emailVerified) throw new Error('unverified'); return db.query('subs').withIndex('by_email', q => q.eq('email', user.email)); }\n"

        for rel, code in (
            ("src/auth/role.ts", bad_meta),
            ("convex/notes.ts", bad_convex),
            ("src/billing/entitlements.ts", bad_email),
        ):
            findings, _ = self._scan_one(rel, code)
            self.assertTrue(any(f["signal"] == "client_trusted_identity_or_email_entitlement" for f in findings), rel)

        for rel, code in (
            ("src/auth/role.ts", good_meta),
            ("convex/notes.ts", good_convex),
            ("src/billing/entitlements.ts", good_email),
        ):
            findings, _ = self._scan_one(rel, code)
            self.assertEqual([f for f in findings if f["signal"] == "client_trusted_identity_or_email_entitlement"], [], rel)

    def test_10_unsigned_webhook_or_payment_tp_and_sn(self) -> None:
        bad_wh = "export async function POST(req: Request) {\n  const body = await req.json();\n  return Response.json(body);\n}\n"
        good_wh = "export async function POST(req: Request) {\n  const evt = stripe.webhooks.constructEvent(await req.text(), sig, secret);\n  return Response.json(evt);\n}\n"
        bad_mollie = "def callback(order_id: str, status: str):\n    if status == 'paid':\n        mark_order_paid(order_id)\n"
        good_mollie = "def callback(payment_id: str):\n    payment = mollie_client.payments.get(payment_id)\n    if payment.is_paid():\n        mark_order_paid(payment.metadata['order_id'])\n"

        for rel, code in (("api/stripe_webhook.ts", bad_wh), ("api/mollie_callback.py", bad_mollie)):
            findings, _ = self._scan_one(rel, code)
            self.assertTrue(any(f["signal"] == "unsigned_webhook_or_payment" for f in findings), rel)
        for rel, code in (("api/stripe_webhook.ts", good_wh), ("api/mollie_callback.py", good_mollie)):
            findings, _ = self._scan_one(rel, code)
            self.assertEqual([f for f in findings if f["signal"] == "unsigned_webhook_or_payment"], [], rel)

    def test_11_ci_secret_or_supply_chain_tp_and_sn(self) -> None:
        bad_wf = (
            "name: Deploy\n"
            "on: [pull_request_target]\n"
            "env:\n"
            "  GLOBAL_TOKEN: ${{ secrets.GLOBAL_TOKEN }}\n"
            "jobs:\n"
            "  build:\n"
            "    runs-on: ubuntu-latest\n"
            "    steps:\n"
            "      - uses: actions/checkout@v4\n"
            "        with:\n"
            "          ref: ${{ github.event.pull_request.head.sha }}\n"
            "      - env:\n"
            "          SSH_A: ${{ secrets.SSH_KEY_A }}\n"
            "          SSH_B: ${{ secrets.SSH_KEY_B }}\n"
            "        run: echo deploy\n"
        )
        good_wf = (
            "name: CI\n"
            "on: [workflow_dispatch]\n"
            "permissions:\n"
            "  contents: read\n"
            "jobs:\n"
            "  test:\n"
            "    runs-on: ubuntu-latest\n"
            "    steps:\n"
            "      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1\n"
            "        with:\n"
            "          persist-credentials: false\n"
            "      - env:\n"
            "          DEPLOY_SSH_KEY: ${{ secrets.DEPLOY_SSH_KEY }}\n"
            "        run: echo ok\n"
        )
        findings, _ = self._scan_one(".github/workflows/deploy.yml", bad_wf)
        ci_hits = [f for f in findings if f["signal"] == "ci_secret_or_supply_chain"]
        self.assertGreaterEqual(len(ci_hits), 4)

        findings_good, _ = self._scan_one(".github/workflows/ci.yml", good_wf)
        self.assertEqual([f for f in findings_good if f["signal"] == "ci_secret_or_supply_chain"], [])

    def test_12_unpinned_mcp_runner_tp_and_sn(self) -> None:
        bad_mcp = '{\n  "mcpServers": {\n    "fs": {"command": "npx", "args": ["-y", "@modelcontextprotocol/server-filesystem"]},\n    "py": {"command": "uvx", "args": ["mcp-server-git@latest"]}\n  }\n}\n'
        good_mcp = '{\n  "mcpServers": {\n    "fs": {"command": "npx", "args": ["-y", "@modelcontextprotocol/server-filesystem@1.2.3"]},\n    "py": {"command": "uvx", "args": ["mcp-server-git==0.4.1"]}\n  }\n}\n'
        findings, _ = self._scan_one(".mcp.json", bad_mcp)
        self.assertEqual(len([f for f in findings if f["signal"] == "unpinned_mcp_runner"]), 2)
        findings_good, _ = self._scan_one(".mcp.json", good_mcp)
        self.assertEqual([f for f in findings_good if f["signal"] == "unpinned_mcp_runner"], [])

    def test_13_sensitive_page_tracker_or_tls_cors_tp_and_sn(self) -> None:
        bad_tracker = '<script defer src="https://plausible.io/js/script.js"></script>\n'
        good_tracker = '<main>Ressources aide</main>\n'
        bad_cors = 'app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=True)\n'
        good_cors = 'app.add_middleware(CORSMiddleware, allow_origins=["https://app.example.com"], allow_credentials=True)\n'
        bad_tls = 'requests.get("https://api.example.com", verify=False)\n'
        good_tls = 'requests.get("https://api.example.com", timeout=5)\n'

        for rel, code in (
            ("src/pages/violence-aide.astro", bad_tracker),
            ("api/main.py", bad_cors),
            ("api/client.py", bad_tls),
        ):
            findings, _ = self._scan_one(rel, code)
            self.assertTrue(any(f["signal"] == "sensitive_page_tracker_or_tls_cors" for f in findings), rel)

        for rel, code in (
            ("src/pages/violence-aide.astro", good_tracker),
            ("api/main.py", good_cors),
            ("api/client.py", good_tls),
        ):
            findings, _ = self._scan_one(rel, code)
            self.assertEqual([f for f in findings if f["signal"] == "sensitive_page_tracker_or_tls_cors"], [], rel)

    def test_14_incomplete_diagnostic_redaction_tp_and_sn(self) -> None:
        bad = "import re\ndef scrub(txt: str) -> str:\n    return re.sub(r'Bearer\\s+\\S+', 'Bearer [REDACTED]', txt)\n"
        good = (
            "import re\ndef scrub(txt: str) -> str:\n"
            "    txt = re.sub(r'Bearer\\s+\\S+', 'Bearer [REDACTED]', txt)\n"
            "    return re.sub(r'\"(access_token|api_key|secret)\"\\s*:\\s*\"[^\"]+\"', r'\"\\1\":\"[REDACTED]\"', txt)\n"
        )
        findings, _ = self._scan_one("services/diagnostics_redact.py", bad)
        self.assertTrue(any(f["signal"] == "incomplete_diagnostic_redaction" for f in findings))
        findings_good, _ = self._scan_one("services/diagnostics_redact.py", good)
        self.assertEqual([f for f in findings_good if f["signal"] == "incomplete_diagnostic_redaction"], [])

    def test_15_repo_supply_chain_hygiene_tp_and_sn(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write(root, "package.json", '{"name": "demo"}\n')
            payload = probe.run_scan(root)
            subs = {f.get("sub_signal") for f in payload["findings"] if f["signal"] == "repo_supply_chain_hygiene"}
            self.assertEqual(subs, {"missing_release_age_cooldown", "missing_secret_scan_guard"})

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write(root, "package.json", '{"name": "demo"}\n')
            _write(root, "pnpm-workspace.yaml", "minimumReleaseAge: 1440\n")
            _write(root, ".gitleaks.toml", 'title = "gitleaks"\n')
            payload = probe.run_scan(root)
            self.assertEqual([f for f in payload["findings"] if f["signal"] == "repo_supply_chain_hygiene"], [])

    def test_diff_mode_commit_and_worktree_plus_fail_on(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _git(root, "init")
            _git(root, "config", "user.email", "ci@example.com")
            _git(root, "config", "user.name", "CI")
            _write(root, "api/existing.py", "import os\ndef old(c):\n    os.system(c)\n")
            _git(root, "add", ".")
            _git(root, "commit", "-m", "base")
            base_sha = _git(root, "rev-parse", "HEAD")

            # Clean worktree diff against HEAD has 0 new findings
            clean_diff = probe.run_diff(root, base="HEAD")
            self.assertEqual(clean_diff["findings"], [])

            # Add new vulnerability in working tree -> detected by diff
            _write(root, "api/new_endpoint.py", "import subprocess\ndef run(c):\n    return subprocess.run(c, shell=True)\n")
            wt_diff = probe.run_diff(root, base="HEAD")
            self.assertEqual(len(wt_diff["findings"]), 1)
            self.assertEqual(wt_diff["findings"][0]["path"], "api/new_endpoint.py")
            self.assertEqual(wt_diff["findings"][0]["signal"], "shell_command_injection")

            # Commit and check base..head diff
            _git(root, "add", ".")
            _git(root, "commit", "-m", "add bad endpoint")
            head_sha = _git(root, "rev-parse", "HEAD")
            commit_diff = probe.run_diff(root, base=base_sha, head=head_sha)
            self.assertEqual(len(commit_diff["findings"]), 1)

            # CLI exit code 1 on --fail-on high when triggered, 0 on clean
            proc = subprocess.run(
                [sys.executable, str(ROOT / "tools/security_pattern_probe.py"), "--project-root", str(root), "diff", "--base", base_sha, "--head", head_sha, "--fail-on", "high"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 1)

    def test_inline_suppression_requires_non_empty_reason(self) -> None:
        with_reason = "import subprocess\ndef f(x):\n    return subprocess.run(x, shell=True)  # sg-security-ok: fixed internal constant\n"
        empty_reason = "import subprocess\ndef f(x):\n    return subprocess.run(x, shell=True)  # sg-security-ok:\n"
        findings_sup, suppressed = self._scan_one("api/ok.py", with_reason)
        self.assertEqual(findings_sup, [])
        self.assertEqual(len(suppressed), 1)
        self.assertEqual(suppressed[0]["reason_present"], True)

        findings_bare, suppressed_bare = self._scan_one("api/bare.py", empty_reason)
        self.assertEqual(len(findings_bare), 1)
        self.assertEqual(suppressed_bare, [])

    def test_privacy_boundary_never_emits_secrets_or_abs_paths(self) -> None:
        sentinel_secret = "sk_live_FAKE_SENTINEL_998877"
        sentinel_url = "https://secret.example/callback?token=XYZ_PRIV_001"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write(
                root,
                "api/leak_source.py",
                f'import requests\nKEY = "{sentinel_secret}"\ndef go(u="{sentinel_url}"):\n    return requests.get(u, verify=False)  # sg-security-ok: {sentinel_secret}\n',
            )
            _write(root, "api/bad_cmd.py", f'import os\nos.system("{sentinel_secret}")\n')
            payload = probe.run_scan(root)
            rendered_json = json.dumps(payload)
            rendered_md = probe.format_markdown(payload)
            for rendered in (rendered_json, rendered_md):
                self.assertNotIn(sentinel_secret, rendered)
                self.assertNotIn(sentinel_url, rendered)
                self.assertNotIn(str(root.resolve()), rendered)

    def test_shipglows_repo_smoke_scan_is_clean_of_test_and_doc_noise(self) -> None:
        payload = probe.run_scan(ROOT)
        paths = [f["path"] for f in payload["findings"]]
        for p in paths:
            self.assertFalse(p.startswith("skills/"), p)
            self.assertFalse(p.startswith("shipglows_data/"), p)
            self.assertFalse(p.startswith("tools/test_"), p)
        self.assertEqual(payload["summary"]["high"], 0, [f for f in payload["findings"] if f["severity"] == "high"])


if __name__ == "__main__":
    unittest.main()
