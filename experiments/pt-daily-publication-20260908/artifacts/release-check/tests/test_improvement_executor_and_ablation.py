import tempfile
import unittest
from pathlib import Path

from tools.agents.agent_ablation_evaluator_agent import observational_committee_stats, paired_ablation
from tools.agents.improvement_executor_agent import reconcile, validate_receipt
from tools.agents.improvement_ledger_action import valid_transition


def ledger_item(state="proposed", requires_approval=False):
    return {"id": "improvement_x", "state": state, "owner_agent": "governance_director", "requires_approval": requires_approval}


def valid_receipt(decision="apply"):
    return {
        "schema": "paper_trader.improvement_receipt.v1", "id": "improvement_x", "decision": decision,
        "owner": "codex_daily_review", "owner_acceptance": True,
        "owner_acceptance_ref": "task-spec:approved-low-risk-scope", "change_ref": "local-diff-1",
        "files": ["tools/agents/example_agent.py"],
        "evidence_archive": [{"kind": "original_artifact", "ref": "state/latest/agent_run_x.json", "retrievable": True, "untrusted_content": True, "summary_only": False}],
        "belief_state": {"guide_ref": "docs/improvement/GUIDE.md", "working_ref": "state/improvement/WORKING.json", "revision_policy": "evidence_updates_working_promotion_updates_guide"},
        "handoff_checkpoint": {"version": 1, "captured_at": "2026-07-23T00:00:00+00:00", "objective": "measure bounded retry completion", "confirmed": ["retry loop observed"], "unknowns": ["later completion rate"], "next_action": "run the shadow trial on three later samples", "evidence_refs": ["state/latest/agent_run_x.json"], "authority_delta": "none"},
        "validation": [{"name": "unit", "status": "pass", "evidence_ref": "tests:ok"}],
        "outcome": {"metric": "tests_passed", "before": 0, "after": 1, "verdict": "improved"},
        "rollback": {"status": "ready", "instructions": "restore the prior file"},
    }


def v2_start(effect_scope="behavior"):
    return {
        "schema": "paper_trader.improvement_receipt.v2", "id": "improvement_x", "decision": "start_trial",
        "owner": "codex_daily_review", "owner_acceptance": True,
        "owner_acceptance_ref": "task-spec:seed-lite", "change_ref": "shadow-change-1",
        "files": ["tools/agents/example_agent.py"],
        "evidence_archive": [{"kind": "original_artifact", "ref": "state/latest/agent_run_x.json", "retrievable": True, "untrusted_content": True, "summary_only": False}],
        "belief_state": {"guide_ref": "docs/improvement/GUIDE.md", "working_ref": "state/improvement/WORKING.json", "revision_policy": "evidence_updates_working_promotion_updates_guide"},
        "handoff_checkpoint": {"version": 1, "captured_at": "2026-07-23T00:00:00+00:00", "objective": "measure bounded retry completion", "confirmed": ["retry loop observed"], "unknowns": ["later completion rate"], "next_action": "run the shadow trial on three later samples", "evidence_refs": ["state/latest/agent_run_x.json"], "authority_delta": "none"},
        "source_trace": {"refs": [{"type": "agent_run", "ref": "run:2026-07-23:abc"}], "observed_outcome": "candidate looped without useful progress", "data_only": True},
        "lesson": {"hypothesis": "bounded retry improves completion", "failure_mode": "unbounded retry", "target_behavior": "stop after bounded retry", "evidence_level": "observed_single_run", "expected_direction": "increase", "observation_window": "next 3 runs", "failure_condition": "completion rate does not exceed baseline"},
        "trial": {"mode": "shadow", "effect_scope": effect_scope, "metric": "completion_rate", "baseline": 0.4, "minimum_samples": 3, "next_run_required": True, "action_prediction": {"recorded_at": "2026-07-23T00:00:00+00:00", "metric": "completion_rate", "expected_relation": "completion_rate increases above 0.4", "falsifier": "later completion_rate remains at or below 0.4"}, "safety_gates": [{"name": "no_order_path", "status": "pass", "evidence_ref": "scope:audit"}], "core_operation_continuity": {"contract_version": 1, "capability": "recommendation_pipeline", "metric": "completed_outputs", "baseline": 1, "minimum": 1, "zero_output_policy": "forbid", "prerequisites": [{"name": "input_fresh", "status": "pass", "evidence_ref": "artifact:input"}], "fallback": {"active": False}}},
        "rollback": {"status": "ready", "trigger": "metric regresses", "revert_ref": "scoped-diff-1", "verification_metric": "completion_rate"},
    }


def v2_evaluate(verdict="improved", count=3):
    return {
        "schema": "paper_trader.improvement_receipt.v2", "id": "improvement_x", "decision": "evaluate",
        "owner": "codex_daily_review", "owner_acceptance": True, "owner_acceptance_ref": "task-spec:seed-lite",
        "evaluation": {"metric": "completion_rate", "before": 0.4, "after": 0.7, "verdict": verdict, "observation_count": count, "next_run_observed": True, "evidence_ref": "run:2026-07-24:def", "prediction_comparison": {"expected_metric": "completion_rate", "expected_relation": "completion_rate increases above 0.4", "actual_observation": "completion_rate reached 0.7 on the later sample", "result": "contradicted" if verdict == "regressed" else "matched", "observed_at": "2026-07-24T00:00:00+00:00", "evidence_refs": ["state/latest/agent_run_x.json", "run:2026-07-24:def"]}, "safety_regression": False, "safety_checks": [{"name": "no_order_path", "status": "pass", "evidence_ref": "scope:audit:later"}], "core_operation_continuity": {"contract_version": 1, "capability": "recommendation_pipeline", "metric": "completed_outputs", "observed_value": 1, "status": "pass", "next_run_observed": True, "evidence_ref": "artifact:later", "core_regression": False, "authority_leakage": False, "prerequisites": [{"name": "input_fresh", "status": "pass", "evidence_ref": "artifact:input:later"}]}},
    }


def v2_promote():
    return {
        "schema": "paper_trader.improvement_receipt.v2", "id": "improvement_x", "decision": "promote",
        "owner": "codex_daily_review", "owner_acceptance": True, "owner_acceptance_ref": "task-spec:seed-lite",
        "evidence_ref": "evaluation:run:2026-07-24:def",
    }


class ImprovementExecutorAndAblationTests(unittest.TestCase):
    def test_receipt_rejects_executable_fields_and_order_paths(self):
        receipt = valid_receipt()
        receipt["command"] = "pytest"
        receipt["files"] = ["tools/execution/order_proposals.py"]
        problems = validate_receipt(ledger_item(), receipt)
        self.assertTrue(any("executable" in problem for problem in problems))
        self.assertTrue(any("forbidden" in problem for problem in problems))

    def test_v1_cannot_advance_new_work(self):
        ledger = {"items": [ledger_item()]}
        result = reconcile(ledger, [(Path("receipt.json"), valid_receipt())], "2026-07-21T00:00:00+00:00")
        self.assertEqual(result["ledger"]["items"][0]["state"], "proposed")
        self.assertEqual(result["results"][0]["reason_code"], "receipt_validation_failed")

    def test_existing_receipt_requires_private_mode(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "receipt.json"
            path.write_text("{}", encoding="utf-8")
            path.chmod(0o644)
            result = reconcile({"items": [ledger_item()]}, [(path, valid_receipt())], "2026-07-21T00:00:00+00:00")
            self.assertEqual(result["results"][0]["reason_code"], "insecure_receipt_mode")

    def test_approval_item_requires_reference(self):
        self.assertIn("approval_ref is required", validate_receipt(ledger_item("approval_required", True), valid_receipt()))

    def test_applied_item_can_record_bounded_rollback(self):
        self.assertEqual(valid_transition("applied", "rolled_back"), (True, None))

    def test_v2_requires_trace_lesson_and_future_observation(self):
        receipt = v2_start()
        receipt["source_trace"] = {}
        receipt["trial"]["next_run_required"] = False
        problems = validate_receipt(ledger_item(), receipt)
        self.assertTrue(any("source trace" in problem for problem in problems))
        self.assertTrue(any("later run" in problem for problem in problems))

    def test_v2_requires_core_operation_continuity_and_blocks_leakage(self):
        receipt = v2_start()
        receipt["trial"].pop("core_operation_continuity")
        self.assertTrue(any("core operation continuity" in p for p in validate_receipt(ledger_item(), receipt)))
        ledger = {"items": [ledger_item()]}
        evaluation = v2_evaluate()
        evaluation["evaluation"]["core_operation_continuity"]["authority_leakage"] = True
        result = reconcile(ledger, [(Path("01-start.json"), v2_start()), (Path("02-evaluate.json"), evaluation)], "2026-07-23T00:00:00+00:00")
        self.assertEqual(result["results"][1]["reason_code"], "receipt_validation_failed")

    def test_v2_rejects_vague_prediction_and_missing_original_evidence(self):
        receipt = v2_start()
        receipt["evidence_archive"] = []
        receipt["trial"]["action_prediction"]["expected_relation"] = "success"
        problems = validate_receipt(ledger_item(), receipt)
        self.assertTrue(any("original evidence" in problem for problem in problems))
        self.assertTrue(any("measurable prediction" in problem for problem in problems))

    def test_v2_rejects_post_hoc_or_contradictory_success_comparison(self):
        ledger = {"items": [ledger_item()]}
        evaluation = v2_evaluate()
        evaluation["evaluation"]["prediction_comparison"]["observed_at"] = "2026-07-22T00:00:00+00:00"
        evaluation["evaluation"]["prediction_comparison"]["result"] = "contradicted"
        result = reconcile(ledger, [(Path("01-start.json"), v2_start()), (Path("02-evaluate.json"), evaluation)], "2026-07-24T00:00:00+00:00")
        problems = result["results"][1]["problems"]
        self.assertTrue(any("later than" in problem for problem in problems))
        self.assertTrue(any("contradicts" in problem for problem in problems))

    def test_v2_cannot_jump_from_proposal_to_applied(self):
        self.assertTrue(any("not allowed" in problem for problem in validate_receipt(ledger_item(), {**v2_start(), "decision": "apply"})))

    def test_v2_runs_trace_trial_evaluate_promote_as_separate_receipts(self):
        ledger = {"items": [ledger_item()]}
        receipts = [(Path("01-start.json"), v2_start()), (Path("02-evaluate.json"), v2_evaluate()), (Path("03-promote.json"), v2_promote())]
        result = reconcile(ledger, receipts, "2026-07-23T00:00:00+00:00")
        item = result["ledger"]["items"][0]
        self.assertEqual(item["state"], "applied")
        self.assertEqual(item["lesson"]["failure_mode"], "unbounded retry")
        self.assertEqual(item["evaluation"]["verdict"], "improved")
        self.assertEqual([row["state"] for row in result["results"]], ["running", "evaluated", "applied"])

    def test_v2_rejects_short_or_regressed_behavior_trial(self):
        ledger = {"items": [ledger_item()]}
        short = reconcile(ledger, [(Path("01-start.json"), v2_start()), (Path("02-evaluate.json"), v2_evaluate(count=2))], "2026-07-23T00:00:00+00:00")
        self.assertEqual(short["results"][1]["reason_code"], "receipt_validation_failed")
        ledger = {"items": [ledger_item()]}
        regressed = reconcile(ledger, [(Path("01-start.json"), v2_start()), (Path("02-evaluate.json"), v2_evaluate(verdict="regressed")), (Path("03-promote.json"), v2_promote())], "2026-07-23T00:00:00+00:00")
        self.assertEqual(regressed["results"][2]["reason_code"], "receipt_validation_failed")

    def test_v2_rejects_unevidenced_safety_and_unknown_control_type(self):
        receipt = v2_start("control_integrity")
        receipt["trial"]["control_type"] = "strategy_tuning"
        receipt["trial"]["safety_gates"][0].pop("evidence_ref")
        problems = validate_receipt(ledger_item(), receipt)
        self.assertTrue(any("allowlisted" in problem for problem in problems))
        self.assertTrue(any("evidenced" in problem for problem in problems))

    def test_v2_receipts_are_idempotent_across_executor_runs(self):
        ledger = {"items": [ledger_item()]}
        receipt = v2_start()
        first = reconcile(ledger, [(Path("01-start.json"), receipt)], "2026-07-23T00:00:00+00:00")
        second = reconcile(first["ledger"], [(Path("01-start.json"), receipt)], "2026-07-24T00:00:00+00:00")
        self.assertEqual(second["results"][0]["reason_code"], "receipt_already_processed")

    def test_pipeline_orders_measurement_and_execution_after_their_inputs(self):
        source = Path("tools/agents/research_pipeline_agent.py").read_text(encoding="utf-8")
        self.assertLess(source.index("add('committee_performance_ledger'"), source.index("add('agent_ablation_evaluator'"))
        self.assertLess(source.index("add('org_improvement_guardian'"), source.index("add('improvement_executor'"))

    def test_paired_ablation_requires_samples_and_detects_predictive_gain(self):
        rows = [{"agent": "critic", "outcome": index % 2, "full_probability": index % 2, "ablated_probability": 0.5} for index in range(40)]
        self.assertEqual(paired_ablation(rows)["critic"]["state"], "positive_predictive_contribution")
        self.assertEqual(paired_ablation(rows[:5])["critic"]["state"], "insufficient_paired_samples")

    def test_observational_agreement_only_creates_review_candidate(self):
        ledger = []
        for index in range(30):
            ledger.append({"run_at": str(index), "symbol": "X", "outcome": {"status": "success", "return_pct": 2}, "opinions": [{"agent": "a", "opinion": "support"}, {"agent": "b", "opinion": "support"}]})
        stats, candidates = observational_committee_stats(ledger)
        self.assertEqual(stats["a"]["evidence_level"], "observational_not_causal")
        self.assertEqual(candidates[0]["decision"], "consolidation_review_candidate")
        self.assertFalse(candidates[0]["automatic_retirement"])


if __name__ == "__main__":
    unittest.main()
