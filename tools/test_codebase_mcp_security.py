#!/usr/bin/env python3
"""Security and containment tests for tools/codebase-mcp/server.py."""

import importlib.util
import json
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path


def _load_server_module():
    server_path = Path(__file__).resolve().parent / "codebase-mcp" / "server.py"

    # Provide lightweight stubs when the optional `mcp` package is absent.
    if "mcp" not in sys.modules:
        try:
            import mcp.types  # noqa: F401
        except ImportError:
            mcp_mod = types.ModuleType("mcp")
            mcp_types = types.ModuleType("mcp.types")
            mcp_server = types.ModuleType("mcp.server")
            mcp_stdio = types.ModuleType("mcp.server.stdio")

            class _Tool:
                def __init__(self, **kwargs):
                    self.kwargs = kwargs

            class _TextContent:
                def __init__(self, **kwargs):
                    self.kwargs = kwargs

            class _Server:
                def __init__(self, name):
                    self.name = name

                def list_tools(self):
                    return lambda fn: fn

                def call_tool(self):
                    return lambda fn: fn

            def _stdio_server():
                raise RuntimeError("stdio_server stub")

            mcp_types.Tool = _Tool
            mcp_types.TextContent = _TextContent
            mcp_server.Server = _Server
            mcp_stdio.stdio_server = _stdio_server
            mcp_mod.types = mcp_types
            mcp_mod.server = mcp_server

            sys.modules["mcp"] = mcp_mod
            sys.modules["mcp.types"] = mcp_types
            sys.modules["mcp.server"] = mcp_server
            sys.modules["mcp.server.stdio"] = mcp_stdio

    spec = importlib.util.spec_from_file_location("codebase_mcp_server", server_path)
    module = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(module)
    return module


srv = _load_server_module()


class CodebaseMcpSecurityTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.base = Path(self._tmp.name)
        self.root = self.base / "project"
        self.root.mkdir()
        self.outside = self.base / "outside.txt"
        self.outside.write_text("TOP_SECRET_OUTSIDE", encoding="utf-8")

        (self.root / "README.md").write_text("# Demo project\n", encoding="utf-8")
        (self.root / "src").mkdir()
        (self.root / "src" / "app.py").write_text(
            "import os\n\ndef hello_world():\n    return 'hi'\n",
            encoding="utf-8",
        )
        (self.root / "src" / "app.ts").write_text(
            "import { x } from './helper';\nexport function greetUser() { return x; }\n",
            encoding="utf-8",
        )

        # Sensitive files that must never be exposed
        (self.root / ".env").write_text("SECRET_KEY=topsecret\n", encoding="utf-8")
        (self.root / ".env.local").write_text("LOCAL_SECRET=123\n", encoding="utf-8")
        (self.root / ".env.production").write_text("PROD_SECRET=456\n", encoding="utf-8")
        (self.root / "tls.pem").write_text("PRIVATE CERT", encoding="utf-8")
        (self.root / "certs").mkdir()
        (self.root / "certs" / "server.key").write_text("PRIVATE KEY", encoding="utf-8")
        (self.root / "certs" / "bundle.p12").write_text("PKCS12", encoding="utf-8")
        (self.root / "certs" / "store.jks").write_text("JKS", encoding="utf-8")
        (self.root / "google-credentials.json").write_text("{}", encoding="utf-8")
        (self.root / "src" / "aws_credentials.txt").write_text("secret", encoding="utf-8")
        (self.root / ".git").mkdir()
        (self.root / ".git" / "config").write_text("[remote \"origin\"]\n", encoding="utf-8")
        (self.root / "secrets").mkdir()
        (self.root / "secrets" / "api.txt").write_text("api=secret", encoding="utf-8")
        (self.root / "secrets" / "dev.sops.env").write_text("ENC[AES256_GCM,...]", encoding="utf-8")
        (self.root / "config").mkdir()
        (self.root / "config" / "prod.sops.yaml").write_text("sops: {}", encoding="utf-8")
        (self.root / "config" / "app.decrypted.env").write_text("PLAIN=1", encoding="utf-8")
        (self.root / "age").mkdir()
        (self.root / "age" / "keys.txt").write_text("AGE-SECRET-KEY-1...", encoding="utf-8")
        (self.root / "id_ed25519").write_text("OPENSSH PRIVATE KEY", encoding="utf-8")

        self.session = srv.SessionState(self.root)
        self.sym_index = srv.SymbolIndex(self.root)

    def tearDown(self):
        self._tmp.cleanup()

    def test_resolve_contained_path_allows_valid_relative_files(self):
        resolved = srv._resolve_contained_path(self.root, "src/app.py")
        self.assertEqual(resolved, (self.root / "src" / "app.py").resolve())

        resolved_dot = srv._resolve_contained_path(self.root, "./src\\app.py")
        self.assertEqual(resolved_dot, (self.root / "src" / "app.py").resolve())

    def test_resolve_contained_path_rejects_invalid_and_absolute_paths(self):
        bad_paths = [
            "",
            "   ",
            "src/app.py\x00.txt",
            ".",
            "./",
            "/etc/passwd",
            "\\Windows\\System32\\drivers\\etc\\hosts",
            "C:\\Windows\\win.ini",
            "C:relative.txt",
            "\\\\server\\share\\secret.txt",
            "//server/share/secret.txt",
            "../outside.txt",
            "src/../../outside.txt",
        ]
        for candidate in bad_paths:
            with self.subTest(path=candidate):
                with self.assertRaises(ValueError):
                    srv._resolve_contained_path(self.root, candidate)

        with self.assertRaisesRegex(ValueError, "Path escapes project root"):
            srv._resolve_contained_path(self.root, "../outside.txt")
        with self.assertRaisesRegex(ValueError, "Empty path or NUL byte"):
            srv._resolve_contained_path(self.root, "src/app.py\x00.txt")
        with self.assertRaisesRegex(ValueError, "Absolute or drive-qualified"):
            srv._resolve_contained_path(self.root, "C:relative.txt")

    def test_resolve_contained_path_rejects_windows_device_names_ads_and_trailing_dots(self):
        windows_hazards = [
            "CON",
            "NUL",
            "prn",
            "aux.md",
            "src/COM1.txt",
            "src/LPT9.log",
            "README.md:ads",
            "src/app.py::$DATA",
            ".env.",
            "src/app.py ",
            "src/bad\tname.py",
        ]
        for candidate in windows_hazards:
            with self.subTest(path=candidate):
                with self.assertRaises(ValueError):
                    srv._resolve_contained_path(self.root, candidate)

    def test_resolve_contained_path_rejects_sensitive_files(self):
        sensitive_paths = [
            ".env",
            ".env.local",
            ".env.production",
            "tls.pem",
            "certs/server.key",
            "certs/bundle.p12",
            "certs/store.jks",
            "google-credentials.json",
            "src/aws_credentials.txt",
            ".git/config",
            "secrets/api.txt",
            "secrets/dev.sops.env",
            "config/prod.sops.yaml",
            "config/app.decrypted.env",
            "age/keys.txt",
            "id_ed25519",
            "secrets/../README.md",
        ]
        for candidate in sensitive_paths:
            with self.subTest(path=candidate):
                with self.assertRaises(ValueError):
                    srv._resolve_contained_path(self.root, candidate)

    def test_symlinks_escaping_root_or_pointing_to_sensitive_are_blocked(self):
        escape_link = self.root / "src" / "escape.py"
        env_link = self.root / "src" / "innocent.txt"
        try:
            os.symlink(self.outside, escape_link)
            os.symlink(self.root / ".env", env_link)
        except OSError as exc:
            self.skipTest(f"OS does not permit symlinks without elevation: {exc}")

        for blocked in ("src/escape.py", "src/innocent.txt"):
            with self.subTest(path=blocked):
                with self.assertRaises(ValueError):
                    srv._resolve_contained_path(self.root, blocked)
                self.assertEqual(self.sym_index.get_symbols(blocked), {})
                self.assertTrue(
                    srv.tool_context_read(self.root, self.session, self.sym_index, blocked, "", 4000).startswith("Access denied:")
                )
                self.assertTrue(srv.tool_get_imports(self.root, blocked).startswith("Access denied:"))

    def test_symbol_index_enforces_containment(self):
        syms = self.sym_index.get_symbols("./src\\app.py")
        self.assertIn("hello_world", syms)
        self.assertIn("src/app.py", self.sym_index._cache)

        self.assertEqual(self.sym_index.get_symbols("../outside.txt"), {})
        self.assertEqual(self.sym_index.get_symbols(".env"), {})
        self.assertTrue(self.sym_index.list_symbols("../outside.txt").startswith("Access denied:"))
        self.assertTrue(self.sym_index.list_symbols(".env").startswith("Access denied:"))

    def test_get_imports_blocks_denied_paths_without_walk_fallback(self):
        res_valid = srv.tool_get_imports(self.root, "src/app.ts")
        self.assertIn("./helper", res_valid)

        # Even though app.ts exists inside root, traversal must fail closed and never fall back to walk_files.
        for bad in ("../app.ts", "/app.ts", ".env", "secrets/app.ts"):
            with self.subTest(path=bad):
                res = srv.tool_get_imports(self.root, bad)
                self.assertTrue(res.startswith("Access denied:"), res)

    def test_context_read_containment_symbol_and_normalized_cache(self):
        out1 = srv.tool_context_read(self.root, self.session, self.sym_index, "./src\\app.py", "hello_world", 4000)
        self.assertIn("def hello_world", out1)
        self.assertIn("[full] src/app.py", out1)

        graph = self.session.load_action_graph()
        self.assertIn("src/app.py", graph["files"])

        # Cross-turn cache hit uses normalized POSIX key regardless of ./ or backslash variants
        fresh_session = srv.SessionState(self.root)
        out2 = srv.tool_context_read(self.root, fresh_session, self.sym_index, "src/app.py", "hello_world", 4000)
        self.assertTrue(out2.startswith("[Cached]\nsrc/app.py:"), out2)

        # Symbol read works on contained paths and refuses sensitive/traversal paths
        sym_out = srv.tool_context_read(self.root, fresh_session, self.sym_index, "src/app.py::hello_world", "", 4000)
        self.assertIn("def hello_world", sym_out)

        # Poisoned cache entries for sensitive or escaping paths must never bypass containment
        graph["files"][".env"] = {
            "query_terms": ["secret"],
            "cached_content": "SECRET_KEY=leaked",
            "cached_chars": 17,
            "last_action": "read",
            "last_ts": 1,
        }
        graph["files"]["../outside.txt"] = {
            "query_terms": ["secret"],
            "cached_content": "TOP_SECRET_OUTSIDE",
            "cached_chars": 18,
            "last_action": "read",
            "last_ts": 1,
        }
        self.session.save_action_graph(graph)

        for blocked in (".env", "../outside.txt", ".env::SECRET_KEY", "secrets/api.txt"):
            with self.subTest(path=blocked):
                res = srv.tool_context_read(self.root, fresh_session, self.sym_index, blocked, "secret", 4000)
                self.assertTrue(res.startswith("Access denied:"), res)
                self.assertNotIn("leaked", res)
                self.assertNotIn("TOP_SECRET_OUTSIDE", res)

        # Invalidation normalizes ./ and backslash paths
        inv = srv.tool_context_invalidate(fresh_session, ["./src\\app.py"])
        self.assertIn("src/app.py", inv)

    def test_walk_files_excludes_sensitive_files(self):
        walked = {srv.rel(p, self.root) for p in srv.walk_files(self.root)}
        self.assertIn("src/app.py", walked)
        self.assertIn("README.md", walked)
        for forbidden in (
            ".env",
            ".env.local",
            "tls.pem",
            "certs/server.key",
            "google-credentials.json",
            "src/aws_credentials.txt",
            ".git/config",
            "secrets/api.txt",
            "config/prod.sops.yaml",
            "age/keys.txt",
        ):
            self.assertNotIn(forbidden, walked)

    def test_shared_capabilities_mcp_tools_read_only_and_portable(self):
        names = [tool.kwargs["name"] if hasattr(tool, "kwargs") else tool.name for tool in srv.PROJECT_TOOLS]
        self.assertIn("shared_capabilities_search", names)
        self.assertIn("shared_capabilities_impact", names)

        # Create a sibling synthetic registry inside an isolated private-data dir
        priv = self.base / "priv"
        cap_dir = priv / "capabilities"
        cap_dir.mkdir(parents=True)
        (cap_dir / "registry.json").write_text(
            json.dumps(
                {
                    "schema_version": 1,
                    "engines": [{"slug": "demo-eng", "repo_dir": "demo-eng", "github_repo": "org/demo-eng"}],
                    "capabilities": [
                        {
                            "id": "demo-eng:flutter:demo_cal",
                            "name": "demo_cal",
                            "engine": "demo-eng",
                            "engine_dir": "demo-eng",
                            "ecosystem": "flutter",
                            "layer": "components",
                            "path": "flutter/components/demo_cal",
                            "description": "Calendar picker widget.",
                            "keywords": ["calendar", "calendrier"],
                            "is_demo": False,
                            "depends_on": [],
                            "used_by_capabilities": [],
                            "used_by_projects": ["sample-app"],
                        }
                    ],
                    "projects": [
                        {
                            "slug": "sample-app",
                            "engine_pin_states": {"demo-eng": "current"},
                        }
                    ],
                    "audit": {"pin_drift_consumers": [], "contract_mirror_drifts": []},
                }
            ),
            encoding="utf-8",
        )
        old_env = os.environ.get("SHIPGLOWS_PRIVATE_DATA_DIR")
        os.environ["SHIPGLOWS_PRIVATE_DATA_DIR"] = str(priv)
        try:
            res_search = json.loads(srv.tool_shared_capabilities_search(self.root, "calendrier"))
            self.assertEqual(res_search["matches"][0]["name"], "demo_cal")
            self.assertNotIn(str(self.base), json.dumps(res_search))

            res_impact = json.loads(srv.tool_shared_capabilities_impact(self.root, "demo_cal"))
            self.assertEqual(res_impact["results"][0]["direct_consumer_projects"], ["sample-app"])
            self.assertNotIn(str(self.base), json.dumps(res_impact))
        finally:
            if old_env is None:
                os.environ.pop("SHIPGLOWS_PRIVATE_DATA_DIR", None)
            else:
                os.environ["SHIPGLOWS_PRIVATE_DATA_DIR"] = old_env

    def test_rglob_tools_skip_sensitive_and_escaping_entries(self):
        (self.root / "src" / "content").mkdir(parents=True)
        (self.root / "src" / "content" / "post.md").write_text("hello public marker\n", encoding="utf-8")
        (self.root / "src" / "content" / "secrets").mkdir()
        (self.root / "src" / "content" / "secrets" / "leak.md").write_text("hello secret marker\n", encoding="utf-8")
        (self.root / "src" / "pages").mkdir(parents=True)
        (self.root / "src" / "pages" / "index.astro").write_text("<h1>Home</h1>\n", encoding="utf-8")
        (self.root / "src" / "pages" / "secrets").mkdir()
        (self.root / "src" / "pages" / "secrets" / "admin.astro").write_text("<h1>Secret</h1>\n", encoding="utf-8")
        (self.root / "src" / "components").mkdir(parents=True)
        (self.root / "src" / "components" / "Card.astro").write_text("<div/>\n", encoding="utf-8")
        (self.root / "src" / "components" / ".env").write_text("SECRET=1\n", encoding="utf-8")

        try:
            os.symlink(self.outside, self.root / "src" / "content" / "escape.md")
            os.symlink(self.outside, self.root / "src" / "pages" / "escape.astro")
            os.symlink(self.outside, self.root / "src" / "components" / "Escape.astro")
        except OSError:
            pass

        search_out = srv.tool_search_content(self.root, "marker")
        self.assertIn("post.md", search_out)
        self.assertNotIn("leak.md", search_out)
        self.assertNotIn("escape.md", search_out)

        pages_out = srv.tool_list_pages(self.root, "astro")
        self.assertIn("index.astro", pages_out)
        self.assertNotIn("admin.astro", pages_out)
        self.assertNotIn("escape.astro", pages_out)

        comp_out = srv.tool_list_components(self.root)
        self.assertIn("Card.astro", comp_out)
        self.assertNotIn(".env", comp_out)
        self.assertNotIn("Escape.astro", comp_out)

        content_out = srv.tool_list_content(self.root)
        self.assertIn("post.md", content_out)
        self.assertNotIn("leak.md", content_out)
        self.assertNotIn("escape.md", content_out)

        struct_out = srv.tool_get_structure(self.root, "astro")
        self.assertIn("src/pages/  (1 files)", struct_out)
        self.assertIn("src/components/  (1 files)", struct_out)
        self.assertIn("src/content/  (1 files)", struct_out)

    def test_walk_files_skips_windows_junctions(self):
        from unittest.mock import patch

        junction_dir = self.root / "src" / "junction_dir"
        junction_dir.mkdir(parents=True)
        (junction_dir / "hidden.py").write_text("SECRET = 1\n", encoding="utf-8")

        orig_check = srv.is_reparse_or_symlink

        def fake_reparse(path):
            if Path(path) == junction_dir.resolve():
                return True
            return orig_check(path)

        with patch.object(srv, "is_reparse_or_symlink", side_effect=fake_reparse):
            walked = {srv.rel(p, self.root) for p in srv.walk_files(self.root)}
        self.assertNotIn("src/junction_dir/hidden.py", walked)

    def test_context_read_clamps_non_positive_max_chars(self):
        big_file = self.root / "src" / "big.py"
        big_file.write_text("x" * (srv.HARD_MAX_READ_CHARS + 500), encoding="utf-8")
        for bad_max in (-10, 0):
            with self.subTest(max_chars=bad_max):
                out = srv.tool_context_read(self.root, self.session, self.sym_index, "src/big.py", "", bad_max)
                body = out.split("\n\n", 1)[1]
                self.assertLessEqual(len(body), srv.HARD_MAX_READ_CHARS)
                self.assertGreater(len(body), 0)

    def test_mcp_state_writers_refuse_symlink_targets(self):
        self.session.data_dir.mkdir(parents=True, exist_ok=True)
        counter = srv.TokenCounter(self.session.data_dir)
        try:
            os.symlink(self.outside, self.session.action_file)
            os.symlink(self.outside, counter.log_file)
        except OSError as exc:
            self.skipTest(f"OS does not permit symlinks without elevation: {exc}")

        with self.assertRaises(ValueError):
            self.session.save_action_graph({"files": {}, "actions": [], "decisions": []})
        with self.assertRaises(ValueError):
            counter._save_log([{"ts": 1}])
        self.assertEqual(self.outside.read_text(encoding="utf-8"), "TOP_SECRET_OUTSIDE")


if __name__ == "__main__":
    unittest.main()
