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
from tools.agents.lib.runtime import read_json, write_json_and_static

OUT = Path("/tmp/recommendation_horizon_router_latest.json")
HORIZONS = (1, 5, 20)
MIN_SAMPLES = 20


def percentile(values: list[float], fraction: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    index = max(0, min(len(ordered) - 1, math.ceil(len(ordered) * fraction) - 1))
    return ordered[index]


def profile(values: list[dict]) -> dict:
    excess = [float(row.get("excess_return_pct") or 0) for row in values]
    returns = [float(row.get("forward_return_pct") or 0) for row in values]
    return {
        "samples": len(values),
        "avg_return_pct": round(statistics.fmean(returns), 3) if returns else None,
        "avg_excess_return_pct": round(statistics.fmean(excess), 3) if excess else None,
        "p10_excess_return_pct": round(percentile(excess, 0.1), 3) if excess else None,
        "hit_rate_pct": round(sum(bool(row.get("hit")) for row in values) / len(values) * 100, 2) if values else None,
        "stopped_out_rate_pct": round(sum(bool(row.get("stopped_out")) for row in values) / len(values) * 100, 2) if values else None,
    }


def route(logic: str, profiles: dict[int, dict]) -> dict:
    eligible = [
        (horizon, row) for horizon, row in profiles.items()
        if row["samples"] >= MIN_SAMPLES and (row.get("avg_excess_return_pct") or 0) > 0
    ]
    if not eligible:
        return {
            "logic": logic, "decision": "shadow_abstain", "recommended_horizon_days": None,
            "reason": "no horizon has enough samples and positive average excess return",
            "expiry_policy": "do_not_open_from_horizon_evidence",
        }
    horizon, selected = max(
        eligible,
        key=lambda pair: ((pair[1].get("avg_excess_return_pct") or -999), (pair[1].get("p10_excess_return_pct") or -999)),
    )
    exit_policy = {
        1: "fast_loss_cut_plus_end_of_day_time_stop",
        5: "fast_loss_cut_plus_five_day_time_stop",
        20: "trend_invalidation_plus_twenty_day_expiry",
    }[horizon]
    return {
        "logic": logic, "decision": "shadow_route", "recommended_horizon_days": horizon,
        "reason": "best sufficiently sampled positive-excess horizon",
        "expiry_policy": exit_policy, "selected_profile": selected,
    }


def main() -> None:
    init_db()
    conn = sqlite3.connect(get_settings().database_path)
    conn.row_factory = sqlite3.Row
    rows = conn.execute(
        """
        SELECT ro.horizon_days, ro.excess_return_pct, ro.forward_return_pct, ro.hit,
               ro.stopped_out, COALESCE(rh.strategy_id, 'unknown') AS logic
        FROM recommendation_outcomes ro
        JOIN recommendation_history rh ON rh.id = ro.recommendation_history_id
        WHERE ro.status IN ('complete', 'stopped_out')
          AND ro.horizon_days IN (1, 5, 20)
        ORDER BY ro.run_at DESC
        LIMIT 15000
        """
    ).fetchall()
    conn.close()
    grouped: dict[str, dict[int, list[dict]]] = defaultdict(lambda: defaultdict(list))
    overall: dict[int, list[dict]] = defaultdict(list)
    for raw in rows:
        row = dict(raw)
        horizon = int(row["horizon_days"])
        grouped[str(row["logic"])][horizon].append(row)
        overall[horizon].append(row)
    current = read_json("/tmp/recommendations_latest.json")
    admission = read_json("/tmp/selective_admission_gate_latest.json")
    admission_by_symbol = {str(item.get("symbol")): item for item in admission.get("items") or []}
    overall_profiles = {horizon: profile(overall.get(horizon) or []) for horizon in HORIZONS}
    items = []
    for recommendation in current.get("items") or []:
        logic = str(recommendation.get("logic") or recommendation.get("strategy_id") or recommendation.get("best_logic") or "unknown")
        logic_profiles = {horizon: profile(grouped.get(logic, {}).get(horizon) or []) for horizon in HORIZONS}
        evidence_profiles = logic_profiles if any(row["samples"] >= MIN_SAMPLES for row in logic_profiles.values()) else overall_profiles
        decision = route(logic, evidence_profiles)
        if (admission_by_symbol.get(str(recommendation.get("symbol"))) or {}).get("decision") == "shadow_abstain":
            decision.update({
                "decision": "shadow_abstain",
                "recommended_horizon_days": None,
                "reason": "selective admission gate abstained before horizon routing",
                "expiry_policy": "do_not_open",
            })
        items.append({
            "symbol": recommendation.get("symbol"), "market": recommendation.get("market"),
            "profiles": evidence_profiles, "profile_scope": "logic" if evidence_profiles is logic_profiles else "overall_fallback",
            **decision, "authority": "shadow_label_only",
        })
    warnings = ["no_current_recommendations"] if not items else []
    packet = {
        "run_at": datetime.now(timezone.utc).isoformat(),
        "mode": "recommendation_horizon_router_shadow",
        "real_trading": False,
        "authority": "shadow_only_no_exit_order_or_recommendation_mutation",
        "policy": {"horizons": list(HORIZONS), "minimum_samples": MIN_SAMPLES, "positive_excess_required": True},
        "overall_profiles": overall_profiles,
        "items": items,
        "summary": {
            "item_count": len(items),
            "routed_count": sum(item["decision"] == "shadow_route" for item in items),
            "abstained_count": sum(item["decision"] == "shadow_abstain" for item in items),
            "by_horizon": {str(h): sum(item.get("recommended_horizon_days") == h for item in items) for h in HORIZONS},
        },
        "warnings": warnings,
        "next_actions": ["Measure routed-vs-fixed-horizon outcomes before applying exit behavior."],
    }
    attach_contract(
        packet, "recommendation_horizon_router_agent",
        status="watch" if warnings else "ok", outputs={"item_count": len(items)},
        metrics=packet["summary"], warnings=warnings, next_actions=packet["next_actions"],
    )
    write_json_and_static(OUT, packet)
    print(json.dumps(packet, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
