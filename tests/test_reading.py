import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import datetime
from io import StringIO
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / ".agents/skills/paper-reading/scripts"))
import daily
import source


class ReadingTests(unittest.TestCase):
    def test_repo_search_preserves_qualifiers_and_partial_github_results(self):
        query = "C++ transformer in:description"
        repo = {"full_name": "org/tutorial", "html_url": "https://github.com/org/tutorial",
                "stargazers_count": 47, "license": None}
        page = {"incomplete_results": True, "items": [repo]}
        with patch.object(source, "download", return_value=json.dumps(page)) as get:
            result = source.search_repositories(query, 3)
        params = parse_qs(urlsplit(get.call_args.args[0]).query)
        self.assertEqual(params, {"q": [query], "sort": ["stars"], "order": ["desc"], "per_page": ["3"]})
        self.assertTrue(result["incomplete"])
        candidate, = result["repositories"]
        self.assertEqual((candidate["stars"], candidate["license"]), (47, None))
        self.assertIsNotNone(datetime.fromisoformat(result["checkedAt"]).tzinfo)

    def test_topic_cli_supplies_screening_evidence_and_preserves_title_search(self):
        paper = {"id": "2601.03515", "title": "A", "authors": [{"name": "B"}],
                 "publishedAt": "2026-01-07", "summary": "Study of topic C"}
        payload = json.dumps([{"paper": paper, "publishedAt": "2026-02-01"}])
        with patch.object(source, "download", return_value=payload) as get:
            stream = StringIO()
            with patch.object(sys, "argv", ["source.py", "topic", "A & C", "--limit", "12"]), redirect_stdout(stream):
                source.main()
            params = parse_qs(urlsplit(get.call_args.args[0]).query)
            self.assertEqual(params, {"q": ["A & C"], "limit": ["12"]})
            candidate, = json.loads(stream.getvalue())
            self.assertEqual(candidate["abstract"], paper["summary"])
            self.assertEqual(candidate["publishedAt"], paper["publishedAt"])
            self.assertEqual(candidate["url"], "https://arxiv.org/abs/2601.03515")
            self.assertEqual(source.search("A"), [{"id": paper["id"], "title": "A", "authors": ["B"]}])

    def test_explicit_revision_stays_on_arxiv_and_pdf_fallback(self):
        pid = source.paper_id("https://arxiv.org/pdf/1706.03762v1.pdf?download=1")
        with tempfile.TemporaryDirectory() as tmp, patch.object(
            source, "download", side_effect=[b"<h1>Abstract</h1>", b"%PDF-1.7"]
        ) as get:
            result = source.fetch(pid, Path(tmp))
            self.assertEqual(result["source"], "https://arxiv.org/pdf/1706.03762v1")
            self.assertEqual(Path(result["file"]).read_bytes(), b"%PDF-1.7")
            self.assertEqual(get.call_count, 2)

    def test_hub_discussion_is_not_a_manuscript(self):
        fallback = b"URL Source: https://huggingface.co/papers/1706.03762\n## 1 Discussion\n## 2 Replies\n" + b"x" * 2200
        with tempfile.TemporaryDirectory() as tmp, patch.object(
            source, "download", side_effect=[fallback, b"<article><section>paper</section></article>"]
        ):
            result = source.fetch("1706.03762", Path(tmp))
            self.assertTrue(result["file"].endswith("paper.html"))

    def test_daily_follows_short_pages_deduplicates_and_detects_repeats(self):
        a = {"paper": {"id": "1706.03762", "title": "A"}}
        b = {"paper": {"id": "2307.03172", "title": "B"}}
        pages = [json.dumps(page) for page in ([a], [a, b], [])]
        with patch.object(daily, "download", side_effect=pages):
            self.assertEqual([r["title"] for r in daily.fetch_list("2026-11-30")], ["A", "B"])
        with patch.object(daily, "download", return_value=json.dumps([a])):
            with self.assertRaisesRegex(ValueError, "无法确认列表完整"):
                daily.fetch_list("2026-11-30")

    def test_index_reuses_notes_and_counts_partial_coverage(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            papers = []
            for i, state in enumerate(daily.STATES):
                pid = f"2611.{i:05d}"
                papers.append({"id": pid, "title": "A | B"})
                if state != "待读":
                    content = f"# A\n\n- 第一单位：Example\n- 阅读状态：{state}\n\n## 阅读笔记\n"
                    source.atomic_write(root / "papers" / (pid + ".md"), content.encode())
            index = daily.render_index(root, "2026-11-30", papers)
            for state in daily.STATES:
                self.assertIn(f"{state} 1", index)
            self.assertIn(r"A \| B", index)
            self.assertIn("../../papers/2611.00000.md", index)
            self.assertIn("https://huggingface.co/papers/2611.00003", index)
            rows = [line.split(" | ") for line in index.splitlines() if line.startswith("| ")]
            col = rows[0].index("数据来源")
            self.assertEqual([row[col] for row in rows[1:]], ["待补核", "待补核", "待补核", "待读"])

    def test_citation_status_stays_with_the_paper(self):
        records = {
            "2612.00001": "0 次（2026-12-03）",
            "2612.00002": "未核实，2026-12-03 标题查询受限",
            "2612.00003": "123 次，快照日期 2026-11-01",
        }
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for pid, citations in records.items():
                note = f"# {pid}\n\n- 数据来源：语料 {pid}\n- 阅读状态：全文已读\n- Google Scholar 引用次数：{citations}\n"
                if pid == "2612.00002":
                    note += "- 其他来源引用次数：DataCite 0 次（2026-12-03）\n"
                source.atomic_write(root / "papers" / (pid + ".md"), note.encode())
            papers = [{"id": pid, "title": pid} for pid in [*records, "2612.00004"]]
            index = daily.render_index(root, "2026-12-03", papers)
            rows = [line.split(" | ") for line in index.splitlines() if line.startswith("| ")]
            col = rows[0].index("Google Scholar 引用次数")
            self.assertEqual([row[col] for row in rows[1:]], [*records.values(), "待查询"])
            col = rows[0].index("其他来源引用次数")
            self.assertEqual([row[col] for row in rows[1:]], ["—", "DataCite 0 次（2026-12-03）", "—", "—"])
            col = rows[0].index("数据来源")
            self.assertEqual([row[col] for row in rows[1:]], [*(f"语料 {pid}" for pid in records), "待读"])


if __name__ == "__main__":
    unittest.main()
