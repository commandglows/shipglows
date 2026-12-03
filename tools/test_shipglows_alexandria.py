from __future__ import annotations

import io
import json
import os
import unittest
from contextlib import redirect_stderr, redirect_stdout
from email.message import Message
from unittest.mock import patch

import tools.shipglows_fetch as fetch  # noqa: E402  (adds tools/ to sys.path)
import shipglows_alexandria as alexandria  # noqa: E402
import shipglows_http  # noqa: E402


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
                "summary_html": "<b>kept: no Markdown twin</b>"}
        self.assertEqual(alexandria.compact(data, ("versions",)), {
            "name": "x", "answers": [{"body_markdown": "a", "nested": {"versions": [1]}}],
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
    PLAIN = "https://example.com/page"

    def setUp(self):
        env = patch.dict(os.environ, {"DEEPSEEK_API_KEY": "", "CRAWL4AI_API_TOKEN": "", "FIRECRAWL_API_KEY": "fc-key",
                                      "PARALLEL_API_KEY": "", fetch.BROWSER_ENV: "off", fetch.HTTP_ENV: ""})
        env.start()
        self.addCleanup(env.stop)
        for name in (fetch.TIMEOUT_ENV, fetch.ALEXANDRIA_ENV, alexandria.MAX_CREDITS_ENV):
            os.environ.pop(name, None)
        sleeper = patch.object(shipglows_http, "_sleep")
        sleeper.start()
        self.addCleanup(sleeper.stop)
        self.requests = []

    def run_fetch(self, argv, alexandria_results):
        def opener(request, timeout):
            self.requests.append(request)
            if request.full_url == alexandria.SCRAPE_URL:
                body = json.loads(request.data)
                if "alexandria" in body:
                    return FakeResponse({"success": True, "data": {"alexandria": alexandria_results(body["alexandria"]),
                                                                   "creditsCost": 5}})
                return FakeResponse({"success": True, "data": {"markdown": "# FC page", "metadata": {"title": "FC"}}})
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

    def test_routed_url_is_read_from_its_record_and_skips_http(self):
        pypi = "https://pypi.org/project/requests/"
        status, pages = self.run_fetch([self.NPM, self.PLAIN, pypi], lambda calls: [
            ok({"name": "left-pad" if "npmjs" in calls[0]["options"]["url"] else "requests",
                "observed_at_ms": 1, "latest_version": "1.3.0"})])
        self.assertEqual(status, 0)
        npm, plain, _ = pages
        self.assertEqual((npm["provider"], npm["title"], npm["credits"]), ("alexandria", "left-pad", 5))
        self.assertIn('{"name":"left-pad","latest_version":"1.3.0"}', npm["markdown"])
        self.assertEqual(plain["provider"], "http")
        self.assertEqual(plain["attempts"][0], {"provider": "alexandria", "status": "skipped",
                                                "reason": "no Alexandria route for this URL"})
        # One request per routed URL, each with its own idempotency key, so a URL replays whatever it is batched with.
        sent = sorted(self.alexandria_requests(), key=lambda request: json.loads(request.data)["alexandria"][0]["provider"])
        self.assertEqual([json.loads(request.data)["alexandria"] for request in sent], [
            [{"provider": "npmjs-com", "capability": "packages/get_package", "options": {"url": self.NPM}}],
            [{"provider": "pypi-org", "capability": "packages/project", "options": {"url": pypi}}]])
        self.assertEqual(sent[0].get_header("X-request-id"), alexandria.request_id(json.loads(sent[0].data)["alexandria"]))
        self.assertNotEqual(sent[0].get_header("X-request-id"), sent[1].get_header("X-request-id"))
        # Plain HTTP only read the unrouted page.
        self.assertEqual([r.full_url for r in self.requests if r.full_url != alexandria.SCRAPE_URL], [self.PLAIN])

    def test_failed_record_falls_back_to_http(self):
        status, pages = self.run_fetch([self.NPM], lambda calls: [
            {"provider": "npmjs-com", "capability": "packages/get_package", "creditsCost": 0,
             "error": {"code": "NOT_FOUND", "message": "no such package"}}])
        self.assertEqual(status, 0)
        self.assertEqual(pages[0]["provider"], "http")
        self.assertEqual(pages[0]["attempts"][0]["status"], "failed")
        self.assertIn("NOT_FOUND", pages[0]["attempts"][0]["reason"])

    def test_credit_cap_and_off_switch_skip_without_network(self):
        for env in ({alexandria.MAX_CREDITS_ENV: "4"}, {fetch.ALEXANDRIA_ENV: "off"}):
            self.requests.clear()
            with patch.dict(os.environ, env):
                status, pages = self.run_fetch([self.NPM], lambda calls: self.fail("Alexandria must not be called"))
            self.assertEqual((status, pages[0]["provider"]), (0, "http"))
            self.assertEqual(pages[0]["attempts"][0]["status"], "skipped")
            self.assertEqual(self.alexandria_requests(), [])

    def test_missing_key_skips_alexandria(self):
        with patch.dict(os.environ, {"FIRECRAWL_API_KEY": ""}):
            status, pages = self.run_fetch([self.NPM], lambda calls: self.fail("Alexandria must not be called"))
        self.assertEqual(pages[0]["attempts"][0], {"provider": "alexandria", "status": "skipped",
                                                   "reason": "FIRECRAWL_API_KEY is not set"})

    def test_full_keeps_route_fields_and_asks_for_readme(self):
        url = "https://pypi.org/project/requests/"
        _, pages = self.run_fetch([url, "--full"], lambda calls: [ok({"name": "requests", "versions": ["1"]})])
        self.assertIn('"versions":["1"]', pages[0]["markdown"])
        _, pages = self.run_fetch([url], lambda calls: [ok({"name": "requests", "versions": ["1"]})])
        self.assertNotIn("versions", pages[0]["markdown"])
        _, _ = self.run_fetch([self.NPM, "--full"], lambda calls: [ok({"name": "left-pad"})])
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


if __name__ == "__main__":
    unittest.main()
