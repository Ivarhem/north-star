"""Versioned read model shared by pipeline, wrapper and HTTP projections.

This model describes evidence; it grants no recommendation or order authority.
Storage/check times are deliberately outside the deterministic state version.
"""
from __future__ import annotations

from copy import deepcopy
from datetime import datetime
import hashlib
import json

from .stage_manifest import agent_policy, declared_stage_metadata, load_pipeline_config

SCHEMA = "paper_trader.pipeline_state.v1"
FAILED = {"failed", "failed_required", "failed_optional", "error", "invalid_latest"}


def instant(value):
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        return parsed if parsed.tzinfo is not None else None
    except (TypeError, ValueError):
        return None


def known_count(value):
    return value if type(value) is int and value >= 0 else None


def recommendation_aggregation(payload):
    status = payload.get('status') or (payload.get('contract') or {}).get('status')
    known = isinstance(payload.get('items'), list) and not payload.get('_read_error') and status not in FAILED | {'not_run', 'unknown'} and payload.get('aggregation_status') != 'unknown'
    items = payload.get('items') if known else []
    return {'aggregation_status': 'ok' if known else 'unknown',
            'item_count': len(items) if known else None,
            'trade_eligible_count': sum(row.get('trade_eligible') is True for row in items if isinstance(row, dict)) if known else None,
            'reason': 'aggregation_succeeded' if known else 'recommendation_aggregation_unavailable'}


def run_identity(payload):
    return payload.get("pipeline_run_id") or (payload.get("lineage") or {}).get("pipeline_run_id")


def result_state(report: dict, config: dict) -> dict:
    steps = report.get("steps")
    steps = steps if isinstance(steps, list) else []
    required, optional, consumer_failures, output_unknown = [], [], [], []
    failed_outputs = set()
    for row in steps:
        name = row.get("agent")
        meta = declared_stage_metadata(config, name)
        is_required = row.get("required") is True or meta["required"] or meta.get('recommendation_gate') is True or row.get("status") == "failed_required"
        bad = row.get("status") in FAILED | {"degraded"} or row.get("returncode") not in (0, None)
        outputs = row.get('produces') or meta.get('produces') or []
        if is_required and outputs:
            if not isinstance(row.get('outputs'), dict):
                output_unknown.append(name)
            elif any(path not in row['outputs'] or not isinstance(row['outputs'][path], dict) or row['outputs'][path].get('_read_error') for path in outputs):
                bad = True
        if bad:
            (required if is_required else optional).append(deepcopy(row))
            failed_outputs.update(row.get("produces") or meta.get("produces") or [])
    for row in steps:
        meta = declared_stage_metadata(config, row.get("agent"))
        if row.get("required") is True or meta["required"] or meta.get('recommendation_gate') is True:
            consumed = row.get("consumes") or (row.get("stage_metadata") or {}).get("consumes") or meta.get("consumes") or []
            for path in sorted(failed_outputs.intersection(consumed)):
                consumer_failures.append({"consumer": row.get("agent"), "input": path, "reason": "upstream stage failed; current valid consumption unproven"})
    # A missing required gate cannot be replaced by a count or an optional label.
    seen = {row.get("agent"): row for row in steps}
    missing = [name for name in (config.get("agents") or {})
               if (declared_stage_metadata(config, name)["required"] or declared_stage_metadata(config, name).get('recommendation_gate') is True)
               and declared_stage_metadata(config, name)["lifecycle"] == "active"
               and (name not in seen or seen[name].get("status") == "skipped")]
    gates = "blocked" if required or consumer_failures else ("unknown" if missing or output_unknown or not steps or config.get("_read_error") else "passed")
    rec = report.get("recommendations_summary") or {}
    count = known_count(rec.get("item_count"))
    eligible = known_count(rec.get("trade_eligible_count"))
    core = "present" if count is not None and not rec.get("_read_error") else "unknown"
    writer = deepcopy(report.get("runtime_writer_summary") or {})
    integrity = report.get("integrity_summary") or {}
    safety = "blocked" if (known_count(integrity.get("problem_count")) or 0) > 0 or integrity.get("status") == "failed" else (
        "passed" if integrity.get("status") == "ok" and integrity.get("problem_count") == 0 else "unknown")
    shadow = (report.get('shadow_recommendations_summary') or {}).get('feature_state') or {}
    if shadow.get('status') == 'blocked':
        safety = 'blocked'
    freshness = deepcopy(report.get("freshness_summary") or {})
    # Preserve the existing freshness evidence/algorithm. Do not invent a market clock.
    freshness_state = freshness.get("state") or "unknown"
    blocked = gates == "blocked" or safety == "blocked"
    execution = "failed" if required or report.get("status") in FAILED else (
        "partial" if optional or blocked or report.get("status") in {"degraded", "needs_attention", "partial"} else
        "ok" if report.get("status") == "ok" and gates == "passed" and steps else "unknown")
    publication = "blocked" if blocked or core != "present" or freshness_state in {"stale", "blocked"} else (
        "ready" if gates == safety == "passed" and freshness_state == "fresh" and eligible is not None and writer.get('unexpected_count') == 0 else "unknown")
    return {"run_id": run_identity(report), "identity": "known" if run_identity(report) else "unknown",
            "state": execution, "started_at": report.get("started_at"),
            "completed_at": report.get("run_at"), "data_as_of": report.get("data_as_of"),
            "data_precision": report.get("data_precision") or "unknown",
            "core_result": core, "recommendation_count": count, "trade_eligible_count": eligible,
            "required_gates": gates, "missing_required_stages": missing,
            "unverified_required_outputs": output_unknown,
            "required_failures": required, "optional_failures": optional, "required_consumer_failures": consumer_failures,
            "safety": safety, "integrity": deepcopy(integrity),
            "freshness": {"state": freshness_state, "evidence": freshness},
            "publication": publication, "runtime_writer_audit": writer,
            "warnings": deepcopy(report.get("warnings") or [])}


def build_pipeline_state(report: dict, previous: dict | None = None, *, attempt: dict | None = None, config: dict | None = None) -> dict:
    config = config if config is not None else load_pipeline_config()
    previous = previous or {}
    prior = previous.get("state_model") or (previous if previous.get("schema") == SCHEMA else {})
    embedded = report.get("state_model") or {}
    result = deepcopy(embedded.get("result")) if embedded.get("schema") == SCHEMA else result_state(report, config)
    last_valid = deepcopy(prior.get("last_valid_result") or embedded.get("last_valid_result"))
    # A valid core result is distinct from publication eligibility and fresh data.
    result_time = instant(result.get('completed_at'))
    valid_time = instant((last_valid or {}).get('completed_at'))
    not_older = not last_valid or (result_time is not None and (valid_time is None or result_time >= valid_time))
    if not_older and result["core_result"] == "present" and result["required_gates"] == "passed" and result["safety"] == "passed" and result["state"] in {"ok", "partial"}:
        last_valid = deepcopy(result)
        last_valid["validation_basis"] = "required_execution_and_safety_passed"
    elif not last_valid and previous.get("last_ok_at") and instant(previous.get("last_ok_at")) == instant(result.get("completed_at")) and instant(result.get("completed_at")):
        last_valid = {**deepcopy(result), "validation_basis": "legacy_reported_success; gates not reconstructed"}
    current = {"run_id": result["run_id"], "state": result["state"], "started_at": result["started_at"], "completed_at": result["completed_at"], "identity": result["identity"]}
    candidates = [row for row in [embedded.get("last_attempt"), prior.get("last_attempt")] if isinstance(row, dict)]
    if previous.get("last_fail_at"):
        if not prior.get("last_failure"):
            candidates.append({"run_id": None, "identity": "unknown", "state": "failed", "started_at": None,
                           "completed_at": previous["last_fail_at"], "reason": previous.get("last_error_tail") or "legacy failure record"})
    ambiguous = []
    for row in candidates:
        old_time, new_time = instant(current.get("completed_at") or current.get("started_at")), instant(row.get("completed_at") or row.get("started_at"))
        if new_time and (not old_time or new_time > old_time):
            current = deepcopy(row)
        elif not new_time or (new_time == old_time and row.get("run_id") != current.get("run_id")):
            ambiguous.append(deepcopy(row))
    if attempt is not None:
        current = deepcopy(attempt)
        current["identity"] = "known" if current.get("run_id") else "unknown"
    failure = deepcopy(prior.get("last_failure") or embedded.get("last_failure"))
    if current.get("state") == "failed":
        failure = deepcopy(current)
    elif not failure and previous.get("last_fail_at"):
        failure = {"run_id": None, "identity": "unknown", "state": "failed", "completed_at": previous["last_fail_at"]}
    same = bool(current.get("run_id") and current.get("run_id") == result.get("run_id"))
    state = current.get("state") or "unknown"
    if ambiguous and state == "ok":
        state = "unknown"
    model = {"schema": SCHEMA, "status": state, "last_attempt": current, "result": result,
             "last_valid_result": last_valid, "last_failure": failure, "ambiguous_attempts": ambiguous,
             "result_is_current_attempt": same, "next_run_at": report.get("next_run_at"),
             "next_action": "실행 및 필수 보호·자료 상태 확인" if state != "ok" else "다음 실행 결과 확인",
             "reason": "마지막 시도와 보존 결과를 별도로 표시" if not same else "단계 실행·보호 조건·자료·추천 자격을 별도로 판정"}
    model['publication'] = 'blocked' if state == 'failed' else result['publication'] if same and state in {'ok', 'partial'} else 'unknown'
    model['feature_policies'] = deepcopy(embedded.get('feature_policies')) if embedded.get('schema') == SCHEMA else {
        name: {key: meta.get(key) for key in ('lifecycle', 'execution', 'required', 'recommendation_gate', 'reason', 'produces')}
        for name in config.get('agents', {}) for meta in [declared_stage_metadata(config, name)]}
    model["status_version"] = hashlib.sha256(json.dumps(model, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:20]
    return model


def apply_pipeline_state(payload: dict, model: dict) -> dict:
    out = {**payload, "state_model": deepcopy(model), "status": model["status"], "status_version": model["status_version"],
           "pipeline_status": model["result"]["state"], "pipeline_run_id": model["last_attempt"].get("run_id"),
           "last_run_at": model["last_attempt"].get("completed_at"),
           "last_ok_at": (model.get("last_valid_result") or {}).get("completed_at"),
           "last_fail_at": (model.get("last_failure") or {}).get("completed_at"),
           "storage": {"stored_at": payload.get("_db_updated_at"), "checked_at": payload.get("checked_at")}}
    result = model['result']
    out.update({
        'recommendation_count': result['recommendation_count'],
        'recommendation_trade_eligible_count': result['trade_eligible_count'],
        'failure_count': len(result['required_failures']) + len(result['optional_failures']),
        'required_failure_count': len(result['required_failures']),
        'optional_watch_count': len(result['optional_failures']),
        'failed_agents': deepcopy(result['required_failures'] + result['optional_failures']),
    })
    out.update(execution_counts(result))
    if isinstance(out.get("contract"), dict):
        out["contract"] = {**out["contract"], "status": model["status"], "status_version": model["status_version"]}
    return out


def execution_counts(result):
    rows = result.get('required_failures', []) + result.get('optional_failures', [])
    def failed(row):
        if row.get('process_status'):
            return row['process_status'] == 'failed'
        if row.get('agent') == 'core_daily_publication' and (row.get('receipt') or {}).get('state') in {'partial', 'superseded'}:
            return False
        return row.get('returncode') not in (0, None) or row.get('status') in FAILED
    failures = [row for row in rows if failed(row)]
    return {'counts_version': 'execution_semantics.v2', 'failure_count': len(failures),
            'process_failure_count': len(failures),
            'semantic_failure_count': sum(row.get('semantic_status') in {'failed', 'error', 'blocked'} for row in rows),
            'partial_result_count': sum(row.get('semantic_status') == 'partial' or (row.get('receipt') or {}).get('state') == 'partial' for row in rows),
            'watch_count': sum(row.get('semantic_status') in {'watch', 'degraded', 'needs_attention'} for row in rows),
            'gate_problem_count': len(result.get('required_failures', [])) + len(result.get('required_consumer_failures', [])),
            'process_failed_agents': deepcopy(failures)}


def approval_counts(guardian):
    """Different populations, never add ledger counts to current-cycle counts."""
    summary = guardian.get('summary') or {}
    succeeded = guardian.get('status', (guardian.get('contract') or {}).get('status')) == 'ok' and not guardian.get('_read_error')
    rows = guardian.get('approval_required')
    # Known identities deduplicate; anonymous entries do not collapse together.
    def count_unique(items):
        return len({str(row.get('id') or row.get('item_id') or row.get('finding_key') or ('anonymous', i)) for i, row in enumerate(items)})
    new = count_unique(rows) if succeeded and isinstance(rows, list) else None
    ledger = guardian.get('pending_approval_items')
    pending = count_unique(ledger) if succeeded and isinstance(ledger, list) else (known_count(summary.get('awaiting_user_approval_count')) if succeeded else None)
    return {'new_approval_request_count': new, 'ledger_pending_approval_count': pending}


def queue_state(guardian: dict, actions: list) -> dict:
    fields = ("action_queue", "patch_proposals", "approval_required", "classified_findings")
    complete = all(isinstance(guardian.get(key), list) for key in fields)
    succeeded = guardian.get("status", (guardian.get("contract") or {}).get("status")) == "ok"
    known = complete and succeeded and not guardian.get("_read_error")
    return {"aggregation_status": "ok" if known else "unknown", "count": len(actions) if known else None,
            "state": ("pending" if actions else "clear") if known else "unknown",
            "reason": "집계 성공" if known else "집계 입력 누락 또는 실행 실패",
            "last_valid_at": guardian.get("run_at") if known else guardian.get("last_ok_at"),
            "next_run_at": guardian.get("next_run_at"), "next_action": "상태 집계 결과 확인"}


def compact_pipeline_status(report: dict, model: dict) -> dict:
    result = model['result']
    strategy = (report.get('after') or {}).get('strategy_status') or {}
    rec = report.get('recommendations_summary') or {}
    return apply_pipeline_state({
        'schema': 'paper_trader.research_pipeline_status.v1', 'run_at': result['completed_at'],
        'summary': report.get('summary'), 'next_actions': report.get('next_actions') or [],
        'failure_count': len(result['required_failures']) + len(result['optional_failures']),
        'failed_agents': result['required_failures'] + result['optional_failures'],
        'required_failure_count': len(result['required_failures']),
        'optional_watch_count': len(result['optional_failures']),
        'recommendation_count': result['recommendation_count'],
        'recommendation_trade_eligible_count': result['trade_eligible_count'],
        'recommendation_surface': rec.get('recommendation_surface'),
        'active_count': strategy.get('active'), 'repair_active_count': strategy.get('repair_active'),
        'last_error_tail': model['last_attempt'].get('reason'),
    }, model)
