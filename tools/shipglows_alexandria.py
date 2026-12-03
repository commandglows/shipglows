#!/usr/bin/env python3
"""Firecrawl Alexandria: typed provider records instead of scraped pages.

Alexandria is Firecrawl's catalogue of data providers (package registries,
Q&A sites, app stores, retail, filings...). For a URL that matches one of
ROUTES, `shipglows-fetch` asks the provider for the record behind the page:
compact JSON that is usually a fraction of the page Markdown and needs no
browser or anti-bot detour. Discovery (`routes`, `find`) is free; each executed
capability costs its listed credits, capped by SHIPGLOWS_ALEXANDRIA_MAX_CREDITS
(default 5, 0 disables execution). Requests carry a daily idempotency key, so
the same request repeated the same UTC day replays the first response without
a new charge (shipglows-fetch sends one request per URL for that reason).

    shipglows-alexandria routes
    shipglows-alexandria find --url https://www.npmjs.com/package/react
    shipglows-alexandria find --query "SEC filings of a company"
    shipglows-alexandria run npmjs-com packages/get_package --options '{"name": "react"}'
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
import os
import re
import sys
from urllib.request import Request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from shipglows_http import (  # noqa: E402
    RETRYABLE_HTTP_CODES,
    ProviderError,
    resolve_timeout,
    safe_message,
    send_json,
)

SCRAPE_URL = "https://api.firecrawl.dev/v2/scrape"
API_KEY_ENV = "FIRECRAWL_API_KEY"
MAX_CREDITS_ENV = "SHIPGLOWS_ALEXANDRIA_MAX_CREDITS"
DEFAULT_MAX_CREDITS = 5
TIMEOUT_ENV = "SHIPGLOWS_ALEXANDRIA_TIMEOUT"
DEFAULT_TIMEOUT = 60.0
MAX_CALLS = 10
TERMS_ERROR = "THIRD_PARTY_DATA_TERMS_REQUIRED"
# Bookkeeping fields that cost tokens and tell the reader nothing about the page.
NOISE_KEYS = frozenset({"observed_at_ms", "upstream_requests", "quota"})
_ANY_QUERY = r"/?(?:[?#].*)?$"


@dataclass(frozen=True)
class Route:
    """A URL shape whose page is better read as one Alexandria record."""

    name: str
    pattern: str
    provider: str
    capability: str
    credits: int
    drop: tuple[str, ...] = ()
    """Top-level fields left out unless --full (bulky history the page summary does not need)."""
    full_options: tuple[tuple[str, object], ...] = ()
    """Extra capability options sent with --full."""

    def matches(self, url: str) -> bool:
        return re.match(self.pattern, url, re.IGNORECASE) is not None


# Only pages where the record carries what an agent reads the page for, and the
# free HTTP path is either much larger or blocked. Order matters: first match wins.
ROUTES: tuple[Route, ...] = (
    Route("npm-version", r"^https://(?:www\.)?npmjs\.com/package/(?:@[^/?#]+/)?[^/?#]+/v/[^/?#]+" + _ANY_QUERY,
          "npmjs-com", "packages/get_package_version", 5),
    Route("npm-package", r"^https://(?:www\.)?npmjs\.com/package/(?:@[^/?#]+/)?[^/?#]+" + _ANY_QUERY,
          "npmjs-com", "packages/get_package", 5, full_options=(("include_readme", True),)),
    Route("pypi-project", r"^https://pypi\.org/project/[^/?#]+" + _ANY_QUERY,
          "pypi-org", "packages/project", 5, drop=("versions", "files")),
    Route("crates-crate", r"^https://crates\.io/crates/[^/?#]+(?:/[^/?#]+)?" + _ANY_QUERY,
          "crates-io", "packages/get_crate", 5),
    Route("stackexchange-question",
          r"^https://(?:[a-z0-9-]+\.)*(?:stackoverflow\.com|stackexchange\.com|superuser\.com|serverfault\.com"
          r"|askubuntu\.com|mathoverflow\.net|stackapps\.com)/(?:questions|q)/\d+(?:[/?#].*)?$",
          "stackexchange-com", "questions/question", 5, drop=("accepted_answer",)),
    Route("app-store-app", r"^https://apps\.apple\.com/(?:[a-z]{2}/)?app/(?:[^/?#]+/)?id\d+" + _ANY_QUERY,
          "apps-apple-com", "apps/app", 5),
    Route("amazon-product", r"^https://(?:www\.)?amazon\.com/(?:[^?#]*/)?(?:dp|gp/product)/[A-Z0-9]{10}(?:[/?#].*)?$",
          "amazon-com", "products/product", 5),
)


class AlexandriaSkipped(RuntimeError):
    """Alexandria cannot serve this request; the caller tries its next provider."""


def route_for(url: str) -> Route | None:
    return next((route for route in ROUTES if route.matches(url)), None)


def max_credits() -> int:
    raw = os.environ.get(MAX_CREDITS_ENV, "").strip()
    if not raw:
        return DEFAULT_MAX_CREDITS
    try:
        value = int(raw)
    except ValueError:
        raise ProviderError(f"{MAX_CREDITS_ENV} must be a whole number of credits.") from None
    if value < 0:
        raise ProviderError(f"{MAX_CREDITS_ENV} must be 0 or more.")
    return value


def api_key() -> str:
    key = os.environ.get(API_KEY_ENV, "").strip()
    if not key:
        raise AlexandriaSkipped(f"{API_KEY_ENV} is not set")
    return key


def request_id(calls: list[dict], today: str | None = None) -> str:
    """Daily idempotency key: the same calls on the same UTC day replay the first response."""
    day = today or datetime.now(timezone.utc).strftime("%Y-%m-%d")
    digest = hashlib.sha256((day + json.dumps(calls, sort_keys=True)).encode("utf-8")).hexdigest()
    return f"sg-{digest[:40]}"


def route_call(url: str, route: Route, full: bool = False) -> dict:
    options: dict = {"url": url}
    if full:
        options.update(dict(route.full_options))
    return {"provider": route.provider, "capability": route.capability, "options": options}


def _http_error(code: int, body: bytes, secret: str) -> str:
    known = {401: "Firecrawl HTTP 401: invalid API key", 402: "Firecrawl HTTP 402: credits exhausted",
             403: "Firecrawl HTTP 403: Alexandria is not enabled for this team",
             429: "Firecrawl HTTP 429: rate limited"}
    if code in known:
        return known[code]
    try:
        detail = json.loads(body.decode("utf-8", "replace")).get("error")
    except (ValueError, AttributeError):
        detail = None
    return f"Firecrawl HTTP {code}" + (f": {safe_message(detail, secret)}" if detail else "")


def execute(calls: list[dict], *, key: str, timeout: float, opener=None,
            retry_codes: frozenset[int] = RETRYABLE_HTTP_CODES) -> list[dict]:
    """Run 1-10 Alexandria calls in one request; return one result per call, in order."""
    if not 1 <= len(calls) <= MAX_CALLS:
        raise ProviderError(f"Alexandria takes 1 to {MAX_CALLS} calls per request.")
    request = Request(
        SCRAPE_URL,
        data=json.dumps({"alexandria": calls, "timeout": int(timeout * 1000)}).encode("utf-8"),
        headers={"Accept": "application/json", "Content-Type": "application/json",
                 "Authorization": f"Bearer {key}", "x-request-id": request_id(calls)},
        method="POST",
    )
    # The request id makes a retry replay the first execution instead of paying twice.
    data = send_json(request, provider="Alexandria", secret=key, timeout=timeout + 5, opener=opener,
                     retry_codes=retry_codes, http_error=lambda code, body: _http_error(code, body, key))
    payload = data.get("data") if isinstance(data.get("data"), dict) else {}
    results = payload.get("alexandria")
    if data.get("success") is False or not isinstance(results, list) or len(results) != len(calls):
        reason = safe_message(data.get("error") or "unexpected response shape", key)
        raise ProviderError(f"Alexandria request failed: {reason}")
    return [item if isinstance(item, dict) else {"error": {"code": "INVALID", "message": "not an object"}}
            for item in results]


def result_error(item: dict, secret: str = "") -> str | None:
    """Return a readable error for a failed call, or None when it succeeded."""
    error = item.get("error")
    if not error:
        return None if "data" in item else "Alexandria returned no data"
    if not isinstance(error, dict):
        return f"Alexandria error: {safe_message(error, secret)}"
    code = error.get("code") or "ERROR"
    message = f"Alexandria {code}: {safe_message(error.get('message') or '', secret)}"
    action = error.get("requiresAction") or item.get("requiresAction")
    if code == TERMS_ERROR and isinstance(action, dict) and action.get("url"):
        message += f" (an org admin must accept the provider terms at {action['url']})"
    return message


def compact(value, drop: tuple[str, ...] = (), _top: bool = True):
    """Drop empty values, bookkeeping noise and HTML twins of Markdown/text fields."""
    if isinstance(value, dict):
        kept = {}
        for key, item in value.items():
            if key in NOISE_KEYS or (_top and key in drop):
                continue
            if key.endswith("_html") and any(f"{key[:-5]}{suffix}" in value for suffix in ("_markdown", "_text")):
                continue
            item = compact(item, drop, _top=False)
            if item not in (None, "", [], {}):
                kept[key] = item
        return kept
    if isinstance(value, list):
        return [item for item in (compact(entry, drop, _top=False) for entry in value) if item not in (None, "", [], {})]
    return value


def record_title(data, fallback: str) -> str:
    """Best human title of a record: its own name/title, else a nested one, else the fallback."""
    if isinstance(data, dict):
        for key in ("title", "name", "full_name", "trackName"):
            if isinstance(data.get(key), str) and data[key].strip():
                return data[key].strip()
        for item in data.values():
            if isinstance(item, dict):
                for key in ("title", "name", "full_name", "trackName"):
                    if isinstance(item.get(key), str) and item[key].strip():
                        return item[key].strip()
    return fallback


def record_page(item: dict, route: Route, full: bool) -> dict:
    """Turn one successful result into a shipglows-fetch page: compact JSON as the Markdown body."""
    data = compact(item.get("data"), () if full else route.drop)
    if data in (None, "", [], {}):
        raise ProviderError("Alexandria returned an empty record.")
    text = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    return {"title": record_title(data, f"{route.provider}/{route.capability}"),
            "markdown": f"Alexandria {route.provider}/{route.capability} record (JSON):\n{text}",
            "credits": item.get("creditsCost")}


def find_tools(options: dict, *, key: str, timeout: float, opener=None) -> dict:
    """Free catalogue lookup (Find Tools); returns its FindToolsData page."""
    item = execute([{"provider": "firecrawl", "capability": "find-tools", "options": options}],
                   key=key, timeout=timeout, opener=opener)[0]
    error = result_error(item, key)
    if error:
        raise ProviderError(error)
    return item.get("data") if isinstance(item.get("data"), dict) else {}


def tool_summary(tool: dict, detail: bool) -> dict:
    summary = {key: tool[key] for key in ("provider", "capability", "description", "creditsCost", "perRecord")
               if key in tool}
    if detail:
        options = tool.get("options")
        if isinstance(options, list):
            summary["options"] = {option.get("name"): option.get("about", option.get("type"))
                                  for option in options if isinstance(option, dict)}
        if tool.get("requiresOneOf"):
            summary["requiresOneOf"] = tool["requiresOneOf"]
    return summary


def command_routes(_args, _opener) -> int:
    print(json.dumps([{"name": route.name, "pattern": route.pattern, "provider": route.provider,
                       "capability": route.capability, "credits": route.credits, "drop": list(route.drop)}
                      for route in ROUTES], indent=2))
    return 0


def command_find(args, opener) -> int:
    if not (args.url or args.query or args.provider):
        raise ProviderError("give --url, --query or --provider")
    options: dict = {"level": "tools", "limit": args.limit, "expand": ["options"] if args.detail else []}
    if args.url:
        options["urls"] = args.url
    if args.query:
        options["query"] = args.query
    if args.provider:
        options["providers"] = args.provider
    page = find_tools(options, key=api_key(), timeout=args.timeout, opener=opener)
    tools = [tool_summary(item, args.detail) for item in page.get("items") or [] if isinstance(item, dict)]
    print(json.dumps({"total": page.get("total"), "tools": tools}, ensure_ascii=False, indent=2))
    return 0


def command_run(args, opener) -> int:
    try:
        options = json.loads(args.options) if args.options else {}
    except ValueError:
        raise ProviderError("--options must be a JSON object") from None
    if not isinstance(options, dict):
        raise ProviderError("--options must be a JSON object")
    key = api_key()
    cap = args.max_credits if args.max_credits is not None else max_credits()
    page = find_tools({"providers": [args.provider], "capabilities": [args.capability], "level": "tools", "expand": []},
                      key=key, timeout=args.timeout, opener=opener)
    tool = next((item for item in page.get("items") or [] if isinstance(item, dict)
                 and item.get("provider") == args.provider and item.get("capability") == args.capability), None)
    if tool is None:
        raise ProviderError(f"no Alexandria tool {args.provider}/{args.capability}; see `shipglows-alexandria find`")
    cost = tool.get("creditsCost")
    if not isinstance(cost, int):
        raise ProviderError("the catalogue did not give this tool's price; refusing to run it unpriced")
    if tool.get("perRecord") and args.max_credits is None:
        raise ProviderError(f"{cost} credits per record: pass --max-credits explicitly to accept a per-record price")
    if cost > cap:
        raise ProviderError(f"{args.provider}/{args.capability} costs {cost} credits, above the cap of {cap} "
                            f"({MAX_CREDITS_ENV} or --max-credits)")
    item = execute([{"provider": args.provider, "capability": args.capability, "options": options}],
                   key=key, timeout=args.timeout, opener=opener)[0]
    error = result_error(item, key)
    if error:
        raise ProviderError(error)
    data = item.get("data") if args.raw else compact(item.get("data"))
    print(json.dumps({"provider": args.provider, "capability": args.capability, "credits": item.get("creditsCost"),
                      "records": item.get("records"), "data": data}, ensure_ascii=False, indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="shipglows-alexandria",
        description="Firecrawl Alexandria data providers: free discovery, capped paid execution. "
                    "shipglows-fetch uses the routes automatically.")
    parser.add_argument("--timeout", type=float, help=f"network timeout in seconds (default: ${TIMEOUT_ENV}, else 60)")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("routes", help="list the URL routes shipglows-fetch sends to Alexandria (offline)") \
        .set_defaults(handler=command_routes)
    find = commands.add_parser("find", help="free: tools matching a website, a need, or a provider")
    find.add_argument("--url", action="append", help="website URL whose domain has providers (repeatable)")
    find.add_argument("--query", help="natural-language description of the data needed")
    find.add_argument("--provider", action="append", help="provider id to list (repeatable)")
    find.add_argument("--limit", type=int, default=20)
    find.add_argument("--detail", action="store_true", help="include each tool's options and requiresOneOf")
    find.set_defaults(handler=command_find)
    run = commands.add_parser("run", help="paid: execute one capability within the credit cap")
    run.add_argument("provider")
    run.add_argument("capability")
    run.add_argument("--options", help="capability options as a JSON object")
    run.add_argument("--max-credits", type=int, help=f"credit cap for this call (default: ${MAX_CREDITS_ENV}, else 5)")
    run.add_argument("--raw", action="store_true", help="print the provider payload without compaction")
    run.set_defaults(handler=command_run)
    return parser


def main(argv: list[str] | None = None, opener=None) -> int:
    args = build_parser().parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        args.timeout = resolve_timeout(args.timeout, DEFAULT_TIMEOUT, TIMEOUT_ENV)
        return args.handler(args, opener)
    except (ProviderError, AlexandriaSkipped) as error:
        print(f"shipglows-alexandria: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
