#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import os
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.agents.kis_real_position_monitor_agent import account_parts, balance_rows
from tools.agents.lib.agent_contract import attach_contract
from tools.agents.lib.kis_client import KisClient, output_rows, pick, num

TMP_JSON = Path("/tmp/morning_recommendation_report_latest.json")
TMP_TXT = Path("/tmp/morning_recommendation_report_latest.txt")
GUARD_POLICY_JSON = Path("/tmp/morning_pretrade_guard_policy_latest.json")
PAPER_BRACKET_PLAN_JSON = Path("/tmp/morning_paper_bracket_plan_latest.json")
STATE_DIR = ROOT / "state" / "latest"
STATIC_DIR = ROOT / "static"


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def write_private_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    try:
        fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
        path.chmod(0o600)
    finally:
        temporary.unlink(missing_ok=True)


def copy_private_text(source: Path, destination: Path) -> None:
    write_private_text(destination, source.read_text(encoding="utf-8"))


def load_json(path: str | Path) -> tuple[dict | None, dict]:
    p = Path(path)
    if not p.exists():
        return None, {"path": str(path), "exists": False}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        st = p.stat()
        age_minutes = int((datetime.now().timestamp() - st.st_mtime) / 60)
        meta = {
            "path": str(path),
            "exists": True,
            "mtime": datetime.fromtimestamp(st.st_mtime).astimezone().isoformat(),
            "age_minutes": age_minutes,
        }
        if isinstance(data, dict):
            for key in ("run_at", "last_run_at", "status"):
                if key in data:
                    meta[key] = data[key]
        return data, meta
    except Exception as exc:
        return None, {"path": str(path), "exists": True, "error": str(exc)}


def artifact_epoch(data: dict | None, meta: dict) -> float:
    for value in (
        (data or {}).get("run_at"),
        (data or {}).get("last_run_at"),
        ((data or {}).get("contract") or {}).get("run_at"),
        meta.get("mtime"),
    ):
        try:
            return datetime.fromisoformat(str(value).replace("Z", "+00:00")).timestamp()
        except (TypeError, ValueError):
            continue
    return 0.0


def load_freshest_json(paths: list[str | Path]) -> tuple[dict | None, dict]:
    candidates = [load_json(path) for path in paths]
    return max(candidates, key=lambda row: artifact_epoch(row[0], row[1]))


def effective_pipeline_status(pipeline: dict | None) -> str | None:
    """Prefer the underlying run status over the status-wrapper diagnosis.

    research_pipeline_status may say needs_attention solely because the
    recommendation surface abstained.  Treating that wrapper as a failed
    pipeline makes a valid fail-closed abstention impossible.
    """
    if not isinstance(pipeline, dict):
        return None
    return pipeline.get("pipeline_status") or pipeline.get("status")


def safe_abstention(recommendations: dict | None, pipeline: dict | None) -> bool:
    rec_contract = ((recommendations or {}).get("contract") or {}).get("status")
    surface = (recommendations or {}).get("recommendation_surface") or {}
    pipeline_status = effective_pipeline_status(pipeline)
    return bool(
        rec_contract == "ok"
        and surface.get("state") == "abstained"
        and pipeline_status in ("ok", "healthy")
        and not ((recommendations or {}).get("items") or [])
    )


def bucket_of(item: dict) -> str:
    return item.get("bucket") or item.get("recommendation_bucket") or item.get("action") or "unknown"


def market_of(item: dict) -> str:
    return item.get("market") or ("KR" if str(item.get("symbol", "")).endswith((".KS", ".KQ")) else "US")


def reason_of(item: dict) -> str:
    return (
        item.get("primary_reason")
        or item.get("buy_gate_primary_reason")
        or item.get("committee_primary_reason")
        or item.get("gate")
        or "n/a"
    )


def round_trip_cost_bps(symbol: str) -> float:
    try:
        from tools.agents.cost_model import round_trip_cost_bps as _round_trip_cost_bps

        return float(_round_trip_cost_bps(symbol))
    except Exception:
        return 31.0 if str(symbol).upper().endswith((".KS", ".KQ")) else 16.0


def extended_session_profile(item: dict) -> dict:
    market = market_of(item)
    if market == "US":
        return {
            "extended_session_capable": True,
            "sessions": ["daytime", "pre_market", "regular", "after_market"],
            "guard": "프리/애프터 가격이 목표가 근처면 추격 금지",
        }
    return {
        "extended_session_capable": True,
        "sessions": ["장전 시간외 종가", "정규장", "장후 시간외 종가", "시간외 단일가", "NXT 가능 종목은 Pre/Main/After"],
        "guard": "NXT/시간외 가능 여부를 종목별로 확인하고 갭·유동성 위험을 먼저 표시",
    }


def position_response_policy(item: dict) -> dict:
    fq = item.get("financial_quality") or {}
    disclosures = item.get("disclosure_risk") or {}
    fund = item.get("fund_recommendation_consensus") or item.get("fund_consensus") or {}
    strategy_id = str(item.get("strategy_id") or item.get("logic") or item.get("source_strategy_id") or "").lower()
    style_text = " ".join(str(x).lower() for x in [item.get("strategy_role"), fund.get("support_type")] if x)
    financial_adjustment = float(item.get("financial_score_adjustment") or fq.get("score_adjustment") or 0)
    supports = fq.get("supports") or []
    warnings = fq.get("warnings") or []
    buy_fund_count = int(fund.get("buy_fund_count") or item.get("buy_fund_count") or 0)
    high_disclosure = int(disclosures.get("high") or 0)
    medium_disclosure = int(disclosures.get("medium") or 0)
    fundamental_terms = ("value", "quality", "garp", "dividend", "financial_safety", "fundamental")
    speculative_terms = ("event", "issue", "volume", "breakout", "momentum", "theme", "mover", "surge")
    fundamental_score = (
        (2 if financial_adjustment > 0 else 0)
        + (2 if supports else 0)
        + (2 if buy_fund_count >= 2 else 0)
        + (2 if any(t in strategy_id or t in style_text for t in fundamental_terms) else 0)
        - (2 if warnings else 0)
        - (3 if high_disclosure else 0)
    )
    speculative_score = (
        (3 if any(t in strategy_id or t in style_text for t in speculative_terms) else 0)
        + (2 if high_disclosure or medium_disclosure >= 2 else 0)
        + (1 if not supports and financial_adjustment <= 0 else 0)
    )
    if fundamental_score >= 4 and speculative_score < 4:
        return {
            "category": "fundamental_accumulation_candidate",
            "primary_action_on_drawdown": "average_down_on_confirmed_discount",
            "average_down_allowed": True,
            "reason": "재무/펀드 근거 유지 시 하락은 추가매수 후보",
        }
    if speculative_score >= 3:
        return {
            "category": "speculative_alpha_or_event_trade",
            "primary_action_on_drawdown": "cut_loss_no_average_down",
            "average_down_allowed": False,
            "reason": "이벤트/모멘텀 실패는 물타기보다 손절 우선",
        }
    return {
        "category": "mixed_or_unproven_candidate",
        "primary_action_on_drawdown": "hold_or_reduce_until_revalidated",
        "average_down_allowed": False,
        "reason": "추가매수할 durable thesis 부족",
    }


def execution_plan(item: dict) -> dict:
    last = item.get("last_price")
    target_1 = item.get("target_1")
    target_2 = item.get("target_2")
    target_3 = item.get("target_3")
    stop = item.get("stop_reference") or item.get("stop_price")
    try:
        chase_above = min(float(target_1), float(last) * 1.04) if target_1 and last else target_1
    except Exception:
        chase_above = target_1
    return {
        "policy": "proposal_only_bracket_and_extended_session_plan",
        "real_trading": False,
        "order_calls": "none",
        "on_buy_request": "실주문 금지; 승인 전 paper 보호주문 계획만 생성",
        "entry_guard": {
            "block_if_pre_or_open_at_or_above_target_1": bool(target_1),
            "chase_above_price": chase_above,
            "gap_up_watch_pct": 4.0,
            "opening_range_minutes": 15,
        },
        "bracket": {
            "take_profit": [x for x in (target_1, target_2, target_3) if x is not None],
            "scale_out": [40, 30, 30],
            "stop_loss": stop,
            "trailing_stop": {"trail_pct": 3.0, "activate_after": "1차 목표 또는 장중 +5%"},
        },
        "extended_session": extended_session_profile(item),
        "position_response_policy": position_response_policy(item),
    }


def kis_symbol_code(symbol: str) -> str:
    return str(symbol or "").upper().replace(".KS", "").replace(".KQ", "").zfill(6)


def order_rows(client: KisClient) -> list[dict]:
    acct, prod = account_parts(client)
    path = os.getenv("KIS_OPEN_ORDERS_PATH", "/uapi/domestic-stock/v1/trading/inquire-psbl-rvsecncl")
    tr_id = os.getenv("KIS_TR_ID_OPEN_ORDERS", "TTTC8036R")
    query = {
        "CANO": acct,
        "ACNT_PRDT_CD": prod,
        "CTX_AREA_FK100": "",
        "CTX_AREA_NK100": "",
        "INQR_DVSN_1": "0",
        "INQR_DVSN_2": "0",
    }
    payload = client.get(path, tr_id, query, timeout=15)
    if payload.get("rt_cd") not in (None, "0"):
        raise RuntimeError(f"KIS open order inquiry failed: {payload.get('msg_cd')} {payload.get('msg1')}")
    return output_rows(payload)


def parse_account_review(items: list[dict]) -> dict:
    client = KisClient()
    if not client.settings.configured:
        return {
            "status": "unavailable",
            "provider_state": client.disabled_packet(),
            "warnings": [client.disabled_packet()["reason"]],
            "holdings": [],
            "open_orders": [],
            "summary": {"holding_count": 0, "open_order_count": 0},
        }

    warnings: list[str] = []
    holdings: list[dict] = []
    open_orders: list[dict] = []
    try:
        rows = balance_rows(client)
        for row in rows:
            code = str(pick(row, "pdno", "prdt_code", "stck_shrn_iscd", "isu_cd") or "").zfill(6)
            qty = num(pick(row, "hldg_qty", "ord_psbl_qty", "evlu_qty", "qty")) or 0.0
            if not code or code == "000000" or qty <= 0:
                continue
            holdings.append(
                {
                    "code": code,
                    "symbol": f"{code}.KS",
                    "name": pick(row, "prdt_name", "prdt_name120", "hts_kor_isnm") or code,
                    "qty": qty,
                    "sellable_qty": num(pick(row, "ord_psbl_qty")),
                    "current_price": num(pick(row, "prpr", "now_pric", "stck_prpr")),
                    "avg_price": num(pick(row, "pchs_avg_pric", "pchs_avg_price", "avg_prvs")),
                    "pnl_rate_pct": num(pick(row, "evlu_pfls_rt", "evlu_erng_rt")),
                    "eval_amt": num(pick(row, "evlu_amt")),
                }
            )
    except Exception as exc:
        warnings.append(f"balance_inquiry_failed:{type(exc).__name__}:{str(exc)[:160]}")

    try:
        for row in order_rows(client):
            code = str(pick(row, "pdno", "prdt_code", "stck_shrn_iscd", "isu_cd") or "").zfill(6)
            if not code or code == "000000":
                continue
            open_orders.append(
                {
                    "code": code,
                    "symbol": f"{code}.KS",
                    "name": pick(row, "prdt_name", "prdt_name120", "hts_kor_isnm") or code,
                    "side": pick(row, "sll_buy_dvsn_cd_name", "sll_buy_dvsn_cd", "ord_dvsn_name"),
                    "order_qty": num(pick(row, "ord_qty", "tot_ccld_qty")),
                    "unfilled_qty": num(pick(row, "psbl_qty", "rmn_qty", "ord_unpr")),
                    "order_price": num(pick(row, "ord_unpr")),
                    "order_no": pick(row, "odno", "odno_orgno", "orgn_odno"),
                }
            )
    except Exception as exc:
        warnings.append(f"open_order_inquiry_failed:{type(exc).__name__}:{str(exc)[:160]}")

    rec_codes = {kis_symbol_code(row.get("symbol")) for row in items}
    holding_codes = {row["code"] for row in holdings}
    open_order_codes = {row["code"] for row in open_orders}
    overlapping_holdings = sorted(rec_codes & holding_codes)
    overlapping_orders = sorted(rec_codes & open_order_codes)
    return {
        "status": "ok" if not warnings else "degraded",
        "real_trading": False,
        "authority": "read_only_account_and_open_order_context_no_order_submission",
        "summary": {
            "holding_count": len(holdings),
            "open_order_count": len(open_orders),
            "recommendation_holding_overlap_count": len(overlapping_holdings),
            "recommendation_open_order_overlap_count": len(overlapping_orders),
        },
        "holdings": holdings[:50],
        "open_orders": open_orders[:50],
        "recommendation_conflicts": {
            "already_held_codes": overlapping_holdings,
            "open_order_codes": overlapping_orders,
        },
        "warnings": warnings,
    }


def compact_item(item: dict) -> dict:
    return {
        "symbol": item.get("symbol"),
        "market": market_of(item),
        "name": item.get("name"),
        "action": item.get("action"),
        "action_label": item.get("action_label"),
        "bucket": bucket_of(item),
        "trade_eligible": item.get("trade_eligible"),
        "score": item.get("score"),
        "last_price": item.get("last_price"),
        "latest_price_date": item.get("latest_price_date"),
        "target_1": item.get("target_1"),
        "target_2": item.get("target_2"),
        "target_3": item.get("target_3"),
        "primary_reason": reason_of(item),
        "round_trip_cost_bps": round_trip_cost_bps(str(item.get("symbol") or "")),
        "execution_plan": execution_plan(item),
    }


def build_trade_strategy_proposals(eligible: list[dict], account_review: dict) -> list[dict]:
    held = set((account_review.get("recommendation_conflicts") or {}).get("already_held_codes") or [])
    ordered = set((account_review.get("recommendation_conflicts") or {}).get("open_order_codes") or [])
    proposals = []
    for item in eligible[:10]:
        symbol = str(item.get("symbol") or "")
        code = kis_symbol_code(symbol)
        plan = execution_plan(item)
        action = "paper_entry_plan"
        if code in ordered:
            action = "skip_existing_open_order"
        elif code in held:
            action = "review_existing_position_before_add"
        proposals.append(
            {
                "symbol": symbol,
                "name": item.get("name"),
                "proposal": action,
                "authority": "proposal_only_no_order_submission",
                "score": item.get("score"),
                "reference_price": item.get("last_price"),
                "entry_guard": plan["entry_guard"],
                "bracket": plan["bracket"],
                "position_response_policy": plan["position_response_policy"],
                "net_return_guard": {
                    "round_trip_cost_bps": round_trip_cost_bps(symbol),
                    "skip_if_expected_edge_below_cost": True,
                },
            }
        )
    return proposals


def build_auto_apply_proposals(eligible: list[dict], account_review: dict) -> list[dict]:
    proposals = []
    if account_review.get("status") == "ok":
        proposals.append(
            {
                "proposal": "enable_morning_pretrade_conflict_gate",
                "status": "candidate",
                "authority": "proposal_only_requires_explicit_approval",
                "effect": "추천 종목이 이미 보유/미체결이면 실전 진입 제안 대신 포지션 점검 제안으로 바꿉니다.",
            }
        )
    proposals.append(
        {
            "proposal": "publish_paper_bracket_plan_for_trade_eligible",
            "status": "candidate",
            "authority": "proposal_only_requires_explicit_approval",
            "effect": "매수후보마다 목표/손절/trailing/gap guard를 paper 계획으로 저장하고 UI/Telegram에 노출합니다.",
            "candidate_count": len(eligible),
        }
    )
    proposals.append(
        {
            "proposal": "require_human_confirmation_for_any_kis_order",
            "status": "guardrail",
            "authority": "always_on_safety_guard",
            "effect": "자동적용 후보가 있어도 KIS 주문 제출/정정/취소는 별도 명시 승인 없이는 금지합니다.",
        }
    )
    return proposals



def build_applied_guard_policy(account_review: dict) -> dict:
    conflicts = account_review.get("recommendation_conflicts") or {}
    return {
        "run_at": utc_now(),
        "mode": "morning_pretrade_guard_policy",
        "status": "ok",
        "real_trading": False,
        "authority": "approved_paper_pretrade_guard_no_order_submission",
        "applied_proposals": [
            "enable_morning_pretrade_conflict_gate",
            "require_human_confirmation_for_any_kis_order",
        ],
        "conflict_gate": {
            "enabled": True,
            "already_held_codes": conflicts.get("already_held_codes") or [],
            "open_order_codes": conflicts.get("open_order_codes") or [],
            "effect": "추천 종목이 이미 보유/미체결이면 신규 진입 제안 대신 포지션 점검 제안으로 전환",
        },
        "kis_order_guard": {
            "enabled": True,
            "blocked_without_explicit_human_confirmation": [
                "submit_order",
                "cancel_order",
                "replace_order",
                "modify_order",
            ],
            "required_confirmation_scope": "separate explicit Bayman approval for each real KIS order workflow",
        },
        "summary": {
            "holding_conflict_count": len(conflicts.get("already_held_codes") or []),
            "open_order_conflict_count": len(conflicts.get("open_order_codes") or []),
            "kis_order_guard_enabled": True,
        },
    }


def build_paper_bracket_plan(eligible: list[dict], account_review: dict) -> dict:
    proposals = build_trade_strategy_proposals(eligible, account_review)
    return {
        "run_at": utc_now(),
        "mode": "morning_paper_bracket_plan",
        "status": "ok",
        "real_trading": False,
        "authority": "approved_paper_plan_only_no_order_submission",
        "applied_proposals": ["publish_paper_bracket_plan_for_trade_eligible"],
        "summary": {
            "candidate_count": len(eligible),
            "plan_count": len(proposals),
            "order_submission_calls": "none",
        },
        "plans": proposals,
    }

def format_price(value: Any) -> str:
    if value is None:
        return "-"
    try:
        return f"{float(value):,.0f}"
    except Exception:
        return str(value)


def build_report() -> tuple[dict, str]:
    now_utc = datetime.now(timezone.utc)
    local_now = datetime.now().astimezone()
    report_date = local_now.date().isoformat()

    recommendations, rec_meta = load_json("/tmp/recommendations_latest.json")
    pipeline, pipe_meta = load_freshest_json([
        "/tmp/research_pipeline_status.json",
        "/tmp/research_pipeline_latest.json",
        ROOT / "state/latest/research_pipeline_latest.json",
    ])
    committee, committee_meta = load_json("/tmp/investment_committee_latest.json")

    items: list[dict] = []
    if isinstance(recommendations, dict):
        raw_items = recommendations.get("items") or recommendations.get("recommendations") or []
        if isinstance(raw_items, list):
            items = [x for x in raw_items if isinstance(x, dict)]

    eligible = [x for x in items if x.get("trade_eligible") is True or str(bucket_of(x)).lower() == "approved"]
    watch = [x for x in items if x not in eligible]
    buy_gate = recommendations.get("buy_gate_diagnostics", {}) if isinstance(recommendations, dict) else {}
    account_review = parse_account_review(items)
    trade_strategy_proposals = build_trade_strategy_proposals(eligible, account_review)
    auto_apply_proposals = build_auto_apply_proposals(eligible, account_review)
    applied_guard_policy = build_applied_guard_policy(account_review)
    paper_bracket_plan = build_paper_bracket_plan(eligible, account_review)

    summary = {
        "recommendation_count": len(items),
        "trade_eligible_count": len(eligible),
        "watch_count": len(watch),
        "blocked_count": sum(1 for x in watch if str(bucket_of(x)).lower() not in ("watch", "research_watch")),
        "bucket_counts": dict(Counter(bucket_of(x) for x in items)),
        "market_counts": dict(Counter(market_of(x) for x in items)),
        "pipeline_status": effective_pipeline_status(pipeline),
        "buy_gate": buy_gate,
        "account_review": account_review.get("summary"),
        "trade_strategy_proposal_count": len(trade_strategy_proposals),
        "auto_apply_proposal_count": len(auto_apply_proposals),
    }

    abstained = safe_abstention(recommendations, pipeline)
    report = {
        "run_at": now_utc.isoformat(),
        "run_at_kst": local_now.isoformat(),
        "report_date_kst": report_date,
        "mode": "daily_morning_recommendation_report",
        "status": "ok" if items or abstained else "needs_attention",
        "recommendation_surface": {
            "state": "published" if items else ("abstained" if abstained else "empty_unexpected"),
            "reason": ((recommendations or {}).get("recommendation_surface") or {}).get("reason"),
        },
        "policy": {
            "paper_only": True,
            "real_trading": False,
            "order_submission_calls": "none",
            "order_cancel_replace_calls": "none",
            "broker_read_only_context": True,
            "broker_endpoints": "read-only account/open-order/quote context only when KIS read-only is configured",
        },
        "source_artifacts": {
            "recommendations_latest": rec_meta,
            "research_pipeline_status": pipe_meta,
            "investment_committee_latest": committee_meta,
        },
        "summary": summary,
        "account_review": account_review,
        "trade_strategy_proposals": trade_strategy_proposals,
        "auto_apply_proposals": auto_apply_proposals,
        "applied_auto_apply_proposals": [
            "enable_morning_pretrade_conflict_gate",
            "publish_paper_bracket_plan_for_trade_eligible",
            "require_human_confirmation_for_any_kis_order",
        ],
        "applied_guard_policy": applied_guard_policy,
        "paper_bracket_plan": paper_bracket_plan,
        "trade_eligible": [compact_item(x) for x in eligible[:25]],
        "watch_preview": [compact_item(x) for x in watch[:25]],
    }
    attach_contract(
        report,
        "morning_recommendation_report",
        status=report["status"] if account_review.get("status") != "degraded" else "degraded",
        outputs={
            "recommendation_count": len(items),
            "trade_eligible_count": len(eligible),
            "trade_strategy_proposal_count": len(trade_strategy_proposals),
            "auto_apply_proposal_count": len(auto_apply_proposals),
            "auto_apply_applied_count": 3,
        },
        metrics=summary,
        warnings=account_review.get("warnings") or [],
        next_actions=["Approved pretrade guards are active for paper planning; require separate explicit approval before any real KIS order workflow."],
    )

    lines = [
        f"Bayman morning recommendation+pretrade report ({report_date} KST)",
        f"Status: {report['status']}; real_trading=false; order submission=none",
        f"Pipeline: {summary.get('pipeline_status')} / 추천 {len(items)} / 매수후보 {len(eligible)} / 관망 {len(watch)}",
    ]
    ar = account_review.get("summary") or {}
    lines.append(
        f"한투 read-only: {account_review.get('status')} / 보유 {ar.get('holding_count', 0)} / 미체결 {ar.get('open_order_count', 0)} / 추천-보유 겹침 {ar.get('recommendation_holding_overlap_count', 0)}"
    )
    if account_review.get("warnings"):
        lines.append(f"한투 경고: {', '.join(str(x) for x in account_review.get('warnings')[:2])}")
    if isinstance(buy_gate, dict) and buy_gate:
        lines.append(
            f"Buy gate: threshold {buy_gate.get('candidate_threshold')}, eligible {buy_gate.get('trade_eligible_count', len(eligible))}, reasons {buy_gate.get('primary_reason_counts', {})}"
        )

    lines.extend(["", "매수 후보 + 전략 제안:"])
    for proposal in trade_strategy_proposals[:10]:
        targets = proposal.get("bracket", {}).get("take_profit") or []
        stop = proposal.get("bracket", {}).get("stop_loss")
        guard = proposal.get("entry_guard") or {}
        policy = proposal.get("position_response_policy") or {}
        lines.append(
            f"- {proposal.get('symbol')} {proposal.get('name')}: {proposal.get('proposal')} score {proposal.get('score')} 기준가 {format_price(proposal.get('reference_price'))}"
        )
        lines.append(f"  목표 {targets}, 손절 {stop}, 추격금지 {format_price(guard.get('chase_above_price'))}, 비용 {proposal.get('net_return_guard', {}).get('round_trip_cost_bps')}bp")
        lines.append(f"  하락대응: {policy.get('primary_action_on_drawdown')} ({policy.get('reason')})")
    if not trade_strategy_proposals:
        lines.append("- none")

    lines.extend(["", "적용된 pretrade 가드/계획(주문 금지):"])
    for name in report.get("applied_auto_apply_proposals", []):
        lines.append(f"- {name}: applied")
    lines.append(f"- paper bracket plans: {paper_bracket_plan.get('summary', {}).get('plan_count', 0)}")

    lines.extend(["", "관망/차단 preview:"])
    for item in watch[:10]:
        lines.append(f"- {item.get('symbol')} {item.get('name') or item.get('symbol')}: {item.get('action_label') or item.get('action') or bucket_of(item)} / {bucket_of(item)} score {item.get('score', 'n/a')}, gate: {reason_of(item)}")
    if not watch:
        lines.append("- none")

    lines.append("")
    lines.append("Policy: proposal-only; 한투 주문 제출/정정/취소는 명시 승인 전 금지.")
    return report, "\n".join(lines) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser(description="Morning recommendation report with read-only pretrade account context; no real orders.")
    ap.parse_args()
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    STATIC_DIR.mkdir(parents=True, exist_ok=True)
    report, text = build_report()
    write_private_text(TMP_JSON, json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    write_private_text(TMP_TXT, text)
    write_private_text(GUARD_POLICY_JSON, json.dumps(report["applied_guard_policy"], ensure_ascii=False, indent=2) + "\n")
    write_private_text(PAPER_BRACKET_PLAN_JSON, json.dumps(report["paper_bracket_plan"], ensure_ascii=False, indent=2) + "\n")
    for dest in [STATE_DIR / TMP_JSON.name, STATIC_DIR / TMP_JSON.name]:
        copy_private_text(TMP_JSON, dest)
    for dest in [STATE_DIR / TMP_TXT.name, STATIC_DIR / TMP_TXT.name]:
        copy_private_text(TMP_TXT, dest)
    for src in [GUARD_POLICY_JSON, PAPER_BRACKET_PLAN_JSON]:
        for dest in [STATE_DIR / src.name, STATIC_DIR / src.name]:
            copy_private_text(src, dest)
    print(text)
    print(json.dumps({"status": report["status"], "delivery": "local_artifact_only", "artifact": str(TMP_JSON)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
