#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from app.config import get_settings
from app.database import init_db, list_universe_members
from tools.agents import recommendation_auditor as aud
from tools.agents.lib.agent_contract import attach_contract
from tools.agents.lib.runtime import read_json, write_json


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def read_json(path: str) -> dict:
    p = Path(path)
    if not p.exists():
        return {}
    try:
        return json.loads(p.read_text(encoding='utf-8'))
    except Exception as exc:
        return {'_read_error': str(exc), '_path': path}


def metric(arr: list[dict]) -> dict:
    if not arr:
        return {'samples': 0, 'sample_count': 0, 'verdict': 'insufficient_samples'}
    base = aud.metric_block(arr)
    quality = aud.validation_quality(arr, {})
    return {**base, **quality, 'sample_count': len(arr)}


def period_key(date_value: str) -> str:
    return str(date_value or '')[:7]



def append_unique(out: list[str], values, limit: int | None = None) -> None:
    seen = set(out)
    for value in values or []:
        sym = str(value or '').upper().strip()
        if not sym or sym in seen:
            continue
        out.append(sym)
        seen.add(sym)
        if limit is not None and len(out) >= limit:
            return


def prioritized_symbols(limit: int, tail: dict) -> list[str]:
    symbols: list[str] = []
    for item in tail.get('symbol_candidates') or []:
        append_unique(symbols, [item.get('symbol')], limit)
    for exp in tail.get('experiments') or []:
        append_unique(symbols, exp.get('excluded_symbols') or [], limit)
    repair = read_json('/tmp/kr_recommendation_audit_repair_latest.json')
    for action in repair.get('proposed_actions') or []:
        for cohort in action.get('cohorts') or []:
            key = str(cohort.get('key') or '')
            if '|' in key:
                append_unique(symbols, [key.split('|', 1)[1]], limit)
    recs = read_json('/tmp/recommendations_latest.json')
    append_unique(symbols, [x.get('symbol') for x in recs.get('items') or []], limit)
    fund = read_json('/tmp/fund_recommendation_consensus_latest.json')
    append_unique(symbols, [x.get('symbol') for x in fund.get('items') or []], limit)
    try:
        append_unique(symbols, [m['symbol'] for m in list_universe_members(status='active')], limit)
    except Exception:
        pass
    return symbols[:limit]

def variant_specs() -> list[dict]:
    return [
        {'policy': 'baseline_close_only_20d', 'horizon_days': 20, 'target_pct': None, 'stop_pct': None, 'quarantine_overlay': False},
        {'policy': 'time_stop_10d_original_bracket', 'horizon_days': 10, 'target_pct': None, 'stop_pct': None, 'quarantine_overlay': False},
        {'policy': 'time_stop_15d_original_bracket', 'horizon_days': 15, 'target_pct': None, 'stop_pct': None, 'quarantine_overlay': False},
        {'policy': 'fast_loss_cut_20d_7t_4_5s', 'horizon_days': 20, 'target_pct': 7.0, 'stop_pct': 4.5, 'quarantine_overlay': False},
        {'policy': 'lower_target_tighter_stop_20d_6t_4s', 'horizon_days': 20, 'target_pct': 6.0, 'stop_pct': 4.0, 'quarantine_overlay': False},
        {'policy': 'time_stop_10d_with_quarantine_overlay', 'horizon_days': 10, 'target_pct': None, 'stop_pct': None, 'quarantine_overlay': True},
        {'policy': 'fast_loss_cut_with_quarantine_overlay', 'horizon_days': 20, 'target_pct': 7.0, 'stop_pct': 4.5, 'quarantine_overlay': True},
    ]


def build_rows(conn: sqlite3.Connection, logic: str, horizon_days: int, target_pct: float | None, stop_pct: float | None, cutoffs: list[str], symbols: list[str]) -> list[dict]:
    rows: list[dict] = []
    for sym in symbols:
        bars = conn.execute(
            'SELECT date, open, high, low, close, volume FROM price_bars WHERE symbol=? AND timeframe="1d" ORDER BY date ASC',
            (sym,),
        ).fetchall()
        if not bars:
            continue
        for cutoff in cutoffs:
            hist = [r for r in bars if r['date'] < cutoff]
            fut = [r for r in bars if r['date'] >= cutoff][:horizon_days]
            if len(fut) < max(5, min(10, horizon_days)):
                continue
            sig = aud.signal(hist, logic)
            if not sig or sig.get('action') != 'candidate_buy_zone':
                continue
            entry = float(sig['entry'])
            target = float(sig['target'])
            stop = float(sig['stop'])
            if target_pct is not None:
                target = entry * (1 + float(target_pct) / 100.0)
            if stop_pct is not None:
                stop = entry * (1 - float(stop_pct) / 100.0)
            bench = aud.benchmark_return(conn, cutoff, horizon_days, aud.benchmark_symbol_for(sym))
            result, days, maxp, minp, exit_px, reason = aud.judge(fut, target, stop, entry=entry, fill_model='close_only')
            if result == 'corporate_action_excluded':
                continue
            final = float(exit_px) if exit_px is not None else float(fut[-1]['close'])
            final_return = aud.pct(final, entry)
            row = {
                'symbol': sym,
                'market': aud.market_of(sym),
                'logic': logic,
                'cutoff': cutoff,
                'period': period_key(cutoff),
                'result': result,
                'days_to_exit': days,
                'final_return_pct': final_return,
                'benchmark_return_pct': bench,
                'excess_return_pct': round(final_return - bench, 2) if bench is not None else None,
                'max_upside_pct': aud.pct(maxp, entry) if maxp else None,
                'max_drawdown_pct': aud.pct(minp, entry) if minp else None,
                'exit_reason': reason,
                'entry': round(entry, 4),
                'target': round(target, 4),
                'stop': round(stop, 4),
            }
            row['timeout_reprice_profile'] = aud.timeout_reprice_profile(fut, entry, target, stop, bench=bench)
            aud.attach_evaluation(row)
            rows.append(row)
    return rows


def delta_vs(base: dict, candidate: dict) -> dict:
    out: dict[str, float] = {}
    for key in ['avg_excess_return_pct', 'expected_excess_value_pct', 'p10_excess_return_pct', 'p25_excess_return_pct', 'evaluation_success_rate_pct', 'quality_score', 'timeout_rate_pct', 'fail_rate_pct']:
        if base.get(key) is not None and candidate.get(key) is not None:
            out[key + '_delta'] = round(float(candidate[key]) - float(base[key]), 2)
    return out


def verdict_for(summary: dict, delta: dict, retained_samples: int, baseline_samples: int) -> str:
    if retained_samples < max(30, baseline_samples * 0.45):
        return 'insufficient_retained_sample'
    if (summary.get('expected_excess_value_pct') or 0) >= 0 and (summary.get('p25_excess_return_pct') or -999) >= -3:
        return 'candidate_for_out_of_sample_validation'
    if delta.get('expected_excess_value_pct_delta', 0) > 4 and delta.get('p10_excess_return_pct_delta', 0) > 3:
        return 'improves_tail_but_not_authorized'
    return 'not_enough_improvement'


def main() -> None:
    ap = argparse.ArgumentParser(description='Paper-only stop/time-stop and tail-quarantine retest; no orders or policy apply')
    ap.add_argument('--logic', default=None)
    ap.add_argument('--output', default='/tmp/stop_timeout_quarantine_retest_latest.json')
    ap.add_argument('--start', default='2024-01-01')
    ap.add_argument('--random-count', type=int, default=12)
    ap.add_argument('--symbol-limit', type=int, default=180)
    ap.add_argument('--seed', type=int, default=173)
    args = ap.parse_args()

    audit = read_json('/tmp/recommendation_audit_latest.json')
    tail = read_json('/tmp/audit_tail_quarantine_scout_latest.json')
    best_logic = args.logic or tail.get('logic') or (audit.get('summary') or {}).get('best_logic') or 'technical_ma_trend_v1'
    selected_tail = (tail.get('experiments') or [{}])[0]
    excluded_periods = set(selected_tail.get('excluded_periods') or [])
    excluded_symbols = set(selected_tail.get('excluded_symbols') or [])

    init_db()
    conn = sqlite3.connect(get_settings().database_path, timeout=45)
    conn.row_factory = sqlite3.Row
    symbols = prioritized_symbols(args.symbol_limit, tail)
    cutoffs, cutoff_meta = aud.mixed_cutoffs(conn, symbols, args.start, monthly_step=1, random_count=args.random_count, seed=args.seed, recent_cap_per_quarter=4, horizon=20)

    baseline_rows = build_rows(conn, best_logic, 20, None, None, cutoffs, symbols)
    baseline_summary = metric(baseline_rows)
    results = []
    for spec in variant_specs():
        rows = baseline_rows if spec['policy'] == 'baseline_close_only_20d' else build_rows(conn, best_logic, int(spec['horizon_days']), spec.get('target_pct'), spec.get('stop_pct'), cutoffs, symbols)
        applied_excluded_periods: list[str] = []
        applied_excluded_symbols: list[str] = []
        if spec.get('quarantine_overlay'):
            applied_excluded_periods = sorted(excluded_periods)
            applied_excluded_symbols = sorted(excluded_symbols)[:30]
            rows = [r for r in rows if r.get('period') not in excluded_periods and r.get('symbol') not in excluded_symbols]
        summary = metric(rows)
        delta = delta_vs(baseline_summary, summary)
        results.append({
            **spec,
            'logic': best_logic,
            'summary': summary,
            'delta_vs_baseline': delta,
            'retained_sample_ratio_pct': round(len(rows) / max(1, len(baseline_rows)) * 100, 2),
            'excluded_periods': applied_excluded_periods,
            'excluded_symbols': applied_excluded_symbols,
            'verdict': verdict_for(summary, delta, len(rows), len(baseline_rows)),
            'authority': 'paper_retest_only_no_apply',
        })
    conn.close()

    ranked = sorted(
        [r for r in results if r.get('policy') != 'baseline_close_only_20d'],
        key=lambda r: (
            r.get('verdict') == 'candidate_for_out_of_sample_validation',
            r.get('verdict') == 'improves_tail_but_not_authorized',
            (r.get('summary') or {}).get('expected_excess_value_pct') or -999,
            (r.get('summary') or {}).get('p25_excess_return_pct') or -999,
            (r.get('delta_vs_baseline') or {}).get('p10_excess_return_pct_delta') or -999,
        ),
        reverse=True,
    )
    baseline_row = next(r for r in results if r.get('policy') == 'baseline_close_only_20d')
    best = ranked[0] if ranked else None
    warnings = []
    if not baseline_rows:
        warnings.append('no_baseline_candidate_rows')
    if best and best.get('verdict') != 'candidate_for_out_of_sample_validation':
        warnings.append('no_variant_passed_authority_tail_ev_thresholds')

    packet = {
        'run_at': now(),
        'mode': 'stop_timeout_quarantine_retest',
        'real_trading': False,
        'authority': 'paper_research_only_no_order_no_policy_apply',
        'logic': best_logic,
        'cutoff_meta': cutoff_meta,
        'tail_quarantine_source': {
            'run_at': tail.get('run_at'),
            'policy': selected_tail.get('policy'),
            'excluded_periods': sorted(excluded_periods),
            'excluded_symbol_count': len(excluded_symbols),
        },
        'baseline': baseline_summary,
        'results': [baseline_row] + ranked,
        'summary': {
            'symbol_count': len(symbols),
            'baseline_samples': len(baseline_rows),
            'variant_count': len(results) - 1,
            'best_policy': best.get('policy') if best else None,
            'best_verdict': best.get('verdict') if best else None,
            'best_expected_excess_value_pct': (best.get('summary') or {}).get('expected_excess_value_pct') if best else None,
            'best_p10_excess_return_pct': (best.get('summary') or {}).get('p10_excess_return_pct') if best else None,
            'best_p25_excess_return_pct': (best.get('summary') or {}).get('p25_excess_return_pct') if best else None,
        },
        'next_actions': ['Use candidate variants only as validation targets; buy-zone authority remains blocked until out-of-sample EV/tail/context gates pass.'],
    }
    attach_contract(packet, 'stop_timeout_quarantine_retest', status='ok' if not warnings else 'degraded', outputs=packet['summary'], metrics=packet['summary'], warnings=warnings, next_actions=packet['next_actions'])
    write_json(args.output, packet)
    print(json.dumps(packet, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
