#!/usr/bin/env python3
from __future__ import annotations

import json
import os
import sqlite3
import statistics
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.config import get_settings
from app.database import init_db
from tools.agents.lib.agent_contract import attach_contract
from tools.agents.lib.runtime import write_json_and_static
from tools.agents.lib.recommendation_history_payload import decode_recommendation_payload

OUT = Path("/tmp/profit_improvement_monitor_latest.json")
LEDGER = ROOT / "state" / "measurement" / "profit_improvement_shadow_decisions.jsonl"
MAX_LEDGER_ROWS = 5000
MIN_MATURE_COHORT_SAMPLES = 30

SOURCES = {
    "recommendations": (Path("/tmp/recommendations_latest.json"), 150),
    "score_calibrator": (Path("/tmp/recommendation_score_calibrator_latest.json"), 150),
    "selective_admission": (Path("/tmp/selective_admission_gate_latest.json"), 150),
    "horizon_router": (Path("/tmp/recommendation_horizon_router_latest.json"), 150),
    "multiple_testing_guard": (Path("/tmp/multiple_testing_guard_latest.json"), 150),
    "agent_ablation": (Path("/tmp/agent_ablation_evaluation_latest.json"), 30 * 60),
}


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def read_json(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def read_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            row = json.loads(line)
        except Exception:
            continue
        if isinstance(row, dict):
            rows.append(row)
    return rows


def write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text("".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in rows[-MAX_LEDGER_ROWS:]), encoding="utf-8")
    os.replace(temp, path)


def source_health(now: datetime, sources: dict[str, tuple[Path, int]] = SOURCES) -> tuple[list[dict], list[str]]:
    health, alerts = [], []
    for name, (path, stale_after_minutes) in sources.items():
        payload = read_json(path)
        age = max(0.0, (now.timestamp() - path.stat().st_mtime) / 60) if path.exists() else None
        problems = []
        if not path.exists() or not payload:
            problems.append("missing_or_invalid_artifact")
        if age is not None and age > stale_after_minutes:
            problems.append(f"stale_age_minutes={age:.1f}")
        if payload and payload.get("real_trading") is not False:
            problems.append("paper_safety_boundary_missing")
        if problems:
            alerts.extend(f"{name}:{problem}" for problem in problems)
        health.append({
            "source": name, "path": str(path), "age_minutes": round(age, 1) if age is not None else None,
            "stale_after_minutes": stale_after_minutes,
            "status": "needs_attention" if problems else "ok", "problems": problems,
        })
    return health, alerts


def current_decisions(now: datetime, packets: dict[str, dict]) -> list[dict]:
    recommendations = packets["recommendations"]
    admission = packets["selective_admission"]
    horizon = packets["horizon_router"]
    source_run_at = str(recommendations.get("run_at") or "")
    admission_by_symbol = {str(item.get("symbol")): item for item in admission.get("items") or []}
    horizon_by_symbol = {str(item.get("symbol")): item for item in horizon.get("items") or []}
    rows = []
    for recommendation in recommendations.get("items") or []:
        symbol = str(recommendation.get("symbol") or "")
        if not symbol or not source_run_at:
            continue
        gate = admission_by_symbol.get(symbol) or {}
        route = horizon_by_symbol.get(symbol) or {}
        rows.append({
            "key": f"{source_run_at}|{symbol}",
            "source_recommendation_run_at": source_run_at,
            "symbol": symbol,
            "market": recommendation.get("market"),
            "score": recommendation.get("score"),
            "admission_decision": gate.get("decision") or "unknown",
            "admission_blockers": gate.get("blockers") or [],
            "recommended_horizon_days": route.get("recommended_horizon_days"),
            "horizon_decision": route.get("decision") or "unknown",
            "recorded_at": now.isoformat(),
            "real_trading": False,
        })
    return rows


def merge_decisions(existing: list[dict], current: list[dict]) -> list[dict]:
    merged = {str(row.get("key")): row for row in existing if row.get("key")}
    for row in current:
        prior = merged.get(row["key"]) or {}
        merged[row["key"]] = {**prior, **row, "recorded_at": prior.get("recorded_at") or row["recorded_at"]}
    return sorted(merged.values(), key=lambda row: (str(row.get("source_recommendation_run_at")), str(row.get("symbol"))))[-MAX_LEDGER_ROWS:]


def average(values: list[float]) -> float | None:
    return round(statistics.fmean(values), 4) if values else None


def cohort_summary(decisions: list[dict], outcome_rows: list[dict]) -> dict:
    decision_by_key = {
        (str(row.get("source_recommendation_run_at")), str(row.get("symbol"))): row for row in decisions
    }
    groups: dict[tuple[str, int], list[dict]] = defaultdict(list)
    routed_match: list[dict] = []
    for outcome in outcome_rows:
        decision = decision_by_key.get((str(outcome.get("run_at")), str(outcome.get("symbol"))))
        if not decision:
            continue
        status = str(outcome.get("status") or "")
        if status not in {"complete", "stopped_out"}:
            continue
        horizon = int(outcome.get("horizon_days") or 0)
        groups[(str(decision.get("admission_decision") or "unknown"), horizon)].append(outcome)
        if decision.get("recommended_horizon_days") == horizon:
            routed_match.append(outcome)
    by_decision_horizon = []
    for (decision, horizon), rows in sorted(groups.items()):
        returns = [float(row.get("forward_return_pct") or 0) for row in rows]
        excess = [float(row.get("excess_return_pct") or 0) for row in rows]
        by_decision_horizon.append({
            "admission_decision": decision, "horizon_days": horizon, "complete_samples": len(rows),
            "avg_return_pct": average(returns), "avg_excess_return_pct": average(excess),
            "hit_rate_pct": round(sum(bool(row.get("hit")) for row in rows) / len(rows) * 100, 2),
            "stopped_out_rate_pct": round(sum(bool(row.get("stopped_out")) for row in rows) / len(rows) * 100, 2),
        })
    admit_1d = next((row for row in by_decision_horizon if row["admission_decision"] == "shadow_admit" and row["horizon_days"] == 1), {})
    abstain_1d = next((row for row in by_decision_horizon if row["admission_decision"] == "shadow_abstain" and row["horizon_days"] == 1), {})
    enough = min(int(admit_1d.get("complete_samples") or 0), int(abstain_1d.get("complete_samples") or 0)) >= 100
    delta = None
    if admit_1d.get("avg_excess_return_pct") is not None and abstain_1d.get("avg_excess_return_pct") is not None:
        delta = round(admit_1d["avg_excess_return_pct"] - abstain_1d["avg_excess_return_pct"], 4)
    return {
        "matched_complete_outcome_count": sum(row["complete_samples"] for row in by_decision_horizon),
        "routed_horizon_complete_count": len(routed_match),
        "by_admission_decision_horizon": by_decision_horizon,
        "shadow_admit_vs_abstain_1d_excess_delta_pct_points": delta,
        "promotion_readiness": {
            "ready": bool(enough and delta is not None and delta > 0 and (admit_1d.get("avg_excess_return_pct") or 0) > 0),
            "minimum_samples_each": 100,
            "enough_samples": enough,
            "policy": "later outcome evidence only; readiness never mutates recommendation or order behavior",
        },
    }


def load_outcomes(decisions: list[dict]) -> list[dict]:
    if not decisions:
        return []
    init_db()
    conn = sqlite3.connect(get_settings().database_path)
    conn.row_factory = sqlite3.Row
    rows = conn.execute(
        """
        SELECT rh.run_at, rh.symbol, ro.horizon_days, ro.status, ro.forward_return_pct,
               ro.excess_return_pct, ro.hit, ro.stopped_out
        FROM recommendation_outcomes ro
        JOIN recommendation_history rh ON rh.id = ro.recommendation_history_id
        WHERE ro.status IN ('complete', 'stopped_out')
        ORDER BY ro.updated_at DESC
        LIMIT 30000
        """
    ).fetchall()
    conn.close()
    keys = {(str(row.get("source_recommendation_run_at")), str(row.get("symbol"))) for row in decisions}
    return [dict(row) for row in rows if (str(row["run_at"]), str(row["symbol"])) in keys]


def load_recommendation_outcomes(limit: int = 30000, horizon_days: int = 1) -> list[dict]:
    """Load later outcomes with the recommendation-time context used for cohort diagnosis."""
    init_db()
    conn = sqlite3.connect(get_settings().database_path)
    conn.row_factory = sqlite3.Row
    rows = conn.execute(
        """
        SELECT rh.run_at, rh.symbol, rh.market, rh.strategy_id, rh.payload_json,
               ro.horizon_days, ro.status, ro.forward_return_pct, ro.excess_return_pct,
               ro.hit, ro.stopped_out, ro.updated_at AS outcome_observed_at
        FROM recommendation_outcomes ro
        JOIN recommendation_history rh ON rh.id = ro.recommendation_history_id
        WHERE ro.status IN ('complete', 'stopped_out') AND ro.horizon_days = ?
        ORDER BY ro.updated_at DESC
        LIMIT ?
        """,
        (horizon_days, limit),
    ).fetchall()
    conn.close()
    decoded = []
    for raw in rows:
        row = dict(raw)
        try:
            payload = decode_recommendation_payload(row.pop("payload_json") or "")
        except Exception:
            payload = {}
        validation = payload.get("validation_basis") or {}
        row.update({
            "market": row.get("market") or payload.get("market") or "unknown",
            "market_regime": payload.get("market_regime_label") or validation.get("market_regime_label") or "unknown",
            "logic": payload.get("logic") or payload.get("best_logic") or row.get("strategy_id") or "unknown",
            "bucket": payload.get("recommendation_bucket") or payload.get("bucket") or "unknown",
        })
        decoded.append(row)
    return decoded


def recommendation_performance_cohorts(rows: list[dict], minimum_samples: int = MIN_MATURE_COHORT_SAMPLES) -> dict:
    dimensions = ("market", "market_regime", "logic", "bucket")
    groups: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for row in rows:
        for dimension in dimensions:
            groups[(dimension, str(row.get(dimension) or "unknown"))].append(row)
    cohorts = []
    for (dimension, value), members in groups.items():
        excess = [float(row.get("excess_return_pct") or 0) for row in members]
        returns = [float(row.get("forward_return_pct") or 0) for row in members]
        mature = len(members) >= minimum_samples
        avg_excess = average(excess)
        standard_error = statistics.stdev(excess) / (len(excess) ** 0.5) if len(excess) > 1 else None
        upper_95 = round(float(avg_excess) + 1.96 * standard_error, 4) if avg_excess is not None and standard_error is not None else None
        cohorts.append({
            "dimension": dimension, "value": value, "complete_samples": len(members), "mature": mature,
            "avg_return_pct": average(returns), "avg_excess_return_pct": avg_excess,
            "excess_return_upper_95_pct": upper_95,
            "negative_edge_confident_95": bool(mature and upper_95 is not None and upper_95 < 0),
            "routing_eligible": value != "unknown" and not (dimension == "bucket" and value == "rejected"),
            "hit_rate_pct": round(sum(bool(row.get("hit")) for row in members) / len(members) * 100, 2),
            "stopped_out_rate_pct": round(sum(bool(row.get("stopped_out")) for row in members) / len(members) * 100, 2),
        })
    mature = [row for row in cohorts if row["mature"]]
    worst = sorted((row for row in mature if row.get("negative_edge_confident_95") and row.get("routing_eligible")), key=lambda row: row["avg_excess_return_pct"])
    best = sorted((row for row in mature if (row.get("avg_excess_return_pct") or 0) > 0), key=lambda row: row["avg_excess_return_pct"], reverse=True)
    queue = [{
        "target_dimension": row["dimension"], "target": row["value"], "complete_samples": row["complete_samples"],
        "avg_excess_return_pct": row["avg_excess_return_pct"], "action": "bounded_out_of_sample_validation",
        "authority": "proposal_only_no_threshold_or_trade_mutation",
        "success_criteria": {"minimum_later_samples": minimum_samples, "avg_excess_return_pct": "> 0", "tail_risk": "no_regression"},
    } for row in worst[:8]]
    return {
        "minimum_mature_samples": minimum_samples,
        "complete_outcome_count": len(rows),
        "cohorts": sorted(cohorts, key=lambda row: (row["dimension"], -row["complete_samples"], row["value"])),
        "worst_mature_cohorts": worst[:12],
        "best_mature_cohorts": best[:12],
        "bounded_validation_queue": queue,
        "outcome_cutoff_at": max((str(row.get("outcome_observed_at") or "") for row in rows), default=None),
        "feature_time_policy": "market/regime/logic/bucket are decoded only from the recommendation-time payload; outcomes are joined later",
        "multiple_comparison_policy": "routing is hypothesis generation only and requires a negative 95% upper confidence bound; no policy inference or promotion",
        "policy": "later outcomes only; cohort routing cannot mutate recommendation thresholds, promotion, or orders",
    }


def main() -> None:
    now = now_utc()
    packets = {name: read_json(path) for name, (path, _) in SOURCES.items()}
    health, operational_alerts = source_health(now)
    current = current_decisions(now, packets)
    decisions = merge_decisions(read_jsonl(LEDGER), current)
    write_jsonl(LEDGER, decisions)
    cohorts = cohort_summary(decisions, load_outcomes(decisions))
    performance_cohorts = recommendation_performance_cohorts(load_recommendation_outcomes())
    score_summary = packets["score_calibrator"].get("summary") or {}
    admission_summary = packets["selective_admission"].get("summary") or {}
    multiple_summary = packets["multiple_testing_guard"].get("summary") or {}
    ablation_summary = packets["agent_ablation"].get("summary") or {}
    observations = []
    if int(score_summary.get("inverted_horizon_count") or 0):
        observations.append("score_inversion_under_observation")
    if current and int(admission_summary.get("shadow_admitted_count") or 0) == 0:
        observations.append("zero_shadow_admissions_cash_position")
    if multiple_summary.get("pbo") is None:
        observations.append("strategy_pbo_unproven")
    if int(ablation_summary.get("negative_contribution_count") or 0):
        observations.append("negative_predictive_voice_candidates_require_later_return_review")
    if cohorts["matched_complete_outcome_count"] == 0:
        observations.append("shadow_decisions_waiting_for_later_outcomes")
    status = "needs_attention" if operational_alerts else "ok"
    packet = {
        "run_at": now.isoformat(),
        "mode": "profit_improvement_shadow_monitor",
        "status": status,
        "real_trading": False,
        "authority": "monitoring_only_no_recommendation_threshold_lifecycle_weight_exit_or_order_mutation",
        "source_health": health,
        "operational_alerts": operational_alerts,
        "research_observations": observations,
        "cohort_evaluation": cohorts,
        "recommendation_performance_cohorts": performance_cohorts,
        "bounded_validation_queue": performance_cohorts["bounded_validation_queue"],
        "summary": {
            "source_count": len(health),
            "healthy_source_count": sum(row["status"] == "ok" for row in health),
            "operational_alert_count": len(operational_alerts),
            "research_observation_count": len(observations),
            "current_decision_count": len(current),
            "decision_ledger_count": len(decisions),
            "current_shadow_admitted_count": int(admission_summary.get("shadow_admitted_count") or 0),
            "current_shadow_abstained_count": int(admission_summary.get("shadow_abstained_count") or 0),
            "matched_complete_outcome_count": cohorts["matched_complete_outcome_count"],
            "promotion_ready": cohorts["promotion_readiness"]["ready"],
            "completed_recommendation_outcome_count": performance_cohorts["complete_outcome_count"],
            "mature_negative_cohort_count": len(performance_cohorts["worst_mature_cohorts"]),
            "bounded_validation_queue_count": len(performance_cohorts["bounded_validation_queue"]),
        },
        "next_actions": (
            ["Repair stale/missing/unsafe source artifacts before interpreting shadow performance."]
            if operational_alerts else
            ["Continue accumulating later outcomes; do not promote from same-run observations."]
        ),
    }
    attach_contract(
        packet, "profit_improvement_monitor_agent", status=status,
        outputs={"decision_ledger_count": len(decisions)},
        metrics=packet["summary"], warnings=operational_alerts, next_actions=packet["next_actions"],
    )
    write_json_and_static(OUT, packet)
    print(json.dumps(packet, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
