"""Opt-in --envelope and --exit-codes adapter for existing ShipGlows Python CLIs."""

from __future__ import annotations

import io
import json
import os
import sys
from contextlib import redirect_stderr, redirect_stdout
from typing import Any, Callable, Mapping

from .envelope import build_error_envelope, build_success_envelope, emit_envelope
from .error_codes import resolve_exit_code
from .redaction import redact

EXIT_CODE_MODES = ("default", "sysexits")


def parse_contract_flags(
    argv: list[str] | None,
    *,
    default_envelope: bool = False,
) -> tuple[bool, str, list[str]]:
    """Strip --envelope and --exit-codes from argv before '--' while preserving everything else."""
    raw_argv = list(sys.argv[1:] if argv is None else argv)
    use_envelope = default_envelope or os.environ.get("SHIPGLOWS_ENVELOPE", "").strip().lower() in {"1", "true", "yes"}
    exit_mode = os.environ.get("SHIPGLOWS_EXIT_CODES", "default").strip().lower() or "default"
    cleaned: list[str] = []
    index = 0
    while index < len(raw_argv):
        token = raw_argv[index]
        if token == "--":
            cleaned.extend(raw_argv[index:])
            break
        if token == "--envelope":
            use_envelope = True
            index += 1
            continue
        if token == "--exit-codes":
            if index + 1 < len(raw_argv):
                exit_mode = raw_argv[index + 1].strip().lower()
                index += 2
                continue
            exit_mode = "__missing__"
            index += 1
            continue
        if token.startswith("--exit-codes="):
            exit_mode = token.split("=", 1)[1].strip().lower()
            index += 1
            continue
        cleaned.append(token)
        index += 1
    return use_envelope, exit_mode, cleaned


def _parse_json_output(raw_text: str) -> Any:
    stripped = raw_text.strip()
    if not stripped:
        return None
    try:
        return json.loads(stripped)
    except json.JSONDecodeError:
        # Handle multi-object or NDJSON fallback conservatively by parsing lines if possible.
        lines = [line.strip() for line in stripped.splitlines() if line.strip()]
        if len(lines) > 1:
            parsed_lines = []
            for line in lines:
                try:
                    parsed_lines.append(json.loads(line))
                except json.JSONDecodeError:
                    parsed_lines = []
                    break
            if parsed_lines:
                return parsed_lines
        return {"raw_output": stripped}


def _extract_error_message(stderr_text: str, stdout_data: Any, fallback: str) -> tuple[str, str | None]:
    raw_stderr = stderr_text.strip()
    if raw_stderr:
        try:
            err_json = json.loads(raw_stderr)
            if isinstance(err_json, Mapping):
                msg = err_json.get("error") or err_json.get("message") or raw_stderr
                code = err_json.get("code")
                return str(msg), (str(code) if isinstance(code, str) else None)
        except json.JSONDecodeError:
            pass
        return raw_stderr, None
    if isinstance(stdout_data, Mapping):
        msg = stdout_data.get("error") or stdout_data.get("message")
        code = stdout_data.get("code")
        if msg or code:
            return str(msg or fallback), (str(code) if isinstance(code, str) else None)
    return fallback, None


def run_wrapped_main(
    command_prefix: str,
    legacy_main: Callable[[list[str]], int],
    argv: list[str] | None = None,
    *,
    command_resolver: Callable[[list[str]], str] | None = None,
    error_classifier: Callable[[int, str, Any, str | None], dict[str, Any]] | None = None,
    hints_extractor: Callable[[int, Any, list[str]], tuple[list[str], list[str]]] | None = None,
    extra_secrets: tuple[str, ...] = (),
    default_envelope: bool = False,
) -> int | None:
    """If --envelope is active, run legacy_main inside captured streams and emit a 7-key envelope.

    Returns None when --envelope is not requested so the caller continues its normal path untouched.
    """
    use_envelope, exit_mode, clean_argv = parse_contract_flags(argv, default_envelope=default_envelope)
    if not use_envelope:
        return None

    command_id = command_resolver(clean_argv) if command_resolver else command_prefix
    if exit_mode not in EXIT_CODE_MODES:
        envelope = build_error_envelope(
            command_id,
            "INVALID_PARAM",
            f"Invalid --exit-codes value {exit_mode!r}; expected one of: default, sysexits.",
            extra_secrets=extra_secrets,
        )
        emit_envelope(envelope)
        return resolve_exit_code(False, "INVALID_PARAM", mode="default")

    # Preserve native --help / -h output outside JSON envelopes unless someone probes errors.
    if any(arg in ("-h", "--help") for arg in clean_argv if arg != "--") and "--" not in clean_argv[:1]:
        # Let argparse render standard help cleanly to stdout and exit 0.
        try:
            return legacy_main(clean_argv)
        except SystemExit as exc:
            return int(exc.code) if isinstance(exc.code, int) else 0

    stdout_buf = io.StringIO()
    stderr_buf = io.StringIO()
    exit_code = 0
    unhandled_exc: Exception | None = None

    with redirect_stdout(stdout_buf), redirect_stderr(stderr_buf):
        try:
            result = legacy_main(clean_argv)
            exit_code = 0 if result is None else int(result)
        except SystemExit as exc:
            if exc.code is None:
                exit_code = 0
            elif isinstance(exc.code, int):
                exit_code = exc.code
            else:
                stderr_buf.write(str(exc.code) + "\n")
                exit_code = 1
        except Exception as exc:  # pragma: no cover - defensive boundary
            unhandled_exc = exc
            exit_code = 1

    raw_stdout = stdout_buf.getvalue()
    raw_stderr = stderr_buf.getvalue()
    if raw_stderr.strip() and exit_code == 0:
        # Forward diagnostic logs strictly to stderr when the command succeeded.
        sys.stderr.write(redact(raw_stderr, extra_secrets=extra_secrets))
        if not raw_stderr.endswith("\n"):
            sys.stderr.write("\n")
        sys.stderr.flush()

    stdout_data = _parse_json_output(raw_stdout)

    if unhandled_exc is not None:
        envelope = build_error_envelope(
            command_id,
            "INTERNAL_ERROR",
            f"Unhandled {type(unhandled_exc).__name__}: {unhandled_exc}",
            extra_secrets=extra_secrets,
        )
        emit_envelope(envelope)
        return resolve_exit_code(False, "INTERNAL_ERROR", mode=exit_mode)

    if exit_code == 0:
        next_actions: list[str] = []
        operator_actions: list[str] = []
        if hints_extractor:
            next_actions, operator_actions = hints_extractor(exit_code, stdout_data, clean_argv)
        envelope = build_success_envelope(
            command_id,
            stdout_data,
            next_actions=next_actions,
            operator_actions=operator_actions,
            extra_secrets=extra_secrets,
        )
        emit_envelope(envelope)
        return 0

    message, native_code = _extract_error_message(raw_stderr, stdout_data, f"Command exited with status {exit_code}.")
    classified: dict[str, Any] = {}
    if error_classifier:
        classified = error_classifier(exit_code, message, stdout_data, native_code)
    else:
        classified = {"code": "INVALID_PARAM" if exit_mode == "sysexits" and exit_code == 2 else "REFUSED"}

    code = classified.get("code") or ("INVALID_PARAM" if exit_code == 2 else "REFUSED")
    next_actions = list(classified.get("next_actions") or ())
    operator_actions = list(classified.get("operator_actions") or ())
    if hints_extractor:
        extra_next, extra_op = hints_extractor(exit_code, stdout_data, clean_argv)
        next_actions.extend(extra_next)
        operator_actions.extend(extra_op)

    envelope = build_error_envelope(
        command_id,
        code,
        classified.get("message") or message,
        recoverable=classified.get("recoverable"),
        recovery_action=classified.get("recovery_action"),
        replay_safe=classified.get("replay_safe"),
        outcome_unknown=bool(classified.get("outcome_unknown", False)),
        details=classified.get("details"),
        data=stdout_data,
        next_actions=next_actions,
        operator_actions=operator_actions,
        extra_secrets=extra_secrets,
    )
    emit_envelope(envelope)
    return resolve_exit_code(False, code, mode=exit_mode)
