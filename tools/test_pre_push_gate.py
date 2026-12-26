#!/usr/bin/env python3
"""Unit tests for tools.pre_push_gate."""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from typing import Sequence

from tools import pre_push_gate as gate


def _git(cwd: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", "-C", str(cwd), "-c", "core.hooksPath=.git/hooks-disabled", *args],
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    return proc.stdout.strip()


def _init_git_repo(path: Path, with_origin: bool = False, bare_remote: Path | None = None) -> None:
    path.mkdir(parents=True, exist_ok=True)
    _git(path, "init", "-b", "main")
    _git(path, "config", "user.email", "test@example.com")
    _git(path, "config", "user.name", "Test User")
    (path / ".keep").write_text("init\n", encoding="utf-8")
    _git(path, "add", ".keep")
    _git(path, "commit", "-m", "init")
    if with_origin and bare_remote is not None:
        _git(path, "remote", "add", "origin", str(bare_remote))
        _git(path, "push", "-u", "origin", "main")


class PrePushGateTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _make_bare(self, name: str) -> Path:
        bare = self.root / "remotes" / f"{name}.git"
        bare.mkdir(parents=True, exist_ok=True)
        subprocess.run(["git", "init", "--bare", str(bare)], check=True, capture_output=True)
        return bare

    def test_flutter_transitive_engine_refs_lifecycle(self) -> None:
        app_eng_bare = self._make_bare("app-engine")
        email_eng_bare = self._make_bare("email-engine")

        app_eng = self.root / "shipglows-app-engine"
        _init_git_repo(app_eng, with_origin=True, bare_remote=app_eng_bare)
        (app_eng / "flutter" / "core").mkdir(parents=True)
        (app_eng / "flutter" / "core" / "pubspec.yaml").write_text("name: core\n", encoding="utf-8")
        _git(app_eng, "add", ".")
        _git(app_eng, "commit", "-m", "add core")
        _git(app_eng, "push", "origin", "main")
        app_eng_head = _git(app_eng, "rev-parse", "HEAD")

        email_eng = self.root / "shipglows-email-engine"
        _init_git_repo(email_eng, with_origin=True, bare_remote=email_eng_bare)
        (email_eng / "pkg").mkdir(parents=True)
        (email_eng / "pkg" / "pubspec.yaml").write_text(
            "name: email_pkg\ndependencies:\n  core:\n    path: ../../shipglows-app-engine/flutter/core\n",
            encoding="utf-8",
        )
        _git(email_eng, "add", ".")
        _git(email_eng, "commit", "-m", "add pkg")
        _git(email_eng, "push", "origin", "main")

        consumer = self.root / "my_app"
        _init_git_repo(consumer)
        (consumer / "app").mkdir(parents=True)
        (consumer / "app" / "pubspec.yaml").write_text(
            "name: my_app\ndependencies:\n  flutter:\n    sdk: flutter\n  email_pkg:\n    path: ../../shipglows-email-engine/pkg\n",
            encoding="utf-8",
        )
        _git(consumer, "add", ".")
        _git(consumer, "commit", "-m", "add app")

        # 1. Missing pin fails status and check when app is touched
        rc, msgs = gate.cmd_engine_refs("status", consumer)
        self.assertEqual(rc, 1)
        self.assertTrue(any("missing pin" in m for m in msgs))

        rc, errs = gate.run_check(
            consumer, explicit_changed_files=["app/lib/main.dart"], runner=lambda cmd, cwd: (0, "", "")
        )
        self.assertEqual(rc, 1)
        self.assertTrue(any("missing app-engine pin" in e for e in errs))

        # 2. Update pins both email-engine and transitive app-engine
        rc, _ = gate.cmd_engine_refs("update", consumer)
        self.assertEqual(rc, 0)
        rc, _ = gate.cmd_engine_refs("status", consumer)
        self.assertEqual(rc, 0)

        # 3. Unpushed commit on app-engine fails status and check
        (app_eng / "new.txt").write_text("unpushed\n", encoding="utf-8")
        _git(app_eng, "add", "new.txt")
        _git(app_eng, "commit", "-m", "unpushed change")
        gate.cmd_engine_refs("update", consumer)
        rc, msgs = gate.cmd_engine_refs("status", consumer)
        self.assertEqual(rc, 1)
        self.assertTrue(any("not pushed" in m for m in msgs))

        rc, errs = gate.run_check(
            consumer, explicit_changed_files=["README.md"], runner=lambda cmd, cwd: (0, "", "")
        )
        self.assertEqual(rc, 1)
        self.assertTrue(any("NOT pushed on GitHub" in e for e in errs))

        # Self-referencing internal packages inside an engine repo are NOT treated as external sibling pins
        rc, msgs = gate.cmd_engine_refs("update", email_eng)
        self.assertEqual(rc, 0)
        self.assertEqual(
            set(gate.read_engine_refs(email_eng / "pkg").keys()), {"app-engine"}
        )

        # 4. Reset app-engine pin to pushed commit while app-engine stays ahead:
        #    untouched consumer passes, touched consumer fails with behind_head
        (consumer / "app" / "engine-refs").write_text(
            f"app-engine {app_eng_head}\nemail-engine {_git(email_eng, 'rev-parse', 'HEAD')}\n",
            encoding="utf-8",
        )
        rc, _ = gate.run_check(
            consumer, explicit_changed_files=["README.md"], runner=lambda cmd, cwd: (0, "", "")
        )
        self.assertEqual(rc, 0)

        rc, errs = gate.run_check(
            consumer, explicit_changed_files=["app/lib/x.dart"], runner=lambda cmd, cwd: (0, "", "")
        )
        self.assertEqual(rc, 1)
        self.assertTrue(any("behind local HEAD" in e for e in errs))

    def test_astro_content_triggers_check_and_engine_pin(self) -> None:
        astro_bare = self._make_bare("astro-engine")
        astro = self.root / "shipglows-astro-engine"
        _init_git_repo(astro, with_origin=True, bare_remote=astro_bare)

        repo = self.root / "web_site"
        _init_git_repo(repo)
        site = repo / "site"
        site.mkdir(parents=True)
        (site / "package.json").write_text(
            '{"name":"site","scripts":{"check":"astro check"},"dependencies":{"astro":"^7.0.0","@shipglows/astro-content":"link:../../shipglows-astro-engine/packages/content"}}',
            encoding="utf-8",
        )
        (site / "pnpm-lock.yaml").write_text("lockfileVersion: '9.0'\n", encoding="utf-8")
        gate.cmd_engine_refs("update", repo)

        called: list[tuple[list[str], Path]] = []

        def fake_runner(cmd: Sequence[str], cwd: Path) -> tuple[int, str, str]:
            called.append((list(cmd), cwd))
            return (0, "ok", "")

        # Content-only changes inside site/ run ZERO astro sync / astro check subprocesses
        rc, _ = gate.run_check(
            repo,
            explicit_changed_files=[
                "site/src/content/articles/fr/guide.md",
                "site/src/content/taxonomy.yaml",
            ],
            runner=fake_runner,
        )
        self.assertEqual(rc, 0)
        self.assertEqual(called, [])

        # Code change inside non-TS7 site/ triggers astro sync + pnpm run check
        called.clear()
        rc, _ = gate.run_check(
            repo,
            explicit_changed_files=["site/src/pages/index.astro"],
            runner=fake_runner,
        )
        self.assertEqual(rc, 0)
        self.assertEqual(
            called,
            [
                (["pnpm", "exec", "astro", "sync"], site.resolve()),
                (["pnpm", "run", "check"], site.resolve()),
            ],
        )

        # TS7 site runs astro sync and skips astro check cleanly
        (site / "package.json").write_text(
            '{"name":"site","scripts":{"check":"astro check"},"dependencies":{"astro":"^7.0.0","@shipglows/astro-content":"link:../../shipglows-astro-engine/packages/content"},"devDependencies":{"typescript":"^7.0.2"}}',
            encoding="utf-8",
        )
        called.clear()
        rc, _ = gate.run_check(
            repo,
            explicit_changed_files=["site/src/pages/index.astro"],
            runner=fake_runner,
        )
        self.assertEqual(rc, 0)
        self.assertEqual(called, [(["pnpm", "exec", "astro", "sync"], site.resolve())])

        # Doc edit outside site/ does not run astro sync/check
        called.clear()
        rc, _ = gate.run_check(
            repo, explicit_changed_files=["docs/notes.md"], runner=fake_runner
        )
        self.assertEqual(rc, 0)
        self.assertEqual(called, [])

        # Monorepo pnpm-lock.yaml at repo root still detects pnpm (not npx) on code/schema edits
        (site / "pnpm-lock.yaml").unlink()
        (repo / "pnpm-lock.yaml").write_text("lockfileVersion: '9.0'\n", encoding="utf-8")
        called.clear()
        rc, _ = gate.run_check(
            repo,
            explicit_changed_files=["site/src/content.config.ts"],
            runner=fake_runner,
        )
        self.assertEqual(rc, 0)
        self.assertEqual(called, [(["pnpm", "exec", "astro", "sync"], site.resolve())])

        # Failing astro sync blocks push on code/schema edits
        rc, errs = gate.run_check(
            repo,
            explicit_changed_files=["site/src/content.config.ts"],
            runner=lambda cmd, cwd: (1, "", "InvalidContentEntryDataError"),
        )
        self.assertEqual(rc, 1)
        self.assertTrue(any("InvalidContentEntryDataError" in e for e in errs))

    def test_flutter_analyze_and_dart_format_when_ci_enforces(self) -> None:
        repo = self.root / "pkg_repo"
        _init_git_repo(repo)
        (repo / ".github" / "workflows").mkdir(parents=True)
        (repo / ".github" / "workflows" / "ci.yml").write_text(
            "steps:\n  - run: flutter analyze\n  - run: dart format --output=none --set-exit-if-changed lib test\n",
            encoding="utf-8",
        )
        pkg = repo / "packages" / "my_pkg"
        (pkg / "lib").mkdir(parents=True)
        (pkg / "pubspec.yaml").write_text("name: my_pkg\ndependencies:\n  flutter:\n    sdk: flutter\n", encoding="utf-8")
        (pkg / "lib" / "a.dart").write_text("void main() {}\n", encoding="utf-8")

        called: list[list[str]] = []

        def fake_runner(cmd: Sequence[str], cwd: Path) -> tuple[int, str, str]:
            called.append(list(cmd))
            return (0, "", "")

        rc, _ = gate.run_check(
            repo, explicit_changed_files=["packages/my_pkg/lib/a.dart"], runner=fake_runner
        )
        self.assertEqual(rc, 0)
        self.assertEqual(
            called,
            [
                ["flutter", "analyze", "lib/a.dart"],
                ["dart", "format", "--output=none", "--set-exit-if-changed", "lib/a.dart"],
            ],
        )

        called.clear()
        rc, _ = gate.run_check(
            repo, explicit_changed_files=["packages/my_pkg/pubspec.yaml"], runner=fake_runner
        )
        self.assertEqual(rc, 0)
        self.assertEqual(called, [["flutter", "analyze"]])

        # Without strict flutter analyze in CI, info-level lints are non-fatal and existing package_config skips pub get
        (repo / ".github" / "workflows" / "ci.yml").unlink()
        called.clear()
        rc, _ = gate.run_check(
            repo, explicit_changed_files=["packages/my_pkg/lib/a.dart"], runner=fake_runner
        )
        self.assertEqual(rc, 0)
        self.assertEqual(called, [["flutter", "analyze", "--no-fatal-infos", "lib/a.dart"]])

        (repo / ".dart_tool").mkdir(parents=True)
        (repo / ".dart_tool" / "package_config.json").write_text("{}", encoding="utf-8")
        called.clear()
        rc, _ = gate.run_check(
            repo, explicit_changed_files=["packages/my_pkg/lib/a.dart"], runner=fake_runner
        )
        self.assertEqual(rc, 0)
        self.assertEqual(
            called, [["flutter", "analyze", "--no-pub", "--no-fatal-infos", "lib/a.dart"]]
        )

    def test_tui_ts7_without_linux_binary_blocked(self) -> None:
        repo = self.root / "shipglows_mock"
        _init_git_repo(repo)
        tui = repo / "tui"
        tui.mkdir()
        (tui / "bun.lock").write_text('"typescript": ["typescript@7.0.2", "", {}]\n', encoding="utf-8")

        called: list[list[str]] = []
        rc, errs = gate.run_check(
            repo,
            explicit_changed_files=["tui/src/main.ts"],
            runner=lambda cmd, cwd: called.append(list(cmd)) or (0, "", ""),
        )
        self.assertEqual(rc, 1)
        self.assertEqual(called, [])
        self.assertTrue(any("@typescript/typescript-linux-x64" in e for e in errs))

        # With Linux binary present, runs bun run typecheck and bun test
        (tui / "bun.lock").write_text(
            '"typescript": ["typescript@7.0.2", "", {}]\n"@typescript/typescript-linux-x64": []\n',
            encoding="utf-8",
        )
        rc, _ = gate.run_check(
            repo,
            explicit_changed_files=["tui/src/main.ts"],
            runner=lambda cmd, cwd: called.append(list(cmd)) or (0, "", ""),
        )
        self.assertEqual(rc, 0)
        self.assertEqual(called, [["bun", "run", "typecheck"], ["bun", "test"]])

    def test_deletion_push_and_bypass(self) -> None:
        repo = self.root / "plain"
        _init_git_repo(repo)

        rc, msgs = gate.run_check(
            repo,
            ref_lines=[("refs/heads/tmp", gate.ZERO_SHA, "refs/heads/tmp", "a" * 40)],
        )
        self.assertEqual(rc, 0)
        self.assertTrue(any("Deletion-only" in m for m in msgs))

        prev = os.environ.get(gate.BYPASS_ENV)
        os.environ[gate.BYPASS_ENV] = "emergency hotfix rollback"
        try:
            rc, msgs = gate.run_check(repo, explicit_changed_files=["tui/broken.ts"])
            self.assertEqual(rc, 0)
            self.assertTrue(any("BYPASS active" in m for m in msgs))
        finally:
            if prev is None:
                os.environ.pop(gate.BYPASS_ENV, None)
            else:
                os.environ[gate.BYPASS_ENV] = prev

    def test_security_gate_blocks_secrets_convex_idor_and_sql_rls_and_supports_delta_suppression(self) -> None:
        bare = self._make_bare("sec-origin")
        repo = self.root / "sec_app"
        _init_git_repo(repo, with_origin=True, bare_remote=bare)
        base_sha = _git(repo, "rev-parse", "HEAD")

        # Pre-existing legacy secret committed on main earlier -> should not block unrelated later push
        legacy_key_val = "PreExisting" + "Key" + "123456"
        (repo / "src").mkdir(parents=True, exist_ok=True)
        (repo / "src" / "legacy.ts").write_text(
            f'export const LEGACY_MASTER_KEY = "{legacy_key_val}";\nexport const v = 1;\n',
            encoding="utf-8",
        )
        _git(repo, "add", "src/legacy.ts")
        _git(repo, "commit", "-m", "legacy baseline")
        _git(repo, "push", "origin", "main")
        remote_sha = _git(repo, "rev-parse", "HEAD")

        # 1. Doc-only push passes without blocking
        (repo / "docs").mkdir(parents=True, exist_ok=True)
        (repo / "docs" / "notes.md").write_text("clean doc update\n", encoding="utf-8")
        _git(repo, "add", "docs/notes.md")
        _git(repo, "commit", "-m", "docs")
        doc_sha = _git(repo, "rev-parse", "HEAD")
        rc, _ = gate.run_check(
            repo,
            ref_lines=[("refs/heads/main", doc_sha, "refs/heads/main", remote_sha)],
            runner=lambda cmd, cwd: (0, "", ""),
        )
        self.assertEqual(rc, 0)

        # 2. Unrelated clean edit on legacy.ts does NOT fail on pre-existing finding (delta check)
        (repo / "src" / "legacy.ts").write_text(
            f'export const LEGACY_MASTER_KEY = "{legacy_key_val}";\nexport const v = 2;\n',
            encoding="utf-8",
        )
        _git(repo, "add", "src/legacy.ts")
        _git(repo, "commit", "-m", "clean line update")
        delta_sha = _git(repo, "rev-parse", "HEAD")
        rc, errs = gate.run_check(
            repo,
            ref_lines=[("refs/heads/main", delta_sha, "refs/heads/main", remote_sha)],
            runner=lambda cmd, cwd: (0, "", ""),
        )
        self.assertEqual(rc, 0, errs)

        # 3. Tracked .env + hardcoded ENCRYPTION_KEY + Convex v.id without auth + SQL missing RLS -> blocked
        secret_sentinel = "PushSecretSentinelKey9988"
        (repo / ".env").write_text("KEY=123\n", encoding="utf-8")
        (repo / "src" / "crypto.ts").write_text(
            f'export const ENCRYPTION_KEY = "{secret_sentinel}";\n',
            encoding="utf-8",
        )
        (repo / "convex").mkdir(parents=True, exist_ok=True)
        (repo / "convex" / "keys.ts").write_text(
            "export const getKey = query({\n  args: { id: v.id('keys') },\n  handler: async (ctx, args) => ctx.db.get(args.id),\n});\n",
            encoding="utf-8",
        )
        (repo / "supabase" / "migrations").mkdir(parents=True, exist_ok=True)
        (repo / "supabase" / "migrations" / "001.sql").write_text(
            "CREATE TABLE public.keys (id uuid PRIMARY KEY);\n",
            encoding="utf-8",
        )
        _git(repo, "add", ".env", "src/crypto.ts", "convex/keys.ts", "supabase/migrations/001.sql")
        _git(repo, "commit", "-m", "bad push")
        bad_sha = _git(repo, "rev-parse", "HEAD")

        rc, errs = gate.run_check(
            repo,
            ref_lines=[("refs/heads/main", bad_sha, "refs/heads/main", remote_sha)],
            runner=lambda cmd, cwd: (0, "", ""),
        )
        self.assertEqual(rc, 1)
        joined = "\n".join(errs)
        self.assertIn("tracked sensitive file in push: .env", joined)
        self.assertIn("client_exposed_secret_or_encryption_key", joined)
        self.assertIn("convex_public_id_without_auth", joined)
        self.assertIn("missing_rls_on_exposed_table", joined)
        self.assertNotIn(secret_sentinel, joined)

        # 4. Extract fingerprint from error line and verify `# sg-security-ok: [fp:<hash>] <reason>` unblocks
        crypto_err = [e for e in errs if "src/crypto.ts" in e][0]
        fp = crypto_err.split("fp=", 1)[1].split(" ", 1)[0]
        _git(repo, "rm", "--cached", "-f", ".env")
        (repo / ".env").unlink()
        (repo / "src" / "crypto.ts").write_text(
            f'export const ENCRYPTION_KEY = "{secret_sentinel}"; // sg-security-ok: [fp:{fp}] reviewed test fixture\n',
            encoding="utf-8",
        )
        (repo / "convex" / "keys.ts").write_text(
            "export const getKey = query({\n  args: { id: v.id('keys') },\n  handler: async (ctx, args) => {\n    const id = await ctx.auth.getUserIdentity();\n    const doc = await ctx.db.get(args.id);\n    if (!doc || doc.userId !== id?.subject) throw new Error('denied');\n    return doc;\n  },\n});\n",
            encoding="utf-8",
        )
        (repo / "supabase" / "migrations" / "001.sql").write_text(
            "CREATE TABLE public.keys (id uuid PRIMARY KEY, user_id uuid);\nALTER TABLE public.keys ENABLE ROW LEVEL SECURITY;\n",
            encoding="utf-8",
        )
        _git(repo, "add", "src/crypto.ts", "convex/keys.ts", "supabase/migrations/001.sql")
        _git(repo, "commit", "--amend", "-m", "fixed push")
        fixed_sha = _git(repo, "rev-parse", "HEAD")

        rc, errs = gate.run_check(
            repo,
            ref_lines=[("refs/heads/main", fixed_sha, "refs/heads/main", remote_sha)],
            runner=lambda cmd, cwd: (0, "", ""),
        )
        self.assertEqual(rc, 0, errs)
        self.assertNotEqual(base_sha, fixed_sha)

    def test_security_gate_allows_untracking_deleted_env_file(self) -> None:
        bare = self._make_bare("untrack-env")
        repo = self.root / "untrack_env_repo"
        _init_git_repo(repo, with_origin=True, bare_remote=bare)

        (repo / ".env").write_text("API_KEY=old\n", encoding="utf-8")
        _git(repo, "add", ".env")
        _git(repo, "commit", "-m", "legacy tracked env")
        _git(repo, "push", "origin", "main")
        base_sha = _git(repo, "rev-parse", "HEAD")

        _git(repo, "rm", "--cached", ".env")
        (repo / ".env").unlink()
        _git(repo, "commit", "-m", "untrack env file")
        new_sha = _git(repo, "rev-parse", "HEAD")

        rc, errs = gate.run_check(
            repo,
            ref_lines=[("refs/heads/main", new_sha, "refs/heads/main", base_sha)],
            runner=lambda cmd, cwd: (0, "", ""),
        )
        self.assertEqual(rc, 0, errs)

    def test_flutter_large_file_list_avoids_windows_cmdline_overflow(self) -> None:
        repo = self.root / "big_flutter_repo"
        _init_git_repo(repo)
        (repo / ".github" / "workflows").mkdir(parents=True)
        (repo / ".github" / "workflows" / "ci.yml").write_text(
            "steps:\n  - run: flutter analyze\n  - run: dart format --output=none --set-exit-if-changed lib test\n",
            encoding="utf-8",
        )
        pkg = repo / "app"
        pkg.mkdir(parents=True)
        (pkg / "pubspec.yaml").write_text(
            "name: app\ndependencies:\n  flutter:\n    sdk: flutter\n", encoding="utf-8"
        )
        changed: list[str] = []
        expected_rels: list[str] = []
        for idx in range(130):
            rel_in_pkg = f"lib/features/very_long_module_directory_{idx:03d}/screen_widget_{idx:03d}.dart"
            target = pkg / rel_in_pkg
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text("void f() {}\n", encoding="utf-8")
            changed.append(f"app/{rel_in_pkg}")
            expected_rels.append(rel_in_pkg)

        called: list[list[str]] = []

        def fake_runner(cmd: Sequence[str], cwd: Path) -> tuple[int, str, str]:
            called.append(list(cmd))
            return (0, "", "")

        rc, errs = gate.run_check(repo, explicit_changed_files=changed, runner=fake_runner)
        self.assertEqual(rc, 0, errs)
        self.assertGreaterEqual(len(called), 3)
        self.assertEqual(called[0], ["flutter", "analyze"])
        format_calls = called[1:]
        self.assertGreaterEqual(len(format_calls), 2)
        formatted_rels: list[str] = []
        for cmd in format_calls:
            self.assertEqual(cmd[:4], ["dart", "format", "--output=none", "--set-exit-if-changed"])
            self.assertLessEqual(gate._estimate_cmd_chars(cmd), gate.MAX_CLI_CMD_CHARS)
            formatted_rels.extend(cmd[4:])
        self.assertEqual(formatted_rels, sorted(expected_rels))

    def test_astro_npm_subproject_under_pnpm_root_uses_npx(self) -> None:
        repo = self.root / "hybrid_monorepo"
        _init_git_repo(repo)
        (repo / "pnpm-lock.yaml").write_text("lockfileVersion: '9.0'\n", encoding="utf-8")

        npm_site = repo / "site"
        npm_site.mkdir()
        (npm_site / "package.json").write_text(
            json.dumps(
                {
                    "name": "site",
                    "packageManager": "npm@11.14.1",
                    "dependencies": {"astro": "^7.4.7"},
                }
            ),
            encoding="utf-8",
        )
        (npm_site / "package-lock.json").write_text("{}\n", encoding="utf-8")

        pnpm_site = repo / "docs-site"
        pnpm_site.mkdir()
        (pnpm_site / "package.json").write_text(
            json.dumps({"name": "docs-site", "dependencies": {"astro": "^7.4.7"}}),
            encoding="utf-8",
        )

        called: list[tuple[list[str], Path]] = []

        def fake_runner(cmd: Sequence[str], cwd: Path) -> tuple[int, str, str]:
            called.append((list(cmd), cwd.resolve()))
            return (0, "", "")

        rc, errs = gate.run_check(
            repo,
            explicit_changed_files=["site/src/pages/index.astro", "docs-site/src/pages/index.astro"],
            runner=fake_runner,
        )
        self.assertEqual(rc, 0, errs)
        self.assertEqual(
            called,
            [
                (["pnpm", "exec", "astro", "sync"], pnpm_site.resolve()),
                (["npx", "astro", "sync"], npm_site.resolve()),
            ],
        )

    def test_astro_perf_seo_hygiene_blocks_google_fonts_and_retired_engine_only_when_touched(self) -> None:
        import contextlib
        import io

        repo = self.root / "astro_hygiene_repo"
        _init_git_repo(repo)
        site = repo / "site"
        (site / "src" / "pages").mkdir(parents=True)
        (site / "package.json").write_text(
            json.dumps({"name": "site", "dependencies": {"astro": "^7.4.7"}}),
            encoding="utf-8",
        )
        (site / "astro.config.mjs").write_text(
            'import { defineConfig } from "astro/config";\nexport default defineConfig({ site: "https://example.com" });\n',
            encoding="utf-8",
        )
        (site / "src" / "pages" / "index.astro").write_text(
            '<html><head><link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter" /></head><body></body></html>',
            encoding="utf-8",
        )
        (site / "src" / "pages" / "clean.astro").write_text(
            '---\nimport { x } from "@shipglows/astro-engine/foo";\n---\n<html></html>',
            encoding="utf-8",
        )

        # Unrelated changed file must NOT fail on untouched broken pages
        rc_clean, errs_clean = gate.run_check(
            repo,
            explicit_changed_files=["README.md"],
            runner=lambda cmd, cwd: (0, "", ""),
        )
        self.assertEqual(rc_clean, 0, errs_clean)

        # Touched broken files must fail loudly; touched astro.config triggers non-blocking warnings only
        err_capture = io.StringIO()
        with contextlib.redirect_stderr(err_capture):
            rc_bad, errs_bad = gate.run_check(
                repo,
                explicit_changed_files=[
                    "site/src/pages/index.astro",
                    "site/src/pages/clean.astro",
                    "site/astro.config.mjs",
                ],
                runner=lambda cmd, cwd: (0, "", ""),
            )
        self.assertEqual(rc_bad, 1)
        joined_errs = "\n".join(errs_bad)
        self.assertIn("fonts.googleapis.com", joined_errs)
        self.assertIn("@shipglows/astro-engine", joined_errs)
        self.assertIn("trailingSlash", err_capture.getvalue())

        # Touching clean astro.config.mjs with defineShipGlowsSite emits zero errors and zero warnings
        (site / "astro.config.mjs").write_text(
            'import { defineShipGlowsSite } from "@shipglows/astro-perf";\nexport default defineShipGlowsSite({ site: "https://example.com" });\n',
            encoding="utf-8",
        )
        clean_err = io.StringIO()
        with contextlib.redirect_stderr(clean_err):
            rc_ok, errs_ok = gate.run_check(
                repo,
                explicit_changed_files=["site/astro.config.mjs"],
                runner=lambda cmd, cwd: (0, "", ""),
            )
        self.assertEqual(rc_ok, 0, errs_ok)
        self.assertEqual(clean_err.getvalue(), "")

    def test_astro_analytics_hygiene_blocks_ontheio_and_legacy_sjs_outside_tests(self) -> None:
        import contextlib
        import io

        repo = self.root / "astro_analytics_repo"
        _init_git_repo(repo)
        site = repo / "site"
        (site / "src" / "layouts").mkdir(parents=True)
        (site / "tests" / "security").mkdir(parents=True)
        (site / "package.json").write_text(
            json.dumps({"name": "site", "dependencies": {"astro": "^7.5.2"}}),
            encoding="utf-8",
        )
        (site / "astro.config.mjs").write_text(
            'import { defineShipGlowsSite } from "@shipglows/astro-perf";\nexport default defineShipGlowsSite({ site: "https://example.com" });\n',
            encoding="utf-8",
        )
        (site / "src" / "layouts" / "BaseLayout.astro").write_text(
            '<html><head><script src="https://cdn.onthe.io/io.js/abc"></script><script src="https://api.contentglows.com/a/s.js"></script></head></html>',
            encoding="utf-8",
        )
        (site / "tests" / "security" / "headers.test.mjs").write_text(
            'assert(!html.includes("cdn.onthe.io"));\n',
            encoding="utf-8",
        )
        (site / "vercel.json").write_text(
            json.dumps({"headers": [{"source": "/(.*)", "headers": [{"key": "Cache-Control", "value": "public, max-age=3600"}, {"key": "Content-Security-Policy", "value": "script-src https://cdn.onthe.io"}]}]}),
            encoding="utf-8",
        )

        # Test files asserting absence of onthe.io must NOT fail
        rc_test, errs_test = gate.run_check(
            repo,
            explicit_changed_files=["site/tests/security/headers.test.mjs"],
            runner=lambda cmd, cwd: (0, "", ""),
        )
        self.assertEqual(rc_test, 0, errs_test)

        # Touched layout with onthe.io + /a/s.js must fail; vercel.json warns only
        err_capture = io.StringIO()
        with contextlib.redirect_stderr(err_capture):
            rc_bad, errs_bad = gate.run_check(
                repo,
                explicit_changed_files=[
                    "site/src/layouts/BaseLayout.astro",
                    "site/vercel.json",
                ],
                runner=lambda cmd, cwd: (0, "", ""),
            )
        self.assertEqual(rc_bad, 1)
        joined = "\n".join(errs_bad)
        self.assertIn("onthe.io", joined)
        self.assertIn("/a/s.js", joined)
        self.assertIn("onthe.io", err_capture.getvalue())

    def test_astro_email_csp_blocks_push_only_when_newsletter_active(self) -> None:
        import contextlib
        import io

        repo = self.root / "astro_email_repo"
        _init_git_repo(repo)
        site = repo / "site"
        (site / "src" / "pages").mkdir(parents=True)
        (site / "package.json").write_text(
            json.dumps(
                {
                    "name": "site",
                    "dependencies": {
                        "astro": "^7.5.2",
                        "@shipglows/astro-email": "0.1.0",
                    },
                }
            ),
            encoding="utf-8",
        )
        (site / "astro.config.mjs").write_text(
            'import { defineShipGlowsSite } from "@shipglows/astro-perf";\nexport default defineShipGlowsSite({ site: "https://example.com" });\n',
            encoding="utf-8",
        )
        (site / "vercel.json").write_text(
            json.dumps(
                {
                    "headers": [
                        {
                            "source": "/(.*)",
                            "headers": [
                                {"key": "Cache-Control", "value": "public, max-age=3600"},
                                {
                                    "key": "Content-Security-Policy",
                                    "value": "default-src 'none'; script-src 'self'; connect-src https://www.commandglows.com; form-action 'self'",
                                },
                            ],
                        }
                    ]
                }
            ),
            encoding="utf-8",
        )
        (site / "src" / "pages" / "legacy.astro").write_text(
            '<form action="https://example.us1.list-manage.com/subscribe/post"></form>',
            encoding="utf-8",
        )

        stderr_buf = io.StringIO()
        with contextlib.redirect_stderr(stderr_buf):
            rc_bad, errs_bad = gate.run_check(
                repo,
                explicit_changed_files=["site/vercel.json", "site/src/pages/legacy.astro"],
                runner=lambda cmd, cwd: (0, "", ""),
            )
        self.assertEqual(rc_bad, 1)
        joined = "\n".join(errs_bad)
        self.assertIn("script-src blocks https://challenges.cloudflare.com", joined)
        self.assertIn("frame-src blocks https://challenges.cloudflare.com", joined)
        self.assertIn("form-action blocks https://www.commandglows.com", joined)
        self.assertIn("third-party newsletter provider", stderr_buf.getvalue())

        # Fix CSP -> passes
        (site / "vercel.json").write_text(
            json.dumps(
                {
                    "headers": [
                        {
                            "source": "/(.*)",
                            "headers": [
                                {"key": "Cache-Control", "value": "public, max-age=3600"},
                                {
                                    "key": "Content-Security-Policy",
                                    "value": "default-src 'self'; script-src 'self' https://challenges.cloudflare.com; frame-src https://challenges.cloudflare.com; connect-src 'self' https://www.commandglows.com; form-action 'self' https://www.commandglows.com",
                                },
                            ],
                        }
                    ]
                }
            ),
            encoding="utf-8",
        )
        rc_ok, errs_ok = gate.run_check(
            repo,
            explicit_changed_files=["site/vercel.json"],
            runner=lambda cmd, cwd: (0, "", ""),
        )
        self.assertEqual(rc_ok, 0, errs_ok)

        # An archive fetches issues without submitting a form or loading Turnstile.
        page = site / "src" / "pages" / "index.astro"
        page.write_text("<NewsletterArchive />", encoding="utf-8")
        vercel = site / "vercel.json"
        config = json.loads(vercel.read_text(encoding="utf-8"))
        config["headers"][0]["headers"][1]["value"] = (
            "default-src 'self'; connect-src https://www.commandglows.com; form-action 'none'"
        )
        vercel.write_text(json.dumps(config), encoding="utf-8")
        changed = ["site/vercel.json"]
        runner = lambda cmd, cwd: (0, "", "")
        rc, errors = gate.run_check(repo, explicit_changed_files=changed, runner=runner)
        self.assertEqual(rc, 0, errors)

        page.write_text("<NewsletterArchive /><NewsletterSignup />", encoding="utf-8")
        rc, errors = gate.run_check(repo, explicit_changed_files=changed, runner=runner)
        self.assertNotEqual(rc, 0)
        self.assertTrue(any("script-src blocks" in error for error in errors), errors)

        # Non-newsletter site with strict CSP must NOT fail
        plain_site = self.root / "plain_site_repo"
        _init_git_repo(plain_site)
        ps = plain_site / "site"
        ps.mkdir(parents=True)
        (ps / "package.json").write_text(
            json.dumps({"name": "plain", "dependencies": {"astro": "^7.5.2"}}),
            encoding="utf-8",
        )
        (ps / "vercel.json").write_text(
            json.dumps(
                {
                    "headers": [
                        {
                            "source": "/(.*)",
                            "headers": [
                                {"key": "Cache-Control", "value": "public, max-age=3600"},
                                {"key": "Content-Security-Policy", "value": "default-src 'none'"},
                            ],
                        }
                    ]
                }
            ),
            encoding="utf-8",
        )
        rc_plain, errs_plain = gate.run_check(
            plain_site,
            explicit_changed_files=["site/vercel.json"],
            runner=lambda cmd, cwd: (0, "", ""),
        )
        self.assertEqual(rc_plain, 0, errs_plain)

    def test_python_large_file_list_chunks_py_compile_args(self) -> None:
        repo = self.root / "big_python_repo"
        _init_git_repo(repo)
        changed: list[str] = []
        expected_targets: list[str] = []
        for idx in range(120):
            rel = f"scripts/very_long_pipeline_module_directory_{idx:03d}/worker_{idx:03d}.py"
            target = repo / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text("x = 1\n", encoding="utf-8")
            changed.append(rel)
            expected_targets.append(str(target))

        called: list[list[str]] = []

        def fake_runner(cmd: Sequence[str], cwd: Path) -> tuple[int, str, str]:
            called.append(list(cmd))
            return (0, "", "")

        rc, errs = gate.run_check(repo, explicit_changed_files=changed, runner=fake_runner)
        self.assertEqual(rc, 0, errs)
        self.assertGreaterEqual(len(called), 2)
        compiled_targets: list[str] = []
        for cmd in called:
            self.assertEqual(cmd[1:3], ["-m", "py_compile"])
            self.assertLessEqual(gate._estimate_cmd_chars(cmd), gate.MAX_CLI_CMD_CHARS)
            compiled_targets.extend(cmd[3:])
        self.assertEqual(compiled_targets, sorted(expected_targets))

    def test_astro_csp_hardening_and_root_vercel_json(self) -> None:
        import contextlib
        import io

        # (a) apex commandglows.com without www. rejected; (c) /api/(.*) ignored; (e) substack.com/embed warns
        repo = self.root / "csp_hardening_repo"
        _init_git_repo(repo)
        site = repo / "site"
        (site / "src" / "pages").mkdir(parents=True)
        (site / "package.json").write_text(
            json.dumps(
                {
                    "name": "site",
                    "dependencies": {
                        "astro": "^7.5.2",
                        "@shipglows/astro-email": "0.1.0",
                        "@shipglows/astro-analytics": "0.1.0",
                    },
                }
            ),
            encoding="utf-8",
        )
        (site / "astro.config.mjs").write_text(
            'export default { site: "https://example.org" };\n',
            encoding="utf-8",
        )
        (site / "src" / "pages" / "embed.astro").write_text(
            '<iframe src="https://example.substack.com/embed"></iframe>\n',
            encoding="utf-8",
        )
        # (f) root vercel.json (no site/vercel.json)
        (repo / "vercel.json").write_text(
            json.dumps(
                {
                    "headers": [
                        {
                            "source": "/api/(.*)",
                            "headers": [
                                {"key": "Content-Security-Policy", "value": "default-src 'none'"}
                            ],
                        },
                        {
                            "source": "/(.*)",
                            "headers": [
                                {"key": "Cache-Control", "value": "public, max-age=3600"},
                                {
                                    "key": "Content-Security-Policy",
                                    "value": (
                                        "default-src 'self'; "
                                        "script-src 'self' https://challenges.cloudflare.com; "
                                        "frame-src https://challenges.cloudflare.com; "
                                        "connect-src 'self' https://commandglows.com; "
                                        "form-action 'self' https://commandglows.com"
                                    ),
                                },
                            ],
                        },
                    ]
                }
            ),
            encoding="utf-8",
        )
        stderr_buf = io.StringIO()
        with contextlib.redirect_stderr(stderr_buf):
            rc_bad, errs_bad = gate.run_check(
                repo,
                explicit_changed_files=["vercel.json", "site/src/pages/embed.astro"],
                runner=lambda cmd, cwd: (0, "", ""),
            )
        self.assertEqual(rc_bad, 1)
        joined = "\n".join(errs_bad)
        self.assertIn("connect-src blocks https://www.commandglows.com", joined)
        self.assertIn("form-action blocks https://www.commandglows.com", joined)
        self.assertIn("connect-src blocks https://api.contentglows.com", joined)
        self.assertNotIn("script-src blocks https://challenges.cloudflare.com", joined)
        self.assertNotIn("frame-src blocks https://challenges.cloudflare.com", joined)
        self.assertIn("third-party newsletter provider", stderr_buf.getvalue())

        # Fix root vercel.json -> passes
        (repo / "vercel.json").write_text(
            json.dumps(
                {
                    "headers": [
                        {
                            "source": "/api/(.*)",
                            "headers": [
                                {"key": "Content-Security-Policy", "value": "default-src 'none'"}
                            ],
                        },
                        {
                            "source": "/(.*)",
                            "headers": [
                                {"key": "Cache-Control", "value": "public, max-age=3600"},
                                {
                                    "key": "Content-Security-Policy",
                                    "value": (
                                        "default-src 'self'; "
                                        "script-src 'self' https://challenges.cloudflare.com; "
                                        "frame-src https://challenges.cloudflare.com; "
                                        "connect-src 'self' https://www.commandglows.com https://api.contentglows.com; "
                                        "form-action 'self' https://www.commandglows.com"
                                    ),
                                },
                            ],
                        },
                    ]
                }
            ),
            encoding="utf-8",
        )
        rc_ok, errs_ok = gate.run_check(
            repo,
            explicit_changed_files=["vercel.json"],
            runner=lambda cmd, cwd: (0, "", ""),
        )
        self.assertEqual(rc_ok, 0, errs_ok)

        # (b) commandglows using const site = env || "https://www.commandglows.com" allows 'self'
        cg = self.root / "commandglows"
        _init_git_repo(cg)
        cg_site = cg / "site"
        cg_site.mkdir(parents=True)
        (cg_site / "package.json").write_text(
            json.dumps(
                {
                    "name": "commandglows-site",
                    "dependencies": {
                        "astro": "^7.5.2",
                        "@shipglows/astro-email": "0.1.0",
                    },
                }
            ),
            encoding="utf-8",
        )
        (cg_site / "astro.config.mjs").write_text(
            'const site = process.env.SITE_URL || "https://www.commandglows.com";\n'
            "export default { site };\n",
            encoding="utf-8",
        )
        (cg_site / "vercel.json").write_text(
            json.dumps(
                {
                    "headers": [
                        {
                            "source": "/(.*)",
                            "headers": [
                                {"key": "Cache-Control", "value": "public, max-age=3600"},
                                {
                                    "key": "Content-Security-Policy",
                                    "value": (
                                        "default-src 'self'; "
                                        "script-src 'self' https://challenges.cloudflare.com; "
                                        "frame-src https://challenges.cloudflare.com; "
                                        "connect-src 'self'; "
                                        "form-action 'self'"
                                    ),
                                },
                            ],
                        }
                    ]
                }
            ),
            encoding="utf-8",
        )
        rc_cg, errs_cg = gate.run_check(
            cg,
            explicit_changed_files=["site/vercel.json"],
            runner=lambda cmd, cwd: (0, "", ""),
        )
        self.assertEqual(rc_cg, 0, errs_cg)

    def test_engine_pin_on_non_main_branch_and_dual_lockfiles_blocked(self) -> None:
        astro_bare = self._make_bare("astro-engine")
        astro = self.root / "shipglows-astro-engine"
        _init_git_repo(astro, with_origin=True, bare_remote=astro_bare)
        _git(astro, "checkout", "-b", "feature/unmerged")
        (astro / "x.txt").write_text("x\n", encoding="utf-8")
        _git(astro, "add", "x.txt")
        _git(astro, "commit", "-m", "side branch")
        _git(astro, "push", "-u", "origin", "feature/unmerged")
        side_sha = _git(astro, "rev-parse", "HEAD")

        repo = self.root / "consumer_site"
        _init_git_repo(repo)
        site = repo / "site"
        site.mkdir(parents=True)
        (site / "package.json").write_text(
            json.dumps({
                "name": "site",
                "packageManager": "pnpm@10.0.0",
                "dependencies": {"@shipglows/astro-content": "link:../../shipglows-astro-engine/packages/content"},
            }),
            encoding="utf-8",
        )
        (site / "pnpm-lock.yaml").write_text("lockfileVersion: '9.0'\n", encoding="utf-8")
        (site / "package-lock.json").write_text("{}\n", encoding="utf-8")
        (site / "engine-refs").write_text(f"astro-engine {side_sha}\n", encoding="utf-8")

        rc, errs = gate.run_check(
            repo,
            explicit_changed_files=["site/package.json"],
            runner=lambda cmd, cwd: (0, "", ""),
        )
        self.assertEqual(rc, 1)
        joined = "\n".join(errs)
        self.assertIn("NOT on origin/main", joined)
        self.assertIn("multiple_lockfiles", joined)
        self.assertIn("package_manager_lockfile_mismatch", joined)


if __name__ == "__main__":
    unittest.main()
