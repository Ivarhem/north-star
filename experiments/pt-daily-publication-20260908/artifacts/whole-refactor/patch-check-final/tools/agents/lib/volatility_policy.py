from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[3]


def _price_symbol_candidates(code_or_symbol: str) -> list[str]:
    raw = str(code_or_symbol or '').strip().upper()
    if not raw:
        return []
    if '.' in raw:
        return [raw]
    code = raw.zfill(6) if raw.isdigit() else raw
    return [f'{code}.KS', f'{code}.KQ', code]


def _true_range(row: sqlite3.Row, prev_close: float | None) -> float:
    high = float(row['high'] if row['high'] is not None else row['close'])
    low = float(row['low'] if row['low'] is not None else row['close'])
    if prev_close is None:
        return high - low
    return max(high - low, abs(high - prev_close), abs(low - prev_close))


def latest_atr_pct(conn: sqlite3.Connection, code_or_symbol: str, window: int = 14) -> dict[str, Any]:
    for symbol in _price_symbol_candidates(code_or_symbol):
        rows = conn.execute(
            "SELECT date, high, low, close FROM price_bars WHERE symbol=? AND timeframe='1d' ORDER BY date DESC LIMIT ?",
            (symbol, window + 1),
        ).fetchall()
        if len(rows) < window + 1:
            continue
        rows = list(reversed(rows))
        trs = []
        for idx in range(1, len(rows)):
            trs.append(_true_range(rows[idx], float(rows[idx - 1]['close'])))
        close = float(rows[-1]['close'] or 0)
        if close <= 0 or not trs:
            continue
        atr = sum(trs[-window:]) / min(window, len(trs)) / close * 100.0
        return {'symbol': symbol, 'atr_pct': round(atr, 2), 'asof_date': rows[-1]['date'], 'window': window}
    return {'symbol': None, 'atr_pct': None, 'asof_date': None, 'window': window}


def stop_context(conn: sqlite3.Connection, code_or_symbol: str, base_stop_loss_pct: float | None) -> dict[str, Any]:
    atr_info = latest_atr_pct(conn, code_or_symbol)
    atr = atr_info.get('atr_pct')
    base = float(base_stop_loss_pct) if base_stop_loss_pct is not None else None
    high_vol = bool(atr is not None and atr >= 5.0)
    extra = 0.0
    if atr is not None and base is not None:
        extra = min(3.0, max(0.0, (float(atr) - 4.0) * 0.45))
    adjusted = round(base - extra, 2) if base is not None else None
    return {
        **atr_info,
        'base_stop_loss_pct': base,
        'adjusted_stop_loss_pct': adjusted,
        'volatility_extra_buffer_pct': round(extra, 2),
        'high_volatility': high_vol,
        'loss_trigger_confirm_ticks': 2 if high_vol else 1,
        'policy': 'price_hard_stop_unchanged; pnl_loss_stop_gets_atr_buffer_and_extra_confirmation',
    }
