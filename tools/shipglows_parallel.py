#!/usr/bin/env python3
"""Parallel provider library: Search and Extract requests for shipglows-search and shipglows-fetch.

This module has no command-line entry point. Parallel is the last link of the
provider cascades in `shipglows_search.py` and `shipglows_fetch.py`; calling it
directly would bypass the fallback, so no `shipglows-parallel` command exists.
"""

from __future__ import annotations

import argparse
from datetime import date
import ipaddress
import json
import os
import re
from urllib.parse import urlsplit
from urllib.request import Request

try:
    from .shipglows_http import (
        ProviderError, resolve_timeout as _resolve_timeout, safe_message, send_json,
    )
except ImportError:  # run as a script or imported from the tools directory
    from shipglows_http import (  # type: ignore[no-redef]
        ProviderError, resolve_timeout as _resolve_timeout, safe_message, send_json,
    )

API_URL = "https://api.parallel.ai/v1/search"
EXTRACT_API_URL = "https://api.parallel.ai/v1/extract"
EU_API_URL = "https://eu.parallel.ai/v1/search"
EU_EXTRACT_API_URL = "https://eu.parallel.ai/v1/extract"
REGION_ENV = "SHIPGLOWS_PARALLEL_REGION"
REGIONS = ("us", "eu")
EU_MAX_SEARCH_RESULTS = 20
MAX_EXTRACT_URLS = 20
TIMEOUT_ENV = "SHIPGLOWS_PARALLEL_TIMEOUT"
DEFAULT_TIMEOUT = 30.0


class ParallelError(ProviderError):
    """An actionable Parallel error safe to display in the terminal."""


def resolve_region(eu_flag: bool = False) -> str:
    """Select 'us' or 'eu' strictly from the two hardcoded Parallel endpoints."""
    if eu_flag:
        return "eu"
    raw = os.environ.get(REGION_ENV, "").strip().lower()
    if not raw:
        return "us"
    if raw not in REGIONS:
        raise ParallelError(f"{REGION_ENV} must be 'us' or 'eu'.")
    return raw


def normalize_domain(value: str) -> str:
    host = value.strip().rstrip(".").lower()
    if not host or "://" in host or "/" in host or "@" in host or ":" in host:
        raise argparse.ArgumentTypeError("domain must be a hostname such as claiire.fr")
    try:
        host = host.encode("idna").decode("ascii")
    except UnicodeError as error:
        raise argparse.ArgumentTypeError("domain is not a valid hostname") from error
    if len(host) > 253 or "." not in host:
        raise argparse.ArgumentTypeError("domain must be a fully qualified hostname")
    labels = host.split(".")
    if any(not label or len(label) > 63 or not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]*[a-z0-9])?", label) for label in labels):
        raise argparse.ArgumentTypeError("domain is not a valid hostname")
    return host


def matches_domain(link: str, target: str) -> bool:
    try:
        hostname = (urlsplit(link).hostname or "").rstrip(".").lower().encode("idna").decode("ascii")
    except (UnicodeError, ValueError):
        return False
    return hostname == target or hostname.endswith("." + target)


def _error_text(value: object, api_key: str) -> str:
    if isinstance(value, dict):
        error = value.get("error", "Parallel request failed")
        if isinstance(error, dict):
            error = error.get("message", "Parallel request failed")
        return safe_message(error, api_key)
    return "Parallel request failed"


def provider_error(body: bytes, api_key: str) -> str:
    try:
        return _error_text(json.loads(body.decode("utf-8")), api_key)
    except (UnicodeDecodeError, json.JSONDecodeError):
        return "Parallel request failed"


def resolve_timeout(value: float | None, default: float = DEFAULT_TIMEOUT) -> float:
    """Return --timeout, else SHIPGLOWS_PARALLEL_TIMEOUT, else the command default."""
    return _resolve_timeout(value, default, TIMEOUT_ENV, ParallelError)


def send_request(request: Request, api_key: str, *, timeout: float, opener=None, retry: bool = True) -> dict:
    """Send a Parallel request through the shared retrying transport and reject in-body errors."""
    data = send_json(
        request, provider="Parallel", secret=api_key, timeout=timeout, opener=opener, retry=retry,
        http_error=lambda code, body: f"Parallel HTTP {code}: {provider_error(body, api_key)}",
        error_cls=ParallelError,
    )
    if data.get("type") == "error" or data.get("error"):
        raise ParallelError(_error_text(data, api_key))
    return data


def normalize_result(item: object, position: int, target_domain: str | None) -> dict | None:
    if not isinstance(item, dict):
        return None
    url = item.get("url")
    if not isinstance(url, str) or not url.startswith(("https://", "http://")):
        return None
    title = item.get("title")
    excerpts = item.get("excerpts")
    return {
        "position": position,
        "title": title if isinstance(title, str) else "",
        "url": url,
        "publish_date": item.get("publish_date") if isinstance(item.get("publish_date"), str) else None,
        "excerpts": [entry for entry in excerpts if isinstance(entry, str)] if isinstance(excerpts, list) else [],
        "matches_domain": bool(target_domain and matches_domain(url, target_domain)),
    }


def request_search(args: argparse.Namespace, opener=None) -> dict:
    api_key = os.environ.get("PARALLEL_API_KEY", "").strip()
    if not api_key:
        raise ParallelError("PARALLEL_API_KEY is not set; provide your key in the process environment.")
    region = resolve_region(bool(getattr(args, "eu", False)))
    mode = args.mode if args.mode is not None else ("basic" if region == "eu" else "fast")
    if region == "eu" and mode != "basic":
        raise ParallelError("Parallel EU endpoint (eu.parallel.ai) only supports --mode basic (Enterprise agreement required).")
    queries = [query.strip() for query in [*getattr(args, "terms", []), *(args.query or [])]]
    if not queries or any(not query for query in queries):
        raise ParallelError("At least one non-empty query is required (positional or --query).")
    if len(queries) > 5:
        raise ParallelError("Parallel accepts at most five search queries per request.")
    if any(len(query) > 200 for query in queries):
        raise ParallelError("Each search query must be at most 200 characters.")
    objective = args.objective.strip() if args.objective else ""
    if len(objective) > 5000:
        raise ParallelError("Objective must be at most 5000 characters.")

    payload = {"search_queries": queries, "mode": mode}
    if objective:
        payload["objective"] = objective
    advanced = {}
    source_policy = {}
    if len(args.include_domain or args.exclude_domain or []) > 10:
        raise ParallelError("At most ten source domains may be set per request.")
    if args.after_date:
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", args.after_date):
            raise ParallelError("--after-date must use YYYY-MM-DD.")
        try:
            date.fromisoformat(args.after_date)
        except ValueError:
            raise ParallelError("--after-date must use YYYY-MM-DD.") from None
    if args.location and not re.fullmatch(r"[A-Za-z]{2}", args.location):
        raise ParallelError("--location must be a two-letter ISO country code.")
    if args.max_results is not None and args.max_results < 1:
        raise ParallelError("--max-results must be a positive integer.")
    if region == "eu" and args.max_results is not None and args.max_results > EU_MAX_SEARCH_RESULTS:
        raise ParallelError(f"Parallel EU search supports at most {EU_MAX_SEARCH_RESULTS} results per request.")
    if args.include_domain:
        source_policy["include_domains"] = args.include_domain
    if args.exclude_domain:
        source_policy["exclude_domains"] = args.exclude_domain
    if args.after_date:
        source_policy["after_date"] = args.after_date
    if source_policy:
        advanced["source_policy"] = source_policy
    if args.location:
        advanced["location"] = args.location.upper()
    if args.max_results:
        advanced["max_results"] = args.max_results
    if advanced:
        payload["advanced_settings"] = advanced
    request = Request(
        EU_API_URL if region == "eu" else API_URL,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Accept": "application/json", "Content-Type": "application/json", "x-api-key": api_key},
        method="POST",
    )
    data = send_request(request, api_key, timeout=resolve_timeout(getattr(args, "timeout", None)), opener=opener)
    raw_results = data.get("results")
    if not isinstance(raw_results, list):
        raise ParallelError("Parallel response did not contain a results list.")
    results = []
    for raw in raw_results:
        result = normalize_result(raw, len(results) + 1, args.domain)
        if result is not None:
            results.append(result)
    return {
        "provider": "parallel",
        "region": region,
        "search_id": data.get("search_id") if isinstance(data.get("search_id"), str) else None,
        "objective": objective or None,
        "search_queries": queries,
        "mode": mode,
        "filters": {key: value for key, value in {
            "include_domains": args.include_domain, "exclude_domains": args.exclude_domain,
            "after_date": args.after_date, "location": args.location.upper() if args.location else None,
            "max_results": args.max_results,
        }.items() if value is not None},
        "result_order": "Parallel relevance order; not a Google SERP position.",
        "results": results,
    }


_NUMERIC_IPV4_LABEL_RE = re.compile(r"^(?:0x[0-9a-f]+|0[0-7]*|[1-9][0-9]*)$", re.IGNORECASE)


def normalize_public_url(value: str) -> str:
    url = value.strip()
    try:
        if any(ord(ch) < 32 or ord(ch) == 127 for ch in url):
            raise ValueError
        parsed = urlsplit(url)
        hostname = parsed.hostname
        if not hostname:
            raise ValueError
        host_norm = hostname.rstrip(".").lower()
        if (
            parsed.scheme not in ("http", "https")
            or not host_norm
            or parsed.username is not None
            or parsed.password is not None
            or host_norm == "localhost"
            or host_norm.endswith(".localhost")
        ):
            raise ValueError
        try:
            address = ipaddress.ip_address(host_norm)
        except ValueError:
            address = None
        if address is not None:
            if not address.is_global:
                raise ValueError
            if isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped is not None:
                if not address.ipv4_mapped.is_global:
                    raise ValueError
        else:
            labels = host_norm.split(".")
            if labels and all(_NUMERIC_IPV4_LABEL_RE.fullmatch(label) for label in labels):
                raise ValueError
        return url
    except ValueError:
        raise argparse.ArgumentTypeError("URL must be an HTTP(S) public page URL without embedded credentials") from None


def request_extract(args: argparse.Namespace, opener=None) -> dict:
    api_key = os.environ.get("PARALLEL_API_KEY", "").strip()
    if not api_key:
        raise ParallelError("PARALLEL_API_KEY is not set; provide your key in the process environment.")
    region = resolve_region(bool(getattr(args, "eu", False)))
    urls = [normalize_public_url(url) for url in args.url]
    if not urls or len(urls) > MAX_EXTRACT_URLS:
        raise ParallelError("Provide between 1 and 20 URLs per Extract request.")
    if len(set(urls)) != len(urls):
        raise ParallelError("Duplicate URLs are not allowed in one Extract request.")
    objective = args.objective.strip() if args.objective else ""
    if len(objective) > 5000:
        raise ParallelError("Objective must be at most 5000 characters.")
    payload = {"urls": urls}
    if objective:
        payload["objective"] = objective
    if args.full_content:
        payload["advanced_settings"] = {"full_content": True}
    request = Request(
        EU_EXTRACT_API_URL if region == "eu" else EXTRACT_API_URL,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Accept": "application/json", "Content-Type": "application/json", "x-api-key": api_key},
        method="POST",
    )
    data = send_request(request, api_key, timeout=resolve_timeout(getattr(args, "timeout", None), 60.0), opener=opener)
    raw_results = data.get("results")
    if not isinstance(raw_results, list):
        raise ParallelError("Parallel response did not contain a results list.")
    results = []
    for item in raw_results:
        if not isinstance(item, dict) or not isinstance(item.get("url"), str):
            continue
        results.append({
            "url": item["url"],
            "title": item.get("title") if isinstance(item.get("title"), str) else "",
            "publish_date": item.get("publish_date") if isinstance(item.get("publish_date"), str) else None,
            "excerpts": [entry for entry in item.get("excerpts", []) if isinstance(entry, str)] if isinstance(item.get("excerpts"), list) else [],
            "full_content": item.get("full_content") if isinstance(item.get("full_content"), str) else None,
        })
    errors = data.get("errors")
    return {
        "provider": "parallel",
        "region": region,
        "extract_id": data.get("extract_id") if isinstance(data.get("extract_id"), str) else None,
        "objective": objective or None,
        "full_content_requested": args.full_content,
        "results": results,
        "errors": errors if isinstance(errors, list) else [],
    }
