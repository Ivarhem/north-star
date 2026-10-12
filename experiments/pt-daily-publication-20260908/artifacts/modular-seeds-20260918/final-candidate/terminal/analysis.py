"""Pure evidence projection; no HTTP, database, subprocess, or acquisition."""
from datetime import timedelta
from .domain import SCHEMA, SCOPES, identity, instant,analysis_content,candidate_identity
from .policy import source_validity, validate
from .qualification import evaluate
from .price_reference import build as price_reference
from .research_price_plan import build as research_plan, link as link_plan
from .session_calendar import evaluation_policy
from .news_entities import extract as extract_mentions,entities


def analyze(envelope, policy, as_of, *, calendar_verified=False,universe_context=None):
    validate(policy)
    time_policy=evaluation_policy(policy,envelope.get("calendar_evidence"),envelope["run_id"],as_of,calendar_verified)
    from .universe_screen import apply_context
    time_policy=apply_context(time_policy,universe_context)
    assessments=evaluate(envelope,policy,as_of,time_policy=time_policy)
    if instant(as_of) < instant(envelope["completed_at"]):
        raise ValueError("analysis_in_future")
    sources = {s["source_id"]: s for s in envelope["sources"]}
    validity = {key: source_validity(s, time_policy, as_of) for key, s in sources.items()}
    news_rules=universe_context['news_entities'] if universe_context else policy.get('news_entities')
    mentions={s['source_id']:extract_mentions(s,news_rules) for s in sources.values() if s.get('kind')=='article'}
    for sid,expected in mentions.items():
        actual=sources[sid].get('entity_mentions')
        if expected.get('integrity_error') or sources[sid].get('entity_integrity_error') or (actual is not None and actual!=expected) or (news_rules and actual is None):
            validity[sid]=dict(validity[sid],state='invalid',reason='news_mentions_mismatch',valid_until=None)
    content = analysis_content(envelope)
    analysis_id = identity({"content": content, "policy": policy})
    groups = {scope: {"records": [], "excluded": []} for scope in SCOPES}
    for raw in envelope["records"]:
        linked = raw["source_ids"]
        articles = [s for s in linked if sources[s].get("kind") == "article"]
        prices = [s for s in linked if sources[s].get("kind") in ("daily_bar", "intraday_price")]
        scope = raw["scope"]
        required = articles if scope == "issues" else prices + articles
        assessment=assessments.get(raw["record_id"])
        reasons = list(assessment["reasons"]) if assessment else []
        if policy.get('recommendation_selection') and scope in ('recommendations','gainers') and raw.get('market') not in policy['recommendation_selection']['markets']:
            reasons.append('market_paused')
        primary=mentions.get(articles[0]) if articles else None
        linked_entities=entities(primary) if scope=='issues' else []
        if scope=='issues' and (raw.get('entities',[])!=linked_entities or (raw.get('entity_mentions') is not None and raw['entity_mentions']!=primary)):
            reasons.append('news_record_mapping_mismatch')
        if not required:
            reasons.append("article_evidence_missing" if scope == "issues" else "price_evidence_missing")
        reasons += [validity[s]["reason"] for s in required if validity[s]["state"] != "fresh"]
        price_ok = bool(prices) and all(validity[s]["state"] == "fresh" for s in prices)
        verified, unverified = [], []
        for claim in raw.get("facts", []):
            (verified if all(validity[s]["state"] == "fresh" for s in claim["source_ids"]) else unverified).append(claim)
        def safe_claims(group):
            return [c for c in raw.get(group, []) if all(validity[s]["state"] == "fresh" for s in c["source_ids"])]
        item = {"schema": SCHEMA, "record_id": raw["record_id"], "scope": scope,
                "title": raw.get("title", "자료 제목 없음"), "symbol": raw.get("symbol") if scope!='issues' else None,
                "market": raw.get("market") if scope!='issues' else None,"entities":linked_entities,"entity_mentions":primary if scope=='issues' else None, "run_id": envelope["run_id"],
                "stage_execution_id": raw.get("stage_execution_id"), "analysis_id": analysis_id,
                "analysis_started_at": envelope["started_at"], "analysis_completed_at": envelope["completed_at"],
                "facts": verified, "unverified": unverified,
                "hypotheses": safe_claims("hypotheses"), "counterevidence": safe_claims("counterevidence"),
                "events": [dict(c, relationship=c.get("relationship","hypothesis")) for c in safe_claims("events")],
                "extraction_limitation":raw.get("extraction_limitation"),"connection_state":raw.get("connection_state"),
                "sources": [dict(sources[s], validity=validity[s]) for s in linked],
                "price_state": "verified" if price_ok else "confirmation_needed",
                "qualification": "eligible" if not reasons and scope == "recommendations" else "explanation_only",
                "valid_until": min((validity[s]["valid_until"] for s in required if validity[s]["valid_until"]), default=None),
                "policy_version": policy["version"], "decision": raw.get("decision"),
                "assessment": assessment,
                "reasons": sorted(set(reasons))}
        if universe_context and scope in ("recommendations","gainers"):
            from .universe_screen import metrics
            item["discovery_metrics"]=metrics(sources[prices[0]]) if prices else None
        if scope == "recommendations":
            item["price_reference"] = price_reference(item, item["sources"], envelope.get("strategy_version"), envelope["completed_at"])
            link_plan(item, research_plan(item, time_policy, as_of))
        if not item["stage_execution_id"]:
            item["reasons"].append("stage_identity_missing")
        groups[scope]["excluded" if item["reasons"] else "records"].append(item)
    candidates = []
    from .recommendation_selection import rank, rules as selection_rules
    selection_config=selection_rules(policy)
    ranked,selection_excluded=rank(groups['recommendations']['records'],policy)
    groups['recommendations']['records']=ranked
    groups['recommendations']['excluded']+=selection_excluded
    for scope, group in groups.items():
        input_state = envelope.get("scopes", {}).get(scope, "unknown")
        records, excluded = group["records"], group["excluded"]
        state = "published" if records else "zero" if input_state == "complete" and not excluded else "excluded" if excluded else "unavailable"
        if (scope=="recommendations" and input_state=="complete" and not records and excluded
                and all(r["reasons"]==["recommendation_not_eligible"] for r in excluded)):
            # Valid hold/reject decisions with all data and gates checked are a
            # completed zero recommendation result, not a failed empty array.
            state="zero"
        if scope in ("recommendations","gainers") and state == "zero" and not excluded:
            # An empty caller array is not proof that a price universe was evaluated.
            # Gainers may be zero after valid price records were independently evaluated.
            evaluated=[a for a in assessments.values() if a["state"] in ("eligible","hold")]
            if scope=="recommendations" or not evaluated:state="unavailable"
        if input_state not in ("complete", "partial"):
            excluded += records
            records = []
            state = "failed" if input_state == "failed" else "unavailable"
        elif records and (excluded or input_state == "partial"):
            state = "partial"
        candidate = {"schema": SCHEMA, "analysis_id": analysis_id, "run_id": envelope["run_id"],
                     "scope": scope, "analysis_started_at": envelope["started_at"],
                     "analysis_completed_at": envelope["completed_at"], "evaluated_at": as_of,
                     "input_hash": identity(content), "policy_version": policy["version"],
                     "calendar_evidence":envelope.get("calendar_evidence"),"paper_policy":policy.get("paper_policy"),
                     "price_contracts":policy.get("price_contracts",{}),
                     "strategy_version":envelope.get("strategy_version"),
                     "policy_hash": identity(policy), "input_state": input_state, "state": state,
                     "input_reasons":envelope.get("collection_errors",[]),
                     "records": records, "excluded": excluded,
                     "valid_until": min((r["valid_until"] for r in records), default=None if state != "zero" else
                                        min([r["valid_until"] for r in excluded if r.get("valid_until")]+[(instant(envelope["completed_at"]) + timedelta(seconds=policy["article_max_age_seconds"])).isoformat()])),
                     "synthetic": envelope.get("synthetic") is True}
        # Re-evaluation time alone never creates a new candidate/history.
        if selection_config and scope=='recommendations':candidate['recommendation_selection']=selection_config
        if universe_context:
            from .universe_screen import coverage_projection
            candidate['universe_coverage']=coverage_projection(universe_context['coverage'],scope,records,excluded,envelope['run_id'])
        candidate["candidate_id"] = candidate_identity(candidate)
        candidates.append(candidate)
    return candidates
