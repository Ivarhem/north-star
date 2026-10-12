from __future__ import annotations

from datetime import datetime, timezone


def supervisor_run_at(row: dict) -> datetime | None:
    raw = row.get("run_at") or (row.get("contract") or {}).get("run_at")
    if not raw:
        return None
    try:
        parsed = datetime.fromisoformat(str(raw).replace("Z", "+00:00"))
        return parsed.replace(tzinfo=timezone.utc) if parsed.tzinfo is None else parsed
    except (TypeError, ValueError):
        return None


def prefer_newer_supervisor(existing: dict, candidate: dict) -> dict:
    if not candidate:
        return existing
    if not existing:
        return candidate
    existing_at = supervisor_run_at(existing)
    candidate_at = supervisor_run_at(candidate)
    return candidate if candidate_at and (not existing_at or candidate_at > existing_at) else existing
