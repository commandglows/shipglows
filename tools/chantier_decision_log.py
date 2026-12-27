#!/usr/bin/env python3
"""Manage compact 8-column append-only TSV decision logs for long chantiers."""

from __future__ import annotations

import argparse
import json
import os
import re
import stat
import sys
import tempfile
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

COLUMNS = (
    "ts_utc",
    "phase",
    "step_id",
    "action",
    "status",
    "hypothesis_or_premise",
    "decision_or_skip_reason",
    "evidence_ref",
)
VALID_STATUSES = (
    "planned",
    "in_progress",
    "done",
    "failed",
    "skipped",
    "premise_challenged",
    "blocked",
)
SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,79}$")
TS_UTC_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
MAX_FILE_BYTES = 2 * 1024 * 1024

# Keep aligned with tools/zone_memory.py SECRET_RE so credentials never enter decision logs.
SECRET_RE = re.compile(
    r"(?:"
    r"\b(?:(?:sk_live_|sk_test_|rk_live_|rk_test_)[A-Za-z0-9_]{10,}|ghp_[A-Za-z0-9]{20,}|gho_[A-Za-z0-9]{20,}|"
    r"github_pat_[A-Za-z0-9_]{20,}|AKIA[0-9A-Z]{16}|xox[baprs]-[0-9A-Za-z-]{10,}|"
    r"AIza[0-9A-Za-z_-]{30,}|sg_(?:live|test|hook|pat|sec)_[A-Za-z0-9_-]{16,}|whsec_[A-Za-z0-9]{16,})\b"
    r"|-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----"
    r"|\b(?:password|passwd|api[_-]?key|secret|bearer|token)\s*[:=]\s*['\"]?[A-Za-z0-9_./+=-]{8,}"
    r"|(?:https?|wss?|ftps?|sftp|postgres(?:ql)?|mysql|mariadb|mongodb(?:\+srv)?|rediss?|amqps?|libsql|mssql|sqlserver|ldaps?|smtps?|imaps?)://[^:@/\s]*:[^@/\s]+@[^\s]+"
    r")",
    re.IGNORECASE,
)


def _is_reparse_or_symlink(path: Path) -> bool:
    try:
        if path.is_symlink():
            return True
        if hasattr(path, "is_junction") and path.is_junction():
            return True
        if os.name == "nt":
            st = os.lstat(path)
            return bool(getattr(st, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400))
    except OSError:
        return False
    return False


class DecisionLogError(ValueError):
    """Typed error for TSV schema, containment, or safety violations."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class LogRow:
    """One parsed 8-column decision log entry."""

    line_no: int
    ts_utc: str
    phase: str
    step_id: str
    action: str
    status: str
    hypothesis_or_premise: str
    decision_or_skip_reason: str
    evidence_ref: str


def _now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _norm_key(text: str) -> str:
    return " ".join(text.strip().lower().split())


def normalize_rel_path(raw: str) -> str:
    """Normalize a project-relative POSIX path, rejecting absolute or traversal inputs."""
    cleaned = raw.strip().replace("\\", "/")
    if not cleaned:
        raise DecisionLogError("invalid_path", "Empty path is not allowed.")
    if cleaned.startswith("/") or re.match(r"^[A-Za-z]:", cleaned):
        raise DecisionLogError("path_escape", f"Absolute paths are not allowed: {raw}")
    parts = [part for part in cleaned.split("/") if part not in ("", ".")]
    if not parts or any(part == ".." for part in parts):
        raise DecisionLogError("path_escape", f"Path traversal is not allowed: {raw}")
    return "/".join(parts)


def resolve_contained_path(root: Path, raw_path: str, *, allow_missing: bool = False) -> Path:
    """Resolve `raw_path` strictly inside `root`, rejecting escaping or symlink segments."""
    rel = normalize_rel_path(raw_path)
    root_resolved = root.resolve()
    current = root
    for part in rel.split("/"):
        current = current / part
        if _is_reparse_or_symlink(current):
            raise DecisionLogError("symlink_rejected", f"Symlink path is not allowed: {rel}")
    resolved = current.resolve()
    try:
        resolved.relative_to(root_resolved)
    except ValueError as exc:
        raise DecisionLogError("path_escape", f"Path escapes project root: {raw_path}") from exc
    if not allow_missing and not current.exists():
        raise DecisionLogError("missing_file", f"Decision log does not exist: {rel}")
    return current


def resolve_log_rel_path(args: argparse.Namespace) -> str:
    """Resolve canonical TSV log path from `--log` or `--mode` + `--run-id`/`--slug`."""
    if getattr(args, "log", None):
        rel = normalize_rel_path(args.log)
        if not rel.endswith(".tsv"):
            raise DecisionLogError("invalid_path", f"Decision log must have .tsv extension: {rel}")
        return rel
    mode = getattr(args, "mode", None)
    if mode in ("blitz", "auto"):
        run_id = getattr(args, "run_id", None) or getattr(args, "slug", None)
        if not run_id or not SLUG_RE.fullmatch(run_id):
            raise DecisionLogError("invalid_slug", f"--run-id must match {SLUG_RE.pattern}")
        return f".shipglows-blitz/decisions/{run_id}.tsv"
    if mode == "chantier":
        slug = getattr(args, "slug", None) or getattr(args, "run_id", None)
        if not slug or not SLUG_RE.fullmatch(slug):
            raise DecisionLogError("invalid_slug", f"--slug must match {SLUG_RE.pattern}")
        return f"shipglows_data/workflow/history/{slug}.decisions.tsv"
    raise DecisionLogError("missing_argument", "Provide --log <rel-path> or --mode blitz|auto|chantier with --run-id/--slug.")


def _validate_cell(name: str, value: str) -> str:
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in value):
        raise DecisionLogError("control_char", f"Field '{name}' cannot contain tabs, newlines, or control characters.")
    if SECRET_RE.search(value):
        raise DecisionLogError("secret_detected", f"Field '{name}' appears to contain a secret or credential.")
    return value


def _validate_row_semantics(row: LogRow) -> None:
    if not TS_UTC_RE.fullmatch(row.ts_utc):
        raise DecisionLogError("invalid_timestamp", f"Line {row.line_no}: ts_utc must be ISO-8601 UTC YYYY-MM-DDTHH:MM:SSZ, got '{row.ts_utc}'.")
    if row.status not in VALID_STATUSES:
        raise DecisionLogError("invalid_status", f"Line {row.line_no}: invalid status '{row.status}'.")
    for field_name in ("phase", "step_id", "action"):
        if not getattr(row, field_name).strip():
            raise DecisionLogError("empty_required_field", f"Line {row.line_no}: '{field_name}' cannot be empty.")
    if row.status == "skipped":
        reason = row.decision_or_skip_reason.strip()
        if not reason.lower().startswith("skip:") or not reason[5:].strip():
            raise DecisionLogError(
                "missing_skip_reason",
                f"Line {row.line_no}: status=skipped requires decision_or_skip_reason='skip: <concrete reason>'.",
            )
    if row.status == "premise_challenged":
        if not row.hypothesis_or_premise.strip() or not row.decision_or_skip_reason.strip():
            raise DecisionLogError(
                "incomplete_premise_challenge",
                f"Line {row.line_no}: status=premise_challenged requires hypothesis_or_premise and decision_or_skip_reason.",
            )


def _atomic_write_text(target: Path, content: str) -> None:
    encoded = content.encode("utf-8")
    if len(encoded) > MAX_FILE_BYTES:
        raise DecisionLogError("file_too_large", f"Decision log exceeds {MAX_FILE_BYTES} bytes.")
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
        if _is_reparse_or_symlink(target):
            raise DecisionLogError("symlink_rejected", f"Symlink file rejected: {target}")
        os.replace(tmp_path, target)
    except Exception:
        if tmp_path is not None and tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
        raise


def _read_and_parse_log(path: Path, rel_label: str) -> tuple[str, list[LogRow]]:
    if _is_reparse_or_symlink(path):
        raise DecisionLogError("symlink_rejected", f"Symlink file rejected: {rel_label}")
    size = path.stat().st_size
    if size > MAX_FILE_BYTES:
        raise DecisionLogError("file_too_large", f"Decision log exceeds {MAX_FILE_BYTES} bytes: {rel_label}")
    raw = path.read_text(encoding="utf-8").replace("\r\n", "\n")
    if SECRET_RE.search(raw):
        raise DecisionLogError("secret_detected", f"Potential secret detected inside {rel_label}")
    lines = [ln for ln in raw.splitlines() if ln.strip() != ""]
    if not lines:
        raise DecisionLogError("invalid_header", f"Empty TSV decision log (missing header): {rel_label}")
    header = tuple(lines[0].split("\t"))
    if header != COLUMNS:
        raise DecisionLogError(
            "invalid_header",
            f"Invalid TSV header in {rel_label}; expected {list(COLUMNS)}, got {list(header)}.",
        )
    rows: list[LogRow] = []
    for line_no, line in enumerate(lines[1:], start=2):
        parts = line.split("\t")
        if len(parts) != len(COLUMNS):
            raise DecisionLogError(
                "invalid_columns",
                f"{rel_label}:{line_no}: expected {len(COLUMNS)} tab-separated columns, got {len(parts)}.",
            )
        for col_name, cell in zip(COLUMNS, parts):
            _validate_cell(col_name, cell)
        row = LogRow(line_no=line_no, **dict(zip(COLUMNS, parts)))
        _validate_row_semantics(row)
        rows.append(row)
    return raw if raw.endswith("\n") else raw + "\n", rows


def detect_premise_loops(rows: list[LogRow]) -> list[dict[str, Any]]:
    """Detect active 2+ consecutive failure streaks sharing step/hypothesis without reset."""
    step_hyp_streaks: dict[tuple[str, str], dict[str, Any]] = {}
    hyp_streaks: dict[str, dict[str, Any]] = {}

    for row in rows:
        step_k = _norm_key(row.step_id)
        hyp_k = _norm_key(row.hypothesis_or_premise)
        if row.status == "failed":
            pair_key = (step_k, hyp_k)
            entry = step_hyp_streaks.setdefault(
                pair_key,
                {
                    "scope": "step_hypothesis",
                    "step_id": row.step_id,
                    "hypothesis_or_premise": row.hypothesis_or_premise,
                    "consecutive_failures": 0,
                    "last_line": row.line_no,
                },
            )
            entry["consecutive_failures"] += 1
            entry["last_line"] = row.line_no
            if hyp_k:
                h_entry = hyp_streaks.setdefault(
                    hyp_k,
                    {
                        "scope": "hypothesis",
                        "step_id": row.step_id,
                        "hypothesis_or_premise": row.hypothesis_or_premise,
                        "consecutive_failures": 0,
                        "last_line": row.line_no,
                    },
                )
                h_entry["consecutive_failures"] += 1
                h_entry["step_id"] = row.step_id
                h_entry["last_line"] = row.line_no
        elif row.status in ("premise_challenged", "done"):
            for k in list(step_hyp_streaks):
                if k[0] == step_k or (hyp_k and k[1] == hyp_k):
                    del step_hyp_streaks[k]
            if hyp_k and hyp_k in hyp_streaks:
                del hyp_streaks[hyp_k]

    loops: list[dict[str, Any]] = []
    seen_hyps: set[tuple[str, str]] = set()
    for item in step_hyp_streaks.values():
        if item["consecutive_failures"] >= 2:
            loops.append(item)
            seen_hyps.add((_norm_key(item["step_id"]), _norm_key(item["hypothesis_or_premise"])))
    for h_key, item in hyp_streaks.items():
        if item["consecutive_failures"] >= 2:
            if not any(hk == h_key for _, hk in seen_hyps):
                loops.append(item)
    return loops


def cmd_init(args: argparse.Namespace) -> dict[str, Any]:
    root = Path(args.project_root)
    rel = resolve_log_rel_path(args)
    target = resolve_contained_path(root, rel, allow_missing=True)
    header_line = "\t".join(COLUMNS) + "\n"
    if target.exists():
        _read_and_parse_log(target, rel)
        return {"ok": True, "command": "init", "log_path": rel, "created": False}
    _atomic_write_text(target, header_line)
    return {"ok": True, "command": "init", "log_path": rel, "created": True}


def cmd_append(args: argparse.Namespace) -> dict[str, Any]:
    root = Path(args.project_root)
    rel = resolve_log_rel_path(args)
    target = resolve_contained_path(root, rel, allow_missing=False)
    existing_text, existing_rows = _read_and_parse_log(target, rel)

    ts_utc = args.ts_utc or _now_utc()
    cells = {
        "ts_utc": ts_utc,
        "phase": args.phase,
        "step_id": args.step_id,
        "action": args.action,
        "status": args.status,
        "hypothesis_or_premise": args.hypothesis or "",
        "decision_or_skip_reason": args.reason or "",
        "evidence_ref": args.evidence or "",
    }
    for name, val in cells.items():
        _validate_cell(name, val)
    new_row = LogRow(line_no=len(existing_rows) + 2, **cells)
    _validate_row_semantics(new_row)

    new_line = "\t".join(cells[col] for col in COLUMNS) + "\n"
    _atomic_write_text(target, existing_text + new_line)

    all_rows = existing_rows + [new_row]
    loops = detect_premise_loops(all_rows)
    return {
        "ok": True,
        "command": "append",
        "log_path": rel,
        "row_count": len(all_rows),
        "attack_premise_required": bool(loops),
        "premise_loops": loops,
    }


def _summary_payload(cmd: str, rel: str, rows: list[LogRow], *, strict_loops: bool = False) -> dict[str, Any]:
    loops = detect_premise_loops(rows)
    by_status = dict(Counter(r.status for r in rows))
    by_phase = dict(Counter(r.phase for r in rows))
    skips = [
        {
            "line_no": r.line_no,
            "step_id": r.step_id,
            "reason": r.decision_or_skip_reason,
        }
        for r in rows
        if r.status == "skipped"
    ]
    attack_required = bool(loops)
    ok = not (strict_loops and attack_required)
    return {
        "ok": ok,
        "command": cmd,
        "log_path": rel,
        "row_count": len(rows),
        "by_status": by_status,
        "by_phase": by_phase,
        "skips": skips,
        "premise_loops": loops,
        "attack_premise_required": attack_required,
    }


def cmd_validate(args: argparse.Namespace) -> dict[str, Any]:
    root = Path(args.project_root)
    rel = resolve_log_rel_path(args)
    target = resolve_contained_path(root, rel, allow_missing=False)
    _, rows = _read_and_parse_log(target, rel)
    return _summary_payload("validate", rel, rows, strict_loops=args.strict_loops)


def cmd_summary(args: argparse.Namespace) -> dict[str, Any]:
    root = Path(args.project_root)
    rel = resolve_log_rel_path(args)
    target = resolve_contained_path(root, rel, allow_missing=False)
    _, rows = _read_and_parse_log(target, rel)
    return _summary_payload("summary", rel, rows, strict_loops=False)


def _add_log_locator_args(subparser: argparse.ArgumentParser) -> None:
    subparser.add_argument("--log", help="Project-relative .tsv path")
    subparser.add_argument("--mode", choices=("blitz", "auto", "chantier"), help="Canonical log location mode")
    subparser.add_argument("--run-id", help="Run slug for blitz/auto modes")
    subparser.add_argument("--slug", help="Chantier slug for chantier mode")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-root", default=".", help="Project root directory (default: .)")
    parser.add_argument("--format", choices=("text", "json"), default="text", help="Output format")
    sub = parser.add_subparsers(dest="subcommand", required=True)

    p_init = sub.add_parser("init", help="Initialize an 8-column TSV decision log")
    _add_log_locator_args(p_init)

    p_append = sub.add_parser("append", help="Append one validated row to the decision log")
    _add_log_locator_args(p_append)
    p_append.add_argument("--phase", required=True)
    p_append.add_argument("--step-id", required=True)
    p_append.add_argument("--action", required=True)
    p_append.add_argument("--status", required=True, choices=VALID_STATUSES)
    p_append.add_argument("--hypothesis", default="", help="hypothesis_or_premise value")
    p_append.add_argument("--reason", default="", help="decision_or_skip_reason value")
    p_append.add_argument("--evidence", default="", help="evidence_ref value")
    p_append.add_argument("--ts-utc", default="", help="Optional explicit UTC timestamp YYYY-MM-DDTHH:MM:SSZ")

    p_val = sub.add_parser("validate", help="Validate TSV decision log schema, safety, and premise loops")
    _add_log_locator_args(p_val)
    p_val.add_argument("--strict-loops", action="store_true", help="Exit 1 when an unchallenged 2+ failure loop exists")

    p_sum = sub.add_parser("summary", help="Summarize decision log status counts and loops")
    _add_log_locator_args(p_sum)

    return parser


def _print_result(payload: dict[str, Any], fmt: str) -> None:
    if fmt == "json":
        print(json.dumps(payload, indent=2))
        return
    cmd = payload.get("command", "decision-log")
    status = "OK" if payload.get("ok") else "FAILED"
    print(f"chantier_decision_log {cmd}: {status} ({payload.get('log_path')})")
    if "row_count" in payload:
        print(f"  rows: {payload['row_count']}")
    if payload.get("attack_premise_required"):
        print("  WARNING: attack_premise_required=True (2+ consecutive failures sharing premise; challenge hypothesis before retry)")
        for loop in payload.get("premise_loops", []):
            print(
                f"    - step={loop['step_id']} failures={loop['consecutive_failures']} premise={loop['hypothesis_or_premise']}"
            )


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        dispatch = {
            "init": cmd_init,
            "append": cmd_append,
            "validate": cmd_validate,
            "summary": cmd_summary,
        }
        payload = dispatch[args.subcommand](args)
    except DecisionLogError as exc:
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
