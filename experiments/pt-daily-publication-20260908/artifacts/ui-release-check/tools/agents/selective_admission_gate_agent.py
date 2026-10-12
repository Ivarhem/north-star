#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.agents.lib.agent_contract import attach_contract
from tools.agents.lib.runtime import read_json, write_json_and_static
from tools.agents.recommendation_score_calibrator_agent import predict

OUT = Path("/tmp/selective_admission_gate_latest.json")


def number(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def pct_change(target, base):
    target, base = number(target), number(base)
    return (target / base - 1) * 100 if target is not None and base not in (None, 0) else None


def payoff(item: dict) -> dict:
    basis = item.get("validation_basis") or {}
    entry_plan = item.get("entry_plan") or basis.get("entry_plan") or {}
    entry = number(item.get("target_buy_price") or item.get("entry_price") or entry_plan.get("target_buy_price") or item.get("last_price"))
    upside = number(item.get("upside_1_pct") or item.get("upside_pct"))
    if upside is None:
        upside = pct_change(item.get("target_1") or item.get("target_price"), entry)
    downside = number(item.get("downside_stop_pct"))
    if downside is not None:
        downside = abs(downside)
    if downside is None:
        stop_return = pct_change(item.get("stop_reference") or item.get("stop_price"), entry)
        downside = abs(stop_return) if stop_return is not None else None
    ratio = upside / downside if upside is not None and downside not in (None, 0) else None
    return {
        "entry_price": entry,
        "target_upside_pct": round(upside, 3) if upside is not None else None,
        "stop_risk_pct": round(downside, 3) if downside is not None else None,
        "reward_risk_ratio": round(ratio, 3) if ratio is not None else None,
    }


def regime(item: dict) -> str:
    basis = item.get("validation_basis") or {}
    gate = item.get("regime_gate") or basis.get("regime_fit") or {}
    router = basis.get("strategy_context_router") or {}
    return str(
        item.get("market_regime_label")
        or basis.get("market_regime_label")
        or gate.get("regime")
        or (router.get("regime_context") or {}).get("regime")
        or "unknown"
    )


def is_fund_consensus(item: dict) -> bool:
    basis = item.get("validation_basis") or {}
    logic = str(item.get("logic") or item.get("strategy_id") or item.get("best_logic") or "").lower()
    return "fund" in logic or bool(basis.get("fund_consensus") or basis.get("fund_recommendation_consensus"))


def evaluate(item: dict, calibrator: dict, *, min_reward_risk: float = 1.3) -> dict:
    score = number(item.get("score"))
    horizon = str(item.get("horizon_days") or 20)
    model = (calibrator.get("models") or {}).get(horizon) or {}
    calibrated = predict(model.get("blocks") or [], score) if score is not None else {}
    metrics = payoff(item)
    market_regime = regime(item)
    blockers: list[str] = []
    labels: list[str] = []
    if metrics["reward_risk_ratio"] is None:
        blockers.append("payoff_asymmetry_missing")
    elif metrics["reward_risk_ratio"] < min_reward_risk:
        blockers.append("payoff_asymmetry_below_floor")
    if model.get("status") != "ready_shadow":
        blockers.append("calibration_unproven")
    elif calibrated.get("calibration_samples", 0) < 10:
        blockers.append("calibration_local_sample_gap")
    if calibrated.get("calibrated_hit_probability") is not None and calibrated["calibrated_hit_probability"] < 0.5:
        blockers.append("calibrated_hit_probability_below_half")
    if calibrated.get("expected_excess_return_pct") is not None and calibrated["expected_excess_return_pct"] <= 0:
        blockers.append("local_calibrated_excess_not_positive")
    if model.get("train_expected_excess_lcb95_pct") is not None and model["train_expected_excess_lcb95_pct"] <= 0:
        blockers.append("expected_excess_lcb_not_positive")
    if str(model.get("score_direction") or "").startswith("inverted") and score is not None and score >= 80:
        blockers.append("high_score_inversion_quarantine")
    if market_regime == "unknown":
        blockers.append("market_regime_unknown")
    if is_fund_consensus(item):
        if market_regime == "risk_on":
            blockers.append("risk_on_fund_consensus_quarantine")
        elif market_regime == "risk_off":
            labels.append("defensive_relative_alpha_only")
    decision = "shadow_abstain" if blockers else "shadow_admit"
    return {
        "symbol": item.get("symbol"),
        "market": item.get("market"),
        "score": score,
        "market_regime": market_regime,
        "decision": decision,
        "admitted": decision == "shadow_admit",
        "blockers": sorted(set(blockers)),
        "labels": labels,
        "payoff": metrics,
        "calibration": calibrated,
        "authority": "shadow_label_only",
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--recommendations", default="/tmp/recommendations_latest.json")
    parser.add_argument("--calibrator", default="/tmp/recommendation_score_calibrator_latest.json")
    parser.add_argument("--min-reward-risk", type=float, default=1.3)
    parser.add_argument("--output", default=str(OUT))
    args = parser.parse_args()
    recommendations = read_json(args.recommendations)
    calibrator = read_json(args.calibrator)
    items = [evaluate(item, calibrator, min_reward_risk=args.min_reward_risk) for item in recommendations.get("items") or []]
    admitted = [item for item in items if item["admitted"]]
    blocker_counts: dict[str, int] = {}
    for item in items:
        for blocker in item["blockers"]:
            blocker_counts[blocker] = blocker_counts.get(blocker, 0) + 1
    warnings = []
    if not items:
        warnings.append("no_current_recommendations")
    if items and not admitted:
        warnings.append("zero_shadow_admissions_cash_position")
    packet = {
        "run_at": datetime.now(timezone.utc).isoformat(),
        "mode": "selective_recommendation_admission_shadow",
        "real_trading": False,
        "authority": "shadow_only_no_recommendation_visibility_trade_or_order_mutation",
        "policy": {
            "allow_zero_recommendations": True,
            "cash_is_a_position": True,
            "minimum_reward_risk_ratio": args.min_reward_risk,
            "requires_positive_expected_excess_lcb": True,
            "requires_known_regime": True,
        },
        "items": items,
        "summary": {
            "candidate_count": len(items),
            "shadow_admitted_count": len(admitted),
            "shadow_abstained_count": len(items) - len(admitted),
            "coverage_pct": round(len(admitted) / len(items) * 100, 2) if items else 0,
            "blocker_counts": blocker_counts,
        },
        "warnings": warnings,
        "next_actions": ["Compare admitted and abstained cohort outcomes before any enforcement."],
    }
    attach_contract(
        packet, "selective_admission_gate_agent",
        status="watch" if warnings else "ok",
        outputs={"item_count": len(items), "admitted_count": len(admitted)},
        metrics=packet["summary"], warnings=warnings, next_actions=packet["next_actions"],
    )
    write_json_and_static(args.output, packet)
    print(json.dumps(packet, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
