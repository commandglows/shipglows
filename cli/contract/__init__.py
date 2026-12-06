"""Unified agent-first CLI contract primitives for ShipGlows core CLIs."""

from __future__ import annotations

from .envelope import (
    ENVELOPE_KEYS,
    SCHEMA_VERSION,
    build_error_envelope,
    build_success_envelope,
    emit_envelope,
    format_shell_action,
    sanitize_hints,
    validate_envelope,
)
from .error_codes import (
    ERROR_CODES,
    ErrorSpec,
    export_error_codes,
    lookup_error_spec,
    resolve_exit_code,
)
from .redaction import (
    MAX_REDACTION_DEPTH,
    PrivatePathError,
    atomic_write_private_json,
    ensure_storable_json,
    protect_private_path,
    redact,
    redact_text,
)

__all__ = [
    "ENVELOPE_KEYS",
    "ERROR_CODES",
    "ErrorSpec",
    "MAX_REDACTION_DEPTH",
    "PrivatePathError",
    "SCHEMA_VERSION",
    "atomic_write_private_json",
    "build_error_envelope",
    "build_success_envelope",
    "emit_envelope",
    "ensure_storable_json",
    "export_error_codes",
    "format_shell_action",
    "lookup_error_spec",
    "protect_private_path",
    "redact",
    "redact_text",
    "resolve_exit_code",
    "sanitize_hints",
    "validate_envelope",
]
