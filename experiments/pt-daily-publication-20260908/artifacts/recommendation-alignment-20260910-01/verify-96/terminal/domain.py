"""Versioned primitives. No IO or application imports."""
import hashlib
import json
from datetime import datetime, timezone

SCHEMA = "pt.terminal.v1"
SCOPES = ("recommendations", "issues", "gainers")
GATES = ("critic", "regime", "risk", "committee", "lifecycle", "integrity", "writer")


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def identity(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def analysis_content(envelope):
    source_keys=("source_id","source_ref","raw_hash","kind","market","exchange","timezone","published_at","modified_at","provider_at","trading_day","precision","symbol","provider","currency","unit","provider_delay_seconds","integrity_error")
    return {"sources":[{k:s.get(k) for k in (*source_keys,"price_basis","session_close_at","entity_mentions","entity_integrity_error")} for s in envelope["sources"]],
            "calendar_content_hash":(envelope.get("calendar_evidence") or {}).get("content_hash"),
            "records":[{k:v for k,v in r.items() if k!="stage_execution_id"} for r in envelope["records"]],
            "strategy_version":envelope.get("strategy_version")}


def candidate_identity(candidate):
    def stable(value):
        if isinstance(value,dict):
            return {k:stable(v) for k,v in value.items() if k not in ("evaluated_at","as_of","candidate_id","sequence")}
        if isinstance(value,list):return [stable(v) for v in value]
        return value
    return identity(stable(candidate))


def instant(value):
    if not isinstance(value, str):
        raise ValueError("timestamp_missing")
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("timezone_missing")
    return parsed.astimezone(timezone.utc)


def utcnow():
    return datetime.now(timezone.utc).isoformat()


def timestamp(value):
    return instant(value).isoformat()


def validate_envelope(data):
    if data.get("schema") != SCHEMA or not isinstance(data.get("run_id"), str) or not data["run_id"]:
        raise ValueError("invalid_run_identity")
    if instant(data["completed_at"]) < instant(data["started_at"]):
        raise ValueError("analysis_time_order")
    if not isinstance(data.get("records"), list) or not isinstance(data.get("sources"), list):
        raise ValueError("invalid_collections")
    if any(row.get("scope") not in SCOPES for row in data["records"]):
        raise ValueError("invalid_scope")
    ids = [row.get("record_id") for row in data["records"]]
    if any(not isinstance(x, str) or not x for x in ids) or len(set(ids)) != len(ids):
        raise ValueError("record_identity_collision")
    canonical(data)  # reject NaN/infinity before SQLite or UI
    return data
