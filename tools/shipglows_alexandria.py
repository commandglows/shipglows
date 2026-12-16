#!/usr/bin/env python3
"""Firecrawl Alexandria: free research/law indexes, free tool discovery, and paid typed provider records.

Alexandria is Firecrawl's catalogue of data providers (package registries,
Q&A sites, app stores, retail, filings...). Discovery (`routes`, `find`) and
the `papers`, `paper`, and `gov` indexes are free. When free HTTP/browser tiers
cannot read a URL matching one of ROUTES, `shipglows-fetch` falls back to the
provider record behind the page (compact JSON, capped credits; pass
`--provider alexandria` to query it directly). Requests carry a daily
idempotency key, so the same request repeated the same UTC day replays the
first response without a new charge (shipglows-fetch sends one request per URL
for that reason).

    shipglows-alexandria papers "GLP-1 agonists and alcohol use disorder"
    shipglows-alexandria paper <paperId> --query "effect size"
    shipglows-alexandria gov "data broker registration" --jurisdiction us-ca
    shipglows-alexandria routes
    shipglows-alexandria find --url https://www.npmjs.com/package/react
    shipglows-alexandria find --query "SEC filings of a company"
    shipglows-alexandria run npmjs-com packages/get_package --options '{"name": "react"}'

For research, `shipglows-search` adds the Alexandria tools matching each query
and `shipglows-fetch` adds, for pages it read another way, the tools of their
domain that accept the URL (free, cached per host for a week).
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import quote, urlencode, urlsplit
from urllib.request import Request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from shipglows_http import (  # noqa: E402
    RETRYABLE_HTTP_CODES,
    ProviderError,
    classify_provider_error,
    load_contract_bridge,
    resolve_timeout,
    safe_message,
    secure_private_path,
    send_json,
)

SCRAPE_URL = "https://api.firecrawl.dev/v2/scrape"
PAPERS_URL = "https://api.firecrawl.dev/v2/search/research/papers"
GOV_URL = "https://api.firecrawl.dev/v2/search/gov"
API_KEY_ENV = "FIRECRAWL_API_KEY"
MAX_CREDITS_ENV = "SHIPGLOWS_ALEXANDRIA_MAX_CREDITS"
DEFAULT_MAX_CREDITS = 5
TIMEOUT_ENV = "SHIPGLOWS_ALEXANDRIA_TIMEOUT"
DEFAULT_TIMEOUT = 60.0
HINT_TIMEOUT = 12.0
MAX_CALLS = 10
TERMS_ERROR = "THIRD_PARTY_DATA_TERMS_REQUIRED"
# Bookkeeping fields that cost tokens and tell the reader nothing about the page.
NOISE_KEYS = frozenset({"observed_at_ms", "upstream_requests", "quota", "success"})
DOMAIN_CACHE = Path.home() / ".shipglows" / "cache" / "alexandria-domains.json"
DOMAIN_CACHE_TTL = 7 * 24 * 3600
MAX_HINTS = 8
_END = r"/?(?:[?#].*)?$"
_TAIL = r"(?:[/?#].*)?$"


@dataclass(frozen=True)
class Route:
    """A URL shape whose page is better read as one Alexandria record."""

    name: str
    pattern: str
    provider: str
    capability: str
    credits: int
    params: tuple[tuple[str, str], ...] = ()
    """Capability options taken from named groups of `pattern`; empty sends the page URL as `url`."""
    drop: tuple[str, ...] = ()
    """Field paths (dotted for nested ones) left out unless --full: bulky lists the page reader does not need."""
    full_options: tuple[tuple[str, object], ...] = ()
    """Extra capability options sent with --full."""
    full_capability: str = ""
    """Capability used instead with --full (for example an article's full text)."""

    def match(self, url: str):
        return re.match(self.pattern, url, re.IGNORECASE)

    def matches(self, url: str) -> bool:
        return self.match(url) is not None


# Pages where the record carries what an agent reads the page for, and the free
# HTTP path is much larger, blocked, or a JavaScript app. Each route was run
# live before it was added. Order matters: first match wins.
ROUTES: tuple[Route, ...] = (
    # Package registries
    Route("npm-version", r"^https://(?:www\.)?npmjs\.com/package/(?:@[^/?#]+/)?[^/?#]+/v/[^/?#]+" + _END,
          "npmjs-com", "packages/get_package_version", 5),
    Route("npm-package", r"^https://(?:www\.)?npmjs\.com/package/(?:@[^/?#]+/)?[^/?#]+" + _END,
          "npmjs-com", "packages/get_package", 5, full_options=(("include_readme", True),)),
    Route("pypi-project", r"^https://pypi\.org/project/[^/?#]+" + _END,
          "pypi-org", "packages/project", 5, drop=("versions", "files")),
    Route("crates-crate", r"^https://crates\.io/crates/[^/?#]+(?:/[^/?#]+)?" + _END,
          "crates-io", "packages/get_crate", 5),
    Route("docker-hub-repository", r"^https://hub\.docker\.com/(?:_|r/[^/?#]+)/[^/?#]+" + _TAIL,
          "hub-docker-com", "container-images/get_repository", 5),
    Route("huggingface-card", r"^https://(?:huggingface\.co|hf\.co)/(?:datasets/)?[^/?#]+/[^/?#]+" + _TAIL,
          "huggingface-co", "hub/card", 5),
    # Q&A and social
    Route("stackexchange-question",
          r"^https://(?:[a-z0-9-]+\.)*(?:stackoverflow\.com|stackexchange\.com|superuser\.com|serverfault\.com"
          r"|askubuntu\.com|mathoverflow\.net|stackapps\.com)/(?:questions|q)/\d+" + _TAIL,
          "stackexchange-com", "questions/question", 5, drop=("accepted_answer",)),
    Route("reddit-post", r"^https://(?:(?:www|old|new)\.)?reddit\.com/r/[^/?#]+/comments/[a-z0-9]+" + _TAIL,
          "scrapecreators", "reddit/post-comments", 1),
    Route("x-post", r"^https://(?:www\.)?(?:x|twitter)\.com/[^/?#]+/status/(?P<post_id>\d+)" + _TAIL,
          "x-com", "posts/lookup", 5, params=(("post_id", "post_id"),)),
    Route("linkedin-post", r"^https://(?:[a-z]{2,3}\.)?linkedin\.com/(?:posts|feed/update)/[^?#]+" + _TAIL,
          "scrapecreators", "linkedin/post", 1),
    # Research literature
    Route("arxiv-paper", r"^https://(?:www\.)?arxiv\.org/(?:abs|pdf|html)/[^?#]+" + _TAIL,
          "arxiv-org", "papers/get_paper", 5),
    Route("pubmed-article", r"^https://pubmed\.ncbi\.nlm\.nih\.gov/\d+" + _END,
          "pubmed-ncbi-nlm-nih-gov", "publications/article", 5, drop=("references",)),
    Route("pmc-article", r"^https://(?:pmc\.ncbi\.nlm\.nih\.gov|www\.ncbi\.nlm\.nih\.gov/pmc)/articles/PMC\d+" + _TAIL,
          "pubmed-ncbi-nlm-nih-gov", "publications/full_text", 5),
    Route("europepmc-article", r"^https://(?:www\.)?europepmc\.org/(?:article|abstract|articles)/[^?#]+" + _TAIL,
          "europepmc-org", "publications/get", 5, drop=("related",)),
    Route("nature-article", r"^https://(?:www\.)?nature\.com/articles/[^/?#]+" + _END,
          "nature-com", "papers/get_article", 5, drop=("references",), full_capability="papers/get_article_text"),
    Route("doi", r"^https://(?:dx\.)?doi\.org/10\.[^?#]+" + _TAIL,
          "doi-org", "identifiers/resolve", 5),
    Route("clinical-trial", r"^https://(?:www\.)?clinicaltrials\.gov/(?:study|ct2/show)/NCT\d{8}" + _TAIL,
          "clinicaltrials-gov", "clinical-trials/study", 5,
          drop=("record.derivedSection", "record.documentSection", "record.protocolSection.contactsLocationsModule",
                "api_url")),
    # Law, registries, security
    Route("eur-lex-act", r"^https://eur-lex\.europa\.eu/(?:legal-content/[A-Z]{2}/(?:TXT|ALL)/|LexUriServ/LexUriServ\.do)"
          r"\?[^#]*uri=CELEX(?::|%3A)[^&#]+" + r"(?:[&#].*)?$",
          "eu-institutions-law-eur-lex-official", "law/act", 5, full_capability="law/act_text"),
    Route("us-code-section", r"^https://(?:www\.)?law\.cornell\.edu/uscode/text/[^?#]+" + _TAIL,
          "law-cornell-edu", "legislation/get_us_code_section", 5),
    Route("cfr-section", r"^https://(?:www\.)?law\.cornell\.edu/cfr/text/[^?#]+" + _TAIL,
          "law-cornell-edu", "legislation/get_cfr_section", 5),
    Route("fr-company-annuaire", r"^https://annuaire-entreprises\.data\.gouv\.fr/(?:entreprise|etablissement)/[^?#]+" + _TAIL,
          "recherche-entreprises-api-gouv-fr", "companies/get_company", 5),
    Route("fr-company-inpi", r"^https://data\.inpi\.fr/entreprises/(?P<siren>\d{9})" + _TAIL,
          "data-inpi-fr", "intellectual-property-registers/get_company", 5, params=(("siren", "siren"),)),
    Route("cve-record", r"^https://(?:www\.)?cve\.org/CVERecord\?id=CVE-\d{4}-\d+" + r"(?:[&#].*)?$",
          "cve-org", "vulnerabilities/cve_record", 5),
    Route("nvd-cve", r"^https://nvd\.nist\.gov/vuln/detail/CVE-\d{4}-\d+" + _TAIL,
          "nvd-nist-gov", "vulnerabilities/cve", 5, drop=("cve.cpe_matches",)),
    # Companies and commerce
    Route("yc-company", r"^https://(?:www\.)?ycombinator\.com/companies/[^/?#]+" + _TAIL,
          "ycombinator-com", "companies/company", 5),
    Route("app-store-app", r"^https://apps\.apple\.com/(?:[a-z]{2}/)?app/(?:[^/?#]+/)?id\d+" + _END,
          "apps-apple-com", "apps/app", 5),
    Route("amazon-product", r"^https://(?:www\.)?amazon\.com/(?:[^?#]*/)?(?:dp|gp/product)/[A-Z0-9]{10}" + _TAIL,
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
    match = route.match(url)
    options: dict = ({name: match.group(group) for name, group in route.params} if route.params and match
                     else {"url": url})
    if full:
        options.update(dict(route.full_options))
    capability = route.full_capability if full and route.full_capability else route.capability
    return {"provider": route.provider, "capability": capability, "options": options}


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


def compact(value, drop: tuple[str, ...] = ()):
    """Drop empty values, bookkeeping noise, HTML twins of Markdown/text fields, and the `drop` paths.

    A path is a top-level key, or dotted keys for a nested one (`record.derivedSection`).
    """
    return _compact(value, [tuple(path.split(".")) for path in drop])


def _compact(value, paths: list[tuple[str, ...]]):
    if isinstance(value, dict):
        kept = {}
        for key, item in value.items():
            if key in NOISE_KEYS or (key,) in paths:
                continue
            if key.endswith("_html") and any(f"{key[:-5]}{suffix}" in value for suffix in ("", "_markdown", "_text")):
                continue
            item = _compact(item, [path[1:] for path in paths if len(path) > 1 and path[0] == key])
            if item not in (None, "", [], {}):
                kept[key] = item
        return kept
    if isinstance(value, list):
        return [item for item in (_compact(entry, paths) for entry in value) if item not in (None, "", [], {})]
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


def _url_pattern(about: object) -> str | None:
    """The `Pattern: ^...$` a contract documents for its url option, when Python can compile it."""
    match = re.search(r"Pattern: (\^.*?\$)", about if isinstance(about, str) else "")
    if not match:
        return None
    try:
        re.compile(match.group(1))
    except re.error:
        return None
    return match.group(1)


def _read_domain_cache() -> dict:
    try:
        data = json.loads(DOMAIN_CACHE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _write_domain_cache(host: str, entry: dict) -> None:
    cache = _read_domain_cache()
    cache[host] = entry
    try:
        DOMAIN_CACHE.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        scratch = DOMAIN_CACHE.with_name(f"{DOMAIN_CACHE.name}.{os.getpid()}.tmp")
        scratch.write_text(json.dumps(cache), encoding="utf-8")
        os.replace(scratch, DOMAIN_CACHE)
        secure_private_path(DOMAIN_CACHE, is_dir=False)
    except OSError:
        pass


def domain_tools(host: str, *, key: str, timeout: float, opener=None, now: float | None = None) -> list[dict]:
    """Tools whose provider matches `host` and that accept a page URL (free); cached per host for a week."""
    now = time.time() if now is None else now
    entry = _read_domain_cache().get(host)
    if isinstance(entry, dict) and isinstance(entry.get("tools"), list) and now - entry.get("at", 0) < DOMAIN_CACHE_TTL:
        return entry["tools"]
    page = find_tools({"urls": [f"https://{host}/"], "level": "tools", "expand": ["options"], "limit": 100},
                      key=key, timeout=timeout, opener=opener)
    tools = []
    for item in page.get("items") or []:
        if not isinstance(item, dict):
            continue
        options = {option.get("name"): option for option in item.get("options") or [] if isinstance(option, dict)}
        if "url" not in options:
            continue
        tools.append({"provider": item.get("provider"), "capability": item.get("capability"),
                      "credits": item.get("creditsCost"), "perRecord": bool(item.get("perRecord")),
                      "description": " ".join(str(item.get("description") or "").split())[:160],
                      "url_pattern": _url_pattern(options["url"].get("about"))})
    _write_domain_cache(host, {"at": now, "tools": tools})
    return tools


def url_hints(url: str, tools: list[dict]) -> list[dict]:
    """Domain tools worth running on `url`: those whose documented URL pattern matches it first."""
    ranked = []
    for tool in tools:
        pattern = tool.get("url_pattern")
        if pattern and not re.match(pattern, url, re.IGNORECASE):
            continue
        ranked.append((0 if pattern else 1, tool))
    ranked.sort(key=lambda pair: pair[0])
    return [{key: tool[key] for key in ("provider", "capability", "credits", "description") if tool.get(key) is not None}
            for _, tool in ranked[:MAX_HINTS]]


def hints_for_urls(urls: list[str], *, key: str, opener=None) -> dict:
    """Map each URL to the Alexandria tools of its domain that accept it (free, cached); errors map to []."""
    hosts = {url: (urlsplit(url).hostname or "").lower() for url in urls}

    def lookup(host):
        try:
            return domain_tools(host, key=key, timeout=HINT_TIMEOUT, opener=opener)
        except (ProviderError, AlexandriaSkipped):
            return []
    unique = sorted({host for host in hosts.values() if host})
    with ThreadPoolExecutor(max_workers=max(1, min(6, len(unique)))) as pool:
        by_host = dict(zip(unique, pool.map(lookup, unique)))
    return {url: url_hints(url, by_host.get(host, [])) for url, host in hosts.items()}


def query_tools(query: str, *, key: str, timeout: float = HINT_TIMEOUT, opener=None, limit: int = 6) -> list[dict]:
    """Alexandria tools whose data matches a research question (free semantic discovery)."""
    page = find_tools({"query": query, "level": "tools", "limit": limit, "expand": []},
                      key=key, timeout=timeout, opener=opener)
    return [{"provider": item.get("provider"), "capability": item.get("capability"),
             "credits": item.get("creditsCost"), "description": " ".join(str(item.get("description") or "").split())[:200]}
            for item in page.get("items") or [] if isinstance(item, dict) and item.get("provider")]


def index_request(url: str, *, key: str, timeout: float, params: dict | None = None, body: dict | None = None,
                  opener=None) -> dict:
    """Call a Firecrawl search index (research papers, government) and return its JSON."""
    query = {name: value for name, value in (params or {}).items() if value not in (None, "")}
    target = f"{url}?{urlencode(query, doseq=True)}" if query else url
    request = Request(target, data=json.dumps(body).encode("utf-8") if body is not None else None,
                      headers={"Accept": "application/json", "Authorization": f"Bearer {key}",
                               **({"Content-Type": "application/json"} if body is not None else {})},
                      method="POST" if body is not None else "GET")
    data = send_json(request, provider="Firecrawl index", secret=key, timeout=timeout, opener=opener,
                     http_error=lambda code, raw: _http_error(code, raw, key))
    if data.get("success") is False:
        raise ProviderError(f"Firecrawl index request failed: {safe_message(data.get('error') or 'unknown error', key)}")
    return data


def command_papers(args, opener) -> int:
    data = index_request(PAPERS_URL, key=api_key(), timeout=args.timeout, opener=opener, params={
        "query": args.query, "k": args.k, "authors": args.authors, "categories": args.categories,
        "from": args.date_from, "to": args.date_to, "sort": args.sort})
    print(json.dumps(compact({"results": data.get("results")}), ensure_ascii=False, indent=2))
    return 0


def command_paper(args, opener) -> int:
    params = {"query": args.query, "k": args.k if args.query else None}
    data = index_request(f"{PAPERS_URL}/{quote(args.paper_id, safe='')}", key=api_key(), timeout=args.timeout,
                         opener=opener, params=params)
    data.pop("success", None)
    print(json.dumps(compact(data), ensure_ascii=False, indent=2))
    return 0


def command_gov(args, opener) -> int:
    body = {"query": args.query, "k": args.k, "sources": ["gov"]}
    for name in ("jurisdiction", "domain", "court"):
        if getattr(args, name):
            body[name] = getattr(args, name)
    if args.cites:
        body["cites"] = args.cites
    data = index_request(GOV_URL, key=api_key(), timeout=args.timeout, opener=opener, body=body)
    payload = data.get("data") if isinstance(data.get("data"), dict) else {}
    print(json.dumps(compact({"results": payload.get("gov") or payload.get("web")}), ensure_ascii=False, indent=2))
    return 0


def command_routes(_args, _opener) -> int:
    print(json.dumps([{"name": route.name, "pattern": route.pattern, "provider": route.provider,
                       "capability": route.capability, "credits": route.credits,
                       **({"full_capability": route.full_capability} if route.full_capability else {}),
                       **({"drop": list(route.drop)} if route.drop else {})}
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
        prog="shipglows-alexandria", formatter_class=argparse.RawDescriptionHelpFormatter,
        description="Query Firecrawl's free research-paper and US-government indexes, discover catalogue providers\n"
                    "for free, and run paid structured sources (~640 data providers: SEC filings, company\n"
                    "registries, law, papers, clinical trials, CVEs, packages, prices, jobs, social posts...)\n"
                    "when free sources do not suffice.",
        epilog="""Needs FIRECRAWL_API_KEY: prefix commands with
  doppler run --project dotfiles --config dev --

Workflow (free tools first)
  Literature (free):  shipglows-alexandria papers "GLP-1 agonists alcohol use disorder"
                      shipglows-alexandria paper <paperId> --query "effect size"
  US law (free):      shipglows-alexandria gov "data broker registration" --jurisdiction us-ca
  1. find what exists (free):    shipglows-alexandria find --query "10-K risk factors of a company"
  2. read a tool's inputs (free): shipglows-alexandria find --provider sec-gov --detail
  3. run it (paid fallback, capped): shipglows-alexandria run sec-gov filings/sections --options '{"ticker": "AAPL", "items": ["1A"]}'

shipglows-search lists matching tools as `alexandria_tools`; shipglows-fetch reads the
URLs listed by `routes` as Alexandria records in paid fallback (or with `--provider alexandria`)
when free HTTP/browser tiers fail, and lists other pages' site tools as `alexandria_tools`.
Output is JSON on stdout; exit 2 with a reason on stderr when a call fails or is refused.
Run `shipglows-alexandria <command> --help` for each command.""")
    parser.add_argument("--timeout", type=float, help=f"network timeout in seconds (default: ${TIMEOUT_ENV}, else 60)")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("routes", help="list the URL routes shipglows-fetch sends to Alexandria as paid fallback (offline)") \
        .set_defaults(handler=command_routes)
    find = commands.add_parser(
        "find", help="free: tools matching a website, a need, or a provider",
        description="Free catalogue search. Prints {total, tools: [{provider, capability, description, "
                    "creditsCost, perRecord}]}; --detail adds each tool's options. Feed provider and "
                    "capability to `run`.",
        epilog='Examples: find --query "clinical trials for a drug"; find --url https://github.com/org/repo; '
               "find --provider pubmed-ncbi-nlm-nih-gov --detail")
    find.add_argument("--url", action="append", help="website URL whose domain has providers (repeatable)")
    find.add_argument("--query", help="natural-language description of the data needed")
    find.add_argument("--provider", action="append", help="provider id to list (repeatable)")
    find.add_argument("--limit", type=int, default=20, help="tools to return (default 20)")
    find.add_argument("--detail", action="store_true", help="include each tool's options and requiresOneOf")
    find.set_defaults(handler=command_find)
    run = commands.add_parser(
        "run", help="paid: execute one capability within the credit cap",
        description="Execute one catalogue tool. Its price is checked first (free) and the call is refused "
                    "above the cap. Prints {provider, capability, credits, records, data}; data is compacted "
                    "(empty fields and bookkeeping removed) unless --raw.",
        epilog="Get valid --options from `find --provider <provider> --detail` (requiresOneOf lists "
               "alternatives). Example: run npmjs-com packages/get_package --options '{\"name\": \"react\"}'")
    run.add_argument("provider", help="provider id from find, e.g. npmjs-com")
    run.add_argument("capability", help="capability from find, e.g. packages/get_package")
    run.add_argument("--options", help="capability options as a JSON object")
    run.add_argument("--max-credits", type=int, help=f"credit cap for this call (default: ${MAX_CREDITS_ENV}, else 5)")
    run.add_argument("--raw", action="store_true", help="print the provider payload without compaction")
    run.set_defaults(handler=command_run)
    papers = commands.add_parser(
        "papers", help="free research index: biomedical (PubMed, bioRxiv, medRxiv) and arXiv papers for a question",
        description="Ranked papers with ids (DOI, PMID, PMCID, arXiv), title, abstract and date. "
                    "Pass a paperId to `paper` for full-text passages.")
    papers.add_argument("query")
    papers.add_argument("--k", type=int, default=10, help="papers to return (default 10, max 500)")
    papers.add_argument("--authors", help="author substring filter")
    papers.add_argument("--categories", help="category filter, e.g. cs.CL")
    papers.add_argument("--from", dest="date_from", help="earliest date YYYY-MM-DD")
    papers.add_argument("--to", dest="date_to", help="latest date YYYY-MM-DD")
    papers.add_argument("--sort", choices=("relevance", "date_desc"), default="relevance")
    papers.set_defaults(handler=command_papers)
    paper = commands.add_parser(
        "paper", help="free research index: one paper's metadata, or full-text passages answering --query")
    paper.add_argument("paper_id", help="paperId or source id from `papers` (DOI, arXiv id, PMID...)")
    paper.add_argument("--query", help="question whose full-text passages to return")
    paper.add_argument("--k", type=int, default=4, help="passages to return with --query (max 50)")
    paper.set_defaults(handler=command_paper)
    gov = commands.add_parser("gov", help="free Firecrawl government index: US federal/state law, regulations, opinions")
    gov.add_argument("query")
    gov.add_argument("--k", type=int, default=10, help="results to return (default 10, max 100)")
    gov.add_argument("--jurisdiction", help="us, or us-<state> such as us-ca")
    gov.add_argument("--court", help="CourtListener court id such as scotus or ca9")
    gov.add_argument("--domain", help="keep one site, such as irs.gov")
    gov.add_argument("--cites", action="append", help="keep pages citing this law or case (repeatable)")
    gov.set_defaults(handler=command_gov)
    return parser


def _resolve_alexandria_command(argv: list[str]) -> str:
    for token in argv:
        if token in {"routes", "find", "run", "papers", "paper", "gov"}:
            return f"web.alexandria_{token}"
    return "web.alexandria"


def _legacy_main(argv: list[str] | None = None, opener=None) -> int:
    args = build_parser().parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        args.timeout = resolve_timeout(args.timeout, DEFAULT_TIMEOUT, TIMEOUT_ENV)
        return args.handler(args, opener)
    except (ProviderError, AlexandriaSkipped) as error:
        print(f"shipglows-alexandria: {error}", file=sys.stderr)
        return 2


def main(argv: list[str] | None = None, opener=None) -> int:
    bridge = load_contract_bridge()
    if bridge is not None:
        wrapped = bridge(
            "web.alexandria",
            lambda clean: _legacy_main(clean, opener=opener),
            list(sys.argv[1:] if argv is None else argv),
            command_resolver=_resolve_alexandria_command,
            error_classifier=classify_provider_error,
        )
        if wrapped is not None:
            return wrapped
    return _legacy_main(argv, opener=opener)


if __name__ == "__main__":
    raise SystemExit(main())
