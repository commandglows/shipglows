#!/usr/bin/env python3
"""Self-describing capability and schema CLI (`shipglows schema`)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from cli.contract.cli_bridge import parse_contract_flags  # noqa: E402
from cli.contract.envelope import build_error_envelope, build_success_envelope, emit_envelope  # noqa: E402
from cli.contract.error_codes import resolve_exit_code  # noqa: E402
from cli.contract.schema_catalog import COMMAND_SPECS, format_schema  # noqa: E402

SCHEMA_FORMATS = ("native", "openai-tools", "anthropic-tools", "mcp-tools")
GROUPS = tuple(sorted({spec.group for spec in COMMAND_SPECS}))


class _SchemaParser(argparse.ArgumentParser):
    def error(self, message: str) -> None:
        raise ValueError(message)


def build_parser() -> argparse.ArgumentParser:
    parser = _SchemaParser(prog="shipglows schema", description=__doc__)
    parser.add_argument("--format", choices=SCHEMA_FORMATS, default="native")
    parser.add_argument("--group", choices=GROUPS)
    parser.add_argument("--operation", help="Filter by operation_id or tool_name")
    parser.add_argument("--platform", choices=("all", "current", "windows", "unix"), default="all")
    return parser


def main(argv: list[str] | None = None) -> int:
    _, exit_mode, clean_argv = parse_contract_flags(argv, default_envelope=True)
    if exit_mode not in ("default", "sysexits"):
        emit_envelope(
            build_error_envelope(
                "schema.read",
                "INVALID_PARAM",
                f"Invalid --exit-codes mode {exit_mode!r}; expected default or sysexits.",
            )
        )
        return resolve_exit_code(False, "INVALID_PARAM", mode="default")

    try:
        args = build_parser().parse_args(clean_argv)
    except ValueError as exc:
        emit_envelope(build_error_envelope("schema.read", "INVALID_PARAM", str(exc)))
        return resolve_exit_code(False, "INVALID_PARAM", mode=exit_mode)
    except SystemExit as exc:
        return int(exc.code) if isinstance(exc.code, int) else 0

    payload = format_schema(
        args.format,
        group=args.group,
        operation=args.operation,
        platform_filter=args.platform,
    )
    if args.operation:
        empty = (not payload["commands"]) if args.format == "native" else (not payload)
        if empty:
            emit_envelope(
                build_error_envelope(
                    "schema.read",
                    "NOT_FOUND",
                    f"Unknown operation or tool filter: {args.operation!r}.",
                    next_actions=["shipglows schema --format native"],
                )
            )
            return resolve_exit_code(False, "NOT_FOUND", mode=exit_mode)

    data = payload if isinstance(payload, dict) else {"format": args.format, "tools": payload}
    emit_envelope(build_success_envelope("schema.read", data))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
