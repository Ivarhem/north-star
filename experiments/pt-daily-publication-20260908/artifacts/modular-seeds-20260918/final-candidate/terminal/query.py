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


def _attempt_completion(db, attempt, now):
    """Collection-envelope completion is not execution completion.

    Join only the already published, cleaned-up execution receipt for this exact
    pipeline run. No collection/analysis work, writes or guessed identity.
    """
    unknown={"state":"unknown","completed_at":None}
    if not attempt or not attempt.get('run_id'):return unknown
    row=db.execute("SELECT payload FROM operations WHERE id='last_attempt'").fetchone()
    if not row:return unknown
    try:
        operation=json.loads(row[0])
        if not isinstance(operation,dict):return unknown
        if not (operation.get('schema')=='pt.terminal.jobs.v1' and operation.get('pipeline_run_id')==attempt['run_id']
                and operation.get('execution_id') and operation.get('execution_started') is True
                and operation.get('cleanup_verified') is True and operation.get('lock_released') is True
                and operation.get('state') in ('completed','partial','failed','blocked','unknown','timeout','interrupted')):return unknown
        completed=instant(operation['completed_at'])
        if not instant(attempt['attempted_at'])<=completed<=instant(now):return unknown
        return {'state':'confirmed','completed_at':operation['completed_at'],'basis':'matched_execution_cleanup'}
    except (ValueError,TypeError,KeyError):return unknown


def _scope(db, scope, now):
    active = dict(db.execute("SELECT key,value FROM metadata"))
    row = db.execute("SELECT g.id,g.payload FROM pointers p JOIN generations g ON g.id=p.generation_id WHERE p.scope=?", (scope,)).fetchone()
    latest = db.execute("SELECT payload FROM attempts WHERE scope=?", (scope,)).fetchone()
    attempt = json.loads(latest[0]) if latest else None
    completion = _attempt_completion(db,attempt,now)
    if not row:
        return {"scope": scope, "state": "unavailable", "current": None, "last_attempt": attempt,
                "records": [], "expired_count": 0, "as_of": now,"attempt_completion":completion}
    current = json.loads(row[1])
    confirmation=db.execute('SELECT payload FROM receipts WHERE candidate_id=?',(row[0],)).fetchone()
    receipt=json.loads(confirmation[0]) if confirmation else {}
    current=dict(current,publication_prepared_at=current.get('published_at'),
                 published_at=receipt.get('committed_at'),
                 legacy_reference_at=current.get('published_at') if not receipt.get('commit_clock_version') else None,
                 publication_time_basis=receipt.get('commit_observation','legacy_time_unverified'))
    items = [json.loads(r[0]) for r in db.execute("SELECT payload FROM records WHERE generation_id=? ORDER BY id", (row[0],))]
    if current.get('daily_selection'):items.sort(key=lambda r:r.get('selection',{}).get('rank',1000000))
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
            "records": rows, "expired_count": sum(r["current_validity"] != "current" for r in rows), "as_of": now,"attempt_completion":completion}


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
    def ownership(record):
        if record['scope']=='issues':return {(t['market'],t['symbol']) for t in record.get('entities',[])}
        return {(record['market'],record['symbol'])} if record.get('market') and record.get('symbol') else set()
    groups=overview(path, as_of)["scopes"]
    for group in groups.values():
        for record in group["records"]:
            if record["record_id"] == record_id:
                source_ids={s["source_id"] for s in record["sources"]}
                related=[]
                for other_group in groups.values():
                    for other in other_group["records"]:
                        shared_source=bool(source_ids & {s["source_id"] for s in other["sources"]})
                        shared_symbol=bool(ownership(record)&ownership(other))
                        cross_company=(record['scope']=='issues')!=(other['scope']=='issues')
                        if other["record_id"]!=record_id and (shared_symbol if cross_company else shared_source or shared_symbol):
                            related.append({"record_id":other["record_id"],"title":other["title"],"scope":other["scope"],"current_validity":other["current_validity"],"basis":"company_name_match" if cross_company else "shared_source" if shared_source else "same_market_symbol"})
                return dict(record, publication_state=group["state"], publication=group["current"],related=related)
    raise KeyError(record_id)


def documents(path, table):
    if table not in ("performance", "operations", "history"):
        raise ValueError("not_a_query")
    try:
        with connection(path) as db:
            return [json.loads(r[0]) for r in db.execute(f"SELECT payload FROM {table} ORDER BY id LIMIT 100")]
    except sqlite3.OperationalError:
        return []


def receipt(path,candidate_id):
    with connection(path) as db:
        row=db.execute('SELECT payload FROM receipts WHERE candidate_id=?',(candidate_id,)).fetchone()
        return json.loads(row[0]) if row else None


def generation_at(path, scope_name, at):
    """Immutable publication timeline for paper decision validation, no recomputation."""
    with connection(path) as db:
        rows=[json.loads(row[0]) for row in db.execute("SELECT payload FROM generations WHERE scope=?",(scope_name,))]
        past=[row for row in rows if instant(row["published_at"])<=instant(at)]
        if not past:return None
        selected=max(past,key=lambda row:(instant(row["published_at"]),row["sequence"]))
        records=[json.loads(row[0]) for row in db.execute("SELECT payload FROM records WHERE generation_id=?",(selected["candidate_id"],))]
        return dict(selected,records=records)
