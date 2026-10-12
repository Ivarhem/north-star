#!/usr/bin/env python3
from __future__ import annotations
import argparse,json,sqlite3,sys
from datetime import datetime, timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from app.config import get_settings
from app.database import init_db
from tools.agents.lib.agent_contract import attach_contract
from tools.agents.lib.runtime import write_json
from tools.agents.lib.recommendation_history_payload import decode_recommendation_payload

def safe(text):
    return decode_recommendation_payload(text)

def avg(vals):
    vals=[v for v in vals if v is not None]
    return round(sum(vals)/len(vals),2) if vals else None


def proposal_only_weight_adjustments(groups):
    proposals=[]
    for row in groups:
        complete=int(row.get('complete_count') or 0)
        if complete < 10:
            continue
        excess=row.get('avg_excess_return_pct')
        hit=row.get('hit_rate_pct')
        if excess is None or hit is None:
            continue
        if excess >= 0.8 and hit >= 53:
            multiplier=1.08 if complete < 30 else 1.12
            direction='upweight'
        elif excess <= -0.8 or hit <= 42:
            multiplier=0.9 if complete < 30 else 0.85
            direction='downweight'
        else:
            continue
        proposals.append({
            'scope':'fund_style_x_regime_x_family',
            'direction':direction,
            'proposal_only':True,
            'market_regime_label':row.get('regime'),
            'fund_style':row.get('fund_style'),
            'strategy_family':row.get('family'),
            'logic':row.get('logic'),
            'router_decision':row.get('router_decision'),
            'weight_multiplier':round(multiplier,3),
            'evidence':{
                'complete_count':complete,
                'avg_excess_return_pct':excess,
                'hit_rate_pct':hit,
                'stopped_out_rate_pct':row.get('stopped_out_rate_pct'),
            },
            'policy':'proposal-only; never changes trade eligibility without later confirmation by router/fund consensus review',
        })
    return proposals[:20]

def benchmark_regime(value):
    try:
        v=float(value)
    except Exception:
        return 'unknown'
    if v > 1:
        return 'risk_on'
    if v < -1:
        return 'risk_off'
    return 'flat_chop'

def fund_style_from_payload(payload):
    vb=payload.get('validation_basis') or {}
    if payload.get('fund_style'):
        return payload.get('fund_style')
    if vb.get('fund_style'):
        return vb.get('fund_style')
    alpha=payload.get('alpha_score_components') or vb.get('alpha_score_components') or {}
    if alpha.get('fund_style'):
        return alpha.get('fund_style')
    frc=payload.get('fund_recommendation_consensus') or vb.get('fund_recommendation_consensus') or {}
    styles=frc.get('supporting_fund_styles') or frc.get('fund_styles') or vb.get('fund_style_consensus') or {}
    if isinstance(styles, dict) and styles:
        try:
            return str(max(styles.items(), key=lambda kv: float(kv[1] or 0))[0])
        except Exception:
            return str(next(iter(styles)))
    best=frc.get('best_supporting_fund') or {}
    return best.get('style') or 'unknown'

def family_from_payload(payload, top, logic_hint=None):
    vb=payload.get('validation_basis') or {}
    alpha=payload.get('alpha_score_components') or vb.get('alpha_score_components') or {}
    if payload.get('strategy_family'):
        return payload.get('strategy_family')
    if vb.get('strategy_family'):
        return vb.get('strategy_family')
    if alpha.get('strategy_family'):
        return alpha.get('strategy_family')
    if top.get('family'):
        return top.get('family')
    for sig in payload.get('signals') or []:
        rr=sig.get('strategy_context_router') or {}
        if rr.get('family'):
            return rr.get('family')
        if sig.get('indicator_family'):
            return sig.get('indicator_family')
    logic=str(logic_hint or payload.get('logic') or payload.get('strategy_id') or '').lower()
    if 'fund' in logic:
        return 'fund_consensus'
    if 'volume' in logic or 'breakout' in logic:
        return 'breakout_volume'
    if 'relative' in logic or 'momentum' in logic or 'trend' in logic:
        return 'trend_strength'
    if 'reversion' in logic or 'oversold' in logic or 'rsi' in logic:
        return 'mean_reversion'
    return 'unknown'

def main():
    ap=argparse.ArgumentParser(description='Record outcome by market context x selected strategy router arm')
    ap.add_argument('--horizon-days',type=int,default=1)
    ap.add_argument('--limit',type=int,default=3000)
    ap.add_argument('--output',default='/tmp/strategy_context_outcome_ledger_latest.json')
    args=ap.parse_args(); init_db(); conn=sqlite3.connect(get_settings().database_path,timeout=30); conn.row_factory=sqlite3.Row
    sql="""SELECT ro.*, rh.payload_json, rh.strategy_id, rh.score FROM recommendation_outcomes ro JOIN recommendation_history rh ON rh.id=ro.recommendation_history_id WHERE ro.horizon_days=? ORDER BY ro.id DESC LIMIT ?"""
    rows=conn.execute(sql,(args.horizon_days,args.limit)).fetchall(); conn.close()
    ledger=[]; groups={}
    for r in rows:
        payload=safe(r['payload_json']); vb=payload.get('validation_basis') or {}; router=vb.get('strategy_context_router') or {}; top=(router.get('top_signal_decisions') or [{}])[0] or {}
        regime=payload.get('market_regime_label') or vb.get('market_regime_label') or ((payload.get('alpha_score_components') or vb.get('alpha_score_components') or {}).get('market_regime_label')) or ((router.get('regime_context') or {}).get('regime')) or top.get('regime') or benchmark_regime(r['benchmark_return_pct'])
        logic=r['strategy_id'] or payload.get('strategy_id') or payload.get('logic') or top.get('logic') or 'unknown'
        family=family_from_payload(payload, top, logic)
        fund_style=fund_style_from_payload(payload)
        decision=top.get('decision') or ('fund_consensus_primary' if family == 'fund_consensus' else 'unknown')
        key=(regime,family,fund_style,logic,decision)
        item={'symbol':r['symbol'],'market':r['market'],'run_at':r['run_at'],'status':r['status'],'horizon_days':r['horizon_days'],'regime':regime,'family':family,'fund_style':fund_style,'logic':logic,'router_decision':decision,'benchmark_return_pct':r['benchmark_return_pct'],'forward_return_pct':r['forward_return_pct'],'excess_return_pct':r['excess_return_pct'],'hit':r['hit'],'stopped_out':r['stopped_out']}
        ledger.append(item); groups.setdefault(key,[]).append(item)
    summary=[]
    for (regime,family,fund_style,logic,decision), arr in groups.items():
        complete=[x for x in arr if x.get('status') in ('complete','stopped_out') and x.get('forward_return_pct') is not None]
        summary.append({'regime':regime,'family':family,'fund_style':fund_style,'logic':logic,'router_decision':decision,'sample_count':len(arr),'complete_count':len(complete),'avg_forward_return_pct':avg([x.get('forward_return_pct') for x in complete]),'avg_excess_return_pct':avg([x.get('excess_return_pct') for x in complete]),'avg_benchmark_return_pct':avg([x.get('benchmark_return_pct') for x in complete]),'hit_rate_pct':round(sum(1 for x in complete if x.get('hit'))/len(complete)*100,2) if complete else None,'stopped_out_rate_pct':round(sum(1 for x in complete if x.get('stopped_out'))/len(complete)*100,2) if complete else None})
    summary=sorted(summary,key=lambda x:(x.get('complete_count') or 0,x.get('avg_excess_return_pct') or -999),reverse=True)
    warnings=[]
    if not ledger: warnings.append('no recommendation outcomes with router context found')
    unknown_regime=sum(1 for x in ledger if x.get('regime') == 'unknown')
    unknown_family=sum(1 for x in ledger if x.get('family') == 'unknown')
    unknown_style=sum(1 for x in ledger if x.get('fund_style') == 'unknown')
    if ledger and unknown_regime / len(ledger) > 0.2: warnings.append(f'high unknown regime ratio: {unknown_regime}/{len(ledger)}')
    if ledger and unknown_family / len(ledger) > 0.2: warnings.append(f'high unknown family ratio: {unknown_family}/{len(ledger)}')
    if sum(x.get('complete_count') or 0 for x in summary) < 30: warnings.append('insufficient completed strategy-context outcome samples')
    weight_proposals=proposal_only_weight_adjustments(summary)
    next_actions=['Use completed context x strategy returns to update strategy_context_router weights after repeated confirmation.']
    if weight_proposals:
        next_actions.append('Review proposal_only_weight_adjustments before applying any router/fund consensus weight changes.')
    status='degraded' if warnings else 'ok'
    packet={'run_at':datetime.now(timezone.utc).isoformat(),'mode':'strategy_context_outcome_ledger','real_trading':False,'authority':'paper_research_feedback_loop','status':status,'horizon_days':args.horizon_days,'summary':{'group_count':len(summary),'ledger_rows':len(ledger),'complete_rows':sum(x.get('complete_count') or 0 for x in summary),'unknown_regime_count':unknown_regime,'unknown_family_count':unknown_family,'unknown_fund_style_count':unknown_style,'proposal_only_weight_adjustment_count':len(weight_proposals),'top_groups':summary[:12]},'groups':summary,'proposal_only_weight_adjustments':weight_proposals,'ledger':ledger[:300],'warnings':warnings,'next_actions':next_actions}
    attach_contract(packet,'strategy_context_outcome_ledger_agent',status=status,outputs={'group_count':len(summary),'ledger_rows':len(ledger),'proposal_only_weight_adjustment_count':len(weight_proposals)},metrics=packet['summary'],warnings=warnings,next_actions=packet['next_actions'])
    write_json(args.output, packet); print(json.dumps(packet,ensure_ascii=False,indent=2))
if __name__=='__main__': main()
