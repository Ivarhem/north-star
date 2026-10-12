"""Analysis-side registry, finite run journal and quote cache. No GET imports."""
import json,sqlite3,fcntl,os,stat
from contextlib import closing,contextmanager
from pathlib import Path
from .domain import canonical,identity
from . import session_calendar
def initialize(path):
    with closing(sqlite3.connect(path)) as db,db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS universe_registry(id TEXT PRIMARY KEY,payload TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS universe_documents(id TEXT PRIMARY KEY,body BLOB NOT NULL,receipt TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS universe_metadata(key TEXT PRIMARY KEY,payload TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS universe_runs(id TEXT PRIMARY KEY,input_hash TEXT NOT NULL,payload TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS universe_slots(run_id TEXT NOT NULL,key TEXT NOT NULL,payload TEXT NOT NULL,PRIMARY KEY(run_id,key));
        CREATE TABLE IF NOT EXISTS universe_assets(key TEXT PRIMARY KEY,sequence INTEGER NOT NULL,source TEXT);
        """)
@contextmanager
def lock(path):
    fd=os.open(str(Path(path).resolve())+'.universe.lock',os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
    try:
        meta=os.fstat(fd)
        if not stat.S_ISREG(meta.st_mode) or stat.S_IMODE(meta.st_mode)!=0o600 or meta.st_uid!=os.getuid():raise ValueError('universe_lock_invalid')
        try:fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:raise ValueError('universe_execution_busy') from None
        yield
    finally:os.close(fd) # permanent lock file; never unlink
def get(path,table,key,column='id'):
    assert (table,column) in (('universe_registry','id'),('universe_runs','id'),('universe_metadata','key'))
    with closing(sqlite3.connect(Path(path).resolve().as_uri()+'?mode=ro',uri=True)) as db:
        row=db.execute(f'SELECT payload FROM {table} WHERE {column}=?',(key,)).fetchone()
        return json.loads(row[0]) if row else None
def metadata(path,key,data):
    with closing(sqlite3.connect(path)) as db,db:db.execute('INSERT OR REPLACE INTO universe_metadata VALUES(?,?)',(key,canonical(data)))
def save_registry(path,packet,documents):
    with closing(sqlite3.connect(path)) as db,db:
        db.execute('BEGIN IMMEDIATE')
        for body,receipt in documents.values():
            db.execute('INSERT OR IGNORE INTO universe_documents VALUES(?,?,?)',(receipt['sha256'],body,canonical(receipt)))
        db.execute('INSERT OR IGNORE INTO universe_registry VALUES(?,?)',(packet['registry_id'],canonical(packet)))
        db.execute("INSERT OR REPLACE INTO universe_metadata VALUES('current_registry',?)",(canonical({'id':packet['registry_id']}),))
def run(path,run_id,digest):
    with closing(sqlite3.connect(path)) as db:
        row=db.execute('SELECT input_hash,payload FROM universe_runs WHERE id=?',(run_id,)).fetchone()
        if row and row[0]!=digest:raise ValueError('universe_run_input_conflict')
        return json.loads(row[1]) if row else None
def save_run(path,run_id,digest,payload):
    with closing(sqlite3.connect(path)) as db,db:
        old=db.execute('SELECT input_hash FROM universe_runs WHERE id=?',(run_id,)).fetchone()
        if old and old[0]!=digest:raise ValueError('universe_run_input_conflict')
        db.execute('INSERT OR REPLACE INTO universe_runs VALUES(?,?,?)',(run_id,digest,canonical(payload)))
def assets(path):
    with closing(sqlite3.connect(path)) as db:
        return {r[0]:{'sequence':r[1],'source':json.loads(r[2]) if r[2] else None} for r in db.execute('SELECT key,sequence,source FROM universe_assets')}
def slots(path,run_id):
    with closing(sqlite3.connect(path)) as db:
        return {r[0]:json.loads(r[1]) for r in db.execute('SELECT key,payload FROM universe_slots WHERE run_id=?',(run_id,))}
def slot(path,run_id,key,payload):
    with closing(sqlite3.connect(path)) as db,db:
        db.execute('BEGIN IMMEDIATE')
        old=db.execute('SELECT payload FROM universe_slots WHERE run_id=? AND key=?',(run_id,key)).fetchone()
        if old:
            prior=json.loads(old[0])
            if prior['state']!='inflight' and prior!=payload:raise ValueError('universe_slot_already_final')
        db.execute('INSERT OR REPLACE INTO universe_slots VALUES(?,?,?)',(run_id,key,canonical(payload)))
        # First claim is not a HTTP attempt. Definite preflight rejection must not
        # penalize rotation; interrupted wire outcome remains explicitly unknown.
        if (not old or json.loads(old[0])!=payload) and (payload['state'] in ('cache','unknown') or payload.get('network_requested') is True):
            seq=db.execute('SELECT coalesce(max(sequence),0)+1 FROM universe_assets').fetchone()[0]
            db.execute('INSERT INTO universe_assets VALUES(?,?,NULL) ON CONFLICT(key) DO UPDATE SET sequence=excluded.sequence',(key,seq))
        if payload.get('source'):
            db.execute('INSERT INTO universe_assets VALUES(?,0,?) ON CONFLICT(key) DO UPDATE SET source=excluded.source',(key,canonical(payload['source'])))
def verified_context(path,envelope,policy,time_policy):
    from .producer import produce
    from .ingestion import normalize
    from .universe_master import instrument
    evidence=envelope.get('universe_evidence')
    if not evidence:return None
    saved=get(path,'universe_runs',envelope['run_id'])
    if not saved or not saved.get('bundle') or normalize(produce(saved['bundle']))!=envelope:
        raise ValueError('universe_run_evidence_unverified')
    registry=get(path,'universe_registry',saved['registry_id']) if saved.get('registry_id') else None
    from .universe_names import build as name_rules
    expected_names=name_rules(registry,saved['specs'],policy.get('news_entities'),envelope['run_id'])
    if envelope.get('news_entities')!=expected_names:raise ValueError('universe_news_binding_unverified')
    bindings={};instruments={}
    if registry:
        entries={r['key']:r for r in registry['rows'] if r['supported']}
        for spec in saved['specs']:
            row=entries[spec['market']+':'+spec['symbol']]
            expected=instrument(row,registry['registry_id'],policy)
            if spec!=expected:raise ValueError('universe_registry_binding_invalid')
            bindings[registry['registry_id']+':'+row['key']]=expected;instruments[spec['symbol']]=expected
    trusted_calendars=set();old_rows={}
    for source in envelope['sources']:
        if source.get('provider')!='kis_daily':continue
        req=source['raw']['request'];spec=req['spec'];rid=spec.get('registry_id')
        if not rid:raise ValueError('universe_unregistered_source')
        if rid not in old_rows:
            old=get(path,'universe_registry',rid)
            old_rows[rid]={r['key']:r for r in old['rows'] if r['supported']} if old else {}
        row=old_rows[rid].get(source['market']+':'+source['symbol'])
        if not row or spec!= {k:v for k,v in instrument(row,rid,policy).items() if k!='name'}:
            raise ValueError('universe_source_registry_conflict')
        bindings[rid+':'+row['key']]=instrument(row,rid,policy)
        instruments[source['symbol']]=bindings[rid+':'+row['key']]
        calhash=source.get('calendar_evidence_hash')
        with closing(sqlite3.connect(path)) as db:
            packet=db.execute('SELECT payload FROM calendar_evidence WHERE id=?',(calhash,)).fetchone()
        if packet:
            stored=json.loads(packet[0])
            if stored.get('evidence_hash')!=calhash or not session_calendar.valid(stored,policy,stored.get('run_id'),stored.get('generated_at')):continue
            oldcal=stored['calendars'].get(source['exchange'],{})
            current=time_policy.get('calendars',{}).get(source['exchange'],{})
            oldsessions={s['trading_day']:s for s in oldcal.get('sessions',[])}
            current_sessions={s['trading_day']:s for s in current.get('sessions',[])}
            if json.loads(packet[0]).get('rules_hash')==identity(policy.get('calendar_rules',{})) and all(oldsessions.get(o['trading_day'])==current_sessions.get(o['trading_day']) and o['trading_day'] in current_sessions
                   for o in source['raw'].get('history_observations',source['raw']['observations'])):
                trusted_calendars.add(calhash)
    return {'bindings':bindings,'instruments':instruments,'calendar_hashes':sorted(trusted_calendars),'coverage':evidence,'news_entities':expected_names}
