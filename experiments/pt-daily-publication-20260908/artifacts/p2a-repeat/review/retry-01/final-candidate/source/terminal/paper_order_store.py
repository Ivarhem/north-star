"""P1 isolated simulation state/events/outbox; not the existing paper observation store."""
import json,sqlite3
from contextlib import contextmanager,closing
from pathlib import Path
from .domain import canonical,identity


def initialize(path):
    with closing(sqlite3.connect(path)) as db,db:
        db.executescript('''
        CREATE TABLE IF NOT EXISTS paper_simulations(id TEXT PRIMARY KEY, declaration_hash TEXT NOT NULL, payload TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS paper_simulation_events(evaluation_id TEXT NOT NULL,command_id TEXT NOT NULL,request_hash TEXT NOT NULL,payload TEXT NOT NULL,PRIMARY KEY(evaluation_id,command_id));
        CREATE TABLE IF NOT EXISTS paper_simulation_outbox(evaluation_id TEXT NOT NULL,revision INTEGER NOT NULL,payload TEXT NOT NULL,PRIMARY KEY(evaluation_id,revision));
        ''')


@contextmanager
def transaction(path):
    with closing(sqlite3.connect(Path(path).resolve().as_uri()+'?mode=rw',uri=True,timeout=5)) as db,db:
        db.execute('BEGIN IMMEDIATE');yield db


def state(db,key):
    row=db.execute('SELECT payload FROM paper_simulations WHERE id=?',(key,)).fetchone()
    return json.loads(row[0]) if row else None


def repeated(db,key,command):
    row=db.execute('SELECT request_hash,payload FROM paper_simulation_events WHERE evaluation_id=? AND command_id=?',(key,command['command_id'])).fetchone()
    if row and row[0]!=identity(command):raise ValueError('command_identity_conflict')
    return json.loads(row[1]) if row else None


def commit(db,s,command,document):
    key=s['declaration']['evaluation_id']
    db.execute('INSERT OR REPLACE INTO paper_simulations VALUES(?,?,?)',(key,identity(s['declaration']),canonical(s)))
    db.execute('INSERT INTO paper_simulation_events VALUES(?,?,?,?)',(key,command['command_id'],identity(command),canonical(s['last_attempt'])))
    db.execute('INSERT INTO paper_simulation_outbox VALUES(?,?,?)',(key,s['revision'],canonical(document)))


def latest(db,key):
    row=db.execute('SELECT payload FROM paper_simulation_outbox WHERE evaluation_id=? ORDER BY revision DESC LIMIT 1',(key,)).fetchone()
    return json.loads(row[0]) if row else None
