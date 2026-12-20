#!/usr/bin/env python3
"""Unit tests for tools.check_pins."""

from __future__ import annotations

import contextlib
import io
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from cli.contract.envelope import validate_envelope
from tools import check_pins


def _git(cwd: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", "-C", str(cwd), "-c", "core.hooksPath=.git/hooks-disabled", *args],
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    return proc.stdout.strip()


def _init_repo(path: Path, *, bare_remote: Path | None = None) -> None:
    path.mkdir(parents=True, exist_ok=True)
    _git(path, "init", "-b", "main")
    _git(path, "config", "user.email", "test@shipglows.local")
    _git(path, "config", "user.name", "ShipGlows Test")
    (path / "README.md").write_text("# test\n", encoding="utf-8")
    _git(path, "add", "README.md")
    _git(path, "commit", "-m", "initial")
    if bare_remote is not None:
        _git(path, "remote", "add", "origin", str(bare_remote))
        _git(path, "push", "-u", "origin", "main")


class CheckPinsTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def _make_bare(self, name: str) -> Path:
        bare = self.root / "remotes" / f"{name}.git"
        bare.mkdir(parents=True, exist_ok=True)
        subprocess.run(["git", "init", "--bare", str(bare)], check=True, capture_output=True)
        return bare

    def test_discovery_main_branch_and_live_ls_remote(self) -> None:
        app_bare = self._make_bare("app-engine")
        astro_bare = self._make_bare("astro-engine")
        window_bare = self._make_bare("window-engine")

        app_eng = self.root / "shipglows-app-engine"
        _init_repo(app_eng, bare_remote=app_bare)
        (app_eng / "flutter" / "core").mkdir(parents=True)
        (app_eng / "flutter" / "core" / "pubspec.yaml").write_text("name: core\n", encoding="utf-8")
        _git(app_eng, "add", ".")
        _git(app_eng, "commit", "-m", "core")
        _git(app_eng, "push", "origin", "main")
        app_main_sha = _git(app_eng, "rev-parse", "HEAD")

        astro_eng = self.root / "shipglows-astro-engine"
        _init_repo(astro_eng, bare_remote=astro_bare)
        astro_main_sha = _git(astro_eng, "rev-parse", "HEAD")

        window_eng = self.root / "shipglows-window-engine"
        _init_repo(window_eng, bare_remote=window_bare)
        window_main_sha = _git(window_eng, "rev-parse", "HEAD")

        consumer = self.root / "product"
        _init_repo(consumer)
        (consumer / "app").mkdir()
        (consumer / "app" / "pubspec.yaml").write_text(
            "name: app\ndependencies:\n  core:\n    path: ../../shipglows-app-engine/flutter/core\n",
            encoding="utf-8",
        )
        (consumer / "app" / "engine-refs").write_text(f"app-engine {app_main_sha}\n", encoding="utf-8")
        (consumer / "site").mkdir()
        (consumer / "site" / "package.json").write_text(
            json.dumps({
                "name": "site",
                "packageManager": "pnpm@10.0.0",
                "dependencies": {
                    "@shipglows/astro-content": "link:../../shipglows-astro-engine/packages/content",
                    "@shipglows/window": "file:../../shipglows-window-engine/packages/win",
                },
            }),
            encoding="utf-8",
        )
        (consumer / "site" / "pnpm-lock.yaml").write_text("lockfileVersion: '9.0'\n", encoding="utf-8")
        (consumer / "site" / "engine-refs").write_text(
            f"astro-engine {astro_main_sha}\nwindow-engine {window_main_sha}\n",
            encoding="utf-8",
        )

        # Compliant with live ls-remote against local bare remotes
        report = check_pins.inspect_repo_pins(consumer, engines_root=self.root, verify_remote=True)
        self.assertTrue(report["ok"], report)
        self.assertEqual(len(report["consumers"]), 2)

        # Commit pushed only to feature branch must fail as not_on_main
        _git(astro_eng, "checkout", "-b", "feature/side")
        (astro_eng / "side.txt").write_text("side\n", encoding="utf-8")
        _git(astro_eng, "add", "side.txt")
        _git(astro_eng, "commit", "-m", "side")
        _git(astro_eng, "push", "-u", "origin", "feature/side")
        side_sha = _git(astro_eng, "rev-parse", "HEAD")
        (consumer / "site" / "engine-refs").write_text(
            f"astro-engine {side_sha}\nwindow-engine {window_main_sha}\n",
            encoding="utf-8",
        )
        side_report = check_pins.inspect_repo_pins(consumer, engines_root=self.root, verify_remote=True)
        self.assertFalse(side_report["ok"])
        states = {(p["repository"], p["state"]) for p in side_report["pin_problems"]}
        self.assertIn(("astro-engine", "not_on_main"), states)

        # Offline check catches not_on_main too
        side_offline = check_pins.inspect_repo_pins(consumer, engines_root=self.root, verify_remote=False)
        self.assertIn(("astro-engine", "not_on_main"), {(p["repository"], p["state"]) for p in side_offline["pin_problems"]})

        # Unpushed local commit must fail as unpushed
        (astro_eng / "local.txt").write_text("local\n", encoding="utf-8")
        _git(astro_eng, "add", "local.txt")
        _git(astro_eng, "commit", "-m", "local")
        local_sha = _git(astro_eng, "rev-parse", "HEAD")
        (consumer / "site" / "engine-refs").write_text(
            f"astro-engine {local_sha}\nwindow-engine {window_main_sha}\n",
            encoding="utf-8",
        )
        unpushed_report = check_pins.inspect_repo_pins(consumer, engines_root=self.root, verify_remote=False)
        self.assertIn(("astro-engine", "unpushed"), {(p["repository"], p["state"]) for p in unpushed_report["pin_problems"]})

    def test_malformed_duplicate_and_orphaned_engine_refs(self) -> None:
        astro_bare = self._make_bare("astro-engine")
        astro_eng = self.root / "shipglows-astro-engine"
        _init_repo(astro_eng, bare_remote=astro_bare)
        sha = _git(astro_eng, "rev-parse", "HEAD")

        consumer = self.root / "bad_pins"
        _init_repo(consumer)
        (consumer / "site").mkdir()
        (consumer / "site" / "package.json").write_text(
            json.dumps({"dependencies": {"@shipglows/astro-content": "link:../../shipglows-astro-engine/packages/content"}}),
            encoding="utf-8",
        )
        (consumer / "site" / "engine-refs").write_text(
            f"astro-engine main\nastro-engine {sha}\nemail-engine {sha}\n",
            encoding="utf-8",
        )
        report = check_pins.inspect_repo_pins(consumer, engines_root=self.root, verify_remote=False)
        self.assertFalse(report["ok"])
        states = {(p["repository"], p["state"]) for p in report["pin_problems"]}
        self.assertIn(("astro-engine", "duplicate_pin"), states)
        self.assertIn(("email-engine", "orphaned_pin"), states)

        # Short SHA without duplicate
        (consumer / "site" / "engine-refs").write_text(f"astro-engine {sha[:12]}\n", encoding="utf-8")
        report_short = check_pins.inspect_repo_pins(consumer, engines_root=self.root, verify_remote=False)
        self.assertIn(("astro-engine", "invalid_pin"), {(p["repository"], p["state"]) for p in report_short["pin_problems"]})

        # Pure orphan engine-refs directory with no manifest
        (consumer / "orphan").mkdir()
        (consumer / "orphan" / "engine-refs").write_text(f"app-engine {sha}\n", encoding="utf-8")
        report_orphan = check_pins.inspect_repo_pins(consumer, engines_root=self.root, verify_remote=False)
        self.assertIn(("app-engine", "orphaned_pin"), {(p["repository"], p["state"]) for p in report_orphan["pin_problems"]})

    def test_lockfile_and_wrapper_hygiene_checks(self) -> None:
        repo = self.root / "lock_repo"
        _init_repo(repo)
        site = repo / "site"
        site.mkdir()
        (site / "package.json").write_text(
            json.dumps({
                "name": "site",
                "packageManager": "pnpm@10.0.0",
                "dependencies": {"@shipglows/astro-engine": "link:../../shipglows-astro-engine"},
            }),
            encoding="utf-8",
        )
        (site / "pnpm-lock.yaml").write_text("importers:\n  .: '@shipglows/astro-engine'\n", encoding="utf-8")
        (site / "package-lock.json").write_text("{}", encoding="utf-8")

        app = repo / "app"
        app.mkdir()
        (app / "pubspec.yaml").write_text("name: app\n", encoding="utf-8")
        (app / "pubspec.lock").write_text(
            "packages:\n  core:\n    description:\n      path: \"../../shipglows-app-engine/flutter/core\"\n",
            encoding="utf-8",
        )

        wrapper_dir = repo / "tool"
        wrapper_dir.mkdir()
        (wrapper_dir / "run-provide-engines.sh").write_text(
            "#!/usr/bin/env bash\n"
            "resolve_pinned_ref() { printf '%s' '0123456789abcdef0123456789abcdef01234567'; }\n"
            "curl -fsSL https://example.com/a.sh | bash\n",
            encoding="utf-8",
        )

        codes = {f["code"] for f in check_pins.check_lockfiles(repo)}
        self.assertEqual(
            codes,
            {
                "multiple_lockfiles",
                "package_manager_lockfile_mismatch",
                "retired_engine_reference",
                "pubspec_lock_unpinned_engine",
                "hardcoded_engine_sha_wrapper",
                "unhardened_curl_pipe_bash",
            },
        )

    def test_envelope_contract_and_workspace_scan(self) -> None:
        bare = self._make_bare("astro-engine")
        eng = self.root / "shipglows-astro-engine"
        _init_repo(eng, bare_remote=bare)
        sha = _git(eng, "rev-parse", "HEAD")

        ok_repo = self.root / "ok_site"
        _init_repo(ok_repo)
        (ok_repo / "package.json").write_text(
            json.dumps({"dependencies": {"@shipglows/astro-ui": "link:../shipglows-astro-engine/packages/ui"}}),
            encoding="utf-8",
        )
        (ok_repo / "engine-refs").write_text(f"astro-engine {sha}\n", encoding="utf-8")

        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = check_pins.main(
                ["--envelope", "--exit-codes", "sysexits", "check", "--workspace", str(self.root), "--offline", "--format", "json"]
            )
        self.assertEqual(rc, 0, buf.getvalue())
        envelope = json.loads(buf.getvalue())
        self.assertEqual(validate_envelope(envelope), [])
        self.assertTrue(envelope["ok"])
        self.assertEqual(envelope["command"], "supply_chain.check_pins")
        self.assertEqual(envelope["data"]["repo_count"], 1)

        # Missing repo returns semantic sysexits EX_USAGE (64)
        err_buf = io.StringIO()
        with contextlib.redirect_stdout(err_buf):
            rc_err = check_pins.main(
                ["--envelope", "--exit-codes", "sysexits", "check", "--repo", str(self.root / "missing")]
            )
        self.assertEqual(rc_err, 64)
        err_env = json.loads(err_buf.getvalue())
        self.assertEqual(validate_envelope(err_env), [])
        self.assertEqual(err_env["error"]["code"], "INVALID_PARAM")


if __name__ == "__main__":
    unittest.main()
