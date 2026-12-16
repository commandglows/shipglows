#!/usr/bin/env python3
"""Optional Open Page Rank domain-authority client with monthly-release caching.

Internal helper library consumed by ``tools/shipglows_seo_audit.py`` under the
``authority`` subcommand. Never imported or triggered by ``page`` or ``site``.
"""

from __future__ import annotations

from copy import deepcopy
from datetime import date, timedelta
from http.client import HTTPException
import ipaddress
import json
import math
import os
from pathlib import Path
import re
import sys
import tempfile
import time
from typing import Any, Callable
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request

_TOOLS_DIR = os.path.dirname(os.path.abspath(__file__))
if _TOOLS_DIR not in sys.path:
    sys.path.insert(0, _TOOLS_DIR)

import shipglows_http  # noqa: E402

OPR_BASE_URL = "https://openpagerank.keywordseverywhere.com"
OPR_BULK_URL = f"{OPR_BASE_URL}/v1/domains/bulk"
OPR_USAGE_URL = f"{OPR_BASE_URL}/v1/usage"
OPR_HEALTH_URL = f"{OPR_BASE_URL}/v1/health"

API_KEY_ENV = "OPENPAGERANK_API_KEY"
CACHE_PATH_ENV = "SHIPGLOWS_OPR_CACHE_PATH"

MAX_DOMAINS_PER_REQUEST = 100
MAX_DOMAINS_TOTAL = 500
DEFAULT_TIMEOUT = 15.0
MAX_TIMEOUT = 45.0
HEALTH_TTL_SECONDS = 6 * 3600

_TRANSIENT_HTTP_CODES = frozenset({502, 503, 504})
_DNS_LABEL_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]*[a-z0-9])?$")
_CONTROL_OR_SPACE_RE = re.compile(r"[\s\x00-\x1f\x7f]")

METHODOLOGY_NOTE = (
    "Open Page Rank scores (0-10) are computed from the Common Crawl open web graph "
    "with link-spam filtering and monthly history since 2018. They estimate link authority, "
    "not search traffic, conversion quality, or editorial merit; new sites or domains blocking "
    "Common Crawl may be absent or understated."
)


class OpenPageRankError(RuntimeError):
    """Structured error mapped to ShipGlows CLI contract codes."""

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


def _validate_timeout(timeout: float) -> float:
    if not isinstance(timeout, (int, float)) or isinstance(timeout, bool):
        raise OpenPageRankError("INVALID_PARAM", "Timeout must be a positive number.", exit_code=2)
    if not math.isfinite(timeout) or not 0 < float(timeout) <= MAX_TIMEOUT:
        raise OpenPageRankError(
            "INVALID_PARAM",
            f"--timeout must be greater than 0 and at most {MAX_TIMEOUT:g} seconds.",
            exit_code=2,
        )
    return float(timeout)


def normalize_authority_target(raw: str) -> str:
    """Validate and normalize a domain, hostname, or http(s) URL for OPR lookup."""
    if not isinstance(raw, str):
        raise OpenPageRankError("INVALID_PARAM", "Domain target must be a string.", exit_code=2)
    value = raw.strip()
    if not value:
        raise OpenPageRankError("INVALID_PARAM", "Domain target must not be empty.", exit_code=2)
    if _CONTROL_OR_SPACE_RE.search(value):
        raise OpenPageRankError(
            "INVALID_PARAM",
            f"Domain target must not contain whitespace or control characters: {value!r}",
            exit_code=2,
        )

    if "://" in value:
        try:
            parsed = urlsplit(value)
        except ValueError:
            raise OpenPageRankError("INVALID_PARAM", f"Invalid URL target: {value!r}", exit_code=2) from None
        if parsed.scheme.lower() not in ("http", "https"):
            raise OpenPageRankError(
                "INVALID_PARAM",
                f"Only http(s) URLs or bare domains/hostnames are supported: {value!r}",
                exit_code=2,
            )
    else:
        if value.startswith("//"):
            raise OpenPageRankError("INVALID_PARAM", f"Invalid domain target: {value!r}", exit_code=2)
        authority_part = value.split("/", 1)[0].split("?", 1)[0].split("#", 1)[0]
        if ":" in authority_part:
            raise OpenPageRankError(
                "INVALID_PARAM",
                f"Ports, IPv6 literals, and non-http schemes are not supported: {value!r}",
                exit_code=2,
            )
        try:
            parsed = urlsplit(f"https://{value}")
        except ValueError:
            raise OpenPageRankError("INVALID_PARAM", f"Invalid domain target: {value!r}", exit_code=2) from None

    netloc = parsed.netloc
    if not netloc or "@" in netloc or parsed.username is not None or parsed.password is not None:
        raise OpenPageRankError(
            "INVALID_PARAM",
            f"Target must be a valid domain or URL without userinfo: {value!r}",
            exit_code=2,
        )
    if ":" in netloc:
        raise OpenPageRankError(
            "INVALID_PARAM",
            f"Target must not include a port or IPv6 literal: {value!r}",
            exit_code=2,
        )

    try:
        host = (parsed.hostname or "").rstrip(".").lower()
    except ValueError:
        raise OpenPageRankError("INVALID_PARAM", f"Invalid hostname in target: {value!r}", exit_code=2) from None

    if not host:
        raise OpenPageRankError("INVALID_PARAM", f"Missing hostname in target: {value!r}", exit_code=2)

    try:
        ipaddress.ip_address(host)
    except ValueError:
        pass
    else:
        raise OpenPageRankError(
            "INVALID_PARAM",
            f"IP address literals are not supported; supply a domain or hostname: {value!r}",
            exit_code=2,
        )

    try:
        host = host.encode("idna").decode("ascii")
    except UnicodeError:
        raise OpenPageRankError("INVALID_PARAM", f"Invalid IDNA hostname: {value!r}", exit_code=2) from None

    if len(host) > 253 or "." not in host:
        raise OpenPageRankError(
            "INVALID_PARAM",
            f"Target must be a valid multi-label domain or hostname: {value!r}",
            exit_code=2,
        )

    labels = host.split(".")
    if any(not label or len(label) > 63 or not _DNS_LABEL_RE.fullmatch(label) for label in labels):
        raise OpenPageRankError(
            "INVALID_PARAM",
            f"Invalid DNS label in target: {value!r}",
            exit_code=2,
        )
    if labels[-1].isdigit():
        raise OpenPageRankError(
            "INVALID_PARAM",
            f"Invalid top-level label in target: {value!r}",
            exit_code=2,
        )

    if host.startswith("www.") and host.count(".") >= 2:
        host = host[4:]
    return host


def normalize_authority_targets(raw_targets: list[str] | tuple[str, ...]) -> list[str]:
    """Normalize and deduplicate targets while preserving first-seen order."""
    if not isinstance(raw_targets, (list, tuple)) or not raw_targets:
        raise OpenPageRankError("INVALID_PARAM", "Provide at least 1 domain, hostname, or URL.", exit_code=2)
    seen: set[str] = set()
    normalized: list[str] = []
    for item in raw_targets:
        target = normalize_authority_target(item)
        if target not in seen:
            seen.add(target)
            normalized.append(target)
    if len(normalized) > MAX_DOMAINS_TOTAL:
        raise OpenPageRankError(
            "INVALID_PARAM",
            f"At most {MAX_DOMAINS_TOTAL} unique domains are allowed per run (received {len(normalized)}).",
            exit_code=2,
        )
    return normalized


def _resolve_api_key(api_key: str | None) -> str:
    resolved = (api_key if api_key is not None else os.environ.get(API_KEY_ENV, "")).strip()
    if not resolved:
        raise OpenPageRankError(
            "AUTH_REQUIRED",
            f"{API_KEY_ENV} is not set; provide your Open Page Rank API key in the environment (e.g. Doppler dotfiles/dev).",
            exit_code=1,
            operator_actions=(
                f"Create an Open Page Rank API key at https://keywordseverywhere.com/account/openpagerank and set {API_KEY_ENV} in Doppler dotfiles/dev.",
            ),
        )
    return resolved


def _header_lookup(headers: Any, name: str) -> str | None:
    if headers is None:
        return None
    if hasattr(headers, "get"):
        direct = headers.get(name)
        if direct is not None:
            return str(direct).strip()
        target_lower = name.lower()
        if hasattr(headers, "items"):
            for k, v in headers.items():
                if str(k).lower() == target_lower:
                    return str(v).strip()
    return None


def _parse_int_header(headers: Any, name: str) -> int | None:
    raw = _header_lookup(headers, name)
    if raw is None or not raw:
        return None
    try:
        return int(raw)
    except ValueError:
        return None


def _extract_quota_headers(headers: Any) -> dict[str, Any]:
    quota: dict[str, Any] = {}
    mappings = (
        ("X-Domains-Limit", "domains_limit", _parse_int_header),
        ("X-Domains-Remaining", "domains_remaining", _parse_int_header),
        ("X-Domains-Reset", "domains_reset_unix", _parse_int_header),
        ("X-RateLimit-Limit", "rate_limit", _parse_int_header),
        ("X-RateLimit-Remaining", "rate_limit_remaining", _parse_int_header),
        ("X-RateLimit-Reset", "rate_limit_reset_unix", _parse_int_header),
        ("X-OPR-Metering", "metering", _header_lookup),
    )
    for header_name, key, parser in mappings:
        val = parser(headers, header_name)
        if val is not None:
            quota[key] = val
    return quota


def _parse_error_payload(body: bytes, secret: str) -> tuple[str | None, str]:
    try:
        data = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None, ""
    if not isinstance(data, dict):
        return None, ""
    err = data.get("error")
    if isinstance(err, dict):
        err_type = err.get("type")
        err_msg = err.get("message") or ""
        return (
            str(err_type) if err_type is not None else None,
            shipglows_http.safe_message(err_msg, secret) if err_msg else "",
        )
    if isinstance(err, str):
        return None, shipglows_http.safe_message(err, secret)
    msg = data.get("message")
    if isinstance(msg, str):
        return None, shipglows_http.safe_message(msg, secret)
    return None, ""


def _map_http_error(code: int, body: bytes, secret: str) -> OpenPageRankError:
    err_type, err_msg = _parse_error_payload(body, secret)
    suffix = f": {err_msg}" if err_msg else ""
    details: dict[str, Any] = {"http_status": code}
    if err_type:
        details["provider_error_type"] = err_type

    if code == 400:
        return OpenPageRankError(
            "INVALID_PARAM",
            f"Open Page Rank rejected request (HTTP 400){suffix}.",
            exit_code=2,
            details=details,
        )
    if code == 401:
        return OpenPageRankError(
            "AUTH_REQUIRED",
            f"Open Page Rank rejected credentials (HTTP 401){suffix}.",
            exit_code=1,
            details=details,
            operator_actions=(
                f"Verify {API_KEY_ENV} in Doppler dotfiles/dev or regenerate it on https://keywordseverywhere.com/account/openpagerank.",
            ),
        )
    if code == 403:
        return OpenPageRankError(
            "PERMISSION_DENIED",
            f"Open Page Rank refused access (HTTP 403{f' {err_type}' if err_type else ''}){suffix}.",
            exit_code=1,
            details=details,
            operator_actions=(
                "Update the allowed IPv4 on https://keywordseverywhere.com/account/openpagerank "
                "(max 1 change/week), run from your registered fixed-IP host, or upgrade to a paid Keywords Everywhere plan.",
            ),
        )
    if code == 429:
        if err_type == "quota_error":
            return OpenPageRankError(
                "BUDGET_EXCEEDED",
                f"Open Page Rank monthly domain limit reached (HTTP 429){suffix}.",
                exit_code=1,
                details=details,
                operator_actions=(
                    "Monthly domain quota resets on the 1st of next month; use --cache-only for cached domains or upgrade your Keywords Everywhere plan.",
                ),
            )
        return OpenPageRankError(
            "RATE_LIMITED",
            f"Open Page Rank rate limit exceeded (HTTP 429){suffix}.",
            exit_code=1,
            details=details,
        )
    return OpenPageRankError(
        "UNAVAILABLE",
        f"Open Page Rank returned HTTP {code}{suffix}.",
        exit_code=1,
        details=details,
    )


def _request_json_with_headers(
    url: str,
    *,
    method: str = "GET",
    payload: dict[str, Any] | None = None,
    api_key: str = "",
    timeout: float = DEFAULT_TIMEOUT,
    opener: Any = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    headers = {
        "Accept": "application/json",
        "User-Agent": "ShipGlows-SEO-Audit/1.0",
    }
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    data_bytes: bytes | None = None
    if payload is not None:
        headers["Content-Type"] = "application/json"
        data_bytes = json.dumps(payload, ensure_ascii=False, allow_nan=False).encode("utf-8")

    request = Request(url, data=data_bytes, headers=headers, method=method)
    open_fn = opener or shipglows_http._open_once
    max_bytes = shipglows_http.MAX_RESPONSE_BYTES
    max_attempts = shipglows_http.MAX_ATTEMPTS

    attempt = 0
    while True:
        attempt += 1
        try:
            with open_fn(request, timeout=timeout) as response:
                body = response.read(max_bytes + 1)
                resp_headers = getattr(response, "headers", None)
            break
        except HTTPError as error:
            try:
                error_body = error.read(max_bytes + 1)
            finally:
                error.close()
            if error.code in _TRANSIENT_HTTP_CODES and attempt < max_attempts:
                err_headers = getattr(error, "headers", None)
                retry_after = shipglows_http.parse_retry_after(
                    _header_lookup(err_headers, "Retry-After")
                )
                if retry_after is not None and retry_after > shipglows_http.MAX_RETRY_AFTER:
                    raise _map_http_error(error.code, error_body, api_key) from None
                delay = retry_after if retry_after is not None else shipglows_http.backoff_delay(attempt)
                shipglows_http._sleep(delay)
                continue
            raise _map_http_error(error.code, error_body, api_key) from None
        except (URLError, TimeoutError, OSError, HTTPException) as error:
            if attempt >= max_attempts:
                detail = shipglows_http.network_error_detail(error, api_key)
                raise OpenPageRankError(
                    "NETWORK_ERROR",
                    f"Open Page Rank network request failed ({detail}) after {shipglows_http.attempts_label(attempt)}; timeout {timeout:g}s per attempt.",
                    exit_code=1,
                ) from None
            shipglows_http._sleep(shipglows_http.backoff_delay(attempt))

    if len(body) > max_bytes:
        raise OpenPageRankError(
            "UNAVAILABLE",
            f"Open Page Rank response exceeded the {max_bytes // (1024 * 1024)} MiB safety limit.",
            exit_code=1,
        )
    try:
        parsed = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise OpenPageRankError("UNAVAILABLE", "Open Page Rank returned invalid JSON.", exit_code=1) from None
    if not isinstance(parsed, dict):
        raise OpenPageRankError("UNAVAILABLE", "Open Page Rank returned an unexpected response format.", exit_code=1)
    return parsed, _extract_quota_headers(resp_headers)


def default_cache_path() -> Path:
    """Resolve the local monthly-release cache file path."""
    override = os.environ.get(CACHE_PATH_ENV, "").strip()
    if override:
        return Path(override)
    if os.name == "nt":
        local_app_data = os.environ.get("LOCALAPPDATA", "").strip()
        if local_app_data:
            return Path(local_app_data) / "ShipGlows" / "cache" / "openpagerank-v1.json"
        return Path.home() / ".shipglows" / "cache" / "openpagerank-v1.json"
    xdg_cache = os.environ.get("XDG_CACHE_HOME", "").strip()
    base = Path(xdg_cache) if xdg_cache else (Path.home() / ".cache")
    return base / "shipglows" / "openpagerank-v1.json"


def _empty_cache() -> dict[str, Any]:
    return {
        "version": 1,
        "last_as_of": None,
        "last_health_checked_at": None,
        "entries": {},
    }


def load_cache(cache_path: Path) -> dict[str, Any]:
    """Load the local OPR cache defensively; corrupt/missing files reset cleanly."""
    if not cache_path.exists() or cache_path.is_symlink():
        return _empty_cache()
    try:
        raw = cache_path.read_text(encoding="utf-8")
        data = json.loads(raw)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return _empty_cache()
    if not isinstance(data, dict) or data.get("version") != 1 or not isinstance(data.get("entries"), dict):
        return _empty_cache()
    last_checked = data.get("last_health_checked_at")
    if last_checked is not None and not isinstance(last_checked, (int, float)):
        last_checked = None
    last_as_of = data.get("last_as_of")
    if last_as_of is not None and not isinstance(last_as_of, str):
        last_as_of = None
    return {
        "version": 1,
        "last_as_of": last_as_of,
        "last_health_checked_at": float(last_checked) if last_checked is not None else None,
        "entries": dict(data["entries"]),
    }


def save_cache(cache_path: Path, payload: dict[str, Any]) -> None:
    """Persist cache atomically without following symlinks or storing secrets."""
    if cache_path.is_symlink():
        raise OpenPageRankError("LOCAL_IO_ERROR", f"Refusing symlink cache path: {cache_path}", exit_code=1)
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    if cache_path.parent.is_symlink():
        raise OpenPageRankError("LOCAL_IO_ERROR", f"Refusing symlink cache directory: {cache_path.parent}", exit_code=1)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{cache_path.name}.", suffix=".tmp", dir=cache_path.parent, text=True)
    tmp_path = Path(tmp_name)
    try:
        if os.name != "nt":
            os.chmod(tmp_path, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            json.dump(payload, handle, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_path, cache_path)
        try:
            shipglows_http.secure_private_path(cache_path, is_dir=False)
        except Exception:
            pass
    finally:
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass


def build_qualification(record: dict[str, Any]) -> dict[str, Any]:
    """Compute deterministic domain-authority tier, ~12m trend, and caveats."""
    found = bool(record.get("found"))
    raw_score = record.get("open_page_rank")
    score: float | None = float(raw_score) if isinstance(raw_score, (int, float)) and not isinstance(raw_score, bool) else None

    caveats: list[str] = []
    if not found or score is None:
        tier = "not_found"
        caveats.append("not_in_common_crawl_graph")
    elif score >= 6.0:
        tier = "high"
    elif score >= 3.5:
        tier = "medium"
    elif score >= 1.5:
        tier = "low"
    else:
        tier = "minimal_or_spam_risk"
        caveats.append("low_score_check_new_site_or_link_spam")

    trend_12m: float | None = None
    trend_direction = "unknown"
    history = record.get("history")
    if isinstance(history, list) and len(history) >= 2:
        points: list[tuple[date, float]] = []
        for point in history:
            if not isinstance(point, dict):
                continue
            raw_date = point.get("date")
            raw_val = point.get("open_page_rank")
            if not isinstance(raw_date, str) or not isinstance(raw_val, (int, float)) or isinstance(raw_val, bool):
                continue
            try:
                dt = date.fromisoformat(raw_date[:10])
            except ValueError:
                continue
            if math.isfinite(float(raw_val)):
                points.append((dt, float(raw_val)))
        points.sort(key=lambda item: item[0])
        if len(points) >= 2:
            latest_dt, latest_val = points[-1]
            first_dt, _ = points[0]
            if (latest_dt - first_dt).days >= 150:
                target_dt = latest_dt - timedelta(days=365)
                prior_points = points[:-1]
                _, ref_val = min(prior_points, key=lambda pt: (abs((pt[0] - target_dt).days), pt[0]))
                delta = round(latest_val - ref_val, 2)
                if delta == 0:
                    delta = 0.0
                trend_12m = delta
                if delta >= 0.25:
                    trend_direction = "rising"
                elif delta <= -0.25:
                    trend_direction = "falling"
                else:
                    trend_direction = "stable"

    return {
        "tier": tier,
        "trend_12m": trend_12m,
        "trend_direction": trend_direction,
        "caveats": caveats,
    }


def _strip_history(record: dict[str, Any]) -> dict[str, Any]:
    copied = deepcopy(record)
    copied.pop("history", None)
    return copied


def _extract_root_record(row: dict[str, Any], include_history: bool) -> dict[str, Any]:
    root_domain = str(row.get("domain") or "").rstrip(".").lower()
    record: dict[str, Any] = {
        "target": root_domain,
        "target_type": "domain",
        "domain": root_domain,
        "found": bool(row.get("found")),
        "open_page_rank": row.get("open_page_rank"),
        "rank": row.get("rank"),
        "referring_domains": row.get("referring_domains"),
    }
    if include_history and "history" in row:
        record["history"] = deepcopy(row["history"])
    return record


def _extract_host_record(
    host_name: str,
    root_domain: str,
    root_row: dict[str, Any],
    host_entry: dict[str, Any] | None,
    include_history: bool,
) -> dict[str, Any]:
    root_summary = {
        "domain": root_domain,
        "found": bool(root_row.get("found")),
        "open_page_rank": root_row.get("open_page_rank"),
        "rank": root_row.get("rank"),
        "referring_domains": root_row.get("referring_domains"),
    }
    if host_entry is not None:
        record: dict[str, Any] = {
            "target": host_name,
            "target_type": "subdomain",
            "domain": root_domain,
            "host": host_name,
            "found": bool(host_entry.get("found")),
            "open_page_rank": host_entry.get("open_page_rank"),
            "rank": host_entry.get("rank"),
            "referring_hosts": host_entry.get("referring_hosts"),
            "root_domain": root_summary,
        }
        if include_history and "history" in host_entry:
            record["history"] = deepcopy(host_entry["history"])
        return record

    return {
        "target": host_name,
        "target_type": "subdomain",
        "domain": root_domain,
        "host": host_name,
        "found": False,
        "open_page_rank": None,
        "rank": None,
        "referring_hosts": None,
        "root_domain": root_summary,
    }


def _match_target_in_results(
    target: str,
    by_root: dict[str, dict[str, Any]],
    by_host: dict[str, tuple[str, dict[str, Any], dict[str, Any]]],
    include_history: bool,
) -> dict[str, Any] | None:
    if target in by_host:
        root_domain, root_row, host_entry = by_host[target]
        return _extract_host_record(target, root_domain, root_row, host_entry, include_history)
    if target in by_root:
        return _extract_root_record(by_root[target], include_history)
    for root_domain, root_row in by_root.items():
        if target.endswith("." + root_domain):
            return _extract_host_record(target, root_domain, root_row, None, include_history)
    return None


def _build_cache_entry(record: dict[str, Any], as_of: str | None, has_history: bool, now: float) -> dict[str, Any]:
    return {
        "as_of": as_of,
        "has_history": bool(has_history),
        "cached_at": int(now),
        "record": deepcopy(record),
    }


def _cache_entry_matches(
    entry: Any,
    *,
    current_as_of: str | None,
    include_history: bool,
) -> bool:
    if not isinstance(entry, dict) or not isinstance(entry.get("record"), dict):
        return False
    if include_history and not entry.get("has_history"):
        return False
    if current_as_of is not None and entry.get("as_of") != current_as_of:
        return False
    return True


def check_health(*, timeout: float = DEFAULT_TIMEOUT, opener: Any = None) -> dict[str, Any]:
    """Read unauthenticated Open Page Rank service health and data release date."""
    validated_timeout = _validate_timeout(timeout)
    data, _ = _request_json_with_headers(
        OPR_HEALTH_URL,
        method="GET",
        timeout=validated_timeout,
        opener=opener,
    )
    return {
        "mode": "authority",
        "action": "health",
        "provider": "openpagerank",
        "status": data.get("status"),
        "as_of": data.get("as_of"),
        "redis": data.get("redis"),
    }


def check_usage(
    *,
    api_key: str | None = None,
    timeout: float = DEFAULT_TIMEOUT,
    opener: Any = None,
) -> dict[str, Any]:
    """Read remaining monthly Open Page Rank domain quota (consumes 0 quota)."""
    validated_timeout = _validate_timeout(timeout)
    key = _resolve_api_key(api_key)
    data, quota = _request_json_with_headers(
        OPR_USAGE_URL,
        method="GET",
        api_key=key,
        timeout=validated_timeout,
        opener=opener,
    )
    return {
        "mode": "authority",
        "action": "usage",
        "provider": "openpagerank",
        "tier": data.get("tier"),
        "monthly_domain_limit": data.get("monthly_domain_limit"),
        "domains_used": data.get("domains_used"),
        "domains_remaining": data.get("domains_remaining"),
        "resets_at": data.get("resets_at"),
        "requests_per_minute": data.get("requests_per_minute"),
        "quota_headers": quota,
    }


def lookup_authority(
    targets: list[str] | tuple[str, ...],
    *,
    include_history: bool = True,
    use_cache: bool = True,
    cache_only: bool = False,
    api_key: str | None = None,
    cache_path: Path | None = None,
    timeout: float = DEFAULT_TIMEOUT,
    opener: Any = None,
    now_fn: Callable[[], float] = time.time,
) -> dict[str, Any]:
    """Qualify domain/subdomain authority via Open Page Rank with monthly caching."""
    validated_timeout = _validate_timeout(timeout)
    if cache_only and not use_cache:
        raise OpenPageRankError(
            "INVALID_PARAM",
            "--cache-only cannot be combined with --no-cache.",
            exit_code=2,
        )

    normalized_targets = normalize_authority_targets(targets)
    resolved_cache_path = cache_path if cache_path is not None else default_cache_path()
    cache = load_cache(resolved_cache_path)
    now = float(now_fn())
    cache_dirty = False

    current_as_of: str | None = cache.get("last_as_of")
    if use_cache and not cache_only:
        last_checked = cache.get("last_health_checked_at")
        if last_checked is None or (now - float(last_checked)) >= HEALTH_TTL_SECONDS:
            try:
                health = check_health(timeout=min(validated_timeout, 10.0), opener=opener)
                if isinstance(health.get("as_of"), str) and health["as_of"]:
                    current_as_of = health["as_of"]
                    cache["last_as_of"] = current_as_of
                cache["last_health_checked_at"] = now
                cache_dirty = True
            except OpenPageRankError:
                pass

    resolved_records: dict[str, tuple[dict[str, Any], bool]] = {}
    to_fetch: list[str] = []

    if use_cache:
        for target in normalized_targets:
            entry = cache["entries"].get(target)
            if _cache_entry_matches(entry, current_as_of=current_as_of, include_history=include_history):
                rec = deepcopy(entry["record"])
                if not include_history:
                    rec = _strip_history(rec)
                resolved_records[target] = (rec, True)
            else:
                to_fetch.append(target)
    else:
        to_fetch = list(normalized_targets)

    upstream_requests = 0
    last_quota: dict[str, Any] = {}
    invalid_inputs: list[str] = []
    uncached_targets: list[str] = []

    if cache_only:
        uncached_targets = to_fetch
    elif to_fetch:
        key = _resolve_api_key(api_key)
        for start in range(0, len(to_fetch), MAX_DOMAINS_PER_REQUEST):
            batch = to_fetch[start : start + MAX_DOMAINS_PER_REQUEST]
            resp, quota = _request_json_with_headers(
                OPR_BULK_URL,
                method="POST",
                payload={"domains": batch, "include_history": bool(include_history)},
                api_key=key,
                timeout=validated_timeout,
                opener=opener,
            )
            upstream_requests += 1
            if quota:
                last_quota = quota
            resp_as_of = resp.get("as_of")
            if isinstance(resp_as_of, str) and resp_as_of:
                current_as_of = resp_as_of
                cache["last_as_of"] = resp_as_of
            cache["last_health_checked_at"] = now

            raw_invalid = resp.get("invalid")
            if isinstance(raw_invalid, list):
                invalid_inputs.extend(str(item) for item in raw_invalid)

            raw_results = resp.get("results") or []
            by_root: dict[str, dict[str, Any]] = {}
            by_host: dict[str, tuple[str, dict[str, Any], dict[str, Any]]] = {}
            if isinstance(raw_results, list):
                for row in raw_results:
                    if not isinstance(row, dict):
                        continue
                    root_domain = str(row.get("domain") or "").rstrip(".").lower()
                    if not root_domain:
                        continue
                    by_root[root_domain] = row
                    root_rec = _extract_root_record(row, include_history)
                    cache["entries"][root_domain] = _build_cache_entry(
                        root_rec, current_as_of, include_history, now
                    )
                    hosts = row.get("hosts")
                    if isinstance(hosts, list):
                        for host_entry in hosts:
                            if not isinstance(host_entry, dict):
                                continue
                            host_name = str(host_entry.get("host") or "").rstrip(".").lower()
                            if host_name:
                                by_host[host_name] = (root_domain, row, host_entry)
                                host_rec = _extract_host_record(
                                    host_name, root_domain, row, host_entry, include_history
                                )
                                cache["entries"][host_name] = _build_cache_entry(
                                    host_rec, current_as_of, include_history, now
                                )

            for target in batch:
                matched = _match_target_in_results(target, by_root, by_host, include_history)
                if matched is not None:
                    cache["entries"][target] = _build_cache_entry(
                        matched, current_as_of, include_history, now
                    )
                    resolved_records[target] = (matched, False)

            cache_dirty = True

    if cache_dirty:
        save_cache(resolved_cache_path, cache)

    results_out: list[dict[str, Any]] = []
    for target in normalized_targets:
        if target in resolved_records:
            rec, is_cached = resolved_records[target]
            item = deepcopy(rec)
            item["cached"] = is_cached
            item["qualification"] = build_qualification(item)
            results_out.append(item)

    return {
        "mode": "authority",
        "action": "lookup",
        "provider": "openpagerank",
        "as_of": current_as_of,
        "requested_count": len(normalized_targets),
        "cache_hits": sum(1 for _, cached in resolved_records.values() if cached),
        "upstream_requests": upstream_requests,
        "include_history": bool(include_history),
        "cache_only": bool(cache_only),
        "quota": last_quota,
        "methodology_note": METHODOLOGY_NOTE,
        "results": results_out,
        "uncached": uncached_targets,
        "invalid": invalid_inputs,
    }
