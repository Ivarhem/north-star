import unittest
import json
from pathlib import Path
from unittest.mock import patch

from tools.agents.current_recommendation_validation_worker import kr_audit_repair_targets
from tools.agents.org_improvement_guardian_agent import kr_audit_repair_classification, timeout_reprice_classification
from tools.agents.recommendation_auditor import select_audit_logics
from tools.agents.recommendation_agent import kr_audit_logic_context_key
from tools.agents.strategy_context_outcome_ledger_agent import fund_style_from_payload


class OrganizationRecommendationApplicationTests(unittest.TestCase):
    def test_unsupported_registry_logics_fall_back_to_bounded_kr_audit_set(self):
        logics, source = select_audit_logics("fund_recommendation_consensus,unknown_registry_logic", ["KR"])
        self.assertEqual(source, "bounded_fallback_after_empty_or_unsupported_request")
        self.assertTrue(logics)
        self.assertFalse(any(logic.startswith("us_") for logic in logics))

    def test_current_fund_style_is_preserved_without_lookahead_backfill(self):
        payload = {"validation_basis": {"fund_recommendation_consensus": {"supporting_fund_styles": {"quality": 2, "breakout": 1}}}}
        self.assertEqual(fund_style_from_payload(payload), "quality")
        self.assertEqual(fund_style_from_payload({}), "unknown")

    def test_kr_audit_context_key_matches_numeric_signal_variants(self):
        key = kr_audit_logic_context_key(
            "technical_ma_trend_v1",
            ["data-only 12d return +3.5%", "volume 89123 / ignored detail"],
        )
        self.assertEqual(key, "technical_ma_trend_v1 :: data-only #d return #; volume #")

    def test_all_kr_repair_cohorts_are_routed_to_validation(self):
        payload = {
            "proposed_actions": [
                {"action": "weak_symbol_quarantine_review", "cohorts": [{"key": "000020.KS"}]},
                {"action": "quarantine_or_route_weak_logic_context_pairs", "cohorts": [{"key": "technical_ma_trend_v1 :: data-only #d return #"}]},
                {"action": "retest_exit_time_stop_for_timeout_reprice_reduce_or_exit", "cohorts": [{"key": "balanced_range_v1|000270.KS"}]},
            ]
        }
        with patch.object(Path, "read_text", return_value=json.dumps(payload)):
            symbols, logics, meta = kr_audit_repair_targets(10, 10)
        self.assertEqual(symbols, ["000020.KS", "000270.KS"])
        self.assertEqual(logics, ["technical_ma_trend_v1", "balanced_range_v1"])
        self.assertEqual(meta["weak_symbols"], ["000020.KS"])
        self.assertTrue(meta["weak_contexts"])

    def test_guardian_closes_fully_applied_kr_repair_as_observation(self):
        run_at = "2026-07-17T00:00:00+00:00"
        artifacts = {
            "/tmp/kr_recommendation_audit_repair_latest.json": {
                "run_at": run_at,
                "summary": {"kr_audited_rows": 100},
                "proposed_actions": [{"action": "quarantine_logic_symbol_pairs"}],
            },
            "/tmp/recommendations_latest.json": {"run_at": run_at, "items": [{"trade_eligible": False}]},
            "/tmp/current_recommendation_validation_latest.json": {
                "run_at": run_at,
                "priority_meta": {"kr_audit_repair_meta": {"available": True, "selected_symbols": ["000020.KS"]}},
            },
            "/tmp/stop_timeout_quarantine_retest_latest.json": {"run_at": run_at, "real_trading": False},
            "/tmp/strategy_success_optimizer_latest.json": {
                "run_at": run_at,
                "summary": {"active_count": 0, "trade_eligible_active_count": 0},
            },
        }
        with patch("tools.agents.org_improvement_guardian_agent.load_json", side_effect=lambda path: artifacts[path]):
            finding = kr_audit_repair_classification()
        self.assertTrue(finding["controls_active"])
        self.assertEqual(finding["class"], "observe")
        self.assertEqual(finding["action"], "kr_audit_cohort_repair_controls_active")

    def test_failed_timeout_retest_closes_proposal_without_policy_change(self):
        run_at = "2026-07-17T00:00:00+00:00"
        artifacts = {
            "/tmp/recommendation_audit_latest.json": {
                "run_at": run_at,
                "summary": {"by_logic": {"balanced_range_v1": {"samples": 30, "timeout_reprice_exit_rate_pct": 20}}},
            },
            "/tmp/stop_timeout_quarantine_retest_latest.json": {
                "run_at": run_at,
                "real_trading": False,
                "summary": {"best_verdict": "not_enough_improvement", "best_expected_excess_value_pct": -5.67},
            },
        }
        with patch("tools.agents.org_improvement_guardian_agent.load_json", side_effect=lambda path: artifacts[path]):
            finding = timeout_reprice_classification()
        self.assertEqual(finding["class"], "observe")
        self.assertEqual(finding["action"], "timeout_reprice_retest_no_policy_change")

    def test_taxonomy_and_toolbox_gaps_are_declared(self):
        text = Path("configs/research_agents.yaml").read_text(encoding="utf-8")
        for name in (
            "volatility_harvest_retest", "fund_eligible_strategy_pool",
            "kis_recommendation_enrichment", "kis_recommendation_enrichment_post_committee",
            "kis_account_capacity_agent.py", "morning_recommendation_report_agent.py",
        ):
            self.assertIn(name, text)


if __name__ == "__main__":
    unittest.main()
