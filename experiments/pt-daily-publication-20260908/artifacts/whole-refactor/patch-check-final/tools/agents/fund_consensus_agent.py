#!/usr/bin/env python3
from __future__ import annotations
import json,sys,collections
from datetime import datetime, timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from tools.agents.lib.agent_contract import attach_contract
from tools.agents.lib.runtime import write_json_and_static

def load(p):
    try: return json.loads(Path(p).read_text(encoding='utf-8'))
    except Exception: return {}

def fund_risk_guardrails(risk):
    guardrails={}
    for row in risk.get('findings') or []:
        fid=row.get('fund_id')
        if not fid:
            continue
        entry=guardrails.setdefault(fid, {'issues': [], 'allocation_cap_multiplier': 1.0, 'blocked': False})
        issue=row.get('issue')
        entry['issues'].append({k: row.get(k) for k in ('issue','severity','mdd_pct','paper_trade_events_per_day','trades_per_day') if row.get(k) is not None})
        if row.get('severity') == 'block':
            entry['blocked'] = True
            entry['allocation_cap_multiplier'] = min(entry['allocation_cap_multiplier'], 0.0)
        elif issue == 'mdd_high':
            entry['allocation_cap_multiplier'] = min(entry['allocation_cap_multiplier'], 0.45)
        elif issue == 'turnover_high':
            try:
                tpd = float(row.get('trades_per_day') or row.get('paper_trade_events_per_day') or 0)
            except Exception:
                tpd = 0.0
            cap = max(0.25, min(1.0, 4.0 / tpd)) if tpd else 0.60
            entry['allocation_cap_multiplier'] = min(entry['allocation_cap_multiplier'], cap)
        elif issue == 'paper_trade_events_high':
            entry.setdefault('execution_feasibility_review', True)
    for fid, entry in guardrails.items():
        entry['allocation_cap_multiplier'] = round(float(entry.get('allocation_cap_multiplier') or 0), 2)
        entry['policy'] = 'paper_only_allocation_cap_not_standalone_signal'
    return guardrails

def fund_health_overlay(symbol):
    packet=load('/tmp/fund_health_regime_latest.json')
    row=(packet.get('by_symbol') or {}).get(symbol) or {}
    if not row:
        return {'matched': False, 'risk_multiplier': 1.0}
    try:
        mult=float(row.get('risk_multiplier') or 1.0)
    except Exception:
        mult=1.0
    return {
        'matched': mult < 1.0,
        'risk_multiplier': round(mult, 2),
        'health_level': row.get('health_level'),
        'stress_points': row.get('stress_points'),
        'flags': row.get('flags') or [],
        'policy': 'paper_only_fund_health_regime_caps_symbol_consensus_weight_never_enables_trade',
    }


def strategy_role_context_summary(perf):
    rows=list(perf.get('strategy_role_quality') or [])
    style_rows=list(perf.get('style_strategy_role_quality') or [])
    def sort_rows(items):
        return sorted([dict(x) for x in items if isinstance(x, dict)], key=lambda r:(float(r.get('avg_return_pct') or -999999), float(r.get('positive_rate_pct') or 0), int(r.get('trade_count') or 0)), reverse=True)
    return {
        'policy':'strategy_role_quality_is_context_only_no_recommendation_authority',
        'top_strategy_roles':sort_rows(rows)[:10],
        'top_style_strategy_roles':sort_rows(style_rows)[:12],
        'strategy_role_count':len(rows),
        'style_strategy_role_count':len(style_rows),
    }


def select_slot_capped_top_funds(rows, limit, max_per_style=3, max_per_cluster=2):
    selected=[]
    style_counts=collections.Counter()
    cluster_counts=collections.Counter()
    sorted_rows=sorted(rows, key=lambda f:(float(f.get('longevity_adjusted_quality_score') or f.get('fund_quality_score') or 0), float(f.get('return_pct') or 0)), reverse=True)
    for f in sorted_rows:
        style=f.get('style') or 'unknown'
        cluster=f.get('duplicate_cluster_id') or f.get('id') or 'unknown'
        if style_counts[style] >= max_per_style:
            continue
        if cluster_counts[cluster] >= max_per_cluster:
            continue
        ff=dict(f)
        ff['slot_cap_policy']='max_3_per_style_max_2_per_duplicate_cluster_no_quality_penalty'
        selected.append(ff)
        style_counts[style]+=1
        cluster_counts[cluster]+=1
        if len(selected) >= limit:
            break
    if len(selected) < limit:
        picked={f.get('id') for f in selected}
        for f in sorted_rows:
            if f.get('id') in picked:
                continue
            ff=dict(f)
            ff['slot_cap_policy']='overflow_fill_after_style_cluster_cap'
            selected.append(ff)
            if len(selected) >= limit:
                break
    return selected

def main():
    perf=load('/tmp/fund_performance_evaluator_latest.json'); risk=load('/tmp/fund_risk_guardian_latest.json'); price=load('/tmp/paper_fund_price_replay_latest.json'); live=load('/tmp/paper_fund_simulator_latest.json')
    strategy_role_context=strategy_role_context_summary(perf)
    risk_guardrails=fund_risk_guardrails(risk)
    eligible=[]
    for f in (perf.get('evaluations') or []):
        if f.get('tier') not in ('champion','candidate'):
            continue
        guard=risk_guardrails.get(f.get('id')) or {}
        if guard.get('blocked'):
            continue
        ff=dict(f)
        if guard:
            ff['fund_risk_guardrail']=guard
        eligible.append(ff)
    top=select_slot_capped_top_funds(eligible, 10)
    symbol_votes=collections.defaultdict(lambda:{'votes':0,'weighted_score':0.0,'funds':[]})
    # live holdings are symbol-specific; price replay currently contributes style-level guidance.
    state=load('/tmp/paper_fund_league_state.json')
    live_funds={f.get('id'):f for f in state.get('funds') or []}
    quality={f.get('id'):float(f.get('longevity_adjusted_quality_score') or f.get('fund_quality_score') or 0) for f in top}
    quality_cap={f.get('id'):(risk_guardrails.get(f.get('id')) or {}).get('allocation_cap_multiplier', 1.0) for f in top}
    overlay_weight={f.get('id'):float(f.get('recommendation_overlay_weight') if f.get('recommendation_overlay_weight') is not None else ((f.get('fund_performance_anomaly') or {}).get('recommendation_overlay_weight', 1.0))) for f in top}
    for fid,f in live_funds.items():
        if fid not in quality: continue
        w=max(1,quality[fid]/10) * float(quality_cap.get(fid, 1.0) or 1.0) * float(overlay_weight.get(fid, 1.0) or 0.0)
        for sym,pos in (f.get('positions') or {}).items():
            v=symbol_votes[sym]; v['votes']+=1; v['weighted_score']+=w; v['funds'].append(fid)
    # Live holdings can be empty early in the day. Use recent buy trades from top
    # replay/price-replay funds as a paper-only symbol consensus proxy, without
    # treating it as direct trading authority.
    top_ids={f.get('id') for f in top}
    recent_buys=[]
    for src,label in [(price,'price_replay'),(live,'live_paper')]:
        for tr in (src.get('trades') or [])[-800:]:
            if tr.get('side') != 'buy' or tr.get('fund_id') not in top_ids or not tr.get('symbol'):
                continue
            recent_buys.append((label,tr))
    for label,tr in recent_buys[-400:]:
        fid=tr.get('fund_id'); sym=tr.get('symbol')
        w=max(1,quality.get(fid,5)/12) * float(quality_cap.get(fid, 1.0) or 1.0) * float(overlay_weight.get(fid, 1.0) or 0.0)
        if label == 'price_replay': w *= 0.55
        v=symbol_votes[sym]; v['votes']+=1; v['weighted_score']+=w; v['funds'].append(fid)
    consensus=[]
    for sym,v in symbol_votes.items():
        raw_score=round(v['weighted_score'],2)
        health=fund_health_overlay(sym)
        weighted=raw_score * float(health.get('risk_multiplier') or 1.0)
        consensus.append({'symbol':sym,'votes':v['votes'],'weighted_score':round(weighted,2),'raw_weighted_score_before_fund_health_cap':raw_score,'fund_health_regime_overlay':health,'fund_health_regime_capped':bool(health.get('matched')),'funds':list(dict.fromkeys(v['funds']))[:8]})
    consensus=sorted(consensus,key=lambda x:(x['weighted_score'],x['votes']),reverse=True)
    style_counts=collections.Counter(f.get('style') for f in top if f.get('style'))
    capped_count=sum(1 for f in top if (risk_guardrails.get(f.get('id')) or {}).get('allocation_cap_multiplier', 1.0) < 1.0)
    validation_flagged_count=sum(1 for f in top if ((f.get('fund_validation_profile') or f.get('fund_performance_anomaly') or {}).get('status') not in (None, 'normal')))
    packet={'run_at':datetime.now(timezone.utc).isoformat(),'mode':'fund_consensus','real_trading':False,'authority':'paper_only_top_fund_consensus_overlay','summary':{'top_fund_count':len(top),'risk_capped_fund_count':capped_count,'validation_flagged_fund_count':validation_flagged_count,'fund_health_regime_capped_symbol_count':sum(1 for x in consensus if x.get('fund_health_regime_capped')),'symbol_consensus_count':len(consensus),'top_symbols':[x['symbol'] for x in consensus[:10]],'top_styles':dict(style_counts.most_common(6)),'top_strategy_roles':strategy_role_context.get('top_strategy_roles',[])[:5]},'risk_guardrail_policy':'fund risk findings cap consensus weight/allocation; they do not create standalone buy/sell signals','validation_flag_policy':'extreme/smooth/concentrated paper-fund returns are validation and committee-context flags, not automatic quality or consensus penalties','fund_health_regime_policy':'fund health regime caps consensus weight only; it never relaxes buy/trade gates','strategy_role_context':strategy_role_context,'top_funds':top,'symbol_consensus':consensus,'warnings':(['symbol_consensus_from_recent_top_fund_buys_proxy'] if consensus else []),'next_actions':['Use symbol consensus as recommendation score overlay; use style consensus for strategy/router preference.']}
    attach_contract(packet,'fund_consensus_agent',status='ok',outputs={'top_fund_count':len(top),'symbol_consensus_count':len(consensus)},metrics=packet['summary'],warnings=[],next_actions=packet['next_actions'])
    write_json_and_static('/tmp/fund_consensus_latest.json', packet)
    print(json.dumps(packet,ensure_ascii=False,indent=2))
if __name__=='__main__': main()
