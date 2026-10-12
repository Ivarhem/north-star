#!/usr/bin/env python3
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.agents.domain_supervisor_lib import contract_status, emit_supervisor, fitness, read_json, warnings

OWNED = ["paper_fund_simulator", "paper_fund_historical_replay", "paper_fund_price_replay", "fund_admission_replay", "fund_registry", "fund_performance_evaluator", "fund_risk_guardian", "fund_consensus", "fund_recommendation_consensus"]
ARTIFACTS = {
    "paper_fund_simulator": "/tmp/paper_fund_simulator_latest.json",
    "paper_fund_historical_replay": "/tmp/paper_fund_historical_replay_latest.json",
    "paper_fund_price_replay": "/tmp/paper_fund_price_replay_latest.json",
    "fund_admission_replay": "/tmp/fund_admission_replay_latest.json",
    "fund_registry": "/tmp/fund_registry_latest.json",
    "fund_performance_evaluator": "/tmp/fund_performance_evaluator_latest.json",
    "fund_risk_guardian": "/tmp/fund_risk_guardian_latest.json",
    "fund_consensus": "/tmp/fund_consensus_latest.json",
    "fund_recommendation_consensus": "/tmp/fund_recommendation_consensus_latest.json",
}


def consensus_count(packet: dict) -> int:
    summary = packet.get("summary") or {}
    return int(summary.get("symbol_consensus_count") or summary.get("consensus_symbol_count") or len(packet.get("symbol_consensus") or packet.get("items") or []))


def main() -> None:
    packets = {agent: read_json(path) for agent, path in ARTIFACTS.items()}
    registry = packets["fund_registry"]
    evaluator = packets["fund_performance_evaluator"]
    risk = packets["fund_risk_guardian"]
    consensus = packets["fund_consensus"]
    rec_consensus = packets["fund_recommendation_consensus"]
    admission = packets["fund_admission_replay"]
    rows = []
    for agent in OWNED:
        packet = packets.get(agent) or {}
        checks = []
        penalty = 0
        if agent == "fund_registry":
            count = (registry.get("summary") or {}).get("registered_fund_count") or registry.get("fund_count") or 0
            checks.append(f"registered_funds={count}")
            if int(count or 0) == 0:
                penalty += 25
        if agent == "fund_consensus":
            count = consensus_count(consensus)
            checks.append(f"consensus_symbols={count}")
            if int(count or 0) == 0:
                penalty += 20
        if agent == "fund_recommendation_consensus":
            count = (rec_consensus.get("summary") or {}).get("recommendation_consensus_count") or len(rec_consensus.get("items") or [])
            checks.append(f"recommendation_consensus={count}")
            if int(count or 0) == 0:
                penalty += 20
        agent_warnings = warnings(packet)
        rows.append(fitness(agent, contract_status(packet), len(agent_warnings), checks, penalty, agent_warnings))
    risk_findings = (risk.get("summary") or {}).get("risk_finding_count") or len(risk.get("findings") or [])
    consensus_symbols = consensus_count(consensus)
    recommendation_consensus = (rec_consensus.get("summary") or {}).get("recommendation_consensus_count") or len(rec_consensus.get("items") or [])
    admission_summary = admission.get("summary") or {}
    admission_status_counts = admission_summary.get("admission_status_counts") or admission_summary.get("status_counts") or admission.get("status_counts") or {}
    source_integrity_blocked = int(admission_status_counts.get("blocked_source_integrity") or admission_summary.get("blocked_source_integrity_count") or 0)
    price_summary = (packets["paper_fund_price_replay"].get("summary") or {})
    pit_integrity_passed = bool((packets["paper_fund_price_replay"].get("point_in_time_integrity") or {}).get("passed"))
    execution_integrity_passed = bool((packets["paper_fund_price_replay"].get("execution_integrity") or {}).get("passed"))
    evidence_incomplete = contract_status(risk) not in {"ok", "info"} or consensus_symbols == 0 or int(recommendation_consensus or 0) == 0 or source_integrity_blocked > 0
    summary = {
        "registered_fund_count": (registry.get("summary") or {}).get("registered_fund_count") or registry.get("fund_count"),
        "champion_count": (evaluator.get("summary") or {}).get("champion_count"),
        "candidate_count": (evaluator.get("summary") or {}).get("candidate_count"),
        "risk_finding_count": risk_findings,
        "consensus_symbol_count": consensus_symbols,
        "recommendation_consensus_count": recommendation_consensus,
        "admission_status_counts": admission_status_counts,
        "source_integrity_blocked_count": source_integrity_blocked,
        "point_in_time_integrity_passed": pit_integrity_passed,
        "execution_integrity_passed": execution_integrity_passed,
    }
    coordination_boundaries = [{"cluster": "fund_replay_engines", "agents": ["paper_fund_historical_replay", "paper_fund_price_replay"], "supervisor_view": "Keep both only while they answer different questions: snapshot replay vs price-derived direct replay."}]
    assignments = [
        {"owner_agent": "fund_risk_guardian", "assignment": "surface risk findings as allocation caps, not standalone trade rejections", "priority": "normal", "source_bottleneck": "fund_risk_visibility", "target_artifact": "/tmp/fund_risk_guardian_latest.json"},
        {"owner_agent": "fund_consensus", "assignment": "keep top-fund consensus as recommendation overlay, with stale/weak fund caveats explicit", "priority": "normal", "source_bottleneck": "fund_consensus_quality", "target_artifact": "/tmp/fund_consensus_latest.json"},
        {"owner_agent": "fund_performance_evaluator", "assignment": "separate champion/candidate funds so weak candidates do not dominate recommendations", "priority": "normal", "source_bottleneck": "fund_role_quality", "target_artifact": "/tmp/fund_performance_evaluator_latest.json"},
    ]
    if source_integrity_blocked:
        assignments.insert(0, {"owner_agent": "paper_fund_price_replay", "assignment": "build dated point-in-time universe membership provenance and rerun admission replay; do not relax fund thresholds", "priority": "high", "source_bottleneck": "point_in_time_universe_provenance_missing", "target_artifact": "/tmp/paper_fund_price_replay_latest.json"})
    bottleneck = "point_in_time_universe_provenance_missing" if source_integrity_blocked else ("fund evidence pipeline incomplete" if evidence_incomplete else None)
    emit_supervisor(supervisor="fund_director", title="Fund Director", domain="fund_research", owned_agents=OWNED, role_fitness=rows, summary=summary, coordination_boundaries=coordination_boundaries, bottleneck=bottleneck, bottleneck_severity="watch", next_cycle_assignments=assignments, output="/tmp/fund_director_latest.json")


if __name__ == "__main__":
    main()
