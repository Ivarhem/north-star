"""Bounded Yahoo chart adapter. No calendar inference, no calls at import time."""
import json
import math
from datetime import datetime, timezone, timedelta
from urllib.parse import quote
from zoneinfo import ZoneInfo
from .domain import identity, instant, canonical

MAX_SYMBOLS = 20
MAX_BARS = 64


def chart_url(spec):
    required = ("symbol", "market", "exchange", "provider_exchange", "timezone", "currency")
    if spec.get("adapter") != "yahoo_chart" or not all(isinstance(spec.get(k),str) and 0<len(spec[k])<=80 for k in required):
        raise ValueError("quote_configuration_invalid")
    ZoneInfo(spec["timezone"])
    return "https://query1.finance.yahoo.com/v8/finance/chart/"+quote(spec["symbol"],safe="")+"?interval=1d&range=1mo"


def parse_chart(body, spec, policy, collected_at):
    url = chart_url(spec)
    if len(body)>2_000_000:
        raise ValueError("quote_response_too_large")
    document = json.loads(body)
    canonical(document)  # Reject nonfinite provider numbers before joining other scopes.
    chart = document["chart"]
    if chart.get("error") or len(chart.get("result") or []) != 1:
        raise ValueError("quote_response_failed")
    data = chart["result"][0];meta=data["meta"]
    expected={"symbol":spec["symbol"],"exchangeName":spec["provider_exchange"],"exchangeTimezoneName":spec["timezone"],"currency":spec["currency"]}
    if any(meta.get(k)!=v for k,v in expected.items()):
        raise ValueError("quote_market_ownership_conflict")
    if meta.get("dataGranularity") != "1d":
        raise ValueError("quote_not_daily")
    timestamps=data.get("timestamp") or []
    values=data["indicators"]["quote"][0]
    if len(timestamps)>MAX_BARS or len(values.get("close",[]))!=len(timestamps) or len(values.get("volume",[]))!=len(timestamps):
        raise ValueError("quote_bar_shape_invalid")
    calendar=policy.get("calendars",{}).get(spec["exchange"],{})
    calendar_ok=(calendar.get("market")==spec["market"] and calendar.get("timezone")==spec["timezone"]
                 and calendar.get("version") and calendar.get("source_ref"))
    sessions={s["trading_day"]:s for s in calendar.get("sessions",[])} if calendar_ok else {}
    observations=[];excluded=[];now=instant(collected_at)
    contract=policy.get("price_contracts",{}).get("yahoo_chart",{})
    grace=contract.get("confirmation_grace_seconds") if contract.get("usage")=="eod_research" else 0
    grace_ok=type(grace) is int and grace>=0
    for index,stamp in enumerate(timestamps):
        at=datetime.fromtimestamp(stamp,timezone.utc)
        day=at.astimezone(ZoneInfo(spec["timezone"])).date().isoformat()
        session=sessions.get(day)
        reason=None
        if at>now:reason="future_bar_timestamp"
        elif not session:reason="session_evidence_missing"
        elif instant(session["close"])>now:reason="session_incomplete"
        elif not grace_ok:reason="eod_grace_policy_missing"
        elif instant(session["close"])+timedelta(seconds=grace)>now:reason="eod_confirmation_pending"
        close,volume=values["close"][index],values["volume"][index]
        if type(close) not in (int,float) or not math.isfinite(close) or close<=0:reason=reason or "price_missing"
        if reason:
            excluded.append({"provider_at":at.isoformat(),"trading_day":day,"reason":reason});continue
        observations.append({"at":at.isoformat(),"trading_day":day,"session_close_at":session["close"],
                             "close":close,"volume":volume})
    differences=[]
    def periods(value):
        if isinstance(value,dict):
            if "start" in value and "end" in value:yield value
            else:
                for v in value.values():yield from periods(v)
        elif isinstance(value,list):
            for v in value:yield from periods(v)
    for period in periods(meta.get("tradingPeriods",{})):
        end=datetime.fromtimestamp(period["end"],timezone.utc)
        day=end.astimezone(ZoneInfo(spec["timezone"])).date().isoformat()
        if day in sessions and instant(sessions[day]["close"])!=end:
            differences.append({"trading_day":day,"provider_period":period,"calendar_close":sessions[day]["close"],"reason":"provider_calendar_close_difference"})
    raw={"provider_response":document,"observations":observations,"excluded_bars":excluded,"session_differences":differences}
    delay=meta.get("exchangeDataDelayedBy")
    unit=spec.get("provider_delay_unit")
    delay_seconds=delay*(60 if unit=="minutes" else 1) if type(delay) in (int,float) and unit in ("minutes","seconds") else None
    return {"source_id":identity({"ref":url,"raw":raw}),"source_ref":url,"provider":"yahoo_chart",
            "kind":"daily_bar","symbol":spec["symbol"],"market":spec["market"],"exchange":spec["exchange"],
            "timezone":spec["timezone"],"currency":spec["currency"],"unit":"price_per_share",
            "provider_exchange":meta["exchangeName"],"raw":raw,"precision":"timestamp",
            "price_basis":contract.get("price_basis"),"session_close_at":observations[-1]["session_close_at"] if observations else None,
            "provider_at":observations[-1]["at"] if observations else None,
            "trading_day":observations[-1]["trading_day"] if observations else None,
            "provider_reported_at":datetime.fromtimestamp(meta["regularMarketTime"],timezone.utc).isoformat() if type(meta.get("regularMarketTime")) in (int,float) else None,
            "provider_delay_raw":delay,"provider_delay_unit":unit,"provider_delay_seconds":delay_seconds,
            "collected_at":collected_at,"first_collected_at":None,
            "calendar_version_used":calendar.get("version") if calendar_ok else None}
