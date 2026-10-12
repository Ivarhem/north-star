"""Analysis-side paper research persistence. Not an account, order or trade ledger."""
import json
import sqlite3
from contextlib import contextmanager
from .domain import canonical,identity,utcnow,instant


@contextmanager
def connection(path):
    db=sqlite3.connect(path,timeout=5);db.row_factory=sqlite3.Row
    try:
        with db:yield db
    finally:db.close()


def initialize(path):
    with connection(path) as db:
        db.executescript('''
        CREATE TABLE IF NOT EXISTS auto_paper_decisions(id TEXT PRIMARY KEY,decided_at TEXT NOT NULL,payload TEXT NOT NULL,review_order INTEGER NOT NULL DEFAULT 0);
        CREATE INDEX IF NOT EXISTS auto_paper_review_order ON auto_paper_decisions(review_order,decided_at,id);
        CREATE TABLE IF NOT EXISTS auto_paper_prices(id TEXT PRIMARY KEY,asset TEXT NOT NULL,basis TEXT NOT NULL,ended_at TEXT NOT NULL,payload TEXT NOT NULL);
        CREATE INDEX IF NOT EXISTS auto_paper_price_lookup ON auto_paper_prices(asset,basis,ended_at,id);
        CREATE TABLE IF NOT EXISTS auto_paper_price_revisions(id TEXT PRIMARY KEY,point_id TEXT NOT NULL,payload TEXT NOT NULL);
        CREATE INDEX IF NOT EXISTS auto_paper_revision_point ON auto_paper_price_revisions(point_id,id);
        CREATE TABLE IF NOT EXISTS auto_paper_adjustments(id TEXT PRIMARY KEY,asset TEXT NOT NULL,effective_at REAL,payload TEXT NOT NULL);
        CREATE INDEX IF NOT EXISTS auto_paper_adjustment_lookup ON auto_paper_adjustments(asset,effective_at);
        CREATE TABLE IF NOT EXISTS auto_paper_results(id TEXT PRIMARY KEY,decision_id TEXT NOT NULL,payload TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS auto_paper_current(decision_id TEXT PRIMARY KEY,payload TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS auto_paper_meta(key TEXT PRIMARY KEY,value TEXT NOT NULL);
        ''')


def pending_jobs(path):
    with connection(path) as db:
        return [r[0] for r in db.execute('SELECT candidate_id FROM paper_jobs WHERE done=0 ORDER BY rowid LIMIT 100')]


def capture(path,cid,decisions):
    count=0
    with connection(path) as db:
        for d in decisions:
            count+=db.execute('INSERT OR IGNORE INTO auto_paper_decisions(id,decided_at,payload) VALUES(?,?,?)',(d['decision_id'],d['decided_at'],canonical(d))).rowcount
        db.execute('UPDATE paper_jobs SET done=1 WHERE candidate_id=?',(cid,))
    return count


def put_prices(path,points):
    with connection(path) as db:
        for p in points:
            # Recapture never changes original source/collection metadata of the stored point.
            db.execute('INSERT OR IGNORE INTO auto_paper_prices VALUES(?,?,?,?,?)',(p['id'],p['asset'],p['basis_hash'],p['ended_at'],canonical(p)))
            revision={'point_id':p['id'],'raw_hash':p['raw_hash'],'source_ref':p['source_ref'],'source_id':p['source_id'],
                      'collected_at':p['collected_at'],'split_events':p.get('split_events',{})}
            rid=identity({k:v for k,v in revision.items() if k!='collected_at'})
            db.execute('INSERT OR IGNORE INTO auto_paper_price_revisions VALUES(?,?,?)',(rid,p['id'],canonical(revision)))
            events=p.get('split_events',{})
            try:
                if not isinstance(events,dict) or len(events)>128:raise ValueError('split_shape')
                markers=[(float(value.get('date',key)),value) for key,value in events.items()]
                import math
                if any(not math.isfinite(at) for at,_ in markers):raise ValueError('split_time')
            except (ValueError,TypeError,AttributeError):markers=[(None,{'reason':'adjustment_metadata_unknown'})]
            for at,value in markers:
                marker={'asset':p['asset'],'effective_at':at,'event':value,'raw_hash':p['raw_hash'],'collected_at':p['collected_at'],'source_ref':p['source_ref']}
                key=identity({'asset':p['asset'],'effective_at':at,'event':value})
                db.execute('INSERT OR IGNORE INTO auto_paper_adjustments VALUES(?,?,?,?)',(key,p['asset'],at,canonical(marker)))


def evaluation_page(path,limit=200):
    with connection(path) as db:
        return [json.loads(r[0]) for r in db.execute('SELECT payload FROM auto_paper_decisions ORDER BY review_order,decided_at,id LIMIT ?',(limit,))]


def point_choices(path,d):
    with connection(path) as db:
        params=(d['asset'],d['basis_hash'])
        entry=[json.loads(r[0]) for r in db.execute('SELECT payload FROM auto_paper_prices WHERE asset=? AND basis=? AND ended_at=? ORDER BY id LIMIT 2',(*params,d['entry_ended_at']))]
        future=[json.loads(r[0]) for r in db.execute('SELECT payload FROM auto_paper_prices WHERE asset=? AND basis=? AND ended_at>? ORDER BY ended_at,id LIMIT 2',(*params,d['decided_at']))]
        other=db.execute('SELECT 1 FROM auto_paper_prices WHERE asset=? AND basis<>? AND ended_at>? LIMIT 1',(*params,d['decided_at'])).fetchone()
        end=future[0]['ended_at'] if future else d['decided_at']
        adjustment=db.execute('SELECT 1 FROM auto_paper_adjustments WHERE asset=? AND (effective_at IS NULL OR (effective_at>? AND effective_at<=?)) LIMIT 1',
                             (d['asset'],instant(d['entry_ended_at']).timestamp(),instant(end).timestamp())).fetchone()
        return entry,future,bool(other),bool(adjustment)


def save_results(path,rows):
    with connection(path) as db:
        prior=db.execute("SELECT value FROM auto_paper_meta WHERE key='review_order'").fetchone()
        order=int(prior[0])+1 if prior else 1
        for row in rows:
            previous=db.execute('SELECT payload FROM auto_paper_current WHERE decision_id=?',(row['decision_id'],)).fetchone()
            if row['net_return_pct'] is None and previous:
                old=json.loads(previous[0])
                retained=old if old.get('net_return_pct') is not None else old.get('last_valid_result')
                if retained is not None:row['last_valid_result']=retained
            rid=identity(row)
            db.execute('INSERT OR IGNORE INTO auto_paper_results VALUES(?,?,?)',(rid,row['decision_id'],canonical(row)))
            db.execute('INSERT OR REPLACE INTO auto_paper_current VALUES(?,?)',(row['decision_id'],canonical(row)))
            db.execute('UPDATE auto_paper_decisions SET review_order=? WHERE id=?',(order,row['decision_id']))
        if rows:db.execute("INSERT OR REPLACE INTO auto_paper_meta VALUES('review_order',?)",(str(order),))


def projection(path):
    with connection(path) as db:
        rows=[json.loads(r[0]) for r in db.execute('SELECT c.payload FROM auto_paper_current c JOIN auto_paper_decisions d ON d.id=c.decision_id ORDER BY d.decided_at DESC,d.id LIMIT 100')]
        total=db.execute('SELECT count(*) FROM auto_paper_decisions').fetchone()[0]
        evaluated=db.execute('SELECT count(*) FROM auto_paper_current').fetchone()[0]
        return rows,total,evaluated
