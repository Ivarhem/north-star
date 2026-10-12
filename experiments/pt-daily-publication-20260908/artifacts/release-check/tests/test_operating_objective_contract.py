import json
import tempfile
import unittest
from pathlib import Path

from tools.agents.lib.pipeline_context_contracts import build_context_goal_artifacts, load_operating_objective


class OperatingObjectiveContractTest(unittest.TestCase):
    def test_config_separates_mission_from_revisable_objective(self):
        payload = load_operating_objective()
        self.assertFalse(payload["directional_aspiration"] == payload["current_objective"]["primary_metric"])
        self.assertIn("abstain", payload["mission"])
        self.assertIn("negative controls", " ".join(payload["current_objective"]["sample_paths"]))
        self.assertIn("threshold relaxation", payload["current_objective"]["failure_rule"])

    def test_context_goal_exposes_the_decision_contract(self):
        context, _, _, delegation = build_context_goal_artifacts({}, {}, {}, [], "ok", "ok", [], previous_context={})
        self.assertEqual(context["schema"], "paper_trader.context_goal.v2")
        self.assertEqual(context["current_objective"]["id"], "paper_trader_gate_discrimination_20260727")
        self.assertIn("retain, redesign, or reject", context["current_objective"]["decision_to_change"])
        self.assertIn("current_objective.id", delegation["delegation_queue"][-1]["purpose"])
        continuity = context["continuity"]
        self.assertEqual(continuity["authority_delta"], "none")
        self.assertEqual(continuity["previous_run_comparison"]["state"], "bootstrap_no_prior_prediction")
        self.assertTrue(continuity["next_run_prediction"]["falsifier"])

    def test_next_run_compares_the_previous_prediction(self):
        previous = {
            "continuity": {
                "next_run_prediction": {
                    "recorded_at": "2026-08-05T01:00:00+09:00",
                    "metric": "required_pipeline_health",
                    "expected_relation": "required failures and required degraded stages remain 0, with pipeline status ok",
                    "falsifier": "any required stage fails or degrades, or pipeline status is not ok",
                    "evidence_refs": ["research_org_reports:research_pipeline:before"],
                }
            }
        }
        report = {"run_at": "2026-08-06T01:00:00+09:00", "report_id": "after"}
        context, _, _, _ = build_context_goal_artifacts(
            report, {}, {}, [], "ok", "ok", [], previous_context=previous
        )
        comparison = context["continuity"]["previous_run_comparison"]
        self.assertEqual(comparison["state"], "observed")
        self.assertEqual(comparison["result"], "matched")
        self.assertIn("research_org_reports:research_pipeline:before", comparison["evidence_refs"])
        self.assertIn("research_org_reports:research_pipeline:after", comparison["evidence_refs"])

    def test_threshold_relaxation_failure_rule_is_required(self):
        payload = load_operating_objective()
        payload["current_objective"]["failure_rule"] = "make admissions"
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "objective.json"
            path.write_text(json.dumps(payload), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "without threshold relaxation"):
                load_operating_objective(path)


if __name__ == "__main__":
    unittest.main()
