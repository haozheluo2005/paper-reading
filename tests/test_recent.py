import gzip
import json
import sys
import unittest
from contextlib import redirect_stdout
from datetime import date, datetime
from io import BytesIO, StringIO
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / ".agents/skills/paper-reading/scripts"))
import recent
import source


class RecentTests(unittest.TestCase):
    def test_six_month_window_uses_calendar_dates(self):
        now = datetime(2026, 12, 3, 12, tzinfo=ZoneInfo("Asia/Shanghai"))
        cases = [(now.date(), date(2026, 6, 3)),
                 (date(2026, 3, 31), date(2025, 9, 30)),
                 (date(2024, 8, 31), date(2024, 2, 29))]
        for end, expected in cases:
            with self.subTest(end=end):
                start, stop = recent.date_window(7, end, now, months=6)
                self.assertEqual(start.date(), expected)
                self.assertEqual((stop - now.resolution).date(), end)

    def test_official_feed_returned_with_http_gzip(self):
        data = b"<rss><channel></channel></rss>"
        with BytesIO(gzip.compress(data)) as response:
            response.headers = {"Content-Encoding": "gzip"}
            with patch.object(source, "urlopen", return_value=response):
                self.assertEqual(source.download("https://example.org/rss"), data)

    def test_arxiv_uses_first_submission_and_local_calendar_days(self):
        now = datetime(2026, 12, 3, 20, 30, tzinfo=ZoneInfo("Asia/Shanghai"))
        start, stop = recent.date_window(7, None, now)
        stamps = ["2026-11-26T15:59:59Z", "2026-11-26T16:00:00Z", "2026-12-03T12:30:01Z"]
        entries = [
            f"<entry><id>http://arxiv.org/abs/2611.1234{i}v2</id><title>Paper {i}</title>"
            f"<published>{stamp}</published><updated>2026-12-03T12:29:00Z</updated></entry>"
            for i, stamp in enumerate(stamps)
        ]
        feed = '<feed xmlns="http://www.w3.org/2005/Atom">' + "".join(entries) + "</feed>"
        with patch.object(recent, "download", return_value=feed) as get:
            items = list(recent.arxiv_items(["web agent", "browser agent"], start, stop, 10))
        self.assertEqual([item["title"] for item in items], ["Paper 1"])
        query = parse_qs(urlsplit(get.call_args.args[0]).query)["search_query"][0]
        self.assertIn("submittedDate:[202611261600 TO 202612031230]", query)
        self.assertIn('ti:"web agent"', query)
        self.assertIn('abs:"browser agent"', query)

    def test_past_window_includes_end_date_and_excludes_following_day(self):
        now = datetime(2026, 12, 3, tzinfo=ZoneInfo("Asia/Shanghai"))
        start, stop = recent.date_window(1, date(2026, 12, 2), now)
        stamps = ["bad date", "Wed, 02 Dec 2026 15:59:59 GMT", "Wed, 02 Dec 2026 16:00:00 GMT"]
        entries = [
            f"<item><title>Post {i}</title><link>https://example.org/{i}</link>"
            f"<pubDate>{stamp}</pubDate></item>" for i, stamp in enumerate(stamps)
        ]
        feed = "<rss><channel>" + "".join(entries) + "</channel></rss>"
        with patch.object(recent, "download", return_value=feed):
            items = recent.news_items("Hugging Face Blog", start, stop)
        self.assertEqual([item["title"] for item in items], ["Post 1"])

    def test_feed_failure_keeps_other_candidates_and_reports_coverage(self):
        def fetch(name, start, stop):
            if name == "offline":
                raise OSError("offline")
            return [{"source": name, "published": start.isoformat(), "title": "Release", "url": "https://example.org/1"}]

        stream = StringIO()
        with patch.dict(recent.NEWS_SOURCES, {"ok": "feed1", "offline": "feed2"}, clear=True), \
                patch.object(recent, "news_items", side_effect=fetch), \
                patch.object(sys, "argv", ["recent.py", "feeds"]), redirect_stdout(stream):
            self.assertEqual(recent.main(), 0)
        output = json.loads(stream.getvalue())
        self.assertEqual([item["source"] for item in output["items"]], ["ok"])
        self.assertEqual(output["errors"], {"offline": "offline"})

    def test_official_changelogs_keep_original_dates_and_separate_updates(self):
        now = datetime(2026, 12, 3, 12, tzinfo=ZoneInfo("Asia/Shanghai"))
        start, stop = recent.date_window(7, None, now)
        deepseek = b'<h2 id="date-2026-12-02">Date</h2><h3 id="a">A</h3><h3 id="b">B</h3>'
        zai = b"**2026-12-02**\n\nGLM-New\n\n**2026-10-01**\n\nGLM-Old"
        with patch.object(recent, "download", side_effect=[deepseek, zai, b"<html>moved</html>"]):
            rows = recent.news_items("DeepSeek", start, stop) + recent.news_items("Z.ai / GLM", start, stop)
            self.assertEqual([(r["published"], r["title"]) for r in rows],
                             [("2026-12-02", title) for title in ("A", "B", "GLM-New")])
            self.assertEqual(len({r["url"] for r in rows}), 3)
            with self.assertRaisesRegex(ValueError, "核对原页"):
                recent.news_items("DeepSeek", start, stop)

    def test_official_source_wins_over_newer_secondary_and_duplicate_links(self):
        def fetch(name, start, stop):
            stamp = start.date().isoformat() if name == "DeepSeek" else (stop - start.resolution).isoformat()
            urls = ["shared"] if name == "DeepSeek" else ["shared", "secondary"]
            return [{"source": name, "published": stamp, "title": url, "url": url} for url in urls]

        stream = StringIO()
        with patch.dict(recent.NEWS_SOURCES, {"Hugging Face Blog": "feed", "DeepSeek": "page"}, clear=True), \
                patch.object(recent, "news_items", side_effect=fetch), \
                patch.object(sys, "argv", ["recent.py", "feeds"]), redirect_stdout(stream):
            self.assertEqual(recent.main(), 0)
        self.assertEqual([r["source"] for r in json.loads(stream.getvalue())["items"]], ["DeepSeek", "Hugging Face Blog"])


if __name__ == "__main__":
    unittest.main()
