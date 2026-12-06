#!/usr/bin/env python3
"""Resumable workflow CLI (`shipglows workflow <catalog|start|status|resume|stop|list>`)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from cli.contract.cli_bridge import parse_contract_flags  # noqa: E402
from cli.contract.envelope import build_error_envelope, build_success_envelope, emit_envelope  # noqa: E402
from cli.contract.error_codes import resolve_exit_code  # noqa: E402
from cli.contract.workflow import (  # noqa: E402
    DEFAULT_MAX_RETRIES,
    DEFAULT_MAX_SECONDS,
    DEFAULT_MAX_STEPS,
    WorkflowError,
    catalog_envelope,
    list_workflows,
    resume_workflow,
    start_workflow,
    status_workflow,
    stop_workflow,
    workflow_run_to_envelope,
)


class _WorkflowParser(argparse.ArgumentParser):
    def error(self, message: str) -> None:
        raise ValueError(message)


def build_parser() -> argparse.ArgumentParser:
    parser = _WorkflowParser(prog="shipglows workflow", description=__doc__)
    sub = parser.add_subparsers(dest="subcommand", required=True, parser_class=_WorkflowParser)

    sub.add_parser("catalog", help="List workflow goals and input schemas")

    lst = sub.add_parser("list", help="List persisted workflow runs")
    lst.add_argument(
        "--status",
        choices=("pending", "running", "waiting_input", "completed", "failed", "stopped"),
    )
    lst.add_argument("--limit", type=int, default=20)

    start = sub.add_parser("start", help="Start a bounded, checkpointed workflow run")
    start.add_argument("goal", help="Workflow goal identifier from catalog")
    start.add_argument("--input-json", help="JSON object of goal inputs (use '-' for stdin)")
    start.add_argument("--max-steps", type=int, default=DEFAULT_MAX_STEPS)
    start.add_argument("--max-retries", type=int, default=DEFAULT_MAX_RETRIES)
    start.add_argument("--max-seconds", type=float, default=DEFAULT_MAX_SECONDS)
    start.add_argument("--dry-run", action="store_true")

    status = sub.add_parser("status", help="Inspect persisted run status and checkpoints")
    status.add_argument("run_id")

    resume = sub.add_parser("resume", help="Resume a persisted workflow run")
    resume.add_argument("run_id")
    resume.add_argument("--confirm-resume", action="store_true")
    resume.add_argument("--max-seconds", type=float, default=None)

    stop = sub.add_parser("stop", help="Stop a workflow run and latch operator stop state")
    stop.add_argument("run_id")
    stop.add_argument("--reason", default="")

    return parser


def main(argv: list[str] | None = None) -> int:
    _, exit_mode, clean_argv = parse_contract_flags(argv, default_envelope=True)
    if exit_mode not in ("default", "sysexits"):
        emit_envelope(
            build_error_envelope(
                "workflow",
                "INVALID_PARAM",
                f"Invalid --exit-codes mode {exit_mode!r}; expected default or sysexits.",
            )
        )
        return resolve_exit_code(False, "INVALID_PARAM", mode="default")

    try:
        args = build_parser().parse_args(clean_argv)
    except ValueError as exc:
        emit_envelope(build_error_envelope("workflow", "INVALID_PARAM", str(exc)))
        return resolve_exit_code(False, "INVALID_PARAM", mode=exit_mode)
    except SystemExit as exc:
        return int(exc.code) if isinstance(exc.code, int) else 0

    cmd_id = f"workflow.{args.subcommand}"
    try:
        if args.subcommand == "catalog":
            env = catalog_envelope()
            emit_envelope(env)
            return 0
        if args.subcommand == "list":
            if args.limit < 1 or args.limit > 500:
                raise WorkflowError("INVALID_PARAM", "--limit must be between 1 and 500")
            runs = list_workflows(status=args.status, limit=args.limit)
            emit_envelope(build_success_envelope(cmd_id, {"runs": runs, "count": len(runs)}))
            return 0
        if args.subcommand == "start":
            inputs = {}
            if args.input_json is not None:
                raw = sys.stdin.read() if args.input_json == "-" else args.input_json
                try:
                    inputs = json.loads(raw)
                except json.JSONDecodeError as exc:
                    raise WorkflowError("INVALID_PARAM", f"Invalid --input-json: {exc}") from exc
                if not isinstance(inputs, dict):
                    raise WorkflowError("INVALID_PARAM", "--input-json must decode to a JSON object")
            run = start_workflow(
                args.goal,
                inputs,
                max_steps=args.max_steps,
                max_retries=args.max_retries,
                max_seconds=args.max_seconds,
                dry_run=args.dry_run,
            )
            env, rc = workflow_run_to_envelope(cmd_id, run)
            emit_envelope(env)
            if not env["ok"]:
                return resolve_exit_code(False, env["error"]["code"], mode=exit_mode)
            return rc
        if args.subcommand == "status":
            run = status_workflow(args.run_id)
            env, rc = workflow_run_to_envelope(cmd_id, run)
            emit_envelope(env)
            if not env["ok"]:
                return resolve_exit_code(False, env["error"]["code"], mode=exit_mode)
            return rc
        if args.subcommand == "resume":
            run = resume_workflow(
                args.run_id,
                confirm_resume=args.confirm_resume,
                max_seconds=args.max_seconds,
            )
            env, rc = workflow_run_to_envelope(cmd_id, run)
            emit_envelope(env)
            if not env["ok"]:
                return resolve_exit_code(False, env["error"]["code"], mode=exit_mode)
            return rc
        # stop
        run = stop_workflow(args.run_id, reason=args.reason)
        emit_envelope(
            build_success_envelope(
                cmd_id,
                run,
                operator_actions=[
                    f"Run {args.run_id} is now latched stopped by operator. Confirm with `--confirm-resume` only if you want to resume it."
                ],
                forbidden_next_fragments=("workflow resume",),
            )
        )
        return 0
    except WorkflowError as exc:
        env = build_error_envelope(
            cmd_id,
            exc.code,
            str(exc),
            data=exc.data,
            next_actions=exc.next_actions,
            operator_actions=exc.operator_actions,
            forbidden_next_fragments=exc.forbidden_next_fragments,
        )
        emit_envelope(env)
        return resolve_exit_code(False, exc.code, mode=exit_mode)
    except sqlite3_error() as exc:
        env = build_error_envelope(cmd_id, "LOCAL_IO_ERROR", f"Workflow store I/O failure: {exc}")
        emit_envelope(env)
        return resolve_exit_code(False, "LOCAL_IO_ERROR", mode=exit_mode)


def sqlite3_error():
    import sqlite3
    return (sqlite3.Error, OSError)


if __name__ == "__main__":
    raise SystemExit(main())
