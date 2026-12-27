"""Compile local, reviewed lesson records into an offline study pack."""
import html
import json
import math
import os
import re
import shutil
from mindmap import build_map, map_assets
from mapbook import write_new
from pathlib import Path
from urllib.parse import quote

ASSETS = Path(__file__).resolve().parent.parent / "assets"
SPEECH = ("oral", "asr")
SOURCES = ("slide", "board", *SPEECH)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def number(value):
    return type(value) in (int, float) and math.isfinite(value)


def plain(value):
    require(isinstance(value, str) and value.strip(), "empty or non-text content")
    return html.escape(value)


def read(work, name):
    return json.loads((work / (name + ".json")).read_text(encoding="utf-8"))


def start(work, video, duration, title, span, media_kind="video"):
    work, video = Path(work), Path(video).resolve()
    require(not work.exists() or not any(work.iterdir()), "work directory in use, resume its JSON or choose another")
    require(not span or 0 <= span[0] < span[1] <= duration, "invalid --span")
    work.mkdir(parents=True, exist_ok=True)
    (work / "img").mkdir()
    files = {
        "lesson": dict(video=str(video), mediaKind=media_kind, title=title or video.stem, duration=duration,
                       span=span, lead="", segments=[], pages=[], events=[], signals=[]),
        "evidence": [], "learning": {"mindmap": "", "answer": "", "takeaways": {}, "cards": [], "quiz": []},
        "review": {"blockers": [], "notes": []}
    }
    for key, value in files.items():
        (work / (key + ".json")).write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")
    return work.resolve()


def compile_pack(work, out, *, include_book=False):
    lesson, records, learning, review = [read(work, n) for n in ("lesson", "evidence", "learning", "review")]
    require(not review["blockers"], f"unresolved review blockers: {review['blockers']}")
    video = Path(lesson["video"])
    require(video.is_absolute() and video.is_file(), "lesson.video must point to a local recording")
    medium = lesson.get("mediaKind", "video")
    require(medium in ("video", "audio"), "invalid mediaKind")
    audio = medium == "audio"
    require(not audio or not lesson["pages"], "audio cannot have timed projection pages")
    duration = lesson["duration"]
    require(number(duration) and duration > 0, "invalid duration")
    lo, hi = lesson.get("span") or [0, duration]
    require(number(lo) and number(hi) and 0 <= lo < hi <= duration, "invalid span")
    segments, pages = [], []
    prev = lo
    for a, b, kind, label in lesson["segments"]:
        require(number(a) and number(b) and a == prev and a < b <= hi, f"segment gap/overlap at {prev}")
        require(kind in ("main", "extra", "next", "admin"), "invalid segment kind")
        segments.append([a, b, kind, plain(label)])
        prev = b
    require(prev == hi, f"coverage ends at {prev}, expected {hi}")
    for p, pdf, label, seconds, status, t, flag in lesson["pages"]:
        require(number(t) and number(seconds) and lo <= t < t + seconds <= hi + 0.01 and
                status in ("deep", "light", "flash"), f"bad page interval/status: {p}")
        pages.append([plain(str(p)), plain(str(pdf)), plain(label), seconds, status, t, plain(flag) if flag else ""])

    evidence, used, images, warnings = {}, {}, {}, []
    for e in records:
        key = e["id"]
        require(re.fullmatch(r"[A-Za-z0-9_-]+", key) and key not in evidence, f"duplicate/invalid evidence {key}")
        evidence[key] = e

    def references(row, topic=None, required=True):
        ids = row.get("refs", [])
        require(isinstance(ids, list) and (ids or not required), f"missing refs: {str(row)[:90]}")
        require(not any(k in row for k in ("t", "time", "speech_t", "visual_t")), "cite refs instead of raw time")
        for key in ids:
            e = evidence.get(key)
            require(e and e.get("verified") is True, f"unknown/unverified reference {key}")
            require(isinstance(e["topics"], list) and (not topic or topic in e["topics"]), f"topic mismatch: {topic} / {key}")
            kind, t = e["kind"], e.get("t")
            require(kind in SOURCES, f"invalid source {key}")
            require(not audio or kind in SPEECH or (kind == "slide" and t is None),
                    f"audio cannot have visual timestamps: {key}")
            require((kind == "slide" and t is None and e.get("img")) or
                    (number(t) and lo <= t < hi), f"invalid anchor {key}")
            if t is not None:
                require(not any(k == "admin" and a <= t < b for a,b,k,_ in segments), f"administrative anchor: {key}")
            if kind in SPEECH:
                require(number(e.get("end")) and t < e["end"] <= hi, f"missing speech interval {key}")
                require(not any(k == "admin" and t < b and a < e["end"] for a,b,k,_ in segments), f"administrative overlap: {key}")
                require(isinstance(e.get("basis"), str) and e["basis"].strip() and not e.get("img"),
                        f"missing speech basis or unexpected image: {key}")
            entry = dict(kind=kind, t=t, label=plain(e["label"]))
            if kind in SPEECH:
                entry["end"] = e["end"]
            if e.get("img"):
                rel = Path(e["img"])
                require(not rel.is_absolute() and ".." not in rel.parts and rel.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp"),
                        f"invalid image path {rel}")
                src = (work / "img" / rel).resolve()
                require(src.is_file() and (work / "img").resolve() in src.parents, f"missing or external image {rel}")
                images[rel] = src
                entry["img"] = quote(rel.as_posix())
            used[key] = entry
        if row.get("source") in SOURCES:
            require(any(used[i]["kind"] == row["source"] for i in ids), "source does not match evidence")
        return ids

    def line(row, topic=None):
        source = row["source"]
        require(source == "ai" or source in SOURCES, f"invalid source {source}")
        item = dict(text=plain(row["text"]), source=source, refs=references(row, topic, source != "ai"))
        for field in ("why", "label"):
            if field in row:
                item[field] = plain(row[field])
        return item

    events = [line(e) for e in lesson["events"]]
    signals = [line(s) for s in lesson.get("signals", [])]
    require(all(s["source"] != "ai" for s in signals), "AI guesses cannot be classroom signals")
    cards, topics, locations = [], set(), {}
    for c in learning["cards"]:
        topic = c["id"]
        require(re.fullmatch(r"[A-Za-z0-9_-]+", topic) and topic not in topics, f"duplicate/invalid topic {topic}")
        topics.add(topic)
        rows = [line(r, topic) for r in c["rows"]]
        steps = [line(r, topic) for r in c.get("steps", [])]
        require(rows and any(x["refs"] for x in rows + steps), f"no grounded content: {topic}")
        anchors = [key for row in rows + steps if row["source"] != "ai"
                   for key in row["refs"] if used[key]["t"] is not None]
        if audio:
            require(anchors, f"audio topic needs a speech or transcript interval: {topic}")
        locations[topic] = [used[key] for key in anchors]
        require(all(x.get("why") for x in steps), f"missing step reason: {topic}")
        if len(steps) > 1 and len({i for x in steps for i in x["refs"]}) <= 1:
            warnings.append(f"{topic}: shared or absent step anchor, check precision")
        cards.append(dict(id=topic, title=plain(c["title"]), rows=rows, steps=steps))
        if anchors and c.get("node"):
            primary = c["node"].get("ref", anchors[0])
            require(primary in anchors, f"invalid primary anchor: {topic}")
            cards[-1]["primary"] = primary
        if c.get("node", {}).get("trap"):
            cards[-1]["trap"] = plain(c["node"]["trap"])
        if c.get("experiment"):
            lab = c["experiment"]
            cases = lab["cases"]
            require(len(cases) >= 2 and len({r["value"] for r in cases}) == len(cases), "need distinct experimental settings")
            cards[-1]["experiment"] = dict(question=plain(lab["question"]), parameter=plain(lab["parameter"]),
                cases=[dict(value=plain(r["value"]), result=plain(r["result"])) for r in cases])
    quiz = []
    for q in learning["quiz"]:
        topic = q["topic"]
        require(topic in topics, f"unknown quiz topic {topic}")
        refs = references(q, topic, False)
        if refs and not any(used[i]["kind"] in SPEECH for i in refs):
            warnings.append(f"quiz {len(quiz)+1}: visual or topic evidence only")
        item = dict(q=plain(q["q"]), a=plain(q["a"]), topic=topic, refs=refs)
        if q.get("hint"):
            item["hint"] = plain(q["hint"])
        if q.get("options"):
            options = q["options"]
            require(len(options) >= 2 and sum(o["correct"] is True for o in options) == 1 and
                    all(type(o["correct"]) is bool for o in options), "quiz needs one correct option")
            item["options"] = [dict(text=plain(o["text"]), correct=o["correct"], feedback=plain(o["feedback"])) for o in options]
        quiz.append(item)
    require(cards and events, "need a reading path and grounded cards")
    # Index only primary teaching evidence. A quiz or an AI aside cannot fill a gap.
    links, gaps = [], []
    for a, b, kind, _ in segments:
        links.append([topic for topic, anchors in locations.items()
                      if any(e["t"] < b and (e["t"] >= a or e.get("end", 0) > a) for e in anchors)])
        if kind in ("main", "extra", "next") and not links[-1]:
            if gaps and gaps[-1][1] == a:
                gaps[-1][1] = b
            else:
                gaps.append([a, b])
    if gaps:
        intervals = ", ".join(f"{a:g}–{b:g}s" for a, b in gaps)
        warnings.append("无节点时间引用，请核对是否跳过、翻页或遗漏内容：" + intervals)
    meta = dict(title=plain(lesson["title"]), pageTitle=lesson["title"], duration=duration,
                video=quote(Path(os.path.relpath(video, out)).as_posix()), span=[lo, hi],
                mediaKind=medium, subtitle="片段" if lesson.get("span") else "全段",
                kindLabels={"main":"主线", "extra":"补充", "next":"下一章", "admin":"事务"})
    data = dict(version=2, meta=meta, overview={"lead": plain(lesson["lead"]), "lines": events},
                segments=segments, segmentTopics=links, pages=pages, signals=signals, cards=cards, quiz=quiz, evidence=used,
                notes=[plain(n) for n in review.get("notes", [])])
    source = dict(learning, evidence=records, title=lesson["title"], lead=lesson["lead"], mediaKind=medium,
                  note="\n".join(review.get("notes", [])))
    data["tree"], book = build_map(source, ["topic-" + c["id"] for c in cards], local_file="lesson.xmind")
    if include_book:
        return data, images, warnings, book
    return data, images, warnings


def template(out):
    page = (ASSETS / "template.html").read_text(encoding="utf8")
    (out / "index.html").write_text(page.replace("<!--map-assets-->", map_assets()), encoding="utf8")
    shutil.copytree(ASSETS / "katex", out / "katex", dirs_exist_ok=True)


def build(work, out):
    work, out = Path(work).resolve(), Path(out).resolve()
    require(work != out and work not in out.parents and out not in work.parents, "keep work and output directories separate")
    require(not out.exists() or not any(out.iterdir()), "choose a new output directory to preserve the existing pack")
    data, images, warnings, book = compile_pack(work, out, include_book=True)
    (out / "img").mkdir(parents=True, exist_ok=True)
    for rel, src in images.items():
        dst = out / "img" / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)
    template(out)
    (out / "pack.js").write_text("window.PACK = " + json.dumps(data, ensure_ascii=False, indent=2) + ";\n")
    print(out / "index.html")
    if book:
        write_new(out / "lesson.xmind", book)
        print(out / "lesson.xmind")
    for warning in warnings:
        print("REVIEW:", warning)
