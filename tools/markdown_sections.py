"""Stdlib-only ATX heading sections for ShipGlows Markdown contracts.

Line indexes always refer to ``text.splitlines(keepends=True)`` of the full
document, frontmatter included, so callers can cite exact source lines.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
import hashlib
from pathlib import Path
import re
import unicodedata


_BOM = "﻿"
_HEADING_RE = re.compile(r"^(#{1,6})[ \t]+(\S.*)$")
_CLOSING_HASHES_RE = re.compile(r"(?:^|[ \t]+)#+[ \t]*$")
_FENCE_OPEN_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
_FENCE_CLOSE_RE = re.compile(r"^ {0,3}(`+|~+)[ \t]*$")
_NON_ALNUM_RE = re.compile(r"[\W_]+")


@dataclass(frozen=True)
class Section:
    """One ATX heading and the lines it owns, including nested subsections."""

    slug: str
    title: str
    level: int
    start: int
    end: int
    path: tuple[str, ...]


class SectionError(ValueError):
    """A section query could not be resolved to exactly one section."""

    code: str = "sectionError"

    def __init__(self, message: str, query: str, candidates: Sequence[str] = ()) -> None:
        super().__init__(message)
        self.query = query
        self.candidates = list(candidates)


class SectionNotFound(SectionError):
    """No section matches the query."""

    code = "sectionNotFound"


class SectionAmbiguous(SectionError):
    """More than one section matches the query at the winning match stage."""

    code = "sectionAmbiguous"


def _line_body(line: str) -> str:
    """Return one line without its line terminator."""
    parts = line.splitlines()
    return parts[0] if parts else ""


def _is_delimiter(line: str) -> bool:
    return _line_body(line).rstrip(" \t") == "---"


def split_frontmatter(text: str) -> tuple[str, str]:
    """Split a leading ``---`` frontmatter block from the rest of the document.

    The returned pair always concatenates back to ``text``. A leading BOM stays
    with the frontmatter part.
    """
    prefix = _BOM if text.startswith(_BOM) else ""
    body = text[len(prefix) :]
    lines = body.splitlines(keepends=True)
    if not lines or not _is_delimiter(lines[0]):
        return "", text
    for index in range(1, len(lines)):
        if _is_delimiter(lines[index]):
            cut = len(prefix) + len("".join(lines[: index + 1]))
            return text[:cut], text[cut:]
    return "", text


def _fold(value: str) -> str:
    decomposed = unicodedata.normalize("NFKD", value)
    return "".join(char for char in decomposed if not unicodedata.combining(char)).casefold()


def _slugify(title: str) -> str:
    slug = _NON_ALNUM_RE.sub("-", _fold(title)).strip("-")
    return slug or "section"


def _unique_slug(slug: str, used: set[str]) -> str:
    if slug not in used:
        return slug
    counter = 2
    while f"{slug}-{counter}" in used:
        counter += 1
    return f"{slug}-{counter}"


def _normalize_title(value: str) -> str:
    return " ".join(_fold(value).split())


def _path_text(section: Section) -> str:
    return "/".join(section.path)


def _closes_fence(body: str, fence: tuple[str, int]) -> bool:
    char, length = fence
    match = _FENCE_CLOSE_RE.match(body)
    if not match:
        return False
    marker = match.group(1)
    return marker[0] == char and len(marker) >= length


def _heading_title(body: str) -> tuple[int, str] | None:
    match = _HEADING_RE.match(body)
    if not match:
        return None
    title = _CLOSING_HASHES_RE.sub("", match.group(2)).strip()
    if not title:
        return None
    return len(match.group(1)), title


def parse_sections(text: str) -> list[Section]:
    """Return every non-empty ATX heading outside frontmatter and fenced code."""
    lines = text.splitlines(keepends=True)
    frontmatter, _ = split_frontmatter(text)
    first_body_line = len(frontmatter.splitlines(keepends=True))

    headings: list[tuple[int, int, str]] = []
    fence: tuple[str, int] | None = None
    for index in range(first_body_line, len(lines)):
        body = _line_body(lines[index])
        if fence is not None:
            if _closes_fence(body, fence):
                fence = None
            continue
        opening = _FENCE_OPEN_RE.match(body)
        if opening and not (opening.group(1)[0] == "`" and "`" in opening.group(2)):
            marker = opening.group(1)
            fence = (marker[0], len(marker))
            continue
        heading = _heading_title(body)
        if heading is not None:
            headings.append((index, heading[0], heading[1]))

    sections: list[Section] = []
    used_slugs: set[str] = set()
    stack: list[tuple[int, str]] = []
    for position, (index, level, title) in enumerate(headings):
        slug = _unique_slug(_slugify(title), used_slugs)
        used_slugs.add(slug)
        while stack and stack[-1][0] >= level:
            stack.pop()
        path = tuple(ancestor for _, ancestor in stack) + (slug,)
        stack.append((level, slug))
        end = len(lines)
        for next_index, next_level, _ in headings[position + 1 :]:
            if next_level <= level:
                end = next_index
                break
        sections.append(Section(slug=slug, title=title, level=level, start=index, end=end, path=path))
    return sections


def section_text(text: str, section: Section) -> str:
    """Return the section's source text with original line endings preserved."""
    return "".join(text.splitlines(keepends=True)[section.start : section.end])


def find_section(sections: list[Section], query: str) -> Section:
    """Resolve a query by slug, path, normalized title, then title substring."""
    cleaned = query.strip().lstrip("# \t").rstrip()
    all_candidates = [_path_text(section) for section in sections]
    if not cleaned:
        raise SectionNotFound("Section query is empty", query, all_candidates)
    title_key = _normalize_title(cleaned)

    def exact_path(items: list[Section]) -> list[Section]:
        return [section for section in items if _path_text(section) == cleaned]

    def path_suffix(items: list[Section]) -> list[Section]:
        return [section for section in items if _path_text(section).endswith("/" + cleaned)]

    stages = (
        lambda items: [section for section in items if section.slug == cleaned],
        lambda items: exact_path(items) or path_suffix(items),
        lambda items: [section for section in items if _normalize_title(section.title) == title_key],
        lambda items: [section for section in items if title_key in _normalize_title(section.title)],
    )
    for stage in stages:
        matches = stage(sections)
        if len(matches) == 1:
            return matches[0]
        if len(matches) > 1:
            candidates = [_path_text(section) for section in matches]
            raise SectionAmbiguous(
                f"Section query {query!r} matches {len(matches)} sections; use a slug or full path",
                query,
                candidates,
            )
    raise SectionNotFound(f"No section matches {query!r}", query, all_candidates)


def file_sha256(path: Path) -> str:
    """Return the hex SHA-256 of the raw file bytes."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def text_sha256(text: str) -> str:
    """Return the hex SHA-256 of UTF-8 text with CRLF normalized to LF."""
    return hashlib.sha256(text.replace("\r\n", "\n").encode("utf-8")).hexdigest()


def estimate_tokens(text: str) -> int:
    """Return the deterministic content estimate used by the resource resolver."""
    return max(1, (len(text) + 3) // 4)
