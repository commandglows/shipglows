#!/usr/bin/env python3
"""Deterministic bilingual (FR/EN) editorial anti-slop prose probe."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

MAX_FILE_BYTES = 1024 * 1024
PROSE_EXTENSIONS = frozenset({".md", ".mdx", ".txt", ".astro"})
SKIP_DIRS = frozenset({".git", "node_modules", "dist", "build", ".venv", "__pycache__"})
ALLOW_COMMENT_RE = re.compile(r"<!--\s*editorial-anti-slop:\s*allow\b[^>]*-->", re.IGNORECASE)
INLINE_CODE_RE = re.compile(r"`[^`\n]+`")
FENCE_RE = re.compile(r"^\s*(`{3,}|~{3,})")


class EditorialProbeError(ValueError):
    """Typed error for containment, git diff, or argument failures."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class SlopRule:
    """One deterministic FR/EN prose anti-slop rule."""

    rule_id: str
    category: str
    severity: str
    pattern: re.Pattern[str]
    remediation: str


RULES: tuple[SlopRule, ...] = (
    SlopRule(
        "ai-opener-fr",
        "ai_opener",
        "high",
        re.compile(
            r"(?:dans\s+le\s+monde\s+en\s+constante\s+[eé]volution|[àa]\s+l['’][eè]re\s+du\s+num[eé]rique|plongeons\s+(?:ensemble\s+)?dans)\b",
            re.IGNORECASE,
        ),
        "Open directly with the reader's problem, concrete fact, or decision.",
    ),
    SlopRule(
        "ai-opener-en",
        "ai_opener",
        "high",
        re.compile(
            r"(?:in\s+today['’]s\s+fast[- ]paced\s+world|it['’]s\s+important\s+to\s+note\s+that|let['’]s\s+dive\s+(?:in|into))\b",
            re.IGNORECASE,
        ),
        "Open directly with the reader's problem, concrete fact, or decision.",
    ),
    SlopRule(
        "unsubstantiated-claim-fr",
        "unsubstantiated_claim",
        "high",
        re.compile(
            r"(?:100\s*%\s*garanti(?:e|s|es)?|sans\s+aucun\s+effort|de\s+nombreuses\s+[eé]tudes\s+montrent)\b",
            re.IGNORECASE,
        ),
        "Replace unverified promises with measurable facts, caveats, or source links.",
    ),
    SlopRule(
        "unsubstantiated-claim-en",
        "unsubstantiated_claim",
        "high",
        re.compile(
            r"(?:studies\s+show\s+that|industry[- ]leading|guaranteed\s+results)\b",
            re.IGNORECASE,
        ),
        "Cite primary evidence or state explicit limits instead of blanket claims.",
    ),
    SlopRule(
        "buzzword-cliche-fr",
        "buzzword_cliche",
        "medium",
        re.compile(
            r"(?:lib[eé]rez\s+tout\s+le\s+potentiel|levier\s+incontournable|r[eé]volutionner\s+votre)\b",
            re.IGNORECASE,
        ),
        "Name the specific mechanism, behavior, or verifiable outcome.",
    ),
    SlopRule(
        "buzzword-cliche-en",
        "buzzword_cliche",
        "medium",
        re.compile(
            r"\b(?:game[- ]changer|unlock\s+the\s+full\s+potential|cutting[- ]edge|seamless(?:ly)?|delve\s+into|rich\s+tapestry|elevate\s+your)\b",
            re.IGNORECASE,
        ),
        "Describe concrete workflow mechanics or user value without generic buzzwords.",
    ),
    SlopRule(
        "antithesis-tic-fr",
        "antithesis_tic",
        "medium",
        re.compile(
            r"\bce\s+n['’]est\s+pas\s+seulement\b.{1,120}\bc['’]est\s+(?:aussi|avant\s+tout)\b",
            re.IGNORECASE,
        ),
        "State directly what it does instead of repeating rhetorical contrast crutches.",
    ),
    SlopRule(
        "antithesis-tic-en",
        "antithesis_tic",
        "medium",
        re.compile(
            r"(?:\bit['’]s\s+not\s+just\b.{1,120}[—–-].{0,20}\bit['’]s\b|\bnot\s+only\b.{1,80},\s*but\s+also\b)",
            re.IGNORECASE,
        ),
        "State directly what it does instead of repeating rhetorical contrast crutches.",
    ),
    SlopRule(
        "hedge-filler-fr",
        "hedge_filler",
        "medium",
        re.compile(
            r"(?:en\s+conclusion,\s+il\s+est\s+clair\s+que|en\s+r[eé]sum[eé],\s+force\s+est\s+de\s+constater)\b",
            re.IGNORECASE,
        ),
        "End with a concrete decision rule or actionable next step.",
    ),
    SlopRule(
        "hedge-filler-en",
        "hedge_filler",
        "medium",
        re.compile(
            r"(?:\bultimately,\s+whether\s+you\b|\ball\s+things\s+considered,)",
            re.IGNORECASE,
        ),
        "End with a concrete decision rule or actionable next step.",
    ),
)


def normalize_rel_path(raw: str) -> str:
    """Normalize a project-relative POSIX path, rejecting absolute or traversal inputs."""
    cleaned = raw.strip().replace("\\", "/")
    if not cleaned:
        raise EditorialProbeError("invalid_path", "Empty path is not allowed.")
    if cleaned.startswith("/") or re.match(r"^[A-Za-z]:", cleaned):
        raise EditorialProbeError("path_escape", f"Absolute paths are not allowed: {raw}")
    parts = [part for part in cleaned.split("/") if part not in ("", ".")]
    if not parts:
        return "."
    if any(part == ".." for part in parts):
        raise EditorialProbeError("path_escape", f"Path traversal is not allowed: {raw}")
    return "/".join(parts)


def resolve_contained_path(root: Path, raw_path: str) -> Path:
    """Resolve `raw_path` strictly inside `root` without following symlinks outside `root`."""
    rel = normalize_rel_path(raw_path)
    root_resolved = root.resolve()
    if rel == ".":
        return root_resolved
    current = root
    for part in rel.split("/"):
        current = current / part
        if current.is_symlink():
            raise EditorialProbeError("symlink_rejected", f"Symlink path is not allowed: {rel}")
    resolved = current.resolve()
    try:
        resolved.relative_to(root_resolved)
    except ValueError as exc:
        raise EditorialProbeError("path_escape", f"Path escapes project root: {raw_path}") from exc
    if not current.exists():
        raise EditorialProbeError("missing_path", f"Path does not exist: {rel}")
    return current


def _extract_prose_lines(text: str) -> dict[int, str]:
    """Return 1-indexed prose lines, skipping YAML/Astro frontmatter, fences, and allowlisted lines."""
    lines = text.replace("\r\n", "\n").splitlines()
    prose: dict[int, str] = {}
    idx = 0
    total = len(lines)

    # Skip leading YAML or Astro component frontmatter block (`--- ... ---`).
    if total >= 2 and lines[0].strip() == "---":
        end_fm = None
        for j in range(1, total):
            if lines[j].strip() == "---":
                end_fm = j
                break
        if end_fm is not None:
            idx = end_fm + 1

    fence_char = ""
    fence_len = 0
    prev_allow = False

    while idx < total:
        line_no = idx + 1
        line = lines[idx]
        idx += 1

        fence_match = FENCE_RE.match(line)
        if fence_match:
            marker = fence_match.group(1)
            ch, length = marker[0], len(marker)
            if not fence_char:
                fence_char, fence_len = ch, length
                prev_allow = False
                continue
            if ch == fence_char and length >= fence_len:
                fence_char, fence_len = "", 0
                prev_allow = False
                continue

        if fence_char:
            prev_allow = False
            continue

        has_allow = bool(ALLOW_COMMENT_RE.search(line))
        if has_allow:
            # Allow either inline on this line or on the immediately following prose line.
            stripped_comment = ALLOW_COMMENT_RE.sub("", line).strip()
            if not stripped_comment:
                prev_allow = True
                continue
            prev_allow = False
            continue

        if prev_allow:
            prev_allow = False
            continue

        cleaned = INLINE_CODE_RE.sub(" ", line)
        prose[line_no] = cleaned

    return prose


def scan_prose_lines(rel_path: str, prose_lines: dict[int, str], only_line_nos: set[int] | None = None) -> list[dict[str, Any]]:
    """Scan prose lines for editorial anti-slop patterns and em-dash overload."""
    findings: list[dict[str, Any]] = []
    for line_no in sorted(prose_lines):
        if only_line_nos is not None and line_no not in only_line_nos:
            continue
        text = prose_lines[line_no]
        if not text.strip():
            continue
        for rule in RULES:
            for m in rule.pattern.finditer(text):
                findings.append(
                    {
                        "file": rel_path,
                        "line": line_no,
                        "rule": rule.rule_id,
                        "category": rule.category,
                        "severity": rule.severity,
                        "match": m.group(0),
                        "remediation": rule.remediation,
                    }
                )
        em_count = text.count("—")
        if em_count >= 3:
            findings.append(
                {
                    "file": rel_path,
                    "line": line_no,
                    "rule": "em-dash-overuse",
                    "category": "em_dash_overuse",
                    "severity": "medium",
                    "match": f"{em_count} em-dashes in paragraph/line",
                    "remediation": "Split overloaded em-dash sentences into crisp short sentences or bullets.",
                }
            )
    return findings


def _collect_scan_files(root: Path, raw_paths: list[str]) -> list[tuple[str, Path]]:
    targets = raw_paths or ["."]
    collected: dict[str, Path] = {}
    root_resolved = root.resolve()
    for raw in targets:
        target = resolve_contained_path(root, raw)
        if target.is_file():
            if target.suffix.lower() in PROSE_EXTENSIONS:
                rel = target.resolve().relative_to(root_resolved).as_posix()
                collected[rel] = target
            continue
        for item in sorted(target.rglob("*")):
            if any(part in SKIP_DIRS for part in item.parts):
                continue
            if item.is_symlink() or not item.is_file():
                continue
            if item.suffix.lower() in PROSE_EXTENSIONS:
                rel = item.resolve().relative_to(root_resolved).as_posix()
                collected[rel] = item
    return sorted(collected.items())


def _should_fail(findings: list[dict[str, Any]], fail_on: str) -> bool:
    if fail_on == "any":
        return len(findings) > 0
    if fail_on == "high":
        return any(f["severity"] == "high" for f in findings)
    return False


def cmd_scan(args: argparse.Namespace) -> dict[str, Any]:
    root = Path(args.project_root)
    files = _collect_scan_files(root, args.paths)
    findings: list[dict[str, Any]] = []
    for rel, path in files:
        size = path.stat().st_size
        if size > MAX_FILE_BYTES:
            raise EditorialProbeError("file_too_large", f"File exceeds {MAX_FILE_BYTES} bytes: {rel}")
        text = path.read_text(encoding="utf-8", errors="replace")
        prose = _extract_prose_lines(text)
        findings.extend(scan_prose_lines(rel, prose))

    failed = _should_fail(findings, args.fail_on)
    return {
        "ok": not failed,
        "command": "scan",
        "files_scanned": len(files),
        "finding_count": len(findings),
        "high_count": sum(1 for f in findings if f["severity"] == "high"),
        "medium_count": sum(1 for f in findings if f["severity"] == "medium"),
        "fail_on": args.fail_on,
        "findings": findings,
    }


def _verify_git_ref(root: Path, ref: str) -> str:
    if not ref or ref.startswith("-"):
        raise EditorialProbeError("invalid_git_ref", f"Invalid Git ref: {ref}")
    proc = subprocess.run(
        ["git", "-C", str(root), "rev-parse", "--verify", "--end-of-options", f"{ref}^{{commit}}"],
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
        check=False,
    )
    if proc.returncode != 0:
        raise EditorialProbeError("invalid_git_ref", proc.stderr.strip() or f"Invalid Git ref: {ref}")
    return proc.stdout.strip()


def _git_show_or_disk(root: Path, head: str | None, rel_path: str) -> str | None:
    if head:
        if not rel_path or rel_path.startswith("-"):
            return None
        resolved_head = _verify_git_ref(root, head)
        res = subprocess.run(
            ["git", "-C", str(root), "show", "--end-of-options", f"{resolved_head}:{rel_path}"],
            text=True,
            encoding="utf-8",
            errors="replace",
            capture_output=True,
            check=False,
        )
        return res.stdout if res.returncode == 0 else None
    p = root / rel_path
    if not p.is_file() or p.is_symlink() or p.stat().st_size > MAX_FILE_BYTES:
        return None
    return p.read_text(encoding="utf-8", errors="replace")


def cmd_diff(args: argparse.Namespace) -> dict[str, Any]:
    root = Path(args.project_root)
    resolved_base = _verify_git_ref(root, args.base)
    resolved_head = _verify_git_ref(root, args.head) if args.head else None
    git_cmd = ["git", "-C", str(root), "diff", "-U0", resolved_base]
    if resolved_head:
        git_cmd.append(resolved_head)
    if args.paths:
        norm_paths = [normalize_rel_path(p) for p in args.paths]
        git_cmd.append("--")
        git_cmd.extend(norm_paths)
    proc = subprocess.run(
        git_cmd,
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
        check=False,
    )
    if proc.returncode != 0:
        raise EditorialProbeError("git_diff_failed", proc.stderr.strip() or f"git diff failed for {args.base}")

    added_by_file: dict[str, set[int]] = {}
    current_rel: str | None = None
    next_new_line = 0
    hunk_re = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@")

    for line in proc.stdout.splitlines():
        if line.startswith("+++ b/"):
            candidate = line[6:].strip().replace("\\", "/")
            suffix = Path(candidate).suffix.lower()
            current_rel = candidate if suffix in PROSE_EXTENSIONS else None
            continue
        if line.startswith("+++ /dev/null"):
            current_rel = None
            continue
        hunk = hunk_re.match(line)
        if hunk and current_rel is not None:
            next_new_line = int(hunk.group(1))
            continue
        if current_rel is None:
            continue
        if line.startswith("+") and not line.startswith("+++"):
            added_by_file.setdefault(current_rel, set()).add(next_new_line)
            next_new_line += 1
        elif not line.startswith("-") and not line.startswith("\\"):
            next_new_line += 1

    findings: list[dict[str, Any]] = []
    for rel, added_lines in sorted(added_by_file.items()):
        text = _git_show_or_disk(root, resolved_head, rel)
        if text is None:
            continue
        prose = _extract_prose_lines(text)
        findings.extend(scan_prose_lines(rel, prose, only_line_nos=added_lines))

    failed = _should_fail(findings, args.fail_on)
    return {
        "ok": not failed,
        "command": "diff",
        "files_scanned": len(added_by_file),
        "finding_count": len(findings),
        "high_count": sum(1 for f in findings if f["severity"] == "high"),
        "medium_count": sum(1 for f in findings if f["severity"] == "medium"),
        "fail_on": args.fail_on,
        "findings": findings,
    }


def _print_result(payload: dict[str, Any], fmt: str) -> None:
    if fmt == "json":
        print(json.dumps(payload, indent=2, ensure_ascii=False))
        return
    cmd = payload.get("command", "probe")
    print(
        f"Editorial Anti-Slop ({cmd}): scanned={payload['files_scanned']} "
        f"findings={payload['finding_count']} (high={payload['high_count']}, medium={payload['medium_count']})"
    )
    for f in payload["findings"]:
        if fmt == "markdown":
            print(f"- **[{f['severity'].upper()}]** `{f['file']}:{f['line']}` `{f['category']}` (`{f['match']}`) — {f['remediation']}")
        else:
            print(f"  - [{f['severity'].upper()}] {f['file']}:{f['line']} {f['category']} ({f['match']}) -> {f['remediation']}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-root", default=".", help="Project root directory (default: .)")
    parser.add_argument("--format", choices=("text", "markdown", "json"), default="text")
    sub = parser.add_subparsers(dest="subcommand", required=True)

    p_scan = sub.add_parser("scan", help="Scan prose files for FR/EN anti-slop patterns")
    p_scan.add_argument("paths", nargs="*", help="Project-relative files or folders to scan")
    p_scan.add_argument("--fail-on", choices=("never", "high", "any"), default="never")

    p_diff = sub.add_parser("diff", help="Scan only newly added prose lines in a Git diff")
    p_diff.add_argument("--base", default="HEAD", help="Git base ref (default: HEAD)")
    p_diff.add_argument("--head", help="Optional Git head ref")
    p_diff.add_argument("--paths", nargs="*", default=[], help="Optional path filter")
    p_diff.add_argument("--fail-on", choices=("never", "high", "any"), default="never")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        payload = cmd_scan(args) if args.subcommand == "scan" else cmd_diff(args)
    except EditorialProbeError as exc:
        err = {"ok": False, "error_code": exc.code, "error": str(exc)}
        if args.format == "json":
            print(json.dumps(err, indent=2))
        else:
            print(f"ERROR [{exc.code}]: {exc}", file=sys.stderr)
        return 1
    _print_result(payload, args.format)
    return 0 if payload.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
