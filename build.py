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
    if "panels" in issue:
        panels = issue["panels"]
        if len(panels) != len(issue["paragraphs"]):
            raise ValueError(f"Expected one panel per paragraph for {day}")
        for panel in panels:
            x, y, width, height = panel["crop"]
            if min(x, y) < 0 or min(width, height) <= 0 or x + width > 1000 or y + height > 1000:
                raise ValueError(f"Panel outside the comic for {day}")
            if not panel["keyword"].strip() or not panel["alt"].strip():
                raise ValueError(f"Missing panel keyword or description for {day}")
            for point in ("anchor", "target"):
                px, py = panel[point]
                if not (x < px < x + width and y < py < y + height):
                    raise ValueError(f"Panel {point} outside its crop for {day}")
            if panel["anchor"] == panel["target"]:
                raise ValueError(f"Panel label and target overlap for {day}")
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
<footer>
<nav aria-label="프로필 링크">
<a href="https://www.linkedin.com/in/taesla">LinkedIn</a> ·
<a href="https://www.youtube.com/@%EC%9D%B4%ED%83%9C%EC%97%B0-g7k">YouTube</a>
</nav>
</footer>
</html>
'''


def list_items(items):
    return "".join(f"<li>{escape(item)}</li>" for item in items)


def comic_annotations(panels, viewport=(0, 0, 1000, 1000), detail=False):
    if not panels:
        return ""
    x, y, width, height = viewport
    guides = []
    labels = []
    kind = "comic-label panel-keyword" if detail else "comic-label"
    for panel in panels:
        ax, ay = panel["anchor"]
        tx, ty = panel["target"]
        line = f'x1="{ax}" y1="{ay}" x2="{tx}" y2="{ty}"'
        guides.append(f'<line class="guide-halo" {line}/><line class="guide-line" {line}/>'
                      f'<circle class="guide-target" cx="{tx}" cy="{ty}" r="5"/>')
        labels.append(
            f'<span class="{kind}" style="left:{100 * (ax - x) / width:.3f}%;'
            f'top:{100 * (ay - y) / height:.3f}%">{escape(panel["keyword"])}</span>'
        )
    return (f'<svg class="comic-guides" viewBox="{x} {y} {width} {height}" '
            f'preserveAspectRatio="none" aria-hidden="true">{"".join(guides)}</svg>'
            + "".join(labels))


def comic_and_paragraphs(issue):
    image = f'../assets/comics/{issue["date"]}.webp'
    figure = f'''<figure>
<div class="full-comic">
<img src="{image}" alt="{escape(issue['image_alt'], quote=True)}">
{comic_annotations(issue.get("panels", []))}
</div>
<figcaption>전체 만화</figcaption>
</figure>'''
    if "panels" not in issue:
        intro, *remaining = issue["paragraphs"]
        return f"<p>{escape(intro)}</p>\n{figure}\n" + "\n".join(
            f"<p>{escape(paragraph)}</p>" for paragraph in remaining
        )

    sections = [figure]
    for paragraph, panel in zip(issue["paragraphs"], issue["panels"]):
        x, y, width, height = panel["crop"]
        sections.append(f'''<figure class="paragraph-panel">
<div class="panel-crop" style="aspect-ratio:{width * 4}/{height * 5}">
<img src="{image}" alt="{escape(panel['alt'], quote=True)}" loading="lazy"
 style="left:{-100 * x / width:.5f}%;top:{-100 * y / height:.5f}%;width:{100000 / width:.5f}%;height:{100000 / height:.5f}%">
{comic_annotations([panel], panel["crop"], detail=True)}
</div>
</figure>
<p>{escape(paragraph)}</p>''')
    return "\n".join(sections)


def write_issue(issue):
    day = issue["date"]
    title = escape(issue["title"])
    category = escape(issue["category"])
    sources = "\n".join(
        f'<li><a href="{escape(source["url"], quote=True)}">{escape(source["label"])}</a></li>'
        for source in issue["sources"]
    )
    content = f'''<article>
<p class="meta">자율주행 칼럼 · {category} · <time datetime="{day}">{day}</time></p>
<h1>{title}</h1>
{comic_and_paragraphs(issue)}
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
