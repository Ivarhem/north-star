"""Deterministic source-to-evidence producer. No model, network, or order calls.

Signals are transparent research hypotheses, not trained predictions. Eligibility
still requires independent gate receipts tied to the produced input hash.
"""
import math
from .domain import SCHEMA, identity, instant


def technical(values):
    if len(values) < 6 or any(type(v) not in (int, float) or not math.isfinite(v) or v <= 0 for v in values):
        return {"state": "unknown", "reason": "six_positive_observations_required"}
    mean = sum(values[-5:]) / 5
    change = (values[-1] / values[-2] - 1) * 100
    trend = (values[-1] / mean - 1) * 100
    return {"state": "observed", "last": values[-1], "change_pct": change, "mean5": mean,
            "above_mean": values[-1] > mean, "trend_pct": trend,
            "score": int(values[-1] > mean) + int(change > 0) + int(0 < change < 10)}


def produce(bundle):
    """File adapter bundle contains actual source times and content, not account data."""
    if bundle.get("schema") != "pt.source_bundle.v1":
        raise ValueError("source_bundle_version")
    run_id = bundle["run_id"]
    completed = bundle["completed_at"]
    sources = bundle["sources"]
    records = []
    for source in sources:
        sid = source["source_id"]
        if source.get("kind") == "article":
            raw = source["raw"]
            text = (raw.get("summary") or raw.get("text") or raw.get("title", "")) if isinstance(raw, dict) else raw
            if not isinstance(text, str) or not text.strip():
                continue
            records.append({"record_id": "issue-"+identity({"ref": source["source_ref"], "raw": raw}),
                "stage_execution_id": run_id+":issues", "scope": "issues", "title": source.get("title", "기사 근거"),
                "symbol": source.get("symbol"), "market": source.get("market"), "source_ids": [sid],
                "facts": [{"text": "기사에 따르면: "+text, "source_ids": [sid]}],
                "hypotheses": [{"text": "후속 공시·실적·거래 관측으로 영향의 방향과 크기를 확인해야 해.", "source_ids": [sid]}],
                "counterevidence": [{"text": "기사의 주장만으로 실제 가격 반응이나 실적 변화를 확정할 수 없어.", "source_ids": [sid]}],
                "events": [{"text": "기사 발표 → 후속 사실 확인 → 가격·실적 변화 관측", "source_ids": [sid]}]})
        elif source.get("kind") in ("intraday_price", "daily_bar"):
            observations = source.get("raw", {}).get("observations", [])
            # Avoid look-ahead: each input time must be present and no later than analysis.
            if any(not x.get("at") or instant(x["at"]) > instant(completed) for x in observations):
                raise ValueError("future_or_undated_technical_observation")
            if any(instant(a["at"]) >= instant(b["at"]) for a,b in zip(observations,observations[1:])):
                raise ValueError("technical_observation_order")
            result = technical([x.get("close") for x in observations])
            if result["state"] != "observed":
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
    # A collector must explicitly attest a complete empty scope; absence is unknown.
    return {"schema": SCHEMA, "run_id": run_id, "started_at": bundle["started_at"], "completed_at": completed,
            "strategy_version": "transparent-trend-1", "sources": sources, "records": records,
            "scopes": bundle.get("scopes", {}), "gate_assessments": bundle.get("gate_assessments", {}),
            "collection_errors":bundle.get("collection_errors",[]),
            "synthetic": bundle.get("synthetic") is True}
