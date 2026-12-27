"""One delivery attempt per queue event. No polling, no shell, no course data in prompts."""
import argparse
import re
import subprocess
import time
from pathlib import Path
from uuid import UUID
from portal import locked, jobs, save, read, ACTIVE, ID

def notify(thread, job_id):
    assert re.fullmatch(ID, job_id)
    prompt = (f'智学北航网页提交事件。请使用 $buaa-lecture，在当前项目运行 python3 -B '
              f'.agents/skills/buaa-lecture/scripts/portal.py dispatch --id {job_id}。'
              '若未领取到任务，立即结束，不要领取其他任务。若领取成功，按技能完成该课的读取、制作、检查与 finish。'
              '如需登录或失败，使用 stage 和 --message 在网页说明恢复办法。仅处理本次领取的课堂。')
    def run(*args):
        return subprocess.run(['codex',*args],capture_output=True,text=True,timeout=45)
    if run('app-server','daemon','version').returncode:
        if run('app-server','daemon','start').returncode:
            raise RuntimeError('daemon unavailable')
    result=run('queue','--thread',str(UUID(str(thread))),'--message',prompt,'--resume')
    if result.returncode or 'Queued message' not in result.stdout+result.stderr:
        raise RuntimeError('queue unavailable')
    if 'could not resume' in result.stderr:
        return '消息已排入 Codex，等待会话接收。'
    return '已通知 Codex，等待接单。'

def wake(root,thread,send=notify):
    with locked(root):
        queue=sorted(jobs(root),key=lambda item:item[1]['created'])
        if any(j['state'] in ACTIVE for _,j in queue): return
        pending=next(((p,j) for p,j in queue if j['state']=='queued'),None)
        if not pending: return
        path,j=pending
        if j.get('notified'): return
        stamp=time.time()
        j.update(notified=stamp,message='正在通知 Codex。')
        save(path/'job.json',j)
    try:
        message=send(thread,path.name)
    except (OSError,RuntimeError,subprocess.SubprocessError):
        message='无法通知 Codex，请检查本机服务后重试。'
    with locked(root):
        j=read(path)
        if j['state']=='queued' and j.get('notified')==stamp:
            j.update(message=message)
            if message.startswith('无法'): j.update(state='failed')
            save(path/'job.json',j)
            if j['state']=='failed': (root/'.submitted').touch()
    return message

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--thread',type=UUID,required=True)
    args=ap.parse_args()
    wake(Path.cwd()/'在线课堂'/'任务',args.thread)
