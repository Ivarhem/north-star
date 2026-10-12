#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from app.database import init_db
from tools.agents.lib.agent_contract import attach_contract
from tools.agents.lib.kis_client import KisClient, output_rows, pick, num, utc_now
from tools.agents.kis_real_position_monitor_agent import account_parts, balance_rows
from tools.agents.morning_recommendation_report_agent import order_rows

OUT = "/tmp/kis_account_trade_capacity_latest.json"
PRIVATE_STATE_OUT = Path("/tmp/kis_account_trade_capacity_private_latest.json")

CASH_FIELDS = (
    "dnca_tot_amt",
    "dnca_tot_amt2",
    "ord_psbl_cash",
    "ord_psbl_amt",
    "nass_amt",
    "dpsamt_tot_amt",
    "cash_available_krw",
)
ORDERABLE_FIELDS = (
    "ord_psbl_cash",
    "ord_psbl_amt",
    "max_buy_amt",
    "nrcvb_buy_amt",
    "buy_psbl_amt",
    "sbst_pric",
)
TOTAL_ASSET_FIELDS = (
    "tot_evlu_amt",
    "scts_evlu_amt",
    "evlu_amt_smtl_amt",
    "tot_asst_amt",
    "nass_amt",
)
PNL_FIELDS = (
    "evlu_pfls_smtl_amt",
    "tot_evlu_pfls_amt",
    "evlu_pfls_amt_smtl_amt",
)


def mask_account(client: KisClient) -> str | None:
    try:
        cano, product = account_parts(client)
    except Exception:
        return None
    tail = cano[-4:] if cano else "????"
    return f"****{tail}-{product or '**'}"


def first_num(row: dict[str, Any], names: tuple[str, ...]) -> float | None:
    for name in names:
        value = num(row.get(name))
        if value is not None:
            return value
    return None


def summarize_balance_rows(rows: list[dict[str, Any]]) -> dict[str, Any]:
    summary_rows = [r for r in rows if not str(pick(r, "pdno", "prdt_code", "stck_shrn_iscd", "isu_cd") or "").strip()]
    candidates = summary_rows + rows
    cash = orderable = total_asset = pnl = None
    raw_sources: dict[str, str | None] = {}
    for row in candidates:
        if cash is None:
            for field in CASH_FIELDS:
                value = num(row.get(field))
                if value is not None:
                    cash = value; raw_sources["cash_available_krw"] = field; break
        if orderable is None:
            for field in ORDERABLE_FIELDS:
                value = num(row.get(field))
                if value is not None:
                    orderable = value; raw_sources["orderable_cash_krw"] = field; break
        if total_asset is None:
            for field in TOTAL_ASSET_FIELDS:
                value = num(row.get(field))
                if value is not None:
                    total_asset = value; raw_sources["total_asset_krw"] = field; break
        if pnl is None:
            for field in PNL_FIELDS:
                value = num(row.get(field))
                if value is not None:
                    pnl = value; raw_sources["unrealized_pnl_krw"] = field; break
    return {
        "cash_available_krw": cash,
        "orderable_cash_krw": orderable if orderable is not None else cash,
        "total_asset_krw": total_asset,
        "unrealized_pnl_krw": pnl,
        "raw_field_sources": raw_sources,
        "summary_row_count": len(summary_rows),
    }


def parse_holdings(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for row in rows:
        code = str(pick(row, "pdno", "prdt_code", "stck_shrn_iscd", "isu_cd") or "").zfill(6)
        qty = num(pick(row, "hldg_qty", "ord_psbl_qty", "evlu_qty", "qty")) or 0.0
        if not code or code == "000000" or qty <= 0:
            continue
        out.append({
            "code": code,
            "symbol": f"{code}.KS",
            "name": pick(row, "prdt_name", "prdt_name120", "hts_kor_isnm") or code,
            "qty": qty,
            "sellable_qty": num(pick(row, "ord_psbl_qty")),
            "current_price": num(pick(row, "prpr", "now_pric", "stck_prpr")),
            "avg_price": num(pick(row, "pchs_avg_pric", "pchs_avg_price", "avg_prvs")),
            "pnl_rate_pct": num(pick(row, "evlu_pfls_rt", "evlu_erng_rt")),
            "pnl_krw": num(pick(row, "evlu_pfls_amt", "evlu_erng_amt")),
            "eval_amt_krw": num(pick(row, "evlu_amt")),
        })
    return out


def parse_open_orders(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for row in rows:
        code = str(pick(row, "pdno", "prdt_code", "stck_shrn_iscd", "isu_cd") or "").zfill(6)
        qty = num(pick(row, "ord_qty", "tot_ccld_qty", "rmn_qty", "ord_unpr"))
        if not code or code == "000000":
            continue
        out.append({
            "code": code,
            "symbol": f"{code}.KS",
            "name": pick(row, "prdt_name", "prdt_name120", "hts_kor_isnm") or code,
            "order_no": pick(row, "odno", "orgn_odno"),
            "side": pick(row, "sll_buy_dvsn_cd_name", "sll_buy_dvsn_cd"),
            "order_qty": num(pick(row, "ord_qty")),
            "remaining_qty": num(pick(row, "rmn_qty", "ord_psbl_qty")),
            "order_price": num(pick(row, "ord_unpr")),
            "order_time": pick(row, "ord_tmd", "ord_dt"),
            "raw_status": pick(row, "ord_dvsn_name", "ord_gno_brno"),
        })
    return out


def capacity_policy(orderable_cash: float | None, total_asset: float | None) -> dict[str, Any]:
    warnings: list[str] = []
    if orderable_cash is None:
        warnings.append("orderable_cash_unavailable")
        usable_cash = None
        per_trade_cap = None
    else:
        usable_cash = max(0.0, float(orderable_cash) * 0.80)
        caps = [usable_cash * 0.20, 500000.0]
        if total_asset is not None:
            caps.append(float(total_asset) * 0.10)
        per_trade_cap = max(0.0, min(caps))
    return {
        "reserve_cash_pct": 20.0,
        "max_new_orders_per_morning": 3,
        "max_notional_krw_hard_cap": 500000,
        "usable_cash_krw": round(usable_cash, 2) if usable_cash is not None else None,
        "per_trade_notional_cap_krw": round(per_trade_cap, 2) if per_trade_cap is not None else None,
        "warnings": warnings,
        "policy": "read_only_capacity_for_order_intent_preview_no_order_authority",
    }


def write_private(path: Path, packet: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=str(path.parent), text=True)
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(packet, handle, ensure_ascii=False, indent=2, default=str)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_name, path)
        os.chmod(path, 0o600)
    except Exception:
        try:
            os.unlink(tmp_name)
        except FileNotFoundError:
            pass
        raise


def main() -> None:
    ap = argparse.ArgumentParser(description="Read-only KIS account trade capacity; no order calls.")
    ap.add_argument("--output", default=OUT)
    ap.add_argument("--private-output", default=str(PRIVATE_STATE_OUT))
    args = ap.parse_args()

    init_db()
    client = KisClient()
    provider = "korea_investment_openapi"
    if not client.settings.configured:
        state = client.disabled_packet()
        packet = {
            "run_at": utc_now(),
            "mode": "kis_account_trade_capacity",
            "provider": provider,
            "real_trading": False,
            "authority": "read_only_private_account_capacity_no_orders",
            "status": "disabled",
            "provider_state": state,
            "account_masked": mask_account(client),
            "cash_available_krw": None,
            "orderable_cash_krw": None,
            "total_asset_krw": None,
            "holding_count": 0,
            "open_order_count": 0,
            "holdings": [],
            "open_orders": [],
            "capacity_policy": capacity_policy(None, None),
            "warnings": [state.get("reason")],
        }
        attach_contract(packet, "kis_account_capacity_agent", status="ok", outputs={"holding_count": 0, "open_order_count": 0}, metrics={"provider_configured": False}, warnings=packet["warnings"], next_actions=["Configure KIS read-only credentials to enable capacity sizing."])
        write_private(Path(args.output), packet)
        write_private(Path(args.private_output), packet)
        print(json.dumps(packet, ensure_ascii=False, indent=2, default=str))
        return

    warnings: list[str] = []
    errors: list[dict[str, str]] = []
    balance = []
    open_order_raw = []
    try:
        balance = balance_rows(client)
    except Exception as exc:
        errors.append({"source": "balance", "error": type(exc).__name__, "message": str(exc)[:240]})
    try:
        open_order_raw = order_rows(client)
    except Exception as exc:
        errors.append({"source": "open_orders", "error": type(exc).__name__, "message": str(exc)[:240]})

    summary = summarize_balance_rows(balance)
    holdings = parse_holdings(balance)
    open_orders = parse_open_orders(open_order_raw)
    policy = capacity_policy(summary.get("orderable_cash_krw"), summary.get("total_asset_krw"))
    warnings.extend(policy.get("warnings") or [])
    warnings.extend([e["message"] for e in errors])

    status = "ok" if not errors else ("degraded" if balance else "error")
    packet = {
        "run_at": utc_now(),
        "mode": "kis_account_trade_capacity",
        "provider": provider,
        "real_trading": False,
        "authority": "read_only_private_account_capacity_no_orders",
        "status": status,
        "account_masked": mask_account(client),
        "cash_available_krw": summary.get("cash_available_krw"),
        "orderable_cash_krw": summary.get("orderable_cash_krw"),
        "total_asset_krw": summary.get("total_asset_krw"),
        "unrealized_pnl_krw": summary.get("unrealized_pnl_krw"),
        "holding_count": len(holdings),
        "open_order_count": len(open_orders),
        "holdings": holdings,
        "open_orders": open_orders,
        "capacity_policy": policy,
        "raw_field_sources": summary.get("raw_field_sources"),
        "summary_row_count": summary.get("summary_row_count"),
        "errors": errors,
        "warnings": warnings,
        "privacy": {
            "static_mirror_allowed": False,
            "account_id_masked": True,
            "secret_fields_written": False,
        },
    }
    attach_contract(packet, "kis_account_capacity_agent", status="ok" if status in {"ok", "degraded"} else "degraded", outputs={"holding_count": len(holdings), "open_order_count": len(open_orders)}, metrics={"orderable_cash_krw_present": summary.get("orderable_cash_krw") is not None, "total_asset_krw_present": summary.get("total_asset_krw") is not None, "error_count": len(errors)}, warnings=warnings, next_actions=["Use this private artifact for order-intent preview sizing only; do not submit orders from this agent."])
    write_private(Path(args.output), packet)
    write_private(Path(args.private_output), packet)
    print(json.dumps(packet, ensure_ascii=False, indent=2, default=str))


if __name__ == "__main__":
    main()
