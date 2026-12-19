#!/usr/bin/env python3
"""Scoped zone memory, blocking invariants, and deterministic pre-commit impact checks.

Canonical project memory lives in `<project-root>/shipglows_data/memory/<slug>.md`.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from dataclasses import asdict, dataclass
from datetime import date
from pathlib import Path
from typing import Any, Iterable

_TOOLS_DIR = str(Path(__file__).resolve().parent)
if _TOOLS_DIR not in sys.path:
    sys.path.append(_TOOLS_DIR)

from code_context_graph import (  # noqa: E402
    SCHEMA_VERSION as GRAPH_SCHEMA_VERSION,
    _index_lock,
    _read_graph,
    build_graph,
    compute_blast_radius,
    update_graph,
)


MEMORY_DIR_REL = "shipglows_data/memory"
CODE_DOCS_MAP_REL = "shipglows_data/technical/code-docs-map.md"
MAX_MEMORY_FILES = 256
MAX_MEMORY_FILE_BYTES = 64 * 1024
SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,79}$")
SEVERITIES = ("guidance", "blocking")
STATUSES = ("active", "superseded")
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


class ZoneMemoryError(ValueError):
    """Typed failure for zone memory parsing, containment, or safety checks."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class ZoneMemoryEntry:
    id: str
    title: str
    severity: str
    status: str
    touches: tuple[str, ...]
    author: str
    created: str
    updated: str
    decided: tuple[str, ...]
    ruled_out: tuple[str, ...]
    watch_out: tuple[str, ...]
    source_path: str
    sha256: str
    source_conversation: str | None = None
    source_message: str | None = None

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["touches"] = list(self.touches)
        data["decided"] = list(self.decided)
        data["ruled_out"] = list(self.ruled_out)
        data["watch_out"] = list(self.watch_out)
        return data


@dataclass(frozen=True)
class CodeDocsMapRow:
    code_area: str
    current_role: str
    primary_docs: tuple[str, ...]
    validation: str
    update_trigger: str
    patterns: tuple[str, ...]


def normalize_rel_path(raw: str) -> str:
    value = raw.strip().replace("\\", "/")
    while value.startswith("./"):
        value = value[2:]
    return value.strip("/")


def validate_touch_pattern(raw: str) -> str:
    cleaned = raw.strip().replace("\\", "/")
    while cleaned.startswith("./"):
        cleaned = cleaned[2:]
    if cleaned != "/":
        cleaned = cleaned.rstrip("/")
    if not cleaned:
        raise ZoneMemoryError("invalidPattern", "Touch pattern must not be empty.")
    if cleaned.startswith("/") or re.match(r"^[A-Za-z]:", cleaned):
        raise ZoneMemoryError("invalidPattern", f"Touch pattern must be repository-relative: {raw!r}")
    parts = cleaned.split("/")
    if ".." in parts:
        raise ZoneMemoryError("invalidPattern", f"Touch pattern cannot traverse parent directories: {raw!r}")
    if any(ord(ch) < 32 for ch in cleaned):
        raise ZoneMemoryError("invalidPattern", "Touch pattern contains invalid control characters.")
    return cleaned


def _compile_glob(pattern: str) -> re.Pattern[str]:
    norm = validate_touch_pattern(pattern)
    if norm == "*":
        return re.compile(r"^.*$")
    # Directory prefix convention if caller passes an explicit directory token without wildcard
    if "*" not in norm and "?" not in norm and pattern.replace("\\", "/").endswith("/"):
        norm = f"{norm}/**"
    parts: list[str] = ["^"]
    idx = 0
    n = len(norm)
    while idx < n:
        if norm[idx : idx + 3] == "**/":
            parts.append(r"(?:.+/)?")
            idx += 3
        elif norm[idx : idx + 2] == "**":
            parts.append(r".*")
            idx += 2
        elif norm[idx] == "*":
            parts.append(r"[^/]*")
            idx += 1
        elif norm[idx] == "?":
            parts.append(r"[^/]")
            idx += 1
        else:
            parts.append(re.escape(norm[idx]))
            idx += 1
    parts.append("$")
    return re.compile("".join(parts))


def matches_glob(pattern: str, path: str) -> bool:
    norm_path = normalize_rel_path(path)
    if not norm_path:
        return False
    norm_pat = validate_touch_pattern(pattern)
    if norm_pat == "*":
        return True
    if _compile_glob(pattern).match(norm_path) is not None:
        return True
    # Also allow directory pattern `runner/src` without trailing slash or glob
    if "*" not in norm_pat and "?" not in norm_pat and norm_path.startswith(f"{norm_pat}/"):
        return True
    return False


def pattern_specificity(pattern: str) -> int:
    norm = validate_touch_pattern(pattern)
    if norm == "*":
        return 0
    return len(norm.replace("*", "").replace("?", ""))


def assert_secret_safe_text(text: str, *, context: str = "content") -> None:
    if SECRET_RE.search(text):
        raise ZoneMemoryError("secretDetected", f"Potential secret or credential rejected in {context}.")


def _unquote_yaml_scalar(value: str) -> str:
    stripped = value.strip()
    if len(stripped) >= 2 and ((stripped[0] == '"' and stripped[-1] == '"') or (stripped[0] == "'" and stripped[-1] == "'")):
        inner = stripped[1:-1]
        if stripped[0] == '"':
            inner = inner.replace('\\"', '"').replace("\\\\", "\\")
        else:
            inner = inner.replace("''", "'")
        return inner
    return stripped


def _yaml_quote(value: str) -> str:
    cleaned = " ".join(value.replace("\r", " ").replace("\n", " ").split())
    escaped = cleaned.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'


def parse_zone_memory_markdown(text: str, *, source_path: str, sha256_hex: str | None = None) -> ZoneMemoryEntry:
    assert_secret_safe_text(text, context=source_path)
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        raise ZoneMemoryError("malformedFrontmatter", f"Missing YAML frontmatter start in {source_path}.")
    end_idx = None
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            end_idx = idx
            break
    if end_idx is None:
        raise ZoneMemoryError("malformedFrontmatter", f"Unterminated YAML frontmatter in {source_path}.")

    scalars: dict[str, str] = {}
    lists: dict[str, list[str]] = {}
    current_list_key: str | None = None
    for raw in lines[1:end_idx]:
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if stripped.startswith("- ") and current_list_key is not None:
            lists[current_list_key].append(_unquote_yaml_scalar(stripped[2:]))
            continue
        current_list_key = None
        if ":" not in raw:
            raise ZoneMemoryError("malformedFrontmatter", f"Invalid frontmatter line in {source_path}: {raw!r}")
        key, rest = raw.split(":", 1)
        key = key.strip()
        val = rest.strip()
        if val == "":
            lists[key] = []
            current_list_key = key
        elif val.startswith("[") and val.endswith("]"):
            inner = val[1:-1].strip()
            items = [_unquote_yaml_scalar(part) for part in inner.split(",") if part.strip()] if inner else []
            lists[key] = items
        else:
            scalars[key] = _unquote_yaml_scalar(val)

    entry_id = scalars.get("id", "").strip()
    if not SLUG_RE.fullmatch(entry_id):
        raise ZoneMemoryError("invalidId", f"Invalid zone memory id {entry_id!r} in {source_path}.")
    title = scalars.get("title", "").strip()
    if not title or len(title) > 160:
        raise ZoneMemoryError("invalidTitle", f"Invalid zone memory title in {source_path}.")
    severity = scalars.get("severity", "guidance").strip()
    if severity not in SEVERITIES:
        raise ZoneMemoryError("invalidSeverity", f"Invalid severity {severity!r} in {source_path}.")
    status = scalars.get("status", "active").strip()
    if status not in STATUSES:
        raise ZoneMemoryError("invalidStatus", f"Invalid status {status!r} in {source_path}.")
    raw_touches = lists.get("touches") or ([scalars["touches"]] if "touches" in scalars and scalars["touches"] else [])
    if not raw_touches:
        raise ZoneMemoryError("missingTouches", f"Zone memory {entry_id} must declare at least one touch pattern.")
    touches = tuple(validate_touch_pattern(item) for item in raw_touches)
    author = scalars.get("author", "").strip() or "unknown"
    created = scalars.get("created", "").strip()
    updated = scalars.get("updated", "").strip()
    if not created or not updated:
        raise ZoneMemoryError("missingDates", f"Zone memory {entry_id} must declare created and updated dates.")
    source_conversation = scalars.get("source_conversation", "").strip() or None

    sections: dict[str, list[str]] = {"decided": [], "ruled_out": [], "watch_out": []}
    active_section: str | None = None
    heading_map = {
        "decided": "decided",
        "décidé": "decided",
        "ruled out": "ruled_out",
        "écarté": "ruled_out",
        "tried and ruled out": "ruled_out",
        "watch out": "watch_out",
        "vigilance": "watch_out",
    }
    for raw in lines[end_idx + 1 :]:
        stripped = raw.strip()
        if not stripped:
            continue
        if stripped.startswith("## "):
            heading = stripped[3:].strip().casefold()
            active_section = heading_map.get(heading)
            continue
        if active_section is not None:
            if stripped.startswith("- ") or stripped.startswith("* "):
                item = stripped[2:].strip()
            else:
                item = stripped
            if item and item != "(none)":
                sections[active_section].append(item)

    if not any(sections.values()):
        raise ZoneMemoryError("emptyBody", f"Zone memory {entry_id} must contain at least one bullet under Decided/Ruled Out/Watch Out.")

    digest = sha256_hex or hashlib.sha256(text.encode("utf-8")).hexdigest()
    return ZoneMemoryEntry(
        id=entry_id,
        title=title,
        severity=severity,
        status=status,
        touches=touches,
        author=author,
        created=created,
        updated=updated,
        decided=tuple(sections["decided"]),
        ruled_out=tuple(sections["ruled_out"]),
        watch_out=tuple(sections["watch_out"]),
        source_path=source_path,
        sha256=digest,
        source_conversation=source_conversation,
        source_message=(scalars.get("source_message", "").strip() or None) if source_conversation else None,
    )


def serialize_zone_memory_entry(entry: ZoneMemoryEntry) -> str:
    if not SLUG_RE.fullmatch(entry.id):
        raise ZoneMemoryError("invalidId", f"Invalid zone memory id {entry.id!r}.")
    if entry.severity not in SEVERITIES:
        raise ZoneMemoryError("invalidSeverity", f"Invalid severity {entry.severity!r}.")
    if entry.status not in STATUSES:
        raise ZoneMemoryError("invalidStatus", f"Invalid status {entry.status!r}.")
    touches = [validate_touch_pattern(pattern) for pattern in entry.touches]
    if not touches:
        raise ZoneMemoryError("missingTouches", "At least one touch pattern is required.")
    if not any((entry.decided, entry.ruled_out, entry.watch_out)):
        raise ZoneMemoryError("emptyBody", "At least one item in Decided, Ruled Out, or Watch Out is required.")

    lines = [
        "---",
        f"id: {entry.id}",
        f"title: {_yaml_quote(entry.title)}",
        f"severity: {entry.severity}",
        f"status: {entry.status}",
        "touches:",
        *[f"  - {_yaml_quote(pattern)}" for pattern in touches],
        f"author: {_yaml_quote(entry.author)}",
        f"created: {_yaml_quote(entry.created)}",
        f"updated: {_yaml_quote(entry.updated)}",
    ]
    if entry.source_conversation and entry.source_message:
        lines.append(f"source_message: {_yaml_quote(entry.source_message)}")
    if entry.source_conversation:
        lines.append(f"source_conversation: {_yaml_quote(entry.source_conversation)}")
    lines.extend(["---", "", "## Decided"])
    lines.extend([f"- {' '.join(item.splitlines()).strip()}" for item in entry.decided] or ["- (none)"])
    lines.extend(["", "## Ruled Out"])
    lines.extend([f"- {' '.join(item.splitlines()).strip()}" for item in entry.ruled_out] or ["- (none)"])
    lines.extend(["", "## Watch Out"])
    lines.extend([f"- {' '.join(item.splitlines()).strip()}" for item in entry.watch_out] or ["- (none)"])
    rendered = "\n".join(lines) + "\n"
    assert_secret_safe_text(rendered, context=entry.id)
    return rendered


def _write_atomic(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, temporary = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    try:
        with os.fdopen(handle, "w", encoding="utf-8", newline="\n") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def write_zone_memory_entry(project_root: str | Path, entry: ZoneMemoryEntry, *, overwrite: bool = False) -> Path:
    root = Path(project_root).resolve()
    if not SLUG_RE.fullmatch(entry.id):
        raise ZoneMemoryError("invalidId", f"Invalid zone memory id {entry.id!r}.")
    memory_dir = root / MEMORY_DIR_REL
    if memory_dir.exists() and memory_dir.is_symlink():
        raise ZoneMemoryError("containmentViolation", "Memory directory cannot be a symlink.")
    target = memory_dir / f"{entry.id}.md"
    if target.exists():
        if target.is_symlink():
            raise ZoneMemoryError("containmentViolation", "Memory file cannot be a symlink.")
        if not overwrite:
            raise ZoneMemoryError("alreadyExists", f"Zone memory {entry.id!r} already exists.")
    resolved_dir = memory_dir.resolve() if memory_dir.exists() else (root / MEMORY_DIR_REL)
    try:
        resolved_dir.relative_to(root)
    except ValueError as error:
        raise ZoneMemoryError("containmentViolation", "Memory directory escapes repository root.") from error

    rendered = serialize_zone_memory_entry(entry)
    _write_atomic(target, rendered)
    return target


def load_zone_memory(project_root: str | Path) -> tuple[list[ZoneMemoryEntry], list[dict[str, str]]]:
    root = Path(project_root).resolve()
    memory_dir = root / MEMORY_DIR_REL
    if not memory_dir.exists():
        return [], []
    if memory_dir.is_symlink():
        return [], [{"path": MEMORY_DIR_REL, "code": "containmentViolation", "message": "Memory directory cannot be a symlink."}]
    try:
        resolved_dir = memory_dir.resolve()
        resolved_dir.relative_to(root)
    except (OSError, ValueError):
        return [], [{"path": MEMORY_DIR_REL, "code": "containmentViolation", "message": "Memory directory escapes repository root."}]

    entries: list[ZoneMemoryEntry] = []
    diagnostics: list[dict[str, str]] = []
    candidates = sorted(resolved_dir.glob("*.md"))
    if len(candidates) > MAX_MEMORY_FILES:
        diagnostics.append(
            {
                "path": MEMORY_DIR_REL,
                "code": "limitExceeded",
                "message": f"Memory file count exceeds {MAX_MEMORY_FILES}; extra files skipped.",
            }
        )
        candidates = candidates[:MAX_MEMORY_FILES]

    seen_ids: set[str] = set()
    for path in candidates:
        rel_path = f"{MEMORY_DIR_REL}/{path.name}"
        if path.is_symlink():
            diagnostics.append({"path": rel_path, "code": "containmentViolation", "message": "Symlink skipped."})
            continue
        try:
            resolved = path.resolve()
            resolved.relative_to(root)
        except (OSError, ValueError):
            diagnostics.append({"path": rel_path, "code": "containmentViolation", "message": "Path escapes repository root."})
            continue
        try:
            raw = resolved.read_bytes()
        except OSError as error:
            diagnostics.append({"path": rel_path, "code": "unreadable", "message": str(error)})
            continue
        if len(raw) > MAX_MEMORY_FILE_BYTES:
            diagnostics.append({"path": rel_path, "code": "limitExceeded", "message": "File exceeds 64 KiB."})
            continue
        digest = hashlib.sha256(raw).hexdigest()
        text = raw.decode("utf-8", errors="replace")
        try:
            entry = parse_zone_memory_markdown(text, source_path=rel_path, sha256_hex=digest)
        except ZoneMemoryError as error:
            diagnostics.append({"path": rel_path, "code": error.code, "message": str(error)})
            continue
        if entry.id in seen_ids:
            diagnostics.append({"path": rel_path, "code": "duplicateId", "message": f"Duplicate id {entry.id!r}."})
            continue
        seen_ids.add(entry.id)
        entries.append(entry)

    entries.sort(key=lambda item: (0 if item.severity == "blocking" else 1, item.id))
    return entries, diagnostics


def match_zone_memory(
    entries: Iterable[ZoneMemoryEntry],
    paths: Iterable[str],
    *,
    include_superseded: bool = False,
) -> list[dict[str, Any]]:
    normalized_paths = sorted({normalize_rel_path(p) for p in paths if normalize_rel_path(p)})
    matched: list[dict[str, Any]] = []
    for entry in entries:
        if not include_superseded and entry.status != "active":
            continue
        if not normalized_paths:
            hits = [pat for pat in entry.touches if pat == "*"]
            matched_paths: list[str] = ["*"] if hits else []
        else:
            hits = []
            hit_paths: set[str] = set()
            for pat in entry.touches:
                if pat == "*":
                    hits.append(pat)
                    hit_paths.add("*")
                    continue
                for target_path in normalized_paths:
                    if matches_glob(pat, target_path):
                        hits.append(pat)
                        hit_paths.add(target_path)
            matched_paths = sorted(hit_paths)
        if not hits:
            continue
        specificity = max(pattern_specificity(pat) for pat in hits)
        matched.append(
            {
                "entry": entry,
                "matched_patterns": sorted(set(hits)),
                "matched_paths": matched_paths,
                "specificity": specificity,
            }
        )

    matched.sort(
        key=lambda item: (
            0 if item["entry"].severity == "blocking" else 1,
            -item["specificity"],
            item["entry"].id,
        )
    )
    return matched


def _extract_backtick_tokens(text: str) -> list[str]:
    return [token.strip() for token in re.findall(r"`([^`]+)`", text) if token.strip()]


def parse_code_docs_map(project_root: str | Path) -> list[CodeDocsMapRow]:
    root = Path(project_root).resolve()
    map_path = root / CODE_DOCS_MAP_REL
    if not map_path.is_file() or map_path.is_symlink():
        return []
    try:
        resolved = map_path.resolve()
        resolved.relative_to(root)
        content = resolved.read_text(encoding="utf-8", errors="replace")
    except (OSError, ValueError):
        return []

    rows: list[CodeDocsMapRow] = []
    in_map_section = False
    for raw in content.splitlines():
        stripped = raw.strip()
        if stripped.startswith("## "):
            in_map_section = stripped[3:].strip().casefold() == "map"
            continue
        if not in_map_section or not stripped.startswith("|"):
            continue
        cells = [cell.strip() for cell in stripped.strip("|").split("|")]
        if len(cells) < 5:
            continue
        if cells[0].casefold() == "code area" or set(cells[0]) <= {"-", " ", ":"}:
            continue
        code_area, current_role, primary_doc_cell, validation_cell, trigger_cell = cells[:5]
        raw_patterns = [
            tok for tok in _extract_backtick_tokens(code_area) if "/" in tok or "." in tok
        ]
        patterns: list[str] = []
        for pat in raw_patterns:
            try:
                patterns.append(validate_touch_pattern(pat))
            except ZoneMemoryError:
                continue
        primary_docs = tuple(
            normalize_rel_path(tok)
            for tok in _extract_backtick_tokens(primary_doc_cell)
            if tok.endswith(".md") or "/" in tok
        )
        if not patterns and not primary_docs:
            continue
        rows.append(
            CodeDocsMapRow(
                code_area=code_area,
                current_role=current_role,
                primary_docs=primary_docs,
                validation=" ".join(validation_cell.split()),
                update_trigger=" ".join(trigger_cell.split()),
                patterns=tuple(patterns),
            )
        )
    return rows


def match_code_docs_map(rows: Iterable[CodeDocsMapRow], changed_paths: Iterable[str]) -> dict[str, Any]:
    normalized_changed = sorted({normalize_rel_path(p) for p in changed_paths if normalize_rel_path(p)})
    changed_set = set(normalized_changed)
    generic_top_dirs = {"app", "runner", "site", "shipglows_data", "skills", "tools", "cli"}

    specific_matches: list[tuple[int, CodeDocsMapRow]] = []
    generic_matches: list[tuple[int, CodeDocsMapRow]] = []
    for row in rows:
        best_spec = -1
        is_generic_only = True
        for pat in row.patterns:
            for changed in normalized_changed:
                if matches_glob(pat, changed):
                    spec = pattern_specificity(pat)
                    if pat not in generic_top_dirs:
                        is_generic_only = False
                    if spec > best_spec:
                        best_spec = spec
        if best_spec >= 0:
            target_bucket = generic_matches if is_generic_only else specific_matches
            target_bucket.append((best_spec, row))

    chosen = specific_matches if specific_matches else generic_matches
    chosen.sort(key=lambda item: (-item[0], item[1].code_area))

    docs_to_align: list[dict[str, Any]] = []
    validations: list[str] = []
    seen_validations: set[str] = set()
    for _, row in chosen[:12]:
        primary_docs = list(row.primary_docs)
        already_touched = any(doc in changed_set for doc in primary_docs)
        docs_to_align.append(
            {
                "code_area": row.code_area,
                "primary_docs": primary_docs,
                "update_trigger": row.update_trigger,
                "already_touched": already_touched,
            }
        )
        if row.validation and row.validation not in seen_validations:
            seen_validations.add(row.validation)
            validations.append(row.validation)

    return {
        "docs_to_align": docs_to_align,
        "recommended_validations": validations[:10],
    }


def _git_status_paths(root: Path) -> list[str]:
    try:
        proc = subprocess.run(
            ["git", "-C", str(root), "status", "--porcelain", "-uall"],
            capture_output=True,
            check=True,
            text=True,
            encoding="utf-8",
            timeout=10,
        )
    except (OSError, subprocess.CalledProcessError, subprocess.TimeoutExpired):
        return []
    paths: set[str] = set()
    for line in proc.stdout.splitlines():
        if len(line) < 4:
            continue
        raw_path = line[3:].strip()
        if " -> " in raw_path:
            raw_path = raw_path.split(" -> ", 1)[1].strip()
        if raw_path.startswith('"') and raw_path.endswith('"') and len(raw_path) >= 2:
            raw_path = raw_path[1:-1]
        norm = normalize_rel_path(raw_path)
        if norm:
            paths.add(norm)
    return sorted(paths)


def _git_head_file_text(root: Path, rel_path: str) -> str | None:
    try:
        proc = subprocess.run(
            ["git", "-C", str(root), "show", f"HEAD:{rel_path}"],
            capture_output=True,
            check=True,
            text=True,
            encoding="utf-8",
            timeout=5,
        )
    except (OSError, subprocess.CalledProcessError, subprocess.TimeoutExpired):
        return None
    return proc.stdout


def _detect_mutated_blocking_files(
    root: Path,
    changed_paths: Iterable[str],
    loaded_entries: Iterable[ZoneMemoryEntry],
) -> list[dict[str, str]]:
    by_source = {entry.source_path: entry for entry in loaded_entries}
    mutated: list[dict[str, str]] = []
    for rel_path in sorted({normalize_rel_path(p) for p in changed_paths}):
        if not (rel_path.startswith(f"{MEMORY_DIR_REL}/") and rel_path.endswith(".md")):
            continue
        current = by_source.get(rel_path)
        head_text = _git_head_file_text(root, rel_path)
        if head_text is not None:
            try:
                head_entry = parse_zone_memory_markdown(head_text, source_path=rel_path)
            except ZoneMemoryError:
                head_entry = None
            if head_entry is not None and head_entry.severity == "blocking":
                mutated.append({"path": rel_path, "id": head_entry.id, "title": head_entry.title})
                continue
        if current is not None and current.severity == "blocking":
            # New or modified blocking file in working tree: requires explicit check acknowledgement if already existing
            if head_text is not None:
                mutated.append({"path": rel_path, "id": current.id, "title": current.title})
    return mutated


def run_precommit_check(
    project_root: str | Path,
    *,
    changed_paths: Iterable[str] | None = None,
    overrides: dict[str, str] | None = None,
    graph_path: str | Path | None = None,
) -> dict[str, Any]:
    root = Path(project_root).resolve()
    resolved_changed = (
        sorted({normalize_rel_path(p) for p in changed_paths if normalize_rel_path(p)})
        if changed_paths is not None
        else _git_status_paths(root)
    )

    clean_overrides = {
        k.strip(): v.strip()
        for k, v in (overrides or {}).items()
        if isinstance(k, str) and isinstance(v, str) and k.strip() and v.strip()
    }

    if graph_path is not None:
        gpath = Path(graph_path)
        if gpath.is_file():
            with _index_lock(gpath):
                existing = _read_graph(gpath)
                if existing.get("schema_version") == GRAPH_SCHEMA_VERSION:
                    graph, _ = update_graph(existing, root)
                else:
                    graph = build_graph(root)
        else:
            graph = build_graph(root)
    else:
        graph = build_graph(root)

    blast_radius = compute_blast_radius(graph, resolved_changed)
    entries, diagnostics = load_zone_memory(root)
    matched = match_zone_memory(entries, resolved_changed, include_superseded=False)

    blocking_invariants: list[dict[str, Any]] = []
    guidance_memories: list[dict[str, Any]] = []
    for item in matched:
        entry: ZoneMemoryEntry = item["entry"]
        record = {
            "id": entry.id,
            "title": entry.title,
            "severity": entry.severity,
            "source_path": entry.source_path,
            "matched_patterns": item["matched_patterns"],
            "matched_paths": item["matched_paths"],
            "decided": list(entry.decided),
            "ruled_out": list(entry.ruled_out),
            "watch_out": list(entry.watch_out),
            "override_reason": clean_overrides.get(entry.id),
        }
        if entry.severity == "blocking":
            blocking_invariants.append(record)
        else:
            guidance_memories.append(record)

    mutated_blocking = _detect_mutated_blocking_files(root, resolved_changed, entries)
    unacknowledged_blocking = [
        item["id"] for item in blocking_invariants if not item.get("override_reason")
    ]
    unacknowledged_mutated = [
        item["id"]
        for item in mutated_blocking
        if not clean_overrides.get(item["id"]) and not clean_overrides.get(f"file:{item['path']}")
    ]

    docs_rows = parse_code_docs_map(root)
    docs_result = match_code_docs_map(docs_rows, resolved_changed)
    unaligned_docs = [doc for doc in docs_result["docs_to_align"] if not doc["already_touched"]]

    has_security_or_integrity_diag = any(
        diag["code"] in {"secretDetected", "containmentViolation"} for diag in diagnostics
    )

    if unacknowledged_blocking or unacknowledged_mutated or has_security_or_integrity_diag:
        verdict = "blocked"
    elif (
        unaligned_docs
        or guidance_memories
        or blast_radius["direct_dependents"]
        or blast_radius["transitive_dependents"]
        or blocking_invariants
        or mutated_blocking
    ):
        verdict = "attention"
    else:
        verdict = "clear"

    return {
        "schema_version": "shipglows.precommit-impact/v1",
        "verdict": verdict,
        "changed_paths": resolved_changed,
        "blast_radius": blast_radius,
        "blocking_invariants": blocking_invariants,
        "guidance_memories": guidance_memories,
        "mutated_blocking_files": mutated_blocking,
        "unacknowledged_blocking": sorted(set(unacknowledged_blocking + unacknowledged_mutated)),
        "docs_to_align": docs_result["docs_to_align"],
        "recommended_validations": docs_result["recommended_validations"],
        "diagnostics": diagnostics,
    }


def _parse_override_flags(values: Iterable[str]) -> dict[str, str]:
    overrides: dict[str, str] = {}
    for item in values:
        if "=" not in item:
            raise ZoneMemoryError("invalidOverride", f"Override must use id=reason format: {item!r}")
        key, reason = item.split("=", 1)
        if not key.strip() or not reason.strip():
            raise ZoneMemoryError("invalidOverride", f"Override requires both id and reason: {item!r}")
        overrides[key.strip()] = reason.strip()
    return overrides


def _read_contained_decision_log(root: Path, raw_path: str) -> tuple[str, list[dict[str, str]]]:
    """Read and validate a contained 8-column TSV decision log strictly inside `root`."""
    cleaned = raw_path.strip().replace("\\", "/")
    if not cleaned:
        raise ZoneMemoryError("invalidPath", "Decision log path must not be empty.")
    if cleaned.startswith("/") or re.match(r"^[A-Za-z]:", cleaned):
        raise ZoneMemoryError("containmentViolation", f"Absolute decision log path rejected: {raw_path!r}")
    parts = [part for part in cleaned.split("/") if part not in ("", ".")]
    if not parts or any(part == ".." for part in parts):
        raise ZoneMemoryError("containmentViolation", f"Traversal in decision log path rejected: {raw_path!r}")
    rel = "/".join(parts)
    root_resolved = root.resolve()
    current = root
    for part in parts:
        current = current / part
        if current.is_symlink():
            raise ZoneMemoryError("containmentViolation", f"Symlink in decision log path rejected: {rel}")
    try:
        current.resolve().relative_to(root_resolved)
    except ValueError as exc:
        raise ZoneMemoryError("containmentViolation", f"Decision log path escapes root: {raw_path!r}") from exc
    if not current.is_file():
        raise ZoneMemoryError("missingFile", f"Decision log file not found: {rel}")
    if current.stat().st_size > 2 * 1024 * 1024:
        raise ZoneMemoryError("fileTooLarge", f"Decision log exceeds 2 MiB: {rel}")
    raw_text = current.read_text(encoding="utf-8")
    assert_secret_safe_text(raw_text, context=rel)
    lines = [ln for ln in raw_text.replace("\r\n", "\n").splitlines() if ln.strip()]
    expected_cols = (
        "ts_utc",
        "phase",
        "step_id",
        "action",
        "status",
        "hypothesis_or_premise",
        "decision_or_skip_reason",
        "evidence_ref",
    )
    if not lines or tuple(lines[0].split("\t")) != expected_cols:
        raise ZoneMemoryError("malformedDecisionLog", f"Invalid 8-column TSV header in {rel}.")
    rows: list[dict[str, str]] = []
    for idx, line in enumerate(lines[1:], start=2):
        cells = line.split("\t")
        if len(cells) != len(expected_cols):
            raise ZoneMemoryError("malformedDecisionLog", f"{rel}:{idx}: expected {len(expected_cols)} columns.")
        rows.append(dict(zip(expected_cols, cells)))
    return rel, rows


def _extract_lesson_signals(rows: list[dict[str, str]]) -> list[dict[str, str]]:
    signals: list[dict[str, str]] = []
    fail_counts: dict[tuple[str, str], dict[str, str]] = {}
    for row in rows:
        status = row["status"].strip()
        step_id = row["step_id"].strip()
        hyp = row["hypothesis_or_premise"].strip()
        reason = row["decision_or_skip_reason"].strip()
        evid = row["evidence_ref"].strip()
        if status == "premise_challenged":
            signals.append(
                {
                    "kind": "premise_challenged",
                    "step_id": step_id,
                    "draft_ruled_out": f"{hyp} — {reason}" if hyp else reason,
                    "draft_watch_out": reason,
                    "evidence_ref": evid,
                }
            )
            fail_counts.pop((step_id.lower(), hyp.lower()), None)
        elif status == "done":
            fail_counts.pop((step_id.lower(), hyp.lower()), None)
        elif status == "failed" and hyp:
            key = (step_id.lower(), hyp.lower())
            rec = fail_counts.setdefault(
                key,
                {"count": 0, "step_id": step_id, "hyp": hyp, "reason": reason, "evid": evid},  # type: ignore[dict-item]
            )
            rec["count"] = int(rec["count"]) + 1  # type: ignore[arg-type]
            rec["reason"] = reason
            rec["evid"] = evid
    for rec in fail_counts.values():
        if int(rec["count"]) >= 2:  # type: ignore[arg-type]
            signals.append(
                {
                    "kind": "repeated_failure",
                    "step_id": str(rec["step_id"]),
                    "draft_ruled_out": str(rec["hyp"]),
                    "draft_watch_out": f"Failed {rec['count']}x on {rec['step_id']}: {rec['reason']}",
                    "evidence_ref": str(rec["evid"]),
                }
            )
    return signals


def reflect_candidates(
    root: Path,
    *,
    paths: Iterable[str] | None = None,
    decision_log: str | None = None,
) -> dict[str, Any]:
    """Extract read-only zone-memory update candidates without mutating `shipglows_data/memory/`."""
    raw_paths = list(paths) if paths is not None else _git_status_paths(root)
    normalized_paths: list[str] = []
    for raw_p in raw_paths:
        # Reject traversal or absolute paths explicitly while ignoring non-memory empty items.
        cleaned = validate_touch_pattern(raw_p)
        if not cleaned.startswith(f"{MEMORY_DIR_REL}/"):
            normalized_paths.append(cleaned)
    normalized_paths = sorted(set(normalized_paths))

    lesson_signals: list[dict[str, str]] = []
    if decision_log:
        _, tsv_rows = _read_contained_decision_log(root, decision_log)
        lesson_signals = _extract_lesson_signals(tsv_rows)

    entries, diagnostics = load_zone_memory(root)
    grouped: dict[str, list[str]] = {}
    for rel_path in normalized_paths:
        parent = Path(rel_path).parent.as_posix()
        zone = "." if parent in ("", ".") else parent
        grouped.setdefault(zone, []).append(rel_path)

    candidates: list[dict[str, Any]] = []
    for zone, zone_files in sorted(grouped.items()):
        touch_glob = "*" if zone == "." else f"{zone}/**"
        overlaps = match_zone_memory(entries, zone_files)
        candidates.append(
            {
                "zone": zone,
                "suggested_touches": [touch_glob],
                "suggested_severity": "guidance",
                "requires_human_confirmation_for_blocking": True,
                "existing_overlaps": [
                    {
                        "id": item["entry"].id,
                        "title": item["entry"].title,
                        "severity": item["entry"].severity,
                        "touches": list(item["entry"].touches),
                    }
                    for item in overlaps
                ],
                "touched_files": zone_files,
                "lesson_signals": lesson_signals,
            }
        )

    if not candidates and lesson_signals:
        candidates.append(
            {
                "zone": ".",
                "suggested_touches": ["*"],
                "suggested_severity": "guidance",
                "requires_human_confirmation_for_blocking": True,
                "existing_overlaps": [],
                "touched_files": [],
                "lesson_signals": lesson_signals,
            }
        )

    return {
        "schema_version": "shipglows.zone-reflection/v1",
        "read_only": True,
        "no_new_durable_lesson": len(candidates) == 0,
        "candidates": candidates,
        "lesson_signals": lesson_signals,
        "diagnostics": diagnostics,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-root", "--root", dest="project_root", type=Path, default=Path("."))
    subparsers = parser.add_subparsers(dest="command", required=True)

    list_parser = subparsers.add_parser("list")
    list_parser.add_argument("--path", action="append", default=[])
    list_parser.add_argument("--include-superseded", action="store_true")
    list_parser.add_argument("--json", action="store_true")

    add_parser = subparsers.add_parser("add")
    add_parser.add_argument("--id", required=True)
    add_parser.add_argument("--title", required=True)
    add_parser.add_argument("--severity", choices=SEVERITIES, default="guidance")
    add_parser.add_argument("--touch", action="append", required=True)
    add_parser.add_argument("--author", default="operator")
    add_parser.add_argument("--decided", action="append", default=[])
    add_parser.add_argument("--ruled-out", action="append", default=[])
    add_parser.add_argument("--watch-out", action="append", default=[])
    add_parser.add_argument("--overwrite", action="store_true")

    check_parser = subparsers.add_parser("check")
    check_parser.add_argument("--path", action="append", default=None)
    check_parser.add_argument("--override", action="append", default=[])
    check_parser.add_argument("--graph", type=Path)
    check_parser.add_argument("--json", action="store_true")

    reflect_parser = subparsers.add_parser("reflect-candidates")
    reflect_parser.add_argument("--path", action="append", default=[])
    reflect_parser.add_argument("--decision-log", default="")
    reflect_parser.add_argument("--json", action="store_true")

    args = parser.parse_args()
    if args.command == "list":
        entries, diagnostics = load_zone_memory(args.project_root)
        if args.path:
            matched = match_zone_memory(entries, args.path, include_superseded=args.include_superseded)
            selected = [item["entry"] for item in matched]
        else:
            selected = [e for e in entries if args.include_superseded or e.status == "active"]
        payload = {
            "entries": [entry.to_dict() for entry in selected],
            "diagnostics": diagnostics,
        }
        print(json.dumps(payload, indent=2, ensure_ascii=False))
        return 0

    if args.command == "add":
        today = date.today().isoformat()
        entry = ZoneMemoryEntry(
            id=args.id.strip(),
            title=args.title.strip(),
            severity=args.severity,
            status="active",
            touches=tuple(args.touch),
            author=args.author.strip(),
            created=today,
            updated=today,
            decided=tuple(args.decided),
            ruled_out=tuple(args.ruled_out),
            watch_out=tuple(args.watch_out),
            source_path=f"{MEMORY_DIR_REL}/{args.id.strip()}.md",
            sha256="",
        )
        written = write_zone_memory_entry(args.project_root, entry, overwrite=args.overwrite)
        print(json.dumps({"status": "ok", "path": written.as_posix()}, indent=2))
        return 0

    if args.command == "reflect-candidates":
        report = reflect_candidates(
            args.project_root,
            paths=args.path or None,
            decision_log=args.decision_log or None,
        )
        if args.json:
            print(json.dumps(report, indent=2, ensure_ascii=False))
        else:
            if report["no_new_durable_lesson"]:
                print("Zone Memory Reflection: no new durable lesson")
            else:
                print(f"Zone Memory Reflection Candidates ({len(report['candidates'])}):")
                for cand in report["candidates"]:
                    print(f"  - zone={cand['zone']} touches={cand['suggested_touches']} severity={cand['suggested_severity']}")
        return 0

    overrides = _parse_override_flags(args.override)
    report = run_precommit_check(
        args.project_root,
        changed_paths=args.path,
        overrides=overrides,
        graph_path=args.graph,
    )
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 2 if report["verdict"] == "blocked" else 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError, RuntimeError, ZoneMemoryError) as error:
        print(json.dumps({"status": "error", "reason": type(error).__name__, "message": str(error)}), file=sys.stderr)
        raise SystemExit(1)
