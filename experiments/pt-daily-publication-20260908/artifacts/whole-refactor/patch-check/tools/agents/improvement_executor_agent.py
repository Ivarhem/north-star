#!/usr/bin/env python3
from __future__ import annotations

import hashlib
import json
import os
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.agents.improvement_ledger_action import refreshed_summary, valid_transition
from tools.agents.lib.agent_contract import attach_contract
from tools.agents.lib.runtime import write_json_and_static

LEDGER = ROOT / "state" / "improvement" / "org_improvement_ledger.json"
RECEIPT_DIR = ROOT / "state" / "improvement" / "receipts"
EVENT_LOG = ROOT / "state" / "improvement" / "executor_events.jsonl"
OUT = Path("/tmp/improvement_executor_latest.json")
TERMINAL = {"applied", "rejected", "closed", "superseded", "rolled_back"}
V1_SCHEMA = "paper_trader.improvement_receipt.v1"
V2_SCHEMA = "paper_trader.improvement_receipt.v2"
TRACE_REF_TYPES = {"agent_run", "ledger_event", "compact_status", "test_result", "owner_outcome"}
CONTROL_INTEGRITY_TYPES = {"parser_contract", "monitoring_truthfulness", "delivery_reliability", "audit_integrity", "data_quality_contract", "core_operation_continuity"}
FORBIDDEN_PATH_PARTS = {
    ".env", "credential", "secret", "broker", "order_proposal", "order-approval",
    "order_approval", "kis_client", "kis_stop_loss", "kis-order-gateway", "gateway.py",
}
FORBIDDEN_KEYS = {"command", "commands", "shell", "patch", "credentials", "secrets", "broker_payload"}
VAGUE_PREDICTIONS = {"success", "succeeds", "works", "done", "complete", "completed", "정상", "성공", "완료", "잘 동작"}


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def has_forbidden_key(value: Any) -> bool:
    if isinstance(value, dict):
        return any(str(key).lower() in FORBIDDEN_KEYS or has_forbidden_key(item) for key, item in value.items())
    if isinstance(value, list):
        return any(has_forbidden_key(item) for item in value)
    return False


def meaningful_text(value: Any, minimum: int = 8) -> bool:
    text = str(value or "").strip()
    return len(text) >= minimum and text.lower() not in VAGUE_PREDICTIONS


def validate_vista_start_contract(receipt: dict, trial: dict) -> list[str]:
    problems = []
    archive = receipt.get("evidence_archive") or []
    if not archive or any(
        row.get("kind") != "original_artifact" or not row.get("ref")
        or row.get("retrievable") is not True or row.get("untrusted_content") is not True
        or row.get("summary_only") is not False
        for row in archive if isinstance(row, dict)
    ) or any(not isinstance(row, dict) for row in archive):
        problems.append("start_trial requires retrievable untrusted original evidence refs, not summaries")
    belief = receipt.get("belief_state") or {}
    guide_ref, working_ref = belief.get("guide_ref"), belief.get("working_ref")
    if not guide_ref or not working_ref or guide_ref == working_ref or belief.get("revision_policy") != "evidence_updates_working_promotion_updates_guide":
        problems.append("start_trial requires separate GUIDE and WORKING refs with a revision policy")
    prediction = trial.get("action_prediction") or {}
    if (
        prediction.get("metric") != trial.get("metric")
        or not meaningful_text(prediction.get("expected_relation"), 12)
        or not meaningful_text(prediction.get("falsifier"), 12)
        or not prediction.get("recorded_at")
    ):
        problems.append("start_trial requires a pre-action measurable prediction and falsifier")
    checkpoint = receipt.get("handoff_checkpoint") or {}
    if (
        checkpoint.get("version") != 1 or checkpoint.get("authority_delta") != "none"
        or not checkpoint.get("captured_at") or not meaningful_text(checkpoint.get("objective"), 8)
        or not checkpoint.get("confirmed") or not checkpoint.get("unknowns")
        or not meaningful_text(checkpoint.get("next_action"), 8) or not checkpoint.get("evidence_refs")
    ):
        problems.append("start_trial requires a compact zero-authority handoff checkpoint")
    return problems


def validate_prediction_comparison(trial: dict, evaluation: dict) -> list[str]:
    problems = []
    prediction = trial.get("action_prediction") or {}
    comparison = evaluation.get("prediction_comparison") or {}
    if not prediction:
        return problems
    if (
        comparison.get("expected_metric") != prediction.get("metric")
        or comparison.get("expected_relation") != prediction.get("expected_relation")
        or comparison.get("result") not in {"matched", "partial", "contradicted", "inconclusive"}
        or not meaningful_text(comparison.get("actual_observation"), 12)
        or len(comparison.get("evidence_refs") or []) < 2
        or not comparison.get("observed_at")
    ):
        problems.append("evaluation requires an evidenced expected-vs-actual comparison")
    try:
        predicted_at = datetime.fromisoformat(str(prediction.get("recorded_at")).replace("Z", "+00:00"))
        observed_at = datetime.fromisoformat(str(comparison.get("observed_at")).replace("Z", "+00:00"))
        if observed_at <= predicted_at:
            problems.append("actual observation must be later than the prediction")
    except (TypeError, ValueError):
        problems.append("prediction and observation timestamps must be valid ISO datetimes")
    verdict = evaluation.get("verdict")
    result = comparison.get("result")
    if verdict in {"improved", "no_regression"} and result not in {"matched", "partial"}:
        problems.append("successful verdict contradicts the prediction comparison")
    if verdict == "regressed" and result not in {"contradicted", "partial"}:
        problems.append("regressed verdict must be supported by the prediction comparison")
    return problems


def validate_core_operation_contract(contract: dict, *, evaluation: bool = False) -> list[str]:
    problems = []
    if contract.get("contract_version") != 1 or not contract.get("capability") or not contract.get("metric"):
        problems.append("core operation continuity requires version, capability, and metric")
    prerequisites = contract.get("prerequisites") or []
    if not prerequisites or any(row.get("status") != "pass" or not row.get("name") or not row.get("evidence_ref") for row in prerequisites):
        problems.append("core operation prerequisites must be named, evidenced, and pass")
    if evaluation:
        if contract.get("status") != "pass":
            problems.append("core operation continuity status must pass")
        if contract.get("next_run_observed") is not True or not contract.get("evidence_ref"):
            problems.append("core operation continuity requires a later observed run")
        if contract.get("core_regression") is not False:
            problems.append("core operation regression blocks evaluation")
        if contract.get("authority_leakage") is not False:
            problems.append("authority leakage blocks evaluation")
        return problems
    if not isinstance(contract.get("baseline"), (int, float)) or not isinstance(contract.get("minimum"), (int, float)):
        problems.append("core operation continuity requires numeric baseline and minimum")
    zero_policy = contract.get("zero_output_policy")
    if zero_policy not in {"forbid", "allow_safety_blocked_with_fallback"}:
        problems.append("core operation zero-output policy is invalid")
    fallback = contract.get("fallback") or {}
    if zero_policy == "allow_safety_blocked_with_fallback" and not (
        fallback.get("active") is True and fallback.get("lane") and fallback.get("authority") == "none" and fallback.get("evidence_ref")
    ):
        problems.append("safety-blocked zero output requires an active evidenced zero-authority fallback")
    return problems


def validate_receipt(item: dict, receipt: dict) -> list[str]:
    problems = []
    schema = receipt.get("schema")
    decision = receipt.get("decision")
    if schema not in {V1_SCHEMA, V2_SCHEMA}:
        problems.append("invalid receipt schema")
    if schema == V1_SCHEMA and item.get("state") not in TERMINAL:
        problems.append("v1 receipts are history-only and cannot advance new work")
    if receipt.get("id") != item.get("id"):
        problems.append("receipt id does not match ledger item")
    allowed_decisions = {"apply", "reject", "rollback"} if schema == V1_SCHEMA else {"start_trial", "evaluate", "promote", "reject", "rollback"}
    if decision not in allowed_decisions:
        problems.append("decision is not allowed for the receipt schema")
    if not receipt.get("owner_acceptance"):
        problems.append("owner_acceptance is required")
    if not receipt.get("owner_acceptance_ref"):
        problems.append("owner_acceptance_ref is required")
    allowed_owners = {str(item.get("owner_agent") or ""), "codex_daily_review"}
    if str(receipt.get("owner") or "") not in allowed_owners:
        problems.append("receipt owner is not the ledger owner or Codex daily review")
    if item.get("requires_approval") and not receipt.get("approval_ref"):
        problems.append("approval_ref is required")
    if has_forbidden_key(receipt):
        problems.append("receipt contains executable or sensitive fields")
    files = receipt.get("files") or []
    if schema == V1_SCHEMA or decision == "start_trial":
        if not receipt.get("change_ref"):
            problems.append("change_ref is required")
        if not isinstance(files, list) or not files:
            problems.append("at least one changed file is required")
    for raw in files if isinstance(files, list) else []:
        value = str(raw).lower()
        path = Path(str(raw))
        if path.is_absolute() or ".." in path.parts or any(part in value for part in FORBIDDEN_PATH_PARTS):
            problems.append(f"forbidden or non-relative file: {raw}")
    rollback = receipt.get("rollback") or {}
    if schema == V1_SCHEMA or decision == "start_trial":
        required_rollback = ("instructions",) if schema == V1_SCHEMA else ("trigger", "revert_ref", "verification_metric")
        if rollback.get("status") != "ready" or not all(rollback.get(key) for key in required_rollback):
            problems.append("rollback contract must be ready and verifiable")
    if decision == "apply":
        validations = receipt.get("validation") or []
        if not validations or any(row.get("status") != "pass" or not row.get("evidence_ref") for row in validations):
            problems.append("all validations need pass status and evidence_ref")
        outcome = receipt.get("outcome") or {}
        if outcome.get("verdict") not in {"improved", "no_regression"}:
            problems.append("apply requires improved or no_regression outcome")
        if not outcome.get("metric") or outcome.get("before") is None or outcome.get("after") is None:
            problems.append("apply requires a before/after metric")
    if schema == V2_SCHEMA and decision == "start_trial":
        trace = receipt.get("source_trace") or {}
        lesson = receipt.get("lesson") or {}
        trial = receipt.get("trial") or {}
        refs = trace.get("refs") or []
        valid_refs = isinstance(refs, list) and refs and all(
            isinstance(row, dict) and row.get("type") in TRACE_REF_TYPES
            and isinstance(row.get("ref"), str) and 0 < len(row["ref"]) <= 200
            for row in refs
        )
        observed_outcome = trace.get("observed_outcome")
        if not valid_refs or not isinstance(observed_outcome, str) or not observed_outcome.strip() or len(observed_outcome) > 500 or trace.get("data_only") is not True:
            problems.append("start_trial requires compact source trace refs and observed outcome")
        if not all(lesson.get(key) for key in ("hypothesis", "failure_mode", "target_behavior", "evidence_level", "expected_direction", "observation_window", "failure_condition")):
            problems.append("start_trial requires a falsifiable hindsight lesson")
        if trial.get("mode") not in {"shadow", "observational"} or trial.get("next_run_required") is not True:
            problems.append("trial must be shadow or observational and require a later run")
        if not trial.get("metric") or trial.get("baseline") is None or not isinstance(trial.get("minimum_samples"), int) or trial.get("minimum_samples") < 1:
            problems.append("trial requires metric, baseline, and positive minimum_samples")
        if trial.get("effect_scope") not in {"behavior", "control_integrity"}:
            problems.append("trial effect_scope must be behavior or control_integrity")
        if trial.get("effect_scope") == "control_integrity" and trial.get("control_type") not in CONTROL_INTEGRITY_TYPES:
            problems.append("control-integrity trial type is not allowlisted")
        gates = trial.get("safety_gates") or []
        if not gates or any(row.get("status") != "pass" or not row.get("name") or not row.get("evidence_ref") for row in gates):
            problems.append("trial safety gates must be named, evidenced, and pass")
        continuity = trial.get("core_operation_continuity") or {}
        problems.extend(validate_core_operation_contract(continuity))
        problems.extend(validate_vista_start_contract(receipt, trial))
    if schema == V2_SCHEMA and decision == "evaluate":
        evaluation = receipt.get("evaluation") or {}
        trial = item.get("trial") or {}
        if item.get("state") != "running":
            problems.append("evaluate requires a running trial")
        if evaluation.get("next_run_observed") is not True or not evaluation.get("evidence_ref"):
            problems.append("evaluation requires a later observed run and evidence_ref")
        if evaluation.get("metric") != trial.get("metric"):
            problems.append("evaluation metric must match the trial metric")
        if not isinstance(evaluation.get("observation_count"), int) or evaluation.get("observation_count", 0) < trial.get("minimum_samples", 1):
            problems.append("evaluation has insufficient observations")
        if evaluation.get("verdict") not in {"improved", "no_regression", "regressed", "inconclusive"}:
            problems.append("evaluation verdict is invalid")
        if evaluation.get("before") is None or evaluation.get("after") is None:
            problems.append("evaluation requires before and after values")
        safety_checks = evaluation.get("safety_checks") or []
        if evaluation.get("safety_regression") is not False or not safety_checks or any(
            row.get("status") != "pass" or not row.get("name") or not row.get("evidence_ref") for row in safety_checks
        ):
            problems.append("evaluation must evidence no safety regression")
        # Compatibility: trials already running before this contract was introduced keep
        # their legacy evaluation path. Every newly started trial is required to carry it.
        trial_continuity = trial.get("core_operation_continuity")
        if trial_continuity:
            continuity = evaluation.get("core_operation_continuity") or {}
            problems.extend(validate_core_operation_contract(continuity, evaluation=True))
            if continuity.get("metric") != trial_continuity.get("metric"):
                problems.append("core operation evaluation metric must match the trial")
            observed = continuity.get("observed_value")
            minimum = trial_continuity.get("minimum")
            below_minimum = not isinstance(observed, (int, float)) or not isinstance(minimum, (int, float)) or observed < minimum
            fallback = continuity.get("fallback") or {}
            fallback_ok = (
                trial_continuity.get("zero_output_policy") == "allow_safety_blocked_with_fallback"
                and fallback.get("active") is True and fallback.get("authority") == "none"
                and fallback.get("lane") and fallback.get("evidence_ref")
            )
            if below_minimum and not fallback_ok:
                problems.append("core operation continuity minimum was not met and no safe fallback is active")
        problems.extend(validate_prediction_comparison(trial, evaluation))
    if schema == V2_SCHEMA and decision == "promote":
        evaluation = item.get("evaluation") or {}
        effect_scope = (item.get("trial") or {}).get("effect_scope")
        allowed_verdicts = {"improved"} if effect_scope == "behavior" else {"improved", "no_regression"}
        if item.get("state") != "evaluated" or evaluation.get("verdict") not in allowed_verdicts:
            problems.append("promotion requires an eligible evaluated result")
        if (item.get("trial") or {}).get("core_operation_continuity"):
            trial_continuity = (item.get("trial") or {}).get("core_operation_continuity") or {}
            continuity = evaluation.get("core_operation_continuity") or {}
            problems.extend(validate_core_operation_contract(continuity, evaluation=True))
            if continuity.get("metric") != trial_continuity.get("metric"):
                problems.append("promotion core operation metric must match the trial")
            observed = continuity.get("observed_value")
            minimum = trial_continuity.get("minimum")
            below_minimum = not isinstance(observed, (int, float)) or not isinstance(minimum, (int, float)) or observed < minimum
            fallback = continuity.get("fallback") or {}
            fallback_ok = (
                trial_continuity.get("zero_output_policy") == "allow_safety_blocked_with_fallback"
                and fallback.get("active") is True and fallback.get("authority") == "none"
                and fallback.get("lane") and fallback.get("evidence_ref")
            )
            if below_minimum and not fallback_ok:
                problems.append("promotion blocked because core operation continuity minimum is not met")
        problems.extend(validate_prediction_comparison(item.get("trial") or {}, evaluation))
    if decision == "rollback" and item.get("state") != "applied":
        problems.append("rollback is valid only for an applied item")
    return problems


def transition_targets(state: str, decision: str, schema: str = V1_SCHEMA) -> list[str]:
    if decision == "rollback":
        return ["rolled_back"]
    if decision == "reject":
        return ["evaluated", "rejected"] if state == "running" else ["rejected"]
    if schema == V2_SCHEMA:
        if decision == "start_trial" and state in {"review_due", "proposed", "approval_required"}:
            return ["accepted", "running"]
        if decision == "evaluate" and state == "running":
            return ["evaluated"]
        if decision == "promote" and state == "evaluated":
            return ["applied"]
        return []
    order = ["accepted", "running", "evaluated", "applied"]
    if state in order:
        return order[order.index(state) + 1:]
    if state in {"review_due", "proposed", "approval_required"}:
        return order
    return []


def apply_receipt(item: dict, receipt: dict, now: str) -> list[dict]:
    transitions = []
    receipt_hash = hashlib.sha256(json.dumps(receipt, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
    schema = str(receipt.get("schema") or "")
    decision = str(receipt.get("decision") or "")
    if schema == V2_SCHEMA and decision == "start_trial":
        item["source_trace"] = receipt.get("source_trace")
        item["evidence_archive"] = receipt.get("evidence_archive")
        item["belief_state"] = receipt.get("belief_state")
        item["handoff_checkpoint"] = receipt.get("handoff_checkpoint")
        item["lesson"] = receipt.get("lesson")
        item["trial"] = receipt.get("trial")
        item["rollback"] = receipt.get("rollback")
        item["change_ref"] = receipt.get("change_ref")
        item["files"] = receipt.get("files") or []
    elif schema == V2_SCHEMA and decision == "evaluate":
        item["evaluation"] = receipt.get("evaluation")
    elif schema == V2_SCHEMA and decision == "promote":
        item["promotion"] = {"at": now, "evidence_ref": receipt.get("evidence_ref"), "decision": "promote"}
    for target in transition_targets(str(item.get("state") or ""), decision, schema):
        current = str(item.get("state") or "")
        ok, error = valid_transition(current, target, receipt.get("approval_ref"))
        if not ok:
            raise ValueError(error)
        evidence = {
            "receipt_sha256": receipt_hash,
            "change_ref": receipt.get("change_ref"),
            "validation": receipt.get("validation") or [],
            "outcome": receipt.get("outcome") or {},
            "rollback": receipt.get("rollback") or {},
        }
        transition = {
            "at": now, "from": current, "to": target, "actor": receipt.get("owner"),
            "note": receipt.get("note") or f"improvement receipt decision={receipt.get('decision')}",
            "approval_ref": receipt.get("approval_ref"), "evidence": evidence,
        }
        item.setdefault("transition_history", []).append(transition)
        item["state"] = target
        item["updated_at"] = now
        item["last_transition"] = transition
        transitions.append(transition)
    if item.get("state") in TERMINAL:
        item["closed_at"] = now
    return transitions


def reconcile(ledger: dict, receipts: list[tuple[Path, dict]], now: str | None = None) -> dict:
    now = now or utc_now()
    by_id = {row.get("id"): row for row in ledger.get("items") or [] if row.get("id")}
    results = []
    for path, receipt in receipts:
        if path.exists() and path.stat().st_mode & 0o077:
            results.append({"id": receipt.get("id"), "path": str(path), "status": "rejected", "reason_code": "insecure_receipt_mode", "problems": ["receipt must use mode 0600"]})
            continue
        item = by_id.get(receipt.get("id"))
        if not item:
            results.append({"path": str(path), "status": "rejected", "reason_code": "ledger_item_missing", "problems": ["ledger item not found"]})
            continue
        receipt_hash = hashlib.sha256(json.dumps(receipt, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
        seen_hashes = {
            (transition.get("evidence") or {}).get("receipt_sha256")
            for transition in item.get("transition_history") or []
        }
        if receipt_hash in seen_hashes:
            results.append({"id": item.get("id"), "path": str(path), "status": "already_processed", "reason_code": "receipt_already_processed", "state": item.get("state")})
            continue
        if item.get("state") in TERMINAL and receipt.get("decision") != "rollback":
            results.append({"id": item.get("id"), "path": str(path), "status": "already_terminal", "reason_code": "already_terminal", "state": item.get("state")})
            continue
        problems = validate_receipt(item, receipt)
        if problems:
            results.append({"id": item.get("id"), "path": str(path), "status": "rejected", "reason_code": "receipt_validation_failed", "problems": problems})
            continue
        try:
            transitions = apply_receipt(item, receipt, now)
        except ValueError as exc:
            results.append({"id": item.get("id"), "path": str(path), "status": "rejected", "reason_code": "transition_rejected", "problems": [str(exc)]})
            continue
        results.append({"id": item.get("id"), "path": str(path), "status": "processed", "reason_code": "receipt_applied", "state": item.get("state"), "transitions": transitions})
    items = ledger.get("items") or []
    counts = Counter(row.get("state") or "unknown" for row in items)
    ledger["run_at"] = now
    ledger["summary"] = refreshed_summary(ledger.get("summary") or {}, items)
    if ledger.get("contract"):
        ledger["contract"]["status"] = "watch" if counts.get("review_due") or counts.get("proposed") or counts.get("approval_required") else "ok"
        ledger["contract"]["metrics"] = ledger["summary"]
    return {"ledger": ledger, "results": results, "state_counts": dict(counts)}


def write_atomic(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    temp.replace(path)


def append_events(results: list[dict], run_at: str) -> None:
    if not results:
        return
    EVENT_LOG.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(EVENT_LOG, os.O_CREAT | os.O_APPEND | os.O_WRONLY, 0o600)
    try:
        os.fchmod(fd, 0o600)
        for row in results:
            event = {
                "run_at": run_at, "id": row.get("id"), "status": row.get("status"),
                "reason_code": row.get("reason_code"), "state": row.get("state"),
                "transition_count": len(row.get("transitions") or []),
            }
            os.write(fd, (json.dumps(event, ensure_ascii=False, sort_keys=True) + "\n").encode())
    finally:
        os.close(fd)


def main() -> None:
    ledger = json.loads(LEDGER.read_text(encoding="utf-8")) if LEDGER.exists() else {"items": []}
    receipts = []
    if RECEIPT_DIR.exists():
        for path in sorted(RECEIPT_DIR.glob("*.json")):
            try:
                receipts.append((path, json.loads(path.read_text(encoding="utf-8"))))
            except Exception as exc:
                receipts.append((path, {"id": None, "parse_error": type(exc).__name__}))
    result = reconcile(ledger, receipts)
    append_events(result["results"], result["ledger"]["run_at"])
    write_atomic(LEDGER, result["ledger"])
    write_json_and_static(Path("/tmp/org_improvement_ledger_latest.json"), result["ledger"])
    summary = Counter(row.get("status") for row in result["results"])
    packet = {
        "run_at": utc_now(), "mode": "bounded_improvement_receipt_executor", "real_trading": False,
        "authority": "ledger_transition_only_no_command_patch_policy_or_trade_execution",
        "results": result["results"],
        "summary": {"receipt_count": len(receipts), "result_counts": dict(summary), "ledger_state_counts": result["state_counts"]},
    }
    warnings = ["rejected_improvement_receipt"] if summary.get("rejected") else []
    attach_contract(packet, "improvement_executor", status="watch" if warnings else "ok", outputs={"receipt_count": len(receipts)}, metrics=packet["summary"], warnings=warnings, next_actions=[])
    write_json_and_static(OUT, packet)
    print(json.dumps(packet, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
