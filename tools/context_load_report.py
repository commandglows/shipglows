#!/usr/bin/env python3
"""Measure what AI agent sessions load from ShipGlows, by tier, and find duplicated text.

Tiers:
  always      AGENT.md, CLAUDE.md and the block injected into every agent's global
              instructions (cli/windows/ShipGlows.AgentInstructions.psm1). AGENTS.md
              is listed as an alias when it points to AGENT.md and is never counted.
  router      skills/000-shipglows/SKILL.md and, when present,
              plugins/shipglows/skills/shipglows/SKILL.md (frontmatter size reported separately).
  activation  every other skills/<name>/SKILL.md.
  on_demand   every other Markdown file under skills/.

Sizes are characters of LF-normalized text; tokens are estimated as (chars + 3) // 4.
Only repository content is read; the user's home directory is never touched.
Stdlib only. With --ref, every file is read from that git ref instead of the working tree.
"""

from __future__ import annotations

import argparse
from collections.abc import Sequence
from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from typing import Any

_TOOLS_DIR = str(Path(__file__).resolve().parent)
if _TOOLS_DIR not in sys.path:
    sys.path.append(_TOOLS_DIR)

from markdown_sections import parse_sections, section_text, split_frontmatter  # noqa: E402


SCHEMA_VERSION = "shipglows.context-load-report.v1"
DEFAULT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_TOP = 15
DEFAULT_MIN_CHARS = 120
ACTIVATION_MARKDOWN_TOP = 10
ON_DEMAND_LARGEST = 10
DISPLAY_CHARS = 200
MARKDOWN_TEXT_CHARS = 80

AGENT_FILE = "AGENT.md"
CLAUDE_FILE = "CLAUDE.md"
AGENTS_FILE = "AGENTS.md"
INJECTED_SOURCE = "cli/windows/ShipGlows.AgentInstructions.psm1"
INJECTED_ENTRY = "injected-block:ShipGlows.AgentInstructions.psm1"
ROUTER_FILE = "skills/000-shipglows/SKILL.md"
PLUGIN_ROUTER_FILE = "plugins/shipglows/skills/shipglows/SKILL.md"
ROUTER_FILES = (ROUTER_FILE, PLUGIN_ROUTER_FILE)
BLOCK_BEGIN = "# >>> ShipGlows development environment >>>"
BLOCK_END = "# <<< ShipGlows development environment <<<"

TIER_ALWAYS = "always"
TIER_ROUTER = "router"
TIER_ACTIVATION = "activation"
TIER_ON_DEMAND = "on_demand"
TIER_ORDER = (TIER_ALWAYS, TIER_ROUTER, TIER_ACTIVATION, TIER_ON_DEMAND)
PRIORITY_LABELS = ("always_or_router", "activation_only", "on_demand")

_ALIAS_POINTER = re.compile(r"\s*(?:\./)?AGENT\.md\s*")
_HEADING = re.compile(r"^ {0,3}#{1,6}(?:[ \t]|$)")
_FENCE_OPEN = re.compile(r"^ {0,3}(`{3,}|~{3,})")
_LIST_ITEM = re.compile(r"^[ \t]*(?:[-*]|\d+\.)[ \t]+(.*)$")


class ReportError(Exception):
    """Usage, input or git failure; reported as JSON on stderr with exit code 2."""


class _ReportArgumentParser(argparse.ArgumentParser):
    def error(self, message: str) -> None:  # type: ignore[override]
        raise ReportError(message)


def tokens_for(chars: int) -> int:
    return (chars + 3) // 4


def decode_text(data: bytes, label: str) -> str:
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ReportError(f"not valid UTF-8: {label}") from exc
    if text.startswith("\ufeff"):
        text = text[1:]
    return text.replace("\r\n", "\n")


class WorkingTreeSource:
    """Reads repository files from the working tree."""

    def __init__(self, root: Path) -> None:
        self.root = root

    def list_paths(self) -> set[str]:
        found: set[str] = set()
        for name in (AGENT_FILE, CLAUDE_FILE, AGENTS_FILE, INJECTED_SOURCE, PLUGIN_ROUTER_FILE):
            candidate = self.root / name
            if candidate.is_file() or os.path.islink(candidate):
                found.add(name)
        skills = self.root / "skills"
        if skills.is_dir():
            for path in skills.rglob("*"):
                if path.is_file() and path.suffix.lower() == ".md":
                    found.add(path.relative_to(self.root).as_posix())
        return found

    def link_target(self, path: str) -> str | None:
        candidate = self.root / path
        return os.readlink(candidate) if os.path.islink(candidate) else None

    def read(self, path: str) -> str:
        try:
            data = (self.root / path).read_bytes()
        except OSError as exc:
            raise ReportError(f"cannot read {path}: {exc}") from exc
        return decode_text(data, path)


class GitRefSource:
    """Reads repository files from a git ref (git show REF:path)."""

    def __init__(self, root: Path, ref: str) -> None:
        if not ref.strip() or ref.startswith("-"):
            raise ReportError(f"invalid git ref: {ref!r}")
        self.root = root
        self.ref = ref

    def _git(self, *args: str) -> bytes:
        try:
            proc = subprocess.run(
                ["git", "-C", str(self.root), *args],
                capture_output=True,
                check=False,
            )
        except FileNotFoundError as exc:
            raise ReportError("git executable not found") from exc
        if proc.returncode != 0:
            detail = proc.stderr.decode("utf-8", "replace").strip()
            raise ReportError(f"git {args[0]} failed for ref {self.ref!r}: {detail}")
        return proc.stdout

    def list_paths(self) -> set[str]:
        output = self._git("ls-tree", "-r", "-z", "--name-only", "--full-tree", self.ref)
        return {item for item in output.decode("utf-8").split("\0") if item}

    def link_target(self, path: str) -> str | None:
        return None

    def read(self, path: str) -> str:
        return decode_text(self._git("show", f"{self.ref}:{path}"), f"{self.ref}:{path}")


def extract_injected_block(psm1_text: str) -> str:
    """Return the agent instruction block from its begin marker through its end marker."""
    lines = psm1_text.splitlines(keepends=True)
    begins = [index for index, line in enumerate(lines) if line.strip() == BLOCK_BEGIN]
    ends = [index for index, line in enumerate(lines) if line.strip() == BLOCK_END]
    if len(begins) != 1 or len(ends) != 1 or ends[0] < begins[0]:
        raise ReportError(
            f"injected block markers not found exactly once in {INJECTED_SOURCE}: "
            f"{BLOCK_BEGIN!r} ... {BLOCK_END!r} "
            f"(found {len(begins)} begin and {len(ends)} end marker lines)"
        )
    return "".join(lines[begins[0] : ends[0] + 1])


def outline(text: str) -> list[dict[str, Any]]:
    """Level-2 sections, or level-1 sections when the document has no level-2 heading."""
    sections = parse_sections(text)
    chosen = [section for section in sections if section.level == 2]
    if not chosen:
        chosen = [section for section in sections if section.level == 1]
    return [
        {"title": section.title, "tokens": tokens_for(len(section_text(text, section)))}
        for section in chosen
    ]


def _file_entry(path: str, text: str, with_outline: bool = True) -> dict[str, Any]:
    chars = len(text)
    return {
        "path": path,
        "chars": chars,
        "tokens": tokens_for(chars),
        "sections": outline(text) if with_outline else [],
    }


def _tier_totals(files: list[dict[str, Any]]) -> dict[str, int]:
    return {
        "total_chars": sum(item["chars"] for item in files),
        "total_tokens": sum(item["tokens"] for item in files),
    }


def _is_activation_path(path: str) -> bool:
    parts = path.split("/")
    return len(parts) == 3 and parts[0] == "skills" and parts[2] == "SKILL.md"


@dataclass(frozen=True)
class Document:
    path: str
    tier: str
    text: str


def _fence_open(line: str) -> tuple[str, int] | None:
    match = _FENCE_OPEN.match(line)
    if not match:
        return None
    marker = match.group(1)
    return marker[0], len(marker)


def _fence_closes(line: str, fence: tuple[str, int]) -> bool:
    stripped = line.strip()
    return bool(stripped) and stripped[0] == fence[0] and stripped == fence[0] * len(stripped) and len(stripped) >= fence[1]


def extract_units(text: str) -> list[str]:
    """Raw paragraph and list-item units, skipping frontmatter, fenced code and headings.

    A list item starts at a ``-``, ``*`` or ``N.`` marker; following non-blank lines
    belong to it until a blank line. Paragraphs are blank-line separated runs.
    """
    _, body = split_frontmatter(text)
    units: list[str] = []
    buffer: list[str] = []
    fence: tuple[str, int] | None = None

    def flush() -> None:
        if buffer:
            units.append(" ".join(buffer))
            buffer.clear()

    for line in body.splitlines():
        if fence is not None:
            if _fence_closes(line, fence):
                fence = None
            continue
        if not line.strip():
            flush()
            continue
        opening = _fence_open(line)
        if opening is not None:
            flush()
            fence = opening
            continue
        if _HEADING.match(line):
            flush()
            continue
        item = _LIST_ITEM.match(line)
        if item is not None:
            flush()
            buffer.append(item.group(1).strip())
            continue
        buffer.append(line.strip())
    flush()
    return units


def normalize_unit(raw: str) -> str:
    without_emphasis = raw.replace("**", "").replace("__", "")
    return " ".join(without_emphasis.split()).casefold()


def find_duplicates(documents: Sequence[Document], min_chars: int) -> list[dict[str, Any]]:
    """Groups of identical normalized units appearing in at least two distinct files, ranked."""
    groups: dict[str, dict[str, Any]] = {}
    for document in documents:
        for raw in extract_units(document.text):
            key = normalize_unit(raw)
            if not key or len(key) < min_chars:
                continue
            group = groups.get(key)
            if group is None:
                group = {
                    "text": " ".join(raw.split())[:DISPLAY_CHARS],
                    "chars": len(key),
                    "occurrences": 0,
                    "files": set(),
                    "tiers": set(),
                }
                groups[key] = group
            group["occurrences"] += 1
            group["files"].add(document.path)
            group["tiers"].add(document.tier)

    ranked: list[tuple[int, int, str, dict[str, Any]]] = []
    for key, group in groups.items():
        if len(group["files"]) < 2:
            continue
        tiers = [tier for tier in TIER_ORDER if tier in group["tiers"]]
        if TIER_ALWAYS in tiers or TIER_ROUTER in tiers:
            priority = 0
        elif tiers == [TIER_ACTIVATION]:
            priority = 1
        else:
            priority = 2
        tokens = tokens_for(group["chars"])
        occurrences = group["occurrences"]
        redundant = tokens * (occurrences - 1)
        entry = {
            "text": group["text"],
            "chars": group["chars"],
            "tokens": tokens,
            "files": sorted(group["files"]),
            "occurrences": occurrences,
            "redundant_tokens": redundant,
            "tiers": tiers,
            "priority": PRIORITY_LABELS[priority],
        }
        ranked.append((priority, -redundant, key, entry))
    ranked.sort(key=lambda item: (item[0], item[1], item[2]))
    return [entry for _, _, _, entry in ranked]


def build_report(
    source: WorkingTreeSource | GitRefSource,
    root: Path,
    ref: str | None,
    top: int,
    min_chars: int,
) -> dict[str, Any]:
    paths = source.list_paths()
    for required in (AGENT_FILE, INJECTED_SOURCE, ROUTER_FILE):
        if required not in paths:
            raise ReportError(f"required file missing: {required}")

    agent_text = source.read(AGENT_FILE)
    always_docs = [Document(AGENT_FILE, TIER_ALWAYS, agent_text)]
    always_files = [_file_entry(AGENT_FILE, agent_text)]

    if CLAUDE_FILE in paths:
        claude_text = source.read(CLAUDE_FILE)
        always_docs.append(Document(CLAUDE_FILE, TIER_ALWAYS, claude_text))
        always_files.append(_file_entry(CLAUDE_FILE, claude_text))

    if AGENTS_FILE in paths:
        target = source.link_target(AGENTS_FILE)
        is_alias = False
        if target is not None:
            is_alias = re.split(r"[\\/]", target)[-1] == AGENT_FILE
        else:
            agents_text = source.read(AGENTS_FILE)
            is_alias = _ALIAS_POINTER.fullmatch(agents_text) is not None
            if not is_alias:
                always_docs.append(Document(AGENTS_FILE, TIER_ALWAYS, agents_text))
                always_files.append(_file_entry(AGENTS_FILE, agents_text))
        if is_alias:
            always_files.append(
                {"path": AGENTS_FILE, "alias_of": AGENT_FILE, "chars": 0, "tokens": 0, "sections": []}
            )

    injected = extract_injected_block(source.read(INJECTED_SOURCE))
    always_docs.append(Document(INJECTED_ENTRY, TIER_ALWAYS, injected))
    always_files.append(_file_entry(INJECTED_ENTRY, injected, with_outline=False))
    always_files.sort(key=lambda item: item["path"])

    router_docs = [Document(path, TIER_ROUTER, source.read(path)) for path in ROUTER_FILES if path in paths]
    router_files = [_file_entry(doc.path, doc.text) for doc in router_docs]
    router_frontmatter_chars = sum(len(split_frontmatter(doc.text)[0]) for doc in router_docs)
    router_tier = _tier_totals(router_files)
    router_tier["frontmatter_chars"] = router_frontmatter_chars
    router_tier["frontmatter_tokens"] = tokens_for(router_frontmatter_chars)

    activation_docs: list[Document] = []
    on_demand_docs: list[Document] = []
    for path in sorted(paths):
        if not path.startswith("skills/") or path in ROUTER_FILES or not path.lower().endswith(".md"):
            continue
        if _is_activation_path(path):
            activation_docs.append(Document(path, TIER_ACTIVATION, source.read(path)))
        else:
            on_demand_docs.append(Document(path, TIER_ON_DEMAND, source.read(path)))

    activation_files = [_file_entry(doc.path, doc.text) for doc in activation_docs]
    activation_files.sort(key=lambda item: (-item["chars"], item["path"]))
    activation_tier = _tier_totals(activation_files)
    activation_tier["files"] = activation_files

    on_demand_entries = [
        {"path": doc.path, "chars": len(doc.text), "tokens": tokens_for(len(doc.text))}
        for doc in on_demand_docs
    ]
    on_demand_largest = sorted(on_demand_entries, key=lambda item: (-item["chars"], item["path"]))
    on_demand_tier = {
        "file_count": len(on_demand_entries),
        **_tier_totals(on_demand_entries),
        "largest": on_demand_largest[:ON_DEMAND_LARGEST],
    }

    always_tier = _tier_totals(always_files)
    always_tier["files"] = always_files
    router_tier["files"] = router_files

    documents = always_docs + router_docs + activation_docs + on_demand_docs
    groups = find_duplicates(documents, min_chars)
    return {
        "schemaVersion": SCHEMA_VERSION,
        "root": str(root),
        "ref": ref,
        "tiers": {
            TIER_ALWAYS: always_tier,
            TIER_ROUTER: router_tier,
            TIER_ACTIVATION: activation_tier,
            TIER_ON_DEMAND: on_demand_tier,
        },
        "duplicates": {
            "group_count": len(groups),
            "redundant_tokens_total": sum(group["redundant_tokens"] for group in groups),
            "top": groups[:top],
        },
    }


def _cell(value: Any) -> str:
    return str(value).replace("|", "\\|").replace("\n", " ")


def _short_text(text: str) -> str:
    if len(text) > MARKDOWN_TEXT_CHARS:
        return text[:MARKDOWN_TEXT_CHARS] + "..."
    return text


def render_markdown(report: dict[str, Any], top: int) -> str:
    tiers = report["tiers"]
    source = f"git `{report['ref']}`" if report["ref"] else "working tree"
    lines = [
        "# Context load report",
        "",
        f"- Root: `{report['root']}`",
        f"- Source: {source}",
        "- Token estimate: (chars + 3) // 4",
        "",
    ]

    always = tiers[TIER_ALWAYS]
    lines += [
        f"## Tier always: {len(always['files'])} entries, {always['total_chars']} chars, ~{always['total_tokens']} tokens",
        "",
        "| File | Chars | Tokens |",
        "|---|---:|---:|",
    ]
    for item in always["files"]:
        label = f"`{item['path']}` (alias of `{item['alias_of']}`, not counted)" if "alias_of" in item else f"`{item['path']}`"
        lines.append(f"| {_cell(label)} | {item['chars']} | {item['tokens']} |")
    lines.append("")
    lines += _outline_rows(always["files"])

    router = tiers[TIER_ROUTER]
    lines += [
        f"## Tier router: {', '.join(item['path'] for item in router['files'])}",
        "",
        f"- Total {router['total_chars']} chars, ~{router['total_tokens']} tokens "
        f"(frontmatter {router['frontmatter_chars']} chars, ~{router['frontmatter_tokens']} tokens)",
        "",
    ]
    lines += _outline_rows(router["files"])

    activation = tiers[TIER_ACTIVATION]
    lines += [
        f"## Tier activation: {len(activation['files'])} files, {activation['total_chars']} chars, "
        f"~{activation['total_tokens']} tokens (top {ACTIVATION_MARKDOWN_TOP} by chars)",
        "",
        "| File | Chars | Tokens |",
        "|---|---:|---:|",
    ]
    for item in activation["files"][:ACTIVATION_MARKDOWN_TOP]:
        lines.append(f"| `{_cell(item['path'])}` | {item['chars']} | {item['tokens']} |")
    lines.append("")

    on_demand = tiers[TIER_ON_DEMAND]
    lines += [
        f"## Tier on_demand: {on_demand['file_count']} files, {on_demand['total_chars']} chars, "
        f"~{on_demand['total_tokens']} tokens (largest {ON_DEMAND_LARGEST})",
        "",
        "| File | Chars | Tokens |",
        "|---|---:|---:|",
    ]
    for item in on_demand["largest"]:
        lines.append(f"| `{_cell(item['path'])}` | {item['chars']} | {item['tokens']} |")
    lines.append("")

    duplicates = report["duplicates"]
    lines += [
        f"## Duplicate groups: {duplicates['group_count']} groups, "
        f"{duplicates['redundant_tokens_total']} redundant tokens; top {len(duplicates['top'])} shown",
        "",
        "| # | Priority | Redundant tokens | Occurrences | Chars | Files | Tiers | Text |",
        "|---:|---|---:|---:|---:|---|---|---|",
    ]
    for rank, group in enumerate(duplicates["top"][:top], start=1):
        files = ", ".join(f"`{path}`" for path in group["files"])
        lines.append(
            f"| {rank} | {group['priority']} | {group['redundant_tokens']} | {group['occurrences']} | "
            f"{group['chars']} | {_cell(files)} | {', '.join(group['tiers'])} | "
            f"{_cell(_short_text(group['text']))} |"
        )
    return "\n".join(lines) + "\n"


def _outline_rows(files: list[dict[str, Any]]) -> list[str]:
    rows: list[str] = []
    for item in files:
        if not item.get("sections"):
            continue
        if not rows:
            rows += ["| File | Section | Tokens |", "|---|---|---:|"]
        for section in item["sections"]:
            rows.append(f"| `{_cell(item['path'])}` | {_cell(section['title'])} | {section['tokens']} |")
    if rows:
        rows.append("")
    return rows


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = _ReportArgumentParser(
        prog="context_load_report.py",
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--root", help="Repository root. Defaults to the parent of tools/.")
    parser.add_argument("--format", choices=("json", "markdown"), default="json", help="Output format. Defaults to json.")
    parser.add_argument("--top", type=_positive_int, default=DEFAULT_TOP, help=f"Duplicate groups to report. Defaults to {DEFAULT_TOP}.")
    parser.add_argument(
        "--min-chars",
        type=_non_negative_int,
        default=DEFAULT_MIN_CHARS,
        help=f"Ignore duplicate units shorter than this many normalized chars. Defaults to {DEFAULT_MIN_CHARS}.",
    )
    parser.add_argument("--ref", help="Read every file from this git ref instead of the working tree.")
    return parser.parse_args(argv)


def _positive_int(value: str) -> int:
    try:
        parsed = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("must be an integer") from exc
    if parsed <= 0:
        raise argparse.ArgumentTypeError("must be greater than zero")
    return parsed


def _non_negative_int(value: str) -> int:
    try:
        parsed = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("must be an integer") from exc
    if parsed < 0:
        raise argparse.ArgumentTypeError("must not be negative")
    return parsed


def _emit_error(message: str) -> None:
    print(json.dumps({"status": "error", "error": message}, ensure_ascii=False, sort_keys=True), file=sys.stderr)


def main(argv: list[str] | None = None) -> int:
    try:
        args = parse_args(argv)
        root = (Path(args.root) if args.root else DEFAULT_ROOT).resolve()
        if not root.is_dir():
            raise ReportError(f"root is not a directory: {root}")
        source: WorkingTreeSource | GitRefSource
        source = GitRefSource(root, args.ref) if args.ref is not None else WorkingTreeSource(root)
        report = build_report(source, root, args.ref, top=args.top, min_chars=args.min_chars)
    except ReportError as exc:
        _emit_error(str(exc))
        return 2
    except OSError as exc:
        _emit_error(str(exc))
        return 2

    if args.format == "markdown":
        sys.stdout.write(render_markdown(report, args.top))
    else:
        sys.stdout.write(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    return 0


if __name__ == "__main__":
    # Reports contain non-ASCII instruction text; keep the console encoding out of the way.
    for _stream in (sys.stdout, sys.stderr):
        if hasattr(_stream, "reconfigure"):
            _stream.reconfigure(encoding="utf-8")
    raise SystemExit(main())
