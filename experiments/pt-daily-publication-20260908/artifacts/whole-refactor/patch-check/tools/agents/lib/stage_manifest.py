from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[3]

# Narrow declarative manifest for cross-agent checks. Execution order remains in
# research_pipeline_agent.py; this file centralizes metadata used by audit-only
# smoke/integrity reporting.
STAGE_DECLARATIONS: dict[str, dict[str, Any]] = {
    "market_issue_narrative": {
        "consumes": ["/tmp/market_issue_scout_latest.json"],
        "produces": ["/tmp/market_issue_narrative_latest.json"],
        # main writes the explanation packet AND merges into its scout input.
        # Both mutations are exercised by the offline producer integration test.
        "writes": ["/tmp/market_issue_narrative_latest.json", "/tmp/market_issue_scout_latest.json"],
    },
    "core_daily_publication": {
        "consumes": ["/tmp/recommendations_latest.json", "/tmp/market_issue_scout_latest.json", "/tmp/market_news_issue_scout_latest.json", "/tmp/market_mover_seed_latest.json"],
        "writes": ["state/investment_evidence.sqlite3"],
        "publication_boundary": "after_profit_improvement_monitor_before_strategy_director",
    },
    "shadow_recommendations": {
        "produces": ["/tmp/shadow_recommendations_latest.json", "static/shadow_recommendations_latest.json"],
        "required_false": ["real_trading", "policy.active_recommendation_eligible", "policy.external_publish", "policy.broker_sync", "policy.copy_trading"],
    },
    "pipeline_smoke_check": {"produces": ["/tmp/pipeline_smoke_check_latest.json"]},
    "krx_pit_universe_ingestion": {
        "consumes": ["/tmp/paper_fund_price_replay_latest.json"],
        "produces": ["/tmp/krx_pit_universe_ingestion_latest.json"],
    },
    "fund_universe_provenance": {
        "consumes": ["/tmp/common_universe_latest.json"],
        "produces": ["/tmp/fund_universe_provenance_latest.json"],
    },
    "recommendation_agent": {
        "consumes": ["/tmp/common_universe_latest.json", "/tmp/fund_consensus_latest.json", "/tmp/recommendation_market_context_latest.json", "/tmp/strategy_context_router_latest.json"],
        "produces": ["/tmp/recommendations_latest.json"],
        "writes": [
            "/tmp/recommendations_latest.json", "static/recommendations_latest.json",
            "/tmp/recommendations_status_latest.json", "static/recommendations_status_latest.json",
            "/tmp/momentum_scout_latest.json", "static/momentum_scout_latest.json",
        ],
        "write_audit_ignore": ["/tmp/daily_price_refresh_latest.json", "/tmp/opendart_disclosures_latest.json", "/tmp/market_issue_scout_latest.json"],
    },
    "recommendation_agent_after_disclosure": {
        "consumes": ["/tmp/disclosure_impact_latest.json", "/tmp/common_universe_latest.json", "/tmp/fund_consensus_latest.json", "/tmp/recommendation_market_context_latest.json", "/tmp/strategy_context_router_latest.json"],
        "produces": ["/tmp/recommendations_latest.json"],
        "writes": [
            "/tmp/recommendations_latest.json", "static/recommendations_latest.json",
            "/tmp/recommendations_status_latest.json", "static/recommendations_status_latest.json",
            "/tmp/momentum_scout_latest.json", "static/momentum_scout_latest.json",
        ],
        "write_audit_ignore": ["/tmp/daily_price_refresh_latest.json", "/tmp/opendart_disclosures_latest.json", "/tmp/market_issue_scout_latest.json"],
    },
    "recommendation_critic": {
        "recommendation_gate": True,
        "consumes": ["/tmp/recommendations_latest.json"],
        "produces": ["/tmp/recommendation_critic_latest.json", "/tmp/recommendation_opinions_critic_latest.json"],
        "writes": ["/tmp/recommendation_critic_latest.json", "/tmp/recommendation_opinions_critic_latest.json"],
        "enforce_writes": True,
    },
    "portfolio_risk_manager": {
        "recommendation_gate": True,
        "consumes": ["/tmp/recommendations_latest.json"],
        "produces": ["/tmp/portfolio_risk_latest.json", "/tmp/recommendation_opinions_portfolio_latest.json"],
        "writes": ["/tmp/portfolio_risk_latest.json", "/tmp/recommendation_opinions_portfolio_latest.json"],
        "enforce_writes": True,
    },
    "market_regime_gate": {
        "recommendation_gate": True,
        "consumes": ["/tmp/recommendations_latest.json", "/tmp/market_context_latest.json"],
        "produces": ["/tmp/market_regime_gate_latest.json", "/tmp/recommendation_opinions_regime_latest.json"],
        "writes": ["/tmp/market_regime_gate_latest.json", "/tmp/recommendation_opinions_regime_latest.json"],
        "enforce_writes": True,
    },
    "investment_committee": {
        "recommendation_gate": True,
        "consumes": ["/tmp/recommendations_latest.json", "/tmp/recommendation_opinions_critic_latest.json", "/tmp/recommendation_opinions_portfolio_latest.json", "/tmp/recommendation_opinions_regime_latest.json"],
        "produces": ["/tmp/recommendations_latest.json", "/tmp/investment_committee_latest.json"],
        "writes": ["/tmp/recommendations_latest.json", "/tmp/investment_committee_latest.json", "/tmp/investment_committee_history.json", "/tmp/investment_committee_weights.json"],
        "write_audit_ignore": ["/tmp/daily_price_refresh_latest.json", "/tmp/market_issue_scout_latest.json"],
        "enforce_writes": True,
    },
    "kis_recommendation_enrichment": {
        "consumes": ["/tmp/recommendations_latest.json", "/tmp/kis_quote_reference_latest.json", "/tmp/kis_flow_context_latest.json", "/tmp/kis_sellside_opinion_latest.json", "/tmp/kis_risk_context_latest.json"],
        "produces": ["/tmp/kis_recommendation_enrichment_latest.json", "/tmp/recommendations_latest.json"],
        "writes": [
            "/tmp/kis_recommendation_enrichment_latest.json", "/tmp/recommendations_latest.json", "static/recommendations_latest.json",
            "/tmp/recommendations_status_latest.json", "static/recommendations_status_latest.json",
            "/tmp/kis_quote_reference_latest.json", "/tmp/kis_flow_context_latest.json",
            "/tmp/kis_sellside_opinion_latest.json", "/tmp/kis_risk_context_latest.json",
        ],
        "enforce_writes": True,
    },
    "kis_recommendation_enrichment_post_committee": {
        "consumes": ["/tmp/recommendations_latest.json", "/tmp/investment_committee_latest.json", "/tmp/kis_quote_reference_latest.json", "/tmp/kis_flow_context_latest.json", "/tmp/kis_sellside_opinion_latest.json", "/tmp/kis_risk_context_latest.json"],
        "produces": ["/tmp/kis_recommendation_enrichment_latest.json", "/tmp/recommendations_latest.json"],
        "writes": [
            "/tmp/kis_recommendation_enrichment_latest.json", "/tmp/recommendations_latest.json", "static/recommendations_latest.json",
            "/tmp/recommendations_status_latest.json", "static/recommendations_status_latest.json",
            "/tmp/kis_quote_reference_latest.json", "/tmp/kis_flow_context_latest.json",
            "/tmp/kis_sellside_opinion_latest.json", "/tmp/kis_risk_context_latest.json",
        ],
        "enforce_writes": True,
    },
    "supply_weight_evaluator": {
        "produces": ["/tmp/supply_weight_evaluator_latest.json"],
        "writes": ["/tmp/supply_weight_evaluator_latest.json"],
        "write_audit_ignore": [
            "/tmp/agent_task_state_latest.json", "state/latest/agent_task_state_latest.json",
            "/tmp/market_news_issue_scout_latest.json",
            "/tmp/next_trade_issue_context_latest.json", "state/latest/next_trade_issue_context_latest.json",
        ],
    },
    "paper_trader_integrity": {"produces": ["/tmp/paper_trader_integrity_latest.json"]},
    "fund_consensus": {
        "produces": ["/tmp/fund_consensus_latest.json"],
        "writes": [
            "/tmp/fund_consensus_latest.json",
            "state/latest/fund_consensus_latest.json",
            "static/fund_consensus_latest.json",
        ],
        "enforce_writes": True,
    },
    "recommendation_outcome_tracker": {
        "consumes": ["/tmp/recommendations_latest.json"],
        "produces": ["/tmp/recommendation_outcomes_latest.json"],
        "writes": [
            "/tmp/recommendation_outcomes_latest.json",
            "/tmp/aftermarket_calibration_policy_latest.json",
            "state/latest/aftermarket_calibration_policy_latest.json",
            "static/aftermarket_calibration_policy_latest.json",
            "/tmp/recommendation_aftermarket_review_latest.json",
            "static/recommendation_aftermarket_review_latest.json",
            "/tmp/recommendation_aftermarket_review_last_ready.json",
            "state/latest/recommendation_aftermarket_review_last_ready.json",
            "static/recommendation_aftermarket_review_last_ready.json",
            "static/recommendation_daily_outcomes.json",
            "static/recommendation_evaluation_outcomes.json",
        ],
        "enforce_writes": True,
    },
    "fund_admission_replay": {"consumes": ["/tmp/paper_fund_price_replay_latest.json", "/tmp/paper_fund_historical_replay_latest.json", "/tmp/paper_fund_simulator_latest.json"], "produces": ["/tmp/fund_admission_replay_latest.json"], "writes": ["/tmp/fund_admission_replay_latest.json", "static/fund_admission_replay_latest.json", "state/latest/fund_admission_replay_latest.json"], "enforce_writes": True},
    "current_recommendation_validation": {"consumes": ["/tmp/recommendations_latest.json", "/tmp/fund_consensus_latest.json"], "produces": ["/tmp/current_recommendation_validation_latest.json"]},
    "extreme_direction_score": {
        "consumes": ["/tmp/recommendations_latest.json"],
        "produces": ["/tmp/extreme_direction_score_latest.json"],
        "writes": ["/tmp/extreme_direction_score_latest.json", "state/latest/extreme_direction_score_latest.json", "static/extreme_direction_score_latest.json"],
        "enforce_writes": True,
    },
    "recommendation_audit": {
        "produces": ["/tmp/recommendation_audit_latest.json", "/tmp/recommendation_audit_full_latest.json"],
        "writes": ["/tmp/recommendation_audit_latest.json", "/tmp/recommendation_audit_full_latest.json"],
        "write_audit_ignore": [
            "/tmp/agent_task_state_latest.json", "state/latest/agent_task_state_latest.json",
            "/tmp/daily_price_refresh_latest.json", "/tmp/opendart_disclosures_latest.json", "/tmp/sec_edgar_disclosures_latest.json",
            "/tmp/opendart_financials_latest.json", "/tmp/market_issue_scout_latest.json", "/tmp/market_news_issue_scout_latest.json",
            "/tmp/next_trade_issue_context_latest.json", "state/latest/next_trade_issue_context_latest.json",
        ],
    },
    "kr_recommendation_audit_repair": {
        "consumes": ["/tmp/recommendation_audit_latest.json", "/tmp/recommendation_audit_full_latest.json"],
        "produces": ["/tmp/kr_recommendation_audit_repair_latest.json"],
        "writes": ["/tmp/kr_recommendation_audit_repair_latest.json"],
        "enforce_writes": True,
    },
    "outcome_attribution": {
        "consumes": ["/tmp/recommendation_audit_latest.json"],
        "produces": ["/tmp/outcome_attribution_latest.json"],
        "writes": ["/tmp/outcome_attribution_latest.json", "/tmp/recommendation_audit_latest.json"],
    },
    "experiment_runner": {
        "consumes": ["/tmp/research_experiment_plan_latest.json"],
        "produces": ["/tmp/research_experiment_results_latest.json"],
        "writes": ["/tmp/research_experiment_results_latest.json"],
        "write_patterns": ["/tmp/research_experiment_*_latest.json"],
    },
    "org_improvement_guardian": {
        "consumes": ["/tmp/research_org_evaluation_latest.json", "/tmp/research_evidence_judge_latest.json", "/tmp/research_experiment_ledger_latest.json"],
        "produces": ["/tmp/org_improvement_guardian_latest.json", "/tmp/org_improvement_ledger_latest.json"],
        "writes": [
            "/tmp/org_improvement_guardian_latest.json",
            "/tmp/org_improvement_ledger_latest.json",
            "/tmp/org_improvement_action_queue_latest.json",
            "/tmp/org_improvement_guardian_patch_proposals.json",
            "/tmp/org_improvement_guardian_history.json",
            "state/improvement/org_improvement_ledger.json",
            "state/latest/org_improvement_ledger_latest.json",
            "static/org_improvement_ledger_latest.json",
        ],
        "enforce_writes": True,
    },
    "improvement_executor": {
        "consumes": ["/tmp/org_improvement_ledger_latest.json", "state/improvement/org_improvement_ledger.json", "state/improvement/receipts/*.json"],
        "produces": ["/tmp/improvement_executor_latest.json"],
        "writes": [
            "/tmp/improvement_executor_latest.json", "state/latest/improvement_executor_latest.json", "static/improvement_executor_latest.json",
            "/tmp/org_improvement_ledger_latest.json", "state/latest/org_improvement_ledger_latest.json", "static/org_improvement_ledger_latest.json",
            "state/improvement/org_improvement_ledger.json", "state/improvement/executor_events.jsonl",
        ],
        "enforce_writes": True,
    },
    "agent_ablation_evaluator": {
        "consumes": ["/tmp/committee_performance_ledger_latest.json"],
        "produces": ["/tmp/agent_ablation_evaluation_latest.json"],
        "writes": ["/tmp/agent_ablation_evaluation_latest.json", "state/latest/agent_ablation_evaluation_latest.json", "static/agent_ablation_evaluation_latest.json", "state/measurement/agent_ablation_observations.jsonl"],
        "enforce_writes": True,
    },
    "recommendation_score_calibrator": {
        "consumes": ["/tmp/recommendation_outcomes_latest.json"],
        "produces": ["/tmp/recommendation_score_calibrator_latest.json"],
        "writes": ["/tmp/recommendation_score_calibrator_latest.json", "state/latest/recommendation_score_calibrator_latest.json", "static/recommendation_score_calibrator_latest.json"],
        "enforce_writes": True,
    },
    "selective_admission_gate": {
        "consumes": ["/tmp/recommendations_latest.json", "/tmp/recommendation_score_calibrator_latest.json"],
        "produces": ["/tmp/selective_admission_gate_latest.json"],
        "writes": ["/tmp/selective_admission_gate_latest.json", "state/latest/selective_admission_gate_latest.json", "static/selective_admission_gate_latest.json"],
        "enforce_writes": True,
    },
    "recommendation_horizon_router": {
        "consumes": ["/tmp/recommendations_latest.json", "/tmp/selective_admission_gate_latest.json"],
        "produces": ["/tmp/recommendation_horizon_router_latest.json"],
        "writes": ["/tmp/recommendation_horizon_router_latest.json", "state/latest/recommendation_horizon_router_latest.json", "static/recommendation_horizon_router_latest.json"],
        "enforce_writes": True,
    },
    "multiple_testing_guard": {
        "consumes": ["/tmp/recommendation_outcomes_latest.json", "/tmp/strategy_lifecycle_latest.json"],
        "produces": ["/tmp/multiple_testing_guard_latest.json"],
        "writes": ["/tmp/multiple_testing_guard_latest.json", "state/latest/multiple_testing_guard_latest.json", "static/multiple_testing_guard_latest.json"],
        "enforce_writes": True,
    },
    "profit_improvement_monitor": {
        "consumes": [
            "/tmp/recommendations_latest.json", "/tmp/recommendation_score_calibrator_latest.json",
            "/tmp/selective_admission_gate_latest.json", "/tmp/recommendation_horizon_router_latest.json",
            "/tmp/agent_ablation_evaluation_latest.json", "/tmp/multiple_testing_guard_latest.json",
        ],
        "produces": ["/tmp/profit_improvement_monitor_latest.json"],
        "writes": [
            "/tmp/profit_improvement_monitor_latest.json",
            "state/latest/profit_improvement_monitor_latest.json",
            "static/profit_improvement_monitor_latest.json",
            "state/measurement/profit_improvement_shadow_decisions.jsonl",
        ],
        "enforce_writes": True,
    },
    "suborg_summary": {
        "produces": ["/tmp/research_org_suborg_summary_latest.json", "/tmp/research_queue_latest.json"],
        "writes": [
            "/tmp/data_suborg_summary_latest.json", "/tmp/strategy_suborg_summary_latest.json", "/tmp/market_suborg_summary_latest.json",
            "/tmp/fund_suborg_summary_latest.json", "/tmp/recommendation_suborg_summary_latest.json", "/tmp/governance_suborg_summary_latest.json",
            "/tmp/research_org_suborg_summary_latest.json", "/tmp/research_queue_latest.json",
            "static/data_suborg_summary_latest.json", "static/strategy_suborg_summary_latest.json", "static/market_suborg_summary_latest.json",
            "static/fund_suborg_summary_latest.json", "static/recommendation_suborg_summary_latest.json", "static/governance_suborg_summary_latest.json",
            "static/research_org_suborg_summary_latest.json", "static/research_queue_latest.json",
        ],
    },
}

RUNTIME_WRITER_AUDIT_IGNORES = [
    "/tmp/paper_trader_batch_pause_latest.json",
    "/tmp/simulation_validation_latest.json",
    "/tmp/validation_capacity_planner_latest.json",
    "static/validation_worker_status_latest.json",
    # Independently scheduled morning/Ray jobs can update these while the
    # research pipeline audits a child process. Global mtime snapshots cannot
    # attribute those writes to the owning process, so they must not fail an
    # otherwise healthy enforced stage.
    "/tmp/morning_paper_bracket_plan_latest.json",
    "/tmp/morning_pretrade_guard_policy_latest.json",
    "/tmp/morning_recommendation_report_latest.json",
    "/tmp/ray_ops_review_latest.json",
    "/tmp/ray_ops_review_queue_latest.json",
    # Ray Ops runs every 15 minutes and its focused pt_review may refresh the
    # strategy director while the hourly pipeline is auditing another stage.
    # Treat that independently owned artifact like the other scheduled mirrors.
    "/tmp/strategy_director_latest.json",
    "state/latest/strategy_director_latest.json",
    "static/strategy_director_latest.json",
    "state/latest/morning_paper_bracket_plan_latest.json",
    "state/latest/morning_pretrade_guard_policy_latest.json",
    "state/latest/morning_recommendation_report_latest.json",
    "state/latest/ray_ops_review_latest.json",
    "state/latest/ray_ops_review_queue_latest.json",
    "static/morning_paper_bracket_plan_latest.json",
    "static/morning_pretrade_guard_policy_latest.json",
    "static/morning_recommendation_report_latest.json",
    "static/ray_ops_review_latest.json",
    # Separate cron jobs update the mover/task state and mirror selected latest
    # artifacts even when they lose the research-pipeline lock.
    "/tmp/agent_task_state_latest.json",
    "/tmp/daily_price_refresh_latest.json",
    "/tmp/market_issue_scout_latest.json",
    "/tmp/market_mover_seed_latest.json",
    "/tmp/market_news_issue_scout_latest.json",
    "/tmp/next_trade_issue_context_latest.json",
    "/tmp/opendart_disclosures_latest.json",
    "/tmp/sec_edgar_disclosures_latest.json",
    "state/latest/active_strategy_balancer_latest.json",
    "state/latest/investment_committee_latest.json",
    "state/latest/org_improvement_guardian_latest.json",
    "state/latest/paper_fund_price_replay_latest.json",
    "state/latest/recommendation_audit_latest.json",
    "state/latest/recommendations_latest.json",
    "state/latest/research_experiment_ledger_latest.json",
    "state/latest/research_pipeline_latest.json",
    "state/latest/strategy_candidates_latest.json",
    "state/latest/strategy_novelty_pruner_latest.json",
    "static/next_trade_issue_context_latest.json",
]



def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def normalize_artifact_path(path: str | Path) -> str:
    text = str(path)
    if text.startswith(str(ROOT) + "/"):
        return text[len(str(ROOT)) + 1 :]
    return text


def declared_stage_metadata(config: dict[str, Any] | None, stage: str) -> dict[str, Any]:
    policy = ((config or {}).get("agents") or {}).get(stage) or {}
    declared = STAGE_DECLARATIONS.get(stage) or {}
    out = dict(declared)
    out.update(feature_policy(config or {}, stage))
    for key in ("consumes", "produces", "writes", "write_audit_ignore", "write_patterns"):
        values = list(dict.fromkeys([*(policy.get(key) or []), *(declared.get(key) or [])]))
        if values:
            out[key] = values
    for key in ("enforce_writes",):
        if key in policy or key in declared:
            out[key] = bool(policy.get(key, declared.get(key)))
    if policy.get("failure_mode"):
        out["failure_mode"] = policy.get("failure_mode")
    if policy.get("timeout_seconds"):
        out["timeout_seconds"] = policy.get("timeout_seconds")
    return out


def load_pipeline_config(path: Path | None = None) -> dict:
    """The existing JSON-formatted execution config is the only policy source."""
    try:
        data = json.loads((path or ROOT / "configs/research_pipeline.yaml").read_text(encoding="utf-8"))
        if not isinstance(data, dict) or not isinstance(data.get("agents"), dict):
            raise ValueError("invalid pipeline configuration")
        return data
    except (OSError, ValueError) as exc:
        return {"_read_error": str(exc), "agents": {}}


def agent_policy(config: dict, name: str) -> dict:
    policy = {"timeout_seconds": 180, "failure_mode": "degrade", **(config.get("defaults") or {})}
    policy.update((config.get("agents") or {}).get(name) or {})
    return policy


def feature_policy(config: dict, name: str) -> dict:
    policy = agent_policy(config, name)
    execution = policy.get("execution") or "normal"
    lifecycle = {"normal": "active", "daily_after_20_kst": "active", "active": "active",
                 "default_off": "default_off", "retired": "retired",
                 "manual-only": "manual_only", "manual_only": "manual_only"}.get(execution, "unknown")
    if config.get("_read_error"):
        lifecycle = "unknown"
    return {"lifecycle": lifecycle, "execution": execution,
            "reason": config.get("_read_error") or policy.get("execution_reason") or "existing execution policy",
            "required": policy.get("failure_mode") == "block"}


def compact_input_lineage(consumes: list[str] | None) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for item in consumes or []:
        path = Path(item)
        row: dict[str, Any] = {"path": normalize_artifact_path(item), "exists": path.exists()}
        if path.exists():
            try:
                stat = path.stat()
                row["modified_at"] = datetime.fromtimestamp(stat.st_mtime, timezone.utc).isoformat()
                row["size_bytes"] = stat.st_size
                if stat.st_size <= 2_000_000:
                    row["sha256_12"] = hashlib.sha256(path.read_bytes()).hexdigest()[:12]
            except Exception as exc:
                row["error"] = str(exc)
        rows.append(row)
    return rows


def build_artifact_lineage(*, run_id: str, stage: str, produced_at: str, consumes: list[str] | None, pipeline_run_id: str | None = None) -> dict[str, Any]:
    return {"schema": "paper_trader.artifact_lineage.v1", "run_id": run_id, "stage_run_id": run_id, "pipeline_run_id": pipeline_run_id, "stage": stage, "produced_at": produced_at, "input_summary": compact_input_lineage(consumes)}


def attach_artifact_lineage(payload: Any, lineage: dict[str, Any]) -> Any:
    if isinstance(payload, dict):
        payload.setdefault("lineage", lineage)
        meta = payload.setdefault("metadata", {})
        if isinstance(meta, dict):
            meta.setdefault("run_id", lineage.get("run_id"))
            meta.setdefault("pipeline_run_id", lineage.get("pipeline_run_id"))
            meta.setdefault("stage", lineage.get("stage"))
            meta.setdefault("produced_at", lineage.get("produced_at"))
            meta.setdefault("input_summary", lineage.get("input_summary"))
    return payload
