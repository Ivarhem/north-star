#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import json
import re
from datetime import date, datetime, timedelta, timezone
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parent
DEFAULT_STATUS = ROOT / "north_star_status.json"
FORBIDDEN_KEYS = {"transactions", "transaction_rows", "account_number", "raw_rows", "credentials"}
CONTINUITY_DOC_FORBIDDEN = re.compile(
    r"(?im)^\s*(account[_ -]?number|transaction[_ -]?rows?|credentials?|계좌번호|거래내역|원시행)\s*:"
)
LONG_IDENTIFIER = re.compile(r"(?<!\d)\d{10,}(?!\d)")
DAILY_UNROUTABLE_REASON = (
    "daily delivery state is unroutable: the approved exact action is still awaiting "
    "completion evidence, no project/action decision is open, and opening another or "
    "reopening the approved decision would violate the single-active-action approval boundary"
)
DAILY_CHECKPOINT_CAP_REASON = (
    "completion evidence checkpoint was already attempted once and remains unanswered"
)
COMPLETION_EVIDENCE_CHOICES = {
    "1": "management_state_or_expiry",
    "2": "real_service_traffic_or_external_tls",
    "3": "management_and_real_service",
    "4": "success_message_only",
}
PROPOSAL_SNAPSHOT_FIELDS = (
    "id", "title", "action", "owner_value", "metric", "baseline_ref", "prediction",
    "done_condition", "rollback", "workspace_scope", "resource_key", "artifact_relpath",
    "purpose_axis", "proposal_axis", "timebox_minutes", "observation", "safety",
    "peer_review_status", "supersedes_fingerprint", "proposal_kind", "main_task_id",
    "revision", "promoted_from_main_task_id", "promotion_candidate_id", "loop_contract",
    "main_task_contract", "goal_fingerprint", "work_unit_sequence", "execution_scope",
)
TRANSITIONS = {
    "proposal_pending": {"approved"},
    "approved": {"executing", "active_loop", "awaiting_owner_direction"},
    "executing": {"observing", "active_loop", "completed", "awaiting_owner_direction", "parked_loop_budget_exhausted"},
    "observing": {"active_loop", "completed", "awaiting_owner_direction", "parked_observation_inconclusive", "reframed_as_predecessor_evidence"},
    "active_loop": {"approved", "awaiting_owner_direction"},
}


def valid_timestamp(value: object) -> bool:
    try:
        datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        return True
    except (TypeError, ValueError):
        return False


def json_hash(value: object) -> str:
    encoded = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(encoded.encode()).hexdigest()


def proposal_fingerprint(proposal: dict) -> str:
    return json_hash({key: proposal[key] for key in PROPOSAL_SNAPSHOT_FIELDS if key in proposal})


def valid_local_execution_scope(proposal: dict) -> bool:
    if "execution_scope" not in proposal:
        return True
    scope = proposal.get("execution_scope")
    if not isinstance(scope, dict) or set(scope) - {"schema", "mode", "approved_local_roots", "files", "network_access"}:
        return False
    if (scope.get("schema") != "north_star.local_execution_scope.v1"
            or scope.get("mode") != "local_reversible_v1" or scope.get("network_access") is not False
            or not isinstance(proposal.get("workspace_scope"), str)
            or not PurePosixPath(proposal["workspace_scope"]).is_absolute()):
        return False

    def relative(value: object) -> bool:
        return (isinstance(value, str) and 0 < len(value) <= 350
                and not re.search(r"[\\\x00-\x1f]", value) and not value.startswith("/")
                and str(PurePosixPath(value)) == value
                and all(part and not part.startswith(".") for part in value.split("/")))

    roots = scope.get("approved_local_roots")
    files = scope.get("files")
    if (not isinstance(roots, list) or not 1 <= len(roots) <= 4
            or any(not relative(root) or not re.match(r"^(experiments|research|drafts|prototypes)/", root) for root in roots)
            or len(set(roots)) != len(roots) or not isinstance(files, list) or not 1 <= len(files) <= 20):
        return False
    seen = set()
    for row in files:
        if (not isinstance(row, dict) or set(row) - {"path", "before_sha256"}
                or not relative(row.get("path")) or "before_sha256" not in row
                or not any(row["path"].startswith(root + "/") for root in roots)
                or re.fullmatch(r"(AGENTS|CLAUDE|CODEX|GEMINI|HERMES|OPENCLAW|SOUL|USER|MEMORY|SKILL)\.md", PurePosixPath(row["path"]).name, re.I)
                or (row["before_sha256"] is not None and not re.fullmatch(r"[a-f0-9]{64}", str(row["before_sha256"])))
                or row["path"] in seen):
            return False
        seen.add(row["path"])
    return True


def valid_transition_receipt(receipt: dict, goal: dict) -> bool:
    base = {key: receipt.get(key) for key in (
        "schema", "goal_id", "goal_fingerprint", "iteration", "from_revision", "to_revision",
        "from_status", "to_status", "phase", "reason", "evidence_ref", "authority_delta",
        "source", "previous_receipt_id", "at",
    )}
    owner_resume = base["to_status"] == "active_loop" and (
        base["from_status"] == "awaiting_owner_direction" or str(base["from_status"]).startswith("parked_")
    )
    transition_ok = base["source"] == "authenticated_owner_interactive_turn" if owner_resume else (
        base["to_status"] in TRANSITIONS.get(base["from_status"], set())
    )
    transition_id = json_hash({key: base[key] for key in (
        "goal_id", "goal_fingerprint", "iteration", "from_revision", "to_revision",
        "from_status", "to_status", "phase", "previous_receipt_id",
    )})
    rebuilt = {**base, "transition_id": transition_id}
    return (
        base["schema"] == "north_star.polestar_transition.v1"
        and base["goal_id"] == goal.get("id") and base["goal_fingerprint"] == goal.get("fingerprint")
        and re.fullmatch(r"[a-f0-9]{64}", str(base["goal_fingerprint"] or "")) is not None
        and type(base["iteration"]) is int and base["iteration"] >= 0
        and type(base["from_revision"]) is int and base["from_revision"] >= 0
        and base["to_revision"] == base["from_revision"] + 1
        and base["phase"] in {"discover", "triage", "act", "verify"} and bool(base["reason"])
        and base["authority_delta"] == "none" and transition_ok and valid_timestamp(base["at"])
        and (base["previous_receipt_id"] is None or re.fullmatch(r"[a-f0-9]{64}", str(base["previous_receipt_id"])))
        and receipt.get("transition_id") == transition_id
        and receipt.get("receipt_id") == json_hash(rebuilt)
    )


def completion_evidence_checkpoint(payload: dict) -> dict:
    return (
        (payload.get("accountability") or {})
        .get("project_action_pipeline", {})
        .get("approved_action_item", {})
        .get("completion_evidence_checkpoint", {})
    )


def validate_continuity_doc(ref: object, expected_kind: str) -> list[str]:
    if not isinstance(ref, str) or not ref.startswith("finance/") or ".." in Path(ref).parts:
        return [f"North Star continuity {expected_kind} ref must stay under finance/"]
    path = ROOT.parent / ref
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return [f"North Star continuity {expected_kind} ref is not retrievable"]
    problems = []
    if f"Kind: `{expected_kind}`" not in text:
        problems.append(f"North Star continuity {expected_kind} marker is missing")
    if CONTINUITY_DOC_FORBIDDEN.search(text) or LONG_IDENTIFIER.search(text):
        problems.append(f"North Star continuity {expected_kind} contains forbidden row/account detail")
    return problems


def validate_daily_delivery(payload: dict, run_on: date) -> list[str]:
    """Fail closed only for a dated scheduler preflight, not ordinary status reads."""
    accountability = payload.get("accountability") or {}
    if accountability.get("enabled") is not True:
        return []
    daily = accountability.get("daily_policy") or {}
    if daily.get("required_when_safe") is not True:
        return []
    for receipt_field in ("last_proposed_on", "last_no_reply_on"):
        try:
            if date.fromisoformat(str(daily.get(receipt_field))) >= run_on:
                return []
        except (TypeError, ValueError):
            pass

    pipeline = accountability.get("project_action_pipeline") or {}
    decision = pipeline.get("pending_decision") or {}
    if decision.get("status") == "open":
        return []

    project = pipeline.get("active_project") or {}
    approved = pipeline.get("approved_action_item") or {}
    execution_status = str(approved.get("execution_status") or "")
    action_in_progress = (
        project.get("status") == "approved_action_in_progress"
        or "awaiting_completion_evidence" in execution_status
    )
    if pipeline.get("current_stage") == "approved_for_exact_execution" and action_in_progress:
        checkpoint = completion_evidence_checkpoint(payload)
        if checkpoint.get("status") == "open":
            try:
                if date.fromisoformat(str(checkpoint.get("last_prompt_attempt_on"))) >= run_on:
                    return []
            except (TypeError, ValueError):
                pass
            attempts = checkpoint.get("prompt_attempt_count")
            maximum_attempts = checkpoint.get("max_prompt_attempts")
            if isinstance(attempts, int) and isinstance(maximum_attempts, int) and attempts < maximum_attempts:
                return []
            if attempts == maximum_attempts == 1:
                return [DAILY_CHECKPOINT_CAP_REASON]
            return [DAILY_UNROUTABLE_REASON]
        return [DAILY_UNROUTABLE_REASON]
    return []


def validate(payload: dict) -> list[str]:
    problems: list[str] = []
    if payload.get("schema") != "north_star.operating_status.v1":
        problems.append("invalid schema")
    mission = payload.get("mission")
    aspiration = payload.get("directional_aspiration") or {}
    objective = payload.get("current_objective") or {}
    if not mission or payload.get("goal") != mission:
        problems.append("North Star mission must be the operating goal")
    purpose_axes = payload.get("purpose_axes") or {}
    allowed_purpose_axes = {"economic_freedom", "sustainable_capability"}
    if set(purpose_axes) != allowed_purpose_axes:
        problems.append("North Star requires exactly two purpose axes")
    else:
        if purpose_axes["economic_freedom"].get("role") != "terminal":
            problems.append("economic freedom must remain the terminal purpose axis")
        if purpose_axes["sustainable_capability"].get("role") != "enabling_until_economic_freedom":
            problems.append("sustainable capability must remain the enabling purpose axis")
        for name, axis in purpose_axes.items():
            if not axis.get("statement") or len(axis.get("outcomes") or []) < 2 or len(axis.get("countermetrics") or []) < 2:
                problems.append(f"North Star purpose axis is incomplete: {name}")
    purpose_policy = payload.get("purpose_selection_policy") or {}
    rollout = purpose_policy.get("proposal_protocol_rollout") or {}
    hourly_enabled = ((payload.get("accountability") or {}).get("hourly_proposal_policy") or {}).get("enabled") is True
    native_owner = ((payload.get("accountability") or {}).get("hourly_proposal_policy") or {}).get("execution_owner")
    expected_rollout_axis = "economic_freedom" if hourly_enabled else "sustainable_capability"
    expected_economic_status = "active_native_revenue_campaign" if native_owner is not None else "active_hourly_ox_pilot" if hourly_enabled else "deferred_until_capability_pilot_observed"
    if (
        purpose_policy.get("evaluate_both") is not True
        or purpose_policy.get("max_active_actions") != 3
        or purpose_policy.get("forced_alternation") is not False
        or purpose_policy.get("terminal_axis") != "economic_freedom"
        or not str(purpose_policy.get("tie_breaker") or "").startswith("default to economic_freedom")
        or not purpose_policy.get("capability_priority_when")
        or len(purpose_policy.get("capability_eligibility") or []) < 4
        or len(purpose_policy.get("capability_exclusions") or []) < 3
        or purpose_policy.get("capability_review_days") != 30
        or purpose_policy.get("empty_state") != "intentional_empty"
        or rollout.get("active_purpose_axis") != expected_rollout_axis
        or rollout.get("economic_freedom_status") != expected_economic_status
        or not rollout.get("promotion_requires")
        or rollout.get("authority_delta") != "none"
    ):
        problems.append("invalid North Star purpose selection policy")
    continuity = payload.get("continuity") or {}
    if continuity.get("schema") != "north_star.continuity.v1" or continuity.get("authority_delta") != "none":
        problems.append("invalid North Star continuity contract")
    problems.extend(validate_continuity_doc(continuity.get("guide_ref"), "durable-guide"))
    problems.extend(validate_continuity_doc(continuity.get("working_ref"), "current-working"))
    checkpoint = continuity.get("checkpoint") or {}
    if checkpoint.get("version") != 1 or not all(checkpoint.get(key) for key in ("captured_at", "objective_id", "confirmed", "unknowns", "next_action", "evidence_refs")):
        problems.append("North Star continuity checkpoint is incomplete")
    try:
        captured_at = datetime.fromisoformat(str(checkpoint["captured_at"]))
        if captured_at.tzinfo is None:
            raise ValueError("checkpoint timestamp must include a timezone")
        if captured_at.astimezone(timezone.utc) > datetime.now(timezone.utc) + timedelta(minutes=5):
            problems.append("North Star continuity checkpoint timestamp is in the future")
    except (KeyError, TypeError, ValueError):
        problems.append("invalid North Star continuity checkpoint timestamp")
    if checkpoint.get("objective_id") != (payload.get("current_objective") or {}).get("id"):
        problems.append("North Star continuity checkpoint objective is stale")
    if aspiration.get("operating_target") is not False or not aspiration.get("statement") or not aspiration.get("rule"):
        problems.append("USD aspiration must remain directional, not operational")
    required_objective = ("id", "status", "bottleneck", "started_on", "review_by", "decision_to_change", "primary_metric")
    try:
        objective_started = date.fromisoformat(str(objective["started_on"]))
        objective_review_by = date.fromisoformat(str(objective["review_by"]))
    except (KeyError, TypeError, ValueError):
        objective_started = objective_review_by = None
        problems.append("invalid North Star objective dates")
    if any(not objective.get(key) for key in required_objective):
        problems.append("North Star current objective is incomplete")
    if objective.get("purpose_axis") not in allowed_purpose_axes:
        problems.append("North Star current objective requires a valid purpose axis")
    if objective_started and objective_review_by and objective_review_by <= objective_started:
        problems.append("North Star objective review must follow its start")
    if len(objective.get("countermetrics") or []) < 2 or len(objective.get("evidence_refs") or []) < 1:
        problems.append("North Star objective requires countermetrics and evidence")
    allowed_refresh = {
        "owner_or_environment_change", "safety_or_metric_gaming", "no_eligible_sample_path",
        "two_rejected_experiments", "thirty_days_without_decision_progress",
    }
    if not objective.get("refresh_triggers") or any(trigger not in allowed_refresh for trigger in objective["refresh_triggers"]):
        problems.append("North Star objective has invalid refresh triggers")
    try:
        as_of = date.fromisoformat(str(payload["as_of"]))
        data_through = date.fromisoformat(str(payload["evidence"]["latest_finance_data_through"]))
        if data_through > as_of:
            problems.append("finance evidence date is in the future")
    except (KeyError, TypeError, ValueError):
        problems.append("invalid status or evidence date")

    stale_days = (payload.get("selection_policy") or {}).get("stale_finance_days")
    if isinstance(stale_days, int) and stale_days >= 0 and "as_of" in locals() and "data_through" in locals():
        cashflow = (payload.get("tracks") or {}).get("cashflow_visibility", {})
        if (as_of - data_through).days > stale_days and (
            cashflow.get("state") != "parked_waiting_fresh_evidence"
            or cashflow.get("automatic_prompt") is not False
        ):
            problems.append("stale cashflow evidence must remain parked without automatic prompts")
    else:
        problems.append("stale_finance_days must be a non-negative integer")

    metrics = payload.get("metrics") or {}
    planned = metrics.get("planned_savings_usd_month")
    realized = metrics.get("realized_savings_usd_month")
    if not isinstance(planned, (int, float)) or not isinstance(realized, (int, float)):
        problems.append("planned and realized savings must be numeric")
    elif realized > planned:
        problems.append("realized savings cannot exceed planned savings without a new plan")
    elif metrics.get("planned_realized_gap_usd_month") != planned - realized:
        problems.append("planned-realized savings gap does not reconcile")

    measurement = metrics.get("progress_measurement") or {}
    target_krw = measurement.get("target_monthly_krw")
    savings_krw = measurement.get("confirmed_recurring_savings_krw")
    income_krw = measurement.get("confirmed_new_income_krw")
    expected_income_krw = metrics.get("recurring_passive_income_krw_month") or 0
    numeric_values = (target_krw, savings_krw, income_krw)
    measurement_valid = all(isinstance(value, int) and value >= 0 for value in numeric_values)
    expected_measurement_status = "active_hourly_ox_pilot" if hourly_enabled else "dormant_while_owner_parked"
    if (
        measurement.get("schema") != "north_star.progress_measurement.v1"
        or measurement.get("authority_delta") != "none"
        or measurement.get("status") != expected_measurement_status
        or target_krw != metrics.get("planning_target_krw_month")
        or savings_krw != metrics.get("realized_savings_krw_month")
        or income_krw != expected_income_krw
        or not measurement_valid
        or (measurement_valid and measurement.get("gap_krw") != max(0, target_krw - savings_krw - income_krw))
        or not measurement.get("last_confirmed_change_ref")
    ):
        problems.append("invalid North Star progress measurement")
    try:
        confirmed_on = date.fromisoformat(str(measurement["last_confirmed_change_at"]))
        if "as_of" in locals() and confirmed_on > as_of:
            problems.append("North Star confirmed progress date is in the future")
    except (KeyError, TypeError, ValueError):
        problems.append("invalid North Star confirmed progress date")

    progress_policy = payload.get("progress_policy") or {}
    stagnation = progress_policy.get("stagnation") or {}
    provisional = progress_policy.get("provisional_classification") or {}
    evaluation = progress_policy.get("evaluation") or {}
    if (
        progress_policy.get("schema") != "north_star.progress_policy.v1"
        or progress_policy.get("authority_delta") != "none"
        or progress_policy.get("activation_requires") != "owner_explicit_resume"
        or progress_policy.get("parked_behavior") != "no_prompt_no_action_no_rotation_no_cycle"
        or set(progress_policy.get("progress_requires") or []) != {
            "confirmed_gap_change", "verified_blocker_resolution", "explicit_rotation"
        }
        or progress_policy.get("maintenance_counts_as_progress") is not False
        or progress_policy.get("pre_action_contract") != ["prediction", "metric", "later_observation", "done_condition"]
        or stagnation != {"unchanged_weekly_cycles": 3, "max_age_days": 7, "eligible_when": "owner_resumed_and_operating_mode_not_parked", "on_threshold": "split_request_decision_or_rotate"}
        or provisional != {"scope": "aggregate_local_note_only", "label": "provisional", "reversible": True, "creates_execution_authority": False}
        or evaluation != {"minimum_weekly_cycles": 2, "resume_baseline": "revalidate_measurement_before_first_cycle", "owner_ground_truth_required": True, "same_run_is_outcome": False, "automatic_promotion": False}
    ):
        problems.append("invalid North Star progress policy")
    if objective.get("status") == "parked_by_owner" and (
        payload.get("operating_mode") != "parked_owner_request"
        or measurement.get("status") != "dormant_while_owner_parked"
        or (payload.get("accountability") or {}).get("enabled") is not False
    ):
        problems.append("parked North Star must keep progress measurement dormant")
    if hourly_enabled and native_owner is None and (
        payload.get("operating_mode") != "hourly_ox_pilot"
        or objective.get("status") != "active_trial"
        or objective.get("purpose_axis") != "economic_freedom"
        or (payload.get("accountability") or {}).get("enabled") is not False
    ):
        problems.append("active hourly pilot requires the isolated economic-freedom objective")
    if native_owner is not None:
        policy = ((payload.get("accountability") or {}).get("hourly_proposal_policy") or {})
        owner = native_owner if isinstance(native_owner, dict) else {}
        campaign = policy.get("revenue_campaign") or {}
        if (
            owner.get("schema") != "north_star.execution_owner.v1"
            or owner.get("kind") != "codex_native_goal"
            or owner.get("status") not in {"starting", "running", "waiting_user", "blocked", "completed", "stopped"}
            or not owner.get("authority_ref") or not valid_timestamp(owner.get("assigned_at"))
            or not owner.get("campaign_id") or owner.get("campaign_id") != objective.get("id")
            or payload.get("operating_mode") != "native_revenue_campaign"
            or objective.get("status") != "active_native_goal_preparation"
            or objective.get("purpose_axis") != "economic_freedom"
            or not hourly_enabled or (payload.get("accountability") or {}).get("enabled") is not False
            or policy.get("executing_action") or policy.get("pending_proposal") or policy.get("generation_inflight")
            or campaign.get("schema") != "north_star.revenue_campaign.v1"
            or campaign.get("id") != owner.get("campaign_id")
            or not isinstance(campaign.get("evidence"), list)
            or any(key not in owner or (owner[key] is not None and (not isinstance(owner[key], str) or not owner[key])) for key in ("thread_id", "goal_id"))
            or owner.get("goal_id") != owner.get("thread_id")
        ):
            problems.append("invalid native revenue campaign ownership contract")
        metrics = campaign.get("metrics") or {}
        if campaign.get("economic_success_verified") is True and (
            metrics.get("economic_success_verified") is not True
            or metrics.get("verification_status") != "verified"
            or not isinstance(metrics.get("cash_collected"), (int, float)) or metrics.get("cash_collected", 0) <= 0
            or not isinstance(metrics.get("cash_contribution"), (int, float)) or metrics.get("cash_contribution", 0) <= 0
            or not campaign.get("criteria_lock") or not campaign.get("evidence")
        ):
            problems.append("native Goal completion cannot substitute for verified economic evidence")

    tracks = payload.get("tracks") or {}
    active = [name for name, row in tracks.items() if row.get("state") == "active"]
    expected_active = [] if payload.get("active_track") is None else [payload.get("active_track")]
    if active != expected_active:
        problems.append("active_track must identify the single active track, or be null when quiescent")
    for name, row in tracks.items():
        if str(row.get("state", "")).startswith("parked") and row.get("automatic_prompt") is not False:
            problems.append(f"parked track may not prompt automatically: {name}")
    accountability = payload.get("accountability") or {}
    hourly = accountability.get("hourly_proposal_policy") or {}
    if "active_goal_summary" in hourly or "active_goal_summaries" in hourly:
        problems.append("persisted active Goal summary is forbidden; use active_main_tasks")
    quiet = hourly.get("quiet_hours") or {}
    trigger = hourly.get("execution_trigger_policy") or {}
    if (
        hourly.get("schema") != "north_star.hourly_proposals.v2"
        or type(hourly.get("state_revision")) is not int or hourly.get("state_revision") < 0
        or hourly.get("delivery_channel") != "telegram"
        or hourly.get("timezone") != "Asia/Seoul"
        or quiet != {"start": "20:00", "end": "08:30"}
        or hourly.get("cadence_minutes") is not None
        or hourly.get("decision_reminder_minutes") != 60
        or trigger != {
            "mode": "completion_event_chain_v1", "fixed_interval": False,
            "launchd_on_demand": True, "quiet_hours_allow_silent_safe_child": True,
            "authority_created": False,
        }
        or hourly.get("max_confirmed_deliveries") != 3
        or hourly.get("decision_choices") != ["ㅇㅋ <code>", "ㄱㄱ <code>", "ㄴㄴ <code>"]
        or hourly.get("max_pending_proposals") != 1
        or hourly.get("max_executing_actions") != 1
        or hourly.get("max_active_main_tasks") != 3
        or hourly.get("max_executing_writers") != 1
        or hourly.get("allowed_risk_class") != "local_reversible"
        or hourly.get("activation_gate") != "load_schedule_and_restart_bridge_only_after_exact_owner_approval"
        or hourly.get("delivery_uncertain_policy") != "fail_closed_no_resend"
        or not isinstance(hourly.get("passive_observations"), list)
        or not isinstance(hourly.get("active_main_tasks"), list)
        or not isinstance(hourly.get("parked_main_tasks"), list)
        or not isinstance(hourly.get("promotion_queue"), list)
        or not isinstance(hourly.get("history"), list)
    ):
        problems.append("invalid North Star hourly proposal policy")
    capacity = hourly.get("capacity_policy") or {}
    if (
        capacity.get("mode") != "single_slot_canary"
        or type(capacity.get("current_limit")) is not int or capacity.get("current_limit") != 1
        or type(capacity.get("target_limit")) is not int or capacity.get("target_limit") != 3
        or capacity.get("expansion_requires") != "owner_review_after_completed_loop_cost_receipt_and_later_observation"
        or capacity.get("auto_expand") is not False
        or capacity.get("authority_created") is not False
    ):
        problems.append("invalid North Star single-slot canary policy")
    one_turn = hourly.get("one_turn_execution_policy") or {}
    if (
        one_turn.get("mode") != "explicit_owner_generation_safe_auto_execute"
        or one_turn.get("scheduled_auto_execute") is not False
        or one_turn.get("first_checkpoint_only") is not True
        or one_turn.get("max_grant_age_seconds") != 900
        or one_turn.get("authority_created") is not False
    ):
        problems.append("invalid North Star one-turn execution policy")
    autonomy = hourly.get("child_work_unit_autonomy") or {}
    if autonomy != {
        "mode": "approved_goal_local_reversible_v1", "enabled": True,
        "new_goal_auto_approve": False, "external_effects_allowed": False,
        "authority_created": False,
    }:
        problems.append("invalid North Star child work-unit autonomy policy")
    bottleneck = hourly.get("bottleneck_policy") or {}
    if bottleneck != {
        "schema": "north_star.polestar_bottleneck.v1", "enabled": True,
        "severity": "critical", "channel": "telegram", "one_alert_per_episode": True,
        "auto_resolve": ["expired_execution_lease", "approved_goal_safe_child_stall"],
        "blocked_without_owner": ["owner_direction_hold", "proposal_expiry_hold", "delivery_uncertain"],
        "authority_created": False,
    }:
        problems.append("invalid North Star bottleneck policy")
    alert_receipts = hourly.get("bottleneck_alert_receipts")
    if not isinstance(alert_receipts, list):
        problems.append("invalid North Star bottleneck alert receipts")
    else:
        for receipt in alert_receipts:
            if (
                not re.fullmatch(r"[a-f0-9]{64}", str(receipt.get("key") or ""))
                or receipt.get("type") not in {"owner_direction_hold", "proposal_expiry_hold", "delivery_uncertain", "expired_execution_lease", "loop_budget_exhausted"}
                or receipt.get("status") not in {"inflight", "delivered", "resolved"}
                or receipt.get("delivery_status") not in {"inflight", "delivered", "uncertain"}
                or not receipt.get("subject") or not valid_timestamp(receipt.get("detected_at"))
                or receipt.get("authority_created") is not False
                or (receipt.get("delivery_status") == "delivered" and (
                    not valid_timestamp(receipt.get("delivered_at")) or type(receipt.get("message_id")) is not int
                ))
                or (receipt.get("status") == "resolved" and (
                    not valid_timestamp(receipt.get("resolved_at"))
                    or receipt.get("outcome") not in {"recovered_staged_result", "failed_safe_hold"}
                ))
            ):
                problems.append("invalid North Star bottleneck alert receipt")
    approved_requests = hourly.get("approved_proposal_requests")
    if "approved_proposal_requests" in hourly:
        if not isinstance(approved_requests, list) or len(approved_requests) > 100:
            problems.append("invalid approved proposal requests")
        else:
            seen_request_ids = set()
            seen_request_rows = {}
            seen_retry_parents = set()
            seen_approval_references = set()
            active_request_count = 0
            for row in approved_requests:
                if not isinstance(row, dict):
                    problems.append("invalid approved proposal request")
                    continue
                receipt = row.get("approval_receipt") or {}
                delivery = row.get("delivery") or {}
                snapshot = row.get("action_snapshot") or {}
                if not all(isinstance(x, dict) for x in (receipt, delivery, snapshot)):
                    problems.append("invalid approved proposal request")
                    continue
                phase = row.get("status")
                if not isinstance(phase, str) or not isinstance(row.get("id"), str):
                    problems.append("invalid approved proposal request")
                    continue
                id_payload = f'{snapshot.get("id")}:{row.get("snapshot_fingerprint")}'
                has_retry = "retry_of_request_id" in row or "retry_of_request_id" in receipt or receipt.get("operation") == "manual_retry"
                if has_retry:
                    parent_id = row.get("retry_of_request_id")
                    parent = seen_request_rows.get(parent_id) if isinstance(parent_id, str) else None
                    parent_delivery = parent.get("delivery") if isinstance(parent, dict) else None
                    parent_receipt = parent.get("approval_receipt") if isinstance(parent, dict) else None
                    chronology_valid = False
                    if parent and valid_timestamp(parent.get("failed_at")) and valid_timestamp(row.get("approved_at")) and valid_timestamp(row.get("queued_at")):
                        try:
                            approval_time = datetime.fromisoformat(str(row["approved_at"]).replace("Z", "+00:00"))
                            failed_time = datetime.fromisoformat(str(parent["failed_at"]).replace("Z", "+00:00"))
                            queued_time = datetime.fromisoformat(str(row["queued_at"]).replace("Z", "+00:00"))
                            chronology_valid = approval_time >= failed_time and (approval_time - queued_time).total_seconds() <= 60
                        except (TypeError, ValueError):
                            chronology_valid = False
                    if (
                        not isinstance(parent_id, str) or not parent
                        or receipt.get("retry_of_request_id") != parent_id or receipt.get("operation") != "manual_retry"
                        or parent.get("status") != "failed" or type(parent.get("generation_attempts")) is not int or parent.get("generation_attempts") != 1
                        or any(key not in parent or parent[key] is not None for key in ("result_proposal_id", "result_fingerprint", "generated_at"))
                        or not isinstance(parent_delivery, dict) or parent_delivery.get("status") != "not_attempted"
                        or any(key not in parent_delivery or parent_delivery[key] is not None for key in ("started_at", "message_id", "delivered_at"))
                        or parent.get("source_action_id") != row.get("source_action_id") or parent.get("snapshot_fingerprint") != row.get("snapshot_fingerprint")
                        or not isinstance(parent_receipt, dict) or receipt.get("reference") == parent_receipt.get("reference")
                        or not isinstance(receipt.get("reference"), str) or receipt.get("reference") in seen_approval_references
                        or not chronology_valid or parent_id in seen_retry_parents
                    ):
                        problems.append("invalid approved proposal retry lineage")
                    if isinstance(parent_id, str):
                        seen_retry_parents.add(parent_id)
                    id_payload += f':retry:{parent_id}:{receipt.get("reference")}'
                if (
                    row.get("schema") != "north_star.approved_proposal_request.v1"
                    or not re.fullmatch(r"proposal-request-[a-f0-9]{24}", str(row.get("id") or ""))
                    or not snapshot.get("id") or row.get("source_action_id") != snapshot.get("id")
                    or not re.fullmatch(r"[a-f0-9]{64}", str(row.get("snapshot_fingerprint") or ""))
                    or json_hash(snapshot) != row.get("snapshot_fingerprint")
                    or row.get("id") != "proposal-request-" + hashlib.sha256(
                        id_payload.encode()
                    ).hexdigest()[:24]
                    or receipt.get("source") not in {"authenticated_owner_telegram", "authenticated_owner_session"}
                    or not isinstance(receipt.get("reference"), str) or not receipt["reference"].strip()
                    or len(receipt.get("reference", "")) > 300
                    or receipt.get("scope") != "one_local_proposal" or receipt.get("execution_authorized") is not False
                    or not valid_timestamp(row.get("approved_at")) or not valid_timestamp(row.get("queued_at"))
                    or phase not in {"queued", "generating", "generated", "delivered", "failed", "uncertain"}
                    or type(row.get("generation_attempts")) is not int or row.get("generation_attempts") not in {0, 1}
                    or (phase == "queued" and row.get("generation_attempts") != 0)
                    or row.get("execution_authorized") is not False or row.get("authority_created") is not False
                    or delivery.get("status") not in {"not_attempted", "inflight", "delivered", "uncertain"}
                ):
                    problems.append("invalid approved proposal request")
                if row.get("id") in seen_request_ids:
                    problems.append("duplicate approved proposal request")
                seen_request_ids.add(str(row.get("id")))
                seen_request_rows[row["id"]] = row
                if isinstance(receipt.get("reference"), str):
                    seen_approval_references.add(receipt["reference"])
                if phase not in {"delivered", "failed", "uncertain"}:
                    active_request_count += 1
                if phase in {"generating", "generated", "delivered", "uncertain"} and (
                    row.get("generation_attempts") != 1
                    or not valid_timestamp(row.get("generation_started_at")) or not valid_timestamp(row.get("lease_expires_at"))
                ):
                    problems.append("invalid approved proposal generation lease")
                if phase in {"generated", "delivered", "uncertain"} and (
                    not isinstance(row.get("result_proposal_id"), str) or not valid_timestamp(row.get("generated_at"))
                    or not re.fullmatch(r"[a-f0-9]{64}", str(row.get("result_fingerprint") or ""))
                ):
                    problems.append("invalid approved proposal result receipt")
                if phase == "delivered" and (
                    delivery.get("status") != "delivered" or type(delivery.get("message_id")) is not int
                    or delivery.get("message_id", 0) < 1 or not valid_timestamp(delivery.get("delivered_at"))
                ):
                    problems.append("invalid approved proposal delivery receipt")
            if active_request_count > 1:
                problems.append("multiple active approved proposal requests")
    goal_review = hourly.get("goal_review_policy")
    if goal_review is not None and (
        not isinstance(goal_review, dict) or goal_review.get("schema") != "north_star.goal_review.v1"
        or type(goal_review.get("enabled")) is not bool or goal_review.get("time_zone") != "Asia/Seoul"
        or goal_review.get("weekday") != 1 or goal_review.get("hour") != 9 or goal_review.get("minute") != 0
        or goal_review.get("authority_created") is not False
    ):
        problems.append("invalid North Star goal review policy")
    goal_review_state = hourly.get("goal_review_state")
    if isinstance(goal_review, dict) and goal_review.get("enabled") is True and (
        not isinstance(goal_review_state, dict) or not valid_timestamp(goal_review_state.get("next_review_at"))
    ):
        problems.append("missing North Star goal review deadline")
    if goal_review_state is not None:
        valid_review_state = isinstance(goal_review_state, dict) and isinstance(goal_review_state.get("history"), list)
        if valid_review_state and goal_review_state.get("last_review_at") is not None:
            valid_review_state = valid_timestamp(goal_review_state["last_review_at"])
        if valid_review_state:
            for row in goal_review_state["history"]:
                if (not isinstance(row, dict)
                        or any(not valid_timestamp(row.get(key)) for key in ("scheduled_for", "checked_at", "next_review_at"))
                        or row.get("outcome") != "state_reviewed" or row.get("goal_progress_claimed") is not False
                        or row.get("authority_created") is not False):
                    valid_review_state = False
                    break
                try:
                    if datetime.fromisoformat(row["next_review_at"].replace("Z", "+00:00")) <= datetime.fromisoformat(row["checked_at"].replace("Z", "+00:00")):
                        valid_review_state = False
                except (TypeError, ValueError):
                    valid_review_state = False
        if not valid_review_state:
            problems.append("invalid North Star goal review state")
    grant = hourly.get("one_turn_execution_grant")
    if grant is not None and (
        grant.get("status") not in {"unused", "consumed"}
        or grant.get("source") != "authenticated_owner_interactive_turn"
        or not grant.get("id") or not grant.get("proposal_id")
        or not re.fullmatch(r"[a-f0-9]{64}", str(grant.get("fingerprint") or ""))
        or not re.fullmatch(r"[a-f0-9]{64}", str(grant.get("nonce_sha256") or ""))
        or not valid_timestamp(grant.get("issued_at"))
        or not valid_timestamp(grant.get("expires_at"))
    ):
        problems.append("invalid North Star one-turn execution grant")
    loop_policy = hourly.get("loop_policy") or {}
    active_main_tasks = hourly.get("active_main_tasks") or []
    if len(active_main_tasks) > 3:
        problems.append("North Star hourly proposal policy exceeds three active Main Tasks")
    if len(active_main_tasks) > int(capacity.get("current_limit") or 0):
        problems.append("North Star hourly proposal policy exceeds current canary limit")
    if len({row.get("id") for row in active_main_tasks}) != len(active_main_tasks):
        problems.append("North Star active Main Task ids must be unique")
    if len({row.get("resource_key") for row in active_main_tasks}) != len(active_main_tasks):
        problems.append("North Star active Main Task resources must be unique")
    for row in active_main_tasks:
        goal = row.get("goal") or {}
        if not valid_local_execution_scope(row.get("proposal") or {}):
            problems.append("invalid North Star approved Goal execution scope")
        if (
            row.get("status") not in {"approved", "executing", "observing", "active_loop", "awaiting_owner_direction"}
            or goal.get("id") != row.get("id") or goal.get("status") != "active"
            or not re.fullmatch(r"[a-f0-9]{64}", str(goal.get("fingerprint") or ""))
        ):
            problems.append("North Star active Main Task must retain one fixed active Goal")
        if int(row.get("acts_without_outcome") or 0) > int(loop_policy.get("max_acts_without_outcome") or 0):
            problems.append("North Star active Main Task exceeds loop budget")
        receipts = row.get("loop_receipts", [])
        if not isinstance(receipts, list) or any(not valid_transition_receipt(receipt, goal) for receipt in receipts):
            problems.append("invalid North Star loop transition receipt")
        elif receipts and (
            len({receipt.get("transition_id") for receipt in receipts}) != len(receipts)
            or any(
                receipt.get("from_revision") != receipts[index - 1].get("to_revision")
                or receipt.get("previous_receipt_id") != receipts[index - 1].get("receipt_id")
                for index, receipt in enumerate(receipts) if index
            )
            or receipts[-1].get("to_revision") != row.get("loop_revision")
        ):
            problems.append("non-contiguous North Star loop transition receipts")
    for row in hourly.get("parked_main_tasks") or []:
        goal = row.get("goal")
        if goal is not None and goal.get("status") != row.get("status"):
            problems.append("North Star parked Goal status must match its task status")
    empty_policy = hourly.get("empty_slot_policy") or {}
    if (
        empty_policy.get("mode") != "wait_for_next_authorized_event"
        or empty_policy.get("blocked_receipt_required") is not True
        or empty_policy.get("next_retry_semantics") != "event_eligibility_not_guarantee"
        or empty_policy.get("authority_created") is not False
    ):
        problems.append("invalid North Star empty-slot policy")
    empty_receipt = hourly.get("empty_slot_receipt")
    if empty_receipt is not None:
        allowed_empty_reasons = {"completed_no_candidate", "completed", "task_parked", "cost_paused", "proposal_generation_failed"}
        try:
            empty_times = [datetime.fromisoformat(str(empty_receipt.get(key)).replace("Z", "+00:00")) for key in ("first_observed_at", "last_checked_at")]
        except (TypeError, ValueError):
            empty_times = []
        if (
            empty_receipt.get("reason") not in allowed_empty_reasons
            or len(empty_times) != 2 or empty_times[0] > empty_times[1]
            or empty_receipt.get("next_retry_at") is not None
            or empty_receipt.get("next_trigger") != "authorized_event"
            or empty_receipt.get("next_retry_semantics") != "event_eligibility_not_guarantee"
            or empty_receipt.get("authority_created") is not False
        ):
            problems.append("invalid North Star empty-slot receipt")
        if hourly.get("pending_proposal") is not None or hourly.get("executing_action") is not None or active_main_tasks:
            problems.append("North Star empty-slot receipt conflicts with occupied work")
    if (
        loop_policy.get("phases") != ["discover", "triage", "act", "verify"]
        or loop_policy.get("max_acts_without_outcome") != 3
        or loop_policy.get("max_work_unit_rejections") != 2
        or loop_policy.get("promotion_ttl_hours") != 168
        or loop_policy.get("verifier_retries") != 0
        or loop_policy.get("independent_verification_required") is not True
        or loop_policy.get("main_task_definition") != "goal_until_verified_done_condition"
        or loop_policy.get("work_unit_default") != "child_until_independent_owner_outcome"
        or loop_policy.get("observation_role") != "passive_checkpoint_not_work_unit"
    ):
        problems.append("invalid North Star Main Task loop policy")
    cost = hourly.get("cost_control") or {}
    if (
        cost.get("schema") != "north_star.polestar_cost.v1"
        or not isinstance(cost.get("daily_limits"), dict)
        or set(cost.get("daily_limits", {})) != {"proposal_generation_runs", "execution_runs", "verification_runs"}
        or not (
            cost.get("daily_limits", {}).get("proposal_generation_runs") is None
            or type(cost.get("daily_limits", {}).get("proposal_generation_runs")) is int
            and cost["daily_limits"]["proposal_generation_runs"] >= 0
        )
        or cost.get("daily_limits", {}).get("execution_runs") is not None
        or cost.get("daily_limits", {}).get("verification_runs") is not None
        or cost.get("retry_policy") != {"proposal": 0, "execution": 0, "verification": 0}
        or cost.get("stop_behavior") != "progress_only_no_new_model_calls"
        or cost.get("zero_token_wait") is not True
        or not isinstance(cost.get("counts"), dict)
        or not isinstance(cost.get("receipts"), list)
    ):
        problems.append("invalid North Star Polestar cost control")
    pending_hourly = hourly.get("pending_proposal")
    executing_hourly = hourly.get("executing_action")
    for proposal in (pending_hourly, executing_hourly):
        if proposal is not None:
            if not valid_local_execution_scope(proposal):
                problems.append("invalid North Star local execution scope")
            if proposal.get("proposal_kind") == "work_unit" and "execution_scope" in proposal:
                parent = next((row for row in active_main_tasks if row.get("id") == proposal.get("main_task_id")), {})
                approved_scope = (parent.get("proposal") or {}).get("execution_scope") or {}
                if (not approved_scope or not isinstance(proposal.get("execution_scope"), dict)
                        or proposal["execution_scope"].get("approved_local_roots") != approved_scope.get("approved_local_roots")):
                    problems.append("North Star child scope lacks approved parent roots")
    if hourly.get("enabled") is not True and (pending_hourly is not None or executing_hourly is not None):
        problems.append("disabled hourly proposal policy cannot retain pending or executing work")
    if pending_hourly is not None and executing_hourly is not None:
        problems.append("hourly proposal policy forbids simultaneous pending and executing work")
    expiry_hold = hourly.get("proposal_expiry_hold")
    if expiry_hold is not None and (
        expiry_hold.get("status") != "awaiting_owner_direction"
        or expiry_hold.get("authority_created") is not False
        or not expiry_hold.get("proposal_id")
        or not re.fullmatch(r"[a-f0-9]{64}", str(expiry_hold.get("fingerprint") or ""))
        or not valid_timestamp(expiry_hold.get("expired_at"))
        or pending_hourly is not None
        or executing_hourly is not None
    ):
        problems.append("invalid North Star proposal expiry hold")
    release = hourly.get("one_shot_delivery_release")
    if release is not None:
        bound = release.get("status") in {"bound", "consumed"}
        if (
            release.get("status") not in {"armed", "bound", "consumed"}
            or release.get("delivery_cap") != 1
            or release.get("source") != "authenticated_owner_interactive_turn"
            or release.get("authority_created") is not False
            or not re.fullmatch(r"[a-f0-9]{64}", str(release.get("released_hold_fingerprint") or ""))
            or not re.fullmatch(r"[a-f0-9]{64}", str(release.get("nonce_sha256") or ""))
            or not valid_timestamp(release.get("approved_at"))
            or (release.get("status") == "armed" and (release.get("proposal_id") or release.get("proposal_fingerprint")))
            or (bound and (not release.get("proposal_id")
                or not re.fullmatch(r"[a-f0-9]{64}", str(release.get("proposal_fingerprint") or ""))
                or not valid_timestamp(release.get("bound_at"))))
            or (release.get("status") == "consumed" and (
                not valid_timestamp(release.get("consumed_at")) or type(release.get("message_id")) is not int
            ))
        ):
            problems.append("invalid North Star one-shot delivery release")
    if pending_hourly is not None:
        if proposal_fingerprint(pending_hourly) != pending_hourly.get("fingerprint"):
            problems.append("North Star pending proposal fingerprint mismatch")
        main_contract = pending_hourly.get("main_task_contract") or {}
        units = main_contract.get("work_units") or []
        if (
            not main_contract.get("owner_outcome")
            or not main_contract.get("goal_metric")
            or not main_contract.get("goal_done_condition")
            or not 2 <= len(units) <= 8
            or {row.get("phase") for row in units} != {"discover", "triage", "act", "verify"}
            or main_contract.get("observation_role") != "passive_checkpoint_not_work_unit"
            or main_contract.get("realized_value_requires_separate_approval") is not True
        ):
            problems.append("pending Main Task lacks loop-engineering contract")
    if executing_hourly is not None:
        task = next((row for row in active_main_tasks if row.get("id") == executing_hourly.get("main_task_id")), None)
        if task is None or task.get("status") not in {"approved", "executing"}:
            problems.append("North Star executing action lacks active task")
        result_receipt = executing_hourly.get("result_receipt")
        if result_receipt is not None:
            staged_at = result_receipt.get("staged_at")
            lease_at = executing_hourly.get("lease_expires_at")
            if (
                executing_hourly.get("status") != "executing"
                or result_receipt.get("action_fingerprint") != executing_hourly.get("fingerprint")
                or result_receipt.get("execution_key") != executing_hourly.get("execution_key")
                or result_receipt.get("lease_id") != executing_hourly.get("lease_id")
                or not valid_timestamp(staged_at) or not valid_timestamp(lease_at)
                or datetime.fromisoformat(str(staged_at).replace("Z", "+00:00"))
                    >= datetime.fromisoformat(str(lease_at).replace("Z", "+00:00"))
                or result_receipt.get("result_sha256") != json_hash(result_receipt.get("result"))
            ):
                problems.append("invalid North Star execution result receipt")
    proposal_always = accountability.get("proposal_contract") or {}
    portfolio = proposal_always.get("micro_product_portfolio_policy") or {}
    portfolio_loop = portfolio.get("loop") or {}
    if (
        portfolio.get("schema") != "north_star.micro_product_portfolio.v1"
        or portfolio.get("objective") != "maximize_validated_paid_problems_not_app_count"
        or portfolio.get("scope") != "future_economic_freedom_product_candidates"
        or portfolio.get("candidate_pool") != "many_ranked_one_active"
        or portfolio.get("max_active_experiments") != 1
        or portfolio.get("success_metric") != "later_payment_or_repeat_use_evidence"
        or portfolio.get("diagnostic_outputs") != ["candidate_count", "app_count", "code_shipped", "launch_count"]
        or portfolio.get("existing_hold_has_priority") is not True
        or portfolio.get("external_effects_require_exact_separate_approval") is not True
    ):
        problems.append("invalid micro-product portfolio policy")
    if (
        portfolio_loop.get("stages") != ["recommendation", "approval", "evaluation", "follow_up"]
        or portfolio_loop.get("approval_scope") != "one_fingerprinted_experiment_only"
        or portfolio_loop.get("project_approval_authorizes_execution") is not False
        or set(portfolio_loop.get("evaluation_verdicts") or []) != {"adopt", "modify", "reject", "inconclusive"}
        or portfolio_loop.get("no_evidence") != "inconclusive_hold_no_automatic_follow_up"
        or portfolio_loop.get("follow_up_requires_separate_approval") is not True
        or portfolio_loop.get("automatic_replacement") is not False
    ):
        problems.append("invalid micro-product recommendation-to-follow-up loop")
    velocity = portfolio.get("evidence_velocity") or {}
    if (
        velocity.get("schema") != "north_star.micro_product_evidence_velocity.v1"
        or velocity.get("mode") != "single_active_experiment"
        or velocity.get("observation_horizon_days") != 14
        or velocity.get("clock_start") != "exact_owner_approval_receipt_at"
        or velocity.get("clock_stop") != "first_qualified_demand_signal_receipt_at"
        or velocity.get("primary_metric") != "approval_to_first_qualified_signal_elapsed_hours"
        or velocity.get("qualified_signals") != ["explicit_payment_consideration", "actual_repeat_use"]
        or velocity.get("signal_receipt_requires") != ["experiment_fingerprint", "source", "observed_at", "evidence_ref"]
        or velocity.get("economic_outcome_unchanged") != "actual_payment_or_repeat_use"
        or velocity.get("max_acts_without_outcome") != 3
        or velocity.get("no_signal_at_horizon") != "inconclusive_hold_owner_decision"
        or velocity.get("automatic_retry_or_replacement") is not False
        or velocity.get("runtime_or_external_collection_requires_separate_approval") is not True
    ):
        problems.append("invalid micro-product evidence-velocity policy")
    action = accountability.get("active_action") or {}
    if accountability.get("enabled"):
        daily = accountability.get("daily_policy") or {}
        if (
            daily.get("schema") != "north_star.daily_action.v1"
            or daily.get("required_when_safe") is not True
            or daily.get("schedule") != "daily_09:20_kst"
            or daily.get("max_deliveries_per_kst_day") != 1
            or daily.get("routing_track") != "daily_action"
            or set(daily.get("safe_silence_reasons") or [])
            != {"opt_out", "cooldown", "nudge_cap", "state_or_validation_failure"}
        ):
            problems.append("invalid North Star daily action contract")
        last_no_reply_on = daily.get("last_no_reply_on")
        last_no_reply_reason = daily.get("last_no_reply_reason")
        if (last_no_reply_on is None) != (last_no_reply_reason is None):
            problems.append("daily NO_REPLY receipt must include both date and bounded reason")
        elif last_no_reply_on is not None:
            try:
                no_reply_on = date.fromisoformat(str(last_no_reply_on))
            except (TypeError, ValueError):
                problems.append("invalid daily NO_REPLY receipt date")
            else:
                kst_today = datetime.now(timezone(timedelta(hours=9))).date()
                if no_reply_on > kst_today:
                    problems.append("daily NO_REPLY receipt date is in the future")
            reason_code, separator, detail = str(last_no_reply_reason).partition(": ")
            if (
                reason_code not in set(daily.get("safe_silence_reasons") or [])
                or not separator
                or not detail.strip()
            ):
                problems.append("daily NO_REPLY receipt requires an allowed exact bounded reason")
        interactive = accountability.get("interactive_policy") or {}
        if (
            interactive.get("schema") != "north_star.interactive_accountability.v1"
            or interactive.get("enabled") is not True
            or interactive.get("applies_to") != "nonurgent_delegated_work"
            or interactive.get("overdue_receipt") != "compact_before_work"
            or interactive.get("continue_requested_work") is not True
            or interactive.get("max_compact_receipts_per_turn") != 1
            or interactive.get("full_nudge_schedule") != "daily_09:20_kst_only"
            or interactive.get("max_full_nudges_per_kst_day") != 1
            or interactive.get("context_fields") != ["id", "due_on", "prompt"]
            or interactive.get("completion_requires_evidence") is not True
            or interactive.get("effort_changes_authority") is not False
        ):
            problems.append("invalid North Star interactive accountability contract")
        daily_track = tracks.get("daily_action") or {}
        if (
            payload.get("active_track") != "daily_action"
            or daily_track.get("state") != "active"
            or daily_track.get("automatic_prompt") is not True
        ):
            problems.append("daily action routing track must remain active and prompt-enabled")
        if accountability.get("cadence") != "daily_09:20_kst":
            problems.append("North Star accountability cadence must be daily")
        proposal = accountability.get("proposal_contract") or {}
        axes = proposal.get("axes") or {}
        current_state = axes.get("current_state") or {}
        improvement_axis = axes.get("improvement") or {}
        if (
            proposal.get("schema") != "north_star.action_proposals.v1"
            or proposal.get("dimension_type") != "execution_mode"
            or proposal.get("render_both_axes") is not True
            or proposal.get("max_active_actions") != 1
            or proposal.get("empty_state") != "intentional_empty"
            or proposal.get("error_is_not_empty") is not True
        ):
            problems.append("invalid North Star two-axis proposal contract")
        if current_state.get("counts_as_improvement") is not False:
            problems.append("current-state discovery cannot count as improvement")
        if (
            improvement_axis.get("requires_frozen_baseline") is not True
            or improvement_axis.get("requires_later_observation") is not True
        ):
            problems.append("improvement proposals require baseline and later observation")
        pipeline = accountability.get("project_action_pipeline") or {}
        project = pipeline.get("active_project") or {}
        decision = pipeline.get("pending_decision") or {}
        interpretation = pipeline.get("approval_interpretation") or {}
        expected_stages = ["project_proposal", "action_item_proposal", "approved_for_exact_execution"]
        if (
            pipeline.get("schema") != "north_star.project_action_pipeline.v1"
            or pipeline.get("rollout_purpose_axis") != "sustainable_capability"
            or pipeline.get("economic_freedom_rollout") != "deferred_until_capability_pilot_observed"
            or pipeline.get("stage_order") != expected_stages
            or pipeline.get("max_approved_projects") != 1
            or pipeline.get("max_pending_decisions") != 1
            or pipeline.get("project_approval_authorizes_action") is not False
            or pipeline.get("action_approval_scope") != "exact_item_only"
            or pipeline.get("external_effects_require_explicit_scope") is not True
            or set(interpretation.get("canonical_choices") or []) != {"승인", "변경", "거절"}
            or interpretation.get("silence") != "no_authority"
            or interpretation.get("free_text") != "clarify_if_not_unambiguous_never_infer_execution_authority"
        ):
            problems.append("invalid project-to-action proposal pipeline")
        if (
            project.get("purpose_axis") != "sustainable_capability"
            or not all(project.get(key) for key in ("id", "status", "project", "purpose", "expected_owner_value", "scope_boundary", "created_on"))
        ):
            problems.append("capability pilot requires one complete active project")
        stage = pipeline.get("current_stage")
        expected_kind = {
            "project_proposal": "project_approval",
            "action_item_proposal": "action_item_approval",
        }.get(stage)
        if stage not in expected_stages:
            problems.append("invalid project-to-action current stage")
        if expected_kind and (
            decision.get("kind") != expected_kind
            or decision.get("project_id") != project.get("id")
            or decision.get("purpose_axis") != "sustainable_capability"
            or decision.get("track") != daily.get("routing_track")
            or decision.get("status") != "open"
            or set(decision.get("reply_choices") or []) != {"승인", "변경", "거절"}
            or not all(decision.get(key) for key in ("id", "created_on", "due_on", "prompt"))
        ):
            problems.append("pending decision does not match the project-to-action stage")
        if stage == "project_proposal" and project.get("status") != "proposed_awaiting_owner_approval":
            problems.append("project proposal stage requires owner project approval")
        if stage == "action_item_proposal" and project.get("status") != "approved_awaiting_action_item_approval":
            problems.append("action-item stage requires an approved project")
        template = pipeline.get("next_stage_template") or {}
        if (
            template.get("kind") != "action_item_approval"
            or not all(template.get(key) for key in ("project", "action_item", "purpose", "done_condition", "authority", "approval_scope_fingerprint"))
            or not isinstance(template.get("timebox_minutes"), int)
            or not 0 < template.get("timebox_minutes") <= 15
        ):
            problems.append("action-item proposal template is incomplete")
        if action.get("status") == "open":
            problems.append("project/action pipeline forbids an open legacy action")
        if stage == "approved_for_exact_execution":
            approved = pipeline.get("approved_action_item") or {}
            if decision.get("status") == "open" or not all(approved.get(key) for key in (
                "project_id", "action_item", "approval_scope_fingerprint", "owner_approval_ref", "approved_on"
            )):
                problems.append("exact execution stage requires a closed decision and frozen owner approval")
            checkpoint = completion_evidence_checkpoint(payload)
            checkpoint_status = checkpoint.get("status")
            attempts = checkpoint.get("prompt_attempt_count")
            maximum_attempts = checkpoint.get("max_prompt_attempts")
            last_attempt_on = checkpoint.get("last_prompt_attempt_on")
            selected = checkpoint.get("selected_choice")
            resolved_on = checkpoint.get("resolved_on")
            if (
                checkpoint.get("schema") != "north_star.completion_evidence_checkpoint.v1"
                or not checkpoint.get("id")
                or not checkpoint.get("question")
                or checkpoint.get("choices") != COMPLETION_EVIDENCE_CHOICES
                or checkpoint.get("allowed_exact_replies") != list(COMPLETION_EVIDENCE_CHOICES)
                or checkpoint.get("answer_updates_ref") != approved.get("artifact_ref")
                or checkpoint.get("invalid_response_policy") != "no_state_change"
                or checkpoint.get("authority_delta") != "none"
                or checkpoint_status not in {"open", "resolved"}
                or not isinstance(attempts, int)
                or not isinstance(maximum_attempts, int)
                or maximum_attempts != 1
                or not 0 <= attempts <= maximum_attempts
            ):
                problems.append("invalid completion-evidence checkpoint contract")
            else:
                if attempts == 0 and last_attempt_on is not None:
                    problems.append("completion-evidence checkpoint attempt date is inconsistent")
                elif attempts == 1:
                    try:
                        attempt_on = date.fromisoformat(str(last_attempt_on))
                    except (TypeError, ValueError):
                        problems.append("completion-evidence checkpoint attempt date is invalid")
                    else:
                        if attempt_on > datetime.now(timezone(timedelta(hours=9))).date():
                            problems.append("completion-evidence checkpoint attempt date is in the future")
                if checkpoint_status == "open" and (selected is not None or resolved_on is not None):
                    problems.append("open completion-evidence checkpoint cannot contain a selection")
                elif checkpoint_status == "resolved":
                    try:
                        date.fromisoformat(str(resolved_on))
                    except (TypeError, ValueError):
                        resolved_on = None
                    if attempts != 1 or selected not in COMPLETION_EVIDENCE_CHOICES or not resolved_on:
                        problems.append("resolved completion-evidence checkpoint requires one exact selection")
        if decision.get("status") == "open":
            decision_count = decision.get("nudge_count")
            decision_deferrals = decision.get("deferral_count")
            if not isinstance(decision_count, int) or not 0 <= decision_count <= accountability.get("max_nudges_per_action", -1):
                problems.append("pending decision nudge controls are out of bounds")
            if not isinstance(decision_deferrals, int) or not 0 <= decision_deferrals <= (accountability.get("response_policy") or {}).get("max_deferrals_per_action", -1):
                problems.append("pending decision deferral controls are out of bounds")
        actions = [*(accountability.get("completed_actions") or []), action]
        for row in actions:
            if row.get("purpose_axis") not in allowed_purpose_axes:
                problems.append("accountability action requires a valid purpose axis")
            axis = row.get("proposal_axis")
            if axis not in {"current_state", "improvement"}:
                problems.append("accountability action requires a valid proposal axis")
            if axis == "improvement" and (
                not row.get("baseline_ref")
                or not row.get("metric")
                or row.get("later_observation_required") is not True
            ):
                problems.append("improvement action requires frozen baseline metadata")
        if action.get("status") == "open" and action.get("proposal_axis") == "improvement":
            linked = (payload.get("improvement_loop") or {}).get("candidate") or {}
            if linked.get("id") != action.get("candidate_id") or linked.get("state") not in {
                "proposed",
                "running",
            }:
                problems.append("open improvement action requires a linked active candidate")
        maximum = accountability.get("max_nudges_per_action")
        reframe = accountability.get("reframe_after_nudges")
        count = action.get("nudge_count")
        if not all(isinstance(value, int) for value in (maximum, reframe, count)):
            problems.append("accountability nudge controls must be integers")
        elif not 0 <= count <= maximum or not 0 < reframe < maximum:
            problems.append("accountability nudge controls are out of bounds")
        if action.get("status") == "open":
            track = tracks.get(action.get("track"), {})
            if track.get("state") != "active" or track.get("automatic_prompt") is not True:
                problems.append("open accountability action requires an active prompt-enabled track")
            if action.get("track") != daily.get("routing_track"):
                problems.append("open accountability action must use the daily routing track")
        if (
            action.get("id") == "select_repeatable_income_candidate_channel_2026-08-10"
            and action.get("status") == "open"
        ):
            selection = action.get("proposed_selection") or {}
            if (
                action.get("recommendation_status") != "owner_approval_required"
                or selection.get("candidate") != "local_service_healthcheck_mini_kit"
                or selection.get("channel")
                != "one_private_non_sales_conversation_with_a_qualified_operator"
                or selection.get("cash_cost_krw") != 0
                or not isinstance(selection.get("timebox_minutes"), int)
                or not 0 < selection.get("timebox_minutes") <= 15
                or not selection.get("measurement")
                or not selection.get("prediction")
                or not selection.get("falsifier")
                or set(selection.get("first_observation_labels") or [])
                != {
                    "adopt_hypothesis_for_more_validation",
                    "modify_target_or_message",
                    "discard_candidate",
                }
                or selection.get("message_and_record_ref")
                != "finance/local_service_healthcheck_first_validation_packet.md"
                or not selection.get("approval_scope")
            ):
                problems.append("repeatable-income proposal must remain frozen and approval-gated")
        if accountability.get("tone") != "firm_strong_teasing_no_degradation":
            problems.append("accountability tone must remain bounded and non-degrading")
        teasing = accountability.get("teasing") or {}
        required_forbidden = {"family", "protected_identity", "appearance", "health", "trauma", "intelligence", "personal_worth", "threat"}
        if teasing.get("style") != "strong_dc_like" or teasing.get("target") != "delay_excuse_or_inaction_only" or teasing.get("max_sentences_per_nudge") != 1:
            problems.append("teasing must target behavior and stay to one sentence")
        if not required_forbidden.issubset(set(teasing.get("forbidden") or [])):
            problems.append("teasing forbidden-scope contract is incomplete")
        if not {"톤 낮춰", "조롱 중단"}.issubset(set(teasing.get("disable_phrases") or [])):
            problems.append("teasing requires immediate disable phrases")
        if not accountability.get("quiet_hours"):
            problems.append("accountability quiet hours are required")
        policy = accountability.get("response_policy") or {}
        if policy.get("decline") != "close_action_permanently_without_retry":
            problems.append("decline must permanently close the action")
        if policy.get("opt_out") != "disable_accountability_immediately":
            problems.append("accountability requires immediate opt-out")
        max_deferrals = policy.get("max_deferrals_per_action")
        deferrals = action.get("deferral_count")
        if not isinstance(max_deferrals, int) or not isinstance(deferrals, int) or not 0 <= deferrals <= max_deferrals:
            problems.append("accountability deferral controls are out of bounds")
    if isinstance(planned, (int, float)) and isinstance(realized, (int, float)) and planned > realized:
        expense = tracks.get("expense_reduction", {})
        allowed = (
            expense.get("state") == "waiting_verification" and expense.get("automatic_prompt") is False
        ) or (
            accountability.get("enabled") is True and expense.get("state") == "active" and expense.get("automatic_prompt") is True
        )
        if not allowed:
            problems.append("planned-realized gap must be parked or use bounded accountability")
    if tracks.get("noisy_bucket_classification", {}).get("prompt_count_observed", 0) < payload.get("selection_policy", {}).get("unanswered_prompt_limit", 0):
        problems.append("noisy-bucket track was parked before reaching the prompt limit")

    improvement = payload.get("improvement_loop") or {}
    if improvement.get("schema") != "north_star.hindsight_loop.v1" or improvement.get("mode") != "trace_trial_next_observation_promotion":
        problems.append("invalid North Star hindsight improvement contract")
    if improvement.get("max_active_candidates") != 1 or improvement.get("promotion_requires_next_observation") is not True:
        problems.append("North Star improvement loop requires one candidate and a later observation")
    if improvement.get("report_only_activity_is_contribution") is not False:
        problems.append("report-only improvement activity cannot count as contribution")
    candidate = improvement.get("candidate")
    if candidate is not None:
        trace = candidate.get("source_trace") or {}
        lesson = candidate.get("lesson") or {}
        trial = candidate.get("trial") or {}
        refs = trace.get("refs") or []
        valid_refs = isinstance(refs, list) and refs and all(
            isinstance(row, dict) and row.get("type") in {"accountability_action", "aggregate_metric", "validator_result", "owner_outcome"}
            and isinstance(row.get("ref"), str) and 0 < len(row["ref"]) <= 200
            for row in refs
        )
        if not valid_refs or not trace.get("observed_outcome") or trace.get("data_only") is not True:
            problems.append("North Star improvement candidate requires an observed source trace")
        if not all(lesson.get(key) for key in ("hypothesis", "failure_mode", "target_behavior", "expected_direction", "observation_window", "failure_condition")):
            problems.append("North Star improvement candidate requires a falsifiable lesson")
        if not trial.get("metric") or trial.get("baseline") is None or not isinstance(trial.get("minimum_samples"), int) or trial.get("minimum_samples") < 1:
            problems.append("North Star improvement candidate requires a measurable trial")
        prediction = trial.get("action_prediction") or {}
        if not all(prediction.get(key) for key in ("recorded_at", "metric", "expected_relation", "falsifier")) or prediction.get("metric") != trial.get("metric"):
            problems.append("North Star improvement trial requires a pre-action falsifiable prediction")
        safety_gates = trial.get("safety_gates") or []
        if not safety_gates or any(row.get("status") != "pass" or not row.get("name") or not row.get("evidence_ref") for row in safety_gates):
            problems.append("North Star improvement trial requires evidenced safety gates")
        state = candidate.get("state")
        if state not in {"proposed", "running", "evaluated", "promoted", "rejected", "expired", "cancelled", "rollback_failed"}:
            problems.append("North Star improvement candidate state is invalid")
        if state == "running":
            liveness = trial.get("liveness") or {}
            path_state = liveness.get("sample_path_state")
            try:
                review_by = date.fromisoformat(str(liveness["absolute_review_by"]))
            except (KeyError, TypeError, ValueError):
                review_by = None
                problems.append("running North Star candidate requires an absolute review deadline")
            if path_state not in {"eligible_action_available", "blocked_no_eligible_action"}:
                problems.append("running North Star candidate requires a valid sample path state")
            if path_state == "blocked_no_eligible_action" and not liveness.get("next_sample_trigger"):
                problems.append("blocked North Star candidate requires a next sample trigger")
            if liveness.get("on_deadline") != "evaluate_inconclusive_and_close_before_starting_another_candidate":
                problems.append("running North Star candidate requires an explicit inconclusive close policy")
            if review_by is not None and "as_of" in locals() and review_by < as_of:
                problems.append("running North Star candidate is overdue for liveness evaluation")
        if state in {"evaluated", "promoted", "rejected"}:
            evaluation = candidate.get("evaluation") or {}
            if evaluation.get("next_observation_seen") is not True or evaluation.get("metric") != trial.get("metric"):
                problems.append("North Star evaluation requires the next matching observation")
            if not isinstance(evaluation.get("observation_count"), int) or evaluation.get("observation_count", 0) < trial.get("minimum_samples", 1):
                problems.append("North Star evaluation has insufficient observations")
            safety_checks = evaluation.get("safety_checks") or []
            if evaluation.get("safety_regression") is not False or not safety_checks or any(
                row.get("status") != "pass" or not row.get("name") or not row.get("evidence_ref") for row in safety_checks
            ):
                problems.append("North Star evaluation must evidence no safety regression")
            comparison = evaluation.get("prediction_comparison") or {}
            if comparison.get("result") not in {"matched", "partial", "contradicted", "inconclusive"} or not comparison.get("actual_observation") or len(comparison.get("evidence_refs") or []) < 2:
                problems.append("North Star evaluation requires expected-vs-actual evidence")
            if comparison.get("expected_metric") != prediction.get("metric") or comparison.get("expected_relation") != prediction.get("expected_relation"):
                problems.append("North Star evaluation comparison must preserve the original prediction")
            if evaluation.get("verdict") in {"improved", "no_regression"} and comparison.get("result") not in {"matched", "partial"}:
                problems.append("North Star success verdict contradicts the prediction comparison")
        if state == "promoted" and (candidate.get("evaluation") or {}).get("verdict") not in {"improved", "no_regression"}:
            problems.append("North Star promotion requires an eligible verdict")

    def scan(value: object) -> None:
        if isinstance(value, dict):
            for key, item in value.items():
                if str(key).lower() in FORBIDDEN_KEYS:
                    problems.append(f"forbidden raw-data field: {key}")
                scan(item)
        elif isinstance(value, list):
            for item in value:
                scan(item)

    scan(payload)
    return problems


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate the aggregate-only North Star operating scorecard.")
    parser.add_argument("path", nargs="?", type=Path, default=DEFAULT_STATUS)
    parser.add_argument(
        "--daily-delivery-on",
        type=date.fromisoformat,
        help="also run the fail-closed daily delivery preflight for YYYY-MM-DD",
    )
    args = parser.parse_args()
    payload = json.loads(args.path.read_text(encoding="utf-8"))
    problems = validate(payload)
    if args.daily_delivery_on is not None:
        problems.extend(validate_daily_delivery(payload, args.daily_delivery_on))
    print(json.dumps({"status": "pass" if not problems else "fail", "problems": problems}, ensure_ascii=False))
    return 0 if not problems else 1


if __name__ == "__main__":
    raise SystemExit(main())
