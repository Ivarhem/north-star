"""Application commands compose analysis and publication, never imported by HTTP."""
import json
from pathlib import Path
from . import analysis_store, publication, paper_store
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
    from .universe_store import initialize as initialize_universe
    initialize_universe(analysis_db)
    paper_store.initialize(analysis_db)
    from .selection_observations import initialize as initialize_selection
    initialize_selection(analysis_db)
    from .paper_order_store import initialize as initialize_simulations
    initialize_simulations(analysis_db)
    from .paper_run_store import initialize as initialize_plans
    initialize_plans(analysis_db)
    selected=policy or load_policy()
    publication.initialize(read_db, selected["version"],identity(selected))


def cycle(analysis_db, read_db, raw, *, policy=None, as_of=None, isolated=False, fault=None, checkpoint=None, publication_clock=None):
    if Path(analysis_db).resolve() == Path(read_db).resolve():
        raise ValueError("analysis_and_query_database_must_differ")
    now = as_of or utcnow()
    selected=policy or load_policy()
    # Finish durable prior publication intents before the new run changes pointers.
    recover(analysis_db,read_db,isolated=isolated,as_of=now,publication_clock=publication_clock)
    envelope = normalize(raw)
    verified=analysis_store.verified_calendar(analysis_db,envelope.get('calendar_evidence'),selected,envelope['run_id'],now) if selected.get('calendar_rules') else False
    from .universe_store import verified_context
    from .session_calendar import evaluation_policy
    universe=verified_context(analysis_db,envelope,selected,evaluation_policy(selected,envelope.get('calendar_evidence'),envelope['run_id'],now,verified)) if envelope.get('universe_evidence') else None
    candidates = analyze(envelope, selected, now,calendar_verified=verified,universe_context=universe)
    ids = analysis_store.stage(analysis_db, envelope, candidates)
    receipts = []
    for cid in ids:
        # Always reread persisted producer output; no injecting current identities.
        saved = analysis_store.candidate(analysis_db, cid)
        receipt = publication.publish(read_db, saved, as_of=now, before_pointer=fault, allow_synthetic=isolated,clock=publication_clock)
        if saved['scope']=='recommendations' and checkpoint:checkpoint('after_recommendation_commit')
        analysis_store.acknowledge(analysis_db, cid, receipt)
        receipts.append(receipt)
    outcomes=[r["outcome"] for r in receipts]
    state=("completed" if all(x in ("published","zero") for x in outcomes) else "partial"
           if any(x in ("published","partial","zero") for x in outcomes) else "failed"
           if "failed" in outcomes else "blocked")
    from .session_calendar import evaluation_policy
    from .auto_performance import advance
    time_policy=evaluation_policy(selected,envelope.get('calendar_evidence'),envelope['run_id'],now,verified)
    from .universe_screen import apply_context
    time_policy=apply_context(time_policy,universe)
    paper=advance(analysis_db,read_db,envelope,time_policy,receipts[0],checkpoint=checkpoint)
    if selected.get('recommendation_selection'):
        from .selection_observations import advance as advance_selection
        advance_selection(analysis_db,read_db,receipts[0])
    if state=='completed' and paper['state'] in ('partial','unavailable'):state='partial'
    return {"run_id": envelope["run_id"], "state":state,"receipts":receipts,"paper_performance":paper}


def recover(analysis_db, read_db, *, isolated=False, as_of=None, publication_clock=None):
    receipts = []
    for cid in analysis_store.pending(analysis_db):
        receipt = publication.publish(read_db, analysis_store.candidate(analysis_db, cid), allow_synthetic=isolated, as_of=as_of,clock=publication_clock)
        analysis_store.acknowledge(analysis_db, cid, receipt)
        receipts.append(receipt)
    return receipts


def observe(analysis_db, read_db, raw, *, isolated=False):
    from .performance import evaluate
    from .query import generation_at
    from .domain import instant
    if raw.get("schema")!="pt.paper_observation.v1":raise ValueError("paper_observation_contract")
    if not (raw.get("synthetic") is True and isolated):raise ValueError("manual_verified_flags_not_accepted_use_cycle")
    if raw.get("synthetic") and not isolated:raise ValueError("synthetic_observation_requires_isolation")
    key=analysis_store.paper_input(analysis_db,raw)
    decisions=[]
    for decision in raw["decisions"]:
        generation=generation_at(read_db,"recommendations",decision["decided_at"])
        record=next((r for r in (generation or {}).get("records",[]) if r["record_id"]==decision["record_id"]),None)
        valid=bool(generation and generation["candidate_id"]==decision.get("publication_id") and record
                   and record["qualification"]=="eligible" and record.get("symbol")==decision.get("symbol")
                   and record.get("market")==decision.get("market") and instant(record["valid_until"])>instant(decision["decided_at"]))
        decisions.append(dict(decision,qualification="eligible" if valid else "unknown"))
    result=evaluate(decisions,raw["observations"])
    result.update(input_id=key,synthetic=raw.get("synthetic") is True)
    publication.publish_document(read_db,"performance",result["id"],result)
    return result


def simulate_paper(analysis_db,read_db,request,*,isolated=False,checkpoint=None):
    if Path(analysis_db).resolve()==Path(read_db).resolve():raise ValueError('analysis_and_query_database_must_differ')
    from .paper_simulation import run
    return run(analysis_db,read_db,request,isolated=isolated,checkpoint=checkpoint)


def repeat_paper(analysis_db,read_db,request,*,isolated=False,checkpoint=None):
    if Path(analysis_db).resolve()==Path(read_db).resolve():raise ValueError('analysis_and_query_database_must_differ')
    from .paper_runner import run
    return run(analysis_db,read_db,request,isolated=isolated,checkpoint=checkpoint)
