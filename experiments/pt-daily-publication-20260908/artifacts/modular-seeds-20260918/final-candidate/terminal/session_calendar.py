"""Per-cycle community calendar evidence. Policy rules remain stable; GET never calls this."""
from datetime import date,datetime,timedelta
from zoneinfo import ZoneInfo
from .domain import identity, instant

SOURCE = "https://github.com/gerrymanoim/exchange_calendars"
VERSION = "4.13.2"


def closed_exceptions(rule, generated_at):
    """Reviewed policy declarations, never inferred from missing price rows."""
    entries = rule.get("closed_session_exceptions", [])
    if not isinstance(entries, list) or len(entries) > 32:
        raise ValueError("calendar_closed_exceptions_invalid")
    seen = set()
    fields = {"date", "state", "source_ref", "reason", "reviewed_at"}
    for entry in entries:
        if not isinstance(entry, dict) or set(entry) != fields:
            raise ValueError("calendar_closed_exception_invalid")
        day = entry["date"]
        if not isinstance(day, str) or date.fromisoformat(day).isoformat() != day or day in seen:
            raise ValueError("calendar_closed_exception_date_invalid")
        if entry["state"] != "closed":
            raise ValueError("calendar_closed_exception_state_invalid")
        if any(not isinstance(entry[k], str) or not entry[k].strip() or len(entry[k]) > 2000
               for k in ("source_ref", "reason")):
            raise ValueError("calendar_closed_exception_reference_invalid")
        if instant(entry["reviewed_at"]) > instant(generated_at):
            raise ValueError("calendar_closed_exception_review_future")
        seen.add(day)
    return entries


def correction_evidence(rule, entries, package_sessions):
    days = {e["date"] for e in entries}
    return {
        "schema": "pt.closed_session_corrections.v1",
        "identity": identity({"rule_version": rule["version"], "exceptions": entries}),
        "exceptions": entries,
        "package_sessions": package_sessions,
        "package_sessions_hash": identity(package_sessions),
        "removed_sessions": [s for s in package_sessions if s["trading_day"] in days],
    }


def installed_schedule(calendar_id, start, end):
    from importlib.metadata import version, PackageNotFoundError
    try:
        actual=version("exchange_calendars")
    except PackageNotFoundError as exc:
        raise ValueError("calendar_dependency_missing_exchange_calendars_4.13.2") from exc
    if actual!=VERSION:raise ValueError("calendar_dependency_version_mismatch")
    import exchange_calendars
    cal=exchange_calendars.get_calendar(calendar_id,start=start,end=end)
    rows=[{"trading_day":str(day.date()),"open":row["open"].isoformat(),"close":row["close"].isoformat()} for day,row in cal.schedule.loc[start:end].iterrows()]
    return {"package_version":actual,"resolved_id":cal.name,"timezone":str(cal.tz),"sessions":rows}


def generate(policy, run_id, now, loader=None):
    loader=loader or installed_schedule
    rules=policy.get("calendar_rules",{})
    packet={"schema":"pt.calendar_evidence.v1","run_id":run_id,"generated_at":now,
            "rules_hash":identity(rules),"calendars":{},"errors":{}}
    for exchange,rule in rules.items():
        try:
            if (rule.get("provider")!="exchange_calendars" or rule.get("package_version")!=VERSION
                or rule.get("source_ref")!=SOURCE or not all(rule.get(k) for k in ("calendar_id","resolved_id","market","timezone","version"))):
                raise ValueError("calendar_rule_invalid")
            back,forward=rule.get("lookback_days"),rule.get("lookahead_days")
            exceptions=closed_exceptions(rule, now)
            if type(back) is not int or type(forward) is not int or not 7<=back<=(180 if policy.get('universe') else 90) or not 1<=forward<=14:
                raise ValueError("calendar_range_invalid")
            day=instant(now).date();start=(day-timedelta(days=back)).isoformat();end=(day+timedelta(days=forward)).isoformat()
            data=loader(rule["calendar_id"],start,end)
            if data["package_version"]!=VERSION or data["resolved_id"]!=rule["resolved_id"] or data["timezone"]!=rule["timezone"]:
                raise ValueError("calendar_identity_conflict")
            sessions=data["sessions"]
            if not sessions or len(sessions)>(200 if policy.get('universe') else 105):raise ValueError("calendar_schedule_invalid")
            if len({s["trading_day"] for s in sessions})!=len(sessions):raise ValueError("calendar_schedule_invalid")
            for s in sessions:
                if not start<=s["trading_day"]<=end or instant(s["open"])>=instant(s["close"]):raise ValueError("calendar_schedule_invalid")
                if instant(s['close']).astimezone(ZoneInfo(rule['timezone'])).date().isoformat()!=s['trading_day']:raise ValueError('calendar_timezone_conflict')
            if any(instant(a["close"])>=instant(b["open"]) for a,b in zip(sessions,sessions[1:])):raise ValueError("calendar_schedule_invalid")
            corrections=correction_evidence(rule,exceptions,sessions) if exceptions else None
            if corrections:
                closed={e["date"] for e in exceptions}
                sessions=[s for s in sessions if s["trading_day"] not in closed]
                if not sessions:raise ValueError("calendar_schedule_empty_after_correction")
            packet["calendars"][exchange]={"version":rule["version"],"source_ref":SOURCE,"package_version":VERSION,
                "requested_id":rule["calendar_id"],"resolved_id":data["resolved_id"],"market":rule["market"],"timezone":data["timezone"],
                "range_start":start,"range_end":end,"valid_until":(datetime.fromisoformat(end).replace(tzinfo=ZoneInfo(rule['timezone']))+timedelta(days=1)).isoformat(),"sessions":sessions,
                "sessions_hash":identity(sessions),"limitation":"Community schedule, not a live exchange guarantee; aliases retain resolved identity."}
            if corrections:
                packet["calendars"][exchange]["closed_session_corrections"]=corrections
        except (ImportError,ValueError,KeyError,TypeError,AttributeError) as exc:
            packet["errors"][exchange]=str(exc) if isinstance(exc,ValueError) else "calendar_generation_failed"
    packet["content_hash"]=identity({k:packet[k] for k in ("rules_hash","calendars","errors")})
    packet["evidence_hash"]=identity(packet)
    return packet


def valid(packet,policy,run_id,as_of):
    try:
        if not packet or packet["run_id"]!=run_id or instant(packet["generated_at"])>instant(as_of):return False
        if packet["rules_hash"]!=identity(policy.get("calendar_rules",{})):return False
        if packet["evidence_hash"]!=identity({k:v for k,v in packet.items() if k!="evidence_hash"}):return False
        if packet["content_hash"]!=identity({k:packet[k] for k in ("rules_hash","calendars","errors")}):return False
        for exchange,cal in packet["calendars"].items():
            rule=policy["calendar_rules"][exchange]
            exceptions=closed_exceptions(rule,packet["generated_at"])
            correction=cal.get("closed_session_corrections")
            if exceptions:
                if not isinstance(correction,dict):return False
                original=correction["package_sessions"]
                if not isinstance(original,list) or not 1<=len(original)<=200:return False
                if correction!=correction_evidence(rule,exceptions,original):return False
                closed={e["date"] for e in exceptions}
                if cal["sessions"]!=[s for s in original if s["trading_day"] not in closed]:return False
                if not cal["sessions"]:return False
            elif "closed_session_corrections" in cal:return False
            if cal["sessions_hash"]!=identity(cal["sessions"]):return False
            if any(cal[k]!=rule[k] for k in ("version","market","timezone","resolved_id","source_ref","package_version")):return False
        return True
    except (ValueError,TypeError,KeyError,AttributeError):return False


def evaluation_policy(policy,packet,run_id,as_of,trusted=False):
    if not policy.get("calendar_rules"):return policy
    ok=trusted and valid(packet,policy,run_id,as_of)
    # Never fall back to a static calendar when the current configured producer failed.
    return dict(policy,calendars=packet["calendars"] if ok else {},calendar_evidence_hash=packet.get("evidence_hash") if ok else None,
                calendar_errors=packet.get("errors",{}) if ok else {k:"calendar_evidence_unverified" for k in policy["calendar_rules"]})
