"""Editorial and provider contracts; never infer markets or trading weekdays."""
from datetime import timedelta
from .domain import instant


def validate(policy):
    from .recommendation_selection import rules
    rules(policy)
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
        if source.get("integrity_error"):
            return dict(result,state="invalid",reason="source_hash_mismatch")
        if kind in ("daily_bar","intraday_price"):
            contract=policy.get("price_contracts",{}).get(source.get("provider"),{})
            instrument=contract.get("instruments",{}).get(source.get("symbol"),{})
            if not contract.get("version") or not contract.get("source_ref") or not instrument:
                return result
            if any(source.get(k)!=instrument.get(k) or not source.get(k) for k in ("market","exchange","timezone","currency")) or source.get("unit")!=contract.get("unit"):
                return dict(result,reason="price_ownership_conflict")
            if not any(source.get("source_ref","").startswith(prefix) for prefix in contract.get("allowed_source_prefixes",[]) if prefix):
                return dict(result,reason="price_source_not_authorized")
            age=contract.get("max_age_seconds")
            if type(age) is not int or age<=0:
                return dict(result,reason="price_expiry_policy_missing")
            if kind=="intraday_price" and contract.get("usage")=="eod_research":
                return dict(result,reason="eod_contract_not_intraday")
        if kind == "article":
            original = instant(source.get("published_at"))
            end = original + timedelta(seconds=policy["article_max_age_seconds"])
            if source.get("modified_at") and instant(source["modified_at"]) < original:
                raise ValueError("source_time_order")
            if source.get("modified_at") and instant(source["modified_at"]) > now:
                raise ValueError("future_modification_time")
        elif kind == "intraday_price":
            contract = policy.get("price_contracts", {}).get(source.get("provider"), {})
            if not contract.get("source_ref") or not contract.get("version"):
                return result
            age = contract.get("max_age_seconds")
            if type(age) is not int or age <= 0 or source.get("precision") != "timestamp":
                return result
            original = instant(source.get("provider_at"))
            end = original + timedelta(seconds=age)
        elif kind == "daily_bar":
            if source.get('calendar_evidence_hash') and policy.get('calendar_evidence_hash') and source['calendar_evidence_hash']!=policy['calendar_evidence_hash'] and source['calendar_evidence_hash'] not in policy.get('_revalidated_calendar_hashes',[]):
                return dict(result,reason='calendar_binding_mismatch')
            eod=contract.get("usage")=="eod_research"
            grace=contract.get("confirmation_grace_seconds") if eod else 0
            if type(grace) is not int or grace<0:return dict(result,reason="eod_grace_policy_missing")
            if eod and (not contract.get("price_basis") or source.get("price_basis")!=contract["price_basis"]):
                return dict(result,reason="price_basis_unknown")
            calendar = policy.get("calendars", {}).get(source.get("exchange"), {})
            if not all(calendar.get(k) for k in ("version", "source_ref", "market", "timezone", "valid_until")):
                return dict(result, reason=policy.get("calendar_errors",{}).get(source.get("exchange"),"calendar_missing"))
            if source.get("market") != calendar["market"] or source.get("timezone") != calendar["timezone"]:
                return dict(result, reason="calendar_conflict")
            sessions = calendar.get("sessions", [])
            if len({s["trading_day"] for s in sessions})!=len(sessions) or any(instant(a["close"])>=instant(b["close"]) for a,b in zip(sessions,sessions[1:])):
                return dict(result,reason="calendar_conflict")
            done = [s for s in sessions if instant(s["close"])+timedelta(seconds=grace) <= now]
            if not done or instant(calendar["valid_until"]) <= now:
                return dict(result, reason="calendar_out_of_coverage")
            latest = max(done, key=lambda s: instant(s["close"]))
            if source.get("trading_day") != latest["trading_day"]:
                return dict(result, state="stale", reason="not_latest_completed_session")
            future = [instant(s["close"])+timedelta(seconds=grace) for s in sessions if instant(s["close"])+timedelta(seconds=grace) > now]
            end = min([instant(calendar["valid_until"]), *future])
            # Session evidence is an evaluation boundary, never a fabricated source timestamp.
            original = instant(latest["close"])
            end=min(end,original+timedelta(seconds=age))
            delay=contract.get("max_provider_delay_seconds")
            actual=source.get("provider_delay_seconds")
            if not eod and (type(delay) is not int or delay<0 or type(actual) not in (int,float) or actual<0 or actual>delay):
                return dict(result,reason="provider_delay_unverified")
            if eod:
                if not source.get("collected_at") or instant(source["collected_at"])<original+timedelta(seconds=grace):
                    return dict(result,reason="eod_confirmation_pending")
                if source.get("session_close_at")!=latest["close"]:
                    return dict(result,reason="session_close_conflict")
                result.update(usage="eod_research",realtime_delay_state="unknown" if actual is None else "reported",
                              session_close_at=latest["close"],confirmation_grace_seconds=grace,
                              calendar_evidence_hash=policy.get("calendar_evidence_hash"),confirmation_basis="operator_policy_not_provider_finality")
        else:
            return dict(result, reason="unsupported_source_kind")
        if original > now:
            return dict(result, state="invalid", reason="future_source_time")
        if source.get("provider_at") and instant(source["provider_at"]) > now:
            return dict(result,state="invalid",reason="future_source_time")
        if source.get('provider_reported_at') and instant(source['provider_reported_at'])>now:
            return dict(result,state='invalid',reason='future_source_time')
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
    except (ValueError, TypeError, KeyError, OverflowError, AttributeError) as exc:
        return dict(result, reason=str(exc) if isinstance(exc, ValueError) else "malformed_contract")
