"""Build the public blog from dated issues and their matching comics."""

import json
import shutil
from datetime import date
from html import escape
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "_site"
SITE_NAME = "하루 10분 자율주행"


def load_issue(path):
    issue = json.loads(path.read_text(encoding="utf-8"))
    day = date.fromisoformat(issue["date"]).isoformat()
    if path.stem != day:
        raise ValueError(f"Date does not match filename: {path.name}")
    comic = ROOT / "assets" / "comics" / f"{day}.webp"
    if not comic.is_file():
        raise ValueError(f"Missing comic for {day}")
    with comic.open("rb") as image:
        header = image.read(12)
    if header[:4] != b"RIFF" or header[8:] != b"WEBP":
        raise ValueError(f"Invalid WebP for {day}")
    if not 4 <= len(issue["paragraphs"]) <= 5:
        raise ValueError(f"Expected four or five paragraphs for {day}")
    if len(issue["questions"]) != 2 or len(issue["answers"]) != 2:
        raise ValueError(f"Expected two questions and answers for {day}")
    if not issue["sources"]:
        raise ValueError(f"Missing sources for {day}")
    for source in issue["sources"]:
        url = urlsplit(source["url"])
        if url.scheme != "https" or not url.hostname:
            raise ValueError(f"Expected an HTTPS source for {day}")
    return issue


def page(title, content, prefix=""):
    return f'''<!doctype html>
<html lang="ko">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(title)}</title>
<link rel="stylesheet" href="{prefix}assets/style.css">
<header><a href="{prefix}index.html">{SITE_NAME}</a></header>
<main>{content}</main>
</html>
'''


def list_items(items):
    return "".join(f"<li>{escape(item)}</li>" for item in items)


def write_issue(issue):
    day = issue["date"]
    title = escape(issue["title"])
    category = escape(issue["category"])
    intro, *remaining = issue["paragraphs"]
    paragraphs = "\n".join(f"<p>{escape(item)}</p>" for item in remaining)
    sources = "\n".join(
        f'<li><a href="{escape(source["url"], quote=True)}">{escape(source["label"])}</a></li>'
        for source in issue["sources"]
    )
    content = f'''<article>
<p class="meta">자율주행 칼럼 · {category} · <time datetime="{day}">{day}</time></p>
<h1>{title}</h1>
<p>{escape(intro)}</p>
<figure>
<img src="../assets/comics/{day}.webp" alt="{escape(issue['image_alt'], quote=True)}">
<figcaption>본문 사례를 그린 4컷 만화</figcaption>
</figure>
{paragraphs}
<h2>읽고 생각해 보기</h2>
<ol>{list_items(issue['questions'])}</ol>
<h2>참고한 원문</h2>
<ul>{sources}</ul>
<details><summary>해설 보기</summary><ol>{list_items(issue['answers'])}</ol></details>
</article>'''
    (OUTPUT / "posts" / f"{day}.html").write_text(
        page(f"{issue['title']} | {SITE_NAME}", content, "../"), encoding="utf-8"
    )


def main():
    issues = [load_issue(path) for path in sorted((ROOT / "issues").glob("*.json"), reverse=True)]
    if not issues:
        raise ValueError("No issues to publish")
    if OUTPUT.exists():
        shutil.rmtree(OUTPUT)
    (OUTPUT / "posts").mkdir(parents=True)
    shutil.copytree(ROOT / "assets", OUTPUT / "assets")
    for issue in issues:
        write_issue(issue)
    entries = "\n".join(
        f'<li><time class="meta">{issue["date"]} · {escape(issue["category"])}</time>'
        f'<a href="posts/{issue["date"]}.html">{escape(issue["title"])}</a>'
        f'<p>{escape(issue["summary"])}</p></li>'
        for issue in issues
    )
    content = f'''<p class="meta">자율주행 칼럼</p>
<h1>{SITE_NAME}</h1>
<p>자율주행차와 AMR의 기술을 한 편의 글과 네 컷 만화로 풀어봅니다.</p>
<ul class="entries">{entries}</ul>'''
    (OUTPUT / "index.html").write_text(page(SITE_NAME, content), encoding="utf-8")
    (OUTPUT / ".nojekyll").touch()


if __name__ == "__main__":
    main()
