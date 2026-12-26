#!/usr/bin/env python3
"""Coordinate ShipGlows blitz conversations inside one captured Git root."""

from __future__ import annotations

import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
from typing import Iterator

SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,79}$")
CLAIM_KEY_RE = re.compile(r"^[0-9a-f]{24}$")
TS_UTC_FMT = "%Y-%m-%dT%H:%M:%SZ"
TS_COMPACT_FMT = "%Y%m%dT%H%M%SZ"
HANDOFF_STATUSES = ("applied_unverified", "skipped", "audit_only")
REVIEW_STATUSES = ("pass", "pass_with_risks", "changes_requested", "skipped", "not_applicable")
EXCLUDE_ENTRY = "/.shipglows-blitz/"
EXCLUDE_COMMENT = "# ShipGlows local blitz/auto coordination"

# Keep aligned with tools/chantier_decision_log.py SECRET_RE so credentials never enter claims or handoffs.
SECRET_RE = re.compile(
    r"(?:"
    r"\b(?:(?:sk_live_|sk_test_)[A-Za-z0-9_]{10,}|ghp_[A-Za-z0-9]{20,}|gho_[A-Za-z0-9]{20,}|"
    r"github_pat_[A-Za-z0-9_]{20,}|AKIA[0-9A-Z]{16}|xox[baprs]-[0-9A-Za-z-]{10,}|"
    r"AIza[0-9A-Za-z_-]{30,})\b"
    r"|-----BEGIN [A-Z ]*PRIVATE KEY-----"
    r"|\b(?:password|passwd|api[_-]?key|secret|bearer|token)\s*[:=]\s*['\"]?[A-Za-z0-9_./+=-]{8,}"
    r"|https?://[^:@/\s]+:[^@/\s]+@[^\s]+"
    r")",
    re.IGNORECASE,
)


class ClaimError(RuntimeError):
    """A safe, operator-readable claim failure."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


def _now_utc() -> datetime:
    return datetime.now(timezone.utc)


def _format_ts(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime(TS_UTC_FMT)


def _parse_ts(value: object) -> datetime:
    if not isinstance(value, str):
        raise ClaimError("invalid_claim", f"invalid timestamp type: {type(value).__name__}")
    try:
        parsed = datetime.strptime(value, TS_UTC_FMT)
    except ValueError as exc:
        raise ClaimError("invalid_claim", f"invalid timestamp: {value}") from exc
    return parsed.replace(tzinfo=timezone.utc)


def _validate_text(
    name: str,
    value: str,
    *,
    error_code: str = "invalid_text",
    max_len: int = 240,
    allow_empty: bool = False,
) -> str:
    if not allow_empty and not value.strip():
        raise ClaimError(error_code, f"{name} must be a non-empty single-line string")
    if len(value) > max_len:
        raise ClaimError(error_code, f"{name} exceeds maximum length of {max_len} characters")
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in value):
        raise ClaimError("control_char", f"{name} cannot contain tabs, newlines, or control characters")
    if SECRET_RE.search(value):
        raise ClaimError("secret_detected", f"{name} appears to contain a secret or credential")
    return value


def _validate_claim_key(key: str) -> None:
    if CLAIM_KEY_RE.fullmatch(key) is None:
        raise ClaimError("invalid_claim_key", "claim key must be exactly 24 lowercase hexadecimal characters")


def _validate_run_id(run_id: str) -> None:
    if SLUG_RE.fullmatch(run_id) is None:
        raise ClaimError("invalid_run_id", f"run-id must match {SLUG_RE.pattern}")


def _inside(root: Path, path: Path) -> bool:
    try:
        path.relative_to(root)
    except ValueError:
        return False
    return True


def _run_git(root: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(root), *args],
        check=False,
        capture_output=True,
        text=True,
    )


def resolve_git_root(start: str | Path) -> Path:
    start_path = Path(start).resolve(strict=True)
    result = _run_git(start_path, "rev-parse", "--show-toplevel")
    if result.returncode != 0 or not result.stdout.strip():
        raise ClaimError("unresolved_git_root", "the supplied path is not inside a Git worktree")
    return Path(result.stdout.strip()).resolve(strict=True)


def _resolve_scoped_path(root: Path, value: str, *, must_exist: bool) -> tuple[str, Path]:
    candidate = Path(value)
    if candidate.is_absolute():
        raise ClaimError("path_escape", f"absolute path is outside claim syntax: {value}")
    resolved = (root / candidate).resolve(strict=must_exist)
    if not _inside(root, resolved):
        raise ClaimError("path_escape", f"path resolves outside captured root: {value}")
    relative = resolved.relative_to(root).as_posix() or "."
    return relative, resolved


def _claim_key(work_item: str, slice_id: str) -> str:
    return hashlib.sha256(f"{work_item}\0{slice_id}".encode("utf-8")).hexdigest()[:24]


def _validate_component_tree(root: Path, storage: Path) -> None:
    current = root
    for part in storage.relative_to(root).parts:
        current = current / part
        if current.is_symlink():
            raise ClaimError("unsafe_claim_storage", f"claim storage component is a symlink: {current}")


def _is_blitz_ignored(root: Path) -> bool:
    return _run_git(root, "check-ignore", "-q", ".shipglows-blitz/claims/probe").returncode == 0


def _ensure_local_exclude(root: Path) -> None:
    if _is_blitz_ignored(root):
        return
    git_dir_res = _run_git(root, "rev-parse", "--git-dir")
    exclude_res = _run_git(root, "rev-parse", "--git-path", "info/exclude")
    if git_dir_res.returncode != 0 or not git_dir_res.stdout.strip():
        raise ClaimError("claim_storage_not_ignored", "cannot resolve repository git-dir to ignore .shipglows-blitz")
    if exclude_res.returncode != 0 or not exclude_res.stdout.strip():
        raise ClaimError("claim_storage_not_ignored", "cannot resolve git info/exclude path")

    git_dir_raw = Path(git_dir_res.stdout.strip())
    git_dir = git_dir_raw if git_dir_raw.is_absolute() else (root / git_dir_raw)
    if not git_dir.is_dir():
        raise ClaimError("claim_storage_not_ignored", "resolved git-dir does not exist")
    git_dir_resolved = git_dir.resolve(strict=True)

    exclude_raw = Path(exclude_res.stdout.strip())
    exclude_path = exclude_raw if exclude_raw.is_absolute() else (root / exclude_raw)
    exclude_resolved = exclude_path.resolve(strict=False)
    if not _inside(git_dir_resolved, exclude_resolved):
        raise ClaimError("claim_storage_not_ignored", "info/exclude resolves outside repository git-dir")

    current = git_dir_resolved
    for part in exclude_resolved.relative_to(git_dir_resolved).parts:
        current = current / part
        if current.is_symlink():
            raise ClaimError("unsafe_claim_storage", f"info/exclude component is a symlink: {current}")

    try:
        exclude_resolved.parent.mkdir(parents=True, exist_ok=True)
        existing = exclude_resolved.read_text(encoding="utf-8") if exclude_resolved.exists() else ""
        lines = {line.strip() for line in existing.splitlines()}
        if EXCLUDE_ENTRY not in lines:
            prefix = "" if (not existing or existing.endswith("\n")) else "\n"
            addition = f"{prefix}{EXCLUDE_COMMENT}\n{EXCLUDE_ENTRY}\n"
            _atomic_write_text(exclude_resolved, existing + addition)
    except OSError as exc:
        raise ClaimError("claim_storage_not_ignored", f"cannot update git info/exclude: {exc}") from exc

    if not _is_blitz_ignored(root):
        raise ClaimError("claim_storage_not_ignored", ".shipglows-blitz must be ignored by this repository")


def _atomic_write_text(target: Path, content: str) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.is_symlink():
        raise ClaimError("unsafe_claim_storage", f"refusing to write symlink target: {target}")
    temporary = target.parent / f".{target.name}.{os.getpid()}.tmp"
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    descriptor = os.open(temporary, flags, 0o600)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(content)
        os.replace(temporary, target)
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise


def _atomic_write_json(target: Path, payload: dict[str, object]) -> None:
    _atomic_write_text(target, json.dumps(payload, ensure_ascii=False, sort_keys=True) + "\n")


def _ensure_storage_dir(root: Path, directory: Path) -> None:
    _validate_component_tree(root, directory)
    directory.mkdir(parents=True, exist_ok=True)
    if directory.is_symlink() or not _inside(root, directory.resolve(strict=True)):
        raise ClaimError("unsafe_claim_storage", "claim storage escaped the captured root")


def _claim_dirs(root: Path) -> tuple[Path, Path, Path, Path]:
    _ensure_local_exclude(root)
    base = root / ".shipglows-blitz" / "claims"
    _validate_component_tree(root, base)
    active = base / "active"
    completed = base / "completed"
    released = base / "released"
    for directory in (active, completed, released):
        _ensure_storage_dir(root, directory)
    return base, active, completed, released


def _handoff_dir(root: Path) -> Path:
    _ensure_local_exclude(root)
    directory = root / ".shipglows-blitz" / "handoffs"
    _ensure_storage_dir(root, directory)
    return directory


@contextmanager
def _exclusive_lock(lock_path: Path) -> Iterator[None]:
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    flags = os.O_RDWR | os.O_CREAT
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    try:
        descriptor = os.open(lock_path, flags, 0o600)
    except OSError as exc:
        raise ClaimError("unsafe_claim_storage", f"cannot safely open claim lock: {exc}") from exc
    try:
        opened = os.fstat(descriptor)
        visible = lock_path.lstat()
        if (
            not stat.S_ISREG(opened.st_mode)
            or stat.S_ISLNK(visible.st_mode)
            or (opened.st_dev, opened.st_ino) != (visible.st_dev, visible.st_ino)
        ):
            raise ClaimError("unsafe_claim_storage", "claim lock is not a stable regular file")
    except BaseException:
        os.close(descriptor)
        raise
    with os.fdopen(descriptor, "r+b") as handle:
        handle.seek(0, os.SEEK_END)
        if handle.tell() == 0:
            handle.write(b"0")
            handle.flush()
        handle.seek(0)
        if os.name == "nt":
            import msvcrt

            msvcrt.locking(handle.fileno(), msvcrt.LK_LOCK, 1)
            try:
                yield
            finally:
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl

            fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


def _read_json_object(path: Path, *, error_code: str = "invalid_claim") -> dict[str, object]:
    if path.is_symlink():
        raise ClaimError("unsafe_claim_storage", f"storage file is a symlink: {path}")
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ClaimError(error_code, f"cannot read {path.name}: {exc}") from exc
    if not isinstance(payload, dict):
        raise ClaimError(error_code, f"JSON payload is not an object: {path.name}")
    return payload


def _read_claim(path: Path) -> dict[str, object]:
    return _read_json_object(path, error_code="invalid_claim")


def _paths_overlap(left: str, right: str) -> bool:
    left_parts = Path(left).parts
    right_parts = Path(right).parts
    length = min(len(left_parts), len(right_parts))
    return left_parts[:length] == right_parts[:length]


def _archive_destination(released_dir: Path, key: str, now: datetime) -> Path:
    stamp = now.strftime(TS_COMPACT_FMT)
    candidate = released_dir / f"{key}-{stamp}.json"
    counter = 1
    while candidate.exists() or candidate.is_symlink():
        candidate = released_dir / f"{key}-{stamp}-{counter}.json"
        counter += 1
    return candidate


def _check_active_overlap(active_dir: Path, owned_paths: list[str]) -> None:
    for existing_path in sorted(active_dir.glob("*.json")):
        existing = _read_claim(existing_path)
        existing_owned = existing.get("owned_paths", [])
        if not isinstance(existing_owned, list):
            raise ClaimError("invalid_claim", f"owned_paths is invalid in {existing_path.name}")
        if any(
            _paths_overlap(current, prior)
            for current in owned_paths
            for prior in existing_owned
            if isinstance(prior, str)
        ):
            raise ClaimError("path_conflict", f"owned paths overlap active claim {existing_path.stem}")


def acquire_claim(
    root_value: str | Path,
    work_item_value: str,
    slice_id: str,
    owner: str,
    owned_values: list[str],
) -> dict[str, object]:
    root = resolve_git_root(root_value)
    work_item, _ = _resolve_scoped_path(root, work_item_value, must_exist=True)
    _validate_text("slice", slice_id, error_code="invalid_slice", max_len=160)
    _validate_text("owner", owner, error_code="invalid_owner", max_len=160)
    if not owned_values:
        raise ClaimError("missing_owned_paths", "at least one owned path is required")
    owned_paths = sorted({_resolve_scoped_path(root, value, must_exist=False)[0] for value in owned_values})
    key = _claim_key(work_item, slice_id)
    base, active, completed, _ = _claim_dirs(root)
    active_path = active / f"{key}.json"
    completed_path = completed / f"{key}.json"

    with _exclusive_lock(base / ".lock"):
        if completed_path.exists():
            raise ClaimError("already_completed", f"candidate already completed under claim {key}")
        if active_path.exists():
            raise ClaimError("already_claimed", f"candidate already has active claim {key}")
        _check_active_overlap(active, owned_paths)

        now_str = _format_ts(_now_utc())
        payload: dict[str, object] = {
            "version": 1,
            "status": "active",
            "claim_key": key,
            "captured_git_root": str(root),
            "work_item": work_item,
            "slice": slice_id,
            "owner": owner,
            "owned_paths": owned_paths,
            "created_at": now_str,
            "updated_at": now_str,
        }
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
        descriptor = os.open(active_path, flags, 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as handle:
            json.dump(payload, handle, ensure_ascii=False, sort_keys=True)
            handle.write("\n")
        return payload


def complete_claim(root_value: str | Path, key: str, owner: str) -> dict[str, object]:
    root = resolve_git_root(root_value)
    _validate_claim_key(key)
    base, active, completed, _ = _claim_dirs(root)
    active_path = active / f"{key}.json"
    completed_path = completed / f"{key}.json"
    with _exclusive_lock(base / ".lock"):
        if completed_path.exists():
            raise ClaimError("already_completed", f"claim is already completed: {key}")
        if not active_path.exists():
            raise ClaimError("claim_not_found", f"active claim does not exist: {key}")
        payload = _read_claim(active_path)
        if payload.get("owner") != owner:
            raise ClaimError("owner_mismatch", "only the owning blitz run may complete this claim")
        payload["status"] = "completed"
        payload["updated_at"] = _format_ts(_now_utc())
        _atomic_write_json(active_path, payload)
        os.rename(active_path, completed_path)
        return payload


def _read_claim_bucket(
    root: Path,
    bucket_dir: Path,
    *,
    compute_age: bool,
    stale_hours: float,
    now: datetime,
) -> list[dict[str, object]]:
    if not bucket_dir.exists() and not bucket_dir.is_symlink():
        return []
    _validate_component_tree(root, bucket_dir)
    if not _inside(root, bucket_dir.resolve(strict=True)):
        raise ClaimError("unsafe_claim_storage", f"claim bucket escaped captured root: {bucket_dir}")
    entries: list[dict[str, object]] = []
    for path in sorted(bucket_dir.glob("*.json")):
        payload = dict(_read_claim(path))
        if compute_age:
            if "created_at" in payload and payload["created_at"] is not None:
                ts = _parse_ts(payload["created_at"])
            else:
                ts = datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc)
            age_hours = max(0.0, (now - ts).total_seconds() / 3600.0)
            payload["age_hours"] = round(age_hours, 2)
            payload["stale"] = age_hours >= stale_hours
        entries.append(payload)
    return entries


def list_claims(
    root_value: str | Path,
    *,
    include_completed: bool = False,
    include_released: bool = False,
    stale_hours: float = 12.0,
) -> dict[str, object]:
    if not math.isfinite(stale_hours) or stale_hours < 0:
        raise ClaimError("invalid_stale_hours", "stale_hours must be a finite non-negative number")
    root = resolve_git_root(root_value)
    base = root / ".shipglows-blitz" / "claims"
    result: dict[str, object] = {
        "captured_git_root": str(root),
        "active": [],
        "completed": [],
        "released": [],
    }
    if not base.exists() and not base.is_symlink():
        return result
    _validate_component_tree(root, base)
    if not _inside(root, base.resolve(strict=True)):
        raise ClaimError("unsafe_claim_storage", "claim storage escaped the captured root")
    now = _now_utc()
    result["active"] = _read_claim_bucket(root, base / "active", compute_age=True, stale_hours=stale_hours, now=now)
    if include_completed:
        result["completed"] = _read_claim_bucket(
            root, base / "completed", compute_age=False, stale_hours=stale_hours, now=now
        )
    if include_released:
        result["released"] = _read_claim_bucket(
            root, base / "released", compute_age=False, stale_hours=stale_hours, now=now
        )
    return result


def release_claim(root_value: str | Path, key: str, owner: str, reason: str) -> dict[str, object]:
    root = resolve_git_root(root_value)
    _validate_claim_key(key)
    _validate_text("owner", owner, error_code="invalid_owner", max_len=160)
    _validate_text("reason", reason, error_code="invalid_reason", max_len=240)
    base, active, _, released = _claim_dirs(root)
    active_path = active / f"{key}.json"
    with _exclusive_lock(base / ".lock"):
        if not active_path.exists():
            raise ClaimError("claim_not_found", f"active claim does not exist: {key}")
        payload = _read_claim(active_path)
        if payload.get("owner") != owner:
            raise ClaimError("owner_mismatch", "only the owning blitz run may release this claim")
        now = _now_utc()
        payload["status"] = "released"
        payload["release_reason"] = reason
        payload["updated_at"] = _format_ts(now)
        _atomic_write_json(active_path, payload)
        os.rename(active_path, _archive_destination(released, key, now))
        return payload


def prune_claim(
    root_value: str | Path,
    key: str,
    *,
    operator_approved: bool,
    reason: str,
) -> dict[str, object]:
    if not operator_approved:
        raise ClaimError(
            "operator_approval_required",
            "explicit --operator-approved is required to prune an active claim",
        )
    root = resolve_git_root(root_value)
    _validate_claim_key(key)
    _validate_text("reason", reason, error_code="invalid_reason", max_len=240)
    base, active, _, released = _claim_dirs(root)
    active_path = active / f"{key}.json"
    with _exclusive_lock(base / ".lock"):
        if not active_path.exists():
            raise ClaimError("claim_not_found", f"active claim does not exist: {key}")
        payload = _read_claim(active_path)
        now = _now_utc()
        payload["status"] = "pruned"
        payload["prune_reason"] = reason
        payload["updated_at"] = _format_ts(now)
        _atomic_write_json(active_path, payload)
        os.rename(active_path, _archive_destination(released, key, now))
        return payload


def record_handoff(
    root_value: str | Path,
    run_id: str,
    work_item_value: str,
    slice_id: str,
    status: str,
    owner_skill: str,
    *,
    changed_paths: list[str] | None = None,
    deferred_commands: list[str] | None = None,
    review_status: str = "not_applicable",
    notes: str = "",
) -> dict[str, object]:
    root = resolve_git_root(root_value)
    _validate_run_id(run_id)
    work_item, _ = _resolve_scoped_path(root, work_item_value, must_exist=False)
    _validate_text("slice", slice_id, error_code="invalid_slice", max_len=160)
    if status not in HANDOFF_STATUSES:
        raise ClaimError("invalid_handoff_status", f"status must be one of {HANDOFF_STATUSES}")
    if review_status not in REVIEW_STATUSES:
        raise ClaimError("invalid_review_status", f"review_status must be one of {REVIEW_STATUSES}")
    _validate_text("owner_skill", owner_skill, error_code="invalid_owner_skill", max_len=120)
    _validate_text("notes", notes, error_code="invalid_notes", max_len=500, allow_empty=True)
    scoped_paths = sorted({_resolve_scoped_path(root, p, must_exist=False)[0] for p in (changed_paths or [])})
    clean_commands = [
        _validate_text("deferred_command", cmd, error_code="invalid_command", max_len=500)
        for cmd in (deferred_commands or [])
    ]

    handoffs_dir = _handoff_dir(root)
    manifest_path = handoffs_dir / f"{run_id}.json"
    with _exclusive_lock(handoffs_dir / ".lock"):
        now_str = _format_ts(_now_utc())
        if manifest_path.exists() or manifest_path.is_symlink():
            manifest = _read_json_object(manifest_path, error_code="invalid_handoff")
            entries = manifest.get("entries", [])
            if not isinstance(entries, list):
                raise ClaimError("invalid_handoff", "handoff manifest entries must be a list")
        else:
            manifest = {
                "version": 1,
                "run_id": run_id,
                "captured_git_root": str(root),
                "created_at": now_str,
                "updated_at": now_str,
                "entries": [],
            }
            entries = manifest["entries"]

        entry: dict[str, object] = {
            "work_item": work_item,
            "slice": slice_id,
            "status": status,
            "owner_skill": owner_skill,
            "changed_paths": scoped_paths,
            "deferred_commands": clean_commands,
            "review_status": review_status,
            "notes": notes,
            "updated_at": now_str,
        }
        updated_entries = [
            item
            for item in entries
            if not (isinstance(item, dict) and item.get("work_item") == work_item and item.get("slice") == slice_id)
        ]
        updated_entries.append(entry)
        manifest["entries"] = updated_entries
        manifest["updated_at"] = now_str
        _atomic_write_json(manifest_path, manifest)
        return manifest


def show_handoff(root_value: str | Path, run_id: str) -> dict[str, object]:
    root = resolve_git_root(root_value)
    _validate_run_id(run_id)
    handoffs_dir = root / ".shipglows-blitz" / "handoffs"
    if not handoffs_dir.exists() and not handoffs_dir.is_symlink():
        raise ClaimError("handoff_not_found", f"handoff manifest does not exist for run-id: {run_id}")
    _validate_component_tree(root, handoffs_dir)
    if not _inside(root, handoffs_dir.resolve(strict=True)):
        raise ClaimError("unsafe_claim_storage", "handoff storage escaped the captured root")
    manifest_path = handoffs_dir / f"{run_id}.json"
    if not manifest_path.exists() and not manifest_path.is_symlink():
        raise ClaimError("handoff_not_found", f"handoff manifest does not exist for run-id: {run_id}")
    return _read_json_object(manifest_path, error_code="invalid_handoff")


def record_audit_pass(root_value: str | Path, run_id: str, domain: str, surface: str,
                      scope: str, remaining: str, slices: list[str]) -> str:
    """Upsert only an explicitly scoped partial review, never a passing verdict."""
    root = resolve_git_root(root_value)
    manifest = show_handoff(root, run_id)
    matrix = Path(__file__).resolve().parents[1] / "skills/references/audit-cadence-matrix.json"
    domains = json.loads(matrix.read_text(encoding="utf-8"))["domains"]
    if domain not in {d["id"] for d in domains} or not SLUG_RE.fullmatch(surface):
        raise ClaimError("invalid_scope", "Use a cadence domain and a stable surface slug")
    entries = {e["slice"]: e for e in manifest["entries"] if e["status"] in {"audit_only", "applied_unverified"}}
    if not slices or set(slices) - entries.keys():
        raise ClaimError("missing_evidence", "Each reviewed slice must exist and must not be skipped")
    day = max(_parse_ts(entries[s]["updated_at"]) for s in slices).astimezone().date()
    for value in (scope, remaining, root.name):
        _validate_text("audit field", value)
        if any(c in value for c in r"|\[]"):
            raise ClaimError("invalid_scope", "Use plain text without record delimiters")
    identifier = f"{run_id}-{surface}-{domain}"
    prefix = f"🟡 [{root.name}] audit: Blitz | id: {identifier} | "
    row = (f"{prefix}date: {day} | domain: {domain} | scope: {scope} | coverage: partial | "
           f"verification: pending | remaining: {remaining} | overall: unknown | "
           f"issues: unverified | source: blitz")
    return save_audit_record(root, identifier, row, blitz_prefix=prefix)


def save_audit_record(root: Path, identifier: str, row: str, *,
                      blitz_prefix: str | None = None, resolves: tuple[str, ...] = (),
                      domain: str = "") -> str:
    """Serialize direct and Blitz writers. Only a live Blitz can revise its own partial line."""
    path = root / "shipglows_data/workflow/AUDIT_LOG.md"
    # Keep coordination outside the tracked tree, including for direct-only projects.
    lock = root / ".git" / "shipglows-audit.lock"
    if not lock.parent.is_dir():
        lock = _handoff_dir(root) / ".lock"
    _validate_component_tree(root, lock)
    if not _inside(root, lock.resolve()):
        raise ClaimError("unsafe_log", "Audit lock outside project")
    with _exclusive_lock(lock):
        # Even a stat outside the lock can race a Windows atomic replacement.
        _validate_component_tree(root, path)
        if not _inside(root, path.resolve()):
            raise ClaimError("unsafe_log", "Audit log outside project")
        try:
            if not stat.S_ISREG(path.lstat().st_mode):
                raise ClaimError("unsafe_log", "Expected a regular project audit log")
            before = path.read_bytes()
        except FileNotFoundError:
            before = None
        old = before if before is not None else b"# Audit Log\n"
        lines = old.decode("utf-8").splitlines(keepends=True)
        matches = [i for i, line in enumerate(lines) if f"| id: {identifier} |" in line]
        if matches:
            i = matches[0]
            if len(matches) == 1 and lines[i].rstrip("\r\n") == row:
                return identifier
            if (len(matches) != 1 or blitz_prefix is None or not lines[i].startswith(blitz_prefix)
                    or "coverage: partial" not in lines[i]):
                raise ClaimError("conflict", "Audit identifier already used by another record")
            # Preserve extension fields added by project-specific readers.
            known = {part.partition(":")[0] for part in row.split(" | ")[1:]}
            extras = [part for part in lines[i].rstrip("\r\n").split(" | ")[1:]
                      if part.partition(":")[0] not in known]
            lines[i] = " | ".join([row, *extras]) + "\n"
        else:
            lines.append(("" if old.endswith(b"\n") else "\n") + row + "\n")
        for key in resolves:
            candidates = [line for line in lines if f"| id: {key} |" in line]
            if (len(candidates) != 1 or f"| domain: {domain} |" not in candidates[0]
                    or "| coverage: partial |" not in candidates[0]):
                raise ClaimError("invalid_resolution", "Expected one pending record in the same domain")
        if (path.read_bytes() if path.exists() else None) != before:
            raise ClaimError("conflict", "Audit log changed during update")
        updated = "".join(lines)
        _atomic_write_text(path, updated)
        if path.read_bytes() != updated.encode("utf-8"):
            raise ClaimError("unconfirmed", "Audit log read-back failed")
    return identifier


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)

    claim = subparsers.add_parser("claim", help="atomically reserve a candidate and its paths")
    claim.add_argument("--root", required=True)
    claim.add_argument("--work-item", required=True)
    claim.add_argument("--slice", required=True)
    claim.add_argument("--owner", required=True)
    claim.add_argument("--path", action="append", required=True, dest="paths")

    complete = subparsers.add_parser("complete", help="move an owned active claim to completed")
    complete.add_argument("--root", required=True)
    complete.add_argument("--claim-key", required=True)
    complete.add_argument("--owner", required=True)

    listing = subparsers.add_parser("list", help="inspect blitz claims read-only with stale detection")
    listing.add_argument("--root", required=True)
    listing.add_argument("--include-completed", action="store_true")
    listing.add_argument("--include-released", action="store_true")
    listing.add_argument("--stale-hours", type=float, default=12.0)

    release = subparsers.add_parser("release", help="archive an owned active claim so it can be re-claimed")
    release.add_argument("--root", required=True)
    release.add_argument("--claim-key", required=True)
    release.add_argument("--owner", required=True)
    release.add_argument("--reason", required=True)

    prune = subparsers.add_parser("prune", help="archive a stale active claim with explicit operator approval")
    prune.add_argument("--root", required=True)
    prune.add_argument("--claim-key", required=True)
    prune.add_argument("--operator-approved", action="store_true")
    prune.add_argument("--reason", required=True)

    h_rec = subparsers.add_parser("handoff-record", help="upsert a slice entry in the ignored handoff manifest")
    h_rec.add_argument("--root", required=True)
    h_rec.add_argument("--run-id", required=True)
    h_rec.add_argument("--work-item", required=True)
    h_rec.add_argument("--slice", required=True)
    h_rec.add_argument("--status", required=True, choices=HANDOFF_STATUSES)
    h_rec.add_argument("--owner-skill", required=True)
    h_rec.add_argument("--changed-path", action="append", default=[], dest="changed_paths")
    h_rec.add_argument("--deferred-command", action="append", default=[], dest="deferred_commands")
    h_rec.add_argument("--review-status", default="not_applicable", choices=REVIEW_STATUSES)
    h_rec.add_argument("--notes", default="")

    audit = subparsers.add_parser("audit-pass", help="record one reviewed Blitz domain in the project log")
    for option in ("root", "run-id", "domain", "surface", "scope", "remaining"):
        audit.add_argument("--" + option, required=True)
    audit.add_argument("--slice", action="append", required=True)

    h_show = subparsers.add_parser("handoff-show", help="read an ignored handoff manifest")
    h_show.add_argument("--root", required=True)
    h_show.add_argument("--run-id", required=True)
    return parser


def _dispatch(args: argparse.Namespace) -> dict[str, object]:
    if args.command == "claim":
        return {"status": "ok", "claim": acquire_claim(args.root, args.work_item, args.slice, args.owner, args.paths)}
    if args.command == "complete":
        return {"status": "ok", "claim": complete_claim(args.root, args.claim_key, args.owner)}
    if args.command == "list":
        return {
            "status": "ok",
            **list_claims(
                args.root,
                include_completed=args.include_completed,
                include_released=args.include_released,
                stale_hours=args.stale_hours,
            ),
        }
    if args.command == "release":
        return {"status": "ok", "claim": release_claim(args.root, args.claim_key, args.owner, args.reason)}
    if args.command == "prune":
        return {
            "status": "ok",
            "claim": prune_claim(
                args.root,
                args.claim_key,
                operator_approved=args.operator_approved,
                reason=args.reason,
            ),
        }
    if args.command == "audit-pass":
        return {"status": "ok", "id": record_audit_pass(
            args.root, args.run_id, args.domain, args.surface, args.scope, args.remaining, args.slice)}
    if args.command == "handoff-record":
        return {
            "status": "ok",
            "handoff": record_handoff(
                args.root,
                args.run_id,
                args.work_item,
                args.slice,
                args.status,
                args.owner_skill,
                changed_paths=args.changed_paths,
                deferred_commands=args.deferred_commands,
                review_status=args.review_status,
                notes=args.notes,
            ),
        }
    return {"status": "ok", "handoff": show_handoff(args.root, args.run_id)}


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        response = _dispatch(args)
    except ClaimError as exc:
        print(json.dumps({"status": "blocked", "error": exc.code, "message": str(exc)}))
        return 2
    print(json.dumps(response, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
