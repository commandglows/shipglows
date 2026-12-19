#!/usr/bin/env python3
"""Shared read-only metadata helpers for ShipGlows Astro sites (100% Python stdlib).

Provides consistent comment stripping, Vercel public-route CSP filtering,
monorepo `vercel.json` discovery, canonical production URL extraction, and
Vercel adapter `webAnalytics` detection across audit CLIs and pre-push gates.
"""

from __future__ import annotations

from pathlib import Path
import re
from typing import Sequence
from urllib.parse import urlsplit

ASTRO_CONFIG_NAMES: tuple[str, ...] = (
    "astro.config.mjs",
    "astro.config.ts",
    "astro.config.js",
    "astro.config.mts",
)

FALLBACK_SITE_CONFIG_RELS: tuple[str, ...] = (
    "site.config.mjs",
    "site.config.ts",
    "site.config.js",
    "src/config/site.ts",
    "src/config/site.mts",
    "src/config/site.mjs",
    "src/config/site.js",
    "lib/site.ts",
    "lib/site.mjs",
    "lib/site.js",
    "src/lib/site.ts",
    "src/lib/site.mjs",
    "src/lib/site.js",
    "src/consts.ts",
    "src/config.ts",
    "src/data/site.ts",
    "src/site.ts",
)

_IGNORED_EXACT_HOSTS = frozenset({
    "example.com",
    "example.fr",
    "astro.build",
    "localhost",
    "127.0.0.1",
    "fonts.googleapis.com",
    "fonts.gstatic.com",
    "github.com",
    "schema.org",
    "youtube.com",
    "youtu.be",
    "x.com",
    "twitter.com",
    "instagram.com",
    "linkedin.com",
    "facebook.com",
    "cloudflare.com",
    "stripe.com",
    "clerk.com",
    "clerk.dev",
    "clerk.services",
    "convex.cloud",
    "convex.site",
    "sentry.io",
    "onthe.io",
})

_NON_PUBLIC_VERCEL_PREFIX_RE = re.compile(
    r"^/(?:api/|api\(|_astro/|_vercel/|fonts/|images/|app/|dashboard|admin|sign-in|sign-up)",
    re.IGNORECASE,
)
_STATIC_ASSET_VERCEL_SOURCE_RE = re.compile(
    r"\.(?:svg|png|ico|webp|jpg|jpeg|avif|woff2?|css|js|json)(?:\)|$)",
    re.IGNORECASE,
)
_LITERAL_SITE_RE = re.compile(r"""\bsite\s*:\s*["'](https?://[^"']+)["']""")
_INLINE_SITE_ENV_FALLBACK_RE = re.compile(
    r"""\bsite\s*:\s*(?:process\.env\.[A-Z0-9_]+|import\.meta\.env\.[A-Z0-9_]+)[^,\n]*?(?:\|\||\?\?)\s*["'](https?://[^"']+)["']"""
)
_SITE_VAR_URL_RE = re.compile(
    r"""(?:const|let|var)\s+(?:site|siteUrl|SITE_URL|SITE)\b[^;\n]*?["'](https?://[^"']+)["']"""
)
_ENV_FALLBACK_RE = re.compile(
    r"""(?:\bprocess\.env\.[A-Z0-9_]+|\bimport\.meta\.env\.[A-Z0-9_]+)\s*(?:\|\||\?\?)\s*["'](https?://[^"']+)["']"""
)
_RELATIVE_IMPORT_RE = re.compile(r"""\bfrom\s+["'](\.[^"']+)["']""")
_SITE_DOMAIN_RE = re.compile(r"""\bsiteDomain\s*=\s*["']([a-zA-Z0-9.-]+\.[a-z]{2,})["']""")
_SITE_HOST_WWW_RE = re.compile(r"""\bsiteHost\s*=\s*`www\.\$\{siteDomain\}`""")
_OBJ_URL_RE = re.compile(r"""\burl\s*:\s*["'](https?://[^"']+)["']""")
_CONFIG_SITE_ASSIGN_RE = re.compile(
    r"""\b(?:SITE_URL|siteUrl|site|SITE)\s*[:=][^;\n]*?["'](https?://[^"']+)["']"""
)
_VERCEL_WEB_ANALYTICS_RE = re.compile(
    r"\bwebAnalytics\s*:\s*\{[^}]*\benabled\s*:\s*true\b",
    re.DOTALL,
)


def strip_js_comments(text: str) -> str:
    """Strip JS/TS single-line and block comments while preserving string literals (including https://)."""
    out: list[str] = []
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        nxt = text[i + 1] if i + 1 < n else ""
        if ch in ("'", '"', "`"):
            quote = ch
            out.append(ch)
            i += 1
            while i < n:
                c = text[i]
                out.append(c)
                if c == "\\" and i + 1 < n:
                    out.append(text[i + 1])
                    i += 2
                    continue
                if c == quote:
                    i += 1
                    break
                i += 1
            continue
        if ch == "/" and nxt == "/":
            i += 2
            while i < n and text[i] != "\n":
                i += 1
            continue
        if ch == "/" and nxt == "*":
            i += 2
            while i + 1 < n and not (text[i] == "*" and text[i + 1] == "/"):
                if text[i] == "\n":
                    out.append("\n")
                i += 1
            i += 2
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def is_public_html_vercel_source(source: str | None) -> bool:
    """Return True when a vercel.json headers `source` applies to public HTML pages."""
    s = (source or "").strip()
    if not s or s in ("*", "/*", "/(.*)") or "(?!" in s:
        return True
    if _NON_PUBLIC_VERCEL_PREFIX_RE.match(s):
        return False
    if s in ("/updates.json", "/roadmap.json"):
        return False
    if _STATIC_ASSET_VERCEL_SOURCE_RE.search(s):
        return False
    return True


def iter_vercel_configs(site_root: Path) -> list[Path]:
    """Return existing non-symlink vercel.json files for a site and its immediate monorepo parent."""
    found: list[Path] = []
    seen: set[Path] = set()
    for candidate in (site_root / "vercel.json", site_root.parent / "vercel.json"):
        if not candidate.is_file() or candidate.is_symlink():
            continue
        resolved = candidate.resolve()
        if resolved in seen:
            continue
        seen.add(resolved)
        found.append(candidate)
    return found


def _normalize_origin(raw: str, *, site_name: str = "") -> str | None:
    candidate = raw.strip().rstrip("/")
    if not candidate:
        return None
    try:
        parsed = urlsplit(candidate)
    except ValueError:
        return None
    scheme = parsed.scheme.lower()
    host = (parsed.hostname or "").lower()
    if scheme not in ("http", "https") or not host:
        return None
    if "." not in host:
        return None
    if host.startswith("app."):
        return None
    if any(host == ig or host.endswith(f".{ig}") for ig in _IGNORED_EXACT_HOSTS):
        return None
    norm_site = site_name.strip().lower().replace("_", "").replace("-", "")
    if (host == "contentglows.com" or host.endswith(".contentglows.com")) and not norm_site.startswith("contentglows"):
        return None
    if (host == "commandglows.com" or host.endswith(".commandglows.com")) and not norm_site.startswith("commandglows"):
        return None
    port = f":{parsed.port}" if parsed.port else ""
    return f"{scheme}://{host}{port}"


def _extract_url_from_module_text(text: str, *, site_name: str) -> str | None:
    clean = strip_js_comments(text)
    m_dom = _SITE_DOMAIN_RE.search(clean)
    if m_dom:
        dom = m_dom.group(1).strip().lower()
        host = f"www.{dom}" if _SITE_HOST_WWW_RE.search(clean) else dom
        origin = _normalize_origin(f"https://{host}", site_name=site_name)
        if origin:
            return origin
    for rx in (_OBJ_URL_RE, _CONFIG_SITE_ASSIGN_RE, _ENV_FALLBACK_RE):
        for match in rx.finditer(clean):
            origin = _normalize_origin(match.group(1), site_name=site_name)
            if origin:
                return origin
    return None


def _resolve_relative_module(site_root: Path, specifier: str) -> Path | None:
    base = (site_root / specifier).resolve()
    try:
        if not base.is_relative_to(site_root.resolve()):
            return None
    except ValueError:
        return None
    candidates = [base] if base.suffix else [
        base.with_suffix(".ts"),
        base.with_suffix(".mts"),
        base.with_suffix(".mjs"),
        base.with_suffix(".js"),
        base / "index.ts",
        base / "index.mjs",
        base / "index.js",
    ]
    for path in candidates:
        if path.is_file() and not path.is_symlink():
            return path
    return None


def _read_text_safe(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8-sig", errors="replace")
    except OSError:
        return ""


def detect_astro_site_url(
    site_root: Path,
    *,
    site_name: str = "",
    return_to_urls: Sequence[str] = (),
) -> str | None:
    """Detect canonical production origin from an Astro site's config and local site modules."""
    effective_name = site_name or (site_root.parent.name if site_root.name.lower() == "site" else site_root.name)
    astro_texts: list[str] = []
    for name in ASTRO_CONFIG_NAMES:
        cfg = site_root / name
        if cfg.is_file() and not cfg.is_symlink():
            astro_texts.append(strip_js_comments(_read_text_safe(cfg)))

    # Priority 1: direct literal `site: "https://..."` in astro.config.*
    for clean in astro_texts:
        for rx in (_LITERAL_SITE_RE, _INLINE_SITE_ENV_FALLBACK_RE):
            for match in rx.finditer(clean):
                origin = _normalize_origin(match.group(1), site_name=effective_name)
                if origin:
                    return origin

    # Priority 2: variable declarations `const site/siteUrl/SITE_URL/SITE = ... "https://..."`
    for clean in astro_texts:
        for match in _SITE_VAR_URL_RE.finditer(clean):
            origin = _normalize_origin(match.group(1), site_name=effective_name)
            if origin:
                return origin
        for match in _ENV_FALLBACK_RE.finditer(clean):
            origin = _normalize_origin(match.group(1), site_name=effective_name)
            if origin:
                return origin

    # Priority 3: local relative modules imported by astro.config.*
    seen_modules: set[Path] = set()
    for clean in astro_texts:
        for match in _RELATIVE_IMPORT_RE.finditer(clean):
            resolved = _resolve_relative_module(site_root, match.group(1))
            if resolved is None or resolved in seen_modules:
                continue
            seen_modules.add(resolved)
            origin = _extract_url_from_module_text(_read_text_safe(resolved), site_name=effective_name)
            if origin:
                return origin

    # Priority 4: conventional site config modules
    for rel in FALLBACK_SITE_CONFIG_RELS:
        path = site_root / rel
        if not path.is_file() or path.is_symlink():
            continue
        resolved = path.resolve()
        if resolved in seen_modules:
            continue
        seen_modules.add(resolved)
        origin = _extract_url_from_module_text(_read_text_safe(path), site_name=effective_name)
        if origin:
            return origin

    # Priority 5: explicit newsletter returnTo URLs when supplied
    for ret in return_to_urls:
        origin = _normalize_origin(ret, site_name=effective_name)
        if origin:
            return origin

    return None


def has_vercel_adapter_web_analytics(text: str) -> bool:
    """Return True when Astro's Vercel adapter enables `webAnalytics: { enabled: true }`."""
    return bool(_VERCEL_WEB_ANALYTICS_RE.search(strip_js_comments(text)))
