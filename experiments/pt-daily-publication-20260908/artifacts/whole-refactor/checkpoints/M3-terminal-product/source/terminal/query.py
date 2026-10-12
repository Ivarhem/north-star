"""Read-model API. SELECT only, no schema init, analysis imports, or IO writes."""
import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from .domain import SCOPES, instant, utcnow


@contextmanager
def connection(path):
    db = sqlite3.connect(Path(path).resolve().as_uri() + "?mode=ro", uri=True, timeout=1)
    db.execute("PRAGMA query_only=ON")
    db.execute("BEGIN")
    try:
        yield db
    finally:
        db.rollback()
        db.close()


def _scope(db, scope, now):
    active = dict(db.execute("SELECT key,value FROM metadata"))
    row = db.execute("SELECT g.id,g.payload FROM pointers p JOIN generations g ON g.id=p.generation_id WHERE p.scope=?", (scope,)).fetchone()
    latest = db.execute("SELECT payload FROM attempts WHERE scope=?", (scope,)).fetchone()
    attempt = json.loads(latest[0]) if latest else None
    if not row:
        return {"scope": scope, "state": "unavailable", "current": None, "last_attempt": attempt,
                "records": [], "expired_count": 0, "as_of": now}
    current = json.loads(row[1])
    items = [json.loads(r[0]) for r in db.execute("SELECT payload FROM records WHERE generation_id=? ORDER BY id", (row[0],))]
    expired = current["policy_version"] != active["policy_version"] or current["policy_hash"] != active["policy_hash"]
    rows = []
    for item in items:
        valid = not expired and item.get("valid_until") and instant(item["valid_until"]) > instant(now)
        rows.append(dict(item, current_validity="current" if valid else "expired"))
    # Preserve historical display, but make current vs last-good unambiguous.
    state = current["outcome"]
    if expired or (current.get("valid_until") and instant(current["valid_until"]) <= instant(now)):
        state = "expired"
    if attempt and attempt["candidate_id"] != row[0]:
        state = "last_good" if state != "expired" else state
    return {"scope": scope, "state": state, "current": current, "last_attempt": attempt,
            "records": rows, "expired_count": sum(r["current_validity"] != "current" for r in rows), "as_of": now}


def overview(path, as_of=None):
    now = as_of or utcnow()
    try:
        with connection(path) as db:
            return {"as_of": now, "scopes": {s: _scope(db, s, now) for s in SCOPES}}
    except sqlite3.OperationalError:
        return {"as_of": now, "state": "unavailable", "reason": "read_model_unavailable", "scopes": {}}


def scope(path, name, as_of=None):
    if name not in SCOPES:
        raise KeyError(name)
    return overview(path, as_of).get("scopes", {}).get(name, {"scope": name, "state": "unavailable", "records": []})


def evidence(path, record_id, as_of=None):
    for group in overview(path, as_of)["scopes"].values():
        for record in group["records"]:
            if record["record_id"] == record_id:
                return dict(record, publication_state=group["state"], publication=group["current"])
    raise KeyError(record_id)


def documents(path, table):
    if table not in ("performance", "operations"):
        raise ValueError("not_a_query")
    try:
        with connection(path) as db:
            return [json.loads(r[0]) for r in db.execute(f"SELECT payload FROM {table} ORDER BY id")]
    except sqlite3.OperationalError:
        return []
