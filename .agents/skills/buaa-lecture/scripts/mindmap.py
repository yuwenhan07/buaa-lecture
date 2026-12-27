"""One public outline for the offline HTML and the editable Xmind workbook."""
import base64
from html import escape
from pathlib import Path
import re

from mapbook import lesson_book, uid

SOURCES = {
    "slide": "投影", "board": "板书", "oral": "口述整理", "heard": "已核听",
    "asr": "语音识别", "related": "相关片段", "chapter": "段落", "pdf": "课件", "ai": "AI 补充"
}


def label(obj, key):
    value = obj.get(key) if isinstance(obj, dict) else None
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"思维导图缺少有效的 {key}")
    return value.strip()


def stamp(value):
    if value is None:
        return ""
    if isinstance(value, str):
        t = 0
        for s in value.split(":"):
            t = 60 * t + int(s)
    else:
        t = int(value)
    return f"{t//3600:02}:{t//60%60:02}:{t%60:02}"


def public_outline(record, targets):
    """Use after the host's lesson/evidence checks. Never copy raw records or file paths."""
    cards = record["cards"]
    if not {"mindmap", "answer", "takeaways"}.intersection(record) and not any("node" in c for c in cards):
        return None
    if (not cards or len(cards) != len(targets) or len(set(targets)) != len(cards) or
            any(not re.fullmatch(r'[a-zA-Z0-9_-]+', target) for target in targets)):
        raise ValueError("思维导图与详解必须一一对应")
    if ("answer" in record) != ("takeaways" in record):
        raise ValueError("请同时给出主问题的结论 answer 和每个分支的小结 takeaways")
    root = label(record, "mindmap")
    title = label(record, "title") if "title" in record else root
    answer = label(record, "answer") if "answer" in record else ""
    evidence = {e["id"]: e for e in record.get("evidence", [])}

    def anchor(key):
        if key not in evidence:
            raise ValueError("引用了未知证据 " + str(key))
        return evidence[key]

    def locations(keys):
        result = []
        for key in keys:
            ev = anchor(key)
            when = stamp(ev.get("t"))
            if when:
                mark = SOURCES[ev["kind"]] + " " + when
                if mark not in result:
                    result.append(mark)
        return result

    takeaways = record.get("takeaways", {})
    if not isinstance(takeaways, dict):
        raise ValueError("takeaways 应以分支文字为键")
    groups = {}
    for i, (card, target) in enumerate(zip(cards, targets), 1):
        node = card.get("node")
        branch, term, point = (label(node, k) for k in ("branch", "term", "point"))
        group = groups.setdefault(branch, dict(question=branch, answer="", leaves=[]))
        trap = label(node, "trap") if "trap" in node else ""
        rows = card.get("rows", [])
        steps = card.get("steps", [])
        # Use the first cited teaching event, never the first timestamp elsewhere on the page.
        refs = ([card["ref"]] if "ref" in card else
                [key for r in rows + steps if r.get("source") != "ai" for key in r.get("refs", [])])
        if "ref" in node:
            key = label(node, "ref")
            if key not in refs or anchor(key).get("t") is None:
                raise ValueError(f"{term} 的导图时间应来自同一卡已引用的课堂内容")
            refs = [key]
        primary = next((a for a in map(anchor, refs) if a.get("t") is not None), {})
        clock = stamp(primary.get("t"))
        kind = SOURCES.get(primary.get("kind"), "")
        notes = [card.get("title", term)]
        if card.get("summary") and card["summary"].strip("。 ") != point.strip("。 "):
            notes.append(card["summary"])
        if trap:
            notes.append("易错点 · AI 提醒\n" + trap)
        for j, row in enumerate(rows + steps, 1):
            ai = row.get("ai") is True or row.get("source") == "ai"
            keys = [row["ref"]] if row.get("ref") else row.get("refs", [])
            marks = locations(keys)
            prefix = "AI 补充" if ai else SOURCES.get(row.get("source"), "")
            if ai and marks and not marks[0].startswith("相关片段"):
                marks[0] = "参照" + marks[0]
            name = row.get("label") or row.get("title") or ""
            if j > len(rows):
                name = f"{j-len(rows)}. " + (name or "推导")
            line = " · ".join(x for x in (name, prefix if ai or not marks else "", *marks) if x)
            notes.append("\n".join(x for x in (line, row.get("text"), row.get("why")) if x))
        if card.get("experiment"):
            lab = card["experiment"]
            runs = [f'{lab["parameter"]} = {case["value"]}　{case["result"]}' for case in lab["cases"]]
            notes.append("\n".join(["对照练习 · AI 整理", lab["question"], *runs]))
        quizzes = ([card["quiz"]] if card.get("quiz") else
                   [q for q in record.get("quiz", []) if q["topic"] == card.get("id")])
        for q in quizzes:
            opts = [f"{chr(65+j)}. {o['text']}" for j, o in enumerate(q.get("options", []))]
            keys = [q["ref"]] if q.get("ref") else q.get("refs", [])
            lines = ["自测 · AI 整理", q["q"], *opts]
            if q.get("hint"):
                lines.append("提示　" + q["hint"])
            lines.append("答案　" + q["a"])
            marks = locations(keys)
            if marks:
                lines.append("回看　" + " · ".join(marks))
            notes.append("\n".join(lines))
        group["leaves"].append(dict(n=i, term=term, point=point, time=clock, kind=kind,
                                    target=target, practice=bool(card.get("experiment")), notes="\n\n".join(notes)))
    if "takeaways" in record:
        if set(takeaways) != set(groups):
            raise ValueError("takeaways 与实际分支不一致，核对缺失、多余或改名的分支")
        for key, group in groups.items():
            group["answer"] = label(takeaways, key)
    return dict(root=root, title=title, answer=answer, groups=list(groups.values()), mediaKind=record.get("mediaKind"),
                lead=record.get("lead", ""), note=record.get("note", ""))


def download_name(title):
    return (re.sub(r'[\x00-\x1f/\\:*?"<>|]', "-", title).strip(" .")[:70] or "课堂导图") + ".xmind"


def build_map(record, targets, *, local_file=None):
    outline = public_outline(record, targets)
    if outline is None:
        return "", None
    outline["book_id"] = uid()
    book = lesson_book(outline)
    href = local_file or "data:application/octet-stream;base64," + base64.b64encode(book).decode()
    return diagram(outline, href), book


def render_map(record, targets):
    return build_map(record, targets)[0]


def diagram(outline, href):
    groups = outline["groups"]
    count = sum(len(g["leaves"]) for g in groups)
    # A contiguous split keeps the question order. A single branch uses the full row.
    split = min(range(1, len(groups)), key=lambda i: abs(count-2*sum(
        len(g["leaves"]) for g in groups[:i])), default=0)
    sides = [[], []]
    for i, group in enumerate(groups, 1):
        leaves = []
        for entry in group["leaves"]:
            clock = entry["time"]
            timing = f'<time title="{entry["kind"]}">{clock}</time>' if clock else ""
            leaves.append(
                f'<a class="mm-leaf" data-n="{entry["n"]}" href="#{entry["target"]}">'
                f'<span class="mm-num">{entry["n"]:02}</span>'
                f'<strong>{escape(entry["term"])}</strong>{timing}'
                f'<span class="mm-point">{escape(entry["point"])}</span></a>')
        summary = f'<span class="mm-sum">{escape(group["answer"])}</span>' if group["answer"] else ""
        sides[int(i > split)].append(
            f'<div class="mm-branch mm-c{(i-1)%5}">'
            f'<button type="button" aria-expanded="true" aria-controls="mm-{i}">'
            f'<span>{escape(group["question"])}</span>{summary}</button>'
            f'<div class="mm-leaves" id="mm-{i}">{"".join(leaves)}</div></div>')
    takeaway = f'<p class="mm-answer">{escape(outline["answer"])}</p>' if outline["answer"] else ""
    trials = [leaf for g in groups for leaf in g["leaves"] if leaf.get("practice")]
    exercises = " ".join(
        f'<a class="mm-practice" href="#lab-{x["target"]}">{escape(x["term"])} · 换个条件试试 →</a>'
        for x in sorted(trials, key=lambda x: x["n"]))
    layout = "mm-both" if split else "mm-single"
    name = "AI 专题导图" if outline.get("focus") else "思维导图"
    hint = ("点节点看串讲与出处。编号按专题顺序排列，时间对应各自的原课。" if outline.get("focus") else
            "点分支看小结，点节点读详解。编号按原始顺序排列。")
    aria = "专题思维导图" if outline.get("focus") else "思维导图"
    first = min((x for g in groups for x in g["leaves"]), key=lambda x: x["n"])
    continuous = "#s-cards" if outline.get("mediaKind") else "#topics"
    read = "" if outline.get("focus") else (
        f'<a class="mm-start" href="#{first["target"]}">从头读 →</a>'
        f'<a class="mm-scroll" href="{continuous}">浏览全文</a>')
    return (
        f'<div id="mindmap" data-book="{outline["book_id"]}" role="region" aria-label="{aria}">'
        f'<div class="mm-bar"><b>{name} <small>{len(groups)} 支 · {count} 点</small></b>'
        '<input type="search" class="mm-search" placeholder="搜索节点与详解" aria-label="搜索节点与详解">'
        '<button type="button" class="mm-all">只看主干</button>'
        '<button type="button" class="mm-recall" aria-pressed="false">遮住结论</button>'
        f'<a class="mm-download" download="{escape(download_name(outline["title"]))}" '
        f'href="{escape(href)}">↓ Xmind</a></div>'
        '<div class="mm-found" role="status" hidden></div>'
        f'{takeaway}<div class="mm-tree {layout}">'
        '<svg class="mm-paths" aria-hidden="true"></svg>'
        f'<div class="mm-root">{escape(outline["root"])}</div>'
        f'<div class="mm-side mm-left">{"".join(sides[0])}</div>'
        f'<div class="mm-side mm-right">{"".join(sides[1])}</div></div>'
        f'<div class="mm-hint"><span>{hint}</span>{read}{exercises}</div></div>')


def map_assets():
    return (Path(__file__).resolve().parents[1] / "assets/mindmap.html").read_text(encoding="utf8")
