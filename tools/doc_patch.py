#!/usr/bin/env python3
"""Structured, precondition-checked patches for governed ShipGlows Markdown docs.

Subcommands (long options only):
  inspect FILE [--section QUERY ...] [--format json|text]     read-only
  apply FILE --base-sha256 HEX --ops OPS_JSON_FILE [--check]  (--ops - reads stdin)

The operations file is {"schemaVersion": "shipglows.doc-patch.v1", "operations": [...]}
with 1 to 50 operations applied in order, each one re-resolving sections on the
result of the previous one:

  replaceSection   {"op", "section", "body"}
  appendToSection  {"op", "section", "text"}
  insertSection    {"op", "heading", "body", "after"?}
  removeSection    {"op", "section"}
  setFrontmatter   {"op", "field", "value"}

A write is refused, and nothing is written, when the file no longer matches
--base-sha256, when an operation does not apply, or when the result adds a
structural or metadata error that the original did not have.

Exit codes: 0 ok, 1 refused, 2 usage or I/O error. Refusals and errors are
reported as JSON on stderr; successes as JSON on stdout.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import hashlib
import json
import math
import os
from pathlib import Path
import re
import stat
import sys
import tempfile
from typing import Any

_TOOLS_DIR = str(Path(__file__).resolve().parent)
if _TOOLS_DIR not in sys.path:
    sys.path.append(_TOOLS_DIR)

from markdown_sections import (  # noqa: E402
    Section,
    SectionError,
    estimate_tokens,
    file_sha256,
    find_section,
    parse_sections,
    section_text,
    split_frontmatter,
    text_sha256,
)
from shipglows_http import load_contract_bridge  # noqa: E402
from shipglows_metadata_lint import read_frontmatter, validate as lint_validate  # noqa: E402
from spec_delta_merge import validate_capability_text  # noqa: E402


SCHEMA_VERSION = "shipglows.doc-patch.v1"
MAX_OPERATIONS = 50
MAX_FILE_BYTES = 512_000
MAX_OPS_BYTES = 2 * 1024 * 1024
UTF8_BOM = b"\xef\xbb\xbf"
SHA256_RE = re.compile(r"[0-9a-fA-F]{64}")
FIELD_NAME_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
HEADING_RE = re.compile(r"#{1,6}[ \t]+\S.*")
ARTIFACT_KEY_RE = re.compile(r"^artifact:", re.MULTILINE)
FENCE_OPEN_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
FENCE_CLOSE_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})[ \t]*$")
BARE_FORBIDDEN = frozenset(":#'\"[]{},&*!|>%@`")
LOOKS_BOOL_OR_NULL_RE = re.compile(r"(?:true|false|yes|no|on|off|y|n|null|~)", re.IGNORECASE)
LOOKS_NUMBER_RE = re.compile(
    r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?|[-+]?\.(?:inf|nan)", re.IGNORECASE
)
LOOKS_DATE_RE = re.compile(r"\d{4}-\d{1,2}-\d{1,2}.*")

FRONTMATTER_LOST = "frontmatter block is missing or unterminated"
FENCE_UNTERMINATED = "unterminated fenced code block (no closing fence)"

OPERATION_FIELDS: dict[str, frozenset[str]] = {
    "replaceSection": frozenset({"section", "body"}),
    "appendToSection": frozenset({"section", "text"}),
    "insertSection": frozenset({"heading", "body", "after"}),
    "removeSection": frozenset({"section"}),
    "setFrontmatter": frozenset({"field", "value"}),
}
OPERATION_REQUIRED: dict[str, frozenset[str]] = {
    "replaceSection": frozenset({"section", "body"}),
    "appendToSection": frozenset({"section", "text"}),
    "insertSection": frozenset({"heading", "body"}),
    "removeSection": frozenset({"section"}),
    "setFrontmatter": frozenset({"field", "value"}),
}


class PatchRefused(Exception):
    """A patch that was not written; ``payload()`` is the stderr JSON."""

    def __init__(self, code: str, message: str, **extra: Any) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.extra = extra

    def payload(self) -> dict[str, Any]:
        return {"status": "refused", "code": self.code, "error": self.message, **self.extra}


class DocPatchUsageError(Exception):
    """Bad arguments or an unreadable file; exit code 2."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def _invalid(message: str, index: int | None = None) -> PatchRefused:
    extra: dict[str, Any] = {} if index is None else {"operationIndex": index}
    return PatchRefused("invalidOperation", message, **extra)


# ---------------------------------------------------------------- files and encoding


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


def _target_path(raw: str | os.PathLike[str]) -> Path:
    path = Path(os.path.abspath(os.fspath(raw)))
    if path.suffix.lower() != ".md":
        raise DocPatchUsageError("usage", f"not a Markdown (.md) file: {path}")
    if _is_reparse_or_symlink(path) or _is_reparse_or_symlink(path.parent):
        raise DocPatchUsageError("usage", f"symbolic links are refused: {path}")
    if not path.is_file():
        raise DocPatchUsageError("usage", f"file not found: {path}")
    if path.stat().st_size > MAX_FILE_BYTES:
        raise DocPatchUsageError("usage", f"file exceeds {MAX_FILE_BYTES} bytes: {path}")
    return path


def _read_raw(path: Path) -> bytes:
    try:
        data = path.read_bytes()
    except OSError as error:
        raise DocPatchUsageError("io", f"cannot read {path}: {error}") from error
    if len(data) > MAX_FILE_BYTES:
        raise DocPatchUsageError("usage", f"file exceeds {MAX_FILE_BYTES} bytes: {path}")
    return data


@dataclass(frozen=True)
class _Document:
    bom: bool
    crlf: bool
    text: str  # BOM removed, CRLF normalized to LF


def _decode(raw: bytes, path: Path) -> _Document:
    bom = raw.startswith(UTF8_BOM)
    body = raw[len(UTF8_BOM) :] if bom else raw
    try:
        text = body.decode("utf-8")
    except UnicodeDecodeError as error:
        raise DocPatchUsageError("io", f"not valid UTF-8: {path}") from error
    crlf_count = text.count("\r\n")
    lf_count = text.count("\n") - crlf_count
    return _Document(bom=bom, crlf=crlf_count > lf_count, text=text.replace("\r\n", "\n"))


def _encode(text: str, bom: bool, crlf: bool) -> bytes:
    body = text.replace("\n", "\r\n") if crlf else text
    data = body.encode("utf-8")
    return UTF8_BOM + data if bom else data


def _content(text: str) -> str:
    """LF-normalized text without a leading BOM, as the checks see it."""
    if text.startswith("﻿"):
        text = text[1:]
    return text.replace("\r\n", "\n")


def _normalize_base(value: str) -> str:
    if not isinstance(value, str) or not SHA256_RE.fullmatch(value):
        raise DocPatchUsageError("usage", "--base-sha256 must be 64 hexadecimal characters")
    return value.lower()


# ---------------------------------------------------------------- operation schema


def _text_value(op: dict[str, Any], key: str, index: int, *, allow_empty: bool) -> str:
    value = op.get(key)
    if not isinstance(value, str):
        raise _invalid(f"'{key}' must be a string", index)
    if not allow_empty and not value.strip():
        raise _invalid(f"'{key}' must not be empty", index)
    return value


def _section_query(op: dict[str, Any], key: str, index: int) -> str:
    query = _text_value(op, key, index, allow_empty=False)
    return query.strip()


def _heading_probe(heading: str, index: int) -> Section:
    if not isinstance(heading, str) or len(heading.splitlines()) != 1:
        raise _invalid("'heading' must be a single line", index)
    if not HEADING_RE.fullmatch(heading):
        raise _invalid("'heading' must match ^#{1,6}[ \\t]+\\S", index)
    probes = parse_sections(heading.rstrip(" \t") + "\n")
    if len(probes) != 1:
        raise _invalid("'heading' is not a valid ATX heading", index)
    return probes[0]


def _scalar_value(value: Any, index: int) -> None:
    if isinstance(value, bool) or isinstance(value, str):
        return
    if isinstance(value, int):
        return
    if isinstance(value, float) and math.isfinite(value):
        return
    raise _invalid("'value' must be a string, number or boolean", index)


def normalize_operation(op: Any, index: int) -> dict[str, Any]:
    """Validate one operation and return a clean copy. Raises invalidOperation."""
    if not isinstance(op, dict):
        raise _invalid("operation must be a JSON object", index)
    kind = op.get("op")
    if kind not in OPERATION_FIELDS:
        raise _invalid(f"unknown operation {kind!r}", index)
    allowed = OPERATION_FIELDS[kind] | {"op"}
    unknown = sorted(set(op) - allowed)
    if unknown:
        raise _invalid(f"{kind} has unknown fields: {', '.join(unknown)}", index)
    missing = sorted(OPERATION_REQUIRED[kind] - set(op))
    if missing:
        raise _invalid(f"{kind} is missing fields: {', '.join(missing)}", index)

    clean: dict[str, Any] = {"op": kind}
    if kind == "replaceSection":
        clean["section"] = _section_query(op, "section", index)
        clean["body"] = _text_value(op, "body", index, allow_empty=True)
    elif kind == "appendToSection":
        clean["section"] = _section_query(op, "section", index)
        clean["text"] = _text_value(op, "text", index, allow_empty=False)
    elif kind == "insertSection":
        _heading_probe(op.get("heading"), index)
        clean["heading"] = op["heading"].rstrip(" \t")
        clean["body"] = _text_value(op, "body", index, allow_empty=True)
        after = op.get("after")
        if after is not None:
            after = _section_query(op, "after", index)
        clean["after"] = after
    elif kind == "removeSection":
        clean["section"] = _section_query(op, "section", index)
    else:  # setFrontmatter
        field = op.get("field")
        if not isinstance(field, str) or not FIELD_NAME_RE.fullmatch(field):
            raise _invalid("'field' must match ^[A-Za-z_][A-Za-z0-9_]*$", index)
        _scalar_value(op.get("value"), index)
        clean["field"] = field
        clean["value"] = op["value"]
    return clean


def _check_operation_count(operations: Any) -> list[Any]:
    if not isinstance(operations, list) or not operations:
        raise _invalid("'operations' must be a non-empty list")
    if len(operations) > MAX_OPERATIONS:
        raise _invalid(f"at most {MAX_OPERATIONS} operations are allowed, got {len(operations)}")
    return operations


def normalize_operations(document: Any) -> list[dict[str, Any]]:
    """Validate a whole operations document and return its clean operation list."""
    if not isinstance(document, dict):
        raise _invalid("the operations document must be a JSON object")
    unknown = sorted(set(document) - {"schemaVersion", "operations"})
    if unknown:
        raise _invalid(f"unknown top-level keys: {', '.join(unknown)}")
    if document.get("schemaVersion") != SCHEMA_VERSION:
        raise _invalid(f"schemaVersion must be {SCHEMA_VERSION!r}")
    operations = _check_operation_count(document.get("operations"))
    return [normalize_operation(op, index) for index, op in enumerate(operations)]


# ---------------------------------------------------------------- section helpers


def _resolve(text: str, query: str, index: int) -> Section:
    try:
        return find_section(parse_sections(text), query)
    except SectionError as error:
        raise PatchRefused(
            error.code,
            str(error),
            query=error.query,
            candidates=error.candidates,
            operationIndex=index,
        ) from error


def _ensure_eol(line: str) -> str:
    return line if line.endswith("\n") else line + "\n"


def _block_lines(value: str) -> list[str]:
    """Body text as lines ending in one newline each, outer blank lines removed."""
    text = value.replace("\r\n", "\n").replace("\r", "\n")
    lines = [part + "\n" for part in text.split("\n")]
    start, end = 0, len(lines)
    while start < end and not lines[start].strip():
        start += 1
    while end > start and not lines[end - 1].strip():
        end -= 1
    return lines[start:end]


def _trim_trailing_blank(lines: list[str]) -> list[str]:
    end = len(lines)
    while end and not lines[end - 1].strip():
        end -= 1
    return lines[:end]


def _base_slug(title: str) -> str:
    probes = parse_sections(f"# {title}\n")
    return probes[0].slug if probes else title


def _parent_path(sections: list[Section], insert_at: int, level: int) -> tuple[str, ...]:
    """Slug path of the heading that would own a new heading of ``level`` at ``insert_at``."""
    stack: list[Section] = []
    for section in sections:
        if section.start >= insert_at:
            break
        while stack and stack[-1].level >= section.level:
            stack.pop()
        stack.append(section)
    while stack and stack[-1].level >= level:
        stack.pop()
    return stack[-1].path if stack else ()


# ---------------------------------------------------------------- operations


def _op_replace(text: str, op: dict[str, Any], index: int) -> str:
    section = _resolve(text, op["section"], index)
    lines = text.splitlines(keepends=True)
    body = _block_lines(op["body"])
    tail = lines[section.end :]
    out = lines[: section.start] + [_ensure_eol(lines[section.start])]
    if body:
        out += ["\n"] + body
    if tail:
        out.append("\n")
    return "".join(out + tail)


def _op_append(text: str, op: dict[str, Any], index: int) -> str:
    section = _resolve(text, op["section"], index)
    lines = text.splitlines(keepends=True)
    body = _block_lines(op["text"])
    if not body:
        raise _invalid("'text' must not be empty", index)
    keep = section.end
    while keep > section.start + 1 and not lines[keep - 1].strip():
        keep -= 1
    head = lines[:keep]
    head[-1] = _ensure_eol(head[-1])
    out = head + ["\n"] + body
    tail = lines[section.end :]
    if tail:
        out.append("\n")
    return "".join(out + tail)


def _op_insert(text: str, op: dict[str, Any], index: int) -> str:
    probe = _heading_probe(op["heading"], index)
    sections = parse_sections(text)
    lines = text.splitlines(keepends=True)
    insert_at = len(lines) if op["after"] is None else _resolve(text, op["after"], index).end
    parent = _parent_path(sections, insert_at, probe.level)
    base = _base_slug(probe.title)
    for existing in sections:
        if existing.path[:-1] == parent and _base_slug(existing.title) == base:
            where = "/".join(parent) or "(document root)"
            raise _invalid(f"slug {base!r} already exists under {where}", index)
    head = _trim_trailing_blank(lines[:insert_at])
    if head:
        head[-1] = _ensure_eol(head[-1])
        head.append("\n")
    block = [_ensure_eol(op["heading"])]
    body = _block_lines(op["body"])
    if body:
        block += ["\n"] + body
    tail = lines[insert_at:]
    if tail:
        block.append("\n")
    return "".join(head + block + tail)


def _op_remove(text: str, op: dict[str, Any], index: int) -> str:
    section = _resolve(text, op["section"], index)
    lines = text.splitlines(keepends=True)
    head = _trim_trailing_blank(lines[: section.start])
    tail = lines[section.end :]
    if head:
        head[-1] = _ensure_eol(head[-1])
        if tail:
            head.append("\n")
    return "".join(head + tail)


def _format_scalar(value: Any) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return json.dumps(value)
    if _needs_quotes(value):
        return json.dumps(value, ensure_ascii=False)
    return value


def _needs_quotes(text: str) -> bool:
    if not text or text != text.strip():
        return True
    if any(char in BARE_FORBIDDEN for char in text):
        return True
    if text[0] in "-?":
        return True
    if any(ord(char) < 32 or ord(char) == 127 or char in "\u0085  " for char in text):
        return True
    return bool(
        LOOKS_BOOL_OR_NULL_RE.fullmatch(text)
        or LOOKS_NUMBER_RE.fullmatch(text)
        or LOOKS_DATE_RE.fullmatch(text)
    )


def _op_frontmatter(text: str, op: dict[str, Any], index: int) -> str:
    frontmatter, rest = split_frontmatter(text)
    if not frontmatter:
        raise _invalid("setFrontmatter requires an existing frontmatter block", index)
    lines = frontmatter.splitlines(keepends=True)
    closing = len(lines) - 1
    name = op["field"]
    matches = [position for position in range(1, closing) if lines[position].startswith(name + ":")]
    if len(matches) > 1:
        raise _invalid(f"field {name!r} appears {len(matches)} times in the frontmatter", index)
    new_line = f"{name}: {_format_scalar(op['value'])}\n"
    if matches:
        position = matches[0]
        value_part = lines[position][len(name) + 1 :].strip()
        if value_part[:1] in ("|", ">"):
            raise _invalid(f"field {name!r} is a block scalar; only single-line scalars can be replaced", index)
        probe = position + 1
        while probe < closing and not lines[probe].strip():
            probe += 1
        if probe < closing and lines[probe][:1] in (" ", "\t", "-"):
            raise _invalid(f"field {name!r} has a multi-line value; only single-line scalars can be replaced", index)
        lines[position] = new_line
    else:
        lines.insert(closing, new_line)
    return "".join(lines) + rest


_HANDLERS = {
    "replaceSection": _op_replace,
    "appendToSection": _op_append,
    "insertSection": _op_insert,
    "removeSection": _op_remove,
    "setFrontmatter": _op_frontmatter,
}


def apply_operations(text: str, operations: list[dict[str, Any]]) -> str:
    """Apply operations in order to LF text and return the LF result.

    Each operation is validated first. Sections are re-parsed after every step,
    so a later operation can target a section an earlier one created.
    """
    _check_operation_count(operations)
    current = text.replace("\r\n", "\n")
    for index, raw_op in enumerate(operations):
        op = normalize_operation(raw_op, index)
        current = _HANDLERS[op["op"]](current, op, index)
    return current


# ---------------------------------------------------------------- validation


def _has_unterminated_fence(text: str) -> bool:
    fence: tuple[str, int] | None = None
    for line in split_frontmatter(text)[1].splitlines():
        if fence is None:
            opening = FENCE_OPEN_RE.match(line)
            if opening and not (opening.group(1)[0] == "`" and "`" in opening.group(2)):
                fence = (opening.group(1)[0], len(opening.group(1)))
            continue
        closing = FENCE_CLOSE_RE.match(line)
        if closing and closing.group(1)[0] == fence[0] and len(closing.group(1)) >= fence[1]:
            fence = None
    return fence is not None


def _is_capability_path(path: Path) -> bool:
    parts = [part.casefold() for part in path.parts]
    return any(parts[i] == "specs" and parts[i + 1] == "capabilities" for i in range(len(parts) - 1))


def _normalize_message(message: str, paths: tuple[Path, ...]) -> str:
    for path in paths:
        for variant in {str(path), path.as_posix()}:
            message = message.replace(variant, "<path>")
    return message


def _lint_errors(path: Path, text: str) -> list[str]:
    """Run the ShipGlows metadata lint on ``text`` through a temp file beside ``path``."""
    fd, temp_name = tempfile.mkstemp(dir=str(path.parent), prefix=f".{path.name}.docpatch-", suffix=".md")
    temp = Path(temp_name)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(text.encode("utf-8"))
        fields, initial_errors = read_frontmatter(temp)
        errors = lint_validate(path, fields, initial_errors)
    finally:
        temp.unlink(missing_ok=True)
    return [_normalize_message(error, (path, temp)) for error in errors]


def _document_errors(path: Path, text: str, *, frontmatter_required: bool, lint: bool, capability: bool) -> list[str]:
    errors: list[str] = []
    if frontmatter_required and not split_frontmatter(text)[0]:
        errors.append(FRONTMATTER_LOST)
    if _has_unterminated_fence(text):
        errors.append(FENCE_UNTERMINATED)
    if lint:
        errors.extend(_lint_errors(path, text))
    if capability:
        errors.extend(validate_capability_text(text))
    return errors


def _unique(items: Any) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for item in items:
        if item not in seen:
            seen.add(item)
            result.append(item)
    return result


def validate_result(path: str | os.PathLike[str], original: str, result: str) -> tuple[list[str], list[str]]:
    """Return ``(new_errors, warnings)`` for a patched document.

    An error is new when the result has it and the original did not. Errors the
    original already had are warnings. Error identity is the message with the
    file path replaced by a placeholder.
    """
    target = Path(path)
    before = _content(original)
    after = _content(result)
    before_fm = split_frontmatter(before)[0]
    after_fm = split_frontmatter(after)[0]
    lint = bool(ARTIFACT_KEY_RE.search(before_fm) or ARTIFACT_KEY_RE.search(after_fm))
    capability = _is_capability_path(target)
    kwargs = {"frontmatter_required": bool(before_fm), "lint": lint, "capability": capability}
    before_errors = _document_errors(target, before, **kwargs)
    after_errors = _document_errors(target, after, **kwargs)
    known = set(before_errors)
    new_errors = _unique(error for error in after_errors if error not in known)
    warnings = _unique(error for error in after_errors if error in known)
    return new_errors, warnings


# ---------------------------------------------------------------- public operations


def inspect_file(raw_path: str | os.PathLike[str], queries: list[str] | None = None) -> dict[str, Any]:
    """Read-only outline, or the requested sections, as a JSON-serializable dict."""
    target = _target_path(raw_path)
    raw = _read_raw(target)
    text = _decode(raw, target).text
    sections = parse_sections(text)
    payload: dict[str, Any] = {
        "status": "ok",
        "path": str(target),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "estimated_tokens": estimate_tokens(text),
        "frontmatter": split_frontmatter(text)[0] != "",
    }
    if queries:
        selected: list[Section] = []
        for query in queries:
            try:
                section = find_section(sections, query)
            except SectionError as error:
                raise PatchRefused(error.code, str(error), query=error.query, candidates=error.candidates) from error
            if section not in selected:
                selected.append(section)
        entries = []
        for section in selected:
            content = section_text(text, section)
            entry = _section_entry(section, content)
            entry["sha256"] = text_sha256(content)
            entry["content"] = content
            entries.append(entry)
        payload["sections"] = entries
    else:
        payload["sections"] = [_section_entry(s, section_text(text, s)) for s in sections]
    return payload


def _section_entry(section: Section, content: str) -> dict[str, Any]:
    return {
        "slug": section.slug,
        "title": section.title,
        "level": section.level,
        "path": "/".join(section.path),
        "line": section.start + 1,
        "estimated_tokens": estimate_tokens(content),
    }


def _atomic_replace(target: Path, data: bytes, base_sha256: str) -> None:
    fd, temp_name = tempfile.mkstemp(dir=str(target.parent), prefix="." + target.name + ".", suffix=".tmp")
    temp = Path(temp_name)
    replaced = False
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        try:
            os.chmod(temp, stat.S_IMODE(os.stat(target).st_mode))
        except OSError:
            pass
        current = file_sha256(target)
        if current != base_sha256:
            raise PatchRefused(
                "staleBase",
                f"{target.name} changed after it was checked; re-read it and retry",
                currentSha256=current,
            )
        if _is_reparse_or_symlink(target):
            raise DocPatchUsageError("usage", f"symbolic links are refused: {target}")
        os.replace(temp, target)
        replaced = True
    except OSError as error:
        raise DocPatchUsageError("io", f"cannot write {target}: {error}") from error
    finally:
        if not replaced:
            temp.unlink(missing_ok=True)


def apply_patch(
    path: str | os.PathLike[str],
    base_sha256: str,
    operations: dict[str, Any],
    check: bool = False,
) -> dict[str, Any]:
    """Apply an operations document to ``path`` if its bytes still match ``base_sha256``.

    ``operations`` is the parsed operations document (schemaVersion + operations).
    Raises PatchRefused (nothing written) or DocPatchUsageError.
    """
    base = _normalize_base(base_sha256)
    target = _target_path(path)
    raw = _read_raw(target)
    current = hashlib.sha256(raw).hexdigest()
    if current != base:
        raise PatchRefused(
            "staleBase",
            f"{target.name} changed since it was read; re-read it and retry",
            currentSha256=current,
        )
    ops = normalize_operations(operations)
    document = _decode(raw, target)
    result_text = apply_operations(document.text, ops)
    new_errors, warnings = validate_result(target, document.text, result_text)
    if new_errors:
        raise PatchRefused(
            "invalidResult",
            "the patch would leave the document invalid: " + "; ".join(new_errors),
            errors=new_errors,
            warnings=warnings,
        )
    changed = result_text != document.text
    new_raw = _encode(result_text, document.bom, document.crlf) if changed else raw
    new_sha = hashlib.sha256(new_raw).hexdigest()
    written = False
    if changed and not check:
        _atomic_replace(target, new_raw, base)
        written = True
    return {
        "status": "ok",
        "path": str(target),
        "previousSha256": current,
        "sha256": new_sha,
        "written": written,
        "changed": changed,
        "operations": len(ops),
        "warnings": warnings,
    }


# ---------------------------------------------------------------- CLI


class _Parser(argparse.ArgumentParser):
    def error(self, message: str) -> None:  # type: ignore[override]
        raise DocPatchUsageError("usage", message)


def build_parser() -> argparse.ArgumentParser:
    parser = _Parser(prog="doc_patch.py", description=__doc__, add_help=False, allow_abbrev=False)
    parser.add_argument("--help", action="help", help="show this help and exit")
    commands = parser.add_subparsers(dest="command", required=True, parser_class=_Parser, metavar="COMMAND")

    inspect_parser = commands.add_parser(
        "inspect", help="read-only outline, or the requested sections", add_help=False, allow_abbrev=False
    )
    inspect_parser.add_argument("--help", action="help", help="show this help and exit")
    inspect_parser.add_argument("file", metavar="FILE")
    inspect_parser.add_argument(
        "--section", action="append", metavar="QUERY", help="section slug, path or title (repeatable)"
    )
    inspect_parser.add_argument("--format", choices=("json", "text"), default="json")

    apply_parser = commands.add_parser(
        "apply", help="apply an operations file if the file still matches --base-sha256", add_help=False,
        allow_abbrev=False,
    )
    apply_parser.add_argument("--help", action="help", help="show this help and exit")
    apply_parser.add_argument("file", metavar="FILE")
    apply_parser.add_argument("--base-sha256", required=True, metavar="HEX")
    apply_parser.add_argument("--ops", required=True, metavar="OPS_JSON_FILE", help="use - to read stdin")
    apply_parser.add_argument("--check", action="store_true", help="validate and report without writing")
    return parser


def _load_operations(source: str) -> Any:
    if source == "-":
        data = sys.stdin.buffer.read(MAX_OPS_BYTES + 1)
        if len(data) > MAX_OPS_BYTES:
            raise DocPatchUsageError("usage", f"operations input exceeds {MAX_OPS_BYTES} bytes")
    else:
        path = Path(source)
        if _is_reparse_or_symlink(path):
            raise DocPatchUsageError("usage", f"symbolic links are refused: {source}")
        if not path.is_file():
            raise DocPatchUsageError("io", f"operations file not found: {source}")
        try:
            if path.stat().st_size > MAX_OPS_BYTES:
                raise DocPatchUsageError("usage", f"operations file exceeds {MAX_OPS_BYTES} bytes: {source}")
            data = path.read_bytes()
        except DocPatchUsageError:
            raise
        except OSError as error:
            raise DocPatchUsageError("io", f"cannot read operations file: {error}") from error
    try:
        return json.loads(data.decode("utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise DocPatchUsageError("usage", f"operations file is not valid JSON: {error}") from error


def _run_inspect(args: argparse.Namespace) -> int:
    payload = inspect_file(args.file, args.section)
    if args.format == "json":
        print(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True))
        return 0
    lines = [f"{payload['path']} sha256={payload['sha256'][:12]}"]
    if args.section:
        for entry in payload["sections"]:
            lines.append("")
            lines.append(entry["content"].rstrip("\n"))
    else:
        for entry in payload["sections"]:
            indent = "  " * (entry["level"] - 1)
            lines.append(f"{indent}{entry['title']} [{entry['path']}] ~{entry['estimated_tokens']} tokens")
    print("\n".join(lines))
    return 0


def _run_apply(args: argparse.Namespace) -> int:
    base = _normalize_base(args.base_sha256)
    operations = _load_operations(args.ops)
    result = apply_patch(args.file, base, operations, check=args.check)
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


def _resolve_doc_command(argv: list[str]) -> str:
    for token in argv:
        if token in {"inspect", "apply"}:
            return f"doc.{token}"
    return "doc"


def _classify_doc_error(exit_code: int, message: str, stdout_data: Any, native_code: str | None) -> dict[str, Any]:
    mapping = {
        "staleBase": "STALE_BASE",
        "invalidOperation": "CONTRACT_ERROR",
        "invalidResult": "CONTRACT_ERROR",
        "usage": "INVALID_PARAM",
        "io": "LOCAL_IO_ERROR",
    }
    code = mapping.get(native_code or "", "CONTRACT_ERROR" if exit_code == 1 else "INVALID_PARAM")
    return {"code": code, "message": message}


def _doc_hints(exit_code: int, stdout_data: Any, clean_argv: list[str]) -> tuple[list[str], list[str]]:
    if exit_code == 0 and isinstance(stdout_data, dict) and "sha256" in stdout_data and "sections" in stdout_data:
        path = stdout_data.get("path", "")
        sha = stdout_data.get("sha256", "")
        if path and sha:
            return [f"shipglows doc apply {path} --base-sha256 {sha} --ops <ops.json> --check"], []
    return [], []


def _legacy_main(argv: list[str] | None = None) -> int:
    try:
        args = build_parser().parse_args(argv)
        if args.command == "inspect":
            return _run_inspect(args)
        return _run_apply(args)
    except PatchRefused as error:
        print(json.dumps(error.payload(), ensure_ascii=False, indent=2, sort_keys=True), file=sys.stderr)
        return 1
    except DocPatchUsageError as error:
        print(
            json.dumps({"status": "error", "code": error.code, "error": error.message}, ensure_ascii=False),
            file=sys.stderr,
        )
        return 2


def main(argv: list[str] | None = None) -> int:
    bridge = load_contract_bridge()
    if bridge is not None:
        wrapped = bridge(
            "doc",
            _legacy_main,
            list(sys.argv[1:] if argv is None else argv),
            command_resolver=_resolve_doc_command,
            error_classifier=_classify_doc_error,
            hints_extractor=_doc_hints,
        )
        if wrapped is not None:
            return wrapped
    return _legacy_main(argv)


if __name__ == "__main__":
    # Section bodies may contain characters outside the console code page (for example arrows).
    for _stream in (sys.stdout, sys.stderr):
        if hasattr(_stream, "reconfigure"):
            _stream.reconfigure(encoding="utf-8")
    raise SystemExit(main())
