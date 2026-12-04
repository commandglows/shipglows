#!/usr/bin/env python3
"""Check that anchored ShipGlows doc references resolve to a real section.

Skills and agent entry files point at one section of a document with a path and
a ``#anchor`` suffix, for example
``$SHIPGLOWS_ROOT/skills/references/canonical-paths.md#windows-paths``. Agents
then read only that section with ``shipglows doc inspect <path> --section
<anchor>``. This lint fails when such a reference no longer resolves, so a
heading rename or a moved file cannot leave a dangling pointer.

Path forms, resolved in this order:
1. ``$SHIPGLOWS_ROOT/<rel>`` or ``${SHIPGLOWS_ROOT}/<rel>``: ROOT/<rel>.
2. ``skills/``, ``shipglows_data/``, ``templates/``, ``tools/``, ``plugins/``,
   ``cli/``: ROOT/<path>.
3. ``references/<rel>``: relative to the nearest ancestor skill directory (one
   holding SKILL.md), or to the referencing file's directory outside a skill.
4. Any other directory-qualified path (``./x.md``, ``../x.md``) and a markdown
   link target without a directory (``](x.md#a)``): relative to the referencing
   file's directory.
5. A bare ``name.md#anchor`` elsewhere: the first existing file among the
   referencing file's directory, the skill's ``references/`` and
   ``ROOT/skills/references/``.

An anchor names a section by exact slug, then by exact section path
(``setup/windows``), then by a unique trailing path (``windows`` or
``setup/windows``). Titles are never matched. Fenced code blocks are skipped
because they hold examples.

Finding codes: ``missingFile`` (absent, or escaping ROOT), ``missingAnchor``
(no section matches; ``candidates`` lists up to 10 slugs), ``ambiguousAnchor``.
Plain ``.md`` references without an anchor are only checked for existence with
``--check-plain``.
"""

from __future__ import annotations

import argparse
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass
import json
from pathlib import Path
import re
import sys

_TOOLS_DIR = str(Path(__file__).resolve().parent)
if _TOOLS_DIR not in sys.path:
    sys.path.append(_TOOLS_DIR)

from markdown_sections import Section, parse_sections  # noqa: E402


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_FILES = ("AGENT.md", "CLAUDE.md")
DEFAULT_DIRS = ("skills", "plugins/shipglows", "shipglows_data/technical", "templates")
ROOT_PREFIXES = ("skills/", "shipglows_data/", "templates/", "tools/", "plugins/", "cli/")
ENV_PREFIX_RE = re.compile(r"^\$(?:\{SHIPGLOWS_ROOT\}|SHIPGLOWS_ROOT)/")
FENCE_OPEN_RE = re.compile(r"^\s*(`{3,}|~{3,})(.*)$")
FENCE_CLOSE_RE = re.compile(r"^\s*(`{3,}|~{3,})\s*$")
LINK_TARGET_RE = re.compile(r"\]\(<?$")
SKIPPED_PARTS = {"node_modules", "__pycache__"}
MAX_SLUG_CANDIDATES = 10

# One ``.md`` path token with an optional ``#anchor``. The lookbehind stops a
# match from starting inside a longer token, so URLs such as
# ``https://host/x.md#a`` never match. The lookahead rejects ``x.md/`` and
# ``x.md.bak``.
REF_RE = re.compile(
    r"(?<![A-Za-z0-9_.$/{}:\-])"
    r"([A-Za-z0-9_.$/{}\-]*\.md)(?![A-Za-z0-9_\-/]|\.[A-Za-z0-9_])"
    r"(?:#([A-Za-z0-9][A-Za-z0-9/_\-]*))?"
)


class LintError(Exception):
    """A usage or I/O failure; the CLI exits with status 2."""


@dataclass(frozen=True)
class Reference:
    source: Path
    line: int
    path: str
    anchor: str | None
    in_link: bool

    @property
    def text(self) -> str:
        return self.path + (f"#{self.anchor}" if self.anchor else "")


@dataclass(frozen=True)
class Finding:
    file: str
    line: int
    code: str
    reference: str
    resolved: str
    candidates: tuple[str, ...]
    hint: str


@dataclass(frozen=True)
class Report:
    checked: int
    findings: tuple[Finding, ...]
    check_plain: bool


def display_path(path: Path, root: Path) -> str:
    """Return a POSIX path relative to ROOT, or absolute when outside it."""
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return path.as_posix()


def read_markdown(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise LintError(f"cannot read {path}: {exc}") from exc


def iter_references(text: str, source: Path) -> Iterator[Reference]:
    """Yield every ``.md`` path token outside fenced code blocks."""
    fence: tuple[str, int] | None = None
    for number, line in enumerate(text.splitlines(), start=1):
        if fence is not None:
            closing = FENCE_CLOSE_RE.match(line)
            if closing and closing.group(1)[0] == fence[0] and len(closing.group(1)) >= fence[1]:
                fence = None
            continue
        opening = FENCE_OPEN_RE.match(line)
        if opening and not (opening.group(1)[0] == "`" and "`" in opening.group(2)):
            marker = opening.group(1)
            fence = (marker[0], len(marker))
            continue
        for match in REF_RE.finditer(line):
            yield Reference(
                source=source,
                line=number,
                path=match.group(1),
                anchor=match.group(2),
                in_link=bool(LINK_TARGET_RE.search(line[: match.start()])),
            )


def skill_dir(source: Path, root: Path) -> Path | None:
    """Return the nearest ancestor of ``source`` inside ROOT that holds SKILL.md."""
    for directory in (source.parent, *source.parent.parents):
        if not directory.is_relative_to(root):
            return None
        if (directory / "SKILL.md").is_file():
            return directory
    return None


def candidate_paths(ref: Reference, root: Path) -> tuple[list[Path], bool]:
    """Return the locations to try in order, and whether this is the bare-name search."""
    env = ENV_PREFIX_RE.match(ref.path)
    if env:
        return [root / ref.path[env.end():]], False
    if ref.path.startswith(ROOT_PREFIXES):
        return [root / ref.path], False
    if ref.path.startswith("references/"):
        base = skill_dir(ref.source, root)
        if base is None:
            base = ref.source.parent
        return [base / ref.path], False
    if "/" in ref.path or ref.in_link:
        return [ref.source.parent / ref.path], False
    tried = [ref.source.parent / ref.path]
    skill = skill_dir(ref.source, root)
    if skill is not None:
        tried.append(skill / "references" / ref.path)
    tried.append(root / "skills" / "references" / ref.path)
    return list(dict.fromkeys(tried)), True


def match_anchor(sections: Sequence[Section], anchor: str) -> list[Section]:
    """Return the sections an anchor names: exact slug, exact path, then path suffix."""
    matches = [section for section in sections if section.slug == anchor]
    if not matches:
        matches = [section for section in sections if "/".join(section.path) == anchor]
    if not matches:
        matches = [section for section in sections if "/".join(section.path).endswith("/" + anchor)]
    return matches


def check_reference(
    ref: Reference,
    root: Path,
    sections_of: Callable[[Path], list[Section]],
) -> Finding | None:
    """Return a finding when the reference does not resolve, else None."""
    candidates, bare_search = candidate_paths(ref, root)
    resolved = [candidate.resolve() for candidate in candidates]
    source = display_path(ref.source, root)

    def finding(code: str, target: str, listed: tuple[str, ...], hint: str) -> Finding:
        return Finding(
            file=source,
            line=ref.line,
            code=code,
            reference=ref.text,
            resolved=target,
            candidates=listed,
            hint=hint,
        )

    target = next((path for path in resolved if path.is_relative_to(root) and path.is_file()), None)
    if target is None:
        escapes = any(not path.is_relative_to(root) for path in resolved)
        return finding(
            "missingFile",
            display_path(resolved[0], root),
            tuple(display_path(path, root) for path in resolved) if bare_search else (),
            "escapes the repository root" if escapes else "file does not exist",
        )
    if ref.anchor is None:
        return None

    sections = sections_of(target)
    matches = match_anchor(sections, ref.anchor)
    shown = display_path(target, root)
    if len(matches) == 1:
        return None
    if not matches:
        slugs = tuple(section.slug for section in sections[:MAX_SLUG_CANDIDATES])
        hint = (
            "no section has this anchor; first slugs: " + ", ".join(slugs)
            if slugs
            else "target has no headings"
        )
        return finding("missingAnchor", shown, slugs, hint)
    paths = tuple("/".join(section.path) for section in matches)
    return finding(
        "ambiguousAnchor",
        shown,
        paths,
        f"matches {len(matches)} sections; use a full section path",
    )


def collect_files(root: Path, paths: Sequence[str]) -> list[Path]:
    """Return the Markdown files to scan, from PATHS (relative to ROOT) or the default set."""
    if paths:
        targets: list[Path] = []
        for raw in paths:
            candidate = Path(raw)
            target = candidate if candidate.is_absolute() else root / candidate
            if not target.exists():
                raise LintError(f"path does not exist: {raw}")
            targets.append(target)
    else:
        targets = [root / name for name in DEFAULT_FILES if (root / name).is_file()]
        targets += [root / name for name in DEFAULT_DIRS if (root / name).is_dir()]

    found: set[Path] = set()
    for target in targets:
        if target.is_dir():
            for path in target.rglob("*.md"):
                parts = path.relative_to(target).parts
                if not path.is_file():
                    continue
                if any(part.startswith(".") or part in SKIPPED_PARTS for part in parts):
                    continue
                found.add(path.resolve())
        elif target.is_file():
            found.add(target.resolve())
    return sorted(found, key=lambda path: display_path(path, root))


def lint(root: Path, paths: Sequence[str], check_plain: bool = False) -> Report:
    """Check every anchored reference (and plain ones with ``check_plain``) under PATHS."""
    section_cache: dict[Path, list[Section]] = {}

    def sections_of(path: Path) -> list[Section]:
        if path not in section_cache:
            section_cache[path] = parse_sections(read_markdown(path))
        return section_cache[path]

    checked = 0
    findings: list[Finding] = []
    for source in collect_files(root, paths):
        for ref in iter_references(read_markdown(source), source):
            if ref.anchor is None and not check_plain:
                continue
            checked += 1
            found = check_reference(ref, root, sections_of)
            if found is not None:
                findings.append(found)
    return Report(checked=checked, findings=tuple(findings), check_plain=check_plain)


def render_text(report: Report) -> str:
    lines = [
        f"{item.file}:{item.line}: {item.code}: {item.reference} -> {item.resolved} ({item.hint})"
        for item in report.findings
    ]
    scope = "references" if report.check_plain else "anchored references"
    lines.append(f"{report.checked} {scope} checked, {len(report.findings)} findings")
    return "\n".join(lines)


def render_json(report: Report) -> str:
    payload = {
        "status": "failed" if report.findings else "ok",
        "checked": report.checked,
        "findings": [
            {
                "file": item.file,
                "line": item.line,
                "code": item.code,
                "reference": item.reference,
                "resolved": item.resolved,
                "candidates": list(item.candidates),
            }
            for item in report.findings
        ],
    }
    return json.dumps(payload, indent=2, ensure_ascii=False)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify anchored ShipGlows doc references resolve.")
    parser.add_argument("--root", default=None, help="repository root (default: the checkout holding this tool)")
    parser.add_argument("--format", choices=("text", "json"), default="text", help="output format")
    parser.add_argument(
        "--check-plain",
        action="store_true",
        help="also check plain .md references without an anchor, for existence only",
    )
    parser.add_argument(
        "paths",
        nargs="*",
        help="files or directories relative to --root (default: AGENT.md, CLAUDE.md and the ShipGlows doc trees)",
    )
    args = parser.parse_args(argv)
    try:
        root = Path(args.root).resolve() if args.root else ROOT
        if not root.is_dir():
            raise LintError(f"root is not a directory: {args.root}")
        report = lint(root, args.paths, check_plain=args.check_plain)
    except LintError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(render_json(report) if args.format == "json" else render_text(report))
    return 1 if report.findings else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    raise SystemExit(main())
