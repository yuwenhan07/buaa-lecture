"""Create editable, offline Xmind files. Combine only the text maps built by this skill."""
import argparse
from collections import Counter
import io
import json
from pathlib import Path
import re
import unicodedata
import uuid
import zipfile

from notemath import plain_math

PALETTE = [("#126D62", "#E3F4EF"), ("#315695", "#EAF0FB"), ("#945117", "#FFF0D9"),
           ("#764695", "#F4EBFB"), ("#B33F52", "#FCECF1")]


def uid():
    return uuid.uuid4().hex[:26]


def wrap(text, width):
    """Balance native lines at phrase boundaries, preserving numbers, units and words."""
    lines = []
    for para in text.splitlines():
        parts = re.findall(r'[A-Za-z0-9_]+(?:[./-][A-Za-z0-9_]+)*|.', para)
        widths = [sum(2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in p) for p in parts]
        remaining = sum(widths)
        while remaining > width:
            limit = remaining / ((remaining + width - 1) // width)
            length, options = 0, []
            for i, size in enumerate(widths[:-1], 1):
                length += size
                if length > width+2 and options:
                    break
                if parts[i] in "，、。；？：！)]）” " or parts[i-1] in "（([“":
                    continue
                score = abs(length - limit)
                if parts[i-1] in "，。；、：":
                    score -= 8
                elif parts[i-1] in "后时下的与 " or "".join(parts[i:i+2]) in {
                        "怎样", "如何", "为何", "什么", "能否", "是否", "得到", "需要", "必须", "可以", "才能", "变为"}:
                    score -= 4
                options.append((score, i, length))
            if not options:
                break
            _, i, size = min(options)
            lines.append("".join(parts[:i]).rstrip())
            parts, widths = parts[i:], widths[i:]
            remaining -= size
        lines.append("".join(parts).rstrip())
    return "\n".join(lines)


def topic(text, role, color=0, *, children=None, notes="", link=None):
    ink, tint = PALETTE[color % len(PALETTE)]
    size, fg, bg = {
        "root": ("18pt", "#FFFFFF", "#124B4A"),
        "branch": ("14pt", ink, tint),
        "leaf": ("12pt", "#203544", "#FFFFFF")
    }[role]
    props = {
        "fo:font-size": size, "fo:color": fg, "fo:font-weight": "400" if role == "leaf" else "600",
        "svg:fill": bg, "line-color": ink, "line-width": "2pt",
        "shape-class": "org.xmind.topicShape.roundedRect", "border-line-width": "0pt"
    }
    item = {"id": uid(), "class": "topic", "title": text, "style": {"id": uid(), "properties": props}}
    if children:
        item["children"] = {"attached": children}
    if role == "root":
        item["structureClass"] = ("org.xmind.ui.map.unbalanced" if len(children or []) > 1
                                  else "org.xmind.ui.logic.right")
        if len(children or []) > 1:
            # The Xmind extension counts the first branches displayed on the right.
            weights = [sum(1 + t["title"].count("\n") for t in walk(c)) for c in children]
            split = min(range(1, len(children)),
                        key=lambda n: abs(sum(weights) - 2 * sum(weights[:n])))
            item["extensions"] = [{"provider": item["structureClass"],
                                   "content": [{"name": "right-number", "content": str(split)}]}]
    if notes:
        item["notes"] = {"plain": {"content": plain_math(notes)}}
    if link:
        item["href"] = "xmind:#" + link
    return item


def sheet(title, root):
    return {"id": uid(), "class": "sheet", "title": title, "rootTopic": root,
            "arrangeableLayerOrder": [root["id"]], "zones": []}


def walk(root):
    yield root
    for child in root.get("children", {}).get("attached", []):
        yield from walk(child)


def validate(sheets):
    if not isinstance(sheets, list) or not sheets:
        raise ValueError("没有可用的画布")
    topics = set()
    ids = set()
    links = set()
    for s in sheets:
        if not s.get("title", "").strip() or s["id"] in ids:
            raise ValueError("画布标题为空或 ID 冲突")
        ids.add(s["id"])
        for t in walk(s["rootTopic"]):
            if not t.get("title", "").strip() or t["id"] in ids:
                raise ValueError("主题为空或 ID 冲突，检查是否重复输入了同一份导图")
            if set(t.get("children", {})) - {"attached"}:
                raise ValueError("只能合并本工具生成的树形导图")
            ids.add(t["id"])
            topics.add(t["id"])
            if t.get("href"):
                links.add(t["href"])
    if links - {"xmind:#" + i for i in topics}:
        raise ValueError("发现断开的主题链接或非内部链接")
    return len(topics), len(links)


def archive(sheets):
    validate(sheets)
    data = {
        "content.json": sheets,
        "metadata.json": {"creator": {"name": "Lecture Maps", "version": "2.0"},
                          "activeSheetId": sheets[0]["id"], "dataStructureVersion": "3", "layoutEngineVersion": "5"},
        "manifest.json": {"file-entries": {"content.json": {}, "metadata.json": {}}},
    }
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as out:
        for name, value in data.items():
            out.writestr(name, json.dumps(value, ensure_ascii=False, separators=(",", ":")))
    return buf.getvalue()


def lesson_book(outline):
    branches = []
    for i, group in enumerate(outline["groups"]):
        leaves = []
        for k in group["leaves"]:
            body = k["notes"]
            if k["time"] and not outline.get("focus"):
                body = k["kind"] + "　" + k["time"] + "\n\n" + body
            heading = f'{k["n"]:02}　{k["term"]}'
            leaves.append(topic(heading + "\n" + wrap(k["point"], 36), "leaf", i, notes=body))
        branches.append(topic(wrap(group["question"], 22), "branch", i,
                              children=leaves, notes=group["answer"]))
    notes = "\n\n".join(x for x in dict.fromkeys([
        outline["title"], outline["answer"], outline["lead"], outline["note"]]) if x)
    root = topic(wrap(outline["root"], 20), "root", children=branches, notes=notes)
    if "book_id" in outline:
        root["id"] = outline["book_id"]
    return archive([sheet(outline["title"], root)])


def read_book(path, *, single=False, with_edits=False):
    with zipfile.ZipFile(path) as z:
        required = {"content.json", "metadata.json", "manifest.json"}
        if not required.issubset(z.namelist()) or len(z.namelist()) != len(set(z.namelist())):
            raise ValueError("Xmind 包缺少必要条目或有重名条目")
        for name in required:
            if z.getinfo(name).file_size > 32 * 1024 * 1024:
                raise ValueError("文本导图文件过大")
        meta = json.loads(z.read("metadata.json"))
        entries = json.loads(z.read("manifest.json"))["file-entries"]
        sheets = json.loads(z.read("content.json"))
        if not {"content.json", "metadata.json"}.issubset(entries):
            raise ValueError("Xmind 目录不完整")
        if single:
            if len(sheets) != 1:
                raise ValueError("一次只接受单张画布的单讲文件，不能重复汇总课程总图")
            extra = (set(z.namelist()) | set(entries)) - required
            if with_edits:
                # Desktop Xmind adds these previews. They are not classroom resources.
                if extra - {"content.xml", "Thumbnails/", "Thumbnails/thumbnail.png"}:
                    raise ValueError("发现图片、附件或未知文件，请在 Xmind 中手动汇总这份导图")
                if any(t.get("image") or t.get("attachment") for t in walk(sheets[0]["rootTopic"])):
                    raise ValueError("仅支持手工改过文字、层级或备注的纯文本单图")
            elif meta.get("creator", {}).get("name") != "Lecture Maps" or extra:
                raise ValueError("请提供工具生成的单讲原版。已改过的纯文本单图可用 combine --with-edits")
            if sheets[0]["rootTopic"].get("href"):
                raise ValueError("中心主题已有链接，汇总不会覆盖它")
        validate(sheets)
        if meta.get("activeSheetId") not in {s["id"] for s in sheets}:
            raise ValueError("默认画布不存在")
        return sheets


def combine(title, lessons, note="", takeaways=None, *, with_edits=False):
    """Keep one independent sheet per video and build a two-way native table of contents."""
    if not lessons or not isinstance(title, str) or not title.strip():
        raise ValueError("需要课程名与至少一份单讲导图")
    groups, sheets, names = {}, [], Counter()
    for lesson in lessons:
        s, = read_book(lesson["file"], single=True, with_edits=with_edits)
        name = lesson.get("title") or s["title"]
        if not isinstance(name, str) or not name.strip():
            raise ValueError("课次名不能为空")
        names[name] += 1
        s["title"] = name if names[name] == 1 else f"{name}（{names[name]}）"
        root = s["rootTopic"]
        prompt = root["title"].replace("\n", "")
        section = lesson.get("group", "")
        if not isinstance(section, str) or section != section.strip():
            raise ValueError("分组名不能有首尾空格")
        groups.setdefault(section, [])
        color = list(groups).index(section) if section else len(sheets)
        entry = topic(wrap(s["title"], 36) + "\n" + wrap(prompt, 36), "leaf", color,
                      notes=root.get("notes", {}).get("plain", {}).get("content", ""), link=root["id"])
        groups[section].append(entry)
        sheets.append(s)
    if len({s["title"] for s in sheets} | {"课程总览"}) != len(sheets)+1:
        raise ValueError("请在课程清单中给重名课次设置不同标题")
    branches = []
    if takeaways is not None and (not isinstance(takeaways, dict) or
            set(takeaways) != set(groups) - {""} or
            any(not isinstance(x, str) or not x.strip() for x in takeaways.values())):
        raise ValueError("请为课程清单中的每个非空分组各写一条小结")
    for i, (group, items) in enumerate(groups.items()):
        if group:
            branches.append(topic(wrap(group, 24), "branch", i, children=items,
                                  notes=(takeaways or {}).get(group, "")))
        else:
            branches.extend(items)
    root = topic(wrap(title.strip(), 20), "root", children=branches,
                 notes="点击条目旁的链接进入分图。点击每张分图中心的链接回到总览。\n\n" + note)
    for s in sheets:
        s["rootTopic"]["href"] = "xmind:#" + root["id"]
    return archive([sheet("课程总览", root)] + sheets)


def write_new(path, blob):
    path = Path(path)
    if path.suffix.lower() != ".xmind":
        raise ValueError("输出文件名应以 .xmind 结尾")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as f:
        f.write(blob)


def load_plan(path):
    plan = json.loads(path.read_text(encoding="utf8"))
    for item in plan["lessons"]:
        for key in ("file", "page"):
            if key in item:
                item[key] = path.parent / item[key]
    return plan


def course_book(plan, *, with_edits=False):
    return combine(plan["title"], plan["lessons"], plan.get("note", ""), plan.get("takeaways"),
                   with_edits=with_edits)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("combine", help="按输入顺序汇总单段原版导图")
    c.add_argument("output", type=Path)
    c.add_argument("inputs", nargs="*", type=Path)
    c.add_argument("--plan", type=Path, help="课程清单 JSON，file 相对清单目录")
    c.add_argument("--title")
    c.add_argument("--with-edits", action="store_true", help="允许汇总 Xmind 另存的纯文本单图，保留文字编辑")
    lib = sub.add_parser("library", help="从单讲导图和网页生成课程总图与离线检索页")
    lib.add_argument("index", type=Path)
    lib.add_argument("plans", type=Path, nargs="+")
    lib.add_argument("--title", default="课堂导图")
    lib.add_argument("--focus", action="append", type=Path, default=[], help="专题网页，可重复传入")
    focus = sub.add_parser("focus", help="按知识点编排跨讲专题，生成 HTML 和同名 Xmind")
    focus.add_argument("output", type=Path)
    focus.add_argument("plan", type=Path)
    focus.add_argument("--index", type=Path, help="可选的课程目录，用于返回链接")
    v = sub.add_parser("check")
    v.add_argument("inputs", nargs="+", type=Path)
    args = parser.parse_args()
    if args.cmd == "focus":
        from focus import build_focus
        build_focus(args.output, load_plan(args.plan), index=args.index)
        return
    if args.cmd == "library":
        from library import build_library
        build_library(args.index, [load_plan(p) for p in args.plans], args.title, focus_pages=args.focus)
        return
    if args.cmd == "combine":
        if args.plan:
            if args.inputs or args.title:
                parser.error("--plan 与逐个指定文件或标题不可混用")
            blob = course_book(load_plan(args.plan), with_edits=args.with_edits)
        else:
            blob = combine(args.title or args.output.stem, [{"file": f} for f in args.inputs],
                           with_edits=args.with_edits)
        write_new(args.output, blob)
        args.inputs = [args.output]
    for path in args.inputs:
        sheets = read_book(path)
        topics, destinations = validate(sheets)
        print(f"{path}　{len(sheets)} 张图，{topics} 个主题，{destinations} 个内部链接目标")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, TypeError, KeyError, OSError, zipfile.BadZipFile, AttributeError) as exc:
        raise SystemExit(f"Xmind: {exc}")
