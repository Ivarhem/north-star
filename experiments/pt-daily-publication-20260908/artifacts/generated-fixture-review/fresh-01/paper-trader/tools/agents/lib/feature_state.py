"""Read-only lifecycle projection; absence never changes execution policy."""
from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path
from .stage_manifest import declared_stage_metadata


def read_feature_artifact(path: Path) -> dict:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(value, dict):
            raise ValueError("artifact must be an object")
        return value
    except FileNotFoundError:
        return {"_missing": True}
    except (OSError, ValueError) as exc:
        return {"_read_error": str(exc)}


def feature_state(config: dict, name: str, artifacts: dict[str, dict], *, executed=False) -> dict:
    policy = declared_stage_metadata(config, name)
    inactive = policy["lifecycle"] in {"default_off", "retired", "manual_only"}
    absent = all(artifacts.get(path, {}).get("_missing") is True for path in policy.get("produces", []))
    applicable = not (inactive and not executed and absent)
    checks = []
    if applicable:
        for path in policy.get("produces", []):
            payload = artifacts.get(path) or {}
            # Inactive history may survive in only one mirror. Inspect every
            # existing object, but absence alone is not an unsafe historical value.
            if inactive and not executed and payload.get('_missing') is True:
                continue
            readable = not payload.get("_missing") and not payload.get("_read_error") and bool(payload)
            checks.append({"name": f"{name}:{path}:readable", "ok": readable, "detail": payload.get("_read_error") or ("missing" if not readable else None)})
            for field in policy.get("required_false", []):
                value = payload
                for part in field.split("."):
                    value = value.get(part) if isinstance(value, dict) else None
                checks.append({"name": f"{name}:{path}:{field}", "ok": value is False, "detail": value})
        if policy["lifecycle"] == "unknown":
            checks.append({"name": f"{name}:policy_unknown", "ok": False, "detail": policy["reason"]})
    problems = [row for row in checks if not row["ok"]]
    return {"schema": "paper_trader.feature_state.v1", "feature": name, "policy": policy,
            "executed": executed, "status": "blocked" if problems else ("ok" if applicable else "not_applicable"),
            "reason": policy["reason"] if not applicable or inactive else "required outputs and protection fields checked",
            "checks": checks, "problems": problems,
            "current_included": not inactive and not problems,
            "historical_only": inactive and not absent}


def feature_view(config: dict, name: str, artifacts: dict[str, dict], *, executed=False) -> dict:
    state = feature_state(config, name, artifacts, executed=executed)
    paths = state["policy"].get("produces") or []
    original = artifacts.get(paths[0], {}) if paths else {}
    included = state["current_included"]
    # Preserve the original policy/risk fields and timestamp, never fill in false.
    return {**original, "feature_state": state,
            "items": original.get("items", []) if included else [],
            "candidate_count": original.get("candidate_count") if included else None,
            "history": original if state["historical_only"] else None,
            "status": state["status"], "historical_only": state["historical_only"]}


def historical_summary(config: dict, name: str, summary: dict) -> dict:
    """Project old pipeline summaries immediately, before a new batch runs."""
    policy = declared_stage_metadata(config, name)
    if policy['lifecycle'] not in {'default_off', 'retired', 'manual_only'}:
        return summary
    if summary.get('historical_only') or summary.get('feature_state'):
        return summary
    return {'run_at': summary.get('run_at'), 'item_count': 0, 'candidate_count': None,
            'policy': policy, 'historical_only': bool(summary), 'history': deepcopy(summary)}
