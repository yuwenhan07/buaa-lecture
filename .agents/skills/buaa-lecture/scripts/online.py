"""Build BUAA replay links and small, local review pages. No media or HTTP calls."""
import argparse
import html
import json
import re
from tempfile import TemporaryDirectory
from pathlib import Path
from urllib.parse import parse_qs, quote, urlencode, urlsplit

ROOT = "https://classroom.msa.buaa.edu.cn/livingroom"

def clean(raw):
    u = urlsplit(raw.strip().replace(r"\&", "&"))
    if (u.scheme, u.netloc, u.path.rstrip("/")) != ("https", "classroom.msa.buaa.edu.cn", "/livingroom"):
        raise ValueError("只处理智学北航 HTTPS livingroom 链接")
    params = parse_qs(u.query, keep_blank_values=True)
    allowed = {}
    for key, rule in (("tenant_code", "21"), ("course_id", "[0-9]+"), ("sub_id", "[0-9]+"),
                      ("sub_public", "[01]"), ("language", "[a-zA-Z_-]{2,12}")):
        if key not in params and key in ("sub_public", "language"):
            continue
        values = params.get(key, [])
        if len(values) != 1 or not re.fullmatch(rule, values[0]):
            raise ValueError("缺失、重复或无效的参数 " + key)
        allowed[key] = values[0]
    return ROOT + "?" + urlencode(allowed)

def seconds(value):
    if type(value) is int and value >= 0:
        return value
    if isinstance(value, str) and re.fullmatch(r"[0-9]+(?::[0-5][0-9]){0,2}", value):
        result = 0
        for n in value.split(":"):
            result = result * 60 + int(n)
        return result
    raise ValueError("时间应为非负整数秒、分:秒或时:分:秒")

def stamp(t):
    return f"{t//3600:02}:{t//60%60:02}:{t%60:02}"

def replay(raw, t, duration=None):
    t = seconds(t)
    if duration is not None and t >= seconds(duration):
        raise ValueError("目标时间超出本课范围")
    return clean(raw) + "&note_play=" + str(t)

def segments(data):
    """One independent clock per platform clip, always in the supplied order."""
    if "parts" not in data:
        return [data]
    parts = data["parts"]
    if (data.get("version") != 2 or "cards" in data or type(data.get("clips")) is not int
            or not isinstance(parts, list) or data["clips"] != len(parts) or len(parts) < 2):
        raise ValueError("请核对回放片段数，并为每个片段独立整理证据和导图")
    url = clean(data["url"])
    lessons = []
    for i, part in enumerate(parts, 1):
        if (not isinstance(part, dict) or {"url","clips","parts","version"}.intersection(part)
                or not part.get("mindmap") or not part.get("title","").strip()):
            raise ValueError(f"请填写第 {i} 段的标题和导图，网址和总段数仅填在顶层")
        msg = f'本段时间从零算起。点击时间打开原课，请手动选第 {i} 段并按标记定位。'
        lessons.append(dict(part, version=2, url=url, clips=1,
                            title=f'{data["title"]} · 第 {i} 段 · {part["title"]}',
                            note=msg + part.get("note","")))
    return lessons


def build_segments(data, output, base):
    from guide import compile_guide
    from library import build_library
    from mapbook import write_new
    parts = segments(data)
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as folder:
        stage = Path(folder)
        entries = []
        for n, part in enumerate(parts, 1):
            page, book = compile_guide(part, clean, seconds, stamp, replay, base, segment=n)
            back = (f'<div class="part-index" style="margin:12px 0;color:#116652;font-size:14px">'
                    f'<a href="{quote(output.name)}">← 全部片段</a>　'
                    f'第 {n} / {len(parts)} 段 · 进入原课后按段内时间手动定位</div>')
            page = page.replace("<header>",back + "<header>",1)
            file = stage / f"{output.stem}-{n:02}.html"
            file.write_text(page,encoding="utf8")
            write_new(file.with_suffix(".xmind"),book)
            entries.append({"file":file.with_suffix(".xmind"),"page":file,
                            "title":f'第 {n} 段 · {data["parts"][n-1]["title"]}'})
        plan = dict(title=data["title"],book=output.with_suffix(".xmind").name,lessons=entries,
                    note="每段独立计时。点时间打开原课后，请按片段号和段内时间手动定位。")
        build_library(stage/output.name,[plan],"分段导图",verbose=False,segmented=True)
        files = sorted(stage.iterdir(),key=lambda p:p.name==output.name)
        for f in files:
            target=output.parent/f.name
            if target.exists() or target.is_symlink():
                raise FileExistsError(f"已有文件 {target}，请换一个新名称或目录")
        for f in files:
            with (output.parent/f.name).open("xb") as dst:
                dst.write(f.read_bytes())
    return output.with_suffix(".xmind")


def render(data,base=None):
    if "parts" in data:
        raise ValueError("多段回放请用 online.py build，同步生成索引、各段页面和 Xmind")
    if data.get("version")==2:
        from guide import guide
        return guide(data, clean, seconds, stamp, replay,base)
    e = html.escape
    duration = seconds(data['duration'])
    url = clean(data['url'])
    cards = []
    last = -1
    for title, summary, marks in data["cards"]:
        links = []
        for time, label in marks:
            t = seconds(time)
            href = replay(url, t, duration)
            if t <= last:
                raise ValueError("请按时间顺序列出不重复的回放节点")
            last = t
            links.append(f'<a target="_blank" rel="noopener noreferrer" href="{e(href)}"><time>▶ {stamp(t)}</time>{e(label)} ↗</a>')
        if not links:
            raise ValueError("缺少回放时间")
        cards.append(f'<article><span>{len(cards)+1:02}</span><section><h2>{e(title)}</h2><p>{e(summary)}</p><nav>{"".join(links)}</nav></section></article>')
    if not cards:
        raise ValueError("没有可展示的内容")
    values = dict(title=e(data['title']), lead=e(data['lead']), duration=stamp(duration),
                  note=e(data['note']), source=e(url), cards="".join(cards))
    from string import Template
    return Template((Path(__file__).resolve().parents[1] / "assets" / "template.html").read_text(encoding="utf8")).substitute(values)

def build_files(data, output, base=None):
    """A single-file page can also deliver the workbook from the local portal."""
    from mapbook import write_new
    output = Path(output)
    if output.suffix.lower() not in (".html", ".htm"):
        raise ValueError("请给出 .html 页面路径")
    if "parts" in data:
        return build_segments(data,output,base)
    if data.get("version") == 2:
        from guide import compile_guide
        page, book = compile_guide(data, clean, seconds, stamp, replay, base)
    else:
        page, book = render(data, base), None
    sibling = output.with_suffix(".xmind")
    if output.exists() or output.is_symlink() or (book and (sibling.exists() or sibling.is_symlink())):
        raise FileExistsError("请使用新的输出文件名，保留已有页面与导图")
    output.parent.mkdir(parents=True, exist_ok=True)
    if book:
        write_new(sibling, book)
    with output.open("x", encoding="utf8") as f:
        f.write(page)
    return sibling if book else None


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    link = sub.add_parser("link")
    link.add_argument("url")
    link.add_argument("times", nargs="*")
    link.add_argument("--duration")
    build = sub.add_parser("build")
    build.add_argument("review", type=Path)
    build.add_argument("output", type=Path)
    start = sub.add_parser("start")
    start.add_argument("url")
    start.add_argument("review", type=Path)
    start.add_argument("--duration", required=True)
    start.add_argument("--title", required=True)
    start.add_argument("--clips", type=int, required=True)
    parts = sub.add_parser("start-parts",help="每个片段有单独时长时使用")
    parts.add_argument("url")
    parts.add_argument("review",type=Path)
    parts.add_argument("--title",required=True)
    parts.add_argument("--durations",nargs="+",required=True)
    serve = sub.add_parser("serve")
    serve.add_argument("page", type=Path)
    serve.add_argument("--port", type=int, default=0)
    args = parser.parse_args()
    if args.command == "serve":
        from local_page import serve_one
        serve_one(args.page,args.port)
        raise SystemExit
    if args.command in ("start","start-parts"):
        def blank(duration):
            if not seconds(duration):
                parser.error("每段时长都应大于零")
            return dict(duration=stamp(seconds(duration)), mindmap="",answer="",takeaways={},
                        lead="",intro="",note="",evidence=[],cards=[])
        item=dict(version=2,url=clean(args.url),title=args.title)
        if args.command=="start":
            if args.clips!=1:
                parser.error("多段视频请使用 start-parts 并通过 --durations 逐段指定时长")
            item.update(clips=1,**blank(args.duration))
        else:
            if len(args.durations)<2:
                parser.error("请逐段传入两个或更多时长")
            item.update(clips=len(args.durations),parts=[dict(title="",**blank(d)) for d in args.durations])
        args.review.parent.mkdir(parents=True,exist_ok=True)
        with args.review.open("x",encoding="utf8") as f:
            json.dump(item,f,ensure_ascii=False,indent=2)
        raise SystemExit
    if args.command == "link":
        if not args.times:
            print(clean(args.url))
        for time in args.times:
            print(stamp(seconds(time)), replay(args.url, time, args.duration))
    else:
        book = build_files(json.loads(args.review.read_text(encoding="utf8")), args.output, args.review.parent)
        print(args.output)
        if book:
            print(book)
