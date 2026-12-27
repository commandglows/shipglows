"""Centralized secret redaction, JSON input validation, and private-path ACL hygiene."""

from __future__ import annotations

import json
import math
import os
import re
import subprocess
import sys
import tempfile
from collections.abc import Mapping
from pathlib import Path
from typing import Any
from urllib.parse import parse_qsl, unquote, urlencode, urlsplit, urlunsplit

from .path_confinement import is_reparse_or_symlink

REDACTED = "[REDACTED]"
MAX_REDACTION_DEPTH = 64
MAX_INPUT_DEPTH = 200

_NON_CREDENTIAL_TYPES = (bool, int, float, type(None))
_PUBLIC_METADATA_KEYS = frozenset({
    "private_fields",
    "schema_version",
    "error_codes",
    "max_tokens",
    "token_expires_in",
    "estimated_tokens",
    "token_count",
    "tokens",
})

_SENSITIVE_KEY_EXACT = frozenset({
    "api_key",
    "api-key",
    "apikey",
    "authorization",
    "cookie",
    "credential",
    "credentials",
    "password",
    "passwd",
    "private",
    "private_key",
    "secret",
    "session",
    "session_id",
    "stoken",
    "token",
})

_SENSITIVE_KEY_PART_RE = re.compile(
    r"(?:^|[_-]|(?<=[a-z])(?=[A-Z]))"
    r"(?:api[_-]?key|apikey|authorization|cookie|credential|password|passwd|private[_-]?key|secret|session(?:[_-]?id)?|stoken|token)"
    r"(?:$|[_-]|(?=[A-Z]))",
    re.IGNORECASE,
)

_CREDENTIAL_URI_SCHEMES = frozenset({
    "http",
    "https",
    "ws",
    "wss",
    "ftp",
    "ftps",
    "sftp",
    "postgres",
    "postgresql",
    "mysql",
    "mariadb",
    "mongodb",
    "mongodb+srv",
    "redis",
    "rediss",
    "amqp",
    "amqps",
    "libsql",
    "mssql",
    "sqlserver",
    "ldap",
    "ldaps",
    "smtp",
    "smtps",
    "imap",
    "imaps",
})

_CREDENTIAL_VALUE_RE = re.compile(
    r"^(?:(?:Bearer|Basic|Token|Digest)\s+\S+"
    r"|-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----[\s\S]*"
    r"|gh[pousr]_[A-Za-z0-9]{16,}"
    r"|github_pat_[A-Za-z0-9_]{16,}"
    r"|sk-[A-Za-z0-9_-]{16,}"
    r"|(?:sk|rk)_(?:live|test)_[A-Za-z0-9_]{10,}"
    r"|AIza[A-Za-z0-9_-]{16,}"
    r"|opr_live_[A-Za-z0-9_-]{8,}"
    r"|sg_(?:live|test|hook|pat|sec)_[A-Za-z0-9_-]{16,}"
    r"|whsec_[A-Za-z0-9]{16,}"
    r"|(?-i:AKIA[0-9A-Z]{16})"
    r"|sbp_[a-f0-9]{30,}"
    r"|(?-i:re_(?=[A-Za-z0-9_]{0,40}[0-9A-Z])[A-Za-z0-9_]{20,})"
    r"|xox[baprs]-\S+)$",
    re.IGNORECASE,
)

_URI_RE = re.compile(
    r"\b(?:https?|wss?|ftps?|sftp|postgres(?:ql)?|mysql|mariadb|mongodb(?:\+srv)?|"
    r"rediss?|amqps?|libsql|mssql|sqlserver|ldaps?|smtps?|imaps?)://[^\s<>\"']+",
    re.IGNORECASE,
)
_TEXT_VALUE_TERMINATORS = r"\s,;，。、；：（）「」『』【】《》！？…—"
_ASCII_KEY_BOUNDARY = r"(?:(?<![A-Za-z0-9])|(?-i:(?<=[a-z])(?=[A-Z])))"
_QUOTED_OR_ATOM = rf'(?:"[^"\r\n]*"|\'[^\'\r\n]*\'|[^{_TEXT_VALUE_TERMINATORS}]+)'

_TEXT_PATTERNS = (
    (
        re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----[\s\S]*?(?:-----END [A-Z0-9 ]*PRIVATE KEY-----|$)"),
        REDACTED,
    ),
    (
        re.compile(
            rf"{_ASCII_KEY_BOUNDARY}(?P<prefix>(?:[A-Za-z0-9_-]*[_-])?cookie(?P<quote>[\"']?)\s*[:=]\s*)"
            rf"(?P<value>[^{_TEXT_VALUE_TERMINATORS}]+(?:\s*[;,]\s*[^{_TEXT_VALUE_TERMINATORS}]+)*)",
            re.IGNORECASE,
        ),
        r"\g<prefix>" + REDACTED,
    ),
    (
        re.compile(
            rf"{_ASCII_KEY_BOUNDARY}(?P<prefix>(?:[A-Za-z0-9_-]*[_-])?authorization(?P<quote>[\"']?)\s*[:=]\s*"
            rf"(?:(?:bearer|basic|digest|token)\s+)?)"
            rf"(?P<value>{_QUOTED_OR_ATOM})",
            re.IGNORECASE,
        ),
        r"\g<prefix>" + REDACTED,
    ),
    (
        re.compile(
            rf"{_ASCII_KEY_BOUNDARY}(?P<prefix>(?:[A-Za-z0-9_-]*[_-])?"
            rf"(?:api[_-]?key|apikey|credential|password|passwd|private[_-]?key|secret|session(?:[_-]?id)?|stoken|token)"
            rf"(?:\s*[:=]\s*|\s+(?=[\"'])))"
            rf"(?P<value>{_QUOTED_OR_ATOM})",
            re.IGNORECASE,
        ),
        r"\g<prefix>" + REDACTED,
    ),
    (
        re.compile(
            rf"{_ASCII_KEY_BOUNDARY}(?P<prefix>bearer\s+)(?P<value>[^{_TEXT_VALUE_TERMINATORS}]+)",
            re.IGNORECASE,
        ),
        r"\g<prefix>" + REDACTED,
    ),
    (
        re.compile(
            r"\b(?:"
            r"gh[pousr]_[A-Za-z0-9]{16,}"
            r"|github_pat_[A-Za-z0-9_]{16,}"
            r"|sk-[A-Za-z0-9_-]{16,}"
            r"|(?:sk|rk)_(?:live|test)_[A-Za-z0-9_]{10,}"
            r"|AIza[A-Za-z0-9_-]{16,}"
            r"|opr_live_[A-Za-z0-9_-]{8,}"
            r"|sg_(?:live|test|hook|pat|sec)_[A-Za-z0-9_-]{16,}"
            r"|whsec_[A-Za-z0-9]{16,}"
            r"|AKIA[0-9A-Z]{16}"
            r"|sbp_[a-f0-9]{30,}"
            r"|re_(?=[A-Za-z0-9_]{0,40}[0-9A-Z])[A-Za-z0-9_]{20,}"
            r"|xox[baprs]-[A-Za-z0-9-]+"
            r")"
        ),
        REDACTED,
    ),
)

_WINDOWS_SID_CACHE: str | None = None


class PrivatePathError(RuntimeError):
    """Raised when a private file or directory cannot be secured safely."""


def _is_sensitive_key(key: str) -> bool:
    if not key:
        return False
    lowered = key.lower()
    if lowered in _PUBLIC_METADATA_KEYS:
        return False
    if lowered in _SENSITIVE_KEY_EXACT:
        return True
    return bool(_SENSITIVE_KEY_PART_RE.search(key))


def _contains_credential(component: str) -> bool:
    decoded = unquote(component)
    return any(pattern.search(decoded) for pattern, _ in _TEXT_PATTERNS)


def redact_url(value: str) -> str:
    """Mask URI userinfo and sensitive query/path/fragment tokens while keeping safe structure."""
    try:
        parts = urlsplit(value)
    except ValueError:
        return REDACTED
    if parts.scheme.lower() not in _CREDENTIAL_URI_SCHEMES:
        return value
    netloc = parts.netloc
    if parts.username is not None or parts.password is not None:
        host = parts.hostname or "redacted.invalid"
        if ":" in host and not host.startswith("["):
            host = f"[{host}]"
        try:
            port = parts.port
        except ValueError:
            return REDACTED
        if port:
            host = f"{host}:{port}"
        netloc = host

    query = []
    for query_key, query_value in parse_qsl(parts.query, keep_blank_values=True):
        is_secret = _is_sensitive_key(unquote(query_key)) or _contains_credential(query_value)
        query.append((query_key, REDACTED if is_secret else query_value))

    path = REDACTED if _contains_credential(parts.path) else parts.path
    fragment = (
        REDACTED
        if _is_sensitive_key(unquote(parts.fragment)) or _contains_credential(parts.fragment)
        else parts.fragment
    )
    return urlunsplit((parts.scheme, netloc, path, urlencode(query, safe="[]"), fragment))


def redact_text(value: str, *, extra_secrets: tuple[str, ...] = ()) -> str:
    """Mask inline credentials in text while preserving surrounding diagnostic context."""
    result = value
    for secret in extra_secrets:
        if secret:
            result = result.replace(secret, REDACTED)

    redacted_urls: list[str] = []

    def hold_url(match: re.Match[str]) -> str:
        marker = f"\x00SGURL{len(redacted_urls)}\x00"
        redacted_urls.append(redact_url(match.group(0)))
        return marker

    result = _URI_RE.sub(hold_url, result)
    for pattern, replacement in _TEXT_PATTERNS:
        result = pattern.sub(replacement, result)
    for index, safe_url in enumerate(redacted_urls):
        result = result.replace(f"\x00SGURL{index}\x00", safe_url)
    return result


def redact(
    value: Any,
    key: str = "",
    *,
    depth: int = 0,
    extra_secrets: tuple[str, ...] = (),
) -> Any:
    """Recursively redact secrets across dicts, lists, and strings with bounded recursion."""
    if isinstance(value, _NON_CREDENTIAL_TYPES):
        return value
    if depth > MAX_REDACTION_DEPTH:
        return REDACTED
    if key and _is_sensitive_key(key):
        return REDACTED
    if isinstance(value, Mapping):
        return {
            str(item_key): redact(
                item_value,
                str(item_key),
                depth=depth + 1,
                extra_secrets=extra_secrets,
            )
            for item_key, item_value in value.items()
        }
    if isinstance(value, (list, tuple)):
        return [
            redact(item, depth=depth + 1, extra_secrets=extra_secrets)
            for item in value
        ]
    if isinstance(value, str):
        if extra_secrets:
            for secret in extra_secrets:
                if secret and value == secret:
                    return REDACTED
        if _CREDENTIAL_VALUE_RE.fullmatch(value.strip()):
            return REDACTED
        return redact_text(value, extra_secrets=extra_secrets)
    return value


def ensure_storable_json(
    value: Any,
    path: str = "input",
    depth: int = 0,
    *,
    max_depth: int = MAX_INPUT_DEPTH,
) -> None:
    """Validate that a Python structure is strict, finite, UTF-8 safe JSON."""
    if depth > max_depth:
        raise ValueError(f"{path} exceeds maximum nesting depth ({max_depth})")
    if isinstance(value, float) and not math.isfinite(value):
        raise ValueError(f"{path} must not contain NaN or Infinity")
    if isinstance(value, str):
        if "\x00" in value:
            raise ValueError(f"{path} must not contain NUL bytes")
        for char in value:
            if 0xD800 <= ord(char) <= 0xDFFF:
                raise ValueError(f"{path} contains an unpaired UTF-16 surrogate (U+{ord(char):04X})")
        return
    if isinstance(value, Mapping):
        for key, item in value.items():
            if not isinstance(key, str):
                raise ValueError(f"{path} object keys must be strings, got {type(key).__name__}")
            item_path = f"{path}.{key}"
            ensure_storable_json(key, item_path, depth + 1, max_depth=max_depth)
            ensure_storable_json(item, item_path, depth + 1, max_depth=max_depth)
        return
    if isinstance(value, (list, tuple)):
        for index, item in enumerate(value):
            ensure_storable_json(item, f"{path}[{index}]", depth + 1, max_depth=max_depth)
        return
    if isinstance(value, bool) or value is None:
        return
    if isinstance(value, int):
        limit = sys.get_int_max_str_digits() if hasattr(sys, "get_int_max_str_digits") else 0
        if limit:
            try:
                str(value)
            except ValueError:
                raise ValueError(f"{path} integer exceeds {limit} decimal digits") from None
        return
    raise ValueError(f"{path} has unsupported JSON type {type(value).__name__}")


def _current_windows_sid() -> str:
    global _WINDOWS_SID_CACHE
    if _WINDOWS_SID_CACHE:
        return _WINDOWS_SID_CACHE
    identity = subprocess.run(
        [
            "powershell.exe",
            "-NoProfile",
            "-NonInteractive",
            "-Command",
            "[Security.Principal.WindowsIdentity]::GetCurrent().User.Value",
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
        timeout=15,
    )
    sid = identity.stdout.strip()
    if identity.returncode != 0 or not re.fullmatch(r"S-\d(?:-\d+)+", sid):
        raise PrivatePathError("could not resolve current Windows user SID")
    _WINDOWS_SID_CACHE = sid
    return sid


def protect_private_path(path: Path, *, is_dir: bool = False) -> None:
    """Restrict a private file or directory to the current user across POSIX and Windows."""
    if is_reparse_or_symlink(path):
        raise PrivatePathError(f"symbolic links are refused for private path: {path}")
    if os.name == "nt":
        sid = _current_windows_sid()
        grant = f"*{sid}:(OI)(CI)(F)" if is_dir else f"*{sid}:(F)"
        result = subprocess.run(
            ["icacls.exe", str(path), "/inheritance:r", "/grant:r", grant, "/c"],
            capture_output=True,
            check=False,
            timeout=15,
        )
        if result.returncode != 0:
            raise PrivatePathError("Windows private-path permissions could not be secured")
    else:
        os.chmod(path, 0o700 if is_dir else 0o600)


def ensure_private_dir(path: Path) -> Path:
    """Create a user-only private directory without following symlinks or junctions."""
    if is_reparse_or_symlink(path):
        raise PrivatePathError(f"symbolic links are refused for private directory: {path}")
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    protect_private_path(path, is_dir=True)
    return path


def atomic_write_private_json(path: Path, payload: Any) -> None:
    """Atomically write strict JSON to a private path with user-only permissions."""
    ensure_storable_json(payload, path="payload")
    if is_reparse_or_symlink(path.parent):
        raise PrivatePathError(f"symbolic links are refused for private directory: {path.parent}")
    ensure_private_dir(path.parent)
    if is_reparse_or_symlink(path):
        raise PrivatePathError(f"symbolic links are refused for private file: {path}")
    descriptor, temp_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent, text=True)
    temp_path = Path(temp_name)
    handed_off = False
    try:
        if os.name != "nt":
            os.chmod(temp_path, 0o600)
        handed_off = True
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as handle:
            json.dump(payload, handle, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        if os.name == "nt":
            protect_private_path(temp_path, is_dir=False)
        if is_reparse_or_symlink(path):
            raise PrivatePathError(f"symbolic links are refused for private file: {path}")
        os.replace(temp_path, path)
        protect_private_path(path, is_dir=False)
    finally:
        if not handed_off:
            os.close(descriptor)
        if temp_path.exists():
            temp_path.unlink()
