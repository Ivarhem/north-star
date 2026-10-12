"""Independent deterministic research eligibility. Input pass booleans are ignored.

These are data/risk checks, not a committee, investment advice or order authority.
"""
import math
from .domain import identity, instant
from .policy import source_validity
from .producer import produce
from zoneinfo import ZoneInfo
from .price_observations import observation_time

VERSION = "research-qualification-v1"


def evaluate(envelope, policy, as_of, *, time_policy=None):
    sources={s["source_id"]:s for s in envelope["sources"]}
    digest=identity({"sources":envelope["sources"],"records":envelope["records"]})
    rules=policy.get("qualification",{})
    if not isinstance(rules,dict):rules={}
    output={}
    for record in envelope["records"]:
        if record["scope"] not in ("recommendations","gainers"):
            continue
        checks={}
        def check(name, reasons, **observed):
            checks[name]={"state":"blocked" if reasons else "pass","reasons":reasons,"observed":observed}
        policy_ok=(rules.get("version") and rules.get("source_ref") and all(type(rules.get(k)) in (int,float) and math.isfinite(rules[k]) and rules[k]>0
                   for k in ("minimum_observations","max_absolute_change_pct","max_step_volatility_pct","minimum_mean_volume")))
        check("policy",[] if policy_ok else ["qualification_policy_missing"])
        prices=[sources[s] for s in record["source_ids"] if sources[s].get("kind") in ("daily_bar","intraday_price")]
        reasons=[];metrics=[]
        if not prices:reasons.append("price_evidence_missing")
        for source in prices:
            if source.get('provider')=='kis_daily':
                from .kis_prices import verify_source
                if not verify_source(source,time_policy or policy):reasons.append('kis_normalization_mismatch')
            if source.get("integrity_error") or source.get("raw_hash")!=identity(source["raw"]):reasons.append("source_hash_mismatch")
            if source.get("market")!=record.get("market") or source.get("symbol")!=record.get("symbol") or not source.get("symbol"):
                reasons.append("price_ownership_conflict")
            if not source.get("source_ref") or not source.get("collected_at"):reasons.append("source_provenance_missing")
            validity=source_validity(source,time_policy or policy,as_of)
            if validity["state"]!="fresh":reasons.append(validity["reason"])
            obs=source.get("raw",{}).get("observations",[]) if isinstance(source.get("raw"),dict) else []
            quality=[]
            if not policy_ok or len(obs)<(max(6,int(rules["minimum_observations"])) if policy_ok else 6) or len(obs)>64:
                quality.append("price_history_insufficient")
            try:
                times=[observation_time(source,o) for o in obs]
                if source.get("precision")=="timestamp" and (not times or instant(source.get("provider_at"))!=times[-1]):
                    quality.append("provider_observation_time_conflict")
                if any(t>instant(envelope["completed_at"]) for t in times) or any(a>=b for a,b in zip(times,times[1:])):
                    quality.append("technical_observation_order")
                if source["kind"]=="daily_bar":
                    sessions={s["trading_day"]:s for s in (time_policy or policy).get("calendars",{}).get(source.get("exchange"),{}).get("sessions",[])}
                    days=[o.get("trading_day") for o in obs]
                    if len(set(days))!=len(days) or not days or days[-1]!=source.get("trading_day"):
                        quality.append("bar_day_sequence_invalid")
                    if any(o.get("trading_day") not in sessions or instant(sessions[o["trading_day"]]["close"])>instant(as_of) for o in obs):
                        quality.append("bar_session_unverified")
                    if any(t.astimezone(ZoneInfo(source["timezone"])).date().isoformat()!=day for t,day in zip(times,days)):
                        quality.append("bar_timestamp_day_conflict")
                prices_v=[o.get("close") for o in obs];volumes=[o.get("volume") for o in obs]
                if any(type(v) not in (int,float) or not math.isfinite(v) or v<=0 for v in prices_v):quality.append("price_quality_invalid")
                if any(type(v) not in (int,float) or not math.isfinite(v) or v<0 for v in volumes):quality.append("volume_unknown")
                if not quality:
                    steps=[100*(b/a-1) for a,b in zip(prices_v,prices_v[1:])]
                    mean=sum(v/5 for v in prices_v[-5:]);change=steps[-1];mean_volume=sum(v/len(volumes) for v in volumes)
                    volatility=max(abs(v) for v in steps)
                    if not all(math.isfinite(v) for v in (mean,change,mean_volume,volatility)):
                        raise ValueError("price_arithmetic_invalid")
                    recommend=prices_v[-1]>mean and 0<change<10
                    metrics.append({"source_id":source["source_id"],"change_pct":change,"mean5":mean,"mean_volume":mean_volume,
                                    "maximum_step_pct":volatility,"recommend":recommend,"gainer":change>=5})
                    if abs(change)>rules["max_absolute_change_pct"] or volatility>rules["max_step_volatility_pct"]:
                        quality.append("price_risk_limit")
                    if mean_volume<rules["minimum_mean_volume"]:quality.append("liquidity_below_policy")
            except (ValueError,KeyError,TypeError,IndexError,OverflowError,AttributeError):quality.append("price_observations_invalid")
            reasons+=quality
        check("source_quality_and_risk",sorted(set(reasons)),metrics=metrics)
        # Source-linked contrary evidence is required; it never grants eligibility by itself.
        check("counterevidence",[] if record.get("counterevidence") and all(c.get("source_ids") for c in record["counterevidence"]) else ["counterevidence_missing"])
        expected_id=None
        if len(prices)==1:
            expected_id=("recommendation-" if record["scope"]=="recommendations" else "gainer-")+identity({"ref":prices[0]["source_ref"],"raw":prices[0]["raw"]})
            reproduced=produce({"schema":"pt.source_bundle.v1","run_id":envelope["run_id"],"started_at":envelope["started_at"],"completed_at":envelope["completed_at"],"sources":prices})
            expected=next((r for r in reproduced["records"] if r["record_id"]==expected_id),None)
            protected=("facts","counterevidence","hypotheses","technical","decision","trade_eligible")
            check("producer_content",[] if expected and all(record.get(k)==expected.get(k) for k in protected) else ["producer_content_mismatch"])
        check("producer_identity",[] if record["record_id"]==expected_id and record.get("stage_execution_id")==envelope["run_id"]+(":technical" if record["scope"]=="recommendations" else ":gainers") else ["producer_identity_unverified"])
        reasons=sorted({r for c in checks.values() for r in c["reasons"]})
        if not reasons and not all(m["recommend" if record["scope"]=="recommendations" else "gainer"] for m in metrics):
            reasons.append("recommendation_not_eligible" if record["scope"]=="recommendations" else "gainer_threshold_not_met")
        output[record["record_id"]]={"version":VERSION,"run_id":envelope["run_id"],"stage_execution_id":envelope["run_id"]+":qualification",
            "input_hash":digest,"policy_hash":identity(policy),"policy_version":policy["version"],"as_of":as_of,
            "calendar_evidence_hash":(envelope.get("calendar_evidence") or {}).get("evidence_hash"),
            "state":"eligible" if not reasons else "hold" if reasons==["recommendation_not_eligible"] else "blocked",
            "reasons":reasons,"checks":checks,
            "limitations":["공개 자료의 원본 무결성과 규칙을 검사했어. 공급자 정확성·수익을 보증하지 않아.","가격 추세와 거래량은 기업 가치의 증명이 아니야. 주문 권한을 부여하지 않아."]}
    return output
