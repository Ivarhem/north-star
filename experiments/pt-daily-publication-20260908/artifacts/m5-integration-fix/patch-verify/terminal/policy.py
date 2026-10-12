"""Editorial and provider contracts; never infer markets or trading weekdays."""
from datetime import timedelta
from .domain import GATES, identity, instant


def validate(policy):
    if not policy.get("version") or not policy.get("source_ref"):
        raise ValueError("policy_unknown")
    age = policy.get("article_max_age_seconds")
    if type(age) is not int or age <= 0:
        raise ValueError("article_policy_unknown")
    return policy


def source_validity(source, policy, as_of):
    result = {"state": "unknown", "reason": "provider_contract_missing", "valid_until": None,
              "policy_version": policy.get("version"), "as_of": as_of}
    try:
        validate(policy)
        now = instant(as_of)
        kind = source.get("kind")
        if kind == "article":
            original = instant(source.get("published_at"))
            end = original + timedelta(seconds=policy["article_max_age_seconds"])
            if source.get("modified_at") and instant(source["modified_at"]) < original:
                raise ValueError("source_time_order")
            if source.get("modified_at") and instant(source["modified_at"]) > now:
                raise ValueError("future_modification_time")
        elif kind == "intraday_price":
            contract = policy.get("price_contracts", {}).get(source.get("provider"), {})
            if not contract.get("source_ref") or not contract.get("version") or source.get("market") not in contract.get("markets", []):
                return result
            age = contract.get("max_age_seconds")
            if type(age) is not int or age <= 0 or source.get("precision") != "timestamp":
                return result
            original = instant(source.get("provider_at"))
            end = original + timedelta(seconds=age)
        elif kind == "daily_bar":
            calendar = policy.get("calendars", {}).get(source.get("exchange"), {})
            if not all(calendar.get(k) for k in ("version", "source_ref", "market", "timezone", "valid_until")):
                return dict(result, reason="calendar_missing")
            if source.get("market") != calendar["market"] or source.get("timezone") != calendar["timezone"]:
                return dict(result, reason="calendar_conflict")
            sessions = calendar.get("sessions", [])
            done = [s for s in sessions if instant(s["close"]) <= now]
            if not done or instant(calendar["valid_until"]) <= now:
                return dict(result, reason="calendar_out_of_coverage")
            latest = max(done, key=lambda s: instant(s["close"]))
            if source.get("trading_day") != latest["trading_day"]:
                return dict(result, state="stale", reason="not_latest_completed_session")
            future = [instant(s["close"]) for s in sessions if instant(s["close"]) > now]
            end = min([instant(calendar["valid_until"]), *future])
            # Session evidence is an evaluation boundary, never a fabricated source timestamp.
            original = instant(latest["close"])
        else:
            return dict(result, reason="unsupported_source_kind")
        if original > now:
            return dict(result, state="invalid", reason="future_source_time")
        collected = source.get("collected_at")
        if collected and (instant(collected) > now or instant(collected) < original):
            return dict(result, state="invalid", reason="collection_time_order")
        if collected and source.get("modified_at") and instant(collected)<instant(source["modified_at"]):
            return dict(result,state="invalid",reason="collection_time_order")
        if source.get("first_collected_at") and (instant(source["first_collected_at"])>now or
                (collected and instant(source["first_collected_at"])>instant(collected))):
            return dict(result,state="invalid",reason="first_collection_time_order")
        return dict(result, state="fresh" if now < end else "stale",
                    reason="within_contract" if now < end else "expired",
                    valid_until=end.isoformat())
    except (ValueError, TypeError, KeyError, OverflowError) as exc:
        return dict(result, reason=str(exc) if isinstance(exc, ValueError) else "malformed_contract")


def eligibility(envelope, record):
    """Gate evidence belongs to this run and these inputs; absent is not pass."""
    if record["scope"] != "recommendations":
        return []
    gates = envelope.get("gate_assessments", {})
    expected = identity({"sources": envelope["sources"], "records": envelope["records"]})
    reasons = []
    for name in GATES:
        gate = gates.get(name, {})
        if (gate.get("state") != "pass" or gate.get("run_id") != envelope["run_id"]
                or gate.get("input_hash") != expected or not gate.get("stage_execution_id")):
            reasons.append("gate_" + name + "_blocked")
    if record.get("decision") != "recommend" or record.get("trade_eligible") is not True:
        reasons.append("recommendation_not_eligible")
    return reasons
