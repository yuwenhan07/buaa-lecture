"""Extract slide text in presentation order. Do not execute macros, linked content or embedded objects."""
import argparse
import posixpath
import re
import subprocess
import shutil
import tempfile
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

def pptx_text(path):
    with zipfile.ZipFile(path) as z:
        budget=48*1024**2
        def xml(name):
            nonlocal budget
            n=z.getinfo(name).file_size
            budget-=n
            if n>8*1024**2 or budget<0:
                raise ValueError('课件 XML 过大，请改用 PDF')
            raw=z.read(name)
            if b'<!DOCTYPE' in raw or b'<!ENTITY' in raw:
                raise ValueError('不支持外部定义')
            return ET.fromstring(raw)
        rels={i.get('Id'):i.get('Target') for i in xml('ppt/_rels/presentation.xml.rels')
              if i.get('Type','').endswith('/slide') and i.get('TargetMode')!='External'}
        for slide in xml('ppt/presentation.xml').findall('./{*}sldIdLst/{*}sldId'):
            key=next(v for k,v in slide.attrib.items() if k.endswith('}id'))
            name=posixpath.normpath(posixpath.join('ppt',rels[key])).lstrip('/')
            if not re.fullmatch('ppt/slides/slide[0-9]+[.]xml',name):
                raise ValueError('不支持的幻灯片路径')
            yield '\n'.join(''.join(t.text or '' for t in p.iterfind('.//{*}t')) for p in xml(name).iterfind('.//{*}p')).strip()

def pages(path):
    path=path.resolve()
    if path.suffix=='.pptx':
        yield from pptx_text(path)
    elif path.suffix=='.pdf':
        txt=subprocess.run(['pdftotext','-layout',str(path),'-'],check=True,timeout=45,stdout=subprocess.PIPE)
        yield from txt.stdout.decode('utf8','replace').rstrip('\f').split('\f')
    elif path.suffix=='.ppt' and shutil.which('soffice'):
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)
            subprocess.run(['soffice','-env:UserInstallation='+(out/'profile').as_uri(),
                            '--headless','--convert-to','pptx','--outdir',tmp,str(path)],
                           check=True,timeout=80,stdout=subprocess.DEVNULL)
            yield from pptx_text(out/(path.stem+'.pptx'))
    elif path.suffix=='.ppt':
        txt=subprocess.run(['catppt',str(path)],check=True,timeout=45,stdout=subprocess.PIPE)
        yield from txt.stdout.decode('utf8','replace').rstrip('\f').split('\f')
    else:
        raise ValueError('请使用 PPTX、PPT 或 PDF')

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('file',type=Path)
    args=ap.parse_args()
    try:
        for n,txt in enumerate(pages(args.file),1):
            print(f'—— {n} ——',txt.strip() or '本页无提取文本，需核图',sep='\n')
    except FileNotFoundError as e:
        ap.error('未找到 '+str(e.filename)+'。请改用 Agent 的课件读取工具。')
