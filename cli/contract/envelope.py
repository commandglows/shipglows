"""Seven-key JSON envelope builder, dual-audience hints, validation, and stdout/stderr emitter."""

from __future__ import annotations

import json
import shlex
import sys
from collections.abc import Mapping, Sequence
from typing import Any, TextIO

from .error_codes import DETERMINISTIC_ERROR_CODES, lookup_error_spec
from .redaction import redact

SCHEMA_VERSION = "1.0"
ENVELOPE_KEYS = ("ok", "schema_version", "command", "data", "pagination", "error", "hints")


def format_shell_action(argv: Sequence[str]) -> str:
    """Safely shell-quote argv tokens so user values never break suggested next_actions."""
    return " ".join(shlex.quote(str(part)) for part in argv if str(part) != "")


def _clean_hint_list(values: Sequence[str] | None) -> list[str]:
    if not values:
        return []
    seen: set[str] = set()
    cleaned: list[str] = []
    for raw in values:
        if not isinstance(raw, str):
            continue
        text = " ".join(raw.split())
        if not text or text in seen:
            continue
        seen.add(text)
        cleaned.append(text)
    return cleaned


def sanitize_hints(
    next_actions: Sequence[str] | None = None,
    operator_actions: Sequence[str] | None = None,
    *,
    forbidden_next_fragments: Sequence[str] = (),
    extra_secrets: tuple[str, ...] = (),
) -> dict[str, list[str]]:
    """Separate agent-executable next_actions from human-only operator_actions and filter forbidden commands."""
    raw_next = _clean_hint_list(next_actions)
    normalized_forbidden = [
        " ".join(fragment.lower().split())
        for fragment in forbidden_next_fragments
        if isinstance(fragment, str) and fragment.strip()
    ]
    if normalized_forbidden:
        filtered_next = []
        for item in raw_next:
            norm_item = " ".join(item.lower().split())
            if any(frag in norm_item for frag in normalized_forbidden):
                continue
            filtered_next.append(item)
        raw_next = filtered_next

    raw_operator = _clean_hint_list(operator_actions)
    return {
        "next_actions": redact(raw_next, extra_secrets=extra_secrets),
        "operator_actions": redact(raw_operator, extra_secrets=extra_secrets),
    }


def build_success_envelope(
    command: str,
    data: Any,
    *,
    pagination: dict[str, Any] | None = None,
    next_actions: Sequence[str] | None = None,
    operator_actions: Sequence[str] | None = None,
    forbidden_next_fragments: Sequence[str] = (),
    extra_secrets: tuple[str, ...] = (),
) -> dict[str, Any]:
    """Construct a redacted 7-key success envelope."""
    return {
        "ok": True,
        "schema_version": SCHEMA_VERSION,
        "command": str(command),
        "data": redact(data, extra_secrets=extra_secrets),
        "pagination": redact(pagination, extra_secrets=extra_secrets) if pagination is not None else None,
        "error": None,
        "hints": sanitize_hints(
            next_actions,
            operator_actions,
            forbidden_next_fragments=forbidden_next_fragments,
            extra_secrets=extra_secrets,
        ),
    }


def build_error_envelope(
    command: str,
    code: str,
    message: str | None = None,
    *,
    recoverable: bool | None = None,
    recovery_action: str | None = None,
    replay_safe: bool | None = None,
    outcome_unknown: bool = False,
    details: Mapping[str, Any] | None = None,
    data: Any = None,
    next_actions: Sequence[str] | None = None,
    operator_actions: Sequence[str] | None = None,
    forbidden_next_fragments: Sequence[str] = (),
    extra_secrets: tuple[str, ...] = (),
) -> dict[str, Any]:
    """Construct a redacted 7-key error envelope backed by ERROR_CODES."""
    spec = lookup_error_spec(code)
    effective_message = message if message is not None and str(message).strip() else spec.message
    effective_recoverable = spec.recoverable if recoverable is None else bool(recoverable)
    effective_recovery = (
        recovery_action
        if recovery_action is not None and str(recovery_action).strip()
        else spec.default_recovery_action
    )
    effective_replay_safe = spec.replay_safe if replay_safe is None else bool(replay_safe)
    # Deterministic rejections must never pretend an external side effect might have occurred.
    effective_outcome_unknown = False if code in DETERMINISTIC_ERROR_CODES else bool(outcome_unknown)

    merged_details: dict[str, Any] = dict(details) if details else {}
    merged_details["replay_safe"] = effective_replay_safe
    merged_details["outcome_unknown"] = effective_outcome_unknown

    op_hints = list(operator_actions) if operator_actions else []
    if spec.operator_action and spec.operator_action not in op_hints:
        op_hints.append(spec.operator_action)

    return {
        "ok": False,
        "schema_version": SCHEMA_VERSION,
        "command": str(command),
        "data": redact(data, extra_secrets=extra_secrets) if data is not None else None,
        "pagination": None,
        "error": {
            "code": spec.code,
            "message": redact(str(effective_message), extra_secrets=extra_secrets),
            "recoverable": effective_recoverable,
            "recovery_action": redact(str(effective_recovery), extra_secrets=extra_secrets),
            "details": redact(merged_details, extra_secrets=extra_secrets),
        },
        "hints": sanitize_hints(
            next_actions,
            op_hints,
            forbidden_next_fragments=forbidden_next_fragments,
            extra_secrets=extra_secrets,
        ),
    }


def validate_envelope(payload: Any) -> list[str]:
    """Validate structural invariants of a 7-key ShipGlows envelope; return violations."""
    errors: list[str] = []
    if not isinstance(payload, Mapping):
        return ["envelope must be a JSON object"]
    if tuple(payload.keys()) != ENVELOPE_KEYS and set(payload.keys()) != set(ENVELOPE_KEYS):
        missing = sorted(set(ENVELOPE_KEYS) - set(payload.keys()))
        extra = sorted(set(payload.keys()) - set(ENVELOPE_KEYS))
        if missing:
            errors.append(f"missing envelope keys: {', '.join(missing)}")
        if extra:
            errors.append(f"unexpected envelope keys: {', '.join(extra)}")
        return errors

    if not isinstance(payload["ok"], bool):
        errors.append("ok must be boolean")
    if payload["schema_version"] != SCHEMA_VERSION:
        errors.append(f"schema_version must be {SCHEMA_VERSION!r}")
    if not isinstance(payload["command"], str) or not payload["command"].strip():
        errors.append("command must be a non-empty string")
    if payload["pagination"] is not None and not isinstance(payload["pagination"], Mapping):
        errors.append("pagination must be null or an object")

    hints = payload["hints"]
    if not isinstance(hints, Mapping) or set(hints.keys()) != {"next_actions", "operator_actions"}:
        errors.append("hints must contain exactly next_actions and operator_actions")
    else:
        for field in ("next_actions", "operator_actions"):
            items = hints.get(field)
            if not isinstance(items, list) or not all(isinstance(item, str) for item in items):
                errors.append(f"hints.{field} must be a list of strings")

    error_obj = payload["error"]
    if payload["ok"] is True:
        if error_obj is not None:
            errors.append("error must be null when ok=true")
    else:
        if not isinstance(error_obj, Mapping):
            errors.append("error must be an object when ok=false")
        else:
            code = error_obj.get("code")
            if not isinstance(code, str):
                errors.append("error.code must be a string")
            else:
                try:
                    lookup_error_spec(code)
                except KeyError:
                    errors.append(f"unregistered error.code: {code!r}")
            if not isinstance(error_obj.get("message"), str) or not error_obj["message"].strip():
                errors.append("error.message must be a non-empty string")
            if not isinstance(error_obj.get("recoverable"), bool):
                errors.append("error.recoverable must be boolean")
            if not isinstance(error_obj.get("recovery_action"), str) or not error_obj["recovery_action"].strip():
                errors.append("error.recovery_action must be a non-empty string")
            details = error_obj.get("details")
            if not isinstance(details, Mapping):
                errors.append("error.details must be an object")
            else:
                if not isinstance(details.get("replay_safe"), bool):
                    errors.append("error.details.replay_safe must be boolean")
                if not isinstance(details.get("outcome_unknown"), bool):
                    errors.append("error.details.outcome_unknown must be boolean")
                if isinstance(code, str) and code in DETERMINISTIC_ERROR_CODES and details.get("outcome_unknown") is True:
                    errors.append(f"deterministic error {code} must not set outcome_unknown=true")
    return errors


def emit_envelope(
    envelope: Mapping[str, Any],
    *,
    stream: TextIO | None = None,
    stderr: TextIO | None = None,
    render_operator_hints_tty: bool = True,
) -> None:
    """Emit exactly one JSON envelope to stdout and TTY-only operator guidance to stderr."""
    out = sys.stdout if stream is None else stream
    err = sys.stderr if stderr is None else stderr
    if hasattr(out, "reconfigure"):
        try:
            out.reconfigure(encoding="utf-8")
        except (OSError, ValueError):
            pass
    if hasattr(err, "reconfigure"):
        try:
            err.reconfigure(encoding="utf-8")
        except (OSError, ValueError):
            pass

    serialized = json.dumps(envelope, ensure_ascii=False, allow_nan=False)
    out.write(serialized + "\n")
    out.flush()

    if render_operator_hints_tty and hasattr(err, "isatty") and err.isatty():
        hints = envelope.get("hints")
        if isinstance(hints, Mapping):
            operator_actions = hints.get("operator_actions") or []
            if operator_actions:
                err.write("[Operator action required]\n")
                for line in operator_actions:
                    err.write(f"  - {line}\n")
                err.flush()
