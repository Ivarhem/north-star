#!/usr/bin/env python3
from __future__ import annotations

import json
import math
import statistics
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.agents.lib.agent_contract import attach_contract
from tools.agents.lib.runtime import write_json_and_static

COMMITTEE_LEDGER = Path("/tmp/committee_performance_ledger_latest.json")
PAIRED_OBSERVATIONS = ROOT / "state" / "measurement" / "agent_ablation_observations.jsonl"
OUT = Path("/tmp/agent_ablation_evaluation_latest.json")
MIN_PAIRED = 30
OPINION_PROBABILITY = {"support": 0.7, "watch": 0.5, "oppose": 0.3}


def load_json(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def load_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            rows.append(json.loads(line))
        except Exception:
            continue
    return rows


def paired_ablation(rows: list[dict], min_samples: int = MIN_PAIRED) -> dict[str, dict]:
    grouped = defaultdict(list)
    for row in rows:
        try:
            outcome = float(row["outcome"])
            full = float(row["full_probability"])
            ablated = float(row["ablated_probability"])
            agent = str(row["agent"])
        except (KeyError, TypeError, ValueError):
            continue
        if outcome not in {0.0, 1.0} or not 0 <= full <= 1 or not 0 <= ablated <= 1:
            continue
        grouped[agent].append((ablated - outcome) ** 2 - (full - outcome) ** 2)
    output = {}
    for agent, deltas in sorted(grouped.items()):
        count = len(deltas)
        mean = statistics.fmean(deltas) if deltas else 0.0
        margin = 1.96 * statistics.stdev(deltas) / math.sqrt(count) if count > 1 else None
        low = mean - margin if margin is not None else None
        high = mean + margin if margin is not None else None
        if count < min_samples:
            state = "insufficient_paired_samples"
        elif low is not None and low > 0:
            state = "positive_predictive_contribution"
        elif high is not None and high < 0:
            state = "negative_predictive_contribution"
        else:
            state = "inconclusive"
        output[agent] = {
            "paired_samples": count, "mean_brier_improvement": round(mean, 6),
            "ci95": [round(low, 6), round(high, 6)] if low is not None else None,
            "state": state, "causal_claim": "not_established_predictive_ablation_only",
        }
    return output


def paired_observations_from_ledger(ledger: list[dict]) -> list[dict]:
    """Build same-row full-vs-without-one-voice predictions before scoring outcomes."""
    observations = []
    for row in ledger:
        outcome_row = row.get("outcome") or {}
        status = str(outcome_row.get("status") or "")
        if status in {"", "pending", "unknown"}:
            continue
        return_pct = float(outcome_row.get("return_pct") or 0)
        outcome = 1 if status == "success" or return_pct > 1 else 0
        opinions = [
            (str(item.get("agent") or ""), OPINION_PROBABILITY.get(str(item.get("opinion") or "watch"), 0.5))
            for item in row.get("opinions") or [] if item.get("agent")
        ]
        if len(opinions) < 2:
            continue
        full_probability = statistics.fmean(value for _, value in opinions)
        for agent, _ in opinions:
            ablated = [value for name, value in opinions if name != agent]
            if not ablated:
                continue
            observations.append({
                "key": f"{row.get('run_at')}|{row.get('symbol')}|{agent}",
                "agent": agent, "outcome": outcome,
                "full_probability": round(full_probability, 6),
                "ablated_probability": round(statistics.fmean(ablated), 6),
                "return_pct": return_pct,
            })
    return observations


def return_aware_ablation(rows: list[dict], threshold: float = 0.55) -> dict[str, dict]:
    grouped = defaultdict(list)
    for row in rows:
        try:
            grouped[str(row["agent"])].append(row)
        except KeyError:
            continue
    output = {}
    for agent, items in sorted(grouped.items()):
        full = [float(row["return_pct"]) for row in items if float(row["full_probability"]) >= threshold]
        ablated = [float(row["return_pct"]) for row in items if float(row["ablated_probability"]) >= threshold]
        def p10(values):
            return sorted(values)[max(0, math.ceil(len(values) * 0.1) - 1)] if values else None
        output[agent] = {
            "paired_samples": len(items),
            "full_coverage_pct": round(len(full) / len(items) * 100, 2) if items else 0,
            "ablated_coverage_pct": round(len(ablated) / len(items) * 100, 2) if items else 0,
            "coverage_delta_pct_points": round((len(full) - len(ablated)) / len(items) * 100, 2) if items else 0,
            "full_avg_return_pct": round(statistics.fmean(full), 4) if full else None,
            "ablated_avg_return_pct": round(statistics.fmean(ablated), 4) if ablated else None,
            "full_p10_return_pct": round(p10(full), 4) if full else None,
            "ablated_p10_return_pct": round(p10(ablated), 4) if ablated else None,
            "authority": "paired_predictive_shadow_not_causal",
        }
    return output


def observational_committee_stats(ledger: list[dict]) -> tuple[dict, list[dict]]:
    vectors = defaultdict(dict)
    stats = defaultdict(lambda: {"support": 0, "oppose": 0, "watch": 0, "evaluated": 0, "correct": 0})
    for row in ledger:
        outcome = row.get("outcome") or {}
        if outcome.get("status") in {None, "pending", "unknown"}:
            continue
        label = "good" if outcome.get("status") == "success" or float(outcome.get("return_pct") or 0) > 1 else "bad" if outcome.get("status") == "fail" or float(outcome.get("return_pct") or 0) < -1 else "mixed"
        key = f"{row.get('run_at')}|{row.get('symbol')}"
        for opinion in row.get("opinions") or []:
            agent = str(opinion.get("agent") or "")
            value = str(opinion.get("opinion") or "watch")
            if not agent:
                continue
            stats[agent][value if value in {"support", "oppose", "watch"} else "watch"] += 1
            vectors[agent][key] = value
            if value != "watch":
                stats[agent]["evaluated"] += 1
                if (value == "support" and label == "good") or (value == "oppose" and label == "bad"):
                    stats[agent]["correct"] += 1
    normalized = {}
    for agent, row in sorted(stats.items()):
        evaluated = row["evaluated"]
        normalized[agent] = {**row, "directional_hit_rate": round(row["correct"] / evaluated, 4) if evaluated else None, "evidence_level": "observational_not_causal"}
    candidates = []
    agents = sorted(vectors)
    for index, left in enumerate(agents):
        for right in agents[index + 1:]:
            common = sorted(set(vectors[left]) & set(vectors[right]))
            if len(common) < MIN_PAIRED:
                continue
            agreement = sum(vectors[left][key] == vectors[right][key] for key in common) / len(common)
            if agreement >= 0.95:
                candidates.append({"agents": [left, right], "paired_rows": len(common), "agreement": round(agreement, 4), "decision": "consolidation_review_candidate", "automatic_retirement": False})
    return normalized, candidates


def main() -> None:
    committee = load_json(COMMITTEE_LEDGER)
    persisted = load_jsonl(PAIRED_OBSERVATIONS)
    evaluated_ledger = committee.get("evaluated_ledger") or []
    source_ledger = evaluated_ledger or committee.get("ledger") or []
    generated = paired_observations_from_ledger(source_ledger)
    merged = {str(row.get("key") or f"persisted-{index}"): row for index, row in enumerate(persisted)}
    merged.update({str(row["key"]): row for row in generated})
    paired_rows = list(merged.values())
    if generated:
        PAIRED_OBSERVATIONS.parent.mkdir(parents=True, exist_ok=True)
        PAIRED_OBSERVATIONS.write_text(
            "".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in paired_rows),
            encoding="utf-8",
        )
    paired = paired_ablation(paired_rows)
    return_ablation = return_aware_ablation(paired_rows)
    observational, consolidation = observational_committee_stats(committee.get("ledger") or [])
    for agent, evidence in paired.items():
        if evidence["state"] == "negative_predictive_contribution":
            consolidation.append({"agents": [agent], "decision": "shadow_disable_review_candidate", "automatic_retirement": False, "evidence": evidence})
    packet = {
        "run_at": datetime.now(timezone.utc).isoformat(), "mode": "agent_shadow_ablation_evaluation", "real_trading": False,
        "policy": "paired predictive ablation required for contribution claims; observational agreement only creates review candidates; no automatic retirement",
        "paired_source": "committee_performance_ledger.evaluated_ledger" if evaluated_ledger else "committee_performance_ledger.ledger",
        "paired_ablation": paired, "paired_return_ablation": return_ablation,
        "observational_committee_stats": observational,
        "consolidation_candidates": consolidation,
        "summary": {
            "paired_observation_count": len(paired_rows),
            "paired_agent_count": len(paired), "observational_agent_count": len(observational),
            "positive_contribution_count": sum(row["state"] == "positive_predictive_contribution" for row in paired.values()),
            "negative_contribution_count": sum(row["state"] == "negative_predictive_contribution" for row in paired.values()),
            "consolidation_candidate_count": len(consolidation), "minimum_paired_samples": MIN_PAIRED,
        },
    }
    warnings = ["paired_ablation_data_missing"] if not paired else []
    attach_contract(packet, "agent_ablation_evaluator", status="watch" if warnings else "ok", outputs={"paired_agent_count": len(paired)}, metrics=packet["summary"], warnings=warnings, next_actions=["Collect prospective paired full-vs-ablated probabilities before assigning profit credit."] if warnings else [])
    write_json_and_static(OUT, packet)
    print(json.dumps(packet, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
