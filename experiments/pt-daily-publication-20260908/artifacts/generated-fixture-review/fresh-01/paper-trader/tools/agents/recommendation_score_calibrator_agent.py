#!/usr/bin/env python3
from __future__ import annotations

import json
import math
import sqlite3
import statistics
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.config import get_settings
from app.database import init_db
from tools.agents.lib.agent_contract import attach_contract
from tools.agents.lib.runtime import write_json_and_static

OUT = Path("/tmp/recommendation_score_calibrator_latest.json")
MIN_TRAIN = 30


def mean(values: list[float]) -> float | None:
    return statistics.fmean(values) if values else None


def lower_mean_bound(values: list[float]) -> float | None:
    if not values:
        return None
    center = statistics.fmean(values)
    if len(values) < 2:
        return center
    return center - 1.96 * statistics.stdev(values) / math.sqrt(len(values))


def pava(points: list[tuple[float, float, float]]) -> list[dict]:
    """Pool adjacent score groups until predicted hit probability is monotonic."""
    blocks: list[dict] = []
    grouped: dict[float, list[tuple[float, float]]] = defaultdict(list)
    for score, outcome, excess in points:
        grouped[score].append((outcome, excess))
    for score, values in sorted(grouped.items()):
        blocks.append({
            "score_low": score, "score_high": score, "n": len(values),
            "hits": sum(outcome for outcome, _ in values),
            "excess_sum": sum(excess for _, excess in values),
        })
        while len(blocks) > 1:
            left, right = blocks[-2], blocks[-1]
            if left["hits"] / left["n"] <= right["hits"] / right["n"]:
                break
            blocks[-2:] = [{
                "score_low": left["score_low"], "score_high": right["score_high"],
                "n": left["n"] + right["n"], "hits": left["hits"] + right["hits"],
                "excess_sum": left["excess_sum"] + right["excess_sum"],
            }]
    return [{
        **block,
        "calibrated_hit_probability": round(block["hits"] / block["n"], 6),
        "expected_excess_return_pct": round(block["excess_sum"] / block["n"], 4),
    } for block in blocks]


def predict(blocks: list[dict], score: float) -> dict:
    if not blocks:
        return {}
    match = next((block for block in blocks if block["score_low"] <= score <= block["score_high"]), None)
    if match is None:
        match = min(blocks, key=lambda block: min(abs(score - block["score_low"]), abs(score - block["score_high"])))
    return {
        "calibrated_hit_probability": match["calibrated_hit_probability"],
        "expected_excess_return_pct": match["expected_excess_return_pct"],
        "calibration_samples": match["n"],
        "score_range": [match["score_low"], match["score_high"]],
    }


def brier(rows: list[tuple[float, float]], probability_fn) -> float | None:
    if not rows:
        return None
    return round(statistics.fmean((float(probability_fn(score)) - outcome) ** 2 for score, outcome in rows), 6)


def build_model(rows: list[dict], min_train: int = MIN_TRAIN) -> dict:
    rows = sorted(rows, key=lambda row: (str(row.get("run_at") or ""), float(row.get("score") or 0)))
    split = max(min_train, int(len(rows) * 0.8))
    split = min(split, len(rows))
    train, holdout = rows[:split], rows[split:]
    points = [(float(row["score"]), float(row["hit"]), float(row.get("excess_return_pct") or 0)) for row in train]
    blocks = pava(points) if len(train) >= min_train else []
    score_values = [point[0] for point in points]
    hit_values = [point[1] for point in points]
    excess_values = [point[2] for point in points]
    hit_covariance = (
        statistics.fmean((score - statistics.fmean(score_values)) * (hit - statistics.fmean(hit_values)) for score, hit, _ in points)
        if len(points) > 1 and len(set(score_values)) > 1 else 0.0
    )
    excess_covariance = (
        statistics.fmean((score - statistics.fmean(score_values)) * (excess - statistics.fmean(excess_values)) for score, _, excess in points)
        if len(points) > 1 and len(set(score_values)) > 1 else 0.0
    )
    holdout_pairs = [(float(row["score"]), float(row["hit"])) for row in holdout]
    raw_brier = brier(holdout_pairs, lambda score: max(0.0, min(1.0, score / 100)))
    calibrated_brier = brier(
        holdout_pairs,
        lambda score: (predict(blocks, score).get("calibrated_hit_probability") if blocks else 0.5),
    )
    excess = [float(row.get("excess_return_pct") or 0) for row in train]
    return {
        "train_samples": len(train),
        "holdout_samples": len(holdout),
        "blocks": blocks,
        "score_direction": (
            "inverted_hit_and_excess" if hit_covariance < 0 and excess_covariance < 0
            else "inverted_hit" if hit_covariance < 0
            else "inverted_excess" if excess_covariance < 0
            else "aligned"
        ),
        "score_hit_covariance": round(hit_covariance, 6),
        "score_excess_covariance": round(excess_covariance, 6),
        "train_expected_excess_return_pct": round(mean(excess) or 0, 4),
        "train_expected_excess_lcb95_pct": round(lower_mean_bound(excess) or 0, 4),
        "holdout_raw_brier": raw_brier,
        "holdout_calibrated_brier": calibrated_brier,
        "holdout_improved": (
            calibrated_brier is not None and raw_brier is not None and calibrated_brier <= raw_brier
        ),
        "status": "ready_shadow" if blocks and len(holdout) >= 10 else "unproven",
    }


def main() -> None:
    init_db()
    conn = sqlite3.connect(get_settings().database_path)
    conn.row_factory = sqlite3.Row
    rows = conn.execute(
        """
        SELECT ro.run_at, ro.horizon_days, ro.hit, ro.excess_return_pct, rh.score
        FROM recommendation_outcomes ro
        JOIN recommendation_history rh ON rh.id = ro.recommendation_history_id
        WHERE ro.status IN ('complete', 'stopped_out')
          AND ro.hit IS NOT NULL AND rh.score IS NOT NULL
        ORDER BY ro.run_at ASC
        LIMIT 10000
        """
    ).fetchall()
    conn.close()
    grouped: dict[int, list[dict]] = defaultdict(list)
    for row in rows:
        grouped[int(row["horizon_days"])].append(dict(row))
    models = {str(horizon): build_model(items) for horizon, items in sorted(grouped.items())}
    warnings = []
    if not models:
        warnings.append("no_completed_scored_outcomes")
    if any(model["score_direction"].startswith("inverted") for model in models.values()):
        warnings.append("score_direction_inverted")
    if not any(model["status"] == "ready_shadow" for model in models.values()):
        warnings.append("no_calibration_model_ready")
    packet = {
        "run_at": datetime.now(timezone.utc).isoformat(),
        "mode": "time_ordered_isotonic_score_calibration_shadow",
        "real_trading": False,
        "authority": "measurement_only_no_recommendation_no_threshold_no_order",
        "policy": {
            "fit": "oldest_80_percent_train_newest_20_percent_holdout",
            "monotonicity": "nondecreasing_hit_probability; inverted raw ordering is pooled toward neutral",
            "minimum_train_samples": MIN_TRAIN,
            "promotion_enabled": False,
        },
        "models": models,
        "summary": {
            "sample_count": len(rows),
            "horizon_count": len(models),
            "ready_horizon_count": sum(model["status"] == "ready_shadow" for model in models.values()),
            "inverted_horizon_count": sum(model["score_direction"].startswith("inverted") for model in models.values()),
        },
        "warnings": warnings,
        "next_actions": ["Use calibrated probabilities only in the paper-only selective admission shadow gate."],
    }
    attach_contract(
        packet, "recommendation_score_calibrator_agent",
        status="watch" if warnings else "ok",
        outputs={"horizon_count": len(models)}, metrics=packet["summary"],
        warnings=warnings, next_actions=packet["next_actions"],
    )
    write_json_and_static(OUT, packet)
    print(json.dumps(packet, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
