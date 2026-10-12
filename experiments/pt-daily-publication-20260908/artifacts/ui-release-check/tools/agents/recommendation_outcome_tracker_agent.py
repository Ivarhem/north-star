#!/usr/bin/env python3
from __future__ import annotations

import argparse
import ast
import json
import re
import sqlite3
import sys
import shutil
from datetime import datetime, timezone, time
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from app.config import get_settings
from app.database import init_db, recommendation_outcome_summary, utc_now
from app.symbols import display_name
from tools.agents.lib.agent_contract import attach_contract
from tools.agents.lib.runtime import write_json
from tools.agents.lib.recommendation_history_payload import decode_recommendation_payload
from tools.agents.cost_model import net_return_pct, round_trip_cost_bps


def pct(a: float, b: float) -> float | None:
    return round((a / b - 1) * 100, 2) if b else None


def market_of(symbol: str) -> str:
    return "KR" if symbol.endswith((".KS", ".KQ")) else "US"


def benchmark_symbol_for(symbol: str) -> str:
    return "^KS11" if market_of(symbol) == "KR" else "SPY"


def attach_net_returns(outcome: dict, symbol: str) -> dict:
    # Net-of-cost view: gross fields stay untouched for comparability; costs are
    # subtracted only from the traded leg (benchmark stays gross).
    gross = outcome.get("forward_return_pct")
    if gross is None:
        return outcome
    outcome["round_trip_cost_bps"] = round_trip_cost_bps(symbol)
    net = net_return_pct(gross, symbol)
    outcome["net_forward_return_pct"] = net
    bench = outcome.get("benchmark_return_pct")
    outcome["net_excess_return_pct"] = round(net - bench, 2) if net is not None and bench is not None else None
    return outcome


def price_rows(conn: sqlite3.Connection, symbol: str, start_date: str, limit: int) -> list[sqlite3.Row]:
    return conn.execute(
        """
        SELECT date, open, high, low, close
        FROM price_bars
        WHERE symbol = ? AND timeframe = '1d' AND date >= ?
        ORDER BY date ASC
        LIMIT ?
        """,
        (symbol, start_date, limit),
    ).fetchall()


def compute_outcome(conn: sqlite3.Connection, row: sqlite3.Row, horizon: int) -> dict:
    run_date = row["run_at"][:10]
    symbol = row["symbol"]
    try:
        rec_payload = decode_recommendation_payload(row["payload_json"])
    except json.JSONDecodeError:
        rec_payload = {}
    critic = rec_payload.get("critic") or {}
    committee = ((rec_payload.get("investment_committee") or {}).get("synthesis") or {})
    committee_labels = rec_payload.get("committee_labels") or (rec_payload.get("investment_committee") or {}).get("labels") or {}
    financial_quality = rec_payload.get("financial_quality") or {}
    decision_context = {
        "score": row["score"],
        "confidence_grade": row["confidence_grade"],
        "critic_severity": critic.get("severity") or "none",
        "critic_issue_count": len(critic.get("issues") or []),
        "committee_decision": committee.get("decision") or "none",
        "committee_score": committee.get("score"),
        "committee_overall_label": committee_labels.get("overall"),
        "committee_risk_label": committee_labels.get("risk_posture"),
        "committee_evidence_label": committee_labels.get("evidence_sufficiency"),
        "financial_score_adjustment": financial_quality.get("score_adjustment"),
    }
    rows = price_rows(conn, symbol, run_date, horizon + 1)
    if len(rows) < 2:
        return {
            "status": "pending",
            "bars": len(rows),
            "horizon_days": horizon,
            "symbol": symbol,
            "run_date": run_date,
            **decision_context,
        }

    entry = float(rows[0]["close"])
    final_row = rows[-1]
    final = float(final_row["close"])
    max_close = max(float(r["close"]) for r in rows)
    min_close = min(float(r["close"]) for r in rows)
    target = row["target_1"]
    stop = row["stop_reference"]
    status = "complete" if len(rows) >= horizon + 1 else "pending"
    stopped_out = False
    if stop is not None and min_close <= float(stop):
        stopped_out = True
        status = "stopped_out"

    bench = benchmark_symbol_for(symbol)
    bench_rows = price_rows(conn, bench, run_date, len(rows))
    bench_return = None
    if len(bench_rows) >= 2:
        bench_return = pct(float(bench_rows[-1]["close"]), float(bench_rows[0]["close"]))
    forward_return = pct(final, entry)
    excess = round(forward_return - bench_return, 2) if forward_return is not None and bench_return is not None else None
    hit = None
    if row["action"] in ("candidate_buy_zone", "buy", "strong_buy"):
        hit = 1 if (excess is not None and excess > 0) or (bench_return is None and (forward_return or 0) > 0) else 0
    elif row["action"] in ("avoid", "sell"):
        hit = 1 if (forward_return or 0) <= 0 else 0
    elif row["action"] in ("watch", "hold"):
        hit = 1 if abs(forward_return or 0) <= 3 else 0

    outcome = {
        "status": status,
        "horizon_days": horizon,
        "symbol": symbol,
        "market": row["market"],
        "action": row["action"],
        "entry_date": rows[0]["date"],
        "entry_close": entry,
        "final_date": final_row["date"],
        "final_close": final,
        "forward_return_pct": forward_return,
        "benchmark_symbol": bench,
        "benchmark_return_pct": bench_return,
        "excess_return_pct": excess,
        "max_favorable_excursion_pct": pct(max_close, entry),
        "max_adverse_excursion_pct": pct(min_close, entry),
        "hit": hit,
        "stopped_out": 1 if stopped_out else 0,
        "bars": len(rows),
        "target_1": target,
        "stop_reference": stop,
        **decision_context,
    }
    return attach_net_returns(outcome, symbol)


def ensure_outcome_table(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS recommendation_outcomes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            recommendation_history_id INTEGER NOT NULL,
            run_at TEXT NOT NULL,
            symbol TEXT NOT NULL,
            market TEXT,
            action TEXT NOT NULL,
            horizon_days INTEGER NOT NULL,
            entry_date TEXT,
            entry_close REAL,
            final_date TEXT,
            final_close REAL,
            forward_return_pct REAL,
            benchmark_symbol TEXT,
            benchmark_return_pct REAL,
            excess_return_pct REAL,
            max_favorable_excursion_pct REAL,
            max_adverse_excursion_pct REAL,
            hit INTEGER,
            stopped_out INTEGER,
            status TEXT NOT NULL,
            payload_json TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            UNIQUE(recommendation_history_id, horizon_days)
        )
        """
    )
    conn.execute("CREATE INDEX IF NOT EXISTS idx_recommendation_outcomes_symbol ON recommendation_outcomes(symbol, horizon_days, run_at)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_recommendation_outcomes_run ON recommendation_outcomes(run_at, horizon_days)")


def upsert_outcome(conn: sqlite3.Connection, rec: sqlite3.Row, horizon: int, outcome: dict) -> None:
    conn.execute(
        """
        INSERT INTO recommendation_outcomes (
            recommendation_history_id, run_at, symbol, market, action, horizon_days,
            entry_date, entry_close, final_date, final_close, forward_return_pct,
            benchmark_symbol, benchmark_return_pct, excess_return_pct,
            max_favorable_excursion_pct, max_adverse_excursion_pct, hit, stopped_out,
            status, payload_json, updated_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(recommendation_history_id, horizon_days) DO UPDATE SET
            entry_date=excluded.entry_date,
            entry_close=excluded.entry_close,
            final_date=excluded.final_date,
            final_close=excluded.final_close,
            forward_return_pct=excluded.forward_return_pct,
            benchmark_symbol=excluded.benchmark_symbol,
            benchmark_return_pct=excluded.benchmark_return_pct,
            excess_return_pct=excluded.excess_return_pct,
            max_favorable_excursion_pct=excluded.max_favorable_excursion_pct,
            max_adverse_excursion_pct=excluded.max_adverse_excursion_pct,
            hit=excluded.hit,
            stopped_out=excluded.stopped_out,
            status=excluded.status,
            payload_json=excluded.payload_json,
            updated_at=excluded.updated_at
        """,
        (
            rec["id"],
            rec["run_at"],
            rec["symbol"],
            rec["market"],
            rec["action"],
            horizon,
            outcome.get("entry_date"),
            outcome.get("entry_close"),
            outcome.get("final_date"),
            outcome.get("final_close"),
            outcome.get("forward_return_pct"),
            outcome.get("benchmark_symbol"),
            outcome.get("benchmark_return_pct"),
            outcome.get("excess_return_pct"),
            outcome.get("max_favorable_excursion_pct"),
            outcome.get("max_adverse_excursion_pct"),
            outcome.get("hit"),
            outcome.get("stopped_out"),
            outcome.get("status"),
            json.dumps(outcome, ensure_ascii=False, sort_keys=True),
            utc_now(),
        ),
    )






def kst_now() -> datetime:
    return datetime.now(ZoneInfo("Asia/Seoul"))


def kst_to_utc_iso(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat()


def evaluation_window_for_date(evaluation_date: str) -> tuple[str, str]:
    from datetime import timedelta
    kst = ZoneInfo("Asia/Seoul")
    end_date = datetime.fromisoformat(evaluation_date).date()
    start = datetime.combine(end_date - timedelta(days=1), time(8, 0), tzinfo=kst)
    end = datetime.combine(end_date, time(7, 59, 59), tzinfo=kst)
    return kst_to_utc_iso(start), kst_to_utc_iso(end)


def ensure_evaluation_snapshot_tables(conn: sqlite3.Connection) -> None:
    conn.execute("""
        CREATE TABLE IF NOT EXISTS recommendation_evaluation_snapshots (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            evaluation_date TEXT NOT NULL,
            sample_window_start TEXT NOT NULL,
            sample_window_end TEXT NOT NULL,
            source_run_at TEXT NOT NULL,
            recommendation_history_id INTEGER NOT NULL,
            market TEXT NOT NULL,
            symbol TEXT NOT NULL,
            action TEXT NOT NULL,
            score REAL,
            strategy_id TEXT,
            target_1 REAL,
            stop_reference REAL,
            entry_date TEXT,
            entry_close REAL,
            status TEXT NOT NULL,
            payload_json TEXT NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            UNIQUE(evaluation_date, market, symbol)
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS recommendation_evaluation_outcomes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            evaluation_snapshot_id INTEGER NOT NULL,
            evaluation_date TEXT NOT NULL,
            source_run_at TEXT NOT NULL,
            market TEXT NOT NULL,
            symbol TEXT NOT NULL,
            action TEXT NOT NULL,
            horizon_days INTEGER NOT NULL,
            entry_date TEXT,
            entry_close REAL,
            final_date TEXT,
            final_close REAL,
            target_1 REAL,
            stop_reference REAL,
            target_hit INTEGER,
            stop_hit INTEGER,
            event TEXT,
            event_date TEXT,
            event_price REAL,
            days_to_event INTEGER,
            forward_return_pct REAL,
            benchmark_symbol TEXT,
            benchmark_return_pct REAL,
            excess_return_pct REAL,
            max_favorable_excursion_pct REAL,
            max_adverse_excursion_pct REAL,
            status TEXT NOT NULL,
            payload_json TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            UNIQUE(evaluation_snapshot_id, horizon_days)
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_eval_snapshots_date ON recommendation_evaluation_snapshots(evaluation_date DESC, market)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_eval_snapshots_symbol ON recommendation_evaluation_snapshots(symbol, evaluation_date DESC)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_eval_outcomes_date ON recommendation_evaluation_outcomes(evaluation_date DESC, horizon_days, status)")


def load_payload(row: sqlite3.Row) -> dict:
    try:
        return decode_recommendation_payload(row["payload_json"])
    except json.JSONDecodeError:
        return {}


def first_price_on_or_after(conn: sqlite3.Connection, symbol: str, date_value: str) -> sqlite3.Row | None:
    return conn.execute("""
        SELECT date, open, high, low, close
        FROM price_bars
        WHERE symbol=? AND timeframe='1d' AND date>=?
        ORDER BY date ASC
        LIMIT 1
    """, (symbol, date_value)).fetchone()


def upsert_evaluation_snapshot(conn: sqlite3.Connection, evaluation_date: str, window_start: str, window_end: str, rec: sqlite3.Row) -> None:
    payload = load_payload(rec)
    market = rec["market"] or market_of(rec["symbol"])
    price = first_price_on_or_after(conn, rec["symbol"], evaluation_date)
    entry_date = price["date"] if price else None
    entry_close = float(price["close"]) if price else None
    status = "open" if entry_close is not None else "pending_entry"
    snapshot_payload = {
        "snapshot_policy": "daily_0759_kst_cutoff_20_trading_day_tracking",
        "sample_window_kst": "previous day 08:00 through evaluation day 07:59:59",
        "recommendation": payload,
    }
    conn.execute("""
        INSERT INTO recommendation_evaluation_snapshots (
            evaluation_date, sample_window_start, sample_window_end, source_run_at,
            recommendation_history_id, market, symbol, action, score, strategy_id,
            target_1, stop_reference, entry_date, entry_close, status, payload_json,
            created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(evaluation_date, market, symbol) DO UPDATE SET
            sample_window_start=excluded.sample_window_start,
            sample_window_end=excluded.sample_window_end,
            source_run_at=excluded.source_run_at,
            recommendation_history_id=excluded.recommendation_history_id,
            action=excluded.action,
            score=excluded.score,
            strategy_id=excluded.strategy_id,
            target_1=excluded.target_1,
            stop_reference=excluded.stop_reference,
            entry_date=COALESCE(recommendation_evaluation_snapshots.entry_date, excluded.entry_date),
            entry_close=COALESCE(recommendation_evaluation_snapshots.entry_close, excluded.entry_close),
            status=CASE WHEN recommendation_evaluation_snapshots.entry_close IS NOT NULL THEN recommendation_evaluation_snapshots.status ELSE excluded.status END,
            payload_json=excluded.payload_json,
            updated_at=excluded.updated_at
    """, (
        evaluation_date, window_start, window_end, rec["run_at"], rec["id"], market, rec["symbol"], rec["action"],
        rec["score"], rec["strategy_id"], rec["target_1"], rec["stop_reference"], entry_date, entry_close, status,
        json.dumps(snapshot_payload, ensure_ascii=False, sort_keys=True), utc_now(), utc_now(),
    ))


def update_evaluation_snapshots(conn: sqlite3.Connection, lookback_days: int = 90) -> dict:
    from datetime import timedelta
    ensure_evaluation_snapshot_tables(conn)
    today = kst_now().date()
    scanned = upserted = missing = 0
    for offset in range(lookback_days - 1, -1, -1):
        evaluation_date = (today - timedelta(days=offset)).isoformat()
        window_start, window_end = evaluation_window_for_date(evaluation_date)
        run = conn.execute("SELECT MAX(run_at) AS run_at FROM recommendation_history WHERE run_at >= ? AND run_at <= ?", (window_start, window_end)).fetchone()
        source_run_at = run["run_at"] if run and run["run_at"] else None
        if not source_run_at:
            missing += 1
            continue
        rows = conn.execute("""
            SELECT id, run_at, symbol, market, action, score, strategy_id, target_1, stop_reference, confidence_grade, payload_json
            FROM recommendation_history
            WHERE run_at=?
            ORDER BY market ASC, score DESC, id ASC
        """, (source_run_at,)).fetchall()
        scanned += len(rows)
        for rec in rows:
            upsert_evaluation_snapshot(conn, evaluation_date, window_start, window_end, rec)
            upserted += 1
    return {"snapshot_rows_scanned": scanned, "snapshot_rows_upserted": upserted, "snapshot_missing_days": missing}


def checkpoint_reprice_profile(rows: list[sqlite3.Row], entry: float, target: float | None, bench_return: float | None, checkpoints=(10, 20)) -> dict:
    if not rows or target is None or target <= entry:
        return {'decision':'insufficient_target_context','policy':'checkpoint_reprice_observation_only'}
    target_return = pct(float(target), float(entry)) or 0.0
    observations=[]
    reduce_or_exit=False
    for day in checkpoints:
        if len(rows) <= day:
            continue
        row=rows[day]
        close=float(row['close'])
        ret=pct(close, float(entry)) or 0.0
        progress=max(0.0, ret / max(target_return, 0.01))
        bench_adj=bench_return if bench_return is not None and day >= len(rows)-1 else None
        weak = progress < 0.35 and ret <= 1.0
        if weak:
            reduce_or_exit=True
        observations.append({'day':day,'date':row['date'],'close':close,'return_pct':round(ret,2),'progress_to_target_ratio':round(progress,3),'decision':'reduce_or_exit' if weak else ('tighten_or_reprice_target' if progress < 0.55 else 'hold')})
    decision='reduce_or_exit' if reduce_or_exit else ('tighten_or_reprice_target' if any(x.get('decision') == 'tighten_or_reprice_target' for x in observations) else 'hold')
    return {'decision':decision,'policy':'checkpoint_reprice_observation_only_no_order','target_return_pct':round(target_return,2),'checkpoints':observations}

def compute_evaluation_outcome(conn: sqlite3.Connection, snap: sqlite3.Row, horizon: int) -> dict:
    symbol = snap["symbol"]
    entry_date = snap["entry_date"]
    entry = snap["entry_close"]
    if entry is None or not entry_date:
        price = first_price_on_or_after(conn, symbol, snap["evaluation_date"])
        if price:
            entry_date = price["date"]
            entry = float(price["close"])
            conn.execute("UPDATE recommendation_evaluation_snapshots SET entry_date=?, entry_close=?, status='open', updated_at=? WHERE id=?", (entry_date, entry, utc_now(), snap["id"]))
        else:
            return {"status": "pending_entry", "event": "pending_entry", "bars": 0}
    rows = price_rows(conn, symbol, entry_date, horizon + 1)
    if len(rows) < 2:
        return {"status": "pending", "event": "tracking", "bars": len(rows), "entry_date": entry_date, "entry_close": float(entry)}
    target = snap["target_1"]
    stop = snap["stop_reference"]
    event = "timeout" if len(rows) >= horizon + 1 else "tracking"
    event_date = event_price = days_to_event = None
    target_hit = stop_hit = 0
    for idx, row in enumerate(rows[1:], start=1):
        high = float(row["high"] if row["high"] is not None else row["close"])
        low = float(row["low"] if row["low"] is not None else row["close"])
        valid_target = target is not None and float(target) > float(entry)
        valid_stop = stop is not None and float(stop) < float(entry)
        if valid_target and high >= float(target):
            event, target_hit, event_date, event_price, days_to_event = "target_hit", 1, row["date"], float(target), idx
            break
        if valid_stop and low <= float(stop):
            event, stop_hit, event_date, event_price, days_to_event = "stop_hit", 1, row["date"], float(stop), idx
            break
    final_row = rows[-1]
    final = float(final_row["close"])
    if event in ("timeout", "tracking"):
        event_date, event_price, days_to_event = final_row["date"], final, len(rows) - 1
    status = "complete" if event in ("target_hit", "stop_hit", "timeout") else "pending"
    max_high = max(float(r["high"] if r["high"] is not None else r["close"]) for r in rows)
    min_low = min(float(r["low"] if r["low"] is not None else r["close"]) for r in rows)
    bench = benchmark_symbol_for(symbol)
    bench_return = None
    bench_rows = price_rows(conn, bench, entry_date, len(rows))
    benchmark_exit_date = event_date if event in ("target_hit", "stop_hit") else final_row["date"]
    if benchmark_exit_date:
        bench_rows = price_rows(conn, bench, entry_date, len(rows))
        bench_exit = None
        for bench_row in bench_rows:
            if bench_row["date"] <= benchmark_exit_date:
                bench_exit = bench_row
            else:
                break
        if bench_exit is not None and len(bench_rows) >= 1:
            bench_return = pct(float(bench_exit["close"]), float(bench_rows[0]["close"]))
    realized_price = event_price if event_price is not None else final
    forward_return = pct(float(realized_price), float(entry))
    excess = round(forward_return - bench_return, 2) if forward_return is not None and bench_return is not None else None
    reprice_profile = checkpoint_reprice_profile(rows, float(entry), float(target) if target is not None else None, bench_return)
    outcome = {
        "status": status, "event": event, "horizon_days": horizon,
        "entry_date": entry_date, "entry_close": float(entry), "final_date": final_row["date"], "final_close": final,
        "target_1": target, "stop_reference": stop, "target_hit": target_hit, "stop_hit": stop_hit,
        "event_date": event_date, "event_price": event_price, "days_to_event": days_to_event,
        "forward_return_pct": forward_return, "benchmark_symbol": bench, "benchmark_return_pct": bench_return,
        "excess_return_pct": excess, "max_favorable_excursion_pct": pct(max_high, float(entry)),
        "max_adverse_excursion_pct": pct(min_low, float(entry)), "bars": len(rows),
        "checkpoint_reprice_profile": reprice_profile,
    }
    return attach_net_returns(outcome, symbol)


def upsert_evaluation_outcome(conn: sqlite3.Connection, snap: sqlite3.Row, horizon: int, outcome: dict) -> None:
    payload = {"snapshot_id": snap["id"], "recommendation_history_id": snap["recommendation_history_id"], "source_run_at": snap["source_run_at"], "outcome": outcome}
    conn.execute("""
        INSERT INTO recommendation_evaluation_outcomes (
            evaluation_snapshot_id, evaluation_date, source_run_at, market, symbol, action, horizon_days,
            entry_date, entry_close, final_date, final_close, target_1, stop_reference,
            target_hit, stop_hit, event, event_date, event_price, days_to_event,
            forward_return_pct, benchmark_symbol, benchmark_return_pct, excess_return_pct,
            max_favorable_excursion_pct, max_adverse_excursion_pct, status, payload_json, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(evaluation_snapshot_id, horizon_days) DO UPDATE SET
            entry_date=excluded.entry_date, entry_close=excluded.entry_close, final_date=excluded.final_date,
            final_close=excluded.final_close, target_1=excluded.target_1, stop_reference=excluded.stop_reference,
            target_hit=excluded.target_hit, stop_hit=excluded.stop_hit, event=excluded.event,
            event_date=excluded.event_date, event_price=excluded.event_price, days_to_event=excluded.days_to_event,
            forward_return_pct=excluded.forward_return_pct, benchmark_symbol=excluded.benchmark_symbol,
            benchmark_return_pct=excluded.benchmark_return_pct, excess_return_pct=excluded.excess_return_pct,
            max_favorable_excursion_pct=excluded.max_favorable_excursion_pct,
            max_adverse_excursion_pct=excluded.max_adverse_excursion_pct, status=excluded.status,
            payload_json=excluded.payload_json, updated_at=excluded.updated_at
    """, (
        snap["id"], snap["evaluation_date"], snap["source_run_at"], snap["market"], snap["symbol"], snap["action"], horizon,
        outcome.get("entry_date"), outcome.get("entry_close"), outcome.get("final_date"), outcome.get("final_close"),
        outcome.get("target_1"), outcome.get("stop_reference"), outcome.get("target_hit"), outcome.get("stop_hit"),
        outcome.get("event"), outcome.get("event_date"), outcome.get("event_price"), outcome.get("days_to_event"),
        outcome.get("forward_return_pct"), outcome.get("benchmark_symbol"), outcome.get("benchmark_return_pct"), outcome.get("excess_return_pct"),
        outcome.get("max_favorable_excursion_pct"), outcome.get("max_adverse_excursion_pct"), outcome.get("status"),
        json.dumps(payload, ensure_ascii=False, sort_keys=True, default=str), utc_now(),
    ))


def update_evaluation_outcomes(conn: sqlite3.Connection, horizon: int = 20, limit: int = 2000) -> dict:
    ensure_evaluation_snapshot_tables(conn)
    rows = conn.execute("SELECT * FROM recommendation_evaluation_snapshots ORDER BY evaluation_date DESC, id DESC LIMIT ?", (limit,)).fetchall()
    counts = {}
    for snap in rows:
        outcome = compute_evaluation_outcome(conn, snap, horizon)
        upsert_evaluation_outcome(conn, snap, horizon, outcome)
        counts[outcome.get("status")] = counts.get(outcome.get("status"), 0) + 1
    return {"evaluation_outcome_rows_scanned": len(rows), "evaluation_outcome_status_counts": counts}


def evaluation_outcome_summary(conn: sqlite3.Connection, limit: int = 500) -> dict:
    rows = conn.execute("SELECT * FROM recommendation_evaluation_outcomes WHERE horizon_days=20 ORDER BY evaluation_date DESC, market ASC, id DESC LIMIT ?", (limit,)).fetchall()
    event_counts, complete, pending = {}, [], []
    for row in rows:
        event_counts[row["event"]] = event_counts.get(row["event"], 0) + 1
        (complete if row["status"] == "complete" else pending).append(row)
    def avg(key: str, src: list[sqlite3.Row]) -> float | None:
        vals = [float(r[key]) for r in src if r[key] is not None]
        return round(sum(vals) / len(vals), 2) if vals else None
    return {
        "policy": "daily_0759_kst_cutoff_20_trading_day_target_stop_timeout",
        "item_count": len(rows), "complete_count": len(complete), "pending_count": len(pending),
        "event_counts": event_counts,
        "target_hit_rate_pct": round(100 * event_counts.get("target_hit", 0) / len(complete), 2) if complete else None,
        "avg_return_pct": avg("forward_return_pct", complete), "avg_excess_pct": avg("excess_return_pct", complete),
        "checkpoint_reprice_policy": "payload_json includes checkpoint_reprice_profile for 10/20-day reduce/reprice observation; no order action",
    }


def export_evaluation_outcomes_static(conn: sqlite3.Connection, limit: int = 500) -> dict:
    rows = conn.execute("SELECT * FROM recommendation_evaluation_outcomes WHERE horizon_days=20 ORDER BY evaluation_date DESC, market ASC, id DESC LIMIT ?", (limit,)).fetchall()
    items = []
    for row in rows:
        item = dict(row)
        item.pop("payload_json", None)
        item["name"] = display_name(item.get("symbol") or "")
        items.append(item)
    summary = evaluation_outcome_summary(conn, limit)
    packet = {"run_at": utc_now(), "mode": "recommendation_evaluation_outcomes", "items": items, "summary": summary}
    (ROOT / "static" / "recommendation_evaluation_outcomes.json").write_text(json.dumps(packet, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    return summary


def after_market_ready() -> bool:
    return kst_now().time() >= time(20, 0)


AGENT_EFFICIENCY_POLICY = {
    "oversold_recovery": {"artifact": "/tmp/oversold_recovery_latest.json", "decision": "default_off", "reason": "empty candidate output"},
    "shadow_recommendations": {"artifact": "/tmp/shadow_recommendations_latest.json", "decision": "default_off", "reason": "empty shadow candidate output"},
    "alpha_fast_lane": {"artifact": "/tmp/alpha_fast_lane_latest.json", "decision": "default_off", "reason": "exploration-only and overfit-flagged output"},
    "positive_cohort_scout": {"artifact": "/tmp/positive_cohort_scout_latest.json", "decision": "default_off", "reason": "no positive/improved cohorts"},
    "kr_entry_signal_scout": {"artifact": "/tmp/kr_entry_signal_scout_latest.json", "decision": "default_off", "reason": "reject_for_now with zero promising/watch candidates"},
    "audit_tail_quarantine_scout": {"artifact": "/tmp/audit_tail_quarantine_scout_latest.json", "decision": "low_frequency", "reason": "diagnostic scout; not needed every batch"},
    "committee_performance_ledger": {"artifact": "/tmp/committee_performance_ledger_latest.json", "decision": "low_frequency", "reason": "pending rows dominate until 20-trading-day outcomes mature"},
    "investor_flow_outcome_evaluator": {"artifact": "/tmp/investor_flow_outcome_evaluator_latest.json", "decision": "low_frequency", "reason": "daily outcome evaluation, not per-batch signal"},
    "market_route_audit": {"artifact": "/tmp/market_route_audit_latest.json", "decision": "low_frequency", "reason": "route diagnostics, not per-batch signal"},
    "us_route_eligibility": {"artifact": "/tmp/us_route_eligibility_latest.json", "decision": "default_off", "reason": "US route is status-only while KR scope is active"},
    "recommendation_outcome_tracker": {"artifact": "/tmp/recommendation_outcomes_latest.json", "decision": "keep", "reason": "core recommendation performance tracking"},
    "recommendation_calibration": {"artifact": "/tmp/recommendation_calibration_latest.json", "decision": "keep", "reason": "lightweight judgment calibration"},
    "strategy_success_optimizer": {"artifact": "/tmp/strategy_success_optimizer_latest.json", "decision": "keep", "reason": "conservative strategy gate"},
    "supply_weight_evaluator": {"artifact": "/tmp/supply_weight_evaluator_latest.json", "decision": "keep", "reason": "tracks supply/flow weighting impact"},
    "target_return_adjustment_evaluator": {"artifact": "/tmp/target_return_adjustment_evaluator_latest.json", "decision": "keep", "reason": "tracks target-return adjustment arms"},
}


def read_artifact(path: str) -> dict:
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception as exc:
        return {"_read_error": str(exc), "_path": path}


def metric_from(payload: dict, *keys: str) -> int | float | None:
    sources = [payload, payload.get("summary") or {}, payload.get("metrics") or {}, (payload.get("contract") or {}).get("metrics") or {}]
    for source in sources:
        if not isinstance(source, dict):
            continue
        for key in keys:
            value = source.get(key)
            if isinstance(value, (int, float)):
                return value
    return None


def agent_efficiency_item(agent: str, spec: dict) -> dict:
    artifact = spec.get("artifact") or f"/tmp/{agent}_latest.json"
    payload = read_artifact(artifact)
    summary = payload.get("summary") if isinstance(payload.get("summary"), dict) else {}
    contract = payload.get("contract") or {}
    warnings = payload.get("warnings") or contract.get("warnings") or []
    candidate_count = metric_from(payload, "candidate_count", "positive_candidate_count", "promising_count", "fast_lane_candidate_count")
    complete_count = metric_from(payload, "complete_count", "evaluated_rows", "updated_rows")
    proposal_count = metric_from(payload, "proposal_count", "patch_proposal_count")
    stale_or_missing = bool(payload.get("_read_error"))
    empty_signal = candidate_count == 0 or summary.get("best_verdict") in ("not_enough", "reject_for_now")
    degraded = (payload.get("status") == "degraded") or (contract.get("status") == "degraded")
    score = 100
    if stale_or_missing:
        score -= 40
    if empty_signal:
        score -= 25
    if degraded:
        score -= 15
    if warnings:
        score -= min(20, len(warnings) * 5)
    if complete_count == 0 and spec.get("decision") == "low_frequency":
        score -= 10
    score = max(0, min(100, score))
    return {
        "agent": agent,
        "artifact": artifact,
        "run_at": payload.get("run_at") or contract.get("run_at"),
        "status": payload.get("status") or contract.get("status") or ("missing" if stale_or_missing else "ok"),
        "decision": spec.get("decision") or "observe",
        "reason": spec.get("reason"),
        "efficiency_score": score,
        "candidate_count": candidate_count,
        "complete_count": complete_count,
        "proposal_count": proposal_count,
        "warning_count": len(warnings) if isinstance(warnings, list) else 1,
        "summary": summary,
    }


def _profit_role(agent: str) -> str:
    name = agent.lower()
    if any(x in name for x in ("outcome", "performance", "calibration", "audit", "evaluator")):
        return "outcome_measurement"
    if any(x in name for x in ("recommendation_agent", "investment_committee", "recommendation_critic")):
        return "recommendation_decision"
    if any(x in name for x in ("risk", "integrity", "gate", "quarantine", "tail")):
        return "risk_control"
    if any(x in name for x in ("validation", "retest", "experiment", "hypothesis", "optimizer", "scout")):
        return "validation_research"
    if any(x in name for x in ("director", "orchestrator", "org_", "suborg", "guardian")):
        return "governance"
    if any(x in name for x in ("monitor", "summary", "funnel", "ledger", "report")):
        return "observability"
    if any(x in name for x in ("universe", "context", "disclosure", "flow", "price", "data", "financial")):
        return "evidence_input"
    return "operations"


def _profit_state(role: str, evaluation_summary: dict) -> tuple[str, str]:
    complete = int(evaluation_summary.get("complete_count") or 0)
    excess = evaluation_summary.get("avg_excess_pct")
    if role == "outcome_measurement":
        return "measurement_only", "Measures outcomes; measurement is not alpha contribution."
    if role in {"risk_control", "governance", "observability", "operations"}:
        return "protective_unmeasured", "Operational/protective value is not yet isolated as return attribution."
    if role in {"recommendation_decision", "evidence_input"} and complete >= 30 and isinstance(excess, (int, float)):
        state = "negative_observed" if excess < 0 else "positive_observed"
        return state, "Value-chain association only; causal contribution by this agent is not identified."
    return "unproven", "Requires out-of-sample or controlled ablation evidence before profit credit."


def _pipeline_role_summaries() -> dict[str, str]:
    try:
        tree = ast.parse((ROOT / "tools" / "agents" / "research_pipeline_agent.py").read_text(encoding="utf-8"))
        for node in tree.body:
            if isinstance(node, ast.Assign) and any(getattr(target, "id", "") == "AGENT_ROLE_SUMMARY" for target in node.targets):
                raw = ast.literal_eval(node.value)
                return {str(name): str(value[1]) for name, value in raw.items() if isinstance(value, (list, tuple)) and len(value) > 1}
    except Exception:
        pass
    return {}


def _declared_pipeline_agents() -> list[str]:
    try:
        text = (ROOT / "tools" / "agents" / "research_pipeline_agent.py").read_text(encoding="utf-8")
        return list(dict.fromkeys(re.findall(r"add\('([^']+)'", text)))
    except Exception:
        return []


def build_organization_efficiency_review(evaluation_summary: dict | None = None) -> dict:
    evaluation_summary = evaluation_summary or {}
    pipeline = read_artifact("/tmp/research_pipeline_latest.json")
    steps = [x for x in (pipeline.get("steps") or []) if isinstance(x, dict)]
    step_names = {str(x.get("agent")) for x in steps}
    role_summaries = _pipeline_role_summaries()
    for skipped in (pipeline.get("skipped_agents") or []):
        if not isinstance(skipped, dict) or str(skipped.get("agent")) in step_names:
            continue
        agent = str(skipped.get("agent") or "unknown")
        steps.append({
            "agent": agent,
            "role_summary": role_summaries.get(agent) or skipped.get("reason") or "scheduled role skipped by execution policy",
            "status": "skipped",
            "required": False,
            "produces": [],
            "consumes": [],
            "execution_policy": skipped.get("execution_policy"),
            "skip_reason": skipped.get("reason"),
        })
        step_names.add(agent)
    for agent in _declared_pipeline_agents():
        if agent in step_names:
            continue
        steps.append({
            "agent": agent,
            "role_summary": role_summaries.get(agent) or "declared pipeline role",
            "status": "not_in_latest_run",
            "required": False,
            "produces": [],
            "consumes": [],
            "skip_reason": "Declared in the pipeline source but not selected in the latest run path.",
        })
    try:
        config = json.loads((ROOT / "configs" / "research_pipeline.yaml").read_text(encoding="utf-8"))
    except Exception:
        config = {}
    config_agents = config.get("agents") or {}
    produced_by: dict[str, str] = {}
    for step in steps:
        for artifact in step.get("produces") or []:
            produced_by[str(artifact)] = str(step.get("agent") or "")
    consumer_counts: dict[str, int] = {}
    for step in steps:
        for artifact in step.get("consumes") or []:
            producer = produced_by.get(str(artifact))
            if producer:
                consumer_counts[producer] = consumer_counts.get(producer, 0) + 1

    items = []
    for step in steps:
        agent = str(step.get("agent") or "unknown")
        override = AGENT_EFFICIENCY_POLICY.get(agent) or {}
        cfg = config_agents.get(agent) or {}
        execution = step.get("execution_policy") or cfg.get("execution") or "scheduled"
        decision = override.get("decision") or ("default_off" if execution == "default_off" else "low_frequency" if execution == "daily_after_20_kst" else "keep")
        status = str(step.get("status") or "unknown")
        role = _profit_role(agent)
        profit_state, attribution_note = _profit_state(role, evaluation_summary)
        has_purpose = bool(step.get("role_summary"))
        has_output = bool(step.get("produces")) or status in {"skipped", "not_in_latest_run"}
        status_ok = status in {"ok", "skipped", "disabled", "not_due", "not_in_latest_run"}
        score = max(0, min(100, 40 + 25 * has_purpose + 20 * has_output + 15 * status_ok))
        items.append({
            "agent": agent,
            "purpose": step.get("role_summary") or "role summary missing",
            "status": status,
            "required": bool(step.get("required")),
            "execution_policy": execution,
            "decision": decision,
            "decision_reason": override.get("reason") or step.get("skip_reason") or cfg.get("execution_reason") or "scheduled role retained",
            "purpose_fidelity_score": score,
            "profit_role": role,
            "profit_contribution_state": profit_state,
            "causal_attribution": "not_identified",
            "attribution_note": attribution_note,
            "declared_output_count": len(step.get("produces") or []),
            "declared_consumer_count": consumer_counts.get(agent, 0),
            "lineage_note": "Declared consumer count is lineage coverage, not a usefulness verdict.",
            "run_at": step.get("ended_at") or step.get("started_at"),
        })
    # A missing pipeline snapshot should not erase the explicit policy inventory.
    if not items:
        items = [agent_efficiency_item(agent, spec) for agent, spec in AGENT_EFFICIENCY_POLICY.items()]
        for item in items:
            role = _profit_role(item["agent"])
            state, note = _profit_state(role, evaluation_summary)
            item.update({"purpose": item.get("reason"), "purpose_fidelity_score": item.pop("efficiency_score"), "profit_role": role, "profit_contribution_state": state, "causal_attribution": "not_identified", "attribution_note": note})
    decision_counts: dict[str, int] = {}
    status_counts: dict[str, int] = {}
    profit_counts: dict[str, int] = {}
    for item in items:
        decision_counts[item["decision"]] = decision_counts.get(item["decision"], 0) + 1
        status_counts[item.get("status") or "unknown"] = status_counts.get(item.get("status") or "unknown", 0) + 1
        state = item.get("profit_contribution_state") or "unknown"
        profit_counts[state] = profit_counts.get(state, 0) + 1
    return {
        "policy": "Execution success and purpose fidelity are operational signals, not profit evidence. Profit credit requires out-of-sample or controlled ablation evidence.",
        "item_count": len(items),
        "decision_counts": decision_counts,
        "status_counts": status_counts,
        "profit_contribution_counts": profit_counts,
        "value_chain_performance": {
            "complete_count": evaluation_summary.get("complete_count"),
            "avg_return_pct": evaluation_summary.get("avg_return_pct"),
            "avg_excess_pct": evaluation_summary.get("avg_excess_pct"),
            "target_hit_rate_pct": evaluation_summary.get("target_hit_rate_pct"),
            "causal_attribution": "not_identified",
        },
        "items": items,
        "recommended_actions": [
            "Keep D-3Y replay under fund admission/performance evaluation.",
            "Use daily review for agent efficiency: keep, observe, low_frequency, default_off, retire_candidate.",
            "Do not strengthen a new feature's recommendation authority until its review decision moves beyond observe.",
        ],
    }


def _snapshot_recommendation(conn: sqlite3.Connection, outcome: sqlite3.Row) -> dict:
    try:
        snap = conn.execute("SELECT payload_json FROM recommendation_evaluation_snapshots WHERE id=?", (outcome["evaluation_snapshot_id"],)).fetchone()
        payload = json.loads((snap["payload_json"] if snap else "") or "{}")
        rec = payload.get("recommendation") or payload
        return rec if isinstance(rec, dict) else {}
    except Exception:
        return {}


def _critic_bucket(rec: dict) -> str:
    labels = []
    contract = rec.get("audit_reliability_contract") or {}
    labels.extend([x.get("code") for x in contract.get("labels") or [] if isinstance(x, dict)])
    labels.extend(contract.get("role_labels") or [])
    validation = rec.get("validation_basis") or {}
    labels.extend(validation.get("audit_quality_flags") or [])
    text = " ".join(str(x) for x in labels if x).lower()
    if "tail" in text or "crash" in text or "left" in text:
        return "left_tail_or_crash_sensitive"
    if "weak" in text or "negative" in text:
        return "weak_excess_reliability"
    if "thin" in text or "sample" in text:
        return "thin_sample"
    return "unflagged"


def _top_clusters(rows: list[sqlite3.Row], conn: sqlite3.Connection, *, positive: bool) -> list[dict]:
    grouped: dict[tuple[str, str, str, str], dict] = {}
    for row in rows:
        rec = _snapshot_recommendation(conn, row)
        alpha = rec.get("alpha_score_components") or {}
        style = str((rec.get("validation_basis") or {}).get("fund_style") or alpha.get("fund_style") or rec.get("fund_style") or "unknown")
        family = str((rec.get("validation_basis") or {}).get("strategy_family") or alpha.get("strategy_family") or rec.get("strategy_family") or row["action"] or "unknown")
        critic = _critic_bucket(rec)
        key = (str(row["market"] or "unknown"), style, family, critic)
        bucket = grouped.setdefault(key, {
            "market": key[0],
            "fund_style": key[1],
            "strategy_family": key[2],
            "critic_bucket": key[3],
            "n": 0,
            "target_hit": 0,
            "stop_hit": 0,
            "symbols": [],
            "avg_return_pct": 0.0,
            "avg_excess_pct": 0.0,
            "action": "preserve_for_next_calibration" if positive else "review_before_threshold_change",
        })
        bucket["n"] += 1
        bucket["target_hit"] += 1 if row["event"] == "target_hit" else 0
        bucket["stop_hit"] += 1 if row["event"] == "stop_hit" else 0
        if row["symbol"] not in bucket["symbols"]:
            bucket["symbols"].append(row["symbol"])
        bucket["avg_return_pct"] += float(row["forward_return_pct"] or 0)
        bucket["avg_excess_pct"] += float(row["excess_return_pct"] or 0)
    clusters = []
    for item in grouped.values():
        n = item["n"] or 1
        item["avg_return_pct"] = round(item["avg_return_pct"] / n, 2)
        item["avg_excess_pct"] = round(item["avg_excess_pct"] / n, 2)
        item["symbols"] = item["symbols"][:8]
        clusters.append(item)
    clusters.sort(key=lambda x: (x["n"], abs(float(x.get("avg_excess_pct") or 0))), reverse=True)
    return clusters[:8]


def build_aftermarket_calibration_policy(conn: sqlite3.Connection, weak: list[sqlite3.Row], strong: list[sqlite3.Row], evaluation_summary: dict) -> dict:
    weak_clusters = _top_clusters(weak, conn, positive=False)
    positive_cohorts = _top_clusters(strong, conn, positive=True)
    policy = {
        "run_at": utc_now(),
        "mode": "aftermarket_calibration_policy",
        "authority": "observation_only_no_threshold_auto_tune_no_order",
        "source": "recommendation_aftermarket_review",
        "evaluation_policy": evaluation_summary.get("policy"),
        "weak_cluster_count": len(weak_clusters),
        "positive_cohort_count": len(positive_cohorts),
        "weak_clusters": weak_clusters,
        "positive_cohorts": positive_cohorts,
        "applied_actions": [
            "group_stop_hit_and_negative_excess_by_market_fund_style_strategy_family_critic_bucket",
            "preserve_positive_fund_style_context_cohorts_for_next_recommendation_calibration",
            "keep_target_stop_thresholds_unchanged_until_cluster_review_has_enough_evidence",
        ],
    }
    for path in (ROOT / "static" / "aftermarket_calibration_policy_latest.json", ROOT / "state" / "latest" / "aftermarket_calibration_policy_latest.json", Path("/tmp/aftermarket_calibration_policy_latest.json")):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(policy, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    return policy


def build_aftermarket_review(conn: sqlite3.Connection, evaluation_summary: dict) -> dict:
    today = kst_now().date().isoformat()
    organization_efficiency = build_organization_efficiency_review(evaluation_summary)
    rows = conn.execute("SELECT * FROM recommendation_evaluation_outcomes WHERE horizon_days=20 AND evaluation_date<=? ORDER BY evaluation_date DESC, id DESC LIMIT 200", (today,)).fetchall()
    recent_complete = [r for r in rows if r["status"] == "complete"][:50]
    recent_pending = [r for r in rows if r["status"] != "complete"][:50]
    weak = [r for r in recent_complete if (r["event"] == "stop_hit") or (r["excess_return_pct"] is not None and float(r["excess_return_pct"]) < -3)]
    strong = [r for r in recent_complete if r["event"] == "target_hit" or (r["excess_return_pct"] is not None and float(r["excess_return_pct"]) > 3)]
    calibration_policy = build_aftermarket_calibration_policy(conn, weak, strong, evaluation_summary)
    proposals = []
    if len(weak) >= 3:
        proposals.append({"title": "Review stop-hit and negative-excess clusters", "reason": f"recent weak completed outcomes {len(weak)} · clusters {calibration_policy.get('weak_cluster_count', 0)}", "action": "Grouped by market/fund style/strategy family/critic bucket; keep target/stop thresholds unchanged until cluster review is sufficient."})
    if len(strong) >= 3:
        proposals.append({"title": "Preserve positive cohorts", "reason": f"recent strong completed outcomes {len(strong)} · cohorts {calibration_policy.get('positive_cohort_count', 0)}", "action": "Persist successful fund/style/context cohorts to aftermarket_calibration_policy for next recommendation calibration."})
    if evaluation_summary.get("pending_count", 0) > evaluation_summary.get("complete_count", 0) * 3:
        proposals.append({"title": "Keep calibration conservative", "reason": "20-trading-day evaluation backlog is still mostly pending", "action": "Do not tune thresholds from incomplete cohorts; use after-market summary as observation only."})
    if not proposals:
        proposals.append({"title": "No threshold change yet", "reason": "No strong completed cohort signal", "action": "Continue collecting 07:59 KST snapshots and 20-trading-day outcomes."})
    packet = {
        "run_at": utc_now(),
        "mode": "aftermarket_daily_review",
        "ready": after_market_ready(),
        "evaluation_date": today,
        "policy": "After 20:00 KST, review daily recommendation performance and organization efficiency separately; D-3Y replay remains fund evaluation evidence.",
        "recommendation_performance": {
            "summary": {**evaluation_summary, "recent_complete_checked": len(recent_complete), "recent_pending_checked": len(recent_pending), "weak_completed_count": len(weak), "strong_completed_count": len(strong)},
            "proposals": proposals,
            "calibration_policy": calibration_policy,
        },
        "aftermarket_calibration_policy": calibration_policy,
        "organization_efficiency": organization_efficiency,
        "summary": {
            "recommendation_performance": {**evaluation_summary, "weak_completed_count": len(weak), "strong_completed_count": len(strong)},
            "organization_efficiency": organization_efficiency.get("decision_counts"),
        },
        "proposals": proposals,
    }
    latest_paths = (ROOT / "static" / "recommendation_aftermarket_review_latest.json", Path("/tmp/recommendation_aftermarket_review_latest.json"))
    for path in latest_paths:
        path.write_text(json.dumps(packet, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    if packet.get("ready"):
        ready_paths = (
            ROOT / "static" / "recommendation_aftermarket_review_last_ready.json",
            ROOT / "state" / "latest" / "recommendation_aftermarket_review_last_ready.json",
            Path("/tmp/recommendation_aftermarket_review_last_ready.json"),
        )
        for path in ready_paths:
            path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(latest_paths[1], path)
    return packet

def market_close_ready(market: str, trade_date: str) -> bool:
    if market == "KR":
        now = datetime.now(ZoneInfo("Asia/Seoul"))
        if now.date().isoformat() > trade_date:
            return True
        return now.date().isoformat() == trade_date and now.time() >= time(15, 40)
    now = datetime.now(ZoneInfo("America/New_York"))
    if now.date().isoformat() > trade_date:
        return True
    return now.date().isoformat() == trade_date and now.time() >= time(16, 10)

def ensure_daily_outcome_table(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS recommendation_daily_outcomes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            trade_date TEXT NOT NULL,
            market TEXT NOT NULL,
            symbol TEXT NOT NULL,
            open_recommendation_history_id INTEGER NOT NULL,
            open_run_at TEXT NOT NULL,
            close_validated_at TEXT,
            action TEXT NOT NULL,
            score REAL,
            strategy_id TEXT,
            entry_date TEXT,
            entry_close REAL,
            final_date TEXT,
            final_close REAL,
            forward_return_pct REAL,
            benchmark_symbol TEXT,
            benchmark_return_pct REAL,
            excess_return_pct REAL,
            hit INTEGER,
            status TEXT NOT NULL,
            payload_json TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            UNIQUE(trade_date, market, symbol)
        )
        """
    )
    conn.execute("CREATE INDEX IF NOT EXISTS idx_daily_outcomes_date_market ON recommendation_daily_outcomes(trade_date DESC, market)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_daily_outcomes_symbol ON recommendation_daily_outcomes(symbol, trade_date DESC)")


def compute_daily_outcome(conn: sqlite3.Connection, rec: sqlite3.Row) -> dict:
    trade_date = rec["run_at"][:10]
    symbol = rec["symbol"]
    market = rec["market"] or market_of(symbol)
    payload = decode_recommendation_payload(rec["payload_json"])
    entry = payload.get("last_price")
    entry_date = payload.get("latest_price_date") or trade_date
    rows = price_rows(conn, symbol, trade_date, 3)
    if entry is None and rows:
        entry = float(rows[0]["close"])
        entry_date = rows[0]["date"]
    if entry is None:
        return {"trade_date": trade_date, "market": market, "symbol": symbol, "status": "pending", "entry_date": entry_date}
    final_row = rows[-1] if rows else None
    final = float(final_row["close"]) if final_row else None
    final_date = final_row["date"] if final_row else None
    # Daily canonical outcome is complete only after the relevant market close.
    ready = market_close_ready(market, trade_date)
    status = "complete" if ready and final is not None and final_date >= trade_date else "pending"
    bench = benchmark_symbol_for(symbol)
    bench_return = None
    if final_date:
        bench_rows = price_rows(conn, bench, trade_date, len(rows) or 2)
        if len(bench_rows) >= 1:
            bench_entry = float(bench_rows[0]["close"])
            bench_final = float(bench_rows[-1]["close"])
            bench_return = pct(bench_final, bench_entry)
    forward_return = pct(final, float(entry)) if final is not None else None
    excess = round(forward_return - bench_return, 2) if forward_return is not None and bench_return is not None else None
    hit = None
    if status == "complete":
        if rec["action"] in ("candidate_buy_zone", "buy", "strong_buy"):
            hit = 1 if (excess is not None and excess > 0) or (bench_return is None and (forward_return or 0) > 0) else 0
        elif rec["action"] in ("avoid", "sell"):
            hit = 1 if (forward_return or 0) <= 0 else 0
        else:
            hit = 1 if abs(forward_return or 0) <= 3 else 0
    outcome = {
        "trade_date": trade_date,
        "market": market,
        "symbol": symbol,
        "status": status,
        "entry_date": entry_date,
        "entry_close": float(entry),
        "final_date": final_date,
        "final_close": final,
        "forward_return_pct": forward_return,
        "benchmark_symbol": bench,
        "benchmark_return_pct": bench_return,
        "excess_return_pct": excess,
        "hit": hit,
        "snapshot_type": "open_recommendation_close_validation",
    }
    return attach_net_returns(outcome, symbol)


def upsert_daily_outcome(conn: sqlite3.Connection, rec: sqlite3.Row, outcome: dict) -> None:
    payload = {"open_recommendation": decode_recommendation_payload(rec["payload_json"]), "outcome": outcome}
    conn.execute(
        """
        INSERT INTO recommendation_daily_outcomes (
            trade_date, market, symbol, open_recommendation_history_id, open_run_at,
            close_validated_at, action, score, strategy_id, entry_date, entry_close,
            final_date, final_close, forward_return_pct, benchmark_symbol, benchmark_return_pct,
            excess_return_pct, hit, status, payload_json, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(trade_date, market, symbol) DO UPDATE SET
            close_validated_at=excluded.close_validated_at,
            final_date=excluded.final_date,
            final_close=excluded.final_close,
            forward_return_pct=excluded.forward_return_pct,
            benchmark_symbol=excluded.benchmark_symbol,
            benchmark_return_pct=excluded.benchmark_return_pct,
            excess_return_pct=excluded.excess_return_pct,
            hit=excluded.hit,
            status=excluded.status,
            payload_json=excluded.payload_json,
            updated_at=excluded.updated_at
        """,
        (
            outcome["trade_date"], outcome["market"], outcome["symbol"], rec["id"], rec["run_at"],
            utc_now() if outcome.get("status") == "complete" else None,
            rec["action"], rec["score"], rec["strategy_id"], outcome.get("entry_date"), outcome.get("entry_close"),
            outcome.get("final_date"), outcome.get("final_close"), outcome.get("forward_return_pct"), outcome.get("benchmark_symbol"), outcome.get("benchmark_return_pct"),
            outcome.get("excess_return_pct"), outcome.get("hit"), outcome.get("status"), json.dumps(payload, ensure_ascii=False, sort_keys=True), utc_now(),
        ),
    )



def export_daily_outcomes_static(conn: sqlite3.Connection, limit: int = 500) -> dict:
    rows = conn.execute(
        "SELECT * FROM recommendation_daily_outcomes ORDER BY trade_date DESC, market ASC, id DESC LIMIT ?",
        (limit,),
    ).fetchall()
    items=[]
    for row in rows:
        item=dict(row)
        try:
            item["payload"] = json.loads(item.pop("payload_json"))
            if isinstance(item["payload"], dict):
                # ~142KB/item recommendation blob; nothing consumes it from the
                # static export and it inflated the file to 119MB.
                item["payload"].pop("open_recommendation", None)
        except json.JSONDecodeError: item["payload"] = {}
        items.append(item)
    by_market_rows = conn.execute("""
        SELECT market, status, COUNT(*) n, AVG(forward_return_pct) avg_return,
               AVG(benchmark_return_pct) avg_benchmark, AVG(excess_return_pct) avg_excess, AVG(hit) hit_rate,
               AVG(json_extract(payload_json, '$.outcome.net_forward_return_pct')) avg_net_return,
               AVG(json_extract(payload_json, '$.outcome.net_excess_return_pct')) avg_net_excess,
               AVG(json_extract(payload_json, '$.outcome.round_trip_cost_bps')) avg_round_trip_cost_bps
        FROM recommendation_daily_outcomes WHERE status='complete' GROUP BY market, status ORDER BY market
    """).fetchall()
    recent_rows = conn.execute("""
        SELECT trade_date, market, COUNT(*) n,
               SUM(CASE WHEN status='complete' THEN 1 ELSE 0 END) complete_n,
               AVG(CASE WHEN status='complete' THEN excess_return_pct END) avg_excess,
               AVG(CASE WHEN status='complete' THEN json_extract(payload_json, '$.outcome.net_excess_return_pct') END) avg_net_excess,
               AVG(CASE WHEN status='complete' THEN hit END) hit_rate
        FROM recommendation_daily_outcomes GROUP BY trade_date, market ORDER BY trade_date DESC, market ASC LIMIT 40
    """).fetchall()
    summary={
        "item_count": len(items),
        "complete_count": sum(1 for x in items if x.get("status")=="complete"),
        "pending_count": sum(1 for x in items if x.get("status")=="pending"),
        "by_market":[{"market":r["market"],"status":r["status"],"n":int(r["n"] or 0),"avg_return_pct":round(float(r["avg_return"] or 0),2),"avg_benchmark_pct":round(float(r["avg_benchmark"] or 0),2),"avg_excess_pct":round(float(r["avg_excess"] or 0),2),"avg_net_return_pct":round(float(r["avg_net_return"] or 0),2),"avg_net_excess_pct":round(float(r["avg_net_excess"] or 0),2),"avg_round_trip_cost_bps":round(float(r["avg_round_trip_cost_bps"] or 0),2),"hit_rate_pct":round(float(r["hit_rate"] or 0)*100,2)} for r in by_market_rows],
        "recent_days":[{"trade_date":r["trade_date"],"market":r["market"],"n":int(r["n"] or 0),"complete_n":int(r["complete_n"] or 0),"avg_excess_pct":round(float(r["avg_excess"] or 0),2),"avg_net_excess_pct":round(float(r["avg_net_excess"] or 0),2),"hit_rate_pct":round(float(r["hit_rate"] or 0)*100,2)} for r in recent_rows],
    }
    packet={"run_at": datetime.now(timezone.utc).isoformat(), "mode":"daily_open_close_recommendation_outcomes", "items":items, "summary":summary}
    out=ROOT/'static'/'recommendation_daily_outcomes.json'
    out.write_text(json.dumps(packet, ensure_ascii=False, indent=2), encoding='utf-8')
    return summary

def update_daily_outcomes(conn: sqlite3.Connection, limit_days: int = 90) -> dict:
    ensure_daily_outcome_table(conn)
    rows = conn.execute(
        """
        SELECT * FROM recommendation_history rh
        WHERE rh.id IN (
            SELECT MIN(id) FROM recommendation_history
            WHERE run_at >= date('now', ?)
            GROUP BY substr(run_at,1,10), COALESCE(market,''), symbol
        )
        ORDER BY run_at DESC
        """,
        (f"-{limit_days} day",),
    ).fetchall()
    status_counts = {}
    for rec in rows:
        outcome = compute_daily_outcome(conn, rec)
        upsert_daily_outcome(conn, rec, outcome)
        status_counts[outcome.get("status")] = status_counts.get(outcome.get("status"), 0) + 1
    return {"daily_rows_scanned": len(rows), "daily_status_counts": status_counts}

def main() -> None:
    parser = argparse.ArgumentParser(description="Track forward outcomes for recommendation history")
    parser.add_argument("--horizons", default="1,5,20")
    parser.add_argument("--limit", type=int, default=2000)
    parser.add_argument("--output", default="/tmp/recommendation_outcomes_latest.json")
    args = parser.parse_args()
    horizons = [int(x.strip()) for x in args.horizons.split(",") if x.strip()]
    init_db()
    conn = sqlite3.connect(get_settings().database_path, timeout=30)
    conn.row_factory = sqlite3.Row
    ensure_outcome_table(conn)
    ensure_daily_outcome_table(conn)
    ensure_evaluation_snapshot_tables(conn)
    daily_metrics = update_daily_outcomes(conn)
    daily_static_summary = export_daily_outcomes_static(conn)
    snapshot_metrics = update_evaluation_snapshots(conn)
    evaluation_metrics = update_evaluation_outcomes(conn, horizon=20, limit=args.limit)
    evaluation_static_summary = export_evaluation_outcomes_static(conn)
    aftermarket_review = build_aftermarket_review(conn, evaluation_static_summary)
    rows = conn.execute(
        """
        SELECT id, run_at, symbol, market, action, score, target_1, stop_reference, confidence_grade, payload_json
        FROM recommendation_history
        ORDER BY run_at DESC, id DESC
        LIMIT ?
        """,
        (args.limit,),
    ).fetchall()
    updated = 0
    status_counts: dict[str, int] = {}
    for rec in rows:
        for horizon in horizons:
            outcome = compute_outcome(conn, rec, horizon)
            upsert_outcome(conn, rec, horizon, outcome)
            updated += 1
            status_counts[outcome["status"]] = status_counts.get(outcome["status"], 0) + 1
    conn.commit()
    conn.close()

    summary = recommendation_outcome_summary()
    packet = {
        "run_at": datetime.now(timezone.utc).isoformat(),
        "mode": "recommendation_outcome_tracker",
        "real_trading": False,
        "history_rows_scanned": len(rows),
        "horizons": horizons,
        "updated_rows": updated,
        "status_counts": status_counts,
        "daily": {**daily_metrics, "static": daily_static_summary},
        "evaluation_snapshots": snapshot_metrics,
        "evaluation_outcomes": {**evaluation_metrics, "static": evaluation_static_summary},
        "aftermarket_review": aftermarket_review,
        "summary": summary,
    }
    warnings = []
    if not rows:
        warnings.append("recommendation_history has no rows")
    attach_contract(
        packet,
        "recommendation_outcome_tracker_agent",
        status="degraded" if warnings else "ok",
        inputs={"horizons": horizons, "limit": args.limit},
        outputs={"updated_rows": updated, "status_counts": status_counts},
        metrics={"history_rows_scanned": len(rows), "updated_rows": updated, **status_counts, **daily_metrics, **snapshot_metrics, **evaluation_metrics, "daily_static_items": daily_static_summary.get("item_count"), "evaluation_static_items": evaluation_static_summary.get("item_count")},
        warnings=warnings,
        next_actions=["Generate recommendations before tracking outcomes."] if not rows else [],
    )
    write_json(args.output, packet)
    print(json.dumps(packet, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
