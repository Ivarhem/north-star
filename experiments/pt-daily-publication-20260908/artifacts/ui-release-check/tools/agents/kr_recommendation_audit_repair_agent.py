#!/usr/bin/env python3
from __future__ import annotations

import json
import re
import statistics
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from tools.agents.lib.agent_contract import attach_contract, write_json_shared
from tools.agents.lib.market_scope import scope_summary

OUT = Path("/tmp/kr_recommendation_audit_repair_latest.json")
AUDIT_FULL = Path("/tmp/recommendation_audit_full_latest.json")
AUDIT_SUMMARY = Path("/tmp/recommendation_audit_latest.json")


def load_json(path: str | Path) -> dict[str, Any]:
    p = Path(path)
    if not p.exists():
        return {}
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception as exc:
        return {"_read_error": str(exc), "_path": str(path)}


def pct(num: float, den: float) -> float | None:
    if not den:
        return None
    return round(num / den * 100, 2)


def avg(values: list[float]) -> float | None:
    return round(sum(values) / len(values), 2) if values else None


def pctl(values: list[float], q: float) -> float | None:
    if not values:
        return None
    xs = sorted(values)
    idx = min(len(xs) - 1, max(0, round((len(xs) - 1) * q)))
    return round(xs[idx], 2)


def cohort_stats(rows: list[dict[str, Any]]) -> dict[str, Any]:
    excess = [float(x.get("excess_return_pct")) for x in rows if x.get("excess_return_pct") is not None]
    final = [float(x.get("final_return_pct")) for x in rows if x.get("final_return_pct") is not None]
    drawdown = [float(x.get("max_drawdown_pct")) for x in rows if x.get("max_drawdown_pct") is not None]
    eval_positive = sum(1 for x in rows if x.get("evaluation_result") == "positive")
    eval_negative = sum(1 for x in rows if x.get("evaluation_result") == "negative")
    timeouts = [x for x in rows if x.get("result") == "timeout"]
    reduce_exit = [x for x in rows if ((x.get("timeout_reprice_profile") or {}).get("decision") == "reduce_or_exit")]
    return {
        "samples": len(rows),
        "evaluation_positive": eval_positive,
        "evaluation_negative": eval_negative,
        "evaluation_success_rate_pct": pct(eval_positive, len(rows)),
        "avg_excess_return_pct": avg(excess),
        "median_excess_return_pct": round(statistics.median(excess), 2) if excess else None,
        "p25_excess_return_pct": pctl(excess, 0.25),
        "p10_excess_return_pct": pctl(excess, 0.10),
        "avg_final_return_pct": avg(final),
        "avg_drawdown_pct": avg(drawdown),
        "timeout_count": len(timeouts),
        "timeout_rate_pct": pct(len(timeouts), len(rows)),
        "timeout_reprice_reduce_or_exit_count": len(reduce_exit),
        "timeout_reprice_reduce_or_exit_rate_pct": pct(len(reduce_exit), len(rows)),
    }


def top_groups(rows: list[dict[str, Any]], key_fn, min_samples: int = 4, limit: int = 8, worst: bool = True) -> list[dict[str, Any]]:
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        key = key_fn(row)
        if key:
            groups[str(key)].append(row)
    out = []
    for key, arr in groups.items():
        if len(arr) < min_samples:
            continue
        stat = cohort_stats(arr)
        stat["key"] = key
        out.append(stat)
    return sorted(out, key=lambda x: (x.get("avg_excess_return_pct") if x.get("avg_excess_return_pct") is not None else 999, -x.get("samples", 0)), reverse=not worst)[:limit]


def logic_context_key(row: dict[str, Any]) -> str | None:
    reasons = row.get("reasons") or []
    if not reasons:
        return row.get("logic")
    cleaned = []
    for reason in reasons[:2]:
        normalized = re.sub(r"[-+]?\d+(?:\.\d+)?%?", "#", str(reason).split(" / ")[0])
        cleaned.append(normalized[:80])
    return f"{row.get('logic')} :: {'; '.join(cleaned)}"


def by_period_key(row: dict[str, Any]) -> str | None:
    cutoff = str(row.get("cutoff") or "")
    return cutoff[:7] if len(cutoff) >= 7 else None


def build_actions(rows: list[dict[str, Any]], summary: dict[str, Any]) -> list[dict[str, Any]]:
    actions: list[dict[str, Any]] = []
    weak_symbols = top_groups(rows, lambda x: x.get("symbol"), min_samples=8, limit=8, worst=True)
    weak_pairs = top_groups(rows, lambda x: f"{x.get('logic')}|{x.get('symbol')}", min_samples=4, limit=10, worst=True)
    weak_context = top_groups(rows, logic_context_key, min_samples=5, limit=8, worst=True)
    timeout_rows = [x for x in rows if ((x.get("timeout_reprice_profile") or {}).get("decision") == "reduce_or_exit")]
    promising = [x for x in top_groups(rows, lambda x: f"{x.get('logic')}|{x.get('symbol')}", min_samples=3, limit=12, worst=False) if (x.get("avg_excess_return_pct") or -999) > 0 and (x.get("samples") or 0) < 12]

    if weak_pairs:
        actions.append({"action": "quarantine_logic_symbol_pairs", "reason": "logic-symbol cohorts with repeated negative excess return and negative evaluation outcomes", "proposal": "Keep buy/trade promotion blocked for these pairs; route them to quarantine validation or remove from recommendation routing until fresh out-of-sample evidence improves EV/tail metrics.", "cohorts": weak_pairs[:6]})
    if weak_context:
        actions.append({"action": "quarantine_or_route_weak_logic_context_pairs", "reason": "coarse signal-context cohorts show negative excess value, so failures are not only random symbol noise", "proposal": "Add routing rules or experiment specs for these logic/context families; do not relax eligibility thresholds.", "cohorts": weak_context[:6]})
    if timeout_rows:
        actions.append({"action": "retest_exit_time_stop_for_timeout_reprice_reduce_or_exit", "reason": "timeout_reprice_profile produced reduce_or_exit cases in KR audit rows", "proposal": "Run paper-only 10/20-day checkpoint and time-stop experiments for the listed cohorts; treat as exit/risk repair, not buy eligibility improvement.", "cohorts": top_groups(timeout_rows, lambda x: f"{x.get('logic')}|{x.get('symbol')}", min_samples=1, limit=8, worst=True)})
    if weak_symbols:
        actions.append({"action": "weak_symbol_quarantine_review", "reason": "symbol-level cohorts dominate negative excess return and left-tail risk", "proposal": "Temporarily route these symbols to validation-only/watch unless a different logic/context has positive out-of-sample evidence.", "cohorts": weak_symbols[:6]})
    if promising:
        actions.append({"action": "prioritize_validation_for_promising_weak_sample_cohorts", "reason": "some logic-symbol cohorts have positive excess value but too few samples for promotion", "proposal": "Allocate current-recommendation validation capacity to these cohorts before generating broader variants; promotion remains blocked until confidence/tail/period gates pass.", "cohorts": promising[:6]})
    best = (summary.get("best") or {}) if isinstance(summary, dict) else {}
    if best.get("quality_grade") in ("low", "weak") or (best.get("expected_excess_value_pct") or 0) <= 0:
        actions.append({"action": "keep_promotion_blocked", "reason": "best KR audit logic still fails quality gates", "proposal": "Keep active/repair-active promotion blocked until sample confidence, positive excess EV, left-tail, and period-stability gates improve.", "evidence": {k: best.get(k) for k in ["samples", "quality_score", "quality_grade", "quality_flags", "avg_excess_return_pct", "expected_excess_value_pct", "p10_excess_return_pct", "positive_periods", "tested_periods"]}})
    return actions


def main() -> None:
    full = load_json(AUDIT_FULL)
    latest = load_json(AUDIT_SUMMARY)
    audit = full if full.get("items") else latest
    raw_items = audit.get("items") or []
    # Use all audited KR rows for repair routing. The user-facing buy-zone
    # preview can be intentionally tiny, but weak/promising cohort detection
    # needs the broader watch/research rows so validation capacity is aimed at
    # real bottlenecks instead of repeatedly seeing a 3-5 sample slice.
    rows = [x for x in raw_items if x.get("status") == "audited" and (x.get("market") or "KR") == "KR"]
    candidate_rows = [x for x in rows if x.get("action") == "candidate_buy_zone"]
    summary = audit.get("summary") or latest.get("summary") or {}
    best = summary.get("best") or {}

    left_tail = sorted([x for x in rows if (x.get("excess_return_pct") is not None and float(x.get("excess_return_pct")) <= -10)], key=lambda x: float(x.get("excess_return_pct") or 0))[:25]
    neg_ev = [x for x in rows if x.get("evaluation_result") == "negative" or (x.get("excess_return_pct") is not None and float(x.get("excess_return_pct")) < 0)]
    periods = top_groups(rows, by_period_key, min_samples=4, limit=12, worst=True)

    packet = {
        "run_at": datetime.now(timezone.utc).isoformat(),
        "mode": "kr_recommendation_audit_repair",
        "real_trading": False,
        "policy": {"scope": "KR recommendation audit structural diagnosis only", "promotion": "blocked; this report proposes quarantine/routing/experiments only", "broker_order_endpoints": "not used", "us_scope": "status visibility only; no US research/trading enabled"},
        "inputs": {"audit_full": str(AUDIT_FULL), "audit_latest": str(AUDIT_SUMMARY)},
        "market_scope": audit.get("market_scope") or latest.get("market_scope") or scope_summary(["KR"]),
        "summary": {"kr_audited_rows": len(rows), "kr_candidate_rows": len(candidate_rows), "repair_scope": "all_audited_kr_rows", "left_tail_count_excess_le_minus_10_pct": len(left_tail), "negative_expected_value_rows": len(neg_ev), "timeout_reprice_reduce_or_exit_count": sum(1 for x in rows if ((x.get("timeout_reprice_profile") or {}).get("decision") == "reduce_or_exit")), "best_logic": summary.get("best_logic"), "best_quality_score": best.get("quality_score"), "best_quality_grade": best.get("quality_grade"), "best_quality_flags": best.get("quality_flags") or [], "best_avg_excess_return_pct": best.get("avg_excess_return_pct"), "best_expected_excess_value_pct": best.get("expected_excess_value_pct")},
        "cohorts": {"left_tail_loss_drivers": top_groups(left_tail, lambda x: f"{x.get('logic')}|{x.get('symbol')}", min_samples=1, limit=12, worst=True), "negative_excess_by_logic": top_groups(rows, lambda x: x.get("logic"), min_samples=8, limit=10, worst=True), "weak_symbols": top_groups(rows, lambda x: x.get("symbol"), min_samples=8, limit=10, worst=True), "weak_logic_context_pairs": top_groups(rows, logic_context_key, min_samples=5, limit=10, worst=True), "timeout_reprice_reduce_or_exit": top_groups([x for x in rows if ((x.get("timeout_reprice_profile") or {}).get("decision") == "reduce_or_exit")], lambda x: f"{x.get('logic')}|{x.get('symbol')}", min_samples=1, limit=10, worst=True), "period_regime_instability": periods},
        "top_reason_counts": Counter(reason for x in rows for reason in (x.get("reasons") or [])).most_common(20),
        "proposed_actions": build_actions(rows, summary),
    }
    status = "ok" if rows else "degraded"
    warnings = [] if rows else ["no_kr_audited_rows"]
    if not candidate_rows and rows:
        warnings.append("no_kr_candidate_buy_zone_rows; repair routing used watch/research rows")
    if best.get("quality_flags"):
        warnings.extend(["best_logic_quality:" + str(flag) for flag in (best.get("quality_flags") or [])[:6]])
    next_actions = [a.get("action") for a in packet["proposed_actions"][:6]]
    attach_contract(packet, "kr_recommendation_audit_repair", status=status, inputs=packet["inputs"], outputs={"proposed_action_count": len(packet["proposed_actions"]), "kr_audited_rows": len(rows), "kr_candidate_rows": len(candidate_rows)}, metrics=packet["summary"], warnings=warnings, next_actions=next_actions)
    write_json_shared(OUT, packet)
    print(json.dumps(packet, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
