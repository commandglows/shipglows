#!/usr/bin/env python3
"""Deterministic, read-only editorial content-tree audit CLI (100% Python stdlib).

Audits one ShipGlows content-tree site (`site <path>`) or a portfolio of repos
(`portfolio [paths...] --workspace <dir>`) directly from `.shipglows.content.json`,
`src/content/taxonomy.yaml`, and `src/content/articles/<locale>/<slug>.md` with
zero external dependencies (no PyYAML required).
"""

from __future__ import annotations

import argparse
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import re
import statistics
import sys
import tempfile
from typing import Any

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from shipglows_http import load_contract_bridge  # noqa: E402

MANIFEST_FILE = ".shipglows.content.json"
TAXONOMY_FILE = "src/content/taxonomy.yaml"
ARTICLES_DIR = "src/content/articles"
CONTENT_SCHEMA = "shipglows-content/v1"
AUDIT_SCHEMA = "shipglows-content-audit/v1"
PORTFOLIO_SCHEMA = "shipglows-content-portfolio-audit/v1"
CONTENT_AUDIT_HISTORY_ENV = "SHIPGLOWS_CONTENT_AUDIT_HISTORY_PATH"
CONTENT_AUDIT_HISTORY_FILENAME = "content-audit.v1.json"
MAX_TAXONOMY_DEPTH = 4
MAX_PORTFOLIO_SITES_CAP = 30
SAMPLE_LIMIT = 25

ADOPTION_SKIP_DIRS = frozenset({"node_modules", ".astro", "dist", ".git", ".vercel"})
ADOPTION_TEXT_EXTS = frozenset({".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".astro", ".mts", ".cts"})
ADOPTION_BRICKS: tuple[tuple[str, str, str], ...] = (
    ("shared_collection_schemas", "Schémas articles + taxonomie", "Collection partagée"),
    ("graph_related_articles", "Articles liés (via graphe)", "getRelatedArticles()"),
    ("shared_hub_data", "Orchestration pages Hubs", "getTopicHubData()"),
    ("content_graph_endpoint", "Endpoint /content-graph.json", "createContentGraphEndpoint()"),
    ("shared_breadcrumbs", "Fil d’Ariane partagé", "astro-seo/breadcrumbs"),
    ("shared_toc", "Sommaire / TOC sans style", "<TableOfContents />"),
    ("shared_reading_helpers", "Temps de lecture & dates UTC", "estimateReadingMinutes()"),
    ("articles_rss_feed", "Flux RSS articles", "buildArticlesFeed()"),
)
BLOCK_COMMENT_RE = re.compile(r"/\*[\s\S]*?\*/")
HTML_COMMENT_RE = re.compile(r"<!--[\s\S]*?-->")
LINE_COMMENT_RE = re.compile(r"^\s*//.*$", re.MULTILINE)
CONTENT_GRAPH_HELPER_RE = re.compile(r"\b(?:createContentGraphEndpoint|contentGraphResponse)\b")
GRAPH_RELATED_RE = re.compile(r"\b(?:getRelatedArticles|getBacklinks)\b")
HUB_DATA_RE = re.compile(r"\bgetTopicHubData\b")
BREADCRUMBS_IMPORT_RE = re.compile(
    r"""(?:\bfrom\s+|\bimport\s*\(\s*|\bimport\s+)["']@shipglows/astro-seo/breadcrumbs(?:\.astro)?["']"""
)
TOC_IMPORT_RE = re.compile(
    r"""(?:\bfrom\s+|\bimport\s*\(\s*|\bimport\s+)["']@shipglows/astro-content/TableOfContents\.astro["']"""
)
RSS_HELPER_RE = re.compile(r"\bbuildArticlesFeed\b")
EXCLUDED_FEED_SEGMENTS = ("updates", "nouveautes", "nouveautés")
CONFIG_CANDIDATES = ("src/content.config.ts", "src/content.config.mjs", "src/content.config.js")

CATCH_ALL_SLUGS = frozenset({"autres", "autre", "divers", "misc", "other", "others"})
SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
FRONTMATTER_RE = re.compile(r"^---\r?\n([\s\S]*?)\r?\n---\r?\n?([\s\S]*)$")
EMPTY_FRONTMATTER_RE = re.compile(r"^---\r?\n---\r?\n?([\s\S]*)$")
FENCE_RE = re.compile(r"^(```|~~~)[\s\S]*?^\1", re.MULTILINE)
INLINE_CODE_RE = re.compile(r"`[^`\n]*`")
WIKILINK_RE = re.compile(r"\[\[([^\]|#]+)(#[^\]|]*)?(?:\|([^\]]*))?\]\]")
H2_RE = re.compile(r"^##\s+", re.MULTILINE)
MEDIA_RE = re.compile(r"!\[[^\]]*\]\([^)]+\)|<(?:img|figure|video|iframe)\b", re.IGNORECASE)
DATE_ONLY_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")
ISO_DT_RE = re.compile(
    r"^(\d{4}-\d{2}-\d{2})[T ](\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?)(Z|[+-]\d{2}:?\d{2})?$"
)
INT_RE = re.compile(r"^-?(?:0|[1-9][0-9]*)$")
FLOAT_RE = re.compile(r"^-?(?:0|[1-9][0-9]*)\.[0-9]+(?:[eE][+-]?[0-9]+)?$")
BLOCK_HEADER_RE = re.compile(r"^([|>])([+-]?)([1-9]?)$")


class ContentAuditError(RuntimeError):
    """Structured CLI error mapped explicitly to ShipGlows contract error codes."""

    def __init__(
        self,
        code: str,
        message: str,
        *,
        exit_code: int = 1,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.exit_code = exit_code
        self.details = details


class YamlParseError(ValueError):
    """Raised when the stdlib YAML subset parser encounters malformed input."""


# ---------------------------------------------------------------------------
# Stdlib YAML subset parser (covers block mappings, sequences, inline flow,
# quoted escapes, comments outside quotes, BOM, CRLF, and block scalars).
# ---------------------------------------------------------------------------


def _strip_yaml_comment(line: str) -> str:
    """Strip a trailing `# ...` comment outside single/double quotes."""
    in_double = False
    in_single = False
    escaped = False
    at_token_start = True
    i = 0
    n = len(line)
    while i < n:
        ch = line[i]
        if in_double:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_double = False
                at_token_start = False
            i += 1
            continue
        if in_single:
            if ch == "'":
                if i + 1 < n and line[i + 1] == "'":
                    i += 2
                    continue
                in_single = False
                at_token_start = False
            i += 1
            continue
        if ch == "#" and (i == 0 or line[i - 1] in (" ", "\t")):
            return line[:i].rstrip()
        if ch == '"' and at_token_start:
            in_double = True
            at_token_start = False
        elif ch == "'" and at_token_start:
            in_single = True
            at_token_start = False
        elif ch in (" ", "\t", ":", ",", "[", "{"):
            at_token_start = True
        elif ch == "-" and at_token_start and (i + 1 >= n or line[i + 1] in (" ", "\t")):
            at_token_start = True
        else:
            at_token_start = False
        i += 1
    return line.rstrip()


def _unescape_double_quoted(content: str) -> str:
    out: list[str] = []
    i = 0
    n = len(content)
    simple = {
        '"': '"',
        "\\": "\\",
        "/": "/",
        "n": "\n",
        "r": "\r",
        "t": "\t",
        "b": "\b",
        "f": "\f",
        "0": "\0",
        " ": " ",
        "a": "\a",
        "v": "\v",
        "e": "\x1b",
    }
    while i < n:
        ch = content[i]
        if ch != "\\":
            out.append(ch)
            i += 1
            continue
        if i + 1 >= n:
            raise YamlParseError("Unterminated escape sequence in double-quoted string.")
        nxt = content[i + 1]
        if nxt in simple:
            out.append(simple[nxt])
            i += 2
        elif nxt == "x" and i + 3 < n:
            out.append(chr(int(content[i + 2 : i + 4], 16)))
            i += 4
        elif nxt == "u" and i + 5 < n:
            out.append(chr(int(content[i + 2 : i + 6], 16)))
            i += 6
        elif nxt == "U" and i + 9 < n:
            out.append(chr(int(content[i + 2 : i + 10], 16)))
            i += 10
        elif nxt == "\n":
            i += 2
            while i < n and content[i] in (" ", "\t"):
                i += 1
        else:
            out.append(nxt)
            i += 2
    return "".join(out)


def _unescape_single_quoted(content: str) -> str:
    return content.replace("''", "'")


def _parse_scalar(raw: str) -> Any:
    text = raw.strip()
    if text == "":
        return None
    if len(text) >= 2 and text[0] == '"' and text[-1] == '"':
        return _unescape_double_quoted(text[1:-1])
    if len(text) >= 2 and text[0] == "'" and text[-1] == "'":
        return _unescape_single_quoted(text[1:-1])
    if text in ("null", "Null", "NULL", "~"):
        return None
    if text in ("true", "True", "TRUE"):
        return True
    if text in ("false", "False", "FALSE"):
        return False
    if INT_RE.match(text):
        try:
            return int(text)
        except ValueError:
            return text
    if FLOAT_RE.match(text):
        try:
            return float(text)
        except ValueError:
            return text
    return text


def _find_quoted_end(text: str, start: int) -> int:
    """Return index of matching closing quote, or -1 if unclosed."""
    quote = text[start]
    i = start + 1
    n = len(text)
    if quote == '"':
        escaped = False
        while i < n:
            ch = text[i]
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                return i
            i += 1
        return -1
    while i < n:
        if text[i] == "'":
            if i + 1 < n and text[i + 1] == "'":
                i += 2
                continue
            return i
        i += 1
    return -1


def _split_mapping_entry(text: str) -> tuple[str, str] | None:
    """Split `key: value` outside quotes; return None if not a mapping entry."""
    s = text.lstrip()
    if not s:
        return None
    if s[0] in ('"', "'"):
        end = _find_quoted_end(s, 0)
        if end < 0:
            raise YamlParseError(f"Unterminated quoted key in: {text!r}")
        rest = s[end + 1 :]
        stripped_rest = rest.lstrip(" \t")
        if stripped_rest.startswith(":") and (
            len(stripped_rest) == 1 or stripped_rest[1] in (" ", "\t")
        ):
            key = _parse_scalar(s[: end + 1])
            val = stripped_rest[1:].strip()
            return str(key), val
        return None

    i = 0
    n = len(s)
    brace = 0
    bracket = 0
    while i < n:
        ch = s[i]
        if ch == "{":
            brace += 1
        elif ch == "}":
            brace = max(0, brace - 1)
        elif ch == "[":
            bracket += 1
        elif ch == "]":
            bracket = max(0, bracket - 1)
        elif ch == ":" and brace == 0 and bracket == 0:
            if i + 1 == n or s[i + 1] in (" ", "\t"):
                key = s[:i].strip()
                if key:
                    return key, s[i + 1 :].strip()
        i += 1
    return None


def _flow_depth_delta(text: str) -> tuple[int, bool]:
    """Return net brace/bracket depth change and whether a quote stayed open."""
    depth = 0
    in_double = False
    in_single = False
    escaped = False
    at_token_start = True
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if in_double:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_double = False
                at_token_start = False
            i += 1
            continue
        if in_single:
            if ch == "'":
                if i + 1 < n and text[i + 1] == "'":
                    i += 2
                    continue
                in_single = False
                at_token_start = False
            i += 1
            continue
        if ch == '"' and at_token_start:
            in_double = True
            at_token_start = False
        elif ch == "'" and at_token_start:
            in_single = True
            at_token_start = False
        elif ch in ("{", "["):
            depth += 1
            at_token_start = True
        elif ch in ("}", "]"):
            depth -= 1
            at_token_start = False
        elif ch in (" ", "\t", ",", ":"):
            at_token_start = True
        else:
            at_token_start = False
        i += 1
    return depth, (in_double or in_single)


def _split_flow_items(inner: str) -> list[str]:
    items: list[str] = []
    start = 0
    brace = 0
    bracket = 0
    in_double = False
    in_single = False
    escaped = False
    at_token_start = True
    i = 0
    n = len(inner)
    while i < n:
        ch = inner[i]
        if in_double:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_double = False
                at_token_start = False
            i += 1
            continue
        if in_single:
            if ch == "'":
                if i + 1 < n and inner[i + 1] == "'":
                    i += 2
                    continue
                in_single = False
                at_token_start = False
            i += 1
            continue
        if ch == '"' and at_token_start:
            in_double = True
            at_token_start = False
        elif ch == "'" and at_token_start:
            in_single = True
            at_token_start = False
        elif ch == "{":
            brace += 1
            at_token_start = True
        elif ch == "}":
            brace -= 1
            at_token_start = False
        elif ch == "[":
            bracket += 1
            at_token_start = True
        elif ch == "]":
            bracket -= 1
            at_token_start = False
        elif ch == "," and brace == 0 and bracket == 0:
            items.append(inner[start:i].strip())
            start = i + 1
            at_token_start = True
        elif ch in (" ", "\t", ":"):
            at_token_start = True
        else:
            at_token_start = False
        i += 1
    tail = inner[start:].strip()
    if tail:
        items.append(tail)
    return items


def _parse_flow_value(text: str) -> Any:
    s = text.strip()
    if not s:
        return None
    if s[0] == "{":
        if s[-1] != "}":
            raise YamlParseError(f"Unclosed flow mapping: {s[:80]!r}")
        inner = s[1:-1].strip()
        if not inner:
            return {}
        result: dict[str, Any] = {}
        for item in _split_flow_items(inner):
            if not item:
                continue
            pair = _split_mapping_entry(item)
            if pair is None:
                raise YamlParseError(f"Invalid flow mapping entry: {item!r}")
            k, v = pair
            result[k] = _parse_flow_value(v) if v else None
        return result
    if s[0] == "[":
        if s[-1] != "]":
            raise YamlParseError(f"Unclosed flow sequence: {s[:80]!r}")
        inner = s[1:-1].strip()
        if not inner:
            return []
        return [_parse_flow_value(item) for item in _split_flow_items(inner) if item != ""]
    return _parse_scalar(s)


def _leading_spaces(line: str) -> int:
    return len(line) - len(line.lstrip(" "))


def _collect_multiline_value(
    raw_lines: list[str],
    idx: int,
    first_value: str,
) -> tuple[str, int]:
    """Join continuation lines for unclosed flow collections or quoted strings."""
    text = first_value
    depth, open_quote = _flow_depth_delta(text)
    if depth <= 0 and not open_quote:
        return text, idx + 1
    i = idx + 1
    while i < len(raw_lines):
        stripped = _strip_yaml_comment(raw_lines[i])
        if not stripped.strip():
            text += "\n"
            i += 1
            continue
        text += " " + stripped.strip()
        depth, open_quote = _flow_depth_delta(text)
        if depth <= 0 and not open_quote:
            return text, i + 1
        i += 1
    raise YamlParseError(f"Unclosed flow collection or quoted string starting with: {first_value[:60]!r}")


def _parse_block_scalar(
    raw_lines: list[str],
    idx: int,
    parent_indent: int,
    header: str,
) -> tuple[str, int]:
    m = BLOCK_HEADER_RE.match(header)
    if not m:
        raise YamlParseError(f"Invalid block scalar header: {header!r}")
    style, chomp, explicit_indent = m.group(1), m.group(2), m.group(3)
    block_indent: int | None = parent_indent + int(explicit_indent) if explicit_indent else None
    collected: list[str] = []
    i = idx + 1
    while i < len(raw_lines):
        raw = raw_lines[i]
        if raw.strip() == "":
            collected.append("")
            i += 1
            continue
        indent = _leading_spaces(raw)
        if block_indent is None:
            if indent <= parent_indent:
                break
            block_indent = indent
        elif indent < block_indent:
            break
        collected.append(raw[block_indent:])
        i += 1

    trailing_blanks = 0
    while collected and collected[-1] == "":
        collected.pop()
        trailing_blanks += 1

    if style == "|":
        text = "\n".join(collected)
    else:
        paragraphs: list[str] = []
        buf: list[str] = []
        for entry in collected:
            if entry == "":
                if buf:
                    paragraphs.append(" ".join(buf))
                    buf = []
                paragraphs.append("")
            else:
                buf.append(entry.strip())
        if buf:
            paragraphs.append(" ".join(buf))
        text = "\n".join(paragraphs)

    if chomp == "-":
        return text, i
    if chomp == "+":
        return text + ("\n" * (trailing_blanks + (1 if collected else 0))), i
    return (text + "\n") if collected else "", i


def _next_content_line(raw_lines: list[str], idx: int) -> tuple[int, int, str] | None:
    i = idx
    while i < len(raw_lines):
        cleaned = _strip_yaml_comment(raw_lines[i])
        stripped = cleaned.lstrip(" ")
        if stripped != "":
            return i, len(cleaned) - len(stripped), stripped
        i += 1
    return None


def _collect_plain_scalar(
    raw_lines: list[str],
    idx: int,
    parent_indent: int,
    inline_value: str,
) -> tuple[Any, int]:
    """Parse a plain scalar, joining indented continuation lines with spaces."""
    parts = [inline_value]
    next_idx = idx + 1
    while next_idx < len(raw_lines):
        nxt = _next_content_line(raw_lines, next_idx)
        if nxt is None:
            break
        nxt_idx, nxt_indent, nxt_text = nxt
        if nxt_indent <= parent_indent:
            next_idx = nxt_idx
            break
        parts.append(nxt_text)
        next_idx = nxt_idx + 1
    return _parse_scalar(" ".join(parts)), next_idx


def _parse_block_value_for_key(
    raw_lines: list[str],
    idx: int,
    key_indent: int,
    inline_value: str,
) -> tuple[Any, int]:
    if inline_value == "":
        nxt = _next_content_line(raw_lines, idx + 1)
        if nxt is None:
            return None, len(raw_lines)
        nxt_idx, nxt_indent, nxt_text = nxt
        if nxt_indent > key_indent:
            return _parse_node(raw_lines, nxt_idx, nxt_indent)
        if nxt_indent == key_indent and (nxt_text == "-" or nxt_text.startswith("- ")):
            return _parse_sequence(raw_lines, nxt_idx, nxt_indent)
        return None, nxt_idx
    if BLOCK_HEADER_RE.match(inline_value):
        return _parse_block_scalar(raw_lines, idx, key_indent, inline_value)
    if inline_value[0] in ("{", "[", '"', "'"):
        combined, next_idx = _collect_multiline_value(raw_lines, idx, inline_value)
        return _parse_flow_value(combined), next_idx
    return _collect_plain_scalar(raw_lines, idx, key_indent, inline_value)


def _parse_mapping(
    raw_lines: list[str],
    idx: int,
    base_indent: int,
    initial: dict[str, Any] | None = None,
) -> tuple[dict[str, Any], int]:
    result: dict[str, Any] = dict(initial) if initial is not None else {}
    i = idx
    while i < len(raw_lines):
        nxt = _next_content_line(raw_lines, i)
        if nxt is None:
            return result, len(raw_lines)
        cur_idx, indent, text = nxt
        if indent < base_indent:
            return result, cur_idx
        if indent > base_indent:
            raise YamlParseError(f"Unexpected indentation at line {cur_idx + 1}: {text!r}")
        if text == "-" or text.startswith("- "):
            return result, cur_idx
        pair = _split_mapping_entry(text)
        if pair is None:
            raise YamlParseError(f"Expected mapping entry at line {cur_idx + 1}: {text!r}")
        key, inline_val = pair
        value, i = _parse_block_value_for_key(raw_lines, cur_idx, base_indent, inline_val)
        result[key] = value
    return result, i


def _parse_sequence(raw_lines: list[str], idx: int, base_indent: int) -> tuple[list[Any], int]:
    items: list[Any] = []
    i = idx
    while i < len(raw_lines):
        nxt = _next_content_line(raw_lines, i)
        if nxt is None:
            return items, len(raw_lines)
        cur_idx, indent, text = nxt
        if indent < base_indent:
            return items, cur_idx
        if indent > base_indent:
            raise YamlParseError(f"Unexpected indentation inside sequence at line {cur_idx + 1}: {text!r}")
        if not (text == "-" or text.startswith("- ")):
            return items, cur_idx
        after_dash = "" if text == "-" else text[2:]
        after_dash_trimmed = after_dash.lstrip(" ")
        if after_dash_trimmed == "":
            sub = _next_content_line(raw_lines, cur_idx + 1)
            if sub is None or sub[1] <= base_indent:
                items.append(None)
                i = cur_idx + 1
            else:
                item, i = _parse_node(raw_lines, sub[0], sub[1])
                items.append(item)
            continue
        if after_dash_trimmed[0] in ("{", "["):
            combined, i = _collect_multiline_value(raw_lines, cur_idx, after_dash_trimmed)
            items.append(_parse_flow_value(combined))
            continue
        if BLOCK_HEADER_RE.match(after_dash_trimmed):
            item, i = _parse_block_scalar(raw_lines, cur_idx, base_indent, after_dash_trimmed)
            items.append(item)
            continue
        pair = _split_mapping_entry(after_dash_trimmed)
        if pair is not None:
            key_indent = base_indent + 2 + (len(after_dash) - len(after_dash_trimmed))
            key, inline_val = pair
            first_val, next_i = _parse_block_value_for_key(raw_lines, cur_idx, key_indent, inline_val)
            entry, i = _parse_mapping(raw_lines, next_i, key_indent, initial={key: first_val})
            items.append(entry)
            continue
        if after_dash_trimmed[0] in ('"', "'"):
            combined, i = _collect_multiline_value(raw_lines, cur_idx, after_dash_trimmed)
            items.append(_parse_flow_value(combined))
            continue
        scalar, i = _collect_plain_scalar(raw_lines, cur_idx, base_indent, after_dash_trimmed)
        items.append(scalar)
    return items, i


def _parse_node(raw_lines: list[str], idx: int, base_indent: int) -> tuple[Any, int]:
    nxt = _next_content_line(raw_lines, idx)
    if nxt is None:
        return None, len(raw_lines)
    cur_idx, indent, text = nxt
    if text == "-" or text.startswith("- "):
        return _parse_sequence(raw_lines, cur_idx, indent)
    if text[0] in ("{", "["):
        combined, next_idx = _collect_multiline_value(raw_lines, cur_idx, text)
        return _parse_flow_value(combined), next_idx
    if _split_mapping_entry(text) is not None:
        return _parse_mapping(raw_lines, cur_idx, indent)
    return _parse_scalar(text), cur_idx + 1


def parse_yaml_subset(raw_text: str) -> Any:
    """Parse ShipGlows taxonomy YAML and Markdown frontmatter using stdlib only."""
    cleaned = raw_text.removeprefix("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
    raw_lines = cleaned.split("\n")
    # Ignore optional YAML document start/end markers at column 0.
    while raw_lines and raw_lines[0].strip() in ("", "---"):
        if raw_lines[0].strip() == "---":
            raw_lines = raw_lines[1:]
            break
        raw_lines = raw_lines[1:]
    trimmed_lines: list[str] = []
    for line in raw_lines:
        if line.strip() == "...":
            break
        trimmed_lines.append(line)
    nxt = _next_content_line(trimmed_lines, 0)
    if nxt is None:
        return None
    cur_idx, indent, _ = nxt
    value, next_idx = _parse_node(trimmed_lines, cur_idx, indent)
    leftover = _next_content_line(trimmed_lines, next_idx)
    if leftover is not None:
        raise YamlParseError(f"Unexpected trailing YAML at line {leftover[0] + 1}: {leftover[2]!r}")
    return value


def split_frontmatter(raw: str) -> tuple[dict[str, Any], str]:
    """Split YAML frontmatter from Markdown body (UTF-8 BOM and CRLF safe)."""
    text = raw.removeprefix("\ufeff")
    match = FRONTMATTER_RE.match(text)
    if match:
        parsed = parse_yaml_subset(match.group(1))
        if parsed is None:
            return {}, match.group(2)
        if not isinstance(parsed, dict):
            raise YamlParseError("Frontmatter must be a YAML mapping.")
        return parsed, match.group(2)
    empty = EMPTY_FRONTMATTER_RE.match(text)
    if empty:
        return {}, empty.group(1)
    return {}, text


# ---------------------------------------------------------------------------
# Content-tree model (exact parity with @shipglows/astro-content/model.mjs)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ArticleRecord:
    id: str
    locale: str
    slug: str
    path: Path
    title: str
    description: str | None
    sidebar_label: str | None
    topic: str
    hub_for: str | None
    draft: bool
    translation_key: str | None
    publish_date: str | None
    updated_date: str | None
    tags: tuple[str, ...]
    order: int | float | None
    url: str
    body: str
    has_media: bool = False


def _resolve_site_root(raw_path: str | Path) -> Path:
    candidate = Path(raw_path).expanduser().resolve()
    if (candidate / MANIFEST_FILE).is_file():
        return candidate
    nested = candidate / "site"
    if (nested / MANIFEST_FILE).is_file():
        return nested
    raise ContentAuditError(
        "NOT_FOUND",
        f"Content manifest '{MANIFEST_FILE}' not found under '{candidate}' or '{nested}'.",
        exit_code=1,
    )


def _read_text_utf8(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ContentAuditError("LOCAL_IO_ERROR", f"Failed to read '{path}': {exc}") from None
    except UnicodeDecodeError as exc:
        raise ContentAuditError("CONFIG_INVALID", f"Invalid UTF-8 in '{path}': {exc}") from None


def _read_manifest(site_root: Path) -> dict[str, Any]:
    manifest_path = site_root / MANIFEST_FILE
    if not manifest_path.is_file():
        raise ContentAuditError("NOT_FOUND", f"Content manifest missing: {manifest_path}")
    raw = _read_text_utf8(manifest_path).removeprefix("\ufeff")
    try:
        manifest = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ContentAuditError("CONFIG_INVALID", f"Invalid JSON in {manifest_path}: {exc}") from None
    if not isinstance(manifest, dict):
        raise ContentAuditError("CONTRACT_ERROR", f"{MANIFEST_FILE} must be a JSON object.")
    if manifest.get("schema") != CONTENT_SCHEMA:
        raise ContentAuditError(
            "CONTRACT_ERROR",
            f"Unsupported content manifest schema: {manifest.get('schema')!r}",
        )
    locales = manifest.get("locales")
    default_locale = manifest.get("defaultLocale")
    if not isinstance(locales, list) or not locales or not all(isinstance(loc, str) and loc for loc in locales):
        raise ContentAuditError("CONTRACT_ERROR", f"{MANIFEST_FILE}: 'locales' must be a non-empty string array.")
    if default_locale not in locales:
        raise ContentAuditError("CONTRACT_ERROR", f"{MANIFEST_FILE}: 'defaultLocale' must be one of 'locales'.")
    trailing = manifest.get("trailingSlash")
    if trailing is not None and trailing not in ("never", "always"):
        raise ContentAuditError("CONTRACT_ERROR", f"{MANIFEST_FILE}: 'trailingSlash' must be 'never' or 'always'.")
    return manifest


def _finish_url(manifest: dict[str, Any], url: str) -> str:
    if manifest.get("trailingSlash") == "always" and not url.endswith("/"):
        return f"{url}/"
    return url


def _locale_prefix(manifest: dict[str, Any], locale: str) -> str:
    if locale == manifest["defaultLocale"] and not manifest.get("prefixDefaultLocale", False):
        return ""
    return f"/{locale}"


def _node_path(by_id: dict[str, dict[str, Any]], node_id: str) -> list[dict[str, Any]]:
    path: list[dict[str, Any]] = []
    seen: set[str] = set()
    cursor_id: str | None = node_id
    while cursor_id is not None:
        node = by_id.get(cursor_id)
        if node is None:
            break
        if cursor_id in seen:
            raise ContentAuditError("CONTRACT_ERROR", f"Taxonomy cycle at {cursor_id}")
        seen.add(cursor_id)
        path.insert(0, node)
        cursor_id = node.get("parent")
    return path


def _node_url(manifest: dict[str, Any], by_id: dict[str, dict[str, Any]], locale: str, node_id: str) -> str:
    path = _node_path(by_id, node_id)
    pillar_slug = path[0]["labels"][locale]["slug"]
    prefix = _locale_prefix(manifest, locale)
    raw = f"{prefix}/{pillar_slug}" if len(path) == 1 else f"{prefix}/{pillar_slug}/{path[-1]['labels'][locale]['slug']}"
    return _finish_url(manifest, raw)


def _article_url(
    manifest: dict[str, Any],
    by_id: dict[str, dict[str, Any]],
    locale: str,
    slug: str,
    topic: str,
) -> str:
    path = _node_path(by_id, topic)
    if not path:
        raise ContentAuditError("CONTRACT_ERROR", f"Unknown topic {topic!r} for {locale}/{slug}")
    pillar_slug = path[0]["labels"][locale]["slug"]
    return _finish_url(manifest, f"{_locale_prefix(manifest, locale)}/{pillar_slug}/{slug}")


def _load_taxonomy(site_root: Path, manifest: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, dict[str, Any]]]:
    tax_path = site_root / TAXONOMY_FILE
    if not tax_path.is_file():
        raise ContentAuditError("NOT_FOUND", f"Taxonomy file missing: {tax_path}")
    try:
        parsed = parse_yaml_subset(_read_text_utf8(tax_path))
    except YamlParseError as exc:
        raise ContentAuditError("CONFIG_INVALID", f"Invalid YAML in {tax_path}: {exc}") from None
    nodes = parsed if parsed is not None else []
    if not isinstance(nodes, list):
        raise ContentAuditError("CONTRACT_ERROR", f"{TAXONOMY_FILE} must be a YAML list of nodes.")

    by_id: dict[str, dict[str, Any]] = {}
    for node in nodes:
        if not isinstance(node, dict):
            raise ContentAuditError("CONTRACT_ERROR", f"Each taxonomy node in {TAXONOMY_FILE} must be a mapping.")
        node_id = node.get("id")
        if not isinstance(node_id, str) or not SLUG_RE.match(node_id):
            raise ContentAuditError("CONTRACT_ERROR", f"Invalid taxonomy id: {node_id!r}")
        if node_id in by_id:
            raise ContentAuditError("CONTRACT_ERROR", f"Duplicate taxonomy id: {node_id}")
        by_id[node_id] = node

    for node in nodes:
        node_id = node["id"]
        parent = node.get("parent")
        if parent is not None and parent not in by_id:
            raise ContentAuditError("CONTRACT_ERROR", f"Taxonomy node {node_id} has unknown parent {parent!r}")
        labels = node.get("labels")
        if not isinstance(labels, dict):
            raise ContentAuditError("CONTRACT_ERROR", f"Taxonomy node {node_id} is missing labels.")
        for locale in manifest["locales"]:
            label = labels.get(locale)
            if (
                not isinstance(label, dict)
                or not label.get("slug")
                or not label.get("title")
                or not label.get("description")
            ):
                raise ContentAuditError(
                    "CONTRACT_ERROR",
                    f"Taxonomy node {node_id} lacks a complete {locale} label.",
                )
            slug = str(label["slug"])
            if not SLUG_RE.match(slug):
                raise ContentAuditError("CONTRACT_ERROR", f"Taxonomy node {node_id} has an invalid {locale} slug: {slug!r}")
            if slug in CATCH_ALL_SLUGS or node_id in CATCH_ALL_SLUGS:
                raise ContentAuditError("CONTRACT_ERROR", f"Catch-all taxonomy node is forbidden: {node_id}")
        if len(_node_path(by_id, node_id)) > MAX_TAXONOMY_DEPTH:
            raise ContentAuditError(
                "CONTRACT_ERROR",
                f"Taxonomy node {node_id} is deeper than {MAX_TAXONOMY_DEPTH} levels.",
            )
    return nodes, by_id


def _load_articles(
    site_root: Path,
    manifest: dict[str, Any],
    by_id: dict[str, dict[str, Any]],
) -> list[ArticleRecord]:
    articles_root = site_root / ARTICLES_DIR
    if not articles_root.is_dir():
        raise ContentAuditError("NOT_FOUND", f"Articles directory missing: {articles_root}")

    articles: list[ArticleRecord] = []
    declared_locales = set(manifest["locales"])
    for locale_entry in sorted(articles_root.iterdir(), key=lambda p: p.name):
        if not locale_entry.is_dir():
            continue
        locale = locale_entry.name
        if locale not in declared_locales:
            raise ContentAuditError("CONTRACT_ERROR", f"Article folder '{locale}' is not a declared locale.")
        for child in sorted(locale_entry.iterdir(), key=lambda p: p.name):
            if child.is_dir():
                raise ContentAuditError(
                    "CONTRACT_ERROR",
                    f"Subfolders are not allowed under {ARTICLES_DIR}/{locale}: {child.name}",
                )
            if not child.name.endswith(".md") or child.name.startswith("_"):
                continue
            slug = child.name[:-3]
            try:
                data, body = split_frontmatter(_read_text_utf8(child))
            except YamlParseError as exc:
                raise ContentAuditError("CONFIG_INVALID", f"Invalid frontmatter in {locale}/{child.name}: {exc}") from None

            raw_hub_for = data.get("hubFor")
            hub_for = str(raw_hub_for).strip() if raw_hub_for not in (None, "") else None
            raw_topic = data.get("topic")
            topic = hub_for if hub_for is not None else (str(raw_topic).strip() if raw_topic not in (None, "") else None)
            if not topic or topic not in by_id:
                raise ContentAuditError("CONTRACT_ERROR", f"{locale}/{slug}: unknown topic {topic!r}")

            sidebar = data.get("sidebar")
            sidebar_label = (
                str(sidebar["label"]) if isinstance(sidebar, dict) and sidebar.get("label") not in (None, "") else None
            )
            raw_tags = data.get("tags")
            if isinstance(raw_tags, list):
                tags = tuple(str(t) for t in raw_tags if t is not None and str(t).strip())
            else:
                tags = ()
            raw_order = data.get("order")
            order = raw_order if isinstance(raw_order, (int, float)) and not isinstance(raw_order, bool) else None
            raw_tk = data.get("translationKey")
            translation_key = str(raw_tk).strip() if raw_tk not in (None, "") else None
            raw_pub = data.get("publishDate")
            publish_date = str(raw_pub).strip() if raw_pub not in (None, "") else None
            raw_upd = data.get("updatedDate")
            updated_date = str(raw_upd).strip() if raw_upd not in (None, "") else None
            url = _node_url(manifest, by_id, locale, hub_for) if hub_for else _article_url(manifest, by_id, locale, slug, topic)

            articles.append(
                ArticleRecord(
                    id=f"{locale}/{slug}",
                    locale=locale,
                    slug=slug,
                    path=child,
                    title=str(data.get("title") or slug),
                    description=str(data["description"]) if data.get("description") not in (None, "") else None,
                    sidebar_label=sidebar_label,
                    topic=topic,
                    hub_for=hub_for,
                    draft=data.get("draft") is True,
                    translation_key=translation_key,
                    publish_date=publish_date,
                    updated_date=updated_date,
                    tags=tags,
                    order=order,
                    url=url,
                    body=body,
                    has_media=bool(data.get("image")) or bool(MEDIA_RE.search(_strip_code(body))),
                )
            )
    return articles


def _live_topic_ids(
    by_id: dict[str, dict[str, Any]],
    articles: list[ArticleRecord],
    locale: str,
) -> set[str]:
    live: set[str] = set()
    for article in articles:
        if article.draft or article.locale != locale:
            continue
        for node in _node_path(by_id, article.topic):
            live.add(node["id"])
    return live


def _build_link_targets(
    manifest: dict[str, Any],
    nodes: list[dict[str, Any]],
    by_id: dict[str, dict[str, Any]],
    articles: list[ArticleRecord],
) -> dict[str, dict[str, dict[str, Any]]]:
    targets: dict[str, dict[str, dict[str, Any]]] = {locale: {} for locale in manifest["locales"]}
    for locale in manifest["locales"]:
        live = _live_topic_ids(by_id, articles, locale)
        locale_map = targets[locale]
        for node in nodes:
            slug = str(node["labels"][locale]["slug"])
            if slug in locale_map:
                raise ContentAuditError(
                    "CONTRACT_ERROR",
                    f"Taxonomy nodes {locale_map[slug]['id']} and {node['id']} share the {locale} slug {slug}",
                )
            locale_map[slug] = {
                "kind": "topic",
                "id": node["id"],
                "title": str(node["labels"][locale]["title"]),
                "url": _node_url(manifest, by_id, locale, node["id"]),
                "draft": node["id"] not in live,
            }
    for article in articles:
        locale_map = targets[article.locale]
        if article.hub_for:
            existing = locale_map.get(article.slug)
            if existing is None or existing["kind"] != "topic" or existing["id"] != article.hub_for:
                expected_slug = by_id[article.hub_for]["labels"][article.locale]["slug"]
                raise ContentAuditError(
                    "CONTRACT_ERROR",
                    f"{article.id}: a hubFor article must be named after its node slug ({expected_slug})",
                )
            continue
        if article.slug in locale_map:
            other = locale_map[article.slug]
            raise ContentAuditError(
                "CONTRACT_ERROR",
                f"{article.id}: slug already used by {other['kind']} {other['id']}",
            )
        locale_map[article.slug] = {
            "kind": "article",
            "id": article.id,
            "title": article.title,
            "url": article.url,
            "draft": article.draft,
        }
    return targets


def _drop_escape(text: str) -> str:
    return text[:-1] if text.endswith("\\") else text


def _strip_code(body: str) -> str:
    return INLINE_CODE_RE.sub("", FENCE_RE.sub("", body))


def extract_wikilinks(body: str) -> list[dict[str, str | None]]:
    """Extract wikilinks outside fenced and inline code, matching model.mjs."""
    prose = _strip_code(body)
    links: list[dict[str, str | None]] = []
    for match in WIKILINK_RE.finditer(prose):
        links.append(
            {
                "slug": _drop_escape(match.group(1)).strip(),
                "anchor": _drop_escape(match.group(2) or ""),
                "alias": match.group(3),
            }
        )
    return links


def _parse_iso_date(raw: str | None) -> datetime | None:
    if not raw:
        return None
    text = raw.strip()
    m_date = DATE_ONLY_RE.match(text)
    if m_date:
        try:
            return datetime(int(m_date.group(1)), int(m_date.group(2)), int(m_date.group(3)), tzinfo=timezone.utc)
        except ValueError:
            return None
    m_dt = ISO_DT_RE.match(text)
    if m_dt:
        iso_str = f"{m_dt.group(1)}T{m_dt.group(2)}"
        tz_part = m_dt.group(3)
        if tz_part == "Z":
            iso_str += "+00:00"
        elif tz_part:
            if len(tz_part) == 5 and tz_part[0] in ("+", "-"):
                iso_str += f"{tz_part[:3]}:{tz_part[3:]}"
            else:
                iso_str += tz_part
        try:
            parsed = datetime.fromisoformat(iso_str)
        except ValueError:
            return None
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc)
    return None


def _js_round(value: float) -> int:
    """Match JavaScript Math.round() for non-negative ratios."""
    return math.floor(value + 0.5)


def _compute_health_score(
    *,
    regular_count: int,
    broken_wikilinks: int,
    orphans: int,
    dead_ends: int,
    topics_live: int,
    thin_topics: int,
    total_expected_translation_slots: int,
    missing_translations: int,
    stale_365: int,
    short_articles: int,
) -> int:
    """Exact parity with @shipglows/astro-content auditContentModel healthScore."""
    broken_penalty = min(30, broken_wikilinks * 10)
    orphan_penalty = _js_round((orphans / regular_count) * 25) if regular_count > 0 else 0
    dead_end_penalty = _js_round((dead_ends / regular_count) * 15) if regular_count > 0 else 0
    stale_penalty = _js_round((stale_365 / regular_count) * 10) if regular_count > 0 else 0
    short_penalty = _js_round((short_articles / regular_count) * 10) if regular_count > 0 else 0
    thin_topic_penalty = _js_round((thin_topics / topics_live) * 5) if topics_live > 0 else 0
    translation_penalty = (
        _js_round((missing_translations / total_expected_translation_slots) * 5)
        if total_expected_translation_slots > 0
        else 0
    )
    score = (
        100
        - broken_penalty
        - orphan_penalty
        - dead_end_penalty
        - stale_penalty
        - short_penalty
        - thin_topic_penalty
        - translation_penalty
    )
    return max(0, min(100, score))


def _site_display_name(site_root: Path) -> str:
    if site_root.name == "site" and site_root.parent != site_root:
        return site_root.parent.name
    return site_root.name


def _has_content_graph_endpoint(site_root: Path) -> bool:
    pages_dir = site_root / "src" / "pages"
    if not pages_dir.is_dir():
        return False
    return any(pages_dir.glob("content-graph.json.*"))


def _strip_source_comments(text: str) -> str:
    cleaned = BLOCK_COMMENT_RE.sub("", text)
    cleaned = HTML_COMMENT_RE.sub("", cleaned)
    return LINE_COMMENT_RE.sub("", cleaned)


def _imports_symbols_from_module(text: str, module_pattern: str, symbol_pattern: str) -> bool:
    pattern = re.compile(
        rf"\b(?:import|export)\s+(?:type\s+)?\{{([^}}]*)\}}\s*from\s*[\"']{module_pattern}[\"']",
        re.DOTALL,
    )
    sym_re = re.compile(rf"\b(?:{symbol_pattern})\b")
    for match in pattern.finditer(text):
        if sym_re.search(match.group(1)):
            return True
    return False


def _is_articles_feed_route(rel_posix_path: str, filename: str) -> bool:
    lower_path = rel_posix_path.lower()
    if any(seg in lower_path for seg in EXCLUDED_FEED_SEGMENTS):
        return False
    lower_name = filename.lower()
    return (
        lower_name in ("feed.xml", "rss.xml")
        or lower_name.startswith("feed.xml.")
        or lower_name.startswith("rss.xml.")
    )


def _scan_site_adoption(site_root: Path) -> tuple[dict[str, bool], dict[str, str]]:
    """Read-only scan of site_root/src/ for the 8 shared ShipGlows bricks."""
    statuses: dict[str, str] = {key: "missing" for key, _, _ in ADOPTION_BRICKS}
    src_dir = site_root / "src"
    if not src_dir.is_dir():
        return ({key: False for key, _, _ in ADOPTION_BRICKS}, statuses)

    for rel_cfg in CONFIG_CANDIDATES:
        cfg_path = site_root / rel_cfg
        if not cfg_path.is_file():
            continue
        try:
            cfg_text = _strip_source_comments(cfg_path.read_text(encoding="utf-8", errors="replace"))
        except OSError:
            continue
        if _imports_symbols_from_module(
            cfg_text,
            r"@shipglows/astro-content(?:/[^\"']*)?",
            r"defineArticlesCollection|createArticlesSchema",
        ):
            statuses["shared_collection_schemas"] = "adopted"
            break

    pages_dir = src_dir / "pages"
    if pages_dir.is_dir():
        cg_files = sorted(p for p in pages_dir.glob("content-graph.json.*") if p.is_file())
        if cg_files:
            statuses["content_graph_endpoint"] = "custom"
            for cg_file in cg_files:
                try:
                    cg_text = _strip_source_comments(cg_file.read_text(encoding="utf-8", errors="replace"))
                except OSError:
                    continue
                if CONTENT_GRAPH_HELPER_RE.search(cg_text):
                    statuses["content_graph_endpoint"] = "adopted"
                    break

    has_custom_feed_route = False
    for dirpath, dirnames, filenames in os.walk(src_dir):
        dirnames[:] = [d for d in sorted(dirnames) if d not in ADOPTION_SKIP_DIRS]
        cur_dir = Path(dirpath)
        for fname in sorted(filenames):
            fpath = cur_dir / fname
            if pages_dir.is_dir() and not has_custom_feed_route:
                try:
                    rel_pages = fpath.relative_to(pages_dir).as_posix()
                except ValueError:
                    rel_pages = None
                if rel_pages is not None and _is_articles_feed_route(rel_pages, fname):
                    has_custom_feed_route = True
            if fpath.suffix.lower() not in ADOPTION_TEXT_EXTS:
                continue
            try:
                cleaned = _strip_source_comments(fpath.read_text(encoding="utf-8", errors="replace"))
            except OSError:
                continue
            if statuses["graph_related_articles"] != "adopted" and GRAPH_RELATED_RE.search(cleaned):
                statuses["graph_related_articles"] = "adopted"
            if statuses["shared_hub_data"] != "adopted" and HUB_DATA_RE.search(cleaned):
                statuses["shared_hub_data"] = "adopted"
            if statuses["shared_breadcrumbs"] != "adopted" and BREADCRUMBS_IMPORT_RE.search(cleaned):
                statuses["shared_breadcrumbs"] = "adopted"
            if statuses["shared_toc"] != "adopted" and (
                TOC_IMPORT_RE.search(cleaned)
                or _imports_symbols_from_module(
                    cleaned,
                    r"@shipglows/astro-content(?:/[^\"']*)?",
                    r"filterTocHeadings",
                )
            ):
                statuses["shared_toc"] = "adopted"
            if statuses["shared_reading_helpers"] != "adopted" and _imports_symbols_from_module(
                cleaned,
                r"@shipglows/astro-content(?:/[^\"']*)?",
                r"estimateReadingMinutes|formatArticleDate",
            ):
                statuses["shared_reading_helpers"] = "adopted"
            if statuses["articles_rss_feed"] != "adopted" and RSS_HELPER_RE.search(cleaned):
                statuses["articles_rss_feed"] = "adopted"

    if statuses["articles_rss_feed"] != "adopted" and has_custom_feed_route:
        statuses["articles_rss_feed"] = "custom"

    adoption_bool = {key: statuses[key] == "adopted" for key, _, _ in ADOPTION_BRICKS}
    return adoption_bool, statuses


def _pl(count: int, singular: str, plural: str | None = None) -> str:
    if count <= 1:
        return singular
    return plural if plural is not None else f"{singular}s"


def _build_site_insight(
    *,
    regular_count: int,
    wikilinks: int,
    broken_wikilinks: int,
    draft_waiting_links: int,
    orphans: int,
    dead_ends: int,
    drafts: int,
    by_pillar: dict[str, dict[str, int]],
    active_locales: list[str],
    by_locale: dict[str, int],
    missing_translations: int,
    hubs_with_intro: int,
    topics_live: int,
    thin_topics: int,
    stale_180: int,
    stale_days: int,
) -> str:
    """Produce a concise, factual French insight strictly from real metrics."""
    if broken_wikilinks > 0:
        detail = ""
        if orphans > 0 or dead_ends > 0:
            detail = (
                f" ({orphans} {_pl(orphans, 'orphelin')}, "
                f"{dead_ends} {_pl(dead_ends, 'cul-de-sac', 'culs-de-sac')})"
            )
        return (
            f"{broken_wikilinks} {_pl(broken_wikilinks, 'wikilien cassé', 'wikiliens cassés')} "
            f"à réparer en priorité{detail}."
        )

    if orphans > 0 or dead_ends > 0:
        total_issues = orphans + dead_ends
        top_pillar: str | None = None
        top_stats: dict[str, int] | None = None
        if by_pillar:
            top_pillar, top_stats = max(
                by_pillar.items(),
                key=lambda item: (
                    item[1]["orphans"] + item[1]["dead_ends"],
                    item[1]["orphans"],
                    -item[1]["total"],
                    item[0],
                ),
            )
        if (
            top_pillar is not None
            and top_stats is not None
            and total_issues >= 2
            and (top_stats["orphans"] + top_stats["dead_ends"]) * 2 >= total_issues
        ):
            p_orph = top_stats["orphans"]
            p_dead = top_stats["dead_ends"]
            p_total = top_stats["total"]
            if orphans > 0 and dead_ends > 0:
                base = (
                    f"Concentration : {p_orph}/{orphans} {_pl(orphans, 'orphelin')} "
                    f"et {p_dead}/{dead_ends} {_pl(dead_ends, 'cul-de-sac', 'culs-de-sac')} "
                    f"dans le seul pilier « {top_pillar} » ({p_total} {_pl(p_total, 'fiche')})"
                )
            elif orphans > 0:
                base = (
                    f"Concentration : {p_orph}/{orphans} {_pl(orphans, 'orphelin')} "
                    f"dans le seul pilier « {top_pillar} » ({p_total} {_pl(p_total, 'fiche')})"
                )
            else:
                base = (
                    f"Concentration : {p_dead}/{dead_ends} {_pl(dead_ends, 'cul-de-sac', 'culs-de-sac')} "
                    f"dans le seul pilier « {top_pillar} » ({p_total} {_pl(p_total, 'fiche')})"
                )
        else:
            avg_out = (wikilinks / regular_count) if regular_count > 0 else 0.0
            avg_out_str = f"{avg_out:.1f}".replace(".", ",")
            out_label = "liens sortants" if avg_out >= 2 else "lien sortant"
            base = (
                f"{orphans} {_pl(orphans, 'orphelin')} et "
                f"{dead_ends} {_pl(dead_ends, 'cul-de-sac', 'culs-de-sac')} "
                f"(moyenne {avg_out_str} {out_label}/article)"
            )
        notes: list[str] = []
        if hubs_with_intro == 0 and topics_live > 0:
            notes.append("aucun hub avec intro")
        if stale_180 > 0 and regular_count > 0 and (stale_180 * 3 >= regular_count or stale_180 >= 10):
            notes.append(f"{stale_180} {_pl(stale_180, 'article ancien', 'articles anciens')} (> {stale_days} j)")
        return f"{base} ; {', '.join(notes)}." if notes else f"{base}."

    if missing_translations > 0:
        dist = ", ".join(f"{loc} : {by_locale.get(loc, 0)}" for loc in active_locales)
        return (
            f"Maillage sain, mais {missing_translations} "
            f"{_pl(missing_translations, 'traduction manquante', 'traductions manquantes')} ({dist})."
        )

    if drafts >= 10:
        if draft_waiting_links > 0:
            return (
                f"Maillage propre (0 orphelin, 0 cassé), réserve de {drafts} brouillons "
                f"({draft_waiting_links} {_pl(draft_waiting_links, 'lien en attente', 'liens en attente')})."
            )
        return f"Maillage propre (0 orphelin, 0 cassé), réserve de {drafts} brouillons."

    if thin_topics > 0 and topics_live > 0 and (thin_topics / topics_live) >= 0.4:
        return (
            f"Maillage propre mais taxonomie fine : {thin_topics}/{topics_live} "
            f"{_pl(thin_topics, 'sujet fin', 'sujets fins')} pour {regular_count} {_pl(regular_count, 'article')}."
        )

    return f"Maillage sain (0 orphelin, 0 cassé), {hubs_with_intro}/{topics_live} hubs avec intro."


def audit_site(
    site_path: str | Path,
    *,
    stale_days: int = 180,
    very_stale_days: int = 365,
    short_words: int = 400,
    thin_topic: int = 1,
    long_without_h2: int = 600,
    max_title_chars: int = 60,
    max_description_chars: int = 158,
    check: bool = False,
    changed_paths: list[str | Path] | None = None,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Audit a single ShipGlows content-tree site directory or repo root."""
    site_root = _resolve_site_root(site_path)
    manifest = _read_manifest(site_root)
    nodes, by_id = _load_taxonomy(site_root, manifest)
    articles = _load_articles(site_root, manifest, by_id)
    targets = _build_link_targets(manifest, nodes, by_id, articles)

    published = [a for a in articles if not a.draft]
    hub_intros = [a for a in published if a.hub_for]
    regular = [a for a in published if not a.hub_for]
    drafts = [a for a in articles if a.draft]

    # Exact parity with buildContentGraph: keep duplicate wikilinks as separate edges.
    link_edges: list[dict[str, str]] = []
    broken_list: list[str] = []
    broken_entries: list[tuple[str, str]] = []
    draft_waiting_list: list[str] = []
    for article in published:
        from_id = f"{article.locale}/topic:{article.hub_for}" if article.hub_for else article.id
        locale_targets = targets[article.locale]
        for link in extract_wikilinks(article.body):
            slug = link["slug"] or ""
            target = locale_targets.get(slug)
            if target is None:
                msg = f"{article.id}: [[{slug}]]"
                broken_list.append(msg)
                broken_entries.append((article.id, msg))
            elif target["draft"]:
                draft_waiting_list.append(f"{article.id}: [[{slug}]]")
            else:
                to_id = f"{article.locale}/topic:{target['id']}" if target["kind"] == "topic" else target["id"]
                link_edges.append({"from": from_id, "to": to_id, "kind": "link"})

    out_deg: dict[str, int] = {a.id: 0 for a in regular}
    in_deg: dict[str, int] = {a.id: 0 for a in regular}
    for edge in link_edges:
        if edge["from"] in out_deg:
            out_deg[edge["from"]] += 1
        if edge["to"] in in_deg:
            in_deg[edge["to"]] += 1

    orphan_ids = sorted(a.id for a in regular if in_deg[a.id] == 0)
    dead_end_ids = sorted(a.id for a in regular if out_deg[a.id] == 0)
    isolated_ids = sorted(a.id for a in regular if in_deg[a.id] == 0 and out_deg[a.id] == 0)

    by_pillar_map: dict[str, dict[str, int]] = defaultdict(
        lambda: {"total": 0, "orphans": 0, "dead_ends": 0, "isolated": 0}
    )
    for article in regular:
        pillar_id = _node_path(by_id, article.topic)[0]["id"]
        bucket = by_pillar_map[pillar_id]
        bucket["total"] += 1
        is_orphan = in_deg[article.id] == 0
        is_dead = out_deg[article.id] == 0
        if is_orphan:
            bucket["orphans"] += 1
        if is_dead:
            bucket["dead_ends"] += 1
        if is_orphan and is_dead:
            bucket["isolated"] += 1
    by_pillar = {pid: by_pillar_map[pid] for pid in sorted(by_pillar_map)}

    locales: list[str] = list(manifest["locales"])
    by_locale: dict[str, int] = {loc: 0 for loc in locales}
    for article in regular:
        by_locale[article.locale] = by_locale.get(article.locale, 0) + 1
    empty_locales = [loc for loc in locales if by_locale.get(loc, 0) == 0]
    active_locales = [loc for loc in locales if by_locale.get(loc, 0) > 0]
    active_locale_set = set(active_locales)

    missing_translations = 0
    total_expected_translation_slots = 0
    if len(active_locales) >= 2:
        key_locales: dict[str, set[str]] = defaultdict(set)
        for article in regular:
            if article.translation_key and article.locale in active_locale_set:
                key_locales[article.translation_key].add(article.locale)
        total_expected_translation_slots = len(key_locales) * len(active_locales)
        missing_translations = sum(max(0, len(active_locales) - len(seen)) for seen in key_locales.values())

    current_time = now.astimezone(timezone.utc) if now is not None else datetime.now(timezone.utc)
    ages: list[int] = []
    stale_180 = 0
    stale_365 = 0
    with_updated_date = 0
    for article in regular:
        if article.updated_date:
            with_updated_date += 1
        parsed_dt = _parse_iso_date(article.updated_date) or _parse_iso_date(article.publish_date)
        if parsed_dt is None:
            continue
        age_days = max(0, math.floor((current_time - parsed_dt).total_seconds() / 86400))
        ages.append(age_days)
        if age_days > stale_days:
            stale_180 += 1
        if age_days > very_stale_days:
            stale_365 += 1
    median_age_days = int(round(statistics.median(ages))) if ages else None

    word_counts: list[int] = []
    short_ids: list[str] = []
    long_no_h2_ids: list[str] = []
    for article in regular:
        words = len(article.body.strip().split())
        word_counts.append(words)
        if words < short_words:
            short_ids.append(article.id)
        if words >= long_without_h2 and not H2_RE.search(_strip_code(article.body)):
            long_no_h2_ids.append(article.id)
    avg_words = int(round(sum(word_counts) / len(word_counts))) if word_counts else 0
    short_ids.sort()
    long_no_h2_ids.sort()

    long_title_ids: list[str] = []
    missing_desc_ids: list[str] = []
    long_desc_ids: list[str] = []
    without_media_ids: list[str] = []
    for article in regular:
        if len(article.title.strip()) > max_title_chars:
            long_title_ids.append(article.id)
        if not article.description:
            missing_desc_ids.append(article.id)
        elif len(article.description.strip()) > max_description_chars:
            long_desc_ids.append(article.id)
        if not article.has_media:
            without_media_ids.append(article.id)
    long_title_ids.sort()
    missing_desc_ids.sort()
    long_desc_ids.sort()
    without_media_ids.sort()

    default_locale = manifest["defaultLocale"]
    default_live_topics = _live_topic_ids(by_id, articles, default_locale)
    default_hub_intro_topics = {a.hub_for for a in hub_intros if a.hub_for and a.locale == default_locale}
    hubs_with_intro = sum(1 for tid in default_live_topics if tid in default_hub_intro_topics)
    default_regular_per_topic: dict[str, int] = defaultdict(int)
    for article in regular:
        if article.locale != default_locale:
            continue
        for node in _node_path(by_id, article.topic):
            default_regular_per_topic[node["id"]] += 1
    thin_topic_ids = sorted(tid for tid in default_live_topics if default_regular_per_topic.get(tid, 0) <= thin_topic)

    health_score = _compute_health_score(
        regular_count=len(regular),
        broken_wikilinks=len(broken_list),
        orphans=len(orphan_ids),
        dead_ends=len(dead_end_ids),
        topics_live=len(default_live_topics),
        thin_topics=len(thin_topic_ids),
        total_expected_translation_slots=total_expected_translation_slots,
        missing_translations=missing_translations,
        stale_365=stale_365,
        short_articles=len(short_ids),
    )

    adoption_bool, adoption_status = _scan_site_adoption(site_root)
    insight = _build_site_insight(
        regular_count=len(regular),
        wikilinks=len(link_edges),
        broken_wikilinks=len(broken_list),
        draft_waiting_links=len(draft_waiting_list),
        orphans=len(orphan_ids),
        dead_ends=len(dead_end_ids),
        drafts=len(drafts),
        by_pillar=by_pillar,
        active_locales=active_locales,
        by_locale=by_locale,
        missing_translations=missing_translations,
        hubs_with_intro=hubs_with_intro,
        topics_live=len(default_live_topics),
        thin_topics=len(thin_topic_ids),
        stale_180=stale_180,
        stale_days=stale_days,
    )

    report: dict[str, Any] = {
        "schema": AUDIT_SCHEMA,
        "name": _site_display_name(site_root),
        "site_root": str(site_root),
        "audited_at": current_time.replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "manifest": {
            "locales": locales,
            "default_locale": default_locale,
            "prefix_default_locale": bool(manifest.get("prefixDefaultLocale", False)),
            "trailing_slash": manifest.get("trailingSlash"),
            "has_content_graph_endpoint": _has_content_graph_endpoint(site_root),
        },
        "health_score": health_score,
        "insight": insight,
        "adoption": adoption_bool,
        "adoption_status": adoption_status,
        "articles": {
            "total_files": len(articles),
            "published": len(published),
            "regular": len(regular),
            "hub_intros": len(hub_intros),
            "drafts": len(drafts),
            "by_locale": by_locale,
        },
        "wikilinks": len(link_edges),
        "orphans": len(orphan_ids),
        "dead_ends": len(dead_end_ids),
        "isolated": len(isolated_ids),
        "broken_wikilinks": len(broken_list),
        "draft_waiting_links": len(draft_waiting_list),
        "empty_locales": empty_locales,
        "active_locales": active_locales,
        "missing_translations": missing_translations,
        "hubs_with_intro": hubs_with_intro,
        "topics_total": len(nodes),
        "topics_live": len(default_live_topics),
        "thin_topics": len(thin_topic_ids),
        "freshness": {
            "median_age_days": median_age_days,
            "stale_180": stale_180,
            "stale_365": stale_365,
            "with_updated_date": with_updated_date,
        },
        "length": {
            "avg_words": avg_words,
            "short_articles": len(short_ids),
            "long_without_h2": len(long_no_h2_ids),
        },
        "metadata": {
            "long_titles": len(long_title_ids),
            "missing_descriptions": len(missing_desc_ids),
            "long_descriptions": len(long_desc_ids),
            "without_media": len(without_media_ids),
        },
        "by_pillar": by_pillar,
        "thresholds": {
            "stale_days": stale_days,
            "very_stale_days": very_stale_days,
            "short_words": short_words,
            "thin_topic": thin_topic,
            "long_without_h2": long_without_h2,
            "max_title_chars": max_title_chars,
            "max_description_chars": max_description_chars,
        },
        "samples": {
            "orphans": orphan_ids[:SAMPLE_LIMIT],
            "dead_ends": dead_end_ids[:SAMPLE_LIMIT],
            "isolated": isolated_ids[:SAMPLE_LIMIT],
            "broken_wikilinks": sorted(broken_list)[:SAMPLE_LIMIT],
            "draft_waiting_links": sorted(draft_waiting_list)[:SAMPLE_LIMIT],
            "short_articles": short_ids[:SAMPLE_LIMIT],
            "long_without_h2": long_no_h2_ids[:SAMPLE_LIMIT],
            "thin_topics": thin_topic_ids[:SAMPLE_LIMIT],
            "long_titles": long_title_ids[:SAMPLE_LIMIT],
            "missing_descriptions": missing_desc_ids[:SAMPLE_LIMIT],
            "long_descriptions": long_desc_ids[:SAMPLE_LIMIT],
            "without_media": without_media_ids[:SAMPLE_LIMIT],
        },
    }

    if check:
        changed_set = (
            {Path(p).expanduser().resolve() for p in changed_paths}
            if changed_paths
            else None
        )
        scope_articles = regular if changed_set is None else [a for a in regular if a.path.resolve() in changed_set]
        scope_ids = {a.id for a in scope_articles}
        scope_keys = sorted({a.translation_key for a in scope_articles if a.translation_key})
        key_all_locales: dict[str, list[ArticleRecord]] = defaultdict(list)
        if len(active_locales) >= 2:
            for article in regular:
                if article.translation_key and article.locale in active_locale_set:
                    key_all_locales[article.translation_key].append(article)
        chk_broken = (
            sorted(broken_list)
            if changed_set is None
            else sorted(msg for src_id, msg in broken_entries if src_id in scope_ids)
        )
        chk_missing_tr: list[str] = []
        chk_one_sided: list[str] = []
        if len(active_locales) >= 2:
            keys_to_check = sorted(key_all_locales) if changed_set is None else scope_keys
            for key in keys_to_check:
                peers = key_all_locales.get(key, [])
                seen = {a.locale for a in peers}
                missing_locs = sorted(active_locale_set - seen)
                if missing_locs:
                    chk_missing_tr.append(f"{key}: missing {', '.join(missing_locs)}")
                elif changed_set is not None:
                    untouched = sorted({a.locale for a in peers if a.path.resolve() not in changed_set})
                    if untouched:
                        chk_one_sided.append(f"{key}: unchanged {', '.join(untouched)}")
        blocking = {
            "broken_wikilinks": chk_broken,
            "missing_translations": chk_missing_tr,
            "one_sided_updates": chk_one_sided,
            "long_titles": sorted(a.id for a in scope_articles if len(a.title.strip()) > max_title_chars),
            "missing_descriptions": sorted(a.id for a in scope_articles if not a.description),
            "long_descriptions": sorted(
                a.id for a in scope_articles if a.description and len(a.description.strip()) > max_description_chars
            ),
        }
        blocking_count = sum(len(items) for items in blocking.values())
        report["check"] = {
            "passed": blocking_count == 0,
            "scope": "changed_paths" if changed_set is not None else "site",
            "checked_articles": len(scope_articles),
            "blocking_count": blocking_count,
            "blocking": blocking,
            "warnings": {
                "without_media": sorted(a.id for a in scope_articles if not a.has_media),
            },
        }

    return report


def _is_astro_site_dir(candidate: Path) -> bool:
    pkg = candidate / "package.json"
    if not pkg.is_file():
        return False
    try:
        data = json.loads(pkg.read_text(encoding="utf-8", errors="replace").removeprefix("\ufeff"))
    except (OSError, json.JSONDecodeError):
        return False
    if not isinstance(data, dict):
        return False
    deps = data.get("dependencies") if isinstance(data.get("dependencies"), dict) else {}
    dev_deps = data.get("devDependencies") if isinstance(data.get("devDependencies"), dict) else {}
    return "astro" in deps or "astro" in dev_deps


def _discover_portfolio_targets(
    paths: list[str],
    workspace: str | Path,
    max_sites: int,
) -> tuple[list[Path], list[dict[str, str]], list[dict[str, str]], bool]:
    """Return (site_roots, unmigrated_astro_sites, errors, truncated)."""
    site_roots: list[Path] = []
    unmigrated: list[dict[str, str]] = []
    errors: list[dict[str, str]] = []
    seen_roots: set[Path] = set()

    if paths:
        if len(paths) > max_sites:
            raise ContentAuditError(
                "INVALID_PARAM",
                f"Too many paths ({len(paths)}); maximum is {max_sites}.",
                exit_code=2,
            )
        for raw in paths:
            candidate = Path(raw).expanduser().resolve()
            if not candidate.exists():
                errors.append({"name": candidate.name, "site_root": str(candidate), "code": "NOT_FOUND", "error": f"Path not found: {candidate}"})
                continue
            if (candidate / MANIFEST_FILE).is_file():
                root = candidate
            elif (candidate / "site" / MANIFEST_FILE).is_file():
                root = candidate / "site"
            elif _is_astro_site_dir(candidate / "site"):
                unmigrated.append({"name": candidate.name, "site_root": str(candidate / "site")})
                continue
            elif _is_astro_site_dir(candidate):
                unmigrated.append({"name": _site_display_name(candidate), "site_root": str(candidate)})
                continue
            else:
                errors.append({"name": candidate.name, "site_root": str(candidate), "code": "NOT_FOUND", "error": f"No {MANIFEST_FILE} found under {candidate}"})
                continue
            if root not in seen_roots:
                seen_roots.add(root)
                site_roots.append(root)
        return site_roots, unmigrated, errors, False

    ws = Path(workspace).expanduser().resolve()
    if not ws.is_dir():
        raise ContentAuditError("NOT_FOUND", f"Workspace directory not found: {ws}", exit_code=1)

    for child in sorted(ws.iterdir(), key=lambda p: p.name.lower()):
        if not child.is_dir() or child.name.startswith(".") or child.name == "node_modules":
            continue
        nested_manifest = child / "site" / MANIFEST_FILE
        direct_manifest = child / MANIFEST_FILE
        if nested_manifest.is_file():
            site_roots.append(child / "site")
        elif direct_manifest.is_file():
            site_roots.append(child)
        elif _is_astro_site_dir(child / "site"):
            unmigrated.append({"name": child.name, "site_root": str(child / "site")})
        elif _is_astro_site_dir(child):
            unmigrated.append({"name": child.name, "site_root": str(child)})

    if not site_roots and not unmigrated:
        if (ws / "site" / MANIFEST_FILE).is_file():
            site_roots.append(ws / "site")
        elif (ws / MANIFEST_FILE).is_file():
            site_roots.append(ws)
        elif _is_astro_site_dir(ws / "site"):
            unmigrated.append({"name": ws.name, "site_root": str(ws / "site")})
        elif _is_astro_site_dir(ws):
            unmigrated.append({"name": _site_display_name(ws), "site_root": str(ws)})

    truncated = len(site_roots) > max_sites
    if truncated:
        site_roots = site_roots[:max_sites]
    return site_roots, unmigrated, errors, truncated


def _site_brick_status(site_report: dict[str, Any], key: str) -> str:
    status_map = site_report.get("adoption_status")
    if isinstance(status_map, dict) and status_map.get(key) in ("adopted", "custom", "missing"):
        return str(status_map[key])
    adoption_map = site_report.get("adoption")
    if isinstance(adoption_map, dict) and adoption_map.get(key) is True:
        return "adopted"
    return "missing"


def _compute_adoption_matrix(results: list[dict[str, Any]]) -> list[dict[str, Any]]:
    total_sites = len(results)
    matrix: list[dict[str, Any]] = []
    for key, label, target_label in ADOPTION_BRICKS:
        adopted_count = 0
        custom_count = 0
        for report in results:
            status = _site_brick_status(report, key)
            if status == "adopted":
                adopted_count += 1
            elif status == "custom":
                custom_count += 1
        matrix.append(
            {
                "key": key,
                "label": label,
                "target_label": target_label,
                "adopted_count": adopted_count,
                "custom_count": custom_count,
                "total_sites": total_sites,
            }
        )
    return matrix


def _sort_sites_worst_first(sites: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return sorted(
        sites,
        key=lambda r: (
            int(r.get("health_score", 0)),
            -int(r.get("broken_wikilinks", 0)),
            -int(r.get("orphans", 0)),
            -int(r.get("dead_ends", 0)),
            str(r.get("name", "")).lower(),
        ),
    )


def _compute_top_orphan_pillars(results: list[dict[str, Any]]) -> list[dict[str, Any]]:
    orphan_pillars: list[dict[str, Any]] = []
    for res in results:
        by_pillar = res.get("by_pillar")
        if not isinstance(by_pillar, dict):
            continue
        for pillar_id, stats in by_pillar.items():
            if not isinstance(stats, dict):
                continue
            orphans = int(stats.get("orphans", 0))
            total = int(stats.get("total", 0))
            if orphans > 0:
                rate = round(orphans / total, 3) if total else 0.0
                orphan_pillars.append(
                    {
                        "site": res["name"],
                        "pillar": pillar_id,
                        "orphans": orphans,
                        "total": total,
                        "orphan_rate": rate,
                    }
                )
    orphan_pillars.sort(key=lambda p: (-p["orphans"], -p["orphan_rate"], str(p["site"]).lower(), str(p["pillar"])))
    return orphan_pillars[:3]


def _is_priority_site(report: dict[str, Any]) -> bool:
    return int(report.get("health_score", 0)) < 85 or int(report.get("broken_wikilinks", 0)) > 0


def _build_portfolio_payload(
    *,
    sites: list[dict[str, Any]],
    unmigrated: list[dict[str, Any]],
    errors: list[dict[str, Any]],
    workspace: str | None,
    truncated: bool,
    audited_at: str,
) -> dict[str, Any]:
    ranked = _sort_sites_worst_first(sites)
    top_orphan_pillars = _compute_top_orphan_pillars(ranked)
    adoption_matrix = _compute_adoption_matrix(ranked)

    published_articles = sum(int(r.get("articles", {}).get("regular", 0)) for r in ranked)
    hub_intros = sum(int(r.get("articles", {}).get("hub_intros", 0)) for r in ranked)
    drafts = sum(int(r.get("articles", {}).get("drafts", 0)) for r in ranked)
    wikilinks = sum(int(r.get("wikilinks", 0)) for r in ranked)
    orphans = sum(int(r.get("orphans", 0)) for r in ranked)
    dead_ends = sum(int(r.get("dead_ends", 0)) for r in ranked)
    isolated = sum(int(r.get("isolated", 0)) for r in ranked)
    broken_wikilinks = sum(int(r.get("broken_wikilinks", 0)) for r in ranked)
    draft_waiting_links = sum(int(r.get("draft_waiting_links", 0)) for r in ranked)
    missing_translations = sum(int(r.get("missing_translations", 0)) for r in ranked)
    stale_180 = sum(int(r.get("freshness", {}).get("stale_180", 0)) for r in ranked)
    stale_365 = sum(int(r.get("freshness", {}).get("stale_365", 0)) for r in ranked)
    short_articles = sum(int(r.get("length", {}).get("short_articles", 0)) for r in ranked)
    long_without_h2 = sum(int(r.get("length", {}).get("long_without_h2", 0)) for r in ranked)
    long_titles = sum(int(r.get("metadata", {}).get("long_titles", 0)) for r in ranked)
    missing_descriptions = sum(int(r.get("metadata", {}).get("missing_descriptions", 0)) for r in ranked)
    long_descriptions = sum(int(r.get("metadata", {}).get("long_descriptions", 0)) for r in ranked)
    without_media = sum(int(r.get("metadata", {}).get("without_media", 0)) for r in ranked)
    hubs_with_intro = sum(int(r.get("hubs_with_intro", 0)) for r in ranked)
    topics_live = sum(int(r.get("topics_live", 0)) for r in ranked)
    hubs_without_intro = sum(max(0, int(r.get("topics_live", 0)) - int(r.get("hubs_with_intro", 0))) for r in ranked)
    avg_health_score = (
        int(round(sum(int(r.get("health_score", 0)) for r in ranked) / len(ranked))) if ranked else None
    )
    priority_sites_count = sum(1 for r in ranked if _is_priority_site(r))
    healthy_sites_count = len(ranked) - priority_sites_count

    totals = {
        "sites_count": len(ranked),
        "published_articles": published_articles,
        "drafts": drafts,
        "hub_intros": hub_intros,
        "wikilinks": wikilinks,
        "broken_wikilinks": broken_wikilinks,
        "draft_waiting_links": draft_waiting_links,
        "orphans": orphans,
        "dead_ends": dead_ends,
        "isolated": isolated,
        "hubs_with_intro": hubs_with_intro,
        "hubs_without_intro": hubs_without_intro,
        "topics_live": topics_live,
        "avg_health_score": avg_health_score,
        "priority_sites_count": priority_sites_count,
        "healthy_sites_count": healthy_sites_count,
    }

    aggregates = {
        "sites_audited": len(ranked),
        "sites_failed": len(errors),
        "unmigrated_astro_count": len(unmigrated),
        "total_articles": published_articles,
        "total_hub_intros": hub_intros,
        "total_drafts": drafts,
        "total_wikilinks": wikilinks,
        "total_orphans": orphans,
        "total_dead_ends": dead_ends,
        "total_isolated": isolated,
        "total_broken_wikilinks": broken_wikilinks,
        "total_draft_waiting_links": draft_waiting_links,
        "total_missing_translations": missing_translations,
        "total_stale_180": stale_180,
        "total_stale_365": stale_365,
        "total_short_articles": short_articles,
        "total_long_without_h2": long_without_h2,
        "total_long_titles": long_titles,
        "total_missing_descriptions": missing_descriptions,
        "total_long_descriptions": long_descriptions,
        "total_without_media": without_media,
        "avg_health_score": avg_health_score,
    }

    return {
        "schema": PORTFOLIO_SCHEMA,
        "audited_at": audited_at,
        "workspace": workspace,
        "truncated": truncated,
        "totals": totals,
        "aggregates": aggregates,
        "top_orphan_pillars": top_orphan_pillars,
        "adoption_matrix": adoption_matrix,
        "sites": ranked,
        "unmigrated_astro_sites": sorted(unmigrated, key=lambda item: str(item.get("name", "")).lower()),
        "errors": errors,
    }


def resolve_content_audit_snapshot_path() -> Path:
    """Resolve the persistent content audit portfolio snapshot path."""
    override = os.environ.get(CONTENT_AUDIT_HISTORY_ENV, "").strip()
    if override:
        return Path(override)
    local_app_data = os.environ.get("LOCALAPPDATA", "").strip()
    if os.name == "nt" or local_app_data:
        base = Path(local_app_data) if local_app_data else (Path.home() / "AppData" / "Local")
        return base / "ShipGlows" / "AuditHistory" / CONTENT_AUDIT_HISTORY_FILENAME
    state_home = os.environ.get("XDG_STATE_HOME", "").strip()
    base = Path(state_home) if state_home else (Path.home() / ".local" / "state")
    return base / "shipglows" / "audit-history" / CONTENT_AUDIT_HISTORY_FILENAME


def _atomic_write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    serialized = json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    fd, tmp_name = tempfile.mkstemp(dir=str(path.parent), prefix=".content-audit-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as tmp_f:
            tmp_f.write(serialized)
        os.replace(tmp_name, path)
    except BaseException:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def _load_existing_snapshot(path: Path) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    try:
        raw = path.read_text(encoding="utf-8").removeprefix("\ufeff")
        data = json.loads(raw)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        print(f"warning: ignoring unreadable content audit snapshot '{path}': {exc}", file=sys.stderr)
        return None
    if not isinstance(data, dict) or data.get("schema") != PORTFOLIO_SCHEMA:
        return None
    if not isinstance(data.get("sites"), list):
        return None
    return data


def save_portfolio_snapshot(snapshot: dict[str, Any], snapshot_path: Path | None = None) -> Path | None:
    """Atomically write the portfolio snapshot; warn on stderr without crashing."""
    target = snapshot_path if snapshot_path is not None else resolve_content_audit_snapshot_path()
    try:
        _atomic_write_json(target, snapshot)
        return target
    except (OSError, ValueError, TypeError) as exc:
        print(f"warning: failed to persist content audit snapshot '{target}': {exc}", file=sys.stderr)
        return None


def upsert_site_snapshot(site_report: dict[str, Any], snapshot_path: Path | None = None) -> Path | None:
    """Load existing portfolio snapshot if valid, upsert site by name, and save atomically."""
    target = snapshot_path if snapshot_path is not None else resolve_content_audit_snapshot_path()
    existing = _load_existing_snapshot(target)
    site_name = site_report.get("name")
    existing_sites: list[dict[str, Any]] = []
    if existing is not None:
        existing_sites = [
            s for s in existing["sites"]
            if isinstance(s, dict) and s.get("name") != site_name
        ]
    unmigrated = (
        [u for u in existing["unmigrated_astro_sites"] if isinstance(u, dict)]
        if existing is not None and isinstance(existing.get("unmigrated_astro_sites"), list)
        else []
    )
    errors = (
        [e for e in existing["errors"] if isinstance(e, dict) and e.get("name") != site_name]
        if existing is not None and isinstance(existing.get("errors"), list)
        else []
    )
    workspace = existing.get("workspace") if existing is not None else None
    truncated = bool(existing.get("truncated", False)) if existing is not None else False
    snapshot = _build_portfolio_payload(
        sites=[*existing_sites, site_report],
        unmigrated=unmigrated,
        errors=errors,
        workspace=workspace,
        truncated=truncated,
        audited_at=str(site_report["audited_at"]),
    )
    return save_portfolio_snapshot(snapshot, target)


def audit_portfolio(
    paths: list[str],
    *,
    workspace: str | Path = ".",
    max_sites: int = MAX_PORTFOLIO_SITES_CAP,
    stale_days: int = 180,
    very_stale_days: int = 365,
    short_words: int = 400,
    thin_topic: int = 1,
    long_without_h2: int = 600,
    max_title_chars: int = 60,
    max_description_chars: int = 158,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Audit multiple content-tree repos, ranking worst-first."""
    if max_sites < 1 or max_sites > MAX_PORTFOLIO_SITES_CAP:
        raise ContentAuditError(
            "INVALID_PARAM",
            f"--max-sites must be between 1 and {MAX_PORTFOLIO_SITES_CAP}.",
            exit_code=2,
        )
    current_time = now.astimezone(timezone.utc) if now is not None else datetime.now(timezone.utc)
    site_roots, unmigrated, errors, truncated = _discover_portfolio_targets(paths, workspace, max_sites)
    results: list[dict[str, Any]] = []
    for root in site_roots:
        try:
            results.append(
                audit_site(
                    root,
                    stale_days=stale_days,
                    very_stale_days=very_stale_days,
                    short_words=short_words,
                    thin_topic=thin_topic,
                    long_without_h2=long_without_h2,
                    max_title_chars=max_title_chars,
                    max_description_chars=max_description_chars,
                    now=current_time,
                )
            )
        except ContentAuditError as exc:
            errors.append(
                {
                    "name": _site_display_name(root),
                    "site_root": str(root),
                    "code": exc.code,
                    "error": exc.message,
                }
            )

    return _build_portfolio_payload(
        sites=results,
        unmigrated=unmigrated,
        errors=errors,
        workspace=str(Path(workspace).expanduser().resolve()) if not paths else None,
        truncated=truncated,
        audited_at=current_time.replace(microsecond=0).isoformat().replace("+00:00", "Z"),
    )


def _render_site_markdown(report: dict[str, Any]) -> str:
    art = report["articles"]
    fresh = report["freshness"]
    length = report["length"]
    meta = report.get("metadata") or {}
    adoption = report.get("adoption") or {}
    adopted_bricks = sum(1 for val in adoption.values() if val)
    lines = [
        f"# Content Audit — {report['name']}",
        "",
        f"- **Health score:** {report['health_score']}/100",
        f"- **Insight:** {report.get('insight', '')}",
        f"- **Adoption:** {adopted_bricks}/{len(ADOPTION_BRICKS)} shared bricks",
        f"- **Root:** `{report['site_root']}`",
        f"- **Regular articles:** {art['regular']} (hub intros: {art['hub_intros']}, drafts: {art['drafts']})",
        f"- **Locales:** active={', '.join(report['active_locales']) or 'none'} | empty={', '.join(report['empty_locales']) or 'none'} | missing_translations={report['missing_translations']}",
        f"- **Graph:** wikilinks={report['wikilinks']}, orphans={report['orphans']}, dead_ends={report['dead_ends']}, isolated={report['isolated']}, broken={report['broken_wikilinks']}, draft_waiting={report['draft_waiting_links']}",
        f"- **Hubs:** {report['hubs_with_intro']}/{report['topics_live']} live hubs with intro (thin_topics={report['thin_topics']})",
        f"- **Freshness:** median_age_days={fresh['median_age_days']}, stale_180={fresh['stale_180']}, stale_365={fresh['stale_365']}, with_updated_date={fresh['with_updated_date']}",
        f"- **Length:** avg_words={length['avg_words']}, short={length['short_articles']}, long_without_h2={length['long_without_h2']}",
        f"- **Metadata:** long_titles={meta.get('long_titles', 0)}, missing_descriptions={meta.get('missing_descriptions', 0)}, long_descriptions={meta.get('long_descriptions', 0)}, without_media={meta.get('without_media', 0)}",
        f"- **Manifest:** trailingSlash={report['manifest']['trailing_slash'] or 'unset'}, content_graph_endpoint={report['manifest']['has_content_graph_endpoint']}",
    ]
    chk = report.get("check")
    if isinstance(chk, dict):
        warn_media = len((chk.get("warnings") or {}).get("without_media") or [])
        lines.append(
            f"- **Check:** {'PASSED' if chk.get('passed') else 'FAILED'} "
            f"(scope={chk.get('scope')}, checked={chk.get('checked_articles')}, "
            f"blocking={chk.get('blocking_count')}, warnings_without_media={warn_media})"
        )
    if report["by_pillar"]:
        lines.extend(["", "## By Pillar", "", "| Pillar | Total | Orphans | Dead Ends | Isolated |", "| --- | ---: | ---: | ---: | ---: |"])
        for pid, stats in report["by_pillar"].items():
            lines.append(f"| {pid} | {stats['total']} | {stats['orphans']} | {stats['dead_ends']} | {stats['isolated']} |")
    return "\n".join(lines)


def _render_portfolio_markdown(report: dict[str, Any]) -> str:
    agg = report["aggregates"]
    lines = [
        "# Content Portfolio Audit",
        "",
        f"- **Sites audited:** {agg['sites_audited']} (failed: {agg['sites_failed']}, unmigrated Astro: {agg['unmigrated_astro_count']})",
        f"- **Average health score:** {agg['avg_health_score']}",
        f"- **Totals:** articles={agg['total_articles']}, wikilinks={agg['total_wikilinks']}, orphans={agg['total_orphans']}, dead_ends={agg['total_dead_ends']}, broken={agg['total_broken_wikilinks']}, missing_translations={agg['total_missing_translations']}",
    ]
    if report["sites"]:
        lines.extend(
            [
                "",
                "## Ranking (Worst First)",
                "",
                "| Site | Score | Articles | Wikilinks | Orphans | Dead Ends | Broken | Missing Tr. | Empty Locales |",
                "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |",
            ]
        )
        for s in report["sites"]:
            empty_loc = ", ".join(s["empty_locales"]) or "-"
            lines.append(
                f"| {s['name']} | {s['health_score']} | {s['articles']['regular']} | {s['wikilinks']} | "
                f"{s['orphans']} | {s['dead_ends']} | {s['broken_wikilinks']} | {s['missing_translations']} | {empty_loc} |"
            )
    if report.get("adoption_matrix"):
        lines.extend(
            [
                "",
                "## Shared Bricks Adoption",
                "",
                "| Brick | Target | Adopted | Custom | Total |",
                "| --- | --- | ---: | ---: | ---: |",
            ]
        )
        for brick in report["adoption_matrix"]:
            lines.append(
                f"| {brick['label']} | `{brick['target_label']}` | {brick['adopted_count']} | {brick['custom_count']} | {brick['total_sites']} |"
            )
    if report["top_orphan_pillars"]:
        lines.extend(["", "## Top Orphan Pillars", ""])
        for item in report["top_orphan_pillars"]:
            lines.append(f"- **{item['site']} / {item['pillar']}**: {item['orphans']} orphans / {item['total']} ({item['orphan_rate'] * 100:.1f}%)")
    if report["unmigrated_astro_sites"]:
        lines.extend(["", "## Astro Sites Without `.shipglows.content.json`", ""])
        for item in report["unmigrated_astro_sites"]:
            lines.append(f"- `{item['name']}` (`{item['site_root']}`)")
    if report["errors"]:
        lines.extend(["", "## Errors", ""])
        for item in report["errors"]:
            lines.append(f"- `{item['name']}` [{item['code']}]: {item['error']}")
    return "\n".join(lines)


def _add_shared_flags(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--format", choices=("json", "markdown"), default="json", help="Output format (default: json).")
    parser.add_argument("--stale-days", type=int, default=180, help="Staleness threshold in days (default: 180).")
    parser.add_argument("--very-stale-days", type=int, default=365, help="Very-stale threshold in days (default: 365).")
    parser.add_argument("--short-words", type=int, default=400, help="Short-article word-count threshold (default: 400).")
    parser.add_argument("--thin-topic", type=int, default=1, help="Thin-topic regular-article threshold (default: 1).")
    parser.add_argument("--long-without-h2", type=int, default=600, help="Word threshold for articles lacking H2 (default: 600).")
    parser.add_argument("--max-title-chars", type=int, default=60, help="Maximum article title length in characters (default: 60).")
    parser.add_argument("--max-description-chars", type=int, default=158, help="Maximum article description length in characters (default: 158).")
    parser.add_argument("--save", action="store_true", help="Persist the audit result into the local portfolio snapshot.")
    parser.add_argument("--no-save", action="store_true", help=argparse.SUPPRESS)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="shipglows-content-audit",
        description="Deterministic read-only ShipGlows content-tree audit CLI (100% Python stdlib).",
    )
    sub = parser.add_subparsers(dest="subcommand", required=True)

    p_site = sub.add_parser("site", help="Audit one repo root or site/ directory holding .shipglows.content.json.")
    p_site.add_argument("path", help="Target repository root or site/ directory.")
    p_site.add_argument("--check", action="store_true", help="Exit 1 on blocking graph, parity, or snippet violations.")
    p_site.add_argument("--changed-path", action="append", dest="changed_paths", help="Restrict --check to specified article path(s).")
    _add_shared_flags(p_site)

    p_portfolio = sub.add_parser("portfolio", help="Audit up to 30 content-tree repos and rank worst-first.")
    p_portfolio.add_argument("paths", nargs="*", help="Optional explicit repo/site paths.")
    p_portfolio.add_argument("--workspace", default=".", help="Workspace directory for auto-discovery when no paths are given.")
    p_portfolio.add_argument("--max-sites", type=int, default=MAX_PORTFOLIO_SITES_CAP, help=f"Maximum sites to audit (1..{MAX_PORTFOLIO_SITES_CAP}, default {MAX_PORTFOLIO_SITES_CAP}).")
    _add_shared_flags(p_portfolio)

    return parser


def _validate_thresholds(args: argparse.Namespace) -> None:
    if args.stale_days < 1:
        raise ContentAuditError("INVALID_PARAM", "--stale-days must be >= 1.", exit_code=2)
    if args.very_stale_days < 1:
        raise ContentAuditError("INVALID_PARAM", "--very-stale-days must be >= 1.", exit_code=2)
    if args.short_words < 1:
        raise ContentAuditError("INVALID_PARAM", "--short-words must be >= 1.", exit_code=2)
    if args.thin_topic < 0:
        raise ContentAuditError("INVALID_PARAM", "--thin-topic must be >= 0.", exit_code=2)
    if args.long_without_h2 < 1:
        raise ContentAuditError("INVALID_PARAM", "--long-without-h2 must be >= 1.", exit_code=2)
    if args.max_title_chars < 1:
        raise ContentAuditError("INVALID_PARAM", "--max-title-chars must be >= 1.", exit_code=2)
    if args.max_description_chars < 1:
        raise ContentAuditError("INVALID_PARAM", "--max-description-chars must be >= 1.", exit_code=2)


def _content_error_classifier(exit_code: int, message: str, stdout_data: Any, native_code: str | None) -> dict[str, Any]:
    allowed = {
        "INVALID_PARAM",
        "NOT_FOUND",
        "CONTRACT_ERROR",
        "CONFIG_INVALID",
        "LOCAL_IO_ERROR",
        "INTERNAL_ERROR",
    }
    if native_code in allowed:
        code = native_code
    elif exit_code == 2:
        code = "INVALID_PARAM"
    else:
        code = "CONTRACT_ERROR"
    return {
        "code": code,
        "message": message,
        "recoverable": code in ("INVALID_PARAM",),
        "replay_safe": True,
        "outcome_unknown": False,
    }


def _extract_subcommand(argv: list[str]) -> str:
    for arg in argv:
        if arg == "--":
            break
        if arg in ("site", "portfolio"):
            return arg
    return "site"


def _resolve_command_id(argv: list[str]) -> str:
    return "web.content_audit_portfolio" if _extract_subcommand(argv) == "portfolio" else "web.content_audit_site"


def _legacy_main(argv: list[str] | None = None, *, now: datetime | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    args = build_parser().parse_args(argv)
    try:
        _validate_thresholds(args)
        if args.subcommand == "site":
            result = audit_site(
                args.path,
                stale_days=args.stale_days,
                very_stale_days=args.very_stale_days,
                short_words=args.short_words,
                thin_topic=args.thin_topic,
                long_without_h2=args.long_without_h2,
                max_title_chars=args.max_title_chars,
                max_description_chars=args.max_description_chars,
                check=args.check,
                changed_paths=args.changed_paths,
                now=now,
            )
            if args.save and not args.no_save:
                upsert_site_snapshot(result)
            rendered = (
                _render_site_markdown(result)
                if args.format == "markdown"
                else json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False)
            )
        else:
            result = audit_portfolio(
                list(args.paths),
                workspace=args.workspace,
                max_sites=args.max_sites,
                stale_days=args.stale_days,
                very_stale_days=args.very_stale_days,
                short_words=args.short_words,
                thin_topic=args.thin_topic,
                long_without_h2=args.long_without_h2,
                max_title_chars=args.max_title_chars,
                max_description_chars=args.max_description_chars,
                now=now,
            )
            if args.save and not args.no_save:
                save_portfolio_snapshot(result)
            rendered = (
                _render_portfolio_markdown(result)
                if args.format == "markdown"
                else json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False)
            )
    except ContentAuditError as exc:
        err_payload: dict[str, Any] = {"code": exc.code, "error": exc.message}
        if exc.details:
            err_payload["details"] = exc.details
        print(json.dumps(err_payload, ensure_ascii=False), file=sys.stderr)
        return exc.exit_code

    print(rendered)
    if args.subcommand == "site" and args.check and not result["check"]["passed"]:
        return 1
    return 0


def main(argv: list[str] | None = None, *, now: datetime | None = None) -> int:
    bridge = load_contract_bridge()
    if bridge is not None:
        raw_argv = list(sys.argv[1:] if argv is None else argv)
        wrapped = bridge(
            "web.content_audit_site",
            lambda clean: _legacy_main(clean, now=now),
            raw_argv,
            command_resolver=_resolve_command_id,
            error_classifier=_content_error_classifier,
        )
        if wrapped is not None:
            return wrapped
    return _legacy_main(argv, now=now)


if __name__ == "__main__":
    raise SystemExit(main())
