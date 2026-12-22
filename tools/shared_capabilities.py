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
    """Parse name, description (including multiline YAML scalars), version, workspace, and dependencies."""
    lines = text.splitlines()
    name = ""
    description = ""
    version = ""
    is_workspace_root = False
    in_deps = False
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
            current_dep = None
            if stripped.startswith("name:"):
                name = stripped.split(":", 1)[1].strip().strip("\"'")
            elif stripped.startswith("version:"):
                version = stripped.split(":", 1)[1].strip().strip("\"'")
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

    def add_cap(item: dict[str, Any]) -> None:
        cap_id = f"{slug}:{item['ecosystem']}:{item['name']}"
        if cap_id in seen_ids:
            return
        seen_ids.add(cap_id)
        item["id"] = cap_id
        item["engine"] = slug
        item["engine_dir"] = repo_dir.name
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
                        "depends_on": [],
                        "source": "pubspec.yaml",
                    }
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
                        }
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
                    }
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
    for cap in capabilities:
        resolved_deps: set[str] = set(cap.get("depends_on", []))
        dev_only = set(cap.pop("raw_dev", []))
        for raw_dep in cap.get("raw_dependencies", []):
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

    payload: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "generated_at": _utc_now_iso(),
        "generator": "tools/shared_capabilities.py",
        "stats": {
            "engine_count": len(engines),
            "capability_count": len(capabilities),
            "non_demo_capability_count": sum(1 for c in capabilities if not c["is_demo"]),
            "consumer_project_count": sum(1 for p in projects if p["consumed_capabilities"]),
            "scanned_project_count": len(projects),
            "duplicate_count": len(duplicates),
            "orphan_engine_count": len(orphan_engines),
            "unused_capability_count": len(unused_capabilities),
            "contract_mirror_drift_count": len(mirror_drifts),
            "pin_drift_count": len(pin_drift_consumers),
            "pins_at_remote_tip": sum(d.get("remote_tracking") == "current" for d in pin_drift_consumers),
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
                "| Name | Ecosystem | Layer | Consumers | Role |",
                "| --- | --- | --- | ---: | --- |",
            ]
        )
        for cap in sorted(by_engine[eng_slug], key=lambda c: (c["layer"], c["name"])):
            role = cap.get("description", "").replace("|", "/").strip()
            if len(role) > 120:
                role = role[:117].rstrip() + "..."
            lines.append(
                f"| `{cap['name']}` | `{cap['ecosystem']}` | `{cap['layer']}` | {len(cap.get('used_by_projects', []))} | {role or '-'} |"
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


def _format_audit_text(audit: Mapping[str, Any], stats: Mapping[str, Any]) -> str:
    lines = [
        f"capabilities audit: engines={stats.get('engine_count', 0)} capabilities={stats.get('capability_count', 0)} "
        f"duplicates={len(audit.get('duplicate_capabilities', []))} "
        f"orphans={len(audit.get('orphan_engines', []))} "
        f"unused={len(audit.get('unused_capabilities', []))} "
        f"mirror_drifts={len(audit.get('contract_mirror_drifts', []))} "
        f"pin_drifts={len(audit.get('pin_drift_consumers', []))} "
        f"already_at_remote_tip={stats.get('pins_at_remote_tip', 0)}"
    ]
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

    audit_p = sub.add_parser("audit", help="Report duplicates, orphan engines, mirror drift, and pin drift (read-only)")
    audit_p.add_argument("--registry", type=Path, default=None)
    audit_p.add_argument("--workspace", type=Path, default=None)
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
            payload = {"stats": registry.get("stats", {}), "audit": registry.get("audit", {})}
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
