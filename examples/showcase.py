"""Build three offline examples and a searchable workbook. Use a fresh destination."""
import argparse
import json
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPTS = HERE.parent / ".agents/skills/lecture-study-pack/scripts"
sys.path.insert(0, str(SCRIPTS))
import study
from library import build_library
from lp import probe


def recording(name, suffix, out):
    record = json.loads((HERE / (name + ".json")).read_text(encoding="utf-8"))
    src = HERE / "media" / (name + suffix)
    media = out / "media" / src.name
    shutil.copyfile(src, media)
    info = probe(media)
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        study.start(work, media, info["duration"], record["lesson"]["title"], None, info["mediaKind"])
        for key, values in record.items():
            path = work / (key + ".json")
            obj = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(obj, dict):
                obj.update(values)
            else:
                obj = values
            path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")
        study.build(work, out / name)
    return dict(title=record["lesson"]["title"], page=out/name/"index.html", file=out/name/"lesson.xmind")


def showcase(out):
    out = out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    (out / "media").mkdir()
    video = recording("routes", ".mp4", out)
    podcast = recording("rooms", ".mp3", out)
    matrix = out / "matrix" / "index.html"
    subprocess.run([sys.executable, "-B", str(HERE/"demo.py"), "--output", str(matrix)], check=True)
    lessons = [video, podcast, dict(title="怎样快速计算矩阵的高次幂？", page=matrix,
                                    file=matrix.with_suffix(".xmind"))]
    for entry, group in zip(lessons, ("图表视频", "播客故事", "模拟课堂")):
        entry["group"] = group
        path = entry["page"]
        html = path.read_text(encoding="utf-8")
        link = ('<div style="max-width:1272px;margin:auto;padding:15px 16px 0;font-size:14px">'
                '<a href="../index.html" style="color:inherit">← 示例首页</a>　'
                '<a href="../search.html" style="color:inherit">跨篇搜索</a></div>')
        path.write_text(html.replace("<body>", "<body>" + link, 1), encoding="utf-8")
    plan = dict(title="听课助手", book="collection.xmind", lessons=lessons,
                note="前两篇带英文原声。矩阵课为虚构示例，时间仅供演示。")
    build_library(out/"search.html", [plan], title="跨篇搜索")
    shutil.copyfile(HERE/"gallery.html", out/"index.html")
    print(out/"index.html")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("--zip", type=Path, help="also save a new portable archive")
    args = parser.parse_args()
    dest = args.out
    if args.zip and (args.zip.exists() or args.zip.is_symlink() or dest.resolve() in args.zip.resolve().parents):
        parser.error("请选择示例目录以外的新压缩包路径。")
    if dest.exists() or dest.is_symlink():
        parser.error("请选择新目录，已存在的示例会保留。")
    showcase(dest)
    if args.zip:
        with zipfile.ZipFile(args.zip, "x", compression=zipfile.ZIP_DEFLATED) as bundle:
            for file in sorted(dest.rglob("*")):
                if file.is_file() and not file.is_symlink() and not file.name.startswith("."):
                    bundle.write(file, file.relative_to(dest))
        print(args.zip)
