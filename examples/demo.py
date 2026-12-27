"""Generate an offline example with all school navigation disabled."""
import sys
from pathlib import Path
import json
import re

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parent / '.agents/skills/buaa-lecture/scripts'))
import argparse
from online import clean, seconds, stamp, replay
from guide import compile_guide
from mapbook import write_new

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--output',type=Path,default=here / 'demo.html')
out = parser.parse_args().output
book = out.with_suffix('.xmind')
if out.suffix.lower() != '.html' or any(f.exists() or f.is_symlink() for f in (out,book)):
    parser.error('请给出一个新的 .html 路径，保留旧演示和已有导图。')
data = json.loads((here / 'lesson.json').read_text(encoding='utf8'))
page, blob = compile_guide(data,clean,seconds,stamp,replay,here)
# Fictional times are labels. A click must never impersonate real playback.
page = re.sub(r'<a class="play" [^>]+><i>.*?</i>(<time>.*?</time>)<small>.*?</small></a>',
              r'<span class="play sample-time">\1<small>模拟时间</small></span>',page)
page = re.sub(r'href="https://[^"]+"', 'href="#top"', page)
page = re.sub(r'<form class="jump".*?</form>', '', page, flags=re.S)
page = re.sub(r'<a href="#top"[^>]*>智学北航原课 ↗</a>', '<span>离线演示 · 无原片</span>',page)
page = re.sub(r'(?<=>)\d+ 个回放位置', '模拟时间，不提供回放',page)
page = re.sub(r'const jump=.*?\nrenderMathInElement', 'renderMathInElement', page, flags=re.S)
page = re.sub(r'<p>在智学北航回看需登录。.*?</p>', '', page)
page = page.replace(' target="_blank"', '').replace("a.target='_blank';", "")
page = page.replace('本地阅读，在线回放', '离线演示，时间仅供说明')
assert 'renderMathInElement(document' in page
assert 'classroom.msa.buaa.edu.cn' not in page
out.parent.mkdir(parents=True,exist_ok=True)
write_new(book,blob)
with out.open('x', encoding='utf8') as f:
    f.write(page)
print(out)
print(book)
