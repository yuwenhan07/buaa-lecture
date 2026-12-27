"""Single-user local queue. Manual and event-driven consumers share a serialized queue."""
import argparse
try:
    import fcntl
except ImportError:
    import msvcrt
from contextlib import contextmanager
import io
import json
import os
import re
import secrets
import time
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote
from online import clean, build_files, segments

HOME = Path(__file__).resolve().parents[1]
LIMIT = 64 * 1024 * 1024
ID = r'[a-f0-9]{20}'
STATES = ('queued','reading','login','writing','checking','done','failed')

def save(path, data):
    tmp = path.with_name('.' + secrets.token_hex(12))
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf8')
    tmp.replace(path)

def read(path):
    return json.loads((path/'job.json').read_text(encoding='utf8'))

def jobs(root):
    for p in sorted(root.glob('*/job.json'), key=lambda p:p.stat().st_mtime, reverse=True):
        if re.fullmatch(ID,p.parent.name):
            yield p.parent,read(p.parent)

def validate(ext, data):
    if not ext and not data:
        return
    if ext=='pdf' and data.startswith(b'%PDF-'):
        return
    if ext=='ppt' and data.startswith(bytes.fromhex('D0CF11E0A1B11AE1')):
        return
    if ext=='pptx' and data[:2]==b'PK':
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as doc:
                if ('ppt/presentation.xml' in doc.namelist() and len(doc.filelist)<20000
                    and not any(i.filename.lower().endswith('vbaproject.bin') for i in doc.filelist)
                    and sum(i.file_size for i in doc.filelist)<512*1024**2):
                    return
        except (ValueError,zipfile.BadZipFile):
            pass
    raise ValueError('请提交有效的 PPT、PPTX 或 PDF 课件。')

def enqueue(root,url,ext='',data=b''):
    url=clean(url)
    validate(ext,data)
    path=root/secrets.token_hex(10)
    path.mkdir(mode=0o700)
    name='slides.'+ext if ext else ''
    if name:
        (path/name).write_bytes(data)
    job=dict(id=path.name,url=url,slides=name,state='queued',created=time.time())
    save(path/'job.json', job)
    return job

def finish(path, source):
    job=read(path)
    d=json.loads(source.read_text(encoding='utf8'))
    if job['state']=='done' or clean(d['url'])!=job['url'] or d.get('version')!=2:
        raise ValueError('任务已完成或课程不匹配')
    pieces=segments(d)
    for clip in pieces:
        refs={e['id'] for e in clip['evidence'] if e['kind']!='pdf'}
        for card in clip['cards']:
            for part in [card,*card.get('steps',[]),*([card['quiz']] if card.get('quiz') else [])]:
                if part.get('ref') not in refs:
                    raise ValueError('每个知识点、步骤及自测都需要本片段的真实课堂时间')
    build_files(d,path/'index.html',source.parent)
    job.update(state='done',title=d['title'],count=sum(len(p['cards']) for p in pieces),clips=len(pieces))
    save(path/'job.json', job)
    return '/r/'+path.name

ACTIVE = ('reading','writing','checking')

@contextmanager
def locked(root):
    with (root/'.queue.lock').open('a') as file:
        if os.name=='nt':
            file.seek(0)
            msvcrt.locking(file.fileno(),msvcrt.LK_LOCK,1)
        else: fcntl.flock(file, fcntl.LOCK_EX)
        yield

def take(root, event=False, target=None):
    with locked(root):
        now=time.time()
        queue=sorted(jobs(root),key=lambda item:item[1]['created'])
        for path,j in queue:
            if j['state'] in ACTIVE:
                if now-(path/'job.json').stat().st_mtime<7200:
                    return None
                j.update(state='failed',message='超过两小时没有进度更新，请确认后重试。')
                save(path/'job.json',j)
        for path,j in queue:
            if j['state']!='queued': continue
            if target and path.name!=target: return None
            j.update(state='reading',started=now,via='dispatch' if event else 'manual',message='')
            save(path/'job.json',j)
            return dict(j,folder=str(path))
    return None

def claim(root,timeout,event=False,target=None):
    deadline=time.monotonic()+timeout
    while True:
        job=take(root,event,target)
        if job:
            print(json.dumps(job,ensure_ascii=False),flush=True)
            return
        if time.monotonic()>=deadline: break
        (root/'.waiting').touch()
        time.sleep(1)
    print('没有可领取任务')

def retry(root, job_id):
    with locked(root):
        path=root/job_id
        if not (path/'job.json').is_file(): raise ValueError('找不到任务')
        job=read(path)
        age=time.time()-(path/'job.json').stat().st_mtime
        delayed=job['state']=='queued' and job.get('notified') and age>120
        stale=job['state'] in ACTIVE and age>7200
        if not (delayed or stale or job['state'] in ('login','failed')): raise ValueError('当前状态不可重试')
        job.pop('notified',None)
        job.pop('message',None)
        job.update(state='queued',attempt=job.get('attempt',1)+1)
        save(path/'job.json',job)
        return job

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args): pass

    def send(self,data,status=200,*,book=None):
        typ='application/octet-stream' if book else 'text/html' if isinstance(data,bytes) else 'application/json'
        if typ=='application/json':
            data=json.dumps(data,ensure_ascii=False).encode()
        self.send_response(status)
        if book:
            self.send_header('Content-Disposition','attachment; filename="'+book+'"')
        for k,v in {'Content-Type':typ if book else typ+'; charset=utf-8','Content-Length':str(len(data)),
                    'X-Content-Type-Options':'nosniff','Referrer-Policy':'no-referrer',
                    'X-Frame-Options':'DENY','Cache-Control':'no-store',
                    'Content-Security-Policy':"default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; font-src data:; img-src data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"}.items():
            self.send_header(k,v)
        self.end_headers()
        if self.command!='HEAD': self.wfile.write(data)

    def allowed(self):
        if self.headers.get('Host')!=self.server.host: return False
        return not self.path.startswith('/api/') or self.headers.get('Sec-Fetch-Site','same-origin')=='same-origin'

    def do_GET(self):
        if not self.allowed(): return self.send({},403)
        root=self.server.root
        if self.path=='/' or re.fullmatch('/task/'+ID,self.path):
            return self.send((HOME/'assets/portal.html').read_bytes())
        if self.path=='/api/jobs':
            marker=root/'.waiting'
            return self.send(dict(waiting=marker.exists() and time.time()-marker.stat().st_mtime<3,
                                  automatic=self.server.automatic,
                                  jobs=[dict(j,updated=(p/'job.json').stat().st_mtime) for p,j in jobs(root)]))
        m=re.fullmatch('/r/('+ID+r')(?:/(index(?:-([0-9]+))?\.(?:html|xmind)))?',self.path)
        if m:
            folder=root/m[1]
            if not (folder/'job.json').is_file(): return self.send({},404)
            job=read(folder)
            if job['state']!='done': return self.send({},404)
            clips=job.get('clips',1)
            if clips>1 and not m[2]:
                self.send_response(302)
                self.send_header('Location','/r/'+m[1]+'/index.html')
                self.send_header('Content-Length','0')
                self.end_headers()
                return
            if m[2] and clips<=1: return self.send({},404)
            if m[3] and (len(m[3])>8 or not 1<=int(m[3])<=clips or f'{int(m[3]):02}'!=m[3]):
                return self.send({},404)
            file=folder/(m[2] or 'index.html')
            if file.is_file() and not file.is_symlink():
                if file.suffix=='.xmind': return self.send(file.read_bytes(),book=file.name)
                page=file.read_bytes().replace(b'<div class="bar">','<div class="bar"><a href="/">＋ 新课堂</a>'.encode(),1)
                if clips>1 and not m[3]:
                    page=page.replace(b'<header>','<a href="/">＋ 新课堂</a><header>'.encode(),1)
                return self.send(page)
        return self.send({},404)
    do_HEAD=do_GET

    def do_POST(self):
        again=re.fullmatch('/api/retry/('+ID+')',self.path)
        if (not self.allowed() or (self.path!='/api/jobs' and not again) or self.headers.get('Origin')!='http://'+self.server.host
            or self.headers.get('Content-Type')!='application/octet-stream'):
            return self.send({},403)
        try:
            n=int(self.headers.get('Content-Length','-1'))
            if not 0<=n<=LIMIT: return self.send(dict(error='文件不能超过 64 MB'),413)
            if again:
                if n: return self.send({},400)
                job=retry(self.server.root,again[1])
                (self.server.root/'.submitted').touch()
                return self.send(job)
            url=clean(unquote(self.headers.get('X-Lesson','')))
            data=self.rfile.read(n)
            if len(data)!=n: return self.send(dict(error='上传中断'),400)
            ext=self.headers.get('X-Format','')
            job=enqueue(self.server.root,url,ext,data)
            (self.server.root/'.submitted').touch()
            return self.send(job,201)
        except ValueError as e:
            return self.send(dict(error=str(e)),400)

def server(root,port,automatic=False):
    http=ThreadingHTTPServer(('127.0.0.1',port), Handler)
    http.root=root
    http.automatic=automatic
    http.host='127.0.0.1:'+str(http.server_port)
    return http

if __name__=='__main__':
    os.umask(0o077)
    ap=argparse.ArgumentParser()
    ap.add_argument('--root',type=Path,default=Path.cwd()/'在线课堂'/'任务')
    sub=ap.add_subparsers(dest='cmd',required=True)
    serve=sub.add_parser('serve')
    serve.add_argument('--port',type=int,default=58608)
    serve.add_argument('--automatic',action='store_true')
    sub.add_parser('wait').add_argument('--seconds',type=int,default=900)
    sub.add_parser('list')
    sub.add_parser('dispatch').add_argument('--id')
    new=sub.add_parser('add')
    new.add_argument('url')
    new.add_argument('--slides',type=Path)
    for name in ('stage','finish'):
        cmd=sub.add_parser(name)
        cmd.add_argument('id')
        if name=='stage':
            cmd.add_argument('--message',default='')
            cmd.add_argument('state',choices=STATES[1:-2]+('failed',))
        else: cmd.add_argument('source',type=Path)
    args=ap.parse_args()
    root=args.root.resolve()
    root.mkdir(parents=True,exist_ok=True)
    if args.cmd=='serve':
        with server(root,args.port,args.automatic) as http:
            print('http://'+http.host+'/',flush=True)
            http.serve_forever()
    elif args.cmd=='list':
        for path,j in jobs(root): print(j['id'],j['state'],j.get('title',j['url']),j['slides'])
    elif args.cmd=='add':
        f=args.slides
        if f and f.stat().st_size>LIMIT: ap.error('文件不能超过 64 MB')
        print(enqueue(root,args.url,f.suffix[1:].lower() if f else '',f.read_bytes() if f else b'')['id'])
    elif args.cmd=='dispatch': claim(root,0,True,args.id)
    elif args.cmd=='wait': claim(root,args.seconds)
    else:
        if not re.fullmatch(ID,args.id): ap.error('无效任务号')
        path=root/args.id
        with locked(root):
            if args.cmd=='finish': print(finish(path,args.source.resolve()))
            else:
                j=read(path)
                if j['state']=='done': ap.error('不能修改已完成任务')
                j.update(state=args.state,message=args.message[:180])
                save(path/'job.json',j)
        if args.cmd=='finish' or args.state in ('login','failed'):
            (root/'.submitted').touch()
