from contextlib import closing
"""Explicitly initialized analysis database and durable publication outbox."""
import json
import sqlite3
from pathlib import Path
from .domain import canonical, identity, utcnow,candidate_identity


def initialize(path):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path)) as db, db:
        db.executescript("""
        PRAGMA journal_mode=WAL;
        CREATE TABLE IF NOT EXISTS raw_sources(id TEXT PRIMARY KEY, payload TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS analyses(id TEXT PRIMARY KEY, payload TEXT NOT NULL, stored_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS runs(sequence INTEGER PRIMARY KEY AUTOINCREMENT, id TEXT UNIQUE NOT NULL,
          input_hash TEXT NOT NULL, started_at TEXT NOT NULL, completed_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS candidates(id TEXT PRIMARY KEY, run_id TEXT NOT NULL, payload TEXT NOT NULL,
          stored_at TEXT NOT NULL, receipt TEXT);
        CREATE TABLE IF NOT EXISTS migration_rows(source TEXT NOT NULL, table_name TEXT NOT NULL,
          row_number INTEGER NOT NULL, payload TEXT NOT NULL, PRIMARY KEY(source,table_name,row_number));
        CREATE TABLE IF NOT EXISTS migrations(id TEXT PRIMARY KEY, payload TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS paper_inputs(id TEXT PRIMARY KEY, payload TEXT NOT NULL, stored_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS feed_cache(url TEXT PRIMARY KEY,body BLOB NOT NULL,etag TEXT,modified TEXT,collected_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS calendar_evidence(id TEXT PRIMARY KEY,payload TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS paper_jobs(candidate_id TEXT PRIMARY KEY,done INTEGER NOT NULL DEFAULT 0);
        CREATE TABLE IF NOT EXISTS provider_cooldowns(host TEXT PRIMARY KEY,payload TEXT NOT NULL);
        """)


def stage(path, envelope, candidates):
    """One analysis transaction. Run ID collisions are errors, not last-writer-wins."""
    ids=[]
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        digest = identity(envelope)
        row = db.execute("SELECT sequence,input_hash FROM runs WHERE id=?", (envelope["run_id"],)).fetchone()
        if row and row[1] != digest:
            raise ValueError("run_identity_reused_with_changed_input")
        if row is None:
            db.execute("INSERT INTO runs(id,input_hash,started_at,completed_at) VALUES(?,?,?,?)",
                       (envelope["run_id"], digest, envelope["started_at"], envelope["completed_at"]))
        seq = db.execute("SELECT sequence FROM runs WHERE id=?", (envelope["run_id"],)).fetchone()[0]
        for source in envelope["sources"]:
            db.execute("INSERT OR IGNORE INTO raw_sources VALUES(?,?)", (source["source_id"], canonical(source)))
        for candidate in candidates:
            metadata={"run_id":envelope["run_id"],"started_at":envelope["started_at"],"completed_at":envelope["completed_at"],
                      "stages":{r["record_id"]:r.get("stage_execution_id") for r in envelope["records"]}}
            db.execute("INSERT OR IGNORE INTO analyses VALUES(?,?,?)",
                       (candidate["analysis_id"], canonical({"input":{k: envelope.get(k) for k in ("sources", "records", "strategy_version")},"metadata":metadata}), utcnow()))
            original=json.loads(db.execute("SELECT payload FROM analyses WHERE id=?",(candidate["analysis_id"],)).fetchone()[0])
            metadata=original["metadata"]
            originals={s["source_id"]:s for s in original["input"]["sources"]}
            candidate = dict(candidate, sequence=seq)
            candidate.update(run_started_at=envelope["started_at"],run_completed_at=envelope["completed_at"],
                             analysis_started_at=metadata["started_at"],analysis_completed_at=metadata["completed_at"],analysis_run_id=metadata["run_id"])
            for record in [*candidate["records"],*candidate["excluded"]]:
                record.update(run_id=metadata["run_id"],publication_run_id=envelope["run_id"],analysis_run_id=metadata["run_id"],
                              analysis_started_at=metadata["started_at"],analysis_completed_at=metadata["completed_at"],
                              stage_execution_id=metadata["stages"][record["record_id"]])
                record["sources"]=[dict(originals[s["source_id"]],validity=s["validity"]) for s in record["sources"]]
                if record["scope"] == "recommendations":
                    from .price_reference import build as price_reference
                    from .research_price_plan import link as link_plan
                    record["price_reference"] = price_reference(record, record["sources"], original["input"].get("strategy_version"), metadata["completed_at"])
                    proposed=record.get('research_price_plan')
                    if proposed:
                        # Additive first binding in existing JSON, in this transaction.
                        # Never alter the original analysis input/metadata or a bound plan.
                        plans=original.setdefault('research_price_plans',{})
                        key=proposed['version']+':'+record['record_id']
                        if key not in plans:
                            plan=dict(proposed,generated_at=utcnow(),analysis_completed_at=metadata['completed_at'],basis_at=metadata['completed_at'])
                            # Strictly later session closes only; freeze before hashing.
                            # Bound historical plans (including older contracts) are not upgraded.
                            plan['future_evaluation']=dict(plan['future_evaluation'],not_before_at=plan['generated_at'])
                            source=originals.get(plan.get('source_id'),{})
                            plan['collected_at']=source.get('collected_at')
                            plan['plan_id']=identity(plan)
                            plans[key]=plan
                            db.execute('UPDATE analyses SET payload=? WHERE id=?',(canonical(original),candidate['analysis_id']))
                        link_plan(record,plans[key])
            candidate["candidate_id"]=candidate_identity(candidate)
            db.execute("INSERT OR IGNORE INTO candidates(id,run_id,payload,stored_at) VALUES(?,?,?,?)",
                       (candidate["candidate_id"], envelope["run_id"], canonical(candidate), utcnow()))
            if candidate["scope"]=="recommendations":
                db.execute("INSERT OR IGNORE INTO paper_jobs(candidate_id) VALUES(?)",(candidate["candidate_id"],))
            ids.append(candidate["candidate_id"])
    return ids


def candidate(path, candidate_id):
    with closing(sqlite3.connect(f"file:{Path(path).resolve()}?mode=ro", uri=True)) as db, db:
        row = db.execute("SELECT payload FROM candidates WHERE id=?", (candidate_id,)).fetchone()
        if row is None:
            raise KeyError(candidate_id)
        return json.loads(row[0])


def pending(path):
    with closing(sqlite3.connect(f"file:{Path(path).resolve()}?mode=ro", uri=True)) as db, db:
        return [row[0] for row in db.execute("SELECT id FROM candidates WHERE receipt IS NULL ORDER BY rowid LIMIT 100")]


def acknowledge(path, candidate_id, receipt):
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("UPDATE candidates SET receipt=? WHERE id=? AND receipt IS NULL", (canonical(receipt), candidate_id))


def paper_input(path, payload):
    key=identity(payload)
    with closing(sqlite3.connect(path)) as db,db:
        db.execute("INSERT OR IGNORE INTO paper_inputs VALUES(?,?,?)",(key,canonical(payload),utcnow()))
    return key


def cached_feed(path,url):
    with closing(sqlite3.connect(Path(path).resolve().as_uri()+"?mode=ro",uri=True)) as db:
        row=db.execute("SELECT body,etag,modified,collected_at FROM feed_cache WHERE url=?",(url,)).fetchone()
        return dict(zip(("body","etag","modified","collected_at"),row)) if row else None


def provider_cooldown(path,host):
    with closing(sqlite3.connect(Path(path).resolve().as_uri()+"?mode=ro",uri=True)) as db:
        row=db.execute("SELECT payload FROM provider_cooldowns WHERE host=?",(host,)).fetchone()
        return json.loads(row[0]) if row else None


def save_provider_cooldown(path,evidence):
    with closing(sqlite3.connect(path)) as db,db:
        db.execute("INSERT OR REPLACE INTO provider_cooldowns VALUES(?,?)",(evidence['host'],canonical(evidence)))


def cache_feed(path,url,response,collected_at):
    with closing(sqlite3.connect(path)) as db,db:
        db.execute("INSERT OR REPLACE INTO feed_cache VALUES(?,?,?,?,?)",(url,response["body"],response.get("etag"),response.get("modified"),collected_at))


def save_calendar(path,packet):
    with closing(sqlite3.connect(path)) as db,db:
        db.execute("INSERT OR IGNORE INTO calendar_evidence VALUES(?,?)",(packet["evidence_hash"],canonical(packet)))


def verified_calendar(path,packet,policy,run_id,as_of):
    from .session_calendar import valid
    if not valid(packet,policy,run_id,as_of):return False
    with closing(sqlite3.connect(Path(path).resolve().as_uri()+"?mode=ro",uri=True)) as db:
        row=db.execute("SELECT payload FROM calendar_evidence WHERE id=?",(packet["evidence_hash"],)).fetchone()
        return bool(row and row[0]==canonical(packet))
