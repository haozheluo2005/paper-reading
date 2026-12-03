"""Snapshot a Hugging Face Daily Papers date and index the library's reading notes."""

import argparse
import json
import re
import sys
from collections import Counter
from datetime import date
from pathlib import Path
from urllib.parse import urlencode

from source import HF, atomic_write, download, paper_id


STATES = ("全文已读", "仅摘要", "获取失败", "待读")


def fetch_list(day):
    papers = {}
    page = 0
    while True:
        params = {"date": day, "p": page, "limit": 100, "sort": "publishedAt"}
        items = json.loads(download(f"{HF}/api/daily_papers?{urlencode(params)}"))
        if not isinstance(items, list):
            raise ValueError("Daily API 返回了非列表结果")
        if not items:
            return list(papers.values())
        before = len(papers)
        for item in items:
            paper = item["paper"]
            pid = paper_id(paper["id"])
            papers[pid] = {"id": pid, "title": " ".join(paper["title"].split())}
        if len(papers) == before:
            raise ValueError(f"第 {page + 1} 页未新增 ID，无法确认列表完整，请重试")
        page += 1


def note_card(path):
    if not path.is_file():
        return {}, "待读"
    fields = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            break
        match = re.fullmatch(r"- ([^：]+)：(.*)", line)
        if match:
            fields[match[1]] = match[2].strip()
    state = fields.get("阅读状态")
    if state not in STATES:
        print(f"{path} 缺少有效的阅读状态，已列为待读", file=sys.stderr)
        state = "待读"
    return fields, state


def cell(value):
    return value.replace("|", r"\|")


def render_index(root, day, papers):
    counts = Counter()
    rows = []
    for paper in papers:
        pid = paper_id(paper["id"])
        filename = pid.replace("/", "--") + ".md"
        note = root / "papers" / filename
        fields, state = note_card(note)
        counts[state] += 1
        title = re.sub(r"([\[\]\\])", r"\\\1", paper["title"])
        link = f"../../papers/{filename}" if note.is_file() else f"{HF}/papers/{pid}"
        institution = fields.get("第一单位", "—").split("。[", 1)[0]
        citations = fields.get("Google Scholar 引用次数") or ("待查询" if state == "待读" else "未核实")
        data_source = fields.get("数据来源") or ("待读" if state == "待读" else "待补核")
        columns = [
            f"[{title}]({link})", fields.get("论文类型", "—"), data_source,
            institution, citations, fields.get("其他来源引用次数") or "—",
            fields.get("一句话结论", "—"), state,
        ]
        rows.append("| " + " | ".join(map(cell, columns)) + " |")
    stats = " · ".join(f"{state} {counts[state]}" for state in STATES)
    return "\n".join([
        f"# Hugging Face Daily Papers · {day}", "",
        f"共 {len(papers)} 篇 · {stats}", "",
        f"[当天原始列表]({HF}/papers/date/{day})", "",
        "| 论文 | 类型 | 数据来源 | 第一单位 | Google Scholar 引用次数 | 其他来源引用次数 | 一句话结论 | 阅读状态 |",
        "|---|---|---|---|---|---|---|---|", *rows, "",
    ])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["list", "index"])
    parser.add_argument("date", type=date.fromisoformat)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--refresh", action="store_true", help="重新获取当天列表")
    args = parser.parse_args()
    day = args.date.isoformat()
    folder = args.root / "daily" / day
    manifest = folder / "papers.json"
    try:
        if args.command == "index" and args.refresh:
            parser.error("--refresh 仅用于 list")
        if args.command == "list" and (args.refresh or not manifest.exists()):
            papers = fetch_list(day)
            # Only replace a previous snapshot after pagination has finished.
            data = json.dumps(papers, ensure_ascii=False, indent=2) + "\n"
            atomic_write(manifest, data.encode())
        else:
            papers = json.loads(manifest.read_text(encoding="utf-8"))
        index = render_index(args.root, day, papers)
        atomic_write(folder / "README.md", index.encode())
        print(f"{day} · {len(papers)} 篇 · {folder / 'README.md'}")
    except (OSError, ValueError, KeyError) as exc:
        sys.exit(str(exc))


if __name__ == "__main__":
    main()
