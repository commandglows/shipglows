#!/usr/bin/env python3
"""Manage and audit Atlas-linked per-surface verification harnesses."""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ATLAS_REL = "shipglows_data/workflow/atlas/approved-surfaces.json"
VERIFICATION_DIR_REL = "shipglows_data/workflow/verification"
MAX_FILE_BYTES = 512 * 1024
SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,79}$")
ASSERTION_ID_RE = re.compile(r"^VER-[A-Z0-9-]+-\d{3}$")

# Keep aligned with tools/zone_memory.py SECRET_RE so credentials never enter harness artifacts.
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

REQUIRED_SECTIONS = ("Routes", "Assertions", "Evidence Commands")
STRENGTH_ORDER = {"MUST": 3, "SHOULD": 2, "OPTIONAL": 1}
ASSERTION_LINE_RE = re.compile(
    r"^\s*[-*]\s*(?:\[[ xX]\]\s*)?(VER-[A-Z0-9-]+-\d{3})(?:\s+\[(MUST|SHOULD|OPTIONAL)\])?(?:\s*[:\-]\s*|\s+)(.*)$"
)
WEAK_OR_SKIP_RE = re.compile(
    r"\b(?:skip(?:ped)?|disabled|xfail|todo|tbd|placeholder|noop|pass\s+without)\b",
    re.IGNORECASE,
)
PROTECTED_QUALITIES = {"gold", "diamond"}


class AppVerifyError(ValueError):
    """Typed error for containment, validation, or parsing failures."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class ParsedAssertion:
    """One parsed verification assertion line."""

    assertion_id: str
    strength: str
    body: str
    raw_line: str
    line_no: int


@dataclass(frozen=True)
class ParsedHarness:
    """Parsed verification harness document."""

    rel_path: str
    frontmatter: dict[str, Any]
    sections: dict[str, list[str]]
    assertions: list[ParsedAssertion]
    raw_text: str


def _utc_date() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def normalize_rel_path(raw: str) -> str:
    """Normalize a project-relative POSIX path, rejecting absolute or traversal inputs."""
    cleaned = raw.strip().replace("\\", "/")
    if not cleaned:
        raise AppVerifyError("invalid_path", "Empty path is not allowed.")
    if cleaned.startswith("/") or re.match(r"^[A-Za-z]:", cleaned):
        raise AppVerifyError("path_escape", f"Absolute paths are not allowed: {raw}")
    parts = [part for part in cleaned.split("/") if part not in ("", ".")]
    if not parts or any(part == ".." for part in parts):
        raise AppVerifyError("path_escape", f"Path traversal is not allowed: {raw}")
    return "/".join(parts)


def resolve_contained_path(root: Path, raw_path: str, *, allow_missing: bool = False) -> Path:
    """Resolve a path strictly inside `root` without following symlinks outside `root`."""
    rel = normalize_rel_path(raw_path)
    root_resolved = root.resolve()
    current = root
    for part in rel.split("/"):
        current = current / part
        if current.is_symlink():
            raise AppVerifyError("symlink_rejected", f"Symlink path is not allowed: {rel}")
    resolved = current.resolve()
    try:
        resolved.relative_to(root_resolved)
    except ValueError as exc:
        raise AppVerifyError("path_escape", f"Path escapes project root: {raw_path}") from exc
    if not allow_missing and not current.exists():
        raise AppVerifyError("missing_file", f"File does not exist: {rel}")
    return current


def surface_id_to_slug(raw: str) -> str:
    """Convert an arbitrary surface name or dotted Atlas surface_id to a kebab slug."""
    slug = re.sub(r"[^a-z0-9]+", "-", raw.strip().lower()).strip("-")
    if not SLUG_RE.fullmatch(slug):
        raise AppVerifyError(
            "invalid_slug",
            f"Surface '{raw}' cannot be converted to a valid slug ({SLUG_RE.pattern}).",
        )
    return slug


def _assertion_prefix(slug: str) -> str:
    return slug.upper().replace(".", "-")


def _read_bounded_text(path: Path, rel_label: str) -> str:
    if path.is_symlink():
        raise AppVerifyError("symlink_rejected", f"Symlink file rejected: {rel_label}")
    size = path.stat().st_size
    if size > MAX_FILE_BYTES:
        raise AppVerifyError(
            "file_too_large",
            f"File exceeds {MAX_FILE_BYTES} bytes ({size} bytes): {rel_label}",
        )
    return path.read_text(encoding="utf-8")


def _atomic_write_text(target: Path, content: str) -> None:
    encoded = content.encode("utf-8")
    if len(encoded) > MAX_FILE_BYTES:
        raise AppVerifyError("file_too_large", f"Generated content exceeds {MAX_FILE_BYTES} bytes.")
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="\n",
            dir=str(target.parent),
            prefix=f".{target.name}.",
            suffix=".tmp",
            delete=False,
        ) as handle:
            tmp_path = Path(handle.name)
            handle.write(content)
        os.replace(tmp_path, target)
    except Exception:
        if tmp_path is not None and tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
        raise


def parse_frontmatter_and_body(text: str, rel_label: str) -> tuple[dict[str, Any], str]:
    """Parse minimal YAML frontmatter (scalars and string lists) plus Markdown body."""
    normalized = text.replace("\r\n", "\n")
    if not normalized.startswith("---\n"):
        raise AppVerifyError("missing_frontmatter", f"Missing YAML frontmatter in {rel_label}")
    end_idx = normalized.find("\n---\n", 4)
    if end_idx == -1:
        if normalized.endswith("\n---"):
            end_idx = len(normalized) - 4
            body = ""
        else:
            raise AppVerifyError("missing_frontmatter", f"Unterminated YAML frontmatter in {rel_label}")
    else:
        body = normalized[end_idx + 5 :]

    raw_fm = normalized[4:end_idx]
    data: dict[str, Any] = {}
    current_list_key: str | None = None
    for line in raw_fm.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        list_match = re.match(r"^\s+-\s+(.*)$", line)
        if list_match and current_list_key is not None:
            item = list_match.group(1).strip().strip("\"'")
            data[current_list_key].append(item)
            continue
        kv_match = re.match(r"^([A-Za-z_][A-Za-z0-9_-]*):(?:\s*(.*))?$", line)
        if not kv_match:
            continue
        key, raw_val = kv_match.groups()
        val = (raw_val or "").strip()
        current_list_key = None
        if not val:
            data[key] = []
            current_list_key = key
        elif val.startswith("[") and val.endswith("]"):
            inner = val[1:-1].strip()
            if not inner:
                data[key] = []
            else:
                data[key] = [
                    part.strip().strip("\"'")
                    for part in inner.split(",")
                    if part.strip().strip("\"'")
                ]
        else:
            data[key] = val.strip("\"'")
    return data, body


def parse_harness_text(text: str, rel_label: str) -> ParsedHarness:
    """Parse a verification harness markdown string into frontmatter, sections, and assertions."""
    frontmatter, body = parse_frontmatter_and_body(text, rel_label)
    sections: dict[str, list[str]] = {}
    current_section: str | None = None
    for offset, line in enumerate(body.splitlines(), start=1):
        heading = re.match(r"^##\s+(.*)$", line.strip())
        if heading:
            current_section = heading.group(1).strip()
            sections.setdefault(current_section, [])
        elif current_section is not None:
            sections[current_section].append(line)

    assertions: list[ParsedAssertion] = []
    # Re-scan Assertions section lines with original body line numbers for clear diagnostics.
    in_assertions = False
    for line_no, line in enumerate(body.splitlines(), start=1):
        heading = re.match(r"^##\s+(.*)$", line.strip())
        if heading:
            in_assertions = heading.group(1).strip() == "Assertions"
            continue
        if not in_assertions:
            continue
        match = ASSERTION_LINE_RE.match(line)
        if match:
            aid, strength, desc = match.groups()
            assertions.append(
                ParsedAssertion(
                    assertion_id=aid,
                    strength=strength or "MUST",
                    body=desc.strip(),
                    raw_line=line.rstrip(),
                    line_no=line_no,
                )
            )
    return ParsedHarness(
        rel_path=rel_label,
        frontmatter=frontmatter,
        sections=sections,
        assertions=assertions,
        raw_text=text,
    )


def load_atlas_readonly(root: Path) -> dict[str, Any] | None:
    """Read `approved-surfaces.json` (format_version 2.0) read-only if present."""
    atlas_file = root / ATLAS_REL
    if not atlas_file.exists():
        return None
    resolve_contained_path(root, ATLAS_REL, allow_missing=False)
    raw = _read_bounded_text(atlas_file, ATLAS_REL)
    data = json.loads(raw)
    if not isinstance(data, dict) or data.get("format_version") != "2.0":
        raise AppVerifyError("invalid_atlas", f"{ATLAS_REL} must be a JSON object with format_version '2.0'.")
    return data


def _is_surface_protected(surface: dict[str, Any]) -> bool:
    assessments = surface.get("assessments")
    if not isinstance(assessments, dict):
        return False
    for dim in ("copy", "design", "function"):
        entry = assessments.get(dim)
        if isinstance(entry, dict) and entry.get("quality") in PROTECTED_QUALITIES:
            return True
    return False


def _render_harness(
    slug: str,
    atlas_surface_ids: list[str],
    atlas_function_ids: list[str],
    routes: list[str],
    assertions: list[tuple[str, str, str]],
    evidence_cmds: list[str],
) -> str:
    fm_lines = [
        "---",
        "artifact: verification_harness",
        f"surface_id: {slug}",
        "atlas_surface_ids:",
    ]
    if atlas_surface_ids:
        fm_lines.extend(f'  - "{sid}"' for sid in atlas_surface_ids)
    else:
        fm_lines[-1] = "atlas_surface_ids: []"
    fm_lines.append("atlas_function_ids:")
    if atlas_function_ids:
        fm_lines.extend(f'  - "{fid}"' for fid in atlas_function_ids)
    else:
        fm_lines[-1] = "atlas_function_ids: []"
    fm_lines.extend(
        [
            "status: active",
            f'updated: "{_utc_date()}"',
            "---",
            "",
            f"# Verification Harness: {slug}",
            "",
            "## Routes",
            "",
        ]
    )
    for route in routes:
        fm_lines.append(f"- `{route}`")
    fm_lines.extend(
        [
            "",
            "## Preconditions",
            "",
            "- Application running against test or dev environment with deterministic seed state.",
            "",
            "## Assertions",
            "",
        ]
    )
    for aid, strength, desc in assertions:
        fm_lines.append(f"- [ ] {aid} [{strength}] {desc}")
    fm_lines.extend(
        [
            "",
            "## Evidence Commands",
            "",
            "```text",
            *evidence_cmds,
            "```",
            "",
            "## Anti-Cheat Policy",
            "",
            "- Existing assertions cannot be deleted, skipped, or weakened without an authorized spec change.",
            "",
        ]
    )
    return "\n".join(fm_lines)


def _seed_harness_for_surface(
    slug: str,
    atlas_surface: dict[str, Any] | None,
    functions_by_id: dict[str, dict[str, Any]],
) -> str:
    prefix = _assertion_prefix(slug)
    if atlas_surface is None:
        return _render_harness(
            slug=slug,
            atlas_surface_ids=[],
            atlas_function_ids=[],
            routes=[f"/{slug}"],
            assertions=[
                (
                    f"VER-{prefix}-001",
                    "MUST",
                    f"Surface '{slug}' renders primary user outcome without console errors or layout clipping.",
                )
            ],
            evidence_cmds=[f"python tools/shipglows_app_verify.py validate --surface {slug}"],
        )

    sid = str(atlas_surface.get("surface_id", slug))
    label = str(atlas_surface.get("label") or sid)
    raw_routes = atlas_surface.get("route_patterns") or []
    routes = [str(r) for r in raw_routes if isinstance(r, str) and r.strip()] or ["/"]
    fids = [str(f) for f in (atlas_surface.get("function_ids") or []) if isinstance(f, str) and f.strip()]
    protected_tag = " [PROTECTED]" if _is_surface_protected(atlas_surface) else ""
    assertions: list[tuple[str, str, str]] = [
        (
            f"VER-{prefix}-001",
            "MUST",
            f"Atlas surface '{sid}' ({label}){protected_tag} renders visible content on route '{routes[0]}' across representative and minimum viewports.",
        )
    ]
    idx = 2
    for fid in fids:
        fn = functions_by_id.get(fid, {})
        fn_label = str(fn.get("label") or fid)
        if fn.get("operator_observable", True):
            assertions.append(
                (
                    f"VER-{prefix}-{idx:03d}",
                    "MUST",
                    f"Atlas function '{fid}' ({fn_label}) completes observable end-to-end outcome cleanly.",
                )
            )
            idx += 1
    return _render_harness(
        slug=slug,
        atlas_surface_ids=[sid],
        atlas_function_ids=fids,
        routes=routes,
        assertions=assertions,
        evidence_cmds=[f"python tools/shipglows_app_verify.py validate --surface {slug}"],
    )


def cmd_scaffold(args: argparse.Namespace) -> dict[str, Any]:
    root = Path(args.project_root)
    atlas = load_atlas_readonly(root)
    functions_by_id: dict[str, dict[str, Any]] = {}
    surfaces_by_id: dict[str, dict[str, Any]] = {}
    if atlas is not None:
        for fn in atlas.get("functions") or []:
            if isinstance(fn, dict) and fn.get("function_id"):
                functions_by_id[str(fn["function_id"])] = fn
        for surf in atlas.get("surfaces") or []:
            if isinstance(surf, dict) and surf.get("surface_id"):
                surfaces_by_id[str(surf["surface_id"])] = surf

    targets: list[tuple[str, dict[str, Any] | None]] = []
    if args.from_atlas:
        if atlas is None:
            raise AppVerifyError("atlas_missing", f"Cannot run --from-atlas: missing {ATLAS_REL}.")
        for sid, surf in surfaces_by_id.items():
            targets.append((surface_id_to_slug(sid), surf))
    elif args.surface:
        slug = surface_id_to_slug(args.surface)
        matched = next(
            (surf for sid, surf in surfaces_by_id.items() if sid == args.surface or surface_id_to_slug(sid) == slug),
            None,
        )
        targets.append((slug, matched))
    else:
        raise AppVerifyError("missing_argument", "Pass --surface <slug> or --from-atlas.")

    created: list[str] = []
    skipped_existing: list[str] = []
    for slug, atlas_surface in targets:
        rel_path = f"{VERIFICATION_DIR_REL}/{slug}.md"
        dest = resolve_contained_path(root, rel_path, allow_missing=True)
        if dest.exists() and not args.force:
            skipped_existing.append(rel_path)
            continue
        rendered = _seed_harness_for_surface(slug, atlas_surface, functions_by_id)
        if SECRET_RE.search(rendered):
            raise AppVerifyError("secret_detected", f"Refusing to write secret-like content to {rel_path}.")
        _atomic_write_text(dest, rendered)
        created.append(rel_path)

    return {
        "ok": True,
        "command": "scaffold",
        "created": created,
        "skipped_existing": skipped_existing,
        "atlas_used": atlas is not None,
    }


def _iter_harness_files(root: Path, surface: str | None = None) -> list[tuple[str, Path]]:
    if surface is not None:
        slug = surface_id_to_slug(surface)
        rel = f"{VERIFICATION_DIR_REL}/{slug}.md"
        path = resolve_contained_path(root, rel, allow_missing=False)
        return [(rel, path)]
    vdir = root / VERIFICATION_DIR_REL
    if not vdir.exists():
        return []
    resolve_contained_path(root, VERIFICATION_DIR_REL, allow_missing=False)
    results: list[tuple[str, Path]] = []
    for entry in sorted(vdir.iterdir()):
        if entry.is_symlink():
            raise AppVerifyError("symlink_rejected", f"Symlink file rejected in verification dir: {entry.name}")
        if entry.is_file() and entry.suffix == ".md":
            rel = f"{VERIFICATION_DIR_REL}/{entry.name}"
            resolve_contained_path(root, rel, allow_missing=False)
            results.append((rel, entry))
    return results


def validate_harness_text(text: str, rel_label: str, expected_slug: str | None = None) -> tuple[ParsedHarness | None, list[str]]:
    """Validate one harness string and return `(parsed_harness, errors)`."""
    errors: list[str] = []
    if SECRET_RE.search(text):
        errors.append(f"{rel_label}: potential secret/credential detected in harness content")
    try:
        parsed = parse_harness_text(text, rel_label)
    except AppVerifyError as exc:
        errors.append(str(exc))
        return None, errors

    fm = parsed.frontmatter
    if fm.get("artifact") != "verification_harness":
        errors.append(f"{rel_label}: frontmatter artifact must be 'verification_harness'")
    surface_id = str(fm.get("surface_id") or "")
    if not SLUG_RE.fullmatch(surface_id):
        errors.append(f"{rel_label}: frontmatter surface_id must match {SLUG_RE.pattern}")
    elif expected_slug is not None and surface_id != expected_slug:
        errors.append(f"{rel_label}: frontmatter surface_id '{surface_id}' must match filename stem '{expected_slug}'")

    for key in ("atlas_surface_ids", "atlas_function_ids"):
        if not isinstance(fm.get(key), list):
            errors.append(f"{rel_label}: frontmatter '{key}' must be a YAML list")

    for section in REQUIRED_SECTIONS:
        lines = parsed.sections.get(section)
        if lines is None or not any(line.strip() for line in lines):
            errors.append(f"{rel_label}: missing or empty section '## {section}'")

    if not parsed.assertions:
        errors.append(f"{rel_label}: '## Assertions' must define at least one 'VER-<SURFACE>-NNN' assertion")

    seen_ids: set[str] = set()
    for item in parsed.assertions:
        if not ASSERTION_ID_RE.fullmatch(item.assertion_id):
            errors.append(f"{rel_label}:{item.line_no}: malformed assertion ID '{item.assertion_id}'")
        if item.assertion_id in seen_ids:
            errors.append(f"{rel_label}:{item.line_no}: duplicate assertion ID '{item.assertion_id}'")
        seen_ids.add(item.assertion_id)
        if not item.body:
            errors.append(f"{rel_label}:{item.line_no}: assertion '{item.assertion_id}' cannot have an empty body")
        elif WEAK_OR_SKIP_RE.search(item.body):
            errors.append(
                f"{rel_label}:{item.line_no}: assertion '{item.assertion_id}' contains disallowed skip/placeholder marker"
            )
    return parsed, errors


def cmd_validate(args: argparse.Namespace) -> dict[str, Any]:
    root = Path(args.project_root)
    files = _iter_harness_files(root, args.surface)
    all_errors: list[str] = []
    validated: list[dict[str, Any]] = []
    for rel, path in files:
        text = _read_bounded_text(path, rel)
        parsed, errors = validate_harness_text(text, rel, expected_slug=path.stem)
        all_errors.extend(errors)
        validated.append(
            {
                "file": rel,
                "valid": len(errors) == 0,
                "assertions": len(parsed.assertions) if parsed else 0,
            }
        )
    return {
        "ok": len(all_errors) == 0,
        "command": "validate",
        "files_checked": len(files),
        "validated": validated,
        "errors": all_errors,
    }


def cmd_sync_check(args: argparse.Namespace) -> dict[str, Any]:
    root = Path(args.project_root)
    atlas = load_atlas_readonly(root)
    if atlas is None:
        ok = not args.require_atlas
        return {
            "ok": ok,
            "command": "sync-check",
            "atlas_present": False,
            "uncovered_protected_surfaces": [],
            "uncovered_surfaces": [],
            "uncovered_functions": [],
            "stale_atlas_refs": [],
            "errors": [] if ok else [f"Missing required Atlas file: {ATLAS_REL}"],
        }

    atlas_surfaces = {
        str(s["surface_id"]): s
        for s in (atlas.get("surfaces") or [])
        if isinstance(s, dict) and s.get("surface_id")
    }
    atlas_functions = {
        str(f["function_id"]): f
        for f in (atlas.get("functions") or [])
        if isinstance(f, dict) and f.get("function_id")
    }

    covered_surfaces: set[str] = set()
    covered_functions: set[str] = set()
    stale_refs: list[str] = []
    for rel, path in _iter_harness_files(root):
        parsed = parse_harness_text(_read_bounded_text(path, rel), rel)
        for sid in parsed.frontmatter.get("atlas_surface_ids") or []:
            if sid not in atlas_surfaces:
                stale_refs.append(f"{rel}: unknown atlas_surface_id '{sid}'")
            else:
                covered_surfaces.add(sid)
        for fid in parsed.frontmatter.get("atlas_function_ids") or []:
            if fid not in atlas_functions:
                stale_refs.append(f"{rel}: unknown atlas_function_id '{fid}'")
            else:
                covered_functions.add(fid)

    uncovered_protected = [
        sid
        for sid, surf in sorted(atlas_surfaces.items())
        if _is_surface_protected(surf) and sid not in covered_surfaces
    ]
    uncovered_surfaces = [sid for sid in sorted(atlas_surfaces) if sid not in covered_surfaces]
    uncovered_functions = [
        fid
        for fid, fn in sorted(atlas_functions.items())
        if fn.get("operator_observable", True) and fid not in covered_functions
    ]

    errors: list[str] = list(stale_refs)
    if uncovered_protected:
        errors.append(
            "Uncovered protected (gold/diamond) Atlas surfaces: " + ", ".join(uncovered_protected)
        )
    if args.strict and uncovered_surfaces:
        errors.append("Uncovered Atlas surfaces (--strict): " + ", ".join(uncovered_surfaces))

    return {
        "ok": len(errors) == 0,
        "command": "sync-check",
        "atlas_present": True,
        "uncovered_protected_surfaces": uncovered_protected,
        "uncovered_surfaces": uncovered_surfaces,
        "uncovered_functions": uncovered_functions,
        "stale_atlas_refs": stale_refs,
        "errors": errors,
    }


def _compare_harness_versions(
    rel_label: str,
    before_text: str | None,
    after_text: str | None,
) -> tuple[list[str], list[str], list[str]]:
    """Return `(hard_errors, relaxations, warnings)` comparing baseline vs candidate harness."""
    hard_errors: list[str] = []
    relaxations: list[str] = []
    warnings: list[str] = []
    if before_text is not None and after_text is None:
        relaxations.append(f"{rel_label}: verification harness file was deleted")
        return hard_errors, relaxations, warnings
    if before_text is None and after_text is not None:
        _, errs = validate_harness_text(after_text, rel_label)
        hard_errors.extend(errs)
        return hard_errors, relaxations, warnings
    if before_text is None or after_text is None:
        return hard_errors, relaxations, warnings

    before_parsed = parse_harness_text(before_text, f"{rel_label}@before")
    after_parsed, after_errs = validate_harness_text(after_text, rel_label)
    for err in after_errs:
        if "disallowed skip/placeholder marker" in err:
            relaxations.append(err)
        else:
            hard_errors.append(err)
    if after_parsed is None:
        return hard_errors, relaxations, warnings

    after_by_id = {a.assertion_id: a for a in after_parsed.assertions}
    for prev in before_parsed.assertions:
        curr = after_by_id.get(prev.assertion_id)
        if curr is None:
            relaxations.append(f"{rel_label}: assertion '{prev.assertion_id}' was removed")
            continue
        prev_rank = STRENGTH_ORDER.get(prev.strength, 3)
        curr_rank = STRENGTH_ORDER.get(curr.strength, 3)
        if curr_rank < prev_rank:
            relaxations.append(
                f"{rel_label}: assertion '{prev.assertion_id}' downgraded from [{prev.strength}] to [{curr.strength}]"
            )
        if WEAK_OR_SKIP_RE.search(curr.body) and not WEAK_OR_SKIP_RE.search(prev.body):
            relaxations.append(
                f"{rel_label}: assertion '{prev.assertion_id}' weakened with skip/placeholder marker"
            )
        if len(curr.body.strip()) < max(8, len(prev.body.strip()) // 2):
            relaxations.append(
                f"{rel_label}: assertion '{prev.assertion_id}' body materially truncated/weakened"
            )
    prev_ids = {p.assertion_id for p in before_parsed.assertions}
    added = [a.assertion_id for a in after_parsed.assertions if a.assertion_id not in prev_ids]
    if added:
        warnings.append(f"{rel_label}: added assertions {', '.join(added)}")
    return hard_errors, relaxations, warnings


def _git(root: Path, *git_args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(root), *git_args],
        text=True,
        encoding="utf-8",
        capture_output=True,
        check=False,
    )


def _git_show_text(root: Path, ref: str, rel_path: str) -> str | None:
    res = _git(root, "show", f"{ref}:{rel_path}")
    if res.returncode != 0:
        return None
    return res.stdout


def cmd_audit_diff(args: argparse.Namespace) -> dict[str, Any]:
    root = Path(args.project_root)
    authorized_spec: str | None = None
    if args.allow_spec_change:
        spec_path = resolve_contained_path(root, args.allow_spec_change, allow_missing=False)
        if spec_path.suffix.lower() != ".md" or not spec_path.is_file():
            raise AppVerifyError("invalid_spec_path", f"--allow-spec-change must point to an existing Markdown spec: {args.allow_spec_change}")
        authorized_spec = normalize_rel_path(args.allow_spec_change)

    hard_errors: list[str] = []
    relaxations: list[str] = []
    warnings: list[str] = []
    checked_files: list[str] = []

    if args.before or args.after:
        if not (args.before and args.after):
            raise AppVerifyError("missing_argument", "Both --before and --after must be provided together.")
        before_path = resolve_contained_path(root, args.before, allow_missing=False)
        after_path = resolve_contained_path(root, args.after, allow_missing=False)
        before_rel = normalize_rel_path(args.before)
        after_rel = normalize_rel_path(args.after)
        checked_files.append(after_rel)
        he, rl, w = _compare_harness_versions(
            after_rel,
            _read_bounded_text(before_path, before_rel),
            _read_bounded_text(after_path, after_rel),
        )
        hard_errors.extend(he)
        relaxations.extend(rl)
        warnings.extend(w)
    else:
        base_ref = args.base or "HEAD"
        diff_args = ["diff", "--name-status", base_ref]
        if args.head:
            diff_args.append(args.head)
        diff_args.extend(["--", VERIFICATION_DIR_REL])
        res = _git(root, *diff_args)
        if res.returncode != 0:
            raise AppVerifyError("git_diff_failed", res.stderr.strip() or f"git diff failed for {base_ref}")
        for line in res.stdout.splitlines():
            if not line.strip():
                continue
            parts = line.split("\t")
            status = parts[0]
            rel = parts[-1].replace("\\", "/")
            if not rel.endswith(".md"):
                continue
            checked_files.append(rel)
            if status.startswith("R"):
                old_rel = parts[1].replace("\\", "/")
                before_text = _git_show_text(root, base_ref, old_rel)
            else:
                before_text = None if status.startswith("A") else _git_show_text(root, base_ref, rel)

            if status.startswith("D"):
                after_text = None
            elif args.head:
                after_text = _git_show_text(root, args.head, rel)
            else:
                disk_path = resolve_contained_path(root, rel, allow_missing=False)
                after_text = _read_bounded_text(disk_path, rel)
            he, rl, w = _compare_harness_versions(rel, before_text, after_text)
            hard_errors.extend(he)
            relaxations.extend(rl)
            warnings.extend(w)

    # Spec authorization permits intentional assertion removal/downgrade, never secret leaks or corrupt frontmatter.
    if authorized_spec and relaxations:
        warnings.extend(f"[AUTHORIZED BY SPEC {authorized_spec}] {r}" for r in relaxations)
        relaxations = []
    violations = hard_errors + relaxations

    return {
        "ok": len(violations) == 0,
        "command": "audit-diff",
        "files_checked": checked_files,
        "authorized_spec": authorized_spec,
        "violations": violations,
        "warnings": warnings,
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-root", default=".", help="Project root directory (default: .)")
    parser.add_argument("--format", choices=("text", "json"), default="text", help="Output format")
    sub = parser.add_subparsers(dest="subcommand", required=True)

    p_scaffold = sub.add_parser("scaffold", help="Generate starter per-surface verification harness")
    p_scaffold.add_argument("--surface", help="Target surface slug or Atlas surface_id")
    p_scaffold.add_argument("--from-atlas", action="store_true", help="Scaffold missing harnesses for all Atlas surfaces")
    p_scaffold.add_argument("--force", action="store_true", help="Overwrite existing harnesses")

    p_validate = sub.add_parser("validate", help="Validate verification harness files")
    p_validate.add_argument("--surface", help="Validate only one surface slug")

    p_sync = sub.add_parser("sync-check", help="Check harness alignment against approved-surfaces.json")
    p_sync.add_argument("--require-atlas", action="store_true", help="Fail if approved-surfaces.json is absent")
    p_sync.add_argument("--strict", action="store_true", help="Fail on any uncovered Atlas surface")

    p_audit = sub.add_parser("audit-diff", help="Anti-cheat regression check across changed harnesses")
    p_audit.add_argument("--base", default="HEAD", help="Git base ref (default: HEAD)")
    p_audit.add_argument("--head", help="Optional Git head ref (default: working tree)")
    p_audit.add_argument("--before", help="Explicit baseline harness file path (project-relative)")
    p_audit.add_argument("--after", help="Explicit candidate harness file path (project-relative)")
    p_audit.add_argument("--allow-spec-change", help="Existing project-relative spec authorizing relaxation/removal")

    return parser


def _print_result(payload: dict[str, Any], fmt: str) -> None:
    if fmt == "json":
        print(json.dumps(payload, indent=2))
        return
    cmd = payload.get("command", "app-verify")
    status = "OK" if payload.get("ok") else "FAILED"
    print(f"shipglows_app_verify {cmd}: {status}")
    for key in ("created", "skipped_existing", "errors", "violations", "warnings", "uncovered_protected_surfaces", "stale_atlas_refs"):
        vals = payload.get(key)
        if vals:
            for item in vals:
                print(f"  - {key}: {item}")


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        dispatch = {
            "scaffold": cmd_scaffold,
            "validate": cmd_validate,
            "sync-check": cmd_sync_check,
            "audit-diff": cmd_audit_diff,
        }
        payload = dispatch[args.subcommand](args)
    except AppVerifyError as exc:
        err_payload = {"ok": False, "error_code": exc.code, "error": str(exc)}
        if args.format == "json":
            print(json.dumps(err_payload, indent=2))
        else:
            print(f"ERROR [{exc.code}]: {exc}", file=sys.stderr)
        return 1
    _print_result(payload, args.format)
    return 0 if payload.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
