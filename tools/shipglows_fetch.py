#!/usr/bin/env python3
"""Read public pages as Markdown with free-first provider fallback: plain HTTP, agent-browser, local Crawl4AI, then paid Alexandria records, DeepSeek, Firecrawl, and Parallel.

Plain HTTP reads static HTML and RSS/Atom feeds without a browser in a fraction
of a second; a JavaScript app shell, an HTTP error or a non-HTML/non-feed
answer moves the URL to the agent-browser Chrome (no Docker; skipped when the
CLI is not installed), then to the Crawl4AI browser. A YouTube video page is
read without cookies from its embedded player data plus yt-dlp subtitles (with
optional Groq/OpenAI Whisper audio transcription fallback when subtitles are
absent). When free tiers cannot read a routed URL (npm, PyPI, crates.io, Stack
Exchange questions, papers, clinical trials, EUR-Lex/US law, registries, Reddit/X/
LinkedIn posts, App Store apps, Amazon products), Firecrawl Alexandria supplies
the structured record behind the page as compact JSON (capped credits, see
shipglows_alexandria; pass `--provider alexandria` to query it directly),
before DeepSeek, Firecrawl, and Parallel. Each URL goes through the cascade on
its own; a stopped local stack, a missing key, exhausted credits, a network
error or an empty page moves to the next provider. Exit 3 means at least one
URL failed every provider: use the agent's native fetch for it.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
import shutil
import subprocess
import sys
import uuid
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin
from urllib.request import HTTPRedirectHandler, Request, build_opener

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from shipglows_feed import feed_to_markdown, is_feed_content_type, looks_like_feed  # noqa: E402
from shipglows_html import filter_by_query, html_to_markdown, looks_like_js_shell  # noqa: E402
from shipglows_http import (  # noqa: E402
    GATEWAY_HTTP_CODES,
    RETRYABLE_HTTP_CODES,
    ProviderError,
    classify_provider_error,
    load_contract_bridge,
    resolve_timeout,
    safe_message,
    send_json,
)
import shipglows_alexandria as alexandria  # noqa: E402
import shipglows_browse as browse  # noqa: E402
from shipglows_parallel import ParallelError, normalize_public_url, request_extract  # noqa: E402
from shipglows_scraping import CRAWL4AI_URL, autostart_in_background, crawl4ai_token  # noqa: E402
from shipglows_youtube import (  # noqa: E402
    LANGS_ENV,
    TRANSCRIBE_ENV,
    extract_video_id,
    fetch_youtube,
)

FIRECRAWL_SCRAPE_URL = "https://api.firecrawl.dev/v2/scrape"
DEEPSEEK_FETCH_URL = "https://api.deepseek.com/v1/tools/fetch"
PROVIDERS = ("http", "agent-browser", "crawl4ai", "alexandria", "deepseek", "firecrawl", "parallel")
ALEXANDRIA_ENV = "SHIPGLOWS_FETCH_ALEXANDRIA"
HINTS_ENV = "SHIPGLOWS_FETCH_ALEXANDRIA_HINTS"
ALEXANDRIA_MAX_WORKERS = 3
BROWSER_ENV = "SHIPGLOWS_FETCH_BROWSER"
BROWSER_BINARY = "agent-browser"
BROWSER_MAX_WORKERS = 3
BROWSER_CLOSE_TIMEOUT = 15.0
HTTP_ENV = "SHIPGLOWS_FETCH_HTTP"
HTTP_MAX_TIMEOUT = 15.0
HTTP_MAX_BYTES = 5_000_000
HTTP_USER_AGENT = "Mozilla/5.0 (compatible; ShipGlows-fetch/1.0)"
HTTP_ACCEPT = "text/html,application/xhtml+xml,application/rss+xml,application/atom+xml,application/xml;q=0.9,text/xml;q=0.8"
# /crawl returns each page's raw and cleaned HTML next to the Markdown; the loopback service is trusted.
CRAWL4AI_MAX_BYTES = 64 * 1024 * 1024
EXIT_ALL_FAILED = 3
TIMEOUT_ENV = "SHIPGLOWS_FETCH_TIMEOUT"
# Credit-billed providers; `--no-paid` or SHIPGLOWS_FETCH_PAID=off keeps the cascade on the free tiers only (Kernel cloud browser is also skipped in agent_browser_batch).
PAID_ENV = "SHIPGLOWS_FETCH_PAID"
PAID_PROVIDERS = ("alexandria", "deepseek", "firecrawl", "parallel")
PAID_SKIP_REASON = f"paid provider disabled (--no-paid or {PAID_ENV}=off)"
DEFAULT_TIMEOUT = 60.0
DEFAULT_MAX_CHARS = 40000


class ProviderSkipped(RuntimeError):
    """The provider cannot serve this request; try the next one."""


def require_markdown(provider: str, markdown: object) -> str:
    if not isinstance(markdown, str) or not markdown.strip():
        raise ProviderError(f"{provider} returned an empty page.")
    return markdown


_SENSITIVE_REDIRECT_HEADERS = frozenset({"authorization", "cookie", "proxy-authorization"})


class _SafePublicRedirectHandler(HTTPRedirectHandler):
    """Block redirects to non-public targets and strip sensitive headers across hops."""

    max_redirections = 5

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        target = urljoin(req.full_url, newurl)
        try:
            normalize_public_url(target)
        except argparse.ArgumentTypeError as error:
            raise URLError(f"redirect to non-public URL blocked: {error}") from None
        redirected = super().redirect_request(req, fp, code, msg, headers, target)
        if redirected is not None:
            for mapping in (redirected.headers, redirected.unredirected_hdrs):
                for header_name in [key for key in mapping if key.lower() in _SENSITIVE_REDIRECT_HEADERS]:
                    mapping.pop(header_name, None)
        return redirected


_SAFE_HTTP_OPENER = build_opener(_SafePublicRedirectHandler())


def _read_http_body(url: str, timeout: float, opener=None) -> tuple[str, str]:
    request = Request(url, headers={"User-Agent": HTTP_USER_AGENT, "Accept": HTTP_ACCEPT})
    try:
        with (opener or _SAFE_HTTP_OPENER.open)(request, timeout=min(timeout, HTTP_MAX_TIMEOUT)) as response:
            headers = getattr(response, "headers", None)
            content_type = headers.get("Content-Type", "") if headers is not None else "text/html"
            charset = headers.get_content_charset() if headers is not None and hasattr(headers, "get_content_charset") else None
            media_type = content_type.split(";", 1)[0].strip().lower()
            is_html = "html" in content_type.lower()
            is_feed_candidate = is_feed_content_type(content_type) or media_type == "text/plain"
            if not is_html and not is_feed_candidate:
                raise ProviderSkipped(f"not an HTML page ({media_type or 'unknown type'})")
            body = response.read(HTTP_MAX_BYTES).decode(charset or "utf-8", "replace")
            return content_type, body
    except HTTPError as error:
        code = error.code
        error.close()
        raise ProviderError(f"HTTP {code}") from None
    except (URLError, TimeoutError, OSError, LookupError) as error:
        raise ProviderError(f"network error ({type(error).__name__})") from None


def alexandria_batch(urls: list[str], args: argparse.Namespace, opener=None) -> dict:
    """Read every routed URL from Alexandria; map each URL to a record page or the exception to report.

    One request per URL, run in parallel: each carries its own daily idempotency
    key, so a URL read again the same day replays for free whatever it is batched with.
    """
    if os.environ.get(ALEXANDRIA_ENV, "").strip().lower() == "off":
        return dict.fromkeys(urls, ProviderSkipped(f"{ALEXANDRIA_ENV} is off"))
    results: dict = {}
    routed: list[tuple[str, alexandria.Route]] = []
    try:
        cap = alexandria.max_credits()
    except ProviderError as error:
        return dict.fromkeys(urls, error)
    for url in urls:
        route = alexandria.route_for(url)
        if route is None:
            results[url] = ProviderSkipped("no Alexandria route for this URL")
        elif route.credits > cap:
            results[url] = ProviderSkipped(f"{route.provider}/{route.capability} costs {route.credits} credits, "
                                           f"above {alexandria.MAX_CREDITS_ENV}={cap}")
        else:
            routed.append((url, route))
    if not routed:
        return results
    try:
        key = alexandria.api_key()
    except alexandria.AlexandriaSkipped as reason:
        return {**results, **dict.fromkeys((url for url, _ in routed), ProviderSkipped(str(reason)))}
    # Firecrawl limits concurrent requests per team: few workers, and a 429 is retried
    # (the idempotency key makes a retry replay rather than pay twice).

    def attempt(pair):
        url, route = pair
        try:
            item = alexandria.execute([alexandria.route_call(url, route, full=args.full)], key=key,
                                      timeout=args.timeout, opener=opener)[0]
            error = alexandria.result_error(item, key)
            return ProviderError(error) if error else alexandria.record_page(item, route, args.full)
        except ProviderError as error:
            return error
    with ThreadPoolExecutor(max_workers=min(ALEXANDRIA_MAX_WORKERS, len(routed))) as pool:
        results.update(zip((url for url, _ in routed), pool.map(attempt, routed)))
    return results


def start_alexandria_hints(urls: list[str], args: argparse.Namespace, opener=None):
    """Look up, in the background, the Alexandria tools of each unrouted URL's domain (free, cached).

    Returns (pool, future) or (None, None) when hints are off, the key is missing
    or every URL already has a route.
    """
    if (args.provider != "auto" or os.environ.get(ALEXANDRIA_ENV, "").strip().lower() == "off"
            or os.environ.get(HINTS_ENV, "").strip().lower() == "off"):
        return None, None
    unrouted = [url for url in urls if alexandria.route_for(url) is None]
    try:
        key = alexandria.api_key()
    except alexandria.AlexandriaSkipped:
        return None, None
    if not unrouted:
        return None, None
    pool = ThreadPoolExecutor(max_workers=1)
    return pool, pool.submit(alexandria.hints_for_urls, unrouted, key=key, opener=opener)


def fetch_http(url: str, args: argparse.Namespace, opener=None) -> dict:
    if os.environ.get(HTTP_ENV, "").strip().lower() == "off":
        raise ProviderSkipped(f"{HTTP_ENV} is off")

    if extract_video_id(url) is not None:
        html: str | None = None
        http_error: ProviderError | None = None
        try:
            content_type, body = _read_http_body(url, args.timeout, opener=opener)
            if "html" in content_type.lower():
                html = body
        except ProviderSkipped:
            pass
        except ProviderError as error:
            http_error = error
        video = fetch_youtube(
            url,
            html=html,
            timeout=args.timeout,
            transcribe=getattr(args, "transcribe", None),
            lang=getattr(args, "lang", None),
            opener=opener,
        )
        if video is not None:
            markdown = video["markdown"]
            if args.query and not args.full:
                markdown = filter_by_query(markdown, args.query)
            return {"title": video["title"], "markdown": require_markdown("HTTP", markdown)}
        if http_error is not None:
            raise http_error
        if html is None:
            raise ProviderError("YouTube page could not be read")
    else:
        content_type, body = _read_http_body(url, args.timeout, opener=opener)

    media_type = content_type.split(";", 1)[0].strip().lower()
    if is_feed_content_type(content_type) or (media_type == "text/plain" and looks_like_feed(body)) or ("html" in content_type.lower() and looks_like_feed(body)):
        feed = feed_to_markdown(body, url, full=args.full)
        if feed is not None:
            title, markdown = feed
            if args.query and not args.full:
                markdown = filter_by_query(markdown, args.query)
            return {"title": title, "markdown": require_markdown("HTTP", markdown)}
        if not ("html" in content_type.lower()):
            raise ProviderSkipped(f"not an HTML page ({media_type or 'unknown type'})")
    elif "html" not in content_type.lower():
        raise ProviderSkipped(f"not an HTML page ({media_type or 'unknown type'})")

    title, markdown = html_to_markdown(body, url, full=args.full)
    if looks_like_js_shell(body, markdown):
        raise ProviderError("the static HTML is a JavaScript shell; a browser must render it")
    if args.query and not args.full:
        markdown = filter_by_query(markdown, args.query)
    return {"title": title, "markdown": require_markdown("HTTP", markdown)}


def fetch_http_all(urls: list[str], args: argparse.Namespace, opener=None) -> dict:
    """Read every URL over plain HTTP in parallel; map each URL to a page or the exception to report."""
    def attempt(url):
        try:
            return fetch_http(url, args, opener=opener)
        except (ProviderError, ProviderSkipped) as error:
            return error
    with ThreadPoolExecutor(max_workers=min(8, len(urls))) as pool:
        return dict(zip(urls, pool.map(attempt, urls)))


def agent_browser_env(timeout: float) -> dict[str, str]:
    """Build a throwaway agent-browser environment (Kernel cloud support, no persistent cloud profile)."""
    env = browse.build_environment(os.environ)
    env.pop(browse.KERNEL_PROFILE_ENV, None)
    env.pop(browse.KERNEL_PROFILE_SAVE_ENV, None)
    if (
        browse.resolve_provider([], os.environ) == browse.KERNEL_PROVIDER
        and not os.environ.get(browse.KERNEL_TIMEOUT_ENV, "").strip()
    ):
        env[browse.KERNEL_TIMEOUT_ENV] = str(max(int(timeout) + 30, 60))
    return env


def agent_browser_run(binary: str, session: str, argv: list[str], timeout: float) -> dict:
    """Run one agent-browser command in an isolated session; return its `data` or raise ProviderError."""
    secret = os.environ.get(browse.KERNEL_API_KEY_ENV, "")
    try:
        done = subprocess.run([binary, "--session", session, *argv, "--json"], capture_output=True, timeout=timeout,
                              check=False, stdin=subprocess.DEVNULL, env=agent_browser_env(timeout))
    except subprocess.TimeoutExpired:
        raise ProviderError(f"agent-browser timed out after {timeout:g}s") from None
    except OSError as error:
        raise ProviderError(f"agent-browser could not start ({type(error).__name__})") from None
    try:
        payload = json.loads(done.stdout.decode("utf-8", "replace"))
    except ValueError:
        detail = done.stderr.decode("utf-8", "replace").strip()[:200] or f"exit {done.returncode}"
        raise ProviderError(f"agent-browser returned no JSON: {safe_message(detail, secret)}") from None
    if not isinstance(payload, dict) or payload.get("success") is not True:
        error = payload.get("error") if isinstance(payload, dict) else None
        message = error.get("message") if isinstance(error, dict) else error
        raise ProviderError(f"agent-browser failed: {safe_message(str(message or 'unknown error')[:200], secret)}")
    return payload.get("data") if isinstance(payload, dict) and isinstance(payload.get("data"), dict) else {}


def fetch_agent_browser(url: str, args: argparse.Namespace, binary: str) -> dict:
    """Render the page in a throwaway agent-browser session (own Chrome, cookies and storage), then read its text."""
    session = f"sgfetch-{os.getpid()}-{uuid.uuid4().hex[:8]}"
    try:
        opened = agent_browser_run(binary, session, ["open", url], args.timeout)
        read = agent_browser_run(binary, session, ["read"], args.timeout)
    finally:
        try:
            agent_browser_run(binary, session, ["close"], BROWSER_CLOSE_TIMEOUT)
        except ProviderError:
            pass
    text = read.get("content")
    if args.query and not args.full and isinstance(text, str):
        text = filter_by_query(text, args.query)
    title = opened.get("title")
    return {"title": title if isinstance(title, str) else "", "markdown": require_markdown("agent-browser", text)}


def agent_browser_batch(urls: list[str], args: argparse.Namespace) -> dict:
    """Render every URL in its own session (a few at a time); map each URL to a page or the exception to report."""
    if os.environ.get(BROWSER_ENV, "").strip().lower() == "off":
        return dict.fromkeys(urls, ProviderSkipped(f"{BROWSER_ENV} is off"))
    provider = browse.resolve_provider([], os.environ)
    if provider == browse.KERNEL_PROVIDER and getattr(args, "no_paid", False):
        return dict.fromkeys(urls, ProviderSkipped(PAID_SKIP_REASON))
    binary = shutil.which(BROWSER_BINARY)
    if not binary:
        return dict.fromkeys(urls, ProviderSkipped("agent-browser is not installed; run `npm i -g agent-browser && agent-browser install`"))
    if provider == browse.KERNEL_PROVIDER and not os.environ.get(browse.KERNEL_API_KEY_ENV, "").strip():
        return dict.fromkeys(urls, ProviderSkipped("KERNEL_API_KEY is missing for agent-browser provider 'kernel'"))

    def attempt(url):
        try:
            return fetch_agent_browser(url, args, binary)
        except ProviderError as error:
            return error
    with ThreadPoolExecutor(max_workers=min(BROWSER_MAX_WORKERS, len(urls))) as pool:
        return dict(zip(urls, pool.map(attempt, urls)))


def crawl4ai_payload(urls: list[str], args: argparse.Namespace) -> dict:
    params = {
        "cache_mode": "bypass",
        "remove_overlay_elements": True,
        # Leave headroom under the HTTP timeout so a slow page reports its own error.
        "page_timeout": int(max(args.timeout - 5, 5) * 1000),
    }
    if not args.full:
        params["excluded_tags"] = ["nav", "footer", "header", "aside"]
        content_filter = ({"type": "BM25ContentFilter", "params": {"user_query": args.query}} if args.query
                          else {"type": "PruningContentFilter", "params": {}})
        params["markdown_generator"] = {"type": "DefaultMarkdownGenerator", "params": {"content_filter": content_filter}}
    return {"urls": urls, "crawler_config": {"type": "CrawlerRunConfig", "params": params}}


def crawl4ai_page(item: dict, args: argparse.Namespace, token: str) -> dict:
    status = item.get("status_code")
    if item.get("success") is False or (isinstance(status, int) and status >= 400):
        reason = safe_message(item.get("error_message") or "unknown error", token)
        raise ProviderError(f"Crawl4AI could not read the page (HTTP {status}): {reason}")
    markdown = item.get("markdown") if isinstance(item.get("markdown"), dict) else {}
    raw = markdown.get("raw_markdown")
    fit = markdown.get("fit_markdown")
    # A query filter can drop everything on an off-topic page; the whole page beats nothing.
    text = raw if args.full or not isinstance(fit, str) or not fit.strip() else fit
    metadata = item.get("metadata") if isinstance(item.get("metadata"), dict) else {}
    title = metadata.get("title")
    return {"title": title if isinstance(title, str) else "", "markdown": require_markdown("Crawl4AI", text)}


def crawl4ai_batch(urls: list[str], args: argparse.Namespace, opener=None) -> dict:
    """Read every URL in one /crawl call; map each URL to a page or the exception to report."""
    if CRAWL4AI_URL.lower().endswith("off"):
        return dict.fromkeys(urls, ProviderSkipped("SHIPGLOWS_CRAWL4AI_URL is off"))
    token = crawl4ai_token()
    if not token:
        return dict.fromkeys(urls, ProviderSkipped("no Crawl4AI token; run `shipglows-scraping up`"))
    request = Request(
        f"{CRAWL4AI_URL}/crawl",
        data=json.dumps(crawl4ai_payload(urls, args)).encode("utf-8"),
        headers={"Accept": "application/json", "Content-Type": "application/json", "Authorization": f"Bearer {token}"},
        method="POST",
    )
    try:
        # The local stack is either up or not: one attempt, then the paid providers.
        data = send_json(request, provider="Crawl4AI", secret=token, timeout=args.timeout + 10 * (len(urls) - 1),
                         opener=opener, retry=False, max_bytes=CRAWL4AI_MAX_BYTES,
                         http_error=lambda code, body: f"Crawl4AI HTTP {code}: "
                                                       f"{safe_message(body[:200].decode('utf-8', 'replace'), token)}")
    except ProviderError as error:
        # An unreachable local service is restarted for the next fetch; this one moves on.
        if opener is None and "network request failed" in str(error):
            error = ProviderError(f"{error} {autostart_in_background()}.")
        return dict.fromkeys(urls, error)
    items = {item.get("url"): item for item in data.get("results") or [] if isinstance(item, dict)}
    pages: dict = {}
    for url in urls:
        item = items.get(url) or items.get(url.rstrip("/")) or items.get(url + "/")
        try:
            pages[url] = crawl4ai_page(item, args, token) if item else ProviderError("Crawl4AI returned no result for this URL.")
        except ProviderError as error:
            pages[url] = error
    return pages


def fetch_deepseek(url: str, args: argparse.Namespace, opener=None) -> dict:
    api_key = os.environ.get("DEEPSEEK_API_KEY", "").strip()
    if not api_key:
        raise ProviderSkipped("DEEPSEEK_API_KEY is not set")
    request = Request(
        DEEPSEEK_FETCH_URL,
        data=json.dumps({"url": url}).encode("utf-8"),
        headers={"Accept": "application/json", "Content-Type": "application/json", "Authorization": f"Bearer {api_key}"},
        method="POST",
    )
    retry_codes = GATEWAY_HTTP_CODES if args.provider == "auto" else RETRYABLE_HTTP_CODES
    data = send_json(request, provider="DeepSeek", secret=api_key, timeout=args.timeout, opener=opener,
                     retry_codes=retry_codes,
                     http_error=lambda code, _body: {402: "DeepSeek HTTP 402: insufficient balance",
                                                     403: "DeepSeek HTTP 403: rejected by security policy",
                                                     404: "DeepSeek HTTP 404: no usable page content",
                                                     429: "DeepSeek HTTP 429: rate limited"}.get(code, f"DeepSeek HTTP {code}"))
    markdown = require_markdown("DeepSeek", data.get("content"))
    if args.query and not args.full:
        markdown = filter_by_query(markdown, args.query)
    title = data.get("title")
    return {"title": title if isinstance(title, str) else "", "markdown": markdown}


def fetch_firecrawl(url: str, args: argparse.Namespace, opener=None) -> dict:
    api_key = os.environ.get("FIRECRAWL_API_KEY", "").strip()
    if not api_key:
        raise ProviderSkipped("FIRECRAWL_API_KEY is not set")
    request = Request(
        FIRECRAWL_SCRAPE_URL,
        data=json.dumps({"url": url, "formats": ["markdown"], "onlyMainContent": not args.full}).encode("utf-8"),
        headers={"Accept": "application/json", "Content-Type": "application/json", "Authorization": f"Bearer {api_key}"},
        method="POST",
    )
    # With a fallback provider waiting, credits (402) and rate limits (429) move on at once;
    # only gateway errors and network failures are worth retrying here.
    retry_codes = GATEWAY_HTTP_CODES if args.provider == "auto" else RETRYABLE_HTTP_CODES
    data = send_json(request, provider="Firecrawl", secret=api_key, timeout=args.timeout, opener=opener,
                     retry_codes=retry_codes,
                     http_error=lambda code, _body: {402: "Firecrawl HTTP 402: credits exhausted",
                                                     429: "Firecrawl HTTP 429: rate limited"}.get(code, f"Firecrawl HTTP {code}"))
    page = data.get("data") if isinstance(data.get("data"), dict) else {}
    metadata = page.get("metadata") if isinstance(page.get("metadata"), dict) else {}
    title = metadata.get("title")
    return {"title": title if isinstance(title, str) else "", "markdown": require_markdown("Firecrawl", page.get("markdown"))}


def fetch_parallel(url: str, args: argparse.Namespace, opener=None) -> dict:
    if not os.environ.get("PARALLEL_API_KEY", "").strip():
        raise ProviderSkipped("PARALLEL_API_KEY is not set")
    try:
        data = request_extract(argparse.Namespace(url=[url], objective=args.query, full_content=True, timeout=args.timeout),
                               opener=opener)
    except ParallelError as error:
        raise ProviderError(str(error)) from None
    if not data["results"]:
        reason = data["errors"][0] if data["errors"] else "no result"
        raise ProviderError(f"Parallel could not read the page: {safe_message(reason, '')}")
    item = data["results"][0]
    return {"title": item["title"], "markdown": require_markdown("Parallel", item["full_content"] or "\n\n".join(item["excerpts"]))}


FETCHERS = {"deepseek": fetch_deepseek, "firecrawl": fetch_firecrawl, "parallel": fetch_parallel}


def fetch_one(url: str, args: argparse.Namespace, local: dict, opener=None) -> dict:
    """`local` maps each batched provider (http, agent-browser, crawl4ai, alexandria) to its precomputed {url: page or exception}."""
    attempts = []
    for provider in (PROVIDERS if args.provider == "auto" else (args.provider,)):
        if getattr(args, "no_paid", False) and provider in PAID_PROVIDERS:
            attempts.append({"provider": provider, "status": "skipped", "reason": PAID_SKIP_REASON})
            continue
        try:
            if provider in local:
                page = local[provider].get(url, ProviderSkipped("not attempted"))
                if isinstance(page, Exception):
                    raise page
            else:
                page = FETCHERS[provider](url, args, opener=opener)
        except ProviderSkipped as reason:
            attempts.append({"provider": provider, "status": "skipped", "reason": str(reason)})
            continue
        except ProviderError as error:
            attempts.append({"provider": provider, "status": "failed", "reason": str(error)})
            continue
        attempts.append({"provider": provider, "status": "ok"})
        markdown = page["markdown"]
        truncated = bool(args.max_chars) and len(markdown) > args.max_chars
        result = {"url": url, "provider": provider, "attempts": attempts, "title": page["title"],
                  "truncated": truncated, "markdown": markdown[:args.max_chars] if truncated else markdown}
        if page.get("credits") is not None:
            result["credits"] = page["credits"]
        return result
    return {"url": url, "provider": None, "attempts": attempts, "error": "every provider failed"}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="shipglows-fetch",
        description="Read public pages, RSS/Atom feeds, and YouTube videos (subtitles + optional Whisper fallback) as Markdown: "
        "free tiers first — plain HTTP, local agent-browser, local Crawl4AI — then paid fallbacks: "
        "a structured Firecrawl Alexandria record for known sites (papers, clinical trials, EUR-Lex/US law, company registries, "
        "CVEs, package registries, Reddit/X/LinkedIn posts...; list: `shipglows-alexandria routes`; force directly with `--provider alexandria`), "
        "DeepSeek, Firecrawl and Parallel. "
        "Exit 3 means a URL failed every provider: use the agent's native fetch for it.",
        epilog="Run under `doppler run --project dotfiles --config dev --` so paid fallbacks and Alexandria have their keys. "
        "Output: {pages: [{url, provider, attempts, title, truncated, markdown, credits?, alexandria_tools?}]}. "
        "provider \"alexandria\" means markdown holds the record as compact JSON (credits = its catalogue price); "
        "alexandria_tools lists the page's site tools that accept this URL: run one with "
        "`shipglows-alexandria run <provider> <capability> --options '{\"url\": \"<url>\"}'`.")
    parser.add_argument("url", nargs="+", metavar="URL", help="public http(s) URL; up to ten")
    parser.add_argument("--provider", choices=("auto", *PROVIDERS), default="auto",
                        help="auto tries HTTP, agent-browser, Crawl4AI, then paid fallbacks Alexandria (routed URLs), DeepSeek, Firecrawl and Parallel (default); naming one disables fallback")
    parser.add_argument("--no-paid", action="store_true",
                        help=f"skip all credit-billed providers (Alexandria, DeepSeek, Firecrawl, Parallel, and Kernel cloud browser); same as {PAID_ENV}=off")
    parser.add_argument("--full", action="store_true", help="whole page instead of the main content (Alexandria: whole record, README where offered)")
    parser.add_argument("--query", help="keep the passages relevant to this query (term filter over HTTP and agent-browser, Crawl4AI BM25, Parallel objective)")
    parser.add_argument("--max-chars", type=int, default=DEFAULT_MAX_CHARS,
                        help=f"truncate each page's Markdown (default {DEFAULT_MAX_CHARS}; 0 keeps everything)")
    parser.add_argument("--timeout", type=float,
                        help=f"per-attempt network timeout in seconds (default: ${TIMEOUT_ENV}, else 60)")
    parser.add_argument("--transcribe", choices=("auto", "force", "off"), default=None,
                        help=f"YouTube audio transcription fallback via Groq/OpenAI Whisper (default: ${TRANSCRIBE_ENV}, else auto <=30 min; force <=2h; off: subtitles only)")
    parser.add_argument("--lang",
                        help=f"preferred YouTube subtitle language codes, comma-separated (default: ${LANGS_ENV}, else original/fr/en)")
    return parser


def _fetch_hints(exit_code: int, stdout_data: object, _argv: list[str]) -> tuple[list[str], list[str]]:
    if not isinstance(stdout_data, dict):
        return [], []
    next_actions: list[str] = []
    for page in stdout_data.get("pages") or []:
        if not isinstance(page, dict):
            continue
        for tool in page.get("alexandria_tools") or []:
            if isinstance(tool, dict) and tool.get("provider") and tool.get("capability"):
                next_actions.append(
                    f"shipglows-alexandria run {tool['provider']} {tool['capability']}"
                )
    return next_actions, []


def _legacy_main(argv: list[str] | None = None, opener=None) -> int:
    args = build_parser().parse_args(argv)
    # Page Markdown is arbitrary Unicode; a cp1252 Windows console must not crash the output.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        if len(args.url) > 10:
            raise ProviderError("Fetch at most ten URLs per call.")
        if args.max_chars < 0:
            raise ProviderError("--max-chars must be 0 or more.")
        urls = [normalize_public_url(url) for url in args.url]
        args.timeout = resolve_timeout(args.timeout, DEFAULT_TIMEOUT, TIMEOUT_ENV)
        args.no_paid = args.no_paid or os.environ.get(PAID_ENV, "").strip().lower() == "off"
    except (ProviderError, argparse.ArgumentTypeError) as error:
        print(f"shipglows-fetch: {error}", file=sys.stderr)
        return 2
    urls = list(dict.fromkeys(urls))
    hints_pool, hints = start_alexandria_hints(urls, args, opener=opener)
    local: dict = {}

    def unread(names: tuple[str, ...]) -> list[str]:
        """URLs that none of the batched providers already run among `names` could read."""
        return [url for url in urls if all(isinstance(local[name].get(url, ProviderError("")), Exception)
                                           for name in names if name in local)]
    if args.provider in ("auto", "http"):
        local["http"] = fetch_http_all(urls, args, opener=opener)
    if args.provider in ("auto", "agent-browser"):
        # Only the pages plain HTTP could not read pay for a browser.
        pending = unread(("http",))
        local["agent-browser"] = agent_browser_batch(pending, args) if pending else {}
    if args.provider in ("auto", "crawl4ai"):
        # ... and Crawl4AI only gets what neither HTTP nor agent-browser could read.
        pending = unread(("http", "agent-browser"))
        local["crawl4ai"] = crawl4ai_batch(pending, args, opener=opener) if pending else {}
    if args.provider in ("auto", "alexandria") and not args.no_paid:
        # Paid Alexandria records only run as fallback when free tiers fail (or via --provider alexandria).
        pending = unread(("http", "agent-browser", "crawl4ai"))
        local["alexandria"] = alexandria_batch(pending, args, opener=opener) if pending else {}
    pages = [fetch_one(url, args, local, opener=opener) for url in urls]
    if hints is not None:
        tools_by_url = hints.result()
        hints_pool.shutdown()
        for page in pages:
            if page["provider"] != "alexandria" and tools_by_url.get(page["url"]):
                # Structured sources for this page's site: `shipglows-alexandria run <provider> <capability>`.
                page["alexandria_tools"] = tools_by_url[page["url"]]
    print(json.dumps({"pages": pages}, ensure_ascii=False, indent=2))
    failed = [page for page in pages if page["provider"] is None]
    for page in failed:
        for attempt in page["attempts"]:
            print(f"shipglows-fetch: {page['url']}: {attempt['provider']} {attempt['status']}: {attempt['reason']}", file=sys.stderr)
    return EXIT_ALL_FAILED if failed else 0


def main(argv: list[str] | None = None, opener=None) -> int:
    bridge = load_contract_bridge()
    if bridge is not None:
        wrapped = bridge(
            "web.fetch",
            lambda clean: _legacy_main(clean, opener=opener),
            list(sys.argv[1:] if argv is None else argv),
            error_classifier=lambda code, msg, data, ncode: classify_provider_error(
                code, msg, data, ncode,
                all_failed_code=EXIT_ALL_FAILED,
                all_failed_message="One or more URLs failed every configured fetch provider.",
            ),
            hints_extractor=_fetch_hints,
        )
        if wrapped is not None:
            return wrapped
    return _legacy_main(argv, opener=opener)


if __name__ == "__main__":
    raise SystemExit(main())
