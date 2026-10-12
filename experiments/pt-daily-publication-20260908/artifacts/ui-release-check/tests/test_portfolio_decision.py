from __future__ import annotations

import json
import unittest
from datetime import datetime, timedelta, timezone

from tools.agents.lib.portfolio_decision import build_portfolio_decision, capacity_from_morning_report


NOW = datetime(2026, 8, 10, 3, 0, tzinfo=timezone.utc)


def capacity(*, run_at: datetime = NOW, weight_eval: float = 2_000_000, status: str = "ok") -> dict:
    return {
        "run_at": run_at.isoformat(),
        "status": status,
        "total_asset_krw": 10_000_000,
        "cash_available_krw": 3_000_000,
        "holdings": [{
            "symbol": "000660.KS", "name": "테스트 종목", "qty": 10,
            "current_price": 200_000, "avg_price": 180_000,
            "eval_amt_krw": weight_eval, "pnl_krw": 200_000, "pnl_rate_pct": 11.1,
        }],
        "open_orders": [],
        "account_masked": "SECRET-ACCOUNT",
    }


def recommendations(*, run_at: datetime = NOW, eligible: bool = True) -> dict:
    return {
        "run_at": run_at.isoformat(),
        "status": "ok",
        "items": [{"symbol": "000660.KS", "trade_eligible": eligible, "reason": "UNTRUSTED-RAW-REASON"}],
    }


class PortfolioDecisionTests(unittest.TestCase):
    def test_fresh_explicit_candidate_is_review_only(self) -> None:
        packet = build_portfolio_decision(capacity(), recommendations(), now=NOW)
        self.assertEqual(packet["holdings"][0]["decision"]["state"], "add_review")
        self.assertFalse(packet["authority"]["broker_order_authority"])
        self.assertEqual(packet["authority"]["real_order_calls"], "none")

    def test_recommendation_contract_status_is_canonical_fallback(self) -> None:
        recs = recommendations()
        recs.pop("status")
        recs["contract"] = {"status": "ok"}
        packet = build_portfolio_decision(capacity(), recs, now=NOW)
        self.assertTrue(packet["trust"]["recommendations"]["decision_usable"])
        self.assertEqual(packet["holdings"][0]["decision"]["state"], "add_review")

    def test_stale_account_forces_hold_but_keeps_concentration_warning(self) -> None:
        packet = build_portfolio_decision(
            capacity(run_at=NOW - timedelta(hours=40), weight_eval=3_000_000), recommendations(), now=NOW
        )
        row = packet["holdings"][0]
        self.assertEqual(row["decision"]["state"], "decision_hold")
        self.assertIn("position_concentration", row["secondary_flags"])
        self.assertEqual(packet["rebalance"]["status"], "unavailable")

    def test_concentration_precedes_open_order(self) -> None:
        source = capacity(weight_eval=3_000_000)
        source["open_orders"] = [{"symbol": "000660.KS", "order_no": "SECRET-ORDER", "order_qty": 999}]
        packet = build_portfolio_decision(source, recommendations(), now=NOW)
        row = packet["holdings"][0]
        self.assertEqual(row["decision"]["state"], "concentration_review")
        self.assertIn("open_order_exists", row["secondary_flags"])

    def test_api_shape_drops_private_and_untrusted_fields(self) -> None:
        source = capacity()
        source["open_orders"] = [{"symbol": "000660.KS", "order_no": "SECRET-ORDER", "order_price": 123}]
        serialized = json.dumps(build_portfolio_decision(source, recommendations(), now=NOW), ensure_ascii=False)
        for forbidden in ("SECRET-ACCOUNT", "SECRET-ORDER", "UNTRUSTED-RAW-REASON", "order_no", "order_price", "recommended_quantity"):
            self.assertNotIn(forbidden, serialized)

    def test_empty_holdings_is_distinct_from_unavailable(self) -> None:
        empty = capacity()
        empty["holdings"] = []
        packet = build_portfolio_decision(empty, recommendations(), now=NOW)
        self.assertEqual(packet["status"], "empty")
        unavailable = build_portfolio_decision({}, {}, now=NOW)
        self.assertEqual(unavailable["status"], "unavailable")

    def test_degraded_source_is_not_decision_usable(self) -> None:
        packet = build_portfolio_decision(capacity(status="degraded"), recommendations(), now=NOW)
        self.assertFalse(packet["trust"]["account"]["decision_usable"])
        self.assertEqual(packet["holdings"][0]["decision"]["state"], "decision_hold")

    def test_morning_fallback_is_allowlisted(self) -> None:
        packet = capacity_from_morning_report({
            "run_at": NOW.isoformat(), "status": "ok", "account_review": {
                "status": "ok", "holdings": [{"symbol": "000660.KS", "name": "테스트", "qty": 1, "eval_amt": 200_000, "secret": "DROP"}]
            }
        })
        self.assertNotIn("secret", packet["holdings"][0])


if __name__ == "__main__":
    unittest.main()
