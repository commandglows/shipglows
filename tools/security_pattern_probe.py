#!/usr/bin/env python3
"""Zero-dependency local probe for recurring security and supply-chain anti-patterns.

Read-only deterministic analyzer: emits relative paths, line spans, signal codes,
severities, OWASP class/Top 10 mappings, and deterministic actions — never source
bodies, string literals, secrets, comment reasons, or absolute root paths.
"""

from __future__ import annotations

import argparse
import ast
from collections import Counter
from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from typing import Any, Iterable

if __package__ in (None, ""):
    _repo_root = str(Path(__file__).resolve().parents[1])
    if _repo_root not in sys.path:
        sys.path.insert(0, _repo_root)

from tools.code_context_graph import IGNORED_PARTS, _repository_identity


SCHEMA_VERSION = "1.0"
SELF_REL_PATH = "tools/security_pattern_probe.py"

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
    ".agents",
    ".claude",
    ".crush",
    ".vscode",
}

CODE_SKIP_PARTS = {
    "test",
    "tests",
    "__tests__",
    "fixtures",
    "skills",
    "shipglows_data",
    "templates",
    "docs",
}

CODE_EXTENSIONS = {
    ".py",
    ".ts",
    ".tsx",
    ".mts",
    ".cts",
    ".js",
    ".jsx",
    ".mjs",
    ".cjs",
    ".dart",
    ".astro",
    ".vue",
    ".sh",
    ".ps1",
    ".psm1",
}

JS_TS_EXTENSIONS = {".ts", ".tsx", ".mts", ".cts", ".js", ".jsx", ".mjs", ".cjs", ".astro", ".vue"}
SHELL_EXTENSIONS = {".sh", ".ps1", ".psm1"}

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

SUPPRESSION_RE = re.compile(r"(?:#|//|<!--)\s*sg-security-ok\s*:\s*(.*)$", re.IGNORECASE)

# Rule scoping & indicator regexes
SERVER_PATH_RE = re.compile(
    r"(?:^|/)(?:api|router|routes|endpoint|endpoints|mcp|server|handler|handlers|service|services|action|actions|webhook|webhooks|proxy|fetch|scraper)(?:[/_.-]|$)",
    re.IGNORECASE,
)
SERVER_IMPORT_RE = re.compile(r"\b(?:fastapi|mcp|express|fastify|hono|convex|httpx|requests)\b")
PATH_PARAM_RE = re.compile(
    r"\b(?:local_repo_path|repo_path|file_path|root_path|dir_path|target_path|filepath|localRepoPath|repoPath|filePath|rootPath|dirPath|targetPath)\b"
)
PATH_CONTAINMENT_RE = re.compile(r"\b(?:is_relative_to|relative_to|commonpath|startsWith)\b")

SSRF_GUARD_RE = re.compile(
    r"\b(?:validate_url|is_safe_url|assertSafeUrl|assert_safe_url|safe_fetch|ip_address|is_private|ALLOWED_HOSTS|allowed_hosts|ALLOWED_DOMAINS|allowed_domains)\b"
)
PY_HTTP_CALL_RE = re.compile(r"\b(?:requests|httpx)\.(?:get|post|put|patch|delete|head|request)\s*\(|\burlopen\s*\(")
JS_FETCH_RE = re.compile(r"\bfetch\s*\(")

CMD_C_RE = re.compile(r"\bcmd(?:\.exe)?\s+/c\b", re.IGNORECASE)
DYNAMIC_INTERP_RE = re.compile(r"(?:\$\{|\$[A-Za-z_]|%[A-Za-z_]+%|\{[^}]*\}|\+\s*[A-Za-z_(])")

CHILD_PROCESS_IMPORT_RE = re.compile(r"""['"](?:node:)?child_process['"]""")
JS_EXEC_RE = re.compile(r"\b(?:(?:cp|childProcess|child_process)\.)?(execSync|exec)\s*\(([^;\n]*)")

GIT_DYNAMIC_SUBCOMMANDS = {"clone", "fetch", "pull", "ls-remote", "checkout", "diff", "show"}
GIT_SHELL_CMD_RE = re.compile(
    r"\bgit\s+(?:-[Cc]\s+\S+\s+)*(clone|fetch|pull|ls-remote|checkout|diff|show)\b([^\n;|&]*)"
)
GIT_UPLOAD_PACK_DYN_RE = re.compile(r"--upload-pack\s*=\s*(?:['\"]?\s*\$\{?|\$[A-Za-z_]|['\"]?\s*\{)")

HTML_SINK_RE = re.compile(
    r"(?:set:html\s*=\s*\{([^}]+)\}|v-html\s*=\s*['\"]([^'\"]+)['\"]|\.(?:innerHTML|outerHTML)\s*=\s*([^;\n]+)|insertAdjacentHTML\s*\([^,]+,\s*([^)]+)\)|document\.write\s*\(([^)]+)\)|dangerouslySetInnerHTML\s*=\s*\{\{\s*__html\s*:\s*([^}]+)\}\})"
)
SANITIZER_RE = re.compile(
    r"\b(?:sanitize|DOMPurify|sanitizeHtml|sanitizeHTMLToDom|escapeHtml|escape_html|bleach)\b",
    re.IGNORECASE,
)

SUPPORT_VIEWER_PATH_RE = re.compile(
    r"(?:support|ticket|email|inbox|mail|message|markdown|reader)", re.IGNORECASE
)
HTML_MD_RENDER_RE = re.compile(
    r"(?:\bHtml\s*\(|\bMarkdown(?:Body)?\s*\(|\bWebView\b|v-html\s*=|set:html\s*=|\.innerHTML\s*=|<img\b)"
)
REMOTE_IMAGE_GUARD_RE = re.compile(
    r"\b(?:blockRemoteImages|allowRemoteImages|loadRemoteImages|imageBuilder|proxyImage|stripImages|image_proxy|block_remote_images|sanitize)\b|img-src\s+['\"]none['\"]",
    re.IGNORECASE,
)

SECURITY_FILE_PATH_RE = re.compile(
    r"(?:auth|lock|biometric|entitlement|license|permission|guard|middleware|verify|session|token|access|paywall|quota|(?:^|[/_-])pin(?:[/_.-]|code|lock|gate|$))",
    re.IGNORECASE,
)
FAIL_OPEN_VALUE_RE = re.compile(
    r"(?:\breturn\s+(?:true|True|['\"](?:unlocked|allow|granted|authenticated)['\"])\b|\b(?:unlocked|hasAccess|granted|allow|authenticated)\s*[:=]\s*(?:true|True)\b)"
)

DART_SECURE_STORAGE_RE = re.compile(r"\b(?:FlutterSecureStorage|secureStorage|secure_storage)\b")
DART_DELETE_ALL_RE = re.compile(r"\.deleteAll\s*\(")
DART_RESET_ON_ERROR_RE = re.compile(r"\bresetOnError\s*:\s*true\b")

UNSAFE_METADATA_RE = re.compile(r"\bunsafeMetadata\b")
AUTHZ_TERMS_RE = re.compile(r"\b(?:role|admin|isAdmin|plan|entitlement|tier|access)\b", re.IGNORECASE)
CONVEX_EXPORT_RE = re.compile(r"\bexport\s+const\s+\w+\s*=\s*(?:query|mutation|action)\s*\(")
CONVEX_CLIENT_ID_ARGS_RE = re.compile(r"\b(?:userId|clerkId|isAdmin|role|plan)\s*:")
CONVEX_AUTH_CHECK_RE = re.compile(r"\bctx\.auth\.getUserIdentity\b")

ENTITLEMENT_PATH_RE = re.compile(
    r"(?:entitlement|subscription|billing|license|plan|checkout|stripe|mollie|access)",
    re.IGNORECASE,
)
EMAIL_LOOKUP_RE = re.compile(
    r"(?:\.email\b|\bby_email\b|\bemail\s*===?|\.(?:eq|where)\s*\(\s*['\"]email['\"])"
)
EMAIL_VERIFIED_RE = re.compile(r"\b(?:email_verified|emailVerified)\b")

WEBHOOK_PATH_RE = re.compile(r"webhook", re.IGNORECASE)
WEBHOOK_PARSE_RE = re.compile(r"\b(?:request\.json|req\.json|req\.body|request\.body|json\.loads)\b")
WEBHOOK_VERIFY_RE = re.compile(
    r"\b(?:verifyWebhook|constructEvent|hmac|compare_digest|timingSafeEqual|svix|verify_signature|verifySignature)\b|x-hub-signature|stripe-signature",
    re.IGNORECASE,
)
MOLLIE_REQUERY_RE = re.compile(r"(?:payments\.get\s*\(|api\.mollie\.com/v2/payments)")
MOLLIE_MUTATION_RE = re.compile(r"\b(?:paid|status|update|fulfill|grant|complete)\b", re.IGNORECASE)

SENSITIVE_ROUTE_PATH_RE = re.compile(
    r"(?:violence|crise|crisis|urgence|emergency|aide|sante|health|mental|membre|member|compte|account|admin)",
    re.IGNORECASE,
)
TRACKER_RE = re.compile(
    r"(?:plausible\.io|posthog|googletagmanager\.com|google-analytics\.com|\bgtag\s*\(|connect\.facebook\.net|fbevents|\bfbq\s*\(|hotjar|clarity\.ms|mixpanel|cdn\.segment\.com)",
    re.IGNORECASE,
)
PY_CORS_WILDCARD_RE = re.compile(r"allow_origins\s*=\s*\[\s*['\"]\*['\"]\s*\]")
PY_CORS_CREDS_RE = re.compile(r"allow_credentials\s*=\s*True")
JS_CORS_WILDCARD_RE = re.compile(r"Access-Control-Allow-Origin['\"]?\s*[:,]\s*['\"]\*['\"]", re.IGNORECASE)
JS_CORS_CREDS_RE = re.compile(r"Access-Control-Allow-Credentials['\"]?\s*[:,]\s*['\"]?true['\"]?", re.IGNORECASE)
TLS_DISABLE_RE = re.compile(
    r"(?:\bverify\s*=\s*False\b|\brejectUnauthorized\s*:\s*false\b|\bbadCertificateCallback\b[^\n]*=>\s*true\b)"
)

DIAGNOSTIC_PATH_RE = re.compile(r"(?:diagnost|redact|scrub)", re.IGNORECASE)
HEADER_REDACT_RE = re.compile(r"\b(?:Authorization|Bearer)\b")
JSON_SECRET_KEY_RE = re.compile(
    r"(?:access_token|refresh_token|api_key|apiKey|secret|password)\b[^\n]*(?:[\"']\s*:|json\.loads|JSON\.parse)"
)
JSON_KEY_PATTERN_RE = re.compile(
    r"(?:[\"']|\\[\"'])(?:access_token|refresh_token|api_key|apiKey|secret|password|token)(?:[\"']|\\[\"'])?\s*[:=]"
)

# CI workflow regexes
WORKFLOW_SECRET_RE = re.compile(r"\$\{\{\s*secrets\.([A-Za-z0-9_]+)\s*\}\}")
SSH_SECRET_NAME_RE = re.compile(r"^(?:[A-Z0-9_]*(?:SSH|DEPLOY)[A-Z0-9_]*KEY[A-Z0-9_]*|SSH_[A-Z0-9_]+)$")
USES_ACTION_RE = re.compile(
    r"^\s*(?:-\s*)?uses\s*:\s*['\"]?([^'\"\s#]+)['\"]?(?:\s*#.*)?$"
)
SHA40_RE = re.compile(r"^[0-9a-fA-F]{40}$")
PR_TARGET_RE = re.compile(r"^\s*(?:-\s*)?pull_request_target\s*:")
PR_HEAD_REF_RE = re.compile(r"github\.event\.pull_request\.head\b")

# MCP runner pinning regexes
MCP_RUNNER_LINE_RE = re.compile(r"\b(npx|uvx|bunx)\b([^\n]*)")
SEMVER_NPM_PIN_RE = re.compile(r"@\d+\.\d+\.\d+(?:[-+][A-Za-z0-9_.-]+)?$")
SEMVER_PY_PIN_RE = re.compile(r"(?:==|@)\d+\.\d+\.\d+(?:[-+][A-Za-z0-9_.-]+)?$")

# Supply-chain hygiene config regexes
COOLDOWN_CONFIG_RE = re.compile(
    r"(?:minimumReleaseAge|minimum-release-age|min-release-age|exclude-newer|\bcooldown\s*:)"
)
GITLEAKS_CONFIG_RE = re.compile(r"\b(?:gitleaks|trufflehog|detect-secrets)\b", re.IGNORECASE)

MANIFEST_DIFF_NAMES = {
    "package.json",
    "pnpm-lock.yaml",
    "pnpm-workspace.yaml",
    ".npmrc",
    "pyproject.toml",
    "uv.lock",
    "uv.toml",
    "dependabot.yml",
    "renovate.json",
    ".gitleaks.toml",
    ".pre-commit-config.yaml",
}


@dataclass(frozen=True)
class SecurityFinding:
    """Privacy-safe static security finding record."""

    path: str
    start_line: int
    end_line: int
    signal: str
    severity: str
    owasp_class: int
    top10: str
    action: str
    sub_signal: str | None = None

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "path": self.path,
            "start_line": self.start_line,
            "end_line": self.end_line,
            "signal": self.signal,
            "severity": self.severity,
            "owasp_class": self.owasp_class,
            "top10": self.top10,
            "action": self.action,
        }
        if self.sub_signal:
            payload["sub_signal"] = self.sub_signal
        return payload


@dataclass(frozen=True)
class SuppressedFinding:
    """Privacy-safe suppressed security alert metadata."""

    path: str
    start_line: int
    signal: str
    reason_present: bool = True

    def to_dict(self) -> dict[str, Any]:
        return {
            "path": self.path,
            "start_line": self.start_line,
            "signal": self.signal,
            "reason_present": self.reason_present,
        }


def _has_ignored_part(parts: tuple[str, ...]) -> bool:
    return any(part in PROBE_IGNORED_PARTS or part.startswith(".csr-") for part in parts)


def _is_generated_path(rel: str) -> bool:
    lower = rel.lower()
    return any(lower.endswith(suffix) for suffix in GENERATED_SUFFIXES)


def _is_test_path(rel: str) -> bool:
    p = Path(rel)
    if any(part in CODE_SKIP_PARTS for part in p.parts):
        return True
    name = p.name.lower()
    if name.startswith("test_"):
        return True
    return any(name.endswith(ending) for ending in TEST_ENDINGS)


def _is_code_sink_candidate(rel: str) -> bool:
    if rel == SELF_REL_PATH:
        return False
    p = Path(rel)
    if _has_ignored_part(p.parts):
        return False
    if _is_generated_path(rel) or _is_test_path(rel):
        return False
    return p.suffix.lower() in CODE_EXTENSIONS


def _is_workflow_candidate(rel: str) -> bool:
    p = Path(rel)
    if _has_ignored_part(p.parts):
        return False
    return len(p.parts) >= 3 and p.parts[0] == ".github" and p.parts[1] == "workflows" and p.suffix.lower() in {".yml", ".yaml"}


def _is_mcp_candidate(rel: str) -> bool:
    if rel == SELF_REL_PATH:
        return False
    p = Path(rel)
    if _has_ignored_part(p.parts) or _is_test_path(rel):
        return False
    name = p.name.lower()
    suffix = p.suffix.lower()
    if suffix == ".json" and ("mcp" in name or "claude_desktop_config" in name):
        return True
    if suffix in {".sh", ".mjs", ".ps1"} and "mcp" in name:
        return True
    return False


def _normalize_filter_paths(root: Path, paths: Iterable[str] | None) -> list[Path] | None:
    if not paths:
        return None
    normalized: list[Path] = []
    for raw in paths:
        candidate = Path(raw)
        if not candidate.is_absolute():
            candidate = (root / candidate).resolve(strict=False)
        else:
            candidate = candidate.resolve(strict=False)
        if not candidate.is_relative_to(root):
            raise ValueError("filter path escapes project root")
        normalized.append(candidate)
    return normalized


def _matches_filter(rel: str, root: Path, filters: list[Path] | None) -> bool:
    if not filters:
        return True
    candidate = (root / rel).resolve(strict=False)
    return any(candidate == f or candidate.is_relative_to(f) for f in filters)


def _check_inline_suppression(lines: list[str], line_no: int) -> bool:
    """Return True when line_no or its preceding line carries a reasoned sg-security-ok marker."""
    for idx in (line_no - 1, line_no - 2):
        if 0 <= idx < len(lines):
            match = SUPPRESSION_RE.search(lines[idx])
            if match:
                reason = match.group(1)
                reason = re.sub(r"-->\s*$", "", reason).strip()
                if reason:
                    return True
    return False


def _record_finding(
    findings: list[SecurityFinding],
    suppressed: list[SuppressedFinding],
    lines: list[str],
    *,
    path: str,
    start_line: int,
    end_line: int,
    signal: str,
    severity: str,
    owasp_class: int,
    top10: str,
    action: str,
    sub_signal: str | None = None,
) -> None:
    if _check_inline_suppression(lines, start_line):
        suppressed.append(SuppressedFinding(path=path, start_line=start_line, signal=signal))
        return
    findings.append(
        SecurityFinding(
            path=path,
            start_line=start_line,
            end_line=max(start_line, end_line),
            signal=signal,
            severity=severity,
            owasp_class=owasp_class,
            top10=top10,
            action=action,
            sub_signal=sub_signal,
        )
    )


def _is_comment_line(line: str, suffix: str) -> bool:
    stripped = line.strip()
    if not stripped:
        return True
    if suffix == ".py" and stripped.startswith("#"):
        return True
    if suffix in SHELL_EXTENSIONS and stripped.startswith("#"):
        return True
    if suffix in JS_TS_EXTENSIONS | {".dart"} and (stripped.startswith("//") or stripped.startswith("/*") or stripped.startswith("*")):
        return True
    return False


def _py_dotted_name(node: ast.AST) -> str | None:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        parent = _py_dotted_name(node.value)
        return f"{parent}.{node.attr}" if parent else node.attr
    return None


def _py_is_static_str(node: ast.AST) -> bool:
    return isinstance(node, ast.Constant) and isinstance(node.value, str)


def _py_is_safe_prefixed_url(node: ast.AST) -> bool:
    """Allow URLs anchored to a hardcoded constant scheme+host base or uppercase constant base."""
    if _py_is_static_str(node):
        return True
    if isinstance(node, ast.JoinedStr) and node.values:
        first = node.values[0]
        if isinstance(first, ast.Constant) and isinstance(first.value, str):
            return bool(re.match(r"^https?://[^/{}\s]+", first.value))
        if isinstance(first, ast.FormattedValue) and isinstance(first.value, ast.Name):
            return first.value.id.isupper()
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        if _py_is_static_str(node.left) and isinstance(node.left, ast.Constant):
            return bool(re.match(r"^https?://[^/\s]+", str(node.left.value)))
        if isinstance(node.left, ast.Name) and node.left.id.isupper():
            return True
    return False


def _py_arg_references_path_param(node: ast.AST) -> bool:
    for sub in ast.walk(node):
        if isinstance(sub, ast.Name) and PATH_PARAM_RE.fullmatch(sub.id):
            return True
        if isinstance(sub, ast.Attribute) and PATH_PARAM_RE.fullmatch(sub.attr):
            return True
    return False


def _py_is_non_flag_arg(node: ast.AST) -> bool:
    """Return True if arg is a literal string or starts with a non-dash constant prefix (e.g. HEAD:)."""
    if _py_is_static_str(node):
        return True
    if isinstance(node, ast.JoinedStr) and node.values:
        first = node.values[0]
        if isinstance(first, ast.Constant) and isinstance(first.value, str):
            return len(first.value) > 0 and not first.value.startswith("-")
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        if isinstance(node.left, ast.Constant) and isinstance(node.left.value, str):
            return len(node.left.value) > 0 and not node.left.value.startswith("-")
    return False


def _py_git_subcommand(elts: list[ast.expr]) -> tuple[str | None, int]:
    """Return (subcommand, index_after_subcommand) for a Python git argv list."""
    idx = 1
    while idx < len(elts):
        el = elts[idx]
        if isinstance(el, ast.Constant) and isinstance(el.value, str):
            val = el.value
            if val in {"-C", "--git-dir", "--work-tree", "-c"}:
                idx += 2
                continue
            if val.startswith("-"):
                idx += 1
                continue
            return val, idx + 1
        idx += 1
    return None, idx


def _py_except_is_fail_open(handler: ast.ExceptHandler) -> bool:
    if len(handler.body) == 1 and isinstance(handler.body[0], ast.Pass):
        return True
    for stmt in handler.body:
        if isinstance(stmt, ast.Return) and stmt.value is not None:
            val = stmt.value
            if isinstance(val, ast.Constant):
                if val.value is True or (isinstance(val.value, str) and val.value.lower() in {"unlocked", "allow", "granted", "authenticated"}):
                    return True
            if isinstance(val, ast.Dict):
                for k, v in zip(val.keys, val.values):
                    if isinstance(k, ast.Constant) and str(k.value) in {"unlocked", "hasAccess", "granted", "allow", "authenticated"}:
                        if isinstance(v, ast.Constant) and v.value is True:
                            return True
    return False


def _scan_python_code(
    rel: str,
    text: str,
    lines: list[str],
    findings: list[SecurityFinding],
    suppressed: list[SuppressedFinding],
) -> None:
    is_server = bool(SERVER_PATH_RE.search(rel) or SERVER_IMPORT_RE.search(text))
    has_path_containment = bool(PATH_CONTAINMENT_RE.search(text))
    has_ssrf_guard = bool(SSRF_GUARD_RE.search(text))
    is_security_file = bool(SECURITY_FILE_PATH_RE.search(rel))
    has_rev_parse_guard = "rev-parse" in text and "--verify" in text

    for idx, line in enumerate(lines, start=1):
        if _is_comment_line(line, ".py"):
            continue
        if CMD_C_RE.search(line) and DYNAMIC_INTERP_RE.search(line):
            _record_finding(
                findings,
                suppressed,
                lines,
                path=rel,
                start_line=idx,
                end_line=idx,
                signal="shell_command_injection",
                severity="critical",
                owasp_class=21,
                top10="A05",
                action="use-argv-list-and-separator",
            )

    try:
        tree = ast.parse(text)
    except SyntaxError:
        tree = None

    if tree is not None:
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                dotted = _py_dotted_name(node.func) or ""
                lineno = getattr(node, "lineno", 1)
                end_lineno = getattr(node, "end_lineno", lineno)

                # 1. Shell command injection
                if dotted.startswith("subprocess.") and any(
                    kw.arg == "shell" and isinstance(kw.value, ast.Constant) and kw.value.value is True
                    for kw in node.keywords
                ):
                    _record_finding(
                        findings,
                        suppressed,
                        lines,
                        path=rel,
                        start_line=lineno,
                        end_line=end_lineno,
                        signal="shell_command_injection",
                        severity="critical",
                        owasp_class=21,
                        top10="A05",
                        action="use-argv-list-and-separator",
                    )
                elif dotted in {"os.system", "os.popen"}:
                    _record_finding(
                        findings,
                        suppressed,
                        lines,
                        path=rel,
                        start_line=lineno,
                        end_line=end_lineno,
                        signal="shell_command_injection",
                        severity="critical",
                        owasp_class=21,
                        top10="A05",
                        action="use-argv-list-and-separator",
                    )

                # 2. Git option injection
                if (dotted.startswith("subprocess.") or dotted == "asyncio.create_subprocess_exec") and node.args:
                    argv_node = node.args[0]
                    if isinstance(argv_node, (ast.List, ast.Tuple)) and argv_node.elts:
                        first = argv_node.elts[0]
                        if _py_is_static_str(first) and isinstance(first, ast.Constant) and first.value == "git":
                            _check_py_git_argv(
                                argv_node.elts,
                                rel,
                                lineno,
                                end_lineno,
                                has_rev_parse_guard,
                                lines,
                                findings,
                                suppressed,
                            )

                # 3. Unconfined path access
                if is_server and not has_path_containment and dotted in {"Path", "pathlib.Path", "open", "os.path.join"}:
                    if any(_py_arg_references_path_param(arg) for arg in node.args):
                        _record_finding(
                            findings,
                            suppressed,
                            lines,
                            path=rel,
                            start_line=lineno,
                            end_line=end_lineno,
                            signal="unconfined_path_access",
                            severity="critical",
                            owasp_class=21,
                            top10="A01",
                            action="resolve-and-enforce-base-dir",
                        )

                # 4. SSRF unvalidated fetch
                if is_server and not has_ssrf_guard:
                    is_http_sink = (
                        dotted in {
                            "requests.get", "requests.post", "requests.put", "requests.patch",
                            "requests.delete", "requests.head", "requests.request",
                            "httpx.get", "httpx.post", "httpx.put", "httpx.patch",
                            "httpx.delete", "httpx.head", "httpx.request",
                            "urllib.request.urlopen", "urlopen",
                        }
                        or (
                            "httpx.AsyncClient" in text or "httpx.Client" in text
                        )
                        and dotted.endswith((".get", ".post", ".put", ".patch", ".delete", ".head", ".request"))
                    )
                    if is_http_sink:
                        url_node = None
                        for kw in node.keywords:
                            if kw.arg == "url":
                                url_node = kw.value
                                break
                        if url_node is None and node.args:
                            idx_arg = 1 if dotted.endswith(".request") and len(node.args) > 1 else 0
                            url_node = node.args[idx_arg]
                        if url_node is not None and not _py_is_safe_prefixed_url(url_node):
                            _record_finding(
                                findings,
                                suppressed,
                                lines,
                                path=rel,
                                start_line=lineno,
                                end_line=end_lineno,
                                signal="ssrf_unvalidated_fetch",
                                severity="high",
                                owasp_class=8,
                                top10="A01",
                                action="validate-url-and-block-private-ips",
                            )

                # 13c. Disabled TLS verify=False
                if any(
                    kw.arg == "verify" and isinstance(kw.value, ast.Constant) and kw.value.value is False
                    for kw in node.keywords
                ):
                    _record_finding(
                        findings,
                        suppressed,
                        lines,
                        path=rel,
                        start_line=lineno,
                        end_line=end_lineno,
                        signal="sensitive_page_tracker_or_tls_cors",
                        severity="high",
                        owasp_class=16,
                        top10="A02",
                        action="remove-trackers-and-harden-headers-tls",
                    )

            # 7. Fail-open except in security-sensitive files
            if is_security_file and isinstance(node, ast.ExceptHandler):
                if _py_except_is_fail_open(node):
                    _record_finding(
                        findings,
                        suppressed,
                        lines,
                        path=rel,
                        start_line=node.lineno,
                        end_line=getattr(node, "end_lineno", node.lineno),
                        signal="fail_open_security_catch",
                        severity="high",
                        owasp_class=16,
                        top10="A10",
                        action="fail-closed-on-error",
                    )


def _check_py_git_argv(
    elts: list[ast.expr],
    rel: str,
    lineno: int,
    end_lineno: int,
    has_rev_parse_guard: bool,
    lines: list[str],
    findings: list[SecurityFinding],
    suppressed: list[SuppressedFinding],
) -> None:
    # Detect dynamic -c <var> or dynamic --upload-pack=<var>
    for idx, el in enumerate(elts):
        if _py_is_static_str(el) and isinstance(el, ast.Constant) and el.value == "-c":
            if idx + 1 < len(elts) and not _py_is_static_str(elts[idx + 1]):
                _record_finding(
                    findings,
                    suppressed,
                    lines,
                    path=rel,
                    start_line=lineno,
                    end_line=end_lineno,
                    signal="git_option_injection",
                    severity="critical",
                    owasp_class=21,
                    top10="A05",
                    action="add-double-dash-and-allowlist-ref",
                )
                return
        if not _py_is_static_str(el):
            src_seg = ast.unparse(el) if hasattr(ast, "unparse") else ""
            if "--upload-pack" in src_seg:
                _record_finding(
                    findings,
                    suppressed,
                    lines,
                    path=rel,
                    start_line=lineno,
                    end_line=end_lineno,
                    signal="git_option_injection",
                    severity="critical",
                    owasp_class=21,
                    top10="A05",
                    action="add-double-dash-and-allowlist-ref",
                )
                return

    subcmd, arg_start = _py_git_subcommand(elts)
    if subcmd not in GIT_DYNAMIC_SUBCOMMANDS:
        return
    if any(isinstance(el, ast.Starred) for el in elts[arg_start:]):
        return
    # Look for "--" or "--end-of-options" separator before dynamic arguments
    has_sep = False
    has_dynamic_after = False
    for el in elts[arg_start:]:
        if _py_is_static_str(el) and isinstance(el, ast.Constant) and el.value in {"--", "--end-of-options"}:
            has_sep = True
            continue
        if not _py_is_non_flag_arg(el):
            if not has_sep:
                has_dynamic_after = True
                break
    if not has_dynamic_after:
        return
    # For diff/show where git cannot place `--` before revision args, allow verified `rev-parse --verify` guards.
    if subcmd in {"diff", "show"} and has_rev_parse_guard:
        return
    _record_finding(
        findings,
        suppressed,
        lines,
        path=rel,
        start_line=lineno,
        end_line=end_lineno,
        signal="git_option_injection",
        severity="critical",
        owasp_class=21,
        top10="A05",
        action="add-double-dash-and-allowlist-ref",
    )


def _scan_common_file_rules(
    rel: str,
    text: str,
    lines: list[str],
    suffix: str,
    findings: list[SecurityFinding],
    suppressed: list[SuppressedFinding],
) -> None:
    """Apply cross-stack pattern checks (identity/email, webhooks, trackers/CORS/TLS, redaction, HTML/images)."""
    # 9a. unsafeMetadata authorization check
    if UNSAFE_METADATA_RE.search(text) and AUTHZ_TERMS_RE.search(text):
        for idx, line in enumerate(lines, start=1):
            if not _is_comment_line(line, suffix) and UNSAFE_METADATA_RE.search(line):
                _record_finding(
                    findings,
                    suppressed,
                    lines,
                    path=rel,
                    start_line=idx,
                    end_line=idx,
                    signal="client_trusted_identity_or_email_entitlement",
                    severity="high",
                    owasp_class=1,
                    top10="A01",
                    action="derive-identity-from-verified-auth",
                )
                break

    # 9b. Convex args trusting client identity without ctx.auth.getUserIdentity
    if "convex/" in rel and suffix in {".ts", ".js", ".mts", ".cts"}:
        if CONVEX_EXPORT_RE.search(text) and not CONVEX_AUTH_CHECK_RE.search(text):
            for idx, line in enumerate(lines, start=1):
                if not _is_comment_line(line, suffix) and CONVEX_CLIENT_ID_ARGS_RE.search(line):
                    # Ensure it's inside an args block near an exported handler
                    window = "\n".join(lines[max(0, idx - 8):idx])
                    if "args:" in window:
                        _record_finding(
                            findings,
                            suppressed,
                            lines,
                            path=rel,
                            start_line=idx,
                            end_line=idx,
                            signal="client_trusted_identity_or_email_entitlement",
                            severity="high",
                            owasp_class=1,
                            top10="A01",
                            action="derive-identity-from-verified-auth",
                        )
                        break

    # 9c. Entitlement/billing email lookup without verified email check
    if ENTITLEMENT_PATH_RE.search(rel) and not EMAIL_VERIFIED_RE.search(text):
        for idx, line in enumerate(lines, start=1):
            if not _is_comment_line(line, suffix) and EMAIL_LOOKUP_RE.search(line):
                _record_finding(
                    findings,
                    suppressed,
                    lines,
                    path=rel,
                    start_line=idx,
                    end_line=idx,
                    signal="client_trusted_identity_or_email_entitlement",
                    severity="high",
                    owasp_class=1,
                    top10="A01",
                    action="derive-identity-from-verified-auth",
                )
                break

    # 10. Unsigned webhook or Mollie payment callback without API re-query
    if suffix in {".py", ".ts", ".js", ".mts", ".cts"}:
        if WEBHOOK_PATH_RE.search(rel) and not WEBHOOK_VERIFY_RE.search(text) and not MOLLIE_REQUERY_RE.search(text):
            for idx, line in enumerate(lines, start=1):
                if not _is_comment_line(line, suffix) and WEBHOOK_PARSE_RE.search(line):
                    _record_finding(
                        findings,
                        suppressed,
                        lines,
                        path=rel,
                        start_line=idx,
                        end_line=idx,
                        signal="unsigned_webhook_or_payment",
                        severity="high",
                        owasp_class=7,
                        top10="A08",
                        action="verify-signature-or-requery-provider",
                    )
                    break
        elif "mollie" in rel.lower() and not MOLLIE_REQUERY_RE.search(text):
            for idx, line in enumerate(lines, start=1):
                if not _is_comment_line(line, suffix) and MOLLIE_MUTATION_RE.search(line):
                    _record_finding(
                        findings,
                        suppressed,
                        lines,
                        path=rel,
                        start_line=idx,
                        end_line=idx,
                        signal="unsigned_webhook_or_payment",
                        severity="high",
                        owasp_class=7,
                        top10="A08",
                        action="verify-signature-or-requery-provider",
                    )
                    break

    # 13a. Third-party trackers on sensitive routes
    if SENSITIVE_ROUTE_PATH_RE.search(rel):
        for idx, line in enumerate(lines, start=1):
            if not _is_comment_line(line, suffix) and TRACKER_RE.search(line):
                _record_finding(
                    findings,
                    suppressed,
                    lines,
                    path=rel,
                    start_line=idx,
                    end_line=idx,
                    signal="sensitive_page_tracker_or_tls_cors",
                    severity="medium",
                    owasp_class=12,
                    top10="A02",
                    action="remove-trackers-and-harden-headers-tls",
                )
                break

    # 13b. Wildcard CORS with credentials
    if (PY_CORS_WILDCARD_RE.search(text) and PY_CORS_CREDS_RE.search(text)) or (
        JS_CORS_WILDCARD_RE.search(text) and JS_CORS_CREDS_RE.search(text)
    ):
        for idx, line in enumerate(lines, start=1):
            if PY_CORS_WILDCARD_RE.search(line) or JS_CORS_WILDCARD_RE.search(line):
                _record_finding(
                    findings,
                    suppressed,
                    lines,
                    path=rel,
                    start_line=idx,
                    end_line=idx,
                    signal="sensitive_page_tracker_or_tls_cors",
                    severity="high",
                    owasp_class=12,
                    top10="A02",
                    action="remove-trackers-and-harden-headers-tls",
                )
                break

    # 14. Incomplete diagnostic redaction (header-only without JSON-quoted keys)
    if DIAGNOSTIC_PATH_RE.search(rel) and HEADER_REDACT_RE.search(text):
        if not JSON_KEY_PATTERN_RE.search(text) and not JSON_SECRET_KEY_RE.search(text):
            for idx, line in enumerate(lines, start=1):
                if not _is_comment_line(line, suffix) and HEADER_REDACT_RE.search(line):
                    _record_finding(
                        findings,
                        suppressed,
                        lines,
                        path=rel,
                        start_line=idx,
                        end_line=idx,
                        signal="incomplete_diagnostic_redaction",
                        severity="medium",
                        owasp_class=20,
                        top10="A09",
                        action="redact-json-and-query-secrets",
                    )
                    break

    # 6. Remote image auto-load in support/email/markdown/reader viewers
    if SUPPORT_VIEWER_PATH_RE.search(rel) and not REMOTE_IMAGE_GUARD_RE.search(text):
        for idx, line in enumerate(lines, start=1):
            if not _is_comment_line(line, suffix) and HTML_MD_RENDER_RE.search(line):
                _record_finding(
                    findings,
                    suppressed,
                    lines,
                    path=rel,
                    start_line=idx,
                    end_line=idx,
                    signal="remote_image_autoload",
                    severity="medium",
                    owasp_class=10,
                    top10="A05",
                    action="block-or-proxy-remote-images",
                )
                break


def _scan_js_ts_astro_vue(
    rel: str,
    text: str,
    lines: list[str],
    suffix: str,
    findings: list[SecurityFinding],
    suppressed: list[SuppressedFinding],
) -> None:
    is_server = bool(SERVER_PATH_RE.search(rel) or SERVER_IMPORT_RE.search(text))
    has_path_containment = bool(PATH_CONTAINMENT_RE.search(text))
    has_ssrf_guard = bool(SSRF_GUARD_RE.search(text))
    has_child_process = bool(CHILD_PROCESS_IMPORT_RE.search(text))
    is_security_file = bool(SECURITY_FILE_PATH_RE.search(rel))

    for idx, line in enumerate(lines, start=1):
        if _is_comment_line(line, suffix):
            continue

        # 1. Shell command injection in JS/TS
        exec_match = JS_EXEC_RE.search(line)
        if exec_match and (has_child_process or "cp." in line or "childProcess." in line or "child_process." in line):
            arg_part = exec_match.group(2)
            if "${" in arg_part or re.search(r"['\"`]\s*\+|\+\s*['\"`A-Za-z_$]", arg_part):
                _record_finding(
                    findings,
                    suppressed,
                    lines,
                    path=rel,
                    start_line=idx,
                    end_line=idx,
                    signal="shell_command_injection",
                    severity="critical",
                    owasp_class=21,
                    top10="A05",
                    action="use-argv-list-and-separator",
                )

        if CMD_C_RE.search(line) and DYNAMIC_INTERP_RE.search(line):
            _record_finding(
                findings,
                suppressed,
                lines,
                path=rel,
                start_line=idx,
                end_line=idx,
                signal="shell_command_injection",
                severity="critical",
                owasp_class=21,
                top10="A05",
                action="use-argv-list-and-separator",
            )

        # 2. Git option injection in JS/TS spawn/execFile
        if re.search(r"['\"]git['\"]", line):
            if "--upload-pack" in line and ("${" in line or "+" in line):
                _record_finding(
                    findings,
                    suppressed,
                    lines,
                    path=rel,
                    start_line=idx,
                    end_line=idx,
                    signal="git_option_injection",
                    severity="critical",
                    owasp_class=21,
                    top10="A05",
                    action="add-double-dash-and-allowlist-ref",
                )
            elif any(f"'{sub}'" in line or f'"{sub}"' in line for sub in GIT_DYNAMIC_SUBCOMMANDS):
                if "'--'" not in line and '"--"' not in line and "--end-of-options" not in line:
                    # Ensure there is a non-literal dynamic variable argument inside the array
                    arr_match = re.search(r"\[\s*['\"]git['\"][^\]]*\]", line)
                    if arr_match:
                        arr_body = arr_match.group(0)
                        tokens = [tok.strip() for tok in arr_body[1:-1].split(",")[1:]]
                        if any(tok and not (tok[0] in {"'", '"'} and tok[-1] == tok[0]) for tok in tokens):
                            _record_finding(
                                findings,
                                suppressed,
                                lines,
                                path=rel,
                                start_line=idx,
                                end_line=idx,
                                signal="git_option_injection",
                                severity="critical",
                                owasp_class=21,
                                top10="A05",
                                action="add-double-dash-and-allowlist-ref",
                            )

        # 3. Unconfined path access in JS/TS server/API/MCP
        if is_server and not has_path_containment and PATH_PARAM_RE.search(line):
            if re.search(r"\b(?:fs\.\w+|readFile(?:Sync)?|writeFile(?:Sync)?|createReadStream)\s*\(", line):
                _record_finding(
                    findings,
                    suppressed,
                    lines,
                    path=rel,
                    start_line=idx,
                    end_line=idx,
                    signal="unconfined_path_access",
                    severity="critical",
                    owasp_class=21,
                    top10="A01",
                    action="resolve-and-enforce-base-dir",
                )

        # 4. SSRF fetch in server/API/Convex actions
        if is_server and not has_ssrf_guard and JS_FETCH_RE.search(line):
            m_fetch = re.search(r"\bfetch\s*\(([^,)]+)", line)
            if m_fetch:
                arg = m_fetch.group(1).strip()
                is_static_or_anchored = (
                    (arg.startswith(("'", '"')) and arg.endswith(("'", '"')))
                    or bool(re.match(r"^`https?://[^`${}\s]+", arg))
                    or bool(re.match(r"^['\"]https?://[^'\"\s]+['\"]\s*\+", arg))
                    or bool(re.match(r"^`\$\{[A-Z0-9_]+\}", arg))
                )
                if not is_static_or_anchored:
                    _record_finding(
                        findings,
                        suppressed,
                        lines,
                        path=rel,
                        start_line=idx,
                        end_line=idx,
                        signal="ssrf_unvalidated_fetch",
                        severity="high",
                        owasp_class=8,
                        top10="A01",
                        action="validate-url-and-block-private-ips",
                    )

        # 5. Unsafe HTML sink
        sink_match = HTML_SINK_RE.search(line)
        if sink_match:
            expr = next((g for g in sink_match.groups() if g is not None), "").strip()
            is_static_empty_or_literal = bool(
                re.fullmatch(r"(['\"])(?:\\.|(?!\1).)*\1", expr)
            )
            if not is_static_empty_or_literal:
                ctx_window = "\n".join(lines[max(0, idx - 4):min(len(lines), idx + 3)])
                if not SANITIZER_RE.search(ctx_window):
                    _record_finding(
                        findings,
                        suppressed,
                        lines,
                        path=rel,
                        start_line=idx,
                        end_line=idx,
                        signal="unsafe_html_sink",
                        severity="high",
                        owasp_class=10,
                        top10="A05",
                        action="escape-or-sanitize-html",
                    )

        # 13c. Disabled TLS rejectUnauthorized: false
        if re.search(r"\brejectUnauthorized\s*:\s*false\b", line):
            _record_finding(
                findings,
                suppressed,
                lines,
                path=rel,
                start_line=idx,
                end_line=idx,
                signal="sensitive_page_tracker_or_tls_cors",
                severity="high",
                owasp_class=16,
                top10="A02",
                action="remove-trackers-and-harden-headers-tls",
            )

    # 7. Fail-open catch blocks in security-sensitive JS/TS files
    if is_security_file:
        _scan_brace_catch_blocks(rel, lines, findings, suppressed)


def _scan_brace_catch_blocks(
    rel: str,
    lines: list[str],
    findings: list[SecurityFinding],
    suppressed: list[SuppressedFinding],
) -> None:
    """Detect empty or fail-open catch blocks in Dart/JS/TS security files."""
    idx = 0
    while idx < len(lines):
        line = lines[idx]
        if re.search(r"\bcatch\b", line):
            snippet_lines = lines[idx:min(len(lines), idx + 12)]
            snippet = "\n".join(snippet_lines)
            brace_open = snippet.find("{")
            if brace_open != -1:
                depth = 0
                end_pos = -1
                for pos, ch in enumerate(snippet[brace_open:], start=brace_open):
                    if ch == "{":
                        depth += 1
                    elif ch == "}":
                        depth -= 1
                        if depth == 0:
                            end_pos = pos
                            break
                body = snippet[brace_open + 1:end_pos] if end_pos != -1 else snippet[brace_open + 1:]
                stripped_body = re.sub(r"//[^\n]*|/\*[\s\S]*?\*/", "", body).strip()
                if stripped_body == "" or FAIL_OPEN_VALUE_RE.search(stripped_body):
                    _record_finding(
                        findings,
                        suppressed,
                        lines,
                        path=rel,
                        start_line=idx + 1,
                        end_line=idx + 1,
                        signal="fail_open_security_catch",
                        severity="high",
                        owasp_class=16,
                        top10="A10",
                        action="fail-closed-on-error",
                    )
        idx += 1


def _scan_dart(
    rel: str,
    text: str,
    lines: list[str],
    findings: list[SecurityFinding],
    suppressed: list[SuppressedFinding],
) -> None:
    is_security_file = bool(SECURITY_FILE_PATH_RE.search(rel))
    has_secure_storage = bool(DART_SECURE_STORAGE_RE.search(text))

    if is_security_file:
        _scan_brace_catch_blocks(rel, lines, findings, suppressed)

    for idx, line in enumerate(lines, start=1):
        if _is_comment_line(line, ".dart"):
            continue
        if has_secure_storage and DART_DELETE_ALL_RE.search(line):
            _record_finding(
                findings,
                suppressed,
                lines,
                path=rel,
                start_line=idx,
                end_line=idx,
                signal="shared_secure_storage_wipe",
                severity="high",
                owasp_class=16,
                top10="A10",
                action="scope-key-deletion-not-delete-all",
            )
        elif DART_RESET_ON_ERROR_RE.search(line):
            _record_finding(
                findings,
                suppressed,
                lines,
                path=rel,
                start_line=idx,
                end_line=idx,
                signal="shared_secure_storage_wipe",
                severity="high",
                owasp_class=16,
                top10="A10",
                action="scope-key-deletion-not-delete-all",
            )
        if re.search(r"\bbadCertificateCallback\b[^\n]*=>\s*true\b", line):
            _record_finding(
                findings,
                suppressed,
                lines,
                path=rel,
                start_line=idx,
                end_line=idx,
                signal="sensitive_page_tracker_or_tls_cors",
                severity="high",
                owasp_class=16,
                top10="A02",
                action="remove-trackers-and-harden-headers-tls",
            )


def _scan_shell_ps(
    rel: str,
    lines: list[str],
    suffix: str,
    findings: list[SecurityFinding],
    suppressed: list[SuppressedFinding],
) -> None:
    for idx, line in enumerate(lines, start=1):
        if _is_comment_line(line, suffix):
            continue
        if re.match(r"^\s*(?:echo|printf|Write-Output|Write-Host|Write-Verbose)\b", line):
            continue
        if CMD_C_RE.search(line) and DYNAMIC_INTERP_RE.search(line):
            _record_finding(
                findings,
                suppressed,
                lines,
                path=rel,
                start_line=idx,
                end_line=idx,
                signal="shell_command_injection",
                severity="critical",
                owasp_class=21,
                top10="A05",
                action="use-argv-list-and-separator",
            )
        if GIT_UPLOAD_PACK_DYN_RE.search(line) and "git" in line:
            _record_finding(
                findings,
                suppressed,
                lines,
                path=rel,
                start_line=idx,
                end_line=idx,
                signal="git_option_injection",
                severity="critical",
                owasp_class=21,
                top10="A05",
                action="add-double-dash-and-allowlist-ref",
            )
        else:
            git_match = GIT_SHELL_CMD_RE.search(line)
            if git_match:
                subcmd = git_match.group(1)
                rest = git_match.group(2)
                if subcmd in {"clone", "fetch", "pull", "ls-remote"} and "$" in rest and " -- " not in rest and not rest.strip().startswith("-- "):
                    # Skip `git clone ... https://hardcoded-url "$local_dir"` where only the local dir varies.
                    if subcmd == "clone":
                        no_static_prefix = re.sub(r"https?://[^\s\"']+\s+[\"']?\$[A-Za-z_0-9{}]+[\"']?\s*$", "", rest)
                        if "$" not in no_static_prefix:
                            continue
                    _record_finding(
                        findings,
                        suppressed,
                        lines,
                        path=rel,
                        start_line=idx,
                        end_line=idx,
                        signal="git_option_injection",
                        severity="critical",
                        owasp_class=21,
                        top10="A05",
                        action="add-double-dash-and-allowlist-ref",
                    )


def _scan_ci_workflow(
    rel: str,
    text: str,
    lines: list[str],
    findings: list[SecurityFinding],
    suppressed: list[SuppressedFinding],
) -> None:
    """Detect workflow-global secrets, multi-key SSH exposure, unpinned actions, unsafe checkout, and PR target abuse."""
    in_top_env = False
    has_secrets_or_write = bool(WORKFLOW_SECRET_RE.search(text)) or bool(
        re.search(r"^\s*(?:[a-z_-]+\s*:\s*write|permissions\s*:\s*write-all)\b", text, re.MULTILINE)
    )
    has_pr_target = any(PR_TARGET_RE.search(line) for line in lines)
    ssh_secret_hits: dict[str, int] = {}

    for idx, line in enumerate(lines, start=1):
        stripped = line.strip()
        if stripped.startswith("#"):
            continue

        # Track top-level env: block (indent 0 before jobs:)
        if re.match(r"^env\s*:", line):
            in_top_env = True
        elif re.match(r"^[A-Za-z0-9_\"'-]+\s*:", line):
            in_top_env = False

        if in_top_env and WORKFLOW_SECRET_RE.search(line):
            _record_finding(
                findings,
                suppressed,
                lines,
                path=rel,
                start_line=idx,
                end_line=idx,
                signal="ci_secret_or_supply_chain",
                severity="high",
                owasp_class=19,
                top10="A03",
                action="scope-ci-secrets-and-pin-actions",
            )

        for sm in WORKFLOW_SECRET_RE.finditer(line):
            sec_name = sm.group(1)
            if SSH_SECRET_NAME_RE.match(sec_name) and sec_name not in ssh_secret_hits:
                ssh_secret_hits[sec_name] = idx

        # Unpinned third-party action & actions/checkout credential check
        um = USES_ACTION_RE.match(line)
        if um:
            target = um.group(1)
            if not target.startswith("./") and not target.startswith("docker://"):
                if "@" in target:
                    action_repo, ref = target.split("@", 1)
                    if not SHA40_RE.match(ref):
                        _record_finding(
                            findings,
                            suppressed,
                            lines,
                            path=rel,
                            start_line=idx,
                            end_line=idx,
                            signal="ci_secret_or_supply_chain",
                            severity="high",
                            owasp_class=19,
                            top10="A03",
                            action="scope-ci-secrets-and-pin-actions",
                        )
                    if action_repo == "actions/checkout" and has_secrets_or_write:
                        step_indent = len(line) - len(line.lstrip())
                        if line.lstrip().startswith("- "):
                            step_indent += 2
                        has_persist_false = False
                        for step_line in lines[idx:min(len(lines), idx + 25)]:
                            s_strip = step_line.strip()
                            if not s_strip or s_strip.startswith("#"):
                                continue
                            cur_indent = len(step_line) - len(step_line.lstrip())
                            if s_strip.startswith("- ") and cur_indent < step_indent:
                                break
                            if re.match(r"^[A-Za-z0-9_-]+\s*:", step_line) and cur_indent <= 4:
                                break
                            if re.search(r"\bpersist-credentials\s*:\s*false\b", step_line):
                                has_persist_false = True
                                break
                        if not has_persist_false:
                            _record_finding(
                                findings,
                                suppressed,
                                lines,
                                path=rel,
                                start_line=idx,
                                end_line=idx,
                                signal="ci_secret_or_supply_chain",
                                severity="high",
                                owasp_class=19,
                                top10="A03",
                                action="scope-ci-secrets-and-pin-actions",
                            )

        if has_pr_target and PR_HEAD_REF_RE.search(line):
            _record_finding(
                findings,
                suppressed,
                lines,
                path=rel,
                start_line=idx,
                end_line=idx,
                signal="ci_secret_or_supply_chain",
                severity="high",
                owasp_class=19,
                top10="A03",
                action="scope-ci-secrets-and-pin-actions",
            )

    if len(ssh_secret_hits) >= 2:
        second_line = sorted(ssh_secret_hits.values())[1]
        _record_finding(
            findings,
            suppressed,
            lines,
            path=rel,
            start_line=second_line,
            end_line=second_line,
            signal="ci_secret_or_supply_chain",
            severity="high",
            owasp_class=19,
            top10="A03",
            action="scope-ci-secrets-and-pin-actions",
        )


def _find_pkg_line(lines: list[str], pkg: str, fallback_line: int) -> int:
    for idx, line in enumerate(lines, start=1):
        if pkg in line:
            return idx
    return fallback_line


def _extract_mcp_pkg_from_tokens(tokens: list[str]) -> str | None:
    skip_next = False
    for tok in tokens:
        if skip_next:
            skip_next = False
            continue
        if tok in {"--from", "-p", "--package", "-c", "--config"}:
            skip_next = True
            continue
        if tok.startswith("-"):
            continue
        if tok.startswith((".", "/", "~")) or ("=" in tok and not tok.startswith("@") and "==" not in tok):
            continue
        return tok
    return None


def _is_mcp_pkg_pinned(runner: str, pkg: str) -> bool:
    if pkg.endswith(("@latest", "@next")):
        return False
    if runner in {"npx", "bunx"}:
        return bool(SEMVER_NPM_PIN_RE.search(pkg))
    return bool(SEMVER_PY_PIN_RE.search(pkg))


def _walk_mcp_json_nodes(node: Any, out: list[tuple[str, str]]) -> None:
    if isinstance(node, dict):
        cmd = node.get("command")
        args = node.get("args")
        if isinstance(cmd, str):
            cmd_base = Path(cmd).name.lower()
            if cmd_base in {"npx", "uvx", "bunx"} and isinstance(args, list):
                tokens = [str(a) for a in args if isinstance(a, (str, int, float))]
                pkg = _extract_mcp_pkg_from_tokens(tokens)
                if pkg:
                    out.append((cmd_base, pkg))
            else:
                m = MCP_RUNNER_LINE_RE.search(cmd)
                if m:
                    raw_tokens = re.findall(r"[^\s\"']+", m.group(2))
                    pkg = _extract_mcp_pkg_from_tokens(raw_tokens)
                    if pkg:
                        out.append((m.group(1), pkg))
        for val in node.values():
            _walk_mcp_json_nodes(val, out)
    elif isinstance(node, list):
        for item in node:
            _walk_mcp_json_nodes(item, out)


def _scan_mcp_config(
    rel: str,
    text: str,
    lines: list[str],
    findings: list[SecurityFinding],
    suppressed: list[SuppressedFinding],
) -> None:
    if Path(rel).suffix.lower() == ".json":
        try:
            parsed = json.loads(text)
        except json.JSONDecodeError:
            parsed = None
        if parsed is not None:
            invocations: list[tuple[str, str]] = []
            _walk_mcp_json_nodes(parsed, invocations)
            for runner, pkg in invocations:
                if not _is_mcp_pkg_pinned(runner, pkg):
                    line_no = _find_pkg_line(lines, pkg, 1)
                    _record_finding(
                        findings,
                        suppressed,
                        lines,
                        path=rel,
                        start_line=line_no,
                        end_line=line_no,
                        signal="unpinned_mcp_runner",
                        severity="high",
                        owasp_class=22,
                        top10="A03",
                        action="pin-mcp-package-version",
                    )
            return

    for idx, line in enumerate(lines, start=1):
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or stripped.startswith("//"):
            continue
        for match in MCP_RUNNER_LINE_RE.finditer(line):
            runner = match.group(1)
            tail = re.split(r"[;\n&|]", match.group(2), maxsplit=1)[0]
            raw_tokens = re.findall(r"[^\s\"',\[\]{}]+", tail)
            pkg = _extract_mcp_pkg_from_tokens(raw_tokens)
            if not pkg:
                continue
            if not _is_mcp_pkg_pinned(runner, pkg):
                _record_finding(
                    findings,
                    suppressed,
                    lines,
                    path=rel,
                    start_line=idx,
                    end_line=idx,
                    signal="unpinned_mcp_runner",
                    severity="high",
                    owasp_class=22,
                    top10="A03",
                    action="pin-mcp-package-version",
                )


def _scan_repo_supply_chain_hygiene(
    resolved_root: Path,
    findings: list[SecurityFinding],
    suppressed: list[SuppressedFinding],
) -> None:
    """Inspect repo root and first-level surfaces for release-age cooldown and secret-scan guards."""
    surface_dirs: list[Path] = [resolved_root]
    for entry in sorted(resolved_root.iterdir(), key=lambda p: p.name.casefold()):
        if not entry.is_dir():
            continue
        if entry.name in PROBE_IGNORED_PARTS or entry.name.startswith(".") or entry.name in CODE_SKIP_PARTS:
            continue
        if any((entry / m).is_file() for m in ("package.json", "pnpm-lock.yaml", "pyproject.toml", "uv.lock")):
            surface_dirs.append(entry)

    primary_manifest: str | None = None
    has_cooldown = False
    cooldown_candidates = ("pnpm-workspace.yaml", ".npmrc", "package.json", "pyproject.toml", "uv.toml", "renovate.json")

    for sdir in surface_dirs:
        for mname in ("package.json", "pnpm-lock.yaml", "pyproject.toml", "uv.lock"):
            mpath = sdir / mname
            if mpath.is_file() and primary_manifest is None:
                primary_manifest = mpath.relative_to(resolved_root).as_posix()
        for cname in cooldown_candidates:
            cpath = sdir / cname
            if cpath.is_file():
                ctext = cpath.read_text(encoding="utf-8", errors="replace")
                if COOLDOWN_CONFIG_RE.search(ctext):
                    has_cooldown = True

    dependabot = resolved_root / ".github" / "dependabot.yml"
    if dependabot.is_file() and COOLDOWN_CONFIG_RE.search(dependabot.read_text(encoding="utf-8", errors="replace")):
        has_cooldown = True

    if primary_manifest is not None and not has_cooldown:
        mlines = (resolved_root / primary_manifest).read_text(encoding="utf-8", errors="replace").splitlines()
        _record_finding(
            findings,
            suppressed,
            mlines,
            path=primary_manifest,
            start_line=1,
            end_line=1,
            signal="repo_supply_chain_hygiene",
            severity="advisory",
            owasp_class=19,
            top10="A03",
            action="enable-release-age-and-secret-scan",
            sub_signal="missing_release_age_cooldown",
        )

    has_secret_guard = False
    if (resolved_root / ".gitleaks.toml").is_file():
        has_secret_guard = True
    pre_commit = resolved_root / ".pre-commit-config.yaml"
    if pre_commit.is_file() and GITLEAKS_CONFIG_RE.search(pre_commit.read_text(encoding="utf-8", errors="replace")):
        has_secret_guard = True
    wf_dir = resolved_root / ".github" / "workflows"
    if wf_dir.is_dir():
        for wf in wf_dir.iterdir():
            if wf.is_file() and wf.suffix.lower() in {".yml", ".yaml"}:
                if GITLEAKS_CONFIG_RE.search(wf.read_text(encoding="utf-8", errors="replace")):
                    has_secret_guard = True
                    break

    if not has_secret_guard:
        _record_finding(
            findings,
            suppressed,
            [],
            path=".",
            start_line=1,
            end_line=1,
            signal="repo_supply_chain_hygiene",
            severity="advisory",
            owasp_class=19,
            top10="A03",
            action="enable-release-age-and-secret-scan",
            sub_signal="missing_secret_scan_guard",
        )


def scan_file_text(rel: str, text: str) -> tuple[list[SecurityFinding], list[SuppressedFinding]]:
    """Analyze a single relative file's text across all applicable static security rules."""
    findings: list[SecurityFinding] = []
    suppressed: list[SuppressedFinding] = []
    lines = text.splitlines()
    suffix = Path(rel).suffix.lower()

    if _is_workflow_candidate(rel):
        _scan_ci_workflow(rel, text, lines, findings, suppressed)
        return findings, suppressed

    if _is_mcp_candidate(rel):
        _scan_mcp_config(rel, text, lines, findings, suppressed)
        if suffix not in CODE_EXTENSIONS:
            return findings, suppressed

    if not _is_code_sink_candidate(rel):
        return findings, suppressed

    _scan_common_file_rules(rel, text, lines, suffix, findings, suppressed)

    if suffix == ".py":
        _scan_python_code(rel, text, lines, findings, suppressed)
    elif suffix in JS_TS_EXTENSIONS:
        _scan_js_ts_astro_vue(rel, text, lines, suffix, findings, suppressed)
    elif suffix == ".dart":
        _scan_dart(rel, text, lines, findings, suppressed)
    elif suffix in SHELL_EXTENSIONS:
        _scan_shell_ps(rel, lines, suffix, findings, suppressed)

    return findings, suppressed


def _discover_candidate_files(resolved_root: Path, filters: list[Path] | None) -> list[Path]:
    found: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(resolved_root):
        dirnames[:] = sorted(
            d
            for d in dirnames
            if d not in PROBE_IGNORED_PARTS and d not in CODE_SKIP_PARTS and not d.startswith(".csr-")
        )
        cur_dir = Path(dirpath)
        for fname in sorted(filenames):
            fpath = cur_dir / fname
            if fpath.is_symlink():
                continue
            rel = fpath.relative_to(resolved_root).as_posix()
            if not _matches_filter(rel, resolved_root, filters):
                continue
            if _is_code_sink_candidate(rel) or _is_workflow_candidate(rel) or _is_mcp_candidate(rel):
                found.append(fpath)
    return found


def _summarize(findings: list[SecurityFinding], suppressed: list[SuppressedFinding], files_checked: int) -> dict[str, Any]:
    sev_counts = Counter(f.severity for f in findings)
    return {
        "files_checked": files_checked,
        "total_findings": len(findings),
        "critical": sev_counts["critical"],
        "high": sev_counts["high"],
        "medium": sev_counts["medium"],
        "advisory": sev_counts["advisory"],
        "suppressed": len(suppressed),
    }


def _sort_findings(findings: list[SecurityFinding]) -> list[dict[str, Any]]:
    sev_order = {"critical": 0, "high": 1, "medium": 2, "advisory": 3}
    ordered = sorted(
        findings,
        key=lambda f: (sev_order.get(f.severity, 9), f.path, f.start_line, f.signal, f.sub_signal or ""),
    )
    return [f.to_dict() for f in ordered]


def _sort_suppressed(suppressed: list[SuppressedFinding]) -> list[dict[str, Any]]:
    ordered = sorted(suppressed, key=lambda s: (s.path, s.start_line, s.signal))
    return [s.to_dict() for s in ordered]


def run_scan(
    root: str | Path,
    *,
    paths: Iterable[str] | None = None,
) -> dict[str, Any]:
    resolved_root = Path(root).resolve()
    if not resolved_root.is_dir():
        raise ValueError("project root does not exist")
    filters = _normalize_filter_paths(resolved_root, paths)
    files = _discover_candidate_files(resolved_root, filters)

    findings: list[SecurityFinding] = []
    suppressed: list[SuppressedFinding] = []
    for fpath in files:
        rel = fpath.relative_to(resolved_root).as_posix()
        text = fpath.read_text(encoding="utf-8", errors="replace")
        f_items, s_items = scan_file_text(rel, text)
        findings.extend(f_items)
        suppressed.extend(s_items)

    if filters is None:
        _scan_repo_supply_chain_hygiene(resolved_root, findings, suppressed)

    return {
        "schema_version": SCHEMA_VERSION,
        "mode": "scan",
        "project_root_name": resolved_root.name,
        "repository": _repository_identity(resolved_root),
        "summary": _summarize(findings, suppressed, len(files)),
        "findings": _sort_findings(findings),
        "suppressed": _sort_suppressed(suppressed),
    }


def _run_git_lines(root: Path, *args: str) -> list[str]:
    proc = subprocess.run(
        ["git", "-C", str(root), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    return [line.strip().replace("\\", "/") for line in proc.stdout.splitlines() if line.strip()]


def _git_show_text(root: Path, ref: str, rel: str) -> str | None:
    proc = subprocess.run(
        ["git", "-C", str(root), "show", f"{ref}:{rel}"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    return proc.stdout if proc.returncode == 0 else None


def _collect_diff_changed_paths(resolved_root: Path, base: str, head: str | None) -> list[str]:
    try:
        _run_git_lines(resolved_root, "rev-parse", "--verify", base)
        if head is not None:
            _run_git_lines(resolved_root, "rev-parse", "--verify", head)
            raw = _run_git_lines(resolved_root, "diff", "--name-status", "--no-renames", base, head)
        else:
            raw = _run_git_lines(resolved_root, "diff", "--name-status", "--no-renames", base)
        changed: set[str] = set()
        for entry in raw:
            parts = entry.split("\t")
            if len(parts) >= 2 and not parts[0].startswith("D"):
                changed.add(parts[-1])
        if head is None:
            untracked = set(_run_git_lines(resolved_root, "ls-files", "--others", "--exclude-standard"))
            changed |= untracked
        return sorted(changed)
    except (OSError, subprocess.CalledProcessError) as error:
        raise ValueError("git diff failed for supplied ref") from error


def _read_diff_target_text(resolved_root: Path, rel: str, head: str | None) -> str | None:
    if head is not None:
        return _git_show_text(resolved_root, head, rel)
    cur_file = resolved_root / rel
    if cur_file.is_symlink() or not cur_file.is_file():
        return None
    if not cur_file.resolve().is_relative_to(resolved_root):
        return None
    return cur_file.read_text(encoding="utf-8", errors="replace")


def run_diff(
    root: str | Path,
    *,
    base: str = "HEAD",
    head: str | None = None,
    paths: Iterable[str] | None = None,
) -> dict[str, Any]:
    resolved_root = Path(root).resolve()
    if not resolved_root.is_dir():
        raise ValueError("project root does not exist")
    filters = _normalize_filter_paths(resolved_root, paths)
    changed_paths = _collect_diff_changed_paths(resolved_root, base, head)

    new_findings: list[SecurityFinding] = []
    suppressed: list[SuppressedFinding] = []
    files_checked = 0
    manifest_touched = False

    for rel in changed_paths:
        if Path(rel).name in MANIFEST_DIFF_NAMES:
            manifest_touched = True
        if not _matches_filter(rel, resolved_root, filters):
            continue
        if not (_is_code_sink_candidate(rel) or _is_workflow_candidate(rel) or _is_mcp_candidate(rel)):
            continue
        cur_text = _read_diff_target_text(resolved_root, rel, head)
        if cur_text is None:
            continue
        files_checked += 1
        cur_findings, cur_suppressed = scan_file_text(rel, cur_text)

        base_text = _git_show_text(resolved_root, base, rel)
        base_findings = scan_file_text(rel, base_text)[0] if base_text is not None else []
        base_counts: Counter[tuple[str, str, int, str | None]] = Counter(
            (f.path, f.signal, f.owasp_class, f.sub_signal) for f in base_findings
        )
        for item in cur_findings:
            key = (item.path, item.signal, item.owasp_class, item.sub_signal)
            if base_counts[key] > 0:
                base_counts[key] -= 1
                continue
            new_findings.append(item)
        suppressed.extend(cur_suppressed)

    if manifest_touched and head is None and filters is None:
        hyg_findings: list[SecurityFinding] = []
        hyg_suppressed: list[SuppressedFinding] = []
        _scan_repo_supply_chain_hygiene(resolved_root, hyg_findings, hyg_suppressed)
        changed_set = set(changed_paths)
        for item in hyg_findings:
            if item.path in changed_set or item.path == ".":
                new_findings.append(item)
        suppressed.extend(hyg_suppressed)

    return {
        "schema_version": SCHEMA_VERSION,
        "mode": "diff",
        "base": base,
        "head": head or "worktree",
        "project_root_name": resolved_root.name,
        "repository": _repository_identity(resolved_root),
        "summary": _summarize(new_findings, suppressed, files_checked),
        "findings": _sort_findings(new_findings),
        "suppressed": _sort_suppressed(suppressed),
    }


def format_markdown(payload: dict[str, Any]) -> str:
    summary = payload["summary"]
    lines = [
        f"## Security Pattern Probe ({payload['mode']})",
        "",
        f"- Scope: `{payload['project_root_name']}` | Files checked: {summary['files_checked']} | "
        f"Critical: {summary['critical']} | High: {summary['high']} | Medium: {summary['medium']} | "
        f"Advisory: {summary['advisory']} | Suppressed: {summary['suppressed']}",
    ]
    if payload["mode"] == "diff":
        lines.append(f"- Base: `{payload['base']}` | Head: `{payload['head']}`")
    if payload["findings"]:
        lines.extend(["", "### Findings", ""])
        for item in payload["findings"]:
            sub = f" ({item['sub_signal']})" if item.get("sub_signal") else ""
            lines.append(
                f"- `[{item['severity']}]` `{item['signal']}`{sub} `{item['path']}:{item['start_line']}-{item['end_line']}` "
                f"| Class {item['owasp_class']} ({item['top10']}) -> `{item['action']}`"
            )
    if payload["suppressed"]:
        lines.extend(["", "### Suppressed", ""])
        for item in payload["suppressed"]:
            lines.append(
                f"- `{item['signal']}` `{item['path']}:{item['start_line']}` | reason_present={str(item['reason_present']).lower()}"
            )
    return "\n".join(lines) + "\n"


def _should_fail(findings: list[dict[str, Any]], fail_on: str | None) -> bool:
    if fail_on == "critical":
        return any(item["severity"] == "critical" for item in findings)
    if fail_on == "high":
        return any(item["severity"] in {"critical", "high"} for item in findings)
    return False


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-root", type=Path, required=True)
    subparsers = parser.add_subparsers(dest="command", required=True)

    scan_parser = subparsers.add_parser("scan")
    scan_parser.add_argument("--paths", nargs="*")
    scan_parser.add_argument("--format", choices=("json", "markdown"), default="json")
    scan_parser.add_argument("--fail-on", choices=("high", "critical"))

    diff_parser = subparsers.add_parser("diff")
    diff_parser.add_argument("--base", default="HEAD")
    diff_parser.add_argument("--head", default=None)
    diff_parser.add_argument("--paths", nargs="*")
    diff_parser.add_argument("--format", choices=("json", "markdown"), default="json")
    diff_parser.add_argument("--fail-on", choices=("high", "critical"))

    args = parser.parse_args()
    if args.command == "scan":
        payload = run_scan(args.project_root, paths=args.paths)
    else:
        payload = run_diff(args.project_root, base=args.base, head=args.head, paths=args.paths)

    if args.format == "markdown":
        print(format_markdown(payload), end="")
    else:
        print(json.dumps(payload, indent=2, ensure_ascii=False))

    return 1 if _should_fail(payload["findings"], args.fail_on) else 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError, RuntimeError) as error:
        print(json.dumps({"status": "error", "reason": type(error).__name__, "message": str(error)}), file=sys.stderr)
        raise SystemExit(2)
