"""Isolated subprocess runner enforcing schema validation, safety timeouts, and 7-key envelopes."""

from __future__ import annotations

import json
import math
import os
import re
import signal
import subprocess
import sys
from pathlib import Path
from typing import Any, Mapping

from .envelope import build_error_envelope, build_success_envelope, validate_envelope
from .error_codes import resolve_exit_code
from .redaction import ensure_storable_json, redact
from .schema_catalog import CommandSpec, current_platform_tag, resolve_command_spec

DEFAULT_REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_TIMEOUT = 60.0


class ArgumentValidationError(ValueError):
    """Raised when call arguments fail schema validation before spawning a subprocess."""


class _SpawnError(OSError):
    """Raised when subprocess creation fails before any child process starts."""


def _validate_value(value: Any, schema: Mapping[str, Any], path: str) -> None:
    expected_type = schema.get("type")
    if expected_type == "string":
        if not isinstance(value, str):
            raise ArgumentValidationError(f"{path} must be a string")
        min_len = schema.get("minLength")
        max_len = schema.get("maxLength")
        if min_len is not None and len(value) < min_len:
            raise ArgumentValidationError(f"{path} must have length >= {min_len}")
        if max_len is not None and len(value) > max_len:
            raise ArgumentValidationError(f"{path} must have length <= {max_len}")
        pattern = schema.get("pattern")
        if pattern and not re.fullmatch(pattern, value):
            raise ArgumentValidationError(f"{path} does not match pattern {pattern}")
    elif expected_type == "integer":
        if isinstance(value, bool) or not isinstance(value, int):
            raise ArgumentValidationError(f"{path} must be an integer")
        if schema.get("minimum") is not None and value < schema["minimum"]:
            raise ArgumentValidationError(f"{path} must be >= {schema['minimum']}")
        if schema.get("maximum") is not None and value > schema["maximum"]:
            raise ArgumentValidationError(f"{path} must be <= {schema['maximum']}")
    elif expected_type == "number":
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)):
            raise ArgumentValidationError(f"{path} must be a finite number")
        if schema.get("minimum") is not None and value < schema["minimum"]:
            raise ArgumentValidationError(f"{path} must be >= {schema['minimum']}")
        if schema.get("maximum") is not None and value > schema["maximum"]:
            raise ArgumentValidationError(f"{path} must be <= {schema['maximum']}")
    elif expected_type == "boolean":
        if not isinstance(value, bool):
            raise ArgumentValidationError(f"{path} must be a boolean")
    elif expected_type == "object":
        if not isinstance(value, Mapping):
            raise ArgumentValidationError(f"{path} must be an object")
        _validate_object(value, schema, path)
    elif expected_type == "array":
        if not isinstance(value, list):
            raise ArgumentValidationError(f"{path} must be an array")
        if schema.get("minItems") is not None and len(value) < schema["minItems"]:
            raise ArgumentValidationError(f"{path} must contain at least {schema['minItems']} item(s)")
        if schema.get("maxItems") is not None and len(value) > schema["maxItems"]:
            raise ArgumentValidationError(f"{path} must contain at most {schema['maxItems']} item(s)")
        item_schema = schema.get("items")
        if isinstance(item_schema, Mapping):
            for idx, item in enumerate(value):
                _validate_value(item, item_schema, f"{path}[{idx}]")

    if "enum" in schema and value not in schema["enum"]:
        allowed = ", ".join(repr(item) for item in schema["enum"])
        raise ArgumentValidationError(f"{path} must be one of: {allowed}")


def _validate_object(obj: Mapping[str, Any], schema: Mapping[str, Any], path: str) -> dict[str, Any]:
    properties = schema.get("properties") if isinstance(schema.get("properties"), Mapping) else {}
    required = set(schema.get("required") or ())

    # Null means omitted for optional keys; null for a required key is reported missing.
    cleaned: dict[str, Any] = {}
    for key, value in obj.items():
        if key not in properties and schema.get("additionalProperties") is False:
            raise ArgumentValidationError(f"Unknown argument {path}.{key}")
        if value is None:
            if key in required:
                raise ArgumentValidationError(f"Missing required argument {path}.{key}")
            continue
        cleaned[key] = value

    for req_key in sorted(required):
        if req_key not in cleaned:
            raise ArgumentValidationError(f"Missing required argument {path}.{req_key}")

    for key, value in cleaned.items():
        if key in properties:
            _validate_value(value, properties[key], f"{path}.{key}")

    if "anyOf" in schema:
        branches = schema["anyOf"]
        satisfied = False
        for branch in branches:
            branch_req = set(branch.get("required") or ())
            if branch_req and branch_req <= set(cleaned):
                satisfied = True
                break
        if not satisfied:
            choices = " or ".join("/".join(branch.get("required", ())) for branch in branches)
            raise ArgumentValidationError(f"{path} requires at least one of: {choices}")

    return cleaned


def validate_arguments(spec: CommandSpec, arguments: Mapping[str, Any] | None) -> dict[str, Any]:
    """Strictly validate and normalize tool/command arguments against spec.input_schema."""
    if arguments is None:
        raw = {}
    elif not isinstance(arguments, Mapping):
        raise ArgumentValidationError("arguments must be a JSON object")
    else:
        raw = dict(arguments)
    try:
        ensure_storable_json(raw, path="arguments")
    except ValueError as exc:
        raise ArgumentValidationError(str(exc)) from exc
    return _validate_object(raw, spec.input_schema, "arguments")


def _managed_pwsh_path() -> str | None:
    env_path = os.environ.get("SHIPGLOWS_MANAGED_PWSH", "").strip()
    if env_path and Path(env_path).is_file():
        return env_path
    candidate = Path.home() / ".shipglows" / "toolchains" / "powershell" / "7.6.5" / "win-x64" / "pwsh.exe"
    if candidate.is_file():
        return str(candidate)
    return None


def _build_python_args(spec: CommandSpec, args: dict[str, Any]) -> tuple[list[str], str | None]:
    op = spec.operation_id
    subcmd = list(spec.execution_target.get("subcommand") or ())
    if spec.execution_target.get("stdin_json"):
        if op == "project.create":
            payload = {
                "idempotencyKey": args["idempotency_key"],
                "displayName": args["display_name"],
                "ownerAccountId": args["owner_account_id"],
                "repository": args["repository"],
            }
        elif op == "project.rename":
            payload = {
                "projectId": args["project_id"],
                "ownerAccountId": args["owner_account_id"],
                "displayName": args["display_name"],
            }
        else:
            payload = {
                "projectId": args["project_id"],
                "ownerAccountId": args["owner_account_id"],
            }
        return subcmd, json.dumps(payload, ensure_ascii=False)

    cli_args = list(subcmd)
    if op == "schema.read":
        if "format" in args:
            cli_args.append(f"--format={args['format']}")
        if "group" in args:
            cli_args.append(f"--group={args['group']}")
        if "operation" in args:
            cli_args.append(f"--operation={args['operation']}")
        if "platform" in args:
            cli_args.append(f"--platform={args['platform']}")
    elif op == "workflow.list":
        if "status" in args:
            cli_args.append(f"--status={args['status']}")
        if "limit" in args:
            cli_args.append(f"--limit={args['limit']}")
    elif op == "workflow.start":
        if "inputs" in args:
            cli_args.append(f"--input-json={json.dumps(args['inputs'], ensure_ascii=False)}")
        if "max_steps" in args:
            cli_args.append(f"--max-steps={args['max_steps']}")
        if "max_retries" in args:
            cli_args.append(f"--max-retries={args['max_retries']}")
        if "max_seconds" in args:
            cli_args.append(f"--max-seconds={args['max_seconds']}")
        if args.get("dry_run"):
            cli_args.append("--dry-run")
        cli_args.extend(["--", args["goal"]])
    elif op == "workflow.status":
        cli_args.extend(["--", args["run_id"]])
    elif op == "workflow.resume":
        if args.get("confirm_resume"):
            cli_args.append("--confirm-resume")
        if "max_seconds" in args:
            cli_args.append(f"--max-seconds={args['max_seconds']}")
        cli_args.extend(["--", args["run_id"]])
    elif op == "workflow.stop":
        if "reason" in args:
            cli_args.append(f"--reason={args['reason']}")
        cli_args.extend(["--", args["run_id"]])
    elif op.startswith("env."):
        if "project" in args:
            cli_args.append(f"--project={args['project']}")
        if "plan_digest" in args:
            cli_args.append(f"--plan-digest={args['plan_digest']}")
        if args.get("offline"):
            cli_args.append("--offline")
    elif op == "private_data.capability":
        cli_args.extend(["--", args["namespace"], args["operation"]])
    elif op == "private_data.search":
        if "namespace" in args:
            cli_args.append(f"--namespace={args['namespace']}")
        if "limit" in args:
            cli_args.append(f"--limit={args['limit']}")
        cli_args.extend(["--", args["query"]])
    elif op == "private_data.read":
        if "max_chars" in args:
            cli_args.append(f"--max-chars={args['max_chars']}")
        cli_args.extend(["--", args["namespace"], args["path"]])
    elif op == "private_memory.list":
        if "limit" in args:
            cli_args = ["--format", "json", f"--limit={args['limit']}", "list"]
    elif op == "private_memory.search":
        cli_args = ["--format", "json"]
        if "limit" in args:
            cli_args.append(f"--limit={args['limit']}")
        cli_args.extend(["search", "--", args["query"]])
    elif op == "private_memory.recall":
        cli_args.extend(["--", args["alias"]])
    elif op == "resource.resolve":
        if "skill" in args:
            cli_args.append(f"--skill={args['skill']}")
        if "expand" in args:
            cli_args.append(f"--expand={args['expand']}")
        if "mode" in args:
            cli_args.append(f"--mode={args['mode']}")
        if "intent" in args:
            cli_args.append(f"--intent={args['intent']}")
        if "limit" in args:
            cli_args.append(f"--limit={args['limit']}")
        if "max_tokens" in args:
            cli_args.append(f"--max-tokens={args['max_tokens']}")
        if args.get("include_inactive"):
            cli_args.append("--include-inactive")
    elif op == "resource.get":
        cli_args.append(f"--get={args['resource_id']}")
        if args.get("outline"):
            cli_args.append("--outline")
        for sec in args.get("sections") or ():
            cli_args.append(f"--section={sec}")
        if args.get("include_inactive"):
            cli_args.append("--include-inactive")
    elif op == "doc.inspect":
        for sec in args.get("sections") or ():
            cli_args.append(f"--section={sec}")
        cli_args.extend(["--", args["file"]])
    elif op == "doc.apply":
        cli_args.extend([f"--base-sha256={args['base_sha256']}", f"--ops={args['ops_file']}"])
        if args.get("check"):
            cli_args.append("--check")
        cli_args.extend(["--", args["file"]])
    elif op == "supply_chain.check_pins":
        if "repo" in args:
            cli_args.append(f"--repo={args['repo']}")
        if "workspace" in args:
            cli_args.append(f"--workspace={args['workspace']}")
        if "engines_root" in args:
            cli_args.append(f"--engines-root={args['engines_root']}")
        if "default_branch" in args:
            cli_args.append(f"--default-branch={args['default_branch']}")
        if args.get("offline"):
            cli_args.append("--offline")
    elif op == "supply_chain.house_rules":
        if "repo" in args:
            cli_args.append(f"--repo={args['repo']}")
        if "workspace" in args:
            cli_args.append(f"--workspace={args['workspace']}")
        if args.get("include_user_home"):
            cli_args.append("--include-user-home")
        if "user_home" in args:
            cli_args.append(f"--user-home={args['user_home']}")
    elif op == "capabilities.search":
        cli_args.append(f"--query={args['query']}")
        if "ecosystem" in args:
            cli_args.append(f"--ecosystem={args['ecosystem']}")
        if "engine" in args:
            cli_args.append(f"--engine={args['engine']}")
        if "limit" in args:
            cli_args.append(f"--limit={args['limit']}")
        if args.get("include_demos"):
            cli_args.append("--include-demos")
        if args.get("lexical_only"):
            cli_args.append("--lexical-only")
        if "registry" in args:
            cli_args.append(f"--registry={args['registry']}")
        if "workspace" in args:
            cli_args.append(f"--workspace={args['workspace']}")
    elif op == "capabilities.impact":
        cli_args.append(f"--capability={args['capability']}")
        if "engine" in args:
            cli_args.append(f"--engine={args['engine']}")
        if "registry" in args:
            cli_args.append(f"--registry={args['registry']}")
        if "workspace" in args:
            cli_args.append(f"--workspace={args['workspace']}")
    elif op == "capabilities.audit":
        if "registry" in args:
            cli_args.append(f"--registry={args['registry']}")
        if "workspace" in args:
            cli_args.append(f"--workspace={args['workspace']}")
        if "engine" in args:
            cli_args.append(f"--engine={args['engine']}")
        if "severity" in args:
            cli_args.append(f"--severity={args['severity']}")
        if "category" in args:
            cli_args.append(f"--category={args['category']}")
        if "kind" in args:
            cli_args.append(f"--kind={args['kind']}")
    elif op == "web.search":
        for q in args["queries"]:
            cli_args.append(f"--query={q}")
        if "objective" in args:
            cli_args.append(f"--objective={args['objective']}")
        if "provider" in args:
            cli_args.append(f"--provider={args['provider']}")
        for dom in args.get("include_domains") or ():
            cli_args.append(f"--include-domain={dom}")
        for dom in args.get("exclude_domains") or ():
            cli_args.append(f"--exclude-domain={dom}")
        if "after_date" in args:
            cli_args.append(f"--after-date={args['after_date']}")
        if "location" in args:
            cli_args.append(f"--location={args['location']}")
        if "max_results" in args:
            cli_args.append(f"--max-results={args['max_results']}")
        if "timeout" in args:
            cli_args.append(f"--timeout={args['timeout']}")
    elif op == "web.fetch":
        if "provider" in args:
            cli_args.append(f"--provider={args['provider']}")
        if args.get("full"):
            cli_args.append("--full")
        if "query" in args:
            cli_args.append(f"--query={args['query']}")
        if "max_chars" in args:
            cli_args.append(f"--max-chars={args['max_chars']}")
        if "timeout" in args:
            cli_args.append(f"--timeout={args['timeout']}")
        cli_args.append("--")
        cli_args.extend(args["urls"])
    elif op == "web.alexandria_find":
        for url in args.get("urls") or ():
            cli_args.append(f"--url={url}")
        if "query" in args:
            cli_args.append(f"--query={args['query']}")
        for prov in args.get("providers") or ():
            cli_args.append(f"--provider={prov}")
        if "limit" in args:
            cli_args.append(f"--limit={args['limit']}")
        if args.get("detail"):
            cli_args.append("--detail")
    elif op == "web.alexandria_run":
        if "options" in args:
            cli_args.append(f"--options={json.dumps(args['options'], ensure_ascii=False)}")
        if "max_credits" in args:
            cli_args.append(f"--max-credits={args['max_credits']}")
        if args.get("raw"):
            cli_args.append("--raw")
        cli_args.extend(["--", args["provider"], args["capability"]])
    elif op == "web.serp_search":
        cli_args.append(f"--query={args['query']}")
        if "country" in args:
            cli_args.append(f"--country={args['country']}")
        if "language" in args:
            cli_args.append(f"--language={args['language']}")
        if "device" in args:
            cli_args.append(f"--device={args['device']}")
        if "location" in args:
            cli_args.append(f"--location={args['location']}")
        if "domain" in args:
            cli_args.append(f"--domain={args['domain']}")
    elif op == "web.gsc_sites":
        if "profile" in args:
            cli_args = [f"--profile={args['profile']}", *cli_args]
    elif op == "web.gsc_performance":
        if "profile" in args:
            cli_args = [f"--profile={args['profile']}", *cli_args]
        cli_args.extend([
            f"--site={args['site']}",
            f"--start-date={args['start_date']}",
            f"--end-date={args['end_date']}",
        ])
        for dim in args.get("dimensions") or ():
            cli_args.append(f"--dimension={dim}")
        if "search_type" in args:
            cli_args.append(f"--search-type={args['search_type']}")
        if "row_limit" in args:
            cli_args.append(f"--row-limit={args['row_limit']}")
    elif op == "web.seo_audit_page":
        if "browser" in args:
            cli_args.append(f"--browser={args['browser']}")
        if args.get("allow_local"):
            cli_args.append("--allow-local")
        if args.get("skip_site_files"):
            cli_args.append("--skip-site-files")
        if "timeout" in args:
            cli_args.append(f"--timeout={args['timeout']}")
        cli_args.extend(["--", args["url"]])
    elif op == "web.seo_audit_site":
        if "max_urls" in args:
            cli_args.append(f"--max-urls={args['max_urls']}")
        if "browser" in args:
            cli_args.append(f"--browser={args['browser']}")
        if args.get("allow_local"):
            cli_args.append("--allow-local")
        if "timeout" in args:
            cli_args.append(f"--timeout={args['timeout']}")
        if "max_seconds" in args:
            cli_args.append(f"--max-seconds={args['max_seconds']}")
        if "concurrency" in args:
            cli_args.append(f"--concurrency={args['concurrency']}")
        cli_args.extend(["--", args["url"]])
    elif op == "web.seo_audit_authority":
        mode = args.get("mode", "lookup")
        if mode == "health":
            cli_args.append("--health")
        elif mode == "usage":
            cli_args.append("--usage")
        if args.get("include_history") is False:
            cli_args.append("--no-history")
        if args.get("use_cache") is False:
            cli_args.append("--no-cache")
        if args.get("cache_only"):
            cli_args.append("--cache-only")
        if "timeout" in args:
            cli_args.append(f"--timeout={args['timeout']}")
        domains = args.get("domains")
        if domains:
            cli_args.append("--")
            cli_args.extend(str(d) for d in domains)
    elif op == "web.seo_audit_perf":
        if "device" in args:
            cli_args.append(f"--device={args['device']}")
        if "runs" in args:
            cli_args.append(f"--runs={args['runs']}")
        if args.get("throttle") is False:
            cli_args.append("--no-throttle")
        if args.get("allow_local"):
            cli_args.append("--allow-local")
        if "timeout" in args:
            cli_args.append(f"--timeout={args['timeout']}")
        cli_args.extend(["--", args["url"]])
    elif op == "web.seo_audit_portfolio":
        if "device" in args:
            cli_args.append(f"--device={args['device']}")
        if "runs" in args:
            cli_args.append(f"--runs={args['runs']}")
        if args.get("throttle") is False:
            cli_args.append("--no-throttle")
        if args.get("include_seo") is False:
            cli_args.append("--skip-seo")
        if args.get("allow_local"):
            cli_args.append("--allow-local")
        if "timeout" in args:
            cli_args.append(f"--timeout={args['timeout']}")
        cli_args.append("--")
        cli_args.extend(str(u) for u in args["urls"])
    return cli_args, None


def _build_windows_ps_args(spec: CommandSpec, args: dict[str, Any]) -> tuple[list[str], str | None]:
    kind = spec.execution_target["kind"]
    if kind == "powershell":
        sub = list(spec.execution_target.get("subcommand") or ())
        if spec.operation_id in {"stack.scan", "stack.checks"}:
            return [*sub, "-ProjectPath", args["project"]], None
        if spec.operation_id == "check.run":
            return sub, args.get("project")
    action = spec.execution_target["action"]
    ps_args = [action]
    if "project" in args:
        ps_args.extend(["-ProjectPath", args["project"]])
    if "port" in args:
        ps_args.extend(["-Port", str(args["port"])])
    if "flutter_device" in args:
        ps_args.extend(["-FlutterDevice", args["flutter_device"]])
    if "flutter_mode" in args:
        ps_args.extend(["-FlutterMode", args["flutter_mode"]])
    if "tauri_device" in args:
        ps_args.extend(["-TauriDevice", args["tauri_device"]])
    if "frontend" in args:
        ps_args.extend(["-Frontend", args["frontend"]])
    if args.get("replace"):
        ps_args.append("-Replace")
    if args.get("full"):
        ps_args.append("-Full")
    return ps_args, None


def _run_with_timeout(
    command: list[str],
    *,
    cwd: Path,
    env: dict[str, str],
    stdin_text: str | None,
    timeout: float,
) -> tuple[int, str, str]:
    popen_kwargs: dict[str, Any] = {
        "cwd": str(cwd),
        "env": env,
        "stdin": subprocess.PIPE if stdin_text is not None else subprocess.DEVNULL,
        "stdout": subprocess.PIPE,
        "stderr": subprocess.PIPE,
        "text": True,
        "encoding": "utf-8",
        "errors": "replace",
    }
    if os.name == "nt":
        popen_kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        popen_kwargs["start_new_session"] = True

    try:
        proc = subprocess.Popen(command, **popen_kwargs)
    except OSError as exc:
        raise _SpawnError(exc.errno, str(exc)) from exc
    try:
        stdout, stderr = proc.communicate(input=stdin_text, timeout=timeout)
        return proc.returncode or 0, stdout, stderr
    except subprocess.TimeoutExpired:
        try:
            try:
                if os.name == "nt":
                    proc.send_signal(signal.CTRL_BREAK_EVENT)
                else:
                    os.killpg(proc.pid, signal.SIGINT)
                proc.communicate(timeout=2)
            except Exception:
                try:
                    if os.name == "nt":
                        subprocess.run(
                            ["taskkill.exe", "/F", "/T", "/PID", str(proc.pid)],
                            stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL,
                            timeout=5,
                            check=False,
                        )
                    else:
                        os.killpg(proc.pid, signal.SIGKILL)
                except Exception:
                    pass
                try:
                    proc.kill()
                except Exception:
                    pass
                try:
                    proc.communicate(timeout=2)
                except Exception:
                    pass
        finally:
            for stream in (proc.stdin, proc.stdout, proc.stderr):
                if stream is not None:
                    try:
                        stream.close()
                    except OSError:
                        pass
        raise


def invoke_operation(
    identifier: str,
    arguments: Mapping[str, Any] | None = None,
    *,
    timeout: float = DEFAULT_TIMEOUT,
    repo_root: Path | None = None,
    exit_codes_mode: str = "default",
) -> tuple[dict[str, Any], int]:
    """Validate, dispatch via subprocess, and return a validated 7-key envelope and exit code."""
    root = (repo_root or DEFAULT_REPO_ROOT).resolve()
    try:
        spec = resolve_command_spec(identifier)
    except KeyError:
        env = build_error_envelope(
            identifier,
            "UNSUPPORTED_COMMAND",
            f"Unknown operation or tool {identifier!r}.",
            next_actions=["shipglows schema --format native"],
        )
        return env, resolve_exit_code(False, "UNSUPPORTED_COMMAND", mode=exit_codes_mode)

    try:
        clean_args = validate_arguments(spec, arguments)
    except ArgumentValidationError as exc:
        env = build_error_envelope(
            spec.operation_id,
            "INVALID_PARAM",
            str(exc),
            next_actions=[f"shipglows schema --operation {spec.operation_id}"],
        )
        return env, resolve_exit_code(False, "INVALID_PARAM", mode=exit_codes_mode)

    platform_tag = current_platform_tag()
    if platform_tag not in spec.platforms:
        env = build_error_envelope(
            spec.operation_id,
            "NOT_SUPPORTED",
            f"Operation {spec.operation_id} is only available on: {', '.join(spec.platforms)} (current: {platform_tag}).",
            next_actions=[f"shipglows schema --platform {platform_tag}"],
        )
        return env, resolve_exit_code(False, "NOT_SUPPORTED", mode=exit_codes_mode)

    target_kind = spec.execution_target["kind"]
    child_env = os.environ.copy()
    child_env["PYTHONUTF8"] = "1"
    stdin_text: str | None = None
    work_dir = root

    if target_kind == "python":
        script_path = root / spec.execution_target["script"]
        if not script_path.is_file():
            env = build_error_envelope(
                spec.operation_id,
                "UNAVAILABLE",
                f"Target CLI script is missing: {spec.execution_target['script']}",
            )
            return env, resolve_exit_code(False, "UNAVAILABLE", mode=exit_codes_mode)
        cli_args, stdin_text = _build_python_args(spec, clean_args)
        command = [sys.executable, str(script_path), "--envelope", "--exit-codes", exit_codes_mode, *cli_args]
    else:
        pwsh = _managed_pwsh_path()
        if not pwsh:
            env = build_error_envelope(
                spec.operation_id,
                "DEPENDENCY_MISSING",
                "ShipGlows managed PowerShell 7.6.5 runtime is not installed.",
            )
            return env, resolve_exit_code(False, "DEPENDENCY_MISSING", mode=exit_codes_mode)
        child_env["SHIPGLOWS_MANAGED_PWSH"] = pwsh
        script_rel = "cli/windows/shipglows-devserver.ps1" if target_kind == "devserver" else spec.execution_target["script"]
        script_path = root / script_rel
        if not script_path.is_file():
            env = build_error_envelope(
                spec.operation_id,
                "UNAVAILABLE",
                f"Target Windows CLI script is missing: {script_rel}",
            )
            return env, resolve_exit_code(False, "UNAVAILABLE", mode=exit_codes_mode)
        ps_args, custom_cwd = _build_windows_ps_args(spec, clean_args)
        if custom_cwd:
            work_dir = Path(custom_cwd)
            if not work_dir.exists() or not work_dir.is_dir():
                env = build_error_envelope(
                    spec.operation_id,
                    "INVALID_PARAM",
                    f"Working directory does not exist: {custom_cwd}",
                )
                return env, resolve_exit_code(False, "INVALID_PARAM", mode=exit_codes_mode)
        if target_kind == "devserver":
            command = [
                pwsh, "-NoLogo", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                "-File", str(script_path), *ps_args, "-Envelope", "-ExitCodes", exit_codes_mode,
            ]
        else:
            command = [
                pwsh, "-NoLogo", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                "-File", str(script_path), *ps_args,
            ]

    try:
        rc, stdout_text, stderr_text = _run_with_timeout(
            command, cwd=work_dir, env=child_env, stdin_text=stdin_text, timeout=timeout,
        )
    except _SpawnError as exc:
        env = build_error_envelope(
            spec.operation_id,
            "UNAVAILABLE",
            f"Failed to launch {spec.operation_id}: {exc}",
            replay_safe=spec.replay_safe,
            outcome_unknown=False,
        )
        return env, resolve_exit_code(False, "UNAVAILABLE", mode=exit_codes_mode)
    except OSError as exc:
        env = build_error_envelope(
            spec.operation_id,
            "UNAVAILABLE",
            f"Failed during execution of {spec.operation_id}: {exc}",
            replay_safe=spec.replay_safe,
            outcome_unknown=not spec.replay_safe,
        )
        return env, resolve_exit_code(False, "UNAVAILABLE", mode=exit_codes_mode)
    except subprocess.TimeoutExpired:
        outcome_unknown = not spec.replay_safe
        operator_actions = (
            [f"Verify the state of {spec.operation_id} on disk or remotely before re-running."]
            if outcome_unknown
            else []
        )
        env = build_error_envelope(
            spec.operation_id,
            "OPERATION_TIMEOUT",
            f"Operation {spec.operation_id} timed out after {timeout:g}s.",
            recoverable=spec.replay_safe,
            replay_safe=spec.replay_safe,
            outcome_unknown=outcome_unknown,
            operator_actions=operator_actions,
        )
        return env, resolve_exit_code(False, "OPERATION_TIMEOUT", mode=exit_codes_mode)

    stripped = stdout_text.strip()
    if stripped:
        try:
            parsed = json.loads(stripped)
        except json.JSONDecodeError:
            parsed = None
        if isinstance(parsed, dict) and not validate_envelope(parsed):
            parsed["command"] = spec.operation_id
            clean_env = redact(parsed)
            return clean_env, (0 if clean_env["ok"] else (rc or 1))
        if rc == 0:
            data = parsed if parsed is not None else {"raw_output": stripped}
            return build_success_envelope(spec.operation_id, data), 0

    err_msg = stderr_text.strip() or stripped or f"Subprocess exited with status {rc}."
    err_code = "INVALID_PARAM" if rc == 2 else "UNAVAILABLE"
    env = build_error_envelope(
        spec.operation_id,
        err_code,
        err_msg,
        replay_safe=spec.replay_safe,
        outcome_unknown=(not spec.replay_safe and rc != 2),
    )
    return env, resolve_exit_code(False, err_code, mode=exit_codes_mode)
