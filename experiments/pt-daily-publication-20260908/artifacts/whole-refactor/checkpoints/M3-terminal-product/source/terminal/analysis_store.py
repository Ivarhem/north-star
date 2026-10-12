from contextlib import closing
"""Explicitly initialized analysis database and durable publication outbox."""
import json
import sqlite3
from pathlib import Path
from .domain import canonical, identity, utcnow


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
        """)


def stage(path, envelope, candidates):
    """One analysis transaction. Run ID collisions are errors, not last-writer-wins."""
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        digest = identity(envelope)
        row = db.execute("SELECT sequence,input_hash FROM runs WHERE id=?", (envelope["run_id"],)).fetchone()
        if row and row[1] != digest:
            raise ValueError("run_identity_reused_with_changed_input")
        db.execute("INSERT OR IGNORE INTO runs(id,input_hash,started_at,completed_at) VALUES(?,?,?,?)",
                   (envelope["run_id"], digest, envelope["started_at"], envelope["completed_at"]))
        seq = db.execute("SELECT sequence FROM runs WHERE id=?", (envelope["run_id"],)).fetchone()[0]
        for source in envelope["sources"]:
            db.execute("INSERT OR IGNORE INTO raw_sources VALUES(?,?)", (source["source_id"], canonical(source)))
        for candidate in candidates:
            db.execute("INSERT OR IGNORE INTO analyses VALUES(?,?,?)",
                       (candidate["analysis_id"], canonical({k: envelope.get(k) for k in ("sources", "records", "strategy_version")}), utcnow()))
            candidate = dict(candidate, sequence=seq)
            db.execute("INSERT OR IGNORE INTO candidates(id,run_id,payload,stored_at) VALUES(?,?,?,?)",
                       (candidate["candidate_id"], envelope["run_id"], canonical(candidate), utcnow()))
    return [c["candidate_id"] for c in candidates]


def candidate(path, candidate_id):
    with closing(sqlite3.connect(f"file:{Path(path).resolve()}?mode=ro", uri=True)) as db, db:
        row = db.execute("SELECT payload FROM candidates WHERE id=?", (candidate_id,)).fetchone()
        if row is None:
            raise KeyError(candidate_id)
        return json.loads(row[0])


def pending(path):
    with closing(sqlite3.connect(f"file:{Path(path).resolve()}?mode=ro", uri=True)) as db, db:
        return [row[0] for row in db.execute("SELECT id FROM candidates WHERE receipt IS NULL ORDER BY rowid")]


def acknowledge(path, candidate_id, receipt):
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("UPDATE candidates SET receipt=? WHERE id=?", (canonical(receipt), candidate_id))
