#!/usr/bin/env python3
"""Generate and query the ShipGlows shared capabilities registry.

Single source of truth for cross-repo reusable engines, packages, analyzer
plugins, cross-language contracts, declarative services, and consumer graphs.
100% Python stdlib; reuses cli/private_data.py, tools/check_pins.py,
tools/semantic_rank.py, and cli/contract/ helpers.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import stat
import subprocess
import sys
import tempfile
import unicodedata
from collections import deque
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping, Sequence

try:
    import tomllib
except ImportError:  # pragma: no cover
    tomllib = None  # type: ignore[assignment]

_REPO_ROOT = Path(__file__).resolve().parents[1]
_TOOLS_DIR = Path(__file__).resolve().parent
for _path in (str(_REPO_ROOT), str(_TOOLS_DIR)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

from cli.contract.path_confinement import check_portable_path_segments
from cli.contract.redaction import redact_text
from cli.private_data import (
    PrivateDataError,
    inspect_manifest,
    is_windows_compatible_git_path,
    load_config as load_private_data_config,
)
from tools import architecture_pilot, check_pins
from tools.semantic_rank import rank_texts

SCHEMA_VERSION = 1
DEFAULT_NAMESPACE = "capabilities"
REGISTRY_FILENAME = "registry.json"
INDEX_FILENAME = "index.md"
SIDECAR_FILENAME = "shipglows.capabilities.json"
ENGINE_MARKER_FILENAME = "shipglows.engine.json"

MAX_MANIFEST_BYTES = 512 * 1024
MAX_SIDECAR_BYTES = 256 * 1024
MAX_REGISTRY_BYTES = 16 * 1024 * 1024
MAX_SEARCH_LIMIT = 50
MAX_ALERT_FILES = 10
MAX_README_SUMMARY_BYTES = 4096

VALID_ALERT_SEVERITIES = ("error", "warn", "info")
VALID_ALERT_CATEGORIES = ("deprecation", "reliability", "security", "design", "hygiene")
VALID_PACKAGE_KINDS = ("critical_code", "ui_interface", "data_bank", "contract_tooling")
PACKAGE_KIND_TO_AUDIT_PROFILE: Mapping[str, str] = {
    "critical_code": "security_reliability",
    "ui_interface": "ui_quality",
    "data_bank": "content_hygiene",
    "contract_tooling": "contract_tooling",
}
_NATIVE_SOURCE_EXTS = frozenset({".c", ".cc", ".cpp", ".h", ".hpp", ".swift", ".kt", ".java", ".mm", ".m", ".rs"})
_DATA_BANK_NAMES = frozenset({
    "daily_quotes", "emojis", "feelings", "reflection_core", "icons", "l10n", "scales",
})
_DATA_BANK_DESC_RE = re.compile(
    r"\b(?:(?:vetted|shared|broad|static)\s+bank\s+of|emoji\s+bank|banque\s+(?:de|statique))\b",
    re.I,
)
_CRITICAL_ASTRO_NAMES = frozenset({
    "email", "roadmap", "member_access", "perf", "analytics",
    "video_funnel", "testimonials", "seo", "updates", "content", "onboarding",
})
_CRITICAL_NAME_TOKENS = frozenset({
    "auth", "vault", "lock", "deletion", "credentials", "storage", "xml",
    "convex", "offline", "sync", "updater", "diagnostics", "ai", "pdf",
    "ocr", "annotation", "capture", "feedback", "mailbox", "newsletter",
    "audio", "security", "crypto", "webhook", "payment", "billing",
})
_CRITICAL_EXACT_NAMES = frozenset({
    "updates_core", "analytics_actions_flutter", "email_contracts", "product_lifecycle",
})
_CRITICAL_DEP_NAMES = frozenset({
    "http", "dio", "web_socket_channel", "flutter_secure_storage", "flutter_web_auth_2",
    "local_auth", "crypto", "encrypt", "sqflite", "sqlite3", "ffi",
    "auto_updater", "auto_updater_winsparkle", "camera", "pdfx", "pdfrx",
    "convex", "postmark", "resend",
})
_CRITICAL_DEP_PREFIXES = ("@clerk/", "@sentry/")
_KIND_SKIP_DIRS = frozenset({
    "node_modules", ".git", ".dart_tool", "build", "dist", "target",
    "test", "tests", "example", "examples", "__pycache__",
})
_SEVERITY_ORDER = {"error": 0, "warn": 1, "info": 2}
_BOILERPLATE_DESCRIPTIONS = frozenset({
    "a new flutter package project.",
    "a starting point for dart libraries or applications.",
    "todo",
})

_BLOCK_COMMENT_RE = re.compile(r"/\*.*?\*/", re.S)
_LINE_COMMENT_RE = re.compile(r"(?<!:)//[^\r\n]*")
_HTML_COMMENT_RE = re.compile(r"<!--.*?-->", re.S)
_FRONTMATTER_RE = re.compile(r"\A---\s*\r?\n.*?\r?\n---\s*(?:\r?\n|$)", re.S)
_FENCED_CODE_RE = re.compile(r"```.*?```", re.S)
_WORD_ALNUM_RE = re.compile(r"[^\W_]{3,}")
_SECURE_STORAGE_CONTEXT_RE = re.compile(
    r"\b(?:flutter_secure_storage|FlutterSecureStorage|SecureStorage|SecureVault)\b"
)
_RIVERPOD_DEPS = frozenset({"riverpod", "flutter_riverpod", "hooks_riverpod", "riverpod_annotation"})
_RIVERPOD_IMPORT_RE = re.compile(r"""import\s+['"]package:(?:riverpod|flutter_riverpod|hooks_riverpod)/""")
_TS_SOURCE_EXTS = frozenset({".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".astro"})
_TS_TEST_NAME_RE = re.compile(r"\.(?:test|spec)\.(?:ts|tsx|js|jsx|mjs|cjs)$", re.I)
_TS_TEST_DIRS = frozenset({"test", "tests", "__tests__"})
_DART_GENERATED_SUFFIXES = (".g.dart", ".freezed.dart", ".mocks.dart")

# Declarative mechanical quality rule registry (extensible as adversarial findings emerge).
QUALITY_RULES: tuple[dict[str, Any], ...] = (
    {
        "code": "flutter-semantics-header-deprecated",
        "severity": "warn",
        "category": "deprecation",
        "ecosystems": frozenset({"dart", "flutter"}),
        "scope": "dart_lib",
        "pattern": re.compile(r"\bSemantics\s*\([^;{}]{0,400}\bheader\s*:\s*true\b", re.S),
        "message": "Semantics(header: true) is a no-op on iOS/Android since Flutter 3.47; use Semantics(headingLevel: 1..6).",
    },
    {
        "code": "flutter-ignoring-semantics-removed",
        "severity": "error",
        "category": "deprecation",
        "ecosystems": frozenset({"dart", "flutter"}),
        "scope": "dart_lib",
        "pattern": re.compile(r"\bignoringSemantics\s*:"),
        "message": "ignoringSemantics is removed in Flutter 3.50; use ExcludeSemantics or SemanticsRole instead.",
    },
    {
        "code": "flutter-text-scale-factor-deprecated",
        "severity": "warn",
        "category": "deprecation",
        "ecosystems": frozenset({"dart", "flutter"}),
        "scope": "dart_lib",
        "pattern": re.compile(r"\btextScaleFactor(?:Of)?\b"),
        "message": "textScaleFactor/textScaleFactorOf is deprecated in favor of MediaQuery.textScalerOf(context).",
    },
    {
        "code": "flutter-clamped-text-scaling",
        "severity": "warn",
        "category": "deprecation",
        "ecosystems": frozenset({"dart", "flutter"}),
        "scope": "dart_lib",
        "pattern": re.compile(r"\bwithClampedTextScaling\b"),
        "message": "Avoid withClampedTextScaling; let labels wrap and adapt layout to large text scales.",
    },
    {
        "code": "flutter-will-pop-scope-removed",
        "severity": "error",
        "category": "deprecation",
        "ecosystems": frozenset({"dart", "flutter"}),
        "scope": "dart_lib",
        "pattern": re.compile(r"\bWillPopScope\b"),
        "message": "WillPopScope is removed; migrate to PopScope(canPop, onPopInvokedWithResult).",
    },
    {
        "code": "flutter-async-value-or-null-removed",
        "severity": "error",
        "category": "deprecation",
        "ecosystems": frozenset({"dart", "flutter"}),
        "scope": "dart_lib",
        "requires_riverpod_context": True,
        "pattern": re.compile(r"\.valueOrNull\b"),
        "message": "AsyncValue.valueOrNull is removed in Riverpod 3; use .value or exhaustive switch.",
    },
    {
        "code": "flutter-legacy-js-interop",
        "severity": "error",
        "category": "deprecation",
        "ecosystems": frozenset({"dart", "flutter"}),
        "scope": "dart_lib",
        "scan_with_strings": True,
        "pattern": re.compile(r"""(?:import|export)\s+['"](?:dart:(?:html|js|js_util)|package:js(?:/[^'"]*)?)['"]"""),
        "message": "Deprecated JS interop (dart:html/dart:js/dart:js_util/package:js); migrate to dart:js_interop and package:web.",
    },
    {
        "code": "dart-empty-catch",
        "severity": "warn",
        "category": "reliability",
        "ecosystems": frozenset({"dart", "flutter"}),
        "scope": "dart_lib",
        "pattern": re.compile(r"\bcatch\s*\([^)]*\)\s*\{\s*\}"),
        "message": "Empty catch block swallows errors silently; log or return a typed Failure.",
    },
    {
        "code": "ts-empty-catch",
        "severity": "warn",
        "category": "reliability",
        "ecosystems": frozenset({"typescript", "astro"}),
        "scope": "ts_src",
        "pattern": re.compile(r"\bcatch\s*(?:\([^)]*\))?\s*\{\s*\}"),
        "message": "Empty catch block swallows errors silently; log or surface the failure explicitly.",
    },
    {
        "code": "flutter-secure-storage-delete-all",
        "severity": "error",
        "category": "security",
        "ecosystems": frozenset({"dart", "flutter"}),
        "scope": "dart_lib",
        "requires_secure_storage_context": True,
        "pattern": re.compile(r"\.deleteAll\s*\("),
        "message": "Blanket deleteAll() on secure storage wipes keys outside this package namespace; delete only owned keys.",
    },
    {
        "code": "flutter-secure-storage-reset-on-error",
        "severity": "error",
        "category": "security",
        "ecosystems": frozenset({"dart", "flutter"}),
        "scope": "dart_lib",
        "pattern": re.compile(r"\bresetOnError\s*:\s*true\b"),
        "message": "resetOnError: true silently wipes secure storage on transient crypto/keystore failures.",
    },
    {
        "code": "dart-core-datetime-now",
        "severity": "warn",
        "category": "reliability",
        "ecosystems": frozenset({"dart", "flutter"}),
        "scope": "dart_lib",
        "core_only": True,
        "pattern": re.compile(r"\bDateTime\.now\s*\("),
        "message": "Avoid DateTime.now() in core/ packages; inject a Clock from package:clock.",
    },
    {
        "code": "flutter-raw-color-outside-theme",
        "severity": "warn",
        "category": "design",
        "ecosystems": frozenset({"flutter"}),
        "scope": "dart_lib",
        "exclude_packages": frozenset({"shipglows_theme"}),
        "pattern": re.compile(r"\b(?:Colors\.(?!transparent\b)[A-Za-z_]\w*|Color\s*\(\s*0x[0-9A-Fa-f]{6,8}\s*\))"),
        "message": "Raw color literal outside shipglows_theme; consume semantic roles from Theme.of(context) or ShipglowsTheme.",
    },
)

DEMO_SEGMENTS = frozenset({"demo", "demos", "example", "examples", "gallery", "fixture", "fixtures"})
EXTRA_SKIP_DIRS = check_pins.SKIP_DIRS | {
    "ephemeral",
    "windows",
    "macos",
    "linux",
    "ios",
    "android",
    "worktrees",
    "wt-windows",
    ".playwright-mcp",
    ".shipglows-blitz",
    ".shipglows-auto",
}
LAYER_NAMES = (
    "foundation",
    "core",
    "services",
    "components",
    "features",
    "bundles",
    "desktop",
    "analyzer_plugin",
    "typescript",
    "astro",
    "contract",
    "service",
    "packages",
)
VALID_ECOSYSTEMS = frozenset({"dart", "flutter", "typescript", "astro", "python", "analyzer_plugin", "contract", "service"})

_SECRET_PATTERN_RE = re.compile(
    r"(?:gh[pousr]_[A-Za-z0-9]{16,}"
    r"|github_pat_[A-Za-z0-9_]{16,}"
    r"|sk-(?:live|test|proj|ant|or-)?[A-Za-z0-9_-]{20,}"
    r"|AIza[A-Za-z0-9_-]{20,}"
    r"|opr_live_[A-Za-z0-9_-]{12,}"
    r"|sg_(?:live|test|hook|pat|sec)_[A-Za-z0-9_-]{16,}"
    r"|whsec_[A-Za-z0-9]{16,}"
    r"|AKIA[0-9A-Z]{16}"
    r"|sbp_[a-f0-9]{30,}"
    r"|xox[baprs]-[A-Za-z0-9-]{16,}"
    r"|-----BEGIN (?:RSA |EC |OPENSSH |PRIVATE )?KEY-----)"
)
_ABS_PATH_RE = re.compile(
    r"(?:(?<![A-Za-z0-9])[A-Za-z]:\\|(?<![A-Za-z0-9])[A-Za-z]:/(?:Users|home|Windows|Program)|/home/[A-Za-z0-9._-]+/|/Users/[A-Za-z0-9._-]+/)"
)
_GITHUB_REMOTE_RE = re.compile(
    r"(?:git@github\.com:|ssh://(?:[^@/]+@)?github\.com/|https://(?:[^@/]+@)?github\.com/)([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+?)(?:\.git)?/?$",
    re.IGNORECASE,
)
_DEPENDENCY_NAME_RE = re.compile(r"^\s{2}([a-zA-Z_][a-zA-Z0-9_]*):")
_PATH_DEP_LINE_RE = re.compile(r"""^\s+path:\s*["']?([^"'\s#]+)""")
_LINK_DEP_RE = re.compile(r"^(?:link|file):(.+)$")
_SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{0,99}$")
_WORD_RE = re.compile(r"[^\W_]+")
_DUPLICATE_SUFFIX_RE = re.compile(r"(?:-pr-check|-ci)$")

# Bilingual FR/EN bridge complementing tools/semantic_rank.py for offline lexical search.
_BILINGUAL_GROUPS: tuple[frozenset[str], ...] = (
    frozenset({"calendrier", "calendar", "agenda", "date", "dates", "periode", "period"}),
    frozenset({"authentification", "authentifier", "auth", "clerk", "oidc", "pkce", "connexion", "login", "signin"}),
    frozenset({"nouveautes", "nouveaute", "changelog", "updates", "release", "releases"}),
    frozenset({"retours", "retour", "feedback", "roadmap", "feuille", "vote", "votes", "idee", "idees"}),
    frozenset({"fenetre", "fenetres", "window", "chrome", "titlebar", "overlay", "pin", "tray", "bureau", "desktop"}),
    frozenset({"clavier", "raccourci", "raccourcis", "hotkey", "hotkeys", "shortcut", "shortcuts"}),
    frozenset({"commande", "commandes", "command", "palette", "menu"}),
    frozenset({"notification", "notifications", "alerte", "alertes", "rappel", "rappels", "reminder"}),
    frozenset({"icone", "icones", "icon", "icons", "lucide"}),
    frozenset({"police", "polices", "font", "fonts", "typographie", "typography"}),
    frozenset({"theme", "themes", "tokens", "design", "style", "couleur", "couleurs", "dark", "clair", "sombre"}),
    frozenset({"sync", "synchronisation", "synchroniser", "reconciliation", "tombstone", "offline", "horsligne", "cache"}),
    frozenset({"compte", "account", "suppression", "deletion", "effacement", "erasure", "rgpd", "gdpr"}),
    frozenset({"tache", "taches", "task", "tasks", "todo", "suivi"}),
    frozenset({"email", "emails", "mail", "mailbox", "courriel", "newsletter", "newsletters", "infolettre"}),
    frozenset({"audio", "son", "capture", "waveform", "visualisation", "visualization", "micro"}),
    frozenset({"video", "camera", "photo", "media", "image", "annotation", "ocr"}),
    frozenset({"verrou", "verrouillage", "lock", "vault", "coffre", "securite", "security", "chiffrement"}),
    frozenset({"analytics", "audience", "mesure", "cnil", "statistiques", "metriques", "metrics"}),
    frozenset({"seo", "sitemap", "schema", "jsonld", "breadcrumbs", "ariane", "bio", "legal", "mentions"}),
    frozenset({"langue", "langues", "i18n", "l10n", "traduction", "translation", "hreflang", "locale", "locales"}),
    frozenset({"quiz", "questionnaire", "qcm", "onboarding", "parcours", "guide", "visite", "tour"}),
    frozenset({"rituel", "rituels", "ritual", "rituals", "journal", "habitudes", "emotions", "feelings"}),
    frozenset({"relation", "relations", "contact", "contacts", "crm"}),
    frozenset({"ia", "ai", "llm", "openrouter", "ollama", "modele", "modeles", "agent", "agents"}),
    frozenset({"annuler", "undo", "redo", "corbeille", "trash", "restore"}),
    frozenset({"fichier", "fichiers", "stockage", "storage", "blob", "pdf", "xml", "markdown", "editeur", "editor"}),
    frozenset({"navigation", "sidebar", "barre", "laterale", "split", "panneau", "zoom", "swipe"}),
    frozenset({"contenu", "content", "article", "articles", "taxonomie", "taxonomy", "wikilink", "wikilinks"}),
    frozenset({"gamification", "xp", "badge", "badges", "streak"}),
    frozenset({"mise", "jour", "updater", "winsparkle", "apk"}),
    frozenset({"avis", "review", "reviews", "note", "notes"}),
    frozenset({"accessibilite", "a11y", "clavier", "contrast", "contraste", "lint", "lints"}),
)


class CapabilitiesError(ValueError):
    """Redacted error raised by shared capabilities scanning or queries."""


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _normalize_text(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text.lower())
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch))


def _tokenize(text: str) -> list[str]:
    norm = _normalize_text(text).replace("hors-ligne", "horsligne").replace("hors ligne", "horsligne")
    return [tok for tok in _WORD_RE.findall(norm) if len(tok) > 1]


def _expand_concepts(tokens: Sequence[str]) -> set[str]:
    expanded = set(tokens)
    for tok in tokens:
        for group in _BILINGUAL_GROUPS:
            if tok in group:
                expanded.update(group)
    return expanded


def _safe_read_text(path: Path, max_bytes: int = MAX_MANIFEST_BYTES) -> str:
    try:
        st = path.lstat()
    except OSError as exc:
        raise CapabilitiesError(f"cannot stat {path.name}: {exc}") from exc
    if path.is_symlink():
        raise CapabilitiesError(f"refusing symlink manifest: {path.name}")
    if st.st_size > max_bytes:
        raise CapabilitiesError(f"manifest exceeds size cap ({max_bytes} bytes): {path.name}")
    return path.read_text(encoding="utf-8", errors="replace")


def _assert_no_secrets(value: str, label: str) -> None:
    if _SECRET_PATTERN_RE.search(value):
        raise CapabilitiesError(f"potential secret detected in {label}; refusing to persist")


def _sanitize_text(value: str, label: str, max_len: int = 400) -> str:
    collapsed = re.sub(r"\s+", " ", value).strip()
    _assert_no_secrets(collapsed, label)
    redacted = redact_text(collapsed)
    redacted = _ABS_PATH_RE.sub("<path>/", redacted)
    return redacted[:max_len].strip()


def _assert_no_absolute_paths_in_payload(payload: Any, trail: str = "root") -> None:
    if isinstance(payload, str):
        _assert_no_secrets(payload, trail)
        if _ABS_PATH_RE.search(payload):
            raise CapabilitiesError(f"absolute host path forbidden in registry output at {trail}")
    elif isinstance(payload, list):
        for idx, item in enumerate(payload):
            _assert_no_absolute_paths_in_payload(item, f"{trail}[{idx}]")
    elif isinstance(payload, dict):
        for key, val in payload.items():
            if isinstance(key, str):
                _assert_no_secrets(key, f"{trail}.<key>")
                if _ABS_PATH_RE.search(key):
                    raise CapabilitiesError(f"absolute host path forbidden in registry output key at {trail}")
            _assert_no_absolute_paths_in_payload(val, f"{trail}.{key}")


def _assert_contained_dir(root: Path, candidate: Path, label: str) -> Path:
    if candidate.is_symlink():
        raise CapabilitiesError(f"refusing symlink {label}")
    resolved_root = root.resolve()
    resolved = candidate.resolve()
    if not resolved.is_relative_to(resolved_root):
        raise CapabilitiesError(f"{label} escapes workspace boundary")
    return resolved


def _is_relative_path_portable(rel: str) -> bool:
    if not rel or rel.startswith(("/", "\\")):
        return False
    if ".." in rel.split("/"):
        return False
    if check_portable_path_segments(rel) is not None:
        return False
    return is_windows_compatible_git_path(rel)


def _extract_github_repo(repo_dir: Path) -> str | None:
    git_config = repo_dir / ".git" / "config"
    if not git_config.is_file() or git_config.is_symlink():
        return None
    try:
        text = _safe_read_text(git_config, max_bytes=64 * 1024)
    except CapabilitiesError:
        return None
    in_origin = False
    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith("[") and line.endswith("]"):
            in_origin = line.lower() == '[remote "origin"]'
            continue
        if in_origin and line.lower().startswith("url"):
            parts = line.split("=", 1)
            if len(parts) != 2:
                continue
            url = parts[1].strip()
            match = _GITHUB_REMOTE_RE.match(url)
            if match:
                return match.group(1)
            return None
    return None


def _analyzer_plugins(directory: Path) -> dict[str, Path]:
    """Read only local plugins declared under the top-level plugins key."""
    options = directory / "analysis_options.yaml"
    if options.is_symlink() or not options.is_file():
        return {}
    deps = parse_pubspec_fields(_safe_read_text(options), sections=("plugins:",))["dependencies"]
    return {name: (directory / info["path"]).resolve() for name, info in deps.items() if info.get("path")}


def parse_pubspec_fields(text: str, *, sections: tuple[str, ...] = ("dependencies:", "dev_dependencies:")) -> dict[str, Any]:
    """Parse name, description (including multiline YAML scalars), version, environment SDK, workspace, and dependencies."""
    lines = text.splitlines()
    name = ""
    description = ""
    version = ""
    sdk_constraint = ""
    is_workspace_root = False
    in_deps = False
    in_env = False
    deps: dict[str, dict[str, str]] = {}
    current_dep: str | None = None

    idx = 0
    while idx < len(lines):
        raw = lines[idx]
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            idx += 1
            continue

        indent = len(raw) - len(raw.lstrip(" "))
        if indent == 0:
            in_deps = False
            in_env = False
            current_dep = None
            if stripped.startswith("name:"):
                name = stripped.split(":", 1)[1].strip().strip("\"'")
            elif stripped.startswith("version:"):
                version = stripped.split(":", 1)[1].strip().strip("\"'")
            elif stripped == "environment:" or stripped.startswith("environment:"):
                env_rest = stripped.split(":", 1)[1].strip()
                if env_rest.startswith("{") and env_rest.endswith("}"):
                    flow_sdk = re.search(r"""\bsdk\s*:\s*(?:"([^"]+)"|'([^']+)'|([^,}\s#]+))""", env_rest)
                    if flow_sdk:
                        candidate = (flow_sdk.group(1) or flow_sdk.group(2) or flow_sdk.group(3) or "").strip()
                        if candidate and not re.fullmatch(r"[>|][+-]?\d*", candidate):
                            sdk_constraint = candidate
                else:
                    in_env = True
            elif stripped == "workspace:" or stripped.startswith("workspace:"):
                is_workspace_root = True
            elif stripped in sections:
                scope = stripped[:-1]
                in_deps = True
            elif stripped.startswith("description:"):
                rest = stripped.split(":", 1)[1].strip()
                if rest in {">", ">-", ">+", "|", "|-", "|+"} or re.fullmatch(r"[>|][+-]?\d*", rest):
                    block_lines: list[str] = []
                    idx += 1
                    block_indent: int | None = None
                    while idx < len(lines):
                        nxt = lines[idx]
                        nxt_stripped = nxt.strip()
                        if not nxt_stripped:
                            if block_lines:
                                block_lines.append("")
                            idx += 1
                            continue
                        nxt_indent = len(nxt) - len(nxt.lstrip(" "))
                        if nxt_indent == 0:
                            break
                        if block_indent is None:
                            block_indent = nxt_indent
                        if nxt_indent < block_indent:
                            break
                        block_lines.append(nxt[block_indent:].rstrip())
                        idx += 1
                    if rest.startswith("|"):
                        description = " ".join(ln for ln in block_lines if ln).strip()
                    else:
                        description = " ".join(ln.strip() for ln in block_lines if ln.strip()).strip()
                    continue
                if (rest.startswith('"') and rest.endswith('"') and len(rest) >= 2) or (
                    rest.startswith("'") and rest.endswith("'") and len(rest) >= 2
                ):
                    description = rest[1:-1]
                elif rest.startswith(('"', "'")):
                    quote = rest[0]
                    buf = [rest[1:]]
                    idx += 1
                    while idx < len(lines):
                        nxt = lines[idx]
                        if nxt.strip().endswith(quote):
                            buf.append(nxt.strip()[:-1])
                            idx += 1
                            break
                        buf.append(nxt.strip())
                        idx += 1
                    description = " ".join(part for part in buf if part).strip()
                    continue
                else:
                    description = rest
        elif in_env:
            sdk_match = re.match(r"^\s+sdk:\s*(.*)$", raw)
            if sdk_match:
                val = sdk_match.group(1).strip()
                if len(val) >= 2 and val[0] in {"'", '"'} and val.find(val[0], 1) > 0:
                    candidate = val[1 : val.find(val[0], 1)].strip()
                else:
                    candidate = re.split(r"\s+#", val, maxsplit=1)[0].strip().strip("\"'")
                if candidate and not re.fullmatch(r"[>|][+-]?\d*", candidate):
                    sdk_constraint = candidate
        elif in_deps:
            dep_match = _DEPENDENCY_NAME_RE.match(raw)
            if dep_match:
                current_dep = dep_match.group(1)
                after = stripped.split(":", 1)[1].strip().strip("\"'") if ":" in stripped else ""
                deps[current_dep] = {"spec": after, "scope": scope}
            elif current_dep is not None:
                path_match = _PATH_DEP_LINE_RE.match(raw)
                if path_match:
                    deps[current_dep]["path"] = path_match.group(1)
        idx += 1

    return {
        "name": name,
        "description": description,
        "version": version,
        "sdk_constraint": sdk_constraint,
        "is_workspace_root": is_workspace_root,
        "dependencies": deps,
    }


def parse_pyproject_fields(text: str) -> dict[str, Any]:
    if tomllib is not None:
        try:
            data = tomllib.loads(text)
            proj = data.get("project") if isinstance(data.get("project"), dict) else {}
            poetry = (
                data.get("tool", {}).get("poetry")
                if isinstance(data.get("tool"), dict) and isinstance(data["tool"].get("poetry"), dict)
                else {}
            )
            name = str(proj.get("name") or poetry.get("name") or "").strip()
            description = str(proj.get("description") or poetry.get("description") or "").strip()
            version = str(proj.get("version") or poetry.get("version") or "").strip()
            deps_raw = proj.get("dependencies") or []
            deps: list[str] = []
            if isinstance(deps_raw, list):
                for item in deps_raw:
                    if isinstance(item, str):
                        pkg = re.split(r"[<>=!~;\[\s]", item.strip(), maxsplit=1)[0]
                        if pkg:
                            deps.append(pkg)
            return {"name": name, "description": description, "version": version, "dependencies": deps}
        except Exception:
            pass
    name_m = re.search(r'^name\s*=\s*["\']([^"\']+)["\']', text, re.MULTILINE)
    desc_m = re.search(r'^description\s*=\s*["\']([^"\']+)["\']', text, re.MULTILINE)
    ver_m = re.search(r'^version\s*=\s*["\']([^"\']+)["\']', text, re.MULTILINE)
    return {
        "name": name_m.group(1).strip() if name_m else "",
        "description": desc_m.group(1).strip() if desc_m else "",
        "version": ver_m.group(1).strip() if ver_m else "",
        "dependencies": [],
    }


def _repo_dir_to_engine_slug(repo_dir: Path) -> str:
    known = check_pins.ENGINE_DIR_TO_REPO.get(repo_dir.name)
    if known:
        return known
    marker = repo_dir / ENGINE_MARKER_FILENAME
    if marker.is_file() and not marker.is_symlink():
        try:
            data = json.loads(_safe_read_text(marker, max_bytes=32 * 1024))
            slug = data.get("slug") if isinstance(data, dict) else None
            if isinstance(slug, str) and _SLUG_RE.match(slug):
                return slug
        except (CapabilitiesError, json.JSONDecodeError):
            pass
    name = repo_dir.name.lower()
    if name.startswith("shipglows-"):
        return name[len("shipglows-") :]
    return name


def _is_engine_repo(repo_dir: Path) -> bool:
    name = repo_dir.name
    if _DUPLICATE_SUFFIX_RE.search(name):
        return False
    if name in check_pins.ENGINE_DIR_TO_REPO:
        return True
    if name.lower().endswith("-engine"):
        return True
    if (repo_dir / ENGINE_MARKER_FILENAME).is_file() and not (repo_dir / ENGINE_MARKER_FILENAME).is_symlink():
        return True
    if (repo_dir / "tool" / "provide-engines.sh").is_file() and not (repo_dir / "tool" / "provide-engines.sh").is_symlink():
        return True
    return False


def _is_demo_path(rel_path: str, name: str) -> bool:
    segments = [seg.lower() for seg in rel_path.split("/") if seg]
    if any(seg in DEMO_SEGMENTS for seg in segments):
        return True
    low_name = name.lower()
    return low_name.endswith(("_example", "_demo", "-fixture", "_fixture")) or low_name == "shipglows_gallery"


def _infer_layer(rel_path: str, ecosystem: str) -> str:
    if ecosystem in {"analyzer_plugin", "contract", "service"}:
        return ecosystem
    segments = [seg.lower() for seg in rel_path.split("/") if seg]
    for candidate in ("foundation", "core", "services", "components", "features", "bundles", "desktop"):
        if candidate in segments:
            return candidate
    if "analyzer_plugins" in segments:
        return "analyzer_plugin"
    if "typescript" in segments:
        return "typescript"
    if "packages" in segments:
        if ecosystem == "astro":
            return "astro"
        return "packages"
    return ecosystem


def _infer_keywords(name: str, layer: str, ecosystem: str, description: str, extra: Sequence[str] = ()) -> list[str]:
    raw_tokens = _tokenize(" ".join([name.replace("@shipglows/", ""), layer, ecosystem, description, *extra]))
    seen: list[str] = []
    for tok in raw_tokens:
        if tok in {"shipglows", "flutter", "dart", "apps", "app", "shared", "package", "packages", "pour", "les", "des", "une", "avec"}:
            continue
        if tok not in seen:
            seen.append(tok)
        if len(seen) >= 24:
            break
    return seen


def _normalize_short_pkg_name(name: str) -> str:
    short = name.strip().lower()
    if short.startswith("@shipglows/"):
        short = short[len("@shipglows/"):]
    for prefix in ("shipglows_", "shipglows-", "astro-", "astro_"):
        if short.startswith(prefix):
            short = short[len(prefix):]
    return short.replace("-", "_")


def _has_native_code(pkg_dir: Path | None) -> bool:
    if pkg_dir is None or _is_reparse_link(pkg_dir) or not pkg_dir.is_dir():
        return False
    for dp, dns, fns in os.walk(pkg_dir):
        dns[:] = [d for d in dns if d not in _KIND_SKIP_DIRS and not _is_reparse_link(Path(dp) / d)]
        for fn in fns:
            if Path(fn).suffix.lower() in _NATIVE_SOURCE_EXTS:
                return True
    return False


def _infer_package_kind(
    name: str,
    ecosystem: str,
    layer: str,
    *,
    is_demo: bool = False,
    standalone_app: bool = False,
    description: str = "",
    raw_dependencies: Sequence[str] = (),
    pkg_dir: Path | None = None,
    explicit_kind: str | None = None,
) -> str:
    if explicit_kind is not None:
        if explicit_kind not in VALID_PACKAGE_KINDS:
            raise CapabilitiesError(f"invalid package_kind: {explicit_kind}")
        return explicit_kind
    if is_demo or ecosystem in {"contract", "analyzer_plugin"} or name.lower() in {"shipglows_lints", "shipglows_test_kit"}:
        return "contract_tooling"
    short = _normalize_short_pkg_name(name)
    tokens = set(short.split("_"))
    deps_lower = {d.lower() for d in raw_dependencies}
    has_critical_dep = bool(deps_lower & _CRITICAL_DEP_NAMES) or any(
        d.startswith(_CRITICAL_DEP_PREFIXES) for d in deps_lower
    )
    has_critical_name = bool(tokens & _CRITICAL_NAME_TOKENS) or short in _CRITICAL_EXACT_NAMES
    if short in _DATA_BANK_NAMES or (
        bool(_DATA_BANK_DESC_RE.search(description)) and not has_critical_name and not has_critical_dep
    ):
        return "data_bank"
    if standalone_app or layer in {"services", "desktop"}:
        return "critical_code"
    if ecosystem == "astro" and short in _CRITICAL_ASTRO_NAMES:
        return "critical_code"
    if has_critical_name or has_critical_dep or _has_native_code(pkg_dir):
        return "critical_code"
    return "ui_interface"


def _validate_sidecar(data: Any, repo_slug: str) -> list[dict[str, Any]]:
    if not isinstance(data, dict) or data.get("schema_version") != 1:
        raise CapabilitiesError(f"{repo_slug}: {SIDECAR_FILENAME} must have schema_version=1")
    caps = data.get("capabilities")
    if not isinstance(caps, list):
        raise CapabilitiesError(f"{repo_slug}: {SIDECAR_FILENAME} capabilities must be a list")
    validated: list[dict[str, Any]] = []
    for idx, entry in enumerate(caps):
        if not isinstance(entry, dict):
            raise CapabilitiesError(f"{repo_slug}: sidecar capabilities[{idx}] must be an object")
        name = entry.get("name")
        ecosystem = entry.get("ecosystem", "service")
        rel_path = entry.get("path", ".")
        description = entry.get("description", "")
        keywords = entry.get("keywords", [])
        if not isinstance(name, str) or not name.strip() or len(name) > 120:
            raise CapabilitiesError(f"{repo_slug}: sidecar capabilities[{idx}] invalid name")
        if ecosystem not in VALID_ECOSYSTEMS:
            raise CapabilitiesError(f"{repo_slug}: sidecar capabilities[{idx}] invalid ecosystem: {ecosystem}")
        if not isinstance(rel_path, str) or (rel_path != "." and not _is_relative_path_portable(rel_path)):
            raise CapabilitiesError(f"{repo_slug}: sidecar capabilities[{idx}] invalid path")
        if not isinstance(description, str):
            raise CapabilitiesError(f"{repo_slug}: sidecar capabilities[{idx}] description must be string")
        if not isinstance(keywords, list) or not all(isinstance(k, str) for k in keywords):
            raise CapabilitiesError(f"{repo_slug}: sidecar capabilities[{idx}] keywords must be strings")
        raw_kind = entry.get("package_kind")
        explicit_kind: str | None = None
        if raw_kind is not None:
            if not isinstance(raw_kind, str) or raw_kind not in VALID_PACKAGE_KINDS:
                raise CapabilitiesError(f"{repo_slug}: sidecar capabilities[{idx}] invalid package_kind: {raw_kind}")
            explicit_kind = raw_kind
        validated.append(
            {
                "name": _sanitize_text(name, f"{repo_slug}:{SIDECAR_FILENAME}[{idx}].name", 120),
                "ecosystem": ecosystem,
                "layer": _sanitize_text(str(entry.get("layer", ecosystem)), f"{repo_slug}:layer", 40),
                "path": rel_path.replace("\\", "/"),
                "version": _sanitize_text(str(entry.get("version") or ""), f"{repo_slug}:version", 40) or None,
                "description": _sanitize_text(description, f"{repo_slug}:{SIDECAR_FILENAME}[{idx}].description", 400),
                "keywords": [k.strip().lower() for k in keywords if k.strip()][:24],
                "is_demo": bool(entry.get("is_demo", False)),
                **({"package_kind": explicit_kind} if explicit_kind is not None else {}),
                "depends_on": [str(d).strip() for d in entry.get("depends_on", []) if isinstance(d, str) and d.strip()],
                "source": "sidecar",
            }
        )
    return validated


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _walk_repo_dirs(repo_root: Path) -> list[Path]:
    dirs: list[Path] = []
    root_resolved = repo_root.resolve()
    for root, subdirs, _ in os.walk(root_resolved):
        cur = Path(root)
        kept: list[str] = []
        for sub in sorted(subdirs):
            if sub in EXTRA_SKIP_DIRS:
                continue
            cand = cur / sub
            if cand.is_symlink():
                continue
            kept.append(sub)
        subdirs[:] = kept
        dirs.append(cur)
    return sorted(set(dirs))


def _scan_engine(repo_dir: Path, workspace_root: Path) -> tuple[dict[str, Any], list[dict[str, Any]], list[dict[str, str]]]:
    _assert_contained_dir(workspace_root, repo_dir, f"engine {repo_dir.name}")
    slug = _repo_dir_to_engine_slug(repo_dir)
    github_repo = _extract_github_repo(repo_dir)
    head = check_pins._git_head(repo_dir) if (repo_dir / ".git").exists() else ""
    capabilities: list[dict[str, Any]] = []
    contract_mirrors: list[dict[str, str]] = []
    seen_ids: set[str] = set()

    def add_cap(item: dict[str, Any], *, pkg_dir: Path | None = None) -> None:
        cap_id = f"{slug}:{item['ecosystem']}:{item['name']}"
        if cap_id in seen_ids:
            return
        seen_ids.add(cap_id)
        pkg_kind = _infer_package_kind(
            item["name"],
            item["ecosystem"],
            item["layer"],
            is_demo=bool(item.get("is_demo", False)),
            standalone_app=bool(item.get("standalone_app", False)),
            description=str(item.get("description") or ""),
            raw_dependencies=item.get("raw_dependencies", ()),
            pkg_dir=pkg_dir,
            explicit_kind=item.get("package_kind"),
        )
        item["id"] = cap_id
        item["engine"] = slug
        item["engine_dir"] = repo_dir.name
        item["package_kind"] = pkg_kind
        item["audit_profile"] = PACKAGE_KIND_TO_AUDIT_PROFILE[pkg_kind]
        item["security_audit_required"] = pkg_kind == "critical_code"
        item["keywords"] = _infer_keywords(
            item["name"], item["layer"], item["ecosystem"], item["description"], item.get("keywords", [])
        )
        capabilities.append(item)

    # 1. Optional declarative sidecar
    sidecar = repo_dir / SIDECAR_FILENAME
    if sidecar.is_file() and not sidecar.is_symlink():
        raw_sidecar = json.loads(_safe_read_text(sidecar, max_bytes=MAX_SIDECAR_BYTES))
        for entry in _validate_sidecar(raw_sidecar, slug):
            add_cap(entry)

    # 2. Walk manifests inside engine
    for directory in _walk_repo_dirs(repo_dir):
        rel_dir = "." if directory == repo_dir.resolve() else directory.relative_to(repo_dir.resolve()).as_posix()
        if rel_dir != "." and not _is_relative_path_portable(rel_dir):
            continue

        # Dart / Flutter / Analyzer plugin
        pubspec = directory / "pubspec.yaml"
        if pubspec.is_file() and not pubspec.is_symlink():
            parsed = parse_pubspec_fields(_safe_read_text(pubspec))
            pkg_name = parsed["name"]
            is_umbrella = parsed["is_workspace_root"] and not (directory / "lib").is_dir()
            if pkg_name and not is_umbrella:
                if "analyzer_plugins" in rel_dir.split("/"):
                    eco = "analyzer_plugin"
                elif parsed["dependencies"].get("flutter", {}).get("scope") == "dependencies":
                    eco = "flutter"
                else:
                    eco = "dart"
                # A standalone Flutter operator app is an entry point, not a
                # library expected to have downstream importers.
                main = directory / "lib" / "main.dart"
                standalone = (eco == "flutter" and directory.name == "app"
                              and not main.parent.is_symlink() and not main.is_symlink() and main.is_file())
                dep_names = sorted(parsed["dependencies"].keys())
                add_cap(
                    {
                        "name": _sanitize_text(pkg_name, f"{slug}:{rel_dir}/pubspec.yaml", 120),
                        "ecosystem": eco,
                        "layer": _infer_layer(rel_dir, eco),
                        "path": rel_dir,
                        "version": _sanitize_text(parsed["version"], f"{slug}:{rel_dir}:version", 40) or None,
                        "description": _sanitize_text(parsed["description"], f"{slug}:{rel_dir}:desc", 400),
                        "is_demo": _is_demo_path(rel_dir, pkg_name),
                        **({"standalone_app": True} if standalone else {}),
                        "raw_dependencies": dep_names,
                        "raw_dev": [name for name in dep_names
                                    if parsed["dependencies"][name]["scope"] == "dev_dependencies"],
                        "_sdk_constraint": parsed.get("sdk_constraint", ""),
                        "depends_on": [],
                        "source": "pubspec.yaml",
                    },
                    pkg_dir=directory,
                )

        # TypeScript / Astro
        pkg_json = directory / "package.json"
        if pkg_json.is_file() and not pkg_json.is_symlink():
            try:
                data = json.loads(_safe_read_text(pkg_json))
            except (CapabilitiesError, json.JSONDecodeError):
                data = None
            if isinstance(data, dict):
                pkg_name = str(data.get("name") or "").strip()
                is_umbrella = rel_dir == "." and (
                    isinstance(data.get("workspaces"), (list, dict))
                    or (directory / "pnpm-workspace.yaml").is_file()
                    or (bool(data.get("private")) and not (directory / "src").is_dir() and not (directory / "index.ts").is_file())
                )
                if pkg_name and not is_umbrella:
                    all_deps: dict[str, str] = {}
                    for sec in ("dependencies", "devDependencies", "peerDependencies", "optionalDependencies"):
                        section_val = data.get(sec)
                        if isinstance(section_val, dict):
                            for k, v in section_val.items():
                                if isinstance(v, str):
                                    all_deps[k] = v
                    is_astro = pkg_name.startswith("@shipglows/astro-") or "astro" in all_deps or "astro" in rel_dir.split("/")
                    eco = "astro" if is_astro else "typescript"
                    exports_val = data.get("exports")
                    subpaths: list[str] = []
                    if isinstance(exports_val, dict):
                        subpaths = sorted(k for k in exports_val.keys() if isinstance(k, str) and k.startswith("."))[:30]
                    add_cap(
                        {
                            "name": _sanitize_text(pkg_name, f"{slug}:{rel_dir}/package.json", 120),
                            "ecosystem": eco,
                            "layer": _infer_layer(rel_dir, eco),
                            "path": rel_dir,
                            "version": _sanitize_text(str(data.get("version") or ""), f"{slug}:{rel_dir}:version", 40) or None,
                            "description": _sanitize_text(str(data.get("description") or ""), f"{slug}:{rel_dir}:desc", 400),
                            "exports": subpaths,
                            "is_demo": _is_demo_path(rel_dir, pkg_name),
                            "raw_dependencies": sorted(all_deps.keys()),
                            "depends_on": [],
                            "source": "package.json",
                        },
                        pkg_dir=directory,
                    )
                    # Record contract mirror files (e.g. packages/updates/contract/*.json)
                    contract_dir = directory / "contract"
                    if contract_dir.is_dir() and not contract_dir.is_symlink():
                        contract_key = directory.name.lower()
                        for cf in sorted(contract_dir.glob("*.json")):
                            if cf.is_file() and not cf.is_symlink():
                                contract_mirrors.append(
                                    {
                                        "engine": slug,
                                        "package": pkg_name,
                                        "contract_name": contract_key,
                                        "filename": cf.name,
                                        "path": f"{rel_dir}/contract/{cf.name}",
                                        "sha256": _sha256_file(cf),
                                    }
                                )

        # Python pyproject.toml
        pyproject = directory / "pyproject.toml"
        if pyproject.is_file() and not pyproject.is_symlink():
            parsed = parse_pyproject_fields(_safe_read_text(pyproject))
            pkg_name = parsed["name"]
            if pkg_name:
                add_cap(
                    {
                        "name": _sanitize_text(pkg_name, f"{slug}:{rel_dir}/pyproject.toml", 120),
                        "ecosystem": "python",
                        "layer": _infer_layer(rel_dir, "python"),
                        "path": rel_dir,
                        "version": _sanitize_text(parsed["version"], f"{slug}:{rel_dir}:version", 40) or None,
                        "description": _sanitize_text(parsed["description"], f"{slug}:{rel_dir}:desc", 400),
                        "is_demo": _is_demo_path(rel_dir, pkg_name),
                        "raw_dependencies": sorted(parsed["dependencies"]),
                        "depends_on": [],
                        "source": "pyproject.toml",
                    },
                    pkg_dir=directory,
                )

    # 3. Cross-language shared/<name>/ contracts
    shared_dir = repo_dir / "shared"
    if shared_dir.is_dir() and not shared_dir.is_symlink():
        for child in sorted(shared_dir.iterdir(), key=lambda p: p.name.lower()):
            if not child.is_dir() or child.is_symlink() or child.name.startswith("."):
                continue
            files = [f for f in sorted(child.iterdir()) if f.is_file() and not f.is_symlink() and f.suffix.lower() in {".json", ".md"}]
            if not files:
                continue
            hashes = {f.name: _sha256_file(f) for f in files if f.suffix.lower() == ".json"}
            desc = f"Shared cross-language contract ({', '.join(f.name for f in files[:6])})."
            add_cap(
                {
                    "name": _sanitize_text(child.name, f"{slug}:shared/{child.name}", 120),
                    "ecosystem": "contract",
                    "layer": "contract",
                    "path": f"shared/{child.name}",
                    "version": None,
                    "description": _sanitize_text(desc, f"{slug}:shared/{child.name}", 400),
                    "schema_hashes": hashes,
                    "is_demo": False,
                    "raw_dependencies": [],
                    "depends_on": [],
                    "source": "shared/",
                }
            )

    # 4. contracts/*.schema.json contracts
    contracts_dir = repo_dir / "contracts"
    if contracts_dir.is_dir() and not contracts_dir.is_symlink():
        for cf in sorted(contracts_dir.glob("*.schema.json")):
            if not cf.is_file() or cf.is_symlink():
                continue
            stem = cf.name[: -len(".schema.json")]
            desc = f"JSON schema contract ({cf.name})."
            try:
                schema_obj = json.loads(_safe_read_text(cf))
                if isinstance(schema_obj, dict) and isinstance(schema_obj.get("title"), str):
                    desc = f"{schema_obj['title']} ({cf.name})."
            except (CapabilitiesError, json.JSONDecodeError):
                pass
            add_cap(
                {
                    "name": _sanitize_text(stem, f"{slug}:contracts/{cf.name}", 120),
                    "ecosystem": "contract",
                    "layer": "contract",
                    "path": f"contracts/{cf.name}",
                    "version": None,
                    "description": _sanitize_text(desc, f"{slug}:contracts/{cf.name}", 400),
                    "schema_hashes": {cf.name: _sha256_file(cf)},
                    "is_demo": False,
                    "raw_dependencies": [],
                    "depends_on": [],
                    "source": "contracts/",
                }
            )

    capabilities.sort(key=lambda item: item["id"])
    engine_meta: dict[str, Any] = {
        "slug": slug,
        "repo_dir": repo_dir.name,
        "github_repo": github_repo,
        "head_sha": head[:12] if head else None,
        "capability_count": len(capabilities),
        "non_demo_capability_count": sum(1 for c in capabilities if not c["is_demo"]),
    }
    return engine_meta, capabilities, contract_mirrors


def _collect_consumer_projects(
    workspace_root: Path,
    engine_dirs: Mapping[str, str],
    capabilities_by_name: Mapping[str, list[dict[str, Any]]],
    engines_root: Path | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    projects: list[dict[str, Any]] = []
    pin_drift_consumers: list[dict[str, str]] = []
    remote_tips: dict[Path, str] = {}
    effective_engines_root = engines_root.resolve() if engines_root else workspace_root.resolve()

    for child in sorted(workspace_root.iterdir(), key=lambda p: p.name.lower()):
        if not child.is_dir() or child.is_symlink() or child.name.startswith("."):
            continue
        if child.name in EXTRA_SKIP_DIRS or _DUPLICATE_SUFFIX_RE.search(child.name):
            continue
        if child.name in engine_dirs:
            continue
        if not (child / ".git").exists():
            continue

        _assert_contained_dir(workspace_root, child, f"project {child.name}")
        slug = child.name.lower()
        github_repo = _extract_github_repo(child)
        has_stack_json = (child / "shipglows_data" / "stack.json").is_file()
        memory_dir = child / "shipglows_data" / "memory"
        zone_memory_count = 0
        if memory_dir.is_dir() and not memory_dir.is_symlink():
            zone_memory_count = sum(1 for f in memory_dir.iterdir() if f.is_file() and f.suffix.lower() == ".md")

        # Sidecar central services (optional)
        consumed_cap_ids: set[str] = set()
        consumed_surfaces: dict[str, set[str]] = {}
        engine_pin_states: dict[str, str] = {}

        for directory in _walk_repo_dirs(child):
            rel_dir = "." if directory == child.resolve() else directory.relative_to(child.resolve()).as_posix()
            if rel_dir != "." and not _is_relative_path_portable(rel_dir):
                continue

            surface_caps: set[str] = set()
            surface_engines: dict[str, Path] = {}

            # Dart / Flutter pubspec.yaml
            pubspec = directory / "pubspec.yaml"
            if pubspec.is_file() and not pubspec.is_symlink():
                try:
                    parsed = parse_pubspec_fields(_safe_read_text(pubspec))
                except CapabilitiesError:
                    parsed = {"dependencies": {}}
                for dep_name, info in parsed.get("dependencies", {}).items():
                    dep_path = info.get("path", "")
                    matched_engine = _match_engine_in_path(directory, dep_path, engine_dirs, effective_engines_root) if dep_path else None
                    if matched_engine:
                        eng_slug, eng_checkout = matched_engine
                        surface_engines[eng_slug] = eng_checkout
                        matches = [c for c in capabilities_by_name.get(dep_name, []) if c["engine"] == eng_slug]
                        if matches:
                            surface_caps.add(matches[0]["id"])
                            if info.get("scope") == "dev_dependencies":
                                consumers = matches[0].setdefault("development_consumers", [])
                                if slug not in consumers:
                                    consumers.append(slug)
                    elif dep_name in capabilities_by_name:
                        # Fallback only when exact package name comes from a known pathless match inside an engine?
                        # Only match if pubspec explicitly has a path dependency.
                        pass

                for name, target in _analyzer_plugins(directory).items():
                    for plugin in capabilities_by_name.get(name, []):
                        checkout = effective_engines_root / plugin["engine_dir"]
                        if plugin["ecosystem"] != "analyzer_plugin" or target != (checkout / plugin["path"]).resolve():
                            continue
                        surface_caps.add(plugin["id"])
                        surface_engines[plugin["engine"]] = checkout
                        consumers = plugin.setdefault("development_consumers", [])
                        if slug not in consumers:
                            consumers.append(slug)

            # JS / TS / Astro package.json
            pkg_json = directory / "package.json"
            if pkg_json.is_file() and not pkg_json.is_symlink():
                try:
                    pkg = json.loads(_safe_read_text(pkg_json))
                except (CapabilitiesError, json.JSONDecodeError):
                    pkg = None
                if isinstance(pkg, dict):
                    for sec in ("dependencies", "devDependencies", "optionalDependencies", "peerDependencies"):
                        section = pkg.get(sec)
                        if not isinstance(section, dict):
                            continue
                        for dep_name, spec in section.items():
                            if not isinstance(spec, str):
                                continue
                            link_match = _LINK_DEP_RE.match(spec.strip())
                            if link_match:
                                matched_engine = _match_engine_in_path(
                                    directory, link_match.group(1), engine_dirs, effective_engines_root
                                )
                                if matched_engine:
                                    eng_slug, eng_checkout = matched_engine
                                    surface_engines[eng_slug] = eng_checkout
                                    matches = [c for c in capabilities_by_name.get(dep_name, []) if c["engine"] == eng_slug]
                                    if matches:
                                        surface_caps.add(matches[0]["id"])
                            elif dep_name.startswith("@shipglows/") and dep_name in capabilities_by_name:
                                for cand in capabilities_by_name[dep_name]:
                                    surface_caps.add(cand["id"])
                                    eng_checkout = effective_engines_root / cand["engine_dir"]
                                    if eng_checkout.is_dir():
                                        surface_engines.setdefault(cand["engine"], eng_checkout)

            # Reuse check_pins offline pin state parser for surfaces referencing engines or engine-refs
            if surface_engines or (directory / "engine-refs").is_file():
                pins, issues = check_pins.parse_engine_refs_strict(directory)
                issue_by_repo = {i["repository"]: i["state"] for i in issues}
                # Include transitive path consumers already identified by check-pins.
                if pins and not surface_engines:
                    surface_engines.update(check_pins.find_consumer_engines(directory, effective_engines_root, child))
                for eng_slug, eng_checkout in sorted(surface_engines.items()):
                    if eng_slug in issue_by_repo:
                        state = issue_by_repo[eng_slug]
                    elif not (eng_checkout / ".git").exists():
                        state = "missing_checkout"
                    else:
                        pin = pins.get(eng_slug, "")
                        if not pin:
                            state = "missing_pin"
                        else:
                            main_state, _ = check_pins._check_pin_on_main(eng_checkout, pin, verify_remote=False)
                            if main_state != "on_main":
                                state = main_state
                            elif pin != check_pins._git_head(eng_checkout):
                                state = "behind_head"
                            else:
                                state = "current"
                    engine_pin_states[eng_slug] = state
                    if state != "current":
                        drift = {"project": slug, "surface": rel_dir, "engine": eng_slug, "state": state}
                        # Keep the pre-push HEAD gate intact. Offline audit also
                        # distinguishes pins already at the tracked remote tip.
                        if state == "behind_head":
                            if eng_checkout not in remote_tips:
                                ref = check_pins._resolve_remote_default_ref(eng_checkout)
                                remote_tips[eng_checkout] = check_pins._run_git(
                                    eng_checkout, ["rev-parse", "--verify", ref]
                                )[1].strip() if ref else ""
                            tip = remote_tips[eng_checkout]
                            if tip:
                                drift["remote_tracking"] = "current" if pins[eng_slug] == tip else "behind"
                        pin_drift_consumers.append(drift)

            if surface_caps:
                consumed_cap_ids.update(surface_caps)
                consumed_surfaces.setdefault(rel_dir, set()).update(surface_caps)

        projects.append(
            {
                "slug": slug,
                "repo_dir": child.name,
                "github_repo": github_repo,
                "has_stack_json": has_stack_json,
                "zone_memory_count": zone_memory_count,
                "consumed_capabilities": sorted(consumed_cap_ids),
                "consumed_engines": sorted(engine_pin_states.keys()),
                "engine_pin_states": dict(sorted(engine_pin_states.items())),
                "surfaces": {k: sorted(v) for k, v in sorted(consumed_surfaces.items())},
            }
        )

    pin_drift_consumers.sort(key=lambda item: (item["project"], item["surface"], item["engine"]))
    return projects, pin_drift_consumers


def _match_engine_in_path(
    consumer_dir: Path,
    raw_rel: str,
    engine_dirs: Mapping[str, str],
    engines_root: Path,
) -> tuple[str, Path] | None:
    target = Path(os.path.normpath(str(consumer_dir.resolve() / raw_rel)))
    for part in target.parts:
        slug = engine_dirs.get(part)
        if slug:
            checkout = engines_root / part
            return slug, checkout
    return None


def _scan_code_text(text: str, *, is_astro: bool = False, allow_backtick: bool = False) -> tuple[str, str]:
    """Single-pass lexer returning (code_only_masked_strings, comments_stripped)."""
    n = len(text)
    i = 0
    no_comments: list[str] = []
    code_only: list[str] = []
    while i < n:
        ch = text[i]
        nxt = text[i + 1] if i + 1 < n else ""
        # Line comment // ...
        if ch == "/" and nxt == "/":
            while i < n and text[i] != "\n":
                i += 1
            continue
        # Block comment /* ... */
        if ch == "/" and nxt == "*":
            end = text.find("*/", i + 2)
            chunk = text[i:] if end == -1 else text[i : end + 2]
            newlines = "\n" * chunk.count("\n")
            no_comments.append(newlines)
            code_only.append(newlines)
            i = n if end == -1 else end + 2
            continue
        # Astro HTML comment <!-- ... -->
        if is_astro and text.startswith("<!--", i):
            end = text.find("-->", i + 4)
            chunk = text[i:] if end == -1 else text[i : end + 3]
            newlines = "\n" * chunk.count("\n")
            no_comments.append(newlines)
            code_only.append(newlines)
            i = n if end == -1 else end + 3
            continue
        # String literals: triple-quoted, single/double quoted, backtick (TS/JS/Astro only)
        if ch in {"'", '"'} or (allow_backtick and ch == "`"):
            is_raw = i > 0 and text[i - 1] == "r" and (i < 2 or not (text[i - 2].isalnum() or text[i - 2] == "_"))
            if ch in {"'", '"'} and text.startswith(ch * 3, i):
                delim = ch * 3
                j = i + 3
                while j < n:
                    if not is_raw and text[j] == "\\" and j + 1 < n:
                        j += 2
                        continue
                    if text.startswith(delim, j):
                        j += 3
                        break
                    j += 1
                lit = text[i:j]
                no_comments.append(lit)
                code_only.append(delim + re.sub(r"[^\n]", " ", lit[3:-3] if lit.endswith(delim) and len(lit) >= 6 else lit[3:]) + (delim if lit.endswith(delim) and len(lit) >= 6 else ""))
                i = j
                continue
            delim = ch
            j = i + 1
            while j < n:
                if not is_raw and delim != "`" and text[j] == "\\" and j + 1 < n:
                    j += 2
                    continue
                if delim == "`" and text[j] == "\\" and j + 1 < n:
                    j += 2
                    continue
                if text[j] == delim:
                    j += 1
                    break
                if delim != "`" and text[j] == "\n":
                    break
                j += 1
            lit = text[i:j]
            no_comments.append(lit)
            closed = len(lit) >= 2 and lit[-1] == delim
            inner = lit[1:-1] if closed else lit[1:]
            code_only.append(delim + re.sub(r"[^\n]", " ", inner) + (delim if closed else ""))
            i = j
            continue
        no_comments.append(ch)
        code_only.append(ch)
        i += 1
    return "".join(code_only), "".join(no_comments)


def _strip_code_comments(text: str, *, is_astro: bool = False) -> str:
    """Strip comments safely while keeping string literals intact."""
    return _scan_code_text(text, is_astro=is_astro)[1]


def _is_reparse_link(path: Path) -> bool:
    if path.is_symlink():
        return True
    is_junc = getattr(path, "is_junction", None)
    return bool(is_junc and is_junc())


def _walk_package_files(pkg_dir: Path, *, max_depth: int | None = None) -> list[Path]:
    """Walk regular contained files inside one package, skipping symlinks, NTFS junctions, and build/demo dirs."""
    files: list[Path] = []
    if not pkg_dir.is_dir() or _is_reparse_link(pkg_dir):
        return files
    root = pkg_dir.resolve()
    for cur_root, subdirs, filenames in os.walk(root):
        cur = Path(cur_root)
        rel_parts = () if cur == root else cur.relative_to(root).parts
        if max_depth is not None and len(rel_parts) >= max_depth:
            subdirs[:] = []
        else:
            kept: list[str] = []
            for sub in sorted(subdirs):
                if sub in EXTRA_SKIP_DIRS or sub.startswith(".") or sub.lower() in DEMO_SEGMENTS:
                    continue
                cand = cur / sub
                if _is_reparse_link(cand):
                    continue
                try:
                    if not cand.resolve().is_relative_to(root):
                        continue
                except OSError:
                    continue
                kept.append(sub)
            subdirs[:] = kept
        for fname in sorted(filenames):
            fpath = cur / fname
            if _is_reparse_link(fpath):
                continue
            try:
                if not fpath.resolve().is_relative_to(root):
                    continue
            except OSError:
                continue
            files.append(fpath)
    return files


def _is_valid_readme_summary(readme_path: Path) -> bool | None:
    """Return True if README.md has H1 + prose, False if malformed, None if unreadable/not regular."""
    try:
        st = readme_path.lstat()
        if not stat.S_ISREG(st.st_mode) or stat.S_ISLNK(st.st_mode):
            return None
        read_len = min(st.st_size, MAX_README_SUMMARY_BYTES)
        with readme_path.open("rb") as handle:
            raw = handle.read(read_len).decode("utf-8-sig", errors="replace")
    except OSError:
        return None
    body = _FRONTMATTER_RE.sub("", raw)
    body = _HTML_COMMENT_RE.sub("", body)
    body = _FENCED_CODE_RE.sub("", body)
    has_h1 = False
    for raw_line in body.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if re.match(r"^#\s+\S", line):
            has_h1 = True
            continue
        if line.startswith(("#", "![", "[![", "<", "|", "---", "===", ">")):
            continue
        if _WORD_ALNUM_RE.search(line) and has_h1:
            return True
    return False


def _is_valid_manifest_description(description: str) -> bool:
    desc = description.strip()
    if len(desc) < 10:
        return False
    if desc[0] in {">", "|"}:
        return False
    return desc.lower() not in _BOILERPLATE_DESCRIPTIONS


def _make_quality_alert(
    *,
    code: str,
    severity: str,
    category: str,
    scope: str,
    engine: str,
    capability_id: str | None,
    package: str | None,
    ecosystem: str | None,
    path: str,
    count: int,
    files: Sequence[str],
    message: str,
) -> dict[str, Any]:
    capped_files = sorted(set(files))[:MAX_ALERT_FILES]
    return {
        "code": code,
        "rule": code,
        "severity": severity,
        "category": category,
        "scope": scope,
        "engine": engine,
        "capability_id": capability_id,
        "package": package,
        "ecosystem": ecosystem,
        "path": path,
        "count": max(1, int(count)),
        "files": capped_files,
        "message": _sanitize_text(message, f"quality_alert:{code}", 320),
    }


def _compute_quality_audit(
    engines: Sequence[Mapping[str, Any]],
    archived_dirs: Sequence[str],
    engine_paths: Mapping[str, Path],
    capabilities: Sequence[Mapping[str, Any]],
    raw_dep_map: Mapping[str, set[str]],
    sdk_map: Mapping[str, str],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """Run deterministic read-only quality checks across active and archived engines."""
    quality_alerts: list[dict[str, Any]] = []
    package_health: list[dict[str, Any]] = []
    engine_health_by_key: dict[tuple[bool, str], dict[str, Any]] = {}
    checked_ecosystems = {"dart", "flutter", "analyzer_plugin", "typescript", "astro", "python"}

    # Pass 1: resolve validated, contained, non-demo, non-sidecar packages first.
    valid_packages: list[tuple[Mapping[str, Any], Path, Path]] = []
    for cap in sorted(capabilities, key=lambda c: c["id"]):
        if cap.get("is_demo") or cap["ecosystem"] not in checked_ecosystems:
            continue
        if cap.get("source") == "sidecar":
            continue
        eng_dir = engine_paths.get(cap["engine_dir"])
        if eng_dir is None or not eng_dir.is_dir():
            continue
        eng_root = eng_dir.resolve()
        pkg_dir = eng_root if cap["path"] == "." else (eng_root / cap["path"])
        if _is_reparse_link(pkg_dir) or not pkg_dir.is_dir():
            continue
        try:
            pkg_resolved = pkg_dir.resolve()
        except OSError:
            continue
        if not pkg_resolved.is_relative_to(eng_root):
            continue
        valid_packages.append((cap, eng_root, pkg_resolved))

    # Dominant Dart SDK constraint per engine from validated packages only.
    sdks_by_engine: dict[str, dict[str, int]] = {}
    for cap, _, _ in valid_packages:
        if cap["ecosystem"] not in {"dart", "flutter", "analyzer_plugin"}:
            continue
        constraint = sdk_map.get(cap["id"], "").strip()
        if constraint:
            bucket = sdks_by_engine.setdefault(cap["engine"], {})
            bucket[constraint] = bucket.get(constraint, 0) + 1

    dominant_sdk_by_engine: dict[str, str | None] = {}
    for eng_slug, counts in sdks_by_engine.items():
        if sum(counts.values()) >= 2:
            dominant_sdk_by_engine[eng_slug] = max(counts.items(), key=lambda kv: (kv[1], kv[0]))[0]
        else:
            dominant_sdk_by_engine[eng_slug] = None

    for eng in engines:
        slug = eng["slug"]
        engine_health_by_key[(False, slug)] = {
            "engine": slug,
            "repo_dir": eng["repo_dir"],
            "archived": False,
            "status": "healthy",
            "package_count": 0,
            "healthy_package_count": 0,
            "warning_package_count": 0,
            "critical_package_count": 0,
            "error_count": 0,
            "critical_count": 0,
            "warn_count": 0,
            "warning_count": 0,
            "info_count": 0,
            "alert_count": 0,
            "packages_without_tests_count": 0,
            "packages_without_readme_count": 0,
            "dominant_dart_sdk": dominant_sdk_by_engine.get(slug),
            "dart_sdk_constraints": dict(sorted(sdks_by_engine.get(slug, {}).items())),
            "alert_counts_by_category": {cat: 0 for cat in VALID_ALERT_CATEGORIES},
            "package_counts_by_kind": {k: 0 for k in VALID_PACKAGE_KINDS},
        }

    for arch_dir in sorted(archived_dirs, key=str.lower):
        quality_alerts.append(
            _make_quality_alert(
                code="engine-archived-on-disk",
                severity="info",
                category="hygiene",
                scope="engine",
                engine=arch_dir,
                capability_id=None,
                package=None,
                ecosystem=None,
                path=".",
                count=1,
                files=["README.md"],
                message=f"Archived engine directory '{arch_dir}' is still present on disk; remove or relocate once consumers confirm no dependency.",
            )
        )
        engine_health_by_key[(True, arch_dir)] = {
            "engine": arch_dir,
            "repo_dir": arch_dir,
            "archived": True,
            "status": "archived",
            "package_count": 0,
            "healthy_package_count": 0,
            "warning_package_count": 0,
            "critical_package_count": 0,
            "error_count": 0,
            "critical_count": 0,
            "warn_count": 0,
            "warning_count": 0,
            "info_count": 1,
            "alert_count": 1,
            "packages_without_tests_count": 0,
            "packages_without_readme_count": 0,
            "dominant_dart_sdk": None,
            "dart_sdk_constraints": {},
            "alert_counts_by_category": {cat: (1 if cat == "hygiene" else 0) for cat in VALID_ALERT_CATEGORIES},
            "package_counts_by_kind": {k: 0 for k in VALID_PACKAGE_KINDS},
        }

    rules_by_code = {r["code"]: r for r in QUALITY_RULES}
    for cap, eng_root, pkg_resolved in valid_packages:
        cap_id = cap["id"]
        eng_slug = cap["engine"]
        eco = cap["ecosystem"]
        pkg_name = cap["name"]
        rel_pkg = cap["path"]
        layer = cap["layer"]
        is_standalone = bool(cap.get("standalone_app"))
        is_core_pkg = layer == "core" or "core" in rel_pkg.split("/")
        pkg_deps = raw_dep_map.get(cap_id, set())
        has_riverpod_dep = bool(_RIVERPOD_DEPS & pkg_deps)
        sdk_constraint = sdk_map.get(cap_id, "").strip() or None

        pkg_alerts: list[dict[str, Any]] = []
        rule_hits: dict[str, list[str]] = {}

        all_pkg_files = _walk_package_files(pkg_resolved)
        dart_lib_files: list[Path] = []
        dart_test_files: list[Path] = []
        ts_src_files: list[Path] = []
        ts_test_files: list[Path] = []

        for fpath in all_pkg_files:
            rel_in_pkg = fpath.relative_to(pkg_resolved).as_posix()
            parts = rel_in_pkg.split("/")
            fname = fpath.name
            if eco in {"dart", "flutter", "analyzer_plugin"}:
                if fname.endswith("_test.dart"):
                    dart_test_files.append(fpath)
                elif (
                    parts[0] == "lib"
                    and fname.endswith(".dart")
                    and not fname.endswith(_DART_GENERATED_SUFFIXES)
                ):
                    dart_lib_files.append(fpath)
            elif eco in {"typescript", "astro"}:
                in_test_dir = bool(_TS_TEST_DIRS.intersection(parts))
                is_test_file = in_test_dir or bool(_TS_TEST_NAME_RE.search(fname))
                if is_test_file and fpath.suffix.lower() in _TS_SOURCE_EXTS:
                    ts_test_files.append(fpath)
                elif (
                    not is_test_file
                    and fpath.suffix.lower() in _TS_SOURCE_EXTS
                    and not fname.endswith(".d.ts")
                ):
                    ts_src_files.append(fpath)

        for fpath in dart_lib_files:
            try:
                raw_text = _safe_read_text(fpath, max_bytes=MAX_MANIFEST_BYTES)
            except CapabilitiesError:
                continue
            code_only, comments_stripped = _scan_code_text(raw_text)
            rel_in_eng = fpath.relative_to(eng_root).as_posix()
            if not _is_relative_path_portable(rel_in_eng):
                continue
            file_has_secure_ctx = bool(_SECURE_STORAGE_CONTEXT_RE.search(code_only)) or bool(
                re.search(r"""import\s+['"]package:flutter_secure_storage/""", comments_stripped)
            )
            file_has_riverpod_ctx = has_riverpod_dep or bool(_RIVERPOD_IMPORT_RE.search(comments_stripped))
            for rule in QUALITY_RULES:
                if rule["scope"] != "dart_lib" or eco not in rule["ecosystems"]:
                    continue
                if rule.get("core_only") and not is_core_pkg:
                    continue
                excluded = rule.get("exclude_packages", ())
                if excluded and (pkg_name in excluded or any(ex in rel_pkg.split("/") for ex in excluded)):
                    continue
                if rule.get("requires_secure_storage_context") and not file_has_secure_ctx:
                    continue
                if rule.get("requires_riverpod_context") and not file_has_riverpod_ctx:
                    continue
                target_text = comments_stripped if rule.get("scan_with_strings") else code_only
                if rule["pattern"].search(target_text):
                    rule_hits.setdefault(rule["code"], []).append(rel_in_eng)

        for fpath in ts_src_files:
            try:
                raw_text = _safe_read_text(fpath, max_bytes=MAX_MANIFEST_BYTES)
            except CapabilitiesError:
                continue
            code_only, _ = _scan_code_text(raw_text, is_astro=(fpath.suffix.lower() == ".astro"), allow_backtick=True)
            rel_in_eng = fpath.relative_to(eng_root).as_posix()
            if not _is_relative_path_portable(rel_in_eng):
                continue
            for rule in QUALITY_RULES:
                if rule["scope"] != "ts_src" or eco not in rule["ecosystems"]:
                    continue
                if rule["pattern"].search(code_only):
                    rule_hits.setdefault(rule["code"], []).append(rel_in_eng)

        for code, hit_files in sorted(rule_hits.items()):
            rule = rules_by_code[code]
            unique_files = sorted(set(hit_files))
            pkg_alerts.append(
                _make_quality_alert(
                    code=code,
                    severity=rule["severity"],
                    category=rule["category"],
                    scope="package",
                    engine=eng_slug,
                    capability_id=cap_id,
                    package=pkg_name,
                    ecosystem=eco,
                    path=rel_pkg,
                    count=len(unique_files),
                    files=unique_files,
                    message=rule["message"],
                )
            )

        has_tests = True
        if not is_standalone:
            if eco in {"dart", "flutter", "analyzer_plugin"} and dart_lib_files:
                has_tests = bool(dart_test_files)
            elif eco in {"typescript", "astro"} and ts_src_files:
                has_tests = bool(ts_test_files)
        if not has_tests:
            pkg_alerts.append(
                _make_quality_alert(
                    code="package-missing-tests",
                    severity="warn",
                    category="hygiene",
                    scope="package",
                    engine=eng_slug,
                    capability_id=cap_id,
                    package=pkg_name,
                    ecosystem=eco,
                    path=rel_pkg,
                    count=1,
                    files=[f"{rel_pkg}/test" if rel_pkg != "." else "test"],
                    message=f"Package '{pkg_name}' has source files but no test files.",
                )
            )

        readme_path = pkg_resolved / "README.md"
        has_readme = readme_path.is_file() and not _is_reparse_link(readme_path)
        if not has_readme:
            pkg_alerts.append(
                _make_quality_alert(
                    code="package-missing-readme",
                    severity="warn",
                    category="hygiene",
                    scope="package",
                    engine=eng_slug,
                    capability_id=cap_id,
                    package=pkg_name,
                    ecosystem=eco,
                    path=rel_pkg,
                    count=1,
                    files=[f"{rel_pkg}/README.md" if rel_pkg != "." else "README.md"],
                    message=f"Package '{pkg_name}' is missing a README.md file.",
                )
            )

        desc_ok = _is_valid_manifest_description(str(cap.get("description") or ""))
        readme_check = _is_valid_readme_summary(readme_path) if has_readme else True
        readme_ok = True if readme_check is None else readme_check
        summary_ok = desc_ok and readme_ok
        if not summary_ok:
            reasons: list[str] = []
            bad_files: list[str] = []
            if not desc_ok:
                reasons.append("manifest description is empty, too short, boilerplate, or unparsed block scalar")
                manifest_name = str(cap.get("source") or "manifest")
                bad_files.append(f"{rel_pkg}/{manifest_name}" if rel_pkg != "." else manifest_name)
            if has_readme and not readme_ok:
                reasons.append("README.md lacks an H1 heading or prose summary line")
                bad_files.append(f"{rel_pkg}/README.md" if rel_pkg != "." else "README.md")
            pkg_alerts.append(
                _make_quality_alert(
                    code="package-malformed-summary",
                    severity="warn",
                    category="hygiene",
                    scope="package",
                    engine=eng_slug,
                    capability_id=cap_id,
                    package=pkg_name,
                    ecosystem=eco,
                    path=rel_pkg,
                    count=1,
                    files=bad_files,
                    message=f"Package '{pkg_name}': {'; '.join(reasons)}.",
                )
            )

        if eco in {"dart", "flutter", "analyzer_plugin"}:
            pubspec_rel = f"{rel_pkg}/pubspec.yaml" if rel_pkg != "." else "pubspec.yaml"
            if not sdk_constraint:
                pkg_alerts.append(
                    _make_quality_alert(
                        code="dart-sdk-constraint-missing",
                        severity="warn",
                        category="hygiene",
                        scope="package",
                        engine=eng_slug,
                        capability_id=cap_id,
                        package=pkg_name,
                        ecosystem=eco,
                        path=rel_pkg,
                        count=1,
                        files=[pubspec_rel],
                        message=f"Package '{pkg_name}' lacks environment.sdk constraint in pubspec.yaml.",
                    )
                )
            else:
                dominant = dominant_sdk_by_engine.get(eng_slug)
                if dominant and sdk_constraint != dominant:
                    pkg_alerts.append(
                        _make_quality_alert(
                            code="dart-sdk-constraint-drift",
                            severity="info",
                            category="hygiene",
                            scope="package",
                            engine=eng_slug,
                            capability_id=cap_id,
                            package=pkg_name,
                            ecosystem=eco,
                            path=rel_pkg,
                            count=1,
                            files=[pubspec_rel],
                            message=f"Dart SDK constraint '{sdk_constraint}' differs from engine dominant '{dominant}'.",
                        )
                    )

        err_count = sum(1 for a in pkg_alerts if a["severity"] == "error")
        warn_count = sum(1 for a in pkg_alerts if a["severity"] == "warn")
        info_count = sum(1 for a in pkg_alerts if a["severity"] == "info")
        pkg_status = "critical" if err_count > 0 else ("warning" if warn_count > 0 else "healthy")
        pkg_kind = cap.get("package_kind", "ui_interface")
        audit_profile = cap.get("audit_profile", PACKAGE_KIND_TO_AUDIT_PROFILE.get(pkg_kind, "ui_quality"))
        sec_required = bool(cap.get("security_audit_required", pkg_kind == "critical_code"))

        package_health.append(
            {
                "capability_id": cap_id,
                "name": pkg_name,
                "engine": eng_slug,
                "ecosystem": eco,
                "layer": layer,
                "package_kind": pkg_kind,
                "audit_profile": audit_profile,
                "security_audit_required": sec_required,
                "path": rel_pkg,
                "status": pkg_status,
                "error_count": err_count,
                "warn_count": warn_count,
                "info_count": info_count,
                "has_tests": has_tests,
                "has_readme": has_readme,
                "summary_ok": summary_ok,
                "sdk_constraint": sdk_constraint,
                "alert_codes": sorted(a["code"] for a in pkg_alerts),
            }
        )
        quality_alerts.extend(pkg_alerts)

        eh = engine_health_by_key[(False, eng_slug)]
        eh["package_count"] += 1
        if pkg_kind in eh["package_counts_by_kind"]:
            eh["package_counts_by_kind"][pkg_kind] += 1
        if pkg_status == "critical":
            eh["critical_package_count"] += 1
        elif pkg_status == "warning":
            eh["warning_package_count"] += 1
        else:
            eh["healthy_package_count"] += 1
        if not has_tests:
            eh["packages_without_tests_count"] += 1
        if not has_readme:
            eh["packages_without_readme_count"] += 1
        eh["error_count"] += err_count
        eh["critical_count"] += err_count
        eh["warn_count"] += warn_count
        eh["warning_count"] += warn_count
        eh["info_count"] += info_count
        eh["alert_count"] += len(pkg_alerts)
        for a in pkg_alerts:
            eh["alert_counts_by_category"][a["category"]] += 1

    for eh in engine_health_by_key.values():
        if not eh["archived"]:
            eh["status"] = "critical" if eh["error_count"] > 0 else ("warning" if eh["warn_count"] > 0 else "healthy")

    quality_alerts.sort(
        key=lambda a: (_SEVERITY_ORDER.get(a["severity"], 9), a["engine"], a["code"], a["package"] or "", a["path"])
    )
    package_health.sort(key=lambda p: (p["engine"], p["name"], p["capability_id"]))
    engine_health = sorted(engine_health_by_key.values(), key=lambda e: (e["archived"], e["engine"]))
    return quality_alerts, package_health, engine_health


def _compute_contract_mirror_drifts(
    capabilities: Sequence[dict[str, Any]],
    contract_mirrors: Sequence[dict[str, str]],
) -> list[dict[str, str]]:
    canonical_hashes: dict[str, dict[str, tuple[str, str]]] = {}
    for cap in capabilities:
        if cap["ecosystem"] == "contract" and cap.get("schema_hashes"):
            bucket = canonical_hashes.setdefault(cap["name"].lower(), {})
            for fname, digest in cap["schema_hashes"].items():
                bucket[fname] = (cap["id"], digest)

    drifts: list[dict[str, str]] = []
    for mirror in contract_mirrors:
        cname = mirror["contract_name"].lower()
        fname = mirror["filename"]
        canon = canonical_hashes.get(cname, {}).get(fname)
        if canon is None:
            continue
        canon_id, canon_sha = canon
        if mirror["sha256"] != canon_sha:
            drifts.append(
                {
                    "status": "drifted",
                    "canonical_contract": canon_id,
                    "mirror_engine": mirror["engine"],
                    "mirror_package": mirror["package"],
                    "mirror_path": mirror["path"],
                    "filename": fname,
                    "canonical_sha256": canon_sha[:12],
                    "mirror_sha256": mirror["sha256"][:12],
                }
            )
    drifts.sort(key=lambda item: (item["canonical_contract"], item["mirror_engine"], item["mirror_path"]))
    return drifts


def scan_workspace(
    workspace: Path,
    *,
    extra_engine_dirs: Sequence[Path] = (),
    engines_root: Path | None = None,
) -> dict[str, Any]:
    """Scan sibling engine and consumer repositories into a portable schema v1 registry dict."""
    workspace_root = workspace.resolve()
    if not workspace_root.is_dir():
        raise CapabilitiesError(f"workspace directory not found: {workspace_root}")

    engine_paths: dict[str, Path] = {}
    for child in sorted(workspace_root.iterdir(), key=lambda p: p.name.lower()):
        if not child.is_dir() or child.is_symlink() or child.name.startswith("."):
            continue
        if child.name in EXTRA_SKIP_DIRS:
            continue
        if _is_engine_repo(child):
            engine_paths[child.name] = child
    for extra in extra_engine_dirs:
        extra_resolved = extra.resolve()
        if not extra_resolved.is_dir():
            raise CapabilitiesError(f"engine directory not found: {extra_resolved}")
        engine_paths[extra_resolved.name] = extra_resolved

    engines: list[dict[str, Any]] = []
    capabilities: list[dict[str, Any]] = []
    contract_mirrors: list[dict[str, str]] = []
    engine_dir_map: dict[str, str] = {}

    archived: list[str] = []
    for eng_name in sorted(engine_paths.keys(), key=str.lower):
        eng_dir = engine_paths[eng_name]
        readme = eng_dir / "README.md"
        if readme.is_file() and not readme.is_symlink():
            with readme.open(encoding="utf-8-sig", errors="replace") as stream:
                if re.fullmatch(r"# .+\(archived\)", stream.readline(512).strip(), re.I):
                    archived.append(eng_name)
                    continue
        meta, caps, mirrors = _scan_engine(eng_dir, workspace_root if eng_dir.resolve().is_relative_to(workspace_root) else eng_dir)
        engines.append(meta)
        capabilities.extend(caps)
        contract_mirrors.extend(mirrors)
        engine_dir_map[eng_dir.name] = meta["slug"]

    capabilities.sort(key=lambda item: item["id"])
    cap_by_id = {c["id"]: c for c in capabilities}
    cap_by_name: dict[str, list[dict[str, Any]]] = {}
    for cap in capabilities:
        cap_by_name.setdefault(cap["name"], []).append(cap)

    # Resolve intra-engine and cross-engine capability dependencies
    used_by_caps: dict[str, set[str]] = {c["id"]: set() for c in capabilities}
    raw_dep_map: dict[str, set[str]] = {}
    sdk_map: dict[str, str] = {}
    for cap in capabilities:
        resolved_deps: set[str] = set(cap.get("depends_on", []))
        dev_only = set(cap.pop("raw_dev", []))
        raw_deps = list(cap.get("raw_dependencies", []))
        raw_dep_map[cap["id"]] = set(raw_deps)
        sdk_val = cap.pop("_sdk_constraint", "")
        if isinstance(sdk_val, str) and sdk_val:
            sdk_map[cap["id"]] = sdk_val
        for raw_dep in raw_deps:
            candidates = cap_by_name.get(raw_dep, [])
            if not candidates:
                continue
            same_engine = [cand for cand in candidates if cand["engine"] == cap["engine"]]
            chosen = same_engine[0] if same_engine else candidates[0]
            if chosen["id"] != cap["id"]:
                if raw_dep in dev_only:
                    chosen.setdefault("development_dependents", []).append(cap["id"])
                else:
                    resolved_deps.add(chosen["id"])
        cap["depends_on"] = sorted(resolved_deps)
        for dep_id in resolved_deps:
            if dep_id in used_by_caps:
                used_by_caps[dep_id].add(cap["id"])
        cap.pop("raw_dependencies", None)

    for cap in capabilities:
        cap["used_by_capabilities"] = sorted(used_by_caps.get(cap["id"], set()))

    # Analyzer plugins are development dependencies even in engine galleries.
    root = engines_root or workspace_root
    for package in capabilities:
        if package.get("source") != "pubspec.yaml":
            continue
        directory = root / package["engine_dir"] / package["path"]
        for name, target in _analyzer_plugins(directory).items():
            for plugin in cap_by_name.get(name, []):
                if plugin["ecosystem"] != "analyzer_plugin" or plugin is package:
                    continue
                if target == (root / plugin["engine_dir"] / plugin["path"]).resolve():
                    users = plugin.setdefault("development_dependents", [])
                    if package["id"] not in users:
                        users.append(package["id"])

    # Collect consumer projects
    projects, pin_drift_consumers = _collect_consumer_projects(
        workspace_root, {**engine_dir_map, **dict.fromkeys(archived, "")}, cap_by_name, engines_root=engines_root
    )
    used_by_projects: dict[str, set[str]] = {c["id"]: set() for c in capabilities}
    for proj in projects:
        for cap_id in proj["consumed_capabilities"]:
            if cap_id in used_by_projects:
                used_by_projects[cap_id].add(proj["slug"])

    for cap in capabilities:
        cap["used_by_projects"] = sorted(used_by_projects.get(cap["id"], set()))

    # Populate duplicate_in_engines
    duplicates: list[dict[str, Any]] = []
    for name, entries in sorted(cap_by_name.items()):
        non_demo_entries = [e for e in entries if not e["is_demo"]]
        engine_slugs = sorted({e["engine"] for e in non_demo_entries})
        if len(engine_slugs) > 1:
            duplicates.append(
                {
                    "name": name,
                    "engines": engine_slugs,
                    "capability_ids": sorted(e["id"] for e in non_demo_entries),
                }
            )
            for e in non_demo_entries:
                e["duplicate_in_engines"] = [s for s in engine_slugs if s != e["engine"]]

    # Clean internal-only hash maps after mirror drift comparison
    mirror_drifts = _compute_contract_mirror_drifts(capabilities, contract_mirrors)
    for cap in capabilities:
        cap.pop("schema_hashes", None)

    # Orphan engines and unused capabilities
    engine_consumers: dict[str, set[str]] = {e["slug"]: set() for e in engines}
    for cap in capabilities:
        if not cap["is_demo"]:
            engine_consumers.setdefault(cap["engine"], set()).update(cap["used_by_projects"])
    orphan_engines = sorted(slug for slug, projs in engine_consumers.items() if not projs)

    unused_capabilities = sorted(
        cap["id"]
        for cap in capabilities
        if not cap["is_demo"]
        and cap["ecosystem"] != "contract"
        and not cap.get("standalone_app")
        and not cap["used_by_projects"]
        and not cap["used_by_capabilities"]
        and not cap.get("development_dependents")
    )

    projects_missing_stack = sorted(p["slug"] for p in projects if not p["has_stack_json"])
    quality_alerts, package_health, engine_health = _compute_quality_audit(
        engines, archived, engine_paths, capabilities, raw_dep_map, sdk_map
    )
    quality_error_count = sum(1 for a in quality_alerts if a["severity"] == "error")
    quality_warn_count = sum(1 for a in quality_alerts if a["severity"] == "warn")
    quality_info_count = sum(1 for a in quality_alerts if a["severity"] == "info")
    unhealthy_package_count = sum(1 for p in package_health if p["status"] != "healthy")
    non_demo_caps = [c for c in capabilities if not c.get("is_demo")]
    kind_counts = {k: sum(1 for c in non_demo_caps if c.get("package_kind") == k) for k in VALID_PACKAGE_KINDS}

    payload: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "generated_at": _utc_now_iso(),
        "generator": "tools/shared_capabilities.py",
        "stats": {
            "engine_count": len(engines),
            "capability_count": len(capabilities),
            "non_demo_capability_count": len(non_demo_caps),
            "package_counts_by_kind": kind_counts,
            "critical_code_package_count": kind_counts["critical_code"],
            "ui_interface_package_count": kind_counts["ui_interface"],
            "data_bank_package_count": kind_counts["data_bank"],
            "contract_tooling_package_count": kind_counts["contract_tooling"],
            "consumer_project_count": sum(1 for p in projects if p["consumed_capabilities"]),
            "scanned_project_count": len(projects),
            "duplicate_count": len(duplicates),
            "orphan_engine_count": len(orphan_engines),
            "unused_capability_count": len(unused_capabilities),
            "contract_mirror_drift_count": len(mirror_drifts),
            "pin_drift_count": len(pin_drift_consumers),
            "pins_at_remote_tip": sum(d.get("remote_tracking") == "current" for d in pin_drift_consumers),
            "archived_engine_count": len(archived),
            "quality_alert_count": len(quality_alerts),
            "quality_error_count": quality_error_count,
            "critical_quality_alert_count": quality_error_count,
            "quality_warn_count": quality_warn_count,
            "warning_quality_alert_count": quality_warn_count,
            "quality_info_count": quality_info_count,
            "unhealthy_package_count": unhealthy_package_count,
        },
        "engines": engines,
        "capabilities": capabilities,
        "projects": projects,
        "audit": {
            "archived_engines": archived,
            "duplicate_capabilities": duplicates,
            "orphan_engines": orphan_engines,
            "unused_capabilities": unused_capabilities,
            "contract_mirror_drifts": mirror_drifts,
            "pin_drift_consumers": pin_drift_consumers,
            "projects_missing_stack_json": projects_missing_stack,
            "quality_alerts": quality_alerts,
            "package_health": package_health,
            "engine_health": engine_health,
        },
    }
    try:
        architecture_pilot.enrich(workspace_root, payload)
    except (OSError, subprocess.SubprocessError) as exc:
        raise CapabilitiesError("architecture sources unavailable; registry unchanged") from exc
    _assert_no_absolute_paths_in_payload(payload)
    return payload


def render_index_markdown(registry: Mapping[str, Any]) -> str:
    stats = registry.get("stats", {})
    lines = [
        "# Shared Capabilities Registry",
        "",
        "> Auto-generated by `shipglows capabilities sync`. Do not edit by hand.",
        "",
        f"- Schema version: `{registry.get('schema_version')}`",
        f"- Generated at: `{registry.get('generated_at')}`",
        f"- Engines: **{stats.get('engine_count', 0)}** · Capabilities: **{stats.get('capability_count', 0)}** ({stats.get('non_demo_capability_count', 0)} non-demo)",
        f"- Package kinds (non-demo): critical_code **{stats.get('critical_code_package_count', 0)}** · ui_interface **{stats.get('ui_interface_package_count', 0)}** · data_bank **{stats.get('data_bank_package_count', 0)}** · contract_tooling **{stats.get('contract_tooling_package_count', 0)}**",
        f"- Consumer projects: **{stats.get('consumer_project_count', 0)}** / {stats.get('scanned_project_count', 0)} scanned",
        f"- DRY findings: duplicates **{stats.get('duplicate_count', 0)}** · orphan engines **{stats.get('orphan_engine_count', 0)}** · mirror drifts **{stats.get('contract_mirror_drift_count', 0)}** · pin drifts **{stats.get('pin_drift_count', 0)}**",
        "",
        f"- Of these local pin drifts, **{stats.get('pins_at_remote_tip', 0)}** already match the tracked remote tip.",
        "",
        "## Engines",
        "",
        "| Engine | Directory | GitHub | Capabilities (non-demo) |",
        "| --- | --- | --- | ---: |",
    ]
    for eng in registry.get("engines", []):
        gh = eng.get("github_repo") or "-"
        lines.append(
            f"| `{eng['slug']}` | `{eng['repo_dir']}` | `{gh}` | {eng['non_demo_capability_count']} ({eng['capability_count']} total) |"
        )

    audit = registry.get("audit", {})
    dups = audit.get("duplicate_capabilities", [])
    if dups:
        lines.extend(["", "## Duplicate Capabilities", ""])
        for d in dups:
            lines.append(f"- `{d['name']}`: {', '.join(f'`{e}`' for e in d['engines'])}")

    orphans = audit.get("orphan_engines", [])
    if orphans:
        lines.extend(["", "## Orphan Engines", ""])
        for eng in orphans:
            lines.append(f"- `{eng}`")

    drifts = audit.get("contract_mirror_drifts", [])
    if drifts:
        lines.extend(["", "## Contract Mirror Drifts", ""])
        for dr in drifts:
            lines.append(
                f"- `{dr['canonical_contract']}` vs `{dr['mirror_engine']}:{dr['mirror_path']}` ({dr['canonical_sha256']} != {dr['mirror_sha256']})"
            )

    archived_engines = audit.get("archived_engines", [])
    if archived_engines:
        lines.extend(["", "## Archived Engines on Disk", ""])
        for arch in archived_engines:
            lines.append(f"- `{arch}`")

    engine_health = audit.get("engine_health", [])
    if engine_health:
        lines.extend(
            [
                "",
                "## Engine Quality Health",
                "",
                "| Engine | Status | Packages (critical / warning / healthy) | Errors | Warnings | Info | Dominant Dart SDK |",
                "| --- | --- | --- | ---: | ---: | ---: | --- |",
            ]
        )
        for eh in engine_health:
            sdk = f"`{eh['dominant_dart_sdk']}`" if eh.get("dominant_dart_sdk") else "-"
            lines.append(
                f"| `{eh['engine']}` | `{eh['status']}` | {eh.get('critical_package_count', 0)} / {eh.get('warning_package_count', 0)} / {eh.get('healthy_package_count', 0)} | {eh.get('error_count', 0)} | {eh.get('warn_count', 0)} | {eh.get('info_count', 0)} | {sdk} |"
            )

    lines.extend(["", "## Capabilities by Engine", ""])
    by_engine: dict[str, list[dict[str, Any]]] = {}
    for cap in registry.get("capabilities", []):
        if cap.get("is_demo"):
            continue
        by_engine.setdefault(cap["engine"], []).append(cap)

    for eng_slug in sorted(by_engine.keys()):
        lines.extend(
            [
                f"### {eng_slug}",
                "",
                "| Name | Ecosystem | Layer | Kind | Consumers | Role |",
                "| --- | --- | --- | --- | ---: | --- |",
            ]
        )
        for cap in sorted(by_engine[eng_slug], key=lambda c: (c["layer"], c["name"])):
            role = cap.get("description", "").replace("|", "/").strip()
            if len(role) > 120:
                role = role[:117].rstrip() + "..."
            lines.append(
                f"| `{cap['name']}` | `{cap['ecosystem']}` | `{cap['layer']}` | `{cap.get('package_kind', 'ui_interface')}` | {len(cap.get('used_by_projects', []))} | {role or '-'} |"
            )
        lines.append("")

    decisions = [(cap["name"], note) for cap in registry["capabilities"]
                 for note in cap.get("decisions", [])]
    if decisions:
        lines.extend(["## Décisions architecturales", ""])
        for name, note in decisions:
            lines.extend([f"### {name}", "", note.replace("\n", "\n\n"), ""])
    if registry["audit"].get("architecture_coverage"):
        lines.extend(["## Couverture du radar", "", "Sources Git locales suivies, hors dépendances et fichiers de plus de 512 Ko.", ""])
        lines.extend("- " + row for row in registry["audit"]["architecture_coverage"])
        lines.append("")
    if registry["audit"].get("reuse_candidates"):
        lines.extend(["## Pistes à examiner", ""])
        for candidate in registry["audit"]["reuse_candidates"]:
            lines.append("- " + candidate.replace("\n", " · "))
    rendered = "\n".join(lines).rstrip() + "\n"
    _assert_no_secrets(rendered, INDEX_FILENAME)
    if _ABS_PATH_RE.search(rendered):
        raise CapabilitiesError("absolute host path forbidden in rendered index.md")
    return rendered


def _canonical_without_timestamp(registry: Mapping[str, Any]) -> str:
    clone = dict(registry)
    clone.pop("generated_at", None)
    return json.dumps(clone, sort_keys=True, ensure_ascii=False)


def _default_private_data_dir() -> Path | None:
    try:
        cfg = load_private_data_config()
        val = cfg.get("SHIPGLOWS_PRIVATE_DATA_DIR")
        return Path(val) if val else None
    except PrivateDataError:
        return None


def _default_registry_path() -> Path | None:
    priv = _default_private_data_dir()
    if priv is None:
        return None
    return priv / DEFAULT_NAMESPACE / REGISTRY_FILENAME


def _verify_private_namespace_write(output_dir: Path) -> None:
    priv = _default_private_data_dir()
    if priv is None:
        return
    try:
        resolved_out = output_dir.resolve()
        resolved_priv = priv.resolve()
    except OSError:
        return
    if not resolved_out.is_relative_to(resolved_priv):
        return
    gen, status, manifest = inspect_manifest(resolved_priv)
    if gen != "current" or manifest is None:
        raise CapabilitiesError(f"private-data manifest is {gen}/{status}; refusing to write capabilities")
    ns = manifest.get("namespaces", {}).get(DEFAULT_NAMESPACE)
    if not isinstance(ns, dict) or "write" not in ns.get("operations", []):
        raise CapabilitiesError(f"private-data namespace '{DEFAULT_NAMESPACE}' lacks write permission")
    rel_out = resolved_out.relative_to(resolved_priv).as_posix()
    expected_ns_path = str(ns["path"]).replace("\\", "/").strip("/")
    if rel_out != expected_ns_path and not rel_out.startswith(expected_ns_path + "/"):
        raise CapabilitiesError(f"output path '{rel_out}' is outside declared namespace path '{expected_ns_path}'")


def _atomic_write_text(dest: Path, content: str) -> None:
    if dest.is_symlink():
        raise CapabilitiesError(f"refusing to overwrite symlink: {dest.name}")
    dest.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{dest.name}.", dir=dest.parent, text=True)
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(content)
        os.replace(tmp_path, dest)
    finally:
        if tmp_path.exists():
            tmp_path.unlink()


def load_registry(
    *,
    registry_path: Path | None = None,
    workspace: Path | None = None,
    engines_root: Path | None = None,
) -> dict[str, Any]:
    if registry_path is not None:
        target = registry_path
        if not target.is_file() or target.is_symlink():
            raise CapabilitiesError(f"registry file not found: {target.name}")
        raw = _safe_read_text(target, max_bytes=MAX_REGISTRY_BYTES)
        data = json.loads(raw)
        if not isinstance(data, dict) or data.get("schema_version") != SCHEMA_VERSION:
            raise CapabilitiesError("unsupported or invalid capabilities registry schema")
        return data

    default_path = _default_registry_path()
    if default_path is not None and default_path.is_file() and not default_path.is_symlink():
        raw = _safe_read_text(default_path, max_bytes=MAX_REGISTRY_BYTES)
        data = json.loads(raw)
        if isinstance(data, dict) and data.get("schema_version") == SCHEMA_VERSION:
            return data

    if workspace is not None:
        return scan_workspace(workspace, engines_root=engines_root)

    raise CapabilitiesError(
        "shared capabilities registry not found; run 'shipglows capabilities sync' or pass --registry / --workspace"
    )


def search_capabilities(
    registry: Mapping[str, Any],
    query: str,
    *,
    ecosystem: str | None = None,
    engine: str | None = None,
    limit: int = 10,
    include_demos: bool = False,
    lexical_only: bool = False,
) -> dict[str, Any]:
    q = query.strip()
    if not q:
        raise CapabilitiesError("search query must not be empty")
    bounded_limit = max(1, min(limit, MAX_SEARCH_LIMIT))

    candidates: list[dict[str, Any]] = []
    for cap in registry.get("capabilities", []):
        if cap.get("lifecycle") in ("deprecated", "archived") and q not in (cap["name"], cap["id"]):
            continue
        if not include_demos and cap.get("is_demo"):
            continue
        if ecosystem and cap.get("ecosystem") != ecosystem:
            continue
        if engine and cap.get("engine") != engine:
            continue
        candidates.append(cap)

    if not candidates:
        return {"query": q, "total_candidates": 0, "matches": []}

    texts = [
        " ".join(
            [
                cap["name"],
                cap.get("layer", ""),
                cap.get("engine", ""),
                cap.get("ecosystem", ""),
                cap.get("description", ""),
                " ".join(cap.get("keywords", [])),
            ]
        )
        for cap in candidates
    ]
    base_scores = rank_texts(q, texts, lexical_only=lexical_only)
    q_norm = _normalize_text(q)
    q_tokens = _tokenize(q)
    q_expanded = _expand_concepts(q_tokens)

    scored: list[tuple[float, dict[str, Any]]] = []
    for cap, base in zip(candidates, base_scores):
        name_norm = _normalize_text(cap["name"])
        kw_set = set(_tokenize(" ".join(cap.get("keywords", []))))
        doc_tokens = set(_tokenize(f"{cap['name']} {cap.get('layer', '')} {cap.get('description', '')}")) | kw_set
        doc_expanded = _expand_concepts(sorted(doc_tokens))

        boost = 0.0
        if q_norm == name_norm or q_norm == _normalize_text(cap["id"]):
            boost += 1.0
        elif q_norm in name_norm:
            boost += 0.55
        if q_tokens:
            boost += 0.6 * len(set(q_tokens) & set(_tokenize(cap["name"]))) / len(q_tokens)
            exact_hits = sum(1 for tok in q_tokens if tok in doc_tokens)
            concept_hits = sum(1 for tok in q_tokens if tok in doc_expanded)
            boost += 0.45 * (exact_hits / len(q_tokens))
            if exact_hits == 0 and concept_hits > 0:
                boost += 0.35 * (concept_hits / len(q_tokens))
            elif q_expanded & doc_tokens:
                boost += 0.15

        final_score = round(min(2.0, base + boost), 5)
        if final_score > 0.0:
            scored.append((final_score, cap))

    scored.sort(key=lambda pair: (-pair[0], -len(pair[1].get("used_by_projects", [])), pair[1]["id"]))
    matches = [
        {
            "id": cap["id"],
            "name": cap["name"],
            "engine": cap["engine"],
            "ecosystem": cap["ecosystem"],
            "layer": cap["layer"],
            "path": cap["path"],
            "description": cap.get("description", ""),
            "lifecycle": cap.get("lifecycle", "unknown"),
            "decisions": cap.get("decisions", []),
            "references": cap.get("references", []),
            "development_consumers": cap.get("development_consumers", []),
            "consumer_count": len(cap.get("used_by_projects", [])),
            "used_by_projects": cap.get("used_by_projects", []),
            "score": score,
            "is_demo": bool(cap.get("is_demo", False)),
            **({"duplicate_in_engines": cap["duplicate_in_engines"]} if cap.get("duplicate_in_engines") else {}),
        }
        for score, cap in scored[:bounded_limit]
    ]
    return {"query": q, "total_candidates": len(candidates), "matches": matches}


def resolve_capability_entries(
    registry: Mapping[str, Any],
    capability: str,
    *,
    engine: str | None = None,
) -> list[dict[str, Any]]:
    needle = capability.strip()
    if not needle:
        raise CapabilitiesError("capability identifier must not be empty")
    low = needle.lower()
    exact_id = [c for c in registry.get("capabilities", []) if c["id"].lower() == low]
    if exact_id:
        return [c for c in exact_id if not engine or c["engine"] == engine]
    by_name = [c for c in registry.get("capabilities", []) if c["name"].lower() == low]
    if engine:
        by_name = [c for c in by_name if c["engine"] == engine]
    return by_name


def compute_impact(
    registry: Mapping[str, Any],
    capability: str,
    *,
    engine: str | None = None,
) -> dict[str, Any]:
    targets = resolve_capability_entries(registry, capability, engine=engine)
    if not targets:
        raise CapabilitiesError(f"capability not found: {capability}")

    cap_by_id = {c["id"]: c for c in registry.get("capabilities", [])}
    projects_by_slug = {p["slug"]: p for p in registry.get("projects", [])}
    audit = registry.get("audit", {})
    pin_drifts = audit.get("pin_drift_consumers", [])
    mirror_drifts = audit.get("contract_mirror_drifts", [])

    results: list[dict[str, Any]] = []
    for target in targets:
        tid = target["id"]
        direct_caps = sorted(target.get("used_by_capabilities", []))
        visited: set[str] = set()
        queue: deque[str] = deque(direct_caps)
        while queue:
            cur = queue.popleft()
            if cur in visited or cur == tid:
                continue
            visited.add(cur)
            node = cap_by_id.get(cur)
            if node:
                for nxt in node.get("used_by_capabilities", []):
                    if nxt not in visited:
                        queue.append(nxt)
        transitive_caps = sorted(visited - set(direct_caps))

        direct_projects = sorted(target.get("used_by_projects", []))
        trans_projects_set: set[str] = set()
        for cid in visited:
            node = cap_by_id.get(cid)
            if node:
                trans_projects_set.update(node.get("used_by_projects", []))
        transitive_projects = sorted(trans_projects_set - set(direct_projects))

        all_affected_projects = set(direct_projects) | set(transitive_projects)
        affected_drifts = [
            d
            for d in pin_drifts
            if d["project"] in all_affected_projects and d["engine"] == target["engine"]
        ]
        related_mirrors = [
            m
            for m in mirror_drifts
            if m["canonical_contract"] == tid or m["mirror_package"] == target["name"]
        ]
        results.append(
            {
                "capability": {
                    "id": tid,
                    "name": target["name"],
                    "engine": target["engine"],
                    "ecosystem": target["ecosystem"],
                    "layer": target["layer"],
                    "path": target["path"],
                    "development_consumers": target.get("development_consumers", []),
                    "lifecycle": target.get("lifecycle", "unknown"),
                    "decisions": target.get("decisions", []),
                    "references": target.get("references", []),
                    "description": target.get("description", ""),
                },
                "development_dependents": target.get("development_dependents", []),
                "direct_dependent_capabilities": direct_caps,
                "transitive_dependent_capabilities": transitive_caps,
                "direct_consumer_projects": direct_projects,
                "transitive_consumer_projects": transitive_projects,
                "all_consumer_project_count": len(all_affected_projects),
                "pin_drift_consumers": affected_drifts,
                "related_contract_drifts": related_mirrors,
                "duplicate_in_engines": target.get("duplicate_in_engines", []),
                "consumer_pin_states": {
                    slug: projects_by_slug[slug].get("engine_pin_states", {}).get(target["engine"], "unknown")
                    for slug in sorted(all_affected_projects)
                    if slug in projects_by_slug
                },
            }
        )

    warnings: list[str] = []
    if len(targets) > 1:
        warnings.append(
            f"duplicate capability '{capability}' exists in multiple engines: "
            + ", ".join(sorted(t["engine"] for t in targets))
        )
    return {"query": capability, "match_count": len(results), "warnings": warnings, "results": results}


def run_sync(
    *,
    workspace: Path,
    output_dir: Path | None = None,
    engines_root: Path | None = None,
    extra_engine_dirs: Sequence[Path] = (),
    dry_run: bool = False,
    check_only: bool = False,
) -> tuple[int, dict[str, Any]]:
    payload = scan_workspace(workspace, extra_engine_dirs=extra_engine_dirs, engines_root=engines_root)
    if dry_run:
        return 0, {"status": "dry_run", "stats": payload["stats"], "audit": payload["audit"]}

    target_dir = output_dir
    if target_dir is None:
        priv = _default_private_data_dir()
        if priv is None:
            raise CapabilitiesError("SHIPGLOWS_PRIVATE_DATA_DIR is unavailable; pass --output-dir explicitly")
        target_dir = priv / DEFAULT_NAMESPACE

    if not check_only:
        _verify_private_namespace_write(target_dir)

    reg_path = target_dir / REGISTRY_FILENAME
    idx_path = target_dir / INDEX_FILENAME
    rendered_json = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
    rendered_md = render_index_markdown(payload)
    _assert_no_absolute_paths_in_payload(payload)

    if check_only:
        if not reg_path.is_file() or reg_path.is_symlink():
            return 1, {"status": "missing", "stats": payload["stats"]}
        existing = json.loads(_safe_read_text(reg_path, max_bytes=MAX_REGISTRY_BYTES))
        in_sync = (
            _canonical_without_timestamp(existing) == _canonical_without_timestamp(payload)
            and idx_path.is_file() and not idx_path.is_symlink()
            and _safe_read_text(idx_path, max_bytes=MAX_REGISTRY_BYTES) == render_index_markdown(existing)
        )
        return (0 if in_sync else 1), {
            "status": "in_sync" if in_sync else "drifted",
            "stats": payload["stats"],
        }

    _atomic_write_text(reg_path, rendered_json)
    _atomic_write_text(idx_path, rendered_md)
    return 0, {
        "status": "synced",
        "stats": payload["stats"],
        "files": [REGISTRY_FILENAME, INDEX_FILENAME],
    }


def _format_sync_text(result: Mapping[str, Any]) -> str:
    stats = result.get("stats", {})
    return (
        f"capabilities sync: {result.get('status')} "
        f"(engines={stats.get('engine_count', 0)}, "
        f"capabilities={stats.get('capability_count', 0)}, "
        f"consumers={stats.get('consumer_project_count', 0)}, "
        f"duplicates={stats.get('duplicate_count', 0)}, "
        f"orphans={stats.get('orphan_engine_count', 0)}, "
        f"mirror_drifts={stats.get('contract_mirror_drift_count', 0)})"
    )


def _format_search_text(result: Mapping[str, Any]) -> str:
    lines = [f"capabilities search: '{result['query']}' ({len(result['matches'])}/{result['total_candidates']})"]
    for item in result["matches"]:
        dup = f" [DUP: {','.join(item['duplicate_in_engines'])}]" if item.get("duplicate_in_engines") else ""
        lines.append(
            f"- {item['id']} ({item['layer']}, consumers={item['consumer_count']}, score={item['score']}){dup} — {item['description'][:120]}"
        )
        if item.get("lifecycle", "unknown") != "unknown":
            lines.append(f"  status: {item['lifecycle']}")
        lines.extend(item.get("decisions", []))
        for reference in item.get("references", [])[:3]:
            lines.append(f"  - {reference}")
    return "\n".join(lines)


def _format_impact_text(result: Mapping[str, Any]) -> str:
    lines = [f"capabilities impact: '{result['query']}' ({result['match_count']} match(es))"]
    for w in result.get("warnings", []):
        lines.append(f"WARNING: {w}")
    for entry in result["results"]:
        cap = entry["capability"]
        lines.append(f"- {cap['id']} ({cap['path']})")
        lines.append(f"  direct_dependents: {len(entry['direct_dependent_capabilities'])} | transitive_dependents: {len(entry['transitive_dependent_capabilities'])}")
        lines.append(f"  direct_projects: {', '.join(entry['direct_consumer_projects']) or 'none'}")
        lines.extend(cap.get("decisions", []))
        if entry.get("development_dependents"):
            lines.append(f"  development_only_packages: {len(entry['development_dependents'])}")
        if cap.get("development_consumers"):
            lines.append("  development: " + ", ".join(cap["development_consumers"]))
        if entry["transitive_consumer_projects"]:
            lines.append(f"  transitive_projects: {', '.join(entry['transitive_consumer_projects'])}")
        if entry["pin_drift_consumers"]:
            lines.append(f"  pin_drifts: {len(entry['pin_drift_consumers'])}")
    return "\n".join(lines)


def build_audit_output(
    registry: Mapping[str, Any],
    *,
    engine: str | None = None,
    severity: str | None = None,
    category: str | None = None,
    kind: str | None = None,
) -> dict[str, Any]:
    """Return audit payload; preserve registry verbatim when no filters are supplied."""
    raw_stats = dict(registry.get("stats", {}))
    raw_audit = dict(registry.get("audit", {}))
    eng_filter = engine.strip() if engine is not None else None
    if eng_filter == "":
        eng_filter = None
    if eng_filter is None and severity is None and category is None and kind is None:
        return {"stats": raw_stats, "audit": raw_audit}

    if severity is not None and severity not in VALID_ALERT_SEVERITIES:
        raise CapabilitiesError(f"invalid severity filter: {severity}")
    if category is not None and category not in VALID_ALERT_CATEGORIES:
        raise CapabilitiesError(f"invalid category filter: {category}")
    if kind is not None and kind not in VALID_PACKAGE_KINDS:
        raise CapabilitiesError(f"invalid kind filter: {kind}")

    all_engine_health = list(raw_audit.get("engine_health", []))
    repo_dir_by_engine = {eh.get("engine"): eh.get("repo_dir") for eh in all_engine_health}
    engine_by_repo_dir = {eh.get("repo_dir"): eh.get("engine") for eh in all_engine_health}

    def matches_engine(name: str | None) -> bool:
        if eng_filter is None:
            return True
        if name is None:
            return False
        return (
            name == eng_filter
            or repo_dir_by_engine.get(name) == eng_filter
            or engine_by_repo_dir.get(name) == eng_filter
        )

    matched_kind_cap_ids: set[str] | None = None
    if kind is not None:
        matched_kind_cap_ids = {
            str(pkg.get("capability_id"))
            for pkg in raw_audit.get("package_health", [])
            if matches_engine(pkg.get("engine")) and pkg.get("package_kind") == kind and pkg.get("capability_id")
        }

    filtered_archived = (
        []
        if kind is not None
        else [a for a in raw_audit.get("archived_engines", []) if matches_engine(a)]
    )
    filtered_alerts = [
        dict(a)
        for a in raw_audit.get("quality_alerts", [])
        if matches_engine(a.get("engine"))
        and (severity is None or a.get("severity") == severity)
        and (category is None or a.get("category") == category)
        and (matched_kind_cap_ids is None or str(a.get("capability_id")) in matched_kind_cap_ids)
    ]

    alerts_by_cap: dict[str, list[dict[str, Any]]] = {}
    alerts_by_eng: dict[str, list[dict[str, Any]]] = {}
    for a in filtered_alerts:
        cid = a.get("capability_id")
        if cid:
            alerts_by_cap.setdefault(cid, []).append(a)
        alerts_by_eng.setdefault(a.get("engine", ""), []).append(a)

    filtered_packages: list[dict[str, Any]] = []
    has_alert_filter = severity is not None or category is not None
    for pkg in raw_audit.get("package_health", []):
        if not matches_engine(pkg.get("engine")):
            continue
        if kind is not None and pkg.get("package_kind") != kind:
            continue
        palerts = alerts_by_cap.get(pkg.get("capability_id", ""), [])
        if has_alert_filter and not palerts:
            continue
        err_c = sum(1 for a in palerts if a.get("severity") == "error")
        warn_c = sum(1 for a in palerts if a.get("severity") == "warn")
        info_c = sum(1 for a in palerts if a.get("severity") == "info")
        status = "critical" if err_c > 0 else ("warning" if warn_c > 0 else "healthy")
        updated = dict(pkg)
        updated.update(
            {
                "status": status,
                "error_count": err_c,
                "warn_count": warn_c,
                "info_count": info_c,
                "alert_codes": sorted(a["code"] for a in palerts),
            }
        )
        filtered_packages.append(updated)

    filtered_engines: list[dict[str, Any]] = []
    for eh in all_engine_health:
        ename = eh.get("engine", "")
        if not matches_engine(ename):
            continue
        if kind is not None and eh.get("archived"):
            continue
        ealerts = alerts_by_eng.get(ename, [])
        epkgs = [p for p in filtered_packages if p.get("engine") == ename]
        if (has_alert_filter or kind is not None) and not ealerts and not epkgs:
            continue
        err_c = sum(1 for a in ealerts if a.get("severity") == "error")
        warn_c = sum(1 for a in ealerts if a.get("severity") == "warn")
        info_c = sum(1 for a in ealerts if a.get("severity") == "info")
        cat_counts = {cat: 0 for cat in VALID_ALERT_CATEGORIES}
        for a in ealerts:
            c = a.get("category")
            if c in cat_counts:
                cat_counts[c] += 1
        eng_kind_counts = {k: 0 for k in VALID_PACKAGE_KINDS}
        for p in epkgs:
            pk = p.get("package_kind")
            if pk in eng_kind_counts:
                eng_kind_counts[pk] += 1
        updated_eh = dict(eh)
        updated_eh.update(
            {
                "status": "archived" if eh.get("archived") else ("critical" if err_c > 0 else ("warning" if warn_c > 0 else "healthy")),
                "package_count": len(epkgs),
                "package_counts_by_kind": eng_kind_counts,
                "healthy_package_count": sum(1 for p in epkgs if p["status"] == "healthy"),
                "warning_package_count": sum(1 for p in epkgs if p["status"] == "warning"),
                "critical_package_count": sum(1 for p in epkgs if p["status"] == "critical"),
                "error_count": err_c,
                "critical_count": err_c,
                "warn_count": warn_c,
                "warning_count": warn_c,
                "info_count": info_c,
                "alert_count": len(ealerts),
                "packages_without_tests_count": sum(1 for p in epkgs if not p.get("has_tests", True)),
                "packages_without_readme_count": sum(1 for p in epkgs if not p.get("has_readme", True)),
                "alert_counts_by_category": cat_counts,
            }
        )
        filtered_engines.append(updated_eh)

    raw_audit["archived_engines"] = filtered_archived
    raw_audit["quality_alerts"] = filtered_alerts
    raw_audit["package_health"] = filtered_packages
    raw_audit["engine_health"] = filtered_engines

    filtered_kind_counts = {k: sum(1 for p in filtered_packages if p.get("package_kind") == k) for k in VALID_PACKAGE_KINDS}
    err_total = sum(1 for a in filtered_alerts if a.get("severity") == "error")
    warn_total = sum(1 for a in filtered_alerts if a.get("severity") == "warn")
    info_total = sum(1 for a in filtered_alerts if a.get("severity") == "info")
    raw_stats["archived_engine_count"] = len(filtered_archived)
    raw_stats["quality_alert_count"] = len(filtered_alerts)
    raw_stats["quality_error_count"] = err_total
    raw_stats["critical_quality_alert_count"] = err_total
    raw_stats["quality_warn_count"] = warn_total
    raw_stats["warning_quality_alert_count"] = warn_total
    raw_stats["quality_info_count"] = info_total
    raw_stats["unhealthy_package_count"] = sum(1 for p in filtered_packages if p["status"] != "healthy")
    raw_stats["package_counts_by_kind"] = filtered_kind_counts
    raw_stats["critical_code_package_count"] = filtered_kind_counts["critical_code"]
    raw_stats["ui_interface_package_count"] = filtered_kind_counts["ui_interface"]
    raw_stats["data_bank_package_count"] = filtered_kind_counts["data_bank"]
    raw_stats["contract_tooling_package_count"] = filtered_kind_counts["contract_tooling"]
    return {"stats": raw_stats, "audit": raw_audit}


def _format_audit_text(audit: Mapping[str, Any], stats: Mapping[str, Any]) -> str:
    quality_alerts = audit.get("quality_alerts", [])
    kind_summary = ""
    raw_kinds = stats.get("package_counts_by_kind")
    if isinstance(raw_kinds, Mapping):
        kind_summary = " package_kinds=(" + " ".join(f"{k}={raw_kinds.get(k, 0)}" for k in VALID_PACKAGE_KINDS) + ")"
    lines = [
        f"capabilities audit: engines={stats.get('engine_count', 0)} capabilities={stats.get('capability_count', 0)} "
        f"duplicates={len(audit.get('duplicate_capabilities', []))} "
        f"orphans={len(audit.get('orphan_engines', []))} "
        f"unused={len(audit.get('unused_capabilities', []))} "
        f"mirror_drifts={len(audit.get('contract_mirror_drifts', []))} "
        f"pin_drifts={len(audit.get('pin_drift_consumers', []))} "
        f"already_at_remote_tip={stats.get('pins_at_remote_tip', 0)} "
        f"quality_alerts={len(quality_alerts)} "
        f"(error={stats.get('quality_error_count', sum(1 for a in quality_alerts if a.get('severity') == 'error'))}, "
        f"warn={stats.get('quality_warn_count', sum(1 for a in quality_alerts if a.get('severity') == 'warn'))}, "
        f"info={stats.get('quality_info_count', sum(1 for a in quality_alerts if a.get('severity') == 'info'))})"
        f"{kind_summary}"
    ]
    for arch in audit.get("archived_engines", []):
        lines.append(f"- [archived_engine] {arch}")
    for eh in audit.get("engine_health", []):
        lines.append(
            f"- [engine_health] {eh['engine']}: status={eh['status']} "
            f"pkgs={eh.get('package_count', 0)} "
            f"(critical={eh.get('critical_package_count', 0)}, warning={eh.get('warning_package_count', 0)}, healthy={eh.get('healthy_package_count', 0)})"
        )
    for alert in quality_alerts[:30]:
        target = alert.get("package") or alert.get("engine")
        lines.append(f"- [{alert['severity']}:{alert['category']}] {alert['code']} ({alert['engine']}:{target}, count={alert['count']})")
    if len(quality_alerts) > 30:
        lines.append(f"- ... {len(quality_alerts) - 30} more quality alert(s); use --format json or filter by --engine/--severity/--category")
    for row in audit.get("architecture_coverage", []):
        lines.append(f"- [coverage] {row}")
    for candidate in audit.get("reuse_candidates", []):
        lines.append(f"- [review] {candidate}")
    for dup in audit.get("duplicate_capabilities", []):
        lines.append(f"- [duplicate] {dup['name']}: {', '.join(dup['engines'])}")
    for eng in audit.get("orphan_engines", []):
        lines.append(f"- [orphan_engine] {eng}")
    for dr in audit.get("contract_mirror_drifts", []):
        lines.append(f"- [mirror_drift] {dr['canonical_contract']} vs {dr['mirror_engine']}:{dr['mirror_path']}")
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="ShipGlows shared capabilities registry and reuse gate CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    sync_p = sub.add_parser("sync", help="Generate registry.json and index.md from workspace manifests")
    sync_p.add_argument("--workspace", type=Path, default=None, help="Workspace directory holding sibling git repos")
    sync_p.add_argument("--output-dir", type=Path, default=None, help="Output directory (defaults to private data capabilities/)")
    sync_p.add_argument("--engines-root", type=Path, default=None, help="Override directory containing engine checkouts")
    sync_p.add_argument("--engine-dir", action="append", type=Path, default=[], help="Additional engine directory")
    sync_p.add_argument("--dry-run", action="store_true", help="Compute summary without writing files")
    sync_p.add_argument("--check", action="store_true", help="Exit 1 if existing registry.json is missing or drifted")
    sync_p.add_argument("--format", choices=("text", "json"), default="text")

    search_p = sub.add_parser("search", help="Search shared capabilities in FR or EN (read-only)")
    search_p.add_argument("--query", required=True, help="Capability keyword or need description")
    search_p.add_argument("--ecosystem", choices=sorted(VALID_ECOSYSTEMS), default=None)
    search_p.add_argument("--engine", default=None, help="Filter by engine slug")
    search_p.add_argument("--limit", type=int, default=10)
    search_p.add_argument("--include-demos", action="store_true")
    search_p.add_argument("--lexical-only", action="store_true")
    search_p.add_argument("--registry", type=Path, default=None)
    search_p.add_argument("--workspace", type=Path, default=None)
    search_p.add_argument("--format", choices=("text", "json"), default="text")

    impact_p = sub.add_parser("impact", help="Compute cross-repo blast radius for a shared capability (read-only)")
    impact_p.add_argument("--capability", required=True, help="Capability ID or package name")
    impact_p.add_argument("--engine", default=None, help="Disambiguate duplicate capability by engine slug")
    impact_p.add_argument("--registry", type=Path, default=None)
    impact_p.add_argument("--workspace", type=Path, default=None)
    impact_p.add_argument("--format", choices=("text", "json"), default="text")

    show_p = sub.add_parser("show", help="Show details for one shared capability (read-only)")
    show_p.add_argument("--capability", required=True, help="Capability ID or package name")
    show_p.add_argument("--engine", default=None)
    show_p.add_argument("--registry", type=Path, default=None)
    show_p.add_argument("--workspace", type=Path, default=None)
    show_p.add_argument("--format", choices=("text", "json"), default="text")

    audit_p = sub.add_parser("audit", help="Report duplicates, orphan engines, mirror drift, pin drift, and quality alerts (read-only)")
    audit_p.add_argument("--registry", type=Path, default=None)
    audit_p.add_argument("--workspace", type=Path, default=None)
    audit_p.add_argument("--engine", default=None, help="Filter quality health and alerts to one engine slug or directory")
    audit_p.add_argument("--severity", choices=VALID_ALERT_SEVERITIES, default=None, help="Filter quality alerts by severity")
    audit_p.add_argument("--category", choices=VALID_ALERT_CATEGORIES, default=None, help="Filter quality alerts by category")
    audit_p.add_argument("--kind", choices=VALID_PACKAGE_KINDS, default=None, help="Filter package health and alerts by package kind")
    audit_p.add_argument("--format", choices=("text", "json"), default="text")

    return parser


def _legacy_main(argv: list[str]) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "sync":
            ws = args.workspace if args.workspace is not None else _REPO_ROOT.parent
            rc, result = run_sync(
                workspace=ws,
                output_dir=args.output_dir,
                engines_root=args.engines_root,
                extra_engine_dirs=args.engine_dir,
                dry_run=args.dry_run,
                check_only=args.check,
            )
            if args.format == "json":
                print(json.dumps(result, indent=2, ensure_ascii=False))
            else:
                print(_format_sync_text(result))
            return rc

        registry = load_registry(registry_path=args.registry, workspace=args.workspace)
        if args.command == "search":
            result = search_capabilities(
                registry,
                args.query,
                ecosystem=args.ecosystem,
                engine=args.engine,
                limit=args.limit,
                include_demos=args.include_demos,
                lexical_only=args.lexical_only,
            )
            if args.format == "json":
                print(json.dumps(result, indent=2, ensure_ascii=False))
            else:
                print(_format_search_text(result))
            return 0

        if args.command == "impact":
            result = compute_impact(registry, args.capability, engine=args.engine)
            if args.format == "json":
                print(json.dumps(result, indent=2, ensure_ascii=False))
            else:
                print(_format_impact_text(result))
            return 0

        if args.command == "show":
            entries = resolve_capability_entries(registry, args.capability, engine=args.engine)
            if not entries:
                raise CapabilitiesError(f"capability not found: {args.capability}")
            result = {"match_count": len(entries), "capabilities": entries}
            print(json.dumps(result, indent=2, ensure_ascii=False))
            return 0

        if args.command == "audit":
            payload = build_audit_output(
                registry,
                engine=args.engine,
                severity=args.severity,
                category=args.category,
                kind=args.kind,
            )
            if args.format == "json":
                print(json.dumps(payload, indent=2, ensure_ascii=False))
            else:
                print(_format_audit_text(payload["audit"], payload["stats"]))
            return 0
    except CapabilitiesError as exc:
        print(f"capabilities error: {exc}", file=sys.stderr)
        return 2
    except json.JSONDecodeError as exc:
        print(f"capabilities error: invalid JSON: {exc}", file=sys.stderr)
        return 2
    return 0


def _error_classifier(exit_code: int, message: str, _data: Any, _native_code: str | None) -> dict[str, Any]:
    if exit_code == 2:
        return {"code": "INVALID_PARAM", "message": message}
    return {"code": "CONTRACT_ERROR", "message": message or "Shared capabilities check reported drift."}


def main(argv: Sequence[str] | None = None) -> int:
    from cli.contract.cli_bridge import run_wrapped_main

    raw_argv = list(sys.argv[1:] if argv is None else argv)
    sub = raw_argv[0] if raw_argv else "search"
    op_id = f"capabilities.{sub}" if sub in {"search", "impact", "audit"} else "capabilities.search"
    wrapped = run_wrapped_main(
        op_id,
        _legacy_main,
        raw_argv,
        error_classifier=_error_classifier,
    )
    if wrapped is not None:
        return wrapped
    return _legacy_main(raw_argv)


if __name__ == "__main__":
    raise SystemExit(main())
