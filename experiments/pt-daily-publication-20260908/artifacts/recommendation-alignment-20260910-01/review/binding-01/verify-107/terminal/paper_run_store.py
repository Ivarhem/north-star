"""Repeat ownership, input bindings and monotone checkpoints in the analysis DB."""
import fcntl,json,os,sqlite3
from contextlib import closing,contextmanager
from pathlib import Path
from .domain import canonical,identity


def initialize(path):
    with closing(sqlite3.connect(path)) as db,db:
        db.executescript('''
        CREATE TABLE IF NOT EXISTS paper_plans(id TEXT PRIMARY KEY,evaluation_id TEXT UNIQUE NOT NULL,plan_hash TEXT NOT NULL,plan TEXT NOT NULL,state TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS paper_plan_bindings(plan_id TEXT NOT NULL,slot_id TEXT NOT NULL,candidate_id TEXT,candidate_hash TEXT,observed_at TEXT NOT NULL,PRIMARY KEY(plan_id,slot_id));
        CREATE TABLE IF NOT EXISTS paper_plan_commands(plan_id TEXT NOT NULL,step_id TEXT NOT NULL,command_id TEXT NOT NULL,request_hash TEXT NOT NULL,request TEXT NOT NULL,event TEXT,PRIMARY KEY(plan_id,step_id));
        CREATE TABLE IF NOT EXISTS paper_plan_interventions(plan_id TEXT NOT NULL,id TEXT NOT NULL,payload TEXT NOT NULL,PRIMARY KEY(plan_id,id));
        ''')


@contextmanager
def transaction(path):
    with closing(sqlite3.connect(Path(path).resolve().as_uri()+'?mode=rw',uri=True,timeout=5)) as db,db:
        db.execute('BEGIN IMMEDIATE');yield db


def get(db,key):
    row=db.execute('SELECT plan_hash,plan,state FROM paper_plans WHERE id=?',(key,)).fetchone()
    if not row:raise ValueError('plan_missing')
    p=json.loads(row[1])
    if identity(p)!=row[0]:raise ValueError('plan_integrity')
    return p,json.loads(row[2])


def save(db,p,s):
    revision=s['revision'];s['revision']+=1
    result=db.execute("UPDATE paper_plans SET state=? WHERE id=? AND json_extract(state,'$.revision')=?",(canonical(s),p['plan_id'],revision))
    if result.rowcount!=1:raise ValueError('plan_progress_conflict')


def authorize(db,evaluation_id,request):
    # Old P1 databases remain usable; initialization is an explicit command.
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='paper_plans'").fetchone():return
    owner=db.execute('SELECT id FROM paper_plans WHERE evaluation_id=?',(evaluation_id,)).fetchone()
    if not owner:return
    row=db.execute('SELECT request_hash,event FROM paper_plan_commands WHERE plan_id=? AND command_id=?',(owner[0],request['command_id'])).fetchone()
    if not row or row[0]!=identity(request):raise ValueError('evaluation_owned_by_plan')
    terminal=json.loads(row[1]) if row[1] else None
    if terminal and terminal.get('origin')=='runner':
        # A runner-only terminal receipt authorizes no new P1 effects. Existing
        # exact P1 events still own their idempotent recovery path.
        if not event(db,{'evaluation_id':evaluation_id},request):raise ValueError('managed_command_not_executable')


def terminate(db,p,req,receipt):
    """Persist an executionless outcome while holding the P1 writer exclusion."""
    if receipt.get('origin')!='runner' or receipt.get('state') not in ('skipped','failed'):raise ValueError('runner_terminal_contract')
    if receipt.get('command_id')!=req['command_id'] or receipt.get('as_of')!=req['as_of']:raise ValueError('runner_terminal_identity')
    if event(db,p,req):raise ValueError('runner_terminal_event_conflict')
    row=db.execute('SELECT request_hash,event FROM paper_plan_commands WHERE plan_id=? AND command_id=?',(p['plan_id'],req['command_id'])).fetchone()
    if not row or row[0]!=identity(req):raise ValueError('evaluation_owned_by_plan')
    if row[1] and json.loads(row[1])!=receipt:raise ValueError('reconciled_event_changed')
    db.execute('UPDATE paper_plan_commands SET event=? WHERE plan_id=? AND command_id=?',(canonical(receipt),p['plan_id'],req['command_id']))
    return receipt


@contextmanager
def lease(path,evaluation_id):
    # Stable inode, no unlink/lease expiry/lock stealing. OS releases on death.
    name=Path(path).parent/('paper-plan-'+identity(evaluation_id)+'.lock')
    fd=os.open(name,os.O_RDWR|os.O_CREAT,0o600)
    try:
        try:fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:raise ValueError('plan_busy') from None
        yield
    finally:os.close(fd)


def event(db,p,req):
    row=db.execute('SELECT request_hash,payload FROM paper_simulation_events WHERE evaluation_id=? AND command_id=?',(p['evaluation_id'],req['command_id'])).fetchone()
    if not row:return None
    if row[0]!=identity(req):raise ValueError('plan_event_hash_conflict')
    found=json.loads(row[1])
    if found.get('command_id')!=req['command_id'] or found.get('as_of')!=req['as_of']:raise ValueError('plan_event_identity_conflict')
    return found
