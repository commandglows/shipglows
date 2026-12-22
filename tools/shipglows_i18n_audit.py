#!/usr/bin/env python3
"""Deterministic, read-only i18n & locale parity audit CLI (100% Python stdlib).

Audits one Astro site (`site <path>`) or a portfolio of repos (`portfolio [paths...] --workspace <dir>`)
for @shipglows/astro-i18n adoption, FR/EN route & article parity, hreflang / x-default tags,
unprefixed default-locale URL convention, and i18n 301 redirects.
Zero external dependencies and zero network access.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import sys
import tempfile
from typing import Any

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from shipglows_astro_site_meta import (  # noqa: E402
    ASTRO_CONFIG_NAMES,
    iter_vercel_configs,
    strip_js_comments,
)
from shipglows_content_audit import split_frontmatter  # noqa: E402
from shipglows_http import load_contract_bridge  # noqa: E402

AUDIT_SCHEMA = "shipglows-i18n-audit/v1"
PORTFOLIO_SCHEMA = "shipglows-i18n-portfolio-audit/v1"
I18N_AUDIT_HISTORY_ENV = "SHIPGLOWS_I18N_AUDIT_HISTORY_PATH"
I18N_AUDIT_HISTORY_FILENAME = "i18n-audit.v1.json"
MAX_PORTFOLIO_SITES_CAP = 30
SAMPLE_LIMIT = 20

SKIP_DIRS = frozenset({"node_modules", ".astro", "dist", ".git", ".vercel", "public", "content", "a-ranger"})
CODE_EXTS = frozenset({".astro", ".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".html", ".vue"})
ARTICLE_EXTS = frozenset({".md", ".mdx"})
PAGE_EXTS = frozenset({".astro", ".md", ".mdx"})
KNOWN_LOCALE_CODES = frozenset({"fr", "en", "es", "de", "it", "pt", "nl"})
STATIC_UTILITY_SEGMENTS = frozenset(
    {
        "404",
        "api",
        "admin",
        "dashboard",
        "account",
        "account-deletion",
        "suppression-du-compte",
        "sign-in",
        "sign-up",
        "signin",
        "signup",
        "connexion",
        "sso-callback",
        "purchase",
        "achat",
        "embed",
        "updates",
        "nouveautes",
        "roadmap",
        "feuille-de-route",
        "blog",
        "skills",
        "v1",
        "design",
        "__design",
        "auth",
    }
)

ADOPTION_BRICKS: tuple[tuple[str, str, str], ...] = (
    ("shared_package", "Paquet partagé", "@shipglows/astro-i18n"),
    ("shared_config", "Config déclarative", "defineI18nConfig()"),
    ("language_selector", "Sélecteur de langue", "<LanguageSelector />"),
    ("hreflang_alternates", "Balises hreflang + x-default", "alternates() / <SeoHead />"),
    ("sitemap_links", "Sitemap multilingue", "sitemapLinks()"),
    ("unprefixed_default", "Langue par défaut sans préfixe", "prefixDefaultLocale: false"),
    ("i18n_redirects", "Redirections 301 i18n", "astroRedirects() / localeRedirect()"),
    ("content_parity", "Parité FR/EN routes & articles", "0 traduction manquante"),
)

HTML_COMMENT_RE = re.compile(r"<!--[\s\S]*?-->")
TEST_PATH_RE = re.compile(r"(?:^|/)(?:tests|__tests__)/|\.(?:test|spec)\.[a-z0-9]+$|(?:^|/)test_[^/]+$", re.I)

SHARED_PKG_IMPORT_RE = re.compile(r"""["']@shipglows/astro-i18n(?:/[^"']*)?["']""")
DEFINE_I18N_RE = re.compile(r"\bdefineI18nConfig\b")
SHARED_LANG_SEL_RE = re.compile(r"""@shipglows/astro-i18n/LanguageSelector\.astro""")
CUSTOM_LANG_SEL_RE = re.compile(r"""\b(?:LanguageSelector|LocaleSwitcher|LangSwitcher)\b""")
ALTERNATES_CALL_RE = re.compile(r"""\balternates\s*\(""")
SITEMAP_LINKS_RE = re.compile(r"""\bsitemapLinks\s*\(""")
ASTRO_REDIRECTS_RE = re.compile(r"""\bastroRedirects\s*\(""")
LOCALE_REDIRECT_RE = re.compile(r"""\blocaleRedirect\s*\(""")
REWRITE_PATH_RE = re.compile(r"""\brewritePath\s*\(""")
HREFLANG_RE = re.compile(r"""\bhreflang\b""", re.I)
X_DEFAULT_RE = re.compile(r"""["']x-default["']|hreflang\s*=\s*["']x-default["']""", re.I)
HTML_LANG_RE = re.compile(r"""<html\b[^>]*\blang\s*=""", re.I)
LANG_QUERY_RE = re.compile(r"""searchParams\.get\s*\(\s*["']lang["']\s*\)""")
ASTRO_I18N_BLOCK_RE = re.compile(r"""\bi18n\s*:\s*\{""")
PREFIX_DEFAULT_TRUE_RE = re.compile(r"""\bprefixDefaultLocale\s*:\s*true\b""")
ASTRO_OUTPUT_SSR_RE = re.compile(r"""\boutput\s*:\s*["'](?:server|hybrid)["']""")
SITEMAP_I18N_RE = re.compile(r"""\bsitemap\s*\(\s*\{[\s\S]{0,600}?\bi18n\s*:\s*\{""")
CUSTOM_SITEMAP_HREFLANG_RE = re.compile(r"""xhtml:link[\s\S]{0,160}?hreflang""", re.I)
DEFAULT_LOCALE_ASSIGN_RE = re.compile(r"""\bdefaultLocale\b(?:\s*:\s*[^=]+)?\s*[:=]\s*["']([a-z]{2})["']""")
LOCALES_ARRAY_RE = re.compile(r"""\blocales\b(?:\s*:\s*[^=]+)?\s*[:=]\s*\[([^\]]+)\]""")
LOCALES_OBJ_RE = re.compile(r"""\blocales\s*:\s*\{""")
PUBLISHED_ARRAY_RE = re.compile(r"""\bpublished\s*:\s*\[([^\]]*)\]""")
ROUTES_ARRAY_RE = re.compile(r"""\broutes\s*:\s*\[""")
LOCALE_CODE_LITERAL_RE = re.compile(r"""["']([a-z]{2})["']""")
ROUTE_KV_RE = re.compile(r"""(?:^|[,{\s])([a-z]{2})\s*:\s*["']([^"']+)["']""")
LEGACY_BLOCK_RE = re.compile(r"""\blegacy\s*:\s*\{""")
LEGACY_KV_RE = re.compile(r"""([a-z]{2})\s*:\s*\[([^\]]*)\]""")
CUSTOM_I18N_PATH_RE = re.compile(r"""(?:^|/)src/(?:lib/i18n|config/i18n|i18n)(?:/|\.[a-z]+$)""", re.I)
OBJ_KEY_RE = re.compile(r"""(?:^|[,{\s])["']?([a-z]{2})["']?\s*:""")
MIDDLEWARE_RE = re.compile(r"""^src/middleware(?:/index)?\.(?:ts|js|mjs|mts)$""", re.I)
REDIRECT_OBJ_RE = re.compile(r"""\bredirects\s*:\s*\{""")
PREFIXED_REDIRECT_KEY_RE = re.compile(r"""["']/(fr|en|es|de|it|pt|nl)(?:/|["'])""")


class I18nAuditError(RuntimeError):
    """Structured CLI error mapped to ShipGlows contract error codes."""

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


def _strip_comments(text: str, *, is_js_like: bool = True) -> str:
    cleaned = HTML_COMMENT_RE.sub("", text)
    if is_js_like:
        cleaned = strip_js_comments(cleaned)
    return cleaned


def _is_test_path(rel_posix: str) -> bool:
    return bool(TEST_PATH_RE.search(rel_posix))


def _read_json_safe(path: Path) -> Any:
    if not path.is_file() or path.is_symlink():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8-sig", errors="replace"))
    except (OSError, json.JSONDecodeError):
        return None


def _is_astro_site_dir(path: Path) -> bool:
    data = _read_json_safe(path / "package.json")
    if not isinstance(data, dict):
        return False
    deps = {
        **(data.get("dependencies") if isinstance(data.get("dependencies"), dict) else {}),
        **(data.get("devDependencies") if isinstance(data.get("devDependencies"), dict) else {}),
    }
    return "astro" in deps


def _resolve_site_root(target: str | Path) -> Path:
    candidate = Path(target).expanduser().resolve()
    if not candidate.exists():
        raise I18nAuditError("NOT_FOUND", f"Path not found: {candidate}", exit_code=1)
    if candidate.is_file():
        candidate = candidate.parent
    if _is_astro_site_dir(candidate):
        return candidate
    if _is_astro_site_dir(candidate / "site"):
        return candidate / "site"
    raise I18nAuditError(
        "CONFIG_INVALID",
        f"No Astro site package.json found at '{candidate}' or '{candidate / 'site'}'.",
        exit_code=1,
    )


def _site_display_name(site_root: Path) -> str:
    if site_root.name.lower() == "site" and site_root.parent != site_root:
        return site_root.parent.name
    return site_root.name


def _find_balanced_span(text: str, open_idx: int, open_ch: str, close_ch: str) -> int:
    """Return index of matching closing delimiter, respecting string literals."""
    depth = 0
    i = open_idx
    n = len(text)
    while i < n:
        ch = text[i]
        if ch in ("'", '"', "`"):
            quote = ch
            i += 1
            while i < n:
                c = text[i]
                if c == "\\" and i + 1 < n:
                    i += 2
                    continue
                if c == quote:
                    i += 1
                    break
                i += 1
            continue
        if ch == open_ch:
            depth += 1
        elif ch == close_ch:
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return -1


def _extract_top_level_objects(array_body: str) -> list[str]:
    objects: list[str] = []
    i = 0
    n = len(array_body)
    while i < n:
        ch = array_body[i]
        if ch in ("'", '"', "`"):
            quote = ch
            i += 1
            while i < n:
                c = array_body[i]
                if c == "\\" and i + 1 < n:
                    i += 2
                    continue
                if c == quote:
                    i += 1
                    break
                i += 1
            continue
        if ch == "{":
            end = _find_balanced_span(array_body, i, "{", "}")
            if end < 0:
                break
            objects.append(array_body[i + 1 : end])
            i = end + 1
            continue
        i += 1
    return objects


def _extract_define_i18n_object(text: str) -> str | None:
    """Find the object body passed to `defineI18nConfig(...)` (supporting generic `<...>`)."""
    clean = strip_js_comments(text)
    for m in DEFINE_I18N_RE.finditer(clean):
        i = m.end()
        n = len(clean)
        while i < n and clean[i].isspace():
            i += 1
        if i < n and clean[i] == "<":
            end_generic = _find_balanced_span(clean, i, "<", ">")
            if end_generic < 0:
                continue
            i = end_generic + 1
            while i < n and clean[i].isspace():
                i += 1
        if i >= n or clean[i] != "(":
            continue
        i += 1
        while i < n and clean[i].isspace():
            i += 1
        if i >= n or clean[i] != "{":
            continue
        end_obj = _find_balanced_span(clean, i, "{", "}")
        if end_obj < 0:
            continue
        return clean[i + 1 : end_obj]
    return None


def _extract_top_level_object_keys(obj_body: str) -> list[str]:
    """Extract top-level property names of an object literal body."""
    keys: list[str] = []
    i = 0
    n = len(obj_body)
    depth = 0
    expect_key = True
    while i < n:
        ch = obj_body[i]
        if ch in ("'", '"', "`"):
            quote = ch
            start = i + 1
            i += 1
            while i < n:
                c = obj_body[i]
                if c == "\\" and i + 1 < n:
                    i += 2
                    continue
                if c == quote:
                    break
                i += 1
            token = obj_body[start:i]
            i += 1
            if depth == 0 and expect_key:
                j = i
                while j < n and obj_body[j].isspace():
                    j += 1
                if j < n and obj_body[j] == ":":
                    keys.append(token)
                    expect_key = False
                    i = j + 1
                    continue
            continue
        if ch in ("{", "[", "("):
            depth += 1
            i += 1
            continue
        if ch in ("}", "]", ")"):
            depth = max(0, depth - 1)
            i += 1
            continue
        if ch == "," and depth == 0:
            expect_key = True
            i += 1
            continue
        if depth == 0 and expect_key and (ch.isalpha() or ch == "_"):
            start = i
            while i < n and (obj_body[i].isalnum() or obj_body[i] in "_$"):
                i += 1
            token = obj_body[start:i]
            j = i
            while j < n and obj_body[j].isspace():
                j += 1
            if j < n and obj_body[j] == ":":
                keys.append(token)
                expect_key = False
                i = j + 1
                continue
            continue
        i += 1
    return keys


def _dedupe_ordered(items: list[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for item in items:
        if item and item not in seen:
            seen.add(item)
            out.append(item)
    return out


def _parse_define_i18n_config(raw_text: str) -> dict[str, Any] | None:
    obj_body = _extract_define_i18n_object(raw_text)
    if obj_body is None:
        return None

    locales: list[str] = []
    m_loc = LOCALES_OBJ_RE.search(obj_body)
    if m_loc:
        open_idx = obj_body.find("{", m_loc.start())
        end_idx = _find_balanced_span(obj_body, open_idx, "{", "}")
        if end_idx > open_idx:
            locales = [
                k for k in _extract_top_level_object_keys(obj_body[open_idx + 1 : end_idx])
                if re.fullmatch(r"[a-z]{2}", k)
            ]

    default_locale: str | None = None
    m_def = re.search(r"""\bdefaultLocale\s*:\s*["']([a-z]{2})["']""", obj_body)
    if m_def:
        default_locale = m_def.group(1)

    published: list[str] | None = None
    m_pub = PUBLISHED_ARRAY_RE.search(obj_body)
    if m_pub:
        published = _dedupe_ordered(
            [c for c in LOCALE_CODE_LITERAL_RE.findall(m_pub.group(1)) if not locales or c in locales]
        )

    routes: list[dict[str, Any]] = []
    m_routes = ROUTES_ARRAY_RE.search(obj_body)
    if m_routes:
        open_idx = obj_body.find("[", m_routes.start())
        end_idx = _find_balanced_span(obj_body, open_idx, "[", "]")
        if end_idx > open_idx:
            for entry_body in _extract_top_level_objects(obj_body[open_idx + 1 : end_idx]):
                legacy_paths: dict[str, list[str]] = {}
                stripped_entry = entry_body
                m_leg = LEGACY_BLOCK_RE.search(entry_body)
                if m_leg:
                    leg_open = entry_body.find("{", m_leg.start())
                    leg_end = _find_balanced_span(entry_body, leg_open, "{", "}")
                    if leg_end > leg_open:
                        leg_inner = entry_body[leg_open + 1 : leg_end]
                        for l_loc, l_arr in LEGACY_KV_RE.findall(leg_inner):
                            urls = re.findall(r"""["']([^"']+)["']""", l_arr)
                            if urls:
                                legacy_paths[l_loc] = urls
                        stripped_entry = entry_body[: m_leg.start()] + entry_body[leg_end + 1 :]
                mapping: dict[str, str] = {}
                for k, v in ROUTE_KV_RE.findall(stripped_entry):
                    if k in KNOWN_LOCALE_CODES and v.startswith("/"):
                        mapping[k] = v
                if mapping or legacy_paths:
                    routes.append({"paths": mapping, "legacy": legacy_paths})

    return {
        "locales": _dedupe_ordered(locales),
        "default_locale": default_locale,
        "published": published,
        "routes": routes,
    }


def _path_has_locale_prefix(path: str, locale: str) -> bool:
    norm = path.strip()
    if not norm.startswith("/"):
        return False
    return norm == f"/{locale}" or norm.startswith(f"/{locale}/")


def _parse_astro_config(site_root: Path) -> dict[str, Any]:
    info: dict[str, Any] = {
        "astro_i18n_configured": False,
        "astro_default_locale": None,
        "astro_locales": [],
        "prefix_default_locale_true": False,
        "has_ssr_output": False,
        "uses_sitemap_links": False,
        "has_sitemap_i18n": False,
        "uses_astro_redirects": False,
        "has_astro_default_prefix_redirect": False,
        "text": "",
    }
    for name in ASTRO_CONFIG_NAMES:
        cfg = site_root / name
        if not cfg.is_file() or cfg.is_symlink():
            continue
        try:
            raw = cfg.read_text(encoding="utf-8-sig", errors="replace")
        except OSError:
            continue
        clean = strip_js_comments(raw)
        info["text"] += "\n" + clean
        if ASTRO_OUTPUT_SSR_RE.search(clean):
            info["has_ssr_output"] = True
        if SITEMAP_LINKS_RE.search(clean):
            info["uses_sitemap_links"] = True
        if SITEMAP_I18N_RE.search(clean):
            info["has_sitemap_i18n"] = True
        if ASTRO_REDIRECTS_RE.search(clean):
            info["uses_astro_redirects"] = True
        if PREFIX_DEFAULT_TRUE_RE.search(clean):
            info["prefix_default_locale_true"] = True

        m_i18n = ASTRO_I18N_BLOCK_RE.search(clean)
        if m_i18n:
            info["astro_i18n_configured"] = True
            open_idx = clean.find("{", m_i18n.start())
            end_idx = _find_balanced_span(clean, open_idx, "{", "}")
            block = clean[open_idx + 1 : end_idx] if end_idx > open_idx else clean[m_i18n.end() : m_i18n.end() + 400]
            m_def = re.search(r"""\bdefaultLocale\s*:\s*["']([a-z]{2})["']""", block)
            if m_def:
                info["astro_default_locale"] = m_def.group(1)
            m_arr = LOCALES_ARRAY_RE.search(block)
            if m_arr:
                found_locs = [c for c in LOCALE_CODE_LITERAL_RE.findall(m_arr.group(1)) if c in KNOWN_LOCALE_CODES]
                info["astro_locales"] = _dedupe_ordered(found_locs)
            else:
                m_lobj = LOCALES_OBJ_RE.search(block)
                if m_lobj:
                    lo = block.find("{", m_lobj.start())
                    le = _find_balanced_span(block, lo, "{", "}")
                    if le > lo:
                        found_locs = [
                            k for k in _extract_top_level_object_keys(block[lo + 1 : le])
                            if k in KNOWN_LOCALE_CODES
                        ]
                        info["astro_locales"] = _dedupe_ordered(found_locs)
        break
    return info


def _parse_vercel_redirects(site_root: Path, known_locales: set[str], default_locale: str | None) -> dict[str, Any]:
    total = 0
    i18n_count = 0
    temporary_i18n: list[str] = []
    handles_lang_query = False
    handles_default_prefix = False

    for vf in iter_vercel_configs(site_root):
        data = _read_json_safe(vf)
        if not isinstance(data, dict):
            continue
        redirects = data.get("redirects")
        if not isinstance(redirects, list):
            continue
        for rule in redirects:
            if not isinstance(rule, dict):
                continue
            total += 1
            src = str(rule.get("source") or "")
            dst = str(rule.get("destination") or "")
            has_entries = rule.get("has")
            has_lang_param = False
            if isinstance(has_entries, list):
                for entry in has_entries:
                    if isinstance(entry, dict) and str(entry.get("type") or "").lower() == "query" and str(entry.get("key") or "") == "lang":
                        has_lang_param = True
                        handles_lang_query = True
            is_i18n_rule = has_lang_param or any(
                _path_has_locale_prefix(src, loc) or _path_has_locale_prefix(dst, loc)
                for loc in known_locales
            )
            if is_i18n_rule:
                i18n_count += 1
                permanent = rule.get("permanent")
                status_code = rule.get("statusCode")
                is_temp = permanent is False or status_code in (302, 307)
                if is_temp and len(temporary_i18n) < SAMPLE_LIMIT:
                    temporary_i18n.append(f"{src} -> {dst} ({status_code if status_code else 'temporary'})")
            if default_locale and _path_has_locale_prefix(src, default_locale) and not _path_has_locale_prefix(dst, default_locale):
                if dst.startswith("/"):
                    handles_default_prefix = True

    return {
        "vercel_redirects_count": total,
        "vercel_i18n_redirects_count": i18n_count,
        "temporary_i18n_redirects": temporary_i18n,
        "handles_lang_query": handles_lang_query,
        "handles_default_prefix": handles_default_prefix,
    }


def _scan_static_public_pages(pages_root: Path, *, exclude_locales: set[str], strip_prefix: str | None = None) -> list[str]:
    if not pages_root.is_dir():
        return []
    found: list[str] = []
    for dirpath, dirnames, filenames in os.walk(pages_root):
        cur = Path(dirpath)
        rel_dir = cur.relative_to(pages_root)
        kept: list[str] = []
        for d in sorted(dirnames):
            if d.startswith(".") or d.startswith("["):
                continue
            if not rel_dir.parts and (d in exclude_locales or d in STATIC_UTILITY_SEGMENTS):
                continue
            if d in STATIC_UTILITY_SEGMENTS:
                continue
            kept.append(d)
        dirnames[:] = kept
        for fn in sorted(filenames):
            if fn.startswith(".") or fn.startswith("["):
                continue
            p = cur / fn
            if p.suffix.lower() not in PAGE_EXTS:
                continue
            rel = p.relative_to(pages_root).as_posix()
            stem = p.stem
            if stem in STATIC_UTILITY_SEGMENTS or stem.startswith("sso-callback"):
                continue
            route = rel
            if strip_prefix:
                route = f"{strip_prefix}/{rel}"
            found.append(route)
    return found


def _scan_default_locale_prefixed_pages(pages_dir: Path, default_locale: str) -> list[str]:
    target = pages_dir / default_locale
    if not target.is_dir():
        return []
    found: list[str] = []
    for dirpath, dirnames, filenames in os.walk(target):
        dirnames[:] = sorted(d for d in dirnames if not d.startswith("."))
        for fn in sorted(filenames):
            p = Path(dirpath) / fn
            if p.suffix.lower() not in PAGE_EXTS:
                continue
            if p.name.lower() == "404.astro":
                continue
            found.append(p.relative_to(pages_dir).as_posix())
    return found


def _is_draft_flag(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() == "true"
    return False


def _audit_articles_parity(site_root: Path, published_locales: list[str], mode: str) -> dict[str, Any]:
    articles_dir = site_root / "src" / "content" / "articles"
    result: dict[str, Any] = {
        "articles_by_locale": {},
        "articles_total_groups": 0,
        "articles_paired_count": 0,
        "articles_missing_count": 0,
        "articles_missing_translations": [],
        "articles_parity_pct": None,
        "articles_draft_mismatch_count": 0,
    }
    if not articles_dir.is_dir():
        return result

    records: list[dict[str, Any]] = []
    available_dirs = sorted(
        d.name for d in articles_dir.iterdir()
        if d.is_dir() and not d.is_symlink() and d.name in KNOWN_LOCALE_CODES
    )
    target_locales = [loc for loc in published_locales if loc in available_dirs]
    if not target_locales:
        return result

    by_locale_published: dict[str, int] = {loc: 0 for loc in published_locales}
    for loc in target_locales:
        loc_dir = articles_dir / loc
        for path in sorted(loc_dir.rglob("*")):
            if not path.is_file() or path.is_symlink() or path.suffix.lower() not in ARTICLE_EXTS:
                continue
            if path.name.startswith("_"):
                continue
            try:
                raw = path.read_text(encoding="utf-8-sig", errors="replace")
                fm, _ = split_frontmatter(raw)
            except Exception:
                fm = {}
            if not isinstance(fm, dict):
                fm = {}
            tkey = str(fm.get("translationKey") or "").strip()
            akey = str(fm.get("articleKey") or "").strip()
            if fm.get("hubFor") and not tkey and not akey:
                continue
            alt_slug = str(fm.get("alternateSlug") or "").strip()
            draft = _is_draft_flag(fm.get("draft"))
            if not draft:
                by_locale_published[loc] = by_locale_published.get(loc, 0) + 1
            records.append(
                {
                    "locale": loc,
                    "stem": path.stem,
                    "key": tkey or akey or None,
                    "alt_slug": alt_slug or None,
                    "draft": draft,
                }
            )

    result["articles_by_locale"] = by_locale_published
    if mode != "multilingual":
        return result

    # Pass 1: explicit translationKey / articleKey groups.
    groups: dict[str, dict[str, dict[str, Any]]] = {}
    unkeyed: list[dict[str, Any]] = []
    for rec in records:
        if rec["key"]:
            grp = groups.setdefault(rec["key"], {})
            grp[rec["locale"]] = rec
        else:
            unkeyed.append(rec)

    # Pass 2: pair remaining records by symmetric or declared alternateSlug, else stem.
    by_loc_stem: dict[tuple[str, str], dict[str, Any]] = {
        (r["locale"], r["stem"]): r for r in unkeyed
    }
    consumed: set[tuple[str, str]] = set()
    for rec in unkeyed:
        rk = (rec["locale"], rec["stem"])
        if rk in consumed:
            continue
        alt = rec["alt_slug"]
        if alt:
            matched_peer: dict[str, Any] | None = None
            for other_loc in published_locales:
                if other_loc == rec["locale"]:
                    continue
                cand = by_loc_stem.get((other_loc, alt))
                if cand is not None and (other_loc, alt) not in consumed:
                    matched_peer = cand
                    break
            if matched_peer is not None:
                group_key = f"slug:{sorted([rec['stem'], matched_peer['stem']])[0]}"
                while group_key in groups:
                    group_key = f"{group_key}~"
                groups[group_key] = {
                    rec["locale"]: rec,
                    matched_peer["locale"]: matched_peer,
                }
                consumed.add(rk)
                consumed.add((matched_peer["locale"], matched_peer["stem"]))
                continue
        stem_key = rec["stem"]
        grp = groups.setdefault(stem_key, {})
        grp[rec["locale"]] = rec
        consumed.add(rk)

    total_groups = 0
    paired = 0
    missing_count = 0
    draft_mismatch = 0
    missing_samples: list[dict[str, Any]] = []

    for gkey in sorted(groups):
        grp = groups[gkey]
        if all(r["draft"] for r in grp.values()):
            continue
        total_groups += 1
        present_pub = sorted(loc for loc in published_locales if loc in grp and not grp[loc]["draft"])
        present_draft = sorted(loc for loc in published_locales if loc in grp and grp[loc]["draft"])
        missing_locs = sorted(loc for loc in published_locales if loc not in present_pub)
        if present_pub and present_draft:
            draft_mismatch += 1
        if not missing_locs:
            paired += 1
        else:
            missing_count += 1
            if len(missing_samples) < SAMPLE_LIMIT:
                missing_samples.append(
                    {
                        "key": gkey,
                        "present_locales": present_pub,
                        "missing_locales": missing_locs,
                    }
                )

    result["articles_total_groups"] = total_groups
    result["articles_paired_count"] = paired
    result["articles_missing_count"] = missing_count
    result["articles_missing_translations"] = missing_samples
    result["articles_parity_pct"] = int(round(100 * paired / total_groups)) if total_groups > 0 else None
    result["articles_draft_mismatch_count"] = draft_mismatch
    return result


def audit_site(target: str | Path, *, now: datetime | None = None) -> dict[str, Any]:
    """Audit one Astro site directory for @shipglows/astro-i18n adoption and parity."""
    site_root = _resolve_site_root(target)
    current_time = now.astimezone(timezone.utc) if now is not None else datetime.now(timezone.utc)
    audited_at = current_time.replace(microsecond=0).isoformat().replace("+00:00", "Z")

    pkg_data = _read_json_safe(site_root / "package.json")
    if not isinstance(pkg_data, dict):
        raise I18nAuditError("CONFIG_INVALID", f"Invalid package.json at '{site_root / 'package.json'}'.")
    deps = {
        **(pkg_data.get("dependencies") if isinstance(pkg_data.get("dependencies"), dict) else {}),
        **(pkg_data.get("devDependencies") if isinstance(pkg_data.get("devDependencies"), dict) else {}),
    }

    uses_shared_package = "@shipglows/astro-i18n" in deps
    astro_info = _parse_astro_config(site_root)

    uses_define_i18n_config = False
    i18n_config_file: str | None = None
    parsed_shared_cfg: dict[str, Any] | None = None
    uses_shared_language_selector = False
    has_custom_language_selector = False
    uses_shared_alternates = False
    uses_sitemap_links = bool(astro_info["uses_sitemap_links"])
    uses_astro_redirects = bool(astro_info["uses_astro_redirects"])
    uses_locale_redirect = False
    uses_rewrite_path = False
    has_hreflang_in_html = False
    has_x_default = False
    has_html_lang_attr = False
    has_custom_sitemap_hreflang = bool(astro_info["has_sitemap_i18n"])
    has_middleware = False
    middleware_handles_lang_query = False
    middleware_handles_default_redirect = False
    prefix_default_locale_true = bool(astro_info["prefix_default_locale_true"])
    custom_default_locale: str | None = None
    custom_locales: list[str] = []
    has_custom_i18n_file = False

    src_dir = site_root / "src"
    if src_dir.is_dir():
        for dirpath, dirnames, filenames in os.walk(src_dir):
            dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
            for fn in sorted(filenames):
                p = Path(dirpath) / fn
                if p.suffix.lower() not in CODE_EXTS:
                    continue
                rel = p.relative_to(site_root).as_posix()
                if _is_test_path(rel):
                    continue
                try:
                    raw = p.read_text(encoding="utf-8-sig", errors="replace")
                except OSError:
                    continue
                is_js_like = p.suffix.lower() != ".html"
                text = _strip_comments(raw, is_js_like=is_js_like)
                imports_shared = bool(SHARED_PKG_IMPORT_RE.search(text))

                if MIDDLEWARE_RE.match(rel):
                    has_middleware = True
                    if LOCALE_REDIRECT_RE.search(text) or LANG_QUERY_RE.search(text):
                        middleware_handles_lang_query = True
                    if LOCALE_REDIRECT_RE.search(text):
                        middleware_handles_default_redirect = True

                if DEFINE_I18N_RE.search(text) and imports_shared:
                    candidate_cfg = _parse_define_i18n_config(raw)
                    if candidate_cfg is not None:
                        uses_define_i18n_config = True
                        if i18n_config_file is None:
                            i18n_config_file = rel
                        if parsed_shared_cfg is None:
                            parsed_shared_cfg = candidate_cfg

                if SHARED_LANG_SEL_RE.search(text):
                    uses_shared_language_selector = True
                elif CUSTOM_LANG_SEL_RE.search(text) and not imports_shared:
                    has_custom_language_selector = True

                if imports_shared and ALTERNATES_CALL_RE.search(text):
                    uses_shared_alternates = True
                if SITEMAP_LINKS_RE.search(text):
                    uses_sitemap_links = True
                if ASTRO_REDIRECTS_RE.search(text):
                    uses_astro_redirects = True
                if LOCALE_REDIRECT_RE.search(text):
                    uses_locale_redirect = True
                if REWRITE_PATH_RE.search(text):
                    uses_rewrite_path = True

                if HREFLANG_RE.search(text):
                    has_hreflang_in_html = True
                if X_DEFAULT_RE.search(text):
                    has_x_default = True
                if HTML_LANG_RE.search(text):
                    has_html_lang_attr = True
                if CUSTOM_SITEMAP_HREFLANG_RE.search(text):
                    has_custom_sitemap_hreflang = True
                if PREFIX_DEFAULT_TRUE_RE.search(text):
                    prefix_default_locale_true = True

                if CUSTOM_I18N_PATH_RE.search(rel) and not (imports_shared and DEFINE_I18N_RE.search(text)):
                    has_custom_i18n_file = True
                    m_cd = DEFAULT_LOCALE_ASSIGN_RE.search(text)
                    if m_cd and custom_default_locale is None and m_cd.group(1) in KNOWN_LOCALE_CODES:
                        custom_default_locale = m_cd.group(1)
                    m_cl = LOCALES_ARRAY_RE.search(text)
                    if m_cl and not custom_locales:
                        custom_locales = _dedupe_ordered(
                            [c for c in LOCALE_CODE_LITERAL_RE.findall(m_cl.group(1)) if c in KNOWN_LOCALE_CODES]
                        )

    if uses_shared_alternates:
        has_hreflang_in_html = True
        has_x_default = True
    if uses_sitemap_links:
        has_x_default = True

    has_sitemap_hreflang = bool(uses_sitemap_links or has_custom_sitemap_hreflang)

    # Read optional .shipglows.content.json hints.
    content_manifest = _read_json_safe(site_root / ".shipglows.content.json")
    manifest_default_locale: str | None = None
    manifest_locales: list[str] = []
    if isinstance(content_manifest, dict):
        mdl = content_manifest.get("defaultLocale")
        if isinstance(mdl, str) and mdl.strip().lower() in KNOWN_LOCALE_CODES:
            manifest_default_locale = mdl.strip().lower()
        ml = content_manifest.get("locales")
        if isinstance(ml, list):
            manifest_locales = _dedupe_ordered(
                [str(x).strip().lower() for x in ml if isinstance(x, str) and x.strip().lower() in KNOWN_LOCALE_CODES]
            )

    pages_dir = src_dir / "pages"
    page_locale_dirs: list[str] = []
    has_dynamic_locale_dir = False
    if pages_dir.is_dir():
        for d in sorted(pages_dir.iterdir(), key=lambda p: p.name.lower()):
            if not d.is_dir():
                continue
            if d.name in KNOWN_LOCALE_CODES:
                page_locale_dirs.append(d.name)
            elif re.fullmatch(r"\[\.\.\.(?:lang|locale)\]|\[(?:lang|locale)\]", d.name):
                has_dynamic_locale_dir = True

    articles_dir = src_dir / "content" / "articles"
    article_locale_dirs: list[str] = []
    if articles_dir.is_dir():
        article_locale_dirs = sorted(
            d.name for d in articles_dir.iterdir()
            if d.is_dir() and not d.is_symlink() and d.name in KNOWN_LOCALE_CODES
        )

    shared_locales = parsed_shared_cfg["locales"] if parsed_shared_cfg else []
    shared_default = parsed_shared_cfg["default_locale"] if parsed_shared_cfg else None
    shared_published = parsed_shared_cfg["published"] if parsed_shared_cfg else None
    shared_routes = parsed_shared_cfg["routes"] if parsed_shared_cfg else []

    if shared_default:
        default_locale = shared_default
    elif astro_info["astro_default_locale"]:
        default_locale = str(astro_info["astro_default_locale"])
    elif custom_default_locale:
        default_locale = custom_default_locale
    elif manifest_default_locale:
        default_locale = manifest_default_locale
    elif "fr" in page_locale_dirs and "en" not in page_locale_dirs:
        default_locale = "en"
    elif "en" in page_locale_dirs and "fr" not in page_locale_dirs:
        default_locale = "fr"
    elif len(article_locale_dirs) == 1:
        default_locale = article_locale_dirs[0]
    else:
        default_locale = "fr"

    configured_locales = _dedupe_ordered(
        [
            *shared_locales,
            *list(astro_info["astro_locales"]),
            *custom_locales,
            *manifest_locales,
            *page_locale_dirs,
            *article_locale_dirs,
            default_locale,
        ]
    )
    if shared_published is not None:
        published_locales = _dedupe_ordered(shared_published) or [default_locale]
    else:
        published_locales = list(configured_locales)

    if len(published_locales) >= 2:
        mode = "multilingual"
    elif len(configured_locales) >= 2:
        mode = "staged"
    else:
        mode = "monolingual"

    # Unprefixed default-locale check.
    default_locale_prefixed_pages = _scan_default_locale_prefixed_pages(pages_dir, default_locale)
    prefixed_default_routes: list[str] = []
    non_default_unprefixed_routes: list[str] = []
    incomplete_routes: list[str] = []
    paired_routes_count = 0
    legacy_routes_defined_count = 0

    for entry in shared_routes:
        paths_map: dict[str, str] = entry["paths"]
        legacy_map: dict[str, list[str]] = entry["legacy"]
        legacy_routes_defined_count += sum(len(v) for v in legacy_map.values())
        if default_locale in paths_map and _path_has_locale_prefix(paths_map[default_locale], default_locale):
            prefixed_default_routes.append(f"{default_locale}: {paths_map[default_locale]}")
        for loc, p_val in paths_map.items():
            if loc != default_locale and not _path_has_locale_prefix(p_val, loc):
                non_default_unprefixed_routes.append(f"{loc}: {p_val}")
        if mode == "multilingual":
            missing_route_locs = [loc for loc in published_locales if loc not in paths_map]
            if not missing_route_locs:
                paired_routes_count += 1
            else:
                sample_path = next(iter(paths_map.values()), "?")
                incomplete_routes.append(f"{sample_path} (manque {', '.join(missing_route_locs)})")

    unprefixed_default_ok = (
        not prefix_default_locale_true
        and len(default_locale_prefixed_pages) == 0
        and len(prefixed_default_routes) == 0
    )

    # Routing strategy & route parity.
    non_default_page_dirs = [d for d in page_locale_dirs if d != default_locale]
    if mode == "monolingual":
        routing_strategy = "monolingual"
    elif uses_define_i18n_config and uses_rewrite_path:
        routing_strategy = "shared_rewrite"
    elif uses_define_i18n_config:
        routing_strategy = "shared_routes"
    elif default_locale_prefixed_pages:
        routing_strategy = "prefixed_default_folder"
    elif has_dynamic_locale_dir:
        routing_strategy = "dynamic_locale_param"
    elif has_middleware and not non_default_page_dirs:
        routing_strategy = "custom_rewrite"
    elif non_default_page_dirs:
        routing_strategy = "custom_folders"
    else:
        routing_strategy = "custom"

    declared_routes_count = len(shared_routes)
    incomplete_routes_count = len(incomplete_routes)
    default_static_pages_count = 0
    localized_static_pages_count = 0
    route_parity_gap = 0
    route_parity_pct: int | None = None

    if declared_routes_count > 0 and mode == "multilingual":
        route_parity_pct = int(round(100 * paired_routes_count / declared_routes_count))
        route_parity_gap = incomplete_routes_count
    elif routing_strategy == "custom_folders" and non_default_page_dirs:
        default_pages = _scan_static_public_pages(pages_dir, exclude_locales=set(KNOWN_LOCALE_CODES))
        loc_dir_name = non_default_page_dirs[0]
        loc_pages = _scan_static_public_pages(pages_dir / loc_dir_name, exclude_locales=set())
        default_static_pages_count = len(default_pages)
        localized_static_pages_count = len(loc_pages)
        route_parity_gap = abs(default_static_pages_count - localized_static_pages_count)
        max_pages = max(default_static_pages_count, localized_static_pages_count)
        route_parity_pct = int(round(100 * min(default_static_pages_count, localized_static_pages_count) / max_pages)) if max_pages > 0 else 100

    # Article parity.
    articles_info = _audit_articles_parity(site_root, published_locales, mode)

    # Vercel redirects & middleware checks.
    vercel_info = _parse_vercel_redirects(site_root, set(configured_locales), default_locale)
    handles_lang_query_redirect = bool(
        uses_locale_redirect or middleware_handles_lang_query or vercel_info["handles_lang_query"]
    )
    handles_default_locale_prefix_redirect = bool(
        uses_locale_redirect
        or middleware_handles_default_redirect
        or vercel_info["handles_default_prefix"]
        or (
            bool(REDIRECT_OBJ_RE.search(astro_info["text"]))
            and bool(re.search(rf"""["']/{re.escape(default_locale)}(?:/["']|["'])""", astro_info["text"]))
        )
    )
    unwired_legacy_redirects = bool(
        legacy_routes_defined_count > 0
        and not uses_astro_redirects
        and vercel_info["vercel_i18n_redirects_count"] == 0
    )
    has_ssr_or_middleware = bool(astro_info["has_ssr_output"] or has_middleware)

    # Adoption matrix per brick.
    adoption_status: dict[str, str] = {}
    if mode == "monolingual":
        for key, _label, _target in ADOPTION_BRICKS:
            adoption_status[key] = "not_applicable"
    elif mode == "staged":
        adoption_status["shared_package"] = "adopted" if uses_shared_package else "missing"
        adoption_status["shared_config"] = "adopted" if uses_define_i18n_config else ("custom" if (has_custom_i18n_file or astro_info["astro_i18n_configured"]) else "missing")
        adoption_status["unprefixed_default"] = "adopted" if unprefixed_default_ok else "missing"
        adoption_status["language_selector"] = "adopted" if uses_shared_language_selector else "not_applicable"
        adoption_status["hreflang_alternates"] = "adopted" if uses_shared_alternates else "not_applicable"
        adoption_status["sitemap_links"] = "adopted" if uses_sitemap_links else "not_applicable"
        adoption_status["i18n_redirects"] = "adopted" if (uses_astro_redirects or uses_locale_redirect) else "not_applicable"
        adoption_status["content_parity"] = "not_applicable"
    else:
        adoption_status["shared_package"] = "adopted" if uses_shared_package else "missing"
        adoption_status["shared_config"] = (
            "adopted"
            if uses_define_i18n_config
            else ("custom" if (has_custom_i18n_file or astro_info["astro_i18n_configured"]) else "missing")
        )
        adoption_status["language_selector"] = (
            "adopted"
            if uses_shared_language_selector
            else ("custom" if has_custom_language_selector else "missing")
        )
        adoption_status["hreflang_alternates"] = (
            "adopted"
            if uses_shared_alternates
            else ("custom" if (has_hreflang_in_html and has_x_default) else "missing")
        )
        adoption_status["sitemap_links"] = (
            "adopted"
            if uses_sitemap_links
            else ("custom" if has_sitemap_hreflang else "missing")
        )
        adoption_status["unprefixed_default"] = "adopted" if unprefixed_default_ok else "missing"
        adoption_status["i18n_redirects"] = (
            "adopted"
            if (uses_astro_redirects or uses_locale_redirect)
            else (
                "custom"
                if (
                    handles_lang_query_redirect
                    or handles_default_locale_prefix_redirect
                    or vercel_info["vercel_i18n_redirects_count"] > 0
                )
                else "missing"
            )
        )
        adoption_status["content_parity"] = (
            "adopted"
            if (
                incomplete_routes_count == 0
                and articles_info["articles_missing_count"] == 0
                and articles_info["articles_draft_mismatch_count"] == 0
                and route_parity_gap == 0
            )
            else "missing"
        )

    # Findings, score and status.
    critical_issues: list[str] = []
    warnings: list[str] = []

    if not unprefixed_default_ok:
        reasons: list[str] = []
        if prefix_default_locale_true:
            reasons.append("prefixDefaultLocale: true")
        if default_locale_prefixed_pages:
            reasons.append(f"{len(default_locale_prefixed_pages)} page(s) sous src/pages/{default_locale}/")
        if prefixed_default_routes:
            reasons.append(f"{len(prefixed_default_routes)} route(s) {default_locale} préfixée(s)")
        critical_issues.append(f"Langue par défaut « {default_locale} » préfixée : {', '.join(reasons)}.")

    if non_default_unprefixed_routes:
        critical_issues.append(
            f"{len(non_default_unprefixed_routes)} route(s) secondaire(s) sans préfixe de langue ({non_default_unprefixed_routes[0]})."
        )

    if mode == "multilingual":
        if not has_hreflang_in_html:
            critical_issues.append("Balises hreflang absentes sur un site multilingue.")
        art_total = int(articles_info["articles_total_groups"])
        art_pct = articles_info["articles_parity_pct"]
        art_missing = int(articles_info["articles_missing_count"])
        if art_total >= 5 and art_pct is not None and art_pct < 50:
            critical_issues.append(
                f"Parité articles très faible ({art_pct} %, {art_missing} traduction(s) manquante(s))."
            )
        elif art_missing > 0:
            warnings.append(f"{art_missing} article(s) sans équivalent dans toutes les langues publiées.")

        if not uses_shared_package:
            warnings.append("Site multilingue en i18n maison : migrer vers @shipglows/astro-i18n.")
        if has_hreflang_in_html and not has_x_default:
            warnings.append("Balises hreflang présentes sans x-default.")
        if not has_sitemap_hreflang:
            warnings.append("Sitemap sans liens hreflang (brancher sitemapLinks()).")
        if not uses_shared_language_selector and not has_custom_language_selector:
            warnings.append("Aucun sélecteur de langue détecté.")
        if articles_info["articles_draft_mismatch_count"] > 0:
            warnings.append(
                f"{articles_info['articles_draft_mismatch_count']} article(s) avec état brouillon/publié divergent entre langues."
            )
        if incomplete_routes_count > 0:
            warnings.append(f"{incomplete_routes_count} route(s) déclarée(s) incomplète(s) dans defineI18nConfig.")
        elif route_parity_gap > 0:
            warnings.append(
                f"Écart de parité des pages statiques ({default_static_pages_count} vs {localized_static_pages_count})."
            )
        if unwired_legacy_redirects:
            warnings.append("Routes legacy déclarées sans astroRedirects() ni redirections Vercel.")
        if vercel_info["temporary_i18n_redirects"]:
            warnings.append(
                f"{len(vercel_info['temporary_i18n_redirects'])} redirection(s) i18n temporaire(s) (302/307) au lieu de 301."
            )
        if not has_html_lang_attr:
            warnings.append("Attribut <html lang=...> non détecté dans les layouts.")
        if has_ssr_or_middleware and not handles_lang_query_redirect and not handles_default_locale_prefix_redirect:
            warnings.append("Middleware présent sans localeRedirect() (?lang= et /<défaut>/).")

    if mode == "monolingual" and not critical_issues:
        status = "monolingual"
        health_score: int | None = None
        insight = f"Site monolingue ({default_locale}) sans préfixe parasite."
    elif mode == "staged" and not critical_issues:
        status = "staged"
        health_score = 95 if (uses_shared_package and uses_define_i18n_config and unprefixed_default_ok) else 75
        insight = (
            f"Socle @shipglows/astro-i18n préparé ({', '.join(configured_locales)}), "
            f"seule la langue {', '.join(published_locales)} est publiée."
        )
    else:
        score = 100
        if not unprefixed_default_ok:
            score -= 30
        if non_default_unprefixed_routes:
            score -= 15
        if mode == "multilingual":
            if not has_hreflang_in_html:
                score -= 25
            elif not has_x_default:
                score -= 10
            if not uses_shared_package:
                score -= 15
            if not uses_define_i18n_config:
                score -= 5
            if not has_sitemap_hreflang:
                score -= 10
            if not uses_shared_language_selector and not has_custom_language_selector:
                score -= 10
            art_pct = articles_info["articles_parity_pct"]
            if art_pct is not None and art_pct < 100:
                score -= min(25, max(5, int(round((100 - art_pct) * 0.3))))
            if incomplete_routes_count > 0 or route_parity_gap > 0:
                score -= 10
            if unwired_legacy_redirects or vercel_info["temporary_i18n_redirects"]:
                score -= 5
            if not has_html_lang_attr:
                score -= 5
        health_score = max(0, min(100, score))
        if critical_issues or health_score < 50:
            status = "critical"
        elif (
            health_score >= 85
            and not critical_issues
            and uses_shared_package
            and unprefixed_default_ok
            and has_hreflang_in_html
            and has_x_default
            and articles_info["articles_missing_count"] == 0
            and incomplete_routes_count == 0
        ):
            status = "ready"
        else:
            status = "warning"
        if critical_issues:
            insight = critical_issues[0]
        elif warnings:
            insight = warnings[0]
        else:
            insight = "Convention i18n @shipglows/astro-i18n, hreflang/x-default et parité alignés."

    return {
        "schema": AUDIT_SCHEMA,
        "audited_at": audited_at,
        "name": _site_display_name(site_root),
        "site_root": str(site_root),
        "mode": mode,
        "status": status,
        "health_score": health_score,
        "insight": insight,
        "default_locale": default_locale,
        "configured_locales": configured_locales,
        "published_locales": published_locales,
        "routing_strategy": routing_strategy,
        "uses_shared_package": uses_shared_package,
        "uses_define_i18n_config": uses_define_i18n_config,
        "i18n_config_file": i18n_config_file,
        "astro_i18n_configured": bool(astro_info["astro_i18n_configured"]),
        "uses_shared_language_selector": uses_shared_language_selector,
        "has_custom_language_selector": has_custom_language_selector,
        "uses_shared_alternates": uses_shared_alternates,
        "uses_sitemap_links": uses_sitemap_links,
        "has_sitemap_hreflang": has_sitemap_hreflang,
        "uses_astro_redirects": uses_astro_redirects,
        "uses_locale_redirect": uses_locale_redirect,
        "uses_rewrite_path": uses_rewrite_path,
        "has_hreflang_in_html": has_hreflang_in_html,
        "has_x_default": has_x_default,
        "has_html_lang_attr": has_html_lang_attr,
        "unprefixed_default_ok": unprefixed_default_ok,
        "prefix_default_locale_true": prefix_default_locale_true,
        "default_locale_prefixed_pages": default_locale_prefixed_pages[:SAMPLE_LIMIT],
        "default_locale_prefixed_pages_count": len(default_locale_prefixed_pages),
        "prefixed_default_routes": prefixed_default_routes[:SAMPLE_LIMIT],
        "non_default_unprefixed_routes": non_default_unprefixed_routes[:SAMPLE_LIMIT],
        "declared_routes_count": declared_routes_count,
        "paired_routes_count": paired_routes_count,
        "incomplete_routes": incomplete_routes[:SAMPLE_LIMIT],
        "incomplete_routes_count": incomplete_routes_count,
        "default_static_pages_count": default_static_pages_count,
        "localized_static_pages_count": localized_static_pages_count,
        "route_parity_gap": route_parity_gap,
        "route_parity_pct": route_parity_pct,
        "articles_by_locale": articles_info["articles_by_locale"],
        "articles_total_groups": articles_info["articles_total_groups"],
        "articles_paired_count": articles_info["articles_paired_count"],
        "articles_missing_count": articles_info["articles_missing_count"],
        "articles_missing_translations": articles_info["articles_missing_translations"],
        "articles_parity_pct": articles_info["articles_parity_pct"],
        "articles_draft_mismatch_count": articles_info["articles_draft_mismatch_count"],
        "legacy_routes_defined_count": legacy_routes_defined_count,
        "vercel_redirects_count": vercel_info["vercel_redirects_count"],
        "vercel_i18n_redirects_count": vercel_info["vercel_i18n_redirects_count"],
        "temporary_i18n_redirects": vercel_info["temporary_i18n_redirects"],
        "handles_lang_query_redirect": handles_lang_query_redirect,
        "handles_default_locale_prefix_redirect": handles_default_locale_prefix_redirect,
        "unwired_legacy_redirects": unwired_legacy_redirects,
        "has_ssr_or_middleware": has_ssr_or_middleware,
        "critical_issues": critical_issues,
        "warnings": warnings,
        "adoption_status": adoption_status,
    }


def _discover_portfolio_targets(
    paths: list[str],
    workspace: str | Path,
    max_sites: int,
) -> tuple[list[Path], list[dict[str, Any]], bool]:
    site_roots: list[Path] = []
    errors: list[dict[str, Any]] = []
    seen: set[Path] = set()

    if paths:
        for raw_path in paths:
            try:
                resolved = _resolve_site_root(raw_path)
            except I18nAuditError as exc:
                errors.append({"name": Path(raw_path).name or raw_path, "site_root": raw_path, "code": exc.code, "error": exc.message})
                continue
            if resolved not in seen:
                seen.add(resolved)
                site_roots.append(resolved)
        truncated = len(site_roots) > max_sites
        return (site_roots[:max_sites], errors, truncated)

    ws = Path(workspace).expanduser().resolve()
    if not ws.is_dir():
        raise I18nAuditError("NOT_FOUND", f"Workspace directory not found: {ws}", exit_code=1)

    for child in sorted(ws.iterdir(), key=lambda p: p.name.lower()):
        if not child.is_dir() or child.name.startswith(".") or child.name == "node_modules":
            continue
        if _is_astro_site_dir(child / "site"):
            site_roots.append(child / "site")
        elif _is_astro_site_dir(child):
            site_roots.append(child)

    if not site_roots:
        if _is_astro_site_dir(ws / "site"):
            site_roots.append(ws / "site")
        elif _is_astro_site_dir(ws):
            site_roots.append(ws)

    truncated = len(site_roots) > max_sites
    return (site_roots[:max_sites], errors, truncated)


def _compute_adoption_matrix(results: list[dict[str, Any]]) -> list[dict[str, Any]]:
    matrix: list[dict[str, Any]] = []
    for key, label, target_label in ADOPTION_BRICKS:
        adopted_count = 0
        custom_count = 0
        applicable_sites = 0
        for report in results:
            st = report.get("adoption_status", {}).get(key, "not_applicable")
            if st == "not_applicable":
                continue
            applicable_sites += 1
            if st == "adopted":
                adopted_count += 1
            elif st == "custom":
                custom_count += 1
        matrix.append(
            {
                "key": key,
                "label": label,
                "target_label": target_label,
                "adopted_count": adopted_count,
                "custom_count": custom_count,
                "total_sites": applicable_sites,
            }
        )
    return matrix


def _sort_sites_worst_first(sites: list[dict[str, Any]]) -> list[dict[str, Any]]:
    status_rank = {"critical": 0, "warning": 1, "staged": 2, "ready": 3, "monolingual": 4}
    return sorted(
        sites,
        key=lambda r: (
            status_rank.get(str(r.get("status", "warning")), 1),
            -1 if r.get("health_score") is None else int(r["health_score"]),
            str(r.get("name", "")).lower(),
        ),
    )


def _build_portfolio_payload(
    *,
    sites: list[dict[str, Any]],
    errors: list[dict[str, Any]],
    workspace: str | None,
    truncated: bool,
    audited_at: str,
) -> dict[str, Any]:
    ranked = _sort_sites_worst_first(sites)
    adoption_matrix = _compute_adoption_matrix(ranked)
    scored = [int(r["health_score"]) for r in ranked if r.get("health_score") is not None]
    avg_score = int(round(sum(scored) / len(scored))) if scored else None

    totals = {
        "sites_count": len(ranked),
        "multilingual_count": sum(1 for r in ranked if r["mode"] == "multilingual"),
        "staged_count": sum(1 for r in ranked if r["mode"] == "staged"),
        "monolingual_count": sum(1 for r in ranked if r["mode"] == "monolingual"),
        "critical_count": sum(1 for r in ranked if r["status"] == "critical"),
        "warning_count": sum(1 for r in ranked if r["status"] == "warning"),
        "ready_count": sum(1 for r in ranked if r["status"] == "ready"),
        "shared_package_count": sum(1 for r in ranked if r["uses_shared_package"]),
        "hreflang_ready_count": sum(
            1 for r in ranked if r["mode"] == "multilingual" and r["has_hreflang_in_html"] and r["has_x_default"]
        ),
        "unprefixed_violations_count": sum(1 for r in ranked if not r["unprefixed_default_ok"]),
        "articles_missing_total": sum(int(r.get("articles_missing_count", 0)) for r in ranked),
        "routes_incomplete_total": sum(int(r.get("incomplete_routes_count", 0)) for r in ranked),
        "avg_health_score": avg_score,
    }

    return {
        "schema": PORTFOLIO_SCHEMA,
        "audited_at": audited_at,
        "workspace": workspace,
        "truncated": truncated,
        "totals": totals,
        "aggregates": {
            "sites_audited": len(ranked),
            "sites_failed": len(errors),
            **totals,
        },
        "adoption_matrix": adoption_matrix,
        "sites": ranked,
        "errors": errors,
    }


def resolve_i18n_audit_snapshot_path() -> Path:
    """Resolve the persistent i18n audit portfolio snapshot path."""
    override = os.environ.get(I18N_AUDIT_HISTORY_ENV, "").strip()
    if override:
        return Path(override)
    local_app_data = os.environ.get("LOCALAPPDATA", "").strip()
    if os.name == "nt" or local_app_data:
        base = Path(local_app_data) if local_app_data else (Path.home() / "AppData" / "Local")
        return base / "ShipGlows" / "AuditHistory" / I18N_AUDIT_HISTORY_FILENAME
    state_home = os.environ.get("XDG_STATE_HOME", "").strip()
    base = Path(state_home) if state_home else (Path.home() / ".local" / "state")
    return base / "shipglows" / "audit-history" / I18N_AUDIT_HISTORY_FILENAME


def _atomic_write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    serialized = json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    fd, tmp_name = tempfile.mkstemp(dir=str(path.parent), prefix=".i18n-audit-", suffix=".tmp")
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
        print(f"warning: ignoring unreadable i18n audit snapshot '{path}': {exc}", file=sys.stderr)
        return None
    if not isinstance(data, dict) or data.get("schema") != PORTFOLIO_SCHEMA:
        return None
    if not isinstance(data.get("sites"), list):
        return None
    return data


def save_portfolio_snapshot(snapshot: dict[str, Any], snapshot_path: Path | None = None) -> Path | None:
    target = snapshot_path if snapshot_path is not None else resolve_i18n_audit_snapshot_path()
    try:
        _atomic_write_json(target, snapshot)
        return target
    except (OSError, ValueError, TypeError) as exc:
        print(f"warning: failed to persist i18n audit snapshot '{target}': {exc}", file=sys.stderr)
        return None


def upsert_site_snapshot(site_report: dict[str, Any], snapshot_path: Path | None = None) -> Path | None:
    target = snapshot_path if snapshot_path is not None else resolve_i18n_audit_snapshot_path()
    existing = _load_existing_snapshot(target)
    site_name = site_report.get("name")
    existing_sites = (
        [s for s in existing["sites"] if isinstance(s, dict) and s.get("name") != site_name]
        if existing is not None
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
    now: datetime | None = None,
) -> dict[str, Any]:
    if max_sites < 1 or max_sites > MAX_PORTFOLIO_SITES_CAP:
        raise I18nAuditError(
            "INVALID_PARAM",
            f"--max-sites must be between 1 and {MAX_PORTFOLIO_SITES_CAP}.",
            exit_code=2,
        )
    current_time = now.astimezone(timezone.utc) if now is not None else datetime.now(timezone.utc)
    site_roots, errors, truncated = _discover_portfolio_targets(paths, workspace, max_sites)
    results: list[dict[str, Any]] = []
    for root in site_roots:
        try:
            results.append(audit_site(root, now=current_time))
        except I18nAuditError as exc:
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
        errors=errors,
        workspace=str(Path(workspace).expanduser().resolve()) if not paths else None,
        truncated=truncated,
        audited_at=current_time.replace(microsecond=0).isoformat().replace("+00:00", "Z"),
    )


def _render_site_markdown(report: dict[str, Any]) -> str:
    score = "n/a" if report["health_score"] is None else f"{report['health_score']}/100"
    lines = [
        f"# i18n Audit — {report['name']}",
        "",
        f"- **Score:** {score} ({report['status']}, mode: {report['mode']})",
        f"- **Locales:** default={report['default_locale']}, configured={','.join(report['configured_locales'])}, published={','.join(report['published_locales'])}",
        f"- **Strategy:** {report['routing_strategy']} (shared package: {report['uses_shared_package']})",
        f"- **Unprefixed default:** {report['unprefixed_default_ok']} (prefixed pages: {report['default_locale_prefixed_pages_count']})",
        f"- **hreflang / x-default:** hreflang={report['has_hreflang_in_html']}, x-default={report['has_x_default']}, sitemap={report['has_sitemap_hreflang']}",
        f"- **Articles parity:** {report['articles_parity_pct']}% (missing: {report['articles_missing_count']}, draft mismatch: {report['articles_draft_mismatch_count']})",
        f"- **Routes parity:** declared={report['declared_routes_count']}, incomplete={report['incomplete_routes_count']}, gap={report['route_parity_gap']}",
        f"- **Insight:** {report['insight']}",
    ]
    return "\n".join(lines)


def _render_portfolio_markdown(report: dict[str, Any]) -> str:
    totals = report["totals"]
    lines = [
        "# i18n & Locale Parity Portfolio Audit",
        "",
        f"- **Sites audited:** {totals['sites_count']} (multilingual: {totals['multilingual_count']}, staged: {totals['staged_count']}, monolingual: {totals['monolingual_count']})",
        f"- **Status:** critical={totals['critical_count']}, warning={totals['warning_count']}, ready={totals['ready_count']}",
        f"- **Average score:** {totals['avg_health_score']}",
        f"- **Adoption:** shared_pkg={totals['shared_package_count']}/{totals['sites_count']}, hreflang+x-default={totals['hreflang_ready_count']}/{totals['multilingual_count']}, unprefixed_violations={totals['unprefixed_violations_count']}",
    ]
    if report["sites"]:
        lines.extend(
            [
                "",
                "## Ranking (Worst First)",
                "",
                "| Site | Mode | Score | Status | Locales | Shared | hreflang | Unprefixed | Articles | Routes |",
                "| --- | --- | ---: | --- | --- | --- | --- | --- | --- | --- |",
            ]
        )
        for s in report["sites"]:
            score = "-" if s["health_score"] is None else str(s["health_score"])
            locs = f"{s['default_locale']}:{'/'.join(s['published_locales'])}"
            href = "ok" if (s["has_hreflang_in_html"] and s["has_x_default"]) else ("no-xd" if s["has_hreflang_in_html"] else "no")
            art = "-" if s["articles_parity_pct"] is None else f"{s['articles_parity_pct']}% ({s['articles_missing_count']}m)"
            rt = (
                f"{s['paired_routes_count']}/{s['declared_routes_count']}"
                if s["declared_routes_count"] > 0
                else (f"gap {s['route_parity_gap']}" if s["route_parity_gap"] > 0 else "-")
            )
            lines.append(
                f"| {s['name']} | {s['mode']} | {score} | {s['status']} | {locs} | "
                f"{'yes' if s['uses_shared_package'] else 'no'} | {href} | "
                f"{'ok' if s['unprefixed_default_ok'] else 'VIOL'} | {art} | {rt} |"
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
        for b in report["adoption_matrix"]:
            lines.append(
                f"| {b['label']} | `{b['target_label']}` | {b['adopted_count']} | {b['custom_count']} | {b['total_sites']} |"
            )
    if report["errors"]:
        lines.extend(["", "## Errors", ""])
        for err in report["errors"]:
            lines.append(f"- `{err['name']}` [{err['code']}]: {err['error']}")
    return "\n".join(lines)


def _add_shared_flags(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--format", choices=("json", "markdown"), default="json", help="Output format (default: json).")
    parser.add_argument("--save", action="store_true", help="Persist the audit result into the local portfolio snapshot.")
    parser.add_argument("--no-save", action="store_true", help=argparse.SUPPRESS)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="shipglows-i18n-audit",
        description="Deterministic read-only ShipGlows i18n & locale parity audit CLI (100% Python stdlib).",
    )
    sub = parser.add_subparsers(dest="subcommand", required=True)

    p_site = sub.add_parser("site", help="Audit one Astro repository root or site/ directory.")
    p_site.add_argument("path", help="Target repository root or site/ directory.")
    _add_shared_flags(p_site)

    p_portfolio = sub.add_parser("portfolio", help="Audit up to 30 Astro sites locally and rank worst-first.")
    p_portfolio.add_argument("paths", nargs="*", help="Optional explicit repo/site paths.")
    p_portfolio.add_argument("--workspace", default=".", help="Workspace directory for auto-discovery when no paths are given.")
    p_portfolio.add_argument("--max-sites", type=int, default=MAX_PORTFOLIO_SITES_CAP, help=f"Maximum sites to audit (1..{MAX_PORTFOLIO_SITES_CAP}, default {MAX_PORTFOLIO_SITES_CAP}).")
    _add_shared_flags(p_portfolio)

    return parser


def _i18n_error_classifier(exit_code: int, message: str, stdout_data: Any, native_code: str | None) -> dict[str, Any]:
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
    return "web.i18n_audit_portfolio" if _extract_subcommand(argv) == "portfolio" else "web.i18n_audit_site"


def _legacy_main(argv: list[str] | None = None, *, now: datetime | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    args = build_parser().parse_args(argv)
    try:
        if args.subcommand == "site":
            result = audit_site(args.path, now=now)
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
                now=now,
            )
            if args.save and not args.no_save:
                save_portfolio_snapshot(result)
            rendered = (
                _render_portfolio_markdown(result)
                if args.format == "markdown"
                else json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False)
            )
    except I18nAuditError as exc:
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
            "web.i18n_audit_site",
            lambda clean: _legacy_main(clean, now=now),
            raw_argv,
            command_resolver=_resolve_command_id,
            error_classifier=_i18n_error_classifier,
        )
        if wrapped is not None:
            return wrapped
    return _legacy_main(argv, now=now)


if __name__ == "__main__":
    raise SystemExit(main())
