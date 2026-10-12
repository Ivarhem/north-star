"""Deterministic source-to-evidence producer. No model, network, or order calls.

Signals are transparent research hypotheses, not trained predictions. Eligibility
still requires independent gate receipts tied to the produced input hash.
"""
import math
from .domain import SCHEMA, identity, instant
from .events import issue_records
from .news_entities import attach
from .price_observations import observation_time


def technical(values):
    if len(values) < 6 or any(type(v) not in (int, float) or not math.isfinite(v) or v <= 0 for v in values):
        return {"state": "unknown", "reason": "six_positive_observations_required"}
    mean = sum(v/5 for v in values[-5:])
    change = (values[-1] / values[-2] - 1) * 100
    trend = (values[-1] / mean - 1) * 100
    if not all(math.isfinite(v) for v in (mean,change,trend)):
        return {"state":"unknown","reason":"price_arithmetic_invalid"}
    return {"state": "observed", "last": values[-1], "change_pct": change, "mean5": mean,
            "above_mean": values[-1] > mean, "trend_pct": trend,
            "score": int(values[-1] > mean) + int(change > 0) + int(0 < change < 10)}


def produce(bundle):
    """File adapter bundle contains actual source times and content, not account data."""
    if bundle.get("schema") != "pt.source_bundle.v1":
        raise ValueError("source_bundle_version")
    run_id = bundle["run_id"]
    completed = bundle["completed_at"]
    sources = [attach(s,bundle.get('news_entities')) if s.get('kind')=='article' else s for s in bundle['sources']]
    records = issue_records(sources,run_id)
    for source in sources:
        sid = source["source_id"]
        if source.get("kind") == "article":
            continue
        elif source.get("kind") in ("intraday_price", "daily_bar"):
            observations = source.get("raw", {}).get("observations", []) if isinstance(source.get("raw"),dict) else []
            if not isinstance(observations,list) or not all(isinstance(x,dict) for x in observations):observations=[]
            invalid=None
            try:
                if any(observation_time(source,x) > instant(completed) for x in observations):
                    invalid="future_or_undated_technical_observation"
                elif any(observation_time(source,a) >= observation_time(source,b) for a,b in zip(observations,observations[1:])):
                    invalid="technical_observation_order"
            except (TypeError,ValueError,KeyError):
                invalid="technical_observation_time_invalid"
            result = technical([x.get("close") for x in observations]) if not invalid else {"state":"unknown","reason":invalid}
            if result["state"] != "observed":
                key=identity({"ref":source["source_ref"],"raw":source["raw"]})
                for scope,prefix,suffix in (("recommendations","recommendation-",":technical"),("gainers","gainer-",":gainers")):
                    records.append({"record_id":prefix+key,"scope":scope,"title":str(source.get("symbol") or "가격 자료")+" · 자료 부족",
                        "stage_execution_id":run_id+suffix,"symbol":source.get("symbol"),"market":source.get("market"),
                        "source_ids":[sid],"facts":[],"counterevidence":[],"hypotheses":[],"events":[],
                        "decision":"watch","trade_eligible":False,"technical":result})
                continue
            base = {"title": str(source.get("symbol", "가격 관측"))+" · 기술 근거", "symbol": source.get("symbol"),
                    "market": source.get("market"), "source_ids": [sid],
                    "facts": [{"text": f"직전 관측 대비 {result['change_pct']:.2f}%, 최근 5회 평균 {result['mean5']:.2f}.", "source_ids": [sid]}],
                    "counterevidence": [{"text": "가격 추세는 수요·가치의 증명이 아니며 거래 비용과 급반전 위험이 남아 있어.", "source_ids": [sid]}],
                    "hypotheses": [{"text": "추세 지속 여부는 다음 관측에서 다시 확인해야 해.", "source_ids": [sid]}], "events": []}
            evidence_key=identity({"ref":source["source_ref"],"raw":source["raw"]})
            records.append(dict(base, record_id="recommendation-"+evidence_key, scope="recommendations",
                stage_execution_id=run_id+":technical", decision="recommend" if result["score"] >= 3 else "watch",
                trade_eligible=result["score"] >= 3, technical=result))
            if result["change_pct"] >= 5:
                records.append(dict(base, record_id="gainer-"+evidence_key, scope="gainers", stage_execution_id=run_id+":gainers"))
    # Optional price observations require explicit same-market symbol ownership.
    # Their claims depend on the price source, so policy moves unverified numbers out of facts.
    by_id={s["source_id"]:s for s in sources}
    for issue in [r for r in records if r["scope"]=="issues"]:
        for entity in issue.get('entities',[]):
            price_record=next((r for r in records if r['scope']=='recommendations' and r.get('symbol')==entity['symbol'] and r.get('market')==entity['market'] and r.get('technical',{}).get('state')=='observed'),None)
            if not price_record:continue
            price=by_id[price_record['source_ids'][0]];observed=price['raw']['observations'][-1]
            at=(observed.get('session_close_at') or price.get('session_close_at')) if price['kind']=='daily_bar' else observed['at']
            pid=price['source_id'];issue['source_ids'].append(pid)
            article_at=by_id[issue['source_ids'][0]].get('published_at')
            try:background=instant(at)<instant(article_at)
            except ValueError:background=False
            claim={'text':f"별도 가격 관측 ({entity['name']}): 직전 관측 대비 {price_record['technical']['change_pct']:.2f}%. 기사 영향으로 확인된 변화는 아니야.",'source_ids':[pid],'observed_at':at}
            issue['facts'].append(claim)
            if at:
                issue['events'].append(dict(claim,relationship='price_background' if background else 'price_observation',article_published_at=article_at,reported_at=at,event_at=None,
                    provider_at=observed['at'],collected_at=price.get('collected_at'),session_close_at=at if price['kind']=='daily_bar' else None,
                    relation_note='기사 이전의 배경 가격이야. 기사에 대한 반응이 아니야.' if background else '기사 발행과 가격 관측의 시점을 나란히 보여줘. 동시 발생이나 인과관계를 확정하지 않아.'))
        def event_time(e):
            try:return instant(e.get('reported_at')).timestamp()
            except ValueError:return float('inf')
        issue['events'].sort(key=event_time)
    # A collector must explicitly attest a complete empty scope; absence is unknown.
    return {"schema": SCHEMA, "run_id": run_id, "started_at": bundle["started_at"], "completed_at": completed,
            "strategy_version": "transparent-trend-2", "sources": sources, "records": records,
            "scopes": bundle.get("scopes", {}),
            "calendar_evidence":bundle.get("calendar_evidence"),
            **({"universe_evidence":bundle["universe_evidence"]} if bundle.get("universe_evidence") else {}),
            "news_entities":bundle.get('news_entities'),
            "collection_errors":bundle.get("collection_errors",[]),
            "synthetic": bundle.get("synthetic") is True}
