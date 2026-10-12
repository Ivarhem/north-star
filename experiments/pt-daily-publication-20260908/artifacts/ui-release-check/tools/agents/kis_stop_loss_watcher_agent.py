#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
import time
from datetime import datetime, time as dtime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from app.config import get_settings
from tools.agents.kis_real_position_monitor_agent import balance_rows, parse_holdings
from tools.agents.lib.kis_client import KisClient, first_output, num, pick
from tools.agents.lib.volatility_policy import stop_context
from tools.execution.order_proposals import create_protective_sell_proposal

STATE_PATH = Path(os.getenv("KIS_STOP_WATCH_STATE", "/tmp/kis_stop_loss_watcher_state.json"))
HEARTBEAT_PATH = Path(os.getenv("KIS_STOP_WATCH_HEARTBEAT", "/tmp/kis_stop_loss_watcher_heartbeat.json"))
EVENT_LOG_PATH = Path(os.getenv("KIS_STOP_WATCH_EVENTS", "/tmp/kis_stop_loss_watcher_events.jsonl"))
LOCK_PATH = Path(os.getenv("KIS_STOP_WATCH_LOCK", "/tmp/kis_stop_loss_watcher.lock"))
KST = ZoneInfo("Asia/Seoul")
MAX_WINDOW = int(os.getenv("KIS_STOP_WINDOW_SIZE", "60"))

WATCH = {
    "001540": {"name": "안국약품", "stop_price": 9940.0, "stop_loss_pct": -8.0, "max_sell_qty": 50},
    "002780": {"name": "진흥기업", "stop_price": 1015.0, "stop_loss_pct": -5.0, "max_sell_qty": 500},
    "001260": {"name": "남광토건", "stop_price": 11340.0, "stop_loss_pct": -5.0, "max_sell_qty": 40},
    "004170": {"name": "신세계", "stop_price": 718000.0, "stop_loss_pct": 0.0, "max_sell_qty": 1},
    "012160": {"name": "영흥", "stop_price": 1550.0, "stop_loss_pct": -6.0, "max_sell_qty": 60},
    "037710": {"name": "광주신세계", "stop_price": 45000.0, "stop_loss_pct": -6.0, "max_sell_qty": 2},
    "097800": {"name": "윈팩", "stop_price": 1970.0, "stop_loss_pct": -8.0, "max_sell_qty": 45},
    "111710": {"name": "남화산업", "stop_price": 5860.0, "stop_loss_pct": -8.0, "max_sell_qty": 15},
    "122350": {"name": "삼기", "stop_price": 1750.0, "stop_loss_pct": -7.0, "max_sell_qty": 52},
    "177350": {"name": "베셀", "stop_price": 720.0, "stop_loss_pct": -8.0, "max_sell_qty": 17},
}


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def load_json(path: Path, default: dict) -> dict:
    try:
        return json.loads(path.read_text())
    except Exception:
        return default


def write_json(path: Path, data: dict) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2))
    tmp.replace(path)


def append_event(event: dict) -> None:
    EVENT_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    with EVENT_LOG_PATH.open("a") as fh:
        fh.write(json.dumps(event, ensure_ascii=False, sort_keys=True) + "\n")


def acquire_lock() -> bool:
    try:
        fd = os.open(str(LOCK_PATH), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        os.write(fd, str(os.getpid()).encode())
        os.close(fd)
        return True
    except FileExistsError:
        try:
            pid = int(LOCK_PATH.read_text().strip() or "0")
            os.kill(pid, 0)
            return False
        except Exception:
            try:
                LOCK_PATH.unlink()
            except FileNotFoundError:
                pass
            return acquire_lock()


def release_lock() -> None:
    try:
        if LOCK_PATH.read_text().strip() == str(os.getpid()):
            LOCK_PATH.unlink()
    except Exception:
        pass


def volatility_db_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(get_settings().database_path)
    conn.row_factory = sqlite3.Row
    return conn


def is_regular_session(now: datetime | None = None) -> bool:
    now = now or datetime.now(KST)
    if now.weekday() >= 5:
        return False
    return dtime(9, 0) <= now.time() <= dtime(15, 20)


def price(client: KisClient, code: str) -> float | None:
    payload = client.get(
        "/uapi/domestic-stock/v1/quotations/inquire-price",
        os.getenv("KIS_TR_ID_PRICE", "FHKST01010100"),
        {"FID_COND_MRKT_DIV_CODE": "J", "FID_INPUT_ISCD": code},
        timeout=8,
    )
    row = first_output(payload)
    return num(pick(row, "stck_prpr", "prpr", "last", "price"))


def account_parts(client: KisClient) -> tuple[str, str]:
    acct = (client.settings.account_cano or "").replace("-", "")
    prod = client.settings.account_product_code or ""
    if len(acct) >= 10 and (not prod or len(prod) != 2):
        prod = acct[-2:]
        acct = acct[:-2]
    if not acct or not prod:
        raise RuntimeError("missing KIS account settings")
    return acct, prod


def price_tick(price_value: float) -> int:
    p = abs(float(price_value or 0))
    if p < 2000:
        return 1
    if p < 5000:
        return 5
    if p < 20000:
        return 10
    if p < 50000:
        return 50
    if p < 200000:
        return 100
    if p < 500000:
        return 500
    return 1000


def floor_to_tick(price_value: float) -> int:
    tick = price_tick(price_value)
    return max(tick, int(float(price_value) // tick * tick))


def sell_order_body(account: tuple[str, str], code: str, qty: int, order_type: str, limit_price: float | None) -> dict:
    cano, product = account
    if order_type == "market":
        div, price_value = "01", "0"
    else:
        div, price_value = "00", str(int(limit_price or 0))
    return {
        "CANO": cano,
        "ACNT_PRDT_CD": product,
        "PDNO": code,
        "ORD_DVSN": div,
        "ORD_QTY": str(int(qty)),
        "ORD_UNPR": price_value,
    }


def record_tick(state: dict, ok: bool, latency_ms: float, error: str | None = None) -> dict:
    window = state.setdefault("health_window", [])
    item = {"at": utc_now(), "ok": bool(ok), "latency_ms": round(float(latency_ms), 2)}
    if error:
        item["error"] = error[:160]
    window.append(item)
    del window[:-MAX_WINDOW]
    total = len(window) or 1
    success_count = sum(1 for x in window if x.get("ok"))
    success_rate = success_count / total
    latencies = sorted(float(x.get("latency_ms") or 0) for x in window if x.get("ok"))
    p95 = latencies[min(len(latencies) - 1, int(len(latencies) * 0.95))] if latencies else None
    consecutive_failures = 0
    for x in reversed(window):
        if x.get("ok"):
            break
        consecutive_failures += 1
    if success_rate >= 0.95 and (p95 is None or p95 <= 1500):
        status, interval = "healthy", 1.0
    elif success_rate >= 0.80 and consecutive_failures < 3:
        status, interval = "watchful", 2.0
    elif success_rate >= 0.60 and consecutive_failures < 5:
        status, interval = "degraded", 5.0
    else:
        status, interval = "critical", 10.0
    metrics = {
        "window_size": total,
        "success_rate": round(success_rate, 4),
        "p95_latency_ms": p95,
        "consecutive_failures": consecutive_failures,
        "status": status,
        "recommended_interval_seconds": interval,
    }
    state["health"] = metrics
    return metrics


def near_stop(observations: list[dict]) -> bool:
    for obs in observations:
        code = str(obs.get("code") or "")
        cfg = WATCH.get(code) or {}
        price_value = obs.get("price")
        stop_price = cfg.get("stop_price")
        if price_value and stop_price and float(price_value) <= float(stop_price) * 1.01:
            return True
        if obs.get("stop_hit") or obs.get("loss_hit"):
            return True
    return False


def adaptive_sleep_seconds(packet: dict, state: dict, args: argparse.Namespace) -> float:
    if not (args.adaptive_interval and (args.ignore_market_hours or is_regular_session())):
        return max(0.2, args.interval) if (args.ignore_market_hours or is_regular_session()) else 60.0
    health = state.get("health") or {}
    interval = float(health.get("recommended_interval_seconds") or args.interval)
    if near_stop(packet.get("observations") or []):
        interval = min(interval, float(args.near_stop_max_interval))
    return max(0.2, min(float(args.max_interval), interval))


def maybe_propose_sell(client: KisClient, state: dict, item: dict, observed_price: float, effective_stop_loss_pct: float | None, args: argparse.Namespace) -> dict:
    code = item["code"]
    cfg = WATCH[code]
    today = datetime.now(KST).date().isoformat()
    notification_key = f"{code}:{today}"
    if notification_key in state.setdefault("dry_run_stop_notified", {}):
        return {"action": "skip", "reason": "proposal_already_created_today", "code": code}
    sellable = int(item.get("sellable_qty") or item.get("qty") or 0)
    qty = min(sellable, int(cfg.get("max_sell_qty") or sellable))
    if qty <= 0:
        return {"action": "skip", "reason": "no_sellable_qty", "code": code}

    final_item = item
    final_price = observed_price
    limit_price = None
    if args.order_type == "protective_limit":
        limit_price = floor_to_tick(max(1.0, final_price * (1.0 - args.limit_slip_pct / 100.0)))

    event = {
        "run_at": utc_now(),
        "action": "protective_sell_proposal",
        "code": code,
        "name": item.get("name") or cfg.get("name"),
        "qty": qty,
        "observed_price": observed_price,
        "final_price": final_price,
        "avg_price": final_item.get("avg_price"),
        "pnl_rate_pct": final_item.get("pnl_rate_pct"),
        "stop_price": cfg.get("stop_price"),
        "stop_loss_pct": cfg.get("stop_loss_pct"),
        "effective_stop_loss_pct": effective_stop_loss_pct,
        "order_type": args.order_type,
        "limit_price": limit_price,
        "dry_run": True,
        "approval_required": False,
        "execution_policy": "automatic_protective_sell",
    }
    if os.getenv("KIS_ORDER_PROPOSALS_ENABLED", "").lower() in {"1", "true", "yes", "on"}:
        proposal, created = create_protective_sell_proposal(
            code=code,
            name=event["name"],
            qty=qty,
            observed_price=final_price,
            limit_price=int(limit_price or 0),
            stop_price=float(cfg["stop_price"]),
            stop_loss_pct=effective_stop_loss_pct,
            pnl_rate_pct=final_item.get("pnl_rate_pct"),
            ttl_seconds=int(os.getenv("KIS_ORDER_PROPOSAL_TTL_SECONDS", "300")),
        )
        event.update({"proposal_id": proposal["proposal_id"], "proposal_created": created, "expires_at": proposal["expires_at"]})
    state["dry_run_stop_notified"][notification_key] = utc_now()
    append_event(event)
    return event


def evaluate(client: KisClient, state: dict, args: argparse.Namespace) -> dict:
    rows = balance_rows(client)
    holdings = parse_holdings(rows)
    by_code = {x["code"]: x for x in holdings if x["code"] in WATCH}
    triggers = state.setdefault("triggers", {})
    actions = []
    observations = []
    with volatility_db_connection() as vol_conn:
        for code, item in by_code.items():
            cfg = WATCH[code]
            current = price(client, code) or item.get("current_price")
            rate = item.get("pnl_rate_pct")
            vol_ctx = stop_context(vol_conn, code, cfg.get("stop_loss_pct"))
            adjusted_loss_pct = vol_ctx.get("adjusted_stop_loss_pct")
            required_ticks = max(int(args.confirm_ticks), int(vol_ctx.get("loss_trigger_confirm_ticks") or 1))
            stop_hit = current is not None and current <= float(cfg["stop_price"])
            loss_hit = rate is not None and adjusted_loss_pct is not None and rate <= float(adjusted_loss_pct)
            key = f"{code}:consecutive"
            triggers[key] = int(triggers.get(key) or 0) + 1 if (stop_hit or loss_hit) else 0
            # Price hard stops remain immediate; ATR buffering only affects PnL-rate-only stops.
            pre_stop_active = triggers[key] >= (int(args.confirm_ticks) if stop_hit else required_ticks)
            observations.append({
                "code": code,
                "name": item.get("name"),
                "price": current,
                "pnl_rate_pct": rate,
                "trigger_count": triggers[key],
                "required_trigger_count": int(args.confirm_ticks) if stop_hit else required_ticks,
                "stop_hit": stop_hit,
                "loss_hit": loss_hit,
                "base_stop_loss_pct": cfg.get("stop_loss_pct"),
                "adjusted_stop_loss_pct": adjusted_loss_pct,
                "volatility_context": vol_ctx,
                "pre_stop_active": pre_stop_active,
            })
            if pre_stop_active:
                actions.append(maybe_propose_sell(client, state, item, float(current or 0), adjusted_loss_pct, args))
    heartbeat = {
        "run_at": utc_now(),
        "mode": "kis_stop_loss_watcher",
        "dry_run": True,
        "approval_required": False,
        "execution_policy": "automatic_protective_sell",
        "regular_session": is_regular_session(),
        "watch_count": len(WATCH),
        "holding_count": len(by_code),
        "observations": observations,
        "actions": actions,
    }
    if state.get("health"):
        heartbeat["health"] = state["health"]
        heartbeat["next_interval_seconds"] = adaptive_sleep_seconds(heartbeat, state, args)
    write_json(HEARTBEAT_PATH, heartbeat)
    return heartbeat


def main() -> None:
    ap = argparse.ArgumentParser(description="KIS real-position protective-sell proposal watcher. It never places orders.")
    ap.add_argument("--loop", action="store_true")
    ap.add_argument("--interval", type=float, default=float(os.getenv("KIS_STOP_WATCH_INTERVAL", "1.0")))
    ap.add_argument("--confirm-ticks", type=int, default=int(os.getenv("KIS_STOP_CONFIRM_TICKS", "2")))
    ap.add_argument("--order-type", choices=["protective_limit"], default="protective_limit")
    ap.add_argument("--limit-slip-pct", type=float, default=float(os.getenv("KIS_STOP_LIMIT_SLIP_PCT", "1.0")))
    ap.add_argument("--ignore-market-hours", action="store_true")
    ap.add_argument("--adaptive-interval", action=argparse.BooleanOptionalAction, default=os.getenv("KIS_STOP_ADAPTIVE_INTERVAL", "true").lower() not in {"0", "false", "no", "off"})
    ap.add_argument("--max-interval", type=float, default=float(os.getenv("KIS_STOP_MAX_INTERVAL", "10.0")))
    ap.add_argument("--near-stop-max-interval", type=float, default=float(os.getenv("KIS_STOP_NEAR_STOP_MAX_INTERVAL", "2.0")))
    args = ap.parse_args()

    os.environ.setdefault("KIS_ENABLE_READONLY", "true")
    os.environ.setdefault("KIS_MIN_REQUEST_INTERVAL_SECONDS", "0.05")
    if not acquire_lock():
        print(json.dumps({"run_at": utc_now(), "status": "skipped", "reason": "watcher_already_running"}, ensure_ascii=False))
        return
    try:
        client = KisClient()
        state = load_json(STATE_PATH, {"sold": {}, "triggers": {}})
        while True:
            if args.ignore_market_hours or is_regular_session():
                started = time.monotonic()
                try:
                    packet = evaluate(client, state, args)
                    health = record_tick(state, True, (time.monotonic() - started) * 1000.0)
                    packet["health"] = health
                    packet["next_interval_seconds"] = adaptive_sleep_seconds(packet, state, args)
                except Exception as exc:
                    health = record_tick(state, False, (time.monotonic() - started) * 1000.0, f"{type(exc).__name__}: {exc}")
                    packet = {"run_at": utc_now(), "mode": "kis_stop_loss_watcher", "status": "tick_failed", "error": type(exc).__name__, "health": health, "next_interval_seconds": adaptive_sleep_seconds({}, state, args)}
                    write_json(HEARTBEAT_PATH, packet)
                write_json(STATE_PATH, state)
            else:
                packet = {"run_at": utc_now(), "mode": "kis_stop_loss_watcher", "status": "idle_outside_regular_session", "dry_run": True, "approval_required": False, "execution_policy": "automatic_protective_sell", "health": state.get("health")}
                write_json(HEARTBEAT_PATH, packet)
            print(json.dumps(packet, ensure_ascii=False), flush=True)
            if not args.loop:
                return
            time.sleep(float(packet.get("next_interval_seconds") or (60.0 if not (args.ignore_market_hours or is_regular_session()) else args.interval)))
    finally:
        release_lock()


if __name__ == "__main__":
    main()
