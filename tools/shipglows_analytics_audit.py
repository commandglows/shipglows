#!/usr/bin/env python3
"""Deterministic, read-only audience measurement & CNIL compliance audit CLI (100% Python stdlib).

Audits one Astro site (`site <path>`) or a portfolio of repos (`portfolio [paths...] --workspace <dir>`)
directly from repository source files, package.json, astro.config.*, vercel.json, and privacy pages.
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
from urllib.parse import urlsplit

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from shipglows_astro_site_meta import (  # noqa: E402
    has_vercel_adapter_web_analytics,
    is_public_html_vercel_source,
    iter_vercel_configs,
)
from shipglows_http import load_contract_bridge  # noqa: E402

AUDIT_SCHEMA = "shipglows-analytics-audit/v1"
PORTFOLIO_SCHEMA = "shipglows-analytics-portfolio-audit/v1"
ANALYTICS_AUDIT_HISTORY_ENV = "SHIPGLOWS_ANALYTICS_AUDIT_HISTORY_PATH"
ANALYTICS_AUDIT_HISTORY_FILENAME = "analytics-audit.v1.json"
DEFAULT_ANALYTICS_ENDPOINT = "https://api.contentglows.com"
MAX_PORTFOLIO_SITES_CAP = 30

SKIP_DIRS = frozenset({"node_modules", ".astro", "dist", ".git", ".vercel", "public", "content"})
CODE_EXTS = frozenset({".astro", ".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".html"})

ADOPTION_BRICKS: tuple[tuple[str, str, str], ...] = (
    ("shared_tracker", "Mesure CNIL partagée", "<Analytics />"),
    ("opt_out_button", "Bouton d’opposition", "<AnalyticsOptOut />"),
    ("shared_privacy_notice", "Notice CNIL partagée", "<AnalyticsPrivacyNotice />"),
    ("no_third_party_tracker", "Sans tracker tiers non exempté", "0 script tiers (onthe.io…)"),
    ("no_legacy_sjs", "Sans ancien script /a/s.js", "Remplacé par /a/collect"),
    ("csp_ready", "CSP prête pour la collecte", "api.contentglows.com"),
    ("checkout_attribution", "Attribution des achats", "data-sg-checkout"),
    ("build_gate", "Garde-fou post-build", "shipglowsAnalyticsGate()"),
)

HTML_COMMENT_RE = re.compile(r"<!--[\s\S]*?-->")
BLOCK_COMMENT_RE = re.compile(r"/\*[\s\S]*?\*/")
LINE_COMMENT_RE = re.compile(r"^\s*//.*$", re.MULTILINE)

TEST_PATH_RE = re.compile(r"(?:^|/)(?:tests|__tests__)/|\.(?:test|spec)\.[a-z0-9]+$|(?:^|/)test_[^/]+$", re.I)
PRIVACY_PAGE_RE = re.compile(r"(?:^|/)src/pages/.*(?:privacy|confidentialit)", re.I)

SG_ANALYTICS_RE = re.compile(
    r"@shipglows/astro-analytics/Analytics\.astro|\binitAnalytics\s*\(|\bdata-sg-analytics\b"
)
OPT_OUT_RE = re.compile(
    r"\bAnalyticsOptOut\b|\bAnalyticsPrivacyNotice\b|\bdata-sg-analytics-optout\b"
)
PRIVACY_NOTICE_RE = re.compile(
    r"\bAnalyticsPrivacyNotice\b|\banalyticsPrivacyLabels\b"
)
CHECKOUT_ATTR_RE = re.compile(
    r"\bdata-sg-checkout\b|\binitCheckoutAttribution\s*\(|\bcheckoutAttributionParams\s*\(|\bcheckoutLinkAttrs\s*\("
)
FEATURE_TRACK_RE = re.compile(
    r"\bdata-sg-track\b|\btrackFeature\s*\(|\btrackAttrs\s*\("
)
BUILD_GATE_RE = re.compile(
    r"\bshipglowsAnalyticsGate\s*\(|\bverifyAnalyticsOutput\s*\("
)
LEGACY_SJS_RE = re.compile(r"/a/s\.js\b", re.I)
VERCEL_ANALYTICS_RE = re.compile(
    r"@vercel/analytics|/_vercel/insights|va\.vercel-scripts\.com(?!/+(?:v\d+/)?speed-insights(?:/|[\"'`\s?#]|$))",
    re.I,
)
VERCEL_SPEED_RE = re.compile(
    r"@vercel/speed-insights|/_vercel/speed-insights|vitals\.vercel-insights\.com", re.I
)
CHECKOUT_LINK_RE = re.compile(
    r"/api/checkout/start|checkout\.stripe\.com|buy\.stripe\.com|webPurchaseClient|commandglows\.com/(?:fr/|en/)?(?:api/)?checkout",
    re.I,
)
PRIVACY_TODO_RE = re.compile(r"À\s+(?:confirmer|faire relire)", re.I)
PRIVACY_NO_TRACKING_CLAIM_RE = re.compile(
    r"aucun cookie publicitaire|aucun suivi tiers|ne sont pas transmises à des tiers|not shared with third parties|exempt(?:ed)? from consent|exemptée de consentement",
    re.I,
)
SENSITIVE_LAYOUT_RE = re.compile(r"PrivateLayout\.astro$", re.I)

THIRD_PARTY_TRACKER_RULES: tuple[tuple[str, str, re.Pattern[str]], ...] = (
    ("onthe.io", "IO Technologies (onthe.io)", re.compile(r"cdn\.onthe\.io|onthe\.io/io\.js|tt\.onthe\.io", re.I)),
    ("google-analytics", "Google Analytics / Tag Manager", re.compile(r"googletagmanager\.com|google-analytics\.com|gtag/js|gtag\s*\(\s*['\"]config['\"]", re.I)),
    ("meta-pixel", "Meta Pixel", re.compile(r"connect\.facebook\.net|fbevents\.js", re.I)),
    ("hotjar", "Hotjar", re.compile(r"static\.hotjar\.com", re.I)),
    ("clarity", "Microsoft Clarity", re.compile(r"clarity\.ms/tag", re.I)),
    ("matomo", "Matomo / Piwik", re.compile(r"(?:^|/)(?:matomo|piwik)\.js\b", re.I)),
    ("posthog", "PostHog", re.compile(r"\bposthog\.init\s*\(|(?:us|eu)?\.?i?\.?posthog\.com", re.I)),
    ("plausible", "Plausible", re.compile(r"plausible\.io/js", re.I)),
    ("umami", "Umami", re.compile(r"umami\.is/script\.js|cloud\.umami\.is", re.I)),
    ("cloudflare-beacon", "Cloudflare Web Analytics", re.compile(r"static\.cloudflareinsights\.com/beacon\.min\.js", re.I)),
)


class AnalyticsAuditError(RuntimeError):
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


def _strip_comments(text: str) -> str:
    cleaned = HTML_COMMENT_RE.sub("", text)
    cleaned = BLOCK_COMMENT_RE.sub("", cleaned)
    cleaned = LINE_COMMENT_RE.sub("", cleaned)
    return cleaned


def _is_test_path(rel_posix: str) -> bool:
    return bool(TEST_PATH_RE.search(rel_posix))


def _is_astro_site_dir(path: Path) -> bool:
    pkg = path / "package.json"
    if not pkg.is_file():
        return False
    try:
        data = json.loads(pkg.read_text(encoding="utf-8", errors="replace").removeprefix("\ufeff"))
    except (OSError, json.JSONDecodeError):
        return False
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
        raise AnalyticsAuditError("NOT_FOUND", f"Path not found: {candidate}", exit_code=1)
    if candidate.is_file():
        candidate = candidate.parent
    if _is_astro_site_dir(candidate):
        return candidate
    if _is_astro_site_dir(candidate / "site"):
        return candidate / "site"
    raise AnalyticsAuditError(
        "CONFIG_INVALID",
        f"No Astro site package.json found at '{candidate}' or '{candidate / 'site'}'.",
        exit_code=1,
    )


def _site_display_name(site_root: Path) -> str:
    if site_root.name.lower() == "site" and site_root.parent != site_root:
        return site_root.parent.name
    return site_root.name


def _source_matches_origin(source_token: str, target_scheme: str, target_host: str, target_port: str) -> bool:
    token = source_token.strip().lower()
    if not token or token == "'none'":
        return False
    if token == "*":
        return True
    if token == "https:" and target_scheme == "https":
        return True
    if token == "http:" and target_scheme == "http":
        return True
    if token.startswith("'") and token.endswith("'"):
        return False

    scheme = target_scheme
    rest = token
    m = re.match(r"^(https?)://", token)
    if m:
        scheme = m.group(1)
        rest = token[m.end() :]
    elif "://" in token:
        return False

    if scheme != target_scheme:
        return False
    host_port = rest.split("/", 1)[0]
    if not host_port:
        return False

    token_host = host_port
    token_port = ""
    if ":" in host_port and not host_port.endswith("]"):
        token_host, token_port = host_port.rsplit(":", 1)
    if token_port and token_port != "*" and token_port != target_port:
        return False

    if token_host == target_host:
        return True
    if token_host.startswith("*."):
        suffix = token_host[1:]
        return target_host.endswith(suffix) and len(target_host) > len(suffix)
    return False


def _csp_allows_endpoint(csp_value: str, endpoint: str = DEFAULT_ANALYTICS_ENDPOINT) -> tuple[bool, str]:
    parsed = urlsplit(endpoint)
    scheme = parsed.scheme.lower()
    host = (parsed.hostname or "").lower()
    port = str(parsed.port) if parsed.port else ""

    directives: dict[str, list[str]] = {}
    for raw in csp_value.split(";"):
        parts = raw.strip().split()
        if not parts:
            continue
        directives[parts[0].lower()] = parts[1:]

    has_connect = "connect-src" in directives
    tokens = directives.get("connect-src") if has_connect else directives.get("default-src")
    if tokens is None:
        return True, "no-restrictive-directive"
    if any(_source_matches_origin(tok, scheme, host, port) for tok in tokens):
        return True, "ok"
    return False, ("missing-connect-src" if has_connect else "blocked-by-default-src")


def _analyze_vercel_configs(site_root: Path) -> dict[str, Any]:
    candidates = iter_vercel_configs(site_root)

    has_static_csp = False
    csp_blocked = False
    csp_ready = False
    csp_allows_legacy = False
    global_no_referrer = False
    blocked_details: list[str] = []

    for vf in candidates:
        try:
            raw = vf.read_text(encoding="utf-8", errors="replace").removeprefix("\ufeff")
            data = json.loads(raw)
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(data, dict):
            continue
        headers_rules = data.get("headers")
        if not isinstance(headers_rules, list):
            continue
        rel_vf = vf.name if vf.parent == site_root else f"../{vf.name}"
        for rule in headers_rules:
            if not isinstance(rule, dict):
                continue
            source = str(rule.get("source", ""))
            entries = rule.get("headers")
            if not isinstance(entries, list):
                continue
            is_global = source in ("/(.*)", "/*")
            for entry in entries:
                if not isinstance(entry, dict):
                    continue
                key = str(entry.get("key", "")).lower()
                value = str(entry.get("value", ""))
                if key == "referrer-policy" and is_global and value.strip().lower() == "no-referrer":
                    global_no_referrer = True
                if key == "content-security-policy":
                    if "onthe.io" in value.lower():
                        csp_allows_legacy = True
                    if not is_public_html_vercel_source(source):
                        continue
                    allowed, reason = _csp_allows_endpoint(value)
                    if reason != "no-restrictive-directive":
                        has_static_csp = True
                        if allowed:
                            csp_ready = True
                        else:
                            csp_blocked = True
                            blocked_details.append(f"{rel_vf} ({source}): {reason}")

    return {
        "has_static_csp": has_static_csp,
        "csp_blocked": csp_blocked,
        "csp_ready": csp_ready,
        "csp_allows_legacy": csp_allows_legacy,
        "global_no_referrer": global_no_referrer,
        "blocked_details": blocked_details,
    }


def _build_insight(report: dict[str, Any]) -> str:
    trackers = list(report.get("third_party_trackers", {}).keys())
    if report["has_legacy_sjs"] and trackers:
        return f"Cumule l’ancien script /a/s.js et {', '.join(trackers)} : basculer vers @shipglows/astro-analytics."
    if trackers and report["is_sensitive_site"]:
        return f"Site sensible avec tracker tiers ({', '.join(trackers)}) : retrait prioritaire."
    if trackers and report["privacy_contradiction"]:
        return f"Tracker tiers actif ({', '.join(trackers)}) contredisant la politique de confidentialité."
    if report["uses_analytics_component"] and not report["uses_opt_out"]:
        return "Mesure CNIL active sans bouton d’opposition (<AnalyticsOptOut />) détecté."
    if trackers and report["has_vercel_analytics"]:
        return f"Doublon {', '.join(trackers)} + @vercel/analytics à nettoyer."
    if trackers:
        return f"Retirer {', '.join(trackers)} et brancher @shipglows/astro-analytics."
    if report["privacy_has_todo"]:
        return "Page confidentialité encore marquée à confirmer/relire."
    if report["csp_status"] == "blocked":
        return "CSP statique bloque api.contentglows.com ; ouvrir connect-src avant d’activer la mesure."
    if report["csp_status"] == "dynamic":
        return "CSP construite dynamiquement en code ; vérifier l’autorisation de api.contentglows.com."
    if not report["uses_analytics_component"]:
        return "Aucun tracker tiers interdit, prêt à brancher @shipglows/astro-analytics."
    if report["has_checkout_links"] and not report["uses_checkout_attribution"]:
        return "Mesure CNIL conforme ; ajouter data-sg-checkout sur les liens d’achat."
    return "Mesure d’audience CNIL alignée sur le socle partagé."


def _compute_score_and_status(
    *,
    uses_analytics_component: bool,
    uses_opt_out: bool,
    third_party_trackers: dict[str, list[str]],
    has_legacy_sjs: bool,
    has_vercel_analytics: bool,
    has_privacy_page: bool,
    privacy_has_todo: bool,
    privacy_contradiction: bool,
    csp_status: str,
    csp_allows_legacy: bool,
    is_sensitive_site: bool,
    has_checkout_links: bool,
    uses_checkout_attribution: bool,
) -> tuple[int, str]:
    score = 100
    if third_party_trackers:
        score -= 40
    if has_legacy_sjs:
        score -= 20
    if privacy_contradiction:
        score -= 15
    if has_vercel_analytics:
        score -= 10
    if not uses_analytics_component:
        score -= 20
    if uses_analytics_component and not uses_opt_out:
        score -= 25
    if not has_privacy_page:
        score -= 10
    if privacy_has_todo:
        score -= 5
    if csp_status == "blocked":
        score -= 10
    elif csp_status == "dynamic":
        score -= 5
    if csp_allows_legacy:
        score -= 5
    if has_checkout_links and not uses_checkout_attribution:
        score -= 5
    score = max(0, min(100, score))

    if (
        (third_party_trackers and (is_sensitive_site or privacy_contradiction or has_legacy_sjs or csp_status == "blocked"))
        or (uses_analytics_component and not uses_opt_out)
        or score < 45
    ):
        status = "critical"
    elif (
        score >= 90
        and not privacy_has_todo
        and not third_party_trackers
        and not has_legacy_sjs
        and (not uses_analytics_component or uses_opt_out)
        and csp_status in ("open", "ready")
    ):
        status = "ready"
    else:
        status = "warning"
    return score, status


def audit_site(target: str | Path, *, now: datetime | None = None) -> dict[str, Any]:
    """Audit one Astro site directory for audience measurement & CNIL compliance."""
    site_root = _resolve_site_root(target)
    current_time = now.astimezone(timezone.utc) if now is not None else datetime.now(timezone.utc)
    audited_at = current_time.replace(microsecond=0).isoformat().replace("+00:00", "Z")

    pkg_path = site_root / "package.json"
    try:
        pkg_data = json.loads(pkg_path.read_text(encoding="utf-8", errors="replace").removeprefix("\ufeff"))
    except (OSError, json.JSONDecodeError) as exc:
        raise AnalyticsAuditError("CONFIG_INVALID", f"Invalid package.json at '{pkg_path}': {exc}") from exc

    deps = {
        **(pkg_data.get("dependencies") if isinstance(pkg_data.get("dependencies"), dict) else {}),
        **(pkg_data.get("devDependencies") if isinstance(pkg_data.get("devDependencies"), dict) else {}),
    }

    has_astro_analytics_dep = "@shipglows/astro-analytics" in deps
    has_vercel_analytics = "@vercel/analytics" in deps
    has_vercel_speed_insights = "@vercel/speed-insights" in deps

    uses_analytics_component = False
    uses_opt_out = False
    uses_privacy_notice = False
    uses_checkout_attribution = False
    uses_feature_tracking = False
    uses_build_gate = False
    has_legacy_sjs = False
    has_checkout_links = False
    is_sensitive_site = False
    privacy_has_todo = False
    privacy_claims_no_tracking = False
    privacy_pages: list[str] = []
    third_party_trackers: dict[str, list[str]] = {}
    dynamic_csp_found = False
    dynamic_csp_allows_cg = False

    vercel_info = _analyze_vercel_configs(site_root)
    if vercel_info["global_no_referrer"]:
        is_sensitive_site = True

    for cfg in site_root.glob("astro.config.*"):
        if not cfg.is_file():
            continue
        cfg_text = _strip_comments(cfg.read_text(encoding="utf-8", errors="replace"))
        if BUILD_GATE_RE.search(cfg_text):
            uses_build_gate = True
        if LEGACY_SJS_RE.search(cfg_text):
            has_legacy_sjs = True
        if has_vercel_adapter_web_analytics(cfg_text):
            has_vercel_analytics = True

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
                    raw = p.read_text(encoding="utf-8", errors="replace")
                except OSError:
                    continue
                text = _strip_comments(raw)

                if rel.startswith("src/layouts/") and SENSITIVE_LAYOUT_RE.search(rel):
                    is_sensitive_site = True

                if SG_ANALYTICS_RE.search(text):
                    uses_analytics_component = True
                if OPT_OUT_RE.search(text):
                    uses_opt_out = True
                if PRIVACY_NOTICE_RE.search(text):
                    uses_privacy_notice = True
                if CHECKOUT_ATTR_RE.search(text):
                    uses_checkout_attribution = True
                if FEATURE_TRACK_RE.search(text):
                    uses_feature_tracking = True
                if BUILD_GATE_RE.search(text):
                    uses_build_gate = True
                if LEGACY_SJS_RE.search(text):
                    has_legacy_sjs = True
                if VERCEL_ANALYTICS_RE.search(text):
                    has_vercel_analytics = True
                if VERCEL_SPEED_RE.search(text):
                    has_vercel_speed_insights = True
                if CHECKOUT_LINK_RE.search(text):
                    has_checkout_links = True

                for tracker_id, _label, rx in THIRD_PARTY_TRACKER_RULES:
                    if rx.search(text):
                        hits = third_party_trackers.setdefault(tracker_id, [])
                        if rel not in hits:
                            hits.append(rel)

                if PRIVACY_PAGE_RE.search(rel):
                    privacy_pages.append(rel)
                    if PRIVACY_TODO_RE.search(raw):
                        privacy_has_todo = True
                    if PRIVACY_NO_TRACKING_CLAIM_RE.search(text):
                        privacy_claims_no_tracking = True

                if "Content-Security-Policy" in text and ("connect-src" in text or "default-src" in text):
                    dynamic_csp_found = True
                    if "api.contentglows.com" in text.lower() or "*.contentglows.com" in text.lower():
                        dynamic_csp_allows_cg = True

    if vercel_info["csp_blocked"]:
        csp_status = "blocked"
    elif dynamic_csp_found and not dynamic_csp_allows_cg and not vercel_info["csp_ready"]:
        csp_status = "dynamic"
    elif vercel_info["csp_ready"] or dynamic_csp_allows_cg:
        csp_status = "ready"
    else:
        csp_status = "open"

    has_privacy_page = len(privacy_pages) > 0
    privacy_contradiction = bool(
        has_privacy_page and privacy_claims_no_tracking and (third_party_trackers or has_vercel_analytics)
    )

    score, status = _compute_score_and_status(
        uses_analytics_component=uses_analytics_component,
        uses_opt_out=uses_opt_out,
        third_party_trackers=third_party_trackers,
        has_legacy_sjs=has_legacy_sjs,
        has_vercel_analytics=has_vercel_analytics,
        has_privacy_page=has_privacy_page,
        privacy_has_todo=privacy_has_todo,
        privacy_contradiction=privacy_contradiction,
        csp_status=csp_status,
        csp_allows_legacy=bool(vercel_info["csp_allows_legacy"]),
        is_sensitive_site=is_sensitive_site,
        has_checkout_links=has_checkout_links,
        uses_checkout_attribution=uses_checkout_attribution,
    )

    adoption_status = {
        "shared_tracker": "adopted" if uses_analytics_component else ("custom" if has_legacy_sjs else "missing"),
        "opt_out_button": "adopted" if uses_opt_out else "missing",
        "shared_privacy_notice": "adopted" if uses_privacy_notice else ("custom" if has_privacy_page else "missing"),
        "no_third_party_tracker": "adopted" if not third_party_trackers else "missing",
        "no_legacy_sjs": "adopted" if not has_legacy_sjs else "missing",
        "csp_ready": "adopted" if csp_status in ("open", "ready") else "missing",
        "checkout_attribution": "adopted" if uses_checkout_attribution else "missing",
        "build_gate": "adopted" if uses_build_gate else "missing",
    }

    report: dict[str, Any] = {
        "schema": AUDIT_SCHEMA,
        "audited_at": audited_at,
        "name": _site_display_name(site_root),
        "site_root": str(site_root),
        "compliance_score": score,
        "status": status,
        "is_sensitive_site": is_sensitive_site,
        "has_astro_analytics_dep": has_astro_analytics_dep,
        "uses_analytics_component": uses_analytics_component,
        "uses_opt_out": uses_opt_out,
        "uses_privacy_notice": uses_privacy_notice,
        "uses_checkout_attribution": uses_checkout_attribution,
        "uses_feature_tracking": uses_feature_tracking,
        "uses_build_gate": uses_build_gate,
        "third_party_trackers": third_party_trackers,
        "has_legacy_sjs": has_legacy_sjs,
        "has_vercel_analytics": has_vercel_analytics,
        "has_vercel_speed_insights": has_vercel_speed_insights,
        "privacy_pages": privacy_pages,
        "has_privacy_page": has_privacy_page,
        "privacy_has_todo": privacy_has_todo,
        "privacy_contradiction": privacy_contradiction,
        "csp_status": csp_status,
        "csp_blocked_details": vercel_info["blocked_details"],
        "csp_allows_legacy_third_party": bool(vercel_info["csp_allows_legacy"]),
        "has_checkout_links": has_checkout_links,
        "adoption_status": adoption_status,
    }
    report["insight"] = _build_insight(report)
    return report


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
            except AnalyticsAuditError as exc:
                errors.append({"name": Path(raw_path).name or raw_path, "site_root": raw_path, "code": exc.code, "error": exc.message})
                continue
            if resolved not in seen:
                seen.add(resolved)
                site_roots.append(resolved)
        truncated = len(site_roots) > max_sites
        return (site_roots[:max_sites], errors, truncated)

    ws = Path(workspace).expanduser().resolve()
    if not ws.is_dir():
        raise AnalyticsAuditError("NOT_FOUND", f"Workspace directory not found: {ws}", exit_code=1)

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
    total_sites = len(results)
    matrix: list[dict[str, Any]] = []
    for key, label, target_label in ADOPTION_BRICKS:
        adopted_count = 0
        custom_count = 0
        for report in results:
            st = report.get("adoption_status", {}).get(key, "missing")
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
                "total_sites": total_sites,
            }
        )
    return matrix


def _sort_sites_worst_first(sites: list[dict[str, Any]]) -> list[dict[str, Any]]:
    status_rank = {"critical": 0, "warning": 1, "ready": 2}
    return sorted(
        sites,
        key=lambda r: (
            status_rank.get(str(r.get("status", "warning")), 1),
            int(r.get("compliance_score", 0)),
            -int(bool(r.get("is_sensitive_site") and r.get("third_party_trackers"))),
            -len(r.get("third_party_trackers", {})),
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
    total = len(ranked)
    avg_score = int(round(sum(int(r["compliance_score"]) for r in ranked) / total)) if total else None

    totals = {
        "sites_count": total,
        "ready_count": sum(1 for r in ranked if r["status"] == "ready"),
        "warning_count": sum(1 for r in ranked if r["status"] == "warning"),
        "critical_count": sum(1 for r in ranked if r["status"] == "critical"),
        "shared_analytics_count": sum(1 for r in ranked if r["uses_analytics_component"]),
        "opt_out_count": sum(1 for r in ranked if r["uses_opt_out"]),
        "third_party_tracker_sites": sum(1 for r in ranked if r["third_party_trackers"]),
        "legacy_sjs_sites": sum(1 for r in ranked if r["has_legacy_sjs"]),
        "vercel_analytics_sites": sum(1 for r in ranked if r["has_vercel_analytics"]),
        "csp_blocked_sites": sum(1 for r in ranked if r["csp_status"] in ("blocked", "dynamic")),
        "privacy_page_sites": sum(1 for r in ranked if r["has_privacy_page"]),
        "checkout_attr_sites": sum(1 for r in ranked if r["uses_checkout_attribution"]),
        "avg_compliance_score": avg_score,
    }

    return {
        "schema": PORTFOLIO_SCHEMA,
        "audited_at": audited_at,
        "workspace": workspace,
        "truncated": truncated,
        "totals": totals,
        "aggregates": {
            "sites_audited": total,
            "sites_failed": len(errors),
            **totals,
        },
        "adoption_matrix": adoption_matrix,
        "sites": ranked,
        "errors": errors,
    }


def resolve_analytics_audit_snapshot_path() -> Path:
    """Resolve the persistent analytics audit portfolio snapshot path."""
    override = os.environ.get(ANALYTICS_AUDIT_HISTORY_ENV, "").strip()
    if override:
        return Path(override)
    local_app_data = os.environ.get("LOCALAPPDATA", "").strip()
    if os.name == "nt" or local_app_data:
        base = Path(local_app_data) if local_app_data else (Path.home() / "AppData" / "Local")
        return base / "ShipGlows" / "AuditHistory" / ANALYTICS_AUDIT_HISTORY_FILENAME
    state_home = os.environ.get("XDG_STATE_HOME", "").strip()
    base = Path(state_home) if state_home else (Path.home() / ".local" / "state")
    return base / "shipglows" / "audit-history" / ANALYTICS_AUDIT_HISTORY_FILENAME


def _atomic_write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    serialized = json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    fd, tmp_name = tempfile.mkstemp(dir=str(path.parent), prefix=".analytics-audit-", suffix=".tmp")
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
        print(f"warning: ignoring unreadable analytics audit snapshot '{path}': {exc}", file=sys.stderr)
        return None
    if not isinstance(data, dict) or data.get("schema") != PORTFOLIO_SCHEMA:
        return None
    if not isinstance(data.get("sites"), list):
        return None
    return data


def save_portfolio_snapshot(snapshot: dict[str, Any], snapshot_path: Path | None = None) -> Path | None:
    target = snapshot_path if snapshot_path is not None else resolve_analytics_audit_snapshot_path()
    try:
        _atomic_write_json(target, snapshot)
        return target
    except (OSError, ValueError, TypeError) as exc:
        print(f"warning: failed to persist analytics audit snapshot '{target}': {exc}", file=sys.stderr)
        return None


def upsert_site_snapshot(site_report: dict[str, Any], snapshot_path: Path | None = None) -> Path | None:
    target = snapshot_path if snapshot_path is not None else resolve_analytics_audit_snapshot_path()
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
        raise AnalyticsAuditError(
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
        except AnalyticsAuditError as exc:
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
    trackers = ", ".join(report["third_party_trackers"].keys()) or "none"
    lines = [
        f"# Analytics & CNIL Audit — {report['name']}",
        "",
        f"- **Compliance score:** {report['compliance_score']}/100 ({report['status']})",
        f"- **Insight:** {report['insight']}",
        f"- **Shared tracker:** {report['uses_analytics_component']} (opt-out: {report['uses_opt_out']}, privacy notice: {report['uses_privacy_notice']})",
        f"- **Third-party trackers:** {trackers} (legacy /a/s.js: {report['has_legacy_sjs']}, @vercel/analytics: {report['has_vercel_analytics']})",
        f"- **CSP status:** {report['csp_status']} (legacy in CSP: {report['csp_allows_legacy_third_party']})",
        f"- **Privacy page:** {report['has_privacy_page']} (TODO: {report['privacy_has_todo']}, contradiction: {report['privacy_contradiction']})",
        f"- **Checkout attribution:** {report['uses_checkout_attribution']} (checkout links detected: {report['has_checkout_links']})",
    ]
    return "\n".join(lines)


def _render_portfolio_markdown(report: dict[str, Any]) -> str:
    totals = report["totals"]
    lines = [
        "# Audience & CNIL Compliance Portfolio Audit",
        "",
        f"- **Sites audited:** {totals['sites_count']} (critical: {totals['critical_count']}, warning: {totals['warning_count']}, ready: {totals['ready_count']})",
        f"- **Average compliance score:** {totals['avg_compliance_score']}",
        f"- **Adoption:** shared={totals['shared_analytics_count']}/{totals['sites_count']}, opt_out={totals['opt_out_count']}/{totals['sites_count']}, third_party={totals['third_party_tracker_sites']}/{totals['sites_count']}, csp_blocked={totals['csp_blocked_sites']}/{totals['sites_count']}",
    ]
    if report["sites"]:
        lines.extend(
            [
                "",
                "## Ranking (Worst First)",
                "",
                "| Site | Score | Status | Shared | Opt-out | 3rd-party | CSP | Privacy |",
                "| --- | ---: | --- | --- | --- | --- | --- | --- |",
            ]
        )
        for s in report["sites"]:
            trackers = ", ".join(s["third_party_trackers"].keys()) or "-"
            if s["has_legacy_sjs"]:
                trackers = f"{trackers}, /a/s.js" if trackers != "-" else "/a/s.js"
            priv = "contradiction" if s["privacy_contradiction"] else ("todo" if s["privacy_has_todo"] else ("ok" if s["has_privacy_page"] else "missing"))
            lines.append(
                f"| {s['name']} | {s['compliance_score']} | {s['status']} | "
                f"{'yes' if s['uses_analytics_component'] else 'no'} | "
                f"{'yes' if s['uses_opt_out'] else 'no'} | {trackers} | {s['csp_status']} | {priv} |"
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
        prog="shipglows-analytics-audit",
        description="Deterministic read-only ShipGlows audience measurement & CNIL compliance audit CLI (100% Python stdlib).",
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


def _analytics_error_classifier(exit_code: int, message: str, stdout_data: Any, native_code: str | None) -> dict[str, Any]:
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
    return "web.analytics_audit_portfolio" if _extract_subcommand(argv) == "portfolio" else "web.analytics_audit_site"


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
    except AnalyticsAuditError as exc:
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
            "web.analytics_audit_site",
            lambda clean: _legacy_main(clean, now=now),
            raw_argv,
            command_resolver=_resolve_command_id,
            error_classifier=_analytics_error_classifier,
        )
        if wrapped is not None:
            return wrapped
    return _legacy_main(argv, now=now)


if __name__ == "__main__":
    raise SystemExit(main())
