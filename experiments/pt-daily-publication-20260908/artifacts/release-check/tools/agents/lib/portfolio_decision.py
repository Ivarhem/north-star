from __future__ import annotations

from datetime import datetime, timezone
from typing import Any


def _number(value: Any) -> float | None:
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    return result if result == result else None


def _timestamp(value: Any) -> datetime | None:
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        return parsed.replace(tzinfo=timezone.utc) if parsed.tzinfo is None else parsed.astimezone(timezone.utc)
    except (TypeError, ValueError):
        return None


def _symbol(value: Any) -> str:
    raw = str(value or "").strip().upper()
    if raw.isdigit() and len(raw) <= 6:
        return f"{raw.zfill(6)}.KS"
    return raw


def _trust(source: str, packet: dict[str, Any], now: datetime, max_age_hours: float) -> dict[str, Any]:
    asof = _timestamp(packet.get("run_at") or packet.get("generated_at") or packet.get("asof"))
    age_minutes = max(0.0, (now - asof).total_seconds() / 60.0) if asof else None
    contract = packet.get("contract") if isinstance(packet.get("contract"), dict) else {}
    status = str(packet.get("status") or contract.get("status") or "unknown").lower()
    usable = bool(asof and status == "ok" and age_minutes <= max_age_hours * 60.0)
    if not asof:
        quality, reason = "invalid", "수집 시점을 확인할 수 없음"
    elif status != "ok":
        quality, reason = "invalid", f"원천 상태가 {status}"
    elif age_minutes > max_age_hours * 60.0:
        quality, reason = "stale", f"{max_age_hours:g}시간 신선도 한도 초과"
    else:
        quality, reason = "fresh", "판단에 사용할 수 있는 최신 데이터"
    return {
        "source": source,
        "asof": asof.isoformat() if asof else None,
        "retrieved_at": now.isoformat(),
        "quality": quality,
        "age_minutes": round(age_minutes, 1) if age_minutes is not None else None,
        "decision_usable": usable,
        "reason": reason,
    }


def capacity_from_morning_report(report: dict[str, Any]) -> dict[str, Any]:
    review = report.get("account_review") if isinstance(report.get("account_review"), dict) else {}
    rows = review.get("holdings") if isinstance(review.get("holdings"), list) else []
    holdings = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        holdings.append({
            "symbol": _symbol(row.get("symbol") or row.get("code")),
            "name": str(row.get("name") or row.get("symbol") or row.get("code") or "-"),
            "qty": _number(row.get("qty") or row.get("quantity")),
            "current_price": _number(row.get("current_price")),
            "avg_price": _number(row.get("avg_price")),
            "eval_amt_krw": _number(row.get("eval_amt_krw") or row.get("eval_amt")),
            "pnl_krw": _number(row.get("pnl_krw")),
            "pnl_rate_pct": _number(row.get("pnl_rate_pct") or row.get("pnl_pct")),
        })
    return {
        "run_at": report.get("run_at") or report.get("generated_at"),
        "status": review.get("status") or report.get("status") or "unknown",
        "holdings": holdings,
        "open_orders": [],
        "cash_available_krw": None,
        "total_asset_krw": None,
        "fallback_source": "morning_recommendation_report",
    }


def _recommendation_map(packet: dict[str, Any]) -> tuple[dict[str, dict[str, Any]], set[str]]:
    mapped: dict[str, dict[str, Any]] = {}
    watch_symbols: set[str] = set()
    primary = packet.get("items") or packet.get("recommendations") or []
    watch = packet.get("research_watch_items") or []
    for row in primary if isinstance(primary, list) else []:
        if isinstance(row, dict) and _symbol(row.get("symbol")):
            mapped[_symbol(row.get("symbol"))] = row
    for row in watch if isinstance(watch, list) else []:
        if not isinstance(row, dict):
            continue
        symbol = _symbol(row.get("symbol"))
        if symbol:
            watch_symbols.add(symbol)
            mapped.setdefault(symbol, row)
    return mapped, watch_symbols


def build_portfolio_decision(
    capacity: dict[str, Any],
    recommendations: dict[str, Any],
    *,
    now: datetime | None = None,
    max_age_hours: float = 36.0,
    max_position_pct: float = 25.0,
    reserve_cash_pct: float = 20.0,
) -> dict[str, Any]:
    now = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    capacity = capacity if isinstance(capacity, dict) else {}
    recommendations = recommendations if isinstance(recommendations, dict) else {}
    account_trust = _trust("kis_read_only_capacity", capacity, now, max_age_hours)
    recommendation_trust = _trust("recommendation_pipeline", recommendations, now, max_age_hours)

    raw_holdings = capacity.get("holdings") if isinstance(capacity.get("holdings"), list) else []
    open_symbols = {
        _symbol(row.get("symbol") or row.get("code"))
        for row in (capacity.get("open_orders") or [])
        if isinstance(row, dict)
    }
    total_asset = _number(capacity.get("total_asset_krw"))
    cash = _number(capacity.get("cash_available_krw"))
    valid_eval_total = sum(max(0.0, _number(row.get("eval_amt_krw")) or 0.0) for row in raw_holdings if isinstance(row, dict))
    if not total_asset or total_asset <= 0:
        total_asset = valid_eval_total + max(0.0, cash or 0.0) if cash is not None and valid_eval_total > 0 else None
    account_complete = bool(total_asset and total_asset > 0) and all(
        isinstance(row, dict) and (_number(row.get("eval_amt_krw")) or 0) > 0 for row in raw_holdings
    )
    if raw_holdings and not account_complete:
        account_trust = {**account_trust, "quality": "invalid", "decision_usable": False, "reason": "보유 평가액 또는 총자산이 불완전함"}

    rec_map, watch_symbols = _recommendation_map(recommendations)
    output_holdings: list[dict[str, Any]] = []
    for raw in raw_holdings:
        if not isinstance(raw, dict):
            continue
        symbol = _symbol(raw.get("symbol") or raw.get("code"))
        eval_amt = _number(raw.get("eval_amt_krw"))
        weight = (eval_amt / total_asset * 100.0) if eval_amt is not None and total_asset else None
        concentrated = bool(weight is not None and weight > max_position_pct)
        has_open_order = symbol in open_symbols
        rec = rec_map.get(symbol, {})
        trade_eligible = recommendation_trust["decision_usable"] and rec.get("trade_eligible") is True
        is_watch = symbol in watch_symbols or str(rec.get("recommendation_bucket") or rec.get("bucket") or "").lower() == "research_watch"

        secondary: list[str] = []
        if concentrated:
            secondary.append("position_concentration")
        if has_open_order:
            secondary.append("open_order_exists")
        if rec and not recommendation_trust["decision_usable"]:
            secondary.append("recommendation_unusable")

        if not account_trust["decision_usable"]:
            state, label, reason = "decision_hold", "판단 보류", account_trust["reason"]
        elif concentrated:
            state, label, reason = "concentration_review", "비중 위험 검토", f"현재 비중이 참고 상한 {max_position_pct:g}%를 초과"
        elif has_open_order:
            state, label, reason = "open_order_review", "미체결 확인", "동일 종목 미체결 주문 존재"
        elif trade_eligible:
            state, label, reason = "add_review", "추가매수 검토 · 실행 불가", "명시적 paper 후보이며 참고 비중 상한 이내"
        elif is_watch:
            state, label, reason = "hold_revalidate", "보유 근거 재검토", "연구관찰 상태라 매수 권한 없음"
        else:
            state, label, reason = "thesis_refresh", "보유 논리 갱신", "최신 추천 판단과 직접 연결되지 않음"

        output_holdings.append({
            "symbol": symbol,
            "name": str(raw.get("name") or symbol or "-"),
            "held_quantity": _number(raw.get("qty")),
            "current_price_krw": _number(raw.get("current_price")),
            "average_price_krw": _number(raw.get("avg_price")),
            "evaluation_krw": eval_amt,
            "unrealized_pnl_krw": _number(raw.get("pnl_krw")),
            "unrealized_pnl_pct": _number(raw.get("pnl_rate_pct")),
            "portfolio_weight_pct": round(weight, 2) if weight is not None else None,
            "decision": {"state": state, "label": label, "reason": reason},
            "secondary_flags": secondary,
            "open_order_present": has_open_order,
            "change_conditions": [
                "계좌·가격 데이터가 신선도 검사를 통과해야 함",
                "보유 논리와 손실 무효화 조건을 최신 근거로 재확인",
                "비중·현금 한도와 미체결 상태를 함께 확인",
            ],
        })

    output_holdings.sort(key=lambda row: (row["portfolio_weight_pct"] is None, -(row["portfolio_weight_pct"] or 0)))
    scenario_usable = account_trust["decision_usable"] and bool(total_asset)
    scenario_rows = []
    if scenario_usable:
        cap_value = total_asset * max_position_pct / 100.0
        for row in output_holdings:
            evaluation = row["evaluation_krw"] or 0.0
            scenario_rows.append({
                "symbol": row["symbol"],
                "name": row["name"],
                "current_weight_pct": row["portfolio_weight_pct"],
                "reference_cap_pct": max_position_pct,
                "exposure_delta_to_cap_krw": round(cap_value - evaluation),
                "state": "over_reference_cap" if evaluation > cap_value else "within_reference_cap",
            })

    max_weight = max((row["portfolio_weight_pct"] or 0 for row in output_holdings), default=0.0)
    overall = "unavailable" if not account_trust["decision_usable"] else ("empty" if not output_holdings else "ready")
    return {
        "schema": "paper_trader.portfolio_decision.v1",
        "run_at": now.isoformat(),
        "mode": "read_only_decision_support",
        "status": overall,
        "authority": {"broker_order_authority": False, "real_order_calls": "none", "approval_required_for_buy": True},
        "trust": {"account": account_trust, "recommendations": recommendation_trust},
        "summary": {
            "holding_count": len(output_holdings),
            "total_asset_krw": round(total_asset, 2) if total_asset is not None else None,
            "cash_available_krw": round(cash, 2) if cash is not None else None,
            "cash_weight_pct": round(cash / total_asset * 100.0, 2) if cash is not None and total_asset else None,
            "max_position_weight_pct": round(max_weight, 2),
            "concentration_count": sum("position_concentration" in row["secondary_flags"] for row in output_holdings),
            "open_order_symbol_count": sum(row["open_order_present"] for row in output_holdings),
        },
        "holdings": output_holdings,
        "rebalance": {
            "status": "reference_only" if scenario_usable else "unavailable",
            "rows": scenario_rows,
            "assumptions": {"max_position_pct": max_position_pct, "reserve_cash_pct": reserve_cash_pct},
            "exclusions": ["수수료", "세금", "슬리피지", "체결 가능성"],
            "notice": "주문 제안이 아닌 참고 노출 차이이며 수량·주문가는 계산하지 않음",
        },
        "disclaimer": "읽기 전용 판단 보조 화면. 실제 주문 호출과 자동 매수 권한 없음.",
    }
