"""在指定时间窗内，从 arXiv 或一手订阅源获取 AI 动态候选。"""

import argparse
import json
import re
import sys
import xml.etree.ElementTree as ET
from calendar import monthrange
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, time, timedelta, timezone
from email.utils import parsedate_to_datetime
from html import unescape
from http.client import HTTPException
from urllib.parse import quote, urlencode
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from source import ARXIV, download, paper_id


NEWS_SOURCES = {
    "OpenAI News": "https://openai.com/news/rss.xml",
    "Anthropic": "https://platform.claude.com/docs/en/release-notes/feed.xml",
    "Google DeepMind": "https://deepmind.google/blog/rss.xml",
    "Google AI": "https://blog.google/innovation-and-ai/technology/ai/rss/",
    "DeepSeek": "https://api-docs.deepseek.com/updates/",
    "Z.ai / GLM": "https://docs.z.ai/release-notes/new-released.md",
    "Qwen": "https://qwen.ai/research/rss",
    "Hugging Face Blog": "https://huggingface.co/blog/feed.xml",
    "GitHub Changelog": "https://github.blog/changelog/feed/",
}
SUPPLEMENTARY = {"Hugging Face Blog", "GitHub Changelog"}
AI_CATEGORIES = "(cat:cs.AI OR cat:cs.CL OR cat:cs.CV OR cat:cs.LG OR cat:cs.RO OR cat:stat.ML)"


def date_window(days, through, now, *, months=None):
    end = through or now.date()
    if end > now.date():
        raise ValueError("截止日期晚于当前日期")
    if months is None:
        if days < 1:
            raise ValueError("--days 应为正整数")
        first = end - timedelta(days=days - 1)
    else:
        if months < 1:
            raise ValueError("--months 应为正整数")
        year, month_index = divmod(end.year * 12 + end.month - 1 - months, 12)
        month = month_index + 1
        first = date(year, month, min(end.day, monthrange(year, month)[1]))
    start = datetime.combine(first, time.min, now.tzinfo)
    stop = datetime.combine(end + timedelta(days=1), time.min, now.tzinfo)
    return start, min(stop, now + timedelta(microseconds=1))


def arxiv_items(terms, start, stop, limit):
    if limit < 1:
        raise ValueError("--limit 应为正整数")
    phrases = [" ".join(term.replace('"', ' ').split()) for term in terms]
    if any(not phrase for phrase in phrases):
        raise ValueError("请输入非空检索词")
    clauses = [f'(ti:"{phrase}" OR abs:"{phrase}")' for phrase in phrases]
    topic = "(" + " OR ".join(clauses) + ")" if clauses else AI_CATEGORIES
    first = start.astimezone(timezone.utc).strftime("%Y%m%d%H%M")
    last = (stop - timedelta(microseconds=1)).astimezone(timezone.utc).strftime("%Y%m%d%H%M")
    params = {"search_query": f"{topic} AND submittedDate:[{first} TO {last}]",
              "sortBy": "submittedDate", "sortOrder": "descending", "max_results": limit}
    root = ET.fromstring(download("https://export.arxiv.org/api/query?" + urlencode(params)))
    if root.tag != "{http://www.w3.org/2005/Atom}feed":
        raise ValueError("arXiv 未返回 Atom feed")
    for entry in root.findall("{*}entry"):
        if entry.findtext("{*}title", "").strip() == "Error":
            raise ValueError(entry.findtext("{*}summary", "arXiv 检索失败"))
        pid = paper_id(entry.findtext("{*}id", ""))
        published = datetime.fromisoformat(entry.findtext("{*}published", "").replace("Z", "+00:00"))
        if start <= published < stop:
            yield {"source": "arXiv", "published": published.astimezone(start.tzinfo).isoformat(),
                   "title": " ".join(entry.findtext("{*}title", "").split()), "url": f"{ARXIV}/abs/{pid}",
                   "abstract": " ".join(entry.findtext("{*}summary", "").split())}


def dated_releases(name, data):
    url = NEWS_SOURCES[name]
    if name == "Z.ai / GLM":
        for day, title in re.findall(r"^\*\*(\d{4}-\d{2}-\d{2})\*\*[ \t]*\r?\n\s*([^\r\n]+)", data, re.M):
            yield day, title.strip(), url.removesuffix(".md") + "#:~:text=" + quote(title.strip(), safe="")
        return
    # DeepSeek groups one or more named updates under each dated h2.
    day = None
    for level, anchor, content in re.findall(r'<h([23])\b[^>]*\bid="([^"]+)"[^>]*>(.*?)</h\1>', data, re.S):
        if level == "2":
            match = re.fullmatch(r"date-(\d{4}-\d{2}-\d{2})", anchor)
            day = match[1] if match else None
        elif day:
            title = unescape(re.sub("<[^>]+>", "", content)).replace("\u200b", "").strip()
            if title:
                yield day, title, url + "#" + anchor


def news_items(name, start, stop):
    data = download(NEWS_SOURCES[name])
    if name in ("DeepSeek", "Z.ai / GLM"):
        rows = list(dated_releases(name, data.decode("utf-8")))
        if not rows:
            raise ValueError("未识别到带日期的官方更新，需核对原页")
        last_day = (stop - timedelta(microseconds=1)).date()
        return [{"source": name, "published": day, "title": title, "url": link}
                for day, title, link in rows if start.date() <= date.fromisoformat(day) <= last_day]
    root = ET.fromstring(data)
    channel = root.find("channel")
    if channel is None:
        raise ValueError("未返回 RSS channel")
    items = []
    for item in channel.findall("item"):
        title = item.findtext("title")
        link = item.findtext("link")
        stamp = item.findtext("pubDate")
        if not (title and link and stamp):
            continue
        try:
            published = parsedate_to_datetime(stamp)
        except (ValueError, OverflowError):
            continue
        if published.tzinfo is None:
            continue
        if start <= published < stop:
            items.append({"source": name, "published": published.astimezone(start.tzinfo).isoformat(),
                          "title": " ".join(title.split()), "url": link.strip()})
    return items


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    shared = argparse.ArgumentParser(add_help=False)
    span = shared.add_mutually_exclusive_group()
    span.add_argument("--days", type=int, default=7, help="含截止日在内的日历日数，默认 7")
    span.add_argument("--months", type=int, help="从截止日期向前回溯的月数，含起止日期")
    shared.add_argument("--through", type=date.fromisoformat, help="截止日期 YYYY-MM-DD，默认今天")
    shared.add_argument("--timezone", default="Asia/Shanghai", help="解释日期和显示时间的时区")
    commands = parser.add_subparsers(dest="source", required=True)
    arxiv = commands.add_parser("arxiv", parents=[shared], help="按首次提交日期检索 arXiv")
    arxiv.add_argument("terms", nargs="*", help="同一主题的英文检索词或短语，取并集；省略时取 AI 分类")
    arxiv.add_argument("--limit", type=int, default=15, help="本次 arXiv 检索的候选上限")
    commands.add_parser("feeds", parents=[shared], help="读取六个优先团队的官方订阅与更新日志，再补充其他订阅")
    args = parser.parse_args()
    try:
        now = datetime.now(ZoneInfo(args.timezone))
        start, stop = date_window(args.days, args.through, now, months=args.months)
    except (ValueError, ZoneInfoNotFoundError, OverflowError) as exc:
        parser.error(str(exc))
    items, errors = [], {}
    failures = (OSError, HTTPException, ET.ParseError, ValueError)
    if args.source == "arxiv":
        try:
            items = list(arxiv_items(args.terms, start, stop, args.limit))
        except failures as exc:
            errors["arXiv"] = str(exc)
        source_count = 1
    else:
        with ThreadPoolExecutor(max_workers=len(NEWS_SOURCES)) as pool:
            jobs = {name: pool.submit(news_items, name, start, stop) for name in NEWS_SOURCES}
            for name, job in jobs.items():
                try:
                    items.extend(job.result())
                except failures as exc:
                    errors[name] = str(exc)
        source_count = len(NEWS_SOURCES)
    # Official pages sometimes publish only a calendar date. Keep that precision in the output.
    def priority(item):
        timestamp = datetime.fromisoformat(item["published"])
        if timestamp.tzinfo is None:
            timestamp = timestamp.replace(tzinfo=start.tzinfo)
        return item["source"] not in SUPPLEMENTARY, timestamp.timestamp()

    ordered = {}
    for item in sorted(items, key=priority, reverse=True):
        ordered.setdefault(item["url"], item)
    print(json.dumps({"from": start.date().isoformat(), "through": str(args.through or now.date()),
                      "timezone": args.timezone, "items": list(ordered.values()), "errors": errors},
                     ensure_ascii=False, indent=2))
    return int(len(errors) == source_count)


if __name__ == "__main__":
    sys.exit(main())
