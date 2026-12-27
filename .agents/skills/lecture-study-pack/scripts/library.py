"""Build a searchable offline shelf exclusively from the public one-video deliverables."""
import json
import os
import re
from html import escape
from html.parser import HTMLParser
from pathlib import Path
from string import Template
from urllib.parse import quote

from mapbook import course_book, read_book, write_new


class Anchors(HTMLParser):
    """Read only the map. Never evaluate page JavaScript or copy the lesson's evidence."""
    def __init__(self, page):
        super().__init__()
        self.targets = {}
        self.book = None
        if page.suffix.lower() not in (".html", ".htm"):
            raise ValueError("page 应指向生成的 HTML 页面")
        body = page.read_text(encoding="utf8")
        self.focus = 'data-focus="1"' in body
        if 'id="mindmap"' not in body and 'src="pack.js"' in body:
            source = page.with_name("pack.js").read_text(encoding="utf8").strip()
            data = json.loads(source.removeprefix("window.PACK = ").removesuffix(";"))
            body = data["tree"]
        start = body.find('<div id="mindmap"')
        if start < 0 or '</div>' not in body:
            raise ValueError(f"找不到互动导图，请用新版工具重建 {page.name}")
        self.feed(body[start:].split('class="mm-hint"', 1)[0])
        self.close()

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "div" and a.get("id") == "mindmap":
            self.book = a.get("data-book")
        if tag == "a" and a.get("class") == "mm-leaf":
            n = int(a["data-n"])
            if n in self.targets or not re.fullmatch(r"#[a-zA-Z0-9_-]+", a["href"]):
                raise ValueError("导图的详解编号重复或无效")
            self.targets[n] = a["href"]


def relative(file, index):
    return quote(Path(os.path.relpath(file, index.parent)).as_posix())


def lesson_data(entry):
    """Resolve each knowledge point by lecture number, independent of branch layout."""
    source = entry["file"]
    sheet, = read_book(source, single=True)
    root = sheet["rootTopic"]
    page = entry.get("page", source.with_suffix(".html"))
    if "page" not in entry and not page.exists() and source.name == "lesson.xmind":
        page = source.with_name("index.html")
    ref = Anchors(page)
    if ref.book != root["id"]:
        raise ValueError(f"{page.name} 和 {source.name} 并非同一次构建的一对文件")
    hits = {}
    for branch in root["children"]["attached"]:
        key = branch["title"].replace("\n", "")
        for leaf in branch["children"]["attached"]:
            heading_line, point = leaf["title"].split("\n", 1)
            n, term = heading_line.split("　", 1)
            n = int(n)
            if n not in ref.targets or n in hits:
                raise ValueError(f"请核对详解编号 {n} 和导图")
            hits[n] = dict(term=term, point=point.replace("\n", ""), question=key, anchor=ref.targets[n],
                           notes=leaf.get("notes", {}).get("plain", {}).get("content", ""))
    if not hits or sorted(hits) != sorted(ref.targets):
        raise ValueError("知识点和详解数量不匹配")
    return dict(book=ref.book, title=sheet["title"], page=page, hits=hits, focus=ref.focus,
                question=root["title"].replace("\n", ""))


def lesson_html(entry, index):
    data = lesson_data(entry)
    source, href = entry["file"], relative(data["page"], index)
    heading = entry.get("title") or data["title"]
    question = data["question"]
    hits = {}
    for n, item in data["hits"].items():
        hits[n] = (
            f'<a class="hit" href="{href}{item["anchor"]}" data-question="{escape(item["question"])}">'
            f'<small>{n:02}</small><strong>{escape(item["term"])}</strong>'
            f'<span>{escape(item["point"])}</span></a>')
    card = (
        '<article><div class="lesson">'
        f'<a class="open" href="{href}"><b>{escape(heading)}</b><span>{escape(question)}</span></a>'
        f'<small>{len(hits)} 个知识点</small><a class="native" href="{relative(source, index)}" '
        f'download="{escape(source.name)}" aria-label="下载 {escape(heading)} 的 Xmind">↓ Xmind</a></div>'
        f'<div class="hits" hidden>{"".join(hits[k] for k in sorted(hits))}</div></article>')
    return card, len(hits)


def focus_links(pages, index):
    if not pages:
        return ""
    links = []
    seen = set()
    for page in pages:
        page = Path(page)
        data = lesson_data({"file": page.with_suffix(".xmind"), "page": page})
        if data["book"] in seen or not data["focus"]:
            raise ValueError("请为每个专题各提供一份 focus 生成的网页")
        seen.add(data["book"])
        links.append(f'<a href="{relative(page,index)}">{escape(data["title"])} →</a>')
    return '<div class="focus-links"><b>专题选读</b>' + "".join(links) + '</div>'


def build_library(index, plans, title="课堂导图", *, verbose=True, segmented=False, focus_pages=()):
    index = Path(index)
    if index.suffix.lower() not in (".html", ".htm") or not title.strip() or not plans:
        raise ValueError("请提供入口 HTML、标题和课程清单")
    unit = "段" if segmented else "讲"
    kind = "全课" if segmented else "课程"
    courses, tabs, outputs = [], [], {}
    total = points = 0
    for i, plan in enumerate(plans):
        label = plan["title"].strip()
        book = course_book(plan)
        filename = plan.get("book") or label + "-课程总览.xmind"
        if (not re.fullmatch(r'[^/\\:*?"<>|\x00-\x1f]+\.xmind', filename, re.I) or
                filename.casefold() in (p.name.casefold() for p in outputs)):
            raise ValueError("总图文件名无效或重名，请在清单内填写不同的 book 文件名")
        dest = index.parent / filename
        outputs[dest] = book
        groups = {}
        local_count = 0
        for lesson in plan["lessons"]:
            snippet, count = lesson_html(lesson, index)
            groups.setdefault(lesson.get("group", ""), []).append(snippet)
            local_count += count
        points += local_count
        number = len(plan["lessons"])
        total += number
        tabs.append(f'<button data-course="{i}" aria-pressed="false">{escape(label)}</button>')
        units = []
        for section, cards in groups.items():
            answer = plan.get("takeaways", {}).get(section, "")
            heading = f'<h3>{escape(section)}</h3>' if section else ""
            summary = f'<p>{escape(answer)}</p>' if answer else ""
            units.append('<section><div class="section">' + heading + summary
                         + '</div><div class="cards">' + "".join(cards) + "</div></section>")
        note = f'<p class="note">{escape(plan["note"])}</p>' if plan.get("note") else ""
        courses.append(
            f'<div class="course" data-index="{i}"><div class="course-head">'
            f'<div><h2>{escape(label)}</h2><span>{number} {unit} · {local_count} 个知识点</span></div>'
            f'<a class="book" href="{relative(dest,index)}" download="{escape(filename)}">↓ {kind}总图 · Xmind</a></div>'
            + note + "".join(units) + '</div>')
    template = Path(__file__).resolve().parents[1] / "assets/library.html"
    html = Template(template.read_text(encoding="utf8")).substitute(
        title=escape(title), unit=unit, count=total, points=points, tabs="".join(tabs) if len(plans) > 1 else "",
        courses="".join(courses), focus=focus_links(focus_pages, index))
    for path in [index, *outputs]:
        if path.exists() or path.is_symlink():
            raise FileExistsError(f"请使用新路径，保留已有文件 {path}")
    index.parent.mkdir(parents=True, exist_ok=True)
    for path, book in outputs.items():
        write_new(path, book)
        if verbose:
            print(path)
    with index.open("x", encoding="utf8") as f:
        f.write(html)
    if verbose:
        print(f"{index}　{len(plans)} 门课，{total} {unit}，{points} 个知识点")
