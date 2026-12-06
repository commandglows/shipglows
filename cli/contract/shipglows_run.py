#!/usr/bin/env python3
"""Unified operation runner CLI (`shipglows run <operation_id> --input-json '{...}'`)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from cli.contract.cli_bridge import parse_contract_flags  # noqa: E402
from cli.contract.envelope import build_error_envelope, emit_envelope  # noqa: E402
from cli.contract.error_codes import resolve_exit_code  # noqa: E402
from cli.contract.runner import DEFAULT_TIMEOUT, invoke_operation  # noqa: E402


class _RunParser(argparse.ArgumentParser):
    def error(self, message: str) -> None:
        raise ValueError(message)


def build_parser() -> argparse.ArgumentParser:
    parser = _RunParser(prog="shipglows run", description=__doc__)
    parser.add_argument("operation", help="Operation ID (e.g. env.inspect) or tool name (e.g. shipglows_env_inspect)")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--input-json", help="JSON object of operation arguments (use '-' for stdin)")
    group.add_argument("--input-file", help="Path to JSON file containing operation arguments")
    parser.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT, help="Execution timeout in seconds")
    return parser


def main(argv: list[str] | None = None) -> int:
    _, exit_mode, clean_argv = parse_contract_flags(argv, default_envelope=True)
    if exit_mode not in ("default", "sysexits"):
        emit_envelope(
            build_error_envelope(
                "run",
                "INVALID_PARAM",
                f"Invalid --exit-codes mode {exit_mode!r}; expected default or sysexits.",
            )
        )
        return resolve_exit_code(False, "INVALID_PARAM", mode="default")

    try:
        args = build_parser().parse_args(clean_argv)
    except ValueError as exc:
        emit_envelope(build_error_envelope("run", "INVALID_PARAM", str(exc)))
        return resolve_exit_code(False, "INVALID_PARAM", mode=exit_mode)
    except SystemExit as exc:
        return int(exc.code) if isinstance(exc.code, int) else 0

    arguments: dict | None = None
    try:
        if args.input_json is not None:
            raw = sys.stdin.read() if args.input_json == "-" else args.input_json
            arguments = json.loads(raw)
        elif args.input_file is not None:
            arguments = json.loads(Path(args.input_file).read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        emit_envelope(build_error_envelope(args.operation, "INVALID_PARAM", f"Invalid input JSON: {exc}"))
        return resolve_exit_code(False, "INVALID_PARAM", mode=exit_mode)

    if args.timeout <= 0 or args.timeout > 3600:
        emit_envelope(build_error_envelope(args.operation, "INVALID_PARAM", "--timeout must be between 0 and 3600s"))
        return resolve_exit_code(False, "INVALID_PARAM", mode=exit_mode)

    envelope, code = invoke_operation(
        args.operation,
        arguments,
        timeout=args.timeout,
        exit_codes_mode=exit_mode,
    )
    emit_envelope(envelope)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
