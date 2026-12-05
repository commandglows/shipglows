#!/usr/bin/env python3
"""Build and query a bounded, derived code-context graph.

Git and governed project artifacts remain authoritative. This graph contains
only reproducible pointers and hashes and is safe to discard and rebuild.
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from contextlib import contextmanager
from collections import defaultdict, deque
from pathlib import Path
from typing import Any, Iterable


SUPPORTED_SUFFIXES = {
    ".py",
    ".dart",
    ".sql",
    ".md",
    ".ts",
    ".tsx",
    ".js",
    ".jsx",
    ".mjs",
    ".cjs",
    ".astro",
    ".vue",
    ".rs",
}
SOURCE_SUFFIXES = SUPPORTED_SUFFIXES | {
    ".c",
    ".cpp",
    ".cs",
    ".go",
    ".html",
    ".java",
    ".json",
    ".kt",
    ".php",
    ".rb",
    ".sh",
    ".swift",
    ".toml",
    ".yaml",
    ".yml",
}
SCHEMA_VERSION = "2.2"
IGNORED_PARTS = {
    ".astro",
    ".dart_tool",
    ".git",
    ".idea",
    ".output",
    ".shipglows",
    ".venv",
    ".wxt",
    "__pycache__",
    "build",
    "dist",
    "node_modules",
    "target",
    "venv",
}
SQL_TABLE_RE = re.compile(
    r"\b(?:FROM|JOIN|INTO|UPDATE|TABLE(?:\s+IF\s+NOT\s+EXISTS)?)\s+[`\"]?([A-Za-z_][\w]*)",
    re.IGNORECASE,
)
DART_IMPORT_RE = re.compile(r"^\s*(?:import|export|part)\s+['\"]([^'\"]+)['\"]", re.MULTILINE)
DART_CLASS_RE = re.compile(r"^\s*(?:abstract\s+|sealed\s+|final\s+)?class\s+(\w+)", re.MULTILINE)
DART_FUNCTION_RE = re.compile(
    r"^\s*(?:Future<[^>]+>|Future|void|String|int|bool|double|dynamic|[A-Z]\w*(?:<[^>]+>)?)\s+(\w+)\s*\(",
    re.MULTILINE,
)
PUBSPEC_NAME_RE = re.compile(r"^\s*name\s*:\s*([A-Za-z0-9_]+)\s*(?:#.*)?$", re.MULTILINE)
TS_JS_SUFFIXES = {".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs"}
TS_IMPORT_RE = re.compile(
    r"""(?:import|export)\s+(?:type\s+)?(?:[\s\S]*?\s+from\s+)?['"]([^'"]+)['"]|"""
    r"""require\s*\(\s*['"]([^'"]+)['"]\s*\)|"""
    r"""import\s*\(\s*['"]([^'"]+)['"]\s*\)"""
)
TS_CLASS_RE = re.compile(r"^\s*(?:export\s+(?:default\s+)?)?(?:abstract\s+)?class\s+(\w+)", re.MULTILINE)
TS_FUNCTION_RE = re.compile(
    r"^\s*(?:export\s+(?:default\s+)?)?(?:async\s+)?function\s+(\w+)\s*[<(]",
    re.MULTILINE,
)
TS_ARROW_RE = re.compile(
    r"^\s*export\s+(?:const|let)\s+(\w+)\s*=\s*(?:async\s+)?(?:\([^)]*\)|[A-Za-z_]\w*)\s*(?::[^=]+)?=>",
    re.MULTILINE,
)
TS_TYPE_RE = re.compile(r"^\s*(?:export\s+)?(?:interface|type)\s+(\w+)\b", re.MULTILINE)
TS_ROUTE_RE = re.compile(
    r"""\.(get|post|put|patch|delete)\s*(?:<(?:[^<>]|<[^<>]*>)*>)?\s*\(\s*['"](/[^'"]*)['"]""",
    re.IGNORECASE,
)
ASTRO_FRONTMATTER_RE = re.compile(r"\A---[ \t]*\r?\n([\s\S]*?)\r?\n---[ \t]*(?:\r?\n|\Z)")
ASTRO_SCRIPT_RE = re.compile(r"<script(?:\s+[^>]*)?>([\s\S]*?)</script>", re.IGNORECASE)
API_PATH_RE = re.compile(r"['\"]((?:/api|/v1)/[^'\"]+)['\"]")
RUST_MOD_DECL_RE = re.compile(r"^\s*(?:pub(?:\([^)]*\))?\s+)?mod\s+([A-Za-z_]\w*)[ \t]*;", re.MULTILINE)
RUST_USE_RE = re.compile(
    r"^\s*(?:pub(?:\([^)]*\))?\s+)?use\s+((?:crate|self|super)::[A-Za-z0-9_:{},\s*]+);",
    re.MULTILINE,
)
RUST_TYPE_RE = re.compile(
    r"^\s*(?:pub(?:\([^)]*\))?\s+)?(?:struct|enum|trait)\s+([A-Za-z_]\w*)\b",
    re.MULTILINE,
)
RUST_FN_RE = re.compile(
    r"^\s*(?:pub(?:\([^)]*\))?\s+)?(?:async\s+)?(?:unsafe\s+)?(?:extern(?:\s+\"[^\"]+\")?\s+)?fn\s+([A-Za-z_]\w*)\s*[<(]",
    re.MULTILINE,
)
RUST_TAURI_CMD_RE = re.compile(
    r"#\[(?:tauri::)?command[^\]]*\](?:\s*#\[[^\]]*\])*\s*(?:pub(?:\([^)]*\))?\s+)?(?:async\s+)?(?:unsafe\s+)?fn\s+([A-Za-z_]\w*)\s*[<(]",
    re.MULTILINE,
)


def _relative_files(root: Path) -> list[Path]:
    resolved_root = root.resolve()
    result: list[Path] = []
    for path in root.rglob("*"):
        if path.is_symlink() or not path.is_file() or path.suffix.lower() not in SUPPORTED_SUFFIXES:
            continue
        relative = path.relative_to(root)
        if any(part in IGNORED_PARTS for part in relative.parts):
            continue
        try:
            path.resolve().relative_to(resolved_root)
        except ValueError:
            continue
        result.append(path)
    return sorted(result)


def _hash_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _language_coverage(root: Path) -> dict[str, Any]:
    supported: dict[str, int] = defaultdict(int)
    unsupported: dict[str, int] = defaultdict(int)
    for path in root.rglob("*"):
        if path.is_symlink() or not path.is_file():
            continue
        try:
            relative = path.relative_to(root)
        except ValueError:
            continue
        if any(part in IGNORED_PARTS for part in relative.parts):
            continue
        suffix = path.suffix.lower()
        if suffix in SUPPORTED_SUFFIXES:
            supported[suffix.lstrip(".")] += 1
        elif suffix in SOURCE_SUFFIXES:
            unsupported[suffix.lstrip(".")] += 1
    return {"supported": dict(sorted(supported.items())), "unsupported": dict(sorted(unsupported.items()))}


def _fallback_files(root: Path) -> list[str]:
    return sorted(
        path.relative_to(root).as_posix()
        for path in root.rglob("*")
        if not path.is_symlink()
        and path.is_file()
        and path.suffix.lower() in SOURCE_SUFFIXES - SUPPORTED_SUFFIXES
        and not any(part in IGNORED_PARTS for part in path.relative_to(root).parts)
    )


def _node(node_id: str, kind: str, name: str, path: str | None = None, **extra: Any) -> dict[str, Any]:
    value: dict[str, Any] = {"id": node_id, "kind": kind, "name": name}
    if path is not None:
        value["path"] = path
    value.update({key: item for key, item in extra.items() if item is not None})
    return value


def _edge(source: str, target: str, kind: str) -> dict[str, str]:
    return {"source": source, "target": target, "kind": kind}


def _python_import_target(root: Path, module: str) -> str | None:
    candidate = root.joinpath(*module.split(".")).with_suffix(".py")
    package = root.joinpath(*module.split("."), "__init__.py")
    for path in (candidate, package):
        if path.is_file():
            return path.relative_to(root).as_posix()
    return None


def _python_nodes_and_edges(root: Path, path: Path, text: str) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    relative = path.relative_to(root).as_posix()
    file_id = f"file:{relative}"
    nodes: list[dict[str, Any]] = []
    edges: list[dict[str, str]] = []
    try:
        tree = ast.parse(text, filename=relative)
    except SyntaxError:
        return nodes, edges

    for item in ast.walk(tree):
        if isinstance(item, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            kind = "class" if isinstance(item, ast.ClassDef) else "function"
            symbol_id = f"py:{relative}:{item.name}"
            nodes.append(_node(symbol_id, kind, item.name, relative, line=item.lineno, language="python"))
            edges.append(_edge(file_id, symbol_id, "declares"))
        elif isinstance(item, ast.Import):
            for alias in item.names:
                target = _python_import_target(root, alias.name)
                if target:
                    edges.append(_edge(file_id, f"file:{target}", "imports"))
        elif isinstance(item, ast.ImportFrom) and item.module:
            target = _python_import_target(root, item.module)
            if target:
                edges.append(_edge(file_id, f"file:{target}", "imports"))

    for item in tree.body:
        if not isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        for decorator in item.decorator_list:
            if not isinstance(decorator, ast.Call) or not decorator.args:
                continue
            attribute = decorator.func if isinstance(decorator.func, ast.Attribute) else None
            if attribute is None or attribute.attr.lower() not in {"get", "post", "put", "patch", "delete"}:
                continue
            path_value = decorator.args[0]
            if isinstance(path_value, ast.Constant) and isinstance(path_value.value, str):
                method = attribute.attr.upper()
                route_id = f"route:{method}:{path_value.value}"
                nodes.append(_node(route_id, "route", path_value.value, relative, method=method, line=item.lineno))
                edges.append(_edge(f"py:{relative}:{item.name}", route_id, "handles"))
                edges.append(_edge(file_id, route_id, "exposes"))
    return nodes, edges


def _nearest_dart_package(root: Path, start_dir: Path) -> tuple[str, Path] | None:
    resolved_root = root.resolve()
    current = start_dir.resolve()
    while True:
        pubspec = current / "pubspec.yaml"
        if pubspec.is_file() and not pubspec.is_symlink():
            try:
                content = pubspec.read_text(encoding="utf-8", errors="replace")
            except OSError:
                return None
            match = PUBSPEC_NAME_RE.search(content)
            if match:
                return match.group(1), current
        if current == resolved_root:
            break
        parent = current.parent
        if parent == current:
            break
        try:
            parent.relative_to(resolved_root)
        except ValueError:
            break
        current = parent
    return None


def _resolve_dart_import(root: Path, path: Path, imported: str) -> Path | None:
    if imported.startswith("package:"):
        dart_package = _nearest_dart_package(root, path.parent)
        if dart_package is None:
            return None
        pkg_name, pkg_dir = dart_package
        prefix = f"package:{pkg_name}/"
        if not imported.startswith(prefix):
            return None
        return (pkg_dir / "lib" / imported[len(prefix) :]).resolve()
    return (path.parent / imported).resolve()


def _dart_nodes_and_edges(root: Path, path: Path, text: str) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    relative = path.relative_to(root).as_posix()
    file_id = f"file:{relative}"
    nodes: list[dict[str, Any]] = []
    edges: list[dict[str, str]] = []
    for match in DART_IMPORT_RE.finditer(text):
        imported = match.group(1)
        if "://" in imported:
            continue
        target = _resolve_dart_import(root, path, imported)
        try:
            target_relative = target.relative_to(root.resolve()).as_posix() if target is not None else ""
        except ValueError:
            continue
        if target is not None and not target.is_symlink() and target.is_file():
            edges.append(_edge(file_id, f"file:{target_relative}", "imports"))
    for kind, pattern in (("class", DART_CLASS_RE), ("function", DART_FUNCTION_RE)):
        for match in pattern.finditer(text):
            name = match.group(1)
            symbol_id = f"dart:{relative}:{name}"
            line = text.count("\n", 0, match.start()) + 1
            nodes.append(_node(symbol_id, kind, name, relative, line=line, language="dart"))
            edges.append(_edge(file_id, symbol_id, "declares"))
    for match in API_PATH_RE.finditer(text):
        api_path = re.sub(r"\$\w+|\$\{[^}]+\}", "{param}", match.group(1))
        api_id = f"api-path:{api_path}"
        nodes.append(_node(api_id, "api_path", api_path, relative))
        edges.append(_edge(file_id, api_id, "calls"))
    return nodes, edges


def _checked_rel_file(resolved_root: Path, candidate: Path) -> str | None:
    if candidate.is_symlink():
        return None
    try:
        resolved = candidate.resolve()
        rel_path = resolved.relative_to(resolved_root).as_posix()
    except (OSError, ValueError):
        return None
    return rel_path if resolved.is_file() else None


def _resolve_ts_candidate_path(resolved_root: Path, raw: Path) -> str | None:
    candidates: list[Path] = []
    ext_map = {
        ".js": (".ts", ".tsx", ".mts", ".cts", ".js", ".jsx"),
        ".jsx": (".tsx", ".ts", ".jsx", ".js"),
        ".mjs": (".mts", ".ts", ".mjs"),
        ".cjs": (".cts", ".ts", ".cjs"),
    }
    suffix = raw.suffix.lower()
    if suffix in ext_map:
        stem = raw.with_suffix("")
        for replacement in ext_map[suffix]:
            candidates.append(Path(f"{stem}{replacement}"))
    candidates.append(raw)
    if suffix == "":
        for ext in (".ts", ".tsx", ".mts", ".js", ".jsx", ".mjs", ".cjs", ".astro", ".vue"):
            candidates.append(Path(f"{raw}{ext}"))
        for idx in ("index.ts", "index.tsx", "index.js", "index.jsx", "index.vue"):
            candidates.append(raw / idx)
    for candidate in candidates:
        rel_path = _checked_rel_file(resolved_root, candidate)
        if rel_path is not None:
            return rel_path
    return None


def _resolve_ts_relative_import(root: Path, base_dir: Path, specifier: str) -> str | None:
    resolved_root = root.resolve()
    if specifier.startswith("@/"):
        subpath = specifier[2:]
        if not subpath:
            return None
        current = base_dir.resolve()
        while True:
            try:
                current.relative_to(resolved_root)
            except ValueError:
                break
            src_dir = current / "src"
            if src_dir.is_dir() and not src_dir.is_symlink():
                try:
                    resolved_src = src_dir.resolve()
                    resolved_src.relative_to(resolved_root)
                except (OSError, ValueError):
                    resolved_src = None
                if resolved_src is not None:
                    hit = _resolve_ts_candidate_path(resolved_root, resolved_src / subpath)
                    if hit is not None:
                        return hit
            if current == resolved_root or current.parent == current:
                break
            current = current.parent
        return None
    if not (specifier.startswith("./") or specifier.startswith("../") or specifier in {".", ".."}):
        return None
    return _resolve_ts_candidate_path(resolved_root, base_dir / specifier)


def _ts_js_nodes_and_edges(
    root: Path,
    path: Path,
    text: str,
    *,
    base_line_offset: int = 0,
    language_override: str | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    relative = path.relative_to(root).as_posix()
    file_id = f"file:{relative}"
    language = language_override or ("typescript" if path.suffix.lower() in {".ts", ".tsx"} else "javascript")
    nodes: list[dict[str, Any]] = []
    edges: list[dict[str, str]] = []
    seen_symbols: set[str] = set()

    for match in TS_IMPORT_RE.finditer(text):
        specifier = match.group(1) or match.group(2) or match.group(3)
        if not specifier:
            continue
        target_relative = _resolve_ts_relative_import(root, path.parent, specifier)
        if target_relative and target_relative != relative:
            edges.append(_edge(file_id, f"file:{target_relative}", "imports"))

    for kind, pattern in (
        ("class", TS_CLASS_RE),
        ("function", TS_FUNCTION_RE),
        ("function", TS_ARROW_RE),
        ("type", TS_TYPE_RE),
    ):
        for match in pattern.finditer(text):
            name = match.group(1)
            symbol_id = f"ts:{relative}:{name}"
            if symbol_id in seen_symbols:
                continue
            seen_symbols.add(symbol_id)
            line = base_line_offset + text.count("\n", 0, match.start()) + 1
            nodes.append(_node(symbol_id, kind, name, relative, line=line, language=language))
            edges.append(_edge(file_id, symbol_id, "declares"))

    route_paths: set[str] = set()
    for match in TS_ROUTE_RE.finditer(text):
        method = match.group(1).upper()
        route_path = match.group(2)
        route_paths.add(route_path)
        route_id = f"route:{method}:{route_path}"
        line = base_line_offset + text.count("\n", 0, match.start()) + 1
        nodes.append(_node(route_id, "route", route_path, relative, method=method, line=line))
        edges.append(_edge(file_id, route_id, "exposes"))

    for match in API_PATH_RE.finditer(text):
        raw_api = match.group(1)
        if raw_api in route_paths:
            continue
        api_path = re.sub(r"\$\{[^}]+\}|\$\w+", "{param}", raw_api)
        api_id = f"api-path:{api_path}"
        nodes.append(_node(api_id, "api_path", api_path, relative))
        edges.append(_edge(file_id, api_id, "calls"))

    return nodes, edges


def _astro_nodes_and_edges(root: Path, path: Path, text: str) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    nodes: list[dict[str, Any]] = []
    edges: list[dict[str, str]] = []
    fm_match = ASTRO_FRONTMATTER_RE.match(text)
    if fm_match:
        block = fm_match.group(1)
        offset = text.count("\n", 0, fm_match.start(1))
        b_nodes, b_edges = _ts_js_nodes_and_edges(
            root, path, block, base_line_offset=offset, language_override="astro"
        )
        nodes.extend(b_nodes)
        edges.extend(b_edges)
    for script_match in ASTRO_SCRIPT_RE.finditer(text):
        block = script_match.group(1)
        offset = text.count("\n", 0, script_match.start(1))
        b_nodes, b_edges = _ts_js_nodes_and_edges(
            root, path, block, base_line_offset=offset, language_override="astro"
        )
        nodes.extend(b_nodes)
        edges.extend(b_edges)
    return nodes, edges


def _table_nodes_and_edges(relative: str, text: str) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    nodes: list[dict[str, Any]] = []
    edges: list[dict[str, str]] = []
    for table in sorted(set(SQL_TABLE_RE.findall(text))):
        table_id = f"table:{table}"
        nodes.append(_node(table_id, "table", table))
        edges.append(_edge(f"file:{relative}", table_id, "accesses"))
    return nodes, edges


def _vue_nodes_and_edges(root: Path, path: Path, text: str) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    nodes_by_id: dict[str, dict[str, Any]] = {}
    edges_seen: set[tuple[str, str, str]] = set()
    edges: list[dict[str, str]] = []
    for script_match in ASTRO_SCRIPT_RE.finditer(text):
        block = script_match.group(1)
        offset = text.count("\n", 0, script_match.start(1))
        b_nodes, b_edges = _ts_js_nodes_and_edges(
            root, path, block, base_line_offset=offset, language_override="vue"
        )
        for node in b_nodes:
            nodes_by_id.setdefault(node["id"], node)
        for edge in b_edges:
            key = (edge["source"], edge["target"], edge["kind"])
            if key not in edges_seen:
                edges_seen.add(key)
                edges.append(edge)
    return list(nodes_by_id.values()), edges


def _nearest_rust_crate_src(root: Path, start_dir: Path) -> Path:
    resolved_root = root.resolve()
    current = start_dir.resolve()
    fallback_dir: Path | None = None
    while True:
        try:
            current.relative_to(resolved_root)
        except ValueError:
            break
        cargo = current / "Cargo.toml"
        if cargo.is_file() and not cargo.is_symlink():
            src_dir = current / "src"
            if src_dir.is_dir() and not src_dir.is_symlink():
                try:
                    resolved_src = src_dir.resolve()
                    resolved_src.relative_to(resolved_root)
                    return resolved_src
                except (OSError, ValueError):
                    pass
            return current
        if fallback_dir is None:
            for marker in ("lib.rs", "main.rs"):
                marker_path = current / marker
                if marker_path.is_file() and not marker_path.is_symlink():
                    fallback_dir = current
                    break
        if current == resolved_root or current.parent == current:
            break
        current = current.parent
    return fallback_dir or start_dir.resolve()


def _split_top_level_commas(text: str) -> list[str]:
    parts: list[str] = []
    depth = 0
    start = 0
    for idx, ch in enumerate(text):
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth = max(0, depth - 1)
        elif ch == "," and depth == 0:
            item = text[start:idx].strip()
            if item:
                parts.append(item)
            start = idx + 1
    tail = text[start:].strip()
    if tail:
        parts.append(tail)
    return parts


def _expand_rust_use_expr(expr: str) -> list[list[str]]:
    cleaned = " ".join(expr.split())
    brace_idx = cleaned.find("{")
    if brace_idx == -1:
        base = cleaned.split(" as ", 1)[0].strip()
        segs = [s.strip() for s in base.split("::") if s.strip() and s.strip() != "*"]
        return [segs] if segs else []

    depth = 0
    close_idx = -1
    for idx in range(brace_idx, len(cleaned)):
        if cleaned[idx] == "{":
            depth += 1
        elif cleaned[idx] == "}":
            depth -= 1
            if depth == 0:
                close_idx = idx
                break
    if close_idx == -1:
        return []
    prefix = cleaned[:brace_idx].strip().rstrip(":")
    prefix_segs = [s.strip() for s in prefix.split("::") if s.strip()]
    inner = cleaned[brace_idx + 1 : close_idx]
    results: list[list[str]] = []
    for item in _split_top_level_commas(inner):
        base_item = item.split(" as ", 1)[0].strip() if "{" not in item else item
        if base_item in {"self", "*"}:
            if prefix_segs:
                results.append(list(prefix_segs))
            continue
        for sub in _expand_rust_use_expr(item):
            results.append(prefix_segs + sub)
    return results


def _resolve_rust_mod_target(resolved_root: Path, current_file: Path, mod_name: str) -> str | None:
    parent = current_file.parent
    candidates: list[Path] = []
    if current_file.name in {"lib.rs", "main.rs", "mod.rs"}:
        candidates.extend((parent / f"{mod_name}.rs", parent / mod_name / "mod.rs"))
    else:
        sub_dir = parent / current_file.stem
        candidates.extend(
            (
                sub_dir / f"{mod_name}.rs",
                sub_dir / mod_name / "mod.rs",
                parent / f"{mod_name}.rs",
                parent / mod_name / "mod.rs",
            )
        )
    for candidate in candidates:
        rel_path = _checked_rel_file(resolved_root, candidate)
        if rel_path is not None:
            return rel_path
    return None


def _resolve_rust_use_target(
    resolved_root: Path, crate_src: Path, current_file: Path, segs: list[str]
) -> str | None:
    if not segs:
        return None
    root_kind = segs[0]
    if root_kind == "crate":
        base_dir = crate_src
        rest = segs[1:]
    elif root_kind == "self":
        if current_file.name in {"lib.rs", "main.rs", "mod.rs"}:
            base_dir = current_file.parent
        else:
            stem_dir = current_file.parent / current_file.stem
            base_dir = stem_dir if stem_dir.is_dir() else current_file.parent
        rest = segs[1:]
    elif root_kind == "super":
        up_count = 0
        while up_count < len(segs) and segs[up_count] == "super":
            up_count += 1
        cur = current_file.parent.parent if current_file.name == "mod.rs" else current_file.parent
        for _ in range(up_count - 1):
            cur = cur.parent
        base_dir = cur
        rest = segs[up_count:]
    else:
        return None

    for k in range(len(rest), -1, -1):
        if k == 0:
            candidates = [
                base_dir / "mod.rs",
                base_dir.with_suffix(".rs"),
                base_dir / "lib.rs",
                base_dir / "main.rs",
            ]
        else:
            target = base_dir.joinpath(*rest[:k])
            candidates = [target.with_suffix(".rs"), target / "mod.rs"]
        for candidate in candidates:
            rel_path = _checked_rel_file(resolved_root, candidate)
            if rel_path is not None:
                return rel_path
    return None


def _rust_nodes_and_edges(root: Path, path: Path, text: str) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    resolved_root = root.resolve()
    relative = path.relative_to(root).as_posix()
    file_id = f"file:{relative}"
    crate_src = _nearest_rust_crate_src(root, path.parent)
    nodes: list[dict[str, Any]] = []
    edges: list[dict[str, str]] = []
    seen_symbols: set[str] = set()
    seen_edges: set[tuple[str, str, str]] = set()

    def add_import(target_rel: str | None) -> None:
        if target_rel and target_rel != relative:
            key = (file_id, f"file:{target_rel}", "imports")
            if key not in seen_edges:
                seen_edges.add(key)
                edges.append(_edge(*key))

    for match in RUST_MOD_DECL_RE.finditer(text):
        add_import(_resolve_rust_mod_target(resolved_root, path, match.group(1)))

    for match in RUST_USE_RE.finditer(text):
        for segs in _expand_rust_use_expr(match.group(1)):
            add_import(_resolve_rust_use_target(resolved_root, crate_src, path, segs))

    for kind, pattern in (("type", RUST_TYPE_RE), ("function", RUST_FN_RE)):
        for match in pattern.finditer(text):
            name = match.group(1)
            symbol_id = f"rs:{relative}:{name}"
            if symbol_id in seen_symbols:
                continue
            seen_symbols.add(symbol_id)
            line = text.count("\n", 0, match.start()) + 1
            nodes.append(_node(symbol_id, kind, name, relative, line=line, language="rust"))
            edges.append(_edge(file_id, symbol_id, "declares"))

    for match in RUST_TAURI_CMD_RE.finditer(text):
        name = match.group(1)
        route_id = f"route:TAURI:{name}"
        line = text.count("\n", 0, match.start()) + 1
        nodes.append(_node(route_id, "route", f"tauri:{name}", relative, method="TAURI", line=line))
        edges.append(_edge(f"rs:{relative}:{name}", route_id, "handles"))
        edges.append(_edge(file_id, route_id, "exposes"))

    for match in API_PATH_RE.finditer(text):
        api_path = re.sub(r"\$\{[^}]+\}|\$\w+", "{param}", match.group(1))
        api_id = f"api-path:{api_path}"
        nodes.append(_node(api_id, "api_path", api_path, relative))
        edges.append(_edge(file_id, api_id, "calls"))

    return nodes, edges


def _file_observation(root: Path, path: Path) -> dict[str, Any]:
    relative = path.relative_to(root).as_posix()
    data = path.read_bytes()
    text = data.decode("utf-8", errors="replace")
    file_id = f"file:{relative}"
    nodes = [_node(file_id, "file", path.name, relative, language=path.suffix.lstrip("."))]
    edges: list[dict[str, str]] = []
    parsed_nodes: list[dict[str, Any]] = []
    parsed_edges: list[dict[str, str]] = []
    suffix = path.suffix.lower()
    if suffix == ".py":
        parsed_nodes, parsed_edges = _python_nodes_and_edges(root, path, text)
    elif suffix == ".dart":
        parsed_nodes, parsed_edges = _dart_nodes_and_edges(root, path, text)
    elif suffix in TS_JS_SUFFIXES:
        parsed_nodes, parsed_edges = _ts_js_nodes_and_edges(root, path, text)
    elif suffix == ".astro":
        parsed_nodes, parsed_edges = _astro_nodes_and_edges(root, path, text)
    elif suffix == ".vue":
        parsed_nodes, parsed_edges = _vue_nodes_and_edges(root, path, text)
    elif suffix == ".rs":
        parsed_nodes, parsed_edges = _rust_nodes_and_edges(root, path, text)
    table_nodes, table_edges = _table_nodes_and_edges(relative, text)
    nodes.extend(parsed_nodes)
    nodes.extend(table_nodes)
    edges.extend(parsed_edges)
    edges.extend(table_edges)
    return {
        "hash": _hash_bytes(data),
        "nodes": sorted(nodes, key=lambda item: item["id"]),
        "edges": sorted(edges, key=lambda item: (item["source"], item["target"], item["kind"])),
    }


def _git_value(root: Path, *args: str) -> str | None:
    try:
        value = subprocess.run(
            ["git", "-C", str(root), *args], capture_output=True, check=True, text=True, encoding="utf-8"
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None
    return value or None


def _repository_identity(root: Path) -> dict[str, Any]:
    branch = _git_value(root, "symbolic-ref", "--quiet", "--short", "HEAD")
    return {
        "branch": branch,
        "head": _git_value(root, "rev-parse", "HEAD"),
        "detached": branch is None and _git_value(root, "rev-parse", "--is-inside-work-tree") == "true",
        "worktree_id": _hash_bytes(os.path.normcase(str(root)).encode("utf-8"))[:16],
    }


def _assemble_graph(root: Path, observations: dict[str, dict[str, Any]]) -> dict[str, Any]:
    nodes: dict[str, dict[str, Any]] = {}
    edges: set[tuple[str, str, str]] = set()
    for observation in observations.values():
        for item in observation["nodes"]:
            nodes[item["id"]] = item
        for item in observation["edges"]:
            edges.add((item["source"], item["target"], item["kind"]))
    return {
        "schema_version": SCHEMA_VERSION,
        "project_root_name": root.name,
        "repository": _repository_identity(root),
        "language_coverage": _language_coverage(root),
        "fallback_files": _fallback_files(root),
        "files": {path: value["hash"] for path, value in sorted(observations.items())},
        "file_observations": dict(sorted(observations.items())),
        "nodes": [nodes[key] for key in sorted(nodes)],
        "edges": [_edge(*item) for item in sorted(edges)],
    }


def build_graph(project_root: str | Path) -> dict[str, Any]:
    root = Path(project_root).resolve()
    observations = {
        path.relative_to(root).as_posix(): _file_observation(root, path) for path in _relative_files(root)
    }
    return _assemble_graph(root, observations)


def update_graph(graph: dict[str, Any], project_root: str | Path) -> tuple[dict[str, Any], dict[str, Any]]:
    root = Path(project_root).resolve()
    if graph.get("schema_version") != SCHEMA_VERSION or "file_observations" not in graph:
        rebuilt = build_graph(root)
        return rebuilt, {"added": sorted(rebuilt["files"]), "changed": [], "renamed": [], "deleted": [], "rebuilt": True}
    previous = dict(graph["file_observations"])
    current_paths = {path.relative_to(root).as_posix(): path for path in _relative_files(root)}
    current_hashes = {relative: _hash_bytes(path.read_bytes()) for relative, path in current_paths.items()}
    old_paths = set(previous)
    new_paths = set(current_paths)
    added = sorted(new_paths - old_paths)
    deleted = sorted(old_paths - new_paths)
    changed = sorted(path for path in old_paths & new_paths if previous[path]["hash"] != current_hashes[path])
    renamed: list[dict[str, str]] = []
    remaining_added = set(added)
    remaining_deleted = set(deleted)
    deleted_by_hash: dict[str, list[str]] = defaultdict(list)
    for path in deleted:
        deleted_by_hash[previous[path]["hash"]].append(path)
    for target in added:
        candidates = deleted_by_hash.get(current_hashes[target], [])
        source = next((item for item in candidates if item in remaining_deleted), None)
        if source is not None:
            renamed.append({"from": source, "to": target})
            remaining_deleted.remove(source)
            remaining_added.remove(target)
    removed_ids = {node["id"] for path in deleted for node in previous[path]["nodes"]}
    dependent_paths = {
        edge["source"].removeprefix("file:")
        for observation in previous.values()
        for edge in observation["edges"]
        if edge["target"] in removed_ids and edge["source"].startswith("file:")
    } & new_paths
    invalidated = set(deleted) | set(changed) | dependent_paths
    observations = {path: value for path, value in previous.items() if path not in invalidated}
    for path in sorted(remaining_added | set(changed) | dependent_paths | {item["to"] for item in renamed}):
        observations[path] = _file_observation(root, current_paths[path])
    impacted_ids = removed_ids | {
        node["id"]
        for path in set(changed) | remaining_added | {item["to"] for item in renamed}
        for node in observations[path]["nodes"]
    }
    revalidate = {
        edge["source"].removeprefix("file:")
        for observation in [*previous.values(), *observations.values()]
        for edge in observation["edges"]
        if edge["target"] in impacted_ids and edge["source"].startswith("file:")
    }
    revalidate.update(dependent_paths)
    return _assemble_graph(root, observations), {
        "added": sorted(remaining_added),
        "changed": changed,
        "renamed": sorted(renamed, key=lambda item: (item["from"], item["to"])),
        "deleted": sorted(remaining_deleted),
        "revalidate": sorted(revalidate),
        "rebuilt": False,
    }


def find_stale_files(graph: dict[str, Any], project_root: str | Path) -> list[str]:
    root = Path(project_root).resolve()
    stale: list[str] = []
    for relative, expected_hash in graph.get("files", {}).items():
        path = root / relative
        if not path.is_file() or _hash_bytes(path.read_bytes()) != expected_hash:
            stale.append(relative)
    indexed = set(graph.get("files", {}))
    stale.extend(path.relative_to(root).as_posix() for path in _relative_files(root) if path.relative_to(root).as_posix() not in indexed)
    return sorted(stale)


def graph_status(graph: dict[str, Any], project_root: str | Path) -> dict[str, Any]:
    root = Path(project_root).resolve()
    indexed = set(graph.get("files", {}))
    current = {path.relative_to(root).as_posix() for path in _relative_files(root)}
    stale = find_stale_files(graph, root)
    identity = _repository_identity(root)
    repository = graph.get("repository", {})
    return {
        "schema_version": graph.get("schema_version"),
        "compatible": graph.get("schema_version") == SCHEMA_VERSION,
        "freshness": "fresh" if not stale and repository == identity else "stale",
        "indexed_file_count": len(indexed),
        "node_count": len(graph.get("nodes", [])),
        "edge_count": len(graph.get("edges", [])),
        "stale_file_count": len(set(stale) & indexed),
        "new_file_count": len(current - indexed),
        "identity_changed": repository != identity,
    }


def query_graph(
    graph: dict[str, Any], seeds: Iterable[str], *, max_depth: int = 2, max_nodes: int = 100
) -> dict[str, Any]:
    nodes_by_id = {node["id"]: node for node in graph.get("nodes", [])}
    normalized_seeds = [seed.casefold() for seed in seeds]
    selected_ids: list[str] = []
    missing: list[str] = []
    for original, seed in zip(seeds, normalized_seeds):
        matches = sorted(
            node_id
            for node_id, node in nodes_by_id.items()
            if seed in node_id.casefold() or seed == str(node.get("name", "")).casefold()
        )
        if matches:
            selected_ids.extend(matches)
        else:
            missing.append(original)
    adjacency: dict[str, set[str]] = defaultdict(set)
    for edge in graph.get("edges", []):
        adjacency[edge["source"]].add(edge["target"])
        adjacency[edge["target"]].add(edge["source"])
    queue = deque((node_id, 0) for node_id in dict.fromkeys(selected_ids))
    visited: set[str] = set()
    depths: dict[str, int] = {}
    while queue and len(visited) < max_nodes:
        node_id, depth = queue.popleft()
        if node_id in visited or node_id not in nodes_by_id:
            continue
        visited.add(node_id)
        depths[node_id] = depth
        if depth < max_depth:
            for neighbor in sorted(adjacency[node_id]):
                queue.append((neighbor, depth + 1))
    selected_edges = [
        edge for edge in graph.get("edges", []) if edge["source"] in visited and edge["target"] in visited
    ]
    return {
        "seeds": list(seeds),
        "missing_seeds": missing,
        "nodes": [nodes_by_id[node_id] for node_id in sorted(visited)],
        "edges": selected_edges,
        "selection_reasons": [
            {
                "node_id": node_id,
                "reason": "seed_match" if depths[node_id] == 0 else "graph_neighbor",
                "depth": depths[node_id],
            }
            for node_id in sorted(visited)
        ],
        "truncated": bool(queue),
    }


def compute_blast_radius(
    graph: dict[str, Any],
    changed_paths: Iterable[str],
    *,
    max_depth: int = 2,
    max_files: int = 50,
) -> dict[str, Any]:
    normalized_changed = sorted({path.replace("\\", "/").strip("/") for path in changed_paths if path.strip()})
    changed_file_ids = {f"file:{path}" for path in normalized_changed}
    reverse_file_edges: dict[str, set[str]] = defaultdict(set)
    routes_by_file: dict[str, set[str]] = defaultdict(set)
    tables_by_file: dict[str, set[str]] = defaultdict(set)
    nodes_by_id = {node["id"]: node for node in graph.get("nodes", [])}

    for edge in graph.get("edges", []):
        source = edge.get("source", "")
        target = edge.get("target", "")
        kind = edge.get("kind", "")
        if source.startswith("file:") and target.startswith("file:") and kind in {"imports", "calls", "depends_on"}:
            reverse_file_edges[target].add(source)
        elif source.startswith("file:") and target.startswith("route:") and kind in {"exposes", "handles"}:
            routes_by_file[source].add(target)
        elif source.startswith("file:") and target.startswith("table:") and kind == "accesses":
            tables_by_file[source].add(target)

    queue: deque[tuple[str, int]] = deque((file_id, 0) for file_id in sorted(changed_file_ids))
    visited_depth: dict[str, int] = {file_id: 0 for file_id in changed_file_ids}
    direct_dependents: list[str] = []
    transitive_dependents: list[str] = []
    truncated = False

    while queue:
        current_id, depth = queue.popleft()
        if depth >= max_depth:
            continue
        for dependent_id in sorted(reverse_file_edges.get(current_id, ())):
            if dependent_id in visited_depth:
                continue
            if len(direct_dependents) + len(transitive_dependents) >= max_files:
                truncated = True
                continue
            next_depth = depth + 1
            visited_depth[dependent_id] = next_depth
            rel_path = dependent_id.removeprefix("file:")
            if next_depth == 1:
                direct_dependents.append(rel_path)
            else:
                transitive_dependents.append(rel_path)
            queue.append((dependent_id, next_depth))

    impacted_file_ids = set(visited_depth)
    affected_routes = sorted(
        {
            nodes_by_id[route_id].get("name", route_id)
            for file_id in impacted_file_ids
            for route_id in routes_by_file.get(file_id, ())
            if route_id in nodes_by_id
        }
    )
    affected_tables = sorted(
        {
            nodes_by_id[table_id].get("name", table_id)
            for file_id in impacted_file_ids
            for table_id in tables_by_file.get(file_id, ())
            if table_id in nodes_by_id
        }
    )
    return {
        "changed": normalized_changed,
        "direct_dependents": sorted(direct_dependents),
        "transitive_dependents": sorted(transitive_dependents),
        "affected_routes": affected_routes,
        "affected_tables": affected_tables,
        "truncated": truncated,
    }


def _read_graph(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise ValueError("graph is unreadable") from error
    if not isinstance(value, dict):
        raise ValueError("graph root must be an object")
    return value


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


@contextmanager
def _index_lock(path: Path):
    lock_path = path.with_name(f".{path.name}.lock")
    try:
        descriptor = os.open(lock_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError as error:
        raise RuntimeError("graph refresh already in progress") from error
    try:
        os.write(descriptor, str(os.getpid()).encode("ascii"))
        os.close(descriptor)
        yield
    finally:
        try:
            lock_path.unlink()
        except FileNotFoundError:
            pass


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-root", type=Path, required=True)
    subparsers = parser.add_subparsers(dest="command", required=True)
    build_parser = subparsers.add_parser("build")
    build_parser.add_argument("--output", type=Path)
    update_parser = subparsers.add_parser("update")
    update_parser.add_argument("--graph", type=Path, required=True)
    query_parser = subparsers.add_parser("query")
    query_parser.add_argument("--graph", type=Path, required=True)
    query_parser.add_argument("--seed", action="append", required=True)
    query_parser.add_argument("--max-depth", type=int, default=2)
    query_parser.add_argument("--max-nodes", type=int, default=100)
    stale_parser = subparsers.add_parser("stale")
    stale_parser.add_argument("--graph", type=Path, required=True)
    status_parser = subparsers.add_parser("status")
    status_parser.add_argument("--graph", type=Path, required=True)
    explain_parser = subparsers.add_parser("explain")
    explain_parser.add_argument("--graph", type=Path, required=True)
    explain_parser.add_argument("--seed", action="append", required=True)
    explain_parser.add_argument("--max-depth", type=int, default=2)
    explain_parser.add_argument("--max-nodes", type=int, default=100)
    blast_parser = subparsers.add_parser("blast-radius")
    blast_parser.add_argument("--graph", type=Path, required=True)
    blast_parser.add_argument("--path", action="append", required=True)
    blast_parser.add_argument("--max-depth", type=int, default=2)
    blast_parser.add_argument("--max-nodes", type=int, default=50)
    args = parser.parse_args()

    if args.command == "build":
        result = build_graph(args.project_root)
        rendered = json.dumps(result, indent=2, ensure_ascii=False) + "\n"
        if args.output:
            _write_atomic(args.output, rendered)
        else:
            print(rendered, end="")
        return 0
    if args.command == "update":
        with _index_lock(args.graph):
            graph = _read_graph(args.graph)
            result, changes = update_graph(graph, args.project_root)
            _write_atomic(args.graph, json.dumps(result, indent=2, ensure_ascii=False) + "\n")
        print(json.dumps(changes, indent=2, ensure_ascii=False))
        return 0
    graph = _read_graph(args.graph)
    if args.command == "status":
        print(json.dumps(graph_status(graph, args.project_root), indent=2))
        return 0
    if args.command == "explain":
        result = query_graph(graph, args.seed, max_depth=args.max_depth, max_nodes=args.max_nodes)
        print(json.dumps({"seeds": result["seeds"], "missing_seeds": result["missing_seeds"], "selection_reasons": result["selection_reasons"], "truncated": result["truncated"]}, indent=2, ensure_ascii=False))
        return 0
    if args.command == "blast-radius":
        print(
            json.dumps(
                compute_blast_radius(graph, args.path, max_depth=args.max_depth, max_files=args.max_nodes),
                indent=2,
                ensure_ascii=False,
            )
        )
        return 0
    if args.command == "query":
        print(
            json.dumps(
                query_graph(graph, args.seed, max_depth=args.max_depth, max_nodes=args.max_nodes),
                indent=2,
                ensure_ascii=False,
            )
        )
        return 0
    stale = find_stale_files(graph, args.project_root)
    print(json.dumps({"stale_files": stale}, indent=2))
    return 1 if stale else 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError, RuntimeError) as error:
        print(json.dumps({"status": "error", "reason": type(error).__name__, "message": str(error)}), file=sys.stderr)
        raise SystemExit(2)
