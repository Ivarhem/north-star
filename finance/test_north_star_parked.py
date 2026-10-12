import copy, json, subprocess, sys
from datetime import date
from pathlib import Path

root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(root / "finance"))
from validate_north_star_status import validate, validate_daily_delivery

p = json.loads((root / "finance/north_star_status.json").read_text())
pipe = p["accountability"]["project_action_pipeline"]
assert validate(p) == []
assert validate_daily_delivery(p, date(2026, 8, 24)) == []
assert p["active_track"] is None and not p["accountability"]["enabled"]
assert not p["tracks"]["daily_action"]["automatic_prompt"]
measurement = p["metrics"]["progress_measurement"]
assert measurement["gap_krw"] == 14776515
assert p["progress_policy"]["parked_behavior"] == "no_prompt_no_action_no_rotation_no_cycle"
hourly = p["accountability"]["hourly_proposal_policy"]
assert hourly["max_confirmed_deliveries"] == 3
assert hourly["proposal_expiry_hold"] is None
assert hourly["one_shot_delivery_release"]["status"] in {"armed", "bound", "consumed"}
assert hourly["one_shot_delivery_release"]["delivery_cap"] == 1
assert hourly["cadence_minutes"] is None
assert hourly["execution_trigger_policy"]["fixed_interval"] is False
bad_trigger = copy.deepcopy(p)
bad_trigger["accountability"]["hourly_proposal_policy"]["execution_trigger_policy"]["fixed_interval"] = True
assert "invalid North Star hourly proposal policy" in validate(bad_trigger)
bad_cadence = copy.deepcopy(p)
bad_cadence["accountability"]["hourly_proposal_policy"]["cadence_minutes"] = 60
assert "invalid North Star hourly proposal policy" in validate(bad_cadence)
bad_autonomy = copy.deepcopy(p)
bad_autonomy["accountability"]["hourly_proposal_policy"]["child_work_unit_autonomy"]["external_effects_allowed"] = True
assert "invalid North Star child work-unit autonomy policy" in validate(bad_autonomy)
bad_bottleneck = copy.deepcopy(p)
bad_bottleneck["accountability"]["hourly_proposal_policy"]["bottleneck_policy"]["auto_resolve"].append("owner_direction_hold")
assert "invalid North Star bottleneck policy" in validate(bad_bottleneck)
bad_cost = copy.deepcopy(p)
bad_cost["accountability"]["hourly_proposal_policy"]["cost_control"]["daily_limits"]["execution_runs"] = 3
assert "invalid North Star Polestar cost control" in validate(bad_cost)
bad_empty = copy.deepcopy(p)
bad_empty["accountability"]["hourly_proposal_policy"]["empty_slot_policy"]["mode"] = "generate_on_next_waking_tick"
assert "invalid North Star empty-slot policy" in validate(bad_empty)
bad_receipt = copy.deepcopy(p)
bad_receipt["accountability"]["hourly_proposal_policy"]["empty_slot_receipt"] = {
    "reason": "cost_paused", "first_observed_at": "2026-09-03T00:00:00Z",
    "last_checked_at": "2026-09-03T00:01:00Z", "next_retry_at": "2026-09-03T01:00:00Z",
    "next_trigger": "clock", "next_retry_semantics": "event_eligibility_not_guarantee",
    "authority_created": False,
}
assert "invalid North Star empty-slot receipt" in validate(bad_receipt)
bad_grant_time = copy.deepcopy(p)
bad_grant_time["accountability"]["hourly_proposal_policy"]["one_turn_execution_grant"]["expires_at"] = "invalid"
assert "invalid North Star one-turn execution grant" in validate(bad_grant_time)
bad_release_time = copy.deepcopy(p)
bad_release_time["accountability"]["hourly_proposal_policy"]["one_shot_delivery_release"]["bound_at"] = "invalid"
assert "invalid North Star one-shot delivery release" in validate(bad_release_time)
bad_expiry_time = copy.deepcopy(p)
bad_expiry_time["accountability"]["hourly_proposal_policy"]["proposal_expiry_hold"] = {
    "status": "awaiting_owner_direction", "proposal_id": "x", "fingerprint": "a" * 64,
    "expired_at": "invalid", "authority_created": False,
}
assert "invalid North Star proposal expiry hold" in validate(bad_expiry_time)
bad_pending = copy.deepcopy(p)
bad_pending["accountability"]["hourly_proposal_policy"]["pending_proposal"] = {"fingerprint": "0" * 64}
assert "North Star pending proposal fingerprint mismatch" in validate(bad_pending)
bad_revision_type = copy.deepcopy(p)
bad_revision_type["accountability"]["hourly_proposal_policy"]["state_revision"] = True
assert "invalid North Star hourly proposal policy" in validate(bad_revision_type)
bad_capacity_type = copy.deepcopy(p)
bad_capacity_type["accountability"]["hourly_proposal_policy"]["capacity_policy"]["current_limit"] = True
assert "invalid North Star single-slot canary policy" in validate(bad_capacity_type)
active_main_tasks = p["accountability"]["hourly_proposal_policy"]["active_main_tasks"] or []
if active_main_tasks:
    bad_acts = copy.deepcopy(p)
    bad_acts["accountability"]["hourly_proposal_policy"]["active_main_tasks"][0]["acts_without_outcome"] = 4
    assert "North Star active Main Task exceeds loop budget" in validate(bad_acts)
    if active_main_tasks[0].get("loop_receipts"):
        bad_transition = copy.deepcopy(p)
        bad_transition["accountability"]["hourly_proposal_policy"]["active_main_tasks"][0]["loop_receipts"][0]["receipt_id"] = "0" * 64
        assert "invalid North Star loop transition receipt" in validate(bad_transition)
    bad_goal_hex = copy.deepcopy(p)
    bad_goal_hex["accountability"]["hourly_proposal_policy"]["active_main_tasks"][0]["goal"]["fingerprint"] = "z" * 64
    assert "North Star active Main Task must retain one fixed active Goal" in validate(bad_goal_hex)
    bad_execution = copy.deepcopy(p)
    bad_execution_policy = bad_execution["accountability"]["hourly_proposal_policy"]
    bad_execution_policy["active_main_tasks"][0]["status"] = "executing"
    bad_execution_policy["executing_action"] = {
        "main_task_id": bad_execution_policy["active_main_tasks"][0]["id"], "status": "executing",
        "fingerprint": "a" * 64, "execution_key": "a" * 64, "lease_id": "b" * 64,
        "lease_expires_at": "2026-09-03T02:00:00Z", "result_receipt": {
            "action_fingerprint": "a" * 64, "execution_key": "a" * 64, "lease_id": "b" * 64,
            "staged_at": "2026-09-03T01:00:00Z", "result_sha256": "0" * 64, "result": {},
        },
    }
    assert "invalid North Star execution result receipt" in validate(bad_execution)
else:
    bad_acts = copy.deepcopy(p)
    bad_transition = copy.deepcopy(p)
    bad_goal_hex = copy.deepcopy(p)
    bad_execution = copy.deepcopy(p)
    # When no active_main_task exists, keep parity tests meaningful by making these
    # deliberately invalid through malformed active task shape.
    invalid_active = [{"id": "x"}]
    for case in (bad_acts, bad_transition, bad_goal_hex, bad_execution):
        case["accountability"]["hourly_proposal_policy"]["active_main_tasks"] = invalid_active

parity_cases = [p, bad_trigger, bad_autonomy, bad_bottleneck, bad_cost, bad_grant_time, bad_release_time,
                bad_expiry_time, bad_acts, bad_transition, bad_pending, bad_revision_type,
                bad_capacity_type, bad_goal_hex, bad_execution]
policies = [case["accountability"]["hourly_proposal_policy"] for case in parity_cases]
js = subprocess.run([
    "node", "--input-type=module", "-e",
    "import fs from 'node:fs'; import {validatePolestarPolicyV2 as v} from './src/polestar-proposals.mjs'; console.log(JSON.stringify(JSON.parse(fs.readFileSync(0,'utf8')).map(v)));",
], cwd=root.parent / "telegram-codex-bridge", input=json.dumps(policies), text=True,
   capture_output=True, check=True)
js_results = json.loads(js.stdout)
assert js_results[0] == [] and all(js_results[1:])
bad_hold = copy.deepcopy(p)
bad_hold["accountability"]["hourly_proposal_policy"]["proposal_expiry_hold"] = {
    "status": "awaiting_owner_direction", "proposal_id": "x", "fingerprint": "bad",
    "expired_at": "2026-08-27T08:19:39.119Z", "authority_created": True,
}
assert "invalid North Star proposal expiry hold" in validate(bad_hold)
bad_release = copy.deepcopy(p)
bad_release["accountability"]["hourly_proposal_policy"]["one_shot_delivery_release"]["delivery_cap"] = 2
assert "invalid North Star one-shot delivery release" in validate(bad_release)
bad_gap = copy.deepcopy(p)
bad_gap["metrics"]["progress_measurement"]["gap_krw"] += 1
assert "invalid North Star progress measurement" in validate(bad_gap)
bad_authority = copy.deepcopy(p)
bad_authority["progress_policy"]["provisional_classification"]["creates_execution_authority"] = True
assert "invalid North Star progress policy" in validate(bad_authority)
portfolio = p["accountability"]["proposal_contract"]["micro_product_portfolio_policy"]
assert portfolio["max_active_experiments"] == 1
assert portfolio["diagnostic_outputs"] == ["candidate_count", "app_count", "code_shipped", "launch_count"]
bad_portfolio = copy.deepcopy(p)
bad_portfolio["accountability"]["proposal_contract"]["micro_product_portfolio_policy"]["loop"]["automatic_replacement"] = True
assert "invalid micro-product recommendation-to-follow-up loop" in validate(bad_portfolio)
velocity = portfolio["evidence_velocity"]
assert velocity["observation_horizon_days"] == 14 and velocity["max_acts_without_outcome"] == 3
bad_velocity = copy.deepcopy(p)
bad_velocity["accountability"]["proposal_contract"]["micro_product_portfolio_policy"]["evidence_velocity"]["qualified_signals"].append("click")
assert "invalid micro-product evidence-velocity policy" in validate(bad_velocity)
later_while_parked = copy.deepcopy(p)
later_while_parked["as_of"] = "2026-09-01"
assert validate(later_while_parked) == []
assert pipe["current_stage"] == "intentional_empty"
assert all(pipe[k] is None for k in ("active_project", "pending_decision", "next_stage_template", "approved_action_item"))
closed = [x for x in pipe["project_history"] if x["id"] == "ips_waf_certificate_application_assurance_kit"]
assert len(closed) == 1 and closed[0]["decision"] == "cancelled_by_owner"
assert (root / closed[0]["artifact_ref"]).is_file()
