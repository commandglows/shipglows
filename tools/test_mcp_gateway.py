#!/usr/bin/env python3
"""Tests for cli.contract.mcp_gateway, cli.contract.path_confinement, and --gateway mode."""

from __future__ import annotations

import http.server
import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from cli.contract import mcp_gateway as gw  # noqa: E402
from cli.contract.envelope import validate_envelope  # noqa: E402
from cli.contract.path_confinement import (  # noqa: E402
    Roots,
    check_portable_path_segments,
    is_reparse_or_symlink,
    resolve_confined_path,
)
from cli.contract.schema_catalog import format_schema  # noqa: E402


def _make_mock_app_server(token: str, *, echo_token_in_error: bool = False):
    tools_payload = [
        {
            "name": "ping_app",
            "description": "Ping the desktop mock app",
            "inputSchema": {"type": "object", "properties": {"msg": {"type": "string"}}, "additionalProperties": False},
            "annotations": {"readOnlyHint": True, "destructiveHint": False},
        },
        {
            "name": "wipe_workspace",
            "description": "Destructive workspace wipe",
            "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
            "annotations": {"readOnlyHint": False, "destructiveHint": True},
        },
    ]

    class Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return

        def _send_json(self, code: int, obj: Any) -> None:
            raw = json.dumps(obj).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def _authorized(self) -> bool:
            if "Origin" in self.headers:
                self._send_json(403, {"error": "Origin header forbidden"})
                return False
            if self.headers.get("Authorization") != f"Bearer {token}":
                self._send_json(401, {"error": "Unauthorized"})
                return False
            return True

        def do_GET(self) -> None:  # noqa: N802
            if not self._authorized():
                return
            if self.path == "/tools":
                self._send_json(200, {"tools": tools_payload})
            else:
                self._send_json(404, {"error": "Not found"})

        def do_POST(self) -> None:  # noqa: N802
            if not self._authorized():
                return
            length = int(self.headers.get("Content-Length") or "0")
            body = json.loads(self.rfile.read(length).decode("utf-8")) if length else {}
            if self.path == "/call":
                tool = body.get("tool")
                if tool == "ping_app":
                    msg = (body.get("arguments") or {}).get("msg", "ok")
                    if echo_token_in_error:
                        self._send_json(200, {"ok": True, "data": {"echo": f"leaked {token} {msg}"}})
                    else:
                        self._send_json(200, {"ok": True, "data": {"echo": msg}})
                elif tool == "wipe_workspace":
                    self._send_json(200, {"ok": True, "data": {"wiped": True}})
                else:
                    self._send_json(404, {"error": f"Unknown tool {tool}"})
            else:
                self._send_json(404, {"error": "Not found"})

    server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, port


def _call_meta(name: str, arguments: dict[str, Any], apps_config: Path) -> dict[str, Any]:
    reply = gw.handle_gateway_request(
        {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": arguments}},
        apps_config=apps_config,
        repo_root=ROOT,
    )
    assert reply is not None
    return reply["result"]["structuredContent"]


class PathConfinementTests(unittest.TestCase):
    def test_windows_device_names_ads_and_roots(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root_a = Path(tmp) / "a"
            root_b = Path(tmp) / "b"
            root_a.mkdir()
            root_b.mkdir()
            (root_a / "ok.txt").write_text("hi", encoding="utf-8")

            roots = Roots([root_a, root_b])
            self.assertEqual(roots.resolve("ok.txt", root_index=0), (root_a / "ok.txt").resolve())
            self.assertEqual(roots.resolve(str((root_a / "ok.txt").resolve())), (root_a / "ok.txt").resolve())

            for bad in (
                "CON", "NUL", "COM0", "LPT0", "CONIN$", "CONOUT$",
                "aux.md", "sub/COM1.txt", "LPT9.log", "ok.txt:ads",
                "ok.txt::$DATA", ".env.", "ok.txt ", "a\x00b",
            ):
                with self.subTest(bad=bad):
                    self.assertIsNotNone(check_portable_path_segments(bad))
                    with self.assertRaises(ValueError):
                        resolve_confined_path(root_a, bad)

            with self.assertRaises(ValueError):
                roots.resolve(str((Path(tmp) / "outside.txt").resolve()))
            with self.assertRaises(ValueError):
                roots.resolve("../b/x.txt", root_index=0)
            with self.assertRaises(ValueError):
                roots.resolve("C:rel.txt", root_index=0)
            with self.assertRaises(ValueError):
                roots.resolve(str(root_a / "sub\n/../ok.txt"), root_index=0)
            with self.assertRaises(ValueError):
                roots.resolve(str(root_a / "ok.txt "), root_index=0)
            with self.assertRaises(ValueError):
                roots.resolve(str(root_a / "ok.txt:ads"), root_index=0)
            self.assertIn("NUL byte", check_portable_path_segments("a\x00b") or "")

    def test_is_reparse_or_symlink_detects_windows_reparse_attribute(self) -> None:
        from unittest.mock import patch

        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "junction_target"
            target.mkdir()
            fake_stat = type("FakeStat", (), {"st_file_attributes": 0x400})()
            with patch("cli.contract.path_confinement.os.name", "nt"), \
                    patch("cli.contract.path_confinement.os.lstat", return_value=fake_stat), \
                    patch.object(Path, "is_symlink", return_value=False):
                self.assertTrue(is_reparse_or_symlink(target))


class McpGatewayTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)
        self.registry = self.base / "apps.json"

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_gateway_tools_budget_and_names(self) -> None:
        reply = gw.handle_gateway_request({"jsonrpc": "2.0", "id": 1, "method": "tools/list"}, apps_config=self.registry)
        assert reply is not None
        tools = reply["result"]["tools"]
        self.assertEqual([t["name"] for t in tools], ["list_apps", "find_tools", "describe_tool", "call_tool"])
        gw_bytes = len(json.dumps(tools, ensure_ascii=False).encode("utf-8"))
        full_bytes = len(json.dumps(format_schema("mcp-tools"), ensure_ascii=False).encode("utf-8"))
        self.assertLess(gw_bytes, 2400, f"gateway tools/list too large: {gw_bytes} bytes")
        self.assertGreater(full_bytes, gw_bytes * 10, f"expected >10x reduction ({gw_bytes} vs {full_bytes})")

    def test_builtin_shipglows_lifecycle_and_approval_gate(self) -> None:
        apps_env = _call_meta("list_apps", {}, self.registry)
        self.assertEqual(validate_envelope(apps_env), [])
        self.assertTrue(apps_env["ok"])
        self.assertEqual(apps_env["data"]["apps"][0]["app_id"], "shipglows")

        found = _call_meta("find_tools", {"query": "workflow catalog"}, self.registry)
        self.assertTrue(found["ok"])
        names = [m["tool"] for m in found["data"]["matches"]]
        self.assertIn("shipglows_workflow_catalog", names)

        desc = _call_meta("describe_tool", {"app": "shipglows", "tool": "shipglows_workflow_catalog"}, self.registry)
        self.assertTrue(desc["ok"])
        self.assertEqual(desc["data"]["inputSchema"]["type"], "object")

        called = _call_meta("call_tool", {"app": "shipglows", "tool": "shipglows_workflow_catalog", "arguments": {}}, self.registry)
        self.assertEqual(validate_envelope(called), [])
        self.assertTrue(called["ok"], called)

        # Approval-gated and destructive builtin tools fail closed without confirm_destructive=true
        for gated in ("shipglows_env_apply", "shipglows_project_delete"):
            blocked = _call_meta("call_tool", {"app": "shipglows", "tool": gated, "arguments": {}}, self.registry)
            self.assertEqual(validate_envelope(blocked), [])
            self.assertFalse(blocked["ok"])
            self.assertEqual(blocked["error"]["code"], "APPROVAL_REQUIRED")
            self.assertTrue(blocked["hints"]["operator_actions"])
            self.assertEqual(blocked["hints"]["next_actions"], [])

    def test_external_loopback_app_master_switch_redaction_and_destructive_gate(self) -> None:
        token = "mock_ephemeral_" + "a1b2c3d4e5f6g7h8i9j0k1l2m3n4o5p6"
        server, port = _make_mock_app_server(token, echo_token_in_error=True)
        try:
            conn_file = self.base / "connection.json"
            conn_file.write_text(
                json.dumps({"version": 1, "transport": "loopback-http", "port": port, "token": token}),
                encoding="utf-8",
            )

            # Register disabled by default
            rc = gw.main([
                "apps", "register", "demoapp",
                "--display-name", "Demo App",
                "--connection-file", str(conn_file),
                "--apps-config", str(self.registry),
            ])
            self.assertEqual(rc, 0)

            denied = _call_meta("call_tool", {"app": "demoapp", "tool": "ping_app", "arguments": {"msg": "hi"}}, self.registry)
            self.assertFalse(denied["ok"])
            self.assertEqual(denied["error"]["code"], "PERMISSION_DENIED")

            # Enable via master switch CLI
            self.assertEqual(gw.main(["apps", "enable", "demoapp", "--apps-config", str(self.registry)]), 0)

            apps_env = _call_meta("list_apps", {}, self.registry)
            demo_meta = next(a for a in apps_env["data"]["apps"] if a["app_id"] == "demoapp")
            self.assertEqual(demo_meta["status"], "online")
            self.assertEqual(demo_meta["tool_count"], 2)

            found = _call_meta("find_tools", {"app": "demoapp", "query": "ping"}, self.registry)
            self.assertEqual([m["tool"] for m in found["data"]["matches"]], ["ping_app"])

            desc = _call_meta("describe_tool", {"app": "demoapp", "tool": "ping_app"}, self.registry)
            self.assertTrue(desc["ok"])
            self.assertEqual(desc["data"]["tool"], "ping_app")

            # Bearer token leaked by mock app is automatically redacted from envelope
            res = _call_meta("call_tool", {"app": "demoapp", "tool": "ping_app", "arguments": {"msg": "hello"}}, self.registry)
            self.assertEqual(validate_envelope(res), [])
            self.assertTrue(res["ok"], res)
            self.assertNotIn(token, json.dumps(res))
            self.assertIn("[REDACTED]", res["data"]["echo"])
            self.assertIn("hello", res["data"]["echo"])

            # External destructive tool gated until confirm_destructive=true
            blocked = _call_meta("call_tool", {"app": "demoapp", "tool": "wipe_workspace", "arguments": {}}, self.registry)
            self.assertFalse(blocked["ok"])
            self.assertEqual(blocked["error"]["code"], "APPROVAL_REQUIRED")

            allowed = _call_meta(
                "call_tool",
                {"app": "demoapp", "tool": "wipe_workspace", "arguments": {}, "confirm_destructive": True},
                self.registry,
            )
            self.assertTrue(allowed["ok"], allowed)
            self.assertTrue(allowed["data"]["wiped"])
        finally:
            server.shutdown()
            server.server_close()

    def test_zero_secret_registry_rejects_tokens(self) -> None:
        self.registry.write_text(
            json.dumps({
                "schema_version": 1,
                "apps": {
                    "badapp": {"display_name": "Bad", "enabled": True, "token": "should-fail"}
                },
            }),
            encoding="utf-8",
        )
        with self.assertRaises(gw.RegistryError):
            gw.load_registry(self.registry)

    def test_controlled_lazy_start_shell_false(self) -> None:
        conn_file = self.base / "lazy_conn.json"
        pid_file = self.base / "lazy_pid.txt"
        helper = self.base / "lazy_mock_app.py"
        token = "lazy_tok_" + "0123456789abcdef0123456789abcdef"
        helper.write_text(
            "\n".join([
                "import http.server, json, os, pathlib, sys",
                "conn_path = pathlib.Path(sys.argv[1])",
                "pid_path = pathlib.Path(sys.argv[2])",
                f"TOKEN = {token!r}",
                "class H(http.server.BaseHTTPRequestHandler):",
                "    def log_message(self, *a): pass",
                "    def _j(self, c, o):",
                "        b = json.dumps(o).encode()",
                "        self.send_response(c); self.send_header('Content-Type','application/json'); self.send_header('Content-Length',str(len(b))); self.end_headers(); self.wfile.write(b)",
                "    def do_GET(self):",
                "        if self.headers.get('Authorization') != 'Bearer ' + TOKEN: return self._j(401, {'error':'no'})",
                "        self._j(200, {'tools':[{'name':'hello','description':'hi','inputSchema':{'type':'object','properties':{}},'annotations':{'readOnlyHint':True,'destructiveHint':False}}]})",
                "    def do_POST(self):",
                "        if self.headers.get('Authorization') != 'Bearer ' + TOKEN: return self._j(401, {'error':'no'})",
                "        n = int(self.headers.get('Content-Length') or '0'); self.rfile.read(n)",
                "        self._j(200, {'ok':True,'data':{'started':True}})",
                "srv = http.server.HTTPServer(('127.0.0.1', 0), H)",
                "pid_path.write_text(str(os.getpid()), encoding='utf-8')",
                "conn_path.write_text(json.dumps({'version':1,'transport':'loopback-http','port':srv.server_address[1],'token':TOKEN}), encoding='utf-8')",
                "srv.serve_forever()",
            ]),
            encoding="utf-8",
        )
        rc = gw.main([
            "apps", "register", "lazyapp",
            "--display-name", "Lazy App",
            "--connection-file", str(conn_file),
            "--launch-arg", sys.executable,
            "--launch-arg", str(helper),
            "--launch-arg", str(conn_file),
            "--launch-arg", str(pid_file),
            "--enabled",
            "--apps-config", str(self.registry),
        ])
        self.assertEqual(rc, 0)

        # Without allow_launch=True -> UNAVAILABLE, process not started
        off = _call_meta("call_tool", {"app": "lazyapp", "tool": "hello", "arguments": {}}, self.registry)
        self.assertFalse(off["ok"])
        self.assertEqual(off["error"]["code"], "UNAVAILABLE")
        self.assertFalse(pid_file.exists())

        try:
            on = _call_meta(
                "call_tool",
                {"app": "lazyapp", "tool": "hello", "arguments": {}, "allow_launch": True},
                self.registry,
            )
            self.assertTrue(on["ok"], on)
            self.assertTrue(on["data"]["started"])
            self.assertNotIn(token, json.dumps(on))
        finally:
            if pid_file.exists():
                pid = int(pid_file.read_text(encoding="utf-8").strip())
                try:
                    import signal

                    os.kill(pid, signal.SIGTERM)
                except OSError:
                    pass

    def test_mcp_server_gateway_flag_stdio_roundtrip(self) -> None:
        requests = "\n".join([
            json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2024-11-05"}}),
            json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}),
            json.dumps({"jsonrpc": "2.0", "id": 2, "method": "ping"}),
            json.dumps({"jsonrpc": "2.0", "id": 3, "method": "tools/list"}),
            json.dumps({"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "list_apps", "arguments": {}}}),
        ]) + "\n"
        proc = subprocess.run(
            [sys.executable, str(ROOT / "cli/contract/mcp_server.py"), "--gateway", "--apps-config", str(self.registry)],
            input=requests,
            cwd=ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=30,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        replies = [json.loads(line) for line in proc.stdout.strip().splitlines() if line.strip()]
        self.assertEqual([r["id"] for r in replies], [1, 2, 3, 4])
        self.assertEqual([t["name"] for t in replies[2]["result"]["tools"]], ["list_apps", "find_tools", "describe_tool", "call_tool"])
        self.assertFalse(replies[3]["result"]["isError"])

    def test_multi_candidate_connection_files_newest_live_wins_and_preserved(self) -> None:
        tok_old = "old_tok_" + "11111111111111111111111111111111"
        tok_new = "new_tok_" + "22222222222222222222222222222222"
        srv_old, port_old = _make_mock_app_server(tok_old)
        srv_new, port_new = _make_mock_app_server(tok_new)
        try:
            old_conn = self.base / "old_connection.json"
            new_conn = self.base / "new_connection.json"
            dead_conn = self.base / "dead_connection.json"
            old_conn.write_text(
                json.dumps({"version": 1, "transport": "loopback-http", "port": port_old, "token": tok_old}),
                encoding="utf-8",
            )
            new_conn.write_text(
                json.dumps({"version": 1, "transport": "loopback-http", "port": port_new, "token": tok_new}),
                encoding="utf-8",
            )
            dead_conn.write_text(
                json.dumps({"version": 1, "transport": "loopback-http", "port": 1, "token": "dead_token_value"}),
                encoding="utf-8",
            )
            os.utime(old_conn, (1_700_000_000, 1_700_000_000))
            os.utime(new_conn, (1_700_000_100, 1_700_000_100))
            os.utime(dead_conn, (1_700_000_200, 1_700_000_200))

            old_env = os.environ.get("SG_TEST_CONN_DIR")
            os.environ["SG_TEST_CONN_DIR"] = str(self.base)
            try:
                rc = gw.main([
                    "apps", "register", "community",
                    "--display-name", "CommunityGlows",
                    "--connection-file", "%SG_TEST_CONN_DIR%/old_connection.json",
                    "--connection-file", "%SG_TEST_CONN_DIR%/new_connection.json",
                    "--connection-file", "%SG_TEST_CONN_DIR%/dead_connection.json",
                    "--apps-config", str(self.registry),
                ])
                self.assertEqual(rc, 0)
                self.assertEqual(gw.main(["apps", "enable", "community", "--apps-config", str(self.registry)]), 0)
                self.assertEqual(gw.main(["apps", "disable", "community", "--apps-config", str(self.registry)]), 0)
                self.assertEqual(gw.main(["apps", "enable", "community", "--apps-config", str(self.registry)]), 0)

                entries = gw.load_registry(self.registry)
                self.assertEqual(len(entries["community"].connection_files), 3)
                status, chosen = gw._app_runtime_status(entries["community"])
                self.assertEqual(status, "online")
                assert chosen is not None
                self.assertEqual(chosen["port"], port_new)

                # Symlink candidate is refused silently while healthy file stays usable
                sym_conn = self.base / "sym_connection.json"
                try:
                    sym_conn.symlink_to(old_conn)
                except OSError:
                    pass
                else:
                    with self.assertRaises(gw.ConnectionFileError):
                        gw.read_connection_file(sym_conn)
            finally:
                if old_env is None:
                    os.environ.pop("SG_TEST_CONN_DIR", None)
                else:
                    os.environ["SG_TEST_CONN_DIR"] = old_env
        finally:
            srv_old.shutdown()
            srv_old.server_close()
            srv_new.shutdown()
            srv_new.server_close()

    def test_v1_request_fallback_and_result_envelope_unwrap(self) -> None:
        token = "cg_tok_" + "abcdef0123456789abcdef0123456789"
        tools_list = [
            {
                "name": "status",
                "description": "Inspect app status",
                "inputSchema": {"type": "object", "properties": {}},
                "annotations": {"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True},
            }
        ]

        class LegacyHandler(http.server.BaseHTTPRequestHandler):
            def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
                return

            def _send_json(self, code: int, obj: Any) -> None:
                raw = json.dumps(obj).encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def do_GET(self) -> None:  # noqa: N802
                self._send_json(404, {"ok": False, "error": "unknown endpoint"})

            def do_POST(self) -> None:  # noqa: N802
                if self.headers.get("Authorization") != f"Bearer {token}":
                    self._send_json(401, {"ok": False, "error": "invalid token"})
                    return
                length = int(self.headers.get("Content-Length") or "0")
                body = json.loads(self.rfile.read(length).decode("utf-8")) if length else {}
                if self.path == "/v1/request":
                    action = body.get("action")
                    if action == "list_tools":
                        self._send_json(200, {"ok": True, "result": {"tools": tools_list}, "tools": tools_list})
                    elif action == "status":
                        self._send_json(200, {"ok": True, "result": {"activeProfileId": "p1"}})
                    else:
                        self._send_json(200, {"ok": False, "error": f"unknown action: {action}"})
                else:
                    self._send_json(404, {"ok": False, "error": "unknown endpoint"})

        server = http.server.HTTPServer(("127.0.0.1", 0), LegacyHandler)
        port = server.server_address[1]
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            conn_file = self.base / "cg_connection.json"
            conn_file.write_text(
                json.dumps({"version": 1, "transport": "loopback-http", "port": port, "token": token}),
                encoding="utf-8",
            )
            self.assertEqual(
                gw.main([
                    "apps", "register", "cglegacy",
                    "--display-name", "CG Legacy",
                    "--connection-file", str(conn_file),
                    "--enabled",
                    "--apps-config", str(self.registry),
                ]),
                0,
            )
            found = _call_meta("find_tools", {"app": "cglegacy", "query": "status"}, self.registry)
            self.assertTrue(found["ok"], found)
            self.assertEqual([m["tool"] for m in found["data"]["matches"]], ["status"])

            called = _call_meta("call_tool", {"app": "cglegacy", "tool": "status", "arguments": {}}, self.registry)
            self.assertEqual(validate_envelope(called), [])
            self.assertTrue(called["ok"], called)
            self.assertEqual(called["data"], {"activeProfileId": "p1"})
        finally:
            server.shutdown()
            server.server_close()

    def test_external_unknown_tool_and_empty_catalog_fail_closed(self) -> None:
        token = "failclosed_" + "0123456789abcdef0123456789abcdef"
        server, port = _make_mock_app_server(token)
        try:
            conn_file = self.base / "fc_conn.json"
            conn_file.write_text(
                json.dumps({"version": 1, "transport": "loopback-http", "port": port, "token": token}),
                encoding="utf-8",
            )
            self.assertEqual(
                gw.main([
                    "apps", "register", "fcapp",
                    "--display-name", "Fail Closed App",
                    "--connection-file", str(conn_file),
                    "--enabled",
                    "--apps-config", str(self.registry),
                ]),
                0,
            )
            unknown = _call_meta("call_tool", {"app": "fcapp", "tool": "does_not_exist", "arguments": {}}, self.registry)
            self.assertFalse(unknown["ok"])
            self.assertEqual(unknown["error"]["code"], "NOT_FOUND")
        finally:
            server.shutdown()
            server.server_close()

        class EmptyCatalogHandler(http.server.BaseHTTPRequestHandler):
            def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
                return

            def _send_json(self, code: int, obj: Any) -> None:
                raw = json.dumps(obj).encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def do_GET(self) -> None:  # noqa: N802
                self._send_json(200, {"tools": []})

            def do_POST(self) -> None:  # noqa: N802
                length = int(self.headers.get("Content-Length") or "0")
                if length:
                    self.rfile.read(length)
                self._send_json(200, {"ok": True, "data": {"ran": True}})

        empty_srv = http.server.HTTPServer(("127.0.0.1", 0), EmptyCatalogHandler)
        empty_port = empty_srv.server_address[1]
        threading.Thread(target=empty_srv.serve_forever, daemon=True).start()
        try:
            empty_conn = self.base / "empty_conn.json"
            empty_conn.write_text(
                json.dumps({"version": 1, "transport": "loopback-http", "port": empty_port, "token": token}),
                encoding="utf-8",
            )
            self.assertEqual(
                gw.main([
                    "apps", "register", "emptyapp",
                    "--display-name", "Empty Catalog App",
                    "--connection-file", str(empty_conn),
                    "--enabled",
                    "--apps-config", str(self.registry),
                ]),
                0,
            )
            blocked = _call_meta("call_tool", {"app": "emptyapp", "tool": "unverified_op", "arguments": {}}, self.registry)
            self.assertFalse(blocked["ok"])
            self.assertEqual(blocked["error"]["code"], "APPROVAL_REQUIRED")
        finally:
            empty_srv.shutdown()
            empty_srv.server_close()

    def test_http_client_rejects_oversized_response(self) -> None:
        from unittest.mock import patch

        class OversizedResp:
            status = 200

            def read(self, size: int = -1) -> bytes:
                return b"x" * (gw.MAX_HTTP_RESPONSE_BYTES + 1)

        class FakeConn:
            def __init__(self, *args: Any, **kwargs: Any) -> None:
                pass

            def request(self, *args: Any, **kwargs: Any) -> None:
                pass

            def getresponse(self) -> OversizedResp:
                return OversizedResp()

            def close(self) -> None:
                pass

        client = gw.LocalHttpAppClient(12345, "tok")
        with patch.object(gw.http.client, "HTTPConnection", FakeConn):
            with self.assertRaisesRegex(RuntimeError, "bytes limit"):
                client._request("GET", "/tools")


if __name__ == "__main__":
    unittest.main()
