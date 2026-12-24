"""Offline feed parser, retry, and credential boundary checks."""
from datetime import datetime
import gzip
import io
import json
import os
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from scripts import sources as s


NOW = datetime(2026, 3, 5, 8, tzinfo=s.BEIJING)
RSS = {"name": "Official", "url": "https://example.org/feed", "type": "rss"}
GH = {"name": "Package", "url": "https://api.github.com/repos/test/package/releases/latest",
      "type": "github"}
TEXT = "The tool can export multiple design frames as PDF documents."


def rss_items(*urls):
    return "<rss><channel>" + "".join(
        f"""<item><title>PDF export</title><link>{url}</link>
        <pubDate>Wed, 04 Mar 2026 20:00:00 GMT</pubDate>
        <description><![CDATA[<script>ignored()</script><p>{TEXT}</p>]]></description>
        </item>"""
        for url in urls
    ) + "</channel></rss>"


class TestSources(unittest.TestCase):
    def test_rss_beijing_and_links(self):
        raw = rss_items("https://example.org/a", "https://example.org/a",
                        "javascript:alert(1)", "https://victim.net/a",
                        "https://attacker.net@example.org/x", "https://example.org:81/x",
                        "https://example.org\\@example.org/x", "http://example.org/x")
        items = s._parse(RSS, raw, NOW)
        self.assertEqual(items, [{"source": "Official", "url": "https://example.org/a",
                                  "published": "2026-03-05", "originalTitle": "PDF export",
                                  "text": TEXT}])
        self.assertFalse(s._parse({**RSS, "keywords": ["Gemini"]}, raw, NOW))
        self.assertFalse(s._parse(RSS, raw.replace("2026", "2025"), NOW))

    def test_no_title_only_items_or_entities(self):
        raw = rss_items("https://example.org/a")
        for bad in [raw.replace(TEXT, "PDF export"), raw.replace("2026", "2027"),
                    "<!DOCTYPE rss>" + raw, "<html/>"]:
            with self.assertRaises(ValueError):
                s._parse(RSS, bad, NOW)

    def test_article_summary_not_image_caption(self):
        raw = rss_items("https://example.org/a").replace(
            "<description>", '<media:description xmlns:media="http://search.yahoo.com/mrss/">'
            'This is the decorative cover illustration of a document.</media:description>'
            '<description>')
        item, = s._parse(RSS, raw, NOW)
        self.assertEqual(item["text"], TEXT)

    def test_atom_prefer_published(self):
        raw = f"""<feed xmlns="http://www.w3.org/2005/Atom">
          <entry><title>Document export</title><published>2026-03-01T00:00:00-08:00</published>
          <updated>2026-03-03T19:00:01Z</updated><link href="https://example.org/feed" rel="self"/>
          <link href="http://example.org/doc" rel="alternate"/><content>{TEXT*30}</content></entry>
          </feed>"""
        item, = s._parse({**RSS, "upgradeHttp": True}, raw, NOW)
        self.assertEqual(item["published"], "2026-03-01")
        self.assertEqual(item["url"], "https://example.org/doc")
        self.assertEqual(len(item["text"]), 1000)

    def test_one_day_can_have_two_deepseek_announcements(self):
        raw = (f'<h2>时间: 2026-03-01</h2><h3 id="one">A</h3><p>{TEXT}</p>'
               f'<h3 id="two">B</h3><p>{TEXT}</p></article><p>ignored</p>')
        items = s._parse({**RSS, "type": "deepseek"}, raw, NOW)
        self.assertEqual([item["url"] for item in items],
                         ["https://example.org/feed#one", "https://example.org/feed#two"])
        self.assertTrue(all(item["text"] == TEXT for item in items))

    def test_github_release_filters(self):
        release = {"html_url": "https://github.com/test/package/releases/tag/v1",
                   "tag_name": "v1", "body": TEXT, "published_at": "2026-03-01T21:00:00Z"}
        rows = [release, {**release, "tag_name": "v2", "prerelease": True},
                {**release, "tag_name": "v3", "draft": True},
                {**release, "html_url": "https://github.com/evil/fake/releases/tag/v1"}]
        for payload in (release, rows):
            item, = s._parse(GH, json.dumps(payload), NOW)
            self.assertEqual(item["originalTitle"], "Package v1")
            self.assertEqual(item["published"], "2026-03-02")

    @patch.object(s.time, "sleep")
    @patch.object(s, "_read")
    def test_retry_and_partial_failure(self, read, sleep):
        calls = {}

        def respond(url):
            calls[url] = calls.get(url, 0) + 1
            if url == GH["url"]:
                raise HTTPError(url, 403, "sensitive", {"x-ratelimit-remaining": "0"}, None)
            if calls[url] == 1:
                raise TimeoutError()
            return rss_items("https://example.org/a")
        read.side_effect = respond
        items, logs = s.fetch_all([RSS, GH, {**RSS, "url": "https://127.0.0.1/logs"}], NOW)
        self.assertEqual(calls, {RSS["url"]: 2, GH["url"]: 1})
        self.assertEqual(len(items), 1)
        self.assertEqual([l["status"] for l in logs], ["ok", "error", "error"])
        self.assertNotIn("sensitive", json.dumps(logs))
        self.assertIn("403", logs[1]["message"])
        sleep.assert_called_once()

    @patch.dict(os.environ, {"GITHUB_TOKEN": "unit-test"})
    @patch.object(s, "build_opener")
    def test_token_scope_and_redirects(self, opener):
        for url in (GH["url"], RSS["url"], "https://api.github.com/other",
                    GH["url"].replace("github.com", "github.com.example.org")):
            opener.return_value.open.return_value = io.BytesIO(gzip.compress(b"test"))
            self.assertEqual(s._read(url), "test")
            req = opener.return_value.open.call_args.args[0]
            self.assertEqual(req.has_header("Authorization"), url == GH["url"])
            redirect = s._SameHost().redirect_request(req, None, 302, "", {}, url + "?page=2")
            self.assertFalse(redirect.has_header("Authorization"))
            with self.assertRaises(ValueError):
                s._SameHost().redirect_request(req, None, 302, "", {}, "https://other.org/")

    @patch.object(s, "MAX_BYTES", 50)
    @patch.object(s, "build_opener")
    def test_bound_download_and_decompression(self, opener):
        for body in (b"x" * 100, gzip.compress(b"x" * 500)):
            opener.return_value.open.return_value = io.BytesIO(body)
            with self.assertRaises(ValueError):
                s._read(RSS["url"])


if __name__ == "__main__":
    unittest.main()
