#!/usr/bin/env python3
"""Stdlib-only 4-meta-tool MCP gateway (`glows-mcp`) federating ShipGlows and desktop apps."""

from __future__ import annotations

import argparse
import http.client
import json
import os
import re
import socket
import subprocess
import sys
import time
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, TextIO

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from cli.contract.envelope import build_error_envelope, build_success_envelope  # noqa: E402
from cli.contract.path_confinement import is_reparse_or_symlink  # noqa: E402
from cli.contract.redaction import PrivatePathError, atomic_write_private_json  # noqa: E402
from cli.contract.runner import DEFAULT_TIMEOUT, invoke_operation  # noqa: E402
from cli.contract.schema_catalog import (  # noqa: E402
    filter_specs,
    format_schema,
    resolve_command_spec,
    static_read_only,
)

PROTOCOL_VERSION = "2024-11-05"
GATEWAY_SERVER_INFO = {"name": "shipglows-glows-mcp", "version": "1.0.0"}
BUILTIN_APP_ID = "shipglows"
REGISTRY_SCHEMA_VERSION = 1
APP_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,47}$")
FORBIDDEN_REGISTRY_KEY_RE = re.compile(r"(?:token|secret|password|private_key)", re.IGNORECASE)
DEFAULT_LAZY_START_TIMEOUT = 15.0
MAX_CONNECTION_FILE_BYTES = 64 * 1024
MAX_HTTP_RESPONSE_BYTES = 10 * 1024 * 1024

GATEWAY_TOOLS: tuple[dict[str, Any], ...] = (
    {
        "name": "list_apps",
        "description": "List registered apps, enabled state, status, tool count, and lazy-start flag.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
        "annotations": {"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True},
    },
    {
        "name": "find_tools",
        "description": "Search tool summaries across enabled apps.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string"},
                "app": {"type": "string"},
                "limit": {"type": "integer", "minimum": 1, "maximum": 50},
            },
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True},
    },
    {
        "name": "describe_tool",
        "description": "Get full schema, hints, and errors for one app tool.",
        "inputSchema": {
            "type": "object",
            "properties": {"app": {"type": "string"}, "tool": {"type": "string"}},
            "required": ["app", "tool"],
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True},
    },
    {
        "name": "call_tool",
        "description": "Invoke one enabled app tool; destructive calls require confirm_destructive=true.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "app": {"type": "string"},
                "tool": {"type": "string"},
                "arguments": {"type": "object"},
                "confirm_destructive": {"type": "boolean"},
                "allow_launch": {"type": "boolean"},
            },
            "required": ["app", "tool"],
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": False, "destructiveHint": True, "idempotentHint": False},
    },
)


class RegistryError(ValueError):
    """Raised when the master apps.json registry is invalid or contains forbidden keys."""


class ConnectionFileError(ValueError):
    """Raised when an app connection.json file is missing, unsafe, or invalid."""


@dataclass(frozen=True)
class AppEntry:
    app_id: str
    display_name: str
    enabled: bool
    kind: str  # "builtin" | "local-http"
    description: str = ""
    connection_file: str | None = None
    connection_files: tuple[str, ...] = ()
    launch_command: tuple[str, ...] = ()
    declared_tools: tuple[dict[str, Any], ...] = field(default_factory=tuple)


def default_registry_path() -> Path:
    override = os.environ.get("SHIPGLOWS_MCP_REGISTRY_FILE", "").strip()
    if override:
        return Path(override)
    if os.name == "nt":
        base = os.environ.get("LOCALAPPDATA", "").strip()
        if base:
            return Path(base) / "ShipGlows" / "mcp" / "apps.json"
        return Path.home() / "AppData" / "Local" / "ShipGlows" / "mcp" / "apps.json"
    xdg = os.environ.get("XDG_CONFIG_HOME", "").strip()
    base_dir = Path(xdg) if xdg else (Path.home() / ".config")
    return base_dir / "shipglows" / "mcp" / "apps.json"


def _reject_secret_keys(obj: Any, path: str = "apps.json") -> None:
    if isinstance(obj, Mapping):
        for key, value in obj.items():
            if not isinstance(key, str):
                raise RegistryError(f"{path}: object keys must be strings")
            if FORBIDDEN_REGISTRY_KEY_RE.search(key):
                raise RegistryError(f"{path}.{key}: secrets/tokens are forbidden in apps.json")
            _reject_secret_keys(value, f"{path}.{key}")
    elif isinstance(obj, list):
        for idx, item in enumerate(obj):
            _reject_secret_keys(item, f"{path}[{idx}]")


def _validate_app_id(app_id: str) -> str:
    if not isinstance(app_id, str) or not APP_ID_RE.match(app_id):
        raise RegistryError(f"Invalid app_id {app_id!r}; expected lowercase [a-z0-9_-] (1..48 chars)")
    return app_id


def _parse_app_entry(app_id: str, raw: Mapping[str, Any]) -> AppEntry:
    _validate_app_id(app_id)
    _reject_secret_keys(raw, f"apps.{app_id}")
    kind = str(raw.get("kind", "builtin" if app_id == BUILTIN_APP_ID else "local-http"))
    if kind not in {"builtin", "local-http"}:
        raise RegistryError(f"apps.{app_id}: unsupported kind {kind!r}")
    enabled_default = app_id == BUILTIN_APP_ID
    enabled = raw.get("enabled", enabled_default)
    if not isinstance(enabled, bool):
        raise RegistryError(f"apps.{app_id}: enabled must be boolean")
    display_name = str(raw.get("display_name") or ("ShipGlows Core" if app_id == BUILTIN_APP_ID else app_id))
    description = str(raw.get("description") or "")
    conn_file = raw.get("connection_file")
    if conn_file is not None and (not isinstance(conn_file, str) or not conn_file.strip()):
        raise RegistryError(f"apps.{app_id}: connection_file must be a non-empty string")
    raw_conn_files = raw.get("connection_files")
    conn_files: tuple[str, ...] = ()
    if raw_conn_files is not None:
        if (
            not isinstance(raw_conn_files, list)
            or not raw_conn_files
            or not all(isinstance(part, str) and part.strip() for part in raw_conn_files)
        ):
            raise RegistryError(f"apps.{app_id}: connection_files must be a non-empty list of strings")
        conn_files = tuple(part.strip() for part in raw_conn_files)
    raw_launch = raw.get("launch_command")
    launch_cmd: tuple[str, ...] = ()
    if raw_launch is not None:
        if (
            not isinstance(raw_launch, list)
            or not raw_launch
            or not all(isinstance(part, str) and part != "" for part in raw_launch)
        ):
            raise RegistryError(f"apps.{app_id}: launch_command must be a non-empty list of strings")
        launch_cmd = tuple(raw_launch)
    raw_tools = raw.get("tools") or []
    if not isinstance(raw_tools, list) or not all(isinstance(t, dict) and isinstance(t.get("name"), str) for t in raw_tools):
        raise RegistryError(f"apps.{app_id}: tools must be a list of tool objects with a string name")
    return AppEntry(
        app_id=app_id,
        display_name=display_name,
        enabled=enabled,
        kind=kind,
        description=description,
        connection_file=conn_file,
        connection_files=conn_files,
        launch_command=launch_cmd,
        declared_tools=tuple(raw_tools),
    )


def _builtin_shipglows_entry(enabled: bool = True) -> AppEntry:
    return AppEntry(
        app_id=BUILTIN_APP_ID,
        display_name="ShipGlows Core",
        enabled=enabled,
        kind="builtin",
        description="Built-in ShipGlows CLI control plane operations.",
    )


def load_registry(path: Path | None = None) -> dict[str, AppEntry]:
    reg_path = (path or default_registry_path())
    if is_reparse_or_symlink(reg_path):
        raise RegistryError(f"Symbolic links are refused for registry: {reg_path}")
    entries: dict[str, AppEntry] = {BUILTIN_APP_ID: _builtin_shipglows_entry(True)}
    if not reg_path.exists():
        return entries
    try:
        raw = json.loads(reg_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RegistryError(f"Cannot read valid JSON registry {reg_path}: {exc}") from exc
    if not isinstance(raw, Mapping):
        raise RegistryError(f"{reg_path}: root must be a JSON object")
    _reject_secret_keys(raw, str(reg_path))
    apps = raw.get("apps")
    if apps is None:
        return entries
    if not isinstance(apps, Mapping):
        raise RegistryError(f"{reg_path}: 'apps' must be a JSON object")
    for app_id, app_raw in apps.items():
        if not isinstance(app_raw, Mapping):
            raise RegistryError(f"{reg_path}.apps.{app_id}: entry must be a JSON object")
        entries[app_id] = _parse_app_entry(app_id, app_raw)
    if BUILTIN_APP_ID not in entries:
        entries[BUILTIN_APP_ID] = _builtin_shipglows_entry(True)
    return dict(sorted(entries.items()))


def save_registry(entries: Mapping[str, AppEntry], path: Path | None = None) -> Path:
    reg_path = path or default_registry_path()
    serialized_apps: dict[str, Any] = {}
    for app_id, entry in sorted(entries.items()):
        _validate_app_id(app_id)
        item: dict[str, Any] = {
            "display_name": entry.display_name,
            "enabled": entry.enabled,
            "kind": entry.kind,
        }
        if entry.description:
            item["description"] = entry.description
        if entry.connection_file:
            item["connection_file"] = entry.connection_file
        if entry.connection_files:
            item["connection_files"] = list(entry.connection_files)
        if entry.launch_command:
            item["launch_command"] = list(entry.launch_command)
        if entry.declared_tools:
            item["tools"] = list(entry.declared_tools)
        serialized_apps[app_id] = item
    payload = {"schema_version": REGISTRY_SCHEMA_VERSION, "apps": serialized_apps}
    _reject_secret_keys(payload, str(reg_path))
    atomic_write_private_json(reg_path, payload)
    return reg_path


def read_connection_file(conn_path: Path) -> dict[str, Any]:
    if is_reparse_or_symlink(conn_path):
        raise ConnectionFileError(f"Symbolic links are refused for connection file: {conn_path}")
    if not conn_path.is_file():
        raise ConnectionFileError(f"Connection file not found: {conn_path}")
    try:
        if conn_path.stat().st_size > MAX_CONNECTION_FILE_BYTES:
            raise ConnectionFileError(f"Connection file exceeds {MAX_CONNECTION_FILE_BYTES} bytes limit: {conn_path}")
        data = json.loads(conn_path.read_text(encoding="utf-8"))
    except ConnectionFileError:
        raise
    except (OSError, json.JSONDecodeError) as exc:
        raise ConnectionFileError(f"Cannot read connection file {conn_path}: {exc}") from exc
    if not isinstance(data, Mapping):
        raise ConnectionFileError("Connection file must contain a JSON object")
    if data.get("version") != 1:
        raise ConnectionFileError(f"Unsupported connection file version: {data.get('version')!r}")
    transport = data.get("transport", "loopback-http")
    if transport != "loopback-http":
        raise ConnectionFileError(f"Unsupported transport: {transport!r}")
    port = data.get("port")
    if isinstance(port, bool) or not isinstance(port, int) or not (1 <= port <= 65535):
        raise ConnectionFileError("Connection file must declare integer port 1..65535")
    token = data.get("token")
    if not isinstance(token, str) or not token.strip():
        raise ConnectionFileError("Connection file must declare a non-empty bearer token")
    result = dict(data)
    result["transport"] = transport
    return result


def _is_tcp_port_open(port: int, timeout: float = 0.25) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=timeout):
            return True
    except OSError:
        return False


class LocalHttpAppClient:
    """Minimal loopback HTTP client compatible with CommunityGlows agent_mcp.rs."""

    def __init__(self, port: int, token: str, timeout: float = DEFAULT_TIMEOUT) -> None:
        self.port = port
        self._token = token
        self.timeout = timeout

    def _request(self, method: str, path: str, body: dict[str, Any] | None = None) -> tuple[int, Any]:
        payload = json.dumps(body, ensure_ascii=False).encode("utf-8") if body is not None else None
        headers = {
            "Authorization": f"Bearer {self._token}",
            "Host": f"127.0.0.1:{self.port}",
            "Accept": "application/json",
        }
        if payload is not None:
            headers["Content-Type"] = "application/json"
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=self.timeout)
        try:
            conn.request(method, path, body=payload, headers=headers)
            resp = conn.getresponse()
            raw_bytes = resp.read(MAX_HTTP_RESPONSE_BYTES + 1)
            if len(raw_bytes) > MAX_HTTP_RESPONSE_BYTES:
                raise RuntimeError(f"App response exceeded {MAX_HTTP_RESPONSE_BYTES} bytes limit")
            raw = raw_bytes.decode("utf-8", errors="replace")
            status = resp.status
        finally:
            conn.close()
        if not raw.strip():
            return status, None
        try:
            return status, json.loads(raw)
        except json.JSONDecodeError:
            return status, {"raw_output": raw}

    def list_tools(self) -> list[dict[str, Any]]:
        status, data = self._request("GET", "/tools")
        if status in (404, 405):
            status, data = self._request("POST", "/v1/request", {"action": "list_tools"})
        if status in (404, 405):
            status, data = self._request("POST", "/rpc", {"action": "list_tools"})
        if status < 200 or status >= 300:
            raise RuntimeError(f"App returned HTTP {status} listing tools")
        if isinstance(data, Mapping) and isinstance(data.get("tools"), list):
            return [t for t in data["tools"] if isinstance(t, dict) and isinstance(t.get("name"), str)]
        if isinstance(data, Mapping) and isinstance(data.get("result"), Mapping) and isinstance(data["result"].get("tools"), list):
            return [t for t in data["result"]["tools"] if isinstance(t, dict) and isinstance(t.get("name"), str)]
        if isinstance(data, list):
            return [t for t in data if isinstance(t, dict) and isinstance(t.get("name"), str)]
        return []

    def call_tool(self, tool_name: str, arguments: dict[str, Any]) -> tuple[int, Any]:
        status, data = self._request("POST", "/call", {"tool": tool_name, "arguments": arguments})
        if status in (404, 405):
            status, data = self._request("POST", "/v1/request", {"action": tool_name, "params": arguments})
        return status, data


def _tool_flags(tool_meta: Mapping[str, Any]) -> tuple[bool, bool, bool]:
    annotations = tool_meta.get("annotations") if isinstance(tool_meta.get("annotations"), Mapping) else {}
    read_only = bool(annotations.get("readOnlyHint", tool_meta.get("readOnly", tool_meta.get("read_only", False))))
    destructive = bool(annotations.get("destructiveHint", tool_meta.get("destructive", False)))
    approval_required = bool(tool_meta.get("approval_required", tool_meta.get("approvalRequired", False)))
    return read_only, destructive, approval_required


def _candidate_connection_paths(entry: AppEntry) -> tuple[Path, ...]:
    raw_paths: list[str] = []
    if entry.connection_files:
        raw_paths.extend(entry.connection_files)
    elif entry.connection_file:
        raw_paths.append(entry.connection_file)
    return tuple(Path(os.path.expandvars(raw)) for raw in raw_paths)


def _app_runtime_status(entry: AppEntry) -> tuple[str, dict[str, Any] | None]:
    if entry.kind == "builtin":
        return ("builtin" if entry.enabled else "disabled"), None
    if not entry.enabled:
        return "disabled", None
    candidates = _candidate_connection_paths(entry)
    if not candidates:
        return "offline", None
    live: list[tuple[float, dict[str, Any]]] = []
    for candidate in candidates:
        try:
            conn = read_connection_file(candidate)
            mtime = candidate.stat().st_mtime
        except (ConnectionFileError, OSError):
            continue
        if _is_tcp_port_open(conn["port"]):
            live.append((mtime, conn))
    if not live:
        return "offline", None
    live.sort(key=lambda item: item[0], reverse=True)
    return "online", live[0][1]


def _app_tools(
    entry: AppEntry,
    *,
    platform_filter: str = "all",
    timeout: float = 5.0,
) -> list[dict[str, Any]]:
    if entry.kind == "builtin":
        specs = filter_specs(platform_filter=platform_filter)
        return [
            {
                "name": spec.tool_name,
                "operation_id": spec.operation_id,
                "group": spec.group,
                "description": spec.description,
                "inputSchema": spec.input_schema,
                "error_codes": list(spec.error_codes),
                "annotations": {
                    "readOnlyHint": static_read_only(spec),
                    "destructiveHint": spec.destructive,
                    "idempotentHint": spec.replay_safe and not spec.destructive,
                },
                "approval_required": spec.approval_required,
            }
            for spec in specs
        ]
    status, conn = _app_runtime_status(entry)
    if status == "online" and conn is not None:
        if isinstance(conn.get("tools"), list) and conn["tools"]:
            return [t for t in conn["tools"] if isinstance(t, dict) and isinstance(t.get("name"), str)]
        try:
            client = LocalHttpAppClient(conn["port"], conn["token"], timeout=min(timeout, 5.0))
            remote_tools = client.list_tools()
            if remote_tools:
                return remote_tools
        except Exception:
            pass
    return list(entry.declared_tools)


def _lazy_start_app(entry: AppEntry, timeout: float = DEFAULT_LAZY_START_TIMEOUT) -> dict[str, Any]:
    if not entry.launch_command:
        raise RuntimeError(f"App {entry.app_id!r} has no launch_command configured.")
    candidates = _candidate_connection_paths(entry)
    if not candidates:
        raise RuntimeError(f"App {entry.app_id!r} has no connection_file configured.")
    kwargs: dict[str, Any] = {
        "shell": False,
        "stdin": subprocess.DEVNULL,
        "stdout": subprocess.DEVNULL,
        "stderr": subprocess.DEVNULL,
    }
    if os.name == "nt":
        kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        kwargs["start_new_session"] = True
    subprocess.Popen(list(entry.launch_command), **kwargs)

    deadline = time.monotonic() + min(max(timeout, 1.0), 30.0)
    while time.monotonic() < deadline:
        for conn_path in candidates:
            try:
                conn = read_connection_file(conn_path)
                if _is_tcp_port_open(conn["port"], timeout=0.25):
                    return conn
            except ConnectionFileError:
                pass
        time.sleep(0.05)
    raise TimeoutError(f"App {entry.app_id!r} did not expose a live connection file within {timeout:g}s.")


def _op_list_apps(
    entries: Mapping[str, AppEntry], *, platform_filter: str = "all"
) -> dict[str, Any]:
    apps_out: list[dict[str, Any]] = []
    for entry in entries.values():
        status, _ = _app_runtime_status(entry)
        tools_count = len(filter_specs(platform_filter=platform_filter)) if entry.kind == "builtin" else len(_app_tools(entry, platform_filter=platform_filter))
        apps_out.append(
            {
                "app_id": entry.app_id,
                "display_name": entry.display_name,
                "enabled": entry.enabled,
                "status": status,
                "description": entry.description,
                "tool_count": tools_count,
                "lazy_start_available": bool(entry.launch_command),
            }
        )
    return build_success_envelope("glows_mcp.list_apps", {"apps": apps_out})


def _op_find_tools(
    entries: Mapping[str, AppEntry],
    arguments: Mapping[str, Any],
    *,
    platform_filter: str = "all",
) -> dict[str, Any]:
    query = str(arguments.get("query") or "").strip().lower()
    app_filter = str(arguments.get("app") or "").strip()
    limit = arguments.get("limit", 15)
    if isinstance(limit, bool) or not isinstance(limit, int) or not (1 <= limit <= 50):
        return build_error_envelope("glows_mcp.find_tools", "INVALID_PARAM", "limit must be an integer between 1 and 50.")
    if app_filter and app_filter not in entries:
        return build_error_envelope("glows_mcp.find_tools", "NOT_FOUND", f"Unknown app {app_filter!r}.")

    tokens = [tok for tok in re.split(r"[^a-z0-9_.-]+", query) if tok]
    matches: list[tuple[int, dict[str, Any]]] = []
    for entry in entries.values():
        if not entry.enabled:
            continue
        if app_filter and entry.app_id != app_filter:
            continue
        for tool in _app_tools(entry, platform_filter=platform_filter):
            name = str(tool["name"])
            op_id = str(tool.get("operation_id") or "")
            group = str(tool.get("group") or "")
            desc = str(tool.get("description") or "")
            haystack = f"{entry.app_id} {name} {op_id} {group} {desc}".lower()
            if tokens and not all(tok in haystack for tok in tokens):
                continue
            score = sum(3 if tok in name.lower() else (2 if tok in op_id.lower() else 1) for tok in tokens) if tokens else 1
            read_only, destructive, approval_required = _tool_flags(tool)
            matches.append(
                (
                    score,
                    {
                        "app": entry.app_id,
                        "tool": name,
                        "description": desc,
                        "readOnly": read_only,
                        "destructive": destructive,
                        "approvalRequired": approval_required,
                    },
                )
            )
    matches.sort(key=lambda item: (-item[0], item[1]["app"], item[1]["tool"]))
    selected = [item[1] for item in matches[:limit]]
    return build_success_envelope(
        "glows_mcp.find_tools",
        {"matches": selected, "total_matches": len(matches)},
    )


def _op_describe_tool(
    entries: Mapping[str, AppEntry],
    arguments: Mapping[str, Any],
    *,
    platform_filter: str = "all",
) -> dict[str, Any]:
    app_id = arguments.get("app")
    tool_name = arguments.get("tool")
    if not isinstance(app_id, str) or not app_id.strip() or not isinstance(tool_name, str) or not tool_name.strip():
        return build_error_envelope("glows_mcp.describe_tool", "INVALID_PARAM", "describe_tool requires non-empty 'app' and 'tool'.")
    entry = entries.get(app_id)
    if entry is None:
        return build_error_envelope("glows_mcp.describe_tool", "NOT_FOUND", f"Unknown app {app_id!r}.")
    if not entry.enabled:
        return build_error_envelope(
            "glows_mcp.describe_tool",
            "PERMISSION_DENIED",
            f"App {app_id!r} is disabled.",
            operator_actions=[f"Enable {app_id} first: shipglows glows-mcp apps enable {app_id}"],
        )
    for tool in _app_tools(entry, platform_filter=platform_filter):
        if tool.get("name") == tool_name or tool.get("operation_id") == tool_name:
            read_only, destructive, approval_required = _tool_flags(tool)
            return build_success_envelope(
                "glows_mcp.describe_tool",
                {
                    "app": entry.app_id,
                    "tool": tool["name"],
                    "description": tool.get("description", ""),
                    "inputSchema": tool.get("inputSchema", {"type": "object", "properties": {}}),
                    "annotations": tool.get("annotations", {"readOnlyHint": read_only, "destructiveHint": destructive}),
                    "destructive": destructive,
                    "approval_required": approval_required,
                    "error_codes": tool.get("error_codes", []),
                },
            )
    return build_error_envelope("glows_mcp.describe_tool", "NOT_FOUND", f"Unknown tool {tool_name!r} in app {app_id!r}.")


def _op_call_tool(
    entries: Mapping[str, AppEntry],
    arguments: Mapping[str, Any],
    *,
    platform_filter: str = "all",
    timeout: float = DEFAULT_TIMEOUT,
    repo_root: Path | None = None,
) -> dict[str, Any]:
    app_id = arguments.get("app")
    tool_name = arguments.get("tool")
    call_args = arguments.get("arguments")
    confirm_destructive = bool(arguments.get("confirm_destructive", False))
    allow_launch = bool(arguments.get("allow_launch", False))

    if not isinstance(app_id, str) or not app_id.strip() or not isinstance(tool_name, str) or not tool_name.strip():
        return build_error_envelope("glows_mcp.call_tool", "INVALID_PARAM", "call_tool requires non-empty 'app' and 'tool'.")
    if call_args is None:
        call_args = {}
    elif not isinstance(call_args, dict):
        return build_error_envelope("glows_mcp.call_tool", "INVALID_PARAM", "'arguments' must be a JSON object.")

    entry = entries.get(app_id)
    if entry is None:
        return build_error_envelope("glows_mcp.call_tool", "NOT_FOUND", f"Unknown app {app_id!r}.")
    if not entry.enabled:
        return build_error_envelope(
            "glows_mcp.call_tool",
            "PERMISSION_DENIED",
            f"App {app_id!r} is disabled in apps.json.",
            operator_actions=[f"Enable {app_id} first: shipglows glows-mcp apps enable {app_id}"],
        )

    if entry.kind == "builtin":
        try:
            spec = resolve_command_spec(tool_name)
        except KeyError:
            return build_error_envelope("glows_mcp.call_tool", "NOT_FOUND", f"Unknown ShipGlows tool {tool_name!r}.")
        if (spec.destructive or spec.approval_required) and not confirm_destructive:
            return build_error_envelope(
                "glows_mcp.call_tool",
                "APPROVAL_REQUIRED",
                f"Tool {spec.tool_name!r} is destructive or approval-gated; confirm_destructive=true is required.",
                operator_actions=[f"Review impact and re-call {spec.tool_name} with confirm_destructive=true only after explicit operator approval."],
            )
        envelope, _ = invoke_operation(spec.tool_name, call_args, timeout=timeout, repo_root=repo_root)
        return envelope

    # External local-http app
    status, conn = _app_runtime_status(entry)
    if status != "online" or conn is None:
        if not allow_launch:
            return build_error_envelope(
                "glows_mcp.call_tool",
                "UNAVAILABLE",
                f"App {app_id!r} is offline.",
                operator_actions=[f"Start {entry.display_name} or retry with allow_launch=true if configured."],
            )
        try:
            conn = _lazy_start_app(entry, timeout=min(timeout, DEFAULT_LAZY_START_TIMEOUT))
        except Exception as exc:
            return build_error_envelope("glows_mcp.call_tool", "UNAVAILABLE", f"Could not launch app {app_id!r}: {exc}")

    token = conn["token"]
    extra_secrets = (token,)
    tools = _app_tools(entry, platform_filter=platform_filter, timeout=timeout)
    tool_meta = next((t for t in tools if t.get("name") == tool_name), None)
    if tool_meta is None:
        if tools:
            return build_error_envelope(
                "glows_mcp.call_tool",
                "NOT_FOUND",
                f"Unknown tool {tool_name!r} in app {app_id!r}.",
                extra_secrets=extra_secrets,
            )
        if not confirm_destructive:
            return build_error_envelope(
                "glows_mcp.call_tool",
                "APPROVAL_REQUIRED",
                f"Tool {tool_name!r} on app {app_id!r} could not be verified as non-destructive; confirm_destructive=true is required.",
                operator_actions=[f"Verify tool safety and re-call {app_id}.{tool_name} with confirm_destructive=true only after explicit operator approval."],
                extra_secrets=extra_secrets,
            )
    else:
        _, destructive, approval_required = _tool_flags(tool_meta)
        if (destructive or approval_required) and not confirm_destructive:
            return build_error_envelope(
                "glows_mcp.call_tool",
                "APPROVAL_REQUIRED",
                f"Tool {tool_name!r} on app {app_id!r} is destructive or approval-gated; confirm_destructive=true is required.",
                operator_actions=[f"Review impact and re-call {app_id}.{tool_name} with confirm_destructive=true only after explicit operator approval."],
                extra_secrets=extra_secrets,
            )

    client = LocalHttpAppClient(conn["port"], token, timeout=timeout)
    try:
        http_status, body = client.call_tool(tool_name, call_args)
    except Exception as exc:
        return build_error_envelope(
            "glows_mcp.call_tool",
            "UNAVAILABLE",
            f"Local bridge request to {app_id!r} failed: {exc}",
            extra_secrets=extra_secrets,
        )

    if http_status < 200 or http_status >= 300:
        err_msg = body.get("error") if isinstance(body, Mapping) else body
        return build_error_envelope(
            "glows_mcp.call_tool",
            "PERMISSION_DENIED" if http_status in (401, 403) else ("NOT_FOUND" if http_status == 404 else "UNAVAILABLE"),
            f"App {app_id!r} returned HTTP {http_status}: {err_msg}",
            data=body if isinstance(body, Mapping) else None,
            extra_secrets=extra_secrets,
        )
    if isinstance(body, Mapping) and body.get("ok") is False:
        err_text = str(body.get("error") or f"App {app_id!r} reported failure.")
        return build_error_envelope(
            "glows_mcp.call_tool",
            "REFUSED",
            err_text,
            data=body.get("data"),
            extra_secrets=extra_secrets,
        )
    if isinstance(body, Mapping) and body.get("ok") is True:
        if "data" in body:
            result_data = body.get("data")
        elif "result" in body:
            result_data = body.get("result")
        else:
            result_data = body
    elif isinstance(body, Mapping) and "ok" in body and "data" in body:
        result_data = body.get("data")
    else:
        result_data = body
    return build_success_envelope(
        f"glows_mcp.{app_id}.{tool_name}",
        result_data,
        extra_secrets=extra_secrets,
    )


def _jsonrpc_result(req_id: Any, result: Any) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": req_id, "result": result}


def _jsonrpc_error(req_id: Any, code: int, message: str) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}}


def handle_gateway_request(
    message: dict[str, Any],
    *,
    apps_config: Path | None = None,
    platform_filter: str = "all",
    timeout: float = DEFAULT_TIMEOUT,
    repo_root: Path | None = None,
) -> dict[str, Any] | None:
    method = message.get("method")
    req_id = message.get("id")
    params = message.get("params") if isinstance(message.get("params"), dict) else {}

    if method == "notifications/initialized" or (req_id is None and isinstance(method, str) and method.startswith("notifications/")):
        return None
    if req_id is None:
        return None

    if method == "initialize":
        return _jsonrpc_result(
            req_id,
            {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": GATEWAY_SERVER_INFO,
            },
        )
    if method == "ping":
        return _jsonrpc_result(req_id, {})
    if method == "tools/list":
        return _jsonrpc_result(req_id, {"tools": list(GATEWAY_TOOLS)})
    if method == "tools/call":
        name = params.get("name")
        arguments = params.get("arguments")
        if arguments is None:
            arguments = {}
        if not isinstance(name, str) or not name.strip() or not isinstance(arguments, dict):
            envelope = build_error_envelope("glows_mcp", "INVALID_PARAM", "tools/call requires a string tool name and object arguments.")
        else:
            try:
                entries = load_registry(apps_config)
            except (RegistryError, PrivatePathError) as exc:
                envelope = build_error_envelope("glows_mcp", "CONFIG_INVALID", str(exc))
            else:
                if name == "list_apps":
                    envelope = _op_list_apps(entries, platform_filter=platform_filter)
                elif name == "find_tools":
                    envelope = _op_find_tools(entries, arguments, platform_filter=platform_filter)
                elif name == "describe_tool":
                    envelope = _op_describe_tool(entries, arguments, platform_filter=platform_filter)
                elif name == "call_tool":
                    envelope = _op_call_tool(
                        entries,
                        arguments,
                        platform_filter=platform_filter,
                        timeout=timeout,
                        repo_root=repo_root,
                    )
                else:
                    envelope = build_error_envelope("glows_mcp", "UNSUPPORTED_COMMAND", f"Unknown gateway meta-tool: {name!r}")
        return _jsonrpc_result(
            req_id,
            {
                "content": [{"type": "text", "text": json.dumps(envelope, ensure_ascii=False)}],
                "structuredContent": envelope,
                "isError": not bool(envelope.get("ok")),
            },
        )
    return _jsonrpc_error(req_id, -32601, f"Method not found: {method}")


def serve_gateway_stdio(
    stdin: TextIO | None = None,
    stdout: TextIO | None = None,
    *,
    apps_config: Path | None = None,
    platform_filter: str = "all",
    timeout: float = DEFAULT_TIMEOUT,
    repo_root: Path | None = None,
) -> int:
    in_stream = sys.stdin if stdin is None else stdin
    out_stream = sys.stdout if stdout is None else stdout
    for stream in (in_stream, out_stream):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8")
            except (OSError, ValueError):
                pass
    for raw_line in in_stream:
        line = raw_line.strip()
        if not line:
            continue
        try:
            payload = json.loads(line)
        except json.JSONDecodeError as exc:
            out_stream.write(json.dumps(_jsonrpc_error(None, -32700, f"Parse error: {exc}"), ensure_ascii=False) + "\n")
            out_stream.flush()
            continue
        if not isinstance(payload, dict):
            out_stream.write(json.dumps(_jsonrpc_error(None, -32600, "Invalid Request: expected JSON object"), ensure_ascii=False) + "\n")
            out_stream.flush()
            continue
        reply = handle_gateway_request(
            payload,
            apps_config=apps_config,
            platform_filter=platform_filter,
            timeout=timeout,
            repo_root=repo_root,
        )
        if reply is not None:
            out_stream.write(json.dumps(reply, ensure_ascii=False) + "\n")
            out_stream.flush()
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="glows-mcp", description=__doc__)
    sub = parser.add_subparsers(dest="command")

    serve_p = sub.add_parser("serve", help="Run the 4-meta-tool MCP stdio gateway")
    serve_p.add_argument("--apps-config", type=Path, default=None)
    serve_p.add_argument("--platform", choices=("all", "current"), default="all")
    serve_p.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT)

    apps_p = sub.add_parser("apps", help="Manage the local apps.json master switch registry")
    apps_sub = apps_p.add_subparsers(dest="apps_action", required=True)

    list_p = apps_sub.add_parser("list", help="List registered apps")
    list_p.add_argument("--apps-config", type=Path, default=None)
    list_p.add_argument("--format", choices=("text", "json"), default="text")

    for toggle in ("enable", "disable"):
        tp = apps_sub.add_parser(toggle, help=f"{toggle.capitalize()} an app in apps.json")
        tp.add_argument("app_id")
        tp.add_argument("--apps-config", type=Path, default=None)

    reg_p = apps_sub.add_parser("register", help="Register an external local-http desktop app (disabled by default)")
    reg_p.add_argument("app_id")
    reg_p.add_argument("--display-name", required=True)
    reg_p.add_argument("--connection-file", action="append", default=None)
    reg_p.add_argument("--description", default="")
    reg_p.add_argument("--launch-arg", action="append", default=None)
    reg_p.add_argument("--enabled", action="store_true")
    reg_p.add_argument("--apps-config", type=Path, default=None)
    return parser


def main(argv: list[str] | None = None) -> int:
    raw_argv = list(sys.argv[1:] if argv is None else argv)
    if not raw_argv or raw_argv[0].startswith("--"):
        # Support bare `glows-mcp` or `glows-mcp --apps-config ...` directly as `serve`.
        raw_argv = ["serve", *raw_argv]
    args = build_parser().parse_args(raw_argv)

    if args.command == "serve":
        return serve_gateway_stdio(
            apps_config=args.apps_config,
            platform_filter=args.platform,
            timeout=args.timeout,
        )

    reg_path = args.apps_config or default_registry_path()
    try:
        entries = load_registry(reg_path)
    except (RegistryError, PrivatePathError) as exc:
        print(f"glows-mcp error: {exc}", file=sys.stderr)
        return 2

    if args.apps_action == "list":
        envelope = _op_list_apps(entries)
        if args.format == "json":
            print(json.dumps(envelope["data"], indent=2, ensure_ascii=False))
        else:
            for app in envelope["data"]["apps"]:
                state = "enabled" if app["enabled"] else "disabled"
                print(f"{app['app_id']:20s}  {state:8s}  {app['status']:8s}  tools={app['tool_count']}")
        return 0

    if args.apps_action in {"enable", "disable"}:
        if args.app_id not in entries:
            print(f"glows-mcp error: unknown app {args.app_id!r}", file=sys.stderr)
            return 1
        old = entries[args.app_id]
        entries[args.app_id] = AppEntry(
            app_id=old.app_id,
            display_name=old.display_name,
            enabled=(args.apps_action == "enable"),
            kind=old.kind,
            description=old.description,
            connection_file=old.connection_file,
            connection_files=old.connection_files,
            launch_command=old.launch_command,
            declared_tools=old.declared_tools,
        )
        save_registry(entries, reg_path)
        print(f"{args.app_id}: {args.apps_action}d ({reg_path})")
        return 0

    if args.apps_action == "register":
        try:
            app_id = _validate_app_id(args.app_id)
            if app_id == BUILTIN_APP_ID:
                raise RegistryError("Cannot overwrite built-in 'shipglows' app.")
            conn_args = [p.strip() for p in (args.connection_file or []) if p and p.strip()]
            single_conn = conn_args[0] if len(conn_args) == 1 else None
            multi_conn = tuple(conn_args) if len(conn_args) > 1 else ()
            entry = AppEntry(
                app_id=app_id,
                display_name=args.display_name,
                enabled=bool(args.enabled),
                kind="local-http",
                description=args.description,
                connection_file=single_conn,
                connection_files=multi_conn,
                launch_command=tuple(args.launch_arg or ()),
            )
            entries[app_id] = entry
            save_registry(entries, reg_path)
        except (RegistryError, PrivatePathError) as exc:
            print(f"glows-mcp error: {exc}", file=sys.stderr)
            return 2
        print(f"Registered {app_id} (enabled={entry.enabled}) in {reg_path}")
        return 0

    return 2


if __name__ == "__main__":
    raise SystemExit(main())
