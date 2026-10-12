#!/usr/bin/env python3
from __future__ import annotations
import ast, json, py_compile, re, sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.agents.lib.agent_contract import write_json_shared
from tools.agents.lib.stage_manifest import RUNTIME_WRITER_AUDIT_IGNORES, STAGE_DECLARATIONS
try:
    import yaml
except Exception:  # pragma: no cover - smoke output reports missing optional parser
    yaml = None

SCHEDULED_AGENT_PATHS = [
    "tools/agents/universe_discovery_agent.py",
    "tools/agents/daily_price_refresh_agent.py",
    "tools/agents/opendart_disclosure_agent.py",
    "tools/agents/sec_edgar_disclosure_agent.py",
    "tools/agents/universe_curator.py",
    "tools/agents/opendart_financial_agent.py",
    "tools/agents/data_quality_agent.py",
    "tools/agents/strategy_generator_agent.py",
    "tools/agents/validation_capacity_planner.py",
    "tools/agents/simulation_validation_worker.py",
    "tools/agents/strategy_novelty_pruner.py",
    "tools/agents/strategy_lifecycle_agent.py",
    "tools/agents/active_strategy_balancer_agent.py",
    "tools/agents/strategy_success_optimizer_agent.py",
    "tools/agents/recommendation_agent.py",
    "tools/agents/recommendation_critic_agent.py",
    "tools/agents/portfolio_risk_manager_agent.py",
    "tools/agents/market_regime_gate_agent.py",
    "tools/agents/investment_committee_agent.py",
    "tools/agents/current_recommendation_validation_worker.py",
    "tools/agents/committee_performance_ledger_agent.py",
    "tools/agents/recommendation_outcome_tracker_agent.py",
    "tools/agents/recommendation_funnel_agent.py",
    "tools/agents/recommendation_calibration_agent.py",
    "tools/agents/recommendation_auditor.py",
    "tools/agents/outcome_attribution_agent.py",
    "tools/agents/org_evaluator_agent.py",
    "tools/agents/org_improvement_guardian_agent.py",
    "tools/agents/stock_research_run.py",
    "tools/agents/strategy_tail_risk_filter_agent.py",
    "tools/agents/discovery_validation_worker.py",
    "tools/agents/disclosure_impact_agent.py",
    "tools/agents/market_context_agent.py",
    "tools/agents/market_issue_scout_agent.py",
    "tools/agents/market_news_issue_scout_agent.py",
    "tools/agents/market_issue_narrative_agent.py",
    "tools/agents/event_thesis_agent.py",
    "tools/agents/oversold_recovery_agent.py",
    "tools/agents/shadow_recommendation_agent.py",
    "tools/agents/internal_signal_board_agent.py",
    "tools/agents/paper_trader_integrity_agent.py",
    "tools/agents/exit_policy_optimizer_agent.py",
    "tools/agents/research_hypothesis_agent.py",
    "tools/agents/experiment_planner_agent.py",
    "tools/agents/experiment_runner_agent.py",
    "tools/agents/evidence_judge_agent.py",
    "tools/agents/research_experiment_ledger_agent.py",
    "tools/agents/research_org_orchestrator.py",
]
PACKET_NAMES = ("packet", "report", "payload")
ASSIGN_RE = {name: re.compile(rf"^\s*{name}\s*=") for name in PACKET_NAMES}
READ_RE = {name: re.compile(rf"\b{name}\s*\[") for name in PACKET_NAMES}




def scheduled_agent_paths() -> list[str]:
    paths=set(SCHEDULED_AGENT_PATHS)
    pipeline=ROOT / "tools" / "agents" / "research_pipeline_agent.py"
    if pipeline.exists():
        text=pipeline.read_text(encoding="utf-8")
        for match in re.findall(r"['\"](tools/agents/[^'\"]+\.py)['\"]", text):
            paths.add(match)
    return sorted(paths)

def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def find_packet_reads_before_assignment(path: Path) -> list[dict]:
    """Catch the historical cron breaker: constructing JSON while reading packet['x'] before packet exists.

    This deliberately avoids broad linting to keep scheduled runs low-noise. It only flags direct
    subscript reads of packet/report/payload before a same-function assignment to that object.
    """
    source = path.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(path))
    lines = source.splitlines()
    problems: list[dict] = []
    for fn in [n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]:
        start = fn.lineno
        end = getattr(fn, "end_lineno", start)
        for name in PACKET_NAMES:
            first_assign = None
            for lineno in range(start, end + 1):
                if ASSIGN_RE[name].search(lines[lineno - 1]):
                    first_assign = lineno
                    break
            if first_assign is None:
                continue
            for lineno in range(start, first_assign):
                line = lines[lineno - 1]
                if READ_RE[name].search(line):
                    problems.append({"file": str(path.relative_to(ROOT)), "function": fn.name, "name": name, "line": lineno, "before_assignment_line": first_assign})
    return problems


def has_main_guard(path: Path) -> bool:
    text = path.read_text(encoding="utf-8")
    return "if __name__" in text and "main()" in text


def validate_research_config() -> dict:
    problems: list[dict] = []
    warnings: list[dict] = []
    agents_path = ROOT / "configs" / "research_agents.yaml"
    pipeline_path = ROOT / "configs" / "research_pipeline.yaml"
    if yaml is None:
        return {
            "problems": [{"type": "missing_yaml_parser", "detail": "PyYAML is required to validate research_agents.yaml"}],
            "warnings": warnings,
        }
    try:
        agents = yaml.safe_load(agents_path.read_text(encoding="utf-8")) or {}
        pipeline = json.loads(pipeline_path.read_text(encoding="utf-8"))
    except Exception as exc:
        return {"problems": [{"type": "config_parse_error", "error": str(exc)}], "warnings": warnings}

    contracts = agents.get("key_agent_contracts") or {}
    for name, contract in contracts.items():
        script = contract.get("script")
        if script and not (ROOT / script).exists():
            problems.append({"type": "missing_contract_script", "agent": name, "script": script})

    group_pairs: list[tuple[str, str]] = []
    for group, data in (agents.get("agent_groups") or {}).items():
        for agent in data.get("agents") or []:
            group_pairs.append((agent, group))
    group_counts = Counter(agent for agent, _ in group_pairs)
    for agent, count in sorted(group_counts.items()):
        if count > 1:
            warnings.append({
                "type": "duplicate_group_agent",
                "agent": agent,
                "groups": [group for item, group in group_pairs if item == agent],
            })

    pipeline_agents = set((pipeline.get("agents") or {}).keys())
    grouped_agents = {agent for agent, _ in group_pairs}
    for agent in sorted(grouped_agents - pipeline_agents):
        problems.append({"type": "group_agent_missing_pipeline_policy", "agent": agent})
    for agent in sorted(pipeline_agents - grouped_agents):
        warnings.append({"type": "pipeline_policy_without_group", "agent": agent})

    return {"problems": problems, "warnings": warnings}


BANNED_VALIDATION_BLOCKER_TERMS = (
    "active strategy average excess return", "avg_active_excess_return_pct", "active 전략 평균 초과수익",
    "excess win rate", "avg_excess_win_rate_pct", "초과승률", "audit quality", "tail",
    "period stability", "period_stability", "retest_positive_excess_or_replace_logic", "retest_best_logic_win_rate",
)


def _contains_banned(value) -> list[str]:
    text = json.dumps(value, ensure_ascii=False, sort_keys=True).lower()
    found = []
    for term in BANNED_VALIDATION_BLOCKER_TERMS:
        needle = term.lower()
        if needle in {"tail"}:
            if re.search(r"(?<![a-z])tail(?![a-z])", text):
                found.append(term)
        elif needle in text:
            found.append(term)
    return found


def validate_recommendation_blocker_boundary() -> dict:
    problems = []
    warnings = []
    critic_path = ROOT / "tools" / "agents" / "recommendation_critic_agent.py"
    try:
        source = critic_path.read_text(encoding="utf-8")
        tree = ast.parse(source, filename=str(critic_path))
    except Exception as exc:
        return {"problems": [{"type": "critic_source_unreadable", "error": str(exc)}], "warnings": warnings}
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "append":
            owner = node.func.value
            if isinstance(owner, ast.Name) and owner.id in {"blocking", "under", "quality", "tasks"}:
                banned = _contains_banned(ast.get_source_segment(source, node) or "")
                if banned:
                    problems.append({"type": "banned_critic_blocker_term", "target": owner.id, "terms": banned, "line": node.lineno})
    for packet_path in (Path("/tmp/recommendation_critic_latest.json"), Path("/tmp/current_recommendation_validation_latest.json")):
        if not packet_path.exists():
            warnings.append({"type": "validation_artifact_missing", "path": str(packet_path)})
            continue
        try:
            payload = json.loads(packet_path.read_text(encoding="utf-8"))
        except Exception as exc:
            warnings.append({"type": "validation_artifact_unreadable", "path": str(packet_path), "error": str(exc)})
            continue
        targets = []
        if isinstance(payload.get("items"), list):
            for row in payload.get("items") or []:
                targets.append({k: row.get(k) for k in ("blocking_issues", "under_validated_issues", "validation_tasks", "watch_reason")})
        if isinstance(payload.get("symbols"), list) or isinstance(payload.get("logics"), list):
            targets.append({"symbols": payload.get("symbols"), "logics": payload.get("logics")})
        banned = _contains_banned(targets)
        if banned:
            problems.append({"type": "banned_validation_artifact_blocker_term", "path": str(packet_path), "terms": banned})
    return {"problems": problems, "warnings": warnings}


def _json_or_empty(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def validate_fund_first_recommendation_contract() -> dict:
    """Keep the user-facing recommendation surface fund-primary.

    Strategies, repair lanes, movers, and investor-flow seeds may provide
    validation context, but they must not fill selected recommendations when
    fund recommendation/symbol consensus is absent.
    """
    problems = []
    warnings = []
    rec_agent = ROOT / "tools" / "agents" / "recommendation_agent.py"
    try:
        source = rec_agent.read_text(encoding="utf-8")
    except Exception as exc:
        return {"problems": [{"type": "recommendation_agent_unreadable", "error": str(exc)}], "warnings": warnings}

    required_source_guards = {
        "fund_seed_source_priority": "fund_seed_symbols=committee_fund_universe_symbols or fund_recommendation_symbols or fund_consensus_symbols",
        "no_fund_seed_empty_universe": "active_symbols=[]",
        "selected_requires_fund_seed": "else:\n        selected=[]",
        "selected_requires_fund_source_model": "recommendation_source_model') == 'fund_consensus_primary_committee_reviewed'",
        "strategy_fallback_suppressed_warning": "strategy fallback suppressed",
    }
    compact_source = source.replace(" ", "")
    for name, needle in required_source_guards.items():
        haystack = compact_source if name in {"fund_seed_source_priority", "no_fund_seed_empty_universe", "selected_requires_fund_seed"} else source
        expected = needle.replace(" ", "") if haystack is compact_source else needle
        if expected not in haystack:
            problems.append({"type": "missing_fund_first_source_guard", "guard": name})

    recs = _json_or_empty(Path("/tmp/recommendations_latest.json"))
    if recs:
        rows = recs.get("items") or []
        seed_count = int(recs.get("committee_fund_universe_seed_count") or 0) + int(recs.get("fund_recommendation_seed_count") or 0) + int(recs.get("fund_consensus_seed_count") or 0)
        if rows and (recs.get("fund_seed_source") == "none" or seed_count == 0):
            problems.append({"type": "strategy_filled_recommendations_without_fund_seed", "item_count": len(rows), "fund_seed_source": recs.get("fund_seed_source")})
        non_fund_primary = [
            r.get("symbol") for r in rows
            if ((r.get("validation_basis") or {}).get("recommendation_source_model") != "fund_consensus_primary_committee_reviewed")
        ]
        if non_fund_primary:
            problems.append({"type": "selected_recommendation_not_fund_primary", "symbols": non_fund_primary[:10]})
        missing_committee = [
            r.get("symbol") for r in rows
            if not (((r.get("investment_committee") or {}).get("synthesis") or {}).get("decision"))
        ]
        if missing_committee:
            problems.append({"type": "selected_recommendation_missing_committee_review", "symbols": missing_committee[:10]})
    else:
        warnings.append({"type": "recommendations_artifact_missing", "path": "/tmp/recommendations_latest.json"})

    guardian = ROOT / "tools" / "agents" / "org_improvement_guardian_agent.py"
    if guardian.exists():
        guardian_source = guardian.read_text(encoding="utf-8")
        if "fund-first" not in guardian_source or "strategy-first" not in guardian_source:
            warnings.append({"type": "improvement_guardian_missing_explicit_fund_first_language"})
    return {"problems": problems, "warnings": warnings}




def validate_runtime_writer_audit_contract() -> dict:
    problems = []
    warnings = []
    try:
        from tools.agents.research_pipeline_agent import runtime_writer_audit
        before = {"/tmp/declared_latest.json": {"mtime_ns": 1, "size": 1}}
        after = {"/tmp/declared_latest.json": {"mtime_ns": 2, "size": 2}, "/tmp/unexpected_latest.json": {"mtime_ns": 1, "size": 1}}
        audit = runtime_writer_audit("smoke", {"writes": ["/tmp/declared_latest.json"], "write_patterns": ["/tmp/pattern_*_latest.json"], "enforce_writes": True}, ["/tmp/declared_latest.json"], before, after)
        if audit.get("unexpected_count") != 1 or audit.get("enforcement") != "block":
            problems.append({"type": "runtime_writer_audit_contract_failed", "audit": audit})
        ignored_after = dict(after)
        ignored_after["/tmp/paper_trader_batch_pause_latest.json"] = {"mtime_ns": 1, "size": 1}
        ignored_after["/tmp/morning_recommendation_report_latest.json"] = {"mtime_ns": 1, "size": 1}
        ignored_after["/tmp/pattern_01_latest.json"] = {"mtime_ns": 1, "size": 1}
        ignored_audit = runtime_writer_audit("smoke", {"writes": ["/tmp/declared_latest.json"], "write_patterns": ["/tmp/pattern_*_latest.json"], "enforce_writes": True}, ["/tmp/declared_latest.json"], before, ignored_after)
        if ignored_audit.get("unexpected_count") != 1 or not {
            "/tmp/paper_trader_batch_pause_latest.json",
            "/tmp/morning_recommendation_report_latest.json",
        }.issubset(RUNTIME_WRITER_AUDIT_IGNORES):
            problems.append({"type": "runtime_writer_audit_ignore_contract_failed", "audit": ignored_audit})
    except Exception as exc:
        problems.append({"type": "runtime_writer_audit_import_failed", "error": str(exc)})
    return {"problems": problems, "warnings": warnings}



def validate_canonical_runtime_artifacts() -> dict:
    problems = []
    warnings = []
    pipeline = ROOT / "tools" / "agents" / "research_pipeline_agent.py"
    app_main = ROOT / "app" / "main.py"
    for path in (pipeline, app_main):
        text = path.read_text(encoding="utf-8")
        obsolete_key = "market_shock" + "_latest"
        if obsolete_key in text:
            problems.append({"type": "obsolete_market_shock_artifact_key", "file": str(path.relative_to(ROOT)), "canonical_key": "market_shock_mover_scout_latest"})
    pipeline_text = pipeline.read_text(encoding="utf-8")
    required_status_writers = (
        "/tmp/research_pipeline_status.json",
        "/tmp/research_pipeline_status_latest.json",
        "research_pipeline_status_latest.json",
        "paper_trader.research_pipeline_status.v1",
    )
    missing_status_writers = [needle for needle in required_status_writers if needle not in pipeline_text]
    if missing_status_writers:
        problems.append({
            "type": "missing_research_pipeline_status_writer",
            "file": str(pipeline.relative_to(ROOT)),
            "missing": missing_status_writers,
            "detail": "The organization status reader checks /tmp/research_pipeline_status.json first, so the pipeline must refresh that compact status every run.",
        })
    try:
        from tools.agents import research_pipeline_agent as pipeline_agent
        from app.database import save_latest_artifact
        probe = Path("/tmp/pipeline_smoke_market_shock_mover_scout_latest.json")
        stale = {"run_at": "2026-05-29T00:00:00+00:00", "summary": {"source": "db_stale"}}
        fresh = {"run_at": "2026-06-04T00:00:00+00:00", "summary": {"source": "file_fresh"}}
        save_latest_artifact(probe.name.removesuffix(".json"), stale, artifact_path=str(probe), status="ok", summary="stale smoke probe")
        write_json_shared(probe, fresh)
        loaded = pipeline_agent.read_json(str(probe))
        if (loaded.get("summary") or {}).get("source") != "file_fresh":
            problems.append({"type": "runtime_artifact_fresh_file_not_preferred", "loaded": loaded})
        try:
            probe.unlink()
        except Exception:
            pass
    except Exception as exc:
        warnings.append({"type": "runtime_artifact_freshness_probe_failed", "error": str(exc)})
    return {"problems": problems, "warnings": warnings}



def high_score_gate_observations(rows: list[dict]) -> list[dict]:
    blocked = [
        {
            "symbol": row.get("symbol"),
            "score": row.get("score"),
            "weighted_score": row.get("weighted_score"),
            "bucket": row.get("recommendation_bucket"),
        }
        for row in rows
        if float(row.get("score") or 0) >= 80 and row.get("recommendation_bucket") != "approved"
    ]
    if not blocked:
        return []
    return [{
        "type": "high_recommendation_score_blocked_by_committee_or_risk_gate",
        "rows": blocked[:8],
        "policy": "Expected safety-gate behavior; score alone does not grant approval.",
    }]


def validate_monitor_semantic_contract() -> dict:
    problems = []
    warnings = []
    observations = []
    monitor_path = ROOT / "static" / "monitor.js"
    try:
        monitor_js = monitor_path.read_text(encoding="utf-8")
    except Exception as exc:
        return {"problems": [{"type": "monitor_js_unreadable", "error": str(exc)}], "warnings": warnings, "observations": observations}
    if "function fundStabilityRaw" not in monitor_js:
        problems.append({"type": "missing_fund_stability_raw_helper"})
    sort_marker = "fundStabilityRaw(b)"
    tiebreak_marker = "(b.return_pct||0)-(a.return_pct||0)"
    if sort_marker not in monitor_js:
        problems.append({"type": "fund_inventory_sort_missing_stability_raw"})
    if tiebreak_marker not in monitor_js:
        problems.append({"type": "fund_inventory_sort_missing_raw_return_tiebreaker"})
    elif sort_marker in monitor_js and sort_marker not in monitor_js.split(tiebreak_marker, 1)[0]:
        problems.append({"type": "fund_inventory_raw_return_precedes_stability_score"})
    if "quality_after_duplicate_penalty ?? f?.fund_quality_score ?? f?.longevity_adjusted_quality_score ?? f?.quality_score" not in monitor_js:
        problems.append({"type": "fund_stability_display_missing_quality_fallback_chain"})
    if "추천 판단점수" not in monitor_js or "bucket 우선 정렬" not in monitor_js:
        problems.append({"type": "recommendation_decision_score_label_missing_sort_context"})
    if "Fund 합의점수" not in monitor_js or "추천 판단점수와 별도" not in monitor_js:
        problems.append({"type": "fund_consensus_score_label_missing_distinction"})
    if "Fund #순위는 weighted_score 기준" not in monitor_js:
        problems.append({"type": "fund_consensus_rank_policy_copy_missing"})
    fund_rec_path = Path("/tmp/fund_recommendation_consensus_latest.json")
    if fund_rec_path.exists():
        try:
            payload = json.loads(fund_rec_path.read_text(encoding="utf-8"))
            rows = list(payload.get("items") or [])
            if rows:
                expected = sorted(rows, key=lambda row: (float(row.get("weighted_score") or 0), float(row.get("score") or 0), str(row.get("symbol") or "")), reverse=True)
                actual_symbols = [row.get("symbol") for row in rows[:10]]
                expected_symbols = [row.get("symbol") for row in expected[:10]]
                if actual_symbols != expected_symbols:
                    warnings.append({"type": "fund_recommendation_consensus_order_differs_from_weighted_score", "actual_top10": actual_symbols, "expected_top10": expected_symbols})
                observations.extend(high_score_gate_observations(rows))
        except Exception as exc:
            warnings.append({"type": "fund_recommendation_semantic_probe_failed", "error": str(exc)})
    else:
        warnings.append({"type": "fund_recommendation_consensus_missing_for_semantic_probe"})

    price_path = Path("/tmp/paper_fund_price_replay_latest.json")
    if price_path.exists():
        try:
            payload = json.loads(price_path.read_text(encoding="utf-8"))
            rows = list(payload.get("standings") or [])
            if rows:
                def raw(row):
                    for key in ("quality_after_duplicate_penalty", "fund_quality_score", "longevity_adjusted_quality_score", "quality_score"):
                        value = row.get(key)
                        if value is not None:
                            try:
                                return float(value)
                            except Exception:
                                return None
                    return None
                missing = [row.get("id") for row in rows[:10] if raw(row) is None]
                if missing:
                    warnings.append({"type": "top_fund_rows_missing_display_stability_score", "fund_ids": missing})
                expected = sorted(rows, key=lambda row: ((raw(row) if raw(row) is not None else -999.0), bool(row.get("ranking_eligible")), float(row.get("return_pct") or 0)), reverse=True)
                actual_ids = [row.get("id") for row in rows[:10]]
                expected_ids = [row.get("id") for row in expected[:10]]
                if actual_ids != expected_ids:
                    warnings.append({"type": "artifact_order_differs_from_monitor_stability_order", "actual_top10": actual_ids, "expected_top10": expected_ids})
        except Exception as exc:
            warnings.append({"type": "fund_price_replay_semantic_probe_failed", "error": str(exc)})
    else:
        warnings.append({"type": "fund_price_replay_latest_missing_for_semantic_probe"})

    mirror_pairs = [
        (Path("/tmp/fund_registry_latest.json"), ROOT / "static" / "fund_registry_latest.json", "funds"),
        (Path("/tmp/fund_performance_evaluator_latest.json"), ROOT / "static" / "fund_performance_evaluator_latest.json", "evaluations"),
    ]
    freshness_pairs = [
        (Path("/tmp/fund_consensus_latest.json"), ROOT / "static" / "fund_consensus_latest.json"),
        (Path("/tmp/fund_recommendation_consensus_latest.json"), ROOT / "static" / "fund_recommendation_consensus_latest.json"),
        (Path("/tmp/recommendations_latest.json"), ROOT / "static" / "recommendations_latest.json"),
        (Path("/tmp/research_pipeline_latest.json"), ROOT / "static" / "research_pipeline_latest.json"),
    ]
    for tmp_path, static_path in freshness_pairs:
        if not tmp_path.exists() or not static_path.exists():
            continue
        try:
            tmp_payload = json.loads(tmp_path.read_text(encoding="utf-8"))
            static_payload = json.loads(static_path.read_text(encoding="utf-8"))
            tmp_run_at = tmp_payload.get("run_at") or (tmp_payload.get("contract") or {}).get("run_at")
            static_run_at = static_payload.get("run_at") or (static_payload.get("contract") or {}).get("run_at")
            lag_seconds = max(0, tmp_path.stat().st_mtime - static_path.stat().st_mtime)
            if tmp_run_at != static_run_at or lag_seconds > 600:
                warnings.append({
                    "type": "static_latest_mirror_stale",
                    "tmp": str(tmp_path),
                    "static": str(static_path),
                    "tmp_run_at": tmp_run_at,
                    "static_run_at": static_run_at,
                    "mtime_lag_seconds": round(lag_seconds, 1),
                    "policy": "UI/API must prefer DB, /tmp, or state/latest before static fallback.",
                })
        except Exception as exc:
            warnings.append({"type": "static_latest_mirror_probe_failed", "tmp": str(tmp_path), "static": str(static_path), "error": str(exc)})
    for tmp_path, static_path, row_key in mirror_pairs:
        if not tmp_path.exists() or not static_path.exists():
            warnings.append({"type": "fund_static_mirror_missing", "tmp": str(tmp_path), "static": str(static_path)})
            continue
        try:
            tmp_payload = json.loads(tmp_path.read_text(encoding="utf-8"))
            static_payload = json.loads(static_path.read_text(encoding="utf-8"))
            tmp_rows = list(tmp_payload.get(row_key) or [])
            static_rows = list(static_payload.get(row_key) or [])
            tmp_top = [row.get("id") or row.get("fund_id") for row in tmp_rows[:10]]
            static_top = [row.get("id") or row.get("fund_id") for row in static_rows[:10]]
            if tmp_top != static_top:
                problems.append({
                    "type": "fund_static_mirror_top_order_stale",
                    "tmp": str(tmp_path),
                    "static": str(static_path),
                    "tmp_top10": tmp_top,
                    "static_top10": static_top,
                })
        except Exception as exc:
            warnings.append({"type": "fund_static_mirror_probe_failed", "tmp": str(tmp_path), "static": str(static_path), "error": str(exc)})
    return {"problems": problems, "warnings": warnings, "observations": observations}

def main() -> int:
    output = Path("/tmp/pipeline_smoke_check_latest.json")
    compile_errors = []
    packet_errors = []
    guard_warnings = []
    config_validation = validate_research_config()
    recommendation_boundary = validate_recommendation_blocker_boundary()
    fund_first_contract = validate_fund_first_recommendation_contract()
    runtime_writer_contract = validate_runtime_writer_audit_contract()
    canonical_runtime_artifacts = validate_canonical_runtime_artifacts()
    monitor_semantic_contract = validate_monitor_semantic_contract()
    scheduled_paths = scheduled_agent_paths()
    for rel in scheduled_paths:
        path = ROOT / rel
        try:
            py_compile.compile(str(path), doraise=True)
        except Exception as exc:
            compile_errors.append({"file": rel, "error": str(exc)})
            continue
        packet_errors.extend(find_packet_reads_before_assignment(path))
        if not has_main_guard(path):
            guard_warnings.append({"file": rel, "warning": "missing conventional main guard"})
    warnings = []
    if packet_errors:
        warnings.append("Potential JSON packet/report/payload read before assignment in scheduled agents.")
    if compile_errors:
        warnings.append("Scheduled agent py_compile failure.")
    if guard_warnings:
        warnings.append("Some scheduled agents are missing conventional main guards.")
    if config_validation["problems"]:
        warnings.append("Research config validation failed.")
    if config_validation["warnings"]:
        warnings.append("Research config validation warnings present.")
    if recommendation_boundary["problems"]:
        warnings.append("Recommendation candidate validation boundary regression detected.")
    if recommendation_boundary["warnings"]:
        warnings.append("Recommendation candidate validation boundary warnings present.")
    if fund_first_contract["problems"]:
        warnings.append("Fund-first recommendation contract regression detected.")
    if fund_first_contract["warnings"]:
        warnings.append("Fund-first recommendation contract warnings present.")
    if runtime_writer_contract["problems"]:
        warnings.append("Runtime writer audit contract validation failed.")
    if runtime_writer_contract["warnings"]:
        warnings.append("Runtime writer audit contract validation warnings present.")
    if canonical_runtime_artifacts["problems"]:
        warnings.append("Canonical runtime artifact contract regression detected.")
    if canonical_runtime_artifacts["warnings"]:
        warnings.append("Canonical runtime artifact contract warnings present.")
    if monitor_semantic_contract["problems"]:
        warnings.append("Monitor semantic contract regression detected.")
    if monitor_semantic_contract["warnings"]:
        warnings.append("Monitor semantic contract warnings present.")
    report = {
        "run_at": utc_now(),
        "mode": "scheduled_agent_smoke_check",
        "real_trading": False,
        "contract": {
            "status": "ok" if not compile_errors and not packet_errors and not config_validation["problems"] and not recommendation_boundary["problems"] and not fund_first_contract["problems"] and not runtime_writer_contract["problems"] and not canonical_runtime_artifacts["problems"] and not monitor_semantic_contract["problems"] else "failed",
            "metrics": {
                "checked_agents": len(scheduled_paths),
                "compile_errors": len(compile_errors),
                "packet_reads_before_assignment": len(packet_errors),
                "main_guard_warnings": len(guard_warnings),
                "config_validation_problems": len(config_validation["problems"]),
                "config_validation_warnings": len(config_validation["warnings"]),
                "recommendation_boundary_problems": len(recommendation_boundary["problems"]),
                "recommendation_boundary_warnings": len(recommendation_boundary["warnings"]),
                "fund_first_contract_problems": len(fund_first_contract["problems"]),
                "fund_first_contract_warnings": len(fund_first_contract["warnings"]),
                "declared_stage_metadata_count": len(STAGE_DECLARATIONS),
                "runtime_writer_contract_problems": len(runtime_writer_contract["problems"]),
                "runtime_writer_contract_warnings": len(runtime_writer_contract["warnings"]),
                "canonical_runtime_artifact_problems": len(canonical_runtime_artifacts["problems"]),
                "canonical_runtime_artifact_warnings": len(canonical_runtime_artifacts["warnings"]),
                "monitor_semantic_contract_problems": len(monitor_semantic_contract["problems"]),
                "monitor_semantic_contract_warnings": len(monitor_semantic_contract["warnings"]),
                "monitor_semantic_contract_observations": len(monitor_semantic_contract.get("observations") or []),
            },
            "warnings": warnings,
        },
        "config_validation": config_validation,
        "recommendation_candidate_validation_boundary": recommendation_boundary,
        "fund_first_recommendation_contract": fund_first_contract,
        "runtime_writer_audit_contract": runtime_writer_contract,
        "canonical_runtime_artifacts": canonical_runtime_artifacts,
        "monitor_semantic_contract": monitor_semantic_contract,
        "declared_stage_metadata": STAGE_DECLARATIONS,
        "compile_errors": compile_errors,
        "packet_reads_before_assignment": packet_errors,
        "main_guard_warnings": guard_warnings,
    }
    write_json_shared(output, report)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 1 if compile_errors or packet_errors or config_validation["problems"] or recommendation_boundary["problems"] or fund_first_contract["problems"] or runtime_writer_contract["problems"] or canonical_runtime_artifacts["problems"] or monitor_semantic_contract["problems"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
