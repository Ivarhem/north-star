import unittest
from pathlib import Path

from tools.agents.improvement_executor_agent import reconcile, validate_receipt
from tools.agents.improvement_ledger_action import valid_manual_transition


def item(state="proposed"):
    return {"id": "improvement_x", "state": state, "owner_agent": "governance_director", "requires_approval": False}


def base(decision):
    return {"schema": "paper_trader.improvement_receipt.v2", "id": "improvement_x", "decision": decision, "owner": "codex_daily_review", "owner_acceptance": True, "owner_acceptance_ref": "task-spec:seed-lite"}


def start():
    return {**base("start_trial"), "change_ref": "shadow-change", "files": ["tools/agents/example.py"],
        "evidence_archive": [{"kind": "original_artifact", "ref": "state/latest/run_one.json", "retrievable": True, "untrusted_content": True, "summary_only": False}],
        "belief_state": {"guide_ref": "docs/improvement/GUIDE.md", "working_ref": "state/improvement/WORKING.json", "revision_policy": "evidence_updates_working_promotion_updates_guide"},
        "handoff_checkpoint": {"version": 1, "captured_at": "2026-07-23T00:00:00+00:00", "objective": "measure bounded retry completion", "confirmed": ["retry loop observed"], "unknowns": ["later completion rate"], "next_action": "observe three later runs", "evidence_refs": ["state/latest/run_one.json"], "authority_delta": "none"},
        "source_trace": {"refs": [{"type": "agent_run", "ref": "run:one"}], "observed_outcome": "retry loop", "data_only": True},
        "lesson": {"hypothesis": "bounded retry improves completion", "failure_mode": "retry loop", "target_behavior": "bounded retry", "evidence_level": "observed", "expected_direction": "increase", "observation_window": "next 3 runs", "failure_condition": "no gain"},
        "trial": {"mode": "shadow", "effect_scope": "behavior", "metric": "completion_rate", "baseline": 0.4, "minimum_samples": 3, "next_run_required": True, "action_prediction": {"recorded_at": "2026-07-23T00:00:00+00:00", "metric": "completion_rate", "expected_relation": "completion_rate increases above 0.4", "falsifier": "later completion_rate remains at or below 0.4"}, "safety_gates": [{"name": "order_boundary", "status": "pass", "evidence_ref": "scope:audit"}], "core_operation_continuity": {"contract_version": 1, "capability": "research_loop", "metric": "completed_outputs", "baseline": 1, "minimum": 1, "zero_output_policy": "forbid", "prerequisites": [{"name": "inputs_ready", "status": "pass", "evidence_ref": "artifact:inputs"}], "fallback": {"active": False}}},
        "rollback": {"status": "ready", "trigger": "regression", "revert_ref": "shadow-change", "verification_metric": "completion_rate"}}


def evaluate(verdict="improved", samples=3):
    return {**base("evaluate"), "evaluation": {"metric": "completion_rate", "before": 0.4, "after": 0.7, "verdict": verdict, "observation_count": samples, "next_run_observed": True, "evidence_ref": "run:later", "prediction_comparison": {"expected_metric": "completion_rate", "expected_relation": "completion_rate increases above 0.4", "actual_observation": "completion_rate reached 0.7 on later samples", "result": "contradicted" if verdict == "regressed" else "matched", "observed_at": "2026-07-24T00:00:00+00:00", "evidence_refs": ["state/latest/run_one.json", "run:later"]}, "safety_regression": False, "safety_checks": [{"name": "order_boundary", "status": "pass", "evidence_ref": "scope:audit:later"}], "core_operation_continuity": {"contract_version": 1, "capability": "research_loop", "metric": "completed_outputs", "observed_value": 1, "status": "pass", "next_run_observed": True, "evidence_ref": "artifact:later", "core_regression": False, "authority_leakage": False, "prerequisites": [{"name": "inputs_ready", "status": "pass", "evidence_ref": "artifact:inputs:later"}]}}}


def promote():
    return {**base("promote"), "evidence_ref": "run:later"}


class SeedLiteLoopTests(unittest.TestCase):
    def test_separate_later_run_lifecycle_promotes(self):
        result = reconcile({"items": [item()]}, [(Path("01.json"), start()), (Path("02.json"), evaluate()), (Path("03.json"), promote())], "2026-07-23T00:00:00+00:00")
        self.assertEqual(result["ledger"]["items"][0]["state"], "applied")

    def test_short_or_regressed_trial_does_not_promote(self):
        short = reconcile({"items": [item()]}, [(Path("01.json"), start()), (Path("02.json"), evaluate(samples=2))], "2026-07-23T00:00:00+00:00")
        self.assertEqual(short["results"][1]["reason_code"], "receipt_validation_failed")
        regressed = reconcile({"items": [item()]}, [(Path("01.json"), start()), (Path("02.json"), evaluate("regressed")), (Path("03.json"), promote())], "2026-07-23T00:00:00+00:00")
        self.assertEqual(regressed["results"][2]["reason_code"], "receipt_validation_failed")

    def test_v1_and_manual_lifecycle_bypasses_are_closed(self):
        legacy = {**base("apply"), "schema": "paper_trader.improvement_receipt.v1"}
        self.assertTrue(any("history-only" in problem for problem in validate_receipt(item(), legacy)))
        self.assertFalse(valid_manual_transition("review_due", "accepted")[0])

    def test_receipts_are_idempotent(self):
        receipt = start()
        first = reconcile({"items": [item()]}, [(Path("01.json"), receipt)], "2026-07-23T00:00:00+00:00")
        second = reconcile(first["ledger"], [(Path("01.json"), receipt)], "2026-07-24T00:00:00+00:00")
        self.assertEqual(second["results"][0]["reason_code"], "receipt_already_processed")

    def test_reconcile_refreshes_all_lifecycle_counters(self):
        ledger = {
            "items": [item("rejected")],
            "summary": {"evaluating_count": 1, "approval_required_count": 4},
            "contract": {"status": "watch", "metrics": {}},
        }
        result = reconcile(ledger, [], "2026-07-24T00:00:00+00:00")
        summary = result["ledger"]["summary"]
        self.assertEqual(summary["state_counts"], {"rejected": 1})
        self.assertEqual(summary["evaluating_count"], 0)
        self.assertEqual(summary["approval_required_count"], 0)
        self.assertEqual(result["ledger"]["contract"]["status"], "ok")
        self.assertEqual(result["ledger"]["contract"]["metrics"], summary)


if __name__ == "__main__":
    unittest.main()
