"""Portable path confinement helpers blocking traversal, Windows device names, and NTFS ADS."""

from __future__ import annotations

import os
import stat
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Iterable

WINDOWS_RESERVED_DEVICE_NAMES: frozenset[str] = frozenset({
    "con",
    "prn",
    "aux",
    "nul",
    "conin$",
    "conout$",
    *(f"com{i}" for i in range(0, 10)),
    *(f"lpt{i}" for i in range(0, 10)),
})


def is_reparse_or_symlink(path: Path) -> bool:
    """Return True if path is a POSIX symlink, Windows NTFS junction, or other reparse point."""
    try:
        if path.is_symlink():
            return True
        if hasattr(path, "is_junction") and path.is_junction():
            return True
        if os.name == "nt":
            st = os.lstat(path)
            reparse_flag = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)
            return bool(getattr(st, "st_file_attributes", 0) & reparse_flag)
    except OSError:
        return False
    return False


def has_reparse_component(root: Path, relative_posix: str) -> bool:
    """Walk from resolved root downward and return True if any existing component is a symlink/junction."""
    current = root.resolve()
    for part in relative_posix.replace("\\", "/").split("/"):
        if not part or part in (".", ".."):
            continue
        current = current / part
        if is_reparse_or_symlink(current):
            return True
    return False


def check_portable_path_segments(raw_path: str) -> str | None:
    """Return an error message if raw_path contains non-portable or dangerous Windows segments."""
    if not isinstance(raw_path, str):
        return "File path must be a string."
    if not raw_path.strip() or "\x00" in raw_path:
        return "Empty path or NUL byte is not allowed."
    for ch in raw_path:
        code = ord(ch)
        if code < 0x20 or code == 0x7F:
            return "Control characters are not allowed in path."

    normalized = raw_path.replace("\\", "/")
    for segment in normalized.split("/"):
        if not segment:
            continue
        if ":" in segment:
            return f"NTFS Alternate Data Stream or colon is not allowed: {raw_path}"
        if segment in (".", ".."):
            continue
        if segment.endswith((".", " ")):
            return f"Trailing dot or space in path segment is not allowed: {raw_path}"
        stem = segment.rstrip(". ").split(".", 1)[0].lower()
        if stem in WINDOWS_RESERVED_DEVICE_NAMES:
            return f"Windows reserved device name is not allowed: {raw_path}"
    return None


def resolve_confined_path(root: Path, raw_path: str, *, allow_root: bool = False) -> Path:
    """Resolve a relative path strictly inside root, blocking traversal, device names, and ADS."""
    if not isinstance(raw_path, str):
        raise ValueError("File path must be a string.")
    raw = raw_path.strip()
    if not raw or "\x00" in raw_path:
        raise ValueError("Empty path or NUL byte is not allowed.")
    if (
        raw.startswith(("/", "\\"))
        or Path(raw).is_absolute()
        or PurePosixPath(raw).is_absolute()
        or PureWindowsPath(raw).is_absolute()
        or bool(PureWindowsPath(raw).drive)
    ):
        raise ValueError(f"Absolute or drive-qualified path is not allowed: {raw_path}")

    segment_err = check_portable_path_segments(raw_path)
    if segment_err is not None:
        raise ValueError(segment_err)

    root_resolved = root.resolve()
    rel_candidate = PurePosixPath(raw.replace("\\", "/"))
    resolved = (root_resolved / rel_candidate).resolve(strict=False)

    if not resolved.is_relative_to(root_resolved) or (not allow_root and resolved == root_resolved):
        raise ValueError(f"Path escapes project root: {raw_path}")
    return resolved


class Roots:
    """Multi-root confinement boundary inspired by MCP filesystem roots."""

    def __init__(self, roots: Iterable[Path]) -> None:
        resolved = [Path(p).resolve() for p in roots]
        if not resolved:
            raise ValueError("Roots requires at least one root directory.")
        self._roots: tuple[Path, ...] = tuple(resolved)

    @property
    def roots(self) -> tuple[Path, ...]:
        return self._roots

    def contains(self, candidate: Path) -> bool:
        resolved = candidate.resolve(strict=False)
        return any(resolved.is_relative_to(root) for root in self._roots)

    def resolve(self, raw_path: str, *, root_index: int = 0, allow_root: bool = False) -> Path:
        if not isinstance(raw_path, str):
            raise ValueError("File path must be a string.")
        if root_index < 0 or root_index >= len(self._roots):
            raise ValueError(f"Invalid root_index: {root_index}")
        raw = raw_path.strip()
        if not raw or "\x00" in raw_path:
            raise ValueError("Empty path or NUL byte is not allowed.")
        if any(ord(ch) < 0x20 or ord(ch) == 0x7F for ch in raw_path):
            raise ValueError("Control characters are not allowed in path.")
        win_path = PureWindowsPath(raw)
        if win_path.drive and not win_path.is_absolute():
            raise ValueError(f"Drive-relative Windows path is not allowed: {raw_path}")
        target_root = self._roots[root_index]
        # Absolute paths are allowed only when explicitly inside one of the configured roots
        # and still free of ADS / reserved device names / control chars.
        if Path(raw).is_absolute() or win_path.is_absolute():
            abs_raw = raw_path.lstrip()
            win_abs = PureWindowsPath(abs_raw)
            if win_abs.drive or "\\" in abs_raw:
                tail_parts = win_abs.parts[1:]
            else:
                tail_parts = PurePosixPath(abs_raw).parts[1:]
            if tail_parts:
                segment_err = check_portable_path_segments("/".join(tail_parts))
                if segment_err is not None:
                    raise ValueError(segment_err)
            candidate = Path(raw)
            if not self.contains(candidate):
                raise ValueError(f"Absolute path escapes configured roots: {raw_path}")
            matched_root = next(r for r in self._roots if candidate.resolve(strict=False).is_relative_to(r))
            rel = candidate.resolve(strict=False).relative_to(matched_root).as_posix()
            if rel in ("", "."):
                if allow_root:
                    return matched_root
                raise ValueError(f"Path resolves to root directory: {raw_path}")
            return resolve_confined_path(matched_root, rel, allow_root=allow_root)
        return resolve_confined_path(target_root, raw_path, allow_root=allow_root)
