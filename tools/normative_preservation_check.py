#!/usr/bin/env python3
"""Prove that compacting agent instruction files never silently drops a normative sentence.

For each FILE, every normative sentence of its GITREF version is searched in order:

- ``kept``: the sentence is still in the working-tree version of the same file.
- ``moved``: it is in a file the new version explicitly references (depth 1), or in a
  file referenced by such a file (depth 2). ``found_in`` is the reference chain.
- ``elsewhere``: it is in another instruction document (``--search`` paths, or by
  default tracked and untracked ``*.md`` under ``skills/``, ``shipglows_data/technical/``,
  plus ``AGENT.md`` and ``CLAUDE.md``). This is a warning: the rule survives, but the
  compacted file no longer points to it.
- ``missing``: nowhere. This is an error.

Extraction ignores frontmatter, fenced code and headings, splits list items, table rows
and paragraphs into sentences, and keeps the sentences matching a normative term.
Matching is substring-based on normalized text (emphasis, list markers, quotes and
whitespace removed; case-insensitive).
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path, PurePosixPath


NORMATIVE_TERMS = (
    "must not", "must", "never", "always", "only", "do not", "don't", "shall",
    "required", "requires", "mandatory", "forbidden", "refuse", "stop",
    "prohibited", "ne pas", "jamais", "toujours", "uniquement", "obligatoire",
    "interdit", "doit", "doivent", "aucun", "aucune", "sans accord", "avant tout",
)
NORMATIVE_RE = re.compile(
    r"\b(?:"
    + "|".join(re.escape(term) for term in sorted(NORMATIVE_TERMS, key=len, reverse=True))
    + r")\b",
    re.IGNORECASE,
)
MIN_SENTENCE_LENGTH = 25
MAX_SENTENCE_DISPLAY = 160
SEARCH_SPECS = ("skills", "shipglows_data/technical", "AGENT.md", "CLAUDE.md")
ROOT_PREFIXES = ("skills/", "shipglows_data/", "templates/", "tools/", "plugins/", "cli/")
ENV_ROOT_PREFIXES = ("${SHIPGLOWS_ROOT}/", "$SHIPGLOWS_ROOT/")

QUOTE_TABLE = str.maketrans({
    "‘": "'", "’": "'", "‚": "'", "‛": "'", "′": "'",
    "“": '"', "”": '"', "„": '"', "‟": '"', "″": '"',
})
FENCE_RE = re.compile(r"^\s*(`{3,}|~{3,})")
HEADING_RE = re.compile(r"^\s{0,3}#{1,6}(?:\s|$)")
QUOTE_PREFIX_RE = re.compile(r"^\s*(?:>\s?)+")
LIST_MARKER_RE = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+")
SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?;])\s+(?=[A-ZÀ-Ý`*(\[])")
SINGLE_STAR_EM_RE = re.compile(r"(?<![\w*])\*(?=\S)([^*\n]+?)(?<=\S)\*(?![\w*])")
UNDERSCORE_EM_RE = re.compile(r"(?<!\w)_(?=\S)([^_\n]+?)(?<=\S)_(?!\w)")
TOKEN_RE = re.compile(r"[\w${}~./\\-]*?\.md(?![\w-])(?:#[\w.-]+)?")


class UsageError(Exception):
    """Invalid arguments or an unusable repository state (exit 2)."""


class GitError(Exception):
    """A git command failed (exit 2)."""


# ---------------------------------------------------------------- text model


def normalize(text: str) -> str:
    """Normalize emphasis, quotes, table pipes and whitespace; keeps case."""
    result = text.translate(QUOTE_TABLE).replace("|", " ")
    result = result.replace("**", "").replace("__", "")
    result = SINGLE_STAR_EM_RE.sub(r"\1", result)
    result = UNDERSCORE_EM_RE.sub(r"\1", result)
    return re.sub(r"\s+", " ", result).strip()


def clean_sentence(sentence: str) -> str:
    """Normalize a sentence and strip its trailing ``.;:`` punctuation."""
    return normalize(sentence).rstrip(" .;:")


def is_normative(sentence: str) -> bool:
    """Return whether a cleaned sentence contains a normative term (EN or FR)."""
    return NORMATIVE_RE.search(sentence) is not None


def haystack(text: str) -> str:
    """Return the casefolded, normalized search text of a whole file.

    Unlike extraction, the haystack keeps code blocks and headings: a rule
    copied anywhere in the new version counts as preserved.
    """
    # Emphasis is normalized per line: a lone `*` on one line (for example a
    # `cli/*.sh` glob) must never pair with another line's `*` and erase the
    # text in between.
    lines = [normalize(LIST_MARKER_RE.sub("", QUOTE_PREFIX_RE.sub("", line))) for line in text.splitlines()]
    return " ".join(line for line in lines if line).casefold()


def strip_frontmatter(lines: list[str]) -> list[str]:
    """Drop a leading ``---`` frontmatter block when it is closed."""
    if lines and lines[0].strip() == "---":
        for index in range(1, len(lines)):
            if lines[index].strip() == "---":
                return lines[index + 1:]
    return lines


def extract_units(text: str) -> list[str]:
    """Split markdown into list items, table rows and paragraphs, skipping code and headings."""
    units: list[str] = []
    current: list[str] = []
    fence: str | None = None

    def flush() -> None:
        if current:
            units.append(" ".join(current))
            current.clear()

    for raw in strip_frontmatter(text.splitlines()):
        line = QUOTE_PREFIX_RE.sub("", raw)
        fence_match = FENCE_RE.match(line)
        if fence is not None:
            if fence_match and line.strip() == fence_match.group(1) == fence:
                fence = None
            continue
        if fence_match:
            flush()
            fence = fence_match.group(1)
            continue
        if HEADING_RE.match(line):
            flush()
            continue
        if not line.strip():
            flush()
            continue
        if line.lstrip().startswith("|"):
            flush()
            units.append(line.strip())
            continue
        item = LIST_MARKER_RE.match(line)
        if item:
            flush()
            current.append(line[item.end():].strip())
            continue
        current.append(line.strip())
    flush()
    return units


def normative_sentences(text: str, all_sentences: bool = False) -> list[str]:
    """Return the unique normative sentences (or every sentence) of a markdown document, in order."""
    seen: set[str] = set()
    sentences: list[str] = []
    for unit in extract_units(text):
        for part in SENTENCE_SPLIT_RE.split(unit):
            sentence = clean_sentence(part)
            if len(sentence) < MIN_SENTENCE_LENGTH or not (all_sentences or is_normative(sentence)):
                continue
            key = sentence.casefold()
            if key in seen:
                continue
            seen.add(key)
            sentences.append(sentence)
    return sentences


# ---------------------------------------------------------- reference graph


def find_skill_dir(root: Path, rel_file: str) -> Path | None:
    """Return the nearest directory at or above the file that contains SKILL.md."""
    directory = (root / rel_file).parent
    while True:
        if (directory / "SKILL.md").is_file():
            return directory
        if directory == root or root not in directory.parents:
            return None
        directory = directory.parent


def existing_repo_file(root: Path, candidate: Path) -> str | None:
    """Return the repo-relative POSIX path of an existing file under root, else None."""
    try:
        resolved = candidate.resolve()
    except OSError:
        return None
    if not resolved.is_file():
        return None
    try:
        return resolved.relative_to(root).as_posix()
    except ValueError:
        return None


def resolve_reference(root: Path, rel_file: str, token: str) -> str | None:
    """Resolve one ``.md`` path token written in ``rel_file`` to a repo-relative file."""
    token = token.replace("\\", "/")
    if "://" in token:
        return None
    file_dir = (root / rel_file).parent
    skill_dir = find_skill_dir(root, rel_file)
    candidates: list[Path] = []
    for prefix in ENV_ROOT_PREFIXES:
        if token.startswith(prefix):
            candidates.append(root / token[len(prefix):])
            break
    else:
        if token.startswith(ROOT_PREFIXES):
            candidates.append(root / token)
        elif token.startswith("references/"):
            candidates.append((skill_dir or file_dir) / token)
        elif "/" not in token:
            candidates.append(file_dir / token)
            if skill_dir is not None:
                candidates.append(skill_dir / "references" / token)
            candidates.append(root / "skills" / "references" / token)
        else:
            candidates.append(file_dir / token)
    for candidate in candidates:
        found = existing_repo_file(root, candidate)
        if found is not None:
            return found
    return None


def references_in(root: Path, rel_file: str, text: str) -> list[str]:
    """Return the existing repo files that ``text`` (written in ``rel_file``) points to."""
    found: list[str] = []
    for match in TOKEN_RE.finditer(text):
        token = match.group(0).split("#", 1)[0]
        if token.rsplit("/", 1)[-1] in ("", ".md"):
            continue
        resolved = resolve_reference(root, rel_file, token)
        if resolved is not None and resolved != rel_file and resolved not in found:
            found.append(resolved)
    return found


class Context:
    """Repository access with caches: git base, working tree, and the search corpus."""

    def __init__(self, root: Path, base: str, search_files: list[Path] | None) -> None:
        self.root = root
        self.base = base
        self.search_files = search_files
        self._texts: dict[str, str | None] = {}
        self._hays: dict[str, str] = {}
        self._elsewhere: list[tuple[str, str]] | None = None

    def text(self, rel: str) -> str | None:
        """Working-tree text of a repo file, or None when it does not exist."""
        if rel not in self._texts:
            path = self.root / rel
            self._texts[rel] = read_utf8(path) if path.is_file() else None
        return self._texts[rel]

    def hay(self, rel: str) -> str:
        """Normalized haystack of a working-tree file ("" when absent)."""
        if rel not in self._hays:
            text = self.text(rel)
            self._hays[rel] = haystack(text) if text is not None else ""
        return self._hays[rel]

    def elsewhere(self) -> list[tuple[str, str]]:
        """(key, haystack) for every document of the search corpus, built once."""
        if self._elsewhere is None:
            files = self.search_files if self.search_files is not None else default_search_files(self.root)
            docs: dict[str, str] = {}
            for path in files:
                key = relative_key(self.root, path)
                if key not in docs:
                    docs[key] = haystack(read_utf8(path))
            self._elsewhere = list(docs.items())
        return self._elsewhere


def moved_sources(ctx: Context, rel: str, new_text: str) -> list[tuple[tuple[str, ...], str]]:
    """Haystacks of files referenced by the new version, to depth 2, with their chains."""
    sources: list[tuple[tuple[str, ...], str]] = []
    seen = {rel}
    first_level: list[str] = []
    for ref in references_in(ctx.root, rel, new_text):
        if ref not in seen:
            seen.add(ref)
            first_level.append(ref)
            sources.append(((ref,), ctx.hay(ref)))
    for first in first_level:
        for ref in references_in(ctx.root, first, ctx.text(first) or ""):
            if ref not in seen:
                seen.add(ref)
                sources.append(((first, ref), ctx.hay(ref)))
    return sources


# ----------------------------------------------------------------- git / io


def run_git(root: Path, *args: str) -> bytes:
    try:
        proc = subprocess.run(["git", "-C", str(root), *args], capture_output=True, check=False)
    except FileNotFoundError as exc:
        raise GitError("git executable not found") from exc
    if proc.returncode != 0:
        detail = proc.stderr.decode("utf-8", errors="replace").strip()
        raise GitError(f"git {args[0]} failed: {detail}")
    return proc.stdout


def ref_exists(root: Path, ref: str) -> bool:
    proc = subprocess.run(
        ["git", "-C", str(root), "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}"],
        capture_output=True,
        check=False,
    )
    return proc.returncode == 0


def blob_at(root: Path, ref: str, rel: str) -> str | None:
    """Text of ``rel`` at ``ref``, or None when the file does not exist there."""
    spec = f"{ref}:{rel}"
    exists = subprocess.run(
        ["git", "-C", str(root), "cat-file", "-e", spec], capture_output=True, check=False
    )
    if exists.returncode != 0:
        return None
    return run_git(root, "cat-file", "blob", spec).decode("utf-8-sig", errors="replace")


def read_utf8(path: Path) -> str:
    """Read a document as UTF-8 (BOM tolerated). Invalid bytes become U+FFFD, never an error:
    a stray legacy byte in one corpus file must not hide the rest of the check."""
    return path.read_bytes().decode("utf-8-sig", errors="replace")


def default_search_files(root: Path) -> list[Path]:
    """Tracked and untracked (not ignored) *.md under the default corpus specs."""
    tracked = run_git(root, "ls-files", "-z", "--", *SEARCH_SPECS)
    untracked = run_git(root, "ls-files", "-z", "--others", "--exclude-standard", "--", *SEARCH_SPECS)
    rels = {
        chunk.decode("utf-8")
        for chunk in (tracked + untracked).split(b"\0")
        if chunk.endswith(b".md")
    }
    return [root / rel for rel in sorted(rels) if (root / rel).is_file()]


def explicit_search_files(root: Path, paths: list[str]) -> list[Path]:
    """Files named by --search, or the *.md files found recursively under each directory."""
    files: list[Path] = []
    for raw in paths:
        candidate = Path(raw)
        if not candidate.is_absolute():
            candidate = root / candidate
        if candidate.is_file():
            files.append(candidate)
        elif candidate.is_dir():
            files.extend(sorted(path for path in candidate.rglob("*.md") if path.is_file()))
        else:
            raise UsageError(f"--search path not found: {raw}")
    return files


def relative_key(root: Path, path: Path) -> str:
    resolved = path.resolve()
    try:
        return resolved.relative_to(root).as_posix()
    except ValueError:
        return resolved.as_posix()


def normalize_rel(arg: str) -> str:
    text = arg.replace("\\", "/")
    if text.startswith("./"):
        text = text[2:]
    path = PurePosixPath(text)
    if not text or path.is_absolute() or re.match(r"^[A-Za-z]:", text) or ".." in path.parts:
        raise UsageError(f"FILE must be a repo-relative path: {arg}")
    return path.as_posix()


# ------------------------------------------------------------------ checking


def empty_record(rel: str, note: str | None) -> dict:
    return {
        "path": rel,
        "note": note,
        "normative_count": 0,
        "kept": 0,
        "moved": 0,
        "elsewhere": 0,
        "missing": 0,
        "findings": [],
    }


def check_file(ctx: Context, rel: str, all_sentences: bool = False) -> dict:
    """Classify every normative sentence of ``rel`` at the base ref."""
    old_text = blob_at(ctx.root, ctx.base, rel)
    new_text = ctx.text(rel)
    if old_text is None:
        if new_text is None:
            raise UsageError(f"{rel}: absent at {ctx.base} and in the working tree")
        return empty_record(rel, "newFile")

    note = "deleted" if new_text is None else None
    sentences = normative_sentences(old_text, all_sentences)
    new_hay = haystack(new_text) if new_text is not None else ""
    moved = moved_sources(ctx, rel, new_text) if new_text is not None else []
    elsewhere = [(key, hay) for key, hay in ctx.elsewhere() if key != rel]

    record = empty_record(rel, note)
    record["normative_count"] = len(sentences)
    for sentence in sentences:
        key = sentence.casefold()
        if key in new_hay:
            record["kept"] += 1
            continue
        chain = next((list(chain) for chain, hay in moved if key in hay), None)
        if chain is not None:
            record["moved"] += 1
            record["findings"].append({"class": "moved", "sentence": sentence, "found_in": chain})
            continue
        matches = [doc_key for doc_key, hay in elsewhere if key in hay]
        if matches:
            record["elsewhere"] += 1
            record["findings"].append({"class": "elsewhere", "sentence": sentence, "found_in": matches})
        else:
            record["missing"] += 1
            record["findings"].append({"class": "missing", "sentence": sentence, "found_in": []})
    return record


def build_report(base: str, files: list[dict], strict: bool) -> dict:
    checked = [item for item in files if item["note"] != "newFile"]
    summary = {
        "files_checked": len(checked),
        "files_skipped": len(files) - len(checked),
        "normative": sum(item["normative_count"] for item in files),
        "kept": sum(item["kept"] for item in files),
        "moved": sum(item["moved"] for item in files),
        "elsewhere": sum(item["elsewhere"] for item in files),
        "missing": sum(item["missing"] for item in files),
        "strict": strict,
    }
    failed = summary["missing"] > 0 or (strict and summary["elsewhere"] > 0)
    return {
        "status": "failed" if failed else "ok",
        "base": base,
        "files": files,
        "summary": summary,
    }


def render_text(report: dict) -> str:
    lines: list[str] = []
    for item in report["files"]:
        if item["note"] == "newFile":
            lines.append(f"{item['path']}: skipped (newFile)")
            continue
        head = (
            f"{item['path']}: normative={item['normative_count']} kept={item['kept']} "
            f"moved={item['moved']} elsewhere={item['elsewhere']} missing={item['missing']}"
        )
        if item["note"]:
            head += f" ({item['note']})"
        lines.append(head)
        for finding in item["findings"]:
            if finding["class"] not in ("elsewhere", "missing"):
                continue
            sentence = finding["sentence"]
            if len(sentence) > MAX_SENTENCE_DISPLAY:
                sentence = sentence[: MAX_SENTENCE_DISPLAY - 3] + "..."
            suffix = f" [found in: {', '.join(finding['found_in'])}]" if finding["found_in"] else ""
            lines.append(f"  {finding['class']}: {sentence}{suffix}")
    summary = report["summary"]
    lines.append(
        f"status={report['status']} files={summary['files_checked']} "
        f"normative={summary['normative']} kept={summary['kept']} moved={summary['moved']} "
        f"elsewhere={summary['elsewhere']} missing={summary['missing']}"
    )
    return "\n".join(lines)


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Check that every normative sentence of FILE at GITREF survives in the working "
            "tree, in a referenced file, or elsewhere in the instruction corpus. "
            "Put FILE arguments before --search, which takes several paths."
        )
    )
    parser.add_argument("--base", required=True, metavar="GITREF", help="git ref holding the old version")
    parser.add_argument("--root", metavar="DIR", help="repository root (default: this checkout)")
    parser.add_argument("--format", choices=("text", "json"), default="text")
    parser.add_argument(
        "--search", nargs="+", metavar="EXTRA_PATH",
        help="files or directories (recursive *.md) replacing the default elsewhere corpus",
    )
    parser.add_argument("--strict", action="store_true", help="also fail on elsewhere findings")
    parser.add_argument(
        "--all-sentences",
        action="store_true",
        help="check every sentence of the old version, not only normative ones (verbatim compaction proof)",
    )
    parser.add_argument("files", nargs="+", metavar="FILE", help="repo-relative file paths")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        root = Path(args.root).resolve() if args.root else Path(__file__).resolve().parent.parent
        if not root.is_dir():
            raise UsageError(f"root is not a directory: {root}")
        if not ref_exists(root, args.base):
            raise UsageError(f"unknown git ref: {args.base}")
        search_files = explicit_search_files(root, args.search) if args.search is not None else None
        ctx = Context(root, args.base, search_files)
        files = [check_file(ctx, normalize_rel(name), args.all_sentences) for name in args.files]
    except (UsageError, GitError, OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    report = build_report(args.base, files, args.strict)
    if args.format == "json":
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(render_text(report))
    return 0 if report["status"] == "ok" else 1


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    raise SystemExit(main())
