#!/usr/bin/env python3
from __future__ import annotations
import json,sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from tools.agents.lib.agent_contract import attach_contract
from tools.agents.lib.runtime import write_json, read_json

PATTERN_TAGS=[
    'early_profit_trap',
    'single_symbol_concentration',
    'paper_trade_events_spike',
    'late_entry_after_runup',
    'style_strategy_mismatch',
    'regime_reversal',
    'left_tail_hit',
    'no_recovery_after_drawdown',
]

STYLE_ROLE_HINTS={
    'trend': {'trend_following','pullback_in_uptrend','winner_pyramiding','issue_momentum_breakout','issue_confirmed_context','issue_watch_validation'},
    'garp': {'growth_at_reasonable_price','quality_growth_breakout','valuation_supported_momentum','issue_confirmed_context','issue_watch_validation'},
    'value': {'valuation_supported_momentum','deep_value_reversion','quality_value','issue_confirmed_context','issue_watch_validation'},
    'quality': {'quality_growth_breakout','growth_at_reasonable_price','defensive_quality','issue_confirmed_context','issue_watch_validation'},
    'defensive': {'defensive_quality','low_volatility','income_defensive','issue_watch_validation'},
}

def load(p):
    try: return read_json(p)
    except Exception: return {}

def safe_float(v, default=0.0):
    try:
        if v is None or v == '': return default
        return float(v)
    except Exception:
        return default

def safe_int(v, default=0):
    try:
        if v is None or v == '': return default
        return int(float(v))
    except Exception:
        return default

def round_or_none(v, nd=2):
    try: return round(float(v), nd)
    except Exception: return None

def fund_id(f):
    return f.get('id') or f.get('fund_id') or f.get('name')

def history_rows(f):
    rows=f.get('history') or f.get('snapshots') or []
    return rows if isinstance(rows, list) else []

def derive_age_days(f):
    age=safe_int(f.get('age_days'), 0)
    if age: return age
    rows=history_rows(f)
    if rows: return max(1, round(len(rows)/24))
    return 0

def derive_peak_return(f):
    rows=history_rows(f)
    vals=[safe_float(r.get('return_pct'), None) for r in rows if isinstance(r, dict)]
    vals=[v for v in vals if v is not None]
    if vals: return max(vals)
    return safe_float(f.get('peak_return_pct'), safe_float(f.get('return_pct'), 0.0))

def derive_return(f):
    rows=history_rows(f)
    if rows and isinstance(rows[-1], dict) and rows[-1].get('return_pct') is not None:
        return safe_float(rows[-1].get('return_pct'))
    return safe_float(f.get('return_pct'))

def derive_mdd(f):
    rows=history_rows(f)
    vals=[safe_float(r.get('mdd_pct'), None) for r in rows if isinstance(r, dict)]
    vals=[v for v in vals if v is not None]
    if vals: return min(vals)
    return safe_float(f.get('mdd_pct'))

def exposure_summary(f):
    holdings=f.get('holdings') or []
    positions=f.get('positions') or {}
    rows=[]
    if isinstance(holdings, list):
        total=sum(max(0.0, safe_float(h.get('market_value') or h.get('position_value'))) for h in holdings if isinstance(h, dict))
        for h in holdings:
            if not isinstance(h, dict): continue
            value=max(0.0, safe_float(h.get('market_value') or h.get('position_value')))
            rows.append({'symbol':h.get('symbol'),'strategy_role':h.get('strategy_role'),'share_pct':round(value/total*100,2) if total else None,'unrealized_pnl':round_or_none(h.get('unrealized_pnl')),'unrealized_pnl_pct':round_or_none(h.get('unrealized_pnl_pct'))})
    elif isinstance(positions, dict):
        total=sum(max(0.0, safe_float((v or {}).get('market_value') or (v or {}).get('position_value'))) for v in positions.values() if isinstance(v, dict))
        for sym,h in positions.items():
            if not isinstance(h, dict): continue
            value=max(0.0, safe_float(h.get('market_value') or h.get('position_value')))
            rows.append({'symbol':sym,'strategy_role':h.get('strategy_role'),'share_pct':round(value/total*100,2) if total else None,'unrealized_pnl':round_or_none(h.get('unrealized_pnl')),'unrealized_pnl_pct':round_or_none(h.get('unrealized_pnl_pct'))})
    rows=[r for r in rows if r.get('symbol')]
    rows.sort(key=lambda r:(r.get('share_pct') is not None, r.get('share_pct') or 0), reverse=True)
    return rows

def loss_roles_symbols(f, trades_by_fund):
    roles=Counter(); symbols=Counter()
    for h in f.get('holdings') or []:
        if not isinstance(h, dict): continue
        pnl=safe_float(h.get('unrealized_pnl'))
        if pnl < 0:
            roles[h.get('strategy_role') or 'unknown'] += abs(pnl)
            symbols[h.get('symbol') or 'unknown'] += abs(pnl)
    for tr in trades_by_fund.get(fund_id(f), []):
        pnl=safe_float(tr.get('pnl') or tr.get('realized_pnl'))
        if pnl < 0:
            roles[tr.get('strategy_role') or 'unknown'] += abs(pnl)
            symbols[tr.get('symbol') or 'unknown'] += abs(pnl)
    return {'roles':[{'strategy_role':k,'loss_pnl_abs':round(v,2)} for k,v in roles.most_common(4)],'symbols':[{'symbol':k,'loss_pnl_abs':round(v,2)} for k,v in symbols.most_common(5)]}

def has_style_mismatch(f):
    style=str(f.get('style') or '').lower()
    roles=set((f.get('strategy_mix') or {}).keys())
    roles.update(h.get('strategy_role') for h in (f.get('holdings') or []) if isinstance(h, dict) and h.get('strategy_role'))
    allowed=set(f.get('allowed_strategy_roles') or []) or STYLE_ROLE_HINTS.get(style, set())
    if not roles or not allowed: return False
    mismatched=[r for r in roles if r not in allowed]
    return bool(mismatched) and len(mismatched)/max(len(roles),1) >= 0.5

def cause_tags_for(f, peak_return, current_return, mdd, turnover, exposures):
    tags=[]; notes=[]
    drawdown_from_peak=peak_return-current_return
    age=derive_age_days(f)
    status=str(f.get('status') or '').lower()
    retire_reason=str(f.get('retire_reason') or f.get('retirement_reason') or '').lower()
    if peak_return >= 2.0 and current_return <= max(0.0, peak_return-3.0) and (status in ('retired','liquidated') or 'underperformance' in retire_reason):
        tags.append('early_profit_trap'); notes.append(f'peak return {peak_return:.2f}% faded to {current_return:.2f}%')
    if exposures and (exposures[0].get('share_pct') or 0) >= 35:
        tags.append('single_symbol_concentration'); notes.append(f"top symbol {exposures[0].get('symbol')} share {exposures[0].get('share_pct')}%")
    max_exposure=safe_float(f.get('max_symbol_exposure_pct'))
    if max_exposure >= 0.30:
        tags.append('single_symbol_concentration'); notes.append(f'max_symbol_exposure_pct {max_exposure:.2f}')
    if turnover >= 4:
        tags.append('paper_trade_events_spike'); notes.append(f'paper trade events {turnover:.2f}/day')
    if age <= 30 and safe_int(f.get('trade_count')) >= 60:
        tags.append('paper_trade_events_spike'); notes.append(f"{f.get('trade_count')} trades in about {age or 'unknown'} days")
    if peak_return >= 5.0 and drawdown_from_peak >= 4.0 and age <= 45:
        tags.append('late_entry_after_runup')
    if has_style_mismatch(f):
        tags.append('style_strategy_mismatch')
    issue_text=' '.join(str(x) for x in [retire_reason, f.get('tier_reason'), f.get('tier_label')]).lower()
    if any(x in issue_text for x in ['risk_off','regime','market','breadth','reversal']):
        tags.append('regime_reversal')
    if mdd <= -8 or drawdown_from_peak >= 8:
        tags.append('left_tail_hit')
    if current_return < 0 and peak_return > 0 and drawdown_from_peak >= 2:
        tags.append('no_recovery_after_drawdown')
    return sorted(set(tags)), notes

def collect_trades_by_fund(packet):
    rows=[]
    if isinstance(packet, dict): rows=packet.get('items') or packet.get('trades') or packet.get('history') or []
    if not isinstance(rows, list): rows=[]
    out=defaultdict(list)
    for tr in rows:
        if not isinstance(tr, dict): continue
        fid=tr.get('fund_id') or tr.get('id')
        if fid: out[fid].append(tr)
    return out

def build_post_mortem(f, trades_by_fund):
    age=derive_age_days(f); ret=derive_return(f); mdd=derive_mdd(f); peak=derive_peak_return(f)
    drawdown_from_peak=max(0.0, peak-ret); trade_count=safe_int(f.get('trade_count')); turnover=trade_count/max(age,1)
    exposures=exposure_summary(f); tags, notes=cause_tags_for(f, peak, ret, mdd, turnover, exposures); losses=loss_roles_symbols(f, trades_by_fund)
    status=f.get('status') or f.get('tier') or ('high_risk' if abs(mdd)>=15 or turnover>=4 else 'active')
    evidence=[]
    if f.get('retire_reason'): evidence.append('retire_reason: '+str(f.get('retire_reason')))
    evidence.extend(notes[:4])
    if losses['roles']: evidence.append('loss roles: '+', '.join(x['strategy_role'] for x in losses['roles'][:3]))
    return {'fund_id':fund_id(f),'status':status,'source':f.get('source') or f.get('mode'),'style':f.get('style'),'age_days':age,'return_pct':round(ret,2),'mdd_pct':round(mdd,2),'peak_return_pct':round(peak,2),'drawdown_from_peak_pct':round(drawdown_from_peak,2),'paper_trade_events_per_day':round(turnover,3),'turnover_per_day':round(turnover,3),'trade_count':trade_count,'retire_reason':f.get('retire_reason') or f.get('retirement_reason'),'cause_tags':tags,'main_loss_roles':losses['roles'],'main_loss_symbols':losses['symbols'],'top_exposures':exposures[:5],'evidence':evidence}

def build_post_mortems(evaluations, league, trade_packet):
    trades_by_fund=collect_trades_by_fund(trade_packet); by_id={}
    for f in (league.get('funds') or []):
        if not isinstance(f, dict): continue
        status=str(f.get('status') or '').lower()
        if status in ('retired','liquidated') or f.get('retired_at') or f.get('retire_reason'):
            by_id[fund_id(f)]=f
    for f in evaluations:
        if not isinstance(f, dict): continue
        status=str(f.get('status') or f.get('tier') or '').lower(); mdd=abs(safe_float(f.get('mdd_pct'))); age=derive_age_days(f); turnover=safe_int(f.get('trade_count'))/max(age,1)
        if status in ('retired','liquidated','retire_pressure') or mdd>=15 or turnover>=4:
            by_id.setdefault(fund_id(f), f)
    rows=[build_post_mortem(f, trades_by_fund) for f in by_id.values() if fund_id(f)]
    rows.sort(key=lambda r:(len(r.get('cause_tags') or []), r.get('drawdown_from_peak_pct') or 0, r.get('turnover_per_day') or 0), reverse=True)
    return rows

def pattern_summary(post_mortems):
    buckets={tag:{'count':0,'examples':[]} for tag in PATTERN_TAGS}
    for pm in post_mortems:
        for tag in pm.get('cause_tags') or []:
            buckets.setdefault(tag, {'count':0,'examples':[]})
            buckets[tag]['count'] += 1
            if len(buckets[tag]['examples']) < 5:
                buckets[tag]['examples'].append({'fund_id':pm.get('fund_id'),'status':pm.get('status'),'return_pct':pm.get('return_pct'),'peak_return_pct':pm.get('peak_return_pct'),'drawdown_from_peak_pct':pm.get('drawdown_from_peak_pct'),'paper_trade_events_per_day':pm.get('paper_trade_events_per_day'),'turnover_per_day':pm.get('paper_trade_events_per_day'),'style':pm.get('style')})
    nonzero=[(tag,data['count']) for tag,data in buckets.items() if data['count']]
    dominant=max(nonzero, key=lambda x:x[1])[0] if nonzero else None
    return buckets, dominant

def main():
    ev=load('/tmp/fund_performance_evaluator_latest.json'); rows=ev.get('evaluations') or []
    league=load('/tmp/paper_fund_league_state.json'); trade_packet=load('/tmp/fund_trade_history_latest.json')
    findings=[]
    for f in rows:
        mdd=abs(safe_float(f.get('mdd_pct'))); trades=safe_int(f.get('trade_count')); age=safe_int(f.get('age_days'))
        if mdd>=15: findings.append({'fund_id':f.get('id'),'source':f.get('source'),'severity':'watch','issue':'mdd_high','mdd_pct':f.get('mdd_pct')})
        if age and trades/age>4: findings.append({'fund_id':f.get('id'),'source':f.get('source'),'severity':'watch','issue':'paper_trade_events_high','paper_trade_events_per_day':round(trades/age,2)})
    post_mortems=build_post_mortems(rows, league, trade_packet); patterns, dominant=pattern_summary(post_mortems)
    repeated=[tag for tag,data in patterns.items() if data.get('count',0) >= 2]
    allocation_controls=[]
    if (patterns.get('paper_trade_events_spike') or {}).get('count',0) >= 2:
        allocation_controls.append({'pattern':'paper_trade_events_spike','risk_multiplier':0.65,'applies_to':'matching_high_paper_event_fund_styles','policy':'inform conservative/risk committee sizing and prioritize execution-feasibility validation; never relax buy gates','evidence':patterns.get('paper_trade_events_spike')})
    if (patterns.get('early_profit_trap') or {}).get('count',0) >= 2:
        allocation_controls.append({'pattern':'early_profit_trap','risk_multiplier':0.75,'applies_to':'funds_with_peak_to_current_fade','policy':'cap allocation after sharp fade from early profits and prioritize trailing-stop/time-stop tests','evidence':patterns.get('early_profit_trap')})
    packet={'run_at':datetime.now(timezone.utc).isoformat(),'mode':'fund_risk_guardian','real_trading':False,'authority':'paper_only_fund_risk_guard','summary':{'finding_count':len(findings),'blocked_count':sum(1 for f in findings if f.get('severity')=='block'),'post_mortem_count':len(post_mortems),'dominant_retirement_pattern':dominant,'repeated_retirement_patterns':repeated,'allocation_control_count':len(allocation_controls)},'findings':findings,'post_mortems':post_mortems[:80],'pattern_summary':patterns,'allocation_controls':allocation_controls,'warnings':[],'next_actions':['Use risk findings as allocation cap/guardrail, not as standalone trading signal.','For repeated fund post-mortem patterns, prefer validation priority, allocation caps, or retirement grace adjustments; do not relax buy thresholds from this artifact alone.']}
    attach_contract(packet,'fund_risk_guardian_agent',status='ok',outputs={'finding_count':len(findings),'post_mortem_count':len(post_mortems)},metrics=packet['summary'],warnings=[],next_actions=packet['next_actions'])
    write_json(Path('/tmp/fund_risk_guardian_latest.json'), packet); print(json.dumps(packet,ensure_ascii=False,indent=2))
if __name__=='__main__': main()
