"""Install per-user macOS launch agents only on explicit opt-in."""
import argparse
import os
from pathlib import Path
import plistlib
import shutil
import subprocess
import sys
from uuid import UUID

def install(thread):
    if sys.platform!='darwin': raise SystemExit('自动接单安装器需要 macOS')
    cli=shutil.which('codex')
    if not cli: raise SystemExit('请先安装支持 queue --resume 的 Codex CLI')
    if '--resume' not in subprocess.check_output([cli,'queue','--help'],text=True):
        raise SystemExit('当前 Codex CLI 不支持 queue --resume')
    base=Path.cwd().resolve()
    src=Path(__file__).resolve().parent
    if src!=base/'.agents/skills/buaa-lecture/scripts':
        raise SystemExit('请在安装本 Skill 的项目根目录运行')
    root=base/'在线课堂/任务'
    root.mkdir(mode=0o700,parents=True,exist_ok=True)
    agents=Path.home()/'Library/LaunchAgents'
    agents.mkdir(exist_ok=True)
    domain='gui/'+str(os.getuid())
    marker=root/'.submitted'
    common=dict(WorkingDirectory=str(base),RunAtLoad=True,
                EnvironmentVariables={'PATH':str(Path(cli).parent)+':/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin'})
    plans={}
    for name,args,options in [
        ('wake',['wake.py','--thread',str(thread)],dict(WatchPaths=[str(marker)],ThrottleInterval=2)),
        ('portal',['portal.py','serve','--automatic'],dict(KeepAlive=True,ThrottleInterval=10))]:
        label='local.buaa-lecture.'+name
        path=agents/(label+'.plist')
        if path.exists() and plistlib.loads(path.read_bytes()).get('WorkingDirectory')!=str(base):
            raise SystemExit('已有其他项目绑定该服务，未覆盖。')
        plans[label]=(path,dict(common,Label=label,ProgramArguments=[sys.executable,'-B',str(src/args[0]),*args[1:]],**options))
    import socket
    with socket.socket() as sock:
        if sock.connect_ex(('127.0.0.1',58608))==0 and subprocess.run(['launchctl','print',domain+'/local.buaa-lecture.portal'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode:
            raise SystemExit('58608 已被占用，请先确认并停止原服务。')
    marker.touch(exist_ok=True)
    for label,(path,config) in plans.items():
        subprocess.run(['launchctl','bootout',domain+'/'+label],stderr=subprocess.DEVNULL)
        path.write_bytes(plistlib.dumps(config))
        subprocess.run(['launchctl','bootstrap',domain,str(path)],check=True)
    print('http://127.0.0.1:58608/')

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--thread',type=UUID,required=True)
    install(ap.parse_args().thread)
