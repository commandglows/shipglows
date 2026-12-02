from __future__ import annotations

from email.message import Message
import io
import json
import os
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest.mock import patch

import tools.shipglows_fetch as fetch  # noqa: E402  (adds tools/ to sys.path)
import shipglows_feed as feed  # noqa: E402


class FeedResponse:
    def __init__(self, text: str, content_type: str):
        self.body = text.encode("utf-8")
        self.headers = Message()
        self.headers["Content-Type"] = content_type

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return None

    def read(self, size=-1):
        return self.body[:size]


RSS2_SAMPLE = """<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:content="http://purl.org/rss/1.0/modules/content/" xmlns:dc="http://purl.org/dc/elements/1.1/">
  <channel>
    <title>ShipGlows Journal</title>
    <link>https://example.com/</link>
    <lastBuildDate>Wed, 02 Dec 2026 10:00:00 GMT</lastBuildDate>
    <description><![CDATA[<p>Product &amp; research notes.</p>]]></description>
    <item>
      <title>First Post &amp; Notes</title>
      <link>https://example.com/posts/1</link>
      <pubDate>Tue, 01 Dec 2026 08:00:00 GMT</pubDate>
      <dc:creator>Diane</dc:creator>
      <description><![CDATA[<p>Short <b>summary</b> text.</p>]]></description>
      <content:encoded><![CDATA[<p>Full article body with <a href="/details">details</a>.</p>]]></content:encoded>
    </item>
    <item>
      <title>Long Entry</title>
      <link>https://example.com/posts/2</link>
      <description>""" + ("word " * 400) + """</description>
    </item>
  </channel>
</rss>
"""

ATOM_SAMPLE = """<?xml version="1.0" encoding="utf-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <title>yt-dlp releases</title>
  <link rel="self" href="https://github.com/yt-dlp/yt-dlp/releases.atom"/>
  <link rel="alternate" type="text/html" href="https://github.com/yt-dlp/yt-dlp/releases"/>
  <updated>2026-11-23T12:00:00Z</updated>
  <entry>
    <title>yt-dlp 2026.11.23</title>
    <link rel="alternate" href="https://github.com/yt-dlp/yt-dlp/releases/tag/2026.11.23"/>
    <published>2026-11-23T11:55:00Z</published>
    <author><name>yt-dlp</name></author>
    <summary>Brief release summary.</summary>
    <content type="html">&lt;p&gt;Full &lt;strong&gt;changelog&lt;/strong&gt; notes.&lt;/p&gt;</content>
  </entry>
</feed>
"""

RDF_SAMPLE = """<?xml version="1.0" encoding="utf-8"?>
<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#" xmlns="http://purl.org/rss/1.0/">
  <channel rdf:about="https://example.org/">
    <title>RDF News</title>
    <link>https://example.org/</link>
  </channel>
  <item rdf:about="https://example.org/item-1">
    <title>RDF Entry</title>
    <link>https://example.org/item-1</link>
    <description>RDF item body.</description>
  </item>
</rdf:RDF>
"""


class FeedParserTests(unittest.TestCase):
    def test_rss2_strips_html_and_respects_full_and_truncation(self):
        title, md_short = feed.feed_to_markdown(RSS2_SAMPLE, "https://example.com/feed.xml", full=False)
        self.assertEqual(title, "ShipGlows Journal")
        self.assertIn("# ShipGlows Journal", md_short)
        self.assertIn("### [First Post & Notes](https://example.com/posts/1)", md_short)
        self.assertIn("- Author: Diane", md_short)
        self.assertIn("Short **summary** text.", md_short)
        self.assertNotIn("Full article body", md_short)
        self.assertIn("…", md_short)

        _, md_full = feed.feed_to_markdown(RSS2_SAMPLE, "https://example.com/feed.xml", full=True)
        self.assertIn("Full article body with [details](https://example.com/details).", md_full)
        self.assertNotIn("…", md_full)

    def test_atom_picks_alternate_link_and_prefers_summary_unless_full(self):
        title, md_short = feed.feed_to_markdown(ATOM_SAMPLE, "https://github.com/yt-dlp/yt-dlp/releases.atom", full=False)
        self.assertEqual(title, "yt-dlp releases")
        self.assertIn("- Site: https://github.com/yt-dlp/yt-dlp/releases", md_short)
        self.assertIn("### [yt-dlp 2026.11.23](https://github.com/yt-dlp/yt-dlp/releases/tag/2026.11.23)", md_short)
        self.assertIn("Brief release summary.", md_short)
        self.assertNotIn("Full **changelog** notes.", md_short)

        _, md_full = feed.feed_to_markdown(ATOM_SAMPLE, "https://github.com/yt-dlp/yt-dlp/releases.atom", full=True)
        self.assertIn("Full **changelog** notes.", md_full)

    def test_rss1_rdf_parses_channel_and_sibling_items(self):
        title, md = feed.feed_to_markdown(RDF_SAMPLE, "https://example.org/rss.rdf")
        self.assertEqual(title, "RDF News")
        self.assertIn("### [RDF Entry](https://example.org/item-1)", md)
        self.assertIn("RDF item body.", md)

    def test_non_feed_xml_sitemap_returns_none(self):
        sitemap = '<?xml version="1.0"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><url><loc>https://example.com/</loc></url></urlset>'
        self.assertIsNone(feed.feed_to_markdown(sitemap, "https://example.com/sitemap.xml"))

    def test_rejects_doctype_and_entity_declarations(self):
        unsafe_doctype = '<?xml version="1.0"?><!DOCTYPE rss [<!ENTITY xxe "secret">]><rss version="2.0"><channel><title>&xxe;</title></channel></rss>'
        unsafe_entity = '<?xml version="1.0"?><!ENTITY foo "bar"><feed><title>Test</title></feed>'
        self.assertIsNone(feed.feed_to_markdown(unsafe_doctype, "https://example.com/feed.xml"))
        self.assertIsNone(feed.feed_to_markdown(unsafe_entity, "https://example.com/atom.xml"))


class FeedFetchIntegrationTests(unittest.TestCase):
    def setUp(self):
        env = patch.dict(
            os.environ,
            {
                "DEEPSEEK_API_KEY": "",
                "CRAWL4AI_API_TOKEN": "",
                "SHIPGLOWS_CRAWL4AI_URL": "off",
                "SHIPGLOWS_SCRAPING_AUTOSTART": "off",
                "FIRECRAWL_API_KEY": "",
                "PARALLEL_API_KEY": "",
                fetch.BROWSER_ENV: "off",
            },
        )
        env.start()
        self.addCleanup(env.stop)
        os.environ.pop(fetch.HTTP_ENV, None)

    def _run(self, url: str, body: str, content_type: str, extra_args: list[str] | None = None):
        def opener(request, timeout):
            return FeedResponse(body, content_type)

        out = io.StringIO()
        with patch.object(fetch, "agent_browser_run") as browser_mock, redirect_stdout(out), redirect_stderr(io.StringIO()):
            status = fetch.main([url, *(extra_args or [])], opener=opener)
        return status, json.loads(out.getvalue()), browser_mock

    def test_fetch_serves_atom_rss_and_text_plain_feed_over_http(self):
        for url, body, ctype in (
            ("https://github.com/yt-dlp/yt-dlp/releases.atom", ATOM_SAMPLE, "application/atom+xml; charset=utf-8"),
            ("https://example.com/rss", RSS2_SAMPLE, "application/rss+xml"),
            ("https://example.com/feed.txt", RSS2_SAMPLE, "text/plain; charset=utf-8"),
        ):
            status, payload, browser_mock = self._run(url, body, ctype)
            self.assertEqual(status, 0)
            self.assertEqual(payload["pages"][0]["provider"], "http")
            browser_mock.assert_not_called()

    def test_fetch_skips_plain_non_feed_and_pdf(self):
        status_txt, payload_txt, _ = self._run("https://example.com/notes.txt", "Just plain text notes.", "text/plain")
        self.assertEqual(status_txt, fetch.EXIT_ALL_FAILED)
        self.assertEqual(payload_txt["pages"][0]["attempts"][0]["status"], "skipped")

        status_pdf, payload_pdf, _ = self._run("https://example.com/doc.pdf", "%PDF-1.7", "application/pdf")
        self.assertEqual(status_pdf, fetch.EXIT_ALL_FAILED)
        self.assertEqual(payload_pdf["pages"][0]["attempts"][0]["status"], "skipped")

    def test_fetch_query_filters_feed_entries(self):
        status, payload, _ = self._run(
            "https://example.com/rss",
            RSS2_SAMPLE,
            "application/rss+xml",
            ["--query", "summary"],
        )
        self.assertEqual(status, 0)
        markdown = payload["pages"][0]["markdown"]
        self.assertIn("First Post", markdown)
        self.assertNotIn("Long Entry", markdown)


if __name__ == "__main__":
    unittest.main()
