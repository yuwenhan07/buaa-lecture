"""Compile a self-contained study guide. Private evidence stays in the work file."""
import base64
import html
import re
from pathlib import Path
from string import Template

SKILL = Path(__file__).resolve().parents[1]
KINDS = {"heard":"已核听","asr":"语音识别","slide":"投影","board":"板书","chapter":"段落","related":"相关片段"}

def text(s):
    if not isinstance(s, str) or not s.strip():
        raise ValueError("需要非空文字")
    return html.escape(s.strip())

def math_assets():
    roots = [SKILL/"assets/katex", SKILL.parents[2]/"skills/lecture-study-pack/assets/katex",
             Path.home()/".codex/skills/lecture-study-pack/assets/katex"]
    base = next((d for d in roots if (d/"katex.min.js").is_file()), None)
    if not base:
        raise ValueError("未找到 lecture-study-pack 的本地 KaTeX 资源")
    def font(m):
        data = base64.b64encode((base/m.group(1)).read_bytes()).decode()
        return 'src:url(data:font/woff2;base64,'+data+') format("woff2")'
    css = re.sub(r'src:url\((fonts/[\w-]+\.woff2)\)[^}]+',font,(base/'katex.min.css').read_text())
    return '<!--'+(base/'LICENSE').read_text()+'--><style>'+css+'</style><script>'+ (base/'katex.min.js').read_text()+'</script><script>'+ (base/'contrib/auto-render.min.js').read_text()+'</script>'

def guide(data, clean, seconds, stamp, replay,base=None):
    url=clean(data['url'])
    duration=seconds(data['duration'])
    if not duration or data.get('clips')!=1:
        raise ValueError("仅支持已确认时长的单片段回放")
    evidence={}
    figures={}
    for a in data['evidence']:
        key=a['id']
        if key in evidence or not re.fullmatch(r'[a-zA-Z0-9_-]+',key):
            raise ValueError("重复或无效的证据编号 "+str(key))
        if a['kind']=="pdf":
            if "t" in a or not a.get("basis","").strip() or not base:
                raise ValueError("课件页不能冒充课堂时间")
            root=(base/"slides").resolve()
            img=(root/a['file']).resolve()
            if root not in img.parents or img.suffix.lower()!=".png" or img.read_bytes()[:8]!=bytes.fromhex("89504e470d0a1a0a"):
                raise ValueError("课件应为 slides 目录中的 PNG")
            label=text(a['label'])
            blob=base64.b64encode(img.read_bytes()).decode()
            figures[key]=f'<dialog id="pic-{key}"><form method="dialog"><b>{label}</b><button>关闭 ×</button></form><img alt="{label}" src="data:image/png;base64,{blob}"></dialog>'
            evidence[key]=(None,label)
            continue
        t=seconds(a['t'])
        if t>=duration or a['kind'] not in KINDS or not a.get("basis","").strip():
            raise ValueError("缺少证据、类型或时间无效 "+key)
        if a["kind"]=="heard" and not (a.get("listened") is True and t<seconds(a["end"])<=duration):
            raise ValueError("已核听标记需要真实核听和终点")
        evidence[key]=(t,a['kind'])
    used=set()
    def play(key, label=""):
        if key not in evidence:
            raise ValueError("引用了未知证据 "+str(key))
        t,kind=evidence[key]
        if t is None:
            return f'<button class="pdf" type="button" data-pic="pic-{key}">{kind} ↗</button>'
        used.add(t)
        ref=html.escape(replay(url,t,duration))
        if not label:
            label=KINDS[kind]
        return f'<a class="play" href="{ref}" target="_blank" rel="noopener noreferrer" data-second="{t}" title="在智学北航打开 · {KINDS[kind]}"><i>▶</i><time>{stamp(t)}</time><small>{text(label)}</small></a>'
    toc=[]; articles=[]; last=-1
    for n,card in enumerate(data["cards"],1):
        key=card["ref"]
        main=play(key)
        t=evidence[key][0]
        if t is not None and t<last:
            raise ValueError("主知识点应按时间排序")
        if t is not None: last=t
        title=text(card["title"])
        toc.append(f'<a href="#k{n}"><em>{n:02}</em>{title}</a>')
        if card.get('pdf'):
            if card['pdf'] not in figures: raise ValueError("需要课件引用")
            main='<div class="refs">'+main+play(card['pdf'])+'</div>'
        parts=[]
        for step in card.get('steps',[]):
            if step.get('ai') is True:
                button=play(step["ref"],"相关讲解") if step.get("ref") else f'<a class="context" href="#k{n}">回到知识点</a>'
                mark='<small class="ai">补推</small>'
            else:
                button=play(step['ref'])
                mark=''
            parts.append(f'<li><div><h3>{mark}{text(step["title"])}</h3><p>{text(step["why"])}</p></div>{button}</li>')
        steps='<ol>'+''.join(parts)+'</ol>' if parts else ''
        q=card.get("quiz")
        quiz=''
        if q:
            quiz=f'<details><summary><b>自测</b>{text(q["q"])}</summary><div><p>{text(q["a"])}</p>{play(q["ref"],"回看依据")}</div></details>'
        articles.append(f'<article id="k{n}"><div class="head"><h2><em>{n:02}</em>{title}</h2>{main}</div><p class="intro">{text(card["summary"])}</p>{steps}{quiz}</article>')
    if not articles:
        raise ValueError('没有知识点')
    page=Template((SKILL/'assets/guide.html').read_text()).substitute(
        title=text(data["title"]), duration=stamp(duration), lead=text(data["lead"]),
        intro=text(data["intro"]), count=len(articles), links=(f"{len(used)} 个回放位置" if used else "课件导读 · 未对齐回放"), figures="".join(figures.values()), length=duration, source=html.escape(url),
        note=text(data["note"]), toc=''.join(toc), cards=''.join(articles), assets=math_assets())
    return page
