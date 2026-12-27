"""Curate one question across lectures from matched final books and pages, with explicit attribution."""
from html import escape
from pathlib import Path
import re
from string import Template

from library import lesson_data, relative
from mapbook import lesson_book, uid, write_new
from mindmap import diagram, label, map_assets


def build_focus(output, plan, *, index=None, verbose=True):
    output = Path(output)
    book = output.with_suffix(".xmind")
    if output.suffix.lower() != ".html":
        raise ValueError("专题输出需要 .html 路径")
    for path in (output, book):
        if path.exists() or path.is_symlink():
            raise FileExistsError("请另存专题，保留已有讲义和个人笔记")
    sources = {}
    for entry in plan["lessons"]:
        key = label(entry, "key")
        if key in sources:
            raise ValueError("来源 key 重复 " + key)
        data = lesson_data(entry)
        if not data["title"] or data["focus"]:
            raise ValueError("专题应从单讲原件选点，不能把另一个专题作为来源")
        sources[key] = data
    groups, body, selected = [], [], set()
    titles = set()
    for block in plan["groups"]:
        question = label(block, "question")
        answer = label(block, "answer")
        if question in titles or not block["items"]:
            raise ValueError("专题分支重复或缺少选点")
        titles.add(question)
        group = dict(question=question, answer=answer, leaves=[])
        cards = []
        for item in block["items"]:
            key, n = label(item, "source"), item["n"]
            if key not in sources or type(n) is not int or n not in sources[key]["hits"]:
                raise ValueError(f"找不到 {key} 的知识点 {n}")
            source = sources[key]
            original = source["hits"][n]
            term = label(item, "term")
            if term != original["term"]:
                raise ValueError(f"{key} 第 {n} 个知识点已变为「{original['term']}」，请按现有原讲义核对选点")
            token = (source["book"], n)
            if token in selected:
                raise ValueError(f"专题重复选择了 {term}")
            selected.add(token)
            i = len(selected)
            why = label(item, "why")
            notes = original["notes"]
            stamp = re.fullmatch(r"[^　\n]+　([0-9]{2,}:[0-5][0-9]:[0-5][0-9])", notes.split("\n", 1)[0])
            when = stamp[1] if stamp else ""
            credit = f'{source["title"]} · 第 {n:02} 点'
            commentary = "AI 串讲\n" + why
            point = label(item, "point") if "point" in item else original["point"]
            entry_notes = "\n\n".join((credit + (" · " + when if when else ""), commentary,
                                        "原讲义摘录\n" + original["point"] + "\n\n" + notes))
            group["leaves"].append(dict(n=i, term=term, point=point, notes=entry_notes,
                                        target=f"p{i}", time=when, kind="原课定位"))
            href = relative(source["page"], output) + original["anchor"]
            place = escape(credit) + (" · " + when if when else "")
            cards.append(
                f'<article id="p{i}"><h3><small>{i:02}</small>{escape(term)}</h3>'
                f'<p>{escape(why)}</p><a class="origin" href="{href}">{place}　查看原讲义 →</a>'
                '<details><summary>展开原讲义摘录</summary>'
                f'<div class="excerpt">{escape(original["point"])}\n\n{escape(notes)}</div></details>'
                '<a class="mm-back" href="#mindmap">↑ 回到专题导图</a></article>')
        body.append(f'<section><div><h2>{escape(question)}</h2><p>{escape(answer)}</p></div>'
                    f'<div>{"".join(cards)}</div></section>')
        groups.append(group)
    if not selected:
        raise ValueError("请先选取知识点")
    title, lead = label(plan, "title"), label(plan, "lead")
    note = "跨讲联系和专题练习由 AI 整理。原讲义的证据类型、局限与课堂时间仍按各讲标注。"
    if plan.get("note"):
        note += label(plan, "note")
    intro = note
    quiz = ""
    if "quiz" in plan:
        question, answer = (label(plan["quiz"], k) for k in ("q", "a"))
        note += "\n\n专题自测 · AI 整理\n" + question + "\n\n答案　" + answer
        quiz = (f'<section class="quiz"><h2>专题自测</h2><div><p>{escape(question)}</p>'
                f'<details><summary>看答案与理由</summary><div class="excerpt">{escape(answer)}</div>'
                '</details></div></section>')
    outline = dict(title=title, root=label(plan, "mindmap"), answer=label(plan, "answer"), lead=lead,
                   note=note, groups=groups, book_id=uid(), focus=True)
    # Diagram shows each original time. Native notes already carry the exact source and time.
    tree = diagram(outline, relative(book, output))
    native = lesson_book(outline)
    back = ""
    if index is not None:
        index = Path(index)
        if index.suffix.lower() not in (".html", ".htm") or index.resolve() == output.resolve():
            raise ValueError("课程入口应指向另一份 HTML 文件")
        back = f'<a href="{relative(index,output)}">← 课程目录</a>'
    template = Path(__file__).resolve().parents[1] / "assets/focus.html"
    page = Template(template.read_text(encoding="utf8")).substitute(
        title=escape(title), lead=escape(lead), intro=escape(intro),
        lessons=len({key for key,n in selected}), points=len(selected), back=back, tree=tree,
        body="".join(body), quiz=quiz, assets=map_assets())
    write_new(book, native)
    with output.open("x", encoding="utf8") as file:
        file.write(page)
    if verbose:
        print(output)
        print(book)
    return output
