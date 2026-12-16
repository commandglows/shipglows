from __future__ import annotations

import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from contextlib import redirect_stderr, redirect_stdout
from email.message import Message
from unittest.mock import patch

import tools.shipglows_fetch as fetch  # noqa: E402  (adds tools/ to sys.path)
import shipglows_alexandria as alexandria  # noqa: E402
import shipglows_http  # noqa: E402
import tools.shipglows_search as search  # noqa: E402


class FakeResponse:
    def __init__(self, value, content_type="application/json"):
        self.body = value if isinstance(value, bytes) else json.dumps(value).encode()
        self.headers = Message()
        self.headers["Content-Type"] = content_type

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return None

    def read(self, size=-1):
        return self.body if size < 0 else self.body[:size]


def ok(data, cost=5):
    return {"provider": "p", "capability": "c", "creditsCost": cost, "data": data}


class RouteTests(unittest.TestCase):
    def assertRoute(self, url, name):
        route = alexandria.route_for(url)
        self.assertEqual(route.name if route else None, name, url)

    def test_routes_match_record_pages_only(self):
        self.assertRoute("https://www.npmjs.com/package/react", "npm-package")
        self.assertRoute("https://www.npmjs.com/package/@scope/pkg?activeTab=readme", "npm-package")
        self.assertRoute("https://www.npmjs.com/package/react/v/18.2.0", "npm-version")
        self.assertRoute("https://pypi.org/project/requests/", "pypi-project")
        self.assertRoute("https://crates.io/crates/serde", "crates-crate")
        self.assertRoute("https://stackoverflow.com/questions/3940128/how-do-i-reverse", "stackexchange-question")
        self.assertRoute("https://math.stackexchange.com/q/11", "stackexchange-question")
        self.assertRoute("https://apps.apple.com/us/app/notion/id1232780281", "app-store-app")
        self.assertRoute("https://www.amazon.com/Some-Thing/dp/B0D1XD1ZV3/ref=x", "amazon-product")
        for url in ("https://example.com/", "https://github.com/firecrawl/firecrawl", "https://www.npmjs.com/search?q=x",
                    "https://pypi.org/project/requests/2.31.0/", "https://stackoverflow.com/questions/tagged/python",
                    "https://www.amazon.fr/dp/B0D1XD1ZV3"):
            self.assertRoute(url, None)

    def test_full_adds_route_options(self):
        route = alexandria.route_for("https://www.npmjs.com/package/react")
        self.assertEqual(alexandria.route_call("u", route)["options"], {"url": "u"})
        self.assertEqual(alexandria.route_call("u", route, full=True)["options"], {"url": "u", "include_readme": True})


class CompactTests(unittest.TestCase):
    def test_compact_drops_noise_empties_html_twins_and_route_fields(self):
        data = {"observed_at_ms": 1, "quota": {"max": 3}, "name": "x", "empty": [], "none": None,
                "versions": ["1", "2"],
                "answers": [{"body_html": "<p>a</p>", "body_markdown": "a", "owner": {}, "nested": {"versions": [1]}}],
                "comment": {"body": "plain", "body_html": "<p>plain</p>"}, "success": True,
                "summary_html": "<b>kept: no Markdown twin</b>"}
        self.assertEqual(alexandria.compact({"record": {"keep": 1, "bulky": {"rows": [1]}, "bulky_twin": 2}},
                                            ("record.bulky",)), {"record": {"keep": 1, "bulky_twin": 2}})
        self.assertEqual(alexandria.compact(data, ("versions",)), {
            "name": "x", "answers": [{"body_markdown": "a", "nested": {"versions": [1]}}], "comment": {"body": "plain"},
            "summary_html": "<b>kept: no Markdown twin</b>"})

    def test_request_id_is_stable_per_day_and_call(self):
        calls = [{"provider": "a", "capability": "b", "options": {"url": "u"}}]
        self.assertEqual(alexandria.request_id(calls, "2026-12-03"), alexandria.request_id(calls, "2026-12-03"))
        self.assertNotEqual(alexandria.request_id(calls, "2026-12-03"), alexandria.request_id(calls, "2026-12-04"))
        other = [{"provider": "a", "capability": "b", "options": {"url": "v"}}]
        self.assertNotEqual(alexandria.request_id(calls, "2026-12-03"), alexandria.request_id(other, "2026-12-03"))
        self.assertRegex(alexandria.request_id(calls), r"^[A-Za-z0-9._:-]{1,128}$")

    def test_terms_error_names_the_acceptance_page(self):
        item = {"error": {"code": alexandria.TERMS_ERROR, "message": "accept",
                          "requiresAction": {"url": "https://www.firecrawl.dev/app/settings"}}}
        self.assertIn("https://www.firecrawl.dev/app/settings", alexandria.result_error(item))
        self.assertIsNone(alexandria.result_error(ok({"a": 1})))


class FetchAlexandriaTierTests(unittest.TestCase):
    NPM = "https://www.npmjs.com/package/left-pad"
    PUBMED = "https://pubmed.ncbi.nlm.nih.gov/37742320/"
    PLAIN = "https://example.com/page"

    def setUp(self):
        env = patch.dict(os.environ, {fetch.HINTS_ENV: "off", "DEEPSEEK_API_KEY": "", "CRAWL4AI_API_TOKEN": "", "FIRECRAWL_API_KEY": "fc-key",
                                      "PARALLEL_API_KEY": "", fetch.BROWSER_ENV: "off", fetch.HTTP_ENV: ""})
        env.start()
        self.addCleanup(env.stop)
        for name in (fetch.TIMEOUT_ENV, fetch.ALEXANDRIA_ENV, alexandria.MAX_CREDITS_ENV):
            os.environ.pop(name, None)
        sleeper = patch.object(shipglows_http, "_sleep")
        sleeper.start()
        self.addCleanup(sleeper.stop)
        self.requests = []

    def run_fetch(self, argv, alexandria_results, *, blocked_urls=()):
        from urllib.error import HTTPError

        def opener(request, timeout):
            self.requests.append(request)
            if request.full_url == alexandria.SCRAPE_URL:
                body = json.loads(request.data)
                if "alexandria" in body:
                    return FakeResponse({"success": True, "data": {"alexandria": alexandria_results(body["alexandria"]),
                                                                   "creditsCost": 5}})
                return FakeResponse({"success": True, "data": {"markdown": "# FC page", "metadata": {"title": "FC"}}})
            if request.full_url in blocked_urls:
                raise HTTPError(request.full_url, 403, "Forbidden", {}, io.BytesIO(b"blocked"))
            return FakeResponse(b"<html><head><title>Plain</title></head><body><main><h1>Plain page</h1>"
                                b"<p>" + b"Readable static text. " * 20 + b"</p></main></body></html>",
                                "text/html; charset=utf-8")

        out = io.StringIO()
        with redirect_stdout(out), redirect_stderr(io.StringIO()):
            status = fetch.main(argv, opener=opener)
        return status, json.loads(out.getvalue())["pages"] if out.getvalue() else []

    def alexandria_requests(self):
        return [request for request in self.requests
                if request.full_url == alexandria.SCRAPE_URL and "alexandria" in json.loads(request.data)]

    def test_routed_url_uses_free_http_first_with_zero_credits(self):
        pypi = "https://pypi.org/project/requests/"
        status, pages = self.run_fetch([pypi, self.PUBMED], lambda _calls: self.fail("Alexandria must not be called"))
        self.assertEqual(status, 0)
        for page in pages:
            self.assertEqual(page["provider"], "http")
            self.assertEqual(page["attempts"], [{"provider": "http", "status": "ok"}])
        self.assertEqual(self.alexandria_requests(), [])

    def test_blocked_routed_url_falls_back_to_alexandria_while_plain_uses_http(self):
        pypi = "https://pypi.org/project/requests/"
        status, pages = self.run_fetch(
            [self.NPM, self.PLAIN, pypi],
            lambda calls: [
                ok({"name": "left-pad" if "npmjs" in calls[0]["options"]["url"] else "requests",
                    "observed_at_ms": 1, "latest_version": "1.3.0"})
            ],
            blocked_urls=(self.NPM, pypi),
        )
        self.assertEqual(status, 0)
        npm, plain, _ = pages
        self.assertEqual((npm["provider"], npm["title"], npm["credits"]), ("alexandria", "left-pad", 5))
        self.assertIn('{"name":"left-pad","latest_version":"1.3.0"}', npm["markdown"])
        self.assertEqual(npm["attempts"][0], {"provider": "http", "status": "failed", "reason": "HTTP 403"})
        self.assertEqual(plain["provider"], "http")
        self.assertEqual(plain["attempts"], [{"provider": "http", "status": "ok"}])
        # One request per routed URL, each with its own idempotency key, so a URL replays whatever it is batched with.
        sent = sorted(self.alexandria_requests(), key=lambda request: json.loads(request.data)["alexandria"][0]["provider"])
        self.assertEqual([json.loads(request.data)["alexandria"] for request in sent], [
            [{"provider": "npmjs-com", "capability": "packages/get_package", "options": {"url": self.NPM}}],
            [{"provider": "pypi-org", "capability": "packages/project", "options": {"url": pypi}}]])
        self.assertEqual(sent[0].get_header("X-request-id"), alexandria.request_id(json.loads(sent[0].data)["alexandria"]))
        self.assertNotEqual(sent[0].get_header("X-request-id"), sent[1].get_header("X-request-id"))

    def test_failed_record_after_blocked_http_falls_back_to_firecrawl(self):
        status, pages = self.run_fetch(
            [self.NPM],
            lambda calls: [
                {"provider": "npmjs-com", "capability": "packages/get_package", "creditsCost": 0,
                 "error": {"code": "NOT_FOUND", "message": "no such package"}}
            ],
            blocked_urls=(self.NPM,),
        )
        self.assertEqual(status, 0)
        self.assertEqual(pages[0]["provider"], "firecrawl")
        self.assertEqual(pages[0]["attempts"][0], {"provider": "http", "status": "failed", "reason": "HTTP 403"})
        alex_attempt = next(a for a in pages[0]["attempts"] if a["provider"] == "alexandria")
        self.assertEqual(alex_attempt["status"], "failed")
        self.assertIn("NOT_FOUND", alex_attempt["reason"])

    def test_credit_cap_off_switch_and_no_paid_skip_without_network(self):
        for env, argv in (
            ({alexandria.MAX_CREDITS_ENV: "4"}, [self.NPM]),
            ({fetch.ALEXANDRIA_ENV: "off"}, [self.NPM]),
        ):
            self.requests.clear()
            with patch.dict(os.environ, env):
                status, pages = self.run_fetch(argv, lambda calls: self.fail("Alexandria must not be called"),
                                               blocked_urls=(self.NPM,))
            self.assertEqual((status, pages[0]["provider"]), (0, "firecrawl"))
            alex_attempt = next(a for a in pages[0]["attempts"] if a["provider"] == "alexandria")
            self.assertEqual(alex_attempt["status"], "skipped")
            self.assertEqual(self.alexandria_requests(), [])

        self.requests.clear()
        status, pages = self.run_fetch(
            [self.NPM, "--no-paid"],
            lambda calls: self.fail("Alexandria must not be called"),
            blocked_urls=(self.NPM,),
        )
        self.assertEqual(status, fetch.EXIT_ALL_FAILED)
        self.assertIsNone(pages[0]["provider"])
        self.assertEqual(next(a for a in pages[0]["attempts"] if a["provider"] == "alexandria")["reason"],
                         fetch.PAID_SKIP_REASON)
        self.assertFalse(any(r.full_url == alexandria.SCRAPE_URL for r in self.requests))

    def test_missing_key_skips_alexandria(self):
        with patch.dict(os.environ, {"FIRECRAWL_API_KEY": ""}):
            status, pages = self.run_fetch([self.NPM], lambda calls: self.fail("Alexandria must not be called"),
                                           blocked_urls=(self.NPM,))
        self.assertEqual(status, fetch.EXIT_ALL_FAILED)
        alex_attempt = next(a for a in pages[0]["attempts"] if a["provider"] == "alexandria")
        self.assertEqual(alex_attempt, {"provider": "alexandria", "status": "skipped",
                                        "reason": "FIRECRAWL_API_KEY is not set"})

    def test_explicit_provider_alexandria_bypasses_free_tiers_and_full_keeps_route_fields(self):
        url = "https://pypi.org/project/requests/"
        _, pages = self.run_fetch([url, "--provider", "alexandria", "--full"], lambda calls: [ok({"name": "requests", "versions": ["1"]})])
        self.assertEqual(pages[0]["provider"], "alexandria")
        self.assertIn('"versions":["1"]', pages[0]["markdown"])
        _, pages = self.run_fetch([url, "--provider", "alexandria"], lambda calls: [ok({"name": "requests", "versions": ["1"]})])
        self.assertNotIn("versions", pages[0]["markdown"])
        _, _ = self.run_fetch([self.NPM, "--provider", "alexandria", "--full"], lambda calls: [ok({"name": "left-pad"})])
        self.assertEqual(json.loads(self.alexandria_requests()[-1].data)["alexandria"][0]["options"]["include_readme"], True)

    def test_explicit_provider_alexandria_reports_unrouted_url(self):
        status, pages = self.run_fetch([self.PLAIN, "--provider", "alexandria"], lambda calls: [])
        self.assertEqual(status, fetch.EXIT_ALL_FAILED)
        self.assertEqual(pages[0]["attempts"], [{"provider": "alexandria", "status": "skipped",
                                                 "reason": "no Alexandria route for this URL"}])


class RunCommandTests(unittest.TestCase):
    def setUp(self):
        env = patch.dict(os.environ, {"FIRECRAWL_API_KEY": "fc-key"})
        env.start()
        self.addCleanup(env.stop)
        os.environ.pop(alexandria.MAX_CREDITS_ENV, None)
        self.executed = []

    def run_cli(self, argv, tool):
        def opener(request, timeout):
            call = json.loads(request.data)["alexandria"][0]
            if call["capability"] == "find-tools":
                return FakeResponse({"success": True, "data": {"alexandria": [ok({"level": "tools", "total": 1,
                                                                                   "items": [tool]}, cost=0)]}})
            self.executed.append(call)
            return FakeResponse({"success": True, "data": {"alexandria": [ok({"rows": [1], "observed_at_ms": 2})]}})

        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            status = alexandria.main(argv, opener=opener)
        return status, out.getvalue(), err.getvalue()

    def test_run_refuses_above_cap_and_per_record_without_explicit_cap(self):
        tool = {"provider": "p", "capability": "c", "description": "d", "creditsCost": 10, "perRecord": False}
        status, _, err = self.run_cli(["run", "p", "c"], tool)
        self.assertEqual(status, 2)
        self.assertIn("costs 10 credits, above the cap of 5", err)
        status, _, err = self.run_cli(["run", "p", "c"], {**tool, "creditsCost": 1, "perRecord": True})
        self.assertIn("per record", err)
        self.assertEqual(self.executed, [])

    def test_run_executes_within_cap_and_compacts(self):
        tool = {"provider": "p", "capability": "c", "description": "d", "creditsCost": 5, "perRecord": False}
        status, out, _ = self.run_cli(["run", "p", "c", "--options", '{"name": "x"}'], tool)
        self.assertEqual(status, 0)
        self.assertEqual(self.executed, [{"provider": "p", "capability": "c", "options": {"name": "x"}}])
        self.assertEqual(json.loads(out)["data"], {"rows": [1]})


class ResearchRouteTests(unittest.TestCase):
    def test_research_routes_and_extracted_parameters(self):
        cases = {
            "https://arxiv.org/abs/2401.00001v2": ("arxiv-paper", {"url": "https://arxiv.org/abs/2401.00001v2"}),
            "https://pubmed.ncbi.nlm.nih.gov/37742320/": ("pubmed-article", None),
            "https://pmc.ncbi.nlm.nih.gov/articles/PMC3531190/": ("pmc-article", None),
            "https://doi.org/10.1038/s41586-020-2649-2": ("doi", None),
            "https://clinicaltrials.gov/study/NCT04368728": ("clinical-trial", None),
            "https://www.reddit.com/r/flutterdev/comments/1abc2d/some_title/": ("reddit-post", None),
            "https://x.com/firecrawl/status/1790000000000000000": ("x-post", {"post_id": "1790000000000000000"}),
            "https://data.inpi.fr/entreprises/552032534": ("fr-company-inpi", {"siren": "552032534"}),
            "https://annuaire-entreprises.data.gouv.fr/entreprise/danone-552032534": ("fr-company-annuaire", None),
            "https://eur-lex.europa.eu/legal-content/FR/TXT/?uri=CELEX:32016R0679": ("eur-lex-act", None),
            "https://www.law.cornell.edu/uscode/text/42/1983": ("us-code-section", None),
            "https://nvd.nist.gov/vuln/detail/CVE-2021-44228": ("nvd-cve", None),
            "https://huggingface.co/meta-llama/Llama-3.1-8B": ("huggingface-card", None),
            "https://hub.docker.com/_/nginx": ("docker-hub-repository", None),
            "https://www.ycombinator.com/companies/firecrawl": ("yc-company", None),
        }
        for url, (name, options) in cases.items():
            route = alexandria.route_for(url)
            self.assertEqual(route.name if route else None, name, url)
            self.assertEqual(alexandria.route_call(url, route)["options"], options or {"url": url}, url)
        for url in ("https://www.reddit.com/r/flutterdev/", "https://x.com/firecrawl", "https://huggingface.co/models",
                    "https://www.semanticscholar.org/paper/Attention/204e3073870fae3d05bcbc2f6a8e263d9b72e776",
                    "https://www.nature.com/subjects/physics"):
            self.assertIsNone(alexandria.route_for(url), url)

    def test_full_switches_to_the_full_text_capability(self):
        url = "https://www.nature.com/articles/s41586-020-2649-2"
        route = alexandria.route_for(url)
        self.assertEqual(alexandria.route_call(url, route)["capability"], "papers/get_article")
        self.assertEqual(alexandria.route_call(url, route, full=True)["capability"], "papers/get_article_text")


def find_tools_reply(items):
    return FakeResponse({"success": True, "data": {"alexandria": [ok({"level": "tools", "total": len(items),
                                                                       "items": items}, cost=0)]}})


GITHUB_TOOLS = [
    {"provider": "github-com", "capability": "repositories/repo", "description": "Repository", "creditsCost": 5,
     "options": [{"name": "url", "about": "Repo URL. Pattern: ^(?:https?://)?github\\.com/[^/]+/[^/]+/?$."}]},
    {"provider": "github-com", "capability": "repositories/user", "description": "Profile", "creditsCost": 5,
     "options": [{"name": "url", "about": "Profile URL. Pattern: ^(?:https?://)?github\\.com/[^/]+/?$."}]},
    {"provider": "github-com", "capability": "repositories/search_repos", "description": "Search", "creditsCost": 5,
     "options": [{"name": "query", "about": "Query"}]},
]


class DiscoveryTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        cache = patch.object(alexandria, "DOMAIN_CACHE", Path(folder.name) / "domains.json")
        cache.start()
        self.addCleanup(cache.stop)
        env = patch.dict(os.environ, {"FIRECRAWL_API_KEY": "fc-key"})
        env.start()
        self.addCleanup(env.stop)
        self.sent = []

    def opener(self, request, timeout):
        self.sent.append(json.loads(request.data)["alexandria"][0]["options"])
        return find_tools_reply(GITHUB_TOOLS)

    def test_domain_tools_keep_url_tools_rank_by_pattern_and_cache_per_host(self):
        tools = alexandria.domain_tools("github.com", key="k", timeout=5, opener=self.opener, now=1000)
        self.assertEqual([tool["capability"] for tool in tools], ["repositories/repo", "repositories/user"])
        self.assertEqual(alexandria.url_hints("https://github.com/firecrawl/firecrawl", tools),
                         [{"provider": "github-com", "capability": "repositories/repo", "credits": 5,
                           "description": "Repository"}])
        alexandria.domain_tools("github.com", key="k", timeout=5, opener=self.opener, now=1000 + 3600)
        self.assertEqual(len(self.sent), 1)  # cached
        alexandria.domain_tools("github.com", key="k", timeout=5, opener=self.opener,
                                now=1000 + alexandria.DOMAIN_CACHE_TTL + 1)
        self.assertEqual(len(self.sent), 2)  # expired
        self.assertEqual(self.sent[0]["urls"], ["https://github.com/"])

    def test_fetch_attaches_domain_tools_to_pages_read_another_way(self):
        def opener(request, timeout):
            if request.full_url == alexandria.SCRAPE_URL:
                return self.opener(request, timeout)
            return FakeResponse(b"<html><head><title>Repo</title></head><body><main><p>" + b"Readable text. " * 30
                                + b"</p></main></body></html>", "text/html")
        out = io.StringIO()
        with patch.dict(os.environ, {fetch.BROWSER_ENV: "off", fetch.HTTP_ENV: ""}), redirect_stdout(out), \
                redirect_stderr(io.StringIO()):
            status = fetch.main(["https://github.com/firecrawl/firecrawl"], opener=opener)
        page = json.loads(out.getvalue())["pages"][0]
        self.assertEqual((status, page["provider"]), (0, "http"))
        self.assertEqual([tool["capability"] for tool in page["alexandria_tools"]], ["repositories/repo"])

    def test_search_lists_matching_structured_sources(self):
        def opener(request, timeout):
            if request.full_url == alexandria.SCRAPE_URL:
                self.sent.append(json.loads(request.data)["alexandria"][0]["options"])
                return find_tools_reply([{"provider": "sec-gov", "capability": "filings/search",
                                          "description": "SEC filings", "creditsCost": 5}])
            return FakeResponse({"results": [{"title": "T", "url": "https://a.example", "content": "c"}]})
        out = io.StringIO()
        with patch.dict(os.environ, {search.SEARXNG_URL_ENV: "http://127.0.0.1:8888"}), redirect_stdout(out), \
                redirect_stderr(io.StringIO()):
            status = search.main(["10-K risk factors", "--objective", "company risk disclosures"], opener=opener)
        output = json.loads(out.getvalue())
        self.assertEqual(status, 0)
        self.assertEqual(output["alexandria_tools"], [{"provider": "sec-gov", "capability": "filings/search",
                                                       "credits": 5, "description": "SEC filings"}])
        self.assertEqual(sorted(options["query"] for options in self.sent), ["10-K risk factors", "company risk disclosures"])
        with patch.dict(os.environ, {search.ALEXANDRIA_ENV: "off"}):
            self.assertEqual(search.alexandria_tools(["x"], None, opener=opener), [])


class IndexCommandTests(unittest.TestCase):
    def setUp(self):
        env = patch.dict(os.environ, {"FIRECRAWL_API_KEY": "fc-key"})
        env.start()
        self.addCleanup(env.stop)
        self.requests = []

    def run_cli(self, argv, reply):
        def opener(request, timeout):
            self.requests.append(request)
            return FakeResponse(reply)
        out = io.StringIO()
        with redirect_stdout(out), redirect_stderr(io.StringIO()):
            status = alexandria.main(argv, opener=opener)
        return status, json.loads(out.getvalue())

    def test_papers_search_and_read(self):
        status, output = self.run_cli(["papers", "GLP-1 alcohol", "--k", "3", "--from", "2024-01-01"],
                                      {"success": True, "results": [{"paperId": "p1", "title": "T", "abstract": ""}]})
        self.assertEqual((status, output), (0, {"results": [{"paperId": "p1", "title": "T"}]}))
        self.assertEqual(self.requests[0].get_method(), "GET")
        self.assertIn("/v2/search/research/papers?query=GLP-1+alcohol&k=3&from=2024-01-01&sort=relevance",
                      self.requests[0].full_url)
        self.run_cli(["paper", "arXiv:2401.00001", "--query", "dose"], {"success": True, "paper": {"title": "T"},
                                                                         "passages": [{"text": "x"}]})
        self.assertTrue(self.requests[1].full_url.endswith("/papers/arXiv%3A2401.00001?query=dose&k=4"))

    def test_gov_posts_filters(self):
        status, output = self.run_cli(["gov", "data broker", "--jurisdiction", "us-ca", "--cites", "42 U.S.C. 1983"],
                                      {"success": True, "data": {"gov": [{"url": "https://a.gov", "title": "A"}]}})
        self.assertEqual((status, output), (0, {"results": [{"url": "https://a.gov", "title": "A"}]}))
        self.assertEqual(json.loads(self.requests[0].data), {"query": "data broker", "k": 10, "sources": ["gov"],
                                                             "jurisdiction": "us-ca", "cites": ["42 U.S.C. 1983"]})


if __name__ == "__main__":
    unittest.main()
