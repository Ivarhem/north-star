#!/usr/bin/env python3
from __future__ import annotations
import collections, json, sqlite3, sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from app.database import get_connection
from tools.agents.lib.agent_contract import attach_contract
from tools.agents.lib.runtime import read_json, write_json

def safe_float(v, default=0.0):
    try:
        if v is None or v == "": return default
        return float(v)
    except Exception:
        return default

def safe_int(v, default=0):
    try:
        if v is None or v == "": return default
        return int(float(v))
    except Exception:
        return default

def load(path):
    try: return read_json(path)
    except Exception: return {}

def latest_complete_outcomes(limit=120):
    try:
        with get_connection() as conn:
            rows = conn.execute("""
                SELECT trade_date, market, symbol, action, score, excess_return_pct, hit, status
                FROM recommendation_daily_outcomes
                WHERE status='complete'
                ORDER BY trade_date DESC, id DESC
                LIMIT ?
            """, (limit,)).fetchall()
            return [dict(r) for r in rows]
    except (sqlite3.Error, Exception):
        packet = load('/tmp/recommendation_daily_outcomes.json')
        return [r for r in (packet.get('items') or []) if r.get('status') == 'complete'][:limit]

def hit_rate_regime(rows):
    actionable = [r for r in rows if r.get('action') in ('candidate_buy_zone', 'buy', 'strong_buy')]
    recent = actionable[:20]; prior = actionable[20:80]
    def rate(xs):
        hits = [safe_int(x.get('hit'), None) for x in xs if x.get('hit') is not None]
        return round(sum(hits) / len(hits) * 100, 2) if hits else None
    recent_rate = rate(recent); prior_rate = rate(prior)
    drop = round(prior_rate - recent_rate, 2) if recent_rate is not None and prior_rate is not None else None
    stress = 0.0; flags = []
    if recent_rate is not None and recent_rate < 45 and len(recent) >= 8:
        stress += 1.0; flags.append('recommendation_recent_hit_rate_low')
    if drop is not None and drop >= 20 and len(prior) >= 10:
        stress += 1.2; flags.append('recommendation_hit_rate_breakdown_vs_prior')
    recent_excess = [safe_float(x.get('excess_return_pct'), None) for x in recent if x.get('excess_return_pct') is not None]
    if len(recent_excess) >= 8 and sum(recent_excess) / len(recent_excess) < -1.0:
        stress += 0.8; flags.append('recommendation_recent_excess_negative')
    return {'recent_sample_count': len(recent), 'prior_sample_count': len(prior), 'recent_hit_rate_pct': recent_rate, 'prior_hit_rate_pct': prior_rate, 'hit_rate_drop_pct_points': drop, 'stress_points': round(stress, 2), 'flags': flags}

def context_by_symbol(packet):
    return {r.get('symbol'): r for r in (packet.get('items') or []) if r.get('symbol')}

def symbol_market_stress(row):
    flags = []; stress = 0.0
    ex5 = safe_float(row.get('excess_5d_pct'), None); ex20 = safe_float(row.get('excess_20d_pct'), None); vol = safe_float(row.get('volume_ratio_20d'), None)
    if ex5 is not None and ex5 <= -5: stress += 0.6; flags.append('relative_5d_weak')
    if ex20 is not None and ex20 <= -8: stress += 0.8; flags.append('relative_20d_weak')
    if vol is not None and vol < 0.7: stress += 0.7; flags.append('volume_contraction')
    elif vol is not None and vol >= 3 and (ex5 or 0) < 0: stress += 0.5; flags.append('high_volume_weak_close')
    return stress, flags

def investor_flow_maps(seed):
    current = {}
    for r in seed.get('top_symbols') or []:
        if r.get('symbol'): current[r['symbol']] = sorted(set(r.get('investors') or []))
    latest_by_symbol = collections.defaultdict(set)
    try:
        with get_connection() as conn:
            rows = conn.execute("SELECT symbol, investor_type, MAX(date) AS latest_date FROM investor_flow_daily GROUP BY symbol, investor_type").fetchall()
            for r in rows: latest_by_symbol[r['symbol']].add(r['investor_type'])
    except Exception:
        for item in seed.get('items') or []:
            if item.get('symbol') and item.get('investor'): latest_by_symbol[item['symbol']].add(item['investor'])
    return current, {k: sorted(v) for k, v in latest_by_symbol.items()}

def flow_stress(symbol, current_flow, historical_flow):
    ever = set(historical_flow.get(symbol) or []); now = set(current_flow.get(symbol) or [])
    flags = []; stress = 0.0
    if 'foreign' in ever and 'foreign' not in now: stress += 0.4; flags.append('foreign_flow_absent_after_seed')
    if 'institution' in ever and 'institution' not in now: stress += 0.4; flags.append('institution_flow_absent_after_seed')
    if ever and not now: stress += 0.4; flags.append('foreign_institution_flow_no_current_support')
    return stress, flags

def concentration_regime(perf, fund_consensus):
    eligible = [f for f in (perf.get('evaluations') or []) if f.get('tier') in ('champion', 'candidate')]
    high_return = [f for f in eligible if safe_float(f.get('return_pct')) >= 100]
    style_counts = collections.Counter(f.get('style') or 'unknown' for f in high_return)
    stress = 0.0; flags = []
    if len(high_return) >= 4: stress += 0.8; flags.append('high_return_fund_crowding')
    if style_counts and style_counts.most_common(1)[0][1] >= max(3, len(high_return) * 0.6): stress += 0.6; flags.append('high_return_style_crowding')
    return {'eligible_fund_count': len(eligible), 'high_return_fund_count': len(high_return), 'high_return_style_counts': dict(style_counts.most_common(6)), 'stress_points': round(stress, 2), 'flags': flags}

def multiplier_from_stress(stress):
    if stress >= 4.0: return 0.55, 'severe'
    if stress >= 2.8: return 0.70, 'elevated'
    if stress >= 1.6: return 0.85, 'watch'
    return 1.0, 'normal'

def main():
    market_context = load('/tmp/recommendation_market_context_latest.json')
    seed = load('/tmp/investor_flow_seed_latest.json')
    perf = load('/tmp/fund_performance_evaluator_latest.json')
    fund_rec = load('/tmp/fund_recommendation_consensus_latest.json')
    hit = hit_rate_regime(latest_complete_outcomes())
    concentration = concentration_regime(perf, fund_rec)
    ctx_by_symbol = context_by_symbol(market_context)
    current_flow, historical_flow = investor_flow_maps(seed)
    all_symbols = set(ctx_by_symbol) | set(current_flow) | set(historical_flow)
    by_symbol = {}
    for sym in sorted(all_symbols):
        market_stress, market_flags = symbol_market_stress(ctx_by_symbol.get(sym) or {})
        supply_stress, supply_flags = flow_stress(sym, current_flow, historical_flow)
        stress = market_stress + supply_stress + hit['stress_points'] * 0.45 + concentration['stress_points'] * 0.35
        mult, level = multiplier_from_stress(stress)
        if level == 'normal' and not (market_flags or supply_flags): continue
        by_symbol[sym] = {'symbol': sym, 'health_level': level, 'risk_multiplier': mult, 'stress_points': round(stress, 2), 'flags': list(dict.fromkeys(market_flags + supply_flags + hit['flags'] + concentration['flags'])), 'market_context': {k: (ctx_by_symbol.get(sym) or {}).get(k) for k in ('latest_date','relative_label_5d','relative_label_20d','excess_5d_pct','excess_20d_pct','volume_ratio_20d','volume_label')}, 'investor_flow': {'current_investors': current_flow.get(sym) or [], 'historical_investors': historical_flow.get(sym) or []}}
    levels = collections.Counter(r['health_level'] for r in by_symbol.values())
    packet = {'run_at': datetime.now(timezone.utc).isoformat(), 'mode': 'fund_health_regime', 'real_trading': False, 'authority': 'paper_only_health_regime_consensus_downweight_no_order_authority', 'summary': {'symbol_count': len(by_symbol), 'level_counts': dict(levels), 'recommendation_hit_rate_regime': hit, 'fund_concentration_regime': concentration, 'top_stressed_symbols': [r['symbol'] for r in sorted(by_symbol.values(), key=lambda x: x['stress_points'], reverse=True)[:10]]}, 'policy': 'Combines recommendation hit-rate breakdown, high-return fund crowding, foreign/institution flow absence, and volume/relative-weakness into score caps only; never relaxes buy criteria.', 'by_symbol': by_symbol, 'warnings': [], 'next_actions': ['Apply risk_multiplier to fund recommendation consensus rows when health_level is watch/elevated/severe.']}
    attach_contract(packet, 'fund_health_regime_agent', status='ok', outputs={'symbol_count': len(by_symbol)}, metrics=packet['summary'], warnings=[], next_actions=packet['next_actions'])
    write_json('/tmp/fund_health_regime_latest.json', packet)
    print(json.dumps(packet, ensure_ascii=False, indent=2))

if __name__ == '__main__': main()
