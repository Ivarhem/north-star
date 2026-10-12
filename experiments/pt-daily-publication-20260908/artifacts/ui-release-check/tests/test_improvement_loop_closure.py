import unittest
import json
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

from tools.agents.evidence_judge_agent import runner_result_is_no_op
from tools.agents.experiment_planner_agent import repeat_suppression_reason
from tools.agents.improvement_ledger_action import valid_manual_transition, valid_transition
from tools.agents.org_improvement_guardian_agent import (
    desired_classification_state,
    desired_judgment_state,
    closed_duplicate_source_keys,
    is_verified_duplicate_closure,
    ledger_action_queue,
    reconciled_state,
    toolbox_sections_present,
)
from tools.agents import org_improvement_guardian_agent as guardian


class ImprovementLoopClosureTests(unittest.TestCase):
    def test_observation_does_not_become_fake_pending(self):
        self.assertEqual(desired_classification_state({"class": "observe", "action": "still_watching"}, 120), "observing")
        self.assertEqual(desired_classification_state({"class": "manual_review"}, 1), "review_due")
        self.assertEqual(desired_classification_state({"class": "observe", "action": "evidence_flow_order_ok"}, 99), "closed")

    def test_judge_no_op_becomes_review_due(self):
        self.assertEqual(desired_judgment_state({"decision": "no_op"}), "closed")
        self.assertTrue(runner_result_is_no_op({"task": "run_validation_probe", "output_metrics": {"processed_combinations": 0, "audited_items": 0}}))
        self.assertFalse(runner_result_is_no_op({"task": "run_current_recommendation_validation", "output_metrics": {"processed_combinations": 10}}))

    def test_review_due_reconciles_but_explicit_decisions_stay_terminal(self):
        self.assertEqual(reconciled_state("review_due", "observing"), "observing")
        self.assertEqual(reconciled_state("closed", "evaluating"), "evaluating")
        self.assertEqual(reconciled_state("rejected", "proposed"), "rejected")

    def test_toolbox_yaml_sections_are_detected_without_json_parsing(self):
        text = "toolbox_agents:\n  manual_research:\n  import_utilities:\n  experimental_labs:\n  legacy_wrappers:\n"
        self.assertTrue(toolbox_sections_present(text))
        self.assertFalse(toolbox_sections_present("toolbox_agents:\n  manual_research:\n"))

    def test_merge_closes_no_op_and_stale_work_and_reopens_observation(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            ledger = Path(temp_dir) / "ledger.json"
            latest = Path(temp_dir) / "latest.json"
            ledger.write_text(json.dumps({"items": [
                {"id": guardian.improvement_id("guardian_classification", "live"), "state": "review_due", "source": "guardian_classification"},
                {"id": "stale", "state": "review_due", "source": "guardian_classification", "last_seen_at": "old"},
            ]}), encoding="utf-8")
            finding = {"area": "test", "finding_key": "live", "class": "observe", "action": "watch"}
            judgment = {"task": "probe", "targets": ["x"], "decision": "no_op"}
            with patch.object(guardian, "IMPROVEMENT_LEDGER", ledger), patch.object(guardian, "IMPROVEMENT_LATEST", latest), patch.object(guardian, "write_json_and_static", lambda path, payload: None):
                packet = guardian.merge_improvement_ledger([finding], [judgment], "2026-07-16T00:00:00+00:00")
            states = {row["id"]: row["state"] for row in packet["items"]}
            self.assertEqual(states[guardian.improvement_id("guardian_classification", "live")], "observing")
            self.assertEqual(states[guardian.improvement_id("evidence_judge", "probe|x")], "closed")
            self.assertEqual(states["stale"], "closed")
            self.assertEqual(packet["summary"]["review_due_count"], 0)

    def test_verified_duplicate_closure_is_not_reopened_for_same_source_key(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            ledger = Path(temp_dir) / "ledger.json"
            latest = Path(temp_dir) / "latest.json"
            source_key = "same-finding"
            item_id = guardian.improvement_id("guardian_classification", source_key)
            closed = {
                "id": item_id,
                "source": "guardian_classification",
                "source_key": source_key,
                "state": "closed",
                "last_transition": {
                    "actor": "codex_daily_review",
                    "evidence": {"closure": "duplicate_verified_no_policy_change"},
                },
            }
            ledger.write_text(json.dumps({"items": [closed]}), encoding="utf-8")
            finding = {"area": "test", "finding_key": source_key, "class": "patch_proposal", "action": "repeat"}
            with patch.object(guardian, "IMPROVEMENT_LEDGER", ledger), patch.object(guardian, "IMPROVEMENT_LATEST", latest), patch.object(guardian, "write_json_and_static", lambda path, payload: None):
                packet = guardian.merge_improvement_ledger([finding], [], "2026-07-19T00:00:00+00:00")
            row = next(item for item in packet["items"] if item["id"] == item_id)
            self.assertTrue(is_verified_duplicate_closure(row))
            self.assertEqual(row["state"], "closed")
            self.assertEqual(closed_duplicate_source_keys(packet), {source_key})

    def test_verified_duplicate_closure_is_not_reopened_as_manual_review(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            ledger = Path(temp_dir) / "ledger.json"
            latest = Path(temp_dir) / "latest.json"
            source_key = "same-manual-review"
            item_id = guardian.improvement_id("guardian_classification", source_key)
            ledger.write_text(json.dumps({"items": [{
                "id": item_id,
                "source": "guardian_classification",
                "source_key": source_key,
                "state": "closed",
                "last_transition": {
                    "actor": "codex_daily_review",
                    "evidence": {"closure": "duplicate_verified_active_control"},
                },
            }]}), encoding="utf-8")
            finding = {"area": "test", "finding_key": source_key, "class": "manual_review", "recommendation": "repeat"}
            with patch.object(guardian, "IMPROVEMENT_LEDGER", ledger), patch.object(guardian, "IMPROVEMENT_LATEST", latest), patch.object(guardian, "write_json_and_static", lambda path, payload: None):
                packet = guardian.merge_improvement_ledger([finding], [], "2026-07-20T00:00:00+00:00")
            row = next(item for item in packet["items"] if item["id"] == item_id)
            self.assertTrue(is_verified_duplicate_closure(row))
            self.assertEqual(row["state"], "closed")

    def test_identical_recent_experiment_is_suppressed(self):
        entry = {"run_at": datetime.now(timezone.utc).isoformat(), "result_metrics": [{"processed_combinations": 100}]}
        self.assertEqual(repeat_suppression_reason(entry), "identical_experiment_within_6h_cooldown")

    def test_unchanged_observation_hits_repeat_circuit_breaker(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            ledger = Path(temp_dir) / "ledger.json"
            latest = Path(temp_dir) / "latest.json"
            finding = {"area": "test", "finding_key": "repeat", "class": "observe", "action": "watch"}
            item_id = guardian.improvement_id("guardian_classification", "repeat")
            ledger.write_text(json.dumps({"items": [{"id": item_id, "state": "observing", "source": "guardian_classification", "repeat_count": guardian.REPEAT_CIRCUIT_BREAKER_OBSERVATIONS, "evidence_fingerprint": guardian.semantic_fingerprint(finding)}]}), encoding="utf-8")
            with patch.object(guardian, "IMPROVEMENT_LEDGER", ledger), patch.object(guardian, "IMPROVEMENT_LATEST", latest), patch.object(guardian, "write_json_and_static", lambda path, payload: None):
                packet = guardian.merge_improvement_ledger([finding], [], "2026-08-03T00:00:00+00:00")
            row = next(item for item in packet["items"] if item["id"] == item_id)
            self.assertEqual(row["state"], "closed")
            self.assertEqual(row["resolution"], "unchanged_observation_repeat_circuit_breaker")

    def test_review_due_items_are_visible_in_action_queue(self):
        packet = {"items": [{"id": "x", "state": "review_due", "area": "autonomous_research", "title": "No-op experiment", "owner_agent": "strategy_director", "repeat_count": 3}]}
        queue = ledger_action_queue(packet)
        self.assertEqual(queue[0]["status"], "review_due")
        self.assertEqual(queue[0]["owner_hint"], "strategy_director")

    def test_pipeline_orders_guardian_after_judge_and_experiment_ledger(self):
        source = Path("tools/agents/research_pipeline_agent.py").read_text(encoding="utf-8")
        guardian = source.index("add('org_improvement_guardian'")
        self.assertLess(source.index("add('evidence_judge'"), guardian)
        self.assertLess(source.index("add('research_experiment_ledger'"), guardian)

    def test_monitor_surfaces_action_queue_and_tracking_only_status(self):
        source = Path("static/monitor.js").read_text(encoding="utf-8")
        self.assertIn("guardianPayload.action_queue", source)
        self.assertIn("tracking_only", source)

    def test_monitor_keeps_held_rows_in_compact_payload(self):
        source = Path("static/monitor.js").read_text(encoding="utf-8")
        self.assertIn("row.recommendation_bucket || row.bucket", source)
        self.assertIn("payload.items || payload.top_items || payload.recommendations", source)
        self.assertIn("/api/recommendations/latest?limit=100", source)
        self.assertNotIn("/api/recommendations/latest?detail=full", source)

    def test_guardian_always_replaces_proposal_snapshot(self):
        source = Path("tools/agents/org_improvement_guardian_agent.py").read_text(encoding="utf-8")
        write = "PROPOSALS.write_text(json.dumps({'run_at':datetime.now(timezone.utc).isoformat(),'items':patch_proposals,'action_queue':action_queue}"
        self.assertIn(write, source)
        self.assertNotIn("if patch_proposals:\n        PROPOSALS.write_text", source)

    def test_ledger_transitions_require_evidence_and_approval(self):
        self.assertEqual(valid_transition("review_due", "accepted"), (True, None))
        self.assertFalse(valid_transition("accepted", "applied")[0])
        self.assertFalse(valid_transition("approval_required", "accepted")[0])
        self.assertTrue(valid_transition("approval_required", "accepted", "user-approved-1")[0])
        self.assertFalse(valid_manual_transition("review_due", "accepted")[0])
        self.assertTrue(valid_manual_transition("review_due", "closed")[0])


if __name__ == "__main__":
    unittest.main()
