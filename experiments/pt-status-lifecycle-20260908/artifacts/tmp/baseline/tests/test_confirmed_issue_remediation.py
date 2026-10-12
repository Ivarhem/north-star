import json
import subprocess
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.agents import fund_consensus_agent
from tools.agents import kis_recommendation_enrichment_agent
from tools.agents import pipeline_smoke_check
from tools.agents import research_pipeline_agent
from tools.agents.lib.stage_manifest import RUNTIME_WRITER_AUDIT_IGNORES, STAGE_DECLARATIONS


ROOT = Path(__file__).resolve().parents[1]


class ConfirmedIssueRemediationTests(unittest.TestCase):
    def test_runtime_writer_declarations_cover_confirmed_paths(self):
        for stage in ("recommendation_agent", "recommendation_agent_after_disclosure"):
            writes = STAGE_DECLARATIONS[stage]["writes"]
            self.assertIn("/tmp/momentum_scout_latest.json", writes)
            self.assertIn("static/momentum_scout_latest.json", writes)

        writes = STAGE_DECLARATIONS["recommendation_outcome_tracker"]["writes"]
        self.assertIn("/tmp/aftermarket_calibration_policy_latest.json", writes)
        self.assertIn("state/latest/aftermarket_calibration_policy_latest.json", writes)
        self.assertIn("static/recommendation_aftermarket_review_latest.json", writes)

        concurrent_writes = {
            "/tmp/agent_task_state_latest.json",
            "/tmp/daily_price_refresh_latest.json",
            "/tmp/market_news_issue_scout_latest.json",
            "/tmp/market_mover_seed_latest.json",
            "/tmp/next_trade_issue_context_latest.json",
            "/tmp/opendart_disclosures_latest.json",
            "/tmp/sec_edgar_disclosures_latest.json",
            "state/latest/research_pipeline_latest.json",
            "state/latest/recommendations_latest.json",
            "static/next_trade_issue_context_latest.json",
        }
        self.assertTrue(concurrent_writes.issubset(RUNTIME_WRITER_AUDIT_IGNORES))

    def test_kis_stage_and_subprocess_timeouts_are_bounded_consistently(self):
        config = json.loads((ROOT / "configs" / "research_pipeline.yaml").read_text())
        stages = config["agents"]
        child_budget = 4 * kis_recommendation_enrichment_agent.CONTEXT_SUBPROCESS_TIMEOUT_SECONDS
        self.assertGreaterEqual(stages["kis_recommendation_enrichment"]["timeout_seconds"], child_budget)
        self.assertGreaterEqual(stages["kis_recommendation_enrichment_post_committee"]["timeout_seconds"], child_budget)
        self.assertIn("agent_ablation_evaluator", config["cadence_policy"]["heavy_daily_or_manual"])

    def test_kis_child_timeout_is_reported_without_crashing_stage(self):
        timeout = subprocess.TimeoutExpired(cmd=["kis"], timeout=20)
        with patch.object(kis_recommendation_enrichment_agent.subprocess, "run", side_effect=timeout):
            result = kis_recommendation_enrichment_agent.run_context_agent("kis_quote_reference_agent.py", ["005930.KS"], 20)
        self.assertTrue(result["timed_out"])
        self.assertEqual(result["returncode"], 124)

    def test_fund_consensus_uses_shared_static_writer(self):
        with patch.object(fund_consensus_agent, "load", return_value={}), \
             patch.object(fund_consensus_agent, "write_json_and_static") as writer:
            fund_consensus_agent.main()
        writer.assert_called_once()
        self.assertEqual(writer.call_args.args[0], "/tmp/fund_consensus_latest.json")

    def test_canonical_pipeline_report_is_mirrored_to_static(self):
        report = {"run_at": "2026-07-25T00:00:00+00:00"}
        with patch.object(research_pipeline_agent, "write_latest_artifact") as writer:
            research_pipeline_agent.write_pipeline_report("/tmp/research_pipeline_latest.json", report)
        self.assertEqual(writer.call_count, 2)
        self.assertEqual(writer.call_args_list[1].args[0], ROOT / "static" / "research_pipeline_latest.json")

    def test_high_score_safety_block_is_observation_not_warning(self):
        rows = [{"symbol": "003550.KS", "score": 83.1, "weighted_score": 80.0, "recommendation_bucket": "watch"}]
        observations = pipeline_smoke_check.high_score_gate_observations(rows)
        self.assertEqual(len(observations), 1)
        self.assertEqual(observations[0]["type"], "high_recommendation_score_blocked_by_committee_or_risk_gate")

    def test_optional_agent_failure_does_not_increment_pipeline_failure_streak(self):
        source = (ROOT / "scripts" / "run_research_org_cron.sh").read_text()
        self.assertIn("required_failures=[s for s in actual_failures", source)
        self.assertIn("if state == \"failed\" or required_failures else 0", source)


if __name__ == "__main__":
    unittest.main()
