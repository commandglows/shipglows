#!/usr/bin/env python3
"""Stdlib-only thin MCP stdio adapter delegating all tool calls via subprocess to ShipGlows CLIs."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, TextIO

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from cli.contract.envelope import build_error_envelope  # noqa: E402
from cli.contract.runner import DEFAULT_TIMEOUT, invoke_operation  # noqa: E402
from cli.contract.schema_catalog import format_schema  # noqa: E402

PROTOCOL_VERSION = "2024-11-05"
SERVER_INFO = {"name": "shipglows-core-mcp", "version": "1.0.0"}


def _jsonrpc_result(req_id: Any, result: Any) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": req_id, "result": result}


def _jsonrpc_error(req_id: Any, code: int, message: str) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}}


def handle_request(
    message: dict[str, Any],
    *,
    platform_filter: str = "all",
    timeout: float = DEFAULT_TIMEOUT,
    repo_root: Path | None = None,
) -> dict[str, Any] | None:
    """Handle one JSON-RPC 2.0 MCP message; return None for notifications."""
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
                "serverInfo": SERVER_INFO,
            },
        )
    if method == "ping":
        return _jsonrpc_result(req_id, {})
    if method == "tools/list":
        tools = format_schema("mcp-tools", platform_filter=platform_filter)
        return _jsonrpc_result(req_id, {"tools": tools})
    if method == "tools/call":
        name = params.get("name")
        arguments = params.get("arguments")
        if not isinstance(name, str) or not name.strip():
            envelope = build_error_envelope("mcp", "INVALID_PARAM", "tools/call requires a non-empty string tool name.")
        else:
            envelope, _ = invoke_operation(name, arguments, timeout=timeout, repo_root=repo_root)
        return _jsonrpc_result(
            req_id,
            {
                "content": [{"type": "text", "text": json.dumps(envelope, ensure_ascii=False)}],
                "structuredContent": envelope,
                "isError": not bool(envelope.get("ok")),
            },
        )
    return _jsonrpc_error(req_id, -32601, f"Method not found: {method}")


def serve_stdio(
    stdin: TextIO | None = None,
    stdout: TextIO | None = None,
    *,
    platform_filter: str = "all",
    timeout: float = DEFAULT_TIMEOUT,
    repo_root: Path | None = None,
) -> int:
    """Serve newline-delimited JSON-RPC 2.0 requests over stdin/stdout (logs only to stderr)."""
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
            response = _jsonrpc_error(None, -32700, f"Parse error: {exc}")
            out_stream.write(json.dumps(response, ensure_ascii=False) + "\n")
            out_stream.flush()
            continue

        if not isinstance(payload, dict):
            response = _jsonrpc_error(None, -32600, "Invalid Request: expected JSON object")
            out_stream.write(json.dumps(response, ensure_ascii=False) + "\n")
            out_stream.flush()
            continue

        reply = handle_request(
            payload,
            platform_filter=platform_filter,
            timeout=timeout,
            repo_root=repo_root,
        )
        if reply is not None:
            out_stream.write(json.dumps(reply, ensure_ascii=False) + "\n")
            out_stream.flush()
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="shipglows mcp", description=__doc__)
    parser.add_argument("--platform", choices=("all", "current"), default="all")
    parser.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT)
    parser.add_argument("--gateway", action="store_true", help="Serve the compact 4-meta-tool glows-mcp gateway.")
    parser.add_argument("--apps-config", type=Path, default=None, help="Optional apps.json override for --gateway.")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.gateway:
        from cli.contract.mcp_gateway import serve_gateway_stdio

        return serve_gateway_stdio(
            apps_config=args.apps_config,
            platform_filter=args.platform,
            timeout=args.timeout,
        )
    return serve_stdio(platform_filter=args.platform, timeout=args.timeout)


if __name__ == "__main__":
    raise SystemExit(main())
