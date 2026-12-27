#!/usr/bin/env python3
"""Mechanical steps for building a lecture study pack. Run `lp.py <cmd> -h` for arguments.

Dependencies: ffmpeg/ffprobe on PATH; Python packages pillow, numpy, pymupdf;
funasr + torch + modelscope only for `asr`; Chrome/Chromium, Node and Playwright only for `check`.
"""
import argparse
import glob
import json
import math
import os
import shutil
import subprocess
import sys
sys.dont_write_bytecode = True
import study
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent


def hms(t):
    t = int(round(t))
    return f"{t // 3600}:{t % 3600 // 60:02d}:{t % 60:02d}"


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit(f"command failed: {' '.join(map(str, cmd))}\n{r.stderr[-2000:]}")
    return r.stdout


def need(tool):
    if not shutil.which(tool):
        sys.exit(f"{tool} not found on PATH")


def parse_crop(s):
    w, h, x, y = (int(v) for v in s.split(":"))
    return w, h, x, y


def probe(video):
    need("ffprobe")
    info = json.loads(run(["ffprobe", "-v", "error", "-show_entries",
                           "format=duration:stream=codec_type,width,height,codec_name:stream_disposition=attached_pic",
                           "-of", "json", str(Path(video).resolve(strict=True))]))
    # A podcast with cover art often has a one-frame MJPEG stream.
    streams = info.get("streams", [])
    v = next((s for s in streams if s["codec_type"] == "video"
              and not s.get("disposition", {}).get("attached_pic")), None)
    a = next((s for s in streams if s["codec_type"] == "audio"), None)
    dur = float(info.get("format", {}).get("duration", 0))
    if not (a or v) or not math.isfinite(dur) or round(dur, 3) <= 0:
        raise ValueError("需要有确定时长的音频或视频文件")
    return {"duration": round(dur, 3), "hms": hms(dur), "mediaKind": "video" if v else "audio",
            "width": v["width"] if v else None, "height": v["height"] if v else None,
            "codec": (v or a)["codec_name"], "audio": bool(a)}


def cmd_probe(a):
    print(json.dumps(probe(a.video), ensure_ascii=False))


def cmd_start(a):
    media = probe(a.video)
    print(study.start(a.work, a.video, media["duration"], a.title, a.span, media["mediaKind"]))


def cmd_snapshots(a):
    """Full frames at given times, for choosing projector/board crop boxes and reviewing scenes."""
    if probe(a.video)["mediaKind"] != "video":
        raise ValueError("纯音频无需抽帧，请按发言时间定位")
    need("ffmpeg")
    os.makedirs(a.out, exist_ok=True)
    for t in (float(x) for x in a.times.split(",")):
        vf = f"crop={a.crop}" if a.crop else "null"
        if a.scale != 1:
            vf += f",scale=iw*{a.scale}:ih*{a.scale}:flags=lanczos"
        out = Path(a.out) / f"{a.prefix}{int(t):05d}.jpg"
        run(["ffmpeg", "-loglevel", "error", "-ss", str(t), "-i", a.video, "-frames:v", "1",
             "-vf", vf, "-q:v", "3", "-y", str(out)])
        print(out)


def cmd_frames(a):
    """Every-N-seconds crops of one screen region. Frame i (1-based) is at t=(i-1)*every."""
    if probe(a.video)["mediaKind"] != "video":
        raise ValueError("纯音频无需抽帧，请按发言时间定位")
    need("ffmpeg")
    os.makedirs(a.out, exist_ok=True)
    run(["ffmpeg", "-loglevel", "error", "-i", a.video, "-vf",
         f"fps=1/{a.every},crop={a.crop}", "-q:v", "4", "-y", str(Path(a.out) / "f_%05d.jpg")])
    n = len(glob.glob(str(Path(a.out) / "f_*.jpg")))
    json.dump({"every": a.every, "crop": a.crop}, open(Path(a.out) / "frames.json", "w"))
    print(f"{n} frames in {a.out} (t = (index-1) * {a.every}s)")


def frame_list(d):
    meta = json.load(open(Path(d) / "frames.json"))
    files = sorted(glob.glob(str(Path(d) / "f_*.jpg")))
    return [((i) * meta["every"], f) for i, f in enumerate(files)]


def cmd_changes(a):
    """Candidate change points by grayscale mean-abs-diff. Merges animations; confirm with `strip`."""
    import numpy as np
    from PIL import Image
    prev = None
    for t, f in frame_list(a.dir):
        v = np.asarray(Image.open(f).convert("L").resize((96, 56)), dtype=np.float32)
        if prev is None or float(np.mean(np.abs(v - prev))) > a.thr:
            print(f"{hms(t)}\t{t}\t{f}")
            prev = v


def select(frames, start, end, step):
    every = frames[1][0] - frames[0][0] if len(frames) > 1 else 1
    k = max(1, round(step / every))
    return [(t, f) for t, f in frames[::k] if start <= t <= (end if end is not None else 1e9)]


def cmd_sheet(a):
    """Contact sheet of frames (optionally only a sub-box of each) labelled with timestamps."""
    from PIL import Image, ImageDraw
    rows = select(frame_list(a.dir), a.start, a.end, a.step)
    if not rows:
        sys.exit("no frames in range")
    box = tuple(int(v) for v in a.box.split(",")) if a.box else None
    ims = [Image.open(f).crop(box) if box else Image.open(f) for _, f in rows]
    w = a.width
    h = int(ims[0].height * w / ims[0].width)
    n_rows = (len(ims) + a.cols - 1) // a.cols
    sheet = Image.new("RGB", (a.cols * w, n_rows * (h + 18)), "white")
    d = ImageDraw.Draw(sheet)
    for k, ((t, _), im) in enumerate(zip(rows, ims)):
        x, y = k % a.cols * w, k // a.cols * (h + 18)
        sheet.paste(im.resize((w, h)), (x, y + 18))
        d.text((x + 3, y + 3), hms(t), fill="red")
    sheet.save(a.out, quality=88)
    print(f"{a.out}: {len(ims)} frames, {hms(rows[0][0])}–{hms(rows[-1][0])}")


def cmd_audio(a):
    need("ffmpeg")
    run(["ffmpeg", "-loglevel", "error", "-i", a.video, "-vn", "-ac", "1", "-ar", "16000", "-y", a.out])
    print(a.out)


def cmd_asr(a):
    from funasr import AutoModel  # heavy; only this command needs it
    hot = open(a.hotwords_file).read().split() if a.hotwords_file else (a.hotwords or "").split()
    model = AutoModel(model="paraformer-zh", vad_model="fsmn-vad", punc_model="ct-punc", disable_update=True)
    res = model.generate(input=a.wav, batch_size_s=300, hotword=" ".join(hot), sentence_timestamp=True)
    out = [{"start": s["start"] / 1000, "end": s["end"] / 1000, "text": s["text"]}
           for s in res[0]["sentence_info"]]
    json.dump(out, open(a.out, "w"), ensure_ascii=False, indent=0)
    print(f"{len(out)} sentences -> {a.out}")


def cmd_transcript(a):
    buf = {}
    for s in json.load(open(a.asr)):
        buf.setdefault(int(s["start"]) // a.chunk, []).append(s["text"])
    lines = [f"[{hms(k * a.chunk)}] {''.join(buf[k])}" for k in sorted(buf)]
    Path(a.out).write_text("\n".join(lines) + "\n") if a.out else print("\n".join(lines))


def cmd_pdf(a):
    import pymupdf
    doc = pymupdf.open(a.pdf)
    os.makedirs(a.out, exist_ok=True)
    pages = range(1, doc.page_count + 1)
    if a.pages:
        lo, hi = (int(v) for v in a.pages.split("-"))
        pages = range(lo, hi + 1)
    text = []
    for n in pages:
        page = doc[n - 1]
        page.get_pixmap(dpi=a.dpi).save(str(Path(a.out) / f"p{n:02d}.jpg"), jpg_quality=82)
        text.append(f"===== PDF页 {n}\n{page.get_text()}")
    Path(a.out, "text.txt").write_text("\n".join(text))
    print(f"{len(pages)} pages -> {a.out} (text.txt is for search only; math in it is unreliable)")


def cmd_composite(a):
    """Join two frames of the same board: columns left of --split from A, the rest from B."""
    from PIL import Image
    A, B = Image.open(a.a), Image.open(a.b)
    x = int(A.width * a.split)
    out = B.copy()
    out.paste(A.crop((0, 0, x, A.height)), (0, 0))
    if a.scale != 1:
        out = out.resize((int(out.width * a.scale), int(out.height * a.scale)), Image.LANCZOS)
    out.save(a.out, quality=88)
    print(a.out)


def cmd_init(a):
    out = Path(a.out)
    (out / "img" / "ppt").mkdir(parents=True, exist_ok=True)
    (out / "img" / "video").mkdir(parents=True, exist_ok=True)
    if not (out / "index.html").exists() or a.force:
        study.template(out)
    if not (out / "pack.js").exists() or a.force:
        shutil.copy(SKILL_DIR / "assets" / "pack.example.js", out / "pack.js")
    print(f"initialised {out}: edit pack.js, keep index.html as the template copy")


def find_chrome():
    for c in ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
              "/Applications/Chromium.app/Contents/MacOS/Chromium",
              shutil.which("google-chrome"), shutil.which("chromium"), shutil.which("chromium-browser")]:
        if c and Path(c).exists():
            return c
    sys.exit("Chrome/Chromium not found; `check` needs a headless browser")


def cmd_check(a):
    need("node")
    cmd = ["node", str(SKILL_DIR / "scripts" / "check.cjs"), str(Path(a.page).resolve()), find_chrome()]
    if a.shots:
        cmd.append(a.shots)
    sys.exit(subprocess.call(cmd))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("probe", help="detect local video or audio, duration, codec and optional resolution")
    s.add_argument("video"); s.set_defaults(fn=cmd_probe)

    s = sub.add_parser("snapshots", help="single frames at given seconds (optionally cropped)")
    s.add_argument("video"); s.add_argument("out")
    s.add_argument("--times", required=True, help="comma-separated seconds, e.g. 60,1800,3600")
    s.add_argument("--crop", help="W:H:X:Y in source pixels")
    s.add_argument("--scale", type=float, default=1)
    s.add_argument("--prefix", default="t"); s.set_defaults(fn=cmd_snapshots)

    s = sub.add_parser("frames", help="crop one region every N seconds")
    s.add_argument("video"); s.add_argument("out")
    s.add_argument("--crop", required=True, help="W:H:X:Y in source pixels")
    s.add_argument("--every", type=int, default=5); s.set_defaults(fn=cmd_frames)

    s = sub.add_parser("changes", help="candidate change points in a frames dir")
    s.add_argument("dir"); s.add_argument("--thr", type=float, default=2.5); s.set_defaults(fn=cmd_changes)

    s = sub.add_parser("sheet", help="labelled contact sheet; --box crops each frame (e.g. the page number)")
    s.add_argument("dir"); s.add_argument("out")
    s.add_argument("--start", type=float, default=0); s.add_argument("--end", type=float)
    s.add_argument("--step", type=float, default=15, help="seconds between tiles")
    s.add_argument("--box", help="x0,y0,x1,y1 inside each frame")
    s.add_argument("--cols", type=int, default=6); s.add_argument("--width", type=int, default=240)
    s.set_defaults(fn=cmd_sheet)

    s = sub.add_parser("audio", help="16 kHz mono wav for ASR")
    s.add_argument("video"); s.add_argument("out"); s.set_defaults(fn=cmd_audio)

    s = sub.add_parser("asr", help="FunASR paraformer-zh with sentence timestamps -> json")
    s.add_argument("wav"); s.add_argument("out")
    s.add_argument("--hotwords", help="space-separated course terms")
    s.add_argument("--hotwords-file"); s.set_defaults(fn=cmd_asr)

    s = sub.add_parser("transcript", help="merge ASR sentences into fixed-length timestamped lines")
    s.add_argument("asr"); s.add_argument("--chunk", type=int, default=30); s.add_argument("--out")
    s.set_defaults(fn=cmd_transcript)

    s = sub.add_parser("pdf", help="render PDF pages to pNN.jpg plus text.txt")
    s.add_argument("pdf"); s.add_argument("out")
    s.add_argument("--dpi", type=int, default=110); s.add_argument("--pages", help="e.g. 36-77")
    s.set_defaults(fn=cmd_pdf)

    s = sub.add_parser("composite", help="merge two board frames to remove the lecturer")
    s.add_argument("a"); s.add_argument("b"); s.add_argument("out")
    s.add_argument("--split", type=float, default=0.5, help="fraction of width taken from A")
    s.add_argument("--scale", type=float, default=1); s.set_defaults(fn=cmd_composite)

    s = sub.add_parser("start", help="start a video or audio working directory without touching existing notes")
    s.add_argument("video", metavar="MEDIA"); s.add_argument("work"); s.add_argument("--title")
    s.add_argument("--span", type=float, nargs=2, metavar=("START", "END"))
    s.set_defaults(fn=cmd_start)

    s = sub.add_parser("build", help="validate v2 evidence and compile into a fresh offline directory")
    s.add_argument("work"); s.add_argument("out"); s.set_defaults(fn=lambda a: study.build(a.work, a.out))

    s = sub.add_parser("init", help="create output dir with index.html template and pack.js skeleton")
    s.add_argument("out"); s.add_argument("--force", action="store_true", help="replace template, offline assets and pack.js")
    s.set_defaults(fn=cmd_init)

    s = sub.add_parser("check", help="headless render at 500px and 1400px; non-zero exit on problems")
    s.add_argument("page"); s.add_argument("--shots", help="dir for top-of-page screenshots")
    s.set_defaults(fn=cmd_check)

    a = p.parse_args()
    try:
        a.fn(a)
    except (ValueError, KeyError, TypeError, OSError) as exc:
        sys.exit(f"{a.cmd}: {exc}")


if __name__ == "__main__":
    main()
