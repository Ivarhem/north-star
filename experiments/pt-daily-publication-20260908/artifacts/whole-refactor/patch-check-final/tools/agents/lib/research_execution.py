"""Research entry supervision only; analysis and publication remain in the pipeline.

POSIX flock uses the existing cron lock inode. Linux subreaping also owns
orphaned descendants; process identity checks cover separate child sessions.
No network, credentials, publication writes, or schedule management here.
"""
import ctypes
import fcntl
import json
import math
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
from datetime import datetime, timezone
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[3]
FD_ENV = 'PT_RESEARCH_LEASE_FD'

def now(): return datetime.now(timezone.utc).isoformat()

def read_json(path):
    try:
        data = json.loads(Path(path).read_text())
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError): return {}

def maintenance(root):
    data = read_json(Path(root)/'configs/research_execution.json')
    if data.get('schema') != 'paper_trader.research_execution.v1' or not isinstance(data.get('reason'),str) or not data['reason'].strip():
        return 'policy_unknown'
    if data.get('state') == 'paused': return 'maintenance_paused'
    if data.get('state') != 'enabled' or not isinstance(data.get('operator_reference'),str) or not data['operator_reference'].strip(): return 'policy_unknown'
    # Preserve the older short source-edit pause as an additional gate. Its
    # missing/expired state cannot enable the independent maintenance policy.
    legacy = Path(root)/'state/batch_pause_guard.json'
    if legacy.exists():
        pause = read_json(legacy)
        if type(pause.get('active')) is not bool: return 'source_pause_unknown'
        if pause['active']: return 'source_edit_paused'
    return None

def lock_path():
    return Path('/tmp')/('paper_trader_pipeline_'+os.environ.get('USER','clawd')+'.lock')

def inventory():
    # Metadata only: never process command lines or environments.
    p = subprocess.Popen(['ps','-axo','pid=,ppid=,lstart=,stat='],stdout=subprocess.PIPE,text=True)
    try: stdout,_ = p.communicate(timeout=3)
    except BaseException:
        p.kill();p.communicate();raise
    if p.returncode: raise RuntimeError('process_inventory_unavailable')
    result={}
    for line in stdout.splitlines():
        fields=line.split()
        if len(fields)==8:
            pid,ppid=int(fields[0]),int(fields[1])
            if pid != p.pid: result[pid]=(ppid,' '.join(fields[2:7]),fields[7])
    if os.getpid() not in result: raise RuntimeError('process_inventory_incomplete')
    return result

def atomic(path, data):
    path.parent.mkdir(parents=True,exist_ok=True)
    temp=path.with_name(path.name+'.'+uuid4().hex+'.tmp')
    with temp.open('w') as f:
        json.dump(data,f,ensure_ascii=False);f.write('\n');f.flush();os.fsync(f.fileno())
    os.replace(temp,path)

def record(root, receipt):
    directory=Path(root)/'state/research_execution'
    directory.mkdir(parents=True,exist_ok=True)
    with (directory/'status.lock').open('a') as handle:
        fcntl.flock(handle,fcntl.LOCK_EX)
        atomic(directory/'attempts'/(receipt['execution_id']+'.json'),receipt)
        state=read_json(directory/'status.json')
        old=state.get('last_attempt') or {}
        # A skip does not overwrite running, failed, or partial execution.
        if receipt['execution_started'] and receipt['started_at'] >= old.get('started_at',''):
            state['last_attempt']=receipt
        else: state['last_entry_decision']=receipt
        if receipt['state']=='completed' and receipt.get('semantic_status')=='ok':
            previous=state.get('last_completed_execution') or {}
            if receipt['started_at'] >= previous.get('started_at',''): state['last_completed_execution']=receipt
        atomic(directory/'status.json',state)

def inherited_lease(root):
    """Validate real inherited lock ownership and live ancestor, not an env flag."""
    try:
        fd=int(os.environ[FD_ENV]);st=os.fstat(fd)
        path=lock_path();target=path.stat()
        if (st.st_dev,st.st_ino)!=(target.st_dev,target.st_ino): return False
        data=json.loads(os.pread(fd,8192,0))
        if data.get('root')!=str(Path(root).resolve()) or data.get('execution_id')!=os.environ.get('PT_RESEARCH_EXECUTION_ID'): return False
        rows=inventory();pid=os.getppid();ancestors=set()
        while pid in rows and pid not in ancestors:
            ancestors.add(pid);pid=rows[pid][0]
        owner=data['owner_pid']
        if owner not in ancestors or rows[owner][1]!=data['owner_start']: return False
        fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)  # same inherited open description
        return maintenance(root) is None
    except (OSError, ValueError, KeyError, RuntimeError): return False

def subreaper():
    if sys.platform!='linux': return False
    libc=ctypes.CDLL(None,use_errno=True)
    if libc.prctl(36,1,0,0,0)!=0: raise OSError(ctypes.get_errno(),'subreaper unavailable')
    return True

def supervise(root, command, *, timeout=1800, lock=None, report_path=None, background=False, grace=2.0, shed_load=False):
    root=Path(root).resolve();lock=Path(lock) if lock else lock_path()
    if report_path and not Path(report_path).is_absolute(): report_path=root/report_path
    receipt={'schema':'paper_trader.research_execution.v1','execution_id':uuid4().hex,
             'started_at':now(),'execution_started':False,'state':'not_executed',
             'semantic_status':None,'process_returncode':None,'lock_released':True}
    def decline(reason,code):
        receipt.update(reason=reason,completed_at=now(),returncode=code)
        record(root,receipt);return code
    reason=maintenance(root)
    if reason: return decline(reason,75 if reason.endswith('paused') else 78)
    if type(timeout) not in (int,float) or not math.isfinite(timeout) or timeout<=0:
        return decline('timeout_policy_unknown',78)
    if shed_load:
        try:
            if os.getloadavg()[0]>4.0: return decline('high_load',75)
        except OSError: return decline('load_unknown',78)
    prior=read_json(root/'state/research_execution/status.json').get('last_attempt') or {}
    if prior.get('state')=='cleanup_incomplete': return decline('prior_cleanup_unverified',78)
    lock.parent.mkdir(parents=True,exist_ok=True)
    handle=lock.open('a+')
    try: fcntl.flock(handle,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except BlockingIOError:
        handle.close();return decline('already_running',75)
    # Do not move ownership to another inode or unlink the lock at any point.
    reason=maintenance(root)
    if reason:
        handle.close();return decline(reason,75 if reason.endswith('paused') else 78)
    prior=read_json(root/'state/research_execution/status.json').get('last_attempt') or {}
    if prior.get('state')=='cleanup_incomplete':
        handle.close();return decline('prior_cleanup_unverified',78)
    if background:
        pid=os.fork()
        if pid:
            handle.close()  # never LOCK_UN the shared description held by worker
            receipt.update(state='delegated',worker_pid=pid,completed_at=now(),lock_released=False)
            record(root,receipt);return 0
        os.setsid()
        for number,suffix in [(0,'in'),(1,'out'),(2,'err')]:
            path=Path('/dev/null') if number==0 else root/'logs'/('research_pipeline_background.'+suffix)
            path.parent.mkdir(parents=True,exist_ok=True)
            with path.open('r' if number==0 else 'a') as stream: os.dup2(stream.fileno(),number)
    requested=[];handlers={};child=None;tracked={};cleanup_ok=False;reaping=False
    def stop(signum,frame):
        if not requested: requested.append(signum)
    def discover():
        if child: child.poll()  # reap our direct child before testing descendants
        rows=inventory()
        if child and child.pid in rows: tracked.setdefault(child.pid,rows[child.pid][1])
        changed=True
        while changed:
            changed=False
            for pid,(parent,identity,state) in rows.items():
                owned_parent=parent in tracked and parent in rows and rows[parent][1]==tracked[parent]
                if pid!=os.getpid() and (owned_parent or (reaping and parent==os.getpid())) and pid not in tracked:
                    tracked[pid]=identity;changed=True
        return {pid:row for pid,row in rows.items() if tracked.get(pid)==row[1] and not row[2].startswith('Z')}
    def send_owned(rows,signum):
        for pid in rows:
            try: os.kill(pid,signum)
            except ProcessLookupError: pass
    try:
        for s in (signal.SIGTERM,signal.SIGINT): handlers[s]=signal.signal(s,stop)
        rows=inventory();reaping=subreaper()
        identity={'root':str(root),'owner_pid':os.getpid(),'owner_start':rows[os.getpid()][1],
                  'execution_id':receipt['execution_id']}
        handle.seek(0);handle.truncate();handle.write(json.dumps(identity));handle.flush()
        env=dict(os.environ,PT_RESEARCH_LEASE_FD=str(handle.fileno()),
                 PT_RESEARCH_EXECUTION_ID=receipt['execution_id'],PAPER_TRADER_WRAPPER_STARTED_AT=receipt['started_at'])
        child=subprocess.Popen(command,cwd=root,env=env,pass_fds=(handle.fileno(),),start_new_session=True)
        receipt.update(execution_started=True,state='running',pid=child.pid,lock_released=False)
        record(root,receipt);deadline=time.monotonic()+timeout
        while child.poll() is None and not requested and time.monotonic()<deadline:
            discover();time.sleep(.025)
        timed_out=child.poll() is None and not requested
        if requested or timed_out:
            receipt.update(state='interrupted' if requested else 'timeout',signal=requested[0] if requested else None)
        else: receipt['state']='completed' if child.returncode==0 else 'failed'
        # Stop descendants even if the root already returned or they created a
        # new session. Freeze observed forks, then TERM, then bounded KILL.
        alive=discover()
        if alive:
            send_owned(alive,signal.SIGSTOP);alive=discover()
            send_owned(alive,signal.SIGTERM);send_owned(alive,signal.SIGCONT)
        end=time.monotonic()+grace
        while discover() and time.monotonic()<end: time.sleep(.025)
        end=time.monotonic()+3
        while (alive:=discover()) and time.monotonic()<end:
            send_owned(alive,signal.SIGKILL);time.sleep(.025)
        cleanup_ok=not discover()
        if child.poll() is None and cleanup_ok: child.wait(timeout=1)
        if reaping:
            while True:
                try:
                    pid,_=os.waitpid(-1,os.WNOHANG)
                    if pid==0: break
                except ChildProcessError: break
        receipt['process_returncode']=child.returncode
        report=read_json(report_path) if report_path else {}
        if report.get('batch_execution_id')==receipt['execution_id']:
            receipt.update(pipeline_run_id=report.get('pipeline_run_id'),semantic_status=report.get('status'))
            if receipt['state']=='completed' and report.get('status') not in ('ok',): receipt['state']='partial' if report.get('status') in ('partial','degraded','watch') else 'failed' if report.get('status')=='failed' else 'unknown'
        elif receipt['state']=='completed': receipt['state']='unknown'
    except Exception as exc:
        receipt.update(state='cleanup_incomplete' if child else 'failed',reason=type(exc).__name__)
        if child:
            try:
                if child.poll() is None: os.killpg(child.pid,signal.SIGKILL)
                send_owned(discover(),signal.SIGKILL);child.wait(timeout=3);cleanup_ok=not discover()
            except Exception: cleanup_ok=False
    finally:
        if child and not cleanup_ok:
            receipt.update(state='cleanup_incomplete',cleanup_verified=False,completed_at=None)
            record(root,receipt)  # quarantine before releasing ownership
        for signum,handler in handlers.items(): signal.signal(signum,handler)
        fcntl.flock(handle,fcntl.LOCK_UN);handle.close()
    receipt.update(lock_released=True,cleanup_verified=cleanup_ok,completed_at=now(),owned_pids=sorted(tracked))
    if child and not cleanup_ok: receipt['state']='cleanup_incomplete'
    elif requested: receipt['state']='interrupted'
    rc=124 if receipt['state']=='timeout' else 128+requested[0] if requested else (child.returncode if child and child.returncode is not None else 1)
    if receipt['state'] in ('failed','unknown','cleanup_incomplete') and rc==0: rc=1
    receipt['returncode']=rc;record(root,receipt)
    if background: os._exit(rc if rc>=0 else 128-rc)
    return rc

def pipeline_main(root, callback):
    if inherited_lease(root): return callback()
    try: timeout=float(os.environ.get('PAPER_TRADER_PIPELINE_TIMEOUT_SECONDS','1800'))
    except ValueError: timeout=None
    report_path=next((v.split('=',1)[1] for v in sys.argv if v.startswith('--output=')),None)
    report_path=report_path or next((sys.argv[i+1] for i,v in enumerate(sys.argv[:-1]) if v=='--output'),'/tmp/research_pipeline_latest.json')
    return supervise(root,[sys.executable,str(Path(root)/'tools/agents/research_pipeline_agent.py'),*sys.argv[1:]],
                     timeout=timeout,report_path=report_path)

def main():
    if sys.argv[1:]==['--verify-worker']:
        return 0 if inherited_lease(ROOT) else 78
    if sys.argv[1:2]!=['--wrapper']: return 64
    args=sys.argv[2:]
    if args not in ([],['--foreground']): return 64
    try: timeout=float(os.environ.get('PAPER_TRADER_PIPELINE_TIMEOUT_SECONDS','1800'))
    except ValueError: timeout=None
    # Apply maintenance BEFORE load shedding/delegation/credential loading.
    return supervise(ROOT,['bash',str(ROOT/'scripts/research_org_worker.sh')],timeout=timeout,
                     background=not args and os.environ.get('PAPER_TRADER_PIPELINE_BACKGROUND','1')=='1',
                     report_path='/tmp/research_pipeline_latest.json',shed_load=True)

if __name__=='__main__': raise SystemExit(main())
