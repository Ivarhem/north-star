"""Pure analysis-price display. No quote fetch or invented target/stop strategy."""
import math

VERSION = "analysis-price-reference-v1"


def build(record, sources, strategy_version, completed_at):
    result = {"version": VERSION, "state": "unavailable", "analysis_price": None,
              "symbol": record.get("symbol"), "name": None, "market": record.get("market"),
              "currency": None, "unit": None, "price_basis": None,
              "trading_day": None, "precision": None, "provider_at": None,
              "session_close_at": None, "collected_at": None,
              "analysis_completed_at": completed_at, "strategy_version": strategy_version,
              "source_id": None, "source_ref": None, "raw_hash": None,
              "target_price": None, "stop_price": None,
              "levels_state": "unavailable", "levels_reason": "strategy_price_levels_undefined",
              "levels_policy_version": None, "levels_calculated_at": None}
    prices = [s for s in sources if s.get("kind") in ("daily_bar", "intraday_price")]
    if len(prices) != 1:
        return dict(result, reason="analysis_price_source_ambiguous_or_missing")
    source = prices[0]
    if source.get("validity", {}).get("state") != "fresh" or record.get("price_state") != "verified":
        return dict(result, reason="analysis_price_unverified")
    raw = source.get("raw")
    raw = raw if isinstance(raw, dict) else {}
    observations = raw.get("observations")
    value = observations[-1].get("close") if isinstance(observations, list) and observations and isinstance(observations[-1], dict) else None
    if type(value) not in (int, float) or not math.isfinite(value) or value <= 0:
        return dict(result, reason="analysis_price_missing")
    # KIS has no verified company-name mapping here; show the original symbol.
    # Yahoo names still come only from the preserved matching provider response.
    response = raw.get("provider_response") if source.get('provider')!='kis_daily' else None
    chart = response.get("chart") if isinstance(response, dict) else None
    rows = chart.get("result") if isinstance(chart, dict) else None
    meta = rows[0].get("meta") if isinstance(rows, list) and len(rows) == 1 and isinstance(rows[0], dict) else None
    meta = meta if isinstance(meta, dict) else {}
    name = meta.get("longName") or meta.get("shortName")
    if meta.get("symbol") != record.get("symbol") or not isinstance(name, str) or not 0 < len(name) <= 160:
        name = None
    if source.get('provider')=='kis_daily' and raw.get('request',{}).get('spec',{}).get('registry_id'):
        candidate_name=source.get('registry_name')
        if isinstance(candidate_name,str) and 0<len(candidate_name)<=160:name=candidate_name
    result.update({k: source.get(k) for k in (
        "currency", "unit", "price_basis", "trading_day", "precision", "provider_at",
        "session_close_at", "collected_at", "source_id", "source_ref", "raw_hash")})
    return dict(result, state="observed", reason="analysis_input_close", analysis_price=value, name=name)
