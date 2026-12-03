"""Build the public blog from dated issues and their matching comics."""

import json
import shutil
from datetime import date
from functools import cache
from hashlib import sha256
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


def topic_id(value):
    return f"topic-{value.encode('utf-8').hex()}"


def tag_names(issue):
    names = issue.get("tags") or [panel["keyword"] for panel in issue.get("panels", [])]
    return list(dict.fromkeys(names))


def profile_links():
    return '''<a href="https://github.com/taesla" rel="me">GitHub</a>
<a href="https://www.linkedin.com/in/taesla" rel="me">LinkedIn</a>
<a href="https://www.youtube.com/@%EC%9D%B4%ED%83%9C%EC%97%B0-g7k" rel="me">YouTube</a>'''


@cache
def asset_revision(filename):
    return sha256((ROOT / "assets" / filename).read_bytes()).hexdigest()[:12]


@cache
def paper_paths():
    return tuple(sorted((ROOT / "papers").glob("*.json"), reverse=True))


def page(title, content, topics, prefix="", paper_section=False):
    counts = "".join(
        f'<li><a href="{prefix}index.html#{topic_id(topic)}">{escape(topic)} ({total})</a></li>'
        for topic, total in topics.items()
    )
    links = profile_links()
    paper_current = ' aria-current="page"' if paper_section else ""
    return f'''<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(title)}</title>
<link rel="stylesheet" href="{prefix}assets/style.css?v={asset_revision('style.css')}">
<script src="{prefix}assets/search.js?v={asset_revision('search.js')}" defer></script>
</head>
<body>
<a class="skip-link" href="#main">본문으로 건너뛰기</a>
<header class="masthead">
  <nav class="masthead-inner" aria-label="주 메뉴">
    <a class="site-title" href="{prefix}index.html">{SITE_NAME}</a>
    <a class="menu-link" href="{prefix}papers.html"{paper_current}>논문 분석</a>
    <a class="menu-link" href="{prefix}tags.html">태그</a>
    <details class="search-menu">
      <summary aria-label="검색"><span class="search-icon" aria-hidden="true"></span></summary>
      <form action="{prefix}index.html" role="search">
        <label for="site-search">글 검색</label>
        <div class="search-fields">
          <input id="site-search" name="q" type="search" placeholder="제목, 주제, 태그" required>
          <button type="submit">검색</button>
        </div>
      </form>
    </details>
  </nav>
</header>
<div class="columns">
  <aside class="sidebar" aria-label="작성자와 글 분류">
    <div class="author">
      <a class="author-name" href="https://github.com/taesla" rel="me">taesla</a>
      <p>자율주행차와 AMR 기술을 기록합니다.</p>
      <nav class="author-links" aria-label="작성자 링크">{links}</nav>
    </div>
    <nav class="category-menu" aria-label="글 분류">
      <a class="category-root" href="{prefix}index.html">전체 게시글 ({sum(topics.values())})</a>
      <ul>{counts}<li><a href="{prefix}papers.html"{paper_current}>논문 분석 ({len(paper_paths())})</a></li></ul>
    </nav>
  </aside>
  <main id="main">{content}</main>
</div>
<footer class="site-footer">
  <div class="footer-inner">
    <nav class="footer-links" aria-label="프로필 링크">{links}</nav>
    <p>© {SITE_NAME} · <a href="https://mademistakes.com/work/minimal-mistakes-jekyll-theme/">Minimal Mistakes</a> 기반 레이아웃</p>
  </div>
</footer>
</body>
</html>
'''

def list_items(items):
    return "".join(f"<li>{escape(item)}</li>" for item in items)


def comments_section():
    return '''<section class="related" aria-labelledby="comments">
<h2 id="comments">댓글</h2>
<p><a href="https://github.com/taesla/daily-autonomous-driving/issues/1">GitHub에서 댓글 남기기</a> · 글 제목이나 링크를 함께 적어 주세요.</p>
</section>'''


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


def entry(issue, prefix=""):
    day = issue["date"]
    title = escape(issue["title"])
    category = escape(issue["category"])
    tags = " ".join(tag_names(issue))
    return f'''<li class="archive-entry" data-keywords="{escape(tags, quote=True)}">
<h2><a href="{prefix}posts/{day}.html">{title}</a></h2>
<p class="meta"><time datetime="{day}">{day}</time> · {category}</p>
<p>{escape(issue["summary"])}</p>
</li>'''


def article_navigation(issue, issues, index):
    previous = issues[index + 1:index + 2]
    following = issues[index - 1:index] if index else []
    items = [
        f'<a href="{item["date"]}.html"><span>{label}</span>{escape(item["title"])}</a>'
        for label, neighbors in (("이전 글", previous), ("다음 글", following))
        for item in neighbors
    ]
    siblings = [other for other in issues if other["date"] != issue["date"]
                and other["category"] == issue["category"]][:4]
    adjacent = (f'<nav class="pagination" aria-label="이전 글과 다음 글">{"".join(items)}</nav>'
                if items else "")
    related = (f'<section class="related"><h2>관련 글</h2><ul class="entries">'
               f'{"".join(entry(other, "../") for other in siblings)}</ul></section>'
               if siblings else "")
    return adjacent + related


def write_issue(issue, issues, index, topics):
    day = issue["date"]
    title = escape(issue["title"])
    category = escape(issue["category"])
    sources = "\n".join(
        f'<li><a href="{escape(source["url"], quote=True)}">{escape(source["label"])}</a></li>'
        for source in issue["sources"]
    )
    tags = " ".join(
        f'<a href="../tags.html#{topic_id(tag)}">{escape(tag)}</a>' for tag in tag_names(issue)
    )
    tag_line = f'<div class="tag-list"><strong>태그</strong> {tags}</div>' if tags else ""
    content = f'''<article class="post">
<h1>{title}</h1>
<p class="meta"><time datetime="{day}">{day}</time> · <a href="../index.html#{topic_id(issue['category'])}">{category}</a></p>
{comic_and_paragraphs(issue)}
<h2 id="questions">읽고 생각해 보기</h2>
<ol>{list_items(issue['questions'])}</ol>
<h2 id="sources">참고한 원문</h2>
<ul>{sources}</ul>
<details class="answers"><summary>해설 보기</summary><ol>{list_items(issue['answers'])}</ol></details>
{tag_line}
</article>
{comments_section()}
{article_navigation(issue, issues, index)}'''
    (OUTPUT / "posts" / f"{day}.html").write_text(
        page(f"{issue['title']} | {SITE_NAME}", content, topics, "../"), encoding="utf-8"
    )


def paper_table(table):
    heading = "".join(f'<th scope="col">{escape(label)}</th>' for label in table["columns"])
    rows = []
    for name, *values in table["rows"]:
        cells = "".join(f"<td>{escape(value)}</td>" for value in values)
        rows.append(f'<tr><th scope="row">{escape(name)}</th>{cells}</tr>')
    return f'''<div class="paper-table-wrap" role="region" aria-label="실험 결과 표" tabindex="0">
<table class="paper-table"><caption>{escape(table["caption"])}</caption>
<thead><tr>{heading}</tr></thead><tbody>{"".join(rows)}</tbody>
</table></div>'''


def write_papers(topics):
    (OUTPUT / "papers").mkdir()
    entries = []
    for path in paper_paths():
        paper = json.loads(path.read_text(encoding="utf-8"))
        day = date.fromisoformat(paper["date"]).isoformat()
        slug = path.stem
        title = escape(paper["title"])
        summary = escape(paper["summary"])
        meta = f'<time datetime="{day}">{day}</time> · 논문 분석'
        entries.append(f'''<li class="archive-entry">
<h2><a href="papers/{slug}.html">{title}</a></h2>
<p class="meta">{meta}</p><p>{summary}</p></li>''')
        toc = []
        sections = []
        for section in paper["sections"]:
            anchor = escape(section["id"], quote=True)
            heading = escape(section["heading"])
            toc.append(f'<li><a href="#{anchor}">{heading}</a></li>')
            paragraphs = "".join(f"<p>{escape(text)}</p>" for text in section["paragraphs"])
            table = paper_table(section["table"]) if "table" in section else ""
            sections.append(f'<h2 id="{anchor}">{heading}</h2>{paragraphs}{table}')
        source_links = "".join(
            f'<li><a href="{escape(source["url"], quote=True)}">{escape(source["label"])}</a></li>'
            for source in paper["sources"]
        )
        content = f'''<article class="post">
<p class="meta"><a href="../papers.html">논문 분석 목록</a></p>
<h1>{title}</h1>
<p class="meta">{meta}</p>
<p>{summary}</p>
<p><cite>{escape(paper["original_title"])}</cite><br>{escape(paper["authors"])}</p>
<nav aria-label="글 목차"><ul>{"".join(toc)}</ul></nav>
{"".join(sections)}
<h2 id="sources">논문 원문</h2><ul>{source_links}</ul>
</article>
{comments_section()}'''
        (OUTPUT / "papers" / f"{slug}.html").write_text(
            page(f"{paper['title']} | {SITE_NAME}", content, topics, "../", paper_section=True),
            encoding="utf-8",
        )
    archive = f'<h1>논문 분석</h1><ul class="entries">{"".join(entries)}</ul>'
    (OUTPUT / "papers.html").write_text(
        page(f"논문 분석 | {SITE_NAME}", archive, topics, paper_section=True), encoding="utf-8"
    )


def main():
    issues = [load_issue(path) for path in sorted((ROOT / "issues").glob("*.json"), reverse=True)]
    if not issues:
        raise ValueError("No issues to publish")
    if OUTPUT.exists():
        shutil.rmtree(OUTPUT)
    (OUTPUT / "posts").mkdir(parents=True)
    shutil.copytree(ROOT / "assets", OUTPUT / "assets")

    groups = {}
    tags = {}
    for issue in issues:
        groups.setdefault(issue["category"], []).append(issue)
        for tag in tag_names(issue):
            tags.setdefault(tag, []).append(issue)
    topics = {name: len(posts) for name, posts in sorted(groups.items())}

    for index, issue in enumerate(issues):
        write_issue(issue, issues, index, topics)
    write_papers(topics)

    archive = "\n".join(
        f'<section class="archive-group" id="{topic_id(name)}">'
        f'<h2 class="archive-heading">{escape(name)}</h2><ul class="entries">'
        f'{"".join(entry(issue) for issue in groups[name])}</ul></section>'
        for name in topics
    )
    home = f'''<h1>전체 게시글</h1>
<p class="archive-summary">자율주행차와 AMR의 기술을 글과 만화로 풀어봅니다.</p>
<p id="search-status" role="status" hidden></p>
<div id="archive">{archive}</div>'''
    (OUTPUT / "index.html").write_text(page(SITE_NAME, home, topics), encoding="utf-8")

    tag_names_sorted = sorted(tags, key=str.casefold)
    tag_links = " ".join(
        f'<a href="#{topic_id(tag)}">{escape(tag)} ({len(tags[tag])})</a>'
        for tag in tag_names_sorted
    )
    tag_archive = "\n".join(
        f'<section id="{topic_id(tag)}"><h2 class="archive-heading">{escape(tag)}</h2>'
        f'<ul class="entries">{"".join(entry(issue) for issue in tags[tag])}</ul></section>'
        for tag in tag_names_sorted
    )
    tags_page = f'<h1>태그</h1><nav class="tag-list" aria-label="태그 목록">{tag_links}</nav>{tag_archive}'
    (OUTPUT / "tags.html").write_text(page(f"태그 | {SITE_NAME}", tags_page, topics), encoding="utf-8")
    (OUTPUT / ".nojekyll").touch()


if __name__ == "__main__":
    main()
