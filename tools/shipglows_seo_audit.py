#!/usr/bin/env python3
"""Deterministic, read-only technical SEO & AEO audit CLI (zero paid APIs).

Supports `page <url>` (deep single-page SEO + AEO audit with optional free local
Playwright JS-vs-HTML comparison), `site <url>` (bounded sitemap discovery
and multi-URL audit up to 100 URLs), `perf <url>` (real mobile CWV & transfer-byte
measurement via local Playwright CDP), and `portfolio <urls...>` (ranked cross-site radar).
Works on any plan including free tiers.
"""

from __future__ import annotations

import argparse
from collections import defaultdict
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from dataclasses import dataclass
from datetime import datetime, timezone
import gzip
from html.parser import HTMLParser
from http.client import HTTPException
import ipaddress
import json
import math
import os
from pathlib import Path
import re
import shutil
import socket
import statistics
import subprocess
import sys
import tempfile
import time
from typing import Any, Callable
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlsplit, urlunsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
import xml.etree.ElementTree as ET
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from shipglows_html import html_to_markdown, looks_like_js_shell, visible_text_length  # noqa: E402
from shipglows_http import load_contract_bridge  # noqa: E402
from shipglows_openpagerank import (  # noqa: E402
    API_KEY_ENV as OPR_API_KEY_ENV,
    DEFAULT_TIMEOUT as OPR_DEFAULT_TIMEOUT,
    MAX_TIMEOUT as OPR_MAX_TIMEOUT,
    OpenPageRankError,
    check_health as opr_check_health,
    check_usage as opr_check_usage,
    lookup_authority as opr_lookup_authority,
)

MAX_REDIRECTS = 10
MAX_HTML_BYTES = 5_000_000
MAX_SITEMAP_BYTES = 10_000_000
MAX_SITE_FILE_BYTES = 512 * 1024
MAX_SITEMAP_CHILDREN = 10
MAX_SITEMAP_TOTAL_URLS_LIMIT = 50_000
MAX_SITEMAP_GOOGLE_BYTES = 50 * 1024 * 1024

DEFAULT_PAGE_TIMEOUT = 15.0
MAX_PAGE_TIMEOUT = 45.0
DEFAULT_SITE_TIMEOUT = 10.0
MAX_SITE_TIMEOUT = 30.0
DEFAULT_SITE_MAX_URLS = 50
MAX_SITE_URLS_CAP = 100
DEFAULT_SITE_MAX_SECONDS = 45.0
MAX_SITE_SECONDS_CAP = 55.0
DEFAULT_CONCURRENCY = 6
MAX_CONCURRENCY = 10
PLAYWRIGHT_TIMEOUT_MS = 20_000

DEFAULT_PERF_RUNS = 3
MAX_PERF_RUNS = 5
DEFAULT_PERF_TIMEOUT = 25.0
MAX_PORTFOLIO_URLS = 30
PERF_JS_WARN_BYTES = 250 * 1024
PERF_JS_CRITICAL_BYTES = 500 * 1024
PERF_CSS_WARN_BYTES = 80 * 1024
PERF_IMAGE_WARN_BYTES = 500 * 1024

STANDARD_USER_AGENT = "Mozilla/5.0 (compatible; ShipGlows-SEO-Audit/1.0)"
AI_BOT_USER_AGENT = "OAI-SearchBot/1.0 (+https://openai.com/searchbot)"
HTML_ACCEPT = "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"
TEXT_ACCEPT = "text/plain,text/markdown,text/*;q=0.9,*/*;q=0.8"
XML_ACCEPT = "application/xml,text/xml,application/gzip;q=0.9,*/*;q=0.8"

AI_BOT_TIERS: dict[str, tuple[str, ...]] = {
    "training": ("GPTBot", "ClaudeBot", "Google-Extended", "CCBot", "Bytespider", "Meta-ExternalAgent"),
    "search_retrieval": ("OAI-SearchBot", "Claude-SearchBot", "PerplexityBot", "Applebot-Extended"),
    "on_demand_fetch": ("ChatGPT-User", "Claude-User", "Perplexity-User"),
}

_CHAR_PIXEL_WIDTHS: dict[str, float] = {
    " ": 4.0, "!": 4.0, "\"": 5.0, "#": 8.0, "$": 8.0, "%": 12.0, "&": 10.0, "'": 3.0,
    "(": 5.0, ")": 5.0, "*": 6.0, "+": 8.0, ",": 4.0, "-": 5.0, ".": 4.0, "/": 4.0,
    ":": 4.0, ";": 4.0, "<": 8.0, "=": 8.0, ">": 8.0, "?": 8.0, "@": 14.0, "[": 4.0,
    "\\": 4.0, "]": 4.0, "^": 7.0, "_": 8.0, "`": 5.0, "{": 5.0, "|": 4.0, "}": 5.0, "~": 8.0,
    "i": 3.5, "j": 3.5, "l": 3.5, "I": 4.0, "f": 4.5, "r": 5.0, "t": 4.5,
    "c": 7.5, "e": 8.0, "a": 8.0, "o": 8.5, "s": 7.5, "n": 8.5, "u": 8.5, "z": 7.5,
    "v": 7.5, "x": 7.5, "y": 7.5, "k": 7.5, "b": 8.5, "d": 8.5, "g": 8.5, "h": 8.5,
    "p": 8.5, "q": 8.5, "m": 12.5, "w": 11.0,
    "A": 10.0, "B": 10.0, "C": 10.5, "D": 10.5, "E": 9.5, "F": 9.0, "G": 11.0,
    "H": 10.5, "J": 7.5, "K": 10.0, "L": 8.5, "M": 12.5, "N": 10.5, "O": 11.5,
    "P": 9.5, "Q": 11.5, "R": 10.5, "S": 10.0, "T": 9.0, "U": 10.5, "V": 10.0,
    "W": 14.0, "X": 10.0, "Y": 10.0, "Z": 9.0,
}

_QUESTION_HEADING_RE = re.compile(
    r"^(?:who|what|when|where|why|how|which|can|does|do|is|are|should|will|"
    r"qui|que|quoi|quand|où|ou|pourquoi|comment|quel|quelle|quels|quelles|combien|est-ce|peut|faut-il)\b",
    re.IGNORECASE,
)
_ISO_8601_RE = re.compile(
    r"^\d{4}-\d{2}-\d{2}(?:T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:?\d{2})?)?$"
)
_HREFLANG_RE = re.compile(r"^(?:x-default|[a-z]{2,3}(?:-[A-Za-z0-9]{2,8})*)$")
_LINK_CANONICAL_RE = re.compile(r"<([^>]+)>\s*;([^,]+)")
_REL_ATTR_RE = re.compile(r'\brel\s*=\s*(?:"([^"]*)"|\'([^\']*)\'|([^\s,;]+))', re.IGNORECASE)
_WAF_CHALLENGE_MARKERS = (
    "cf-browser-verification",
    "__cf_chl_",
    "attention required! | cloudflare",
    "just a moment...",
    "verify you are human",
    "enable javascript and cookies to continue",
)

_RICH_RESULT_RULES: dict[str, dict[str, Any]] = {
    "Article": {"required": (("headline",), ("author",), ("datePublished",)), "recommended": ("image", "dateModified", "publisher")},
    "BlogPosting": {"required": (("headline",), ("author",), ("datePublished",)), "recommended": ("image", "dateModified", "publisher")},
    "NewsArticle": {"required": (("headline",), ("author",), ("datePublished",)), "recommended": ("image", "dateModified", "publisher")},
    "FAQPage": {"required": (("mainEntity",),), "recommended": ()},
    "HowTo": {"required": (("name",), ("step",)), "recommended": ("totalTime", "supply", "tool")},
    "Product": {"required": (("name",), ("offers", "review", "aggregateRating")), "recommended": ("image", "description", "brand", "sku")},
    "SoftwareApplication": {"required": (("name",), ("offers", "aggregateRating")), "recommended": ("applicationCategory", "operatingSystem")},
    "Organization": {"required": (("name",),), "recommended": ("url", "logo", "sameAs")},
    "Person": {"required": (("name",),), "recommended": ("url", "sameAs", "jobTitle")},
    "BreadcrumbList": {"required": (("itemListElement",),), "recommended": ()},
    "WebSite": {"required": (("name",), ("url",)), "recommended": ("potentialAction",)},
    "LocalBusiness": {"required": (("name",), ("address",)), "recommended": ("telephone", "openingHoursSpecification", "url")},
    "Event": {"required": (("name",), ("startDate",), ("location",)), "recommended": ("description", "image", "offers")},
}


class AuditCliError(RuntimeError):
    """Structured CLI error mapped explicitly to ShipGlows error codes."""

    def __init__(
        self,
        code: str,
        message: str,
        *,
        exit_code: int = 1,
        details: dict[str, Any] | None = None,
        operator_actions: tuple[str, ...] = (),
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.exit_code = exit_code
        self.details = details
        self.operator_actions = operator_actions


@dataclass(frozen=True)
class NodePlaywrightRuntime:
    node_path: Path
    cli_path: Path
    package_json: Path


class _NoRedirectHandler(HTTPRedirectHandler):
    """Refuse urllib auto-redirects so every hop undergoes SSRF validation."""

    def redirect_request(self, req, fp, code, msg, headers, new_url):
        return None


_DEFAULT_OPENER = build_opener(_NoRedirectHandler())


def _finite_round(value: float, digits: int = 3) -> float:
    if not math.isfinite(value):
        return 0.0
    return round(value, digits)


def estimate_pixel_width(text: str) -> int:
    """Estimate deterministic desktop SERP pixel width for title/meta text."""
    total = 0.0
    for ch in text:
        if ch in _CHAR_PIXEL_WIDTHS:
            total += _CHAR_PIXEL_WIDTHS[ch]
        elif ch.isdigit():
            total += 8.0
        elif ch.isupper():
            total += 10.0
        elif ch.isascii():
            total += 8.0
        else:
            total += 10.0
    return int(round(total))


def _resolve_host_ips(
    hostname: str,
    port: int,
    resolver: Callable[..., list[Any]] | None = None,
) -> list[ipaddress.IPv4Address | ipaddress.IPv6Address]:
    fn = resolver or socket.getaddrinfo
    try:
        entries = fn(hostname, port, type=socket.SOCK_STREAM)
    except OSError as exc:
        raise AuditCliError("NETWORK_ERROR", f"DNS resolution failed for {hostname}: {exc}") from None
    ips: list[ipaddress.IPv4Address | ipaddress.IPv6Address] = []
    for entry in entries:
        sockaddr = entry[4] if len(entry) > 4 else ()
        if not sockaddr:
            continue
        raw_ip = str(sockaddr[0]).split("%", 1)[0]
        try:
            ips.append(ipaddress.ip_address(raw_ip))
        except ValueError:
            continue
    return ips


def validate_target_url(
    raw_url: str,
    *,
    allow_local: bool = False,
    resolver: Callable[..., list[Any]] | None = None,
    check_dns: bool = True,
) -> str:
    """Validate URL syntax and enforce SSRF protections unless allow_local=True."""
    candidate = raw_url.strip()
    if not candidate:
        raise AuditCliError("INVALID_PARAM", "URL must not be empty.", exit_code=2)
    try:
        parsed = urlsplit(candidate)
        scheme = parsed.scheme.lower()
        hostname = (parsed.hostname or "").strip().rstrip(".")
        port = parsed.port
    except ValueError:
        raise AuditCliError("INVALID_PARAM", f"Invalid URL: {raw_url!r}.", exit_code=2) from None

    if scheme not in ("http", "https") or not hostname:
        raise AuditCliError("INVALID_PARAM", f"URL must use http:// or https:// with a valid host: {raw_url!r}.", exit_code=2)
    if parsed.username is not None or parsed.password is not None:
        raise AuditCliError("REFUSED", "URLs with embedded credentials are refused.")

    lowered_host = hostname.lower()
    if not allow_local:
        if lowered_host == "localhost" or lowered_host.endswith(".localhost") or lowered_host.endswith(".local"):
            raise AuditCliError("REFUSED", f"Local host {hostname!r} is refused without --allow-local.")
        try:
            literal_ip = ipaddress.ip_address(hostname)
        except ValueError:
            literal_ip = None
        if literal_ip is not None:
            if not literal_ip.is_global:
                raise AuditCliError("REFUSED", f"Non-global IP {literal_ip} is refused without --allow-local.")
        elif check_dns:
            effective_port = port or (443 if scheme == "https" else 80)
            for resolved_ip in _resolve_host_ips(hostname, effective_port, resolver=resolver):
                if not resolved_ip.is_global:
                    raise AuditCliError(
                        "REFUSED",
                        f"Host {hostname!r} resolved to non-global IP {resolved_ip}; refused without --allow-local.",
                    )

    path = parsed.path or "/"
    netloc = parsed.netloc
    return urlunsplit((scheme, netloc, path, parsed.query, ""))


def _origin_of(url: str) -> str:
    parsed = urlsplit(url)
    return f"{parsed.scheme.lower()}://{parsed.netloc}"


def _host_of(url: str) -> str:
    return (urlsplit(url).hostname or "").lower().rstrip(".")


def _decode_body(raw_bytes: bytes, content_encoding: str, content_type: str, max_bytes: int) -> tuple[bytes, str]:
    data = raw_bytes
    enc = content_encoding.lower()
    if "gzip" in enc or data[:2] == b"\x1f\x8b":
        try:
            data = gzip.decompress(data)[: max_bytes + 1]
        except OSError:
            pass
    elif "deflate" in enc:
        try:
            data = zlib.decompress(data)[: max_bytes + 1]
        except zlib.error:
            try:
                data = zlib.decompress(data, -zlib.MAX_WBITS)[: max_bytes + 1]
            except zlib.error:
                pass
    charset = "utf-8"
    match = re.search(r"charset\s*=\s*['\"]?([A-Za-z0-9._-]+)", content_type, re.IGNORECASE)
    if match:
        charset = match.group(1)
    try:
        text = data.decode(charset, "replace")
    except LookupError:
        text = data.decode("utf-8", "replace")
    return data, text


def _open_request(opener: Any, request: Request, timeout: float):
    if opener is None:
        return _DEFAULT_OPENER.open(request, timeout=timeout)
    if hasattr(opener, "open"):
        return opener.open(request, timeout=timeout)
    return opener(request, timeout=timeout)


def _extract_headers(headers: Any) -> dict[str, str]:
    if headers is None:
        return {
            "content_type": "",
            "x_robots_tag": "",
            "link_header": "",
            "server": "",
            "cf_ray": "",
            "cf_mitigated": "",
            "content_encoding": "",
        }
    return {
        "content_type": str(headers.get("Content-Type", "") or ""),
        "x_robots_tag": str(headers.get("X-Robots-Tag", "") or ""),
        "link_header": ", ".join(headers.get_all("Link") or []) if hasattr(headers, "get_all") else str(headers.get("Link", "") or ""),
        "server": str(headers.get("Server", "") or ""),
        "cf_ray": str(headers.get("CF-Ray", "") or ""),
        "cf_mitigated": str(headers.get("CF-Mitigated", "") or ""),
        "content_encoding": str(headers.get("Content-Encoding", "") or ""),
    }


def http_fetch(
    url: str,
    *,
    user_agent: str = STANDARD_USER_AGENT,
    accept: str = HTML_ACCEPT,
    timeout: float = DEFAULT_PAGE_TIMEOUT,
    max_bytes: int = MAX_HTML_BYTES,
    allow_local: bool = False,
    opener: Any = None,
    resolver: Callable[..., list[Any]] | None = None,
) -> dict[str, Any]:
    """Perform a read-only GET fetch following up to MAX_REDIRECTS with SSRF checks per hop."""
    check_dns = (resolver is not None) or (opener is None)
    requested_url = validate_target_url(url, allow_local=allow_local, resolver=resolver, check_dns=check_dns)
    current_url = requested_url
    redirect_chain: list[dict[str, Any]] = []
    started = time.monotonic()

    for hop in range(MAX_REDIRECTS + 1):
        current_url = validate_target_url(current_url, allow_local=allow_local, resolver=resolver, check_dns=check_dns)
        req = Request(
            current_url,
            headers={
                "User-Agent": user_agent,
                "Accept": accept,
                "Accept-Encoding": "gzip, deflate",
            },
            method="GET",
        )
        status_code: int
        hdrs_obj: Any = None
        raw_body = b""
        try:
            with _open_request(opener, req, timeout) as resp:
                status_code = int(getattr(resp, "status", None) or resp.getcode() or 200)
                hdrs_obj = getattr(resp, "headers", None)
                if status_code not in (301, 302, 303, 307, 308):
                    raw_body = resp.read(max_bytes + 1)
        except HTTPError as http_err:
            status_code = int(http_err.code)
            hdrs_obj = getattr(http_err, "headers", None)
            try:
                if status_code not in (301, 302, 303, 307, 308):
                    raw_body = http_err.read(max_bytes + 1)
            finally:
                http_err.close()
        except TimeoutError:
            raise AuditCliError("OPERATION_TIMEOUT", f"Timed out fetching {current_url} after {timeout:g}s.") from None
        except URLError as url_err:
            reason = getattr(url_err, "reason", url_err)
            if isinstance(reason, TimeoutError):
                raise AuditCliError("OPERATION_TIMEOUT", f"Timed out fetching {current_url} after {timeout:g}s.") from None
            raise AuditCliError("NETWORK_ERROR", f"Network error fetching {current_url}: {reason}") from None
        except (OSError, HTTPException) as net_err:
            raise AuditCliError("NETWORK_ERROR", f"HTTP error fetching {current_url}: {net_err}") from None

        location = hdrs_obj.get("Location") if hdrs_obj is not None else None
        if status_code in (301, 302, 303, 307, 308) and location:
            next_url = urljoin(current_url, str(location).strip())
            redirect_chain.append({"url": current_url, "status_code": status_code, "location": next_url})
            if hop >= MAX_REDIRECTS:
                raise AuditCliError("NETWORK_ERROR", f"Exceeded maximum redirect limit ({MAX_REDIRECTS}) from {requested_url}.")
            current_url = next_url
            continue

        elapsed_ms = int(round((time.monotonic() - started) * 1000))
        truncated = len(raw_body) > max_bytes
        if truncated:
            raw_body = raw_body[:max_bytes]
        hdrs = _extract_headers(hdrs_obj)
        decoded_bytes_raw, text = _decode_body(raw_body, hdrs["content_encoding"], hdrs["content_type"], max_bytes)
        if len(decoded_bytes_raw) > max_bytes:
            truncated = True
            decoded_bytes_raw = decoded_bytes_raw[:max_bytes]
            text = text[:max_bytes]
        return {
            "requested_url": requested_url,
            "final_url": current_url,
            "status_code": status_code,
            "redirect_chain": redirect_chain,
            "redirect_count": len(redirect_chain),
            "response_time_ms": elapsed_ms,
            "decoded_bytes": len(decoded_bytes_raw),
            "truncated": truncated,
            "headers": {k: v for k, v in hdrs.items() if k != "content_encoding"},
            "raw_bytes": decoded_bytes_raw,
            "text": text,
        }

    raise AuditCliError("NETWORK_ERROR", f"Redirect loop fetching {requested_url}.")


def _extract_http_link_canonicals(link_header: str, base_url: str) -> list[str]:
    if not link_header:
        return []
    found: list[str] = []
    for match in _LINK_CANONICAL_RE.finditer(link_header):
        target, params = match.group(1).strip(), match.group(2)
        rel_match = _REL_ATTR_RE.search(params)
        if not rel_match:
            continue
        rel_val = (rel_match.group(1) or rel_match.group(2) or rel_match.group(3) or "").lower()
        if "canonical" in rel_val.split() and target:
            found.append(urljoin(base_url, target))
    return found


class _SeoPageParser(HTMLParser):
    """Extract technical SEO, AEO, and JSON-LD fields from raw HTML without dropping <head>."""

    def __init__(self, base_url: str) -> None:
        super().__init__(convert_charrefs=True)
        self.base_url = base_url
        self.base_host = _host_of(base_url)

        self.titles: list[str] = []
        self._in_title = False
        self._title_buf: list[str] = []

        self.meta_by_name: dict[str, list[str]] = defaultdict(list)
        self.meta_by_prop: dict[str, list[str]] = defaultdict(list)
        self.html_canonicals: list[str] = []
        self.hreflangs: list[dict[str, str]] = []
        self.has_author_link = False

        self.headings: list[tuple[int, str]] = []
        self._heading_level: int | None = None
        self._heading_buf: list[str] = []

        self.image_total = 0
        self.image_missing_alt_count = 0
        self.sample_missing_alt: list[str] = []

        self.internal_links = 0
        self.external_links = 0
        self.nofollow_links = 0

        self.list_count = 0
        self.table_count = 0
        self.time_tag_count = 0

        self.json_ld_raw: list[str] = []
        self._in_json_ld = False
        self._json_ld_buf: list[str] = []
        self._skip_text_depth = 0
        self._skip_stack: list[str] = []

        self._chrome_depth = 0
        self._chrome_stack: list[str] = []
        self._in_p = False
        self._p_buf: list[str] = []
        self.substantive_paragraphs: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        attr_map: dict[str, str] = {}
        for k, v in attrs:
            if k:
                attr_map[k.lower()] = (v or "").strip()

        if t in ("nav", "header", "footer", "aside"):
            self._chrome_depth += 1
            self._chrome_stack.append(t)

        if t == "title":
            self._in_title = True
            self._title_buf = []
        elif t == "meta":
            content = attr_map.get("content", "")
            name = attr_map.get("name", "").lower()
            prop = attr_map.get("property", "").lower()
            if name and content:
                self.meta_by_name[name].append(content)
            if prop and content:
                self.meta_by_prop[prop].append(content)
        elif t == "link":
            rel_tokens = attr_map.get("rel", "").lower().split()
            href = attr_map.get("href", "")
            if "canonical" in rel_tokens and href:
                self.html_canonicals.append(urljoin(self.base_url, href))
            if "alternate" in rel_tokens and attr_map.get("hreflang") and href:
                self.hreflangs.append({"lang": attr_map["hreflang"].lower(), "href": urljoin(self.base_url, href)})
            if "author" in rel_tokens:
                self.has_author_link = True
        elif re.fullmatch(r"h[1-6]", t):
            self._heading_level = int(t[1])
            self._heading_buf = []
        elif t == "img":
            self.image_total += 1
            alt_val = attr_map.get("alt")
            if alt_val is None or not alt_val.strip():
                self.image_missing_alt_count += 1
                if len(self.sample_missing_alt) < 10:
                    self.sample_missing_alt.append(attr_map.get("src", "(missing src)")[:200])
        elif t == "a":
            href = attr_map.get("href", "")
            if href and not href.startswith(("#", "javascript:", "mailto:", "tel:")):
                resolved = urljoin(self.base_url, href)
                host = _host_of(resolved)
                if host == self.base_host:
                    self.internal_links += 1
                elif host:
                    self.external_links += 1
                rel_tokens = attr_map.get("rel", "").lower().split()
                if "nofollow" in rel_tokens:
                    self.nofollow_links += 1
        elif t in ("ul", "ol"):
            self.list_count += 1
        elif t == "table":
            self.table_count += 1
        elif t == "time":
            self.time_tag_count += 1
        elif t == "p" and self._chrome_depth == 0:
            self._in_p = True
            self._p_buf = []
        elif t == "script":
            media = attr_map.get("type", "").split(";", 1)[0].strip().lower()
            if media == "application/ld+json":
                self._in_json_ld = True
                self._json_ld_buf = []
            else:
                self._skip_text_depth += 1
                self._skip_stack.append("script")
        elif t in ("style", "noscript", "template"):
            self._skip_text_depth += 1
            self._skip_stack.append(t)

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if self._chrome_stack and t == self._chrome_stack[-1]:
            self._chrome_stack.pop()
            self._chrome_depth = max(0, self._chrome_depth - 1)
        if t == "title" and self._in_title:
            self._in_title = False
            text = " ".join("".join(self._title_buf).split())
            if text:
                self.titles.append(text)
        elif re.fullmatch(r"h[1-6]", t) and self._heading_level == int(t[1]):
            text = " ".join("".join(self._heading_buf).split())
            self.headings.append((self._heading_level, text))
            self._heading_level = None
        elif t == "p" and self._in_p:
            self._in_p = False
            text = " ".join("".join(self._p_buf).split())
            if len(text) >= 40:
                self.substantive_paragraphs.append(text)
        elif t == "script" and self._in_json_ld:
            self._in_json_ld = False
            raw = "".join(self._json_ld_buf).strip()
            if raw:
                self.json_ld_raw.append(raw)
        elif self._skip_stack and t == self._skip_stack[-1]:
            self._skip_stack.pop()
            self._skip_text_depth = max(0, self._skip_text_depth - 1)

    def handle_data(self, data: str) -> None:
        if self._in_json_ld:
            self._json_ld_buf.append(data)
            return
        if self._skip_text_depth > 0:
            return
        if self._in_title:
            self._title_buf.append(data)
        if self._heading_level is not None:
            self._heading_buf.append(data)
        if self._in_p:
            self._p_buf.append(data)


def _normalize_schema_types(raw_type: Any) -> list[str]:
    if isinstance(raw_type, str):
        items = [raw_type]
    elif isinstance(raw_type, list):
        items = [str(item) for item in raw_type if isinstance(item, str)]
    else:
        return []
    cleaned: list[str] = []
    for item in items:
        stripped = re.sub(r"^https?://schema\.org/", "", item.strip(), flags=re.IGNORECASE)
        if stripped:
            cleaned.append(stripped)
    return cleaned


def _iter_json_ld_nodes(raw_blocks: list[str]) -> tuple[list[tuple[dict[str, Any], str]], int]:
    nodes: list[tuple[dict[str, Any], str]] = []
    invalid_json_count = 0
    for raw in raw_blocks:
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError:
            invalid_json_count += 1
            continue
        top_items = parsed if isinstance(parsed, list) else [parsed]
        for entry in top_items:
            if not isinstance(entry, dict):
                invalid_json_count += 1
                continue
            outer_ctx = str(entry.get("@context", ""))
            graph = entry.get("@graph")
            if isinstance(graph, list):
                for node in graph:
                    if isinstance(node, dict):
                        nodes.append((node, str(node.get("@context", outer_ctx))))
            else:
                nodes.append((entry, outer_ctx))
    return nodes, invalid_json_count


def _field_present(node: dict[str, Any], key: str) -> bool:
    val = node.get(key)
    if val is None:
        return False
    if isinstance(val, str):
        return bool(val.strip())
    if isinstance(val, (list, dict)):
        return len(val) > 0
    return True


def validate_json_ld_blocks(raw_blocks: list[str]) -> dict[str, Any]:
    """Validate JSON-LD in two distinct layers: Schema.org conformance and Google Rich Results."""
    nodes, invalid_json_count = _iter_json_ld_nodes(raw_blocks)
    schema_org_errors: list[str] = []
    rich_results_errors: list[str] = []
    rich_results_warnings: list[str] = []
    types_detected: list[str] = []
    valid_blocks = 0

    if invalid_json_count:
        schema_org_errors.append(f"{invalid_json_count} JSON-LD block(s) failed JSON syntax parsing.")

    for idx, (node, ctx) in enumerate(nodes, start=1):
        node_types = _normalize_schema_types(node.get("@type"))
        has_schema_ctx = "schema.org" in ctx.lower()
        if not has_schema_ctx:
            schema_org_errors.append(f"Node #{idx}: missing or non-schema.org @context.")
        if not node_types:
            schema_org_errors.append(f"Node #{idx}: missing @type.")
        if has_schema_ctx and node_types:
            valid_blocks += 1

        for tname in node_types:
            if tname not in types_detected:
                types_detected.append(tname)
            rule = _RICH_RESULT_RULES.get(tname)
            if not rule:
                continue
            for req_group in rule["required"]:
                if not any(_field_present(node, opt) for opt in req_group):
                    label = " or ".join(req_group)
                    rich_results_errors.append(f"{tname}: missing required property '{label}'.")
            if tname == "FAQPage" and isinstance(node.get("mainEntity"), list):
                for q_idx, qa in enumerate(node["mainEntity"], start=1):
                    if not isinstance(qa, dict) or not _field_present(qa, "name") or not _field_present(qa, "acceptedAnswer"):
                        rich_results_errors.append(f"FAQPage item #{q_idx}: requires 'name' and 'acceptedAnswer'.")
            for rec in rule["recommended"]:
                if not _field_present(node, rec):
                    rich_results_warnings.append(f"{tname}: missing recommended property '{rec}'.")

    return {
        "block_count": len(raw_blocks),
        "node_count": len(nodes),
        "valid_blocks": valid_blocks,
        "invalid_json_count": invalid_json_count,
        "types_detected": types_detected,
        "schema_org_valid": len(schema_org_errors) == 0 and valid_blocks > 0,
        "schema_org_errors": schema_org_errors,
        "rich_results_eligible": len(rich_results_errors) == 0 and any(t in _RICH_RESULT_RULES for t in types_detected),
        "rich_results_errors": rich_results_errors,
        "rich_results_warnings": rich_results_warnings,
    }


def _evaluate_title(title: str | None) -> dict[str, Any]:
    if not title:
        return {"text": "", "chars": 0, "estimated_px": 0, "verdict": "missing", "desktop_truncation_risk": False, "mobile_truncation_risk": False}
    chars = len(title)
    px = estimate_pixel_width(title)
    if chars < 20:
        verdict = "too_short"
    elif px > 600 or chars > 65:
        verdict = "too_long"
    else:
        verdict = "ok"
    return {
        "text": title,
        "chars": chars,
        "estimated_px": px,
        "verdict": verdict,
        "desktop_truncation_risk": px > 600,
        "mobile_truncation_risk": px > 540,
    }


def _evaluate_description(desc: str | None) -> dict[str, Any]:
    if not desc:
        return {"text": "", "chars": 0, "estimated_px": 0, "verdict": "missing", "truncation_risk": False}
    chars = len(desc)
    px = estimate_pixel_width(desc)
    if chars < 50:
        verdict = "too_short"
    elif px > 960 or chars > 165:
        verdict = "too_long"
    else:
        verdict = "ok"
    return {
        "text": desc,
        "chars": chars,
        "estimated_px": px,
        "verdict": verdict,
        "truncation_risk": px > 960,
    }


def _evaluate_canonical(
    final_url: str,
    html_canonicals: list[str],
    http_canonicals: list[str],
    og_url: str | None,
    noindex: bool,
) -> dict[str, Any]:
    combined = list(dict.fromkeys([*html_canonicals, *http_canonicals]))
    conflicts: list[str] = []
    if len(combined) > 1:
        status = "multiple_conflict"
        conflicts.append(f"Conflicting canonical URLs declared: {', '.join(combined[:5])}")
    elif not combined:
        status = "missing"
    else:
        target = combined[0]
        norm_final = final_url.split("#", 1)[0].rstrip("/") or "/"
        norm_target = target.split("#", 1)[0].rstrip("/") or "/"
        if norm_target == norm_final:
            status = "self_referencing"
        elif _host_of(target) != _host_of(final_url):
            status = "cross_domain"
        else:
            status = "points_elsewhere"
        if og_url:
            norm_og = og_url.split("#", 1)[0].rstrip("/") or "/"
            if norm_og != norm_target:
                conflicts.append("canonical differs from og:url")
        if noindex:
            conflicts.append("page declares both canonical and noindex")

    return {
        "status": status,
        "resolved": combined[0] if combined else None,
        "html_canonicals": html_canonicals,
        "http_link_canonicals": http_canonicals,
        "conflicts": conflicts,
    }


def _parse_robots_directives(parser: _SeoPageParser, x_robots_tag: str) -> dict[str, Any]:
    tokens: list[str] = []
    for key in ("robots", "googlebot"):
        for val in parser.meta_by_name.get(key, ()):
            tokens.extend(part.strip().lower() for part in val.split(",") if part.strip())
    if x_robots_tag:
        tokens.extend(part.strip().lower() for part in x_robots_tag.split(",") if part.strip())
    noindex = any("noindex" in tok or "none" == tok for tok in tokens)
    nofollow = any("nofollow" in tok or "none" == tok for tok in tokens)
    return {
        "indexable": not noindex,
        "noindex": noindex,
        "nofollow": nofollow,
        "directives": sorted(set(tokens)),
    }


def analyze_page_html(fetch_result: dict[str, Any]) -> dict[str, Any]:
    """Extract full deterministic technical SEO & AEO attributes from one HTTP fetch."""
    final_url = fetch_result["final_url"]
    html = fetch_result["text"]
    parser = _SeoPageParser(final_url)
    parser.feed(html)
    parser.close()

    title_info = _evaluate_title(parser.titles[0] if parser.titles else None)
    desc_text = parser.meta_by_name["description"][0] if parser.meta_by_name.get("description") else None
    desc_info = _evaluate_description(desc_text)

    h1_texts = [text for lvl, text in parser.headings if lvl == 1]
    counts_by_level = {f"h{i}": sum(1 for lvl, _ in parser.headings if lvl == i) for i in range(1, 7)}
    skips: list[str] = []
    prev_lvl = 0
    question_headings = 0
    for lvl, text in parser.headings:
        if prev_lvl and lvl > prev_lvl + 1:
            skips.append(f"h{prev_lvl}->h{lvl}")
        prev_lvl = lvl
        if "?" in text or _QUESTION_HEADING_RE.match(text):
            question_headings += 1

    indexability = _parse_robots_directives(parser, fetch_result["headers"].get("x_robots_tag", ""))
    og_url = parser.meta_by_prop.get("og:url", [None])[0]
    http_canonicals = _extract_http_link_canonicals(fetch_result["headers"].get("link_header", ""), final_url)
    canonical = _evaluate_canonical(final_url, parser.html_canonicals, http_canonicals, og_url, indexability["noindex"])

    final_norm = final_url.split("#", 1)[0].rstrip("/")
    invalid_hreflangs = [h["lang"] for h in parser.hreflangs if not _HREFLANG_RE.match(h["lang"])]
    hreflang_info = {
        "count": len(parser.hreflangs),
        "entries": parser.hreflangs[:30],
        "has_self_reference": any(h["href"].split("#", 1)[0].rstrip("/") == final_norm for h in parser.hreflangs),
        "has_x_default": any(h["lang"] == "x-default" for h in parser.hreflangs),
        "invalid_codes": invalid_hreflangs,
    }

    og_tw = {
        "og_title": parser.meta_by_prop.get("og:title", [None])[0],
        "og_description": parser.meta_by_prop.get("og:description", [None])[0],
        "og_image": parser.meta_by_prop.get("og:image", [None])[0],
        "og_url": og_url,
        "twitter_card": parser.meta_by_name.get("twitter:card", [None])[0] or parser.meta_by_prop.get("twitter:card", [None])[0],
    }
    og_tw["missing_recommended"] = [k for k in ("og_title", "og_description", "og_image", "twitter_card") if not og_tw[k]]

    structured_data = validate_json_ld_blocks(parser.json_ld_raw)
    _md_title, markdown = html_to_markdown(html, final_url, full=True)
    raw_visible_chars = visible_text_length(markdown)
    word_count = len(re.findall(r"\b\w+\b", markdown))
    js_shell = looks_like_js_shell(html, markdown)

    has_author_signal = bool(
        parser.meta_by_name.get("author")
        or parser.meta_by_prop.get("article:author")
        or parser.has_author_link
        or any(
            "author" in node
            for node, _ in _iter_json_ld_nodes(parser.json_ld_raw)[0]
        )
    )
    has_date_signal = bool(
        parser.time_tag_count > 0
        or parser.meta_by_prop.get("article:published_time")
        or parser.meta_by_prop.get("article:modified_time")
        or parser.meta_by_name.get("date")
        or any(
            "datePublished" in node or "dateModified" in node
            for node, _ in _iter_json_ld_nodes(parser.json_ld_raw)[0]
        )
    )
    first_para = parser.substantive_paragraphs[0] if parser.substantive_paragraphs else ""
    has_answer_first_intro = bool(first_para and 40 <= len(first_para) <= 650 and len(first_para.split()) >= 8)

    return {
        "http": {
            "requested_url": fetch_result["requested_url"],
            "final_url": final_url,
            "status_code": fetch_result["status_code"],
            "redirect_count": fetch_result["redirect_count"],
            "redirect_chain": fetch_result["redirect_chain"],
            "response_time_ms": fetch_result["response_time_ms"],
            "decoded_bytes": fetch_result["decoded_bytes"],
            "truncated": fetch_result["truncated"],
            "content_type": fetch_result["headers"].get("content_type", ""),
            "server": fetch_result["headers"].get("server", ""),
            "cf_ray": fetch_result["headers"].get("cf_ray", ""),
        },
        "technical_seo": {
            "title": title_info,
            "meta_description": desc_info,
            "headings": {
                "h1_count": len(h1_texts),
                "h1_texts": h1_texts[:5],
                "counts_by_level": counts_by_level,
                "hierarchy_skips": skips,
                "question_heading_count": question_headings,
            },
            "canonical": canonical,
            "indexability": indexability,
            "hreflang": hreflang_info,
            "open_graph_and_twitter": og_tw,
            "images": {
                "total": parser.image_total,
                "missing_alt_count": parser.image_missing_alt_count,
                "sample_missing_alt": parser.sample_missing_alt,
            },
            "links": {
                "internal_count": parser.internal_links,
                "external_count": parser.external_links,
                "nofollow_count": parser.nofollow_links,
            },
            "structured_data": structured_data,
            "answer_and_trust": {
                "has_answer_first_intro": has_answer_first_intro,
                "list_count": parser.list_count,
                "table_count": parser.table_count,
                "has_author_signal": has_author_signal,
                "has_date_signal": has_date_signal,
                "word_count": word_count,
                "raw_visible_text_chars": raw_visible_chars,
                "looks_like_js_shell": js_shell,
            },
        },
    }


def parse_robots_txt(text: str) -> tuple[list[dict[str, Any]], list[str]]:
    """Parse robots.txt groups (User-agent, Allow, Disallow) and Sitemap URLs per RFC 9309."""
    groups: list[dict[str, Any]] = []
    sitemaps: list[str] = []
    current_agents: list[str] = []
    current_rules: list[tuple[str, str]] = []
    seen_rules = False

    def flush() -> None:
        nonlocal current_agents, current_rules, seen_rules
        if current_agents:
            groups.append({"agents": list(current_agents), "rules": list(current_rules)})
        current_agents = []
        current_rules = []
        seen_rules = False

    for raw_line in text.splitlines():
        line = raw_line.split("#", 1)[0].strip()
        if not line:
            if seen_rules:
                flush()
            continue
        if ":" not in line:
            continue
        field, value = line.split(":", 1)
        key = field.strip().lower()
        val = value.strip()
        if key == "sitemap":
            if val and val not in sitemaps:
                sitemaps.append(val)
        elif key == "user-agent":
            if seen_rules:
                flush()
            if val:
                current_agents.append(val.lower())
        elif key in ("allow", "disallow") and current_agents:
            seen_rules = True
            if key == "disallow" and val == "":
                continue
            current_rules.append((key, val))

    flush()
    return groups, sitemaps


def _robots_pattern_matches(pattern: str, path: str) -> bool:
    if not pattern:
        return False
    anchored_end = pattern.endswith("$")
    body = pattern[:-1] if anchored_end else pattern
    escaped = "".join(".*" if ch == "*" else re.escape(ch) for ch in body)
    regex = "^" + escaped + ("$" if anchored_end else "")
    return re.match(regex, path) is not None


def evaluate_robots_for_path(groups: list[dict[str, Any]], bot_name: str, path: str) -> dict[str, Any]:
    """Evaluate RFC 9309 longest-match rule for one bot user-agent against a URL path."""
    bot_lower = bot_name.lower()
    specific_groups = [g for g in groups if any(agent != "*" and agent == bot_lower for agent in g["agents"])]
    target_groups = specific_groups or [g for g in groups if "*" in g["agents"]]

    best_len = -1
    best_action = "allow"
    best_rule: str | None = None
    for grp in target_groups:
        for action, pattern in grp["rules"]:
            if _robots_pattern_matches(pattern, path):
                plen = len(pattern)
                if plen > best_len or (plen == best_len and action == "allow"):
                    best_len = plen
                    best_action = action
                    best_rule = f"{action.capitalize()}: {pattern}"

    return {
        "bot": bot_name,
        "allowed": best_action == "allow",
        "matched_rule": best_rule,
        "group_scope": "specific" if specific_groups else ("wildcard" if target_groups else "none"),
    }


def _probe_ai_bot(
    url: str,
    standard_status: int,
    *,
    timeout: float,
    allow_local: bool,
    opener: Any = None,
    resolver: Callable[..., list[Any]] | None = None,
) -> dict[str, Any]:
    try:
        res = http_fetch(
            url,
            user_agent=AI_BOT_USER_AGENT,
            accept=HTML_ACCEPT,
            timeout=timeout,
            max_bytes=256 * 1024,
            allow_local=allow_local,
            opener=opener,
            resolver=resolver,
        )
    except AuditCliError as exc:
        return {"status_code": None, "blocked": False, "waf_suspected": False, "mismatch_vs_standard_http": False, "error": exc.message}

    status = res["status_code"]
    lowered_body = res["text"][:8000].lower()
    cf_mitigated = res["headers"].get("cf_mitigated", "").lower() == "challenge"
    waf_body = any(marker in lowered_body for marker in _WAF_CHALLENGE_MARKERS)
    blocked = status in (403, 429, 503) or cf_mitigated or waf_body
    return {
        "user_agent": AI_BOT_USER_AGENT,
        "status_code": status,
        "blocked": blocked,
        "waf_suspected": cf_mitigated or waf_body or bool(res["headers"].get("cf_ray") and status in (403, 503)),
        "mismatch_vs_standard_http": blocked and 200 <= standard_status < 400,
    }


def audit_ai_crawler_governance(
    target_url: str,
    page_path: str,
    ai_bot_probe: dict[str, Any],
    *,
    timeout: float,
    allow_local: bool,
    opener: Any = None,
    resolver: Callable[..., list[Any]] | None = None,
) -> dict[str, Any]:
    """Fetch origin robots.txt, evaluate 3 AI bot tiers, and inspect /llms.txt + /llms-full.txt."""
    origin = _origin_of(target_url)
    robots_url = f"{origin}/robots.txt"
    robots_info: dict[str, Any] = {"url": robots_url, "status_code": None, "present": False, "sitemaps": [], "error": None}
    groups: list[dict[str, Any]] = []
    try:
        rb = http_fetch(
            robots_url,
            accept=TEXT_ACCEPT,
            timeout=timeout,
            max_bytes=MAX_SITE_FILE_BYTES,
            allow_local=allow_local,
            opener=opener,
            resolver=resolver,
        )
        robots_info["status_code"] = rb["status_code"]
        ctype = rb["headers"].get("content_type", "").lower()
        if rb["status_code"] == 200 and "html" not in ctype:
            robots_info["present"] = True
            groups, sitemaps = parse_robots_txt(rb["text"])
            robots_info["sitemaps"] = sitemaps
    except AuditCliError as exc:
        robots_info["error"] = exc.message

    tiers_result: dict[str, list[dict[str, Any]]] = {}
    blocked_search_bots: list[str] = []
    oai_robots_allowed = True
    for tier_name, bots in AI_BOT_TIERS.items():
        rows = []
        for bot in bots:
            ev = evaluate_robots_for_path(groups, bot, page_path) if robots_info["present"] else {
                "bot": bot,
                "allowed": True,
                "matched_rule": None,
                "group_scope": "none",
            }
            rows.append(ev)
            if tier_name == "search_retrieval" and not ev["allowed"]:
                blocked_search_bots.append(bot)
            if bot == "OAI-SearchBot":
                oai_robots_allowed = ev["allowed"]
        tiers_result[tier_name] = rows

    llms_url = f"{origin}/llms.txt"
    llms_info: dict[str, Any] = {"url": llms_url, "status_code": None, "present": False, "size_bytes": 0, "has_h1": False, "link_count": 0}
    try:
        lf = http_fetch(
            llms_url,
            accept=TEXT_ACCEPT,
            timeout=timeout,
            max_bytes=MAX_SITE_FILE_BYTES,
            allow_local=allow_local,
            opener=opener,
            resolver=resolver,
        )
        llms_info["status_code"] = lf["status_code"]
        ctype = lf["headers"].get("content_type", "").lower()
        if lf["status_code"] == 200 and "html" not in ctype and lf["text"].strip():
            llms_info["present"] = True
            llms_info["size_bytes"] = lf["decoded_bytes"]
            llms_info["has_h1"] = bool(re.search(r"^#\s+\S+", lf["text"], re.MULTILINE))
            llms_info["link_count"] = len(re.findall(r"\[[^\]]+\]\([^)]+\)", lf["text"]))
    except AuditCliError as exc:
        llms_info["error"] = exc.message

    llms_full_url = f"{origin}/llms-full.txt"
    llms_full_present = False
    try:
        lfull = http_fetch(
            llms_full_url,
            accept=TEXT_ACCEPT,
            timeout=min(timeout, 8.0),
            max_bytes=64 * 1024,
            allow_local=allow_local,
            opener=opener,
            resolver=resolver,
        )
        llms_full_present = lfull["status_code"] == 200 and "html" not in lfull["headers"].get("content_type", "").lower() and bool(lfull["text"].strip())
    except AuditCliError:
        pass

    return {
        "robots_txt": robots_info,
        "tiers": tiers_result,
        "blocked_search_bots": blocked_search_bots,
        "ai_bot_probe": ai_bot_probe,
        "waf_conflict_detected": bool(oai_robots_allowed and ai_bot_probe.get("mismatch_vs_standard_http")),
        "llms_txt": llms_info,
        "llms_full_txt_present": llms_full_present,
    }


def discover_node_playwright_runtime() -> NodePlaywrightRuntime:
    """Locate Node.js and shared global Playwright without installing dependencies."""
    cli = shutil.which("playwright")
    if not cli:
        raise AuditCliError("DEPENDENCY_MISSING", "Shared Playwright CLI was not found in PATH.")
    node = shutil.which("node")
    if not node:
        raise AuditCliError("DEPENDENCY_MISSING", "Node.js was not found in PATH.")

    resolver = (
        "const fs=require('node:fs');const {createRequire}=require('node:module');"
        "const cli=fs.realpathSync(process.argv[1]);"
        "const text=fs.readFileSync(cli,'utf8');"
        "const target=(text.match(/^# cmd-shim-target=(.+)$/m)||[])[1]||cli;"
        "const requireFromCli=createRequire(target);"
        "for(const candidate of ['playwright/package.json','@playwright/test/package.json'])"
        "{try{process.stdout.write(requireFromCli.resolve(candidate));process.exit(0)}catch(_error){}}"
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
        raise AuditCliError("DEPENDENCY_MISSING", f"Could not resolve shared Playwright package: {exc}") from None

    package_json = Path(completed.stdout.strip()) if completed.returncode == 0 and completed.stdout.strip() else None
    if package_json is None or not package_json.is_file():
        raise AuditCliError("DEPENDENCY_MISSING", "Playwright CLI exists, but its Node package could not be resolved.")
    return NodePlaywrightRuntime(Path(node).resolve(), Path(cli).resolve(), package_json.resolve())


def run_playwright_audit(url: str, *, timeout: float = DEFAULT_PAGE_TIMEOUT) -> dict[str, Any]:
    """Execute the strictly local Playwright DOM snapshot helper (zero cloud browsers)."""
    runtime = discover_node_playwright_runtime()
    helper = Path(__file__).with_name("shipglows_seo_audit_playwright.js").resolve()
    if not helper.is_file():
        raise AuditCliError("DEPENDENCY_MISSING", f"Playwright audit helper is missing: {helper}")

    # Guarantee local-only free execution regardless of external browse environment flags.
    clean_env = dict(os.environ)
    for var in ("KERNEL_API_KEY", "KERNEL_PROFILE_NAME", "KERNEL_PROFILE_SAVE_CHANGES", "AGENT_BROWSER_PROVIDER", "SHIPGLOWS_BROWSE_PROVIDER"):
        clean_env.pop(var, None)

    timeout_ms = int(min(max(timeout * 1000, 5000), 40_000))
    try:
        completed = subprocess.run(
            [str(runtime.node_path), str(helper), str(runtime.package_json)],
            input=json.dumps({"url": url, "timeoutMs": timeout_ms}),
            env=clean_env,
            check=False,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=min(45.0, timeout + 15.0),
        )
    except subprocess.TimeoutExpired:
        raise AuditCliError("OPERATION_TIMEOUT", "Local Playwright DOM audit timed out.") from None
    except OSError as exc:
        raise AuditCliError("DEPENDENCY_MISSING", f"Failed to start local Node Playwright helper: {exc}") from None

    try:
        payload = json.loads(completed.stdout.strip())
    except json.JSONDecodeError:
        raise AuditCliError("DEPENDENCY_MISSING", "Local Playwright helper produced invalid JSON.") from None
    if not isinstance(payload, dict) or completed.returncode != 0 or not payload.get("ok"):
        code = str(payload.get("code", "browser_error")) if isinstance(payload, dict) else "browser_error"
        msg = str(payload.get("message", "Local Playwright execution failed.")) if isinstance(payload, dict) else "Local Playwright execution failed."
        if code in ("playwright_package_unavailable", "playwright_browser_unavailable"):
            raise AuditCliError("DEPENDENCY_MISSING", f"{code}: {msg}")
        if code == "network_timeout":
            raise AuditCliError("OPERATION_TIMEOUT", msg)
        raise AuditCliError("NETWORK_ERROR", msg)
    return payload


def _build_ai_vs_human(
    raw_meta: dict[str, Any],
    raw_jsonld_types: list[str],
    final_url: str,
    *,
    browser_mode: str,
    timeout: float,
    browser_runner: Callable[[str, float], dict[str, Any]] | None = None,
) -> dict[str, Any]:
    raw_chars = raw_meta["raw_visible_text_chars"]
    js_shell = raw_meta["looks_like_js_shell"]
    base: dict[str, Any] = {
        "browser_mode": browser_mode,
        "raw_visible_text_chars": raw_chars,
        "looks_like_js_shell": js_shell,
        "browser_status": "skipped" if browser_mode == "off" else "unavailable",
        "browser_comparison_verified": False,
        "rendered_visible_text_chars": None,
        "raw_to_rendered_text_ratio": None,
        "js_hidden_text_chars": None,
        "js_only_jsonld_types": [],
        "hidden_from_ai_verdict": "unknown",
        "unavailable_reason": "disabled_by_flag" if browser_mode == "off" else None,
    }
    if browser_mode == "off":
        return base

    runner = browser_runner or (lambda target, t: run_playwright_audit(target, timeout=t))
    try:
        rendered = runner(final_url, timeout)
    except AuditCliError as exc:
        if browser_mode == "on":
            raise
        base["browser_status"] = "unavailable"
        base["unavailable_reason"] = exc.message
        return base

    rendered_chars = int(rendered.get("visibleTextLength") or 0)
    if rendered_chars <= 0:
        ratio = 1.0
    else:
        ratio = _finite_round(raw_chars / rendered_chars, 3)

    if rendered_chars > 0 and raw_chars == 0 and ratio == 0.0:
        verdict = "severe"
    elif ratio >= 0.85:
        verdict = "none"
    elif ratio >= 0.40:
        verdict = "partial"
    else:
        verdict = "severe"

    rendered_jsonld = validate_json_ld_blocks(list(rendered.get("jsonLdRaw") or []))
    raw_type_set = set(raw_jsonld_types)
    js_only_types = [t for t in rendered_jsonld["types_detected"] if t not in raw_type_set]

    base.update({
        "browser_status": "ok",
        "browser_comparison_verified": True,
        "unavailable_reason": None,
        "rendered_visible_text_chars": rendered_chars,
        "rendered_word_count": int(rendered.get("wordCount") or 0),
        "raw_to_rendered_text_ratio": ratio,
        "js_hidden_text_chars": max(0, rendered_chars - raw_chars),
        "rendered_jsonld_types": rendered_jsonld["types_detected"],
        "js_only_jsonld_types": js_only_types,
        "hidden_from_ai_verdict": verdict,
    })
    return base


def _issue(severity: str, category: str, code: str, message: str, *, url: str | None = None) -> dict[str, Any]:
    item: dict[str, Any] = {"severity": severity, "category": category, "code": code, "message": message}
    if url is not None:
        item["url"] = url
    return item


def _sort_issues(issues: list[dict[str, Any]]) -> list[dict[str, Any]]:
    order = {"critical": 0, "warning": 1, "info": 2}
    return sorted(issues, key=lambda item: (order.get(item["severity"], 9), item["category"], item["code"], item.get("url", "")))


def compute_page_score(
    http_info: dict[str, Any],
    tech: dict[str, Any],
    ai_vs_human: dict[str, Any],
    governance: dict[str, Any] | None,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Compute a deterministic 0..100 score normalized over verified categories."""
    issues: list[dict[str, Any]] = []
    categories: dict[str, dict[str, Any]] = {}
    earned_total = 0.0
    possible_total = 0.0

    # 1. ai_vs_human (weight 20; excluded from denominator when browser unavailable under D3)
    if ai_vs_human["browser_comparison_verified"]:
        verdict = ai_vs_human["hidden_from_ai_verdict"]
        pts = 20.0 if verdict == "none" else (10.0 if verdict == "partial" else 2.0)
        if ai_vs_human["js_only_jsonld_types"]:
            pts = max(0.0, pts - 5.0)
            issues.append(_issue("warning", "ai_vs_human", "js_only_jsonld", f"JSON-LD types injected only in JS: {', '.join(ai_vs_human['js_only_jsonld_types'])}."))
        if verdict == "severe":
            issues.append(_issue("critical", "ai_vs_human", "content_hidden_from_ai", f"Raw HTML contains only {ai_vs_human['raw_to_rendered_text_ratio']:.1%} of browser-rendered text."))
        elif verdict == "partial":
            issues.append(_issue("warning", "ai_vs_human", "partial_js_dependency", f"Raw HTML contains {ai_vs_human['raw_to_rendered_text_ratio']:.1%} of rendered text."))
        categories["ai_vs_human"] = {"verified": True, "score": int(round(pts)), "max": 20}
        earned_total += pts
        possible_total += 20.0
    else:
        if ai_vs_human["looks_like_js_shell"]:
            issues.append(_issue("warning", "ai_vs_human", "suspected_js_shell", "Static HTML appears to be a minimal JS app shell; local browser comparison was unavailable or skipped."))
        else:
            issues.append(_issue("info", "ai_vs_human", "browser_comparison_unverified", "Browser JS-vs-HTML comparison did not run; score normalized over verified checks."))
        categories["ai_vs_human"] = {"verified": False, "score": None, "max": 20}

    # 2. structured_data (weight 15)
    sd = tech["structured_data"]
    if sd["block_count"] == 0:
        sd_pts = 3.0
        issues.append(_issue("info", "structured_data", "no_json_ld", "No application/ld+json structured data found on page."))
    elif sd["invalid_json_count"] > 0 or not sd["schema_org_valid"]:
        sd_pts = 2.0
        issues.append(_issue("warning", "structured_data", "invalid_schema_org", "; ".join(sd["schema_org_errors"]) or "Invalid Schema.org JSON-LD."))
    elif sd["rich_results_errors"]:
        sd_pts = max(4.0, 12.0 - 3.0 * len(sd["rich_results_errors"]))
        issues.append(_issue("warning", "structured_data", "rich_results_errors", "; ".join(sd["rich_results_errors"])))
    else:
        sd_pts = max(12.0, 15.0 - 1.0 * len(sd["rich_results_warnings"]))
        if sd["rich_results_warnings"]:
            issues.append(_issue("info", "structured_data", "rich_results_warnings", "; ".join(sd["rich_results_warnings"])))
    categories["structured_data"] = {"verified": True, "score": int(round(sd_pts)), "max": 15}
    earned_total += sd_pts
    possible_total += 15.0

    # 3. answer_formatting (weight 15)
    ans = tech["answer_and_trust"]
    hd = tech["headings"]
    ans_pts = 0.0
    if ans["has_answer_first_intro"]:
        ans_pts += 6.0
    else:
        issues.append(_issue("info", "answer_formatting", "weak_answer_first_intro", "No concise answer-first introductory paragraph detected early in the body."))
    if hd["question_heading_count"] >= 1:
        ans_pts += 4.0
    if ans["list_count"] + ans["table_count"] >= 1:
        ans_pts += 5.0
    categories["answer_formatting"] = {"verified": True, "score": int(round(ans_pts)), "max": 15}
    earned_total += ans_pts
    possible_total += 15.0

    # 4. content_structure (weight 15)
    cs_pts = 0.0
    if hd["h1_count"] == 1:
        cs_pts += 6.0
    elif hd["h1_count"] == 0:
        issues.append(_issue("warning", "content_structure", "missing_h1", "Page is missing an H1 heading."))
    else:
        cs_pts += 3.0
        issues.append(_issue("warning", "content_structure", "multiple_h1", f"Page has {hd['h1_count']} H1 headings (expected 1)."))
    if not hd["hierarchy_skips"]:
        cs_pts += 4.0
    else:
        issues.append(_issue("info", "content_structure", "heading_hierarchy_skip", f"Heading level skips detected: {', '.join(hd['hierarchy_skips'][:5])}."))
    if ans["word_count"] >= 300:
        cs_pts += 5.0
    elif ans["word_count"] >= 100:
        cs_pts += 2.5
    else:
        issues.append(_issue("warning", "content_structure", "thin_static_content", f"Low static word count ({ans['word_count']} words)."))
    categories["content_structure"] = {"verified": True, "score": int(round(cs_pts)), "max": 15}
    earned_total += cs_pts
    possible_total += 15.0

    # 5. ai_crawler_access (weight 20; excluded if governance skipped)
    idx = tech["indexability"]
    if governance is not None:
        ca_pts = 0.0
        if idx["indexable"]:
            ca_pts += 6.0
        else:
            issues.append(_issue("warning", "ai_crawler_access", "noindex_declared", "Page declares noindex via meta robots or X-Robots-Tag."))
        probe = governance["ai_bot_probe"]
        if not probe.get("blocked"):
            ca_pts += 6.0
        else:
            sev = "critical" if governance.get("waf_conflict_detected") else "warning"
            issues.append(_issue(sev, "ai_crawler_access", "ai_bot_http_blocked", f"AI crawler probe ({probe.get('user_agent', 'OAI-SearchBot')}) blocked with HTTP {probe.get('status_code')}."))
        if not governance["blocked_search_bots"]:
            ca_pts += 5.0
        else:
            issues.append(_issue("warning", "ai_crawler_access", "search_bots_disallowed_in_robots", f"Search/retrieval AI bots disallowed in robots.txt: {', '.join(governance['blocked_search_bots'])}."))
        if governance["llms_txt"]["present"]:
            ca_pts += 3.0
        else:
            issues.append(_issue("info", "ai_crawler_access", "missing_llms_txt", "No valid /llms.txt found at origin."))
        categories["ai_crawler_access"] = {"verified": True, "score": int(round(ca_pts)), "max": 20}
        earned_total += ca_pts
        possible_total += 20.0
    else:
        categories["ai_crawler_access"] = {"verified": False, "score": None, "max": 20}

    # 6. technical_and_trust (weight 15)
    tt_pts = 0.0
    status = http_info["status_code"]
    if status == 200:
        tt_pts += 4.0
    elif status >= 400:
        issues.append(_issue("critical", "technical_and_trust", "http_error_status", f"Page returned HTTP {status}."))
    else:
        tt_pts += 2.0
    if tech["title"]["verdict"] == "ok":
        tt_pts += 3.0
    else:
        tt_pts += 1.0 if tech["title"]["text"] else 0.0
        issues.append(_issue("warning" if tech["title"]["verdict"] == "missing" else "info", "technical_and_trust", f"title_{tech['title']['verdict']}", f"Title tag verdict: {tech['title']['verdict']} ({tech['title']['chars']} chars, ~{tech['title']['estimated_px']} px)."))
    if tech["meta_description"]["verdict"] == "ok":
        tt_pts += 2.0
    else:
        tt_pts += 1.0 if tech["meta_description"]["text"] else 0.0
        issues.append(_issue("info", "technical_and_trust", f"description_{tech['meta_description']['verdict']}", f"Meta description verdict: {tech['meta_description']['verdict']}."))
    canon = tech["canonical"]
    if canon["status"] in ("self_referencing", "points_elsewhere", "cross_domain") and not canon["conflicts"]:
        tt_pts += 3.0
    elif canon["status"] == "multiple_conflict" or canon["conflicts"]:
        issues.append(_issue("warning", "technical_and_trust", "canonical_conflict", "; ".join(canon["conflicts"]) or "Multiple conflicting canonical tags."))
    else:
        issues.append(_issue("warning", "technical_and_trust", "missing_canonical", "Page declares no canonical tag in HTML head or HTTP Link header."))
    if ans["has_author_signal"] or ans["has_date_signal"]:
        tt_pts += 2.0
    if tech["images"]["missing_alt_count"] == 0:
        tt_pts += 1.0
    else:
        issues.append(_issue("info", "technical_and_trust", "images_missing_alt", f"{tech['images']['missing_alt_count']} image(s) missing alt text."))
    categories["technical_and_trust"] = {"verified": True, "score": int(round(tt_pts)), "max": 15}
    earned_total += tt_pts
    possible_total += 15.0

    overall = int(round((earned_total * 100.0) / possible_total)) if possible_total > 0 else 0
    overall = max(0, min(100, overall))
    grade = "excellent" if overall >= 80 else ("fair" if overall >= 40 else "poor")
    coverage_pct = int(round((possible_total * 100.0) / 100.0))

    return {
        "overall": overall,
        "grade": grade,
        "coverage_pct": coverage_pct,
        "browser_comparison_verified": bool(ai_vs_human["browser_comparison_verified"]),
        "categories": categories,
    }, _sort_issues(issues)


def audit_page(
    url: str,
    *,
    browser_mode: str = "auto",
    allow_local: bool = False,
    timeout: float = DEFAULT_PAGE_TIMEOUT,
    skip_site_files: bool = False,
    opener: Any = None,
    resolver: Callable[..., list[Any]] | None = None,
    browser_runner: Callable[[str, float], dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Run a deterministic read-only SEO & AEO audit on a single URL."""
    fetch_res = http_fetch(
        url,
        user_agent=STANDARD_USER_AGENT,
        accept=HTML_ACCEPT,
        timeout=timeout,
        max_bytes=MAX_HTML_BYTES,
        allow_local=allow_local,
        opener=opener,
        resolver=resolver,
    )
    parsed = analyze_page_html(fetch_res)
    ai_vs_human = _build_ai_vs_human(
        parsed["technical_seo"]["answer_and_trust"],
        parsed["technical_seo"]["structured_data"]["types_detected"],
        parsed["http"]["final_url"],
        browser_mode=browser_mode,
        timeout=timeout,
        browser_runner=browser_runner,
    )

    governance: dict[str, Any] | None = None
    if not skip_site_files:
        probe = _probe_ai_bot(
            parsed["http"]["final_url"],
            parsed["http"]["status_code"],
            timeout=min(timeout, 10.0),
            allow_local=allow_local,
            opener=opener,
            resolver=resolver,
        )
        governance = audit_ai_crawler_governance(
            parsed["http"]["final_url"],
            urlsplit(parsed["http"]["final_url"]).path or "/",
            probe,
            timeout=min(timeout, 10.0),
            allow_local=allow_local,
            opener=opener,
            resolver=resolver,
        )

    score, issues = compute_page_score(parsed["http"], parsed["technical_seo"], ai_vs_human, governance)
    return {
        "mode": "page",
        "url": parsed["http"]["requested_url"],
        "final_url": parsed["http"]["final_url"],
        "http": parsed["http"],
        "ai_vs_human": ai_vs_human,
        "ai_crawler_governance": governance,
        "technical_seo": parsed["technical_seo"],
        "score": score,
        "issues": issues,
    }


def _strip_ns(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].lower() if "}" in tag else tag.lower()


def _discover_sitemap_candidates(
    target_url: str,
    robots_sitemaps: list[str],
    *,
    allow_local: bool,
    timeout: float,
    opener: Any = None,
    resolver: Callable[..., list[Any]] | None = None,
) -> list[str]:
    lower = urlsplit(target_url).path.lower()
    if lower.endswith((".xml", ".xml.gz")):
        return [target_url]
    origin = _origin_of(target_url)
    candidates = list(dict.fromkeys([*robots_sitemaps, f"{origin}/sitemap.xml", f"{origin}/sitemap_index.xml"]))
    # Prefer robots-declared sitemaps first; fallback probes check existence only if needed.
    valid_candidates: list[str] = []
    for cand in candidates:
        try:
            validate_target_url(cand, allow_local=allow_local, resolver=resolver, check_dns=(resolver is not None or opener is None))
            valid_candidates.append(cand)
        except AuditCliError:
            continue
    return valid_candidates


def _parse_single_sitemap(xml_text: str) -> tuple[str, list[dict[str, str]], bool, str | None]:
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as exc:
        return "invalid", [], False, f"XML parse error: {exc}"
    root_tag = _strip_ns(root.tag)
    entries: list[dict[str, str]] = []
    if root_tag == "sitemapindex":
        for child in root:
            if _strip_ns(child.tag) != "sitemap":
                continue
            loc = ""
            lastmod = ""
            for sub in child:
                name = _strip_ns(sub.tag)
                if name == "loc" and sub.text:
                    loc = sub.text.strip()
                elif name == "lastmod" and sub.text:
                    lastmod = sub.text.strip()
            if loc:
                entries.append({"loc": loc, "lastmod": lastmod})
        return "sitemapindex", entries, True, None
    if root_tag == "urlset":
        for child in root:
            if _strip_ns(child.tag) != "url":
                continue
            loc = ""
            lastmod = ""
            for sub in child:
                name = _strip_ns(sub.tag)
                if name == "loc" and sub.text:
                    loc = sub.text.strip()
                elif name == "lastmod" and sub.text:
                    lastmod = sub.text.strip()
            if loc:
                entries.append({"loc": loc, "lastmod": lastmod})
        return "urlset", entries, True, None
    return "invalid", [], False, f"Unexpected sitemap root element <{root_tag}>."


def _collect_sitemap_urls(
    target_url: str,
    robots_sitemaps: list[str],
    *,
    allow_local: bool,
    timeout: float,
    opener: Any = None,
    resolver: Callable[..., list[Any]] | None = None,
) -> tuple[dict[str, Any], list[str]]:
    candidates = _discover_sitemap_candidates(
        target_url,
        robots_sitemaps,
        allow_local=allow_local,
        timeout=timeout,
        opener=opener,
        resolver=resolver,
    )
    queue: list[str] = []
    discovered_root: str | None = None
    first_res: dict[str, Any] | None = None

    for cand in candidates:
        try:
            res = http_fetch(
                cand,
                accept=XML_ACCEPT,
                timeout=timeout,
                max_bytes=MAX_SITEMAP_BYTES,
                allow_local=allow_local,
                opener=opener,
                resolver=resolver,
            )
        except AuditCliError:
            continue
        if res["status_code"] == 200 and "<" in res["text"]:
            kind, entries, xml_valid, err = _parse_single_sitemap(res["text"])
            if xml_valid or cand.lower().endswith((".xml", ".xml.gz")):
                discovered_root = cand
                first_res = res
                break

    if discovered_root is None or first_res is None:
        return {
            "found": False,
            "root_sitemap_url": None,
            "xml_valid": False,
            "sitemaps_checked": 0,
            "total_urls_discovered": 0,
            "lastmod_valid_count": 0,
            "lastmod_invalid_count": 0,
            "exceeds_url_limit": False,
            "exceeds_size_limit": False,
            "errors": ["No reachable XML sitemap found via robots.txt or default /sitemap.xml paths."],
        }, []

    checked = 0
    seen_sitemaps: set[str] = set()
    urls: list[str] = []
    seen_urls: set[str] = set()
    xml_valid_all = True
    lastmod_valid = 0
    lastmod_invalid = 0
    exceeds_size = False
    errors: list[str] = []

    def process_res(surl: str, res_obj: dict[str, Any]) -> list[str]:
        nonlocal checked, xml_valid_all, lastmod_valid, lastmod_invalid, exceeds_size
        checked += 1
        if res_obj["decoded_bytes"] > MAX_SITEMAP_GOOGLE_BYTES or res_obj["truncated"]:
            exceeds_size = True
        kind, entries, is_valid, parse_err = _parse_single_sitemap(res_obj["text"])
        if not is_valid:
            xml_valid_all = False
            errors.append(f"{surl}: {parse_err}")
            return []
        children: list[str] = []
        for entry in entries:
            lm = entry.get("lastmod", "")
            if lm:
                if _ISO_8601_RE.match(lm):
                    lastmod_valid += 1
                else:
                    lastmod_invalid += 1
            loc = entry["loc"]
            if kind == "sitemapindex":
                children.append(loc)
            elif loc not in seen_urls:
                seen_urls.add(loc)
                urls.append(loc)
        return children

    seen_sitemaps.add(discovered_root)
    queue.extend(process_res(discovered_root, first_res))

    while queue and checked < (1 + MAX_SITEMAP_CHILDREN):
        child_url = queue.pop(0)
        if child_url in seen_sitemaps:
            continue
        seen_sitemaps.add(child_url)
        try:
            child_res = http_fetch(
                child_url,
                accept=XML_ACCEPT,
                timeout=timeout,
                max_bytes=MAX_SITEMAP_BYTES,
                allow_local=allow_local,
                opener=opener,
                resolver=resolver,
            )
            if child_res["status_code"] != 200:
                xml_valid_all = False
                errors.append(f"{child_url}: HTTP {child_res['status_code']}")
                continue
            queue.extend(process_res(child_url, child_res))
        except AuditCliError as exc:
            xml_valid_all = False
            errors.append(f"{child_url}: {exc.message}")

    return {
        "found": True,
        "root_sitemap_url": discovered_root,
        "xml_valid": xml_valid_all,
        "sitemaps_checked": checked,
        "total_urls_discovered": len(urls),
        "lastmod_valid_count": lastmod_valid,
        "lastmod_invalid_count": lastmod_invalid,
        "exceeds_url_limit": len(urls) > MAX_SITEMAP_TOTAL_URLS_LIMIT,
        "exceeds_size_limit": exceeds_size,
        "errors": errors[:20],
    }, urls


def _audit_sitemap_entry(
    url: str,
    *,
    timeout: float,
    allow_local: bool,
    opener: Any = None,
    resolver: Callable[..., list[Any]] | None = None,
) -> dict[str, Any]:
    try:
        res = http_fetch(
            url,
            user_agent=STANDARD_USER_AGENT,
            accept=HTML_ACCEPT,
            timeout=timeout,
            max_bytes=MAX_HTML_BYTES,
            allow_local=allow_local,
            opener=opener,
            resolver=resolver,
        )
    except AuditCliError as exc:
        return {
            "url": url,
            "final_url": url,
            "status_code": None,
            "fetch_error": exc.message,
            "redirect_in_sitemap": False,
            "broken_url": True,
            "noindex_in_sitemap": False,
            "canonical_status": "unknown",
            "title": "",
            "meta_description": "",
            "h1_count": 0,
            "json_ld_valid_count": 0,
            "json_ld_invalid_count": 0,
            "response_time_ms": 0,
        }

    parsed = analyze_page_html(res)
    tech = parsed["technical_seo"]
    sd = tech["structured_data"]
    status = parsed["http"]["status_code"]
    return {
        "url": url,
        "final_url": parsed["http"]["final_url"],
        "status_code": status,
        "fetch_error": None,
        "redirect_in_sitemap": parsed["http"]["redirect_count"] > 0,
        "broken_url": status >= 400,
        "noindex_in_sitemap": tech["indexability"]["noindex"],
        "canonical_status": tech["canonical"]["status"],
        "title": tech["title"]["text"],
        "meta_description": tech["meta_description"]["text"],
        "h1_count": tech["headings"]["h1_count"],
        "json_ld_valid_count": sd["valid_blocks"],
        "json_ld_invalid_count": len(sd["schema_org_errors"]) + len(sd["rich_results_errors"]),
        "response_time_ms": parsed["http"]["response_time_ms"],
    }


def audit_site(
    url: str,
    *,
    max_urls: int = DEFAULT_SITE_MAX_URLS,
    browser_mode: str = "off",
    allow_local: bool = False,
    timeout: float = DEFAULT_SITE_TIMEOUT,
    max_seconds: float = DEFAULT_SITE_MAX_SECONDS,
    concurrency: int = DEFAULT_CONCURRENCY,
    opener: Any = None,
    resolver: Callable[..., list[Any]] | None = None,
    browser_runner: Callable[[str, float], dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Run a bounded sitemap discovery + multi-URL technical SEO/AEO site audit."""
    if not 1 <= max_urls <= MAX_SITE_URLS_CAP:
        raise AuditCliError("INVALID_PARAM", f"--max-urls must be between 1 and {MAX_SITE_URLS_CAP}.", exit_code=2)
    if not 1 <= concurrency <= MAX_CONCURRENCY:
        raise AuditCliError("INVALID_PARAM", f"--concurrency must be between 1 and {MAX_CONCURRENCY}.", exit_code=2)
    if not math.isfinite(max_seconds) or not 1.0 <= max_seconds <= MAX_SITE_SECONDS_CAP:
        raise AuditCliError("INVALID_PARAM", f"--max-seconds must be between 1 and {MAX_SITE_SECONDS_CAP:g}.", exit_code=2)

    started = time.monotonic()
    deadline = started + max_seconds
    validated_input = validate_target_url(
        url,
        allow_local=allow_local,
        resolver=resolver,
        check_dns=(resolver is not None or opener is None),
    )
    origin_url = f"{_origin_of(validated_input)}/"

    # Homepage gets full D2 treatment (default browser='off'; applied only to homepage if 'auto'/'on').
    homepage_target = origin_url if urlsplit(validated_input).path.lower().endswith((".xml", ".xml.gz")) else validated_input
    homepage_audit = audit_page(
        homepage_target,
        browser_mode=browser_mode,
        allow_local=allow_local,
        timeout=timeout,
        skip_site_files=False,
        opener=opener,
        resolver=resolver,
        browser_runner=browser_runner,
    )

    gov = homepage_audit["ai_crawler_governance"] or {}
    robots_sitemaps = list((gov.get("robots_txt") or {}).get("sitemaps") or ())
    sitemap_validation, discovered_urls = _collect_sitemap_urls(
        validated_input,
        robots_sitemaps,
        allow_local=allow_local,
        timeout=timeout,
        opener=opener,
        resolver=resolver,
    )

    sweep_targets = discovered_urls[:max_urls] if discovered_urls else [homepage_audit["final_url"]]
    pages: list[dict[str, Any]] = []
    budget_reached = False

    if sweep_targets:
        workers = min(concurrency, len(sweep_targets))
        pool = ThreadPoolExecutor(max_workers=workers)
        pending_futures: dict[Any, str] = {}
        try:
            for target in sweep_targets:
                remaining_submit = deadline - time.monotonic()
                if remaining_submit <= 0:
                    budget_reached = True
                    break
                fut = pool.submit(
                    _audit_sitemap_entry,
                    target,
                    timeout=min(timeout, max(1.0, remaining_submit)),
                    allow_local=allow_local,
                    opener=opener,
                    resolver=resolver,
                )
                pending_futures[fut] = target

            pending_set = set(pending_futures.keys())
            while pending_set:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    budget_reached = True
                    for pending_fut in pending_set:
                        pending_fut.cancel()
                    break
                done, pending_set = wait(pending_set, timeout=remaining, return_when=FIRST_COMPLETED)
                if not done and pending_set:
                    budget_reached = True
                    for pending_fut in pending_set:
                        pending_fut.cancel()
                    break
                for done_fut in done:
                    pages.append(done_fut.result())
        finally:
            pool.shutdown(wait=not budget_reached, cancel_futures=True)

    # Restore deterministic sitemap ordering for pages.
    rank = {u: idx for idx, u in enumerate(sweep_targets)}
    pages.sort(key=lambda row: rank.get(row["url"], 9999))

    title_map: dict[str, list[str]] = defaultdict(list)
    desc_map: dict[str, list[str]] = defaultdict(list)
    for row in pages:
        if row["status_code"] == 200 and not row["redirect_in_sitemap"]:
            if row["title"]:
                title_map[row["title"].strip()].append(row["url"])
            if row["meta_description"]:
                desc_map[row["meta_description"].strip()].append(row["url"])

    duplicate_titles = [{"title": t, "urls": u} for t, u in sorted(title_map.items()) if len(u) >= 2]
    duplicate_descriptions = [{"description": d, "urls": u} for d, u in sorted(desc_map.items()) if len(u) >= 2]

    counts = {
        "audited_pages": len(pages),
        "healthy_200": sum(1 for r in pages if r["status_code"] == 200),
        "redirects": sum(1 for r in pages if r["redirect_in_sitemap"]),
        "broken_4xx_5xx": sum(1 for r in pages if r["status_code"] is not None and r["status_code"] >= 400),
        "fetch_errors": sum(1 for r in pages if r["fetch_error"] is not None),
        "noindex_pages": sum(1 for r in pages if r["noindex_in_sitemap"]),
        "missing_h1": sum(1 for r in pages if r["status_code"] == 200 and r["h1_count"] == 0),
        "duplicate_h1": sum(1 for r in pages if r["status_code"] == 200 and r["h1_count"] > 1),
        "missing_canonical": sum(1 for r in pages if r["status_code"] == 200 and r["canonical_status"] == "missing"),
        "missing_title": sum(1 for r in pages if r["status_code"] == 200 and not r["title"]),
        "missing_description": sum(1 for r in pages if r["status_code"] == 200 and not r["meta_description"]),
        "jsonld_error_pages": sum(1 for r in pages if r["json_ld_invalid_count"] > 0),
        "duplicate_title_groups": len(duplicate_titles),
        "duplicate_description_groups": len(duplicate_descriptions),
    }

    site_issues: list[dict[str, Any]] = list(homepage_audit["issues"])
    if not sitemap_validation["found"]:
        site_issues.append(_issue("warning", "sitemap", "sitemap_not_found", "No XML sitemap was discovered."))
    elif not sitemap_validation["xml_valid"]:
        site_issues.append(_issue("critical", "sitemap", "invalid_sitemap_xml", "; ".join(sitemap_validation["errors"])))
    if sitemap_validation["lastmod_invalid_count"] > 0:
        site_issues.append(_issue("warning", "sitemap", "invalid_lastmod_format", f"{sitemap_validation['lastmod_invalid_count']} sitemap <lastmod> entries are not ISO 8601."))
    for row in pages:
        if row["broken_url"]:
            site_issues.append(_issue("critical", "sitemap_urls", "broken_url_in_sitemap", f"HTTP {row['status_code'] or 'error'} returned for sitemap URL.", url=row["url"]))
        if row["redirect_in_sitemap"]:
            site_issues.append(_issue("warning", "sitemap_urls", "redirect_in_sitemap", f"Sitemap URL redirected to {row['final_url']}.", url=row["url"]))
        if row["noindex_in_sitemap"]:
            site_issues.append(_issue("critical", "sitemap_urls", "noindex_in_sitemap", "Sitemap URL declares noindex.", url=row["url"]))
    if duplicate_titles:
        site_issues.append(_issue("warning", "on_page", "duplicate_titles", f"{len(duplicate_titles)} duplicate <title> group(s) detected across audited pages."))
    if duplicate_descriptions:
        site_issues.append(_issue("info", "on_page", "duplicate_descriptions", f"{len(duplicate_descriptions)} duplicate meta description group(s) detected."))

    # Deterministic site score: 45% homepage technical/AEO score + 55% sitemap/crawl hygiene.
    hp_score = float(homepage_audit["score"]["overall"])
    audited = max(len(pages), 1)
    hygiene = 55.0
    if not sitemap_validation["found"]:
        hygiene -= 15.0
    elif not sitemap_validation["xml_valid"]:
        hygiene -= 12.0
    hygiene -= min(20.0, 20.0 * (counts["broken_4xx_5xx"] + counts["fetch_errors"]) / audited)
    hygiene -= min(10.0, 10.0 * counts["noindex_pages"] / audited)
    hygiene -= min(8.0, 8.0 * counts["redirects"] / audited)
    hygiene -= min(7.0, 2.0 * (len(duplicate_titles) + counts["missing_canonical"]))
    site_overall = max(0, min(100, int(round(0.45 * hp_score + max(0.0, hygiene)))))
    site_grade = "excellent" if site_overall >= 80 else ("fair" if site_overall >= 40 else "poor")

    return {
        "mode": "site",
        "url": validated_input,
        "max_urls": max_urls,
        "budget_reached": budget_reached,
        "elapsed_ms": int(round((time.monotonic() - started) * 1000)),
        "sitemap_validation": sitemap_validation,
        "ai_crawler_governance": gov,
        "homepage_summary": {
            "url": homepage_audit["final_url"],
            "status_code": homepage_audit["http"]["status_code"],
            "score": homepage_audit["score"],
            "ai_vs_human": homepage_audit["ai_vs_human"],
            "structured_data": homepage_audit["technical_seo"]["structured_data"],
        },
        "counts": counts,
        "duplicate_titles": duplicate_titles[:20],
        "duplicate_descriptions": duplicate_descriptions[:20],
        "pages": pages,
        "score": {
            "overall": site_overall,
            "grade": site_grade,
            "homepage_score": homepage_audit["score"]["overall"],
            "browser_comparison_verified": homepage_audit["score"]["browser_comparison_verified"],
        },
        "issues": _sort_issues(site_issues),
    }


def run_playwright_perf(
    url: str,
    *,
    device: str = "mobile",
    runs: int = DEFAULT_PERF_RUNS,
    throttle: bool = True,
    timeout: float = DEFAULT_PERF_TIMEOUT,
) -> dict[str, Any]:
    """Execute real CWV and network-byte measurement in strictly local Playwright Chromium."""
    runtime = discover_node_playwright_runtime()
    helper = Path(__file__).with_name("shipglows_seo_audit_playwright.js").resolve()
    if not helper.is_file():
        raise AuditCliError("DEPENDENCY_MISSING", f"Playwright audit helper is missing: {helper}")

    clean_env = dict(os.environ)
    for var in ("KERNEL_API_KEY", "KERNEL_PROFILE_NAME", "KERNEL_PROFILE_SAVE_CHANGES", "AGENT_BROWSER_PROVIDER", "SHIPGLOWS_BROWSE_PROVIDER"):
        clean_env.pop(var, None)

    timeout_ms = int(min(max(timeout * 1000, 5000), 45_000))
    total_budget_sec = min(150.0, max(45.0, float(runs) * (timeout + 8.0)))
    try:
        completed = subprocess.run(
            [str(runtime.node_path), str(helper), str(runtime.package_json)],
            input=json.dumps({
                "mode": "perf",
                "url": url,
                "device": device,
                "runs": runs,
                "throttle": throttle,
                "timeoutMs": timeout_ms,
            }),
            env=clean_env,
            check=False,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=total_budget_sec,
        )
    except subprocess.TimeoutExpired:
        raise AuditCliError("OPERATION_TIMEOUT", "Local Playwright performance measurement timed out.") from None
    except OSError as exc:
        raise AuditCliError("DEPENDENCY_MISSING", f"Failed to start local Node Playwright helper: {exc}") from None

    try:
        payload = json.loads(completed.stdout.strip())
    except json.JSONDecodeError:
        raise AuditCliError("DEPENDENCY_MISSING", "Local Playwright helper produced invalid JSON.") from None
    if not isinstance(payload, dict) or completed.returncode != 0 or not payload.get("ok"):
        code = str(payload.get("code", "browser_error")) if isinstance(payload, dict) else "browser_error"
        msg = str(payload.get("message", "Local Playwright execution failed.")) if isinstance(payload, dict) else "Local Playwright execution failed."
        if code in ("playwright_package_unavailable", "playwright_browser_unavailable"):
            raise AuditCliError("DEPENDENCY_MISSING", f"{code}: {msg}")
        if code == "network_timeout":
            raise AuditCliError("OPERATION_TIMEOUT", msg)
        raise AuditCliError("NETWORK_ERROR", msg)
    return payload


def _median_number(values: list[float | int | None], *, digits: int = 0) -> float | int | None:
    clean = [float(v) for v in values if v is not None and math.isfinite(float(v))]
    if not clean:
        return None
    med = float(statistics.median(clean))
    if digits == 0:
        return int(round(med))
    return _finite_round(med, digits)


def _cwv_rating(metric: str, value: float | int | None) -> str:
    if value is None:
        return "unknown"
    v = float(value)
    if metric == "lcp":
        return "good" if v <= 2500 else ("needs_improvement" if v <= 4000 else "poor")
    if metric == "cls":
        return "good" if v <= 0.1 else ("needs_improvement" if v <= 0.25 else "poor")
    if metric == "tbt":
        return "good" if v <= 200 else ("needs_improvement" if v <= 600 else "poor")
    if metric == "ttfb":
        return "good" if v <= 800 else ("needs_improvement" if v <= 1800 else "poor")
    return "unknown"


def _linear_metric_score(value: float, good_upper: float, zero_upper: float, max_pts: float) -> float:
    if value <= good_upper:
        return max_pts
    if value >= zero_upper:
        return 0.0
    ratio = 1.0 - ((value - good_upper) / (zero_upper - good_upper))
    return max(0.0, min(max_pts, max_pts * ratio))


def audit_perf(
    url: str,
    *,
    device: str = "mobile",
    runs: int = DEFAULT_PERF_RUNS,
    throttle: bool = True,
    allow_local: bool = False,
    timeout: float = DEFAULT_PERF_TIMEOUT,
    resolver: Callable[..., list[Any]] | None = None,
    perf_runner: Callable[..., dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Run local Playwright mobile/desktop performance audit over N isolated runs using medians."""
    if device not in ("mobile", "desktop"):
        raise AuditCliError("INVALID_PARAM", "--device must be 'mobile' or 'desktop'.", exit_code=2)
    if not 1 <= runs <= MAX_PERF_RUNS:
        raise AuditCliError("INVALID_PARAM", f"--runs must be between 1 and {MAX_PERF_RUNS}.", exit_code=2)
    timeout = _resolve_bound_float(timeout, MAX_PAGE_TIMEOUT, "--timeout")

    validated_url = validate_target_url(url, allow_local=allow_local, resolver=resolver)
    runner = perf_runner or run_playwright_perf
    raw_payload = runner(validated_url, device=device, runs=runs, throttle=throttle, timeout=timeout)
    raw_runs = [r for r in (raw_payload.get("runs") or []) if isinstance(r, dict)]
    if not raw_runs:
        raise AuditCliError("NETWORK_ERROR", "Performance pass returned zero measurement runs.")

    med_ttfb = _median_number([r.get("ttfbMs") for r in raw_runs], digits=0)
    med_fcp = _median_number([r.get("fcpMs") for r in raw_runs], digits=0)
    med_lcp = _median_number([r.get("lcpMs") for r in raw_runs], digits=0)
    med_cls = _median_number([r.get("cls") for r in raw_runs], digits=4)
    med_tbt = _median_number([r.get("tbtMs") for r in raw_runs], digits=0)
    med_dcl = _median_number([r.get("domContentLoadedMs") for r in raw_runs], digits=0)
    med_load = _median_number([r.get("loadMs") for r in raw_runs], digits=0)

    med_total_bytes = _median_number([r.get("totalBytes", 0) for r in raw_runs], digits=0) or 0
    med_doc_bytes = _median_number([r.get("documentBytes", 0) for r in raw_runs], digits=0) or 0
    med_js_bytes = _median_number([r.get("jsBytes", 0) for r in raw_runs], digits=0) or 0
    med_css_bytes = _median_number([r.get("cssBytes", 0) for r in raw_runs], digits=0) or 0
    med_img_bytes = _median_number([r.get("imageBytes", 0) for r in raw_runs], digits=0) or 0
    med_font_bytes = _median_number([r.get("fontBytes", 0) for r in raw_runs], digits=0) or 0
    med_reqs = _median_number([r.get("requestCount", 0) for r in raw_runs], digits=0) or 0
    med_tp_reqs = _median_number([r.get("thirdPartyRequestCount", 0) for r in raw_runs], digits=0) or 0

    third_party_hosts = sorted({
        str(h)
        for r in raw_runs
        for h in (r.get("thirdPartyHosts") or [])
        if isinstance(h, str) and h
    })

    failed_seen: set[tuple[str, Any]] = set()
    failed_subresources: list[dict[str, Any]] = []
    for r in raw_runs:
        for item in r.get("failedSubresources") or []:
            if not isinstance(item, dict):
                continue
            key = (str(item.get("url") or ""), item.get("status"))
            if key in failed_seen:
                continue
            failed_seen.add(key)
            failed_subresources.append(item)
            if len(failed_subresources) >= 20:
                break

    rep_run = raw_runs[len(raw_runs) // 2]
    if med_lcp is not None:
        with_lcp = [r for r in raw_runs if isinstance(r.get("lcpMs"), (int, float))]
        if with_lcp:
            with_lcp.sort(key=lambda r: float(r["lcpMs"]))
            rep_run = with_lcp[len(with_lcp) // 2]

    issues: list[dict[str, Any]] = []
    if med_lcp is not None:
        if med_lcp > 4000:
            issues.append(_issue("critical", "cwv", "lcp_poor", f"Median LCP is {med_lcp} ms (> 4000 ms mobile threshold)."))
        elif med_lcp > 2500:
            issues.append(_issue("warning", "cwv", "lcp_needs_improvement", f"Median LCP is {med_lcp} ms (> 2500 ms target)."))
    if med_cls is not None:
        if med_cls > 0.25:
            issues.append(_issue("critical", "cwv", "cls_poor", f"Median CLS is {med_cls:.3f} (> 0.25 threshold)."))
        elif med_cls > 0.1:
            issues.append(_issue("warning", "cwv", "cls_needs_improvement", f"Median CLS is {med_cls:.3f} (> 0.10 target)."))
    if med_tbt is not None:
        if med_tbt > 600:
            issues.append(_issue("critical", "cwv", "tbt_poor", f"Median TBT is {med_tbt} ms (> 600 ms threshold)."))
        elif med_tbt > 200:
            issues.append(_issue("warning", "cwv", "tbt_needs_improvement", f"Median TBT is {med_tbt} ms (> 200 ms target)."))
    if med_ttfb is not None:
        if med_ttfb > 1800:
            issues.append(_issue("critical", "cwv", "ttfb_poor", f"Median TTFB is {med_ttfb} ms (> 1800 ms threshold)."))
        elif med_ttfb > 800:
            issues.append(_issue("warning", "cwv", "ttfb_needs_improvement", f"Median TTFB is {med_ttfb} ms (> 800 ms target)."))

    if med_js_bytes > PERF_JS_CRITICAL_BYTES:
        issues.append(_issue("critical", "payload", "js_budget_exceeded", f"Median JS transfer is {round(med_js_bytes / 1024)} KB (> 500 KB critical ceiling)."))
    elif med_js_bytes > PERF_JS_WARN_BYTES:
        issues.append(_issue("warning", "payload", "js_budget_exceeded", f"Median JS transfer is {round(med_js_bytes / 1024)} KB (> 250 KB target)."))
    if med_css_bytes > PERF_CSS_WARN_BYTES:
        issues.append(_issue("warning", "payload", "css_budget_exceeded", f"Median CSS transfer is {round(med_css_bytes / 1024)} KB (> 80 KB target)."))
    if med_img_bytes > PERF_IMAGE_WARN_BYTES:
        issues.append(_issue("warning", "payload", "image_budget_exceeded", f"Median image transfer is {round(med_img_bytes / 1024)} KB (> 500 KB target)."))
    if failed_subresources:
        issues.append(_issue("warning", "network", "failed_subresources", f"{len(failed_subresources)} failed or >=400 subresource request(s) detected."))
    if len(third_party_hosts) > 3:
        issues.append(_issue("info", "network", "third_party_hosts_present", f"{len(third_party_hosts)} third-party host(s) loaded: {', '.join(third_party_hosts[:6])}."))

    earned = 0.0
    possible = 0.0
    if med_lcp is not None:
        earned += _linear_metric_score(float(med_lcp), 2500.0, 6000.0, 35.0)
        possible += 35.0
    if med_tbt is not None:
        earned += _linear_metric_score(float(med_tbt), 200.0, 1000.0, 25.0)
        possible += 25.0
    if med_cls is not None:
        earned += _linear_metric_score(float(med_cls), 0.1, 0.35, 15.0)
        possible += 15.0
    if med_ttfb is not None:
        earned += _linear_metric_score(float(med_ttfb), 800.0, 2500.0, 10.0)
        possible += 10.0

    budget_pts = 15.0
    if med_js_bytes > PERF_JS_CRITICAL_BYTES:
        budget_pts -= 10.0
    elif med_js_bytes > PERF_JS_WARN_BYTES:
        budget_pts -= 6.0
    if med_css_bytes > PERF_CSS_WARN_BYTES:
        budget_pts -= 4.0
    if med_img_bytes > PERF_IMAGE_WARN_BYTES:
        budget_pts -= 3.0
    if failed_subresources:
        budget_pts -= 2.0
    earned += max(0.0, budget_pts)
    possible += 15.0

    overall = max(0, min(100, int(round((earned * 100.0) / possible)))) if possible > 0 else 0
    grade = "excellent" if overall >= 80 else ("fair" if overall >= 40 else "poor")

    return {
        "mode": "perf",
        "url": validated_url,
        "final_url": rep_run.get("finalUrl") or validated_url,
        "device": str(raw_payload.get("device") or device),
        "throttled": bool(raw_payload.get("throttled", throttle and device == "mobile")),
        "runs_count": len(raw_runs),
        "medians": {
            "ttfb_ms": med_ttfb,
            "fcp_ms": med_fcp,
            "lcp_ms": med_lcp,
            "cls": med_cls,
            "tbt_ms": med_tbt,
            "dom_content_loaded_ms": med_dcl,
            "load_ms": med_load,
            "total_bytes": med_total_bytes,
            "document_bytes": med_doc_bytes,
            "js_bytes": med_js_bytes,
            "css_bytes": med_css_bytes,
            "image_bytes": med_img_bytes,
            "font_bytes": med_font_bytes,
            "total_kb": _finite_round(med_total_bytes / 1024.0, 1),
            "js_kb": _finite_round(med_js_bytes / 1024.0, 1),
            "css_kb": _finite_round(med_css_bytes / 1024.0, 1),
            "image_kb": _finite_round(med_img_bytes / 1024.0, 1),
            "font_kb": _finite_round(med_font_bytes / 1024.0, 1),
            "request_count": med_reqs,
            "third_party_request_count": med_tp_reqs,
        },
        "ratings": {
            "lcp": _cwv_rating("lcp", med_lcp),
            "cls": _cwv_rating("cls", med_cls),
            "tbt": _cwv_rating("tbt", med_tbt),
            "ttfb": _cwv_rating("ttfb", med_ttfb),
        },
        "lcp_candidate": {
            "element": rep_run.get("lcpElement"),
            "url": rep_run.get("lcpUrl"),
        },
        "third_party_hosts": third_party_hosts,
        "failed_subresources": failed_subresources,
        "score": {
            "overall": overall,
            "grade": grade,
        },
        "issues": _sort_issues(issues),
        "runs": raw_runs,
    }


def audit_portfolio(
    urls: list[str],
    *,
    device: str = "mobile",
    runs: int = 1,
    throttle: bool = True,
    include_seo: bool = True,
    allow_local: bool = False,
    timeout: float = DEFAULT_PERF_TIMEOUT,
    opener: Any = None,
    resolver: Callable[..., list[Any]] | None = None,
    perf_runner: Callable[..., dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Audit performance (and optional fast HTTP SEO/AEO) sequentially across portfolio URLs, ranked worst-first."""
    clean_urls = [u.strip() for u in urls if isinstance(u, str) and u.strip()]
    if not clean_urls:
        raise AuditCliError("INVALID_PARAM", "Provide at least 1 URL (or --urls-file).", exit_code=2)
    if len(clean_urls) > MAX_PORTFOLIO_URLS:
        raise AuditCliError("INVALID_PARAM", f"At most {MAX_PORTFOLIO_URLS} portfolio URLs may be audited per run.", exit_code=2)
    if device not in ("mobile", "desktop"):
        raise AuditCliError("INVALID_PARAM", "--device must be 'mobile' or 'desktop'.", exit_code=2)
    if not 1 <= runs <= MAX_PERF_RUNS:
        raise AuditCliError("INVALID_PARAM", f"--runs must be between 1 and {MAX_PERF_RUNS}.", exit_code=2)
    timeout = _resolve_bound_float(timeout, MAX_PAGE_TIMEOUT, "--timeout")

    started = time.monotonic()
    rows: list[dict[str, Any]] = []
    # Run sequentially so throttled Chromium tabs never contend for CPU and skew TBT/LCP.
    for target in clean_urls:
        perf_res: dict[str, Any] | None = None
        seo_res: dict[str, Any] | None = None
        row_errors: list[str] = []

        try:
            perf_res = audit_perf(
                target,
                device=device,
                runs=runs,
                throttle=throttle,
                allow_local=allow_local,
                timeout=timeout,
                resolver=resolver,
                perf_runner=perf_runner,
            )
        except AuditCliError as exc:
            row_errors.append(f"perf:{exc.code}: {exc.message}")

        if include_seo:
            try:
                seo_res = audit_page(
                    target,
                    browser_mode="off",
                    allow_local=allow_local,
                    timeout=min(timeout, MAX_PAGE_TIMEOUT),
                    skip_site_files=False,
                    opener=opener,
                    resolver=resolver,
                )
            except AuditCliError as exc:
                row_errors.append(f"seo:{exc.code}: {exc.message}")

        medians = perf_res["medians"] if perf_res else {}
        top_issues = [
            f"[{i['severity']}] {i['code']}"
            for i in ((perf_res or {}).get("issues") or [])[:4]
        ]
        if seo_res:
            for issue in seo_res.get("issues", []):
                if issue.get("severity") == "critical" and len(top_issues) < 6:
                    top_issues.append(f"[seo:{issue['severity']}] {issue['code']}")

        rows.append({
            "url": target,
            "final_url": (perf_res or seo_res or {}).get("final_url") or target,
            "status": "error" if perf_res is None else ("partial" if row_errors else "ok"),
            "perf_score": perf_res["score"]["overall"] if perf_res else None,
            "perf_grade": perf_res["score"]["grade"] if perf_res else None,
            "seo_score": seo_res["score"]["overall"] if seo_res else None,
            "seo_grade": seo_res["score"]["grade"] if seo_res else None,
            "ttfb_ms": medians.get("ttfb_ms"),
            "lcp_ms": medians.get("lcp_ms"),
            "cls": medians.get("cls"),
            "tbt_ms": medians.get("tbt_ms"),
            "total_kb": medians.get("total_kb"),
            "js_kb": medians.get("js_kb"),
            "css_kb": medians.get("css_kb"),
            "image_kb": medians.get("image_kb"),
            "top_issues": top_issues,
            "errors": row_errors,
        })

    rows.sort(
        key=lambda r: (
            0 if r["status"] == "error" else 1,
            r["perf_score"] if r["perf_score"] is not None else -1,
            -(r["lcp_ms"] if r["lcp_ms"] is not None else 0),
            r["seo_score"] if r["seo_score"] is not None else 999,
        )
    )

    ok_rows = [r for r in rows if r["status"] != "error"]
    lcp_vals = [float(r["lcp_ms"]) for r in ok_rows if r["lcp_ms"] is not None]
    js_vals = [float(r["js_kb"]) for r in ok_rows if r["js_kb"] is not None]
    return {
        "mode": "portfolio",
        "device": device,
        "throttled": bool(throttle and device == "mobile"),
        "runs_per_site": runs,
        "elapsed_ms": int(round((time.monotonic() - started) * 1000)),
        "summary": {
            "total_sites": len(rows),
            "ok_sites": len(ok_rows),
            "error_sites": len(rows) - len(ok_rows),
            "grades": {
                "excellent": sum(1 for r in ok_rows if r["perf_grade"] == "excellent"),
                "fair": sum(1 for r in ok_rows if r["perf_grade"] == "fair"),
                "poor": sum(1 for r in ok_rows if r["perf_grade"] == "poor"),
            },
            "median_lcp_ms": int(round(statistics.median(lcp_vals))) if lcp_vals else None,
            "worst_lcp_ms": int(round(max(lcp_vals))) if lcp_vals else None,
            "worst_js_kb": _finite_round(max(js_vals), 1) if js_vals else None,
            "worst_site_url": rows[0]["url"] if rows else None,
        },
        "ranked_sites": rows,
    }


def _resolve_bound_float(value: float, upper: float, name: str) -> float:
    if not math.isfinite(value) or not 0 < value <= upper:
        raise AuditCliError("INVALID_PARAM", f"{name} must be greater than 0 and at most {upper:g}.", exit_code=2)
    return value


def _add_history_flags(subparser: argparse.ArgumentParser) -> None:
    subparser.add_argument("--no-record-history", action="store_true", help="Do not append this audit run to local audit history.")
    subparser.add_argument("--record-history", action="store_true", help="Record audit history even when --allow-local is set.")
    subparser.add_argument("--project-id", default=None, help="Optional project ID tag for persisted audit metrics.")
    subparser.add_argument("--project-name", default=None, help="Optional project name tag for persisted audit metrics.")


def _resolve_audit_history_path() -> Path:
    override = os.environ.get("SHIPGLOWS_AUDIT_HISTORY_PATH", "").strip()
    if override:
        return Path(override)
    local_app_data = os.environ.get("LOCALAPPDATA", "").strip()
    if os.name == "nt" or local_app_data:
        base = Path(local_app_data) if local_app_data else (Path.home() / "AppData" / "Local")
        return base / "ShipGlows" / "AuditHistory" / "audit-metrics.v1.jsonl"
    state_home = os.environ.get("XDG_STATE_HOME", "").strip()
    base = Path(state_home) if state_home else (Path.home() / ".local" / "state")
    return base / "shipglows" / "audit-history" / "audit-metrics.v1.jsonl"


def _normalized_host(url_text: Any) -> str | None:
    if not isinstance(url_text, str) or not url_text.strip():
        return None
    try:
        host = (urlsplit(url_text.strip()).hostname or "").strip().lower()
    except ValueError:
        return None
    if host.startswith("www."):
        host = host[4:]
    return host or None


def _clean_finite_num(value: Any) -> int | float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    num = float(value)
    if not math.isfinite(num):
        return None
    if isinstance(value, int):
        return value
    return num


def _clean_text(value: Any, max_len: int = 200) -> str | None:
    if not isinstance(value, str):
        return None
    collapsed = " ".join(value.split())
    if not collapsed:
        return None
    return collapsed[:max_len]


def _issue_summary(issues: list[dict[str, Any]], prefix: str) -> str:
    crit = sum(1 for item in issues if isinstance(item, dict) and item.get("severity") == "critical")
    warn = sum(1 for item in issues if isinstance(item, dict) and item.get("severity") == "warning")
    if crit == 0 and warn == 0:
        return f"{prefix} · aucun point bloquant."[:200]
    first_msg = ""
    for item in issues:
        if isinstance(item, dict) and item.get("severity") in ("critical", "warning"):
            first_msg = str(item.get("message") or item.get("code") or "").strip()
            if first_msg:
                break
    text = f"{prefix} · {crit} critique(s), {warn} alerte(s)"
    if first_msg:
        text = f"{text} ({first_msg})"
    return " ".join(text.split())[:200]


def _build_history_records(
    subcommand: str,
    result: dict[str, Any],
    *,
    observed_at: str,
    project_id: str | None = None,
    project_name: str | None = None,
) -> list[dict[str, Any]]:
    clean_pid = _clean_text(project_id, 128)
    clean_pname = _clean_text(project_name, 128)
    records: list[dict[str, Any]] = []

    if subcommand == "perf":
        medians = result.get("medians") if isinstance(result.get("medians"), dict) else {}
        score_obj = result.get("score") if isinstance(result.get("score"), dict) else {}
        issues = result.get("issues") if isinstance(result.get("issues"), list) else []
        perf_score = _clean_finite_num(score_obj.get("overall"))
        final_url = str(result.get("final_url") or result.get("url") or "")
        url_val = str(result.get("url") or final_url)
        lcp_val = _clean_finite_num(medians.get("lcp_ms"))
        tbt_val = _clean_finite_num(medians.get("tbt_ms"))
        prefix = f"Perf {perf_score}/100" if perf_score is not None else "Perf"
        if lcp_val is not None:
            prefix = f"{prefix} · LCP {lcp_val} ms"
        if tbt_val is not None:
            prefix = f"{prefix}, TBT {tbt_val} ms"
        records.append({
            "schemaVersion": "shipglows.audit-metric-snapshot.v1",
            "observedAt": observed_at,
            "source": "shipglows-seo-audit",
            "mode": "perf",
            "device": str(result.get("device") or "mobile"),
            "throttled": bool(result.get("throttled", True)),
            "url": url_val,
            "finalUrl": final_url,
            "host": _normalized_host(final_url) or _normalized_host(url_val),
            "projectId": clean_pid,
            "projectName": clean_pname,
            "status": "ok",
            "perfScore": perf_score,
            "seoScore": None,
            "lcpMs": lcp_val,
            "tbtMs": tbt_val,
            "cls": _clean_finite_num(medians.get("cls")),
            "ttfbMs": _clean_finite_num(medians.get("ttfb_ms")),
            "totalKb": _clean_finite_num(medians.get("total_kb")),
            "jsKb": _clean_finite_num(medians.get("js_kb")),
            "cssKb": _clean_finite_num(medians.get("css_kb")),
            "imageKb": _clean_finite_num(medians.get("image_kb")),
            "fontKb": _clean_finite_num(medians.get("font_kb")),
            "warningCount": sum(1 for i in issues if isinstance(i, dict) and i.get("severity") == "warning"),
            "criticalCount": sum(1 for i in issues if isinstance(i, dict) and i.get("severity") == "critical"),
            "topIssues": [
                f"[{i.get('severity')}] {i.get('code')}"
                for i in issues[:6]
                if isinstance(i, dict) and i.get("code")
            ],
            "summary": _issue_summary(issues, prefix),
        })
        return records

    if subcommand == "page":
        score_obj = result.get("score") if isinstance(result.get("score"), dict) else {}
        issues = result.get("issues") if isinstance(result.get("issues"), list) else []
        http_obj = result.get("http") if isinstance(result.get("http"), dict) else {}
        seo_score = _clean_finite_num(score_obj.get("overall"))
        final_url = str(result.get("final_url") or result.get("url") or "")
        url_val = str(result.get("url") or final_url)
        prefix = f"SEO {seo_score}/100" if seo_score is not None else "SEO"
        records.append({
            "schemaVersion": "shipglows.audit-metric-snapshot.v1",
            "observedAt": observed_at,
            "source": "shipglows-seo-audit",
            "mode": "page",
            "device": "desktop",
            "throttled": False,
            "url": url_val,
            "finalUrl": final_url,
            "host": _normalized_host(final_url) or _normalized_host(url_val),
            "projectId": clean_pid,
            "projectName": clean_pname,
            "status": "ok",
            "perfScore": None,
            "seoScore": seo_score,
            "lcpMs": None,
            "tbtMs": None,
            "cls": None,
            "ttfbMs": _clean_finite_num(http_obj.get("response_time_ms")),
            "totalKb": None,
            "jsKb": None,
            "cssKb": None,
            "imageKb": None,
            "fontKb": None,
            "warningCount": sum(1 for i in issues if isinstance(i, dict) and i.get("severity") == "warning"),
            "criticalCount": sum(1 for i in issues if isinstance(i, dict) and i.get("severity") == "critical"),
            "topIssues": [
                f"[{i.get('severity')}] {i.get('code')}"
                for i in issues[:6]
                if isinstance(i, dict) and i.get("code")
            ],
            "summary": _issue_summary(issues, prefix),
        })
        return records

    if subcommand == "portfolio":
        rows = result.get("ranked_sites") if isinstance(result.get("ranked_sites"), list) else []
        single_row = len(rows) == 1
        for row in rows:
            if not isinstance(row, dict):
                continue
            final_url = str(row.get("final_url") or row.get("url") or "")
            url_val = str(row.get("url") or final_url)
            top_issues = [str(item) for item in (row.get("top_issues") or [])[:6] if isinstance(item, str) and item.strip()]
            errors = [str(item) for item in (row.get("errors") or []) if isinstance(item, str) and item.strip()]
            status = str(row.get("status") or "ok")
            if status not in ("ok", "partial", "error"):
                status = "ok"
            crit_count = sum(1 for item in top_issues if "[critical]" in item or ":critical]" in item)
            warn_count = sum(1 for item in top_issues if "[warning]" in item or ":warning]" in item)
            if status == "error" and crit_count == 0:
                crit_count = max(1, len(errors))
            perf_score = _clean_finite_num(row.get("perf_score"))
            seo_score = _clean_finite_num(row.get("seo_score"))
            if errors and status == "error":
                summary_text = _clean_text("; ".join(errors), 200) or "Erreur d'audit"
            else:
                parts: list[str] = []
                if perf_score is not None:
                    parts.append(f"Perf {perf_score}/100")
                if seo_score is not None:
                    parts.append(f"SEO {seo_score}/100")
                if top_issues:
                    parts.append(top_issues[0])
                summary_text = _clean_text(" · ".join(parts), 200) or "Audit portfolio"
            records.append({
                "schemaVersion": "shipglows.audit-metric-snapshot.v1",
                "observedAt": observed_at,
                "source": "shipglows-seo-audit",
                "mode": "portfolio",
                "device": str(result.get("device") or "mobile"),
                "throttled": bool(result.get("throttled", True)),
                "url": url_val,
                "finalUrl": final_url,
                "host": _normalized_host(final_url) or _normalized_host(url_val),
                "projectId": clean_pid if single_row else None,
                "projectName": clean_pname if single_row else None,
                "status": status,
                "perfScore": perf_score,
                "seoScore": seo_score,
                "lcpMs": _clean_finite_num(row.get("lcp_ms")),
                "tbtMs": _clean_finite_num(row.get("tbt_ms")),
                "cls": _clean_finite_num(row.get("cls")),
                "ttfbMs": _clean_finite_num(row.get("ttfb_ms")),
                "totalKb": _clean_finite_num(row.get("total_kb")),
                "jsKb": _clean_finite_num(row.get("js_kb")),
                "cssKb": _clean_finite_num(row.get("css_kb")),
                "imageKb": _clean_finite_num(row.get("image_kb")),
                "fontKb": None,
                "warningCount": warn_count,
                "criticalCount": crit_count,
                "topIssues": top_issues,
                "summary": summary_text,
            })
        return records

    return records


def _append_audit_history(records: list[dict[str, Any]], history_path: Path) -> None:
    if not records:
        return
    try:
        history_path.parent.mkdir(parents=True, exist_ok=True)
        payload = "".join(json.dumps(rec, ensure_ascii=False, allow_nan=False) + "\n" for rec in records)
        with history_path.open("a", encoding="utf-8") as fh:
            fh.write(payload)
        if history_path.stat().st_size > 512 * 1024:
            lines = history_path.read_text(encoding="utf-8", errors="replace").splitlines()
            if len(lines) > 5000:
                kept = "\n".join(lines[-4000:]) + "\n"
                fd, tmp_name = tempfile.mkstemp(dir=str(history_path.parent), prefix=".audit-hist-", suffix=".tmp")
                try:
                    with os.fdopen(fd, "w", encoding="utf-8") as tmp_f:
                        tmp_f.write(kept)
                    os.replace(tmp_name, history_path)
                except OSError:
                    try:
                        os.unlink(tmp_name)
                    except OSError:
                        pass
    except OSError:
        return


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="shipglows-seo-audit",
        description="Deterministic read-only technical SEO & AEO audit CLI (100% free-plan compatible).",
    )
    sub = parser.add_subparsers(dest="subcommand", required=True)

    p_page = sub.add_parser("page", help="Run a deep technical SEO + AEO audit on a single URL.")
    p_page.add_argument("url", help="Target http(s) page URL.")
    p_page.add_argument("--browser", choices=("auto", "on", "off"), default="auto", help="Local Playwright JS-vs-HTML pass (default: auto).")
    p_page.add_argument("--allow-local", action="store_true", help="Allow localhost and private/non-global IPs for local/staging audits.")
    p_page.add_argument("--skip-site-files", action="store_true", help="Skip /robots.txt, AI-bot probe, and /llms.txt checks.")
    p_page.add_argument("--timeout", type=float, default=DEFAULT_PAGE_TIMEOUT, help=f"Per-request timeout in seconds (max {MAX_PAGE_TIMEOUT:g}).")
    _add_history_flags(p_page)

    p_site = sub.add_parser("site", help="Discover sitemap and run bounded technical SEO + AEO audit (up to 100 URLs).")
    p_site.add_argument("url", help="Target domain, homepage URL, or direct XML sitemap URL.")
    p_site.add_argument("--max-urls", type=int, default=DEFAULT_SITE_MAX_URLS, help=f"Maximum sitemap URLs to audit (1..{MAX_SITE_URLS_CAP}, default {DEFAULT_SITE_MAX_URLS}).")
    p_site.add_argument("--browser", choices=("off", "auto", "on"), default="off", help="Homepage-only local Playwright pass (default: off).")
    p_site.add_argument("--allow-local", action="store_true", help="Allow localhost and private/non-global IPs for local/staging audits.")
    p_site.add_argument("--timeout", type=float, default=DEFAULT_SITE_TIMEOUT, help=f"Per-request timeout in seconds (max {MAX_SITE_TIMEOUT:g}).")
    p_site.add_argument("--max-seconds", type=float, default=DEFAULT_SITE_MAX_SECONDS, help=f"Overall sweep budget in seconds (max {MAX_SITE_SECONDS_CAP:g}).")
    p_site.add_argument("--concurrency", type=int, default=DEFAULT_CONCURRENCY, help=f"Worker threads for sitemap sweep (1..{MAX_CONCURRENCY}, default {DEFAULT_CONCURRENCY}).")

    p_authority = sub.add_parser(
        "authority",
        help="Optional Open Page Rank domain authority qualification (requires OPENPAGERANK_API_KEY unless cached or --health).",
    )
    p_authority.add_argument("domains", nargs="*", help="Domains, hostnames, or http(s) URLs to qualify (1..500; omit with --health or --usage).")
    p_authority.add_argument("--health", action="store_true", help="Check unauthenticated Open Page Rank service health and release date.")
    p_authority.add_argument("--usage", action="store_true", help="Check remaining monthly Open Page Rank domain quota (consumes 0 quota).")
    p_authority.add_argument("--no-history", action="store_true", help="Omit monthly history since 2018 for a smaller payload.")
    p_authority.add_argument("--no-cache", action="store_true", help="Bypass local monthly cache reads and force live lookup (refreshes cache).")
    p_authority.add_argument("--cache-only", action="store_true", help="Return cached domain authority only without upstream network requests.")
    p_authority.add_argument("--timeout", type=float, default=OPR_DEFAULT_TIMEOUT, help=f"Per-request timeout in seconds (max {OPR_MAX_TIMEOUT:g}).")

    p_perf = sub.add_parser(
        "perf",
        help="Measure real throttled mobile/desktop Core Web Vitals and transfer weights via local Playwright CDP.",
    )
    p_perf.add_argument("url", help="Target http(s) URL.")
    p_perf.add_argument("--device", choices=("mobile", "desktop"), default="mobile", help="Emulated viewport and profile (default: mobile).")
    p_perf.add_argument("--runs", type=int, default=DEFAULT_PERF_RUNS, help=f"Isolated measurement runs for medians (1..{MAX_PERF_RUNS}, default {DEFAULT_PERF_RUNS}).")
    p_perf.add_argument("--no-throttle", action="store_true", help="Disable 4x CPU and Fast 4G network throttling.")
    p_perf.add_argument("--allow-local", action="store_true", help="Allow localhost and private/non-global IPs.")
    p_perf.add_argument("--timeout", type=float, default=DEFAULT_PERF_TIMEOUT, help=f"Per-run navigation timeout in seconds (max {MAX_PAGE_TIMEOUT:g}).")
    _add_history_flags(p_perf)

    p_portfolio = sub.add_parser(
        "portfolio",
        help="Run sequential mobile perf + optional HTTP SEO sweep across multiple URLs, ranked worst-first.",
    )
    p_portfolio.add_argument("urls", nargs="*", help=f"Target http(s) URLs (1..{MAX_PORTFOLIO_URLS}).")
    p_portfolio.add_argument("--urls-file", default=None, help="UTF-8 text/JSON file containing one URL per line (comments '#' allowed).")
    p_portfolio.add_argument("--device", choices=("mobile", "desktop"), default="mobile", help="Emulated viewport and profile (default: mobile).")
    p_portfolio.add_argument("--runs", type=int, default=1, help=f"Measurement runs per site (1..{MAX_PERF_RUNS}, default 1).")
    p_portfolio.add_argument("--no-throttle", action="store_true", help="Disable 4x CPU and Fast 4G throttling.")
    p_portfolio.add_argument("--skip-seo", action="store_true", help="Skip companion fast HTTP SEO/AEO audit.")
    p_portfolio.add_argument("--allow-local", action="store_true", help="Allow localhost and private/non-global IPs.")
    p_portfolio.add_argument("--timeout", type=float, default=DEFAULT_PERF_TIMEOUT, help=f"Per-site timeout in seconds (max {MAX_PAGE_TIMEOUT:g}).")
    _add_history_flags(p_portfolio)

    return parser


def _run_authority_subcommand(args: argparse.Namespace, *, opener: Any = None) -> dict[str, Any]:
    timeout = _resolve_bound_float(args.timeout, OPR_MAX_TIMEOUT, "--timeout")
    if args.health and args.usage:
        raise AuditCliError("INVALID_PARAM", "--health and --usage are mutually exclusive.", exit_code=2)
    if (args.health or args.usage) and args.domains:
        raise AuditCliError("INVALID_PARAM", "Do not pass domains with --health or --usage.", exit_code=2)
    if args.no_cache and args.cache_only:
        raise AuditCliError("INVALID_PARAM", "--no-cache and --cache-only cannot be combined.", exit_code=2)

    try:
        if args.health:
            return opr_check_health(timeout=timeout, opener=opener)
        if args.usage:
            return opr_check_usage(timeout=timeout, opener=opener)
        if not args.domains:
            raise AuditCliError(
                "INVALID_PARAM",
                "Provide at least 1 domain, hostname, or URL (or pass --health / --usage).",
                exit_code=2,
            )
        return opr_lookup_authority(
            list(args.domains),
            include_history=not args.no_history,
            use_cache=not args.no_cache,
            cache_only=args.cache_only,
            timeout=timeout,
            opener=opener,
        )
    except OpenPageRankError as exc:
        raise AuditCliError(
            exc.code,
            exc.message,
            exit_code=exc.exit_code,
            details=exc.details,
            operator_actions=exc.operator_actions,
        ) from None


def _seo_error_classifier(exit_code: int, message: str, stdout_data: Any, native_code: str | None) -> dict[str, Any]:
    allowed = {
        "INVALID_PARAM",
        "REFUSED",
        "DEPENDENCY_MISSING",
        "OPERATION_TIMEOUT",
        "NETWORK_ERROR",
        "INTERNAL_ERROR",
        "AUTH_REQUIRED",
        "PERMISSION_DENIED",
        "RATE_LIMITED",
        "BUDGET_EXCEEDED",
        "UNAVAILABLE",
    }
    if native_code in allowed:
        code = native_code
    elif exit_code == 2:
        code = "INVALID_PARAM"
    else:
        code = "NETWORK_ERROR"

    operator_actions: list[str] = []
    if code == "AUTH_REQUIRED":
        operator_actions.append(
            f"Create an Open Page Rank API key at https://keywordseverywhere.com/account/openpagerank and set {OPR_API_KEY_ENV} in Doppler dotfiles/dev."
        )
    elif code == "PERMISSION_DENIED":
        operator_actions.append(
            "Update the allowed IPv4 on https://keywordseverywhere.com/account/openpagerank "
            "(max 1 change/week), run from your registered fixed-IP host, or upgrade to a paid Keywords Everywhere plan."
        )
    elif code == "BUDGET_EXCEEDED":
        operator_actions.append(
            "Monthly Open Page Rank domain quota reached (resets on the 1st of next month); use --cache-only for cached domains or upgrade your Keywords Everywhere plan."
        )

    classified: dict[str, Any] = {
        "code": code,
        "message": message,
        "recoverable": code in ("OPERATION_TIMEOUT", "NETWORK_ERROR", "DEPENDENCY_MISSING", "RATE_LIMITED", "UNAVAILABLE", "AUTH_REQUIRED"),
        "replay_safe": True,
        "outcome_unknown": False,
    }
    if operator_actions:
        classified["operator_actions"] = operator_actions
    return classified


def _extract_subcommand(argv: list[str]) -> str:
    for arg in argv:
        if arg == "--":
            break
        if arg in ("page", "site", "authority", "perf", "portfolio"):
            return arg
    return "page"


def _resolve_command_id(argv: list[str]) -> str:
    sub = _extract_subcommand(argv)
    if sub == "site":
        return "web.seo_audit_site"
    if sub == "authority":
        return "web.seo_audit_authority"
    if sub == "perf":
        return "web.seo_audit_perf"
    if sub == "portfolio":
        return "web.seo_audit_portfolio"
    return "web.seo_audit_page"


def _load_portfolio_urls(cli_urls: list[str], urls_file: str | None) -> list[str]:
    urls = list(cli_urls)
    if urls_file:
        p = Path(urls_file)
        if not p.is_file():
            raise AuditCliError("INVALID_PARAM", f"--urls-file not found: {urls_file}", exit_code=2)
        raw = p.read_text(encoding="utf-8", errors="replace").strip()
        if raw.startswith("["):
            try:
                loaded = json.loads(raw)
                if isinstance(loaded, list):
                    urls.extend(str(item).strip() for item in loaded if str(item).strip())
            except json.JSONDecodeError as exc:
                raise AuditCliError("INVALID_PARAM", f"Invalid JSON in --urls-file: {exc}", exit_code=2) from None
        else:
            for line in raw.splitlines():
                line = line.strip()
                if line and not line.startswith("#"):
                    urls.append(line)
    return urls


def _legacy_main(
    argv: list[str] | None = None,
    *,
    opener: Any = None,
    resolver: Callable[..., list[Any]] | None = None,
    browser_runner: Callable[[str, float], dict[str, Any]] | None = None,
    perf_runner: Callable[..., dict[str, Any]] | None = None,
) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    args = build_parser().parse_args(argv)
    try:
        if args.subcommand == "page":
            timeout = _resolve_bound_float(args.timeout, MAX_PAGE_TIMEOUT, "--timeout")
            result = audit_page(
                args.url,
                browser_mode=args.browser,
                allow_local=args.allow_local,
                timeout=timeout,
                skip_site_files=args.skip_site_files,
                opener=opener,
                resolver=resolver,
                browser_runner=browser_runner,
            )
        elif args.subcommand == "site":
            timeout = _resolve_bound_float(args.timeout, MAX_SITE_TIMEOUT, "--timeout")
            result = audit_site(
                args.url,
                max_urls=args.max_urls,
                browser_mode=args.browser,
                allow_local=args.allow_local,
                timeout=timeout,
                max_seconds=args.max_seconds,
                concurrency=args.concurrency,
                opener=opener,
                resolver=resolver,
                browser_runner=browser_runner,
            )
        elif args.subcommand == "perf":
            result = audit_perf(
                args.url,
                device=args.device,
                runs=args.runs,
                throttle=not args.no_throttle,
                allow_local=args.allow_local,
                timeout=args.timeout,
                resolver=resolver,
                perf_runner=perf_runner,
            )
        elif args.subcommand == "portfolio":
            urls = _load_portfolio_urls(list(args.urls), args.urls_file)
            result = audit_portfolio(
                urls,
                device=args.device,
                runs=args.runs,
                throttle=not args.no_throttle,
                include_seo=not args.skip_seo,
                allow_local=args.allow_local,
                timeout=args.timeout,
                opener=opener,
                resolver=resolver,
                perf_runner=perf_runner,
            )
        else:
            result = _run_authority_subcommand(args, opener=opener)
    except AuditCliError as exc:
        err_payload: dict[str, Any] = {"code": exc.code, "error": exc.message}
        if exc.details:
            err_payload["details"] = exc.details
        if exc.operator_actions:
            err_payload["operator_actions"] = list(exc.operator_actions)
        print(json.dumps(err_payload, ensure_ascii=False), file=sys.stderr)
        return exc.exit_code

    if (
        args.subcommand in ("page", "perf", "portfolio")
        and not getattr(args, "no_record_history", False)
        and (not getattr(args, "allow_local", False) or getattr(args, "record_history", False))
    ):
        observed_at = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
        records = _build_history_records(
            args.subcommand,
            result,
            observed_at=observed_at,
            project_id=getattr(args, "project_id", None),
            project_name=getattr(args, "project_name", None),
        )
        _append_audit_history(records, _resolve_audit_history_path())

    print(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False))
    return 0


def main(
    argv: list[str] | None = None,
    *,
    opener: Any = None,
    resolver: Callable[..., list[Any]] | None = None,
    browser_runner: Callable[[str, float], dict[str, Any]] | None = None,
    perf_runner: Callable[..., dict[str, Any]] | None = None,
) -> int:
    bridge = load_contract_bridge()
    if bridge is not None:
        raw_argv = list(sys.argv[1:] if argv is None else argv)
        api_key = os.environ.get(OPR_API_KEY_ENV, "").strip()
        extra_secrets = (api_key,) if api_key else ()
        wrapped = bridge(
            "web.seo_audit_page",
            lambda clean: _legacy_main(
                clean,
                opener=opener,
                resolver=resolver,
                browser_runner=browser_runner,
                perf_runner=perf_runner,
            ),
            raw_argv,
            command_resolver=_resolve_command_id,
            error_classifier=_seo_error_classifier,
            extra_secrets=extra_secrets,
        )
        if wrapped is not None:
            return wrapped
    return _legacy_main(
        argv,
        opener=opener,
        resolver=resolver,
        browser_runner=browser_runner,
        perf_runner=perf_runner,
    )


if __name__ == "__main__":
    raise SystemExit(main())
