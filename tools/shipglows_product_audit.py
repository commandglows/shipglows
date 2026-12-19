#!/usr/bin/env python3
"""Deterministic, read-only product lifecycle audit CLI (100% Python stdlib).

Audits one ShipGlows product repository (`site <path>`) or a portfolio of repos
(`portfolio [paths...] --workspace <dir>`) from `.shipglows.product-updates.json`,
`src/content/updates/`, `src/content/roadmap/`, `vercel.json`, `site/src/`, and
optional `app/pubspec.yaml` + `app/lib/`. Optional `--live` probes deployed
`/updates.json`, `/roadmap.json`, and GitHub releases read-only (8s timeout).
"""

from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from typing import Any
import urllib.error
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from shipglows_content_audit import (  # noqa: E402
    _atomic_write_json,
    _is_astro_site_dir,
    _read_text_utf8,
    _strip_source_comments,
    split_frontmatter,
)
from shipglows_http import load_contract_bridge  # noqa: E402

MANIFEST_FILE = ".shipglows.product-updates.json"
MANIFEST_SCHEMA = "shipglows.product-updates/v1"
AUDIT_SCHEMA = "shipglows-product-audit/v1"
PORTFOLIO_SCHEMA = "shipglows-product-portfolio-audit/v1"
HISTORY_ENV = "SHIPGLOWS_PRODUCT_AUDIT_HISTORY_PATH"
HISTORY_FILENAME = "product-audit.v1.json"
MAX_PORTFOLIO_SITES_CAP = 30
SAMPLE_LIMIT = 20
LIVE_TIMEOUT_SECONDS = 8
RELEASES_REPO = "dianedef/shipglows-releases"

ROADMAP_STATUSES = ("considering", "planned", "in_progress", "shipped", "declined")
SKIP_DIRS = frozenset({"node_modules", ".astro", "dist", ".git", ".vercel", ".dart_tool", "build", "tmp"})
SOURCE_EXTS = frozenset({".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".astro", ".mts", ".cts"})
CONTENT_EXTS = frozenset({".md", ".mdx"})
DATE_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})")
ASTRO_SITE_URL_RE = re.compile(r"""\bsite\s*:\s*["'](https?://[^"']+)["']""")
PUBSPEC_VERSION_RE = re.compile(r"""^\s*version\s*:\s*["']?([^"'\s#]+)["']?""", re.MULTILINE)
SEMVER_RE = re.compile(r"^\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?$")
WIRING_PATH_RE = re.compile(r"(?:^|/)(?:updates|nouveautes|changelog|roadmap)(?:[./_-]|$)", re.IGNORECASE)
FEEDBACK_PATH_RE = re.compile(r"feedback", re.IGNORECASE)

ADOPTION_BRICKS: tuple[tuple[str, str, str], ...] = (
    ("updates_json_endpoint", "Endpoint /updates.json", "createUpdatesJsonEndpoint()"),
    ("updates_feed_endpoint", "Flux Atom nouveautés", "createUpdatesFeedEndpoint()"),
    ("updates_cors", "CORS /updates.json", "includeUpdatesCors: true"),
    ("roadmap_package", "Package @shipglows/astro-roadmap", "@shipglows/astro-roadmap"),
    ("roadmap_json_endpoint", "Endpoint /roadmap.json", "createRoadmapJsonEndpoint()"),
    ("roadmap_cors", "CORS /roadmap.json", "includeRoadmapCors: true"),
    ("roadmap_votes_backend", "Votes / @shipglows/feedback-convex", "@shipglows/feedback-convex"),
    ("app_updates_wired", "App Flutter: What's New", "shipglows_updates"),
    ("app_feedback_wired", "App Flutter: Feedback", "shipglows_user_feedback"),
    ("app_roadmap_votes_wired", "App Flutter: RoadmapVotesView", "RoadmapVotesView"),
    ("app_updater_wired", "App Flutter: Updater", "shipglows_updater"),
    ("app_lifecycle_facade", "App Flutter: Façade unifiée", "shipglows_product_lifecycle"),
)


class ProductAuditError(RuntimeError):
    """Structured CLI error aligned with ShipGlows contract error codes."""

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


@dataclass(frozen=True)
class RepoTarget:
    repo_root: Path
    site_root: Path
    products: tuple[str, ...]
    manifest_path: Path


def _now_utc() -> datetime:
    return datetime.now(timezone.utc)


def _today_iso(now: datetime) -> str:
    return now.date().isoformat()


def _parse_date_only(raw: Any) -> datetime | None:
    if not isinstance(raw, str):
        return None
    match = DATE_RE.match(raw.strip())
    if not match:
        return None
    try:
        return datetime(int(match.group(1)), int(match.group(2)), int(match.group(3)), tzinfo=timezone.utc)
    except ValueError:
        return None


def _as_str_list(value: Any) -> list[str]:
    if isinstance(value, str):
        return [value.strip()] if value.strip() else []
    if isinstance(value, list):
        return [str(item).strip() for item in value if isinstance(item, (str, int)) and str(item).strip()]
    return []


def _read_json_safe(path: Path) -> Any:
    if not path.is_file() or path.is_symlink():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return None


def _resolve_repo_target(raw_path: str | Path) -> RepoTarget:
    candidate = Path(raw_path).expanduser().resolve()
    if not candidate.exists():
        raise ProductAuditError("NOT_FOUND", f"Path does not exist: {candidate}", exit_code=1)
    manifest_path = candidate / MANIFEST_FILE
    if manifest_path.is_file():
        repo_root = candidate
    elif (candidate.parent / MANIFEST_FILE).is_file():
        repo_root = candidate.parent
        manifest_path = candidate.parent / MANIFEST_FILE
    else:
        raise ProductAuditError(
            "NOT_FOUND",
            f"No {MANIFEST_FILE} found at '{candidate}' or its parent directory.",
            exit_code=1,
        )
    data = _read_json_safe(manifest_path)
    if not isinstance(data, dict) or data.get("schema") != MANIFEST_SCHEMA:
        raise ProductAuditError(
            "CONFIG_INVALID",
            f"Invalid {MANIFEST_FILE} at '{manifest_path}' (expected schema '{MANIFEST_SCHEMA}').",
            exit_code=1,
        )
    sites = data.get("sites")
    if not isinstance(sites, list) or not sites or not isinstance(sites[0], dict):
        raise ProductAuditError(
            "CONFIG_INVALID",
            f"{MANIFEST_FILE} at '{manifest_path}' must declare at least one site entry.",
            exit_code=1,
        )
    first_site = sites[0]
    rel_root = str(first_site.get("root") or "site")
    site_root = (repo_root / rel_root).resolve()
    if not site_root.is_dir():
        raise ProductAuditError(
            "NOT_FOUND",
            f"Declared site root '{rel_root}' does not exist in '{repo_root}'.",
            exit_code=1,
        )
    products = tuple(_as_str_list(first_site.get("products")))
    return RepoTarget(repo_root=repo_root, site_root=site_root, products=products, manifest_path=manifest_path)


def _iter_source_files(base: Path, *, exts: frozenset[str] = SOURCE_EXTS) -> list[Path]:
    if not base.is_dir():
        return []
    found: list[Path] = []
    for root_str, dirnames, filenames in os.walk(base):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS and not d.startswith("."))
        root = Path(root_str)
        for name in sorted(filenames):
            path = root / name
            if path.suffix.lower() in exts and not path.is_symlink():
                found.append(path)
    return found


def _scan_collection_entries(collection_dir: Path) -> tuple[dict[str, dict[str, dict[str, Any]]], list[str], int]:
    """Return ({id: {locale: frontmatter}}, sorted_locales, file_count)."""
    entries: dict[str, dict[str, dict[str, Any]]] = {}
    locales_seen: set[str] = set()
    file_count = 0
    if not collection_dir.is_dir():
        return entries, [], 0
    for locale_dir in sorted(collection_dir.iterdir()):
        if not locale_dir.is_dir() or locale_dir.is_symlink() or locale_dir.name.startswith("."):
            continue
        locale = locale_dir.name
        found_any = False
        for path in sorted(locale_dir.iterdir()):
            if not path.is_file() or path.is_symlink() or path.suffix.lower() not in CONTENT_EXTS:
                continue
            found_any = True
            file_count += 1
            try:
                raw = _read_text_utf8(path)
                fm, _ = split_frontmatter(raw)
            except Exception:
                fm = {}
            if not isinstance(fm, dict):
                fm = {}
            item_id = path.stem
            entries.setdefault(item_id, {})[locale] = fm
        if found_any:
            locales_seen.add(locale)
    return entries, sorted(locales_seen), file_count


def _has_vercel_cors(site_root: Path, route_suffix: str) -> bool:
    vercel = _read_json_safe(site_root / "vercel.json")
    if not isinstance(vercel, dict):
        return False
    headers = vercel.get("headers")
    if not isinstance(headers, list):
        return False
    for rule in headers:
        if not isinstance(rule, dict):
            continue
        source = str(rule.get("source") or "")
        if route_suffix not in source:
            continue
        items = rule.get("headers")
        if not isinstance(items, list):
            continue
        for hdr in items:
            if not isinstance(hdr, dict):
                continue
            key = str(hdr.get("key") or "").lower()
            val = str(hdr.get("value") or "").strip()
            if key == "access-control-allow-origin" and val:
                return True
    return False


def _detect_astro_site_url(site_root: Path) -> str | None:
    for name in ("astro.config.mjs", "astro.config.ts", "astro.config.js", "astro.config.mts"):
        path = site_root / name
        if path.is_file() and not path.is_symlink():
            try:
                text = _strip_source_comments(_read_text_utf8(path))
            except Exception:
                continue
            match = ASTRO_SITE_URL_RE.search(text)
            if match:
                return match.group(1).rstrip("/")
    return None


def _package_deps(pkg_path: Path) -> set[str]:
    pkg = _read_json_safe(pkg_path)
    if not isinstance(pkg, dict):
        return set()
    deps: set[str] = set()
    for section in ("dependencies", "devDependencies", "peerDependencies", "optionalDependencies"):
        block = pkg.get(section)
        if isinstance(block, dict):
            deps.update(str(key) for key in block.keys())
    return deps


def _has_feedback_convex(repo_root: Path, site_root: Path) -> bool:
    candidates = [site_root / "package.json", repo_root / "package.json"]
    for child_name in ("backend", "api", "convex", "server"):
        candidates.append(repo_root / child_name / "package.json")
    return any("@shipglows/feedback-convex" in _package_deps(path) for path in candidates)


def _scan_site_code(site_root: Path) -> dict[str, Any]:
    src_dir = site_root / "src"
    pages_dir = src_dir / "pages"
    has_updates_json = False
    has_updates_feed = False
    has_roadmap_json = False
    shared_flags = {
        "create_updates_json": False,
        "create_updates_feed": False,
        "create_roadmap_json": False,
        "roadmap_request_dialog": False,
        "roadmap_notify": False,
        "roadmap_comments": False,
        "lifecycle_gate": False,
        "votes_wired": False,
    }
    wiring_loc = 0

    for path in _iter_source_files(src_dir):
        rel = path.relative_to(src_dir).as_posix()
        rel_lower = rel.lower()
        name_lower = path.name.lower()
        if rel_lower.startswith("content/"):
            continue
        try:
            raw = _read_text_utf8(path)
        except Exception:
            continue
        stripped = _strip_source_comments(raw)

        if path.is_relative_to(pages_dir):
            if name_lower.startswith("updates.json."):
                has_updates_json = True
            if name_lower.startswith("roadmap.json."):
                has_roadmap_json = True
            if (
                ("updates" in rel_lower or "nouveautes" in rel_lower or "changelog" in rel_lower)
                and any(tag in name_lower for tag in ("feed.xml.", "atom.xml.", "updates.xml.", "rss.xml."))
            ):
                has_updates_feed = True

        if "createUpdatesJsonEndpoint" in stripped:
            shared_flags["create_updates_json"] = True
            has_updates_json = True
        if "createUpdatesFeedEndpoint" in stripped or "buildUpdatesFeed" in stripped:
            shared_flags["create_updates_feed"] = True
            if path.is_relative_to(pages_dir):
                has_updates_feed = True
        if "createRoadmapJsonEndpoint" in stripped:
            shared_flags["create_roadmap_json"] = True
            has_roadmap_json = True
        if "RoadmapRequestDialog" in stripped:
            shared_flags["roadmap_request_dialog"] = True
        if "RoadmapNotify" in stripped or "initRoadmapNotify" in stripped:
            shared_flags["roadmap_notify"] = True
        if "RoadmapComments" in stripped or "initRoadmapComments" in stripped:
            shared_flags["roadmap_comments"] = True
        if "RoadmapVote" in stripped or "initRoadmapVotes" in stripped or "initRoadmapAll" in stripped:
            shared_flags["votes_wired"] = True

        if WIRING_PATH_RE.search(rel):
            wiring_loc += sum(1 for line in raw.splitlines() if line.strip())

    for name in ("astro.config.mjs", "astro.config.ts", "astro.config.js", "astro.config.mts"):
        cfg = site_root / name
        if cfg.is_file() and not cfg.is_symlink():
            try:
                cfg_text = _strip_source_comments(_read_text_utf8(cfg))
            except Exception:
                continue
            if "shipglowsProductLifecycleGate" in cfg_text:
                shared_flags["lifecycle_gate"] = True

    return {
        "has_updates_json": has_updates_json,
        "has_updates_feed": has_updates_feed,
        "has_roadmap_json": has_roadmap_json,
        "wiring_loc": wiring_loc,
        "shared": shared_flags,
    }


def _normalize_version(version: str | None) -> tuple[str, str]:
    """Return (full_normalized, core_semver_without_build)."""
    if not version:
        return "", ""
    cleaned = version.strip().lstrip("vV")
    core = cleaned.split("+", 1)[0]
    return cleaned, core


def _versions_match(site_version: str | None, app_version: str | None) -> bool:
    s_full, s_core = _normalize_version(site_version)
    a_full, a_core = _normalize_version(app_version)
    if not s_full or not a_full:
        return False
    if "+" in s_full and "+" in a_full:
        return s_full == a_full
    return s_core == a_core


def _scan_flutter_app(repo_root: Path) -> dict[str, Any]:
    pubspec_path = repo_root / "app" / "pubspec.yaml"
    if not pubspec_path.is_file() or pubspec_path.is_symlink():
        return {
            "present": False,
            "version": None,
            "updates_wired": False,
            "feedback_wired": False,
            "roadmap_votes_wired": False,
            "updater_wired": False,
            "lifecycle_facade": False,
            "legacy_feedback_screen": False,
        }
    try:
        pubspec = _read_text_utf8(pubspec_path)
    except Exception:
        pubspec = ""
    ver_match = PUBSPEC_VERSION_RE.search(pubspec)
    app_version = ver_match.group(1) if ver_match else None

    updates_in_pubspec = "shipglows_updates:" in pubspec
    feedback_in_pubspec = "shipglows_user_feedback:" in pubspec
    updater_in_pubspec = "shipglows_updater:" in pubspec
    facade_in_pubspec = "shipglows_product_lifecycle:" in pubspec

    lib_dir = repo_root / "app" / "lib"
    uses_updates = updates_in_pubspec or facade_in_pubspec
    uses_feedback = feedback_in_pubspec or facade_in_pubspec
    uses_updater = updater_in_pubspec or facade_in_pubspec
    uses_facade = facade_in_pubspec
    uses_votes_view = False
    legacy_feedback = False

    for dart_file in _iter_source_files(lib_dir, exts=frozenset({".dart"})):
        rel = dart_file.relative_to(lib_dir).as_posix()
        try:
            text = _read_text_utf8(dart_file)
        except Exception:
            continue
        if "package:shipglows_updates/" in text:
            uses_updates = True
        if "package:shipglows_user_feedback/" in text:
            uses_feedback = True
        if "package:shipglows_updater/" in text:
            uses_updater = True
        if "package:shipglows_product_lifecycle/" in text:
            uses_facade = True
            uses_updates = True
            uses_feedback = True
        if "RoadmapVotesView" in text:
            uses_votes_view = True
        if FEEDBACK_PATH_RE.search(rel) and "package:shipglows_user_feedback/" not in text and "package:shipglows_product_lifecycle/" not in text:
            legacy_feedback = True

    if uses_feedback or uses_facade:
        legacy_feedback = False

    return {
        "present": True,
        "version": app_version,
        "updates_wired": uses_updates,
        "feedback_wired": uses_feedback,
        "roadmap_votes_wired": uses_votes_view,
        "updater_wired": uses_updater,
        "lifecycle_facade": uses_facade,
        "legacy_feedback_screen": legacy_feedback,
    }


def _primary_entry(by_locale: dict[str, dict[str, Any]]) -> dict[str, Any]:
    for loc in ("en", "fr"):
        if loc in by_locale:
            return by_locale[loc]
    return next(iter(by_locale.values()), {})


def _audit_updates(
    entries: dict[str, dict[str, dict[str, Any]]],
    locales: list[str],
    *,
    now: datetime,
    stale_days: int,
    very_stale_days: int,
) -> tuple[dict[str, Any], set[str], dict[str, set[str]]]:
    published_ids: set[str] = set()
    draft_ids: set[str] = set()
    highlights = 0
    expired_deadlines: list[dict[str, str]] = []
    missing_translations: list[str] = []
    related_by_update: dict[str, set[str]] = {}
    latest_date: datetime | None = None
    latest_date_str: str | None = None
    latest_version: str | None = None
    latest_sort_key: tuple[str, str, str] = ("", "", "")
    today = now.date()

    for item_id, by_locale in sorted(entries.items()):
        primary = _primary_entry(by_locale)
        status = str(primary.get("status") or "published").strip().lower()
        if status == "draft":
            draft_ids.add(item_id)
        else:
            published_ids.add(item_id)
            in_app = primary.get("inApp")
            if isinstance(in_app, dict) and in_app.get("highlight") is True:
                highlights += 1
            action_req = primary.get("actionRequired")
            if isinstance(action_req, dict):
                dl = _parse_date_only(action_req.get("deadline"))
                if dl is not None and dl.date() < today:
                    expired_deadlines.append({"id": item_id, "deadline": dl.date().isoformat()})
            pub_raw = primary.get("publishedAt")
            pub_dt = _parse_date_only(pub_raw)
            ver = primary.get("version")
            ver_str = str(ver).strip() if isinstance(ver, (str, int, float)) and str(ver).strip() else None
            if pub_dt is not None:
                date_iso = pub_dt.date().isoformat()
                if latest_date is None or pub_dt > latest_date:
                    latest_date = pub_dt
                    latest_date_str = date_iso
                sort_key = (date_iso, ver_str or "", item_id)
                if ver_str and sort_key >= latest_sort_key:
                    latest_sort_key = sort_key
                    latest_version = ver_str
            elif ver_str and latest_version is None:
                latest_version = ver_str

        related: set[str] = set()
        for fm in by_locale.values():
            related.update(_as_str_list(fm.get("relatedRoadmap")))
        if related:
            related_by_update[item_id] = related

        if len(locales) >= 2 and len(by_locale) < len(locales):
            missing_translations.append(item_id)

    age_days: int | None = None
    freshness = "empty"
    if latest_date is not None:
        age_days = max(0, (now.date() - latest_date.date()).days)
        if age_days >= very_stale_days:
            freshness = "very_stale"
        elif age_days >= stale_days:
            freshness = "stale"
        else:
            freshness = "fresh"

    return (
        {
            "published_count": len(published_ids),
            "draft_count": len(draft_ids),
            "locales": locales,
            "latest_published_at": latest_date_str,
            "age_days": age_days,
            "freshness": freshness,
            "latest_version": latest_version,
            "highlights_count": highlights,
            "expired_deadlines": expired_deadlines[:SAMPLE_LIMIT],
            "expired_deadlines_count": len(expired_deadlines),
            "missing_translations": missing_translations[:SAMPLE_LIMIT],
            "missing_translations_count": len(missing_translations),
        },
        published_ids | draft_ids,
        related_by_update,
    )


def _audit_roadmap(
    entries: dict[str, dict[str, dict[str, Any]]],
    locales: list[str],
    all_update_ids: set[str],
    related_by_update: dict[str, set[str]],
    *,
    has_roadmap_package: bool,
) -> dict[str, Any]:
    by_status = Counter({s: 0 for s in ROADMAP_STATUSES})
    by_visibility = Counter({"public": 0, "hidden": 0})
    shipped_unlinked: list[str] = []
    broken_shipped_in: list[dict[str, str]] = []
    one_way_links: list[dict[str, str]] = []
    missing_translations: list[str] = []
    all_roadmap_ids = set(entries.keys())
    shipped_in_by_item: dict[str, set[str]] = {}

    for item_id, by_locale in sorted(entries.items()):
        primary = _primary_entry(by_locale)
        status = str(primary.get("status") or "considering").strip().lower()
        if status in by_status:
            by_status[status] += 1
        visibility = str(primary.get("visibility") or "public").strip().lower()
        if visibility in by_visibility:
            by_visibility[visibility] += 1
        merged_into = primary.get("mergedInto")

        shipped_in: set[str] = set()
        for fm in by_locale.values():
            shipped_in.update(_as_str_list(fm.get("shippedIn")))
        if shipped_in:
            shipped_in_by_item[item_id] = shipped_in
            for upd_id in sorted(shipped_in):
                if upd_id not in all_update_ids:
                    broken_shipped_in.append({"item_id": item_id, "update_id": upd_id})
                elif item_id not in related_by_update.get(upd_id, set()):
                    one_way_links.append({"direction": "roadmap_to_update", "item_id": item_id, "update_id": upd_id})
        elif status == "shipped" and not merged_into:
            shipped_unlinked.append(item_id)

        if len(locales) >= 2 and len(by_locale) < len(locales):
            missing_translations.append(item_id)

    broken_related_roadmap: list[dict[str, str]] = []
    for upd_id, targets in sorted(related_by_update.items()):
        for item_id in sorted(targets):
            if item_id not in all_roadmap_ids:
                broken_related_roadmap.append({"update_id": upd_id, "item_id": item_id})
            else:
                primary = _primary_entry(entries[item_id])
                status = str(primary.get("status") or "").strip().lower()
                if status == "shipped" and upd_id not in shipped_in_by_item.get(item_id, set()):
                    one_way_links.append({"direction": "update_to_roadmap", "item_id": item_id, "update_id": upd_id})

    return {
        "package_declared": has_roadmap_package,
        "total_items": len(entries),
        "locales": locales,
        "by_status": dict(by_status),
        "by_visibility": dict(by_visibility),
        "shipped_unlinked": shipped_unlinked[:SAMPLE_LIMIT],
        "shipped_unlinked_count": len(shipped_unlinked),
        "broken_shipped_in": broken_shipped_in[:SAMPLE_LIMIT],
        "broken_shipped_in_count": len(broken_shipped_in),
        "broken_related_roadmap": broken_related_roadmap[:SAMPLE_LIMIT],
        "broken_related_roadmap_count": len(broken_related_roadmap),
        "one_way_links": one_way_links[:SAMPLE_LIMIT],
        "one_way_links_count": len(one_way_links),
        "missing_translations": missing_translations[:SAMPLE_LIMIT],
        "missing_translations_count": len(missing_translations),
    }


def _compute_health_score(report: dict[str, Any]) -> int:
    score = 100
    upd = report["updates"]
    rm = report["roadmap"]
    app = report["app_parity"]
    ep = report["endpoints"]

    if upd["published_count"] == 0:
        score -= 15
    elif upd["freshness"] == "very_stale":
        score -= 15
    elif upd["freshness"] == "stale":
        score -= 8
    score -= min(12, upd["expired_deadlines_count"] * 4)
    score -= min(6, upd["missing_translations_count"] * 2)

    if not ep["updates_json"]:
        score -= 10
    if not ep["updates_cors"]:
        score -= 8

    if rm["package_declared"]:
        if not ep["roadmap_json"]:
            score -= 12
        if not ep["roadmap_cors"]:
            score -= 8
        score -= min(15, rm["shipped_unlinked_count"] * 5)
        score -= min(18, (rm["broken_shipped_in_count"] + rm["broken_related_roadmap_count"]) * 6)
        score -= min(6, rm["one_way_links_count"] * 2)
        score -= min(6, rm["missing_translations_count"] * 2)

    if app["present"]:
        if not app["updates_wired"]:
            score -= 10
        if not app["feedback_wired"]:
            score -= 6
        if app["version_parity"] == "drift":
            score -= 10
        elif app["version_parity"] == "unversioned_site":
            score -= 4
        if app["legacy_feedback_screen"]:
            score -= 4

    return max(0, min(100, score))


def _build_insight(report: dict[str, Any]) -> str:
    notes: list[str] = []
    upd = report["updates"]
    rm = report["roadmap"]
    ep = report["endpoints"]
    app = report["app_parity"]

    if app["version_parity"] == "drift":
        notes.append(f"dérive version app ({app['version']}) vs site ({upd['latest_version']})")
    if rm["package_declared"] and not ep["roadmap_json"]:
        notes.append("endpoint /roadmap.json manquant")
    elif ep["roadmap_json"] and not ep["roadmap_cors"]:
        notes.append("CORS /roadmap.json absent")
    if rm["broken_shipped_in_count"] or rm["broken_related_roadmap_count"]:
        total_broken = rm["broken_shipped_in_count"] + rm["broken_related_roadmap_count"]
        notes.append(f"{total_broken} lien(s) cassé(s)")
    if rm["shipped_unlinked_count"]:
        notes.append(f"{rm['shipped_unlinked_count']} item(s) shipped sans shippedIn")
    if upd["expired_deadlines_count"]:
        notes.append(f"{upd['expired_deadlines_count']} échéance(s) actionRequired expirée(s)")
    if not ep["updates_cors"]:
        notes.append("CORS /updates.json absent")
    if upd["freshness"] in ("stale", "very_stale"):
        notes.append(f"nouveautés anciennes ({upd['age_days']} j)")
    elif upd["freshness"] == "empty":
        notes.append("aucune nouveauté publiée")
    if app["present"] and not app["updates_wired"]:
        notes.append("app Flutter sans What's New")
    if app["present"] and app["legacy_feedback_screen"]:
        notes.append("écran feedback maison legacy")
    if not notes:
        return "Socle vie produit sain et aligné."
    return "Priorités : " + ", ".join(notes[:4]) + "."


def _probe_json_endpoint(url: str, *, timeout: int = LIVE_TIMEOUT_SECONDS) -> dict[str, Any]:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "shipglows-product-audit/1.0", "Accept": "application/json"},
        method="GET",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            status = int(getattr(resp, "status", resp.getcode()))
            acao = resp.headers.get("Access-Control-Allow-Origin")
            body = resp.read(1024 * 1024)
            count: int | None = None
            try:
                parsed = json.loads(body.decode("utf-8", errors="replace"))
                if isinstance(parsed, list):
                    count = len(parsed)
                elif isinstance(parsed, dict) and isinstance(parsed.get("items"), list):
                    count = len(parsed["items"])
                elif isinstance(parsed, dict) and isinstance(parsed.get("entries"), list):
                    count = len(parsed["entries"])
            except (json.JSONDecodeError, UnicodeError):
                count = None
            return {
                "url": url,
                "reachable": True,
                "status": status,
                "cors_origin": acao,
                "item_count": count,
            }
    except urllib.error.HTTPError as exc:
        acao = exc.headers.get("Access-Control-Allow-Origin") if exc.headers else None
        return {
            "url": url,
            "reachable": True,
            "status": int(exc.code),
            "cors_origin": acao,
            "error": f"HTTP {exc.code}",
        }
    except Exception as exc:
        return {
            "url": url,
            "reachable": False,
            "status": None,
            "cors_origin": None,
            "error": f"{type(exc).__name__}: {exc}",
        }


def fetch_github_releases(*, repo: str = RELEASES_REPO, limit: int = 50) -> dict[str, Any]:
    gh = shutil.which("gh")
    if not gh:
        return {"available": False, "repo": repo, "releases": [], "error": "gh CLI unavailable"}
    try:
        result = subprocess.run(
            [gh, "release", "list", "--repo", repo, "--limit", str(limit), "--json", "tagName,publishedAt"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=10,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {"available": False, "repo": repo, "releases": [], "error": type(exc).__name__}
    if result.returncode != 0:
        return {"available": False, "repo": repo, "releases": [], "error": f"gh exited {result.returncode}"}
    try:
        parsed = json.loads(result.stdout or "[]")
    except json.JSONDecodeError:
        return {"available": False, "repo": repo, "releases": [], "error": "invalid JSON from gh"}
    if not isinstance(parsed, list):
        return {"available": False, "repo": repo, "releases": [], "error": "unexpected gh payload"}
    return {"available": True, "repo": repo, "releases": parsed}


def _match_product_releases(releases_info: dict[str, Any], products: tuple[str, ...]) -> list[dict[str, Any]]:
    if not releases_info.get("available"):
        return []
    matched: list[dict[str, Any]] = []
    keys = [p.lower() for p in products]
    for rel in releases_info.get("releases", []):
        if not isinstance(rel, dict):
            continue
        tag = str(rel.get("tagName") or "")
        tag_lower = tag.lower()
        if any(key in tag_lower for key in keys):
            matched.append({"tagName": tag, "publishedAt": rel.get("publishedAt")})
    return matched


def _probe_live_site(site_url: str | None, products: tuple[str, ...], releases_info: dict[str, Any] | None) -> dict[str, Any]:
    if not site_url:
        return {
            "site_url": None,
            "updates_json": None,
            "roadmap_json": None,
            "releases": _match_product_releases(releases_info, products) if releases_info else [],
        }
    return {
        "site_url": site_url,
        "updates_json": _probe_json_endpoint(f"{site_url}/updates.json"),
        "roadmap_json": _probe_json_endpoint(f"{site_url}/roadmap.json"),
        "releases": _match_product_releases(releases_info, products) if releases_info else [],
    }


def audit_site(
    path: str | Path,
    *,
    stale_days: int = 45,
    very_stale_days: int = 90,
    live: bool = False,
    now: datetime | None = None,
    releases_info: dict[str, Any] | None = None,
) -> dict[str, Any]:
    ref_now = now or _now_utc()
    target = _resolve_repo_target(path)
    pkg_deps = _package_deps(target.site_root / "package.json")
    has_roadmap_package = "@shipglows/astro-roadmap" in pkg_deps
    has_feedback_convex = _has_feedback_convex(target.repo_root, target.site_root)

    upd_entries, upd_locales, upd_files = _scan_collection_entries(target.site_root / "src" / "content" / "updates")
    rm_entries, rm_locales, rm_files = _scan_collection_entries(target.site_root / "src" / "content" / "roadmap")
    updates, all_update_ids, related_by_update = _audit_updates(
        upd_entries, upd_locales, now=ref_now, stale_days=stale_days, very_stale_days=very_stale_days
    )
    updates["file_count"] = upd_files
    roadmap = _audit_roadmap(
        rm_entries, rm_locales, all_update_ids, related_by_update, has_roadmap_package=has_roadmap_package
    )
    roadmap["file_count"] = rm_files

    code_scan = _scan_site_code(target.site_root)
    updates_cors = _has_vercel_cors(target.site_root, "/updates.json")
    roadmap_cors = _has_vercel_cors(target.site_root, "/roadmap.json")

    app_info = _scan_flutter_app(target.repo_root)
    if not app_info["present"]:
        version_parity = "no_app"
    elif updates["published_count"] == 0:
        version_parity = "no_published_updates"
    elif not updates["latest_version"]:
        version_parity = "unversioned_site"
    elif _versions_match(updates["latest_version"], app_info["version"]):
        version_parity = "aligned"
    else:
        version_parity = "drift"
    app_info["version_parity"] = version_parity

    site_url = _detect_astro_site_url(target.site_root)
    report: dict[str, Any] = {
        "schema": AUDIT_SCHEMA,
        "audited_at": ref_now.isoformat().replace("+00:00", "Z"),
        "name": target.repo_root.name,
        "repo_root": str(target.repo_root),
        "site_root": str(target.site_root),
        "site_url": site_url,
        "products": list(target.products),
        "endpoints": {
            "updates_json": code_scan["has_updates_json"],
            "updates_feed": code_scan["has_updates_feed"],
            "updates_cors": updates_cors,
            "roadmap_json": code_scan["has_roadmap_json"],
            "roadmap_cors": roadmap_cors,
            "votes_wired": code_scan["shared"]["votes_wired"],
            "feedback_convex": has_feedback_convex,
        },
        "shared_helpers": code_scan["shared"],
        "wiring_loc": code_scan["wiring_loc"],
        "updates": updates,
        "roadmap": roadmap,
        "app_parity": app_info,
        "adoption": {
            "updates_json_endpoint": code_scan["has_updates_json"],
            "updates_feed_endpoint": code_scan["has_updates_feed"],
            "updates_cors": updates_cors,
            "roadmap_package": has_roadmap_package,
            "roadmap_json_endpoint": code_scan["has_roadmap_json"],
            "roadmap_cors": roadmap_cors,
            "roadmap_votes_backend": has_feedback_convex,
            "app_updates_wired": app_info["updates_wired"],
            "app_feedback_wired": app_info["feedback_wired"],
            "app_roadmap_votes_wired": app_info["roadmap_votes_wired"],
            "app_updater_wired": app_info["updater_wired"],
            "app_lifecycle_facade": app_info["lifecycle_facade"],
        },
    }
    report["total_issues"] = (
        updates["expired_deadlines_count"]
        + updates["missing_translations_count"]
        + roadmap["shipped_unlinked_count"]
        + roadmap["broken_shipped_in_count"]
        + roadmap["broken_related_roadmap_count"]
        + roadmap["one_way_links_count"]
        + roadmap["missing_translations_count"]
        + (0 if code_scan["has_updates_json"] else 1)
        + (0 if updates_cors else 1)
        + (1 if has_roadmap_package and not code_scan["has_roadmap_json"] else 0)
        + (1 if code_scan["has_roadmap_json"] and not roadmap_cors else 0)
        + (1 if version_parity == "drift" else 0)
    )
    report["health_score"] = _compute_health_score(report)
    report["insight"] = _build_insight(report)
    if live:
        info = releases_info if releases_info is not None else fetch_github_releases()
        report["live"] = _probe_live_site(site_url, target.products, info)
    return report


def _discover_portfolio_targets(
    paths: list[str],
    *,
    workspace: str | Path,
    max_sites: int,
) -> tuple[list[Path], list[dict[str, str]], bool]:
    if not 1 <= max_sites <= MAX_PORTFOLIO_SITES_CAP:
        raise ProductAuditError(
            "INVALID_PARAM",
            f"--max-sites must be between 1 and {MAX_PORTFOLIO_SITES_CAP}.",
            exit_code=2,
        )
    if paths:
        targets = [Path(p).expanduser().resolve() for p in paths]
        return targets[:max_sites], [], len(targets) > max_sites

    ws = Path(workspace).expanduser().resolve()
    if not ws.is_dir():
        raise ProductAuditError("NOT_FOUND", f"Workspace directory does not exist: {ws}", exit_code=1)

    discovered: list[Path] = []
    non_product_astro: list[dict[str, str]] = []
    for child in sorted(ws.iterdir()):
        if not child.is_dir() or child.is_symlink() or child.name.startswith("."):
            continue
        if child.name in SKIP_DIRS or child.name.endswith("-engine"):
            continue
        if (child / MANIFEST_FILE).is_file():
            discovered.append(child)
        elif _is_astro_site_dir(child / "site"):
            non_product_astro.append({"name": child.name, "site_root": str((child / "site").resolve())})
        elif _is_astro_site_dir(child):
            non_product_astro.append({"name": child.name, "site_root": str(child.resolve())})

    truncated = len(discovered) > max_sites
    return discovered[:max_sites], non_product_astro, truncated


def _compute_adoption_matrix(sites: list[dict[str, Any]]) -> list[dict[str, Any]]:
    matrix: list[dict[str, Any]] = []
    for key, label, target_label in ADOPTION_BRICKS:
        applicable = sites
        if key.startswith("app_"):
            applicable = [s for s in sites if s.get("app_parity", {}).get("present")]
        elif key in ("roadmap_json_endpoint", "roadmap_cors", "roadmap_votes_backend"):
            applicable = [s for s in sites if s.get("roadmap", {}).get("package_declared")]
        adopted = sum(1 for s in applicable if s.get("adoption", {}).get(key))
        matrix.append(
            {
                "key": key,
                "label": label,
                "target_label": target_label,
                "adopted_count": adopted,
                "total_sites": len(applicable),
            }
        )
    return matrix


def _sort_worst_first(sites: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return sorted(sites, key=lambda s: (int(s["health_score"]), -int(s["total_issues"]), str(s["name"])))


def _build_portfolio_payload(
    *,
    sites: list[dict[str, Any]],
    non_product_astro: list[dict[str, str]],
    errors: list[dict[str, str]],
    workspace: str | None,
    truncated: bool,
    audited_at: str,
    releases_info: dict[str, Any] | None = None,
) -> dict[str, Any]:
    ordered = _sort_worst_first(sites)
    scores = [int(s["health_score"]) for s in ordered]
    avg_score = round(sum(scores) / len(scores), 1) if scores else None
    payload: dict[str, Any] = {
        "schema": PORTFOLIO_SCHEMA,
        "audited_at": audited_at,
        "workspace": workspace,
        "truncated": truncated,
        "summary": {
            "total_products": len(ordered),
            "average_health_score": avg_score,
            "total_published_updates": sum(s["updates"]["published_count"] for s in ordered),
            "total_draft_updates": sum(s["updates"]["draft_count"] for s in ordered),
            "total_roadmap_items": sum(s["roadmap"]["total_items"] for s in ordered),
            "total_hidden_roadmap": sum(s["roadmap"]["by_visibility"].get("hidden", 0) for s in ordered),
            "total_shipped_unlinked": sum(s["roadmap"]["shipped_unlinked_count"] for s in ordered),
            "total_broken_links": sum(
                s["roadmap"]["broken_shipped_in_count"] + s["roadmap"]["broken_related_roadmap_count"]
                for s in ordered
            ),
            "total_wiring_loc": sum(s["wiring_loc"] for s in ordered),
            "version_drift_count": sum(1 for s in ordered if s["app_parity"]["version_parity"] == "drift"),
            "roadmap_cors_missing_count": sum(
                1 for s in ordered if s["endpoints"]["roadmap_json"] and not s["endpoints"]["roadmap_cors"]
            ),
        },
        "sites": ordered,
        "adoption_matrix": _compute_adoption_matrix(ordered),
        "non_product_astro_sites": non_product_astro,
        "errors": errors,
    }
    if releases_info is not None:
        payload["releases_source"] = {
            "repo": releases_info.get("repo"),
            "available": bool(releases_info.get("available")),
            "release_count": len(releases_info.get("releases", [])),
            **({"error": releases_info["error"]} if releases_info.get("error") else {}),
        }
    return payload


def resolve_product_audit_snapshot_path() -> Path:
    override = os.environ.get(HISTORY_ENV, "").strip()
    if override:
        return Path(override).expanduser()
    if os.name == "nt":
        local_app_data = os.environ.get("LOCALAPPDATA", "").strip()
        base = Path(local_app_data) if local_app_data else Path.home() / "AppData" / "Local"
        return base / "ShipGlows" / "AuditHistory" / HISTORY_FILENAME
    xdg = os.environ.get("XDG_DATA_HOME", "").strip()
    base = Path(xdg) if xdg else Path.home() / ".local" / "share"
    return base / "shipglows" / "audit-history" / HISTORY_FILENAME


def _load_existing_snapshot(path: Path) -> dict[str, Any] | None:
    data = _read_json_safe(path)
    if isinstance(data, dict) and data.get("schema") == PORTFOLIO_SCHEMA and isinstance(data.get("sites"), list):
        return data
    return None


def save_portfolio_snapshot(snapshot: dict[str, Any], snapshot_path: Path | None = None) -> Path | None:
    target = snapshot_path if snapshot_path is not None else resolve_product_audit_snapshot_path()
    try:
        _atomic_write_json(target, snapshot)
        return target
    except (OSError, ValueError, TypeError) as exc:
        print(f"warning: failed to persist product audit snapshot '{target}': {exc}", file=sys.stderr)
        return None


def upsert_site_snapshot(site_report: dict[str, Any], snapshot_path: Path | None = None) -> Path | None:
    target = snapshot_path if snapshot_path is not None else resolve_product_audit_snapshot_path()
    existing = _load_existing_snapshot(target)
    site_name = site_report.get("name")
    existing_sites = (
        [s for s in existing["sites"] if isinstance(s, dict) and s.get("name") != site_name]
        if existing is not None
        else []
    )
    non_product = (
        [u for u in existing.get("non_product_astro_sites", []) if isinstance(u, dict)]
        if existing is not None
        else []
    )
    errors = (
        [e for e in existing.get("errors", []) if isinstance(e, dict) and e.get("name") != site_name]
        if existing is not None
        else []
    )
    snapshot = _build_portfolio_payload(
        sites=[*existing_sites, site_report],
        non_product_astro=non_product,
        errors=errors,
        workspace=existing.get("workspace") if existing is not None else None,
        truncated=bool(existing.get("truncated", False)) if existing is not None else False,
        audited_at=str(site_report["audited_at"]),
    )
    return save_portfolio_snapshot(snapshot, target)


def audit_portfolio(
    paths: list[str],
    *,
    workspace: str | Path = ".",
    max_sites: int = MAX_PORTFOLIO_SITES_CAP,
    stale_days: int = 45,
    very_stale_days: int = 90,
    live: bool = False,
    now: datetime | None = None,
) -> dict[str, Any]:
    ref_now = now or _now_utc()
    targets, non_product_astro, truncated = _discover_portfolio_targets(
        paths, workspace=workspace, max_sites=max_sites
    )
    releases_info = fetch_github_releases() if live else None
    sites: list[dict[str, Any]] = []
    errors: list[dict[str, str]] = []
    for target in targets:
        try:
            sites.append(
                audit_site(
                    target,
                    stale_days=stale_days,
                    very_stale_days=very_stale_days,
                    live=live,
                    now=ref_now,
                    releases_info=releases_info,
                )
            )
        except ProductAuditError as exc:
            errors.append({"name": target.name, "code": exc.code, "error": exc.message})
    return _build_portfolio_payload(
        sites=sites,
        non_product_astro=non_product_astro,
        errors=errors,
        workspace=str(Path(workspace).expanduser().resolve()) if not paths else None,
        truncated=truncated,
        audited_at=ref_now.isoformat().replace("+00:00", "Z"),
        releases_info=releases_info,
    )


def _render_site_markdown(report: dict[str, Any]) -> str:
    upd = report["updates"]
    rm = report["roadmap"]
    ep = report["endpoints"]
    app = report["app_parity"]
    lines = [
        f"# Product Lifecycle Audit — {report['name']}",
        "",
        f"- **Score**: {report['health_score']}/100 ({report['total_issues']} issue(s))",
        f"- **Insight**: {report['insight']}",
        f"- **Updates**: {upd['published_count']} published, {upd['draft_count']} draft, latest `{upd['latest_published_at'] or 'none'}` ({upd['freshness']}), version `{upd['latest_version'] or 'unset'}`, highlights {upd['highlights_count']}",
        f"- **Endpoints**: updates.json={'yes' if ep['updates_json'] else 'no'} (CORS={'yes' if ep['updates_cors'] else 'no'}), roadmap.json={'yes' if ep['roadmap_json'] else 'no'} (CORS={'yes' if ep['roadmap_cors'] else 'no'}), feedback-convex={'yes' if ep['feedback_convex'] else 'no'}",
        f"- **Roadmap**: {rm['total_items']} items ({rm['by_visibility']['public']} public, {rm['by_visibility']['hidden']} hidden), shipped unlinked {rm['shipped_unlinked_count']}, broken links {rm['broken_shipped_in_count'] + rm['broken_related_roadmap_count']}",
        f"- **Flutter app**: present={'yes' if app['present'] else 'no'}, version `{app['version'] or 'n/a'}`, parity `{app['version_parity']}`, updates={'yes' if app['updates_wired'] else 'no'}, feedback={'yes' if app['feedback_wired'] else 'no'}, votes={'yes' if app['roadmap_votes_wired'] else 'no'}",
        f"- **Wiring LOC**: {report['wiring_loc']}",
    ]
    if report.get("live"):
        lv = report["live"]
        lines.extend(["", "## Live Probe", ""])
        for key in ("updates_json", "roadmap_json"):
            probe = lv.get(key)
            if isinstance(probe, dict):
                status = probe.get("status") if probe.get("reachable") else f"unreachable ({probe.get('error')})"
                lines.append(f"- `{probe['url']}`: {status}, CORS=`{probe.get('cors_origin')}`")
        if lv.get("releases"):
            lines.append("- Releases: " + ", ".join(r["tagName"] for r in lv["releases"]))
    return "\n".join(lines)


def _render_portfolio_markdown(report: dict[str, Any]) -> str:
    summary = report["summary"]
    lines = [
        "# Product Lifecycle Portfolio Audit",
        "",
        f"- **Products**: {summary['total_products']} | **Avg score**: {summary['average_health_score']}",
        f"- **Updates**: {summary['total_published_updates']} published, {summary['total_draft_updates']} draft",
        f"- **Roadmap**: {summary['total_roadmap_items']} items ({summary['total_hidden_roadmap']} hidden), {summary['total_shipped_unlinked']} shipped unlinked, {summary['total_broken_links']} broken links",
        f"- **Parity**: {summary['version_drift_count']} version drift, {summary['roadmap_cors_missing_count']} missing `/roadmap.json` CORS, {summary['total_wiring_loc']} duplicated wiring LOC",
        "",
        "| Product | Score | Updates (P/D) | Age | Roadmap (Pub/Hid) | Shipped Unlinked | CORS (U/R) | App Parity | LOC |",
        "| --- | ---: | ---: | ---: | ---: | ---: | :---: | --- | ---: |",
    ]
    for s in report["sites"]:
        upd = s["updates"]
        rm = s["roadmap"]
        ep = s["endpoints"]
        app = s["app_parity"]
        age = f"{upd['age_days']}d" if upd["age_days"] is not None else "—"
        cors_pair = f"{'Y' if ep['updates_cors'] else 'N'}/{'Y' if ep['roadmap_cors'] else ('N' if ep['roadmap_json'] else '—')}"
        lines.append(
            f"| {s['name']} | {s['health_score']} | {upd['published_count']}/{upd['draft_count']} | {age} | "
            f"{rm['by_visibility']['public']}/{rm['by_visibility']['hidden']} | {rm['shipped_unlinked_count']} | "
            f"{cors_pair} | {app['version_parity']} | {s['wiring_loc']} |"
        )
    if report.get("adoption_matrix"):
        lines.extend(
            [
                "",
                "## Shared Bricks Adoption",
                "",
                "| Brick | Target | Adopted | Applicable |",
                "| --- | --- | ---: | ---: |",
            ]
        )
        for brick in report["adoption_matrix"]:
            lines.append(
                f"| {brick['label']} | `{brick['target_label']}` | {brick['adopted_count']} | {brick['total_sites']} |"
            )
    if report.get("non_product_astro_sites"):
        lines.extend(["", "## Astro Sites Without `.shipglows.product-updates.json`", ""])
        for item in report["non_product_astro_sites"]:
            lines.append(f"- `{item['name']}` (`{item['site_root']}`)")
    if report.get("releases_source"):
        rs = report["releases_source"]
        lines.extend(["", f"- **Releases source (`{rs['repo']}`)**: available={rs['available']}, count={rs['release_count']}"])
    if report.get("errors"):
        lines.extend(["", "## Errors", ""])
        for item in report["errors"]:
            lines.append(f"- `{item['name']}` [{item['code']}]: {item['error']}")
    return "\n".join(lines)


def _add_shared_flags(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--format", choices=("json", "markdown"), default="json", help="Output format (default: json).")
    parser.add_argument("--stale-days", type=int, default=45, help="Staleness threshold in days (default: 45).")
    parser.add_argument("--very-stale-days", type=int, default=90, help="Very-stale threshold in days (default: 90).")
    parser.add_argument("--live", action="store_true", help="Probe deployed /updates.json, /roadmap.json, and gh releases read-only.")
    parser.add_argument("--no-save", action="store_true", help="Do not persist the audit result into the local portfolio snapshot.")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="shipglows-product-audit",
        description="Deterministic read-only ShipGlows product lifecycle audit CLI (100% Python stdlib).",
    )
    sub = parser.add_subparsers(dest="subcommand", required=True)

    p_site = sub.add_parser("site", help="Audit one product repo or site/ directory with .shipglows.product-updates.json.")
    p_site.add_argument("path", help="Target repository root or site/ directory.")
    _add_shared_flags(p_site)

    p_portfolio = sub.add_parser("portfolio", help="Audit up to 30 product repos and rank worst-first.")
    p_portfolio.add_argument("paths", nargs="*", help="Optional explicit repo/site paths.")
    p_portfolio.add_argument("--workspace", default=".", help="Workspace directory for auto-discovery when no paths are given.")
    p_portfolio.add_argument("--max-sites", type=int, default=MAX_PORTFOLIO_SITES_CAP, help=f"Maximum sites to audit (1..{MAX_PORTFOLIO_SITES_CAP}).")
    _add_shared_flags(p_portfolio)

    return parser


def _validate_thresholds(args: argparse.Namespace) -> None:
    if args.stale_days < 1:
        raise ProductAuditError("INVALID_PARAM", "--stale-days must be >= 1.", exit_code=2)
    if args.very_stale_days < 1:
        raise ProductAuditError("INVALID_PARAM", "--very-stale-days must be >= 1.", exit_code=2)


def _product_error_classifier(exit_code: int, message: str, stdout_data: Any, native_code: str | None) -> dict[str, Any]:
    allowed = {"INVALID_PARAM", "NOT_FOUND", "CONTRACT_ERROR", "CONFIG_INVALID", "LOCAL_IO_ERROR", "INTERNAL_ERROR"}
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
    return "web.product_audit_portfolio" if _extract_subcommand(argv) == "portfolio" else "web.product_audit_site"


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
                live=args.live,
                now=now,
            )
            if not args.no_save:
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
                live=args.live,
                now=now,
            )
            if not args.no_save:
                save_portfolio_snapshot(result)
            rendered = (
                _render_portfolio_markdown(result)
                if args.format == "markdown"
                else json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False)
            )
    except ProductAuditError as exc:
        err_payload: dict[str, Any] = {"code": exc.code, "error": exc.message}
        if exc.details:
            err_payload["details"] = exc.details
        print(json.dumps(err_payload, ensure_ascii=False), file=sys.stderr)
        return exc.exit_code

    print(rendered)
    return 0


def main(argv: list[str] | None = None, *, now: datetime | None = None) -> int:
    bridge = load_contract_bridge()
    if bridge is not None:
        raw_argv = list(sys.argv[1:] if argv is None else argv)
        wrapped = bridge(
            "web.product_audit_site",
            lambda clean: _legacy_main(clean, now=now),
            raw_argv,
            command_resolver=_resolve_command_id,
            error_classifier=_product_error_classifier,
        )
        if wrapped is not None:
            return wrapped
    return _legacy_main(argv, now=now)


if __name__ == "__main__":
    raise SystemExit(main())
