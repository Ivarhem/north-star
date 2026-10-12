from __future__ import annotations

import json
import stat
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.agents.lib import kis_client
from tools.agents.lib.kis_client import KisClient, KisSettings
from tools.agents.research_pipeline_agent import runtime_writer_audit
from tools.execution import order_proposals


class SafetyContractTests(unittest.TestCase):
    def test_kis_post_is_blocked_before_network_or_token_access(self) -> None:
        settings = KisSettings(True, "key", "secret", None, "https://example.invalid", True)
        client = KisClient(settings)
        with patch.object(client, "token", side_effect=AssertionError("token must not be read")):
            with self.assertRaisesRegex(RuntimeError, "paper-only"):
                client.post("/uapi/domestic-stock/v1/trading/order-cash", "TTTC0801U", {})

    def test_token_cache_is_atomic_private_json(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            target = Path(temp_dir) / "token.json"
            with patch.object(kis_client, "TOKEN_CACHE", target):
                kis_client.write_token_cache({"access_token": "not-a-real-token"})
            self.assertEqual(json.loads(target.read_text()), {"access_token": "not-a-real-token"})
            self.assertEqual(stat.S_IMODE(target.stat().st_mode), 0o600)

    def test_known_concurrent_artifact_does_not_mask_unknown_write(self) -> None:
        before = {"/tmp/declared_latest.json": {"mtime_ns": 1, "size": 1}}
        after = {
            "/tmp/declared_latest.json": {"mtime_ns": 2, "size": 2},
            "/tmp/morning_recommendation_report_latest.json": {"mtime_ns": 2, "size": 2},
            "/tmp/actually_unexpected_latest.json": {"mtime_ns": 2, "size": 2},
        }
        audit = runtime_writer_audit(
            "test",
            {"writes": ["/tmp/declared_latest.json"], "enforce_writes": True},
            ["/tmp/declared_latest.json"],
            before,
            after,
        )
        self.assertEqual(audit["unexpected_writes"], ["/tmp/actually_unexpected_latest.json"])

    def test_watch_runner_and_lock_contract_are_fail_closed(self) -> None:
        root = Path(__file__).resolve().parents[1]
        watcher = (root / "scripts/run_kis_stop_loss_watcher.sh").read_text()
        watcher_agent = (root / "tools/agents/kis_stop_loss_watcher_agent.py").read_text()
        validation = (root / "scripts/run_validation_worker_cron.sh").read_text()
        self.assertNotIn("--live", watcher)
        self.assertNotIn("KIS_ENABLE_TRADING=true", watcher)
        self.assertNotIn("/trading/order-cash", watcher_agent)
        self.assertIn('flock -n -E 75 "$LOCK"', validation)
        self.assertIn('"status":"skipped_lock"', validation)

    def test_synthetic_proposal_is_explicitly_marked(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            with patch.object(order_proposals, "PROPOSAL_ROOT", Path(temp_dir)):
                proposal, _ = order_proposals.create_protective_sell_proposal(
                    code="000000",
                    name="synthetic",
                    qty=1,
                    observed_price=1000,
                    limit_price=990,
                    stop_price=1000,
                    stop_loss_pct=-1,
                    pnl_rate_pct=-1,
                    synthetic=True,
                )
                self.assertTrue(proposal["synthetic"])
                self.assertFalse(proposal["approval_required"])
                self.assertEqual(proposal["execution_policy"], "automatic_protective_sell")

    def test_buy_proposal_requires_separate_approval(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            with patch.object(order_proposals, "PROPOSAL_ROOT", Path(temp_dir)):
                proposal, _ = order_proposals.create_approved_buy_proposal(code="005930", qty=1, limit_price=1000, reference_price=1000)
                self.assertEqual(proposal["action"], "buy")
                self.assertTrue(proposal["approval_required"])
                self.assertFalse(proposal["auto_retry"])


if __name__ == "__main__":
    unittest.main()
