#!/usr/bin/env python3
"""Zero-dependency deterministic probe for recurring security and supply-chain risks.

Read-only analyzer: emits relative paths, line spans, signal codes, severities,
OWASP class/Top 10 mappings, deterministic 12-hex fingerprints, and fail-closed
scan completeness state — never source bodies, string literals, URLs, secrets,
suppression reasons, or absolute root paths.
"""

from __future__ import annotations

import argparse
import ast
import base64
from collections import Counter
from dataclasses import dataclass, field
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from typing import Any, Iterable

if __package__ in (None, ""):
    _repo_root = str(Path(__file__).resolve().parents[1])
    if _repo_root not in sys.path:
        sys.path.insert(0, _repo_root)

from tools.code_context_graph import IGNORED_PARTS, _repository_identity
from tools.pre_commit_security_gate import (
    FLUTTER_DEFINE_KEY_RE,
    FLUTTER_SECRET_TERMS_RE,
    HARDCODED_SECRET_ASSIGN_RE,
    LIVE_TOKEN_PREFIX_RE,
    PRIVATE_KEY_HEADER_RE,
    SAFE_PUBLIC_KEY_SUFFIX_RE,
    WEB_PUBLIC_ENV_VAR_RE,
    WEB_PUBLIC_SECRET_TERMS_RE,
    _is_placeholder_literal,
)


SCHEMA_VERSION = "1.1"
SELF_REL_PATH = "tools/security_pattern_probe.py"
SELF_REL_PATHS = frozenset({SELF_REL_PATH, "tools/pre_commit_security_gate.py"})

MAX_FILE_BYTES = 2 * 1024 * 1024
MAX_BUNDLE_FILE_BYTES = 10 * 1024 * 1024
MAX_FILES = 10_000
MAX_LEDGER_EVENTS = 1_000

VALID_COMPLETENESS_REASONS = frozenset(
    {
        "syntax_error",
        "json_parse_error",
        "decode_error",
        "oversized_file",
        "symlink_skipped",
        "read_error",
        "filtered_scope",
        "file_count_limit",
    }
)

PROBE_IGNORED_PARTS = IGNORED_PARTS | {
    "target",
    ".next",
    ".turbo",
    ".vercel",
    ".vite",
    ".gradle",
    ".svelte-kit",
    ".wrangler",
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

DEP_CONFIG_FILENAMES = {
    ".npmrc",
    ".yarnrc",
    ".yarnrc.yml",
    "pip.conf",
    "pip.ini",
    "uv.toml",
    "pyproject.toml",
}

CANONICAL_REGISTRIES = {
    "npm": {
        "https://registry.npmjs.org",
        "https://registry.yarnpkg.com",
    },
    "pypi": {
        "https://pypi.org/simple",
        "https://pypi.python.org/simple",
        "https://files.pythonhosted.org",
    },
    "cargo": {
        "crates-io",
        "https://github.com/rust-lang/crates.io-index",
        "sparse+https://index.crates.io",
    },
}

SUPPRESSION_RE = re.compile(r"(?:#|//|--|<!--)\s*sg-security-ok\s*:\s*(.*)$", re.IGNORECASE)
SUPPRESSION_FP_RE = re.compile(r"^\[fp:([0-9a-fA-F]{8,64})\]\s*(.*)$", re.IGNORECASE)

# Rule scoping & indicator regexes
SERVER_PATH_RE = re.compile(
    r"(?:^|/)(?:api|router|routes|endpoint|endpoints|mcp|server|handler|handlers|service|services|action|actions|webhook|webhooks|proxy|fetch|scraper)(?:[/_.-]|$)",
    re.IGNORECASE,
)
SERVER_IMPORT_RE = re.compile(r"\b(?:fastapi|mcp|express|fastify|hono|convex|httpx|requests)\b")
PATH_PARAM_RE = re.compile(
    r"\b(?:local_repo_path|repo_path|file_path|root_path|dir_path|target_path|filepath|localRepoPath|repoPath|filePath|rootPath|dirPath|targetPath)\b"
)
PATH_CONTAINMENT_RE = re.compile(r"\b(?:is_relative_to|relative_to|commonpath|startsWith|startswith)\b")

SSRF_GUARD_RE = re.compile(
    r"\b(?:validate_url|is_safe_url|assertSafeUrl|assert_safe_url|safe_fetch|ip_address|is_private|ALLOWED_HOSTS|allowed_hosts|ALLOWED_DOMAINS|allowed_domains)\b"
)

CMD_C_RE = re.compile(r"\bcmd(?:\.exe)?\s+/c\b", re.IGNORECASE)
DYNAMIC_INTERP_RE = re.compile(r"(?:\$\{|\$[A-Za-z_]|%[A-Za-z_]+%|\{[^}]*\}|\+\s*[A-Za-z_(])")

CHILD_PROCESS_IMPORT_RE = re.compile(r"""['"](?:node:)?child_process['"]""")
JS_EXEC_RE = re.compile(r"\b(?:(?:cp|childProcess|child_process)\.)?(execSync|exec)\s*\(([^;\n]*)")
JS_FN_HEADER_RE = re.compile(
    r"(?:\bfunction\b|=>|\basync\b|^\s*(?:export\s+)?(?:default\s+)?(?:public|private|protected|static|async|get|set)?\s*[A-Za-z_$][\w$]*\s*\([^)]*\)\s*(?::\s*[^{=]+)?\{)"
)
JS_CONTROL_HEADER_RE = re.compile(r"^\s*(?:\}\s*)?(?:if|else|for|while|switch|catch|try|finally)\b")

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
CONVEX_AUTH_HELPER_RE = re.compile(
    r"\b(?:ctx\.auth\.getUserIdentity|requireAuth|assertAuthenticated|getCurrentUser|getAuthUser|getViewer|requireUser|requireViewer|requireOwner|requireMembership|assertAuthorized|ensureAuthenticated)\b"
)
CONVEX_OWNER_CHECK_RE = re.compile(
    r"\b(?:userId|ownerId|clerkId|tenantId|orgId|memberId|subject|tokenIdentifier|createdBy|authorId|isAdmin|role|assertOwner|requireOwner|requireMembership|canAccess|hasAccess|belongsTo)\b"
)
CONVEX_VID_ARG_RE = re.compile(r"\bv\.id\s*\(")
CONVEX_DB_LOOKUP_RE = re.compile(r"\bctx\.db\.(?:get|patch|replace|delete)\s*\(")

CLIENT_FILE_PATH_RE = re.compile(
    r"(?:^|/)(?:components|pages|islands|ui|client|web|app/lib|frontend)/",
    re.IGNORECASE,
)
CLIENT_CRYPTO_API_RE = re.compile(
    r"(?:CryptoJS\.AES\.(?:encrypt|decrypt)|crypto\.subtle\.importKey|\bencrypt\.AES\s*\(|\bEncrypter\s*\(\s*(?:encrypt\.)?AES\b)"
)
CLIENT_CRYPTO_KEY_WINDOW_RE = re.compile(
    r"(?:\b(?:PUBLIC|VITE|NEXT_PUBLIC|EXPO_PUBLIC|NUXT_PUBLIC)_[A-Z0-9_]+\b"
    r"|String\.fromEnvironment\s*\("
    r"|(?:Key\.fromUtf8|Key\.fromBase64|CryptoJS\.enc\.\w+\.parse|TextEncoder\(\)\.encode)\s*\(\s*['\"][^'\"]{6,}['\"]"
    r")"
)
CLIENT_CRYPTO_STRING_LIT_RE = re.compile(r"(['\"])([^'\"]{12,})\1")
STATIC_CRYPTO_ALGO_LITERALS = frozenset(
    {
        "aes-gcm",
        "aes-cbc",
        "aes-ctr",
        "aes-kw",
        "pbkdf2",
        "sha-256",
        "sha-512",
    }
)

SQL_PG_RLS_RELEVANCE_RE = re.compile(
    r"(?:auth\.uid\s*\(|ROW\s+LEVEL\s+SECURITY|CREATE\s+POLICY|\bpublic\.[a-z_]+|SECURITY\s+DEFINER|gen_random_uuid\s*\(|uuid_generate_v4\s*\()",
    re.IGNORECASE,
)
SQL_ENABLE_RLS_RE = re.compile(
    r"\bALTER\s+TABLE\s+(?:IF\s+EXISTS\s+)?(?:ONLY\s+)?(?:([A-Za-z_][A-Za-z0-9_]*|\"[^\"]+\")\.)?(\"?[A-Za-z_][A-Za-z0-9_]*\"?)\s+ENABLE\s+ROW\s+LEVEL\s+SECURITY\b",
    re.IGNORECASE,
)
SQL_CREATE_TABLE_RE = re.compile(
    r"^\s*CREATE\s+(?:(TEMP|TEMPORARY|UNLOGGED)\s+)?TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?(?:([A-Za-z_][A-Za-z0-9_]*|\"[^\"]+\")\.)?(\"?[A-Za-z_][A-Za-z0-9_]*\"?)\b",
    re.IGNORECASE,
)
SQL_CREATE_POLICY_RE = re.compile(r"^\s*CREATE\s+POLICY\b", re.IGNORECASE)
SQL_CREATE_FUNCTION_RE = re.compile(r"^\s*CREATE\s+(?:OR\s+REPLACE\s+)?FUNCTION\b", re.IGNORECASE)

BUNDLE_AUTO_SUBDIRS = ("dist", "build/web", ".output/public", ".vercel/output/static")
BUNDLE_TEXT_EXTENSIONS = frozenset({".js", ".mjs", ".cjs", ".html", ".json"})
BUNDLE_SOURCEMAP_ENDINGS = (".js.map", ".mjs.map", ".cjs.map", ".css.map")
BUNDLE_SERVICE_ROLE_JWT_RE = re.compile(
    r'(?:InJvbGUiOiJzZXJ2aWNlX3JvbGUi|"role"\s*:\s*"service_role")'
)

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

# Dependency source redirection regexes
NPMRC_REGISTRY_RE = re.compile(r"^\s*(?:@[A-Za-z0-9_.-]+:)?registry\s*=\s*(.+?)\s*$")
YARNRC_REGISTRY_RE = re.compile(r"^\s*npmRegistryServer\s*[:=]\s*(.+?)\s*$")
PIPCONF_INDEX_RE = re.compile(r"^\s*(?:extra-)?index-url\s*=\s*(.+?)\s*$", re.IGNORECASE)
TOML_INDEX_URL_RE = re.compile(
    r"^\s*(?:default-index|index-url|extra-index-url)\s*=\s*['\"]([^'\"]+)['\"]",
    re.IGNORECASE,
)
TOML_SOURCE_URL_RE = re.compile(r"^\s*url\s*=\s*['\"]([^'\"]+)['\"]", re.IGNORECASE)
CARGO_REPLACE_RE = re.compile(r"^\s*replace-with\s*=\s*['\"]([^'\"]+)['\"]", re.IGNORECASE)
CARGO_INDEX_RE = re.compile(r"^\s*index\s*=\s*['\"]([^'\"]+)['\"]", re.IGNORECASE)

SHELL_LOG_LINE_RE = re.compile(
    r"^\s*(?:echo|printf|log|info|warn|error|die|doctor_say|Write-Output|Write-Host|Write-Verbose|Write-Warning|Write-SgWarn|Write-SgInfo)\b"
)
SHELL_DEP_ENV_RE = re.compile(
    r"\b(?:(PIP_INDEX_URL|PIP_EXTRA_INDEX_URL|UV_INDEX_URL|UV_EXTRA_INDEX_URL|UV_DEFAULT_INDEX)|(NPM_CONFIG_REGISTRY|YARN_NPM_REGISTRY_SERVER)|(CARGO_REGISTRIES_[A-Z0-9_]+_INDEX))\s*=\s*([^\s;|&]+)"
)
SHELL_NPM_CFG_RE = re.compile(r"\bnpm\s+config\s+set\s+(?:@[A-Za-z0-9_.-]+:)?registry\s+([^\s;|&]+)")
SHELL_YARN_CFG_RE = re.compile(r"\byarn\s+config\s+set\s+npmRegistryServer\s+([^\s;|&]+)")
SHELL_PIP_CFG_RE = re.compile(r"\bpip3?\s+config\s+set\s+(?:global\.)?(?:extra-)?index-url\s+([^\s;|&]+)")
SHELL_PIP_FLAG_RE = re.compile(
    r"\b(?:pip|pip3|uv\s+pip)\s+(?:install|sync|compile)\b[^\n]*--(?:extra-)?index-url(?:\s+|=)([^\s;|&]+)"
)
SHELL_POETRY_ADD_RE = re.compile(r"\bpoetry\s+source\s+add\b[^\n]*?(?:\s+--url(?:\s+|=)|\s+[A-Za-z0-9_.-]+\s+)([^\s;|&-]+)")

# Obfuscated / remote execution regexes
SHELL_CURL_PIPE_RE = re.compile(
    r"\b(?:curl|wget)\b[^|\n]*\|\s*(?:sudo\s+)?(?:env\s+[^|\n]*\s+)?(?:sh|bash|zsh|dash|ksh|python3?|node)\b"
)
PS_REMOTE_IEX_RE = re.compile(
    r"(?:\b(?:irm|iwr|Invoke-RestMethod|Invoke-WebRequest)\b[^|\n;]*\|\s*(?:iex|Invoke-Expression)\b"
    r"|\b(?:iex|Invoke-Expression)\b[^\n]*\b(?:irm|iwr|Invoke-RestMethod|Invoke-WebRequest|DownloadString)\b)"
)
SHELL_DECODE_PIPE_RE = re.compile(
    r"(?:base64\s+(?:-d|--decode)|xxd\s+-r)[^|\n]*\|\s*(?:sudo\s+)?(?:sh|bash|zsh|eval|python3?)\b"
)
PS_ENC_LITERAL_RE = re.compile(
    r"\b(?:powershell|pwsh)(?:\.exe)?\b[^\n]*\s+-[Ee](?:ncoded[Cc]ommand|nc)\s+['\"]?[A-Za-z0-9+/=]{16,}"
)
PS_B64_IEX_RE = re.compile(
    r"FromBase64String\s*\([^\n]*(?:\|\s*(?:iex|Invoke-Expression)\b)|(?:iex|Invoke-Expression)\b[^\n]*FromBase64String\s*\("
)

# JS/TS deserialization and dynamic execution regexes
JS_NODE_SERIALIZE_IMPORT_RE = re.compile(r"""['"]node-serialize['"]""")
JS_NODE_UNSERIALIZE_RE = re.compile(r"\.unserialize\s*\(")
JS_VM_RUN_RE = re.compile(r"\bvm\.runIn(?:New|This)?Context\s*\(([^,)]+)")
JS_YAML_UNSAFE_RE = re.compile(r"\b(?:yaml|jsyaml)\.load\s*\([^)]*(?:DEFAULT_FULL_SCHEMA|UNSAFE)")
JS_EVAL_CALL_RE = re.compile(r"(?<![.\w$])\beval\s*\(([^)]+)\)")
JS_NEW_FUNC_RE = re.compile(r"\bnew\s+Function\s*\(([^)]+)\)")
JS_B64_MARKER_RE = re.compile(r"\b(?:atob\s*\(|Buffer\.from\s*\([^)]*['\"]base64['\"])")

# Python AST call constants
PY_PICKLE_CALLS = {
    "pickle.load",
    "pickle.loads",
    "pickle.Unpickler",
    "_pickle.load",
    "_pickle.loads",
    "cPickle.load",
    "cPickle.loads",
    "cloudpickle.load",
    "cloudpickle.loads",
    "dill.load",
    "dill.loads",
}
PY_MARSHAL_CALLS = {"marshal.load", "marshal.loads"}
PY_SHELVE_CALLS = {"shelve.open"}
PY_YAML_UNSAFE_CALLS = {"yaml.unsafe_load", "yaml.full_load", "yaml.unsafe_load_all", "yaml.full_load_all"}
PY_YAML_SAFE_LOADERS = {"SafeLoader", "CSafeLoader", "BaseLoader", "CBaseLoader"}
PY_HTTP_CALLS = {
    "requests.get",
    "requests.post",
    "requests.put",
    "requests.patch",
    "requests.delete",
    "requests.head",
    "requests.request",
    "httpx.get",
    "httpx.post",
    "httpx.put",
    "httpx.patch",
    "httpx.delete",
    "httpx.head",
    "httpx.request",
    "urllib.request.urlopen",
    "urlopen",
}
PY_DECODER_CALLS = {
    "base64.b64decode",
    "base64.urlsafe_b64decode",
    "base64.b32decode",
    "base64.b16decode",
    "bytes.fromhex",
    "zlib.decompress",
}
PY_PATH_SINKS = {"Path", "pathlib.Path", "open", "os.path.join"}
PY_PATH_IO_METHODS = {
    "read_text",
    "read_bytes",
    "write_text",
    "write_bytes",
    "open",
    "unlink",
    "rmdir",
    "mkdir",
    "iterdir",
    "glob",
    "rglob",
}
SENSITIVE_FILE_LITERAL_RE = re.compile(
    r"(?:\.env(?:\.|$)|\.ssh/|id_rsa|id_ed25519|\.aws/credentials|credentials\.json|\.netrc|\.npmrc|\.pypirc)",
    re.IGNORECASE,
)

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
class CompletenessEvent:
    """Privacy-safe completeness record describing an uninspected or partial boundary."""

    path: str
    reason: str

    def __post_init__(self) -> None:
        if self.reason not in VALID_COMPLETENESS_REASONS:
            raise ValueError(f"unsupported completeness reason: {self.reason}")

    def to_dict(self) -> dict[str, str]:
        return {"path": self.path, "reason": self.reason}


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
    fingerprint: str
    sub_signal: str | None = None
    stale_suppression: bool = False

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
            "fingerprint": self.fingerprint,
        }
        if self.sub_signal:
            payload["sub_signal"] = self.sub_signal
        if self.stale_suppression:
            payload["stale_suppression"] = True
        return payload


@dataclass(frozen=True)
class SuppressedFinding:
    """Privacy-safe suppressed security alert metadata."""

    path: str
    start_line: int
    signal: str
    fingerprint: str
    reason_present: bool = True
    source: str = "inline"
    fingerprint_bound: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "path": self.path,
            "start_line": self.start_line,
            "signal": self.signal,
            "fingerprint": self.fingerprint,
            "reason_present": self.reason_present,
            "source": self.source,
            "fingerprint_bound": self.fingerprint_bound,
        }


def _record_ledger(ledger: list[CompletenessEvent] | None, path: str, reason: str) -> None:
    if ledger is not None:
        ledger.append(CompletenessEvent(path=path, reason=reason))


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
    if rel in SELF_REL_PATHS:
        return False
    p = Path(rel)
    if _has_ignored_part(p.parts):
        return False
    if _is_generated_path(rel) or _is_test_path(rel):
        return False
    return p.suffix.lower() in CODE_EXTENSIONS


def _is_sql_candidate(rel: str) -> bool:
    if rel in SELF_REL_PATHS:
        return False
    p = Path(rel)
    if _has_ignored_part(p.parts) or _is_test_path(rel):
        return False
    return p.suffix.lower() == ".sql"


def _is_workflow_candidate(rel: str) -> bool:
    p = Path(rel)
    if _has_ignored_part(p.parts):
        return False
    return len(p.parts) >= 3 and p.parts[0] == ".github" and p.parts[1] == "workflows" and p.suffix.lower() in {".yml", ".yaml"}


def _is_mcp_candidate(rel: str) -> bool:
    if rel in SELF_REL_PATHS:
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


def _is_dep_config_candidate(rel: str) -> bool:
    if rel in SELF_REL_PATHS:
        return False
    p = Path(rel)
    if _has_ignored_part(p.parts) or _is_test_path(rel):
        return False
    name = p.name.lower()
    if name in DEP_CONFIG_FILENAMES:
        return True
    lower = rel.lower()
    return lower in {".cargo/config", ".cargo/config.toml"} or lower.endswith(("/.cargo/config", "/.cargo/config.toml"))


def _is_supabase_config_candidate(rel: str) -> bool:
    if rel in SELF_REL_PATHS:
        return False
    p = Path(rel)
    if _has_ignored_part(p.parts) or _is_test_path(rel):
        return False
    if p.name.lower() != "config.toml":
        return False
    lower_parts = {part.lower() for part in p.parts[:-1]}
    return "supabase" in lower_parts or "backend" in lower_parts


def _is_any_candidate(rel: str) -> bool:
    return (
        _is_code_sink_candidate(rel)
        or _is_sql_candidate(rel)
        or _is_workflow_candidate(rel)
        or _is_mcp_candidate(rel)
        or _is_dep_config_candidate(rel)
        or _is_supabase_config_candidate(rel)
    )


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


def _compute_finding_fingerprint(
    path: str,
    signal: str,
    sub_signal: str | None,
    lines: list[str],
    start_line: int,
    end_line: int,
) -> str:
    """Compute a deterministic 12-hex SHA-256 fingerprint over normalized span text."""
    if lines and start_line >= 1:
        lo = max(0, start_line - 1)
        hi = min(len(lines), max(start_line, end_line))
        cleaned = [SUPPRESSION_RE.sub("", line).strip() for line in lines[lo:hi]]
        normalized = "\n".join(cleaned)
    else:
        normalized = ""
    raw = f"{SCHEMA_VERSION}|{signal}|{sub_signal or ''}|{path}|{normalized}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:12]


def _parse_inline_suppression(lines: list[str], line_no: int) -> tuple[bool, str | None, bool]:
    """Parse `# sg-security-ok: [fp:<hex>] <reason>` on line_no or line_no-1."""
    for idx in (line_no - 1, line_no - 2):
        if 0 <= idx < len(lines):
            match = SUPPRESSION_RE.search(lines[idx])
            if match:
                raw_reason = re.sub(r"-->\s*$", "", match.group(1)).strip()
                fp_match = SUPPRESSION_FP_RE.match(raw_reason)
                if fp_match:
                    expected_fp = fp_match.group(1).lower()
                    reason = fp_match.group(2).strip()
                    return True, expected_fp, bool(reason)
                return True, None, bool(raw_reason)
    return False, None, False


def load_baseline(baseline_path: Path) -> set[tuple[str, str, str | None, str]]:
    """Load an accepted baseline JSON file into (path, signal, sub_signal, fingerprint) tuples."""
    if not baseline_path.is_file():
        raise ValueError("baseline file does not exist")
    try:
        data = json.loads(baseline_path.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ValueError("invalid baseline JSON file") from error
    if not isinstance(data, dict) or not isinstance(data.get("entries"), list):
        raise ValueError("baseline schema requires an 'entries' list")

    entries: set[tuple[str, str, str | None, str]] = set()
    for item in data["entries"]:
        if not isinstance(item, dict):
            raise ValueError("invalid baseline entry")
        path = item.get("path")
        signal = item.get("signal")
        fingerprint = item.get("fingerprint")
        reason = item.get("reason")
        sub_signal = item.get("sub_signal")
        if not isinstance(path, str) or not path or not isinstance(signal, str) or not signal:
            raise ValueError("baseline entry missing path or signal")
        if not isinstance(fingerprint, str) or not fingerprint:
            raise ValueError("baseline entry missing fingerprint")
        if sub_signal is not None and not isinstance(sub_signal, str):
            raise ValueError("baseline entry invalid sub_signal")
        if not isinstance(reason, str) or not reason.strip():
            continue
        entries.add((path, signal, sub_signal or None, fingerprint.lower()))
    return entries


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
    baseline_entries: set[tuple[str, str, str | None, str]] | None = None,
) -> None:
    bounded_end = max(start_line, end_line)
    fingerprint = _compute_finding_fingerprint(path, signal, sub_signal, lines, start_line, bounded_end)

    marker_found, expected_fp, has_reason = _parse_inline_suppression(lines, start_line)
    stale_suppression = False
    if marker_found and has_reason:
        if expected_fp is None:
            suppressed.append(
                SuppressedFinding(
                    path=path,
                    start_line=start_line,
                    signal=signal,
                    fingerprint=fingerprint,
                    reason_present=True,
                    source="inline",
                    fingerprint_bound=False,
                )
            )
            return
        if expected_fp == fingerprint.lower():
            suppressed.append(
                SuppressedFinding(
                    path=path,
                    start_line=start_line,
                    signal=signal,
                    fingerprint=fingerprint,
                    reason_present=True,
                    source="inline",
                    fingerprint_bound=True,
                )
            )
            return
        stale_suppression = True

    if baseline_entries and (path, signal, sub_signal or None, fingerprint.lower()) in baseline_entries:
        suppressed.append(
            SuppressedFinding(
                path=path,
                start_line=start_line,
                signal=signal,
                fingerprint=fingerprint,
                reason_present=True,
                source="baseline",
                fingerprint_bound=True,
            )
        )
        return

    findings.append(
        SecurityFinding(
            path=path,
            start_line=start_line,
            end_line=bounded_end,
            signal=signal,
            severity=severity,
            owasp_class=owasp_class,
            top10=top10,
            action=action,
            fingerprint=fingerprint,
            sub_signal=sub_signal,
            stale_suppression=stale_suppression,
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
    if suffix in JS_TS_EXTENSIONS | {".dart"} and (
        stripped.startswith("//") or stripped.startswith("/*") or stripped.startswith("*")
    ):
        return True
    return False


# ---------------------------------------------------------------------------
# Python scope-local AST & intra-function taint analysis
# ---------------------------------------------------------------------------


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
    """Return True if arg is a literal string or starts with a non-dash constant prefix."""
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
                if val.value is True or (
                    isinstance(val.value, str) and val.value.lower() in {"unlocked", "allow", "granted", "authenticated"}
                ):
                    return True
            if isinstance(val, ast.Dict):
                for k, v in zip(val.keys, val.values):
                    if isinstance(k, ast.Constant) and str(k.value) in {
                        "unlocked",
                        "hasAccess",
                        "granted",
                        "allow",
                        "authenticated",
                    }:
                        if isinstance(v, ast.Constant) and v.value is True:
                            return True
    return False


@dataclass
class _PyModuleInfo:
    safe_url_vars: set[str] = field(default_factory=set)
    helper_ssrf_guards: set[str] = field(default_factory=set)
    helper_path_guards: set[str] = field(default_factory=set)
    helper_rev_parse_guards: set[str] = field(default_factory=set)


@dataclass
class _PyScopeState:
    safe_url_vars: set[str] = field(default_factory=set)
    taints: dict[str, set[str]] = field(default_factory=dict)
    path_lineages: dict[str, set[str]] = field(default_factory=dict)
    guarded_ssrf_vars: set[str] = field(default_factory=set)
    guarded_path_vars: set[str] = field(default_factory=set)
    scope_has_ssrf_guard: bool = False
    scope_has_path_guard: bool = False
    scope_has_rev_parse_guard: bool = False
    pending_path_sinks: list[tuple[int, int, set[str]]] = field(default_factory=list)


def _collect_py_module_info(tree: ast.Module) -> _PyModuleInfo:
    info = _PyModuleInfo()
    assigned_counts: Counter[str] = Counter()
    module_const_urls: set[str] = set()

    for stmt in tree.body:
        if isinstance(stmt, ast.Assign):
            for tgt in stmt.targets:
                if isinstance(tgt, ast.Name):
                    assigned_counts[tgt.id] += 1
                    if _py_is_safe_prefixed_url(stmt.value):
                        module_const_urls.add(tgt.id)
                    else:
                        module_const_urls.discard(tgt.id)
        elif isinstance(stmt, ast.AnnAssign) and isinstance(stmt.target, ast.Name):
            assigned_counts[stmt.target.id] += 1
            if stmt.value is not None and _py_is_safe_prefixed_url(stmt.value):
                module_const_urls.add(stmt.target.id)
            else:
                module_const_urls.discard(stmt.target.id)

    info.safe_url_vars = {name for name in module_const_urls if assigned_counts[name] == 1}

    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            has_ssrf = bool(SSRF_GUARD_RE.search(node.name))
            has_path = bool(PATH_CONTAINMENT_RE.search(node.name))
            has_rev_parse = False
            has_verify = False
            for sub in ast.walk(node):
                if isinstance(sub, ast.Name) and SSRF_GUARD_RE.fullmatch(sub.id):
                    has_ssrf = True
                elif isinstance(sub, ast.Attribute) and SSRF_GUARD_RE.fullmatch(sub.attr):
                    has_ssrf = True
                if isinstance(sub, ast.Attribute) and sub.attr in {"is_relative_to", "relative_to", "commonpath", "startswith"}:
                    has_path = True
                elif isinstance(sub, ast.Name) and sub.id == "commonpath":
                    has_path = True
                if isinstance(sub, ast.Constant) and isinstance(sub.value, str):
                    if "rev-parse" in sub.value:
                        has_rev_parse = True
                    if "--verify" in sub.value:
                        has_verify = True
            if has_ssrf:
                info.helper_ssrf_guards.add(node.name)
            if has_path:
                info.helper_path_guards.add(node.name)
            if has_rev_parse and has_verify:
                info.helper_rev_parse_guards.add(node.name)
    return info


def _iter_python_scopes(tree: ast.Module) -> Iterable[tuple[list[str], list[ast.stmt]]]:
    """Yield (param_names, body_stmts) for top-level code and each function/method."""
    top_stmts: list[ast.stmt] = []
    fn_nodes: list[ast.FunctionDef | ast.AsyncFunctionDef] = []

    def _collect_from_body(stmts: list[ast.stmt], target_list: list[ast.stmt]) -> None:
        for stmt in stmts:
            if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)):
                fn_nodes.append(stmt)
            elif isinstance(stmt, ast.ClassDef):
                _collect_from_body(stmt.body, target_list)
            else:
                target_list.append(stmt)

    _collect_from_body(tree.body, top_stmts)
    if top_stmts:
        yield [], top_stmts

    idx = 0
    while idx < len(fn_nodes):
        fn = fn_nodes[idx]
        idx += 1
        raw_args = [*fn.args.posonlyargs, *fn.args.args, *fn.args.kwonlyargs]
        if fn.args.vararg is not None:
            raw_args.append(fn.args.vararg)
        if fn.args.kwarg is not None:
            raw_args.append(fn.args.kwarg)
        params = [a.arg for a in raw_args if a.arg not in {"self", "cls"}]
        fn_body: list[ast.stmt] = []
        _collect_from_body(fn.body, fn_body)
        yield params, fn_body


def _py_expr_taints(node: ast.AST, state: _PyScopeState) -> set[str]:
    if isinstance(node, ast.Constant):
        return set()
    if isinstance(node, ast.Name):
        out = set(state.taints.get(node.id, set()))
        if PATH_PARAM_RE.fullmatch(node.id):
            out.add("path_param")
        return out
    if isinstance(node, ast.Attribute):
        dotted = _py_dotted_name(node) or ""
        if dotted == "os.environ":
            return {"env_all"}
        out = _py_expr_taints(node.value, state)
        if PATH_PARAM_RE.fullmatch(node.attr):
            out.add("path_param")
        return out
    if isinstance(node, ast.Subscript):
        if _py_dotted_name(node.value) == "os.environ":
            return {"env_secret"}
        return _py_expr_taints(node.value, state) | _py_expr_taints(node.slice, state)
    if isinstance(node, ast.Call):
        dotted = _py_dotted_name(node.func) or ""
        if dotted in PY_DECODER_CALLS:
            return {"decoded_blob"}
        if dotted == "codecs.decode":
            if any(
                isinstance(a, ast.Constant) and isinstance(a.value, str) and a.value.lower() in {"hex", "base64", "rot_13"}
                for a in node.args[1:]
            ) or any(
                kw.arg == "encoding"
                and isinstance(kw.value, ast.Constant)
                and isinstance(kw.value.value, str)
                and kw.value.value.lower() in {"hex", "base64", "rot_13"}
                for kw in node.keywords
            ):
                return {"decoded_blob"}
        if dotted == "dict" and node.args and _py_dotted_name(node.args[0]) == "os.environ":
            return {"env_all"}
        if dotted == "os.environ.copy":
            return {"env_all"}
        if dotted in {"os.getenv", "os.environ.get"}:
            return {"env_secret"}
        if dotted in {"open", "Path", "pathlib.Path"} or dotted.endswith((".read_text", ".read_bytes", ".read")):
            targets = list(node.args)
            if isinstance(node.func, ast.Attribute):
                targets.append(node.func.value)
            for arg in targets:
                if isinstance(arg, ast.Constant) and isinstance(arg.value, str) and SENSITIVE_FILE_LITERAL_RE.search(arg.value):
                    return {"env_secret"}
        out: set[str] = set()
        if isinstance(node.func, ast.Attribute):
            out |= _py_expr_taints(node.func.value, state)
        for arg in node.args:
            out |= _py_expr_taints(arg, state)
        for kw in node.keywords:
            out |= _py_expr_taints(kw.value, state)
        return out
    if isinstance(node, ast.JoinedStr):
        out = set()
        for val in node.values:
            if isinstance(val, ast.FormattedValue):
                out |= _py_expr_taints(val.value, state)
        return out
    if isinstance(node, ast.BinOp):
        return _py_expr_taints(node.left, state) | _py_expr_taints(node.right, state)
    if isinstance(node, (ast.List, ast.Tuple, ast.Set)):
        out = set()
        for elt in node.elts:
            out |= _py_expr_taints(elt, state)
        return out
    if isinstance(node, ast.Dict):
        out = set()
        for k in node.keys:
            if k is not None:
                out |= _py_expr_taints(k, state)
        for v in node.values:
            out |= _py_expr_taints(v, state)
        return out
    return set()


def _py_expr_is_safe_url(node: ast.AST, state: _PyScopeState) -> bool:
    if _py_is_safe_prefixed_url(node):
        return True
    if isinstance(node, ast.Name):
        return node.id in state.safe_url_vars
    if isinstance(node, ast.JoinedStr) and node.values:
        first = node.values[0]
        if isinstance(first, ast.FormattedValue) and isinstance(first.value, ast.Name):
            return first.value.id in state.safe_url_vars
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        if isinstance(node.left, ast.Name):
            return node.left.id in state.safe_url_vars
    return False


def _py_expr_path_sources(node: ast.AST, state: _PyScopeState) -> set[str]:
    sources: set[str] = set()
    for sub in ast.walk(node):
        if isinstance(sub, ast.Name):
            if PATH_PARAM_RE.fullmatch(sub.id) or sub.id in state.path_lineages:
                sources.add(sub.id)
                sources |= state.path_lineages.get(sub.id, set())
        elif isinstance(sub, ast.Attribute) and PATH_PARAM_RE.fullmatch(sub.attr):
            sources.add(sub.attr)
    return sources


def _py_mark_path_guarded(var_names: set[str], state: _PyScopeState) -> None:
    state.scope_has_path_guard = True
    for name in list(var_names):
        state.guarded_path_vars.add(name)
        state.guarded_path_vars |= state.path_lineages.get(name, set())
    for derived, lineage in state.path_lineages.items():
        if lineage & state.guarded_path_vars:
            state.guarded_path_vars.add(derived)


def _py_eval_guards_in_node(node: ast.AST, state: _PyScopeState, info: _PyModuleInfo) -> None:
    """Detect SSRF, path-containment, and git rev-parse guards inside an expression/statement."""
    has_rev_parse = False
    has_verify = False
    for sub in ast.walk(node):
        if isinstance(sub, ast.Constant) and isinstance(sub.value, str):
            if "rev-parse" in sub.value:
                has_rev_parse = True
            if "--verify" in sub.value:
                has_verify = True
        if isinstance(sub, ast.Name) and SSRF_GUARD_RE.fullmatch(sub.id):
            state.scope_has_ssrf_guard = True
        elif isinstance(sub, ast.Attribute) and SSRF_GUARD_RE.fullmatch(sub.attr):
            state.scope_has_ssrf_guard = True
        elif isinstance(sub, ast.Call):
            dotted = _py_dotted_name(sub.func) or ""
            fn_short = dotted.rsplit(".", 1)[-1]
            if SSRF_GUARD_RE.fullmatch(fn_short) or fn_short in info.helper_ssrf_guards:
                if sub.args and isinstance(sub.args[0], ast.Name):
                    state.guarded_ssrf_vars.add(sub.args[0].id)
                else:
                    state.scope_has_ssrf_guard = True
            if PATH_CONTAINMENT_RE.fullmatch(fn_short) or fn_short in info.helper_path_guards:
                involved: set[str] = set()
                if isinstance(sub.func, ast.Attribute):
                    involved |= _py_expr_path_sources(sub.func.value, state)
                for a in sub.args:
                    involved |= _py_expr_path_sources(a, state)
                _py_mark_path_guarded(involved, state)
            if fn_short in info.helper_rev_parse_guards:
                state.scope_has_rev_parse_guard = True
    if has_rev_parse and has_verify:
        state.scope_has_rev_parse_guard = True


def _py_expr_is_ssrf_guarded(node: ast.AST, state: _PyScopeState, info: _PyModuleInfo) -> bool:
    if state.scope_has_ssrf_guard:
        return True
    if isinstance(node, ast.Name):
        return node.id in state.guarded_ssrf_vars
    if isinstance(node, ast.Call):
        dotted = _py_dotted_name(node.func) or ""
        fn_short = dotted.rsplit(".", 1)[-1]
        if SSRF_GUARD_RE.fullmatch(fn_short) or fn_short in info.helper_ssrf_guards:
            return True
    return False


def _py_is_immediate_path_io(call_node: ast.Call, ancestors: list[ast.AST]) -> bool:
    dotted = _py_dotted_name(call_node.func) or ""
    if dotted == "open":
        return True
    if ancestors:
        parent = ancestors[-1]
        if isinstance(parent, ast.Attribute) and parent.value is call_node and parent.attr in PY_PATH_IO_METHODS:
            return True
        # e.g. Path(x).resolve().read_text()
        if isinstance(parent, ast.Attribute) and parent.attr == "resolve" and len(ancestors) >= 3:
            grand = ancestors[-2]
            if isinstance(grand, ast.Call) and isinstance(ancestors[-3], ast.Attribute):
                if ancestors[-3].attr in PY_PATH_IO_METHODS:
                    return True
    return False


def _check_py_git_argv(
    elts: list[ast.expr],
    rel: str,
    lineno: int,
    end_lineno: int,
    has_rev_parse_guard: bool,
    lines: list[str],
    findings: list[SecurityFinding],
    suppressed: list[SuppressedFinding],
    baseline_entries: set[tuple[str, str, str | None, str]] | None,
) -> None:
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
                    baseline_entries=baseline_entries,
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
                    baseline_entries=baseline_entries,
                )
                return

    subcmd, arg_start = _py_git_subcommand(elts)
    if subcmd not in GIT_DYNAMIC_SUBCOMMANDS:
        return
    if any(isinstance(el, ast.Starred) for el in elts[arg_start:]):
        return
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
        baseline_entries=baseline_entries,
    )


def _inspect_py_expr_sinks(
    expr: ast.AST,
    *,
    rel: str,
    text: str,
    lines: list[str],
    is_server: bool,
    state: _PyScopeState,
    info: _PyModuleInfo,
    findings: list[SecurityFinding],
    suppressed: list[SuppressedFinding],
    baseline_entries: set[tuple[str, str, str | None, str]] | None,
) -> None:
    """Inspect all Call nodes inside a single expression in the current scope state."""
    stack: list[tuple[ast.AST, list[ast.AST]]] = [(expr, [])]
    calls: list[tuple[ast.Call, list[ast.AST]]] = []
    while stack:
        cur, ancestors = stack.pop()
        if isinstance(cur, ast.Call):
            calls.append((cur, ancestors))
        next_anc = [*ancestors, cur]
        for child in ast.iter_child_nodes(cur):
            stack.append((child, next_anc))

    for node, ancestors in reversed(calls):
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
                baseline_entries=baseline_entries,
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
                baseline_entries=baseline_entries,
            )

        # 2. Git option injection (with scope-local rev-parse guard)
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
                        state.scope_has_rev_parse_guard,
                        lines,
                        findings,
                        suppressed,
                        baseline_entries,
                    )

        # 3. Unconfined path access (scope-local and source-variable-aware)
        if is_server and dotted in PY_PATH_SINKS:
            if any(_py_arg_references_path_param(arg) or bool(_py_expr_path_sources(arg, state)) for arg in node.args):
                path_sources: set[str] = set()
                for arg in node.args:
                    path_sources |= _py_expr_path_sources(arg, state)
                is_guarded_now = bool(path_sources and path_sources <= state.guarded_path_vars)
                if not is_guarded_now:
                    if _py_is_immediate_path_io(node, ancestors):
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
                            baseline_entries=baseline_entries,
                        )
                    else:
                        state.pending_path_sinks.append((lineno, end_lineno, path_sources))

        # 4. SSRF unvalidated fetch & 19. Tainted secret exfiltration
        is_http_sink = (
            dotted in PY_HTTP_CALLS
            or (
                ("httpx.AsyncClient" in text or "httpx.Client" in text)
                and dotted.endswith((".get", ".post", ".put", ".patch", ".delete", ".head", ".request"))
            )
        )
        if is_http_sink:
            url_node = None
            url_kw = False
            for kw in node.keywords:
                if kw.arg == "url":
                    url_node = kw.value
                    url_kw = True
                    break
            url_pos_idx: int | None = None
            if url_node is None and node.args:
                url_pos_idx = 1 if dotted.endswith(".request") and len(node.args) > 1 else 0
                url_node = node.args[url_pos_idx]

            url_is_safe = url_node is not None and _py_expr_is_safe_url(url_node, state)
            if is_server and url_node is not None and not url_is_safe and not _py_expr_is_ssrf_guarded(url_node, state, info):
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
                    baseline_entries=baseline_entries,
                )

            # Tainted secret exfiltration (env_all anywhere outbound, or env_secret to non-static URL)
            payload_taints: set[str] = set()
            for idx_a, arg in enumerate(node.args):
                if idx_a != url_pos_idx:
                    payload_taints |= _py_expr_taints(arg, state)
            for kw in node.keywords:
                if not (url_kw and kw.arg == "url"):
                    payload_taints |= _py_expr_taints(kw.value, state)
            if "env_all" in payload_taints:
                _record_finding(
                    findings,
                    suppressed,
                    lines,
                    path=rel,
                    start_line=lineno,
                    end_line=end_lineno,
                    signal="tainted_secret_exfiltration",
                    severity="high",
                    owasp_class=13,
                    top10="A02",
                    action="prevent-secret-exfiltration",
                    sub_signal="env_harvest_outbound",
                    baseline_entries=baseline_entries,
                )
            elif "env_secret" in payload_taints and url_node is not None and not url_is_safe:
                _record_finding(
                    findings,
                    suppressed,
                    lines,
                    path=rel,
                    start_line=lineno,
                    end_line=end_lineno,
                    signal="tainted_secret_exfiltration",
                    severity="high",
                    owasp_class=13,
                    top10="A02",
                    action="prevent-secret-exfiltration",
                    sub_signal="secret_to_dynamic_url",
                    baseline_entries=baseline_entries,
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
                baseline_entries=baseline_entries,
            )

        # 17. Unsafe deserialization (Python)
        deser_sub: str | None = None
        if dotted in PY_PICKLE_CALLS:
            deser_sub = "python_pickle"
        elif dotted in PY_MARSHAL_CALLS:
            deser_sub = "python_marshal"
        elif dotted in PY_SHELVE_CALLS:
            deser_sub = "python_shelve"
        elif dotted in PY_YAML_UNSAFE_CALLS:
            deser_sub = "python_unsafe_yaml"
        elif dotted in {"yaml.load", "yaml.load_all"}:
            loader_node = None
            for kw in node.keywords:
                if kw.arg == "Loader":
                    loader_node = kw.value
                    break
            if loader_node is None and len(node.args) >= 2:
                loader_node = node.args[1]
            loader_name = (_py_dotted_name(loader_node) or "").rsplit(".", 1)[-1] if loader_node else ""
            if loader_name not in PY_YAML_SAFE_LOADERS:
                deser_sub = "python_unsafe_yaml"
        if deser_sub:
            _record_finding(
                findings,
                suppressed,
                lines,
                path=rel,
                start_line=lineno,
                end_line=end_lineno,
                signal="unsafe_deserialization",
                severity="high",
                owasp_class=21,
                top10="A08",
                action="use-safe-loader-or-json",
                sub_signal=deser_sub,
                baseline_entries=baseline_entries,
            )

        # 18. Obfuscated / dynamic eval & decoded payload execution
        if dotted in {"eval", "exec"} and node.args:
            arg0 = node.args[0]
            taints0 = _py_expr_taints(arg0, state)
            if "decoded_blob" in taints0:
                _record_finding(
                    findings,
                    suppressed,
                    lines,
                    path=rel,
                    start_line=lineno,
                    end_line=end_lineno,
                    signal="obfuscated_or_remote_execution",
                    severity="critical",
                    owasp_class=21,
                    top10="A05",
                    action="remove-remote-pipe-and-dynamic-exec",
                    sub_signal="decoded_payload_exec",
                    baseline_entries=baseline_entries,
                )
            elif not _py_is_static_str(arg0):
                _record_finding(
                    findings,
                    suppressed,
                    lines,
                    path=rel,
                    start_line=lineno,
                    end_line=end_lineno,
                    signal="obfuscated_or_remote_execution",
                    severity="high",
                    owasp_class=21,
                    top10="A05",
                    action="remove-remote-pipe-and-dynamic-exec",
                    sub_signal="python_dynamic_eval_exec",
                    baseline_entries=baseline_entries,
                )
        elif dotted.startswith("subprocess.") or dotted in {"os.system", "os.popen", "compile"}:
            call_taints: set[str] = set()
            for a in node.args:
                call_taints |= _py_expr_taints(a, state)
            for kw in node.keywords:
                call_taints |= _py_expr_taints(kw.value, state)
            if "decoded_blob" in call_taints:
                _record_finding(
                    findings,
                    suppressed,
                    lines,
                    path=rel,
                    start_line=lineno,
                    end_line=end_lineno,
                    signal="obfuscated_or_remote_execution",
                    severity="critical",
                    owasp_class=21,
                    top10="A05",
                    action="remove-remote-pipe-and-dynamic-exec",
                    sub_signal="decoded_payload_exec",
                    baseline_entries=baseline_entries,
                )


def _py_assign_target_names(target: ast.AST) -> list[str]:
    names: list[str] = []
    if isinstance(target, ast.Name):
        names.append(target.id)
    elif isinstance(target, (ast.Tuple, ast.List)):
        for elt in target.elts:
            names.extend(_py_assign_target_names(elt))
    return names


def _analyze_python_scope(
    params: list[str],
    stmts: list[ast.stmt],
    *,
    rel: str,
    text: str,
    lines: list[str],
    is_server: bool,
    is_security_file: bool,
    info: _PyModuleInfo,
    findings: list[SecurityFinding],
    suppressed: list[SuppressedFinding],
    baseline_entries: set[tuple[str, str, str | None, str]] | None,
) -> None:
    state = _PyScopeState(safe_url_vars=set(info.safe_url_vars))
    for p in params:
        state.safe_url_vars.discard(p)
        p_taints = {"param"}
        if PATH_PARAM_RE.fullmatch(p):
            p_taints.add("path_param")
            state.path_lineages[p] = {p}
        state.taints[p] = p_taints

    def _walk_stmts(block: list[ast.stmt]) -> None:
        for stmt in block:
            if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                continue

            _py_eval_guards_in_node(stmt, state, info)

            if isinstance(stmt, ast.Assign):
                _inspect_py_expr_sinks(
                    stmt.value,
                    rel=rel,
                    text=text,
                    lines=lines,
                    is_server=is_server,
                    state=state,
                    info=info,
                    findings=findings,
                    suppressed=suppressed,
                    baseline_entries=baseline_entries,
                )
                rhs_safe = _py_expr_is_safe_url(stmt.value, state)
                rhs_taints = _py_expr_taints(stmt.value, state)
                rhs_paths = _py_expr_path_sources(stmt.value, state)
                rhs_is_path_helper = isinstance(stmt.value, ast.Call) and (
                    (_py_dotted_name(stmt.value.func) or "").rsplit(".", 1)[-1] in info.helper_path_guards
                )
                for tgt in stmt.targets:
                    for name in _py_assign_target_names(tgt):
                        if rhs_safe:
                            state.safe_url_vars.add(name)
                        else:
                            state.safe_url_vars.discard(name)
                        t = set(rhs_taints)
                        if PATH_PARAM_RE.fullmatch(name):
                            t.add("path_param")
                        state.taints[name] = t
                        if rhs_paths or PATH_PARAM_RE.fullmatch(name):
                            state.path_lineages[name] = rhs_paths | {name}
                        if rhs_is_path_helper:
                            _py_mark_path_guarded({name} | rhs_paths, state)
            elif isinstance(stmt, ast.AnnAssign):
                if stmt.value is not None:
                    _inspect_py_expr_sinks(
                        stmt.value,
                        rel=rel,
                        text=text,
                        lines=lines,
                        is_server=is_server,
                        state=state,
                        info=info,
                        findings=findings,
                        suppressed=suppressed,
                        baseline_entries=baseline_entries,
                    )
                    if isinstance(stmt.target, ast.Name):
                        name = stmt.target.id
                        if _py_expr_is_safe_url(stmt.value, state):
                            state.safe_url_vars.add(name)
                        else:
                            state.safe_url_vars.discard(name)
                        t = _py_expr_taints(stmt.value, state)
                        if PATH_PARAM_RE.fullmatch(name):
                            t.add("path_param")
                        state.taints[name] = t
                        rhs_paths = _py_expr_path_sources(stmt.value, state)
                        if rhs_paths or PATH_PARAM_RE.fullmatch(name):
                            state.path_lineages[name] = rhs_paths | {name}
            elif isinstance(stmt, ast.AugAssign):
                _inspect_py_expr_sinks(
                    stmt.value,
                    rel=rel,
                    text=text,
                    lines=lines,
                    is_server=is_server,
                    state=state,
                    info=info,
                    findings=findings,
                    suppressed=suppressed,
                    baseline_entries=baseline_entries,
                )
                if isinstance(stmt.target, ast.Name):
                    state.safe_url_vars.discard(stmt.target.id)
                    state.taints.setdefault(stmt.target.id, set()).update(_py_expr_taints(stmt.value, state))
            elif isinstance(stmt, (ast.Expr, ast.Return, ast.Assert, ast.Raise, ast.Delete)):
                val = getattr(stmt, "value", None) or getattr(stmt, "test", None) or getattr(stmt, "exc", None)
                if val is not None:
                    _inspect_py_expr_sinks(
                        val,
                        rel=rel,
                        text=text,
                        lines=lines,
                        is_server=is_server,
                        state=state,
                        info=info,
                        findings=findings,
                        suppressed=suppressed,
                        baseline_entries=baseline_entries,
                    )
            elif isinstance(stmt, ast.If):
                _inspect_py_expr_sinks(
                    stmt.test,
                    rel=rel,
                    text=text,
                    lines=lines,
                    is_server=is_server,
                    state=state,
                    info=info,
                    findings=findings,
                    suppressed=suppressed,
                    baseline_entries=baseline_entries,
                )
                _walk_stmts(stmt.body)
                _walk_stmts(stmt.orelse)
            elif isinstance(stmt, (ast.For, ast.AsyncFor)):
                _inspect_py_expr_sinks(
                    stmt.iter,
                    rel=rel,
                    text=text,
                    lines=lines,
                    is_server=is_server,
                    state=state,
                    info=info,
                    findings=findings,
                    suppressed=suppressed,
                    baseline_entries=baseline_entries,
                )
                _walk_stmts(stmt.body)
                _walk_stmts(stmt.orelse)
            elif isinstance(stmt, ast.While):
                _inspect_py_expr_sinks(
                    stmt.test,
                    rel=rel,
                    text=text,
                    lines=lines,
                    is_server=is_server,
                    state=state,
                    info=info,
                    findings=findings,
                    suppressed=suppressed,
                    baseline_entries=baseline_entries,
                )
                _walk_stmts(stmt.body)
                _walk_stmts(stmt.orelse)
            elif isinstance(stmt, (ast.With, ast.AsyncWith)):
                for item in stmt.items:
                    _inspect_py_expr_sinks(
                        item.context_expr,
                        rel=rel,
                        text=text,
                        lines=lines,
                        is_server=is_server,
                        state=state,
                        info=info,
                        findings=findings,
                        suppressed=suppressed,
                        baseline_entries=baseline_entries,
                    )
                _walk_stmts(stmt.body)
            elif isinstance(stmt, ast.Try) or (hasattr(ast, "TryStar") and isinstance(stmt, ast.TryStar)):
                _walk_stmts(stmt.body)
                for handler in stmt.handlers:
                    if is_security_file and _py_except_is_fail_open(handler):
                        _record_finding(
                            findings,
                            suppressed,
                            lines,
                            path=rel,
                            start_line=handler.lineno,
                            end_line=getattr(handler, "end_lineno", handler.lineno),
                            signal="fail_open_security_catch",
                            severity="high",
                            owasp_class=16,
                            top10="A10",
                            action="fail-closed-on-error",
                            baseline_entries=baseline_entries,
                        )
                    _walk_stmts(handler.body)
                _walk_stmts(stmt.orelse)
                _walk_stmts(stmt.finalbody)
            elif hasattr(ast, "Match") and isinstance(stmt, ast.Match):
                for case in stmt.cases:
                    _walk_stmts(case.body)

    _walk_stmts(stmts)

    # Flush deferred Path/os.path.join constructions whose path vars were never guarded in this scope
    for lineno, end_lineno, path_sources in state.pending_path_sinks:
        if not (path_sources and path_sources <= state.guarded_path_vars):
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
                baseline_entries=baseline_entries,
            )


def _scan_python_code(
    rel: str,
    text: str,
    lines: list[str],
    findings: list[SecurityFinding],
    suppressed: list[SuppressedFinding],
    *,
    ledger: list[CompletenessEvent] | None = None,
    baseline_entries: set[tuple[str, str, str | None, str]] | None = None,
) -> None:
    is_server = bool(SERVER_PATH_RE.search(rel) or SERVER_IMPORT_RE.search(text))
    is_security_file = bool(SECURITY_FILE_PATH_RE.search(rel))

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
                baseline_entries=baseline_entries,
            )

    try:
        tree = ast.parse(text)
    except SyntaxError:
        _record_ledger(ledger, rel, "syntax_error")
        return

    info = _collect_py_module_info(tree)
    for params, stmts in _iter_python_scopes(tree):
        _analyze_python_scope(
            params,
            stmts,
            rel=rel,
            text=text,
            lines=lines,
            is_server=is_server,
            is_security_file=is_security_file,
            info=info,
            findings=findings,
            suppressed=suppressed,
            baseline_entries=baseline_entries,
        )


# ---------------------------------------------------------------------------
# Cross-stack & JS/TS/Astro/Vue block-scoped scanners
# ---------------------------------------------------------------------------


def _compute_js_function_blocks(lines: list[str]) -> list[tuple[int, int]]:
    """Return 0-based (start_line, end_line) spans of function/method/arrow blocks."""
    stack: list[tuple[int, bool]] = []
    blocks: list[tuple[int, int]] = []
    in_block_comment = False

    for line_idx, line in enumerate(lines):
        i = 0
        n = len(line)
        in_str: str | None = None
        while i < n:
            ch = line[i]
            nxt = line[i + 1] if i + 1 < n else ""
            if in_block_comment:
                if ch == "*" and nxt == "/":
                    in_block_comment = False
                    i += 2
                    continue
                i += 1
                continue
            if in_str is not None:
                if ch == "\\":
                    i += 2
                    continue
                if ch == in_str:
                    in_str = None
                i += 1
                continue
            if ch == "/" and nxt == "/":
                break
            if ch == "/" and nxt == "*":
                in_block_comment = True
                i += 2
                continue
            if ch in {"'", '"', "`"}:
                in_str = ch
                i += 1
                continue
            if ch == "{":
                header = line if line.strip() != "{" or line_idx == 0 else lines[line_idx - 1]
                is_fn = not JS_CONTROL_HEADER_RE.search(header) and bool(JS_FN_HEADER_RE.search(header))
                stack.append((line_idx, is_fn))
            elif ch == "}" and stack:
                start_idx, is_fn = stack.pop()
                if is_fn:
                    blocks.append((start_idx, line_idx))
            i += 1
    return blocks


def _js_block_prefix_text(lines: list[str], line_idx_0: int, fn_blocks: list[tuple[int, int]]) -> str:
    """Return enclosing function block prefix up to line_idx_0, or top-level code excluding sibling functions."""
    containing = [(s, e) for s, e in fn_blocks if s <= line_idx_0 <= e]
    if containing:
        start, _ = min(containing, key=lambda span: span[1] - span[0])
        return "\n".join(lines[start : line_idx_0 + 1])

    fn_lines: set[int] = set()
    for s, e in fn_blocks:
        fn_lines.update(range(s, e + 1))
    top = [lines[i] for i in range(line_idx_0 + 1) if i not in fn_lines or i == line_idx_0]
    return "\n".join(top)


def _enclosing_convex_export_range(lines: list[str], line_idx_0: int) -> tuple[int, int]:
    """Return 0-based (start, end_exclusive) range of enclosing Convex public export."""
    start = 0
    for i in range(line_idx_0, -1, -1):
        if CONVEX_EXPORT_RE.search(lines[i]):
            start = i
            break
    end = min(len(lines), line_idx_0 + 25)
    for i in range(line_idx_0 + 1, len(lines)):
        if re.match(r"^\s*export\s+", lines[i]):
            end = i
            break
    return start, end


def _enclosing_convex_export_text(lines: list[str], line_idx_0: int) -> str:
    """Return text of the enclosing `export const ... = query|mutation|action(...)` block."""
    start, end = _enclosing_convex_export_range(lines, line_idx_0)
    return "\n".join(lines[start:end])


def _iter_convex_public_exports(lines: list[str]) -> list[tuple[int, str]]:
    """Return list of (1-based start_line, block_text) for public Convex exports."""
    exports: list[tuple[int, str]] = []
    n = len(lines)
    idx = 0
    while idx < n:
        match = CONVEX_EXPORT_RE.search(lines[idx])
        if not match:
            idx += 1
            continue
        start_idx = idx
        paren_depth = 0
        started = False
        in_block_comment = False
        end_idx = n - 1
        for cur in range(start_idx, n):
            line = lines[cur]
            if cur > start_idx and not started and re.match(r"^\s*export\s+", line):
                end_idx = cur - 1
                break
            pos = match.end() - 1 if cur == start_idx else 0
            in_str: str | None = None
            length = len(line)
            while pos < length:
                ch = line[pos]
                nxt = line[pos + 1] if pos + 1 < length else ""
                if in_block_comment:
                    if ch == "*" and nxt == "/":
                        in_block_comment = False
                        pos += 2
                        continue
                    pos += 1
                    continue
                if in_str is not None:
                    if ch == "\\":
                        pos += 2
                        continue
                    if ch == in_str:
                        in_str = None
                    pos += 1
                    continue
                if ch == "/" and nxt == "/":
                    break
                if ch == "/" and nxt == "*":
                    in_block_comment = True
                    pos += 2
                    continue
                if ch in {"'", '"', "`"}:
                    in_str = ch
                    pos += 1
                    continue
                if ch == "(":
                    paren_depth += 1
                    started = True
                elif ch == ")":
                    if paren_depth > 0:
                        paren_depth -= 1
                        if started and paren_depth == 0:
                            end_idx = cur
                            break
                pos += 1
            if started and paren_depth == 0:
                break
        exports.append((start_idx + 1, "\n".join(lines[start_idx : end_idx + 1])))
        idx = end_idx + 1
    return exports


def _window_has_client_crypto_secret_key(window_text: str) -> bool:
    if CLIENT_CRYPTO_KEY_WINDOW_RE.search(window_text):
        return True
    for match in CLIENT_CRYPTO_STRING_LIT_RE.finditer(window_text):
        val = match.group(2)
        if val.lower() in STATIC_CRYPTO_ALGO_LITERALS or _is_placeholder_literal(val):
            continue
        return True
    return False


def _has_structured_dict_redaction(text: str) -> bool:
    """Return True when the module implements recursive dict/Mapping secret key redaction."""
    has_mapping_walk = bool(
        re.search(
            r"\b(?:isinstance\s*\([^,]+,\s*(?:\(\s*)?(?:collections\.abc\.)?(?:Mapping|dict)\b|\.items\s*\(\s*\))",
            text,
        )
    )
    if not has_mapping_walk:
        return False
    covered = 0
    for key_group in (
        r"['\"](?:api_key|apiKey)['\"]",
        r"['\"](?:secret|client_secret)['\"]",
        r"['\"](?:password|passwd)['\"]",
        r"['\"](?:access_token|refresh_token|token)['\"]",
    ):
        if re.search(key_group, text):
            covered += 1
    return covered >= 3


def _scan_common_file_rules(
    rel: str,
    text: str,
    lines: list[str],
    suffix: str,
    findings: list[SecurityFinding],
    suppressed: list[SuppressedFinding],
    *,
    baseline_entries: set[tuple[str, str, str | None, str]] | None = None,
) -> None:
    """Apply cross-stack pattern checks (identity/email, webhooks, trackers/CORS/TLS, redaction, HTML/images)."""
    fn_blocks = _compute_js_function_blocks(lines) if suffix in JS_TS_EXTENSIONS else []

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
                    baseline_entries=baseline_entries,
                )
                break

    # 9b. Convex args trusting client identity without ctx.auth.getUserIdentity in the same export block
    flagged_9b_starts: set[int] = set()
    if "convex/" in rel and suffix in {".ts", ".js", ".mts", ".cts"} and CONVEX_EXPORT_RE.search(text):
        for idx, line in enumerate(lines, start=1):
            if not _is_comment_line(line, suffix) and CONVEX_CLIENT_ID_ARGS_RE.search(line):
                window = "\n".join(lines[max(0, idx - 8) : idx])
                if "args:" in window:
                    exp_start, exp_end = _enclosing_convex_export_range(lines, idx - 1)
                    export_block = "\n".join(lines[exp_start:exp_end])
                    if not CONVEX_AUTH_CHECK_RE.search(export_block):
                        flagged_9b_starts.add(exp_start + 1)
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
                            baseline_entries=baseline_entries,
                        )
                        break

        for exp_start_line, exp_block in _iter_convex_public_exports(lines):
            if exp_start_line in flagged_9b_starts:
                continue
            has_vid = bool(CONVEX_VID_ARG_RE.search(exp_block))
            has_db_lookup = bool(CONVEX_DB_LOOKUP_RE.search(exp_block))
            if not (has_vid or has_db_lookup):
                continue
            has_auth = bool(CONVEX_AUTH_HELPER_RE.search(exp_block))
            if not has_auth:
                _record_finding(
                    findings,
                    suppressed,
                    lines,
                    path=rel,
                    start_line=exp_start_line,
                    end_line=exp_start_line,
                    signal="client_trusted_identity_or_email_entitlement",
                    severity="high",
                    owasp_class=1,
                    top10="A01",
                    action="enforce-auth-and-owner-check",
                    sub_signal="convex_public_id_without_auth",
                    baseline_entries=baseline_entries,
                )
            elif has_db_lookup and not CONVEX_OWNER_CHECK_RE.search(exp_block):
                _record_finding(
                    findings,
                    suppressed,
                    lines,
                    path=rel,
                    start_line=exp_start_line,
                    end_line=exp_start_line,
                    signal="client_trusted_identity_or_email_entitlement",
                    severity="high",
                    owasp_class=1,
                    top10="A01",
                    action="verify-document-ownership-and-add-two-account-test",
                    sub_signal="convex_id_lookup_missing_owner_check",
                    baseline_entries=baseline_entries,
                )

    # 9c. Entitlement/billing email lookup without verified email check
    if ENTITLEMENT_PATH_RE.search(rel):
        for idx, line in enumerate(lines, start=1):
            if not _is_comment_line(line, suffix) and EMAIL_LOOKUP_RE.search(line):
                scope_text = _js_block_prefix_text(lines, idx - 1, fn_blocks) if fn_blocks else text
                if not EMAIL_VERIFIED_RE.search(scope_text):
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
                        baseline_entries=baseline_entries,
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
                        baseline_entries=baseline_entries,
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
                        baseline_entries=baseline_entries,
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
                    baseline_entries=baseline_entries,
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
                    baseline_entries=baseline_entries,
                )
                break

    # 14. Incomplete diagnostic redaction (header-only without JSON-quoted keys or recursive dict redaction)
    if DIAGNOSTIC_PATH_RE.search(rel) and HEADER_REDACT_RE.search(text):
        if (
            not JSON_KEY_PATTERN_RE.search(text)
            and not JSON_SECRET_KEY_RE.search(text)
            and not _has_structured_dict_redaction(text)
        ):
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
                        baseline_entries=baseline_entries,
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
                    baseline_entries=baseline_entries,
                )
                break

    # 19. Client-exposed secrets, hardcoded encryption keys, and client-side symmetric crypto
    is_server_file = bool(
        SERVER_PATH_RE.search(rel)
        or "convex/" in rel
        or rel.startswith(("api/", "server/", "cli/", "tools/"))
        or "/api/" in rel
        or "/server/" in rel
        or suffix == ".py"
    )
    is_client_crypto_candidate = (not is_server_file) and (
        suffix in {".astro", ".vue", ".dart"} or bool(CLIENT_FILE_PATH_RE.search(rel))
    )
    for idx, line in enumerate(lines, start=1):
        if _is_comment_line(line, suffix):
            continue

        flagged_pub_env = False
        for match in WEB_PUBLIC_ENV_VAR_RE.finditer(line):
            var_name = match.group(1)
            if SAFE_PUBLIC_KEY_SUFFIX_RE.search(var_name):
                continue
            if WEB_PUBLIC_SECRET_TERMS_RE.search(var_name):
                _record_finding(
                    findings,
                    suppressed,
                    lines,
                    path=rel,
                    start_line=idx,
                    end_line=idx,
                    signal="client_exposed_secret_or_encryption_key",
                    severity="critical",
                    owasp_class=13,
                    top10="A02",
                    action="move-secret-and-encryption-to-server",
                    sub_signal="client_public_env_secret",
                    baseline_entries=baseline_entries,
                )
                flagged_pub_env = True
                break
        if not flagged_pub_env:
            for match in FLUTTER_DEFINE_KEY_RE.finditer(line):
                var_name = match.group(1) or match.group(2) or ""
                if not var_name or SAFE_PUBLIC_KEY_SUFFIX_RE.search(var_name):
                    continue
                if FLUTTER_SECRET_TERMS_RE.search(var_name):
                    _record_finding(
                        findings,
                        suppressed,
                        lines,
                        path=rel,
                        start_line=idx,
                        end_line=idx,
                        signal="client_exposed_secret_or_encryption_key",
                        severity="critical",
                        owasp_class=13,
                        top10="A02",
                        action="move-secret-and-encryption-to-server",
                        sub_signal="client_public_env_secret",
                        baseline_entries=baseline_entries,
                    )
                    break

        if PRIVATE_KEY_HEADER_RE.search(line) or LIVE_TOKEN_PREFIX_RE.search(line):
            _record_finding(
                findings,
                suppressed,
                lines,
                path=rel,
                start_line=idx,
                end_line=idx,
                signal="client_exposed_secret_or_encryption_key",
                severity="critical",
                owasp_class=13,
                top10="A02",
                action="move-secret-and-encryption-to-server",
                sub_signal="hardcoded_encryption_or_secret_key",
                baseline_entries=baseline_entries,
            )
        else:
            for match in HARDCODED_SECRET_ASSIGN_RE.finditer(line):
                if not _is_placeholder_literal(match.group(2)):
                    _record_finding(
                        findings,
                        suppressed,
                        lines,
                        path=rel,
                        start_line=idx,
                        end_line=idx,
                        signal="client_exposed_secret_or_encryption_key",
                        severity="critical",
                        owasp_class=13,
                        top10="A02",
                        action="move-secret-and-encryption-to-server",
                        sub_signal="hardcoded_encryption_or_secret_key",
                        baseline_entries=baseline_entries,
                    )
                    break

        if is_client_crypto_candidate and CLIENT_CRYPTO_API_RE.search(line):
            win_lines = [
                ln
                for ln in lines[max(0, idx - 4) : min(len(lines), idx + 3)]
                if not _is_comment_line(ln, suffix)
            ]
            if _window_has_client_crypto_secret_key("\n".join(win_lines)):
                _record_finding(
                    findings,
                    suppressed,
                    lines,
                    path=rel,
                    start_line=idx,
                    end_line=idx,
                    signal="client_exposed_secret_or_encryption_key",
                    severity="critical",
                    owasp_class=13,
                    top10="A02",
                    action="move-secret-and-encryption-to-server",
                    sub_signal="client_side_symmetric_crypto",
                    baseline_entries=baseline_entries,
                )


def _scan_js_ts_astro_vue(
    rel: str,
    text: str,
    lines: list[str],
    suffix: str,
    findings: list[SecurityFinding],
    suppressed: list[SuppressedFinding],
    *,
    baseline_entries: set[tuple[str, str, str | None, str]] | None = None,
) -> None:
    is_server = bool(SERVER_PATH_RE.search(rel) or SERVER_IMPORT_RE.search(text))
    has_child_process = bool(CHILD_PROCESS_IMPORT_RE.search(text))
    has_node_serialize = bool(JS_NODE_SERIALIZE_IMPORT_RE.search(text))
    is_security_file = bool(SECURITY_FILE_PATH_RE.search(rel))
    fn_blocks = _compute_js_function_blocks(lines)

    for idx, line in enumerate(lines, start=1):
        if _is_comment_line(line, suffix):
            continue

        block_prefix = _js_block_prefix_text(lines, idx - 1, fn_blocks)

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
                    baseline_entries=baseline_entries,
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
                baseline_entries=baseline_entries,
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
                    baseline_entries=baseline_entries,
                )
            elif any(f"'{sub}'" in line or f'"{sub}"' in line for sub in GIT_DYNAMIC_SUBCOMMANDS):
                if "'--'" not in line and '"--"' not in line and "--end-of-options" not in line:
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
                                baseline_entries=baseline_entries,
                            )

        # 3. Unconfined path access in JS/TS server/API/MCP (enclosing block scoped!)
        if is_server and PATH_PARAM_RE.search(line):
            if re.search(r"\b(?:fs\.\w+|readFile(?:Sync)?|writeFile(?:Sync)?|createReadStream)\s*\(", line):
                if not PATH_CONTAINMENT_RE.search(block_prefix):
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
                        baseline_entries=baseline_entries,
                    )

        # 4. SSRF fetch in server/API/Convex actions (enclosing block scoped!)
        if is_server and re.search(r"\bfetch\s*\(", line):
            m_fetch = re.search(r"\bfetch\s*\(([^,)]+)", line)
            if m_fetch:
                arg = m_fetch.group(1).strip()
                is_static_or_anchored = (
                    (arg.startswith(("'", '"')) and arg.endswith(("'", '"')))
                    or bool(re.match(r"^`https?://[^`${}\s]+", arg))
                    or bool(re.match(r"^['\"]https?://[^'\"\s]+['\"]\s*\+", arg))
                    or bool(re.match(r"^`\$\{[A-Z0-9_]+\}", arg))
                )
                if not is_static_or_anchored and not SSRF_GUARD_RE.search(block_prefix):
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
                        baseline_entries=baseline_entries,
                    )

        # 5. Unsafe HTML sink
        sink_match = HTML_SINK_RE.search(line)
        if sink_match:
            expr = next((g for g in sink_match.groups() if g is not None), "").strip()
            is_static_empty_or_literal = bool(re.fullmatch(r"(['\"])(?:\\.|(?!\1).)*\1", expr))
            if not is_static_empty_or_literal:
                ctx_window = "\n".join(lines[max(0, idx - 4) : min(len(lines), idx + 3)])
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
                        baseline_entries=baseline_entries,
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
                baseline_entries=baseline_entries,
            )

        # 17. Unsafe deserialization (JS/TS)
        vm_match = JS_VM_RUN_RE.search(line)
        is_vm_dynamic = bool(vm_match) and not re.fullmatch(r"\s*(['\"]).*\1\s*", vm_match.group(1))
        if (has_node_serialize and JS_NODE_UNSERIALIZE_RE.search(line)) or is_vm_dynamic or JS_YAML_UNSAFE_RE.search(line):
            _record_finding(
                findings,
                suppressed,
                lines,
                path=rel,
                start_line=idx,
                end_line=idx,
                signal="unsafe_deserialization",
                severity="high",
                owasp_class=21,
                top10="A08",
                action="use-safe-loader-or-json",
                sub_signal="js_unsafe_deserialization",
                baseline_entries=baseline_entries,
            )

        # 18. Dynamic eval() / new Function() in JS/TS
        eval_m = JS_EVAL_CALL_RE.search(line)
        func_m = JS_NEW_FUNC_RE.search(line)
        dyn_match = eval_m or func_m
        if dyn_match:
            arg_txt = dyn_match.group(1).strip()
            if not re.fullmatch(r"(['\"])(?:\\.|(?!\1).)*\1", arg_txt):
                is_obfuscated = bool(JS_B64_MARKER_RE.search(block_prefix))
                _record_finding(
                    findings,
                    suppressed,
                    lines,
                    path=rel,
                    start_line=idx,
                    end_line=idx,
                    signal="obfuscated_or_remote_execution",
                    severity="critical" if is_obfuscated else "high",
                    owasp_class=21,
                    top10="A05",
                    action="remove-remote-pipe-and-dynamic-exec",
                    sub_signal="js_obfuscated_exec" if is_obfuscated else "js_dynamic_eval",
                    baseline_entries=baseline_entries,
                )

    # 7. Fail-open catch blocks in security-sensitive JS/TS files
    if is_security_file:
        _scan_brace_catch_blocks(rel, lines, findings, suppressed, baseline_entries=baseline_entries)


def _scan_brace_catch_blocks(
    rel: str,
    lines: list[str],
    findings: list[SecurityFinding],
    suppressed: list[SuppressedFinding],
    *,
    baseline_entries: set[tuple[str, str, str | None, str]] | None = None,
) -> None:
    """Detect empty or fail-open catch blocks in Dart/JS/TS security files."""
    idx = 0
    while idx < len(lines):
        line = lines[idx]
        if re.search(r"\bcatch\b", line):
            snippet_lines = lines[idx : min(len(lines), idx + 12)]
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
                body = snippet[brace_open + 1 : end_pos] if end_pos != -1 else snippet[brace_open + 1 :]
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
                        baseline_entries=baseline_entries,
                    )
        idx += 1


def _scan_dart(
    rel: str,
    text: str,
    lines: list[str],
    findings: list[SecurityFinding],
    suppressed: list[SuppressedFinding],
    *,
    baseline_entries: set[tuple[str, str, str | None, str]] | None = None,
) -> None:
    is_security_file = bool(SECURITY_FILE_PATH_RE.search(rel))
    has_secure_storage = bool(DART_SECURE_STORAGE_RE.search(text))

    if is_security_file:
        _scan_brace_catch_blocks(rel, lines, findings, suppressed, baseline_entries=baseline_entries)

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
                baseline_entries=baseline_entries,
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
                baseline_entries=baseline_entries,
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
                baseline_entries=baseline_entries,
            )


# ---------------------------------------------------------------------------
# Dependency source redirection, Shell/PS, CI, MCP, & repo hygiene
# ---------------------------------------------------------------------------


def _is_canonical_registry_dest(ecosystem: str, raw_dest: str) -> tuple[bool, bool]:
    """Return (is_canonical, is_dynamic_or_unresolved)."""
    cleaned = raw_dest.strip().strip("'\"").rstrip(";,")
    if not cleaned or cleaned.lower() in {"false", "null", "none"}:
        return True, False
    if "$" in cleaned or "%" in cleaned or "{{" in cleaned:
        return False, True
    if "@" in cleaned and "://" in cleaned:
        # Userinfo in registry URL is never canonical
        return False, False
    normalized = cleaned.lower().rstrip("/")
    return normalized in CANONICAL_REGISTRIES.get(ecosystem, set()), False


def _scan_shell_command_line(
    rel: str,
    lines: list[str],
    idx: int,
    line: str,
    findings: list[SecurityFinding],
    suppressed: list[SuppressedFinding],
    *,
    baseline_entries: set[tuple[str, str, str | None, str]] | None = None,
) -> None:
    """Shared shell/PowerShell/workflow-run line scanner for redirection & remote/obfuscated exec."""
    if SHELL_LOG_LINE_RE.match(line):
        # Preserve unquoted pipes (e.g. `echo "<b64>" | base64 -d | sh`) while ignoring quoted guidance text.
        line = re.sub(r'"(?:\\.|[^"\\])*"|\'[^\']*\'', '""', line)

    # 16. Runtime dependency source redirection
    redirect_checks: list[tuple[str, str]] = []
    for m in SHELL_DEP_ENV_RE.finditer(line):
        eco = "pypi" if m.group(1) else ("npm" if m.group(2) else "cargo")
        redirect_checks.append((eco, m.group(4)))
    for pat, eco in (
        (SHELL_NPM_CFG_RE, "npm"),
        (SHELL_YARN_CFG_RE, "npm"),
        (SHELL_PIP_CFG_RE, "pypi"),
        (SHELL_PIP_FLAG_RE, "pypi"),
        (SHELL_POETRY_ADD_RE, "pypi"),
    ):
        for m in pat.finditer(line):
            redirect_checks.append((eco, m.group(1)))

    for eco, dest in redirect_checks:
        is_canon, is_dyn = _is_canonical_registry_dest(eco, dest)
        if not is_canon:
            sub = "dynamic_registry_redirect" if is_dyn else (
                "npm_registry_redirect" if eco == "npm" else ("cargo_registry_redirect" if eco == "cargo" else "python_index_redirect")
            )
            _record_finding(
                findings,
                suppressed,
                lines,
                path=rel,
                start_line=idx,
                end_line=idx,
                signal="dependency_source_redirection",
                severity="high",
                owasp_class=19,
                top10="A03",
                action="pin-canonical-package-registry",
                sub_signal=sub,
                baseline_entries=baseline_entries,
            )
            break

    # 18. Remote script pipe & obfuscated shell/PS exec
    if SHELL_CURL_PIPE_RE.search(line):
        _record_finding(
            findings,
            suppressed,
            lines,
            path=rel,
            start_line=idx,
            end_line=idx,
            signal="obfuscated_or_remote_execution",
            severity="critical",
            owasp_class=19,
            top10="A03",
            action="remove-remote-pipe-and-dynamic-exec",
            sub_signal="remote_script_pipe_exec",
            baseline_entries=baseline_entries,
        )
    elif PS_REMOTE_IEX_RE.search(line):
        _record_finding(
            findings,
            suppressed,
            lines,
            path=rel,
            start_line=idx,
            end_line=idx,
            signal="obfuscated_or_remote_execution",
            severity="critical",
            owasp_class=19,
            top10="A03",
            action="remove-remote-pipe-and-dynamic-exec",
            sub_signal="powershell_remote_iex",
            baseline_entries=baseline_entries,
        )
    elif SHELL_DECODE_PIPE_RE.search(line) or PS_ENC_LITERAL_RE.search(line) or PS_B64_IEX_RE.search(line):
        _record_finding(
            findings,
            suppressed,
            lines,
            path=rel,
            start_line=idx,
            end_line=idx,
            signal="obfuscated_or_remote_execution",
            severity="critical",
            owasp_class=21,
            top10="A05",
            action="remove-remote-pipe-and-dynamic-exec",
            sub_signal="obfuscated_shell_exec",
            baseline_entries=baseline_entries,
        )


def _scan_shell_ps(
    rel: str,
    lines: list[str],
    suffix: str,
    findings: list[SecurityFinding],
    suppressed: list[SuppressedFinding],
    *,
    baseline_entries: set[tuple[str, str, str | None, str]] | None = None,
) -> None:
    for idx, line in enumerate(lines, start=1):
        if _is_comment_line(line, suffix):
            continue
        _scan_shell_command_line(
            rel,
            lines,
            idx,
            line,
            findings,
            suppressed,
            baseline_entries=baseline_entries,
        )
        if SHELL_LOG_LINE_RE.match(line):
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
                baseline_entries=baseline_entries,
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
                baseline_entries=baseline_entries,
            )
        else:
            git_match = GIT_SHELL_CMD_RE.search(line)
            if git_match:
                subcmd = git_match.group(1)
                rest = git_match.group(2)
                if subcmd in {"clone", "fetch", "pull", "ls-remote"} and "$" in rest and " -- " not in rest and not rest.strip().startswith("-- "):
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
                        baseline_entries=baseline_entries,
                    )


def _scan_dep_config(
    rel: str,
    lines: list[str],
    findings: list[SecurityFinding],
    suppressed: list[SuppressedFinding],
    *,
    baseline_entries: set[tuple[str, str, str | None, str]] | None = None,
) -> None:
    """Detect non-canonical or dynamic dependency source redirections in config files."""
    name = Path(rel).name.lower()
    toml_section = ""

    for idx, line in enumerate(lines, start=1):
        stripped = line.strip()
        if not stripped or stripped.startswith(("#", ";")):
            continue

        section_m = re.match(r"^\[+([^\]]+)\]+", stripped)
        if section_m:
            toml_section = section_m.group(1).strip().lower()
            continue

        checks: list[tuple[str, str]] = []
        if name == ".npmrc":
            m = NPMRC_REGISTRY_RE.match(stripped)
            if m:
                checks.append(("npm", m.group(1).split("#", 1)[0].strip()))
        elif name in {".yarnrc", ".yarnrc.yml"}:
            m = YARNRC_REGISTRY_RE.match(stripped)
            if m:
                checks.append(("npm", m.group(1).split("#", 1)[0].strip()))
        elif name in {"pip.conf", "pip.ini"}:
            m = PIPCONF_INDEX_RE.match(stripped)
            if m:
                checks.append(("pypi", m.group(1).split("#", 1)[0].strip()))
        elif name in {"uv.toml", "pyproject.toml"}:
            m = TOML_INDEX_URL_RE.match(stripped)
            if m:
                checks.append(("pypi", m.group(1)))
            elif any(seg in toml_section for seg in ("uv.index", "poetry.source", "pip", "index")):
                um = TOML_SOURCE_URL_RE.match(stripped)
                if um:
                    checks.append(("pypi", um.group(1)))
        elif ".cargo/" in rel.replace("\\", "/").lower():
            rm = CARGO_REPLACE_RE.match(stripped)
            if rm:
                checks.append(("cargo", rm.group(1)))
            if toml_section.startswith(("source.", "registries.")):
                im = CARGO_INDEX_RE.match(stripped)
                if im:
                    checks.append(("cargo", im.group(1)))

        for eco, dest in checks:
            is_canon, is_dyn = _is_canonical_registry_dest(eco, dest)
            if not is_canon:
                sub = "dynamic_registry_redirect" if is_dyn else (
                    "npm_registry_redirect" if eco == "npm" else ("cargo_registry_redirect" if eco == "cargo" else "python_index_redirect")
                )
                _record_finding(
                    findings,
                    suppressed,
                    lines,
                    path=rel,
                    start_line=idx,
                    end_line=idx,
                    signal="dependency_source_redirection",
                    severity="high",
                    owasp_class=19,
                    top10="A03",
                    action="pin-canonical-package-registry",
                    sub_signal=sub,
                    baseline_entries=baseline_entries,
                )


def _scan_ci_workflow(
    rel: str,
    text: str,
    lines: list[str],
    findings: list[SecurityFinding],
    suppressed: list[SuppressedFinding],
    *,
    baseline_entries: set[tuple[str, str, str | None, str]] | None = None,
) -> None:
    """Detect workflow-global secrets, multi-key SSH exposure, unpinned actions, PR target abuse, and run risks."""
    in_top_env = False
    has_secrets_or_write = bool(WORKFLOW_SECRET_RE.search(text)) or bool(
        re.search(r"^\s*(?:[a-z_-]+\s*:\s*write|permissions\s*:\s*write-all)\b", text, re.MULTILINE)
    )
    has_pr_target = any(PR_TARGET_RE.search(line) for line in lines)
    ssh_secret_hits: dict[str, int] = {}
    in_run_block = False
    run_block_indent = 0

    for idx, line in enumerate(lines, start=1):
        stripped = line.strip()
        if stripped.startswith("#"):
            continue

        cur_indent = len(line) - len(line.lstrip())
        if in_run_block:
            if stripped and cur_indent <= run_block_indent:
                in_run_block = False
            elif stripped:
                _scan_shell_command_line(
                    rel,
                    lines,
                    idx,
                    stripped,
                    findings,
                    suppressed,
                    baseline_entries=baseline_entries,
                )

        run_m = re.match(r"^\s*(?:-\s*)?run\s*:\s*(.*)$", line)
        if run_m:
            rhs = run_m.group(1).strip()
            if rhs in {"|", "|-", "|+", ">", ">-", ">+"}:
                in_run_block = True
                run_block_indent = cur_indent + (2 if line.lstrip().startswith("- ") else 0)
            elif rhs:
                _scan_shell_command_line(
                    rel,
                    lines,
                    idx,
                    rhs,
                    findings,
                    suppressed,
                    baseline_entries=baseline_entries,
                )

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
                baseline_entries=baseline_entries,
            )

        for sm in WORKFLOW_SECRET_RE.finditer(line):
            sec_name = sm.group(1)
            if SSH_SECRET_NAME_RE.match(sec_name) and sec_name not in ssh_secret_hits:
                ssh_secret_hits[sec_name] = idx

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
                            baseline_entries=baseline_entries,
                        )
                    if action_repo == "actions/checkout" and has_secrets_or_write:
                        step_indent = len(line) - len(line.lstrip())
                        if line.lstrip().startswith("- "):
                            step_indent += 2
                        has_persist_false = False
                        for step_line in lines[idx : min(len(lines), idx + 25)]:
                            s_strip = step_line.strip()
                            if not s_strip or s_strip.startswith("#"):
                                continue
                            s_indent = len(step_line) - len(step_line.lstrip())
                            if s_strip.startswith("- ") and s_indent < step_indent:
                                break
                            if re.match(r"^[A-Za-z0-9_-]+\s*:", step_line) and s_indent <= 4:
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
                                baseline_entries=baseline_entries,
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
                baseline_entries=baseline_entries,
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
            baseline_entries=baseline_entries,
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
    *,
    ledger: list[CompletenessEvent] | None = None,
    baseline_entries: set[tuple[str, str, str | None, str]] | None = None,
) -> None:
    if Path(rel).suffix.lower() == ".json":
        try:
            parsed = json.loads(text)
        except json.JSONDecodeError:
            parsed = None
            _record_ledger(ledger, rel, "json_parse_error")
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
                        baseline_entries=baseline_entries,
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
                    baseline_entries=baseline_entries,
                )


def _scan_repo_supply_chain_hygiene(
    resolved_root: Path,
    findings: list[SecurityFinding],
    suppressed: list[SuppressedFinding],
    *,
    baseline_entries: set[tuple[str, str, str | None, str]] | None = None,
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
                ctext = cpath.read_text(encoding="utf-8-sig", errors="replace")
                if COOLDOWN_CONFIG_RE.search(ctext):
                    has_cooldown = True

    dependabot = resolved_root / ".github" / "dependabot.yml"
    if dependabot.is_file() and COOLDOWN_CONFIG_RE.search(dependabot.read_text(encoding="utf-8-sig", errors="replace")):
        has_cooldown = True

    if primary_manifest is not None and not has_cooldown:
        mlines = (resolved_root / primary_manifest).read_text(encoding="utf-8-sig", errors="replace").splitlines()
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
            baseline_entries=baseline_entries,
        )

    has_secret_guard = False
    if (resolved_root / ".gitleaks.toml").is_file():
        has_secret_guard = True
    pre_commit = resolved_root / ".pre-commit-config.yaml"
    if pre_commit.is_file() and GITLEAKS_CONFIG_RE.search(pre_commit.read_text(encoding="utf-8-sig", errors="replace")):
        has_secret_guard = True
    wf_dir = resolved_root / ".github" / "workflows"
    if wf_dir.is_dir():
        for wf in wf_dir.iterdir():
            if wf.is_file() and wf.suffix.lower() in {".yml", ".yaml"}:
                if GITLEAKS_CONFIG_RE.search(wf.read_text(encoding="utf-8-sig", errors="replace")):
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
            baseline_entries=baseline_entries,
        )


# ---------------------------------------------------------------------------
# Discovery, file reading, completeness ledger, scan/diff/baseline drivers
# ---------------------------------------------------------------------------


def _read_candidate_text(fpath: Path, rel: str, ledger: list[CompletenessEvent] | None) -> str | None:
    try:
        size = fpath.stat().st_size
    except OSError:
        _record_ledger(ledger, rel, "read_error")
        return None
    if size > MAX_FILE_BYTES:
        _record_ledger(ledger, rel, "oversized_file")
        return None
    try:
        raw = fpath.read_bytes()
    except OSError:
        _record_ledger(ledger, rel, "read_error")
        return None
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        _record_ledger(ledger, rel, "decode_error")
        return raw.decode("utf-8-sig", errors="replace")


def _discover_candidate_files(
    resolved_root: Path,
    filters: list[Path] | None,
    ledger: list[CompletenessEvent],
    exclude_rel_paths: set[str] | None = None,
) -> tuple[list[Path], int, int]:
    """Return (candidate_files, skipped_symlinks, overflow_count)."""
    found: list[Path] = []
    skipped_symlinks = 0
    overflow_count = 0
    excluded = exclude_rel_paths or set()
    limit_hit = False

    for dirpath, dirnames, filenames in os.walk(resolved_root):
        dirnames[:] = sorted(
            d
            for d in dirnames
            if d not in PROBE_IGNORED_PARTS and d not in CODE_SKIP_PARTS and not d.startswith(".csr-")
        )
        cur_dir = Path(dirpath)
        for fname in sorted(filenames):
            fpath = cur_dir / fname
            rel = fpath.relative_to(resolved_root).as_posix()
            if rel in excluded:
                continue
            if not _matches_filter(rel, resolved_root, filters):
                continue
            if not _is_any_candidate(rel):
                continue
            if fpath.is_symlink():
                _record_ledger(ledger, rel, "symlink_skipped")
                skipped_symlinks += 1
                continue
            if len(found) >= MAX_FILES:
                if not limit_hit:
                    _record_ledger(ledger, ".", "file_count_limit")
                    limit_hit = True
                overflow_count += 1
                continue
            found.append(fpath)
    return found, skipped_symlinks, overflow_count


def _build_completeness(
    ledger: list[CompletenessEvent],
    *,
    scope: str,
    files_discovered: int,
    files_analyzed: int,
    overflow_count: int,
) -> dict[str, Any]:
    deduped = sorted({(e.path, e.reason) for e in ledger})
    capped = deduped[:MAX_LEDGER_EVENTS]
    omitted = max(0, len(deduped) - MAX_LEDGER_EVENTS)
    problem_paths = {path for path, reason in deduped if reason not in {"filtered_scope", "file_count_limit"}}
    has_limit = any(reason == "file_count_limit" for _, reason in deduped)
    unparsed_or_skipped = len(problem_paths) + (overflow_count if overflow_count > 0 else (1 if has_limit else 0))

    return {
        "status": "complete" if not deduped else "partial",
        "scope": scope,
        "files_discovered": files_discovered,
        "files_analyzed": files_analyzed,
        "unparsed_or_skipped": unparsed_or_skipped,
        "events": [{"path": p, "reason": r} for p, r in capped],
        "omitted_events": omitted,
    }


def _strip_sql_comments_preserving_lines(text: str) -> str:
    """Strip `--` line comments and `/* ... */` block comments while preserving line indices."""
    out: list[str] = []
    i = 0
    n = len(text)
    in_sq = False
    in_dq = False
    dollar_tag: str | None = None

    while i < n:
        ch = text[i]
        nxt = text[i + 1] if i + 1 < n else ""

        if dollar_tag is not None:
            if text.startswith(dollar_tag, i):
                out.append(dollar_tag)
                i += len(dollar_tag)
                dollar_tag = None
                continue
            out.append(ch)
            i += 1
            continue

        if in_sq:
            out.append(ch)
            if ch == "'" and nxt == "'":
                out.append("'")
                i += 2
                continue
            if ch == "'":
                in_sq = False
            i += 1
            continue

        if in_dq:
            out.append(ch)
            if ch == '"' and nxt == '"':
                out.append('"')
                i += 2
                continue
            if ch == '"':
                in_dq = False
            i += 1
            continue

        if ch == "-" and nxt == "-":
            while i < n and text[i] != "\n":
                i += 1
            continue

        if ch == "/" and nxt == "*":
            i += 2
            while i < n:
                if text[i] == "*" and i + 1 < n and text[i + 1] == "/":
                    i += 2
                    break
                if text[i] == "\n":
                    out.append("\n")
                i += 1
            continue

        if ch == "$":
            tag_match = re.match(r"\$(?:[A-Za-z_][A-Za-z0-9_]*)?\$", text[i:])
            if tag_match:
                dollar_tag = tag_match.group(0)
                out.append(dollar_tag)
                i += len(dollar_tag)
                continue

        if ch == "'":
            in_sq = True
            out.append(ch)
            i += 1
            continue

        if ch == '"':
            in_dq = True
            out.append(ch)
            i += 1
            continue

        out.append(ch)
        i += 1

    return "".join(out)


def _iter_sql_statements(stripped_text: str) -> list[tuple[int, int, str]]:
    """Split stripped SQL into (start_line_1, end_line_1, statement_text) tuples."""
    statements: list[tuple[int, int, str]] = []
    n = len(stripped_text)
    i = 0
    line_no = 1
    stmt_start_pos = 0
    stmt_start_line = 1
    has_non_ws = False
    in_sq = False
    in_dq = False
    dollar_tag: str | None = None

    while i < n:
        ch = stripped_text[i]
        nxt = stripped_text[i + 1] if i + 1 < n else ""

        if not has_non_ws and not ch.isspace():
            stmt_start_pos = i
            stmt_start_line = line_no
            has_non_ws = True

        if dollar_tag is not None:
            if stripped_text.startswith(dollar_tag, i):
                i += len(dollar_tag)
                dollar_tag = None
                continue
            if ch == "\n":
                line_no += 1
            i += 1
            continue

        if in_sq:
            if ch == "'" and nxt == "'":
                i += 2
                continue
            if ch == "'":
                in_sq = False
            elif ch == "\n":
                line_no += 1
            i += 1
            continue

        if in_dq:
            if ch == '"' and nxt == '"':
                i += 2
                continue
            if ch == '"':
                in_dq = False
            elif ch == "\n":
                line_no += 1
            i += 1
            continue

        if ch == "$":
            tag_match = re.match(r"\$(?:[A-Za-z_][A-Za-z0-9_]*)?\$", stripped_text[i:])
            if tag_match:
                dollar_tag = tag_match.group(0)
                i += len(dollar_tag)
                continue

        if ch == "'":
            in_sq = True
            i += 1
            continue

        if ch == '"':
            in_dq = True
            i += 1
            continue

        if ch == ";":
            if has_non_ws:
                statements.append((stmt_start_line, line_no, stripped_text[stmt_start_pos : i + 1]))
            has_non_ws = False
            i += 1
            continue

        if ch == "\n":
            line_no += 1
        i += 1

    if has_non_ws:
        statements.append((stmt_start_line, line_no, stripped_text[stmt_start_pos:]))
    return statements


def _scan_sql_file(
    rel: str,
    text: str,
    lines: list[str],
    findings: list[SecurityFinding],
    suppressed: list[SuppressedFinding],
    *,
    baseline_entries: set[tuple[str, str, str | None, str]] | None = None,
) -> None:
    """Detect missing Postgres/Supabase RLS, permissive policies, and unsafe SECURITY DEFINER."""
    stripped = _strip_sql_comments_preserving_lines(text)
    is_relevant = ("supabase/" in rel.lower()) or bool(SQL_PG_RLS_RELEVANCE_RE.search(stripped))
    if not is_relevant:
        return

    rls_enabled_tables: set[tuple[str, str]] = set()
    for match in SQL_ENABLE_RLS_RE.finditer(stripped):
        schema = (match.group(1) or "public").strip('"').lower()
        table = match.group(2).strip('"').lower()
        rls_enabled_tables.add((schema, table))

    for start_line, end_line, stmt in _iter_sql_statements(stripped):
        table_match = SQL_CREATE_TABLE_RE.match(stmt)
        if table_match:
            qual = (table_match.group(1) or "").upper()
            if qual in {"TEMP", "TEMPORARY"}:
                continue
            schema = (table_match.group(2) or "public").strip('"').lower()
            table = table_match.group(3).strip('"').lower()
            if schema == "public" and (schema, table) not in rls_enabled_tables:
                _record_finding(
                    findings,
                    suppressed,
                    lines,
                    path=rel,
                    start_line=start_line,
                    end_line=start_line,
                    signal="missing_sql_rls_or_permissive_policy",
                    severity="critical",
                    owasp_class=1,
                    top10="A01",
                    action="enable-sql-rls-and-owner-policy",
                    sub_signal="missing_rls_on_exposed_table",
                    baseline_entries=baseline_entries,
                )
            continue

        if SQL_CREATE_POLICY_RE.match(stmt):
            if re.search(r"\bTO\s+service_role\b", stmt, re.IGNORECASE):
                continue
            for_match = re.search(r"\bFOR\s+(ALL|SELECT|INSERT|UPDATE|DELETE)\b", stmt, re.IGNORECASE)
            command_kind = for_match.group(1).upper() if for_match else "ALL"
            has_true_using = bool(re.search(r"\bUSING\s*\(\s*true\s*\)", stmt, re.IGNORECASE))
            has_true_check = bool(re.search(r"\bWITH\s+CHECK\s*\(\s*true\s*\)", stmt, re.IGNORECASE))
            if command_kind != "SELECT" and (has_true_using or has_true_check):
                _record_finding(
                    findings,
                    suppressed,
                    lines,
                    path=rel,
                    start_line=start_line,
                    end_line=end_line,
                    signal="missing_sql_rls_or_permissive_policy",
                    severity="critical",
                    owasp_class=1,
                    top10="A01",
                    action="enable-sql-rls-and-owner-policy",
                    sub_signal="permissive_rls_policy",
                    baseline_entries=baseline_entries,
                )
            elif (
                command_kind == "UPDATE"
                and re.search(r"\bUSING\s*\(", stmt, re.IGNORECASE)
                and not re.search(r"\bWITH\s+CHECK\s*\(", stmt, re.IGNORECASE)
            ):
                _record_finding(
                    findings,
                    suppressed,
                    lines,
                    path=rel,
                    start_line=start_line,
                    end_line=end_line,
                    signal="missing_sql_rls_or_permissive_policy",
                    severity="high",
                    owasp_class=1,
                    top10="A01",
                    action="enable-sql-rls-and-owner-policy",
                    sub_signal="missing_rls_with_check",
                    baseline_entries=baseline_entries,
                )
            continue

        if SQL_CREATE_FUNCTION_RE.match(stmt):
            if re.search(r"\bSECURITY\s+DEFINER\b", stmt, re.IGNORECASE) and not re.search(
                r"\bSET\s+search_path\b", stmt, re.IGNORECASE
            ):
                _record_finding(
                    findings,
                    suppressed,
                    lines,
                    path=rel,
                    start_line=start_line,
                    end_line=start_line,
                    signal="missing_sql_rls_or_permissive_policy",
                    severity="high",
                    owasp_class=1,
                    top10="A01",
                    action="enable-sql-rls-and-owner-policy",
                    sub_signal="security_definer_without_search_path",
                    baseline_entries=baseline_entries,
                )


def _scan_supabase_config(
    rel: str,
    lines: list[str],
    findings: list[SecurityFinding],
    suppressed: list[SuppressedFinding],
    *,
    baseline_entries: set[tuple[str, str, str | None, str]] | None = None,
) -> None:
    """Flag Supabase config.toml files with [auth] open without enable_signup = false or [auth.captcha]."""
    section = ""
    auth_line: int | None = None
    auth_enabled: bool | None = None
    enable_signup: bool | None = None
    captcha_enabled: bool | None = None

    header_re = re.compile(r"^\s*\[([^\]]+)\]\s*(?:#.*)?$")
    bool_kv_re = re.compile(r"^\s*([A-Za-z0-9_.-]+)\s*=\s*(true|false)\b", re.IGNORECASE)

    for idx, raw_line in enumerate(lines, start=1):
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        header_match = header_re.match(raw_line)
        if header_match:
            section = header_match.group(1).strip().lower()
            if section == "auth" and auth_line is None:
                auth_line = idx
            continue
        kv_match = bool_kv_re.match(raw_line)
        if not kv_match:
            continue
        key = kv_match.group(1).lower()
        value = kv_match.group(2).lower() == "true"
        if section == "auth":
            if key == "enabled":
                auth_enabled = value
            elif key == "enable_signup":
                enable_signup = value
        elif section == "auth.captcha" and key == "enabled":
            captcha_enabled = value

    if auth_line is None or auth_enabled is False:
        return
    if enable_signup is False or captcha_enabled is True:
        return
    _record_finding(
        findings,
        suppressed,
        lines,
        path=rel,
        start_line=auth_line,
        end_line=auth_line,
        signal="supabase_unprotected_public_signup",
        severity="high",
        owasp_class=17,
        top10="A06",
        action="disable-public-signup-or-enable-captcha",
        sub_signal="missing_signup_disable_and_captcha",
        baseline_entries=baseline_entries,
    )


def scan_file_text(
    rel: str,
    text: str,
    *,
    ledger: list[CompletenessEvent] | None = None,
    baseline_entries: set[tuple[str, str, str | None, str]] | None = None,
) -> tuple[list[SecurityFinding], list[SuppressedFinding]]:
    """Analyze a single relative file's text across all applicable static security rules."""
    findings: list[SecurityFinding] = []
    suppressed: list[SuppressedFinding] = []
    lines = text.splitlines()
    suffix = Path(rel).suffix.lower()

    if _is_workflow_candidate(rel):
        _scan_ci_workflow(rel, text, lines, findings, suppressed, baseline_entries=baseline_entries)
        return findings, suppressed

    if _is_sql_candidate(rel):
        _scan_sql_file(rel, text, lines, findings, suppressed, baseline_entries=baseline_entries)
        return findings, suppressed

    if _is_supabase_config_candidate(rel):
        _scan_supabase_config(rel, lines, findings, suppressed, baseline_entries=baseline_entries)
        return findings, suppressed

    if _is_dep_config_candidate(rel):
        _scan_dep_config(rel, lines, findings, suppressed, baseline_entries=baseline_entries)
        if suffix not in CODE_EXTENSIONS:
            return findings, suppressed

    if _is_mcp_candidate(rel):
        _scan_mcp_config(
            rel,
            text,
            lines,
            findings,
            suppressed,
            ledger=ledger,
            baseline_entries=baseline_entries,
        )
        if suffix not in CODE_EXTENSIONS:
            return findings, suppressed

    if not _is_code_sink_candidate(rel):
        return findings, suppressed

    _scan_common_file_rules(rel, text, lines, suffix, findings, suppressed, baseline_entries=baseline_entries)

    if suffix == ".py":
        _scan_python_code(
            rel,
            text,
            lines,
            findings,
            suppressed,
            ledger=ledger,
            baseline_entries=baseline_entries,
        )
    elif suffix in JS_TS_EXTENSIONS:
        _scan_js_ts_astro_vue(rel, text, lines, suffix, findings, suppressed, baseline_entries=baseline_entries)
    elif suffix == ".dart":
        _scan_dart(rel, text, lines, findings, suppressed, baseline_entries=baseline_entries)
    elif suffix in SHELL_EXTENSIONS:
        _scan_shell_ps(rel, lines, suffix, findings, suppressed, baseline_entries=baseline_entries)

    return findings, suppressed


def _summarize(findings: list[SecurityFinding], suppressed: list[SuppressedFinding], files_checked: int) -> dict[str, Any]:
    sev_counts = Counter(f.severity for f in findings)
    stale_count = sum(1 for f in findings if f.stale_suppression)
    return {
        "files_checked": files_checked,
        "total_findings": len(findings),
        "critical": sev_counts["critical"],
        "high": sev_counts["high"],
        "medium": sev_counts["medium"],
        "advisory": sev_counts["advisory"],
        "suppressed": len(suppressed),
        "stale_suppressions": stale_count,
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


def _resolve_baseline_context(
    resolved_root: Path,
    baseline_path: str | Path | None,
) -> tuple[set[tuple[str, str, str | None, str]] | None, set[str]]:
    if baseline_path is None:
        return None, set()
    bpath = Path(baseline_path).resolve(strict=False)
    entries = load_baseline(bpath)
    excluded: set[str] = set()
    if bpath.is_relative_to(resolved_root):
        excluded.add(bpath.relative_to(resolved_root).as_posix())
    return entries, excluded


def run_scan(
    root: str | Path,
    *,
    paths: Iterable[str] | None = None,
    baseline_path: str | Path | None = None,
    exclude_rel_paths: Iterable[str] | None = None,
) -> dict[str, Any]:
    resolved_root = Path(root).resolve()
    if not resolved_root.is_dir():
        raise ValueError("project root does not exist")
    filters = _normalize_filter_paths(resolved_root, paths)
    baseline_entries, baseline_excl = _resolve_baseline_context(resolved_root, baseline_path)
    excluded = set(exclude_rel_paths or ()) | baseline_excl

    ledger: list[CompletenessEvent] = []
    if filters is not None:
        _record_ledger(ledger, ".", "filtered_scope")

    files, skipped_symlinks, overflow_count = _discover_candidate_files(
        resolved_root,
        filters,
        ledger,
        exclude_rel_paths=excluded,
    )

    findings: list[SecurityFinding] = []
    suppressed: list[SuppressedFinding] = []
    files_analyzed = 0
    for fpath in files:
        rel = fpath.relative_to(resolved_root).as_posix()
        text = _read_candidate_text(fpath, rel, ledger)
        if text is None:
            continue
        files_analyzed += 1
        f_items, s_items = scan_file_text(
            rel,
            text,
            ledger=ledger,
            baseline_entries=baseline_entries,
        )
        findings.extend(f_items)
        suppressed.extend(s_items)

    if filters is None:
        _scan_repo_supply_chain_hygiene(
            resolved_root,
            findings,
            suppressed,
            baseline_entries=baseline_entries,
        )

    files_discovered = len(files) + skipped_symlinks + overflow_count
    scope = "filtered" if filters is not None else "full"
    completeness = _build_completeness(
        ledger,
        scope=scope,
        files_discovered=files_discovered,
        files_analyzed=files_analyzed,
        overflow_count=overflow_count,
    )

    return {
        "schema_version": SCHEMA_VERSION,
        "mode": "scan",
        "project_root_name": resolved_root.name,
        "repository": _repository_identity(resolved_root),
        "completeness": completeness,
        "summary": _summarize(findings, suppressed, files_analyzed),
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


def _git_show_text(
    root: Path,
    ref: str,
    rel: str,
    *,
    ledger: list[CompletenessEvent] | None = None,
) -> str | None:
    proc = subprocess.run(
        ["git", "-C", str(root), "show", f"{ref}:{rel}"],
        capture_output=True,
        check=False,
    )
    if proc.returncode != 0:
        return None
    raw = proc.stdout
    if len(raw) > MAX_FILE_BYTES:
        _record_ledger(ledger, rel, "oversized_file")
        return None
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        _record_ledger(ledger, rel, "decode_error")
        return raw.decode("utf-8-sig", errors="replace")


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


def _read_diff_target_text(
    resolved_root: Path,
    rel: str,
    head: str | None,
    ledger: list[CompletenessEvent],
) -> tuple[str | None, bool]:
    """Return (text_or_none, was_symlink_skip)."""
    if head is not None:
        return _git_show_text(resolved_root, head, rel, ledger=ledger), False
    cur_file = resolved_root / rel
    if cur_file.is_symlink():
        _record_ledger(ledger, rel, "symlink_skipped")
        return None, True
    if not cur_file.is_file():
        return None, False
    if not cur_file.resolve().is_relative_to(resolved_root):
        _record_ledger(ledger, rel, "symlink_skipped")
        return None, True
    return _read_candidate_text(cur_file, rel, ledger), False


def run_diff(
    root: str | Path,
    *,
    base: str = "HEAD",
    head: str | None = None,
    paths: Iterable[str] | None = None,
    baseline_path: str | Path | None = None,
) -> dict[str, Any]:
    resolved_root = Path(root).resolve()
    if not resolved_root.is_dir():
        raise ValueError("project root does not exist")
    filters = _normalize_filter_paths(resolved_root, paths)
    baseline_entries, excluded = _resolve_baseline_context(resolved_root, baseline_path)
    changed_paths = _collect_diff_changed_paths(resolved_root, base, head)

    ledger: list[CompletenessEvent] = []
    if filters is not None:
        _record_ledger(ledger, ".", "filtered_scope")

    new_findings: list[SecurityFinding] = []
    suppressed: list[SuppressedFinding] = []
    files_discovered = 0
    files_analyzed = 0
    manifest_touched = False

    for rel in changed_paths:
        if rel in excluded:
            continue
        if Path(rel).name in MANIFEST_DIFF_NAMES:
            manifest_touched = True
        if not _matches_filter(rel, resolved_root, filters):
            continue
        if not _is_any_candidate(rel):
            continue
        files_discovered += 1
        cur_text, _ = _read_diff_target_text(resolved_root, rel, head, ledger)
        if cur_text is None:
            continue
        files_analyzed += 1
        cur_findings, cur_suppressed = scan_file_text(
            rel,
            cur_text,
            ledger=ledger,
            baseline_entries=baseline_entries,
        )

        base_text = _git_show_text(resolved_root, base, rel)
        base_findings = (
            scan_file_text(rel, base_text, baseline_entries=baseline_entries)[0]
            if base_text is not None
            else []
        )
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
        _scan_repo_supply_chain_hygiene(
            resolved_root,
            hyg_findings,
            hyg_suppressed,
            baseline_entries=baseline_entries,
        )
        changed_set = set(changed_paths)
        for item in hyg_findings:
            if item.path in changed_set or item.path == ".":
                new_findings.append(item)
        suppressed.extend(hyg_suppressed)

    scope = "filtered" if filters is not None else "diff"
    completeness = _build_completeness(
        ledger,
        scope=scope,
        files_discovered=files_discovered,
        files_analyzed=files_analyzed,
        overflow_count=0,
    )

    return {
        "schema_version": SCHEMA_VERSION,
        "mode": "diff",
        "base": base,
        "head": head or "worktree",
        "project_root_name": resolved_root.name,
        "repository": _repository_identity(resolved_root),
        "completeness": completeness,
        "summary": _summarize(new_findings, suppressed, files_analyzed),
        "findings": _sort_findings(new_findings),
        "suppressed": _sort_suppressed(suppressed),
    }


def run_baseline(
    root: str | Path,
    *,
    output_path: str | Path,
    paths: Iterable[str] | None = None,
) -> dict[str, Any]:
    """Generate an evidence-bound privacy-safe baseline JSON file from a complete scan."""
    resolved_root = Path(root).resolve()
    resolved_out = Path(output_path).resolve(strict=False)
    exclude: set[str] = set()
    if resolved_out.is_relative_to(resolved_root):
        exclude.add(resolved_out.relative_to(resolved_root).as_posix())

    payload = run_scan(resolved_root, paths=paths, exclude_rel_paths=exclude)
    if payload["completeness"]["status"] != "complete":
        raise ValueError("cannot generate baseline from partial or incomplete scan")

    entries = [
        {
            "path": item["path"],
            "signal": item["signal"],
            "sub_signal": item.get("sub_signal"),
            "fingerprint": item["fingerprint"],
            "reason": "accepted-baseline-review-required",
        }
        for item in payload["findings"]
    ]
    baseline_doc = {
        "schema_version": SCHEMA_VERSION,
        "entries": entries,
    }
    resolved_out.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".sg-baseline-", suffix=".tmp", dir=str(resolved_out.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(json.dumps(baseline_doc, indent=2, ensure_ascii=False) + "\n")
        os.replace(tmp_name, resolved_out)
    except Exception:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise

    return {
        "schema_version": SCHEMA_VERSION,
        "mode": "baseline",
        "project_root_name": resolved_root.name,
        "repository": _repository_identity(resolved_root),
        "completeness": payload["completeness"],
        "entry_count": len(entries),
        "entries": entries,
    }


def _has_service_role_jwt_payload(text: str) -> bool:
    if BUNDLE_SERVICE_ROLE_JWT_RE.search(text):
        return True
    for jwt_match in re.finditer(r"\beyJ[A-Za-z0-9_-]{8,}\.([A-Za-z0-9_-]{12,})\.[A-Za-z0-9_-]{8,}\b", text):
        seg = jwt_match.group(1)
        padded = seg + ("=" * ((4 - len(seg) % 4) % 4))
        try:
            decoded = base64.urlsafe_b64decode(padded.encode("ascii")).decode("utf-8", errors="ignore")
            data = json.loads(decoded)
        except (ValueError, json.JSONDecodeError):
            continue
        if isinstance(data, dict) and str(data.get("role", "")).lower() == "service_role":
            return True
    return False


def _discover_auto_bundle_dirs(resolved_root: Path) -> list[Path]:
    candidates: list[Path] = []
    seen: set[Path] = set()

    def _add_if_dir(path: Path) -> None:
        if path.is_dir() and not path.is_symlink():
            res = path.resolve()
            if res.is_relative_to(resolved_root) and res not in seen:
                seen.add(res)
                candidates.append(res)

    for sub in BUNDLE_AUTO_SUBDIRS:
        _add_if_dir(resolved_root / sub)

    for entry in sorted(resolved_root.iterdir(), key=lambda p: p.name.casefold()):
        if not entry.is_dir() or entry.is_symlink():
            continue
        if entry.name in PROBE_IGNORED_PARTS or entry.name.startswith(".") or entry.name in CODE_SKIP_PARTS:
            continue
        for sub in BUNDLE_AUTO_SUBDIRS:
            _add_if_dir(entry / sub)

    return candidates


def _scan_bundle_text_file(
    rel: str,
    text: str,
    findings: list[SecurityFinding],
    suppressed: list[SuppressedFinding],
) -> None:
    lines = text.splitlines()
    seen: set[tuple[int, str]] = set()

    def _emit(line_no: int, sub_signal: str, action: str) -> None:
        key = (line_no, sub_signal)
        if key in seen:
            return
        seen.add(key)
        _record_finding(
            findings,
            suppressed,
            lines,
            path=rel,
            start_line=line_no,
            end_line=line_no,
            signal="client_bundle_secret_or_sourcemap",
            severity="critical",
            owasp_class=13,
            top10="A02",
            action=action,
            sub_signal=sub_signal,
        )

    for pat in (PRIVATE_KEY_HEADER_RE, LIVE_TOKEN_PREFIX_RE):
        for m in pat.finditer(text):
            line_no = text.count("\n", 0, m.start()) + 1
            _emit(line_no, "bundle_live_secret_token", "remove-secret-from-client-bundle-and-rotate")

    if _has_service_role_jwt_payload(text):
        for jwt_match in re.finditer(
            r'(?:InJvbGUiOiJzZXJ2aWNlX3JvbGUi|"role"\s*:\s*"service_role"|\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{12,}\.[A-Za-z0-9_-]{8,}\b)',
            text,
        ):
            line_no = text.count("\n", 0, jwt_match.start()) + 1
            if _has_service_role_jwt_payload(jwt_match.group(0)):
                _emit(line_no, "bundle_supabase_service_role_jwt", "remove-service-role-key-from-client-bundle")

    for m in HARDCODED_SECRET_ASSIGN_RE.finditer(text):
        if _is_placeholder_literal(m.group(2)):
            continue
        line_no = text.count("\n", 0, m.start()) + 1
        _emit(line_no, "bundle_exposed_encryption_or_secret_key", "move-encryption-or-secret-key-to-server")


def run_bundle_scan(
    root: str | Path,
    *,
    bundle_dirs: Iterable[str] | None = None,
    auto: bool = False,
) -> dict[str, Any]:
    """Scan existing built client bundles/sourcemaps for leaked secrets without invoking builds."""
    resolved_root = Path(root).resolve()
    if not resolved_root.is_dir():
        raise ValueError("project root does not exist")

    target_dirs: list[Path] = []
    explicit = list(bundle_dirs or ())
    if explicit:
        for raw_dir in explicit:
            candidate = Path(raw_dir)
            if not candidate.is_absolute():
                candidate = (resolved_root / candidate).resolve(strict=False)
            else:
                candidate = candidate.resolve(strict=False)
            if not candidate.is_relative_to(resolved_root):
                raise ValueError("bundle dir escapes project root")
            if not candidate.is_dir():
                raise ValueError(f"bundle dir does not exist: {raw_dir}")
            if candidate not in target_dirs:
                target_dirs.append(candidate)
    if auto or not explicit:
        for d in _discover_auto_bundle_dirs(resolved_root):
            if d not in target_dirs:
                target_dirs.append(d)

    ledger: list[CompletenessEvent] = []
    if not target_dirs:
        return {
            "schema_version": SCHEMA_VERSION,
            "mode": "bundle-scan",
            "status": "no_artifacts",
            "bundle_dirs": [],
            "project_root_name": resolved_root.name,
            "repository": _repository_identity(resolved_root),
            "completeness": _build_completeness(
                ledger,
                scope="bundle-auto",
                files_discovered=0,
                files_analyzed=0,
                overflow_count=0,
            ),
            "summary": _summarize([], [], 0),
            "findings": [],
            "suppressed": [],
        }

    findings: list[SecurityFinding] = []
    suppressed: list[SuppressedFinding] = []
    files_discovered = 0
    files_analyzed = 0
    overflow_count = 0
    limit_hit = False

    for bdir in sorted(target_dirs):
        for dirpath, dirnames, filenames in os.walk(bdir):
            dirnames[:] = sorted(d for d in dirnames if d not in {".git", "node_modules"})
            cur_dir = Path(dirpath)
            for fname in sorted(filenames):
                fpath = cur_dir / fname
                rel = fpath.relative_to(resolved_root).as_posix()
                lower_rel = rel.lower()
                suffix = fpath.suffix.lower()
                is_map = any(lower_rel.endswith(end) for end in BUNDLE_SOURCEMAP_ENDINGS)
                if not is_map and suffix not in BUNDLE_TEXT_EXTENSIONS:
                    continue
                files_discovered += 1
                if fpath.is_symlink():
                    _record_ledger(ledger, rel, "symlink_skipped")
                    continue
                if files_analyzed >= MAX_FILES:
                    if not limit_hit:
                        _record_ledger(ledger, ".", "file_count_limit")
                        limit_hit = True
                    overflow_count += 1
                    continue

                if is_map:
                    files_analyzed += 1
                    _record_finding(
                        findings,
                        suppressed,
                        [],
                        path=rel,
                        start_line=1,
                        end_line=1,
                        signal="client_bundle_secret_or_sourcemap",
                        severity="medium",
                        owasp_class=13,
                        top10="A02",
                        action="disable-public-sourcemaps",
                        sub_signal="public_sourcemap_exposed",
                    )
                    continue

                try:
                    size = fpath.stat().st_size
                    if size > MAX_BUNDLE_FILE_BYTES:
                        _record_ledger(ledger, rel, "oversized_file")
                        continue
                    raw = fpath.read_bytes()
                except OSError:
                    _record_ledger(ledger, rel, "read_error")
                    continue
                try:
                    text = raw.decode("utf-8-sig")
                except UnicodeDecodeError:
                    _record_ledger(ledger, rel, "decode_error")
                    text = raw.decode("utf-8-sig", errors="replace")

                files_analyzed += 1
                _scan_bundle_text_file(rel, text, findings, suppressed)

    completeness = _build_completeness(
        ledger,
        scope="bundle",
        files_discovered=files_discovered,
        files_analyzed=files_analyzed,
        overflow_count=overflow_count,
    )
    return {
        "schema_version": SCHEMA_VERSION,
        "mode": "bundle-scan",
        "status": "scanned",
        "bundle_dirs": [d.relative_to(resolved_root).as_posix() or "." for d in sorted(target_dirs)],
        "project_root_name": resolved_root.name,
        "repository": _repository_identity(resolved_root),
        "completeness": completeness,
        "summary": _summarize(findings, suppressed, files_analyzed),
        "findings": _sort_findings(findings),
        "suppressed": _sort_suppressed(suppressed),
    }


def format_markdown(payload: dict[str, Any]) -> str:
    mode = payload["mode"]
    comp = payload["completeness"]
    total_events = len(comp["events"]) + comp.get("omitted_events", 0)
    comp_label = "complete" if comp["status"] == "complete" else f"partial ({total_events} events)"

    if mode == "baseline":
        lines = [
            "## Security Pattern Probe (baseline)",
            "",
            f"- Scope: `{payload['project_root_name']}` | Entries: {payload['entry_count']} | Completeness: {comp_label}",
        ]
        return "\n".join(lines) + "\n"

    summary = payload["summary"]
    lines = [
        f"## Security Pattern Probe ({mode})",
        "",
        f"- Scope: `{payload['project_root_name']}` | Files checked: {summary['files_checked']} | "
        f"Critical: {summary['critical']} | High: {summary['high']} | Medium: {summary['medium']} | "
        f"Advisory: {summary['advisory']} | Suppressed: {summary['suppressed']} | "
        f"Stale suppressions: {summary['stale_suppressions']} | Completeness: {comp_label}",
    ]
    if mode == "bundle-scan":
        bdirs = ", ".join(payload.get("bundle_dirs") or []) or "none"
        lines.append(f"- Status: `{payload.get('status', 'scanned')}` | Bundle dirs: {bdirs}")
    if mode == "diff":
        lines.append(f"- Base: `{payload['base']}` | Head: `{payload['head']}`")
    if payload["findings"]:
        lines.extend(["", "### Findings", ""])
        for item in payload["findings"]:
            sub = f" ({item['sub_signal']})" if item.get("sub_signal") else ""
            stale = " [STALE_SUPPRESSION]" if item.get("stale_suppression") else ""
            lines.append(
                f"- `[{item['severity']}]` `{item['signal']}`{sub} `{item['path']}:{item['start_line']}-{item['end_line']}` "
                f"| fp=`{item['fingerprint']}`{stale} | Class {item['owasp_class']} ({item['top10']}) -> `{item['action']}`"
            )
    if payload["suppressed"]:
        lines.extend(["", "### Suppressed", ""])
        for item in payload["suppressed"]:
            lines.append(
                f"- `{item['signal']}` `{item['path']}:{item['start_line']}` | fp=`{item['fingerprint']}` "
                f"| source={item['source']} | fp_bound={str(item['fingerprint_bound']).lower()} | reason_present={str(item['reason_present']).lower()}"
            )
    if comp["events"]:
        lines.extend(["", "### Incomplete Coverage", ""])
        for ev in comp["events"]:
            lines.append(f"- `{ev['reason']}` `{ev['path']}`")
        if comp.get("omitted_events", 0) > 0:
            lines.append(f"- `omitted_events`: {comp['omitted_events']}")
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
    scan_parser.add_argument("--fail-on-incomplete", action="store_true")
    scan_parser.add_argument("--baseline", type=Path, default=None)

    diff_parser = subparsers.add_parser("diff")
    diff_parser.add_argument("--base", default="HEAD")
    diff_parser.add_argument("--head", default=None)
    diff_parser.add_argument("--paths", nargs="*")
    diff_parser.add_argument("--format", choices=("json", "markdown"), default="json")
    diff_parser.add_argument("--fail-on", choices=("high", "critical"))
    diff_parser.add_argument("--fail-on-incomplete", action="store_true")
    diff_parser.add_argument("--baseline", type=Path, default=None)

    base_parser = subparsers.add_parser("baseline")
    base_parser.add_argument("-o", "--output", type=Path, required=True)
    base_parser.add_argument("--paths", nargs="*")
    base_parser.add_argument("--format", choices=("json", "markdown"), default="json")

    bundle_parser = subparsers.add_parser("bundle-scan")
    bundle_parser.add_argument("--bundle-dir", action="append", default=None)
    bundle_parser.add_argument("--auto", action="store_true")
    bundle_parser.add_argument("--format", choices=("json", "markdown"), default="json")
    bundle_parser.add_argument("--fail-on", choices=("high", "critical"))
    bundle_parser.add_argument("--fail-on-incomplete", action="store_true")

    args = parser.parse_args()
    if args.command == "scan":
        payload = run_scan(args.project_root, paths=args.paths, baseline_path=args.baseline)
    elif args.command == "diff":
        payload = run_diff(
            args.project_root,
            base=args.base,
            head=args.head,
            paths=args.paths,
            baseline_path=args.baseline,
        )
    elif args.command == "bundle-scan":
        payload = run_bundle_scan(
            args.project_root,
            bundle_dirs=args.bundle_dir,
            auto=args.auto,
        )
    else:
        payload = run_baseline(args.project_root, output_path=args.output, paths=args.paths)

    if args.format == "markdown":
        print(format_markdown(payload), end="")
    else:
        print(json.dumps(payload, indent=2, ensure_ascii=False))

    if args.command in {"scan", "diff", "bundle-scan"}:
        if _should_fail(payload["findings"], args.fail_on):
            return 1
        if args.fail_on_incomplete and payload["completeness"]["status"] != "complete":
            return 1
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError, RuntimeError) as error:
        print(json.dumps({"status": "error", "reason": type(error).__name__, "message": str(error)}), file=sys.stderr)
        raise SystemExit(2)
