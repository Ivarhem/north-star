import unittest
from pathlib import Path

from tools.agents.lib.supervisor_freshness import prefer_newer_supervisor
from tools.agents.fund_director_agent import consensus_count
from tools.agents.org_evaluator_agent import evaluation_verdict
from tools.agents.domain_supervisor_lib import fitness


class AgentStatusTruthfulnessTests(unittest.TestCase):
    def test_newer_supervisor_replaces_stale_status(self):
        old = {"run_at": "2026-07-15T01:00:00+00:00", "domain_status": "degraded"}
        new = {"run_at": "2026-07-15T02:00:00+00:00", "domain_status": "ok"}
        self.assertEqual(prefer_newer_supervisor(old, new), new)
        self.assertEqual(prefer_newer_supervisor(new, old), new)

    def test_canonical_fund_consensus_shape_is_counted(self):
        packet = {"summary": {"symbol_consensus_count": 21}, "symbol_consensus": [{"symbol": "A"}]}
        self.assertEqual(consensus_count(packet), 21)

    def test_watch_only_findings_are_not_action_required(self):
        findings = [{"severity": "watch"}, {"severity": "info"}]
        self.assertEqual(evaluation_verdict(64, findings), "watch")
        self.assertEqual(evaluation_verdict(82, findings), "healthy")
        self.assertEqual(evaluation_verdict(64, [{"severity": "action"}]), "needs_attention")

    def test_org_cards_overlay_latest_artifact_status(self):
        source = Path("static/monitor.js").read_text(encoding="utf-8")
        self.assertIn("overlayLatestAgentState('org_evaluator', evalPayload)", source)
        self.assertIn("overlayLatestAgentState('org_improvement_guardian', guardianPayload)", source)

    def test_source_integrity_block_is_not_reported_as_execution_failure(self):
        row = fitness("fund_admission_replay", "degraded", 1, warning_items=["source_point_in_time_integrity_unverified"])
        self.assertEqual(row["status"], "source_integrity_block")
        self.assertEqual(row["grade"], "watch")

    def test_actual_failure_is_labeled_execution_failure(self):
        row = fitness("paper_fund_price_replay", "failed", 0, warning_items=[])
        self.assertEqual(row["status"], "execution_failure")


if __name__ == "__main__":
    unittest.main()
