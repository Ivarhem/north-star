#!/usr/bin/env python3
from __future__ import annotations
import json, math, sys
from datetime import datetime, timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2] if len(Path(__file__).resolve().parents)>2 else Path('/service/services/paper_trader')
sys.path.insert(0,str(ROOT))
from tools.agents.lib.agent_contract import attach_contract
from tools.agents.lib.runtime import read_json, write_json_and_static

HIGH_RETURN_THRESHOLD=1000.0
HIGH_EVENTS_PER_DAY=5.0

def num(v, default=0.0):
    try:
        if v is None: return default
        x=float(v)
        return x if math.isfinite(x) else default
    except Exception:
        return default

def monthly_returns(history):
    by_month={}
    for row in history or []:
        if isinstance(row,dict) and row.get('date') and row.get('equity') is not None:
            by_month[str(row['date'])[:7]]=row
    out=[]; prev=None
    for month in sorted(by_month):
        eq=num(by_month[month].get('equity'), None)
        if eq is None or eq<=0: continue
        if prev and prev>0:
            out.append({'month':month,'return_pct':round((eq/prev-1)*100,2),'equity':round(eq,2)})
        prev=eq
    return out

def exposure_summary(f):
    equity=max(num(f.get('equity')), 1.0)
    rows=[]
    for h in f.get('holdings') or []:
        mv=num(h.get('market_value'))
        rows.append({
            'symbol': h.get('symbol'),
            'market_value': round(mv,2),
            'exposure_pct': round(mv/equity*100,2),
            'qty': h.get('qty'),
            'strategy_role': h.get('strategy_role'),
            'unrealized_pnl': h.get('unrealized_pnl'),
        })
    rows=sorted(rows,key=lambda x:x['market_value'],reverse=True)
    return {'top_positions':rows[:8], 'max_position_exposure_pct': rows[0]['exposure_pct'] if rows else 0.0, 'position_count': len(rows)}

def validate_fund(f):
    ret=num(f.get('return_pct'))
    mdd=abs(num(f.get('mdd_pct')))
    age=max(num(f.get('age_days')),1.0)
    trades=num(f.get('trade_count'))
    events=trades/age
    months=monthly_returns(f.get('history') or [])
    positives=[max(0.0,m['return_pct']) for m in months]
    total_pos=sum(positives)
    top_month=max(months,key=lambda m:m['return_pct'], default=None)
    top_share=round(max(positives)/total_pos*100,2) if positives and total_pos else None
    exp=exposure_summary(f)
    explicit_breach=bool(f.get('execution_capacity_breach') or f.get('cash_or_position_integrity_error'))
    flags=[]; required=[]
    if ret>=HIGH_RETURN_THRESHOLD: flags.append('extreme_return_requires_explanation')
    if events>=HIGH_EVENTS_PER_DAY: flags.append('high_turnover_execution_risk')
    if mdd<=3 and ret>=300: flags.append('smooth_high_return_mdd_suspicion')
    if top_month and top_month.get('return_pct',0)>=50: flags.append('large_single_month_contribution')
    if top_share is not None and top_share>=25: flags.append('monthly_return_concentration')
    if exp['max_position_exposure_pct'] > 30: flags.append('current_position_concentration')
    required.extend([
        'rerun_same_fund_definitions_across_shifted_cutoffs',
        'stress_slippage_and_costs_by_turnover_bucket',
        'audit_intraday_high_low_ordering_for_target_stop_days',
        'persist_full_trade_pnl_attribution_not_only_last_500_trades',
    ])
    if explicit_breach:
        verdict='quarantine_execution_breach'
        overlay=0.0
    elif ret>=HIGH_RETURN_THRESHOLD or events>=HIGH_EVENTS_PER_DAY or flags:
        verdict='pending_validation_high_return_explainability'
        overlay=0.25 if ret>=HIGH_RETURN_THRESHOLD or events>=HIGH_EVENTS_PER_DAY else 0.75
    else:
        verdict='normal'
        overlay=1.0
    return {
        'fund_id': f.get('id'), 'style': f.get('style'), 'generation': f.get('generation'),
        'return_pct': f.get('return_pct'), 'mdd_pct': f.get('mdd_pct'), 'equity': f.get('equity'),
        'trade_count': f.get('trade_count'), 'age_days': f.get('age_days'),
        'events_per_day': round(events,3), 'verdict': verdict,
        'recommended_overlay_weight': overlay,
        'flags': flags,
        'top_month': top_month,
        'top_positive_month_share_pct': top_share,
        'positive_month_count': sum(1 for m in months if m.get('return_pct',0)>0),
        'month_count': len(months),
        'recent_months': months[-12:],
        'exposure_summary': exp,
        'explicit_execution_breach': explicit_breach,
        'required_validation': required,
        'policy': 'High return is not a defect. This report asks whether the return is explainable, robust, and executable; quarantine only follows explicit execution/cash/position integrity breaches.',
    }

def main():
    replay=read_json('/tmp/paper_fund_price_replay_latest.json')
    perf=read_json('/tmp/fund_performance_evaluator_latest.json')
    funds=replay.get('standings') or []
    rows=[validate_fund(f) for f in funds if num(f.get('return_pct'))>=HIGH_RETURN_THRESHOLD or num(f.get('trade_count'))/max(num(f.get('age_days')),1.0)>=HIGH_EVENTS_PER_DAY]
    rows=sorted(rows,key=lambda r:(r['verdict']!='quarantine_execution_breach', r.get('return_pct') or 0), reverse=True)
    verdict_counts={}
    for r in rows: verdict_counts[r['verdict']]=verdict_counts.get(r['verdict'],0)+1
    packet={
        'run_at': datetime.now(timezone.utc).isoformat(),
        'mode': 'high_return_fund_validation',
        'real_trading': False,
        'authority': 'paper_only_explainability_validation_no_order_authority',
        'source_replay_run_at': replay.get('run_at'),
        'source_performance_run_at': perf.get('run_at'),
        'thresholds': {'high_return_pct': HIGH_RETURN_THRESHOLD, 'high_events_per_day': HIGH_EVENTS_PER_DAY},
        'summary': {
            'item_count': len(rows),
            'verdict_counts': verdict_counts,
            'quarantine_count': verdict_counts.get('quarantine_execution_breach',0),
            'pending_validation_count': verdict_counts.get('pending_validation_high_return_explainability',0),
            'top_funds': [r['fund_id'] for r in rows[:8]],
            'policy': 'Do not quarantine high return by itself; require robustness/explainability validation and explicit execution breach evidence for quarantine.',
        },
        'items': rows,
        'next_actions': [
            'Add shifted-cutoff replay for high-return fund definitions.',
            'Add slippage/cost stress by turnover bucket.',
            'Persist full fund trade attribution so symbol/role PnL can be audited beyond the last 500 trades.',
        ],
    }
    attach_contract(packet,'high_return_fund_validation_agent',status='ok',outputs={'item_count':len(rows)},metrics=packet['summary'],next_actions=packet['next_actions'])
    write_json_and_static('/tmp/high_return_fund_validation_latest.json', packet)
    print(json.dumps(packet,ensure_ascii=False,indent=2))
if __name__=='__main__': main()
