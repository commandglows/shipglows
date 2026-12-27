#!/usr/bin/env python3
"""Cross-CLI contract conformance tests for ShipGlows unified agent contracts."""

from __future__ import annotations

import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from cli.contract import (  # noqa: E402
    ERROR_CODES,
    MAX_REDACTION_DEPTH,
    SCHEMA_VERSION,
    build_error_envelope,
    build_success_envelope,
    redact,
    resolve_exit_code,
    validate_envelope,
)
from cli.contract.mcp_server import handle_request  # noqa: E402
from cli.contract.runner import ArgumentValidationError, invoke_operation, validate_arguments  # noqa: E402
from cli.contract.schema_catalog import (  # noqa: E402
    COMMAND_SPECS,
    format_schema,
    resolve_command_spec,
    static_read_only,
)
from cli.contract.workflow import (  # noqa: E402
    WorkflowError,
    resume_workflow,
    start_workflow,
    status_workflow,
    stop_workflow,
    workflow_run_to_envelope,
)


class EnvelopeAndErrorContractTests(unittest.TestCase):
    def test_success_and_error_envelopes_satisfy_invariants(self) -> None:
        ok_env = build_success_envelope("env.inspect", {"ready": True}, next_actions=["shipglows env plan"])
        self.assertEqual(validate_envelope(ok_env), [])
        self.assertEqual(ok_env["schema_version"], SCHEMA_VERSION)
        self.assertEqual(ok_env["hints"], {"next_actions": ["shipglows env plan"], "operator_actions": []})

        err_env = build_error_envelope("env.apply", "STALE_PLAN", "digest mismatch")
        self.assertEqual(validate_envelope(err_env), [])
        self.assertFalse(err_env["ok"])
        self.assertEqual(err_env["error"]["code"], "STALE_PLAN")
        self.assertTrue(err_env["error"]["details"]["replay_safe"])
        self.assertFalse(err_env["error"]["details"]["outcome_unknown"])

    def test_unregistered_error_code_is_rejected(self) -> None:
        with self.assertRaises(KeyError):
            build_error_envelope("env.inspect", "NON_EXISTENT_CODE")

        bad = build_error_envelope("env.inspect", "INVALID_PARAM")
        bad["error"]["code"] = "BOGUS"
        self.assertTrue(any("unregistered" in msg for msg in validate_envelope(bad)))

    def test_deterministic_errors_never_claim_outcome_unknown(self) -> None:
        env = build_error_envelope("doc.apply", "INVALID_PARAM", "bad flag", outcome_unknown=True)
        self.assertFalse(env["error"]["details"]["outcome_unknown"])
        self.assertEqual(validate_envelope(env), [])

    def test_every_command_spec_references_registered_error_codes(self) -> None:
        for spec in COMMAND_SPECS:
            for code in spec.error_codes:
                self.assertIn(code, ERROR_CODES, f"{spec.operation_id} uses unregistered code {code}")

    def test_sysexits_mapping(self) -> None:
        self.assertEqual(resolve_exit_code(True, mode="default"), 0)
        self.assertEqual(resolve_exit_code(True, mode="sysexits"), 0)
        self.assertEqual(resolve_exit_code(False, "INVALID_PARAM", mode="default"), 1)
        self.assertEqual(resolve_exit_code(False, "INVALID_PARAM", mode="sysexits"), 64)
        self.assertEqual(resolve_exit_code(False, "AUTH_REQUIRED", mode="sysexits"), 77)
        self.assertEqual(resolve_exit_code(False, "RATE_LIMITED", mode="sysexits"), 75)
        self.assertEqual(resolve_exit_code(False, "LOCAL_IO_ERROR", mode="sysexits"), 74)


class SchemaAndMcpParityTests(unittest.TestCase):
    def test_operation_and_tool_names_are_unique(self) -> None:
        ops = [spec.operation_id for spec in COMMAND_SPECS]
        tools = [spec.tool_name for spec in COMMAND_SPECS]
        self.assertEqual(len(ops), len(set(ops)))
        self.assertEqual(len(tools), len(set(tools)))

    def test_mcp_tools_export_matches_runtime_tools_list_exactly(self) -> None:
        exported = format_schema("mcp-tools")
        live = handle_request({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
        self.assertIsNotNone(live)
        self.assertEqual(exported, live["result"]["tools"])
        for entry in exported:
            spec = resolve_command_spec(entry["name"])
            self.assertEqual(entry["annotations"]["readOnlyHint"], static_read_only(spec))
            self.assertEqual(entry["inputSchema"].get("type"), "object")
            self.assertFalse(entry["inputSchema"].get("additionalProperties", True))

    def test_openai_and_anthropic_exports_flatten_top_level_combinators(self) -> None:
        forbidden = {"anyOf", "oneOf", "allOf", "not", "if", "then", "else"}
        openai_tools = format_schema("openai-tools")
        anthropic_tools = format_schema("anthropic-tools")
        self.assertEqual(len(openai_tools), len(COMMAND_SPECS))
        self.assertEqual(len(anthropic_tools), len(COMMAND_SPECS))

        for item in openai_tools:
            params = item["function"]["parameters"]
            self.assertFalse(forbidden & set(params.keys()), item["function"]["name"])
            if item["function"]["name"] in {"shipglows_resource_resolve", "shipglows_alexandria_find"}:
                self.assertIn("Parameter constraints", item["function"]["description"])

        for item in anthropic_tools:
            self.assertFalse(forbidden & set(item["input_schema"].keys()), item["name"])


class RedactionContractTests(unittest.TestCase):
    def test_deep_redaction_and_non_credential_preservation(self) -> None:
        nested: dict = {"leaf": "ok"}
        for i in range(MAX_REDACTION_DEPTH + 20):
            nested = {f"level_{i}": nested}

        fake_ghp = "ghp_" + "1234567890" + "abcdefghij"
        fake_opr = "opr_live_" + "abcd1234efgh5678"
        payload = {
            "max_tokens": 12000,
            "token_expires_in": 3600,
            "estimated_tokens": 450,
            "accessToken": "secret-camel-value",
            "github": fake_ghp,
            "opr_note": f"key {fake_opr} leaked",
            "header": "Authorization: Bearer secret-bearer-123",
            "cookies": "cookie: a=111; b=222",
            "url": "https://user:pass@example.test/api?token=secret-q&page=2",
            "deep": nested,
        }
        cleaned = redact(payload)
        serialized = json.dumps(cleaned)
        for secret in ("secret-camel-value", fake_ghp, fake_opr, "secret-bearer-123", "111", "222", "pass", "secret-q"):
            self.assertNotIn(secret, serialized)
        self.assertEqual(cleaned["max_tokens"], 12000)
        self.assertEqual(cleaned["token_expires_in"], 3600)
        self.assertEqual(cleaned["estimated_tokens"], 450)
        self.assertIn("page=2", cleaned["url"])
        self.assertNotIn('"leaf": "ok"', json.dumps(cleaned["deep"]))
        self.assertEqual(redact("Digest opaque-digest-value"), "[REDACTED]")

    def test_shipglows_and_provider_prefixes_redact_while_entity_ids_stay_visible(self) -> None:
        fake_sg_live = "sg_live_" + "AbCdEf1234567890"
        fake_sg_hook = "sg_hook_" + "ZyXwVu9876543210"
        fake_sg_pat = "sg_pat_" + "0123456789abcdef"
        fake_whsec = "whsec_" + "1234567890abcdefghij"
        fake_akia = "AKIA" + "1234567890ABCDEF"
        extra_val = "CustomOpaqueValueForExtraTest42"
        payload = {
            "live_note": f"leaked {fake_sg_live}",
            "hook_val": fake_sg_hook,
            "pat_val": fake_sg_pat,
            "webhook": f"sig {fake_whsec}",
            "aws": fake_akia,
            "extra_note": f"value={extra_val}",
            "task_id": "task_01JXYZ1234567890ABCDEF",
            "job_id": "job_01JXYZ1234567890ABCDEF",
            "feedback_id": "fb_01JXYZ1234567890ABCDEF",
            "workflow_id": "wfr_1234567890abcdef",
        }
        cleaned = redact(payload, extra_secrets=(extra_val,))
        serialized = json.dumps(cleaned)
        for secret in (fake_sg_live, fake_sg_hook, fake_sg_pat, fake_whsec, fake_akia, extra_val):
            self.assertNotIn(secret, serialized)
        for entity_id in (
            "task_01JXYZ1234567890ABCDEF",
            "job_01JXYZ1234567890ABCDEF",
            "fb_01JXYZ1234567890ABCDEF",
            "wfr_1234567890abcdef",
        ):
            self.assertIn(entity_id, serialized)

    def test_uri_and_key_redaction_preserves_non_secret_ids(self) -> None:
        fake_sk_live = "sk_live_" + "1234567890abcdef"
        fake_rk_live = "rk_live_" + "abcdef1234567890"
        fake_pk_live = "pk_live_" + "1234567890abcdef"
        fake_pem = "-----BEGIN RSA PRIVATE KEY-----\nMIIEowIBAAKCAQEA\n-----END RSA PRIVATE KEY-----"
        payload = {
            "pg": "postgresql://appuser:supersecret@db.internal:5432/prod?sslmode=require&token=tok123",
            "redis": "redis://:redissecret@cache.internal:6379/0",
            "wss": "wss://svc:wssecret@stream.example.test/ws",
            "ipv6": "http://admin:v6secret@[::1]:8080/api?page=2",
            "stripe_sk": f"key={fake_sk_live}",
            "stripe_rk": f"key={fake_rk_live}",
            "stripe_pk": fake_pk_live,
            "pem": fake_pem,
        }
        cleaned = redact(payload)
        serialized = json.dumps(cleaned)
        for secret in ("supersecret", "tok123", "redissecret", "wssecret", "v6secret", fake_sk_live, fake_rk_live, "MIIEowIBAAKCAQEA"):
            self.assertNotIn(secret, serialized)
        self.assertIn("[::1]:8080", cleaned["ipv6"])
        self.assertIn("page=2", cleaned["ipv6"])
        self.assertIn(fake_pk_live, cleaned["stripe_pk"])

    def test_protect_private_path_refuses_symlinks(self) -> None:
        import os
        from cli.contract.redaction import PrivatePathError, protect_private_path

        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "real.json"
            target.write_text("{}", encoding="utf-8")
            link = Path(tmp) / "link.json"
            try:
                os.symlink(target, link)
            except OSError as exc:
                self.skipTest(f"OS does not permit symlinks without elevation: {exc}")
            with self.assertRaises(PrivatePathError):
                protect_private_path(link)


class RunnerValidationAndTimeoutTests(unittest.TestCase):
    def test_strict_argument_validation(self) -> None:
        spec = resolve_command_spec("resource.get")
        # Optional None is dropped; required None is missing.
        cleaned = validate_arguments(spec, {"resource_id": "shared:architecture", "outline": None})
        self.assertEqual(cleaned, {"resource_id": "shared:architecture"})

        with self.assertRaises(ArgumentValidationError):
            validate_arguments(spec, {"resource_id": None})
        with self.assertRaises(ArgumentValidationError):
            validate_arguments(spec, {"resource_id": "shared:architecture", "unknown": 1})
        with self.assertRaises(ArgumentValidationError):
            validate_arguments(spec, {"resource_id": "shared:architecture", "sections": ["ok", 42]})

        search_spec = resolve_command_spec("web.search")
        with self.assertRaises(ArgumentValidationError):
            validate_arguments(search_spec, {"queries": ["x"], "max_results": True})
        with self.assertRaises(ArgumentValidationError):
            validate_arguments(search_spec, {"queries": ["x"], "provider": ""})

    def test_timeout_semantics_separate_readonly_from_write_unknown_outcome(self) -> None:
        with patch("cli.contract.runner._run_with_timeout", side_effect=subprocess.TimeoutExpired(["x"], 1.0)):
            ro_env, ro_rc = invoke_operation("env.inspect", {"project": str(ROOT)}, timeout=1.0)
            self.assertEqual(ro_rc, 1)
            self.assertEqual(ro_env["error"]["code"], "OPERATION_TIMEOUT")
            self.assertTrue(ro_env["error"]["recoverable"])
            self.assertTrue(ro_env["error"]["details"]["replay_safe"])
            self.assertFalse(ro_env["error"]["details"]["outcome_unknown"])

            wr_env, wr_rc = invoke_operation(
                "doc.apply",
                {"file": "README.md", "base_sha256": "a" * 64, "ops_file": "ops.json"},
                timeout=1.0,
            )
            self.assertEqual(wr_rc, 1)
            self.assertEqual(wr_env["error"]["code"], "OPERATION_TIMEOUT")
            self.assertFalse(wr_env["error"]["recoverable"])
            self.assertFalse(wr_env["error"]["details"]["replay_safe"])
            self.assertTrue(wr_env["error"]["details"]["outcome_unknown"])
            self.assertTrue(wr_env["hints"]["operator_actions"])

    def test_web_fetch_flag_ordering_places_envelope_before_double_dash(self) -> None:
        env, rc = invoke_operation("web.fetch", {"urls": ["https://example.invalid"], "provider": "http"}, timeout=10.0)
        self.assertEqual(rc, 1)
        self.assertEqual(env["error"]["code"], "ALL_PROVIDERS_FAILED")


class LegacyCliEnvelopeBridgeTests(unittest.TestCase):
    def test_core_python_clis_emit_valid_envelopes_with_opt_in_flag(self) -> None:
        cases = (
            ([sys.executable, str(ROOT / "cli/environment/shipglows_environment.py"), "--envelope", "inspect", "--project", str(ROOT)], 0, "env.inspect"),
            ([sys.executable, str(ROOT / "cli/private_data.py"), "--envelope", "status"], 0, "private_data.status"),
            ([sys.executable, str(ROOT / "tools/doc_patch.py"), "--envelope", "inspect", str(ROOT / "README.md")], 0, "doc.inspect"),
            ([sys.executable, str(ROOT / "tools/resource_resolver.py"), "--envelope", "--skill", "sg-design", "--intent", "logo"], 0, "resource.resolve"),
            ([sys.executable, str(ROOT / "tools/shipglows_alexandria.py"), "--envelope", "routes"], 0, "web.alexandria_routes"),
            ([sys.executable, str(ROOT / "cli/shipglows_readwise.py"), "--envelope", "status"], 0, "readwise.status"),
        )
        for cmd, expected_rc, expected_op in cases:
            proc = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30)
            self.assertEqual(proc.returncode, expected_rc, proc.stderr)
            parsed = json.loads(proc.stdout.strip())
            self.assertEqual(validate_envelope(parsed), [], cmd)
            self.assertEqual(parsed["command"], expected_op)
            self.assertTrue(parsed["ok"])

    def test_usage_error_under_envelope_and_sysexits(self) -> None:
        proc = subprocess.run(
            [sys.executable, str(ROOT / "cli/contract/shipglows_schema.py"), "--format", "bogus", "--exit-codes", "sysexits"],
            cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=15,
        )
        self.assertEqual(proc.returncode, 64)
        parsed = json.loads(proc.stdout.strip())
        self.assertEqual(validate_envelope(parsed), [])
        self.assertFalse(parsed["ok"])
        self.assertEqual(parsed["error"]["code"], "INVALID_PARAM")
        self.assertFalse(parsed["error"]["details"]["outcome_unknown"])

    def test_project_control_envelope_error_on_invalid_stdin(self) -> None:
        proc = subprocess.run(
            [sys.executable, str(ROOT / "cli/project_control.py"), "--envelope", "create"],
            input="{not-json",
            cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=15,
        )
        self.assertEqual(proc.returncode, 1)
        parsed = json.loads(proc.stdout.strip())
        self.assertEqual(validate_envelope(parsed), [])
        self.assertEqual(parsed["error"]["code"], "INVALID_PARAM")

    def test_scraping_up_keeps_stdout_pure_under_envelope(self) -> None:
        import tools.shipglows_scraping as scraping

        stdout_buf = io.StringIO()
        stderr_buf = io.StringIO()
        fake_proc = subprocess.CompletedProcess(["docker"], 0, "", "")
        with patch.object(scraping, "start_docker", return_value=(True, "27.0")), \
             patch.object(scraping, "ensure_token", return_value=False), \
             patch.object(scraping, "compose", return_value=fake_proc) as compose_mock, \
             patch.object(scraping, "wait_ready", return_value={"searxng": {"ready": True}, "crawl4ai": {"ready": True}}), \
             redirect_stdout(stdout_buf), redirect_stderr(stderr_buf):
            rc = scraping.main(["--envelope", "up"])
        self.assertEqual(rc, 0)
        self.assertTrue(compose_mock.call_args.kwargs.get("stream_to_stderr"))
        parsed = json.loads(stdout_buf.getvalue().strip())
        self.assertEqual(validate_envelope(parsed), [])
        self.assertTrue(parsed["ok"])


class WorkflowEngineTests(unittest.TestCase):
    def test_checkpoint_resume_from_transient_failure(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            state_dir = Path(tmp) / "state"
            calls: list[str] = []

            def flaky_executor(op_id: str, args: dict, timeout: float):
                calls.append(op_id)
                if op_id == "env.plan" and calls.count("env.plan") <= 2:
                    return build_error_envelope(op_id, "NETWORK_ERROR", "transient"), 1
                return build_success_envelope(op_id, {"op": op_id, "plan": {"executable": False}}), 0

            run1 = start_workflow("project_health_check", {"project": "."}, max_retries=1, state_dir=state_dir, executor=flaky_executor)
            self.assertEqual(run1["status"], "failed")
            self.assertEqual(run1["steps"][0]["status"], "completed")
            self.assertEqual(run1["steps"][1]["status"], "failed")

            run2 = resume_workflow(run1["run_id"], state_dir=state_dir, executor=flaky_executor)
            self.assertEqual(run2["status"], "completed")
            self.assertEqual(calls.count("env.inspect"), 1)  # skipped completed checkpoint!
            self.assertEqual([s["status"] for s in run2["steps"]], ["completed", "completed", "completed"])

    def test_waiting_input_on_auth_required_and_approval_gate(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            state_dir = Path(tmp) / "state"
            calls: list[str] = []

            def auth_executor(op_id: str, args: dict, timeout: float):
                calls.append(op_id)
                if op_id == "private_data.status":
                    return build_error_envelope(op_id, "AUTH_REQUIRED", "sign in required"), 1
                return build_success_envelope(op_id, {"ok": True}), 0

            run = start_workflow("project_health_check", {"project": "."}, max_retries=3, state_dir=state_dir, executor=auth_executor)
            self.assertEqual(run["status"], "waiting_input")
            self.assertEqual(calls.count("private_data.status"), 1)  # never auto-retried
            env, rc = workflow_run_to_envelope("workflow.start", run)
            self.assertEqual(rc, 1)
            self.assertEqual(env["error"]["code"], "AUTH_REQUIRED")
            self.assertTrue(env["hints"]["operator_actions"])

    def test_budget_exhaustion_and_unknown_write_timeout(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            state_dir = Path(tmp) / "state"

            def ok_exec(op_id: str, args: dict, timeout: float):
                return build_success_envelope(op_id, {"ok": True}), 0

            budget_run = start_workflow("project_health_check", {"project": "."}, max_steps=1, state_dir=state_dir, executor=ok_exec)
            self.assertEqual(budget_run["status"], "failed")
            self.assertEqual(budget_run["last_error_code"], "BUDGET_EXCEEDED")

            def timeout_exec(op_id: str, args: dict, timeout: float):
                if op_id == "doc.apply":
                    return build_error_envelope(
                        op_id, "OPERATION_TIMEOUT", "write timed out",
                        recoverable=False, replay_safe=False, outcome_unknown=True,
                    ), 1
                return build_success_envelope(op_id, {"sha256": "a" * 64}), 0

            ops = Path(tmp) / "ops.json"
            ops.write_text('{"schemaVersion":"shipglows.doc-patch.v1","operations":[]}', encoding="utf-8")
            write_run = start_workflow(
                "doc_governed_patch",
                {"file": "README.md", "operations_file": str(ops), "confirm_apply": True},
                max_retries=2,
                state_dir=state_dir,
                executor=timeout_exec,
            )
            self.assertEqual(write_run["status"], "failed")
            self.assertTrue(write_run["outcome_unknown"])

    def test_operator_stop_latch_forbids_resume_until_confirmed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            state_dir = Path(tmp) / "state"
            run = start_workflow("project_health_check", {"project": "."}, dry_run=True, state_dir=state_dir)
            run_id = run["run_id"]
            stopped = stop_workflow(run_id, reason="operator paused", state_dir=state_dir)
            self.assertEqual(stopped["status"], "stopped")

            env, rc = workflow_run_to_envelope("workflow.status", status_workflow(run_id, state_dir=state_dir))
            self.assertEqual(rc, 1)
            self.assertEqual(env["error"]["code"], "STOPPED_BY_OPERATOR")
            self.assertFalse(any("workflow resume" in a for a in env["hints"]["next_actions"]))
            self.assertTrue(env["hints"]["operator_actions"])

            with self.assertRaises(WorkflowError) as ctx:
                resume_workflow(run_id, confirm_resume=False, state_dir=state_dir)
            self.assertEqual(ctx.exception.code, "STOPPED_BY_OPERATOR")

            resumed = resume_workflow(
                run_id,
                confirm_resume=True,
                state_dir=state_dir,
                executor=lambda op, a, t: (build_success_envelope(op, {"ok": True}), 0),
            )
            self.assertEqual(resumed["status"], "completed")

    def test_os_lock_conflict_and_automatic_release_on_child_crash(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            state_dir = Path(tmp) / "state"
            run = start_workflow("project_health_check", {"project": "."}, dry_run=True, state_dir=state_dir)
            run_id = run["run_id"]

            holder_code = "\n".join([
                "import sys, time",
                f"sys.path.insert(0, {repr(str(ROOT))})",
                "from pathlib import Path",
                "from cli.contract.workflow import workflow_execution_lock",
                f"with workflow_execution_lock(Path({repr(str(state_dir))}), {repr(run_id)}):",
                "    print('LOCKED', flush=True)",
                "    time.sleep(30)",
            ])
            holder = subprocess.Popen(
                [sys.executable, "-c", holder_code],
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
            )
            try:
                ready = holder.stdout.readline().strip()
                err_out = "" if ready == "LOCKED" else holder.stderr.read()
                self.assertEqual(ready, "LOCKED", err_out)
                with self.assertRaises(WorkflowError) as ctx:
                    resume_workflow(run_id, state_dir=state_dir)
                self.assertEqual(ctx.exception.code, "WORKFLOW_BUSY")
                self.assertEqual(ctx.exception.next_actions, [f"shipglows workflow status {run_id}"])
            finally:
                holder.kill()
                holder.wait(timeout=5)
                if holder.stdout:
                    holder.stdout.close()
                if holder.stderr:
                    holder.stderr.close()

            # Immediately after abrupt child termination, OS releases lock with no manual cleanup.
            resumed = resume_workflow(
                run_id,
                state_dir=state_dir,
                executor=lambda op, a, t: (build_success_envelope(op, {"ok": True}), 0),
            )
            self.assertEqual(resumed["status"], "completed")

    def test_workflow_lock_rejects_reserved_and_traversal_run_ids(self) -> None:
        from cli.contract.workflow import workflow_execution_lock

        with tempfile.TemporaryDirectory() as tmp:
            state_dir = Path(tmp) / "state"
            for bad_id in ("CON", "NUL", "../bad", "a:ads", "bad/id", "bad\\id", ""):
                with self.subTest(run_id=bad_id):
                    with self.assertRaises(WorkflowError) as ctx:
                        with workflow_execution_lock(state_dir, bad_id):
                            pass
                    self.assertEqual(ctx.exception.code, "INVALID_PARAM")

    def test_workflow_store_enforces_column_allowlist_and_redacts_messages(self) -> None:
        from cli.contract.workflow import WorkflowStore

        with tempfile.TemporaryDirectory() as tmp:
            state_dir = Path(tmp) / "state"
            store = WorkflowStore(state_dir)
            run_id = store.create_run(
                "project_health_check",
                {},
                {"max_steps": 5, "max_retries": 0, "max_seconds": 60},
                [{"step_id": "s1", "operation_id": "env.inspect", "arguments": {}}],
            )
            with self.assertRaises(WorkflowError):
                store.update_run(run_id, bogus_col="x")
            with self.assertRaises(WorkflowError):
                store.update_step(run_id, 0, bogus_col="x")
            secret = "sk_live_" + "9988776655443322"
            store.update_run(run_id, last_error_message=f"failed with {secret}", stop_reason=f"bearer {secret}")
            store.update_step(run_id, 0, error_message=f"postgres://u:{secret}@db/x")
            loaded = store.get_run(run_id)
            serialized = json.dumps(loaded)
            self.assertNotIn(secret, serialized)
            self.assertIn("[REDACTED]", serialized)


class McpStdioSubprocessTests(unittest.TestCase):
    def test_live_mcp_stdio_roundtrip(self) -> None:
        requests = "\n".join([
            json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2024-11-05"}}),
            json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}),
            json.dumps({"jsonrpc": "2.0", "id": 2, "method": "ping"}),
            json.dumps({"jsonrpc": "2.0", "id": 3, "method": "tools/list"}),
            json.dumps({"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "shipglows_workflow_catalog", "arguments": {}}}),
            json.dumps({"jsonrpc": "2.0", "id": 5, "method": "tools/call", "params": {"name": "shipglows_env_inspect", "arguments": {"bogus": 1}}}),
        ]) + "\n"
        proc = subprocess.run(
            [sys.executable, str(ROOT / "cli/contract/mcp_server.py")],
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
        self.assertEqual([r["id"] for r in replies], [1, 2, 3, 4, 5])
        self.assertEqual(replies[2]["result"]["tools"], format_schema("mcp-tools"))
        tool_names = {tool["name"] for tool in replies[2]["result"]["tools"]}
        for expected in (
            "shipglows_private_memory_status",
            "shipglows_private_memory_list",
            "shipglows_private_memory_search",
            "shipglows_private_memory_recall",
            "shipglows_private_data_search",
            "shipglows_private_data_read",
        ):
            self.assertIn(expected, tool_names)
        self.assertFalse(replies[3]["result"]["isError"])
        self.assertTrue(replies[3]["result"]["structuredContent"]["ok"])
        self.assertTrue(replies[4]["result"]["isError"])
        self.assertEqual(replies[4]["result"]["structuredContent"]["error"]["code"], "INVALID_PARAM")


class HygieneRegressionTests(unittest.TestCase):
    def test_alexandria_cache_and_scraping_stamp_are_user_scoped(self) -> None:
        import tools.shipglows_alexandria as alexandria
        import tools.shipglows_scraping as scraping

        temp_dir = Path(tempfile.gettempdir()).resolve()
        self.assertNotEqual(alexandria.DOMAIN_CACHE.parent.resolve(), temp_dir)
        self.assertNotEqual(scraping.AUTOSTART_STAMP.parent.resolve(), temp_dir)
        self.assertIn(".shipglows", str(alexandria.DOMAIN_CACHE))
        self.assertIn(".shipglows", str(scraping.AUTOSTART_STAMP))


if __name__ == "__main__":
    unittest.main()
