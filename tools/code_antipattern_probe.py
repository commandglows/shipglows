#!/usr/bin/env python3
"""Zero-dependency local probe for CRAP risk, structural signals, duplicates,
Git churn hotspots, and AI false-guardrail anti-patterns.

Read-only advisory analyzer: emits relative paths, symbol names, line spans,
metrics, and deterministic action codes — never source bodies, literals,
secrets, or absolute root paths.
"""

from __future__ import annotations

import argparse
import ast
import bisect
from collections import Counter, defaultdict
from dataclasses import dataclass, field
import io
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import tokenize
from typing import Any, Iterable

if __package__ in (None, ""):
    _repo_root = str(Path(__file__).resolve().parents[1])
    if _repo_root not in sys.path:
        sys.path.insert(0, _repo_root)

from tools.code_context_graph import IGNORED_PARTS, _read_graph, _repository_identity, build_graph


SCHEMA_VERSION = "1.0"
DEFAULT_CRAP_THRESHOLD = 30.0
DEFAULT_DUP_THRESHOLD = 0.82
MIN_DUPLICATE_TOKENS = 18

PROBE_IGNORED_PARTS = IGNORED_PARTS | {
    "target",
    ".next",
    ".turbo",
    "coverage",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    "node_modules",
}

EXTENSION_TO_STACK = {
    ".py": "python",
    ".ts": "typescript",
    ".tsx": "typescript",
    ".mts": "typescript",
    ".cts": "typescript",
    ".js": "typescript",
    ".jsx": "typescript",
    ".mjs": "typescript",
    ".cjs": "typescript",
    ".dart": "dart",
    ".rs": "rust",
    ".sh": "shell",
    ".ps1": "powershell",
    ".psm1": "powershell",
}

GENERATED_SUFFIXES = (
    ".d.ts",
    ".d.mts",
    ".d.cts",
    ".g.dart",
    ".freezed.dart",
    ".mocks.dart",
    ".min.js",
    ".bundle.js",
)

TEST_DIR_NAMES = {"test", "tests", "__tests__", "fixtures"}
TEST_ENDINGS = (
    "_test.py",
    "_test.dart",
    "_test.rs",
    ".test.ts",
    ".test.tsx",
    ".test.js",
    ".test.jsx",
    ".spec.ts",
    ".spec.tsx",
    ".spec.js",
    ".spec.jsx",
    ".tests.ps1",
)

RATIONALE_RE = re.compile(r"\b(?:intentional|fallback|expected|benign|safety)\b", re.IGNORECASE)
WORD_RE = re.compile(r"\b[A-Za-z_]\w*\b")
PLACEHOLDER_CALL_RE = re.compile(r"\b(?:new\s+)?Error\s*\(")
PLACEHOLDER_THROW_RE = re.compile(
    r"\b(?:new\s+)?Error\s*\(\s*['\"`]\s*"
    r"(?:todo|fixme|unimplemented|not implemented(?:\s+yet)?|method not implemented)\b",
    re.IGNORECASE,
)
PS_THROW_CALL_RE = re.compile(r"\bthrow\s+")
PS_PLACEHOLDER_THROW_RE = re.compile(
    r"\bthrow\s+['\"]\s*(?:todo|fixme|unimplemented|not implemented(?:\s+yet)?)\b",
    re.IGNORECASE,
)
CONTROL_WORDS = {"if", "else", "for", "while", "switch", "catch", "match", "try", "loop", "unsafe", "do", "finally"}

PY_LOG_NAMES = {"logger", "logging", "warn", "warning", "error", "exception", "capture_exception"}
PY_MOCK_NAMES = {"Mock", "MagicMock", "AsyncMock", "patch", "monkeypatch"}
PY_MOCK_ASSERT_METHODS = {
    "assert_called",
    "assert_called_once",
    "assert_called_with",
    "assert_called_once_with",
    "assert_any_call",
    "assert_has_calls",
    "assert_not_called",
}
PY_ABSTRACTION_BASES = {"ABC", "Protocol"}

STRICT_SAFETY_RE = re.compile(r"\b(?:safety|invariant)\b", re.IGNORECASE)
TYPE_JUSTIFICATION_RE = re.compile(r"\b(?:safety|invariant|intentional)\b", re.IGNORECASE)
TS_TYPE_SUFFIXES = {".ts", ".tsx", ".mts", ".cts"}
TS_CHAINED_ASSERT_RE = re.compile(
    r"\bas\s+(?!const\b)(?:unknown|any|object|never|[A-Za-z_$][\w$.<>\[\]|&? ]{0,40}?)\s+as\s+(?!const\b)[A-Za-z_$][\w$.<>\[\]]+"
)
TS_WIDEN_DECL_RE = re.compile(
    r"\b(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*:\s*(?:unknown|any|object)\s*="
)
TS_SINGLE_ASSERT_RE = re.compile(
    r"(?<=[A-Za-z0-9_)\]])\s+as\s+(?!const\b|unknown\b|any\b)([A-Za-z_$][\w$.<>\[\]]*)"
)
DART_CHAINED_ASSERT_RE = re.compile(
    r"\bas\s+[A-Za-z_][\w$.<>?]*\s+as\s+[A-Za-z_][\w$.<>?]*"
)
DART_WIDEN_DECL_RE = re.compile(r"\b(?:dynamic|Object\??)\s+([A-Za-z_]\w*)\s*=")
DART_SINGLE_ASSERT_RE = re.compile(
    r"(?<=[A-Za-z0-9_)\]])\s+as\s+(?:[A-Z][\w$.<>?]*|int|double|num|bool)\b"
)
TS_MODULE_MOCK_RE = re.compile(
    r"\b(?:vi\.(?:mock|doMock)|jest\.(?:mock|doMock|unstable_mockModule)|mock\.module)\s*\("
)
TS_REDUCE_RE = re.compile(
    r"\.reduce(?:Right)?\s*(?:<[^()]*>)?\s*\(\s*(?:async\s*)?(?:function\s*\(\s*|\(\s*)([A-Za-z_$][\w$]*)"
)
DART_FOLD_RE = re.compile(r"\.fold\s*(?:<[^()]*>)?\s*\(")
PY_BARE_TYPE_IGNORE_RE = re.compile(r"#\s*type:\s*ignore(?:\s*$|(?=\s)(?!\s*\[))")
PY_SLEEP_MOCK_RE = re.compile(r"(?:patch|monkeypatch)[^\n]*sleep|freezegun|time_machine")
PY_FILE_TIME_MOCK_RE = re.compile(r"\b(?:freezegun|time_machine)\b")
TS_FAKE_TIMERS_RE = re.compile(r"\b(?:useFakeTimers|fakeTimers)\b")
TS_REAL_TIMER_RE = re.compile(
    r"\bnew\s+Promise\s*\([^)]*\bsetTimeout\s*\(|\bsetTimeout\s*\([^,]+,\s*(?:[1-9]\d*|[A-Za-z_$]\w*)\s*\)|\bsetInterval\s*\(|\b(?:await\s+)?(?:sleep|delay)\s*\(\s*[1-9]\d*"
)
DART_FAKE_ASYNC_RE = re.compile(r"\bfakeAsync\s*\(")
DART_REAL_TIMER_RE = re.compile(
    r"\bFuture\s*\.\s*delayed\s*\((?!\s*(?:const\s+)?Duration\s*\.\s*zero\b)|\bsleep\s*\("
)
RUST_PAUSED_TIME_RE = re.compile(r"\bstart_paused\s*=\s*true\b|\btime::pause\s*\(\s*\)")
RUST_REAL_TIMER_RE = re.compile(r"\b(?:std::thread::sleep|thread::sleep|tokio::time::sleep)\s*\(")
PS_REAL_TIMER_RE = re.compile(r"\bStart-Sleep\b", re.IGNORECASE)
TS_EXPECT_ERROR_RE = re.compile(r"@ts-expect-error\b(.*)$", re.IGNORECASE)
TS_UPSTREAM_ISSUE_RE = re.compile(
    r"(?:#\d+|https?://|\b(?:issue|bug|upstream|pr|cve-\d+|gh-\d+|safety|invariant|intentional)\b|[A-Z]{2,}-\d+)",
    re.IGNORECASE,
)
TS_EXPLICIT_ANY_RE = re.compile(
    r"(?::\s*any\b|\b(?:Array|Record|Promise|Set|Map|Partial|Readonly)\s*<[^<>]*\bany\b[^<>]*>|\bany\s*\[\s*\])"
)
CATCH_HEADER_RE = re.compile(r"\bcatch\s*(?:\([^)]*\))?\s*\{")
BRACE_LOG_ONLY_TAIL_RE = re.compile(
    r"^\s*(?:return\s*(?:null|undefined|false|true|0|\"\"|''|\[\s*\]|\{\s*\})?\s*;?\s*)?$"
)
TS_FOCUS_TEST_RE = re.compile(r"\b(?:(?:it|test|describe)\.only|fit|fdescribe)\s*\(")
TS_SKIP_TEST_RE = re.compile(r"\b(?:(?:it|test|describe)\.skip|xit|xtest|xdescribe)\s*\(")
DART_SKIP_TEST_RE = re.compile(r"\bskip\s*:\s*true\b")
RUST_IGNORE_TEST_RE = re.compile(r"#\s*\[\s*ignore\s*\]")

# AI code slop & useless-code detectors
ELISION_COMMENT_RE = re.compile(
    r"^\s*(?:(?:#|//|/\*+)\s*)?(?:"
    r"(?:\.\.\.|…)\s*(?:rest of (?:the )?(?:code|file|implementation|logic)|existing (?:code|implementation|imports|methods|logic)|unchanged|omitted|same as before|more (?:code|items|here)|keep (?:existing|rest))"
    r"|(?:rest of (?:the )?(?:code|file|implementation)\s+(?:remains\s+)?unchanged|existing code unchanged|previous implementation remains)"
    r")",
    re.IGNORECASE,
)
CHAT_ARTIFACT_COMMENT_RE = re.compile(
    r"^\s*(?:(?:#|//|/\*+)\s*)?(?:certainly!|sure,\s+here(?:'s| is)\b|here(?:'s| is) the (?:updated|complete|full|revised) (?:code|implementation)\b|as an ai\b|generated by (?:chatgpt|claude|copilot|gpt-4|llm)\b)",
    re.IGNORECASE,
)
PY_INLINE_IMPORT_RATIONALE_RE = re.compile(
    r"#.*\b(?:lazy|circular|optional|perf|performance|startup|platform|windows|posix|fallback|intentional|safety|defer|deferred|cycle|avoid\s+circular|test|mock)\b",
    re.IGNORECASE,
)
TS_COND_EMPTY_SPREAD_RE = re.compile(
    r"\.\.\.\s*\(\s*[^?;\n]{1,120}\?\s*\{[^}\n]{1,120}\}\s*:\s*\{\s*\}\s*\)"
)
TS_REDUNDANT_BOOL_RE = re.compile(
    r"(?:\?\s*true\s*:\s*false\b|\?\s*false\s*:\s*true\b|\bBoolean\s*\([^()\n]*(?:===|!==|==|!=)\s*(?:true|false)\s*\))"
)
TS_WILDCARD_BARREL_RE = re.compile(r"(?m)^\s*export\s+\*\s+from\s+['\"]\.")
BARREL_ALLOW_RE = re.compile(r"\b(?:public[- ]entrypoint|intentional|barrel[- ]ok|package[- ]root)\b", re.IGNORECASE)
BRACE_USELESS_RETHROW_RE = re.compile(
    r"\bcatch\s*\(\s*(?:(?:final|const|var)\s+)?([A-Za-z_$][\w$]*)(?:\s*:\s*[^)]+)?\s*\)\s*\{\s*(?:throw\s+\1|rethrow)\s*;?\s*\}"
)
DART_STATE_CLASS_RE = re.compile(r"\bclass\s+([A-Za-z_]\w*)\s+extends\s+(?:Consumer)?State\s*<[^>]+>\s*(?:with\s+[^{]+)?\{")
DART_CONTROLLER_ALLOC_RE = re.compile(
    r"\b(TextEditingController|ScrollController|AnimationController|FocusNode|PageController|TabController)\s*\("
)
PY_MUTABLE_DEFAULT_CALLS = {"list", "dict", "set"}
TS_BARREL_FILENAMES = {"index.ts", "index.mts", "index.js", "index.mjs"}
PY_IMPORT_ERROR_NAMES = {"ImportError", "ModuleNotFoundError"}


@dataclass
class FunctionMetrics:
    path: str
    stack: str
    symbol: str
    start_line: int
    end_line: int
    cc: int
    nesting: int
    lines: int
    bumps: int
    bool_ops: int
    stubs: int
    panics: int
    tokens: tuple[str, ...]
    coverage: float | None = None
    crap: float | None = None

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "path": self.path,
            "stack": self.stack,
            "symbol": self.symbol,
            "start_line": self.start_line,
            "end_line": self.end_line,
            "cc": self.cc,
            "nesting": self.nesting,
            "lines": self.lines,
            "bumps": self.bumps,
            "bool_ops": self.bool_ops,
            "stubs": self.stubs,
            "panics": self.panics,
        }
        if self.coverage is not None:
            payload["coverage"] = round(self.coverage, 1)
        if self.crap is not None:
            payload["crap"] = round(self.crap, 1)
        return payload


@dataclass
class FileAnalysis:
    path: str
    stack: str
    is_test: bool
    functions: list[FunctionMetrics]
    silent_fallbacks: list[dict[str, Any]]
    cosmetic_tests: list[dict[str, Any]]
    abstractions: list[dict[str, Any]]
    passthroughs: list[dict[str, Any]]
    parse_error: bool = False
    unsafe_type_bypasses: list[dict[str, Any]] = field(default_factory=list)
    module_mocking: list[dict[str, Any]] = field(default_factory=list)
    quadratic_accumulators: list[dict[str, Any]] = field(default_factory=list)
    flaky_timer_tests: list[dict[str, Any]] = field(default_factory=list)
    type_redundant_tests: list[dict[str, Any]] = field(default_factory=list)
    disabled_or_focused_tests: list[dict[str, Any]] = field(default_factory=list)
    ai_code_slop: list[dict[str, Any]] = field(default_factory=list)


def is_test_path(relative: str) -> bool:
    parts = [part.lower() for part in Path(relative).parts]
    if any(part in TEST_DIR_NAMES for part in parts[:-1]):
        return True
    name = parts[-1] if parts else ""
    if name.startswith("test_") or any(name.endswith(ending) for ending in TEST_ENDINGS):
        return True
    return False


def _is_generated_path(relative: str) -> bool:
    lowered = relative.lower()
    return any(lowered.endswith(suffix) for suffix in GENERATED_SUFFIXES)


def _normalize_filter_paths(root: Path, raw_paths: Iterable[str] | None) -> list[str]:
    if not raw_paths:
        return []
    resolved_root = root.resolve()
    normalized: list[str] = []
    for item in raw_paths:
        candidate = (resolved_root / item).resolve()
        try:
            rel = candidate.relative_to(resolved_root).as_posix()
        except ValueError as error:
            raise ValueError(f"path escapes project root: {item}") from error
        normalized.append("" if rel == "." else rel.rstrip("/"))
    return normalized


def _matches_filter(relative: str, filters: list[str]) -> bool:
    if not filters:
        return True
    for prefix in filters:
        if prefix == "" or relative == prefix or relative.startswith(prefix + "/"):
            return True
    return False


def _discover_code_files(root: Path, filters: list[str] | None = None) -> list[Path]:
    resolved_root = root.resolve()
    active_filters = filters or []
    explicit_fixtures = any("fixtures" in Path(f).parts for f in active_filters)
    ignored = PROBE_IGNORED_PARTS if explicit_fixtures else (PROBE_IGNORED_PARTS | {"fixtures"})

    def _keep_rel(rel: str) -> bool:
        suffix = Path(rel).suffix.lower()
        if suffix not in EXTENSION_TO_STACK or _is_generated_path(rel):
            return False
        if any(part in ignored for part in Path(rel).parts):
            return False
        return _matches_filter(rel, active_filters)

    candidates: list[Path] = []
    used_git = False
    try:
        proc = subprocess.run(
            ["git", "-C", str(resolved_root), "ls-files", "--cached", "--others", "--exclude-standard"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=True,
        )
        used_git = True
        for raw_rel in proc.stdout.splitlines():
            rel = raw_rel.strip().replace("\\", "/")
            if rel and _keep_rel(rel):
                candidates.append(resolved_root / rel)
    except (OSError, subprocess.CalledProcessError):
        candidates = []

    if not used_git:
        for dirpath, dirnames, filenames in os.walk(resolved_root, followlinks=False):
            rel_dir = Path(dirpath).relative_to(resolved_root).as_posix()
            dirnames[:] = [
                d
                for d in sorted(dirnames)
                if d not in ignored
                and (not d.startswith(".") or _matches_filter(d if rel_dir == "." else f"{rel_dir}/{d}", active_filters))
            ]
            for name in sorted(filenames):
                rel = name if rel_dir == "." else f"{rel_dir}/{name}"
                if _keep_rel(rel):
                    candidates.append(Path(dirpath) / name)

    files: list[Path] = []
    for path in candidates:
        if path.is_symlink() or not path.is_file():
            continue
        try:
            resolved_path = path.resolve()
            rel_path = resolved_path.relative_to(resolved_root)
        except ValueError:
            continue
        if any(part in ignored for part in rel_path.parts):
            continue
        files.append(path)
    return sorted(files, key=lambda item: item.relative_to(resolved_root).as_posix())


# ---------------------------------------------------------------------------
# Python AST analyzer
# ---------------------------------------------------------------------------


def _py_call_name(node: ast.Call) -> str:
    if isinstance(node.func, ast.Name):
        return node.func.id
    if isinstance(node.func, ast.Attribute):
        return node.func.attr
    return ""


def _py_expr_chain(node: ast.AST) -> str:
    parts: list[str] = []
    cur: ast.AST = node
    while isinstance(cur, ast.Attribute):
        parts.append(cur.attr)
        cur = cur.value
    if isinstance(cur, ast.Name):
        parts.append(cur.id)
    return ".".join(reversed(parts))


def _py_call_chain(node: ast.Call) -> str:
    return _py_expr_chain(node.func)


def _is_sys_modules_expr(expr: ast.AST | None) -> bool:
    return (
        isinstance(expr, ast.Attribute)
        and isinstance(expr.value, ast.Name)
        and expr.value.id == "sys"
        and expr.attr == "modules"
    )


def _enclosing_symbol(functions: list[FunctionMetrics], line: int) -> str:
    """Return the innermost enclosing function symbol for a 1-based line number."""
    return next(
        (fn.symbol for fn in reversed(functions) if fn.start_line <= line <= fn.end_line),
        "<module>",
    )


def _py_is_quadratic_acc_assign(stmt: ast.Assign) -> bool:
    """Detect `acc = {**acc, ...}` / `[*acc, ...]` / `acc | {...}` / `acc + [...]` copies inside a loop."""
    if len(stmt.targets) != 1 or not isinstance(stmt.targets[0], ast.Name):
        return False
    acc = stmt.targets[0].id
    val = stmt.value
    if isinstance(val, ast.Dict):
        return any(
            k is None and isinstance(v, ast.Name) and v.id == acc
            for k, v in zip(val.keys, val.values)
        )
    if isinstance(val, (ast.List, ast.Tuple, ast.Set)):
        return any(
            isinstance(e, ast.Starred) and isinstance(e.value, ast.Name) and e.value.id == acc
            for e in val.elts
        )
    if isinstance(val, ast.BinOp):
        if isinstance(val.left, ast.Name) and val.left.id == acc:
            if isinstance(val.op, ast.Add) and isinstance(val.right, (ast.List, ast.Tuple)):
                return True
            if isinstance(val.op, ast.BitOr) and isinstance(val.right, (ast.Dict, ast.Set)):
                return True
        if isinstance(val.right, ast.Name) and val.right.id == acc:
            if isinstance(val.op, ast.Add) and isinstance(val.left, (ast.List, ast.Tuple)):
                return True
            if isinstance(val.op, ast.BitOr) and isinstance(val.left, (ast.Dict, ast.Set)):
                return True
    return False


def _py_bool_op_count(expr: ast.AST | None) -> int:
    if expr is None:
        return 0
    total = 0
    for child in ast.walk(expr):
        if isinstance(child, ast.BoolOp):
            total += max(0, len(child.values) - 1)
    return total


def _py_is_abstract_or_overload(node: ast.FunctionDef | ast.AsyncFunctionDef, in_protocol: bool) -> bool:
    if in_protocol:
        return True
    for dec in node.decorator_list:
        name = ""
        if isinstance(dec, ast.Name):
            name = dec.id
        elif isinstance(dec, ast.Attribute):
            name = dec.attr
        elif isinstance(dec, ast.Call):
            name = _py_call_name(dec)
        if name in {"abstractmethod", "abstractclassmethod", "abstractstaticmethod", "overload"}:
            return True
    return False


def _py_is_empty_or_constant_stmt(stmt: ast.stmt) -> bool:
    if isinstance(stmt, ast.Pass):
        return True
    if isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Constant) and stmt.value.value is Ellipsis:
        return True
    if isinstance(stmt, ast.Return):
        val = stmt.value
        if val is None:
            return True
        if isinstance(val, ast.Constant) and val.value in (None, False, 0, "", 0.0):
            return True
        if isinstance(val, (ast.List, ast.Set, ast.Tuple)) and not val.elts:
            return True
        if isinstance(val, ast.Dict) and not val.keys:
            return True
    return False


def _py_is_empty_or_constant_return(stmts: list[ast.stmt]) -> bool:
    return len(stmts) == 1 and _py_is_empty_or_constant_stmt(stmts[0])


def _py_is_print_only_swallow(stmts: list[ast.stmt]) -> bool:
    """Return True when a handler logs only via print() and drops or returns empty/constant."""
    if not stmts or _py_has_logging_or_raise(stmts):
        return False
    saw_print = False
    for stmt in stmts:
        if isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Call) and _py_call_name(stmt.value) == "print":
            saw_print = True
        elif not _py_is_empty_or_constant_stmt(stmt):
            return False
    return saw_print


def _py_classify_silent_handler(handler: ast.ExceptHandler, line_texts: list[str]) -> str | None:
    h_end = handler.end_lineno or handler.lineno
    line_slice = "\n".join(line_texts[handler.lineno - 1 : h_end])
    if RATIONALE_RE.search(line_slice):
        return None
    if _py_is_empty_or_constant_return(handler.body) and not _py_has_logging_or_raise(handler.body):
        return "silent_fallback"
    if _py_is_print_only_swallow(handler.body):
        return "log_and_swallow"
    return None


def _py_has_logging_or_raise(stmts: list[ast.stmt]) -> bool:
    for stmt in stmts:
        for node in ast.walk(stmt):
            if isinstance(node, ast.Raise):
                return True
            if isinstance(node, ast.Call):
                chain = _py_call_chain(node).lower()
                name = _py_call_name(node).lower()
                if name in PY_LOG_NAMES or any(part in PY_LOG_NAMES for part in chain.split(".")):
                    return True
    return False


def _py_measure_body(
    stmts: list[ast.stmt],
    *,
    is_test: bool,
    is_abstract_fn: bool,
    line_texts: list[str],
) -> dict[str, Any]:
    stats: dict[str, Any] = {
        "cc": 1,
        "max_nesting": 0,
        "bumps": 0,
        "max_bool_ops": 0,
        "stubs": 0,
        "panics": 0,
        "silent_fallbacks": [],
        "unsafe_type_bypasses": [],
        "quadratic_accumulators": [],
        "tokens": [],
    }

    def scan_expr(expr: ast.AST | None) -> None:
        if expr is None:
            return
        stack = [expr]
        while stack:
            cur = stack.pop()
            if isinstance(cur, (ast.Lambda,)):
                stats["tokens"].append("LAMBDA")
                continue
            if isinstance(cur, ast.IfExp):
                stats["cc"] += 1
                stats["max_bool_ops"] = max(stats["max_bool_ops"], _py_bool_op_count(cur.test))
                stats["tokens"].append("IFEXP")
            elif isinstance(cur, ast.BoolOp):
                stats["cc"] += max(0, len(cur.values) - 1)
                stats["tokens"].append(f"BOOL:{type(cur.op).__name__}")
            elif isinstance(cur, ast.comprehension):
                stats["cc"] += len(cur.ifs)
                for cond in cur.ifs:
                    stats["max_bool_ops"] = max(stats["max_bool_ops"], _py_bool_op_count(cond))
                stats["tokens"].append("COMP")
            elif isinstance(cur, ast.BinOp):
                stats["tokens"].append(f"OP:{type(cur.op).__name__}")
            elif isinstance(cur, ast.Compare):
                stats["tokens"].append("CMP:" + ",".join(type(op).__name__ for op in cur.ops))
            elif isinstance(cur, ast.Name):
                stats["tokens"].append("NAME")
            elif isinstance(cur, ast.Constant):
                stats["tokens"].append("CONST")
            elif isinstance(cur, ast.Call):
                stats["tokens"].append("CALL")
                chain = _py_call_chain(cur)
                if chain in {"breakpoint", "pdb.set_trace"}:
                    stats["stubs"] += 1
                elif chain in {"cast", "typing.cast"} and not is_test:
                    c_end = cur.end_lineno or cur.lineno
                    line_slice = "\n".join(line_texts[max(0, cur.lineno - 2) : c_end])
                    if not TYPE_JUSTIFICATION_RE.search(line_slice):
                        stats["unsafe_type_bypasses"].append((cur.lineno, c_end, "unjustified_type_assertion"))
                elif _py_call_name(cur) == "print" and cur.args:
                    first = cur.args[0]
                    if isinstance(first, ast.Constant) and isinstance(first.value, str):
                        if first.value.lstrip().upper().startswith(("DEBUG", "TODO", "FIXME")):
                            stats["stubs"] += 1
            for child in ast.iter_child_nodes(cur):
                stack.append(child)

    def walk_stmt(stmt: ast.stmt, depth: int, *, in_except: bool = False, in_loop: bool = False) -> int:
        if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            stats["tokens"].append("NESTED_DEF")
            return depth

        local_max = depth
        if isinstance(stmt, ast.If):
            stats["cc"] += 1
            stats["max_bool_ops"] = max(stats["max_bool_ops"], _py_bool_op_count(stmt.test))
            stats["tokens"].append("IF")
            scan_expr(stmt.test)
            for child in stmt.body:
                local_max = max(local_max, walk_stmt(child, depth + 1, in_except=in_except, in_loop=in_loop))
            local_max = max(local_max, depth + 1)
            if len(stmt.orelse) == 1 and isinstance(stmt.orelse[0], ast.If):
                stats["tokens"].append("ELIF")
                local_max = max(local_max, walk_stmt(stmt.orelse[0], depth, in_except=in_except, in_loop=in_loop))
            elif stmt.orelse:
                stats["tokens"].append("ELSE")
                for child in stmt.orelse:
                    local_max = max(local_max, walk_stmt(child, depth + 1, in_except=in_except, in_loop=in_loop))
                local_max = max(local_max, depth + 1)
            return local_max

        if isinstance(stmt, (ast.For, ast.AsyncFor)):
            stats["cc"] += 1
            stats["tokens"].append("FOR")
            scan_expr(stmt.iter)
            for child in stmt.body:
                local_max = max(local_max, walk_stmt(child, depth + 1, in_except=in_except, in_loop=True))
            for child in stmt.orelse:
                local_max = max(local_max, walk_stmt(child, depth + 1, in_except=in_except, in_loop=in_loop))
            return max(local_max, depth + 1)

        if isinstance(stmt, ast.While):
            stats["cc"] += 1
            stats["max_bool_ops"] = max(stats["max_bool_ops"], _py_bool_op_count(stmt.test))
            stats["tokens"].append("WHILE")
            scan_expr(stmt.test)
            for child in stmt.body:
                local_max = max(local_max, walk_stmt(child, depth + 1, in_except=in_except, in_loop=True))
            for child in stmt.orelse:
                local_max = max(local_max, walk_stmt(child, depth + 1, in_except=in_except, in_loop=in_loop))
            return max(local_max, depth + 1)

        if isinstance(stmt, (ast.Try, getattr(ast, "TryStar", ast.Try))):
            stats["tokens"].append("TRY")
            for child in stmt.body:
                local_max = max(local_max, walk_stmt(child, depth + 1, in_except=in_except, in_loop=in_loop))
            for handler in stmt.handlers:
                stats["cc"] += 1
                stats["tokens"].append("EXCEPT")
                if handler.type is None:
                    stats["panics"] += 1
                fb_kind = _py_classify_silent_handler(handler, line_texts)
                if fb_kind is not None:
                    h_end = handler.end_lineno or handler.lineno
                    if fb_kind == "silent_fallback" and handler.type is not None:
                        stats["panics"] += 1
                    stats["silent_fallbacks"].append((handler.lineno, h_end, fb_kind))
                for child in handler.body:
                    local_max = max(local_max, walk_stmt(child, depth + 1, in_except=True, in_loop=in_loop))
            for child in [*stmt.orelse, *stmt.finalbody]:
                local_max = max(local_max, walk_stmt(child, depth + 1, in_except=in_except, in_loop=in_loop))
            return max(local_max, depth + 1)

        if isinstance(stmt, (ast.With, ast.AsyncWith)):
            stats["tokens"].append("WITH")
            for item in stmt.items:
                scan_expr(item.context_expr)
            for child in stmt.body:
                local_max = max(local_max, walk_stmt(child, depth + 1, in_except=in_except, in_loop=in_loop))
            return max(local_max, depth + 1)

        if hasattr(ast, "Match") and isinstance(stmt, ast.Match):
            stats["tokens"].append("MATCH")
            scan_expr(stmt.subject)
            for case in stmt.cases:
                is_wildcard = isinstance(case.pattern, ast.MatchAs) and case.pattern.name is None and case.pattern.pattern is None
                if not is_wildcard or case.guard is not None:
                    stats["cc"] += 1
                if case.guard is not None:
                    stats["max_bool_ops"] = max(stats["max_bool_ops"], _py_bool_op_count(case.guard))
                stats["tokens"].append("CASE")
                for child in case.body:
                    local_max = max(local_max, walk_stmt(child, depth + 1, in_except=in_except, in_loop=in_loop))
            return max(local_max, depth + 1)

        stats["tokens"].append(type(stmt).__name__.upper())
        if isinstance(stmt, ast.Raise):
            exc = stmt.exc
            if isinstance(exc, ast.Name) and exc.id == "NotImplementedError":
                stats["stubs"] += 1
            elif isinstance(exc, ast.Call) and _py_call_name(exc) == "NotImplementedError":
                stats["stubs"] += 1
            scan_expr(stmt.exc)
        elif isinstance(stmt, ast.Assert):
            if not is_test:
                stats["panics"] += 1
            scan_expr(stmt.test)
        elif isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Constant) and stmt.value.value is Ellipsis:
            if not is_abstract_fn and not in_except:
                stats["stubs"] += 1
        elif isinstance(stmt, ast.Pass):
            line = line_texts[stmt.lineno - 1] if 0 < stmt.lineno <= len(line_texts) else ""
            if not is_abstract_fn and not in_except and re.search(r"#\s*(?:todo|fixme)\b", line, re.IGNORECASE):
                stats["stubs"] += 1
        else:
            if isinstance(stmt, ast.AugAssign):
                stats["tokens"].append(f"AUG:{type(stmt.op).__name__}")
            if in_loop and not is_test and isinstance(stmt, ast.Assign) and _py_is_quadratic_acc_assign(stmt):
                stats["quadratic_accumulators"].append((stmt.lineno, stmt.end_lineno or stmt.lineno))
            for field_name in ("value", "test", "target", "iter"):
                val = getattr(stmt, field_name, None)
                if isinstance(val, ast.AST):
                    scan_expr(val)
        return local_max

    for top_stmt in stmts:
        stmt_depth = walk_stmt(top_stmt, 0)
        stats["max_nesting"] = max(stats["max_nesting"], stmt_depth)
        if stmt_depth >= 2:
            stats["bumps"] += 1
    return stats


def _py_is_tautological_assert(stmt: ast.Assert) -> bool:
    test = stmt.test
    if isinstance(test, ast.Constant) and bool(test.value) is True:
        return True
    if isinstance(test, ast.Compare) and len(test.ops) == 1 and len(test.comparators) == 1:
        op = test.ops[0]
        left, right = test.left, test.comparators[0]
        if isinstance(op, (ast.Eq, ast.Is)) and ast.dump(left) == ast.dump(right):
            return True
    return False


def _py_is_tautological_call(call: ast.Call) -> bool:
    name = _py_call_name(call)
    if name == "assertTrue" and call.args and isinstance(call.args[0], ast.Constant) and call.args[0].value is True:
        return True
    if name == "assertFalse" and call.args and isinstance(call.args[0], ast.Constant) and call.args[0].value is False:
        return True
    if name in {"assertEqual", "assertIs"} and len(call.args) >= 2:
        if ast.dump(call.args[0]) == ast.dump(call.args[1]):
            return True
    return False


def _py_inspect_test_fn(relative: str, symbol: str, fn: ast.FunctionDef | ast.AsyncFunctionDef) -> dict[str, Any] | None:
    real_assertions = 0
    tautological = 0
    mock_calls = 0
    mock_assertions = 0

    for node in ast.walk(fn):
        if isinstance(node, ast.Assert):
            if _py_is_tautological_assert(node):
                tautological += 1
            else:
                real_assertions += 1
        elif isinstance(node, ast.Call):
            name = _py_call_name(node)
            chain = _py_call_chain(node)
            if name in PY_MOCK_NAMES or chain.startswith("monkeypatch.setattr"):
                mock_calls += 1
            elif name in PY_MOCK_ASSERT_METHODS:
                mock_calls += 1
                mock_assertions += 1
                real_assertions += 1
            elif name.startswith("assert") or chain.endswith(("pytest.raises", "pytest.warns", "assertRaises", "assertRaisesRegex")):
                if _py_is_tautological_call(node):
                    tautological += 1
                else:
                    real_assertions += 1

    non_mock_assertions = max(0, real_assertions - mock_assertions)
    kind: str | None = None
    if tautological > 0:
        kind = "tautological_assertion"
    elif real_assertions == 0:
        kind = "assertionless_test"
    elif mock_calls >= 3 and non_mock_assertions == 0:
        kind = "over_mocked_test"

    if kind is None:
        return None
    return {
        "path": relative,
        "symbol": symbol,
        "start_line": fn.lineno,
        "end_line": fn.end_lineno or fn.lineno,
        "kind": kind,
        "action": "strengthen-test",
    }


def _py_is_zero_literal(node: ast.AST | None) -> bool:
    return (
        isinstance(node, ast.Constant)
        and isinstance(node.value, (int, float))
        and not isinstance(node.value, bool)
        and node.value == 0
    )


def _py_inspect_test_flaky_timer(
    relative: str,
    symbol: str,
    fn: ast.FunctionDef | ast.AsyncFunctionDef,
    *,
    sleep_mocked: bool,
) -> dict[str, Any] | None:
    """Detect real wall-clock sleep calls inside unmocked Python tests."""
    if sleep_mocked:
        return None
    for node in ast.walk(fn):
        if not isinstance(node, ast.Call):
            continue
        chain = _py_call_chain(node)
        is_blocking_sleep = chain == "time.sleep" or chain.endswith(".time.sleep")
        is_async_sleep = chain in {"asyncio.sleep", "trio.sleep", "anyio.sleep"}
        if not (is_blocking_sleep or is_async_sleep):
            continue
        if is_async_sleep and node.args and _py_is_zero_literal(node.args[0]):
            continue
        return {
            "path": relative,
            "symbol": symbol,
            "start_line": fn.lineno,
            "end_line": fn.end_lineno or fn.lineno,
            "kind": "wall_clock_sleep_test",
            "signal": "flaky_timer_tests",
            "action": "stabilize-or-prune-test",
        }
    return None


def _py_is_type_only_assert_expr(test: ast.AST) -> bool:
    if isinstance(test, ast.Call) and _py_call_name(test) == "isinstance":
        return True
    if isinstance(test, ast.Compare) and len(test.ops) == 1 and len(test.comparators) == 1:
        if isinstance(test.ops[0], (ast.Is, ast.Eq)) and isinstance(test.left, ast.Call):
            return _py_call_name(test.left) == "type"
    return False


def _py_inspect_test_type_redundant(
    relative: str,
    symbol: str,
    fn: ast.FunctionDef | ast.AsyncFunctionDef,
) -> dict[str, Any] | None:
    """Detect Python tests whose assertions only check runtime types via isinstance/type."""
    total_assertions = 0
    type_only_assertions = 0
    tautological = 0
    mock_assertions = 0

    for node in ast.walk(fn):
        if isinstance(node, ast.Assert):
            if _py_is_tautological_assert(node):
                tautological += 1
            else:
                total_assertions += 1
                if _py_is_type_only_assert_expr(node.test):
                    type_only_assertions += 1
        elif isinstance(node, ast.Call):
            name = _py_call_name(node)
            chain = _py_call_chain(node)
            if name in PY_MOCK_ASSERT_METHODS:
                mock_assertions += 1
                total_assertions += 1
            elif name.startswith("assert") or chain.endswith(
                ("pytest.raises", "pytest.warns", "assertRaises", "assertRaisesRegex")
            ):
                if _py_is_tautological_call(node):
                    tautological += 1
                else:
                    total_assertions += 1
                    if name == "assertIsInstance":
                        type_only_assertions += 1

    if total_assertions > 0 and mock_assertions == 0 and tautological == 0 and type_only_assertions == total_assertions:
        return {
            "path": relative,
            "symbol": symbol,
            "start_line": fn.lineno,
            "end_line": fn.end_lineno or fn.lineno,
            "kind": "type_only_assertion",
            "signal": "type_redundant_tests",
            "action": "prune-or-strengthen-test",
            "advisory": True,
        }
    return None


def _py_is_passthrough_fn(fn: ast.FunctionDef | ast.AsyncFunctionDef, cc: int) -> bool:
    if cc != 1 or fn.decorator_list or fn.name in {"main", "cli"}:
        return False
    if fn.name.startswith("__") and fn.name.endswith("__"):
        return False
    body = fn.body
    if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant) and isinstance(body[0].value.value, str):
        body = body[1:]
    if len(body) != 1:
        return False
    stmt = body[0]
    if not (isinstance(stmt, ast.Return) and isinstance(stmt.value, ast.Call)):
        return False
    call = stmt.value
    # Only flag pure argument-forwarding wrappers, not value-transforming one-liners.
    param_names = {arg.arg for arg in (*fn.args.posonlyargs, *fn.args.args, *fn.args.kwonlyargs)}
    if fn.args.vararg:
        param_names.add(fn.args.vararg.arg)
    if fn.args.kwarg:
        param_names.add(fn.args.kwarg.arg)
    for arg in call.args:
        inner = arg.value if isinstance(arg, ast.Starred) else arg
        if not (isinstance(inner, ast.Name) and inner.id in param_names):
            return False
    for kw in call.keywords:
        if not (isinstance(kw.value, ast.Name) and kw.value.id in param_names):
            return False
    return True


def _py_has_stacked_patch_decorators(node: ast.FunctionDef | ast.AsyncFunctionDef) -> bool:
    """Return True when a test function stacks 3+ @patch decorators."""
    count = 0
    for dec in node.decorator_list:
        target = dec.func if isinstance(dec, ast.Call) else dec
        dec_chain = _py_expr_chain(target)
        if dec_chain == "patch" or dec_chain.endswith((".patch", ".patch.object")) or dec_chain == "patch.object":
            count += 1
    return count >= 3


def _py_collect_type_ignores(
    relative: str,
    text: str,
    line_texts: list[str],
    functions: list[FunctionMetrics],
) -> list[dict[str, Any]]:
    """Flag bare `# type: ignore` comments lacking error codes or justification."""
    if "ignore" not in text:
        return []
    findings: list[dict[str, Any]] = []
    try:
        tokens = list(tokenize.generate_tokens(io.StringIO(text).readline))
    except tokenize.TokenError:
        # expected: malformed edge tokens are ignored after ast.parse succeeded
        return []
    for tok in tokens:
        if tok.type != tokenize.COMMENT or not PY_BARE_TYPE_IGNORE_RE.search(tok.string):
            continue
        ln = tok.start[0]
        line_slice = "\n".join(line_texts[max(0, ln - 2) : ln])
        if TYPE_JUSTIFICATION_RE.search(line_slice):
            continue
        findings.append(
            {
                "path": relative,
                "symbol": _enclosing_symbol(functions, ln),
                "start_line": ln,
                "end_line": ln,
                "kind": "unjustified_type_ignore",
                "signal": "unsafe_type_bypass",
                "action": "justify-or-parse",
            }
        )
    return findings


def _py_collect_sys_modules_mocks(
    relative: str,
    tree: ast.AST,
    text: str,
    functions: list[FunctionMetrics],
) -> list[dict[str, Any]]:
    """Detect sys.modules monkeypatching in Python test files."""
    if "sys.modules" not in text:
        return []
    findings: list[dict[str, Any]] = []
    for node in ast.walk(tree):
        ln = getattr(node, "lineno", 0)
        if ln <= 0:
            continue
        end_ln = getattr(node, "end_lineno", ln) or ln
        hit = False
        if isinstance(node, ast.Assign):
            hit = any(isinstance(t, ast.Subscript) and _is_sys_modules_expr(t.value) for t in node.targets)
        elif isinstance(node, ast.AugAssign):
            hit = isinstance(node.target, ast.Subscript) and _is_sys_modules_expr(node.target.value)
        elif isinstance(node, ast.Call):
            chain = _py_call_chain(node)
            if chain.endswith(("monkeypatch.setitem", "patch.dict")):
                arg0 = node.args[0] if node.args else next((kw.value for kw in node.keywords if kw.arg == "in_dict"), None)
                hit = _is_sys_modules_expr(arg0) or (
                    isinstance(arg0, ast.Constant) and arg0.value == "sys.modules"
                )
        if hit:
            findings.append(
                {
                    "path": relative,
                    "symbol": _enclosing_symbol(functions, ln),
                    "start_line": ln,
                    "end_line": end_ln,
                    "kind": "sys_modules_patch",
                    "signal": "module_mocking",
                    "action": "use-dependency-seam",
                }
            )
    return findings


def _py_skip_decorator_has_reason(dec: ast.expr) -> bool:
    if not isinstance(dec, ast.Call):
        return False
    reason = dec.args[0] if dec.args else next((kw.value for kw in dec.keywords if kw.arg == "reason"), None)
    return isinstance(reason, ast.Constant) and isinstance(reason.value, str) and bool(reason.value.strip())


def _py_inspect_disabled_test(
    relative: str,
    symbol: str,
    node: ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef,
) -> dict[str, Any] | None:
    """Detect unconditional @unittest.skip / @pytest.mark.skip lacking a non-empty reason."""
    for dec in node.decorator_list:
        target = dec.func if isinstance(dec, ast.Call) else dec
        chain = _py_expr_chain(target)
        if chain in {"unittest.skip", "skip", "pytest.mark.skip", "mark.skip"} and not _py_skip_decorator_has_reason(dec):
            return {
                "path": relative,
                "symbol": symbol,
                "start_line": dec.lineno,
                "end_line": getattr(dec, "end_lineno", dec.lineno) or dec.lineno,
                "kind": "unjustified_skipped_test",
                "signal": "disabled_or_focused_tests",
                "action": "remove-test-filter-or-justify",
            }
    return None


def _py_collect_test_node_guardrails(
    relative: str,
    symbol: str,
    node: ast.FunctionDef | ast.AsyncFunctionDef,
    line_texts: list[str],
    *,
    file_time_mocked: bool,
    buckets: dict[str, list[dict[str, Any]]],
) -> None:
    end_line = node.end_lineno or node.lineno
    issue = _py_inspect_test_fn(relative, symbol, node)
    if issue is not None:
        buckets["cosmetic_tests"].append(issue)
    fn_first_line = min([node.lineno, *(d.lineno for d in node.decorator_list)])
    fn_block_text = "\n".join(line_texts[max(0, fn_first_line - 1) : end_line])
    fn_sleep_mocked = file_time_mocked or bool(PY_SLEEP_MOCK_RE.search(fn_block_text))
    flaky_issue = _py_inspect_test_flaky_timer(relative, symbol, node, sleep_mocked=fn_sleep_mocked)
    if flaky_issue is not None:
        buckets["flaky_timer_tests"].append(flaky_issue)
    type_issue = _py_inspect_test_type_redundant(relative, symbol, node)
    if type_issue is not None:
        buckets["type_redundant_tests"].append(type_issue)
    disabled_issue = _py_inspect_disabled_test(relative, symbol, node)
    if disabled_issue is not None:
        buckets["disabled_or_focused_tests"].append(disabled_issue)
    if _py_has_stacked_patch_decorators(node):
        buckets["module_mocking"].append(
            {
                "path": relative,
                "symbol": symbol,
                "start_line": node.lineno,
                "end_line": end_line,
                "kind": "stacked_patch_decorators",
                "signal": "module_mocking",
                "action": "use-dependency-seam",
            }
        )


def _py_is_type_checking_guard(test: ast.expr) -> bool:
    return (isinstance(test, ast.Name) and test.id == "TYPE_CHECKING") or (
        isinstance(test, ast.Attribute) and test.attr == "TYPE_CHECKING"
    )


def _py_handler_catches_import_error(handler: ast.ExceptHandler) -> bool:
    if handler.type is None:
        return False
    nodes = handler.type.elts if isinstance(handler.type, ast.Tuple) else [handler.type]
    for item in nodes:
        name = _py_expr_chain(item).rsplit(".", 1)[-1]
        if name in PY_IMPORT_ERROR_NAMES:
            return True
    return False


def _py_collect_comment_slop(
    relative: str,
    text: str,
    functions: list[FunctionMetrics],
) -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    try:
        tokens = tokenize.generate_tokens(io.StringIO(text).readline)
        for tok in tokens:
            if tok.type != tokenize.COMMENT:
                continue
            raw = tok.string
            if ELISION_COMMENT_RE.search(raw) or CHAT_ARTIFACT_COMMENT_RE.search(raw):
                ln = tok.start[0]
                findings.append(
                    {
                        "path": relative,
                        "symbol": _enclosing_symbol(functions, ln),
                        "start_line": ln,
                        "end_line": ln,
                        "kind": "elision_or_chat_artifact",
                        "signal": "ai_code_slop",
                        "action": "strip-ai-slop",
                    }
                )
    except (tokenize.TokenError, IndentationError):
        return findings
    return findings


def _py_collect_fn_ai_slop(
    relative: str,
    symbol: str,
    node: ast.FunctionDef | ast.AsyncFunctionDef,
    line_texts: list[str],
) -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = []

    def _emit(s_line: int, e_line: int, kind: str) -> None:
        findings.append(
            {
                "path": relative,
                "symbol": symbol,
                "start_line": s_line,
                "end_line": e_line,
                "kind": kind,
                "signal": "ai_code_slop",
                "action": "strip-ai-slop",
            }
        )

    for default in [*node.args.defaults, *(d for d in node.args.kw_defaults if d is not None)]:
        is_mutable_lit = isinstance(default, (ast.List, ast.Dict, ast.Set))
        is_mutable_call = isinstance(default, ast.Call) and _py_call_chain(default) in PY_MUTABLE_DEFAULT_CALLS
        if is_mutable_lit or is_mutable_call:
            _emit(default.lineno, default.end_lineno or default.lineno, "mutable_default_argument")

    def _walk_body(stmts: list[ast.stmt], *, allow_import: bool = False) -> None:
        for stmt in stmts:
            if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                continue
            if isinstance(stmt, (ast.Import, ast.ImportFrom)):
                if not allow_import:
                    window = "\n".join(line_texts[max(0, stmt.lineno - 3) : stmt.lineno])
                    if not PY_INLINE_IMPORT_RATIONALE_RE.search(window):
                        _emit(stmt.lineno, stmt.end_lineno or stmt.lineno, "unguarded_inline_import")
                continue
            if isinstance(stmt, ast.If):
                if _py_is_type_checking_guard(stmt.test):
                    _walk_body(stmt.orelse, allow_import=allow_import)
                    continue
                _walk_body(stmt.body, allow_import=allow_import)
                _walk_body(stmt.orelse, allow_import=allow_import)
                continue
            if isinstance(stmt, (ast.Try, getattr(ast, "TryStar", ast.Try))):
                catches_import = any(_py_handler_catches_import_error(h) for h in stmt.handlers)
                _walk_body(stmt.body, allow_import=allow_import or catches_import)
                for idx, handler in enumerate(stmt.handlers):
                    is_last = idx == len(stmt.handlers) - 1
                    if is_last and len(handler.body) == 1 and isinstance(handler.body[0], ast.Raise):
                        r_stmt = handler.body[0]
                        is_bare_or_same = r_stmt.cause is None and (
                            r_stmt.exc is None
                            or (
                                handler.name is not None
                                and isinstance(r_stmt.exc, ast.Name)
                                and r_stmt.exc.id == handler.name
                            )
                        )
                        if is_bare_or_same:
                            h_end = r_stmt.end_lineno or r_stmt.lineno
                            h_slice = "\n".join(line_texts[max(0, handler.lineno - 1) : h_end])
                            if not RATIONALE_RE.search(h_slice):
                                _emit(handler.lineno, h_end, "useless_catch_rethrow")
                    _walk_body(
                        handler.body,
                        allow_import=allow_import or _py_handler_catches_import_error(handler),
                    )
                _walk_body(stmt.orelse, allow_import=allow_import)
                _walk_body(stmt.finalbody, allow_import=allow_import)
                continue
            for child_attr in ("body", "orelse", "finalbody"):
                child_stmts = getattr(stmt, child_attr, None)
                if isinstance(child_stmts, list) and child_stmts and isinstance(child_stmts[0], ast.stmt):
                    _walk_body(child_stmts, allow_import=allow_import)
            if hasattr(ast, "Match") and isinstance(stmt, ast.Match):
                for case in stmt.cases:
                    _walk_body(case.body, allow_import=allow_import)

    _walk_body(node.body, allow_import=False)
    return findings


def _py_collect_prod_fn_guardrails(
    relative: str,
    symbol: str,
    node: ast.FunctionDef | ast.AsyncFunctionDef,
    metrics: dict[str, Any],
    *,
    in_class: bool,
    buckets: dict[str, list[dict[str, Any]]],
    line_texts: list[str],
) -> None:
    for fb_start, fb_end, fb_kind in metrics["silent_fallbacks"]:
        entry: dict[str, Any] = {
            "path": relative,
            "symbol": symbol,
            "start_line": fb_start,
            "end_line": fb_end,
            "signal": "silent_fallback",
            "action": "surface-failure",
        }
        if fb_kind != "silent_fallback":
            entry["kind"] = fb_kind
        buckets["silent_fallbacks"].append(entry)
    for tb_start, tb_end, tb_kind in metrics["unsafe_type_bypasses"]:
        buckets["unsafe_type_bypasses"].append(
            {
                "path": relative,
                "symbol": symbol,
                "start_line": tb_start,
                "end_line": tb_end,
                "kind": tb_kind,
                "signal": "unsafe_type_bypass",
                "action": "justify-or-parse",
            }
        )
    for qa_start, qa_end in metrics["quadratic_accumulators"]:
        buckets["quadratic_accumulators"].append(
            {
                "path": relative,
                "symbol": symbol,
                "start_line": qa_start,
                "end_line": qa_end,
                "kind": "loop_accumulator_copy",
                "signal": "quadratic_accumulator",
                "action": "mutate-local-accumulator",
            }
        )
    if not in_class and _py_is_passthrough_fn(node, metrics["cc"]):
        buckets["passthroughs"].append(
            {
                "path": relative,
                "symbol": symbol,
                "name": node.name,
                "start_line": node.lineno,
                "end_line": node.end_lineno or node.lineno,
            }
        )
    buckets["ai_code_slop"].extend(_py_collect_fn_ai_slop(relative, symbol, node, line_texts))


def analyze_python_file(relative: str, text: str) -> FileAnalysis:
    is_test = is_test_path(relative)
    line_texts = text.splitlines()
    try:
        tree = ast.parse(text, filename=relative)
    except SyntaxError:
        return FileAnalysis(relative, "python", is_test, [], [], [], [], [], parse_error=True)

    functions: list[FunctionMetrics] = []
    buckets: dict[str, list[dict[str, Any]]] = {
        "silent_fallbacks": [],
        "cosmetic_tests": [],
        "abstractions": [],
        "passthroughs": [],
        "unsafe_type_bypasses": [],
        "module_mocking": [],
        "quadratic_accumulators": [],
        "flaky_timer_tests": [],
        "type_redundant_tests": [],
        "disabled_or_focused_tests": [],
        "ai_code_slop": [],
    }
    file_time_mocked = is_test and bool(PY_FILE_TIME_MOCK_RE.search(text))

    def visit_block(stmts: list[ast.stmt], prefix: str, *, in_protocol: bool = False, in_class: bool = False) -> None:
        for node in stmts:
            if isinstance(node, ast.ClassDef):
                base_names = {
                    b.id if isinstance(b, ast.Name) else (b.attr if isinstance(b, ast.Attribute) else "")
                    for b in node.bases
                }
                cls_protocol = in_protocol or ("Protocol" in base_names)
                if not is_test and (base_names & PY_ABSTRACTION_BASES):
                    buckets["abstractions"].append(
                        {
                            "path": relative,
                            "symbol": f"{prefix}::{node.name}" if prefix else node.name,
                            "name": node.name,
                            "start_line": node.lineno,
                            "end_line": node.end_lineno or node.lineno,
                            "bases": sorted(base_names - PY_ABSTRACTION_BASES),
                        }
                    )
                elif not is_test and base_names:
                    buckets["abstractions"].append(
                        {
                            "path": relative,
                            "symbol": node.name,
                            "name": node.name,
                            "is_impl_only": True,
                            "bases": sorted(b for b in base_names if b),
                        }
                    )
                next_prefix = f"{prefix}::{node.name}" if prefix else node.name
                if is_test and node.name.startswith("Test"):
                    dis = _py_inspect_disabled_test(relative, next_prefix, node)
                    if dis is not None:
                        buckets["disabled_or_focused_tests"].append(dis)
                visit_block(node.body, next_prefix, in_protocol=cls_protocol, in_class=True)
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                symbol = f"{prefix}::{node.name}" if prefix else node.name
                is_abs = _py_is_abstract_or_overload(node, in_protocol)
                metrics = _py_measure_body(node.body, is_test=is_test, is_abstract_fn=is_abs, line_texts=line_texts)
                end_line = node.end_lineno or node.lineno
                fn_lines = end_line - node.lineno + 1
                functions.append(
                    FunctionMetrics(
                        path=relative,
                        stack="python",
                        symbol=symbol,
                        start_line=node.lineno,
                        end_line=end_line,
                        cc=metrics["cc"],
                        nesting=metrics["max_nesting"],
                        lines=fn_lines,
                        bumps=metrics["bumps"],
                        bool_ops=metrics["max_bool_ops"],
                        stubs=metrics["stubs"],
                        panics=metrics["panics"],
                        tokens=tuple(metrics["tokens"]),
                    )
                )
                if is_test and node.name.startswith("test_"):
                    _py_collect_test_node_guardrails(
                        relative, symbol, node, line_texts, file_time_mocked=file_time_mocked, buckets=buckets
                    )
                if not is_test:
                    _py_collect_prod_fn_guardrails(
                        relative, symbol, node, metrics, in_class=in_class, buckets=buckets, line_texts=line_texts
                    )
                visit_block(node.body, symbol, in_protocol=in_protocol, in_class=False)

    visit_block(tree.body, "")
    buckets["ai_code_slop"].extend(_py_collect_comment_slop(relative, text, functions))
    if not is_test:
        buckets["unsafe_type_bypasses"].extend(_py_collect_type_ignores(relative, text, line_texts, functions))
    else:
        buckets["module_mocking"].extend(_py_collect_sys_modules_mocks(relative, tree, text, functions))
    return FileAnalysis(
        relative,
        "python",
        is_test,
        functions,
        buckets["silent_fallbacks"],
        buckets["cosmetic_tests"],
        buckets["abstractions"],
        buckets["passthroughs"],
        unsafe_type_bypasses=buckets["unsafe_type_bypasses"],
        module_mocking=buckets["module_mocking"],
        quadratic_accumulators=buckets["quadratic_accumulators"],
        flaky_timer_tests=buckets["flaky_timer_tests"],
        type_redundant_tests=buckets["type_redundant_tests"],
        disabled_or_focused_tests=buckets["disabled_or_focused_tests"],
        ai_code_slop=buckets["ai_code_slop"],
    )


# ---------------------------------------------------------------------------
# Brace-language & Shell/PowerShell neutralizer + analyzers
# ---------------------------------------------------------------------------


def _neutralize_brace_text(text: str, *, stack: str) -> tuple[str, dict[int, str]]:
    """Replace comments and string contents with spaces while keeping line breaks."""
    out: list[str] = []
    comments: dict[int, list[str]] = defaultdict(list)
    n = len(text)
    i = 0
    line = 1
    allow_backtick = stack == "typescript"
    is_rust = stack == "rust"

    while i < n:
        ch = text[i]
        nxt = text[i + 1] if i + 1 < n else ""
        if ch == "\n":
            out.append("\n")
            line += 1
            i += 1
            continue
        if ch == "/" and nxt == "/":
            i += 2
            out.extend("  ")
            buf: list[str] = []
            while i < n and text[i] != "\n":
                buf.append(text[i])
                out.append(" ")
                i += 1
            comments[line].append("".join(buf))
            continue
        if ch == "/" and nxt == "*":
            out.extend("  ")
            i += 2
            buf = []
            while i < n:
                if text[i] == "*" and i + 1 < n and text[i + 1] == "/":
                    out.extend("  ")
                    i += 2
                    break
                if text[i] == "\n":
                    comments[line].append("".join(buf))
                    buf = []
                    out.append("\n")
                    line += 1
                else:
                    buf.append(text[i])
                    out.append(" ")
                i += 1
            if buf:
                comments[line].append("".join(buf))
            continue
        if is_rust and ch == "r" and (nxt == '"' or nxt == "#"):
            hashes = 0
            j = i + 1
            while j < n and text[j] == "#":
                hashes += 1
                j += 1
            if j < n and text[j] == '"':
                out.extend(" " * (j - i + 1))
                i = j + 1
                end_seq = '"' + ("#" * hashes)
                while i < n:
                    if text.startswith(end_seq, i):
                        out.extend(" " * len(end_seq))
                        i += len(end_seq)
                        break
                    if text[i] == "\n":
                        out.append("\n")
                        line += 1
                    else:
                        out.append(" ")
                    i += 1
                continue
        if is_rust and ch == "'":
            # Distinguish char literal ('a', '\n', '\'') from lifetime ('a, 'static).
            if nxt == "\\":
                end = i + 2
                while end < n and text[end] not in ("'", "\n"):
                    end += 1
                if end < n and text[end] == "'":
                    out.extend(" " * (end - i + 1))
                    i = end + 1
                    continue
            elif i + 2 < n and text[i + 2] == "'" and nxt != "'":
                out.extend("   ")
                i += 3
                continue
            out.append(ch)
            i += 1
            continue
        if ch in ('"', "'") or (allow_backtick and ch == "`"):
            quote = ch
            out.append(quote)
            i += 1
            while i < n:
                c = text[i]
                if c == "\\":
                    out.append(" ")
                    if i + 1 < n and text[i + 1] == "\n":
                        out.append("\n")
                        line += 1
                    elif i + 1 < n:
                        out.append(" ")
                    i += 2
                    continue
                if c == quote:
                    out.append(quote)
                    i += 1
                    break
                if c == "\n":
                    out.append("\n")
                    line += 1
                    if quote in ('"', "'") and stack != "dart":
                        i += 1
                        break
                else:
                    out.append(" ")
                i += 1
            continue
        out.append(ch)
        i += 1

    return "".join(out), {ln: " ".join(parts) for ln, parts in comments.items()}


def _neutralize_shell_text(text: str, *, stack: str) -> tuple[str, dict[int, str]]:
    out: list[str] = []
    comments: dict[int, list[str]] = defaultdict(list)
    n = len(text)
    i = 0
    line = 1
    is_ps = stack == "powershell"

    while i < n:
        ch = text[i]
        nxt = text[i + 1] if i + 1 < n else ""
        if ch == "\n":
            out.append("\n")
            line += 1
            i += 1
            continue
        if is_ps and ch == "<" and nxt == "#":
            out.extend("  ")
            i += 2
            buf: list[str] = []
            while i < n:
                if text[i] == "#" and i + 1 < n and text[i + 1] == ">":
                    out.extend("  ")
                    i += 2
                    break
                if text[i] == "\n":
                    comments[line].append("".join(buf))
                    buf = []
                    out.append("\n")
                    line += 1
                else:
                    buf.append(text[i])
                    out.append(" ")
                i += 1
            if buf:
                comments[line].append("".join(buf))
            continue
        if ch == "#" and (i == 0 or text[i - 1].isspace() or text[i - 1] == ";"):
            out.append(" ")
            i += 1
            buf = []
            while i < n and text[i] != "\n":
                buf.append(text[i])
                out.append(" ")
                i += 1
            comments[line].append("".join(buf))
            continue
        if ch in ('"', "'"):
            quote = ch
            out.append(quote)
            i += 1
            escape = "`" if is_ps else "\\"
            while i < n:
                c = text[i]
                if c == escape and not (is_ps and quote == "'"):
                    out.append(" ")
                    if i + 1 < n and text[i + 1] == "\n":
                        out.append("\n")
                        line += 1
                    elif i + 1 < n:
                        out.append(" ")
                    i += 2
                    continue
                if c == quote:
                    if is_ps and i + 1 < n and text[i + 1] == quote:
                        out.extend("  ")
                        i += 2
                        continue
                    out.append(quote)
                    i += 1
                    break
                if c == "\n":
                    out.append("\n")
                    line += 1
                else:
                    out.append(" ")
                i += 1
            continue
        out.append(ch)
        i += 1

    return "".join(out), {ln: " ".join(parts) for ln, parts in comments.items()}


def _find_matching_delimiter(code: str, open_idx: int, open_ch: str, close_ch: str) -> int:
    depth = 0
    for idx in range(open_idx, len(code)):
        ch = code[idx]
        if ch == open_ch:
            depth += 1
        elif ch == close_ch:
            depth -= 1
            if depth == 0:
                return idx
    return len(code) - 1


def _find_matching_brace(code: str, open_idx: int) -> int:
    return _find_matching_delimiter(code, open_idx, "{", "}")


def _find_matching_paren(code: str, open_idx: int) -> int:
    return _find_matching_delimiter(code, open_idx, "(", ")")


RUST_FN_HDR_RE = re.compile(r"\bfn\s+([A-Za-z_]\w*)\s*(?:<[^>]*>)?\s*\([^;{}]*\)\s*(?:->\s*[^{;]+)?$")
TS_FN_DECL_RE = re.compile(r"\bfunction\s*\*?\s*([A-Za-z_$][\w$]*)\s*(?:<[^>]*>)?\s*\([^;{}]*\)\s*(?::\s*[^{;]+)?$")
TS_ARROW_DECL_RE = re.compile(
    r"(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*(?::\s*[^=]+)?=\s*(?:async\s*)?(?:\([^;{}]*\)|[A-Za-z_$][\w$]*)\s*(?::\s*[^{;=>]+)?=>\s*$"
)
METHOD_HDR_RE = re.compile(
    r"(?:^|[;\n}])[ \t]*(?:(?:export|public|private|protected|static|async|override|readonly|final|external|factory|get|set)\s+)*"
    r"(?:(?:FutureOr|Future|Stream|[A-Za-z_]\w*)(?:<[^;{}]*>)?\s*\??\s+)?"
    r"([A-Za-z_$][\w$]*)\s*(?:<[^;{}]*>)?\s*\([^;{}]*\)\s*(?:(?::|->)\s*[^{;]+)?(?:async\*?|sync\*)?\s*$"
)
SHELL_FN_HDR_RE = re.compile(
    r"(?:^|[;\n}])[ \t]*(?:(?:function|filter)\s+([A-Za-z_][\w-]*)\s*(?:\([^)]*\))?|([A-Za-z_][\w-]*)\s*\(\s*\))\s*$",
    re.IGNORECASE,
)


def _trim_hdr_start(code: str, idx: int) -> int:
    while idx < len(code) and code[idx] in ";}\r\n \t":
        idx += 1
    return idx


def _match_function_header(code: str, open_idx: int, *, stack: str) -> tuple[str, int] | None:
    start_window = max(0, open_idx - 350)
    snippet = code[start_window:open_idx]
    # Trim to last statement boundary outside balanced parens/angles if needed.
    tail = snippet.rstrip()
    if not tail:
        return None
    if stack == "rust":
        m = RUST_FN_HDR_RE.search(tail)
        if m and m.group(1) not in CONTROL_WORDS:
            return m.group(1), _trim_hdr_start(code, start_window + m.start())
        return None
    if stack in ("shell", "powershell"):
        m = SHELL_FN_HDR_RE.search(tail)
        if m:
            name = m.group(1) or m.group(2)
            if name and name.lower() not in CONTROL_WORDS:
                return name, _trim_hdr_start(code, start_window + m.start())
        return None

    for pattern in (TS_FN_DECL_RE, TS_ARROW_DECL_RE):
        m = pattern.search(tail)
        if m and m.group(1) not in CONTROL_WORDS:
            return m.group(1), _trim_hdr_start(code, start_window + m.start())

    # Check method header (must not follow `=` like an object literal or control word).
    last_line_start = tail.rfind("\n") + 1
    line_prefix = tail[last_line_start:].strip()
    if line_prefix.startswith(tuple(f"{kw} " for kw in CONTROL_WORDS)) or line_prefix in CONTROL_WORDS:
        return None
    if line_prefix.startswith(tuple(f"{kw}(" for kw in CONTROL_WORDS)):
        return None
    m = METHOD_HDR_RE.search(tail)
    if m:
        name = m.group(1)
        if name not in CONTROL_WORDS:
            return name, _trim_hdr_start(code, start_window + m.start())
    return None


def _line_at(line_offsets: list[int], pos: int) -> int:
    return bisect.bisect_right(line_offsets, pos) + 1


def _extract_brace_functions(code: str, line_offsets: list[int], *, stack: str) -> list[dict[str, Any]]:
    spans: list[dict[str, Any]] = []
    i = 0
    n = len(code)
    is_shell_like = stack in ("shell", "powershell")
    while i < n:
        if code[i] == "{":
            if is_shell_like and i > 0 and code[i - 1] == "$":
                i += 1
                continue
            matched = _match_function_header(code, i, stack=stack)
            if matched is not None:
                name, hdr_idx = matched
                close_idx = _find_matching_brace(code, i)
                spans.append(
                    {
                        "name": name,
                        "hdr_idx": hdr_idx,
                        "open_idx": i,
                        "close_idx": close_idx,
                        "start_line": _line_at(line_offsets, hdr_idx),
                        "end_line": _line_at(line_offsets, close_idx),
                    }
                )
        i += 1
    return spans


def _mask_child_spans(body_code: str, body_offset: int, children: list[dict[str, Any]]) -> str:
    if not children:
        return body_code
    chars = list(body_code)
    for child in children:
        rel_start = max(0, child["open_idx"] - body_offset)
        rel_end = min(len(chars), child["close_idx"] - body_offset + 1)
        for idx in range(rel_start, rel_end):
            if chars[idx] != "\n":
                chars[idx] = " "
    return "".join(chars)


BRACE_TOKEN_RE = re.compile(
    r"&&|\|\||\?\?|===|!==|==|!=|<=|>=|\+=|-=|(?<![<>=!])=(?![>=])|\b(?:if|else|for|foreach|while|do|switch|match|case|try|catch|finally|loop|return|throw)\b|[{};()]|-and\b|-or\b",
    re.IGNORECASE,
)


def _count_placeholder_errors(body_code: str, raw_text: str, body_offset: int) -> int:
    return sum(
        1
        for m in PLACEHOLDER_CALL_RE.finditer(body_code)
        if PLACEHOLDER_THROW_RE.match(raw_text, body_offset + m.start())
    )


def _measure_brace_body(
    body_code: str,
    hdr_code: str,
    raw_text: str,
    body_offset: int,
    comments: dict[int, str],
    *,
    stack: str,
    start_line: int,
    end_line: int,
) -> dict[str, Any]:
    tokens_iter = list(BRACE_TOKEN_RE.finditer(body_code))
    struct_tokens: list[str] = []
    brace_stack: list[bool] = []  # True if control block
    paren_depth = 0
    control_depth = 0
    max_nesting = 0
    bumps = 0
    chunk_max_depth = 0
    pending_control = False
    max_bool_ops = 0

    for idx, tok in enumerate(tokens_iter):
        word = tok.group(0)
        low = word.lower()
        if word == "(":
            paren_depth += 1
            continue
        if word == ")":
            paren_depth = max(0, paren_depth - 1)
            continue
        if low in {"if", "else", "for", "foreach", "while", "do", "switch", "match", "try", "catch", "finally", "loop"}:
            struct_tokens.append(low.upper())
            # `else if` does not double-count `else` + `if`
            if low == "else" and idx + 1 < len(tokens_iter) and tokens_iter[idx + 1].group(0).lower() == "if":
                continue
            pending_control = True
            if low in {"if", "while"} and stack != "rust":
                # Measure bool_ops inside (...) condition
                pos = tok.end()
                while pos < len(body_code) and body_code[pos].isspace():
                    pos += 1
                if pos < len(body_code) and body_code[pos] == "(":
                    pdepth = 0
                    end_pos = pos
                    while end_pos < len(body_code):
                        if body_code[end_pos] == "(":
                            pdepth += 1
                        elif body_code[end_pos] == ")":
                            pdepth -= 1
                            if pdepth == 0:
                                break
                        end_pos += 1
                    cond = body_code[pos : end_pos + 1]
                    bcount = len(re.findall(r"&&|\|\||-and\b|-or\b", cond, re.IGNORECASE))
                    max_bool_ops = max(max_bool_ops, bcount)
            elif low in {"if", "while"} and stack == "rust":
                brace_pos = body_code.find("{", tok.end())
                if brace_pos != -1:
                    cond = body_code[tok.end() : brace_pos]
                    bcount = len(re.findall(r"&&|\|\|", cond))
                    max_bool_ops = max(max_bool_ops, bcount)
        elif word == "{":
            is_ctrl = pending_control
            pending_control = False
            brace_stack.append(is_ctrl)
            if is_ctrl:
                control_depth += 1
                max_nesting = max(max_nesting, control_depth)
                chunk_max_depth = max(chunk_max_depth, control_depth)
        elif word == "}":
            if brace_stack:
                was_ctrl = brace_stack.pop()
                if was_ctrl:
                    control_depth = max(0, control_depth - 1)
                if not brace_stack:
                    if chunk_max_depth >= 2:
                        bumps += 1
                    chunk_max_depth = 0
        elif word == ";":
            if paren_depth == 0:
                pending_control = False
                if not brace_stack:
                    if chunk_max_depth >= 2:
                        bumps += 1
                    chunk_max_depth = 0
        elif word in {"&&", "||", "??", "return", "throw", "===", "!==", "==", "!=", "<=", ">=", "+=", "-=", "="} or low in {"-and", "-or", "case"}:
            struct_tokens.append(low.upper())

    if chunk_max_depth >= 2:
        bumps += 1

    if stack in ("shell", "powershell"):
        cc = 1 + len(re.findall(r"\b(?:if|elseif|for|foreach|while|switch|catch|case)\b|&&|\|\||-and\b|-or\b", body_code, re.IGNORECASE))
    else:
        cc = 1 + len(re.findall(r"\b(?:if|for|while|case|catch)\b|&&|\|\||\?\?|(?<![?.])\?(?![.?])", body_code))
        if stack == "rust":
            # Count match arms `=>` minus default `_ =>`
            arms = len(re.findall(r"=>", body_code))
            defaults = len(re.findall(r"\b_\s*=>", body_code))
            cc += max(0, arms - defaults)

    stubs = 0
    panics = 0
    fn_comments = "\n".join(comments.get(ln, "") for ln in range(start_line, end_line + 1))

    if stack == "rust":
        stubs += len(re.findall(r"\b(?:todo|unimplemented|dbg)!\s*[(\[{]", body_code))
        panics += len(re.findall(r"\.(?:unwrap|expect)\s*\(", body_code))
        panics += len(re.findall(r"\bpanic!\s*[(\[{]", body_code))
        for m in re.finditer(r"\bunsafe\s*\{", body_code):
            rel_line = start_line + body_code.count("\n", 0, m.start())
            around = " ".join(comments.get(k, "") for k in (rel_line - 1, rel_line))
            if "safety" not in around.lower():
                panics += 1
    elif stack == "typescript":
        stubs += len(re.findall(r"\bdebugger\b", body_code))
        stubs += _count_placeholder_errors(body_code, raw_text, body_offset)
        panics += len(re.findall(r"(?<=[A-Za-z0-9_)\]])!(?!=)", body_code))
        panics += len(re.findall(r"\bas\s+any\b", body_code))
        panics += len(re.findall(r"@ts-ignore\b", fn_comments))
        panics += len(re.findall(r"\bassert\.fail\s*\(", body_code))
        panics += len(re.findall(r"\bcatch\s*(?:\([^)]*\))?\s*\{\s*\}", body_code))
    elif stack == "dart":
        stubs += len(re.findall(r"\bUnimplementedError\b|\bdebugger\s*\(", body_code))
        stubs += _count_placeholder_errors(body_code, raw_text, body_offset)
        panics += len(re.findall(r"(?<=[A-Za-z0-9_)\]])!(?!=)", body_code))
        panics += len(re.findall(r"\bdynamic\b", hdr_code)) + len(re.findall(r"\bdynamic\b", body_code))
        panics += len(re.findall(r"\bcatch\s*\([^)]*\)\s*\{\s*\}", body_code))
    elif stack in ("shell", "powershell"):
        stubs += sum(
            1
            for m in PS_THROW_CALL_RE.finditer(body_code)
            if PS_PLACEHOLDER_THROW_RE.match(raw_text, body_offset + m.start())
        )
        for m in re.finditer(r"-ErrorAction\s+SilentlyContinue\b|\bcatch\s*\{\s*\}", body_code, re.IGNORECASE):
            rel_line = start_line + body_code.count("\n", 0, m.start())
            around = " ".join(comments.get(k, "") for k in (rel_line - 1, rel_line))
            if not RATIONALE_RE.search(around):
                panics += 1

    return {
        "cc": cc,
        "nesting": max_nesting,
        "bumps": bumps,
        "bool_ops": max_bool_ops,
        "stubs": stubs,
        "panics": panics,
        "tokens": tuple(struct_tokens),
    }


CATCH_EMPTY_OR_CONST_RE = re.compile(
    r"\bcatch\s*(?:\([^)]*\))?\s*\{\s*"
    r"(?:return\s*(?:null|undefined|false|true|0|\"\"|''|\[\s*\]|\{\s*\}|\$null|@\(\)|@\{\})?\s*;?\s*)?\}",
    re.IGNORECASE,
)
BRACE_TEST_BLOCK_RE = re.compile(
    r"(?:#\[(?:tokio::)?test(?:\([^)]*\))?\]\s*(?:async\s+)?fn\s+([A-Za-z_]\w*)\s*\([^)]*\)\s*\{|"
    r"\b(?:it|test|testWidgets)\s*\(\s*['\"`][^'\"]*['\"`]\s*,\s*(?:async\s*)?(?:\([^)]*\)|[A-Za-z_]\w*)(?:\s*async)?\s*(?:=>)?\s*\{|"
    r"\bIt\s+['\"][^'\"]*['\"]\s*\{)",
)
REAL_ASSERT_RE = re.compile(
    r"\b(?:expect\s*\(|assert\w*\s*\(|assert_eq!\s*\(|assert_ne!\s*\(|assert!\s*\()|\bShould\s+-",
)
TAUTOLOGICAL_ASSERT_RE = re.compile(
    r"\bexpect\s*\(\s*(true|false|1|0)\s*\)\s*\.\s*to(?:Be|Equal|StrictEqual)\s*\(\s*\1\s*\)|"
    r"\bassert!\s*\(\s*true\s*\)|"
    r"\bassert_eq!\s*\(\s*(true|false|\d+)\s*,\s*\1\s*\)|"
    r"\bassert\s*\(\s*true\s*\)",
    re.IGNORECASE,
)
MOCK_CALL_RE = re.compile(
    r"\b(?:vi\.fn|jest\.fn|vi\.spyOn|jest\.spyOn|when|Mock\w*|toHaveBeenCalled\w*|verify|Should\s+-Invoke)\b",
)
MOCK_ASSERT_RE = re.compile(r"\b(?:toHaveBeenCalled\w*|verify|Should\s+-Invoke)\b")
TS_TYPE_ONLY_EXPECT_RE = re.compile(
    r"\bexpect\s*\(\s*typeof\b(?:[^()]+|\([^()]*\))*\)\s*\.\s*to(?:Be|Equal|StrictEqual)\s*\(|"
    r"\bexpect\s*\((?:[^()]+|\([^()]*\))*\)\s*\.\s*toBeTypeOf\s*\(|"
    r"\bexpect\s*\((?:[^()]+|\([^()]*\))*\)\s*\.\s*toBeDefined\s*\(\s*\)"
)
DART_TYPE_ONLY_EXPECT_RE = re.compile(
    r"\bexpect\s*\([^,]+,\s*(?:isA\s*<[^>]+>\s*\(\s*\)|isNotNull)\s*\)"
)


def _detect_brace_unsafe_type_bypasses(
    relative: str,
    symbol: str,
    masked_body: str,
    body_offset: int,
    line_offsets: list[int],
    comments: dict[int, str],
    *,
    stack: str,
) -> list[dict[str, Any]]:
    """Detect chained casts, widen-then-assert, and unjustified non-const type assertions."""
    if not re.search(r"\bas\b", masked_body):
        return []
    findings: list[dict[str, Any]] = []
    flagged_lines: set[int] = set()
    chained_re = TS_CHAINED_ASSERT_RE if stack == "typescript" else DART_CHAINED_ASSERT_RE
    widen_re = TS_WIDEN_DECL_RE if stack == "typescript" else DART_WIDEN_DECL_RE
    single_re = TS_SINGLE_ASSERT_RE if stack == "typescript" else DART_SINGLE_ASSERT_RE

    def _comment_around(ln: int) -> str:
        return f"{comments.get(ln - 1, '')} {comments.get(ln, '')}"

    def _record(s_line: int, e_line: int, kind: str) -> None:
        flagged_lines.update(range(s_line, e_line + 1))
        findings.append(
            {
                "path": relative,
                "symbol": symbol,
                "start_line": s_line,
                "end_line": e_line,
                "kind": kind,
                "signal": "unsafe_type_bypass",
                "action": "justify-or-parse",
            }
        )

    for m in chained_re.finditer(masked_body):
        s_line = _line_at(line_offsets, body_offset + m.start())
        e_line = _line_at(line_offsets, body_offset + m.end())
        if s_line in flagged_lines or STRICT_SAFETY_RE.search(_comment_around(s_line)):
            continue
        _record(s_line, e_line, "chained_type_assertion")

    for m in widen_re.finditer(masked_body):
        var_name = m.group(1)
        narrow_re = re.compile(
            rf"\b{re.escape(var_name)}\s+as\s+(?!const\b|unknown\b|any\b|dynamic\b|Object\b)[A-Za-z_$]"
        )
        m2 = narrow_re.search(masked_body, m.end())
        if m2 is None:
            continue
        s_line = _line_at(line_offsets, body_offset + m2.start())
        e_line = _line_at(line_offsets, body_offset + m2.end())
        if s_line in flagged_lines or STRICT_SAFETY_RE.search(_comment_around(s_line)):
            continue
        _record(s_line, e_line, "widen_then_assert")

    for m in single_re.finditer(masked_body):
        s_line = _line_at(line_offsets, body_offset + m.start())
        e_line = _line_at(line_offsets, body_offset + m.end())
        if s_line in flagged_lines or TYPE_JUSTIFICATION_RE.search(_comment_around(s_line)):
            continue
        _record(s_line, e_line, "unjustified_type_assertion")

    return findings


def _detect_brace_quadratic_accumulators(
    relative: str,
    code: str,
    line_offsets: list[int],
    functions: list[FunctionMetrics],
    *,
    stack: str,
) -> list[dict[str, Any]]:
    """Detect O(n^2) accumulator spreads/copies inside JS/TS reduce and Dart fold callbacks."""
    findings: list[dict[str, Any]] = []
    if stack == "typescript":
        if ".reduce" not in code:
            return findings
        for m in TS_REDUCE_RE.finditer(code):
            acc = m.group(1)
            open_paren = code.find("(", m.start())
            if open_paren == -1:
                continue
            close_paren = _find_matching_paren(code, open_paren)
            cb_body = code[m.end() : close_paren]
            acc_re = re.compile(
                rf"\.\.\.\s*{re.escape(acc)}\b|"
                rf"\bObject\.assign\s*\(\s*\{{\s*\}}\s*,\s*{re.escape(acc)}\b|"
                rf"\b{re.escape(acc)}\s*\.\s*(?:concat|slice)\s*\("
            )
            if acc_re.search(cb_body):
                s_line = _line_at(line_offsets, m.start())
                e_line = _line_at(line_offsets, close_paren)
                findings.append(
                    {
                        "path": relative,
                        "symbol": _enclosing_symbol(functions, s_line),
                        "start_line": s_line,
                        "end_line": e_line,
                        "kind": "reduce_accumulator_copy",
                        "signal": "quadratic_accumulator",
                        "action": "mutate-local-accumulator",
                    }
                )
        return findings

    if stack != "dart" or ".fold" not in code:
        return findings

    for m in DART_FOLD_RE.finditer(code):
        open_paren = code.find("(", m.start())
        if open_paren == -1:
            continue
        close_paren = _find_matching_paren(code, open_paren)
        args = code[open_paren + 1 : close_paren]
        depth = 0
        comma = -1
        for idx, ch in enumerate(args):
            if ch in "([{":
                depth += 1
            elif ch in ")]}":
                depth = max(0, depth - 1)
            elif ch == "," and depth == 0:
                comma = idx
                break
        if comma == -1:
            continue
        cb_part = args[comma + 1 :]
        pos = 0
        acc = ""
        cb_body = ""
        while True:
            p_open = cb_part.find("(", pos)
            if p_open == -1:
                break
            p_close = _find_matching_paren(cb_part, p_open)
            if not re.match(r"\s*(?:async\s*)?(?:=>|\{)", cb_part[p_close + 1 :]):
                pos = p_close + 1
                continue
            param_str = cb_part[p_open + 1 : p_close]
            p_depth = 0
            p_comma = -1
            for idx, ch in enumerate(param_str):
                if ch in "([{<":
                    p_depth += 1
                elif ch in ")]}>":
                    p_depth = max(0, p_depth - 1)
                elif ch == "," and p_depth == 0:
                    p_comma = idx
                    break
            if p_comma != -1:
                m_acc = re.search(r"([A-Za-z_]\w*)$", param_str[:p_comma].strip())
                if m_acc:
                    acc = m_acc.group(1)
                    cb_body = cb_part[p_close + 1 :]
            break
        if acc and re.search(rf"\.\.\.\s*{re.escape(acc)}\b", cb_body):
            s_line = _line_at(line_offsets, m.start())
            e_line = _line_at(line_offsets, close_paren)
            findings.append(
                {
                    "path": relative,
                    "symbol": _enclosing_symbol(functions, s_line),
                    "start_line": s_line,
                    "end_line": e_line,
                    "kind": "fold_accumulator_copy",
                    "signal": "quadratic_accumulator",
                    "action": "mutate-local-accumulator",
                }
            )
    return findings


def _is_brace_log_and_swallow_body(body: str, *, stack: str) -> bool:
    call_re = re.compile(r"^\s*console\.(?:log|debug)\s*\(") if stack == "typescript" else re.compile(r"^\s*(?:debug)?print\s*\(")
    pos = 0
    calls = 0
    while pos < len(body):
        m = call_re.match(body, pos)
        if m is None:
            break
        close_p = _find_matching_paren(body, m.end() - 1)
        pos = close_p + 1
        while pos < len(body) and body[pos] in " \t\r\n;":
            pos += 1
        calls += 1
    return calls > 0 and bool(BRACE_LOG_ONLY_TAIL_RE.match(body[pos:]))


def _detect_brace_silent_fallbacks(
    relative: str,
    code: str,
    line_offsets: list[int],
    comments: dict[int, str],
    functions: list[FunctionMetrics],
    *,
    stack: str,
) -> list[dict[str, Any]]:
    """Detect empty/constant catch fallbacks plus console.log/print log-and-swallow catches."""
    findings: list[dict[str, Any]] = []
    for m in CATCH_EMPTY_OR_CONST_RE.finditer(code):
        s_line = _line_at(line_offsets, m.start())
        e_line = _line_at(line_offsets, m.end())
        around = " ".join(comments.get(ln, "") for ln in range(max(1, s_line - 1), e_line + 1))
        if not RATIONALE_RE.search(around):
            findings.append(
                {
                    "path": relative,
                    "symbol": _enclosing_symbol(functions, s_line),
                    "start_line": s_line,
                    "end_line": e_line,
                    "signal": "silent_fallback",
                    "action": "surface-failure",
                }
            )
    if stack not in ("typescript", "dart"):
        return findings
    for m in CATCH_HEADER_RE.finditer(code):
        open_idx = m.end() - 1
        close_idx = _find_matching_brace(code, open_idx)
        if not _is_brace_log_and_swallow_body(code[open_idx + 1 : close_idx], stack=stack):
            continue
        s_line = _line_at(line_offsets, m.start())
        e_line = _line_at(line_offsets, close_idx)
        around = " ".join(comments.get(ln, "") for ln in range(max(1, s_line - 1), e_line + 1))
        if not RATIONALE_RE.search(around):
            findings.append(
                {
                    "path": relative,
                    "symbol": _enclosing_symbol(functions, s_line),
                    "start_line": s_line,
                    "end_line": e_line,
                    "kind": "log_and_swallow",
                    "signal": "silent_fallback",
                    "action": "surface-failure",
                }
            )
    return findings


def _detect_ts_comment_and_any_bypasses(
    relative: str,
    code: str,
    line_offsets: list[int],
    comments: dict[int, str],
    functions: list[FunctionMetrics],
    existing_lines: set[int],
) -> list[dict[str, Any]]:
    """Detect unjustified @ts-expect-error comments and explicit `: any` annotations."""
    findings: list[dict[str, Any]] = []
    for ln, ctext in sorted(comments.items()):
        m = TS_EXPECT_ERROR_RE.search(ctext)
        if m is None:
            continue
        around = f"{comments.get(ln - 1, '')} {ctext}"
        if not TS_UPSTREAM_ISSUE_RE.search(around):
            existing_lines.add(ln)
            findings.append(
                {
                    "path": relative,
                    "symbol": _enclosing_symbol(functions, ln),
                    "start_line": ln,
                    "end_line": ln,
                    "kind": "unjustified_ts_expect_error",
                    "signal": "unsafe_type_bypass",
                    "action": "justify-or-parse",
                }
            )
    for m in TS_EXPLICIT_ANY_RE.finditer(code):
        s_line = _line_at(line_offsets, m.start())
        around = f"{comments.get(s_line - 1, '')} {comments.get(s_line, '')}"
        if s_line in existing_lines or TYPE_JUSTIFICATION_RE.search(around):
            continue
        existing_lines.add(s_line)
        findings.append(
            {
                "path": relative,
                "symbol": _enclosing_symbol(functions, s_line),
                "start_line": s_line,
                "end_line": s_line,
                "kind": "explicit_any_annotation",
                "signal": "unsafe_type_bypass",
                "action": "justify-or-parse",
            }
        )
    return findings


def _detect_brace_disabled_or_focused_tests(
    relative: str,
    code: str,
    line_offsets: list[int],
    comments: dict[int, str],
    functions: list[FunctionMetrics],
    *,
    stack: str,
) -> list[dict[str, Any]]:
    """Detect committed .only focus filters or unjustified skipped/ignored unit tests."""
    pattern_specs_by_stack: dict[str, tuple[tuple[re.Pattern[str], str, bool], ...]] = {
        "typescript": ((TS_FOCUS_TEST_RE, "focused_test_only", False), (TS_SKIP_TEST_RE, "unjustified_skipped_test", True)),
        "dart": ((DART_SKIP_TEST_RE, "unjustified_skipped_test", True),),
        "rust": ((RUST_IGNORE_TEST_RE, "unjustified_skipped_test", True),),
    }
    specs = pattern_specs_by_stack.get(stack, ())
    if not specs:
        return []
    findings: list[dict[str, Any]] = []
    for pat, kind, allow_rationale in specs:
        for m in pat.finditer(code):
            s_line = _line_at(line_offsets, m.start())
            around = f"{comments.get(s_line - 1, '')} {comments.get(s_line, '')}"
            if allow_rationale and (RATIONALE_RE.search(around) or TS_UPSTREAM_ISSUE_RE.search(around)):
                continue
            findings.append(
                {
                    "path": relative,
                    "symbol": _enclosing_symbol(functions, s_line),
                    "start_line": s_line,
                    "end_line": s_line,
                    "kind": kind,
                    "signal": "disabled_or_focused_tests",
                    "action": "remove-test-filter-or-justify",
                }
            )
    return findings


def _detect_brace_ai_code_slop(
    relative: str,
    raw_text: str,
    code: str,
    line_offsets: list[int],
    comments: dict[int, str],
    functions: list[FunctionMetrics],
    *,
    stack: str,
    is_test: bool,
) -> list[dict[str, Any]]:
    """Detect deterministic AI code slop patterns in brace and shell files."""
    findings: list[dict[str, Any]] = []

    def _comment_around(s_line: int, e_line: int) -> str:
        return " ".join(comments.get(ln, "") for ln in range(max(1, s_line - 1), e_line + 1))

    for ln, c_text in sorted(comments.items()):
        for part in c_text.splitlines() or [c_text]:
            stripped = part.strip()
            if ELISION_COMMENT_RE.search(stripped) or CHAT_ARTIFACT_COMMENT_RE.search(stripped):
                findings.append(
                    {
                        "path": relative,
                        "symbol": _enclosing_symbol(functions, ln),
                        "start_line": ln,
                        "end_line": ln,
                        "kind": "elision_or_chat_artifact",
                        "signal": "ai_code_slop",
                        "action": "strip-ai-slop",
                    }
                )
                break

    if is_test:
        return findings

    if stack in ("typescript", "dart"):
        for m in BRACE_USELESS_RETHROW_RE.finditer(code):
            s_line = _line_at(line_offsets, m.start())
            e_line = _line_at(line_offsets, m.end())
            if stack == "dart":
                before = code[max(0, m.start() - 60) : m.start()]
                after = code[m.end() : m.end() + 40]
                if re.search(r"\bon\s+[A-Za-z_]\w*\s+$", before) and re.match(r"\s*(?:on\s+|catch\s*\()", after):
                    continue
            if RATIONALE_RE.search(_comment_around(s_line, e_line)):
                continue
            findings.append(
                {
                    "path": relative,
                    "symbol": _enclosing_symbol(functions, s_line),
                    "start_line": s_line,
                    "end_line": e_line,
                    "kind": "useless_catch_rethrow",
                    "signal": "ai_code_slop",
                    "action": "strip-ai-slop",
                }
            )

    if stack == "typescript":
        for m in TS_COND_EMPTY_SPREAD_RE.finditer(code):
            s_line = _line_at(line_offsets, m.start())
            e_line = _line_at(line_offsets, m.end())
            if RATIONALE_RE.search(_comment_around(s_line, e_line)):
                continue
            findings.append(
                {
                    "path": relative,
                    "symbol": _enclosing_symbol(functions, s_line),
                    "start_line": s_line,
                    "end_line": e_line,
                    "kind": "conditional_empty_object_spread",
                    "signal": "ai_code_slop",
                    "action": "strip-ai-slop",
                }
            )
        for m in TS_REDUNDANT_BOOL_RE.finditer(code):
            s_line = _line_at(line_offsets, m.start())
            e_line = _line_at(line_offsets, m.end())
            if RATIONALE_RE.search(_comment_around(s_line, e_line)):
                continue
            findings.append(
                {
                    "path": relative,
                    "symbol": _enclosing_symbol(functions, s_line),
                    "start_line": s_line,
                    "end_line": e_line,
                    "kind": "redundant_boolean_expression",
                    "signal": "ai_code_slop",
                    "action": "strip-ai-slop",
                }
            )
        if Path(relative).name.lower() in TS_BARREL_FILENAMES and not any(
            BARREL_ALLOW_RE.search(c) for c in comments.values()
        ):
            code_lines = code.splitlines()
            for m in TS_WILDCARD_BARREL_RE.finditer(raw_text):
                ln = raw_text.count("\n", 0, m.start()) + 1
                code_line = code_lines[ln - 1] if 0 < ln <= len(code_lines) else ""
                if "export" in code_line and "from" in code_line:
                    findings.append(
                        {
                            "path": relative,
                            "symbol": "<module>",
                            "start_line": ln,
                            "end_line": ln,
                            "kind": "wildcard_barrel_reexport",
                            "signal": "ai_code_slop",
                            "action": "remove-wildcard-barrel",
                        }
                    )

    if stack == "dart":
        for m in DART_STATE_CLASS_RE.finditer(code):
            cls_name = m.group(1)
            open_brace = code.find("{", m.start())
            if open_brace == -1:
                continue
            close_brace = _find_matching_brace(code, open_brace)
            cls_body = code[open_brace + 1 : close_brace]
            alloc = DART_CONTROLLER_ALLOC_RE.search(cls_body)
            if alloc is None:
                continue
            if re.search(r"\.dispose\s*\(|\bdispose(?:Controller|Controllers|Focus|Resources)\s*\(", cls_body):
                continue
            alloc_line = _line_at(line_offsets, open_brace + 1 + alloc.start())
            if RATIONALE_RE.search(_comment_around(alloc_line, alloc_line)):
                continue
            findings.append(
                {
                    "path": relative,
                    "symbol": cls_name,
                    "start_line": alloc_line,
                    "end_line": alloc_line,
                    "kind": "undisposed_flutter_controller",
                    "signal": "ai_code_slop",
                    "action": "dispose-controller",
                }
            )

    return findings


def analyze_brace_or_shell_file(relative: str, text: str, *, stack: str) -> FileAnalysis:
    is_test = is_test_path(relative)
    is_ts_typed = stack == "typescript" and Path(relative).suffix.lower() in TS_TYPE_SUFFIXES
    if stack in ("shell", "powershell"):
        code, comments = _neutralize_shell_text(text, stack=stack)
    else:
        code, comments = _neutralize_brace_text(text, stack=stack)

    line_offsets = [idx for idx, ch in enumerate(code) if ch == "\n"]
    spans = _extract_brace_functions(code, line_offsets, stack=stack)
    functions: list[FunctionMetrics] = []
    unsafe_type_bypasses: list[dict[str, Any]] = []
    module_mocking: list[dict[str, Any]] = []
    quadratic_accumulators: list[dict[str, Any]] = []
    flaky_timer_tests: list[dict[str, Any]] = []
    type_redundant_tests: list[dict[str, Any]] = []
    file_time_mocked = is_test and bool(PY_FILE_TIME_MOCK_RE.search(text))

    for idx, span in enumerate(spans):
        children = [
            other
            for j, other in enumerate(spans)
            if j != idx and other["open_idx"] > span["open_idx"] and other["close_idx"] < span["close_idx"]
        ]
        # Keep only direct children to avoid redundant work.
        raw_body = code[span["open_idx"] + 1 : span["close_idx"]]
        hdr_code = code[span["hdr_idx"] : span["open_idx"]]
        masked_body = _mask_child_spans(raw_body, span["open_idx"] + 1, children)
        metrics = _measure_brace_body(
            masked_body,
            hdr_code,
            text,
            span["open_idx"] + 1,
            comments,
            stack=stack,
            start_line=span["start_line"],
            end_line=span["end_line"],
        )
        parent = next(
            (
                other
                for other in reversed(spans[:idx])
                if other["open_idx"] < span["open_idx"] and other["close_idx"] > span["close_idx"]
            ),
            None,
        )
        symbol = f"{parent['name']}::{span['name']}" if parent else span["name"]
        functions.append(
            FunctionMetrics(
                path=relative,
                stack=stack,
                symbol=symbol,
                start_line=span["start_line"],
                end_line=span["end_line"],
                cc=metrics["cc"],
                nesting=metrics["nesting"],
                lines=span["end_line"] - span["start_line"] + 1,
                bumps=metrics["bumps"],
                bool_ops=metrics["bool_ops"],
                stubs=metrics["stubs"],
                panics=metrics["panics"],
                tokens=metrics["tokens"],
            )
        )
        if not is_test and (is_ts_typed or stack == "dart"):
            unsafe_type_bypasses.extend(
                _detect_brace_unsafe_type_bypasses(
                    relative,
                    symbol,
                    masked_body,
                    span["open_idx"] + 1,
                    line_offsets,
                    comments,
                    stack=stack,
                )
            )

    silent_fallbacks: list[dict[str, Any]] = []
    cosmetic_tests: list[dict[str, Any]] = []
    abstractions: list[dict[str, Any]] = []
    flaky_timer_tests: list[dict[str, Any]] = []
    type_redundant_tests: list[dict[str, Any]] = []
    disabled_or_focused_tests: list[dict[str, Any]] = []

    if is_test:
        file_uses_fake_timers = (
            (stack == "typescript" and bool(TS_FAKE_TIMERS_RE.search(code)))
            or (stack == "dart" and bool(DART_FAKE_ASYNC_RE.search(code)))
            or (stack == "rust" and bool(RUST_PAUSED_TIME_RE.search(code)))
        )
        timer_re_by_stack = {
            "typescript": TS_REAL_TIMER_RE,
            "dart": DART_REAL_TIMER_RE,
            "rust": RUST_REAL_TIMER_RE,
            "powershell": PS_REAL_TIMER_RE,
        }
        timer_re = timer_re_by_stack.get(stack)
        for m in BRACE_TEST_BLOCK_RE.finditer(code):
            open_idx = code.find("{", m.start())
            if open_idx == -1:
                continue
            close_idx = _find_matching_brace(code, open_idx)
            s_line = _line_at(line_offsets, m.start())
            e_line = _line_at(line_offsets, close_idx)
            block_raw = text[open_idx : close_idx + 1]
            block_code = code[open_idx : close_idx + 1]
            sym = m.group(1) or f"test@{s_line}"
            taut = len(TAUTOLOGICAL_ASSERT_RE.findall(block_raw))
            real_a = len(REAL_ASSERT_RE.findall(block_raw))
            m_calls = len(MOCK_CALL_RE.findall(block_raw))
            m_asserts = len(MOCK_ASSERT_RE.findall(block_raw))
            non_mock_a = max(0, real_a - m_asserts)
            kind = None
            if taut > 0:
                kind = "tautological_assertion"
            elif real_a == 0:
                kind = "assertionless_test"
            elif m_calls >= 3 and non_mock_a == 0:
                kind = "over_mocked_test"
            if kind is not None:
                cosmetic_tests.append(
                    {
                        "path": relative,
                        "symbol": sym,
                        "start_line": s_line,
                        "end_line": e_line,
                        "kind": kind,
                        "action": "strengthen-test",
                    }
                )
            elif real_a > 0 and m_asserts == 0:
                type_only = 0
                if is_ts_typed:
                    type_only = len(TS_TYPE_ONLY_EXPECT_RE.findall(block_code))
                elif stack == "dart":
                    type_only = len(DART_TYPE_ONLY_EXPECT_RE.findall(block_code))
                if type_only > 0 and type_only == real_a:
                    type_redundant_tests.append(
                        {
                            "path": relative,
                            "symbol": sym,
                            "start_line": s_line,
                            "end_line": e_line,
                            "kind": "type_only_assertion",
                            "signal": "type_redundant_tests",
                            "action": "prune-or-strengthen-test",
                            "advisory": True,
                        }
                    )
            if not file_uses_fake_timers and timer_re is not None and timer_re.search(block_code):
                flaky_timer_tests.append(
                    {
                        "path": relative,
                        "symbol": sym,
                        "start_line": s_line,
                        "end_line": e_line,
                        "kind": "wall_clock_sleep_test",
                        "signal": "flaky_timer_tests",
                        "action": "stabilize-or-prune-test",
                    }
                )
        if stack == "typescript" and "mock" in code:
            for m in TS_MODULE_MOCK_RE.finditer(code):
                s_line = _line_at(line_offsets, m.start())
                module_mocking.append(
                    {
                        "path": relative,
                        "symbol": _enclosing_symbol(functions, s_line),
                        "start_line": s_line,
                        "end_line": s_line,
                        "kind": "whole_module_mock",
                        "signal": "module_mocking",
                        "action": "use-dependency-seam",
                    }
                )
        disabled_or_focused_tests.extend(
            _detect_brace_disabled_or_focused_tests(relative, code, line_offsets, comments, functions, stack=stack)
        )
    else:
        silent_fallbacks = _detect_brace_silent_fallbacks(relative, code, line_offsets, comments, functions, stack=stack)
        if is_ts_typed:
            existing_utb_lines = {item["start_line"] for item in unsafe_type_bypasses}
            unsafe_type_bypasses.extend(
                _detect_ts_comment_and_any_bypasses(relative, code, line_offsets, comments, functions, existing_utb_lines)
            )
        if stack in ("typescript", "dart"):
            quadratic_accumulators = _detect_brace_quadratic_accumulators(
                relative,
                code,
                line_offsets,
                functions,
                stack=stack,
            )
        if stack in ("typescript", "dart", "rust"):
            for m in re.finditer(r"\b(?:interface|abstract\s+class|trait)\s+([A-Za-z_]\w*)", code):
                s_line = _line_at(line_offsets, m.start())
                abstractions.append(
                    {
                        "path": relative,
                        "symbol": m.group(1),
                        "name": m.group(1),
                        "start_line": s_line,
                        "end_line": s_line,
                    }
                )

    ai_code_slop = _detect_brace_ai_code_slop(
        relative,
        text,
        code,
        line_offsets,
        comments,
        functions,
        stack=stack,
        is_test=is_test,
    )

    return FileAnalysis(
        relative,
        stack,
        is_test,
        functions,
        silent_fallbacks,
        cosmetic_tests,
        abstractions,
        [],
        unsafe_type_bypasses=unsafe_type_bypasses,
        module_mocking=module_mocking,
        quadratic_accumulators=quadratic_accumulators,
        flaky_timer_tests=flaky_timer_tests,
        type_redundant_tests=type_redundant_tests,
        disabled_or_focused_tests=disabled_or_focused_tests,
        ai_code_slop=ai_code_slop,
    )


def analyze_file_text(relative: str, text: str) -> FileAnalysis | None:
    suffix = Path(relative).suffix.lower()
    stack = EXTENSION_TO_STACK.get(suffix)
    if stack is None:
        return None
    if stack == "python":
        return analyze_python_file(relative, text)
    return analyze_brace_or_shell_file(relative, text, stack=stack)


# ---------------------------------------------------------------------------
# LCOV & CRAP scoring
# ---------------------------------------------------------------------------


def parse_lcov(lcov_path: Path, root: Path) -> dict[str, dict[int, int]]:
    resolved_root = root.resolve()
    coverage: dict[str, dict[int, int]] = defaultdict(dict)
    current_rel: str | None = None
    for raw_line in lcov_path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw_line.strip()
        if line.startswith("SF:"):
            sf = line[3:].strip().replace("\\", "/")
            sf_path = Path(sf)
            if sf_path.is_absolute():
                try:
                    current_rel = sf_path.resolve().relative_to(resolved_root).as_posix()
                except ValueError:
                    current_rel = None
            else:
                current_rel = sf.lstrip("./")
        elif line.startswith("DA:") and current_rel is not None:
            parts = line[3:].split(",")
            if len(parts) >= 2:
                try:
                    ln = int(parts[0])
                    hits = int(parts[1])
                    coverage[current_rel][ln] = hits
                except ValueError:
                    continue
        elif line == "end_of_record":
            current_rel = None
    return dict(coverage)


def apply_crap_scores(functions: list[FunctionMetrics], lcov_data: dict[str, dict[int, int]] | None) -> None:
    if lcov_data is None:
        return
    for fn in functions:
        file_lines = lcov_data.get(fn.path)
        if not file_lines:
            cov = 0.0
        else:
            hits = [hits for ln, hits in file_lines.items() if fn.start_line <= ln <= fn.end_line]
            cov = (100.0 * sum(1 for h in hits if h > 0) / len(hits)) if hits else 0.0
        fn.coverage = round(cov, 1)
        fn.crap = round((fn.cc ** 2) * ((1.0 - cov / 100.0) ** 3) + fn.cc, 1)


# ---------------------------------------------------------------------------
# Structural duplicate clustering (Jaccard cliques, N copies = 1 group)
# ---------------------------------------------------------------------------


def _shingles(tokens: tuple[str, ...]) -> set[tuple[str, str, str]]:
    if len(tokens) < 3:
        return set()
    return {(tokens[i], tokens[i + 1], tokens[i + 2]) for i in range(len(tokens) - 2)}


def cluster_duplicates(
    functions: list[FunctionMetrics],
    *,
    dup_threshold: float = DEFAULT_DUP_THRESHOLD,
    min_tokens: int = MIN_DUPLICATE_TOKENS,
) -> list[dict[str, Any]]:
    candidates = [fn for fn in functions if len(fn.tokens) >= min_tokens]
    shingle_sets = [_shingles(fn.tokens) for fn in candidates]
    df: Counter[tuple[str, str, str]] = Counter()
    for sset in shingle_sets:
        df.update(sset)

    inverted: dict[tuple[str, str, str], list[int]] = defaultdict(list)
    for idx, sset in enumerate(shingle_sets):
        if not sset:
            continue
        ordered = sorted(sset, key=lambda shingle: (df[shingle], shingle))
        prefix_len = min(len(sset), max(1, len(sset) - math.ceil(dup_threshold * len(sset)) + 1))
        for shingle in ordered[:prefix_len]:
            inverted[shingle].append(idx)

    candidate_pairs: set[tuple[int, int]] = set()
    for posting in inverted.values():
        if len(posting) < 2:
            continue
        for pos_a, i in enumerate(posting):
            for j in posting[pos_a + 1 :]:
                candidate_pairs.add((i, j) if i < j else (j, i))

    pair_sims: dict[tuple[int, int], float] = {}
    adj: dict[int, set[int]] = defaultdict(set)
    for i, j in candidate_pairs:
        set_i = shingle_sets[i]
        set_j = shingle_sets[j]
        len_i = len(set_i)
        len_j = len(set_j)
        # Exact upper-bound prune before intersection.
        if min(len_i, len_j) / max(len_i, len_j) < dup_threshold:
            continue
        inter = len(set_i & set_j)
        union = len_i + len_j - inter
        sim = inter / union if union else 0.0
        if sim >= dup_threshold:
            pair_sims[(i, j)] = sim
            adj[i].add(j)
            adj[j].add(i)

    used: set[int] = set()
    groups: list[dict[str, Any]] = []
    # Process strongest pairs first into mutually cohesive cliques.
    sorted_pairs = sorted(pair_sims.items(), key=lambda item: (-item[1], item[0][0], item[0][1]))
    for (i, j), _ in sorted_pairs:
        if i in used or j in used:
            continue
        clique = [i, j]
        common = (adj[i] & adj[j]) - used
        for k in sorted(common):
            if all((min(k, m), max(k, m)) in pair_sims for m in clique):
                clique.append(k)
        used.update(clique)
        min_sim = min(
            pair_sims[(min(a, b), max(a, b))]
            for idx_a, a in enumerate(clique)
            for b in clique[idx_a + 1 :]
        )
        members = sorted(
            (candidates[idx] for idx in clique),
            key=lambda fn: (fn.path, fn.start_line, fn.symbol),
        )
        groups.append(
            {
                "group_size": len(members),
                "similarity": round(min_sim, 2),
                "members": [
                    {
                        "path": fn.path,
                        "symbol": fn.symbol,
                        "start_line": fn.start_line,
                        "end_line": fn.end_line,
                    }
                    for fn in members
                ],
                "triage_required": True,
                "action": "merge-duplicate",
            }
        )

    groups.sort(key=lambda g: (-g["similarity"], -g["group_size"], g["members"][0]["path"], g["members"][0]["start_line"]))
    return groups


# ---------------------------------------------------------------------------
# Cross-file premature abstractions
# ---------------------------------------------------------------------------


def resolve_premature_abstractions(analyses: list[FileAnalysis], raw_texts: dict[str, str]) -> list[dict[str, Any]]:
    prod_analyses = [a for a in analyses if not a.is_test]
    py_prod_text = "\n".join(raw_texts[a.path] for a in prod_analyses if a.stack == "python" and a.path in raw_texts)
    non_py_text = "\n".join(raw_texts[a.path] for a in prod_analyses if a.stack != "python" and a.path in raw_texts)
    word_counts = Counter(WORD_RE.findall(py_prod_text))
    findings: list[dict[str, Any]] = []

    # 1. Interfaces / ABCs / traits with <= 1 concrete implementer.
    py_subclasses: Counter[str] = Counter()
    for a in prod_analyses:
        if a.stack == "python":
            for item in a.abstractions:
                for base in item.get("bases", []):
                    py_subclasses[base] += 1

    for a in prod_analyses:
        for item in a.abstractions:
            if item.get("is_impl_only"):
                continue
            name = item["name"]
            if a.stack == "python":
                impl_count = py_subclasses[name]
            else:
                # Match `implements ... Name`, `extends Name`, `impl ... Name for ...`
                impl_pat = re.compile(
                    rf"\b(?:implements\s+[^{{]*\b{re.escape(name)}\b|extends\s+{re.escape(name)}\b|impl(?:\s*<[^>]+>)?\s+{re.escape(name)}\s+for\b)"
                )
                impl_count = len(impl_pat.findall(non_py_text))
            if impl_count <= 1:
                findings.append(
                    {
                        "path": item["path"],
                        "symbol": item["symbol"],
                        "start_line": item["start_line"],
                        "end_line": item["end_line"],
                        "kind": "single_impl_abstraction",
                        "implementers": impl_count,
                        "advisory": True,
                        "action": "inline-abstraction",
                    }
                )

    # 2. Python single-caller pass-through wrappers.
    for a in prod_analyses:
        for pt in a.passthroughs:
            name = pt["name"]
            # Count token occurrences outside its own `def name(` declaration.
            occ = word_counts[name] - 1
            if occ <= 1:
                findings.append(
                    {
                        "path": pt["path"],
                        "symbol": pt["symbol"],
                        "start_line": pt["start_line"],
                        "end_line": pt["end_line"],
                        "kind": "single_caller_passthrough",
                        "callers": max(0, occ),
                        "advisory": True,
                        "action": "inline-abstraction",
                    }
                )

    findings.sort(key=lambda item: (item["path"], item["start_line"], item["symbol"]))
    return findings


# ---------------------------------------------------------------------------
# Git churn & code-context-graph coupling
# ---------------------------------------------------------------------------


def collect_git_churn(root: Path, *, since: str = "90 days ago") -> tuple[str, dict[str, int]]:
    try:
        proc = subprocess.run(
            ["git", "-C", str(root), "log", f"--since={since}", "--name-only", "--pretty=format:"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=True,
        )
    except (OSError, subprocess.CalledProcessError):
        return "unavailable", {}
    counts: Counter[str] = Counter()
    for line in proc.stdout.splitlines():
        cleaned = line.strip().replace("\\", "/")
        if cleaned:
            counts[cleaned] += 1
    return "measured", dict(counts)


def _graph_coupling(root: Path, graph_path: Path | None, with_graph: bool) -> dict[str, dict[str, int]] | None:
    if graph_path is None and not with_graph:
        return None
    graph = _read_graph(graph_path) if graph_path is not None else build_graph(root)
    fan_in: Counter[str] = Counter()
    fan_out: Counter[str] = Counter()
    for edge in graph.get("edges", []):
        if edge.get("kind") != "imports":
            continue
        src = str(edge.get("source", ""))
        tgt = str(edge.get("target", ""))
        if src.startswith("file:") and tgt.startswith("file:"):
            fan_out[src.removeprefix("file:")] += 1
            fan_in[tgt.removeprefix("file:")] += 1
    all_files = set(fan_in) | set(fan_out)
    for node in graph.get("nodes", []):
        if node.get("kind") == "file" and node.get("path"):
            all_files.add(node["path"])
    return {p: {"fan_in": fan_in[p], "fan_out": fan_out[p]} for p in sorted(all_files)}


def rank_hotspots(
    analyses: list[FileAnalysis],
    churn: dict[str, int],
    *,
    git_status: str,
    coupling: dict[str, dict[str, int]] | None,
    top: int,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for a in analyses:
        if a.is_test or not a.functions:
            continue
        commits = churn.get(a.path, 0)
        if git_status == "measured" and commits == 0:
            continue
        max_cc = max(fn.cc for fn in a.functions)
        max_nesting = max(fn.nesting for fn in a.functions)
        total_bumps = sum(fn.bumps for fn in a.functions)
        stubs = sum(fn.stubs for fn in a.functions)
        panics = sum(fn.panics for fn in a.functions)
        row: dict[str, Any] = {
            "path": a.path,
            "commits": commits,
            "max_cc": max_cc,
            "max_nesting": max_nesting,
            "total_bumps": total_bumps,
            "stubs": stubs,
            "panics": panics,
            "silent_fallbacks": len(a.silent_fallbacks),
            "unsafe_type_bypasses": len(a.unsafe_type_bypasses),
            "quadratic_accumulators": len(a.quadratic_accumulators),
            "hotspot_rank_key": (commits * max_cc) if git_status == "measured" else max_cc,
        }
        if coupling is not None and a.path in coupling:
            row["fan_in"] = coupling[a.path]["fan_in"]
            row["fan_out"] = coupling[a.path]["fan_out"]
        rows.append(row)

    rows.sort(
        key=lambda r: (
            -r["hotspot_rank_key"],
            -r["commits"],
            -r["max_cc"],
            -r["max_nesting"],
            r["path"],
        )
    )
    return rows[:top]


# ---------------------------------------------------------------------------
# Scan & Diff pipelines
# ---------------------------------------------------------------------------


def _pair_functions(functions: list[FunctionMetrics]) -> dict[tuple[str, int], FunctionMetrics]:
    counts: Counter[str] = Counter()
    paired: dict[tuple[str, int], FunctionMetrics] = {}
    for fn in functions:
        occ = counts[fn.symbol]
        counts[fn.symbol] += 1
        paired[(fn.symbol, occ)] = fn
    return paired


def _run_git_lines(root: Path, *args: str) -> list[str]:
    proc = subprocess.run(
        ["git", "-C", str(root), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    return [line.strip().replace("\\", "/") for line in proc.stdout.splitlines() if line.strip()]


def run_scan(
    root: str | Path,
    *,
    paths: Iterable[str] | None = None,
    lcov: Path | None = None,
    graph: Path | None = None,
    with_graph: bool = False,
    since: str = "90 days ago",
    top: int = 20,
    dup_threshold: float = DEFAULT_DUP_THRESHOLD,
) -> dict[str, Any]:
    resolved_root = Path(root).resolve()
    filters = _normalize_filter_paths(resolved_root, paths)
    files = _discover_code_files(resolved_root, filters)

    analyses: list[FileAnalysis] = []
    raw_texts: dict[str, str] = {}
    prod_functions: list[FunctionMetrics] = []
    parse_errors = 0

    for path in files:
        rel = path.resolve().relative_to(resolved_root).as_posix()
        text = path.read_text(encoding="utf-8", errors="replace")
        analysis = analyze_file_text(rel, text)
        if analysis is None:
            continue
        if analysis.parse_error:
            parse_errors += 1
        analyses.append(analysis)
        if not analysis.is_test:
            raw_texts[rel] = text
            prod_functions.extend(analysis.functions)

    lcov_data = parse_lcov(lcov, resolved_root) if lcov is not None else None
    apply_crap_scores(prod_functions, lcov_data)

    if lcov_data is not None:
        worst_functions = sorted(
            prod_functions,
            key=lambda fn: (-(fn.crap or 0.0), -fn.cc, -fn.nesting, fn.path, fn.start_line),
        )
    else:
        worst_functions = sorted(
            prod_functions,
            key=lambda fn: (-fn.cc, -fn.nesting, -fn.bumps, -fn.lines, fn.path, fn.start_line),
        )

    git_status, churn = collect_git_churn(resolved_root, since=since)
    coupling = _graph_coupling(resolved_root, graph, with_graph)
    hotspots = rank_hotspots(analyses, churn, git_status=git_status, coupling=coupling, top=top)
    duplicates = cluster_duplicates(prod_functions, dup_threshold=dup_threshold)

    guardrail_names = (
        "cosmetic_tests",
        "silent_fallbacks",
        "unsafe_type_bypasses",
        "module_mocking",
        "quadratic_accumulators",
        "flaky_timer_tests",
        "type_redundant_tests",
        "disabled_or_focused_tests",
        "ai_code_slop",
    )
    guardrails = {
        name: sorted(
            (item for a in analyses for item in getattr(a, name)),
            key=lambda item: (item["path"], item["start_line"], item["symbol"]),
        )
        for name in guardrail_names
    }
    guardrails["premature_abstractions"] = resolve_premature_abstractions(analyses, raw_texts)

    stacks_seen = sorted({a.stack for a in analyses})
    return {
        "schema_version": SCHEMA_VERSION,
        "mode": "scan",
        "project_root_name": resolved_root.name,
        "repository": _repository_identity(resolved_root),
        "coverage_status": "measured" if lcov_data is not None else "not_measured",
        "git_status": git_status,
        "graph_coupling_included": coupling is not None,
        "summary": {
            "files_scanned": len(analyses),
            "production_functions": len(prod_functions),
            "parse_errors": parse_errors,
            "stacks": stacks_seen,
            "duplicate_groups": len(duplicates),
            "hotspots_reported": len(hotspots),
            **{name: len(items) for name, items in guardrails.items()},
        },
        "top_functions": [fn.to_dict() for fn in worst_functions[:top]],
        "hotspots": hotspots,
        "duplicate_groups": duplicates[:top],
        "ai_guardrails": {name: items[:top] for name, items in guardrails.items()},
    }


def _new_guardrail_items(cur_items: list[dict[str, Any]], base_items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Return guardrail/low-evidence findings exceeding baseline per (symbol, kind) count."""
    base_counts: Counter[tuple[str, str]] = Counter(
        (item["symbol"], item.get("kind", item.get("signal", "")))
        for item in base_items
    )
    added: list[dict[str, Any]] = []
    for item in cur_items:
        key = (item["symbol"], item.get("kind", item.get("signal", "")))
        if base_counts[key] > 0:
            base_counts[key] -= 1
            continue
        added.append(
            {
                "path": item["path"],
                "symbol": item["symbol"],
                "start_line": item["start_line"],
                "end_line": item["end_line"],
                "signal": item.get("kind") or item.get("signal", ""),
                "action": item["action"],
            }
        )
    return added


def _git_show_text(root: Path, ref: str, rel: str) -> str | None:
    """Read UTF-8 file text from a Git revision or return None when absent."""
    if not ref or ref.startswith("-") or not rel or rel.startswith("-"):
        return None
    rev_proc = subprocess.run(
        ["git", "-C", str(root), "rev-parse", "--verify", "--end-of-options", f"{ref}^{{commit}}"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    if rev_proc.returncode != 0:
        return None
    resolved_ref = rev_proc.stdout.strip()
    proc = subprocess.run(
        ["git", "-C", str(root), "show", "--end-of-options", f"{resolved_ref}:{rel}"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    return proc.stdout if proc.returncode == 0 else None


def _read_diff_target_text(resolved_root: Path, rel: str, head: str | None) -> str | None:
    """Read diff target content from a commit ref or the local working tree."""
    if head is not None:
        return _git_show_text(resolved_root, head, rel)
    cur_file = resolved_root / rel
    if cur_file.is_symlink() or not cur_file.is_file():
        return None
    if not cur_file.resolve().is_relative_to(resolved_root):
        return None
    return cur_file.read_text(encoding="utf-8", errors="replace")


def _collect_diff_changed_paths(resolved_root: Path, base: str, head: str | None) -> list[str]:
    """Verify Git diff refs and return sorted changed relative paths."""
    if not base or base.startswith("-") or (head is not None and (not head or head.startswith("-"))):
        raise ValueError("git diff rejected flag-like ref")
    try:
        _run_git_lines(resolved_root, "rev-parse", "--verify", "--end-of-options", base)
        if head is not None:
            _run_git_lines(resolved_root, "rev-parse", "--verify", "--end-of-options", head)
            return sorted(
                set(_run_git_lines(resolved_root, "diff", "--name-only", "--diff-filter=ACMRT", base, head))
            )
        changed = set(_run_git_lines(resolved_root, "diff", "--name-only", "--diff-filter=ACMRT", base))
        untracked = set(_run_git_lines(resolved_root, "ls-files", "--others", "--exclude-standard"))
        return sorted(changed | untracked)
    except (OSError, subprocess.CalledProcessError) as error:
        target_label = f"{base}..{head}" if head is not None else base
        raise ValueError(f"git diff failed for '{target_label}'") from error


def run_diff(
    root: str | Path,
    *,
    base: str = "HEAD",
    head: str | None = None,
    paths: Iterable[str] | None = None,
    lcov: Path | None = None,
) -> dict[str, Any]:
    resolved_root = Path(root).resolve()
    filters = _normalize_filter_paths(resolved_root, paths)
    changed_paths = _collect_diff_changed_paths(resolved_root, base, head)

    lcov_data = parse_lcov(lcov, resolved_root) if lcov is not None else None
    regressions: list[dict[str, Any]] = []
    guardrail_regressions: list[dict[str, Any]] = []
    files_checked = 0

    for rel in changed_paths:
        suffix = Path(rel).suffix.lower()
        if suffix not in EXTENSION_TO_STACK or _is_generated_path(rel):
            continue
        if any(part in PROBE_IGNORED_PARTS for part in Path(rel).parts):
            continue
        if not _matches_filter(rel, filters):
            continue
        cur_text = _read_diff_target_text(resolved_root, rel, head)
        if cur_text is None:
            continue
        cur_analysis = analyze_file_text(rel, cur_text)
        if cur_analysis is None:
            continue
        files_checked += 1

        base_text = _git_show_text(resolved_root, base, rel)
        base_analysis = analyze_file_text(rel, base_text) if base_text is not None else None

        if not cur_analysis.is_test:
            cur_fns = cur_analysis.functions
            apply_crap_scores(cur_fns, lcov_data)
            base_fns = base_analysis.functions if base_analysis is not None else []
            apply_crap_scores(base_fns, lcov_data)
            base_paired = _pair_functions(base_fns)
            cur_paired = _pair_functions(cur_fns)

            for key, fn in cur_paired.items():
                old_fn = base_paired.get(key)
                if old_fn is None:
                    if fn.stubs > 0:
                        regressions.append(
                            {
                                "path": rel,
                                "symbol": fn.symbol,
                                "start_line": fn.start_line,
                                "end_line": fn.end_line,
                                "signal": "stubs",
                                "old": 0,
                                "new": fn.stubs,
                                "action": "remove-stub",
                            }
                        )
                    if fn.panics > 0:
                        regressions.append(
                            {
                                "path": rel,
                                "symbol": fn.symbol,
                                "start_line": fn.start_line,
                                "end_line": fn.end_line,
                                "signal": "panics",
                                "old": 0,
                                "new": fn.panics,
                                "action": "handle-error",
                            }
                        )
                    continue

                checks = (
                    ("nesting", old_fn.nesting, fn.nesting, "flatten-nesting", fn.nesting > old_fn.nesting),
                    ("bumps", old_fn.bumps, fn.bumps, "split-function", fn.bumps > old_fn.bumps),
                    ("bool_ops", old_fn.bool_ops, fn.bool_ops, "extract-condition", fn.bool_ops > old_fn.bool_ops),
                    ("lines", old_fn.lines, fn.lines, "split-function", (fn.lines - old_fn.lines >= 10 and fn.lines >= 60)),
                    ("cc", old_fn.cc, fn.cc, "split-function", (fn.cc > old_fn.cc and fn.cc >= 10)),
                    ("stubs", old_fn.stubs, fn.stubs, "remove-stub", fn.stubs > old_fn.stubs),
                    ("panics", old_fn.panics, fn.panics, "handle-error", fn.panics > old_fn.panics),
                )
                for signal, old_v, new_v, action, tripped in checks:
                    if tripped:
                        regressions.append(
                            {
                                "path": rel,
                                "symbol": fn.symbol,
                                "start_line": fn.start_line,
                                "end_line": fn.end_line,
                                "signal": signal,
                                "old": old_v,
                                "new": new_v,
                                "action": action,
                            }
                        )

            for field_name in ("silent_fallbacks", "unsafe_type_bypasses", "quadratic_accumulators", "ai_code_slop"):
                guardrail_regressions.extend(
                    _new_guardrail_items(
                        getattr(cur_analysis, field_name),
                        getattr(base_analysis, field_name) if base_analysis is not None else [],
                    )
                )
        else:
            for field_name in (
                "cosmetic_tests",
                "module_mocking",
                "flaky_timer_tests",
                "type_redundant_tests",
                "disabled_or_focused_tests",
                "ai_code_slop",
            ):
                guardrail_regressions.extend(
                    _new_guardrail_items(
                        getattr(cur_analysis, field_name),
                        getattr(base_analysis, field_name) if base_analysis is not None else [],
                    )
                )

    regressions.sort(key=lambda r: (r["path"], r["start_line"], r["symbol"], r["signal"]))
    guardrail_regressions.sort(key=lambda r: (r["path"], r["start_line"], r["symbol"], r["signal"]))
    return {
        "schema_version": SCHEMA_VERSION,
        "mode": "diff",
        "base": base,
        "head": head or "worktree",
        "project_root_name": resolved_root.name,
        "repository": _repository_identity(resolved_root),
        "coverage_status": "measured" if lcov_data is not None else "not_measured",
        "summary": {
            "files_checked": files_checked,
            "structural_regressions": len(regressions),
            "guardrail_regressions": len(guardrail_regressions),
        },
        "regressions": regressions,
        "guardrail_regressions": guardrail_regressions,
    }


def _format_diff_markdown(payload: dict[str, Any]) -> list[str]:
    """Format diff probe summary and regression bullets as Markdown lines."""
    summary = payload["summary"]
    head = payload.get("head", "worktree")
    head_seg = f" | Head: `{head}`" if head != "worktree" else ""
    lines = [
        "- Base: `{base}`{head_seg} | Files checked: {fc} | Structural regressions: {sr} | AI guardrail regressions: {gr}".format(
            base=payload["base"],
            head_seg=head_seg,
            fc=summary["files_checked"],
            sr=summary["structural_regressions"],
            gr=summary["guardrail_regressions"],
        )
    ]
    for item in payload["regressions"]:
        lines.append(
            f"- `{item['symbol']}` `{item['path']}:{item['start_line']}-{item['end_line']}` `{item['signal']}` {item['old']} -> {item['new']} -> `{item['action']}`"
        )
    for item in payload["guardrail_regressions"]:
        lines.append(
            f"- `{item['symbol']}` `{item['path']}:{item['start_line']}-{item['end_line']}` `{item['signal']}` -> `{item['action']}`"
        )
    return lines


def format_markdown(payload: dict[str, Any]) -> str:
    mode = payload["mode"]
    lines = [f"## Code Anti-Pattern Probe ({mode})", ""]
    summary = payload["summary"]
    lines.append(
        "- Coverage: `{cov}` | Scope: `{root}`".format(
            cov=payload["coverage_status"],
            root=payload["project_root_name"],
        )
    )
    if mode == "scan":
        lines.append(
            "- Files: {files} | Prod functions: {fns} | Duplicate groups: {dups} | Cosmetic tests: {ct} | Silent fallbacks: {sf} | Premature abstractions (advisory): {pa} | Unsafe type bypasses: {utb} | Module mocking: {mm} | Quadratic accumulators: {qa} | Flaky timer tests: {ft} | Type-redundant tests (advisory): {tr} | Disabled/focused tests: {df} | AI code slop: {acs}".format(
                files=summary["files_scanned"],
                fns=summary["production_functions"],
                dups=summary["duplicate_groups"],
                ct=summary["cosmetic_tests"],
                sf=summary["silent_fallbacks"],
                pa=summary["premature_abstractions"],
                utb=summary["unsafe_type_bypasses"],
                mm=summary["module_mocking"],
                qa=summary["quadratic_accumulators"],
                ft=summary["flaky_timer_tests"],
                tr=summary["type_redundant_tests"],
                df=summary["disabled_or_focused_tests"],
                acs=summary["ai_code_slop"],
            )
        )
        if payload["hotspots"]:
            lines.extend(["", "### Hotspots (Git churn x structure)", ""])
            lines.append("| File | Commits | Max CC | Max Nesting | Bumps | Stubs | Panics | Silent Fallbacks |")
            lines.append("| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |")
            for row in payload["hotspots"]:
                lines.append(
                    f"| `{row['path']}` | {row['commits']} | {row['max_cc']} | {row['max_nesting']} | {row['total_bumps']} | {row['stubs']} | {row['panics']} | {row['silent_fallbacks']} |"
                )
        if payload["top_functions"]:
            lines.extend(["", "### Top Functions", ""])
            lines.append("| Symbol | Location | CC | Nesting | Lines | Bumps | Bool Ops | Stubs | Panics | CRAP |")
            lines.append("| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |")
            for fn in payload["top_functions"]:
                crap_str = str(fn["crap"]) if "crap" in fn else "n/a"
                lines.append(
                    f"| `{fn['symbol']}` | `{fn['path']}:{fn['start_line']}-{fn['end_line']}` | {fn['cc']} | {fn['nesting']} | {fn['lines']} | {fn['bumps']} | {fn['bool_ops']} | {fn['stubs']} | {fn['panics']} | {crap_str} |"
                )
    else:
        lines.extend(_format_diff_markdown(payload))
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-root", type=Path, required=True)
    subparsers = parser.add_subparsers(dest="command", required=True)

    scan_parser = subparsers.add_parser("scan")
    scan_parser.add_argument("--paths", nargs="*")
    scan_parser.add_argument("--lcov", type=Path)
    scan_parser.add_argument("--graph", type=Path)
    scan_parser.add_argument("--with-graph", action="store_true")
    scan_parser.add_argument("--since", default="90 days ago")
    scan_parser.add_argument("--top", type=int, default=20)
    scan_parser.add_argument("--dup-threshold", type=float, default=DEFAULT_DUP_THRESHOLD)
    scan_parser.add_argument("--format", choices=("json", "markdown"), default="json")

    diff_parser = subparsers.add_parser("diff")
    diff_parser.add_argument("--base", default="HEAD")
    diff_parser.add_argument("--head", default=None)
    diff_parser.add_argument("--paths", nargs="*")
    diff_parser.add_argument("--lcov", type=Path)
    diff_parser.add_argument("--fail-regression", action="store_true")
    diff_parser.add_argument("--format", choices=("json", "markdown"), default="json")

    args = parser.parse_args()
    if args.command == "scan":
        payload = run_scan(
            args.project_root,
            paths=args.paths,
            lcov=args.lcov,
            graph=args.graph,
            with_graph=args.with_graph,
            since=args.since,
            top=args.top,
            dup_threshold=args.dup_threshold,
        )
        if args.format == "markdown":
            print(format_markdown(payload), end="")
        else:
            print(json.dumps(payload, indent=2, ensure_ascii=False))
        return 0

    payload = run_diff(
        args.project_root,
        base=args.base,
        head=args.head,
        paths=args.paths,
        lcov=args.lcov,
    )
    if args.format == "markdown":
        print(format_markdown(payload), end="")
    else:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    if args.fail_regression and (payload["regressions"] or payload["guardrail_regressions"]):
        return 1
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError, RuntimeError) as error:
        print(json.dumps({"status": "error", "reason": type(error).__name__, "message": str(error)}), file=sys.stderr)
        raise SystemExit(2)
