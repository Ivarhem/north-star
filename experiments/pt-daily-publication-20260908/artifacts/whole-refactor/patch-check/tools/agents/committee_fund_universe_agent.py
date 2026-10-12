#!/usr/bin/env python3
from __future__ import annotations
import json, math, collections, sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from tools.agents.lib.agent_contract import attach_contract
from tools.agents.lib.runtime import read_json, write_json

OUT=Path('/tmp/committee_fund_universe_latest.json')
STATIC=ROOT/'static'/'committee_fund_universe_latest.json'
SAFE_STYLES={'defensive','dividend','quality','financial_safety','value'}
AGGRESSIVE_STYLES={'volume_surge','breakout','trend','momentum','garp'}


def load(path, default=None):
    try: return read_json(path)
    except Exception: return {} if default is None else default

def num(v, default=0.0):
    try:
        if v is None: return default
        return float(v)
    except Exception:
        return default

def clamp(v, lo=0.0, hi=100.0):
    return max(lo, min(hi, float(v)))

def fund_id(f): return f.get('id') or f.get('fund_id')

def validation_status(f):
    return ((f.get('fund_validation_profile') or f.get('fund_performance_anomaly') or {}).get('status') or 'normal')

def monthly_concentration(f):
    prof=f.get('fund_validation_profile') or f.get('fund_performance_anomaly') or {}
    conc=prof.get('monthly_return_concentration') or {}
    return num(conc.get('top_month_positive_share_pct'), 0.0)

def fund_sleeve_scores(f):
    style=str(f.get('style') or 'unknown')
    q=num(f.get('longevity_adjusted_quality_score') or f.get('fund_quality_score'), 0.0)
    ret=num(f.get('return_pct'), 0.0)
    mdd=abs(num(f.get('mdd_pct'), 0.0))
    age=num(f.get('age_days'), 0.0)
    events=num(f.get('paper_trade_events_per_day') or f.get('turnover_per_day'), 0.0)
    conc=monthly_concentration(f)
    val=validation_status(f)
    admitted=bool(f.get('admission_eligible'))
    aggressive=clamp(q*0.45 + min(35, max(0, math.log10(max(ret, 1))*8)) + (14 if style in AGGRESSIVE_STYLES else 0) + (10 if (f.get('fund_validation_profile') or {}).get('aggressive_committee_candidate') else 0) - max(0, mdd-18)*0.8)
    conservative=clamp(q*0.75 + (16 if style in SAFE_STYLES else 0) + min(10, age/45) - mdd*2.0 - conc*0.25 - max(0, events-4)*2.0)
    balanced=clamp(q*0.65 + min(15, ret/80 if ret > 0 else 0) + min(10, age/60) - mdd*1.1 - conc*0.12)
    regime=clamp(q*0.40 + (12 if style in AGGRESSIVE_STYLES and ret > 50 else 0) + (8 if style in SAFE_STYLES else 0) - max(0, mdd-14)*0.8)
    evidence=clamp(q*0.70 + (15 if admitted else -8) + min(10, age/60) - (8 if val == 'pending_validation' else 0) - conc*0.10)
    return {
        'aggressive': round(aggressive, 2),
        'conservative': round(conservative, 2),
        'balanced': round(balanced, 2),
        'regime': round(regime, 2),
        'evidence': round(evidence, 2),
    }

def support_kind(scores):
    strong=[k for k,v in scores.items() if num(v) >= 55]
    if len(strong) >= 3: return 'cross_committee_candidate'
    if 'aggressive' in strong and len(strong) == 1: return 'aggressive_candidate'
    if 'conservative' in strong and len(strong) == 1: return 'defensive_candidate'
    if 'regime' in strong and len(strong) <= 2: return 'regime_candidate'
    if strong: return 'specialist_candidate'
    return 'research_watch'

def market_of(symbol):
    return 'KR' if str(symbol or '').endswith(('.KS', '.KQ')) else 'US'

def sector_hint(symbol, name=''):
    txt=(str(symbol or '') + ' ' + str(name or '')).lower()
    if any(x in txt for x in ['bank','금융','생명','보험','증권','kb','신한','하나','우리']): return 'financials'
    if any(x in txt for x in ['semiconductor','반도체','하이닉스','삼성전자','sic','wafer','qcom','nvidia','micron']): return 'semis'
    if any(x in txt for x in ['naver','카카오','software','플랫폼','인터넷','게임','ai']): return 'internet_software'
    if any(x in txt for x in ['auto','현대차','기아','부품','mobility','모빌리티']): return 'autos'
    if any(x in txt for x in ['bio','바이오','pharma','제약','헬스','셀트리온']): return 'healthcare'
    if any(x in txt for x in ['화학','chem','소재','철강','steel','metal','금속']): return 'materials'
    if any(x in txt for x in ['energy','oil','정유','가스','s-oil','sk이노베이션']): return 'energy'
    if any(x in txt for x in ['건설','조선','중공업','기계','산업']): return 'industrials'
    if any(x in txt for x in ['유통','식품','소비','retail','consumer']): return 'consumer'
    return 'general'

def theme_map():
    out={}
    for path in ('/tmp/market_context_latest.json','/tmp/recommendation_market_context_latest.json','/tmp/next_trade_issue_context_latest.json','/tmp/market_shock_mover_scout_latest.json'):
        packet=load(path, {})
        themes=[]
        if isinstance(packet.get('themes'), dict): themes += list(packet.get('themes').values())
        if isinstance(packet.get('impact_map'), dict):
            for market in packet.get('impact_map').values():
                if isinstance(market, dict): themes += list(market.values())
        if isinstance(packet.get('issues'), list): themes += packet.get('issues')
        if isinstance(packet.get('theme_spillovers'), list): themes += packet.get('theme_spillovers')
        for t in themes:
            if not isinstance(t, dict): continue
            label=t.get('label') or t.get('theme') or t.get('theme_hint') or t.get('issue_id') or 'theme'
            score=num(t.get('impact_score') or t.get('score'), 0.0)
            syms=t.get('affected_symbols') or t.get('source_symbols') or t.get('mentioned_symbols') or []
            for sym in syms:
                if sym:
                    out.setdefault(str(sym).upper(), []).append({'theme': str(t.get('theme') or t.get('theme_hint') or label), 'label': str(label), 'impact_score': round(score,2)})
    return out

def style_bucket(style):
    style=str(style or 'unknown')
    if style in AGGRESSIVE_STYLES: return 'aggressive_style'
    if style in SAFE_STYLES: return 'defensive_quality_style'
    if 'reversion' in style or 'range' in style: return 'mean_reversion_style'
    return style or 'unknown_style'

def apply_portfolio_construction(items, theme_by_symbol):
    sector_counts=Counter(sector_hint(x.get('symbol'), x.get('name')) for x in items)
    dominant_style_counts=Counter((max((x.get('fund_styles') or {'unknown':1}).items(), key=lambda kv: kv[1])[0] if (x.get('fund_styles') or {}) else 'unknown') for x in items)
    theme_counts=Counter()
    fund_counts=Counter()
    for x in items:
        sym=str(x.get('symbol') or '').upper()
        for t in theme_by_symbol.get(sym, [])[:3]: theme_counts[t.get('theme') or t.get('label') or 'theme'] += 1
        for ids in (x.get('committee_funds') or {}).values():
            for fid in ids: fund_counts[fid] += 1
    for x in items:
        sym=str(x.get('symbol') or '').upper()
        sec=sector_hint(sym, x.get('name'))
        styles=x.get('fund_styles') or {}
        dom_style=max(styles.items(), key=lambda kv: kv[1])[0] if styles else 'unknown'
        themes=theme_by_symbol.get(sym, [])[:4]
        repeated_funds=sorted({fid for ids in (x.get('committee_funds') or {}).values() for fid in ids if fund_counts[fid] >= 3})
        sector_pen=max(0, sector_counts[sec]-3)*2.0
        style_pen=max(0, dominant_style_counts[dom_style]-3)*1.5
        theme_pen=sum(max(0, theme_counts[t.get('theme') or t.get('label') or 'theme']-3)*1.25 for t in themes)
        fund_pen=min(6.0, len(repeated_funds)*1.2)
        concentration_penalty=round(min(18.0, sector_pen + style_pen + theme_pen + fund_pen), 2)
        diversification_bonus=0.0
        if sector_counts[sec] <= 2: diversification_bonus += 1.5
        if dominant_style_counts[dom_style] <= 2: diversification_bonus += 1.0
        if len(x.get('strong_committees') or []) >= 3: diversification_bonus += 2.0
        diversification_bonus=round(min(6.0, diversification_bonus),2)
        net=round(concentration_penalty - diversification_bonus, 2)
        x['portfolio_construction']={
            'sector': sec,
            'dominant_style': dom_style,
            'style_bucket': style_bucket(dom_style),
            'themes': themes,
            'sector_candidate_count': sector_counts[sec],
            'dominant_style_candidate_count': dominant_style_counts[dom_style],
            'repeated_committee_funds': repeated_funds[:8],
            'concentration_penalty': concentration_penalty,
            'diversification_bonus': diversification_bonus,
            'net_portfolio_penalty': net,
            'policy': 'portfolio-aware final selection penalizes crowded sector/theme/style/fund overlap but does not override audit/symbol/disclosure gates',
        }
        x['portfolio_overlap_penalty']=round(num(x.get('portfolio_overlap_penalty'),0)+net,2)
        x['portfolio_diversification_bonus']=diversification_bonus
        x['committee_universe_score']=round(num(x.get('committee_universe_score'),0)-net,2)
    return {
        'sector_counts': dict(sector_counts),
        'dominant_style_counts': dict(dominant_style_counts),
        'theme_counts': dict(theme_counts),
        'crowded_sectors': {k:v for k,v in sector_counts.items() if v>=4},
        'crowded_styles': {k:v for k,v in dominant_style_counts.items() if v>=4},
        'crowded_themes': {k:v for k,v in theme_counts.items() if v>=4},
    }

def main():
    perf=load('/tmp/fund_performance_evaluator_latest.json')
    rec=load('/tmp/fund_recommendation_consensus_latest.json')
    funds={fund_id(f):f for f in (perf.get('evaluations') or []) if fund_id(f)}
    fund_scores={fid:fund_sleeve_scores(f) for fid,f in funds.items()}
    theme_by_symbol=theme_map()
    items=[]
    for row in rec.get('items') or []:
        sym=row.get('symbol')
        if not sym: continue
        participants=list(dict.fromkeys(row.get('participating_funds') or [d.get('fund_id') for d in row.get('fund_details') or [] if d.get('fund_id')]))
        vector={k:0.0 for k in ('aggressive','conservative','balanced','regime','evidence')}
        committee_funds={k:[] for k in vector}
        style_counts=collections.Counter(row.get('fund_styles') or {})
        for fid in participants:
            fs=fund_scores.get(fid) or {}
            f=funds.get(fid) or {}
            base=max(0.2, num(f.get('recommendation_overlay_weight'), 1.0))
            for k in vector:
                add=num(fs.get(k), 0.0) * base
                vector[k]+=add
                if add >= 20:
                    committee_funds[k].append(fid)
        denom=max(1, len(participants))
        vector={k:round(v/denom, 2) for k,v in vector.items()}
        strong=[k for k,v in vector.items() if v >= 55]
        weak=[k for k,v in vector.items() if v < 25]
        intersection_bonus=round(max(0, len(strong)-1)*5.0, 2)
        dominant_style_share=0.0
        if style_counts:
            total=sum(style_counts.values()) or 1
            dominant_style_share=max(style_counts.values())/total
        portfolio_overlap_penalty=round(max(0.0, dominant_style_share-0.60)*18.0, 2)
        raw=row.get('weighted_score') or 0
        committee_score=round(num(raw) + sum(vector.values())*0.10 + intersection_bonus - portfolio_overlap_penalty, 2)
        item={
            'symbol': sym,
            'name': row.get('name'),
            'market': row.get('market'),
            'asof_date': row.get('asof_date') or rec.get('asof_date'),
            'committee_support_vector': vector,
            'committee_support_kind': support_kind(vector),
            'strong_committees': strong,
            'weak_committees': weak,
            'committee_funds': {k:v[:6] for k,v in committee_funds.items()},
            'committee_universe_score': committee_score,
            'base_fund_weighted_score': row.get('weighted_score'),
            'intersection_bonus': intersection_bonus,
            'portfolio_overlap_penalty': portfolio_overlap_penalty,
            'dominant_style_share_pct': round(dominant_style_share*100, 2),
            'supporting_fund_count': row.get('supporting_fund_count'),
            'buy_fund_count': row.get('buy_fund_count'),
            'holding_fund_count': row.get('holding_fund_count'),
            'fund_styles': row.get('fund_styles') or row.get('supporting_fund_styles') or {},
            'source_row': {'support_type': row.get('support_type'), 'support_breadth_score': row.get('support_breadth_score'), 'risk_capped_funds': row.get('risk_capped_funds') or []},
            'candidate_generation': 'committee_support_vector_from_fund_evidence_graph',
            'policy': 'multi-source fund evidence graph; committee vector seeds recommendation universe, but audit/symbol/disclosure gates still decide buckets',
        }
        items.append(item)
    portfolio_summary=apply_portfolio_construction(items, theme_by_symbol)
    items=sorted(items, key=lambda x:(x['committee_universe_score'], len(x['strong_committees']), x.get('buy_fund_count') or 0), reverse=True)
    packet={
        'run_at': datetime.now(timezone.utc).isoformat(),
        'mode': 'committee_fund_universe',
        'real_trading': False,
        'authority': 'paper_only_committee_specific_fund_universe_no_orders',
        'candidate_generation_policy': 'multi_source_candidate_generation_to_evidence_graph_to_committee_specific_buckets_to_portfolio_aware_selection',
        'source': {'fund_recommendation_consensus_run_at': rec.get('run_at'), 'fund_performance_run_at': perf.get('run_at')},
        'summary': {'item_count': len(items), 'top_symbols': [x['symbol'] for x in items[:10]], 'kind_counts': dict(collections.Counter(x['committee_support_kind'] for x in items)), 'portfolio': portfolio_summary},
        'items': items,
        'next_actions': ['Use committee_support_vector as the primary fund-led universe seed; keep symbol edge/audit/disclosure gates strict.', 'Use portfolio_construction.net_portfolio_penalty to reduce crowded sector/theme/style/fund overlap in final selection.'],
    }
    attach_contract(packet, 'committee_fund_universe_agent', status='ok', outputs={'item_count':len(items)}, metrics=packet['summary'], warnings=[], next_actions=packet['next_actions'])
    write_json(OUT, packet); write_json(STATIC, packet)
    print(json.dumps(packet, ensure_ascii=False, indent=2))
if __name__ == '__main__': main()
