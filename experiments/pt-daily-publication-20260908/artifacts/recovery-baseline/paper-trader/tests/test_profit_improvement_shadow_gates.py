from __future__ import annotations

import json
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from tools.agents.agent_ablation_evaluator_agent import (
    paired_ablation,
    paired_observations_from_ledger,
    return_aware_ablation,
)
from tools.agents.multiple_testing_guard_agent import (
    deflated_sharpe_probability,
    expected_max_sharpe,
    pbo_cscv,
)
from tools.agents.profit_improvement_monitor_agent import cohort_summary, merge_decisions, recommendation_performance_cohorts, source_health
from tools.agents.recommendation_horizon_router_agent import route
from tools.agents.recommendation_score_calibrator_agent import build_model, pava, predict
from tools.agents.selective_admission_gate_agent import evaluate


def test_isotonic_calibrator_pools_inverted_score_order():
    blocks = pava([(40, 1, 2), (40, 1, 2), (90, 0, -8), (90, 0, -8)])
    assert len(blocks) == 1
    assert blocks[0]["calibrated_hit_probability"] == 0.5
    assert predict(blocks, 90)["score_range"] == [40, 90]


def test_negative_mature_performance_cohort_routes_bounded_validation_only():
    rows = [{"market": "KR", "market_regime": "risk_off", "logic": "x", "bucket": "watch", "excess_return_pct": -2, "forward_return_pct": -3, "hit": False, "stopped_out": False} for _ in range(30)]
    packet = recommendation_performance_cohorts(rows, minimum_samples=30)
    assert packet["bounded_validation_queue"]
    assert all(item["authority"] == "proposal_only_no_threshold_or_trade_mutation" for item in packet["bounded_validation_queue"])


def test_time_ordered_calibrator_keeps_holdout_and_flags_inversion():
    rows = [
        {"run_at": f"2026-01-{index + 1:02d}", "score": 90 if index % 2 else 40,
         "hit": 0 if index % 2 else 1, "excess_return_pct": -4 if index % 2 else 2}
        for index in range(40)
    ]
    model = build_model(rows, min_train=20)
    assert model["train_samples"] == 32
    assert model["holdout_samples"] == 8
    assert model["score_direction"].startswith("inverted")


def test_selective_gate_can_admit_none_and_quarantines_inverted_high_score():
    calibrator = {
        "models": {
            "20": {
                "status": "ready_shadow", "score_direction": "inverted",
                "train_expected_excess_lcb95_pct": -0.1,
                "blocks": [{"score_low": 0, "score_high": 100, "n": 50,
                            "calibrated_hit_probability": 0.6, "expected_excess_return_pct": 1}],
            }
        }
    }
    item = {
        "symbol": "000001", "score": 90, "last_price": 100,
        "target_1": 106, "stop_reference": 95, "market_regime_label": "risk_on",
        "validation_basis": {"fund_consensus": {"support": True}},
    }
    decision = evaluate(item, calibrator)
    assert decision["decision"] == "shadow_abstain"
    assert "high_score_inversion_quarantine" in decision["blockers"]
    assert "risk_on_fund_consensus_quarantine" in decision["blockers"]


def test_horizon_router_prefers_positive_excess_not_longest_horizon():
    profiles = {
        1: {"samples": 40, "avg_excess_return_pct": 1.2, "p10_excess_return_pct": -2},
        5: {"samples": 40, "avg_excess_return_pct": -0.2, "p10_excess_return_pct": -5},
        20: {"samples": 40, "avg_excess_return_pct": -2, "p10_excess_return_pct": -10},
    }
    decision = route("logic", profiles)
    assert decision["recommended_horizon_days"] == 1
    assert "time_stop" in decision["expiry_policy"]


def test_committee_ablation_uses_identical_rows_and_reports_return_delta():
    ledger = []
    for index in range(40):
        good = index % 2 == 0
        ledger.append({
            "run_at": f"r{index}", "symbol": f"s{index}",
            "outcome": {"status": "success" if good else "fail", "return_pct": 3 if good else -4},
            "opinions": [
                {"agent": "useful", "opinion": "support" if good else "oppose"},
                {"agent": "neutral", "opinion": "watch"},
            ],
        })
    observations = paired_observations_from_ledger(ledger)
    assert len(observations) == 80
    assert paired_ablation(observations)["useful"]["paired_samples"] == 40
    assert return_aware_ablation(observations)["useful"]["paired_samples"] == 40


def test_multiple_testing_guard_statistics_are_bounded_and_sparse_pbo_is_unproven():
    probability = deflated_sharpe_probability([1, 2, 1.5, 2.5, 1.2] * 10, expected_max_sharpe(10, 0.2))
    assert probability is not None and 0 <= probability <= 1
    assert pbo_cscv({"2026-01-01": {"a": 1}})["status"] == "unproven"


def test_profit_monitor_decision_ledger_is_idempotent():
    current = [{
        "key": "run|symbol", "source_recommendation_run_at": "run", "symbol": "symbol",
        "admission_decision": "shadow_abstain", "recorded_at": "new",
    }]
    existing = [{**current[0], "recorded_at": "old"}]
    merged = merge_decisions(existing, current)
    assert len(merged) == 1
    assert merged[0]["recorded_at"] == "old"


def test_profit_monitor_cohort_requires_later_admit_and_abstain_samples():
    decisions = [
        {"source_recommendation_run_at": "r1", "symbol": "a", "admission_decision": "shadow_admit", "recommended_horizon_days": 1},
        {"source_recommendation_run_at": "r1", "symbol": "b", "admission_decision": "shadow_abstain", "recommended_horizon_days": None},
    ]
    outcomes = [
        {"run_at": "r1", "symbol": "a", "horizon_days": 1, "status": "complete", "forward_return_pct": 2, "excess_return_pct": 1, "hit": 1, "stopped_out": 0},
        {"run_at": "r1", "symbol": "b", "horizon_days": 1, "status": "complete", "forward_return_pct": -2, "excess_return_pct": -1, "hit": 0, "stopped_out": 1},
    ]
    summary = cohort_summary(decisions, outcomes)
    assert summary["matched_complete_outcome_count"] == 2
    assert summary["shadow_admit_vs_abstain_1d_excess_delta_pct_points"] == 2
    assert summary["promotion_readiness"]["ready"] is False


def test_profit_monitor_separates_source_health_from_research_observations():
    with tempfile.TemporaryDirectory() as directory:
        artifact = Path(directory) / "source.json"
        artifact.write_text(json.dumps({"real_trading": False}), encoding="utf-8")
        health, alerts = source_health(datetime.now(timezone.utc), {"source": (artifact, 10)})
        assert health[0]["status"] == "ok"
        assert alerts == []
