"""Application commands compose analysis and publication, never imported by HTTP."""
import json
from pathlib import Path
from . import analysis_store, publication
from .analysis import analyze
from .ingestion import normalize
from .domain import utcnow,identity

DEFAULT_POLICY = Path(__file__).resolve().parents[1] / "configs/terminal-policy.json"


def load_policy(path=None):
    return json.loads(Path(path or DEFAULT_POLICY).read_text())


def initialize(analysis_db, read_db, policy=None):
    if Path(analysis_db).resolve() == Path(read_db).resolve():
        raise ValueError("analysis_and_query_database_must_differ")
    analysis_store.initialize(analysis_db)
    selected=policy or load_policy()
    publication.initialize(read_db, selected["version"],identity(selected))


def cycle(analysis_db, read_db, raw, *, policy=None, as_of=None, isolated=False, fault=None):
    if Path(analysis_db).resolve() == Path(read_db).resolve():
        raise ValueError("analysis_and_query_database_must_differ")
    now = as_of or utcnow()
    envelope = normalize(raw)
    candidates = analyze(envelope, policy or load_policy(), now)
    ids = analysis_store.stage(analysis_db, envelope, candidates)
    receipts = []
    for cid in ids:
        # Always reread persisted producer output; no injecting current identities.
        saved = analysis_store.candidate(analysis_db, cid)
        receipt = publication.publish(read_db, saved, as_of=now, before_pointer=fault, allow_synthetic=isolated)
        analysis_store.acknowledge(analysis_db, cid, receipt)
        receipts.append(receipt)
    return {"run_id": envelope["run_id"], "state": "completed" if all(r["outcome"] in ("published", "zero") for r in receipts) else "partial", "receipts": receipts}


def recover(analysis_db, read_db, *, isolated=False, as_of=None):
    receipts = []
    for cid in analysis_store.pending(analysis_db):
        receipt = publication.publish(read_db, analysis_store.candidate(analysis_db, cid), allow_synthetic=isolated, as_of=as_of)
        analysis_store.acknowledge(analysis_db, cid, receipt)
        receipts.append(receipt)
    return receipts
