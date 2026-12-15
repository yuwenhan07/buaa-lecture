"""Build BUAA replay links and small, local review pages. No media or HTTP calls."""
import argparse
import html
import json
import re
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlsplit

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

def render(data,base=None):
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
    serve = sub.add_parser("serve")
    serve.add_argument("page", type=Path)
    serve.add_argument("--port", type=int, default=0)
    args = parser.parse_args()
    if args.command == "serve":
        from local_page import serve_one
        serve_one(args.page,args.port)
        raise SystemExit
    if args.command == "start":
        item=dict(version=2,url=clean(args.url),title=args.title,duration=stamp(seconds(args.duration)),
                  clips=args.clips,lead="",intro="",note="",evidence=[],cards=[])
        with args.review.open("x",encoding="utf8") as f:
            json.dump(item,f,ensure_ascii=False,indent=2)
        raise SystemExit
    if args.command == "link":
        if not args.times:
            print(clean(args.url))
        for time in args.times:
            print(stamp(seconds(time)), replay(args.url, time, args.duration))
    else:
        page = render(json.loads(args.review.read_text(encoding="utf8")),args.review.parent)
        with args.output.open("x", encoding="utf8") as f:
            f.write(page)
