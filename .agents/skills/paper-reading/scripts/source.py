"""Find papers and related GitHub repositories, or fetch a readable arXiv paper."""

import argparse
import gzip
import json
import os
import re
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen


HF = "https://huggingface.co"
ARXIV = "https://arxiv.org"
ID = re.compile(r"(?:\d{4}\.\d{4,5}|[a-zA-Z][\w.-]*/\d{7})(?:v[1-9]\d*)?")


def paper_id(value):
    value = value.strip().removeprefix("arXiv:")
    url = urlsplit(value)
    if url.scheme in ("http", "https"):
        prefixes = {
            "arxiv.org": ("/abs/", "/html/", "/pdf/"),
            "export.arxiv.org": ("/abs/", "/pdf/"),
            "huggingface.co": ("/papers/",),
            "hf.co": ("/papers/",),
        }
        path = url.path.rstrip("/")
        host = (url.hostname or "").removeprefix("www.")
        for prefix in prefixes.get(host, ()):
            if path.startswith(prefix):
                value = path[len(prefix):].removesuffix(".pdf").removesuffix(".md")
                break
    if not ID.fullmatch(value):
        raise ValueError(f"无法识别 arXiv ID：{value}")
    return value


def download(url):
    request = Request(url, headers={"User-Agent": "paper-reading/1.0"})
    for attempt in range(3):
        try:
            with urlopen(request, timeout=35) as response:
                data = response.read()
                encoding = response.headers.get("Content-Encoding", "").strip().lower()
                if encoding == "gzip" and data.startswith(b"\x1f\x8b"):
                    return gzip.decompress(data)
                return data
        except HTTPError as exc:
            if exc.code not in (429, 500, 502, 503, 504) or attempt == 2:
                raise
        except (URLError, TimeoutError):
            if attempt == 2:
                raise
        time.sleep(2 ** attempt)


def atomic_write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(dir=path.parent)
    temp = Path(name)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def search(query, *, limit=5, include_abstract=False):
    if limit < 1:
        raise ValueError("候选篇数必须大于零")
    url = HF + "/api/papers/search?" + urlencode({"q": query, "limit": limit})
    result = []
    for item in json.loads(download(url)):
        paper = item.get("paper", item)
        candidate = {
            "id": paper["id"], "title": paper["title"],
            "authors": [author["name"] for author in paper.get("authors", [])],
        }
        if include_abstract:
            candidate.update({
                "abstract": paper.get("summary") or item.get("summary", ""),
                "publishedAt": paper.get("publishedAt"),
                "url": f"{ARXIV}/abs/{paper['id']}",
            })
        result.append(candidate)
    return result


def search_repositories(query, limit):
    if not query.strip() or not 1 <= limit <= 100:
        raise ValueError("请输入 GitHub 检索词，候选仓库数应为 1 到 100")
    params = {"q": query, "sort": "stars", "order": "desc", "per_page": limit}
    page = json.loads(download("https://api.github.com/search/repositories?" + urlencode(params)))
    repositories = [
        {
            "name": repo["full_name"], "description": repo.get("description"), "url": repo["html_url"],
            "stars": repo["stargazers_count"], "license": (repo.get("license") or {}).get("spdx_id"),
        }
        for repo in page["items"]
    ]
    return {"checkedAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "incomplete": page["incomplete_results"], "repositories": repositories}


def fetch(pid, cache):
    folder = cache / pid.replace("/", "--")
    sources = [
        ("paper.html", f"{ARXIV}/html/{pid}"),
        ("paper.pdf", f"{ARXIV}/pdf/{pid}"),
    ]
    # The HF conversion may represent the latest revision of a paper.
    if not re.search(r"v\d+$", pid):
        sources.insert(0, ("paper.md", f"{HF}/papers/{pid}.md"))
    errors = []
    for name, url in sources:
        try:
            data = download(url)
            if name == "paper.md":
                # HF can return a discussion page or abstract with HTTP 200.
                article = data.decode("utf-8", "replace")
                headings = re.findall(r"^#{1,6}\s+\d+(?:\.\d+)*\s+\S", article, re.M)
                hub_page = re.search(r"^URL Source: https?://(?:huggingface\.co|hf\.co)/papers/", article, re.M)
                valid = not hub_page and len(headings) >= 2 and len(article) > 2000
            elif name == "paper.html":
                valid = b"<article" in data.lower() and b"<section" in data.lower()
            else:
                valid = data.lstrip().startswith(b"%PDF-")
            if not valid:
                errors.append(f"{url}：未识别为论文正文")
                continue
        except (OSError, ValueError) as exc:
            errors.append(f"{url}：{exc}")
            continue
        path = folder / name
        atomic_write(path, data)
        return {"id": pid, "file": str(path), "source": url, "attempts_before_success": errors}
    raise ValueError("\n".join(errors))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("search").add_argument("title")
    topic = commands.add_parser("topic", help="按研究方向检索候选，带摘要和原文链接")
    topic.add_argument("query")
    topic.add_argument("--limit", type=int, default=10, help="本次检索的候选篇数")
    repos = commands.add_parser("repos", help="按 star 从高到低查找术语相关的 GitHub 仓库")
    repos.add_argument("query", help="GitHub 仓库检索词，可带搜索限定符")
    repos.add_argument("--limit", type=int, default=10, help="候选仓库数，1 到 100")
    read = commands.add_parser("fetch")
    read.add_argument("id_or_url")
    read.add_argument("--cache", type=Path, default=Path(".paper-reading-cache"))
    args = parser.parse_args()
    try:
        if args.command == "search":
            result = search(args.title)
        elif args.command == "topic":
            result = search(args.query, limit=args.limit, include_abstract=True)
        elif args.command == "repos":
            result = search_repositories(args.query, args.limit)
        else:
            result = fetch(paper_id(args.id_or_url), args.cache)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (OSError, ValueError, KeyError) as exc:
        sys.exit(str(exc))


if __name__ == "__main__":
    main()
