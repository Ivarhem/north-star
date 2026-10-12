#!/usr/bin/env python3
from __future__ import annotations

import json
import math
import sqlite3
import statistics
import sys
from bisect import bisect_left, bisect_right
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from app.config import get_settings
from app.database import init_db
from tools.agents.lib.agent_contract import attach_contract, write_json_shared

OUT = Path("/tmp/extreme_direction_score_latest.json")
MIRRORS = [ROOT / "state/latest/extreme_direction_score_latest.json", ROOT / "static/extreme_direction_score_latest.json"]
FEATURES = {
    "adx14": [("technical_risk_context", "adx14"), ("validation_basis", "technical_risk_context", "adx14")],
    "return_20d_pct": [("technical_risk_context", "return_20d_pct"), ("validation_basis", "technical_risk_context", "return_20d_pct"), ("validation_basis", "symbol_20d_return_pct")],
    "disclosure_positive": [("disclosure_risk", "positive"), ("validation_basis", "disclosure_positive")],
    "mover_change_pct": [("mover_context", "change_pct"), ("validation_basis", "mover_context", "change_pct")],
    "volume_surge_vs_20d": [("technical_risk_context", "volume_surge_vs_20d"), ("validation_basis", "technical_risk_context", "volume_surge_vs_20d")],
    "mfi14": [("technical_risk_context", "mfi14"), ("validation_basis", "technical_risk_context", "mfi14")],
}


def nested(payload: dict[str, Any], path: tuple[str, ...]) -> Any:
    value: Any = payload
    for key in path:
        if not isinstance(value, dict) or key not in value:
            return None
        value = value[key]
    return value


def feature_vector(payload: dict[str, Any]) -> dict[str, float | None]:
    out: dict[str, float | None] = {}
    for name, paths in FEATURES.items():
        value = next((nested(payload, path) for path in paths if nested(payload, path) is not None), None)
        try:
            number = float(value) if value is not None else None
            out[name] = number if number is None or math.isfinite(number) else None
        except (TypeError, ValueError):
            out[name] = None
    return out


def load_dataset(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    conn.row_factory = sqlite3.Row
    rows = conn.execute(
        """
        WITH ranked AS (
          SELECT rh.id, rh.symbol, rh.payload_json, rh.score, ro.entry_date,
                 ro.max_favorable_excursion_pct AS mfe, ro.max_adverse_excursion_pct AS mae,
                 ROW_NUMBER() OVER (PARTITION BY ro.symbol, ro.entry_date ORDER BY rh.score DESC, rh.id DESC) AS rn
          FROM recommendation_outcomes ro
          JOIN recommendation_history rh ON rh.id=ro.recommendation_history_id
          WHERE ro.market='KR' AND ro.horizon_days=5
            AND ro.status IN ('complete','stopped_out')
            AND ro.max_favorable_excursion_pct IS NOT NULL
            AND ro.max_adverse_excursion_pct IS NOT NULL
        ) SELECT * FROM ranked WHERE rn=1 ORDER BY entry_date, symbol
        """
    ).fetchall()
    dataset = []
    for row in rows:
        mfe, mae = float(row["mfe"]), float(row["mae"])
        label = 1 if mfe >= 10 and mae > -6 else 0 if mae <= -10 and mfe < 6 else None
        if label is None:
            continue
        try:
            payload = json.loads(row["payload_json"] or "{}")
        except json.JSONDecodeError:
            continue
        dataset.append({"symbol": row["symbol"], "entry_date": row["entry_date"], "label": label, "features": feature_vector(payload), "mfe": mfe, "mae": mae})
    return dataset


def prepare(train: list[dict[str, Any]], rows: list[dict[str, Any]]) -> tuple[list[list[float]], dict[str, dict[str, float]]]:
    stats: dict[str, dict[str, float]] = {}
    for name in FEATURES:
        values = [float(row["features"][name]) for row in train if row["features"].get(name) is not None]
        median = statistics.median(values) if values else 0.0
        mean = statistics.fmean(values) if values else 0.0
        std = statistics.pstdev(values) if len(values) > 1 else 1.0
        stats[name] = {"median": median, "mean": mean, "std": max(std, 1e-6)}
    matrix = []
    for row in rows:
        matrix.append([max(-3.0, min(3.0, ((float(row["features"].get(name)) if row["features"].get(name) is not None else stats[name]["median"]) - stats[name]["mean"]) / stats[name]["std"])) for name in FEATURES])
    return matrix, stats


def fit_logistic(train: list[dict[str, Any]]) -> dict[str, Any]:
    matrix, stats = prepare(train, train)
    labels = [int(row["label"]) for row in train]
    pos, neg = sum(labels), len(labels) - sum(labels)
    weights = [0.0] * (len(FEATURES) + 1)
    if not pos or not neg:
        return {"weights": weights, "stats": stats, "train_up": pos, "train_down": neg}
    class_weight = {1: len(labels) / (2 * pos), 0: len(labels) / (2 * neg)}
    for step in range(1600):
        grad = [0.0] * len(weights)
        for x, y in zip(matrix, labels):
            z = max(-30.0, min(30.0, weights[0] + sum(w * v for w, v in zip(weights[1:], x))))
            error = (1.0 / (1.0 + math.exp(-z)) - y) * class_weight[y]
            grad[0] += error
            for index, value in enumerate(x, 1):
                grad[index] += error * value
        rate = 0.08 / (1.0 + step / 500)
        weights[0] -= rate * grad[0] / len(labels)
        for index in range(1, len(weights)):
            weights[index] -= rate * (grad[index] / len(labels) + 0.02 * weights[index])
    return {"weights": weights, "stats": stats, "train_up": pos, "train_down": neg}


def predict(model: dict[str, Any], features: dict[str, float | None]) -> tuple[float, list[dict[str, Any]], float]:
    stats, weights = model["stats"], model["weights"]
    values, present = [], 0
    for name in FEATURES:
        raw = features.get(name)
        if raw is not None:
            present += 1
        values.append(max(-3.0, min(3.0, ((float(raw) if raw is not None else stats[name]["median"]) - stats[name]["mean"]) / stats[name]["std"])))
    contributions = [{"feature": name, "value": features.get(name), "contribution": round(weights[index] * values[index - 1], 4)} for index, name in enumerate(FEATURES, 1)]
    z = max(-30.0, min(30.0, weights[0] + sum(item["contribution"] for item in contributions)))
    probability = 1.0 / (1.0 + math.exp(-z))
    contributions.sort(key=lambda item: abs(item["contribution"]), reverse=True)
    return probability, contributions[:3], present / len(FEATURES)


def auc(labels: list[int], probabilities: list[float]) -> float | None:
    positives = [p for y, p in zip(labels, probabilities) if y == 1]
    negatives = sorted(p for y, p in zip(labels, probabilities) if y == 0)
    if not positives or not negatives:
        return None
    wins = sum(bisect_left(negatives, p) + 0.5 * (bisect_right(negatives, p) - bisect_left(negatives, p)) for p in positives)
    return wins / (len(positives) * len(negatives))


def evaluate(model: dict[str, Any], rows: list[dict[str, Any]]) -> dict[str, Any]:
    labels, probabilities = [], []
    for row in rows:
        probability, _, _ = predict(model, row["features"])
        labels.append(int(row["label"])); probabilities.append(probability)
    up, down = sum(labels), len(labels) - sum(labels)
    up_recall = sum(p >= 0.5 for y, p in zip(labels, probabilities) if y == 1) / up if up else None
    down_recall = sum(p < 0.5 for y, p in zip(labels, probabilities) if y == 0) / down if down else None
    balanced = (up_recall + down_recall) / 2 if up_recall is not None and down_recall is not None else None
    return {"samples": len(rows), "up": up, "down": down, "auc": round(auc(labels, probabilities), 4) if auc(labels, probabilities) is not None else None, "balanced_accuracy": round(balanced, 4) if balanced is not None else None}


def main() -> None:
    init_db()
    conn = sqlite3.connect(get_settings().database_path)
    dataset = load_dataset(conn); conn.close()
    dates = sorted({row["entry_date"] for row in dataset})
    cutoff = dates[max(0, int(len(dates) * 0.7) - 1)] if dates else None
    train = [row for row in dataset if cutoff and row["entry_date"] <= cutoff]
    test = [row for row in dataset if cutoff and row["entry_date"] > cutoff]
    model = fit_logistic(train)
    validation = evaluate(model, test)
    exact_up = sum(row["mfe"] >= 29 and row["mae"] > -20 for row in dataset)
    exact_down = sum(row["mae"] <= -29 and row["mfe"] < 20 for row in dataset)
    validation_ok = validation.get("up", 0) >= 5 and validation.get("down", 0) >= 20 and (validation.get("auc") or 0) >= 0.55
    confidence = "medium" if validation_ok and exact_down >= 5 else "low"
    reliability_scale = round(max(0.0, min(1.0, ((validation.get("auc") or 0.5) - 0.5) / 0.2)), 4)
    try:
        recommendations = json.loads(Path("/tmp/recommendations_latest.json").read_text(encoding="utf-8"))
    except Exception:
        recommendations = {}
    items = []
    for item in recommendations.get("items") or []:
        if str(item.get("market") or "KR") != "KR":
            continue
        probability, drivers, coverage = predict(model, feature_vector(item))
        raw_score = (2 * probability - 1) * 100
        score = round(raw_score * reliability_scale, 1)
        items.append({"symbol": item.get("symbol"), "name": item.get("name"), "recommendation_action": item.get("action"), "extreme_direction_score": score, "raw_model_score": round(raw_score, 1), "upward_probability_proxy": round(probability, 4), "direction": "up" if score >= 20 else "down" if score <= -20 else "unclear", "confidence": confidence, "feature_coverage_pct": round(coverage * 100, 1), "top_drivers": drivers})
    items.sort(key=lambda row: abs(row["extreme_direction_score"]), reverse=True)
    warnings = []
    if confidence == "low":
        warnings.append("exact lower-limit samples or out-of-time validation remain too sparse; shadow only")
    packet = {"run_at": datetime.now(timezone.utc).isoformat(), "mode": "extreme_direction_shadow_score", "real_trading": False, "shadow_only": True, "policy": "never changes recommendation, committee, buy, sell, or order gates", "score_definition": "raw signed class-balanced probability score multiplied by out-of-time AUC reliability", "training": {"label": "5D up: MFE>=10 and MAE>-6; down: MAE<=-10 and MFE<6", "dedupe": "one highest-score row per symbol and entry_date", "feature_z_clip": 3.0, "temporal_cutoff": cutoff, "samples": len(dataset), "train_samples": len(train), "train_up": model.get("train_up"), "train_down": model.get("train_down"), "exact_limit_proxy_up": exact_up, "exact_limit_proxy_down": exact_down, "features": list(FEATURES), "coefficients": {name: round(model["weights"][index], 5) for index, name in enumerate(FEATURES, 1)}}, "validation": {**validation, "reliability_scale": reliability_scale}, "model_confidence": confidence, "summary": {"scored_count": len(items), "up_count": sum(row["direction"] == "up" for row in items), "down_count": sum(row["direction"] == "down" for row in items), "unclear_count": sum(row["direction"] == "unclear" for row in items)}, "items": items[:200]}
    attach_contract(packet, "extreme_direction_score_agent", status="ok" if validation_ok else "degraded", outputs={"scored_count": len(items), "shadow_only": True}, metrics={**packet["summary"], **validation}, warnings=warnings, next_actions=["Collect more event-level lower-limit samples before any gate use."] if warnings else [])
    write_json_shared(OUT, packet)
    for path in MIRRORS:
        write_json_shared(path, packet)
    print(json.dumps(packet, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
