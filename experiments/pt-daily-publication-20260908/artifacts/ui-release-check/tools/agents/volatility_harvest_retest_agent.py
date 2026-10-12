#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import math
import sqlite3
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from app.config import get_settings
from tools.agents.lib.agent_contract import attach_contract
from tools.agents.lib.runtime import write_json


def pct(a: float | None, b: float | None) -> float | None:
    if a is None or b in (None, 0):
        return None
    return (float(a) / float(b) - 1.0) * 100.0


def avg(values: list[float]) -> float | None:
    return round(sum(values) / len(values), 2) if values else None


def true_range(row: sqlite3.Row, prev_close: float | None) -> float:
    high = float(row['high'] if row['high'] is not None else row['close'])
    low = float(row['low'] if row['low'] is not None else row['close'])
    if prev_close is None:
        return high - low
    return max(high - low, abs(high - prev_close), abs(low - prev_close))


def atr_pct(rows: list[sqlite3.Row], idx: int, window: int = 14) -> float | None:
    if idx < window:
        return None
    trs = []
    for i in range(idx - window + 1, idx + 1):
        prev = float(rows[i - 1]['close']) if i > 0 else None
        trs.append(true_range(rows[i], prev))
    close = float(rows[idx]['close'])
    if close <= 0:
        return None
    return sum(trs) / len(trs) / close * 100.0


def market_of(symbol: str) -> str:
    return 'KR' if symbol.endswith(('.KS', '.KQ')) else 'US'


def current_symbols(limit: int) -> list[str]:
    p = Path('/tmp/recommendations_latest.json')
    if not p.exists():
        return []
    try:
        data = json.loads(p.read_text(encoding='utf-8'))
    except Exception:
        return []
    out = []
    for item in data.get('items') or []:
        sym = item.get('symbol')
        if sym and sym not in out:
            out.append(sym)
        if len(out) >= limit:
            break
    return out


def high_vol_symbols(conn: sqlite3.Connection, limit: int, min_bars: int = 80) -> list[str]:
    symbols = [r['symbol'] for r in conn.execute("SELECT DISTINCT symbol FROM price_bars WHERE timeframe='1d'").fetchall()]
    scored = []
    for sym in symbols:
        rows = conn.execute("SELECT date, high, low, close, volume FROM price_bars WHERE symbol=? AND timeframe='1d' ORDER BY date DESC LIMIT 45", (sym,)).fetchall()
        if len(rows) < min(45, min_bars):
            continue
        rows = list(reversed(rows))
        atr = atr_pct(rows, len(rows)-1, min(14, len(rows)-1))
        vol = [float(r['volume'] or 0) for r in rows[-20:]]
        avg_vol = sum(vol) / len(vol) if vol else 0
        last_close = float(rows[-1]['close'] or 0)
        if atr is None or avg_vol * last_close < 50_000_000:
            continue
        scored.append((atr, sym))
    return [sym for _, sym in sorted(scored, reverse=True)[:limit]]


def simulate_policy(entry: float, atr: float, future: list[sqlite3.Row], policy: str) -> dict:
    if not future:
        return {'status': 'no_future'}
    if policy == 'fixed_stop_3pct':
        stop = entry * 0.97
        target = entry * 1.04
        scale = [(target, 1.0)]
    elif policy == 'atr_adjusted_stop':
        stop = entry * (1 - min(8.0, max(3.0, atr * 1.35)) / 100.0)
        target = entry * (1 + min(10.0, max(4.0, atr * 1.4)) / 100.0)
        scale = [(target, 1.0)]
    else:
        stop = entry * (1 - min(10.0, max(4.0, atr * 2.0)) / 100.0)
        scale = [
            (entry * (1 + max(1.2, atr * 0.65) / 100.0), 0.45),
            (entry * (1 + max(2.2, atr * 1.15) / 100.0), 0.35),
        ]
    remaining = 1.0
    realized = 0.0
    max_up = -999.0
    max_down = 999.0
    event = 'timeout'
    exit_date = future[-1]['date']
    for day in future:
        high = float(day['high'] if day['high'] is not None else day['close'])
        low = float(day['low'] if day['low'] is not None else day['close'])
        close = float(day['close'])
        max_up = max(max_up, pct(high, entry) or 0.0)
        max_down = min(max_down, pct(low, entry) or 0.0)
        # Conservative same-day assumption: hard stop is checked before profit targets.
        if low <= stop and remaining > 0:
            realized += remaining * ((stop / entry - 1.0) * 100.0)
            remaining = 0.0
            event = 'stop_hit'
            exit_date = day['date']
            break
        for target, qty in scale:
            if remaining <= 0:
                break
            take = min(qty, remaining)
            if high >= target and take > 0:
                realized += take * ((target / entry - 1.0) * 100.0)
                remaining -= take
                event = 'partial_or_target_hit'
                exit_date = day['date']
        if remaining <= 0:
            break
    if remaining > 0:
        final = float(future[-1]['close'])
        realized += remaining * ((final / entry - 1.0) * 100.0)
        if event == 'partial_or_target_hit':
            event = 'partial_then_timeout'
    return {
        'policy': policy,
        'event': event,
        'return_pct': round(realized, 2),
        'max_up_pct': round(max_up, 2),
        'max_down_pct': round(max_down, 2),
        'exit_date': exit_date,
    }


def build_samples(conn: sqlite3.Connection, symbols: list[str], lookback_days: int, horizon_days: int) -> list[dict]:
    samples = []
    for sym in symbols:
        rows = conn.execute("SELECT date, open, high, low, close, volume FROM price_bars WHERE symbol=? AND timeframe='1d' ORDER BY date", (sym,)).fetchall()
        if len(rows) < 80:
            continue
        start = max(30, len(rows) - lookback_days - horizon_days)
        end = len(rows) - horizon_days
        for idx in range(start, end):
            atr = atr_pct(rows, idx - 1, 14)
            if atr is None:
                continue
            market = market_of(sym)
            min_atr = 4.0 if market == 'KR' else 2.6
            if atr < min_atr:
                continue
            prev_close = float(rows[idx - 1]['close'])
            day = rows[idx]
            low = float(day['low'] if day['low'] is not None else day['close'])
            high = float(day['high'] if day['high'] is not None else day['close'])
            close = float(day['close'])
            # Low-price entry proxy: intraday dip at least 0.55 ATR, without closing at the day low.
            dip_pct = (prev_close / low - 1.0) * 100.0 if low > 0 else 0.0
            rebound_from_low = (close / low - 1.0) * 100.0 if low > 0 else 0.0
            if dip_pct < max(1.2, atr * 0.55) or rebound_from_low < max(0.4, atr * 0.18):
                continue
            # Avoid pure falling knives: the close should not be far below the previous close.
            if pct(close, prev_close) is not None and pct(close, prev_close) < -atr * 0.9:
                continue
            entry = low * (1 + 0.15 * atr / 100.0)
            future = rows[idx + 1:idx + 1 + horizon_days]
            result = {
                'symbol': sym,
                'market': market,
                'date': day['date'],
                'entry': round(entry, 4),
                'atr_pct': round(atr, 2),
                'dip_pct': round(dip_pct, 2),
                'rebound_from_low_pct': round(rebound_from_low, 2),
                'day_range_pct': round((high / low - 1.0) * 100.0, 2) if low else None,
            }
            for policy in ('fixed_stop_3pct', 'atr_adjusted_stop', 'volatility_harvest_scaleout'):
                result[policy] = simulate_policy(entry, atr, future, policy)
            samples.append(result)
    return samples


def summarize(samples: list[dict], policy: str) -> dict:
    xs = [s[policy] for s in samples if s.get(policy, {}).get('return_pct') is not None]
    if not xs:
        return {'samples': 0}
    returns = [float(x['return_pct']) for x in xs]
    wins = [x for x in returns if x > 0]
    stops = sum(1 for x in xs if x.get('event') == 'stop_hit')
    tail = sorted(returns)
    return {
        'samples': len(xs),
        'avg_return_pct': avg(returns),
        'hit_rate_pct': round(len(wins) / len(xs) * 100.0, 2),
        'stop_hit_rate_pct': round(stops / len(xs) * 100.0, 2),
        'p10_return_pct': round(tail[max(0, int(len(tail) * 0.10) - 1)], 2),
        'p50_return_pct': round(tail[len(tail)//2], 2),
        'p90_return_pct': round(tail[min(len(tail)-1, int(len(tail) * 0.90))], 2),
    }


def main() -> None:
    ap = argparse.ArgumentParser(description='Paper-only volatility harvesting retest: fixed stop vs ATR stop vs scale-out mean reversion')
    ap.add_argument('--output', default='/tmp/volatility_harvest_retest_latest.json')
    ap.add_argument('--lookback-days', type=int, default=420)
    ap.add_argument('--horizon-days', type=int, default=5)
    ap.add_argument('--symbol-limit', type=int, default=80)
    args = ap.parse_args()

    conn = sqlite3.connect(get_settings().database_path)
    conn.row_factory = sqlite3.Row
    symbols = []
    for sym in current_symbols(40) + high_vol_symbols(conn, args.symbol_limit):
        if sym and sym not in symbols:
            symbols.append(sym)
        if len(symbols) >= args.symbol_limit:
            break
    samples = build_samples(conn, symbols, args.lookback_days, args.horizon_days)
    summaries = {p: summarize(samples, p) for p in ('fixed_stop_3pct', 'atr_adjusted_stop', 'volatility_harvest_scaleout')}
    baseline = summaries.get('fixed_stop_3pct') or {}
    best_policy = max(summaries, key=lambda p: (summaries[p].get('avg_return_pct') if summaries[p].get('samples') else -999, -summaries[p].get('stop_hit_rate_pct', 999)))
    deltas = {}
    for p, s in summaries.items():
        deltas[p] = {
            'avg_return_delta_vs_fixed_pct': round((s.get('avg_return_pct') or 0) - (baseline.get('avg_return_pct') or 0), 2) if s.get('samples') else None,
            'stop_hit_delta_vs_fixed_pct_points': round((s.get('stop_hit_rate_pct') or 0) - (baseline.get('stop_hit_rate_pct') or 0), 2) if s.get('samples') else None,
        }
    sample_preview = sorted(samples, key=lambda s: s['volatility_harvest_scaleout']['return_pct'] - s['fixed_stop_3pct']['return_pct'], reverse=True)[:20]
    warnings = []
    if len(samples) < 80:
        warnings.append('low_sample_count')
    next_actions = [
        'Keep real protective stops unchanged; use this only as paper-fund research evidence.',
        'If scale-out beats fixed stop with lower or similar tail risk, add as aggressive-fund sleeve candidate.',
        'If ATR stop improves return but increases p10 loss, keep it as diagnostic only.',
    ]
    packet = {
        'run_at': datetime.now(timezone.utc).isoformat(),
        'mode': 'volatility_harvest_retest',
        'real_trading': False,
        'authority': 'paper_research_only_no_orders_no_broker_endpoints',
        'policy': 'compare high-volatility dip/rebound entries across fixed stop, ATR-adjusted stop, and scale-out volatility harvesting',
        'inputs': {'symbol_count': len(symbols), 'lookback_days': args.lookback_days, 'horizon_days': args.horizon_days},
        'sample_count': len(samples),
        'best_policy': best_policy,
        'summaries': summaries,
        'deltas': deltas,
        'top_examples': sample_preview,
        'summary': {'sample_count': len(samples), 'best_policy': best_policy, 'best_policy_summary': summaries.get(best_policy), 'fixed_stop_summary': summaries.get('fixed_stop_3pct')},
        'warnings': warnings,
        'next_actions': next_actions,
    }
    status = 'ok' if samples else 'degraded'
    attach_contract(packet, 'volatility_harvest_retest_agent', status=status, inputs=packet['inputs'], outputs={'sample_count': len(samples), 'best_policy': best_policy}, metrics={'sample_count': len(samples), **{f'{k}_avg_return_pct': v.get('avg_return_pct') for k, v in summaries.items()}}, warnings=warnings, next_actions=next_actions)
    write_json(args.output, packet)
    print(json.dumps(packet, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
