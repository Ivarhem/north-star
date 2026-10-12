from contextlib import closing
"""Only owner of query database writes. Two DBs never require a joint commit."""
import json
import sqlite3
from pathlib import Path
from .domain import canonical, instant, utcnow,candidate_identity


def initialize(path, policy_version, policy_hash=None):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path)) as db, db:
        db.executescript("""
        PRAGMA journal_mode=WAL;
        CREATE TABLE IF NOT EXISTS metadata(key TEXT PRIMARY KEY,value TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS generations(id TEXT PRIMARY KEY,scope TEXT NOT NULL,payload TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS records(generation_id TEXT NOT NULL,id TEXT NOT NULL,payload TEXT NOT NULL,
          PRIMARY KEY(generation_id,id));
        CREATE TABLE IF NOT EXISTS pointers(scope TEXT PRIMARY KEY,generation_id TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS attempts(scope TEXT PRIMARY KEY,candidate_id TEXT NOT NULL,started_at TEXT NOT NULL,
          sequence INTEGER NOT NULL,payload TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS receipts(candidate_id TEXT PRIMARY KEY,payload TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS performance(id TEXT PRIMARY KEY,payload TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS operations(id TEXT PRIMARY KEY,payload TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS history(id TEXT PRIMARY KEY,payload TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS archives(id TEXT PRIMARY KEY,payload TEXT NOT NULL);
        """)
        db.execute("INSERT OR IGNORE INTO metadata VALUES('policy_version',?)", (policy_version,))
        db.execute("INSERT OR IGNORE INTO metadata VALUES('policy_hash',?)", (policy_hash or "unverified",))


def set_policy(path, version, policy_hash=None):
    if not isinstance(version, str) or not version.strip():
        raise ValueError("policy_version_missing")
    with closing(sqlite3.connect(path)) as db, db:
        old=dict(db.execute("SELECT key,value FROM metadata"))
        if old.get("policy_version")==version and policy_hash and old.get("policy_hash") not in ("unverified",policy_hash):
            raise ValueError("changed_policy_requires_new_version")
        db.execute("UPDATE metadata SET value=? WHERE key='policy_version'", (version,))
        db.execute("UPDATE metadata SET value=? WHERE key='policy_hash'", (policy_hash or "unverified",))


def publish(path, candidate, *, as_of=None, before_pointer=None, allow_synthetic=False, clock=None):
    clock=clock or ((lambda:as_of) if allow_synthetic and candidate.get("synthetic") and as_of else utcnow)
    now = as_of or clock()
    if candidate_identity(candidate)!=candidate.get("candidate_id"):
        raise ValueError("candidate_content_hash_mismatch")
    if candidate.get("synthetic") and not allow_synthetic:
        raise ValueError("synthetic_publication_requires_isolated_mode")
    cid, scope = candidate["candidate_id"], candidate["scope"]
    with closing(sqlite3.connect(path, timeout=5)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        existing = db.execute("SELECT payload FROM receipts WHERE candidate_id=?", (cid,)).fetchone()
        if existing:
            receipt=dict(json.loads(existing[0]),reused=True)
        else:
            prepared=clock()
            if instant(prepared)<instant(now):raise ValueError("publication_clock_before_evaluation")
            active = dict(db.execute("SELECT key,value FROM metadata"))
            previous = db.execute("SELECT started_at,sequence FROM attempts WHERE scope=?", (scope,)).fetchone()
            started=candidate.get("run_started_at",candidate["analysis_started_at"])
            order = (instant(started), candidate["sequence"])
            if previous and order < (instant(previous[0]), previous[1]):
                outcome = "superseded"
            elif candidate["policy_version"] != active["policy_version"] or candidate["policy_hash"] != active["policy_hash"]:
                outcome = "policy_obsolete"
            elif candidate.get("valid_until") and instant(candidate["valid_until"]) <= instant(prepared):
                outcome = "expired_before_publication"
            else:
                outcome = candidate["state"]
            selected_records=candidate['records'];selection_receipt=None
            if candidate.get('recommendation_selection') and scope=='recommendations' and outcome in ('published','partial','zero'):
                from .recommendation_selection import admit,day
                if day(candidate['analysis_completed_at'])!=day(prepared):
                    outcome='selection_day_expired'
                else:
                    selected_records,selection_receipt=admit(db,candidate,prepared)
                    if not selected_records:outcome='zero'
            payload = dict(candidate, published_at=prepared if outcome in ("published","partial","zero") else None, attempted_at=prepared,outcome=outcome,
                           eligible_count=len(selected_records), excluded_count=len(candidate["excluded"]))
            if selection_receipt:
                payload['daily_selection']=selection_receipt
                if payload.get('universe_coverage'):
                    import copy
                    payload['universe_coverage']=copy.deepcopy(payload['universe_coverage'])
                    for market,counts in payload['universe_coverage']['markets'].items():
                        counts['qualified_before_selection']=counts['final_recommendations']
                        counts['final_recommendations']=sum(r['market']==market for r in selected_records)
                        counts['scope_records']=counts['final_recommendations']
            # Excluded payloads stay in analysis storage, never enter current records.
            summary = {k: v for k, v in payload.items() if k not in ("records", "excluded")}
            summary["excluded_reasons"] = sorted({reason for r in candidate["excluded"] for reason in r["reasons"]})
            if outcome != "superseded":
                db.execute("INSERT OR REPLACE INTO attempts VALUES(?,?,?,?,?)",
                           (scope, cid, started, candidate["sequence"], canonical(summary)))
            if outcome in ("published", "partial", "zero"):
                db.execute("INSERT INTO generations VALUES(?,?,?)", (cid, scope, canonical(summary)))
                db.executemany("INSERT INTO records VALUES(?,?,?)",
                               [(cid, r["record_id"], canonical(r)) for r in selected_records])
                if before_pointer:
                    before_pointer()  # deterministic offline failure injection; rolls back all query writes
                db.execute("INSERT OR REPLACE INTO pointers VALUES(?,?)", (scope, cid))
            receipt = {"candidate_id": cid, "scope": scope, "outcome": outcome, "stored_at": prepared, "evaluated_at": now, "commit_clock_version": 1, "reused": False}
            if selection_receipt:receipt['daily_selection']=selection_receipt
            db.execute("INSERT INTO receipts VALUES(?,?)", (cid, canonical(receipt)))
    return confirm_commit(path,receipt,clock,recovery=bool(existing))


def confirm_commit(path,receipt,clock,recovery=False):
    # A separate immutable observation AFTER the atomic publication transaction.
    # If a crash interrupted this acknowledgement, a later observation is conservative.
    if receipt.get("commit_clock_version")!=1 or receipt.get("committed_at") or receipt["outcome"] not in ("published","partial","zero"):
        return receipt
    observed=clock()
    if instant(observed)<instant(receipt["stored_at"]):raise ValueError("publication_clock_reversed")
    with closing(sqlite3.connect(path)) as db,db:
        db.execute("BEGIN IMMEDIATE")
        original=json.loads(db.execute("SELECT payload FROM receipts WHERE candidate_id=?",(receipt["candidate_id"],)).fetchone()[0])
        if not original.get("committed_at"):
            original.update(committed_at=observed,commit_observation="recovery_observation" if recovery else "post_commit")
            db.execute("UPDATE receipts SET payload=? WHERE candidate_id=?",(canonical(original),receipt["candidate_id"]))
    return dict(original,reused=receipt["reused"])


def publish_document(path, table, key, document):
    if table not in ("performance", "operations", "history"):
        raise ValueError("not_a_projection")
    with closing(sqlite3.connect(path)) as db, db:
        if document.get('kind') in ('paper_simulation','paper_repeat'):
            db.execute('BEGIN IMMEDIATE')
            old=db.execute(f'SELECT payload FROM {table} WHERE id=?',(key,)).fetchone()
            if old:
                prior=json.loads(old[0])
                if prior['revision']>document['revision']:return
                if prior['revision']==document['revision']:
                    if canonical(prior)!=canonical(document):raise ValueError('simulation_projection_conflict')
                    return
        db.execute(f"INSERT OR REPLACE INTO {table} VALUES(?,?)", (key, canonical(document)))
