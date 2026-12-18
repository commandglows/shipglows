#!/usr/bin/env python3
"""Deterministic, read-only newsletter & central email audit CLI (100% Python stdlib).

Audits one Astro site (`site <path>`) or a portfolio of repos (`portfolio [paths...] --workspace <dir>`)
for @shipglows/astro-email adoption, CSP3 compatibility with CommandGlows & Cloudflare Turnstile,
fail-closed Turnstile gating, broken archive subscribe anchors, custom/third-party forms,
optional non-secret EMAIL_CONTROL_CONFIG cross-checks (`--use-env-config`), and optional
read-only live probes (`--live`: OPTIONS preflight, GET public issues, GET home/newsletter HTML).
Zero external dependencies; never prints secrets, sitekeys, tokens, or recipient addresses.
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
import urllib.error
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from shipglows_http import load_contract_bridge  # noqa: E402

AUDIT_SCHEMA = "shipglows-email-audit/v1"
PORTFOLIO_SCHEMA = "shipglows-email-portfolio-audit/v1"
EMAIL_AUDIT_HISTORY_ENV = "SHIPGLOWS_EMAIL_AUDIT_HISTORY_PATH"
EMAIL_AUDIT_HISTORY_FILENAME = "email-audit.v1.json"
DEFAULT_CENTRAL_EMAIL_ORIGIN = "https://www.commandglows.com"
DEFAULT_SUBSCRIBE_PATH = "/api/v1/email/public/subscriptions"
TURNSTILE_ORIGIN = "https://challenges.cloudflare.com"
MAX_PORTFOLIO_SITES_CAP = 30
LIVE_TIMEOUT_SECONDS = 10

SKIP_DIRS = frozenset({"node_modules", ".astro", "dist", ".git", ".vercel", "public", "content", "a-ranger"})
CODE_EXTS = frozenset({".astro", ".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".html", ".vue"})

ADOPTION_BRICKS: tuple[tuple[str, str, str], ...] = (
    ("shared_package", "Paquet partagé", "@shipglows/astro-email"),
    ("shared_signup", "Formulaire partagé", "<NewsletterSignup /> / <NewsletterSection />"),
    ("shared_config", "Config fail-closed", "resolveNewsletterConfig()"),
    ("shared_archive", "Archive publique", "<NewsletterArchive />"),
    ("turnstile_wired", "Anti-robot fail-closed", "turnstileSiteKey + garde"),
    ("csp_ready", "CSP compatible", "Turnstile + CommandGlows"),
    ("privacy_link", "Lien confidentialité", "Notice RGPD près du consentement"),
    ("build_gate", "Garde-fou post-build", "shipglowsEmailGate()"),
)

HTML_COMMENT_RE = re.compile(r"<!--[\s\S]*?-->")
BLOCK_COMMENT_RE = re.compile(r"/\*[\s\S]*?\*/")
LINE_COMMENT_RE = re.compile(r"^\s*//.*$", re.MULTILINE)
TEST_PATH_RE = re.compile(r"(?:^|/)(?:tests|__tests__)/|\.(?:test|spec)\.[a-z0-9]+$|(?:^|/)test_[^/]+$", re.I)

SHARED_SIGNUP_RE = re.compile(r"\bNewsletterSignup\b|\bNewsletterSection\b|\bdata-shipglows-subscribe\b")
SHARED_SECTION_RE = re.compile(r"\bNewsletterSection\b")
SHARED_CONFIG_RE = re.compile(r"\bresolveNewsletterConfig\b")
SHARED_ARCHIVE_RE = re.compile(r"\bNewsletterArchive\b|\bdata-shipglows-archive\b")
BUILD_GATE_RE = re.compile(r"\bshipglowsEmailGate\b|\bverifyNewsletterOutput\b")
CENTRAL_CLIENT_RE = re.compile(r"\bcreateCentralEmailClient\b|@shipglows/astro-email/client")
CENTRAL_SUBSCRIBE_URL_RE = re.compile(r"/api/v1/email/public/subscriptions\b", re.I)
CUSTOM_ARCHIVE_RE = re.compile(r"\breadPublicIssues\b|/api/v1/email/public/issues\b", re.I)
TURNSTILE_USE_RE = re.compile(r"\bturnstileSiteKey\b|\bPUBLIC_TURNSTILE_SITE_KEY\b|\bNewsletterTurnstile\b|challenges\.cloudflare\.com/turnstile", re.I)
TURNSTILE_GATE_RE = re.compile(
    r"(?:formEnabled|NEWSLETTER_FORM_ENABLED|enabled)\s*=\s*[^;\n]*(?:turnstileSiteKey|TURNSTILE_SITE_KEY|PUBLIC_TURNSTILE_SITE_KEY)"
    r"|\bresolveNewsletterConfig\b|\bNewsletterSection\b",
    re.I,
)
ENABLED_ENV_GATE_RE = re.compile(r"PUBLIC_NEWSLETTER_ENABLED", re.I)
PRIVACY_LINK_RE = re.compile(r"confidentialit|privacy|/donnees|#newsletter", re.I)
EMAIL_INPUT_FORM_RE = re.compile(r"<form\b[\s\S]{0,1200}?type\s*=\s*[\"']email[\"']", re.I)
NEWSLETTER_HINT_RE = re.compile(r"newsletter|subscribe|waitlist|lead-?magnet|abonnement|liste\s+d['’]attente|followupdates|guide-?signup|guide-?7-?jours", re.I)
ADMIN_OR_AUTH_FILE_RE = re.compile(r"(?:^|/)(?:admin|login|signin|sign-in|signup|sign-up|account|auth|contact)(?:/|\.|$)", re.I)

BUSINESS_ID_RE = re.compile(r"""(?:businessId|business_id)\s*[:=]\s*["']([a-z0-9_-]{1,64})["']""")
BUSINESS_CONST_RE = re.compile(r"""(?:NEWSLETTER_BUSINESS_ID|BUSINESS_ID)\s*=\s*["']([a-z0-9_-]{1,64})["']""")
AUDIENCE_ID_RE = re.compile(r"""(?:audienceId|audience_id)\s*[:=]\s*["']([A-Za-z0-9_-]{1,64})["']""")
AUDIENCE_CONST_RE = re.compile(r"""(?:NEWSLETTER_AUDIENCE_ID|AUDIENCE_ID)\s*=\s*["']([A-Za-z0-9_-]{1,64})["']""")
SOURCE_ID_RE = re.compile(r"""\bsource\s*[:=]\s*["']([A-Za-z0-9_-]{1,64})["']""")
SOURCE_CONST_RE = re.compile(r"""\bNEWSLETTER_SOURCE\s*=\s*["']([A-Za-z0-9_-]{1,64})["']""")
RETURN_TO_URL_RE = re.compile(r"""returnTo\s*[:=]\s*["'](https://[^"']+)["']""")
ASTRO_SITE_RE = re.compile(r"""\bsite\s*:\s*["'](https://[^"']+)["']""")
SITE_URL_RE = re.compile(r"""https://[a-zA-Z0-9.-]+\.[a-z]{2,}""")
ARCHIVE_SUBSCRIBE_HREF_RE = re.compile(r"""<NewsletterArchive\b[\s\S]{0,600}?\bsubscribeHref\s*=\s*["']([^"']+)["']""")
ID_ATTR_RE = re.compile(r"""\bid\s*=\s*["']([^"'{}\s]+)["']""")
ID_CONST_RE = re.compile(r"""\b(?:NEWSLETTER_SIGNUP_ID|SIGNUP_ID)\s*=\s*["']([^"']+)["']""")
IGNORED_URL_HOSTS = (
    "github.com",
    "w3.org",
    "schema.org",
    "cloudflare.com",
    "astro.build",
    "vercel.com",
    "vercel.app",
    "fonts.googleapis.com",
    "fonts.gstatic.com",
    "example.com",
    "example.fr",
)

THIRD_PARTY_EMAIL_RULES: tuple[tuple[str, str, re.Pattern[str]], ...] = (
    ("mailchimp", "Mailchimp", re.compile(r"list-manage\.com|mailchimp\.com/subscribe", re.I)),
    ("brevo", "Brevo (ex-Sendinblue)", re.compile(r"sibforms\.com", re.I)),
    ("convertkit", "ConvertKit / Kit", re.compile(r"convertkit\.com/forms", re.I)),
    ("buttondown", "Buttondown", re.compile(r"buttondown\.email", re.I)),
    ("substack", "Substack", re.compile(r"substack\.com/embed", re.I)),
)


class EmailAuditError(RuntimeError):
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
        raise EmailAuditError("NOT_FOUND", f"Path not found: {candidate}", exit_code=1)
    if candidate.is_file():
        candidate = candidate.parent
    if _is_astro_site_dir(candidate):
        return candidate
    if _is_astro_site_dir(candidate / "site"):
        return candidate / "site"
    raise EmailAuditError(
        "CONTRACT_ERROR",
        f"No Astro site (package.json with 'astro' dependency) found at {candidate}",
        exit_code=1,
    )


def _site_display_name(site_root: Path) -> str:
    return site_root.parent.name if site_root.name.lower() == "site" else site_root.name


def _normalize_origin(raw: str | None) -> str | None:
    if not raw or not isinstance(raw, str) or any(ch in raw for ch in "\r\n\0"):
        return None
    try:
        parsed = urllib.parse.urlsplit(raw.strip())
    except ValueError:
        return None
    if parsed.username or parsed.password or not parsed.hostname:
        return None
    host = parsed.hostname.lower()
    is_loopback = host in ("localhost", "127.0.0.1", "::1")
    if parsed.scheme != "https" and not (parsed.scheme == "http" and is_loopback):
        return None
    netloc = parsed.netloc
    return f"{parsed.scheme}://{netloc}"


def _parse_csp_directives(csp_value: str) -> dict[str, list[str]]:
    directives: dict[str, list[str]] = {}
    for raw_part in csp_value.split(";"):
        tokens = [t for t in raw_part.strip().split() if t]
        if tokens:
            directives[tokens[0].lower()] = tokens[1:]
    return directives


def _csp_token_matches_origin(
    source_token: str,
    target_origin: str,
    *,
    site_origin: str | None = None,
) -> bool:
    token = source_token.strip().lower()
    if not token or token == "'none'":
        return False
    if token == "'self'" and site_origin and _normalize_origin(site_origin) == _normalize_origin(target_origin):
        return True
    parsed = urllib.parse.urlsplit(target_origin)
    target_scheme = f"{parsed.scheme.lower()}:"
    target_host = (parsed.hostname or "").lower()
    target_port = str(parsed.port or "")

    if token == "*":
        return True
    if token == "https:" and target_scheme == "https:":
        return True
    if token == "http:" and target_scheme == "http:":
        return True
    if token.startswith("'") and token.endswith("'"):
        return False

    scheme = target_scheme
    rest = token
    m = re.match(r"^(https?:)//", token)
    if m:
        scheme = m.group(1)
        rest = token[len(m.group(0)) :]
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


def check_csp_allows_newsletter(
    csp_value: str,
    *,
    central_origin: str = DEFAULT_CENTRAL_EMAIL_ORIGIN,
    site_origin: str | None = None,
    require_turnstile: bool = True,
) -> list[str]:
    """Check CSP3 fallback chains for CommandGlows central API and Cloudflare Turnstile."""
    directives = _parse_csp_directives(csp_value)
    issues: list[str] = []

    chains: list[tuple[str, tuple[str, ...], str]] = [
        ("connect-src", ("connect-src", "default-src"), central_origin),
        # form-action does NOT fall back to default-src in CSP3.
        ("form-action", ("form-action",), central_origin),
    ]
    if require_turnstile:
        chains.extend(
            [
                ("script-src", ("script-src-elem", "script-src", "default-src"), TURNSTILE_ORIGIN),
                ("frame-src", ("frame-src", "child-src", "default-src"), TURNSTILE_ORIGIN),
            ]
        )

    for reported, chain, origin in chains:
        effective = next((name for name in chain if name in directives), None)
        if effective is None:
            continue
        if not any(
            _csp_token_matches_origin(tok, origin, site_origin=site_origin)
            for tok in directives[effective]
        ):
            issues.append(f"{reported} blocks {origin} (via {effective})")
    return issues


def _extract_site_url(site_root: Path, site_name: str, return_to_urls: list[str]) -> str | None:
    is_cg = site_name.lower() == "commandglows"
    astro_configs = sorted(site_root.glob("astro.config.*"))
    for path in astro_configs:
        try:
            text = _strip_comments(path.read_text(encoding="utf-8", errors="replace"))
        except OSError:
            continue
        m_site = ASTRO_SITE_RE.search(text)
        if m_site:
            origin = _normalize_origin(m_site.group(1))
            if origin and (is_cg or "commandglows.com" not in origin):
                return origin

    # Prefer explicit returnTo URLs from newsletter configuration over arbitrary URLs (e.g. app.* subdomains).
    for ret in return_to_urls:
        origin = _normalize_origin(ret)
        if origin and (is_cg or "commandglows.com" not in origin):
            return origin

    site_configs = sorted(site_root.glob("src/config/site.*"))
    for path in [*astro_configs, *site_configs]:
        try:
            text = _strip_comments(path.read_text(encoding="utf-8", errors="replace"))
        except OSError:
            continue
        m_dom = re.search(r"""\bsiteDomain\s*=\s*["']([a-zA-Z0-9.-]+\.[a-z]{2,})["']""", text)
        if m_dom:
            dom = m_dom.group(1).strip().lower()
            if re.search(r"""\bsiteHost\s*=\s*`www\.\$\{siteDomain\}`""", text):
                return f"https://www.{dom}"
            return f"https://{dom}"
        for m in SITE_URL_RE.finditer(text):
            url = m.group(0)
            host = (urllib.parse.urlsplit(url).hostname or "").lower()
            if host.startswith("app."):
                continue
            if any(host == ig or host.endswith(f".{ig}") for ig in IGNORED_URL_HOSTS):
                continue
            if not is_cg and "commandglows.com" in host:
                continue
            origin = _normalize_origin(url)
            if origin:
                return origin

    return None


def _read_vercel_csp_headers(site_root: Path) -> list[tuple[str, str]]:
    vercel_path = site_root / "vercel.json"
    if not vercel_path.is_file():
        return []
    try:
        data = json.loads(vercel_path.read_text(encoding="utf-8", errors="replace").removeprefix("\ufeff"))
    except (OSError, json.JSONDecodeError):
        return []
    if not isinstance(data, dict):
        return []
    out: list[tuple[str, str]] = []
    for rule in data.get("headers") or []:
        if not isinstance(rule, dict):
            continue
        source = str(rule.get("source") or "*")
        for hdr in rule.get("headers") or []:
            if not isinstance(hdr, dict):
                continue
            key = str(hdr.get("key") or "")
            val = hdr.get("value")
            if key.lower() == "content-security-policy" and isinstance(val, str) and val.strip():
                out.append((source, val.strip()))
    return out


def _read_non_secret_env_config() -> dict[str, Any] | None:
    """Read strictly non-secret routing metadata from EMAIL_CONTROL_CONFIG (+ _2, _3...)."""
    parts: list[str] = []
    index = 1
    while True:
        key = "EMAIL_CONTROL_CONFIG" if index == 1 else f"EMAIL_CONTROL_CONFIG_{index}"
        val = os.environ.get(key)
        if not isinstance(val, str) or not val.strip():
            break
        parts.append(val)
        index += 1
    raw = "".join(parts)
    if not raw:
        return None
    try:
        cfg = json.loads(raw)
    except json.JSONDecodeError:
        return None
    if not isinstance(cfg, dict):
        return None

    businesses: dict[str, dict[str, Any]] = {}
    for entry in cfg.get("businesses") or []:
        if not isinstance(entry, dict) or not isinstance(entry.get("id"), str):
            continue
        delivery = entry.get("delivery") if isinstance(entry.get("delivery"), dict) else {}
        ps = entry.get("publicSubscribe") if isinstance(entry.get("publicSubscribe"), dict) else None
        audiences = []
        for aud in entry.get("audiences") or []:
            if isinstance(aud, dict) and isinstance(aud.get("id"), str):
                audiences.append(
                    {
                        "id": aud["id"],
                        "purpose": str(aud.get("purpose") or ""),
                        "sources": [str(s) for s in (aud.get("sources") or []) if isinstance(s, str)],
                    }
                )
        businesses[entry["id"]] = {
            "id": entry["id"],
            "activated": bool(entry.get("activated")),
            "open_public_delivery": bool(entry.get("openPublicDelivery")),
            "provider": str(delivery.get("provider") or entry.get("transport") or ""),
            "mode": str(delivery.get("mode") or entry.get("providerMode") or ""),
            "audiences": audiences,
            "public_subscribe": {
                "allowed_origins": [str(o) for o in (ps.get("allowedOrigins") or []) if isinstance(o, str)],
                "audiences": [str(a) for a in (ps.get("audiences") or []) if isinstance(a, str)],
                "sources": [str(s) for s in (ps.get("sources") or []) if isinstance(s, str)] if ps.get("sources") is not None else None,
                "turnstile": bool(ps.get("turnstile", False)),
            }
            if ps is not None
            else None,
            "sequences_count": len(entry.get("sequences") or []) if isinstance(entry.get("sequences"), list) else 0,
        }
    return {
        "environment": str(cfg.get("environment") or ""),
        "turnstile_secret_set": bool(os.environ.get("EMAIL_TURNSTILE_SECRET_KEY")),
        "businesses": businesses,
    }


def _http_probe(
    url: str,
    *,
    method: str = "GET",
    headers: dict[str, str] | None = None,
    timeout: int = LIVE_TIMEOUT_SECONDS,
) -> tuple[int, dict[str, str], str]:
    req = urllib.request.Request(url, method=method, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            hdrs = {k.lower(): v for k, v in resp.headers.items()}
            body = "" if method == "OPTIONS" else resp.read().decode("utf-8", errors="replace")
            return resp.status, hdrs, body
    except urllib.error.HTTPError as exc:
        hdrs = {k.lower(): v for k, v in (exc.headers.items() if exc.headers else ())}
        try:
            body = "" if method == "OPTIONS" else exc.read().decode("utf-8", errors="replace")
        except Exception:
            body = ""
        return exc.code, hdrs, body
    except Exception:
        return 0, {}, ""


def _iso_from_published(value: Any) -> str | None:
    if isinstance(value, str) and value.strip():
        return value.strip()
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        try:
            return datetime.fromtimestamp(float(value) / 1000.0 if value > 10_000_000_000 else float(value), tz=timezone.utc).isoformat().replace("+00:00", "Z")
        except (OSError, OverflowError, ValueError):
            return None
    return None


def _run_live_probes(
    *,
    site_origin: str | None,
    business_id: str | None,
    locales: list[str],
    newsletter_paths: list[str],
    central_origin: str,
    now: datetime,
    http_probe_fn: Any = _http_probe,
) -> dict[str, Any]:
    live: dict[str, Any] = {
        "checked": True,
        "site_origin": site_origin,
        "central_origin": central_origin,
        "cors_preflight_status": None,
        "cors_allowed": None,
        "issues_status": None,
        "issues_count": None,
        "latest_issue_at": None,
        "days_since_last_issue": None,
        "home_status": None,
        "newsletter_page_status": None,
        "newsletter_page_url": None,
        "live_csp_status": "none",
        "live_csp_issues": [],
        "live_shared_signup": False,
        "live_custom_central_form": False,
        "live_turnstile_present": False,
        "live_archive_present": False,
        "live_archive_ssr_count": None,
    }
    if not site_origin:
        live["checked"] = False
        return live

    if business_id:
        st_opt, h_opt, _ = http_probe_fn(
            f"{central_origin}{DEFAULT_SUBSCRIBE_PATH}",
            method="OPTIONS",
            headers={
                "Origin": site_origin,
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "content-type",
            },
        )
        live["cors_preflight_status"] = st_opt
        acao = h_opt.get("access-control-allow-origin", "")
        live["cors_allowed"] = st_opt == 204 and acao == site_origin

        probe_locales = locales[:2] if locales else ["fr"]
        total_issues = 0
        latest_dt: datetime | None = None
        issues_status = 0
        for loc in probe_locales:
            st_i, _, b_i = http_probe_fn(
                f"{central_origin}/api/v1/email/public/issues?business_id={urllib.parse.quote(business_id)}&locale={urllib.parse.quote(loc)}",
                method="GET",
                headers={"Origin": site_origin, "Accept": "application/json"},
            )
            if issues_status == 0 or st_i == 200:
                issues_status = st_i
            if st_i == 200 and b_i:
                try:
                    data = json.loads(b_i)
                    arr = data.get("issues") if isinstance(data, dict) else []
                    if isinstance(arr, list):
                        total_issues += len(arr)
                        for item in arr:
                            if not isinstance(item, dict):
                                continue
                            iso = _iso_from_published(item.get("publishedAt") or item.get("published_at"))
                            if not iso:
                                continue
                            try:
                                dt = datetime.fromisoformat(iso.replace("Z", "+00:00"))
                                if dt.tzinfo is None:
                                    dt = dt.replace(tzinfo=timezone.utc)
                                if latest_dt is None or dt > latest_dt:
                                    latest_dt = dt
                            except ValueError:
                                continue
                except json.JSONDecodeError:
                    continue
        live["issues_status"] = issues_status
        if issues_status == 200:
            live["issues_count"] = total_issues
            if latest_dt is not None:
                live["latest_issue_at"] = latest_dt.astimezone(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
                live["days_since_last_issue"] = max(0, (now - latest_dt).days)

    candidate_pages = [f"{site_origin}/"]
    for np in newsletter_paths:
        norm = np if np.startswith("/") else f"/{np}"
        candidate_pages.append(f"{site_origin}{norm}")
    if not newsletter_paths:
        candidate_pages.append(f"{site_origin}/newsletter")

    seen_urls: set[str] = set()
    csp_issues_all: list[str] = []
    saw_csp = False

    for idx, url in enumerate(candidate_pages):
        if url in seen_urls:
            continue
        seen_urls.add(url)
        st, hdrs, body = http_probe_fn(url, method="GET", headers={"User-Agent": "ShipGlows-Email-Audit/1.0"})
        if idx == 0:
            live["home_status"] = st
        elif live["newsletter_page_status"] is None or (live["newsletter_page_status"] != 200 and st == 200):
            live["newsletter_page_status"] = st
            live["newsletter_page_url"] = url

        csp_val = hdrs.get("content-security-policy", "")
        if csp_val:
            saw_csp = True
            for issue in check_csp_allows_newsletter(
                csp_val,
                central_origin=central_origin,
                site_origin=site_origin,
                require_turnstile=True,
            ):
                if issue not in csp_issues_all:
                    csp_issues_all.append(issue)

        if st == 200 and body:
            if "data-shipglows-subscribe" in body:
                live["live_shared_signup"] = True
            for form_m in re.finditer(r"<form\b[^>]*>", body, re.I):
                tag = form_m.group(0)
                if CENTRAL_SUBSCRIBE_URL_RE.search(tag) and "data-shipglows-subscribe" not in tag:
                    live["live_custom_central_form"] = True
            if "data-shipglows-turnstile" in body or "challenges.cloudflare.com/turnstile" in body:
                live["live_turnstile_present"] = True
            if "data-shipglows-archive" in body:
                live["live_archive_present"] = True
                m_data = re.search(r"data-shipglows-archive-data[^>]*>(\[[\s\S]*?\])</script>", body, re.I)
                if m_data:
                    try:
                        parsed_arr = json.loads(m_data.group(1))
                        if isinstance(parsed_arr, list):
                            live["live_archive_ssr_count"] = len(parsed_arr)
                    except json.JSONDecodeError:
                        pass

    if saw_csp:
        live["live_csp_status"] = "blocked" if csp_issues_all else "ok"
        live["live_csp_issues"] = csp_issues_all
    return live


def _route_from_page_rel(rel_posix: str) -> str | None:
    if not rel_posix.startswith("src/pages/"):
        return None
    sub = rel_posix[len("src/pages/") :]
    sub = re.sub(r"\.(astro|md|mdx|html)$", "", sub)
    if sub.endswith("/index"):
        sub = sub[: -len("/index")]
    elif sub == "index":
        sub = ""
    return f"/{sub}" if sub else "/"


def _normalize_route(path: str) -> str:
    trimmed = path.strip() or "/"
    if not trimmed.startswith("/"):
        trimmed = f"/{trimmed}"
    return trimmed.rstrip("/") or "/"


def _collect_source_files(site_root: Path) -> list[tuple[str, str]]:
    files: list[tuple[str, str]] = []
    for base_name in ("src",):
        base = site_root / base_name
        if not base.is_dir():
            continue
        for dirpath, dirnames, filenames in os.walk(base):
            dirnames[:] = [d for d in sorted(dirnames) if d not in SKIP_DIRS]
            for fn in sorted(filenames):
                ext = Path(fn).suffix.lower()
                if ext not in CODE_EXTS:
                    continue
                fp = Path(dirpath) / fn
                rel = fp.relative_to(site_root).as_posix()
                if _is_test_path(rel):
                    continue
                try:
                    raw = fp.read_text(encoding="utf-8", errors="replace").removeprefix("\ufeff")
                except OSError:
                    continue
                files.append((rel, raw))
    for cfg in sorted(site_root.glob("astro.config.*")):
        try:
            raw = cfg.read_text(encoding="utf-8", errors="replace").removeprefix("\ufeff")
            files.append((cfg.relative_to(site_root).as_posix(), raw))
        except OSError:
            continue
    return files


def audit_site(
    target: str | Path,
    *,
    live: bool = False,
    use_env_config: bool = False,
    central_origin: str = DEFAULT_CENTRAL_EMAIL_ORIGIN,
    env_config: dict[str, Any] | None = None,
    http_probe_fn: Any = _http_probe,
    now: datetime | None = None,
) -> dict[str, Any]:
    site_root = _resolve_site_root(target)
    site_name = _site_display_name(site_root)
    current_time = now.astimezone(timezone.utc) if now is not None else datetime.now(timezone.utc)

    pkg_data: dict[str, Any] = {}
    try:
        pkg_data = json.loads((site_root / "package.json").read_text(encoding="utf-8", errors="replace").removeprefix("\ufeff"))
    except (OSError, json.JSONDecodeError):
        pass
    deps = {
        **(pkg_data.get("dependencies") if isinstance(pkg_data.get("dependencies"), dict) else {}),
        **(pkg_data.get("devDependencies") if isinstance(pkg_data.get("devDependencies"), dict) else {}),
    }
    has_shared_package = "@shipglows/astro-email" in deps

    source_files = _collect_source_files(site_root)
    uses_shared_signup = False
    uses_shared_section = False
    uses_shared_config = False
    uses_shared_archive = False
    uses_build_gate = False
    uses_central_client = False
    custom_central_forms: list[str] = []
    custom_email_forms: list[str] = []
    custom_archives: list[str] = []
    third_party_providers: dict[str, list[str]] = {}
    turnstile_wired = False
    fail_closed_turnstile_gate = False
    uses_enabled_env_gate = False
    privacy_link_present = False
    business_ids: set[str] = set()
    audience_ids: set[str] = set()
    sources: set[str] = set()
    return_to_urls: list[str] = []
    newsletter_paths: list[str] = []
    locales_detected: set[str] = set()
    all_element_ids: set[str] = set()
    ids_by_file: dict[str, set[str]] = {}
    cleaned_by_file: dict[str, str] = {}
    archive_pages_info: list[tuple[str, str, list[str]]] = []

    for rel, raw in source_files:
        cleaned = _strip_comments(raw)
        is_src = rel.startswith("src/")
        if not is_src:
            if BUILD_GATE_RE.search(cleaned):
                uses_build_gate = True
            continue

        cleaned_by_file[rel] = cleaned
        file_ids = set(ID_ATTR_RE.findall(cleaned))
        file_ids.update(ID_CONST_RE.findall(cleaned))
        ids_by_file[rel] = file_ids
        all_element_ids.update(file_ids)

        has_signup = bool(SHARED_SIGNUP_RE.search(cleaned))
        has_section = bool(SHARED_SECTION_RE.search(cleaned))
        has_archive = bool(SHARED_ARCHIVE_RE.search(cleaned))
        has_central_url = bool(CENTRAL_SUBSCRIBE_URL_RE.search(cleaned))
        has_email_form = bool(EMAIL_INPUT_FORM_RE.search(cleaned))

        if has_signup:
            uses_shared_signup = True
        if has_section:
            uses_shared_section = True
        if SHARED_CONFIG_RE.search(cleaned):
            uses_shared_config = True
        if has_archive:
            uses_shared_archive = True
        if BUILD_GATE_RE.search(cleaned):
            uses_build_gate = True
        if CENTRAL_CLIENT_RE.search(cleaned):
            uses_central_client = True
        if TURNSTILE_USE_RE.search(cleaned):
            turnstile_wired = True
        if TURNSTILE_GATE_RE.search(cleaned):
            fail_closed_turnstile_gate = True
        if ENABLED_ENV_GATE_RE.search(cleaned):
            uses_enabled_env_gate = True
        if (has_signup or has_central_url or has_email_form) and PRIVACY_LINK_RE.search(cleaned):
            privacy_link_present = True
        if has_central_url and not has_signup and not has_section and "middleware/" not in rel and re.search(r"<form\b", cleaned, re.I):
            custom_central_forms.append(rel)
        if CUSTOM_ARCHIVE_RE.search(cleaned) and not has_archive:
            custom_archives.append(rel)
        if has_email_form and not has_signup and not ADMIN_OR_AUTH_FILE_RE.search(rel):
            if NEWSLETTER_HINT_RE.search(rel) or NEWSLETTER_HINT_RE.search(cleaned):
                if rel not in custom_central_forms:
                    custom_email_forms.append(rel)

        for prov_id, _label, pattern in THIRD_PARTY_EMAIL_RULES:
            if pattern.search(cleaned):
                third_party_providers.setdefault(prov_id, []).append(rel)

        if has_signup or has_archive or has_central_url or NEWSLETTER_HINT_RE.search(rel):
            business_ids.update(BUSINESS_ID_RE.findall(cleaned))
            business_ids.update(BUSINESS_CONST_RE.findall(cleaned))
            audience_ids.update(AUDIENCE_ID_RE.findall(cleaned))
            audience_ids.update(AUDIENCE_CONST_RE.findall(cleaned))
            sources.update(SOURCE_ID_RE.findall(cleaned))
            sources.update(SOURCE_CONST_RE.findall(cleaned))
            return_to_urls.extend(RETURN_TO_URL_RE.findall(cleaned))

        if rel.startswith("src/pages/") and re.search(r"(?:^|/)(?:newsletter|abonnement|subscribe)(?:/|\.|$)", rel, re.I):
            route = _route_from_page_rel(rel)
            if route:
                newsletter_paths.append(route)
            if rel.startswith("src/pages/fr/"):
                locales_detected.add("fr")
            else:
                locales_detected.add("fr" if 'locale="fr"' in cleaned or "locale='fr'" in cleaned else "en")

        if has_archive and rel.startswith("src/pages/"):
            route = _route_from_page_rel(rel) or "/newsletter"
            hrefs = ARCHIVE_SUBSCRIBE_HREF_RE.findall(cleaned)
            archive_pages_info.append((rel, route, hrefs))

    # Check broken same-page subscribe anchors in shared archive pages (following local imports).
    broken_archive_anchors: list[str] = []
    for rel, route, hrefs in archive_pages_info:
        page_ids: set[str] = set()
        seen_rels: set[str] = set()
        queue = [rel]
        while queue:
            cur = queue.pop()
            if cur in seen_rels or cur not in cleaned_by_file:
                continue
            seen_rels.add(cur)
            page_ids.update(ids_by_file.get(cur, set()))
            cur_dir = (site_root / cur).parent
            for imp in re.findall(r"""\bfrom\s+["'](\.[^"']+)["']""", cleaned_by_file[cur]):
                for cand in (cur_dir / imp, cur_dir / f"{imp}.astro", cur_dir / f"{imp}.ts"):
                    try:
                        cand_rel = cand.resolve().relative_to(site_root).as_posix()
                    except ValueError:
                        continue
                    if cand_rel in cleaned_by_file and cand_rel not in seen_rels:
                        queue.append(cand_rel)
        for href in hrefs:
            if "#" not in href or "{" in href:
                continue
            path_part, frag = href.split("#", 1)
            frag = frag.strip()
            if not frag:
                continue
            same_page = (not path_part) or _normalize_route(path_part) == _normalize_route(route)
            if same_page and frag not in page_ids:
                broken_archive_anchors.append(f"{rel}: {href} (#{frag} missing)")

    primary_business_id = sorted(business_ids)[0] if business_ids else None
    site_url = _extract_site_url(site_root, site_name, return_to_urls)
    if site_url and site_name.lower() == "nococaine" and not primary_business_id:
        primary_business_id = "jarretelacoke"

    # Determine mode.
    has_any_newsletter_surface = any(
        [
            has_shared_package,
            uses_shared_signup,
            uses_shared_archive,
            bool(custom_central_forms),
            bool(custom_email_forms),
            bool(custom_archives),
            bool(third_party_providers),
            bool(newsletter_paths),
        ]
    )
    is_sequence_only = (
        has_any_newsletter_surface
        and not uses_shared_archive
        and not custom_archives
        and not newsletter_paths
        and (
            any(a != "newsletter" for a in audience_ids)
            or any("guide" in f.lower() for f in [*custom_email_forms, *[r for r, _ in source_files if "GuideSignup" in r]])
        )
    )
    mode = "none" if not has_any_newsletter_surface else ("sequence" if is_sequence_only else "newsletter")

    # CSP check from vercel.json.
    csp_headers = _read_vercel_csp_headers(site_root)
    csp_issues: list[str] = []
    if not csp_headers:
        csp_status = "none"
    else:
        for src, csp_val in csp_headers:
            for issue in check_csp_allows_newsletter(
                csp_val,
                central_origin=central_origin,
                site_origin=site_url,
                require_turnstile=True,
            ):
                label = f"{src}: {issue}"
                if label not in csp_issues:
                    csp_issues.append(label)
        csp_status = "blocked" if csp_issues else "ok"

    # Optional central config cross-check (strictly non-secret).
    effective_env_cfg = env_config if env_config is not None else (_read_non_secret_env_config() if use_env_config else None)
    central_match: dict[str, Any] | None = None
    if effective_env_cfg is not None:
        biz = effective_env_cfg["businesses"].get(primary_business_id or site_name.lower())
        if biz is not None:
            ps = biz.get("public_subscribe") or {}
            allowed_origins = ps.get("allowed_origins") or []
            origin_ok = bool(site_url and site_url in allowed_origins)
            central_match = {
                "registered": True,
                "business_id": biz["id"],
                "activated": biz["activated"],
                "provider": biz["provider"],
                "mode": biz["mode"],
                "turnstile_required": bool(ps.get("turnstile", False)),
                "origin_allowed": origin_ok,
                "sequences_count": biz["sequences_count"],
                "audiences_matched": sorted(audience_ids & set(ps.get("audiences") or [])),
            }
        else:
            central_match = {
                "registered": False,
                "business_id": primary_business_id,
                "activated": False,
                "origin_allowed": False,
            }

    # Optional read-only live probes.
    live_info: dict[str, Any] | None = None
    if live and mode != "none":
        live_info = _run_live_probes(
            site_origin=site_url,
            business_id=primary_business_id,
            locales=sorted(locales_detected) or ["fr"],
            newsletter_paths=sorted(set(newsletter_paths)),
            central_origin=central_origin,
            now=current_time,
            http_probe_fn=http_probe_fn,
        )

    # Adoption matrix per brick.
    adoption_status: dict[str, str] = {}
    if mode == "none":
        for key, _label, _target in ADOPTION_BRICKS:
            adoption_status[key] = "not_applicable"
    else:
        adoption_status["shared_package"] = "adopted" if has_shared_package else "missing"
        adoption_status["shared_signup"] = (
            "adopted"
            if uses_shared_signup
            else ("custom" if (custom_central_forms or custom_email_forms) else "missing")
        )
        adoption_status["shared_config"] = "adopted" if uses_shared_config else "missing"
        adoption_status["shared_archive"] = (
            "not_applicable"
            if mode == "sequence"
            else ("adopted" if uses_shared_archive else ("custom" if custom_archives else "missing"))
        )
        adoption_status["turnstile_wired"] = (
            "adopted" if (turnstile_wired and fail_closed_turnstile_gate) else ("custom" if turnstile_wired else "missing")
        )
        adoption_status["csp_ready"] = "adopted" if csp_status in ("ok", "none") else "missing"
        adoption_status["privacy_link"] = "adopted" if privacy_link_present else "missing"
        adoption_status["build_gate"] = "adopted" if uses_build_gate else "missing"

    # Findings, score and status.
    critical_issues: list[str] = []
    warnings: list[str] = []

    if mode != "none":
        if csp_status == "blocked":
            critical_issues.append(f"CSP dans vercel.json bloque la newsletter : {'; '.join(csp_issues)}")
        if third_party_providers:
            critical_issues.append(f"Intégration newsletter tierce détectée : {', '.join(sorted(third_party_providers))}")
        if live_info and live_info.get("checked"):
            if live_info.get("live_custom_central_form") and live_info.get("cors_preflight_status") == 403:
                critical_issues.append("Formulaire actif en production rejeté en 403 par le service central.")
            if live_info.get("live_custom_central_form") and not live_info.get("live_turnstile_present"):
                critical_issues.append("Formulaire central actif en production sans widget Turnstile.")
            if live_info.get("live_csp_status") == "blocked":
                critical_issues.append(f"CSP en production bloque Turnstile/CommandGlows : {'; '.join(live_info['live_csp_issues'])}")

        if custom_central_forms:
            warnings.append(f"Formulaire(s) central(aux) maison : {', '.join(custom_central_forms[:3])}")
        elif custom_email_forms:
            warnings.append(f"Formulaire(s) e-mail maison : {', '.join(custom_email_forms[:3])}")
        if uses_shared_signup and not turnstile_wired:
            warnings.append("Formulaire partagé sans clé Turnstile câblée.")
        elif turnstile_wired and not fail_closed_turnstile_gate:
            warnings.append("Clé Turnstile câblée sans garde-fou fail-closed (vérifier resolveNewsletterConfig ou gate explicite).")
        if broken_archive_anchors:
            warnings.append(f"Ancre d'inscription cassée dans l'archive : {'; '.join(broken_archive_anchors)}")
        if mode == "newsletter" and not uses_shared_archive and not custom_archives:
            warnings.append("Site newsletter sans page d'archive publique.")
        if central_match is not None and not central_match.get("registered") and not uses_enabled_env_gate:
            warnings.append("Entreprise absente de EMAIL_CONTROL_CONFIG.")
        if live_info and live_info.get("checked") and live_info.get("cors_preflight_status") == 403 and not uses_enabled_env_gate and not live_info.get("live_custom_central_form"):
            warnings.append("Origine refusée (403) par le service central.")

    is_pending = (
        mode != "none"
        and not critical_issues
        and uses_enabled_env_gate
        and (
            (central_match is not None and not central_match.get("registered"))
            or (live_info is not None and live_info.get("cors_preflight_status") == 403)
            or (live_info is not None and live_info.get("home_status") in (0, None))
            or site_url is None
        )
    )

    if mode == "none":
        status = "not_applicable"
        health_score: int | None = None
    elif critical_issues:
        status = "critical"
        health_score = max(10, 45 - 15 * len(critical_issues) - 5 * len(warnings))
    elif is_pending:
        status = "pending"
        health_score = 70
    elif warnings:
        status = "warning"
        health_score = max(45, 92 - 12 * len(warnings))
    else:
        status = "ready"
        health_score = 100 if uses_build_gate and uses_shared_config else 95

    if mode == "none":
        insight = "Aucune newsletter déclarée sur ce site."
    elif critical_issues:
        insight = critical_issues[0]
    elif is_pending:
        insight = "Préparée et désactivée proprement (en attente d’activation centrale ou domaine)."
    elif warnings:
        insight = warnings[0]
    else:
        insight = "Inscription centralisée et garde-fous prêts."

    return {
        "schema": AUDIT_SCHEMA,
        "audited_at": current_time.replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "name": site_name,
        "site_root": str(site_root),
        "site_url": site_url,
        "mode": mode,
        "status": status,
        "health_score": health_score,
        "insight": insight,
        "business_id": primary_business_id,
        "audiences": sorted(audience_ids),
        "sources": sorted(sources),
        "newsletter_paths": sorted(set(newsletter_paths)),
        "uses_shared_package": has_shared_package,
        "uses_shared_signup": uses_shared_signup,
        "uses_shared_section": uses_shared_section,
        "uses_shared_config": uses_shared_config,
        "uses_shared_archive": uses_shared_archive,
        "uses_build_gate": uses_build_gate,
        "uses_central_client": uses_central_client,
        "turnstile_wired": turnstile_wired,
        "fail_closed_turnstile_gate": fail_closed_turnstile_gate,
        "privacy_link_present": privacy_link_present,
        "custom_central_forms": custom_central_forms,
        "custom_email_forms": custom_email_forms,
        "custom_archives": custom_archives,
        "third_party_providers": third_party_providers,
        "broken_archive_anchors": broken_archive_anchors,
        "csp_status": csp_status,
        "csp_issues": csp_issues,
        "central_match": central_match,
        "live": live_info,
        "critical_issues": critical_issues,
        "warnings": warnings,
        "adoption_status": adoption_status,
    }


def _discover_portfolio_targets(
    paths: list[str], workspace: str | Path, max_sites: int
) -> tuple[list[Path], list[dict[str, Any]], bool]:
    site_roots: list[Path] = []
    errors: list[dict[str, Any]] = []
    seen: set[Path] = set()

    if paths:
        for raw_path in paths:
            try:
                resolved = _resolve_site_root(raw_path)
            except EmailAuditError as exc:
                errors.append({"name": Path(raw_path).name or raw_path, "site_root": raw_path, "code": exc.code, "error": exc.message})
                continue
            if resolved not in seen:
                seen.add(resolved)
                site_roots.append(resolved)
        truncated = len(site_roots) > max_sites
        return (site_roots[:max_sites], errors, truncated)

    ws = Path(workspace).expanduser().resolve()
    if not ws.is_dir():
        raise EmailAuditError("NOT_FOUND", f"Workspace directory not found: {ws}", exit_code=1)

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
    status_rank = {"critical": 0, "warning": 1, "pending": 2, "ready": 3, "not_applicable": 4}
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
        "applicable_count": sum(1 for r in ranked if r["mode"] != "none"),
        "critical_count": sum(1 for r in ranked if r["status"] == "critical"),
        "warning_count": sum(1 for r in ranked if r["status"] == "warning"),
        "pending_count": sum(1 for r in ranked if r["status"] == "pending"),
        "ready_count": sum(1 for r in ranked if r["status"] == "ready"),
        "not_applicable_count": sum(1 for r in ranked if r["status"] == "not_applicable"),
        "shared_package_count": sum(1 for r in ranked if r["uses_shared_package"]),
        "csp_blocked_sites": sum(1 for r in ranked if r["mode"] != "none" and r["csp_status"] == "blocked"),
        "custom_central_form_sites": sum(1 for r in ranked if r["custom_central_forms"]),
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


def resolve_email_audit_snapshot_path() -> Path:
    override = os.environ.get(EMAIL_AUDIT_HISTORY_ENV, "").strip()
    if override:
        return Path(override)
    local_app_data = os.environ.get("LOCALAPPDATA", "").strip()
    if os.name == "nt" or local_app_data:
        base = Path(local_app_data) if local_app_data else (Path.home() / "AppData" / "Local")
        return base / "ShipGlows" / "AuditHistory" / EMAIL_AUDIT_HISTORY_FILENAME
    state_home = os.environ.get("XDG_STATE_HOME", "").strip()
    base = Path(state_home) if state_home else (Path.home() / ".local" / "state")
    return base / "shipglows" / "audit-history" / EMAIL_AUDIT_HISTORY_FILENAME


def _atomic_write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    serialized = json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    fd, tmp_name = tempfile.mkstemp(dir=str(path.parent), prefix=".email-audit-", suffix=".tmp")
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
        print(f"warning: ignoring unreadable email audit snapshot '{path}': {exc}", file=sys.stderr)
        return None
    if not isinstance(data, dict) or data.get("schema") != PORTFOLIO_SCHEMA:
        return None
    if not isinstance(data.get("sites"), list):
        return None
    return data


def save_portfolio_snapshot(snapshot: dict[str, Any], snapshot_path: Path | None = None) -> Path | None:
    target = snapshot_path if snapshot_path is not None else resolve_email_audit_snapshot_path()
    try:
        _atomic_write_json(target, snapshot)
        return target
    except (OSError, ValueError, TypeError) as exc:
        print(f"warning: failed to persist email audit snapshot '{target}': {exc}", file=sys.stderr)
        return None


def upsert_site_snapshot(site_report: dict[str, Any], snapshot_path: Path | None = None) -> Path | None:
    target = snapshot_path if snapshot_path is not None else resolve_email_audit_snapshot_path()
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
    live: bool = False,
    use_env_config: bool = False,
    central_origin: str = DEFAULT_CENTRAL_EMAIL_ORIGIN,
    http_probe_fn: Any = _http_probe,
    now: datetime | None = None,
) -> dict[str, Any]:
    if max_sites < 1 or max_sites > MAX_PORTFOLIO_SITES_CAP:
        raise EmailAuditError(
            "INVALID_PARAM",
            f"--max-sites must be between 1 and {MAX_PORTFOLIO_SITES_CAP}.",
            exit_code=2,
        )
    current_time = now.astimezone(timezone.utc) if now is not None else datetime.now(timezone.utc)
    env_cfg = _read_non_secret_env_config() if use_env_config else None
    site_roots, errors, truncated = _discover_portfolio_targets(paths, workspace, max_sites)
    results: list[dict[str, Any]] = []
    for root in site_roots:
        try:
            results.append(
                audit_site(
                    root,
                    live=live,
                    use_env_config=use_env_config,
                    central_origin=central_origin,
                    env_config=env_cfg,
                    http_probe_fn=http_probe_fn,
                    now=current_time,
                )
            )
        except EmailAuditError as exc:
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
    score_str = f"{report['health_score']}/100" if report["health_score"] is not None else "n/a"
    lines = [
        f"# Newsletter & Central Email Audit — {report['name']}",
        "",
        f"- **Mode:** {report['mode']} | **Status:** {report['status']} | **Score:** {score_str}",
        f"- **Insight:** {report['insight']}",
        f"- **Shared package:** {report['uses_shared_package']} (signup: {report['uses_shared_signup']}, section: {report['uses_shared_section']}, config: {report['uses_shared_config']}, archive: {report['uses_shared_archive']}, gate: {report['uses_build_gate']})",
        f"- **Turnstile wired:** {report['turnstile_wired']} (fail-closed gate: {report['fail_closed_turnstile_gate']})",
        f"- **CSP status:** {report['csp_status']}",
    ]
    if report["live"]:
        lv = report["live"]
        lines.append(
            f"- **Live:** preflight={lv['cors_preflight_status']}, issues={lv['issues_status']} (count={lv['issues_count']}), live_csp={lv['live_csp_status']}, live_turnstile={lv['live_turnstile_present']}"
        )
    return "\n".join(lines)


def _render_portfolio_markdown(report: dict[str, Any]) -> str:
    totals = report["totals"]
    lines = [
        "# Newsletter & Central Email Portfolio Audit",
        "",
        f"- **Sites audited:** {totals['sites_count']} (applicable: {totals['applicable_count']}, critical: {totals['critical_count']}, warning: {totals['warning_count']}, pending: {totals['pending_count']}, ready: {totals['ready_count']}, n/a: {totals['not_applicable_count']})",
        f"- **Average health score:** {totals['avg_health_score']}",
        f"- **Shared package:** {totals['shared_package_count']}/{totals['applicable_count']} | **CSP blocked:** {totals['csp_blocked_sites']} | **Custom central forms:** {totals['custom_central_form_sites']}",
    ]
    if report["sites"]:
        lines.extend(
            [
                "",
                "## Ranking (Worst First)",
                "",
                "| Site | Mode | Status | Score | Shared | Turnstile | CSP | CORS | Issues | Insight |",
                "| --- | --- | --- | ---: | --- | --- | --- | --- | --- | --- |",
            ]
        )
        for s in report["sites"]:
            score = "-" if s["health_score"] is None else str(s["health_score"])
            lv = s.get("live") or {}
            cors = str(lv.get("cors_preflight_status") or "-")
            issues_cell = "-" if lv.get("issues_count") is None else str(lv["issues_count"])
            lines.append(
                f"| {s['name']} | {s['mode']} | {s['status']} | {score} | "
                f"{'yes' if s['uses_shared_signup'] else ('custom' if s['custom_central_forms'] or s['custom_email_forms'] else 'no')} | "
                f"{'ok' if s['turnstile_wired'] and s['fail_closed_turnstile_gate'] else ('partial' if s['turnstile_wired'] else 'no')} | "
                f"{s['csp_status']} | {cors} | {issues_cell} | {s['insight']} |"
            )
    if report.get("adoption_matrix"):
        lines.extend(
            [
                "",
                "## Shared Bricks Adoption",
                "",
                "| Brick | Target | Adopted | Custom | Applicable |",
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
    parser.add_argument("--live", action="store_true", help="Run strictly read-only HTTP GET/OPTIONS probes against central API and live site.")
    parser.add_argument("--use-env-config", action="store_true", help="Cross-check non-secret metadata from EMAIL_CONTROL_CONFIG in environment.")
    parser.add_argument("--central-origin", default=DEFAULT_CENTRAL_EMAIL_ORIGIN, help="Central email API origin (default: https://www.commandglows.com).")
    parser.add_argument("--format", choices=("json", "markdown"), default="json", help="Output format (default: json).")
    parser.add_argument("--no-save", action="store_true", help="Do not persist the audit result into the local portfolio snapshot.")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="shipglows-email-audit",
        description="Deterministic read-only ShipGlows newsletter & central email audit CLI (100% Python stdlib).",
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


def _email_error_classifier(exit_code: int, message: str, stdout_data: Any, native_code: str | None) -> dict[str, Any]:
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
    return "web.email_audit_portfolio" if _extract_subcommand(argv) == "portfolio" else "web.email_audit_site"


def _legacy_main(argv: list[str] | None = None, *, now: datetime | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    args = build_parser().parse_args(argv)
    origin = _normalize_origin(args.central_origin)
    if not origin:
        print(json.dumps({"code": "INVALID_PARAM", "error": f"Invalid --central-origin: {args.central_origin}"}), file=sys.stderr)
        return 2
    try:
        if args.subcommand == "site":
            result = audit_site(
                args.path,
                live=args.live,
                use_env_config=args.use_env_config,
                central_origin=origin,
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
                live=args.live,
                use_env_config=args.use_env_config,
                central_origin=origin,
                now=now,
            )
            if not args.no_save:
                save_portfolio_snapshot(result)
            rendered = (
                _render_portfolio_markdown(result)
                if args.format == "markdown"
                else json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False)
            )
    except EmailAuditError as exc:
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
            "web.email_audit_site",
            lambda clean: _legacy_main(clean, now=now),
            raw_argv,
            command_resolver=_resolve_command_id,
            error_classifier=_email_error_classifier,
        )
        if wrapped is not None:
            return wrapped
    return _legacy_main(argv, now=now)


if __name__ == "__main__":
    raise SystemExit(main())
