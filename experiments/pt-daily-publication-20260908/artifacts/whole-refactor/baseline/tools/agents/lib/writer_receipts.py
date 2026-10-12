"""Local, non-authoritative write evidence. No artifact payloads are logged.

Cooperating writers and observer checkpoints share a short bounded lock. A
complete signature chain is required to exclude external writes. Uninstrumented
or interrupted changes remain unknown, never implicitly external. This detects
concurrency, not malicious tampering by another process with the same OS account.
"""
import fcntl
import json
import os
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]

def audit_dir():
    return Path(os.environ.get('PT_WRITER_AUDIT_DIR') or ROOT/'state/writer-audit')

@contextmanager
def locked(timeout=2.0):
    directory = audit_dir(); directory.mkdir(parents=True, exist_ok=True)
    with (directory/'receipt.lock').open('a') as handle:
        deadline = time.monotonic()+timeout
        while True:
            try:
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB); break
            except BlockingIOError:
                if time.monotonic() >= deadline:
                    raise TimeoutError('writer receipt lock unavailable')
                time.sleep(0.01)
        try: yield directory
        finally: fcntl.flock(handle, fcntl.LOCK_UN)

def signature(path):
    try:
        s=Path(path).stat()
        return {'device':s.st_dev,'inode':s.st_ino,'mtime_ns':s.st_mtime_ns,
                'ctime_ns':s.st_ctime_ns,'size':s.st_size}
    except FileNotFoundError:
        return None

def checkpoint(directory):
    return {p.name:p.stat().st_size for p in directory.glob('*.jsonl')}

@contextmanager
def recorded_write(path):
    """Enclose only the final file write/rename; never SQL, model or network I/O."""
    target=Path(path).resolve()
    with locked() as directory:
        before=signature(target)
        yield
        after=signature(target)
        stamp=datetime.now(timezone.utc)
        receipt={'version':1,'path':str(target),'before':before,'after':after,
                 'pid':os.getpid(),'ppid':os.getppid(),'session_id':os.getsid(0),'at':stamp.isoformat(),
                 'stage_token':os.environ.get('PT_WRITER_STAGE_TOKEN'),
                 'pipeline_run_id':os.environ.get('PT_PIPELINE_RUN_ID'),
                 'stage_run_id':os.environ.get('PT_STAGE_RUN_ID')}
        with (directory/(stamp.date().isoformat()+'.jsonl')).open('a') as log:
            log.write(json.dumps(receipt,separators=(',',':'))+'\n')
            log.flush();os.fsync(log.fileno())

class Snapshot(dict):
    cursor = None

def capture(roots, normalize):
    rows=Snapshot()
    with locked() as directory:
        for root in roots:
            for target in root.glob('*_latest.json'):
                try:
                    value=signature(target)
                    if value is not None: rows[normalize(target)]=value
                except OSError as exc: rows[normalize(target)]={'error':str(exc)}
        rows.cursor=checkpoint(directory)
    return rows

def interval_receipts(before, after):
    start=getattr(before,'cursor',None);end=getattr(after,'cursor',None)
    if start is None or end is None: return None
    rows=[]
    try:
        for name in sorted(set(start)|set(end)):
            lo=start.get(name,0);hi=end.get(name,0)
            if hi < lo: return None
            if hi == lo: continue
            with (audit_dir()/name).open('rb') as log:
                log.seek(lo);raw=log.read(hi-lo)
            if len(raw)!=hi-lo or not raw.endswith(b'\n'): return None
            rows.extend(json.loads(line) for line in raw.splitlines())
    except (OSError,ValueError): return None
    return rows

def classify(path, before, after, receipts, stage_token, stage_pid=None):
    """Exact before->after chain, including intermediate self/unknown changes."""
    if not stage_token or receipts is None: return 'unattributed'
    chain=[r for r in receipts if r.get('path')==str(Path(path).resolve())]
    if not chain: return 'unattributed'
    current=before;own=False
    for row in chain:
        if row.get('version')!=1 or type(row.get('pid')) is not int or row['pid']<=0 or type(row.get('session_id')) is not int or row['session_id']<=0 or row.get('before')!=current:
            return 'unattributed'
        own |= row.get('stage_token')==stage_token or (stage_pid is not None and (row['pid']==stage_pid or row['session_id']==stage_pid))
        current=row.get('after')
    if current!=after: return 'unattributed'
    return 'child_undeclared' if own else 'verified_external' if stage_pid else 'unattributed'
