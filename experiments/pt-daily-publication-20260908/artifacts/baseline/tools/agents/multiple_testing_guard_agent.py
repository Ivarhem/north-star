#!/usr/bin/env python3
from __future__ import annotations

import itertools
import json
import math
import sqlite3
import statistics
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from statistics import NormalDist

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.config import get_settings
from app.database import init_db, list_strategy_registry
from tools.agents.lib.agent_contract import attach_contract
from tools.agents.lib.runtime import write_json_and_static

OUT = Path("/tmp/multiple_testing_guard_latest.json")
MIN_SAMPLES = 30


def sharpe(values: list[float]) -> float:
    if len(values) < 2:
        return 0.0
    deviation = statistics.stdev(values)
    return statistics.fmean(values) / deviation if deviation else 0.0


def skewness(values: list[float]) -> float:
    if len(values) < 3:
        return 0.0
    center, deviation = statistics.fmean(values), statistics.stdev(values)
    return statistics.fmean(((value - center) / deviation) ** 3 for value in values) if deviation else 0.0


def kurtosis(values: list[float]) -> float:
    if len(values) < 4:
        return 3.0
    center, deviation = statistics.fmean(values), statistics.stdev(values)
    return statistics.fmean(((value - center) / deviation) ** 4 for value in values) if deviation else 3.0


def expected_max_sharpe(num_trials: int, trial_sharpe_std: float) -> float:
    if num_trials <= 1 or trial_sharpe_std <= 0:
        return 0.0
    normal = NormalDist()
    gamma = 0.5772156649
    first = normal.inv_cdf(1 - 1 / num_trials)
    second = normal.inv_cdf(1 - 1 / (num_trials * math.e))
    return trial_sharpe_std * ((1 - gamma) * first + gamma * second)


def deflated_sharpe_probability(values: list[float], benchmark_sharpe: float) -> float | None:
    if len(values) < 3:
        return None
    observed = sharpe(values)
    denominator_sq = 1 - skewness(values) * observed + ((kurtosis(values) - 1) / 4) * observed * observed
    if denominator_sq <= 0:
        return None
    z_score = (observed - benchmark_sharpe) * math.sqrt(len(values) - 1) / math.sqrt(denominator_sq)
    return NormalDist().cdf(z_score)


def pbo_cscv(period_returns: dict[str, dict[str, float]], slices: int = 8) -> dict:
    periods = sorted(period_returns)
    logics = sorted({logic for values in period_returns.values() for logic in values})
    if len(periods) < slices or len(logics) < 3:
        return {"status": "unproven", "pbo": None, "split_count": 0, "period_count": len(periods), "logic_count": len(logics)}
    folds = [periods[index::slices] for index in range(slices)]
    lambdas = []
    combinations = list(itertools.combinations(range(slices), slices // 2))[:70]
    for train_indices in combinations:
        train_set = {period for index in train_indices for period in folds[index]}
        test_set = set(periods) - train_set
        train_scores, test_scores = {}, {}
        for logic in logics:
            train = [period_returns[period][logic] for period in train_set if logic in period_returns[period]]
            test = [period_returns[period][logic] for period in test_set if logic in period_returns[period]]
            if len(train) >= 3 and len(test) >= 3:
                train_scores[logic], test_scores[logic] = sharpe(train), sharpe(test)
        if len(train_scores) < 3:
            continue
        selected = max(train_scores, key=train_scores.get)
        ranked = sorted(test_scores, key=test_scores.get)
        if selected not in ranked or len(ranked) < 2:
            continue
        percentile = ranked.index(selected) / (len(ranked) - 1)
        clipped = min(1 - 1e-6, max(1e-6, percentile))
        lambdas.append(math.log(clipped / (1 - clipped)))
    return {
        "status": "measured" if lambdas else "unproven",
        "pbo": round(sum(value <= 0 for value in lambdas) / len(lambdas), 6) if lambdas else None,
        "split_count": len(lambdas), "period_count": len(periods), "logic_count": len(logics),
    }


def main() -> None:
    init_db()
    conn = sqlite3.connect(get_settings().database_path)
    conn.row_factory = sqlite3.Row
    rows = conn.execute(
        """
        SELECT substr(COALESCE(ro.entry_date, ro.run_at), 1, 10) AS period,
               COALESCE(rh.strategy_id, 'unknown') AS logic, ro.excess_return_pct
        FROM recommendation_outcomes ro
        JOIN recommendation_history rh ON rh.id = ro.recommendation_history_id
        WHERE ro.status IN ('complete', 'stopped_out') AND ro.excess_return_pct IS NOT NULL
        ORDER BY period ASC
        LIMIT 20000
        """
    ).fetchall()
    conn.close()
    by_logic: dict[str, list[float]] = defaultdict(list)
    by_period_logic: dict[str, dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
    for row in rows:
        logic, value = str(row["logic"]), float(row["excess_return_pct"])
        by_logic[logic].append(value)
        by_period_logic[str(row["period"])][logic].append(value)
    period_returns = {
        period: {logic: statistics.fmean(values) for logic, values in logic_rows.items()}
        for period, logic_rows in by_period_logic.items()
    }
    trial_sharpes = [sharpe(values) for values in by_logic.values() if len(values) >= MIN_SAMPLES]
    trial_std = statistics.stdev(trial_sharpes) if len(trial_sharpes) > 1 else 0.0
    benchmark = expected_max_sharpe(max(1, len(by_logic)), trial_std)
    pbo = pbo_cscv(period_returns)
    registry = {str(row.get("logic")): row for row in list_strategy_registry()}
    all_logics = sorted(set(registry) | set(by_logic))
    items = []
    for logic in all_logics:
        values = by_logic.get(logic) or []
        dsr = deflated_sharpe_probability(values, benchmark)
        avg_excess = statistics.fmean(values) if values else None
        blockers = []
        if len(values) < MIN_SAMPLES:
            blockers.append("minimum_samples_not_met")
        if avg_excess is None or avg_excess <= 0:
            blockers.append("net_excess_not_positive")
        if dsr is None or dsr < 0.95:
            blockers.append("deflated_sharpe_below_0_95")
        if pbo.get("pbo") is None or pbo["pbo"] > 0.2:
            blockers.append("pbo_above_0_20_or_unproven")
        items.append({
            "logic": logic,
            "registry_status": (registry.get(logic) or {}).get("status"),
            "samples": len(values),
            "trade_level_sharpe": round(sharpe(values), 6) if values else None,
            "avg_excess_return_pct": round(avg_excess, 4) if avg_excess is not None else None,
            "deflated_sharpe_probability": round(dsr, 6) if dsr is not None else None,
            "pbo": pbo.get("pbo"),
            "shadow_promotion_eligible": not blockers,
            "blockers": blockers,
            "authority": "shadow_statistical_gate_only",
        })
    packet = {
        "run_at": datetime.now(timezone.utc).isoformat(),
        "mode": "strategy_multiple_testing_guard_shadow",
        "real_trading": False,
        "authority": "shadow_only_no_strategy_status_promotion_or_order_mutation",
        "policy": {
            "minimum_samples": MIN_SAMPLES,
            "minimum_dsr_probability": 0.95,
            "maximum_pbo": 0.2,
            "positive_net_excess_required": True,
            "trial_count": len(by_logic),
            "expected_max_sharpe_benchmark": round(benchmark, 6),
        },
        "pbo_cscv": pbo,
        "items": items,
        "summary": {
            "strategy_count": len(items),
            "shadow_promotion_eligible_count": sum(item["shadow_promotion_eligible"] for item in items),
            "blocked_count": sum(not item["shadow_promotion_eligible"] for item in items),
            "completed_outcome_count": len(rows),
            "pbo": pbo.get("pbo"),
        },
        "warnings": ["pbo_unproven"] if pbo.get("pbo") is None else [],
        "next_actions": ["Keep lifecycle promotion blocked until DSR, PBO, OOS, cost, and regime evidence all pass."],
    }
    attach_contract(
        packet, "multiple_testing_guard_agent",
        status="watch" if packet["warnings"] else "ok",
        outputs={"strategy_count": len(items)}, metrics=packet["summary"],
        warnings=packet["warnings"], next_actions=packet["next_actions"],
    )
    write_json_and_static(OUT, packet)
    print(json.dumps(packet, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
