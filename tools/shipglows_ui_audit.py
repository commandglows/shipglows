#!/usr/bin/env python3
"""Deterministic, read-only branding, design-system & accessibility audit CLI.

100% Python stdlib (with optional strictly-local Playwright Chromium probe via
`tools/shipglows_ui_audit_playwright.js` when `--live` is enabled).

Subcommands:
  site <path> [--url <url>] [--live | --no-live] [--format json|markdown] [--no-save]
  portfolio [paths...] [--workspace <dir>] [--max-sites 30] [--live | --no-live] [--format json|markdown] [--save]
  brand-sheet <path> [--out <file>]
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import html
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from typing import Any
from urllib.parse import urlsplit

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import design_system_drift_check as drift_check  # noqa: E402
from project_favicon_audit import audit_project as audit_project_favicon  # noqa: E402
from shipglows_astro_site_meta import detect_astro_site_url  # noqa: E402
from shipglows_http import load_contract_bridge  # noqa: E402

UI_AUDIT_SCHEMA = "shipglows-ui-audit/v1"
UI_PORTFOLIO_SCHEMA = "shipglows-ui-portfolio-audit/v1"
UI_AUDIT_HISTORY_ENV = "SHIPGLOWS_UI_AUDIT_HISTORY_PATH"
UI_AUDIT_HISTORY_FILENAME = "ui-audit.v1.json"
MAX_PORTFOLIO_SITES_CAP = 30
SKIP_DIRS = frozenset({"node_modules", ".astro", "dist", ".git", ".vercel", ".next", "build", ".dart_tool"})
TEXT_EXTS = frozenset({".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".astro", ".css", ".scss"})

HEX_3_RE = re.compile(r"^#([0-9A-Fa-f]{3})$")
HEX_6_RE = re.compile(r"^#([0-9A-Fa-f]{6})$")
CSS_VAR_RE = re.compile(r"var\(\s*(--[A-Za-z0-9_-]+)\s*(?:,\s*([^)]+))?\)")
CSS_DECL_RE = re.compile(r"(--[A-Za-z0-9_-]+)\s*:\s*([^;{}]+?)\s*;")
CSS_BLOCK_RE = re.compile(r"([^{}]+)\{([^{}]+)\}", re.S)
SITE_URL_RE = re.compile(r"""\bsite\s*:\s*['"](https?://[^'"]+)['"]""")
SITE_VAR_URL_RE = re.compile(
    r"""(?:const|let|var)\s+(?:SITE_URL|SITE|siteUrl|site)\s*=\s*[^;\n]*?['"](https?://[^'"]+)['"]""",
)
PUBLIC_ENV_URL_RE = re.compile(r"""(?:\|\||\?\?)\s*['"](https?://[^'"]+)['"]""")
ASTRO_CONFIG_NAMES = ("astro.config.mjs", "astro.config.ts", "astro.config.js")
HEX_IN_TEXT_RE = re.compile(r"#[0-9A-Fa-f]{6}\b")
FRONTMATTER_RE = re.compile(r"\A---\s*\n(.*?)\n---", re.S)

GENERIC_FONT_FAMILIES = frozenset({
    "sans-serif", "serif", "monospace", "cursive", "fantasy",
    "system-ui", "-apple-system", "blinkmacsystemfont",
    "ui-sans-serif", "ui-serif", "ui-monospace",
    "segoe ui", "arial", "helvetica", "helvetica neue",
    "inherit", "initial", "unset", "georgia", "times new roman",
})
NEUTRAL_BW = frozenset({"#FFFFFF", "#000000"})

ADOPTION_BRICKS: tuple[tuple[str, str, str], ...] = (
    ("astro_ui_package", "Paquet @shipglows/astro-ui", "@shipglows/astro-ui"),
    ("shared_tokens_a11y", "Tokens sémantiques & CSS A11y", "tokens.css + a11y.css"),
    ("shared_theme_engine", "Moteur de thème clair/sombre", "astro-ui/theme"),
    ("native_astro_fonts", "Polices natives Astro 7", "ShipGlowsFonts / fonts"),
    ("shared_icons", "Icônes partagées", "astro-ui/icons"),
    ("shared_ui_components", "Composants UI accessibles", "SkipLink / Callout / CTA / FAQ"),
    ("brand_governance_kit", "Kit de marque (planche/règles)", "visual-identity + planche"),
    ("drift_guard_configured", "Garde-fou dérive tokens", "design-system-drift.json"),
)

SURFACE_KEYS = (
    "--sg-surface", "--sg-color-background", "--surface", "--background", "--bg",
    "--color-bg", "--color-background", "--color-surface", "--canvas", "--site-bg",
    "--cg-semantic-color-workspace-canvas-dark", "--gc-surface-web-palette-ink",
    "--paper", "--papier", "--nuit", "--cream", "--color-white",
)
SURFACE_RAISED_KEYS = (
    "--sg-surface-raised", "--sg-color-surface-raised", "--surface-raised", "--card",
    "--card-bg", "--color-surface-raised", "--color-card", "--color-muted",
    "--surface-alt", "--bg-elevated", "--bg-secondary", "--surface-2",
)
TEXT_KEYS = (
    "--sg-text", "--sg-color-text", "--text", "--foreground", "--fg", "--ink",
    "--color-text", "--color-text-primary", "--color-foreground", "--color-ink",
    "--encre", "--creme", "--gc-surface-web-palette-text",
)
TEXT_MUTED_KEYS = (
    "--sg-text-muted", "--sg-color-text-muted", "--text-muted", "--muted-foreground",
    "--color-text-muted", "--color-text-secondary", "--color-muted-foreground",
    "--text-secondary", "--site-muted", "--gc-surface-web-palette-text-muted",
)
ACCENT_KEYS = (
    "--sg-accent", "--sg-color-action", "--accent", "--primary", "--brand",
    "--color-accent", "--color-primary", "--color-brand", "--link",
    "--color-link", "--secondary", "--gc-surface-web-palette-text-gold",
    "--cg-semantic-color-brand-logo-magenta",
)
BORDER_KEYS = (
    "--sg-border", "--sg-line", "--border", "--line", "--outline",
    "--color-border", "--color-line", "--border-subtle",
)


class UiAuditError(RuntimeError):
    def __init__(self, code: str, message: str, *, exit_code: int = 1) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.exit_code = exit_code


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _normalize_hex(raw: Any) -> str | None:
    if not isinstance(raw, str):
        return None
    stripped = raw.strip()
    m6 = HEX_6_RE.fullmatch(stripped)
    if m6:
        return f"#{m6.group(1).upper()}"
    m3 = HEX_3_RE.fullmatch(stripped)
    if m3:
        return "#" + "".join(ch * 2 for ch in m3.group(1)).upper()
    return None


def _hex_to_rgb(hex_color: str) -> tuple[int, int, int] | None:
    norm = _normalize_hex(hex_color)
    if not norm:
        return None
    return (int(norm[1:3], 16), int(norm[3:5], 16), int(norm[5:7], 16))


def relative_luminance(hex_color: str) -> float | None:
    rgb = _hex_to_rgb(hex_color)
    if rgb is None:
        return None

    def lin(v: int) -> float:
        c = v / 255.0
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    return 0.2126 * lin(rgb[0]) + 0.7152 * lin(rgb[1]) + 0.0722 * lin(rgb[2])


def wcag_contrast_ratio(fg: str, bg: str) -> float | None:
    l1 = relative_luminance(fg)
    l2 = relative_luminance(bg)
    if l1 is None or l2 is None:
        return None
    lighter = max(l1, l2)
    darker = min(l1, l2)
    return round((lighter + 0.05) / (darker + 0.05), 2)


def _is_dark_hex(hex_color: str | None) -> bool:
    if not hex_color:
        return False
    lum = relative_luminance(hex_color)
    return lum is not None and lum < 0.25


def _resolve_var(
    value: Any,
    token_map: dict[str, str],
    *,
    _depth: int = 0,
    _seen: frozenset[str] = frozenset(),
) -> str | None:
    if not isinstance(value, str):
        return None
    text = value.strip()
    if _depth >= 8:
        return text
    match = CSS_VAR_RE.fullmatch(text)
    if not match:
        return text
    var_name = match.group(1)
    fallback = match.group(2)
    if var_name in _seen:
        return fallback.strip() if fallback else None
    target = token_map.get(var_name)
    if target:
        resolved = _resolve_var(target, token_map, _depth=_depth + 1, _seen=_seen | {var_name})
        if resolved:
            return resolved
    if fallback:
        return _resolve_var(fallback, token_map, _depth=_depth + 1, _seen=_seen | {var_name})
    return None


def _extract_font_family(raw: Any) -> str | None:
    if isinstance(raw, list):
        for item in raw:
            fam = _extract_font_family(item)
            if fam:
                return fam
        return None
    if not isinstance(raw, str):
        return None
    cleaned = raw.strip()
    if not cleaned or re.match(r"^[0-9.]+\s*(?:px|rem|em|%)?$", cleaned, re.IGNORECASE):
        return None
    for part in cleaned.split(","):
        candidate = part.strip().strip("\"'").strip()
        if not candidate:
            continue
        low = candidate.lower()
        if low in GENERIC_FONT_FAMILIES or low.endswith("fallback"):
            continue
        if "(" in candidate or ")" in candidate or low.startswith("var("):
            continue
        if len(candidate) <= 80:
            return candidate
    return None


def _read_text_safe(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return ""


def _resolve_repo_and_site(target_path: Path) -> tuple[Path, Path]:
    resolved = target_path.resolve()
    if not resolved.exists() or not resolved.is_dir():
        raise UiAuditError("NOT_FOUND", f"Directory not found: {resolved}", exit_code=2)
    if resolved.name == "site" and (resolved / "package.json").is_file():
        return resolved.parent, resolved
    site_dir = resolved / "site"
    if site_dir.is_dir() and (site_dir / "package.json").is_file():
        return resolved, site_dir
    if (resolved / "package.json").is_file():
        return resolved, resolved
    raise UiAuditError("CONFIG_INVALID", f"No Astro site package.json found under: {resolved}", exit_code=2)


def _is_astro_site(site_dir: Path) -> bool:
    pkg_path = site_dir / "package.json"
    if not pkg_path.is_file():
        return False
    try:
        pkg = json.loads(pkg_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return False
    for section in ("dependencies", "devDependencies"):
        deps = pkg.get(section)
        if isinstance(deps, dict) and "astro" in deps:
            return True
    return False


def _iter_source_files(site_dir: Path) -> list[Path]:
    src_dir = site_dir / "src"
    if not src_dir.is_dir():
        return []
    files: list[Path] = []
    for root, dirs, names in os.walk(src_dir):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for name in names:
            p = Path(root) / name
            if p.suffix.lower() in TEXT_EXTS:
                files.append(p)
    return files


def _extract_css_tokens(site_dir: Path) -> tuple[dict[str, str], dict[str, str], list[str]]:
    root_map: dict[str, str] = {}
    explicit_light_map: dict[str, str] = {}
    dark_map: dict[str, str] = {}
    sources: list[str] = []

    style_dirs = [site_dir / "src" / "styles", site_dir / "src" / "assets" / "styles"]
    css_files: list[Path] = []
    for sdir in style_dirs:
        if sdir.is_dir():
            for p in sorted(sdir.rglob("*.css")):
                if not any(part in SKIP_DIRS for part in p.parts):
                    css_files.append(p)
    for extra in (site_dir / "src" / "index.css", site_dir / "src" / "global.css"):
        if extra.is_file() and extra not in css_files:
            css_files.append(extra)

    # Prioritize files with "token" in their name first, then globals, then others.
    css_files.sort(key=lambda p: (0 if "token" in p.name.lower() else 1 if "global" in p.name.lower() else 2, p.name.lower()))

    for css_path in css_files:
        text = _read_text_safe(css_path)
        if not text:
            continue
        # Remove CSS comments before parsing declarations.
        cleaned = re.sub(r"/\*[\s\S]*?\*/", "", text)
        rel = css_path.relative_to(site_dir).as_posix()
        found_any = False
        for block_match in CSS_BLOCK_RE.finditer(cleaned):
            selector = block_match.group(1).strip().lower()
            body = block_match.group(2)
            decls = CSS_DECL_RE.findall(body)
            if not decls:
                continue
            found_any = True
            parts = [part.strip() for part in selector.split(",") if part.strip()]
            is_dark_sel = any(
                re.fullmatch(
                    r"(?:(?::root|html|body)(?:\[data-(?:theme|mode)\s*=\s*['\"]?dark['\"]?\]|\.(?:dark|theme-dark))|\[data-(?:theme|mode)\s*=\s*['\"]?dark['\"]?\]|\.(?:dark|theme-dark))",
                    part,
                )
                for part in parts
            )
            is_explicit_light_sel = not is_dark_sel and any(
                re.fullmatch(
                    r"(?:(?::root|html|body)(?:\[data-(?:theme|mode)\s*=\s*['\"]?light['\"]?\]|\.(?:light|theme-light))|\[data-(?:theme|mode)\s*=\s*['\"]?light['\"]?\]|\.(?:light|theme-light))",
                    part,
                )
                for part in parts
            )
            is_root_sel = not is_dark_sel and not is_explicit_light_sel and any(
                re.fullmatch(r":root|html|@theme(?:\s+inline)?", part)
                for part in parts
            )
            target = (
                dark_map if is_dark_sel
                else explicit_light_map if is_explicit_light_sel
                else root_map if is_root_sel
                else None
            )
            if target is None:
                continue
            for key, value in decls:
                target.setdefault(key.strip(), value.strip())
        if found_any:
            sources.append(rel)

    if explicit_light_map:
        light_map = {**root_map, **explicit_light_map}
        root_surface = _pick_resolved_hex(root_map, {}, SURFACE_KEYS, role="surface", is_light=False)
        if _is_dark_hex(root_surface):
            dark_map = {**root_map, **dark_map}
    else:
        light_map = root_map

    return light_map, dark_map, sources


def _flatten_json_tokens(obj: Any, prefix: str = "", out: dict[str, Any] | None = None) -> dict[str, Any]:
    if out is None:
        out = {}
    if isinstance(obj, dict):
        if "$value" in obj:
            out[prefix] = obj["$value"]
            return out
        if "value" in obj and len(obj) <= 4:
            out[prefix] = obj["value"]
            return out
        for k, v in obj.items():
            if k.startswith("$"):
                continue
            nxt = f"{prefix}.{k}" if prefix else str(k)
            _flatten_json_tokens(v, nxt, out)
    return out


def _extract_json_tokens(repo_root: Path) -> tuple[list[str], str | None, str | None, list[str]]:
    colors: list[str] = []
    heading_font: str | None = None
    body_font: str | None = None
    sources: list[str] = []
    candidates: list[Path] = []
    for root_dir, dirs, names in os.walk(repo_root):
        rel_parts = Path(root_dir).relative_to(repo_root).parts
        if len(rel_parts) >= 4:
            dirs[:] = []
        else:
            dirs[:] = [d for d in dirs if d not in SKIP_DIRS and not d.startswith(".")]
        for name in names:
            low_name = name.lower()
            if "tokens" in low_name and low_name.endswith(".json") and "schema" not in low_name and "exception" not in low_name:
                candidates.append(Path(root_dir) / name)
    for path in sorted(candidates)[:4]:
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        flat = _flatten_json_tokens(payload)
        matched = False
        for key, val in flat.items():
            if isinstance(val, str):
                hx = _normalize_hex(val)
                if hx and hx not in NEUTRAL_BW and hx not in colors and len(colors) < 10:
                    colors.append(hx)
                    matched = True
                low_key = key.lower()
                if "font" in low_key and "size" not in low_key and "weight" not in low_key:
                    fam = _extract_font_family(val)
                    if fam:
                        if any(tok in low_key for tok in ("display", "heading", "title")) and not heading_font:
                            heading_font = fam
                            matched = True
                        elif any(tok in low_key for tok in ("body", "sans", "text")) and not body_font:
                            body_font = fam
                            matched = True
        if matched:
            sources.append(path.relative_to(repo_root).as_posix())
    return colors, heading_font, body_font, sources


def _pick_resolved_hex(
    token_map: dict[str, str],
    fallback_map: dict[str, str],
    keys: tuple[str, ...],
    *,
    role: str = "",
    is_light: bool = True,
) -> str | None:
    merged = {**fallback_map, **token_map}
    lower_map = {k.lower(): v for k, v in merged.items()}
    for key in keys:
        raw = lower_map.get(key.lower())
        if raw:
            resolved = _resolve_var(raw, merged)
            hx = _normalize_hex(resolved)
            if hx:
                return hx
    # Fuzzy pass on hyphen-delimited suffix roles, skipping component/wrong-role/wrong-mode tokens.
    component_markers = (
        "-btn-", "--btn-", "-button-", "--button-", "-badge-", "-monster-",
        "-terminal-", "-live-", "-link-", "-tooltip-", "-toast-", "-glow-",
    )
    non_text_markers = ("surface", "bg", "background", "border", "outline", "shadow", "underline")
    for k, v in token_map.items():
        lk = k.lower()
        if any(marker in lk for marker in component_markers):
            continue
        if is_light and ("-dark-" in lk or "_dark_" in lk):
            continue
        if role in ("text", "text_muted") and any(marker in lk for marker in non_text_markers):
            continue
        for key in keys:
            token_name = key.lstrip("-").lower()
            if lk.endswith("-" + token_name):
                hx = _normalize_hex(_resolve_var(v, merged))
                if hx:
                    return hx
    return None


def _extract_palette_metrics(palette: dict[str, str | None]) -> dict[str, float | None]:
    surface = palette.get("surface")
    text = palette.get("text")
    muted = palette.get("text_muted")
    accent = palette.get("accent")
    return {
        "text_on_surface": wcag_contrast_ratio(text, surface) if text and surface else None,
        "muted_on_surface": wcag_contrast_ratio(muted, surface) if muted and surface else None,
        "accent_on_surface": wcag_contrast_ratio(accent, surface) if accent and surface else None,
    }


def _find_brand_governance(repo_root: Path) -> dict[str, Any]:
    branding_docs = [
        repo_root / "shipglows_data" / "branding" / "branding.md",
        repo_root / "shipglows_data" / "business" / "branding.md",
    ]
    visual_identity = repo_root / "shipglows_data" / "branding" / "visual-identity.md"
    authority_docs = [
        repo_root / "shipglows_data" / "technical" / "design-system-authority.md",
        repo_root / "shipglows_data" / "technical" / "site" / "design-system-authority.md",
    ]
    drift_cfgs = [
        repo_root / ".shipglows" / "design-system-drift.json",
        repo_root / "shipglows_data" / "design-system" / "design-system-drift.json",
    ]
    sheet_paths: list[str] = []
    branding_dir = repo_root / "shipglows_data" / "branding"
    if branding_dir.is_dir():
        for p in sorted(branding_dir.rglob("*.html")):
            if "planche" in p.name.lower() or "brand" in p.name.lower():
                sheet_paths.append(p.relative_to(repo_root).as_posix())
    logo_paths: list[str] = []
    for base in (repo_root / "site" / "public", branding_dir / "assets"):
        if not base.is_dir():
            continue
        for p in sorted(base.rglob("*")):
            if not p.is_file():
                continue
            if p.suffix.lower() not in (".svg", ".png", ".webp"):
                continue
            if "logo" in p.name.lower() or "mark" in p.name.lower() or "brand" in p.parent.name.lower() or p.parent.name.lower() == "logo":
                logo_paths.append(p.relative_to(repo_root).as_posix())
                if len(logo_paths) >= 6:
                    break

    brand_doc_path = next((p for p in branding_docs if p.is_file()), None)
    authority_path = next((p for p in authority_docs if p.is_file()), None)
    drift_cfg_path = next((p for p in drift_cfgs if p.is_file()), None)

    return {
        "has_branding_doc": brand_doc_path is not None,
        "has_visual_identity": visual_identity.is_file(),
        "has_brand_sheet": bool(sheet_paths),
        "brand_sheet_paths": sheet_paths[:4],
        "has_design_system_authority": authority_path is not None,
        "has_drift_config": drift_cfg_path is not None,
        "drift_config_path": drift_cfg_path.relative_to(repo_root).as_posix() if drift_cfg_path else None,
        "logo_paths": logo_paths[:6],
        "branding_doc_text": _read_text_safe(brand_doc_path) if brand_doc_path else "",
    }


def _valid_site_url(candidate: str, *, allow_host: str | None = None) -> str | None:
    url = candidate.strip().rstrip("/")
    parsed = urlsplit(url)
    host = parsed.netloc.lower()
    if parsed.scheme not in ("http", "https") or not host:
        return None
    if any(h in host for h in ("example.com", "astro.build", "localhost", "127.0.0.1", "fonts.googleapis", "github.com", "schema.org")):
        return None
    if allow_host and allow_host not in host:
        return None
    return url


def _extract_site_url(site_dir: Path) -> str | None:
    site_name = site_dir.parent.name if site_dir.name.lower() == "site" else site_dir.name
    detected = detect_astro_site_url(site_dir, site_name=site_name)
    if detected:
        return detected
    # Also check sibling audit-metrics.v1.jsonl when present for known production URLs.
    repo_key = site_dir.parent.name.lower().replace("-", "").replace("_", "").replace("app", "")
    history_file = resolve_history_path().parent / "audit-metrics.v1.jsonl"
    if history_file.is_file() and repo_key:
        for line in _read_text_safe(history_file).splitlines():
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue
            url = str(rec.get("url") or "")
            host = urlsplit(url).netloc.lower()
            if repo_key in host.replace("-", "").replace(".", ""):
                valid = _valid_site_url(url)
                if valid:
                    return valid
    return None


def _run_drift_count(repo_root: Path, site_dir: Path, drift_cfg_rel: str | None) -> dict[str, Any]:
    rules: list[Any] = []
    if drift_cfg_rel:
        try:
            rules = drift_check.load_classification_rules(repo_root, drift_cfg_rel)
        except ValueError:
            rules = []
    files = [
        p
        for p in _iter_source_files(site_dir)
        if p.suffix.lower() in drift_check.EXTENSIONS
    ]
    defects = 0
    exceptions = 0
    brand_data = 0
    by_kind: dict[str, int] = {}
    for path in files[:250]:
        for finding in drift_check.scan_file(site_dir, path):
            rel_repo = path.relative_to(repo_root) if path.is_relative_to(repo_root) else finding.path
            finding.path = rel_repo
            classified = drift_check.classify_finding(finding, rules)
            if classified.classification == "defect":
                defects += 1
                by_kind[classified.kind] = by_kind.get(classified.kind, 0) + 1
            elif classified.classification == "accepted-exception":
                exceptions += 1
            else:
                brand_data += 1
    top_kinds = sorted(by_kind.items(), key=lambda kv: (-kv[1], kv[0]))[:4]
    return {
        "files_scanned": min(len(files), 250),
        "defects": defects,
        "accepted_exceptions": exceptions,
        "brand_data": brand_data,
        "top_kinds": [{"kind": k, "count": c} for k, c in top_kinds],
    }


def _discover_node_playwright_runtime() -> tuple[Path, Path]:
    cli = shutil.which("playwright")
    node = shutil.which("node")
    if not cli or not node:
        raise UiAuditError("DEPENDENCY_MISSING", "Local Node.js or Playwright CLI not found in PATH.")
    resolver = (
        "const fs=require('node:fs');const {createRequire}=require('node:module');"
        "const cli=fs.realpathSync(process.argv[1]);"
        "const text=fs.readFileSync(cli,'utf8');"
        "const target=(text.match(/^# cmd-shim-target=(.+)$/m)||[])[1]||cli;"
        "const requireFromCli=createRequire(target);"
        "for(const candidate of ['playwright/package.json','@playwright/test/package.json'])"
        "{try{process.stdout.write(requireFromCli.resolve(candidate));process.exit(0)}catch(_e){}}"
        "process.exit(1);"
    )
    try:
        completed = subprocess.run(
            [node, "-e", resolver, cli],
            check=False,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=10,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise UiAuditError("DEPENDENCY_MISSING", f"Could not resolve shared Playwright package: {exc}") from None
    pkg_json = Path(completed.stdout.strip()) if completed.returncode == 0 and completed.stdout.strip() else None
    if pkg_json is None or not pkg_json.is_file():
        raise UiAuditError("DEPENDENCY_MISSING", "Playwright CLI exists, but its Node package could not be resolved.")
    return Path(node).resolve(), pkg_json.resolve()


def run_playwright_ui_audit(url: str, *, timeout: float = 25.0) -> dict[str, Any]:
    node_path, package_json = _discover_node_playwright_runtime()
    helper = Path(__file__).with_name("shipglows_ui_audit_playwright.js").resolve()
    if not helper.is_file():
        raise UiAuditError("DEPENDENCY_MISSING", f"UI Playwright helper missing: {helper}")
    clean_env = dict(os.environ)
    for var in ("KERNEL_API_KEY", "KERNEL_PROFILE_NAME", "KERNEL_PROFILE_SAVE_CHANGES", "AGENT_BROWSER_PROVIDER", "SHIPGLOWS_BROWSE_PROVIDER"):
        clean_env.pop(var, None)
    timeout_ms = int(min(max(timeout * 1000, 5000), 25_000))
    try:
        completed = subprocess.run(
            [str(node_path), str(helper), str(package_json)],
            input=json.dumps({"url": url, "timeoutMs": timeout_ms}),
            env=clean_env,
            check=False,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=min(55.0, timeout + 25.0),
        )
    except subprocess.TimeoutExpired:
        return {"ok": False, "code": "network_timeout", "message": "Local UI browser audit timed out."}
    except OSError as exc:
        return {"ok": False, "code": "browser_error", "message": str(exc)[:200]}
    try:
        payload = json.loads(completed.stdout.strip())
    except json.JSONDecodeError:
        return {"ok": False, "code": "browser_error", "message": "Playwright UI helper returned invalid JSON."}
    if not isinstance(payload, dict):
        return {"ok": False, "code": "browser_error", "message": "Unexpected Playwright UI helper response."}
    return payload


def _extract_adoption_flags(
    repo_root: Path,
    site_dir: Path,
    gov: dict[str, Any],
    source_files: list[Path],
    astro_config_text: str,
) -> dict[str, bool]:
    pkg_text = _read_text_safe(site_dir / "package.json")
    has_astro_ui = "@shipglows/astro-ui" in pkg_text
    has_tokens_a11y = False
    has_theme = False
    has_fonts = bool(re.search(r"(?m)\bfonts\s*:", astro_config_text))
    has_icons = False
    has_ui_components = False
    has_skip_link = False
    has_reduced_motion = False
    has_focus_visible = False
    has_google_fonts = False

    for f in source_files:
        text = _read_text_safe(f)
        if not text:
            continue
        if "@shipglows/astro-ui/tokens" in text or "@shipglows/astro-ui/a11y.css" in text:
            has_tokens_a11y = True
        if re.search(r"@shipglows/astro-ui/theme|ThemeScript|ThemeToggle", text):
            has_theme = True
        if "ShipGlowsFonts" in text or "@shipglows/astro-ui/fonts" in text:
            has_fonts = True
        if "@shipglows/astro-ui/icons" in text:
            has_icons = True
        if re.search(r"@shipglows/astro-ui/components/", text):
            has_ui_components = True
        if re.search(r"skip-to-content|skip-link|SkipLink|aller au contenu|skip to content|skip to main|#main-content", text, re.IGNORECASE):
            has_skip_link = True
        if "prefers-reduced-motion" in text:
            has_reduced_motion = True
        if "focus-visible" in text:
            has_focus_visible = True
        if "fonts.googleapis.com" in text or "fonts.gstatic.com" in text:
            has_google_fonts = True

    return {
        "astro_ui_package": has_astro_ui,
        "shared_tokens_a11y": has_tokens_a11y,
        "shared_theme_engine": has_theme,
        "native_astro_fonts": has_fonts,
        "shared_icons": has_icons,
        "shared_ui_components": has_ui_components,
        "brand_governance_kit": bool(gov["has_visual_identity"] or gov["has_brand_sheet"]),
        "drift_guard_configured": bool(gov["has_drift_config"]),
        "static_skip_link": has_skip_link,
        "static_reduced_motion": has_reduced_motion,
        "static_focus_visible": has_focus_visible,
        "static_google_fonts": has_google_fonts,
    }


def _score_and_insight(report: dict[str, Any]) -> tuple[int, bool, list[str], str]:
    score = 100
    issues: list[str] = []
    live = report.get("live")
    a11y = report.get("static_a11y", {})
    gov = report.get("governance", {})
    drift = report.get("drift", {})

    if isinstance(live, dict) and live.get("ok"):
        light_fail = int((live.get("light") or {}).get("contrastFailed") or 0)
        dark_fail = int((live.get("dark") or {}).get("contrastFailed") or 0)
        total_contrast_fail = light_fail + dark_fail
        if total_contrast_fail > 0:
            score -= min(28, 6 + total_contrast_fail * 2)
            issues.append(f"{total_contrast_fail} contraste(s) texte sous le seuil WCAG AA")

        small_24 = int(live.get("smallTargets24") or 0)
        small_44 = int(live.get("smallTargets44") or 0)
        if small_24 > 0:
            score -= min(20, 6 + small_24 * 3)
            issues.append(f"{small_24} cible(s) tactile(s) < 24px sur mobile")
        elif small_44 >= 4:
            score -= min(10, small_44)
            issues.append(f"{small_44} cible(s) mobile(s) < 44px")

        sweep = live.get("responsiveSweep")
        if isinstance(sweep, list) and sweep:
            ov_entries = [v for v in sweep if isinstance(v, dict) and int(v.get("overflowPx") or 0) > 2]
            if ov_entries:
                ov_widths = [int(v.get("width") or 0) for v in ov_entries]
                max_ov = max(int(v.get("overflowPx") or 0) for v in ov_entries)
                score -= 10 if len(ov_widths) == 1 else 14
                widths_label = ", ".join(f"{w}px" for w in ov_widths)
                issues.append(f"Débordement horizontal ({widths_label}, max {max_ov}px)")
            clipped_total = sum(int(v.get("clippedCount") or 0) for v in sweep if isinstance(v, dict))
            if clipped_total > 0:
                score -= min(10, 4 + clipped_total * 2)
                issues.append(f"{clipped_total} élément(s) coupé(s) sur le balayage multi-tailles")
            if live.get("desktopNavWrapped"):
                score -= 4
                issues.append("Navigation d’en-tête sur plusieurs lignes sur écran large")
        elif int(live.get("mobileOverflowPx") or 0) > 2:
            score -= 10
            issues.append(f"Débordement horizontal mobile ({live['mobileOverflowPx']}px)")
        if not live.get("hasSkipLink"):
            score -= 6
            issues.append("Lien d’évitement clavier absent")
        if int(live.get("imagesMissingAlt") or 0) > 0:
            score -= min(10, int(live["imagesMissingAlt"]) * 3)
            issues.append(f"{live['imagesMissingAlt']} image(s) sans texte alternatif")
        if int(live.get("unlabeledControls") or 0) > 0:
            score -= min(10, int(live["unlabeledControls"]) * 3)
            issues.append(f"{live['unlabeledControls']} bouton(s)/lien(s) sans nom accessible")
        if live.get("googleFontsDetected"):
            score -= 8
            issues.append("Google Fonts externe actif")
        if not live.get("hasReducedMotionCss"):
            score -= 5
            issues.append("Mouvement réduit non détecté en CSS")
        if int(live.get("focusChecked") or 0) > 0 and int(live.get("focusVisible") or 0) < int(live.get("focusChecked") or 0):
            score -= 6
            issues.append("Focus clavier invisible sur certains contrôles")
    else:
        if not a11y.get("skip_link"):
            score -= 6
            issues.append("Lien d’évitement clavier absent (statique)")
        if not a11y.get("reduced_motion"):
            score -= 5
            issues.append("Préférence mouvement réduit absente (statique)")
        if not a11y.get("focus_visible"):
            score -= 5
            issues.append("Styles focus-visible absents (statique)")
        if a11y.get("google_fonts"):
            score -= 8
            issues.append("Google Fonts externe détecté dans le code")

    if not gov.get("has_design_system_authority"):
        score -= 10
        issues.append("Autorité design-system manquante")
    if not gov.get("has_brand_sheet") and not gov.get("has_visual_identity"):
        score -= 6
        issues.append("Planche de marque ou fiche d’identité absente")

    defects = int(drift.get("defects") or 0)
    if defects > 25:
        score -= min(12, 4 + defects // 20)
        issues.append(f"{defects} valeur(s) visuelle(s) en dur hors tokens")

    fav = report.get("favicon") or {}
    placeholders = fav.get("stock_placeholders") or []
    is_stock_priority = False
    if placeholders:
        score -= 10
        is_stock_priority = True
        issues.append(f"Icône par défaut Flutter/Vite détectée ({len(placeholders)} fichier(s))")
    elif fav and not fav.get("has_real_favicon"):
        score -= 6
        issues.append("Favicon de marque manquant")

    score = max(0, min(100, score))
    is_priority = is_stock_priority or score < 75 or (isinstance(live, dict) and live.get("ok") and (int(live.get("smallTargets24") or 0) > 0 or int((live.get("light") or {}).get("contrastFailed") or 0) > 0))
    if not issues:
        insight = "Identité lisible et garde-fous d’accessibilité présents."
    else:
        insight = "Priorité : " + " ; ".join(issues[:2]) + "."
    return score, bool(is_priority), issues, insight


def audit_site(
    target_path: Path,
    *,
    url_override: str | None = None,
    live: bool = False,
    live_runner: Any | None = None,
) -> dict[str, Any]:
    repo_root, site_dir = _resolve_repo_and_site(target_path)
    source_files = _iter_source_files(site_dir)
    astro_config_text = ""
    for cfg_name in ASTRO_CONFIG_NAMES:
        cfg_path = site_dir / cfg_name
        if cfg_path.is_file():
            astro_config_text = _read_text_safe(cfg_path)
            break

    gov = _find_brand_governance(repo_root)
    light_css, dark_css, css_sources = _extract_css_tokens(site_dir)
    json_colors, json_heading, json_body, json_sources = _extract_json_tokens(repo_root)

    light_palette: dict[str, str | None] = {
        "surface": _pick_resolved_hex(light_css, {}, SURFACE_KEYS, role="surface", is_light=True),
        "surface_raised": _pick_resolved_hex(light_css, {}, SURFACE_RAISED_KEYS, role="surface_raised", is_light=True),
        "text": _pick_resolved_hex(light_css, {}, TEXT_KEYS, role="text", is_light=True),
        "text_muted": _pick_resolved_hex(light_css, {}, TEXT_MUTED_KEYS, role="text_muted", is_light=True),
        "accent": _pick_resolved_hex(light_css, {}, ACCENT_KEYS, role="accent", is_light=True),
        "border": _pick_resolved_hex(light_css, {}, BORDER_KEYS, role="border", is_light=True),
    }
    dark_palette: dict[str, str | None] = {
        "surface": _pick_resolved_hex(dark_css, {}, SURFACE_KEYS, role="surface", is_light=False),
        "surface_raised": _pick_resolved_hex(dark_css, {}, SURFACE_RAISED_KEYS, role="surface_raised", is_light=False),
        "text": _pick_resolved_hex(dark_css, {}, TEXT_KEYS, role="text", is_light=False),
        "text_muted": _pick_resolved_hex(dark_css, {}, TEXT_MUTED_KEYS, role="text_muted", is_light=False),
        "accent": _pick_resolved_hex(dark_css, {}, ACCENT_KEYS, role="accent", is_light=False),
        "border": _pick_resolved_hex(dark_css, {}, BORDER_KEYS, role="border", is_light=False),
    }

    # If the CSS default palette is dark (e.g. GoCharbon), swap into dark_palette.
    if _is_dark_hex(light_palette.get("surface")) and not dark_palette.get("surface"):
        dark_palette = dict(light_palette)
        light_palette = {k: None for k in light_palette}

    # Deduplicated primary swatches for the compact color strip in the Flutter radar.
    swatches: list[str] = []
    for candidate in (
        list(light_palette.values())
        + list(dark_palette.values())
        + json_colors
        + HEX_IN_TEXT_RE.findall(gov["branding_doc_text"])[:6]
    ):
        hx = _normalize_hex(candidate)
        if hx and hx not in swatches:
            swatches.append(hx)
        if len(swatches) >= 8:
            break

    # Fonts from CSS vars or JSON tokens
    font_heading = json_heading
    font_body = json_body
    font_mono: str | None = None
    merged_css = {**dark_css, **light_css}
    lower_css = {k.lower(): v for k, v in merged_css.items()}
    for key in (
        "--sg-font-display", "--font-display", "--font-heading", "--font-title",
        "--site-font-display", "--site-font-heading", "--font-family-display",
        "--gc-primitive-font-family-display",
    ):
        if not font_heading and key in lower_css:
            font_heading = _extract_font_family(_resolve_var(lower_css[key], merged_css))
    for key in (
        "--sg-font-sans", "--font-body", "--font-sans",
        "--font-family-body", "--font-family-sans", "--site-font-body", "--site-font-sans",
        "--gc-primitive-font-family-body", "--cg-semantic-typography-body-family",
    ):
        if not font_body and key in lower_css:
            font_body = _extract_font_family(_resolve_var(lower_css[key], merged_css))
    for key in ("--sg-font-mono", "--font-mono", "--font-code", "--font-family-code", "--font-family-mono"):
        if not font_mono and key in lower_css:
            font_mono = _extract_font_family(_resolve_var(lower_css[key], merged_css))

    site_url = url_override or _extract_site_url(site_dir)
    live_result: dict[str, Any] | None = None
    if live and site_url:
        runner = live_runner or run_playwright_ui_audit
        raw_live = runner(site_url)
        if isinstance(raw_live, dict):
            live_result = raw_live
            if live_result.get("ok"):
                live_light = live_result.get("light") or {}
                live_dark = live_result.get("dark") or {}
                for k in ("surface", "text", "accent", "border"):
                    if not light_palette.get(k) and _normalize_hex(live_light.get(k)):
                        light_palette[k] = _normalize_hex(live_light.get(k))
                    if live_result.get("hasDarkShift") and not dark_palette.get(k) and _normalize_hex(live_dark.get(k)):
                        dark_palette[k] = _normalize_hex(live_dark.get(k))
                if not font_heading and live_light.get("fontHeading"):
                    font_heading = str(live_light["fontHeading"])
                if not font_body and live_light.get("fontBody"):
                    font_body = str(live_light["fontBody"])
                for hx in (
                    live_light.get("surface"),
                    live_light.get("text"),
                    live_light.get("accent"),
                    live_dark.get("surface") if live_result.get("hasDarkShift") else None,
                ):
                    norm = _normalize_hex(hx)
                    if norm and norm not in swatches and len(swatches) < 8:
                        swatches.append(norm)

    adoption_flags = _extract_adoption_flags(repo_root, site_dir, gov, source_files, astro_config_text)
    drift = _run_drift_count(repo_root, site_dir, gov["drift_config_path"])
    fav_full = audit_project_favicon(repo_root)
    favicon_summary = {
        "status": fav_full["status"],
        "has_real_favicon": fav_full["has_real_favicon"],
        "has_canonical_master": fav_full["has_canonical_master"],
        "master_path": fav_full["master_path"],
        "resolved_path": fav_full["resolved_path"],
        "stock_placeholders": fav_full["stock_placeholders"],
        "findings": fav_full["findings"],
    }

    brand_payload = {
        "name": repo_root.name,
        "url": site_url,
        "light_palette": light_palette,
        "dark_palette": dark_palette,
        "light_contrast": _extract_palette_metrics(light_palette),
        "dark_contrast": _extract_palette_metrics(dark_palette),
        "primary_colors": swatches,
        "font_heading": font_heading,
        "font_body": font_body,
        "font_mono": font_mono,
        "supports_dark_mode": bool(
            dark_palette.get("surface") or (isinstance(live_result, dict) and live_result.get("hasDarkShift"))
        ),
        "has_theme_toggle": adoption_flags["shared_theme_engine"],
        "logo_paths": gov["logo_paths"],
        "sources": css_sources[:4] + json_sources[:3],
    }

    report: dict[str, Any] = {
        "schema": UI_AUDIT_SCHEMA,
        "audited_at": _utc_now_iso(),
        "name": repo_root.name,
        "url": site_url,
        "brand": brand_payload,
        "governance": {
            "has_branding_doc": gov["has_branding_doc"],
            "has_visual_identity": gov["has_visual_identity"],
            "has_brand_sheet": gov["has_brand_sheet"],
            "brand_sheet_paths": gov["brand_sheet_paths"],
            "has_design_system_authority": gov["has_design_system_authority"],
            "has_drift_config": gov["has_drift_config"],
        },
        "static_a11y": {
            "skip_link": adoption_flags["static_skip_link"],
            "reduced_motion": adoption_flags["static_reduced_motion"],
            "focus_visible": adoption_flags["static_focus_visible"],
            "google_fonts": adoption_flags["static_google_fonts"],
        },
        "adoption": {key: bool(adoption_flags[key]) for key, _, _ in ADOPTION_BRICKS},
        "drift": drift,
        "favicon": favicon_summary,
        "live": live_result,
    }
    score, is_priority, issues, insight = _score_and_insight(report)
    report["health_score"] = score
    report["is_priority"] = is_priority
    report["priority_issues"] = issues
    report["insight"] = insight
    return report


def _discover_astro_repos(workspace: Path, max_sites: int) -> list[Path]:
    repos: list[Path] = []
    for entry in sorted(workspace.iterdir(), key=lambda p: p.name.lower()):
        if not entry.is_dir() or entry.name.startswith(".") or entry.name in SKIP_DIRS:
            continue
        site_dir = entry / "site"
        if site_dir.is_dir() and _is_astro_site(site_dir):
            repos.append(entry)
        if len(repos) >= max_sites:
            break
    return repos


def _build_adoption_matrix(reports: list[dict[str, Any]]) -> list[dict[str, Any]]:
    total = len(reports)
    matrix: list[dict[str, Any]] = []
    for key, label, target_label in ADOPTION_BRICKS:
        adopted_sites = [r["name"] for r in reports if (r.get("adoption") or {}).get(key)]
        custom_sites = [r["name"] for r in reports if not (r.get("adoption") or {}).get(key)]
        adopted_count = len(adopted_sites)
        matrix.append({
            "key": key,
            "label": label,
            "target_label": target_label,
            "adopted_count": adopted_count,
            "custom_count": len(custom_sites),
            "total_sites": total,
            "adoption_ratio": round(adopted_count / total, 3) if total else 0.0,
            "adopted_sites": adopted_sites,
            "custom_sites": custom_sites,
        })
    return matrix


def audit_portfolio(
    paths: list[Path],
    *,
    workspace: Path | None = None,
    max_sites: int = 14,
    live: bool = False,
    live_runner: Any | None = None,
) -> dict[str, Any]:
    capped = max(1, min(MAX_PORTFOLIO_SITES_CAP, int(max_sites)))
    targets = list(paths[:capped])
    if not targets and workspace is not None:
        targets = _discover_astro_repos(workspace.resolve(), capped)
    if not targets:
        raise UiAuditError("NOT_FOUND", "No Astro repositories found to audit.", exit_code=2)

    reports: list[dict[str, Any]] = []
    errors: list[dict[str, str]] = []
    for target in targets:
        try:
            reports.append(audit_site(target, live=live, live_runner=live_runner))
        except UiAuditError as exc:
            errors.append({"name": target.name, "code": exc.code, "message": exc.message})

    # Worst-first ordering so Diane sees top priorities immediately.
    reports.sort(key=lambda r: (int(r.get("health_score") or 0), r.get("name") or ""))

    sites_count = len(reports)
    avg_score = round(sum(int(r.get("health_score") or 0) for r in reports) / sites_count) if sites_count else 0
    live_sites = [r for r in reports if isinstance(r.get("live"), dict) and r["live"].get("ok")]
    contrast_failures = sum(
        int((r["live"].get("light") or {}).get("contrastFailed") or 0)
        + int((r["live"].get("dark") or {}).get("contrastFailed") or 0)
        for r in live_sites
    )
    small_targets_24 = sum(int(r["live"].get("smallTargets24") or 0) for r in live_sites)
    small_targets_44 = sum(int(r["live"].get("smallTargets44") or 0) for r in live_sites)
    contrast_clean_sites = sum(
        1
        for r in live_sites
        if int((r["live"].get("light") or {}).get("contrastFailed") or 0)
        + int((r["live"].get("dark") or {}).get("contrastFailed") or 0)
        == 0
    )
    brand_sheets_count = sum(1 for r in reports if (r.get("governance") or {}).get("has_brand_sheet"))
    authority_count = sum(1 for r in reports if (r.get("governance") or {}).get("has_design_system_authority"))
    total_drift_defects = sum(int((r.get("drift") or {}).get("defects") or 0) for r in reports)
    priority_sites_count = sum(1 for r in reports if r.get("is_priority"))

    return {
        "schema": UI_PORTFOLIO_SCHEMA,
        "audited_at": _utc_now_iso(),
        "live_enabled": bool(live),
        "totals": {
            "sites_count": sites_count,
            "live_sites_count": len(live_sites),
            "average_health_score": avg_score,
            "priority_sites_count": priority_sites_count,
            "contrast_clean_sites": contrast_clean_sites,
            "contrast_failures": contrast_failures,
            "small_targets_24": small_targets_24,
            "small_targets_44": small_targets_44,
            "brand_sheets_count": brand_sheets_count,
            "authority_count": authority_count,
            "drift_defects": total_drift_defects,
        },
        "sites": reports,
        "adoption_matrix": _build_adoption_matrix(reports),
        "errors": errors,
    }


def resolve_history_path(override: str | None = None) -> Path:
    if override and override.strip():
        return Path(override.strip()).expanduser().resolve()
    env_path = os.environ.get(UI_AUDIT_HISTORY_ENV, "").strip()
    if env_path:
        return Path(env_path).expanduser().resolve()
    if os.name == "nt":
        local_app_data = os.environ.get("LOCALAPPDATA", "").strip()
        if local_app_data:
            return Path(local_app_data) / "ShipGlows" / "AuditHistory" / UI_AUDIT_HISTORY_FILENAME
    xdg_state = os.environ.get("XDG_STATE_HOME", "").strip()
    if xdg_state:
        return Path(xdg_state) / "shipglows" / "audit-history" / UI_AUDIT_HISTORY_FILENAME
    return Path.home() / ".local" / "state" / "shipglows" / "audit-history" / UI_AUDIT_HISTORY_FILENAME


def save_snapshot_atomic(payload: dict[str, Any], dest: Path) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".ui-audit-", suffix=".tmp", dir=str(dest.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, ensure_ascii=False, indent=2)
        os.replace(tmp_name, dest)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise
    return dest


def render_brand_sheet_html(report: dict[str, Any]) -> str:
    brand = report["brand"]
    name = str(brand["name"])
    swatches_html = ""
    for mode_label, pal, contrast in (
        ("Mode clair", brand.get("light_palette") or {}, brand.get("light_contrast") or {}),
        ("Mode sombre", brand.get("dark_palette") or {}, brand.get("dark_contrast") or {}),
    ):
        entries = [(k, v) for k, v in pal.items() if v]
        if not entries:
            continue
        surface = pal.get("surface") or ("#0F172A" if "sombre" in mode_label else "#FFFFFF")
        fg = "#F8FAFC" if _is_dark_hex(surface) else "#111827"
        cards = []
        for role, hx in entries:
            ratio = wcag_contrast_ratio(fg, hx) or 1.0
            ink = "#111827" if (relative_luminance(hx) or 0.0) > 0.35 else "#FFFFFF"
            cards.append(
                f'<div class="sw" style="background:{html.escape(hx)};color:{html.escape(ink)}">'
                f"<strong>{html.escape(role)}</strong><span>{html.escape(hx)}</span>"
                f"<span>{ratio:.2f}:1</span></div>"
            )
        summary = " · ".join(
            f"{k}: {v:.2f}:1" for k, v in contrast.items() if isinstance(v, (int, float))
        )
        swatches_html += (
            f'<section class="mode" style="background:{html.escape(surface)};color:{html.escape(fg)}">'
            f"<h2>{html.escape(mode_label)}</h2>"
            f'<div class="grid">{"".join(cards)}</div>'
            + (f'<p class="meta">{html.escape(summary)}</p>' if summary else "")
            + "</section>"
        )
    if not swatches_html and brand.get("primary_colors"):
        cards = []
        for hx in brand["primary_colors"]:
            ink = "#111827" if (relative_luminance(hx) or 0.0) > 0.35 else "#FFFFFF"
            cards.append(f'<div class="sw" style="background:{html.escape(hx)};color:{html.escape(ink)}"><span>{html.escape(hx)}</span></div>')
        swatches_html = f'<section class="mode"><h2>Couleurs détectées</h2><div class="grid">{"".join(cards)}</div></section>'

    fonts_list = []
    for role, val in (("Titres", brand.get("font_heading")), ("Texte", brand.get("font_body")), ("Code", brand.get("font_mono"))):
        if val:
            fonts_list.append(f"<li><strong>{role} :</strong> {html.escape(str(val))}</li>")

    return f"""<!doctype html>
<html lang="fr">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<meta name="robots" content="noindex" />
<title>{html.escape(name)} — Planche de marque</title>
<style>
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; font-family: Inter, system-ui, sans-serif; background: #f8fafc; color: #0f172a; }}
  main {{ max-width: 960px; margin: 0 auto; padding: 32px 20px 56px; display: grid; gap: 20px; }}
  h1, h2 {{ margin: 0 0 10px; }}
  .mode {{ border: 1px solid #cbd5e1; border-radius: 16px; padding: 16px; break-inside: avoid; }}
  .grid {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(140px, 1fr)); gap: 10px; }}
  .sw {{ border-radius: 10px; padding: 12px; min-height: 84px; display: flex; flex-direction: column; justify-content: flex-end; gap: 2px; border: 1px solid rgba(127,127,127,.25); font-size: 13px; }}
  .meta {{ font-size: 13px; opacity: .88; margin: 12px 0 0; }}
  @media print {{ body {{ background: #fff; }} main {{ max-width: none; padding: 0; }} }}
</style>
</head>
<body>
<main>
  <header>
    <h1>{html.escape(name)} — Planche de marque</h1>
    <p class="meta">Généré le {html.escape(str(report["audited_at"]))} · Score UI &amp; A11y : {int(report["health_score"])}/100</p>
  </header>
  {swatches_html}
  <section class="mode" style="background:#fff;color:#0f172a">
    <h2>Typographie</h2>
    <ul>{"".join(fonts_list) if fonts_list else "<li>Non détectée</li>"}</ul>
  </section>
</main>
</body>
</html>
"""


def _render_markdown_portfolio(payload: dict[str, Any]) -> str:
    t = payload["totals"]
    lines = [
        "# Radar Interface, Branding & Accessibilité",
        "",
        f"- Date : {payload['audited_at']}",
        f"- Sites audités : {t['sites_count']} (dont {t['live_sites_count']} mesurés en direct)",
        f"- Score moyen : {t['average_health_score']}/100 · À durcir : {t['priority_sites_count']}",
        f"- Contrastes WCAG AA : {t['contrast_clean_sites']}/{t['live_sites_count']} sites propres · {t['contrast_failures']} échec(s)",
        f"- Cibles tactiles mobiles : {t['small_targets_24']} (<24px) · {t['small_targets_44']} (<44px)",
        f"- Gouvernance marque : {t['authority_count']}/{t['sites_count']} autorités · {t['brand_sheets_count']} planche(s) · {t['drift_defects']} valeur(s) hors tokens",
        "",
        "| Site | Score | Polices | Contrastes (C/S) | Cibles <24/<44 | Dérive | Planche | Insight |",
        "| --- | ---: | --- | --- | --- | ---: | --- | --- |",
    ]
    for s in payload["sites"]:
        b = s["brand"]
        fonts = " / ".join(filter(None, [b.get("font_heading"), b.get("font_body")])) or "—"
        live = s.get("live")
        if isinstance(live, dict) and live.get("ok"):
            lc = int((live.get("light") or {}).get("contrastFailed") or 0)
            dc = int((live.get("dark") or {}).get("contrastFailed") or 0)
            contrast_cell = f"{lc} / {dc}"
            targets_cell = f"{int(live.get('smallTargets24') or 0)} / {int(live.get('smallTargets44') or 0)}"
        else:
            contrast_cell = "n/a"
            targets_cell = "n/a"
        planche = "oui" if s["governance"].get("has_brand_sheet") else "non"
        lines.append(
            f"| {s['name']} | {s['health_score']} | {fonts} | {contrast_cell} | {targets_cell} | {s['drift']['defects']} | {planche} | {s['insight']} |"
        )
    lines.extend(["", "## Adoption `@shipglows/astro-ui`", ""])
    for item in payload["adoption_matrix"]:
        lines.append(
            f"- **{item['label']}** : {item['adopted_count']}/{item['total_sites']} ({round(item['adoption_ratio'] * 100)}%)"
        )
    return "\n".join(lines) + "\n"


def _render_markdown_site(report: dict[str, Any]) -> str:
    b = report["brand"]
    fav = report.get("favicon") or {}
    fav_placeholders = len(fav.get("stock_placeholders") or [])
    fav_label = (
        f"{fav.get('status', 'n/a')} ({fav.get('master_path') or fav.get('resolved_path') or 'absent'}"
        + (f", {fav_placeholders} icône(s) par défaut" if fav_placeholders else "")
        + ")"
    )
    lines = [
        f"# Audit UI, Branding & A11y — {report['name']}",
        "",
        f"- Score : {report['health_score']}/100 ({'à durcir' if report['is_priority'] else 'sain'})",
        f"- Couleurs détectées : {', '.join(b.get('primary_colors') or []) or 'aucune'}",
        f"- Polices : {b.get('font_heading') or '—'} / {b.get('font_body') or '—'}",
        f"- Favicon : {fav_label}",
        f"- Dérive hors tokens : {report['drift']['defects']} défaut(s)",
        f"- Insight : {report['insight']}",
    ]
    live = report.get("live")
    if isinstance(live, dict) and live.get("ok") and isinstance(live.get("responsiveSweep"), list) and live["responsiveSweep"]:
        sweep = [v for v in live["responsiveSweep"] if isinstance(v, dict)]
        ov_widths = [f"{int(v.get('width') or 0)}px" for v in sweep if int(v.get("overflowPx") or 0) > 2]
        clipped_total = sum(int(v.get("clippedCount") or 0) for v in sweep)
        nav_wrap = bool(live.get("desktopNavWrapped"))
        if not ov_widths and clipped_total == 0 and not nav_wrap:
            resp_summary = "propre"
        else:
            parts: list[str] = []
            if ov_widths:
                parts.append(f"débordement ({', '.join(ov_widths)})")
            if clipped_total > 0:
                parts.append(f"{clipped_total} élément(s) coupé(s)")
            if nav_wrap:
                parts.append("en-tête sur plusieurs lignes")
            resp_summary = " ; ".join(parts)
        lines.append(f"- Responsive (320/390/768/1024/1366px) : {resp_summary}")
    if report["priority_issues"]:
        lines.append("")
        lines.append("## Points à traiter")
        for issue in report["priority_issues"]:
            lines.append(f"- {issue}")
    return "\n".join(lines) + "\n"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    p_site = sub.add_parser("site", help="Audit one Astro repository.")
    p_site.add_argument("path")
    p_site.add_argument("--url", default=None)
    p_site.add_argument("--live", action=argparse.BooleanOptionalAction, default=False)
    p_site.add_argument("--format", choices=("json", "markdown"), default="json")
    p_site.add_argument("--no-save", action="store_true")

    p_port = sub.add_parser("portfolio", help="Audit a portfolio of Astro repositories.")
    p_port.add_argument("paths", nargs="*")
    p_port.add_argument("--workspace", default=None)
    p_port.add_argument("--max-sites", type=int, default=14)
    p_port.add_argument("--live", action=argparse.BooleanOptionalAction, default=False)
    p_port.add_argument("--format", choices=("json", "markdown"), default="json")
    p_port.add_argument("--save", action="store_true", help="Persist the portfolio snapshot.")
    p_port.add_argument("--no-save", action="store_true", help=argparse.SUPPRESS)

    p_sheet = sub.add_parser("brand-sheet", help="Render a standalone printable HTML brand sheet.")
    p_sheet.add_argument("path")
    p_sheet.add_argument("--out", default=None)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "site":
            report = audit_site(Path(args.path), url_override=args.url, live=bool(args.live))
            if args.format == "markdown":
                print(_render_markdown_site(report))
            else:
                print(json.dumps(report, ensure_ascii=False, indent=2))
            return 0

        if args.command == "portfolio":
            workspace = Path(args.workspace) if args.workspace else None
            payload = audit_portfolio(
                [Path(p) for p in args.paths],
                workspace=workspace,
                max_sites=args.max_sites,
                live=bool(args.live),
            )
            if args.save and not args.no_save:
                save_snapshot_atomic(payload, resolve_history_path())
            if args.format == "markdown":
                print(_render_markdown_portfolio(payload))
            else:
                print(json.dumps(payload, ensure_ascii=False, indent=2))
            return 0

        if args.command == "brand-sheet":
            report = audit_site(Path(args.path), live=False)
            rendered = render_brand_sheet_html(report)
            if args.out:
                out_path = Path(args.out).resolve()
                out_path.parent.mkdir(parents=True, exist_ok=True)
                out_path.write_text(rendered, encoding="utf-8")
                print(str(out_path))
            else:
                print(rendered)
            return 0
    except UiAuditError as exc:
        print(json.dumps({"ok": False, "error": {"code": exc.code, "message": exc.message}}), file=sys.stderr)
        return exc.exit_code
    return 0


if __name__ == "__main__":
    sys.exit(main())
