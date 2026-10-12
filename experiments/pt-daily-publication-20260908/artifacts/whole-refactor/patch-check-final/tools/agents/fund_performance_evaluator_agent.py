#!/usr/bin/env python3
from __future__ import annotations
import json,sys,collections
from datetime import datetime, timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from tools.agents.lib.agent_contract import attach_contract
from tools.agents.lib.runtime import read_json, write_json_and_static

def fund_age_days(f):
    try:
        return int(float(f.get('age_days') or 0))
    except Exception:
        return 0

def is_ranking_eligible(f):
    return bool(f.get('admission_eligible'))

def has_admission_evidence(f):
    return (f.get('admission_status') or '') not in ('no_admission_evidence', 'missing_admission_replay')

RESEARCH_ZERO_AUTHORITY = {
    'ranking': 'none',
    'recommendation': 'none',
    'promotion': 'none',
    'allocation': 'none',
    'committee_approval': 'none',
    'order': 'none',
}

def apply_research_authority_boundary(row):
    """Keep blocked funds measurable without letting them affect any decision lane."""
    row['research_only'] = True
    row['ranking_eligible'] = False
    row['recommendation_overlay_weight'] = 0.0
    row['authority'] = dict(RESEARCH_ZERO_AUTHORITY)
    row['authority_policy'] = 'zero_authority_research_lane_no_ranking_recommendation_promotion_allocation_committee_or_order_effect'
    return row

def research_evaluation_is_isolated(row):
    authority = row.get('authority') or {}
    return (
        row.get('research_only') is True
        and row.get('ranking_eligible') is False
        and float(row.get('recommendation_overlay_weight') or 0.0) == 0.0
        and all(authority.get(key) == 'none' for key in RESEARCH_ZERO_AUTHORITY)
    )

def monthly_return_concentration(f):
    history = f.get('history') or []
    if not isinstance(history, list) or len(history) < 40:
        return None
    last_by_month = {}
    for row in history:
        if isinstance(row, dict) and row.get('date') and row.get('equity') is not None:
            last_by_month[str(row['date'])[:7]] = row
    prev = None
    returns = []
    for month in sorted(last_by_month):
        equity = _num(last_by_month[month].get('equity'), None)
        if equity is None or equity <= 0:
            continue
        if prev is not None and prev > 0:
            returns.append({'month': month, 'return_pct': round((equity / prev - 1) * 100, 2), 'equity': round(equity, 2)})
        prev = equity
    positive = [max(0.0, r['return_pct']) for r in returns]
    total_positive = sum(positive)
    max_positive = max(positive) if positive else 0.0
    max_row = returns[positive.index(max_positive)] if positive and max_positive in positive else None
    return {
        'month_count': len(returns),
        'top_month': max_row,
        'top_month_positive_share_pct': round(max_positive / total_positive * 100, 2) if total_positive else None,
        'months': returns[-36:],
    }

def performance_anomaly_profile(f, components):
    ret = _num(f.get('return_pct'), 0.0)
    mdd = abs(_num(f.get('mdd_pct'), 0.0))
    age = max(_num(f.get('age_days'), 0.0), 1.0)
    trades = _num(f.get('trade_count'), 0.0)
    events_per_day = trades / age
    concentration = monthly_return_concentration(f)
    flags = []
    validation_flags = []
    impossible_feasibility = bool(f.get('execution_capacity_breach') or f.get('cash_or_position_integrity_error'))
    if impossible_feasibility:
        flags.append('execution_feasibility_breach')
        validation_flags.append('execution_feasibility_quarantine')
    if ret >= 500:
        flags.append('extreme_raw_return')
        validation_flags.append('extreme_raw_return_requires_cutoff_replay')
    if ret >= 300 and mdd <= 3:
        flags.append('very_smooth_high_return')
        validation_flags.append('smooth_high_return_requires_mdd_review')
    if events_per_day >= 2.5:
        flags.append('high_paper_trade_events')
        validation_flags.append('execution_feasibility_review')
    top_share = (concentration or {}).get('top_month_positive_share_pct')
    top_ret = (((concentration or {}).get('top_month') or {}).get('return_pct'))
    if top_share is not None and (top_share >= 25 or (top_ret is not None and top_ret >= 50)):
        flags.append('monthly_return_concentration')
        validation_flags.append('monthly_concentration_review')
    validation_score = 0.0
    if ret >= 500:
        validation_score += min(14.0, 5.0 + ret / 1500.0)
    if ret >= 300 and mdd <= 3:
        validation_score += 4.0
    if top_share is not None and (top_share >= 25 or (top_ret is not None and top_ret >= 50)):
        validation_score += 5.0
    if events_per_day >= 2.5:
        validation_score += min(3.0, max(0.0, events_per_day - 2.0))
    status = 'quarantine' if impossible_feasibility else ('pending_validation' if validation_score >= 8 else ('watch' if validation_score >= 4 else 'normal'))
    overlay_weight = 0.0 if status == 'quarantine' else (0.60 if status == 'pending_validation' else (0.85 if status == 'watch' else 1.0))
    return {
        'status': status,
        'flags': flags,
        'validation_flags': validation_flags,
        'validation_score': round(validation_score, 2),
        'quality_penalty': 40.0 if status == 'quarantine' else (3.0 if status == 'pending_validation' else (1.5 if status == 'watch' else 0.0)),
        'recommendation_overlay_weight': overlay_weight,
        'aggressive_committee_candidate': bool(status != 'quarantine' and ret >= 300 and mdd <= 15),
        'paper_trade_events_per_day': round(events_per_day, 3),
        'turnover_per_day': round(events_per_day, 3),
        'monthly_return_concentration': concentration,
        'policy': 'High return is not a defect. Extreme/high-turnover returns are alpha evidence with execution-risk labels; pending validation keeps a meaningful 0.60 recommendation voice, and quarantine is reserved for explicit execution-capacity, cash, or position-integrity breaches.',
    }

def load(p):
    try: return read_json(p)
    except Exception: return {}

def strategy_profile(f):
    allowed=set(f.get('allowed_strategy_roles') or [])
    mix={str(k):int(v or 0) for k,v in (f.get('strategy_mix') or {}).items()}
    pnl_by_role={}
    holding_count_by_role={}
    issue_mix={}
    issue_pnl_by_action={}
    for h in f.get('holdings') or []:
        role=h.get('strategy_role') or 'unknown'
        holding_count_by_role[role]=holding_count_by_role.get(role,0)+1
        pnl_by_role[role]=round(pnl_by_role.get(role,0.0)+float(h.get('unrealized_pnl') or 0),2)
        issue=(h.get('issue_context') or {})
        action=issue.get('action') or 'none'
        if issue:
            issue_mix[action]=issue_mix.get(action,0)+1
            issue_pnl_by_action[action]=round(issue_pnl_by_action.get(action,0.0)+float(h.get('unrealized_pnl') or 0),2)
        if not allowed:
            allowed.update(h.get('allowed_strategy_roles') or [])
    total=sum(mix.values())
    aligned=sum(v for k,v in mix.items() if k in allowed) if allowed else 0
    alignment_pct=round(aligned/total*100,2) if total else None
    dominant_role=max(mix.items(), key=lambda kv: kv[1])[0] if mix else None
    dominant_role_share_pct=round(max(mix.values())/total*100,2) if total else None
    positive_roles=sorted([{'strategy_role':k,'unrealized_pnl':v} for k,v in pnl_by_role.items() if v>0], key=lambda x:x['unrealized_pnl'], reverse=True)
    negative_roles=sorted([{'strategy_role':k,'unrealized_pnl':v} for k,v in pnl_by_role.items() if v<0], key=lambda x:x['unrealized_pnl'])
    return {
        'allowed_strategy_roles': sorted(allowed),
        'strategy_mix': mix,
        'strategy_role_count': len(mix),
        'alignment_pct': alignment_pct,
        'dominant_role': dominant_role,
        'dominant_role_share_pct': dominant_role_share_pct,
        'holding_count_by_role': holding_count_by_role,
        'unrealized_pnl_by_role': pnl_by_role,
        'top_positive_roles': positive_roles[:3],
        'top_negative_roles': negative_roles[:3],
        'issue_context_mix': issue_mix,
        'unrealized_pnl_by_issue_action': issue_pnl_by_action,
    }

def quality_components(f, profile=None):
    profile = profile or strategy_profile(f)
    ret=float(f.get('return_pct') or 0); mdd=abs(float(f.get('mdd_pct') or 0)); age=float(f.get('age_days') or 0); trades=float(f.get('trade_count') or 0)
    turnover = trades / max(age, 1.0)
    capped_return = max(-40.0, min(ret, 25.0))
    recent_return_cap_penalty = min(0.0, capped_return - ret)
    stability_penalty = mdd * 0.85
    survival_bonus = 0.0
    if age >= 90 and mdd <= 12.0 and ret >= -3.0:
        survival_bonus = min(7.0, (age - 60.0) / 30.0)
    elif age >= 60 and mdd <= 8.0 and ret >= 0.0:
        survival_bonus = min(3.0, (age - 45.0) / 30.0)
    base = capped_return - stability_penalty + survival_bonus
    base += min(age,120)*0.015
    alignment = profile.get('alignment_pct')
    if alignment is not None:
        base += max(-5.0, min(4.0, (alignment - 75.0) / 8.0))
    role_count = int(profile.get('strategy_role_count') or 0)
    if role_count >= 2:
        base += min(2.0, (role_count - 1) * 0.6)
    dominant_share = profile.get('dominant_role_share_pct')
    if dominant_share is not None and dominant_share > 85 and role_count > 1:
        base -= 1.0
    pre_anomaly = round(base, 2)
    components = {
        'longevity_adjusted_quality_score': pre_anomaly,
        'survival_bonus': round(survival_bonus, 2),
        'stability_penalty': round(stability_penalty, 2),
        'recent_return_capped_pct': round(capped_return, 2),
        'recent_return_cap_penalty': round(recent_return_cap_penalty, 2),
        'turnover_per_day': round(turnover, 3),
        'paper_trade_events_per_day': round(turnover, 3),
        'longevity_quality_policy': 'return contribution capped at 25pct; survival bonus requires acceptable drawdown; paper trade events/day is monitored by risk guardian instead of directly reducing fund quality',
    }
    validation_profile = performance_anomaly_profile(f, components)
    if validation_profile.get('status') == 'quarantine':
        base = min(base, -5.0)
    components.update({
        'pre_validation_quality_score': pre_anomaly,
        'pre_anomaly_quality_score': pre_anomaly,
        'longevity_adjusted_quality_score': round(base, 2),
        'fund_validation_profile': validation_profile,
        'fund_performance_anomaly': validation_profile,
        'recommendation_overlay_weight': validation_profile.get('recommendation_overlay_weight', 1.0),
    })
    return components

def score(f, profile=None):
    return quality_components(f, profile).get('longevity_adjusted_quality_score', 0.0)

def issue_action_from_context(issue):
    return (issue or {}).get('action') or 'none'

def add_issue_strategy_bucket(buckets, key, *, fund_id=None, symbol=None, side=None, pnl=0.0, unrealized_pnl=0.0):
    entry=buckets.setdefault(key, {
        'fund_count_set': set(),
        'symbol_count_set': set(),
        'holding_count': 0,
        'trade_count': 0,
        'buy_count': 0,
        'sell_count': 0,
        'realized_pnl_sum': 0.0,
        'unrealized_pnl_sum': 0.0,
    })
    if fund_id is not None:
        entry['fund_count_set'].add(str(fund_id))
    if symbol:
        entry['symbol_count_set'].add(str(symbol))
    if side == 'holding':
        entry['holding_count'] += 1
        entry['unrealized_pnl_sum'] += float(unrealized_pnl or 0)
    elif side:
        entry['trade_count'] += 1
        if side == 'buy':
            entry['buy_count'] += 1
        if side == 'sell':
            entry['sell_count'] += 1
            entry['realized_pnl_sum'] += float(pnl or 0)

def finalize_issue_strategy_buckets(buckets):
    rows=[]
    for key, entry in buckets.items():
        issue_action, strategy_role, fund_style = key
        row={
            'issue_action': issue_action,
            'strategy_role': strategy_role,
            'fund_style': fund_style,
            'fund_count': len(entry.pop('fund_count_set')),
            'symbol_count': len(entry.pop('symbol_count_set')),
            'holding_count': entry['holding_count'],
            'trade_count': entry['trade_count'],
            'buy_count': entry['buy_count'],
            'sell_count': entry['sell_count'],
            'realized_pnl_sum': round(entry['realized_pnl_sum'], 2),
            'unrealized_pnl_sum': round(entry['unrealized_pnl_sum'], 2),
        }
        row['total_pnl_observed'] = round(row['realized_pnl_sum'] + row['unrealized_pnl_sum'], 2)
        row['avg_realized_pnl_per_sell'] = round(row['realized_pnl_sum'] / row['sell_count'], 2) if row['sell_count'] else None
        row['avg_unrealized_pnl_per_holding'] = round(row['unrealized_pnl_sum'] / row['holding_count'], 2) if row['holding_count'] else None
        if row['sell_count'] < 5 and row['holding_count'] < 5:
            row['evidence_tier'] = 'thin_sample'
        elif row['total_pnl_observed'] > 0:
            row['evidence_tier'] = 'positive_observed'
        elif row['total_pnl_observed'] < 0:
            row['evidence_tier'] = 'negative_observed'
        else:
            row['evidence_tier'] = 'mixed_or_flat'
        rows.append(row)
    return sorted(rows, key=lambda x:(x['evidence_tier'] == 'positive_observed', x['total_pnl_observed'], x['sell_count'] + x['holding_count']), reverse=True)

def issue_strategy_outcomes(funds, trade_packet, min_age=0):
    buckets={}
    eligible_fund_ids={f.get('id') for f in funds if is_ranking_eligible(f)}
    for f in funds:
        if f.get('id') not in eligible_fund_ids:
            continue
        fund_id=f.get('id')
        fund_style=f.get('style') or 'unknown'
        for h in f.get('holdings') or []:
            issue=h.get('issue_context') or {}
            if not issue:
                continue
            key=(issue_action_from_context(issue), h.get('strategy_role') or 'unknown', fund_style)
            add_issue_strategy_bucket(
                buckets,
                key,
                fund_id=fund_id,
                symbol=h.get('symbol'),
                side='holding',
                unrealized_pnl=h.get('unrealized_pnl'),
            )
    for tr in (trade_packet.get('items') or trade_packet.get('trades') or []):
        issue=tr.get('issue_context') or {}
        if not issue or tr.get('fund_id') not in eligible_fund_ids:
            continue
        key=(issue_action_from_context(issue), tr.get('strategy_role') or 'unknown', tr.get('fund_style') or 'unknown')
        add_issue_strategy_bucket(
            buckets,
            key,
            fund_id=tr.get('fund_id'),
            symbol=tr.get('symbol'),
            side=tr.get('side'),
            pnl=tr.get('pnl'),
        )
    return finalize_issue_strategy_buckets(buckets)


def _num(value, default=0.0):
    try:
        return float(value)
    except Exception:
        return default

def _daily_context_tokens(value):
    ctx=value or {}
    tokens=[]
    for key in ("notes", "issue_keywords"):
        for item in ctx.get(key) or []:
            if item is not None:
                tokens.append(str(item))
    coverage=ctx.get("coverage_level")
    if coverage:
        tokens.append(f"coverage:{coverage}")
    complete=ctx.get("context_complete")
    if complete is not None:
        tokens.append(f"context_complete:{bool(complete)}")
    return tokens

def _bump_bucket(buckets, key, fund_id, *, symbol=None, trade=None, retired_event=None):
    entry=buckets.setdefault(key, {"key": key, "fund_ids": set(), "symbols": set(), "trade_count": 0, "sell_count": 0, "pnl_sum": 0.0, "loss_count": 0, "context_tokens": collections.Counter(), "max_parent_return_pct": None, "max_parent_mdd_pct": None, "retired_count": 0})
    if fund_id:
        entry["fund_ids"].add(str(fund_id))
    if symbol:
        entry["symbols"].add(str(symbol))
    if retired_event:
        entry["retired_count"] += 1
        pret=_num(retired_event.get("parent_return_pct"), None)
        pmdd=_num(retired_event.get("parent_mdd_pct"), None)
        if pret is not None:
            cur=entry.get("max_parent_return_pct")
            entry["max_parent_return_pct"] = pret if cur is None else max(cur, pret)
        if pmdd is not None:
            cur=entry.get("max_parent_mdd_pct")
            entry["max_parent_mdd_pct"] = pmdd if cur is None else max(cur, pmdd)
    if trade:
        entry["trade_count"] += 1
        if trade.get("side") == "sell":
            entry["sell_count"] += 1
            pnl=_num(trade.get("pnl"), 0.0)
            entry["pnl_sum"] += pnl
            if pnl < 0:
                entry["loss_count"] += 1
        for tok in _daily_context_tokens(trade.get("daily_market_context_parameter")):
            entry["context_tokens"][tok] += 1
        fx=_num(trade.get("fx_rate"), None)
        if fx is not None:
            if fx >= 1350:
                entry["context_tokens"]["fx:usdkrw_high"] += 1
            elif fx <= 1250:
                entry["context_tokens"]["fx:usdkrw_low"] += 1

def _finalize_failure_buckets(buckets):
    rows=[]
    for entry in buckets.values():
        sell_count=int(entry.get("sell_count") or 0)
        loss_count=int(entry.get("loss_count") or 0)
        pnl_sum=round(float(entry.get("pnl_sum") or 0), 2)
        loss_rate=round(loss_count / sell_count * 100, 2) if sell_count else None
        severity=0.0
        if (entry.get("max_parent_return_pct") or 0) >= 50:
            severity += min(4.0, float(entry.get("max_parent_return_pct") or 0) / 100.0)
        if sell_count >= 3:
            severity += min(3.0, loss_count / max(sell_count, 1) * 3.0)
        if pnl_sum < 0:
            severity += min(3.0, abs(pnl_sum) / 100000.0)
        if (entry.get("max_parent_mdd_pct") or 0) >= 8:
            severity += 1.5
        if severity < 2.0:
            continue
        rows.append({"bucket": entry.get("key"), "fund_count": len(entry.get("fund_ids") or []), "retired_count": int(entry.get("retired_count") or 0), "symbol_count": len(entry.get("symbols") or []), "sample_symbols": sorted(entry.get("symbols") or [])[:8], "sell_count": sell_count, "loss_count": loss_count, "loss_rate_pct": loss_rate, "realized_pnl_sum": pnl_sum, "max_parent_return_pct": round(entry.get("max_parent_return_pct"), 2) if entry.get("max_parent_return_pct") is not None else None, "max_parent_mdd_pct": round(entry.get("max_parent_mdd_pct"), 2) if entry.get("max_parent_mdd_pct") is not None else None, "top_context_tokens": dict((entry.get("context_tokens") or collections.Counter()).most_common(8)), "risk_multiplier": 0.65 if severity >= 5.0 else 0.8, "severity_score": round(severity, 2), "policy": "paper_only_failure_regime_context_caps_consensus_weight_never_increases_trade_eligibility"})
    return sorted(rows, key=lambda x:(x["severity_score"], x["sell_count"], x["max_parent_return_pct"] or 0), reverse=True)

def high_return_failure_regimes(funds, replay_packet):
    """Find retired/high-return paper-fund regimes that later showed deterioration."""
    trades=replay_packet.get("trades") or []
    events=replay_packet.get("evolution_events") or []
    fund_by_id={f.get("id"): f for f in funds if f.get("id")}
    retired_high={}
    for ev in events:
        retired=set(ev.get("retired") or [])
        for pr in ev.get("parent_roles") or []:
            parent_id=pr.get("parent_id")
            if parent_id in retired and _num(pr.get("parent_return_pct"), 0.0) >= 40:
                event=dict(pr)
                event["date"]=ev.get("date")
                retired_high[parent_id]=event
    for f in funds:
        fid=f.get("id")
        if f.get("status") == "retired" and _num(f.get("return_pct"), 0.0) >= 40:
            retired_high.setdefault(fid, {"parent_id": fid, "parent_style": f.get("style"), "parent_return_pct": f.get("return_pct"), "parent_mdd_pct": f.get("mdd_pct")})
    buckets={}
    retired_ids=set(retired_high)
    for ev in retired_high.values():
        fid=ev.get("parent_id")
        style=ev.get("parent_style") or (fund_by_id.get(fid) or {}).get("style") or "unknown"
        _bump_bucket(buckets, f"style:{style}", fid, retired_event=ev)
    risk_context_tokens={"risk_off", "weak_breadth_context", "fx_pressure_context", "시장폭 악화", "원달러 환율 상승", "코스닥 약세"}
    for tr in trades:
        fid=tr.get("fund_id")
        if fid not in retired_ids:
            continue
        style=tr.get("fund_style") or (fund_by_id.get(fid) or {}).get("style") or "unknown"
        role=tr.get("strategy_role") or "unknown"
        symbol=tr.get("symbol")
        event=retired_high.get(fid) or {}
        sell_event=event if tr.get("side") == "sell" else None
        _bump_bucket(buckets, f"style:{style}", fid, symbol=symbol, trade=tr)
        _bump_bucket(buckets, f"style_role:{style}|{role}", fid, symbol=symbol, trade=tr, retired_event=sell_event)
        if symbol:
            _bump_bucket(buckets, f"symbol:{symbol}", fid, symbol=symbol, trade=tr, retired_event=sell_event)
        for tok in _daily_context_tokens(tr.get("daily_market_context_parameter")):
            if tok in risk_context_tokens or tok.startswith("fx:"):
                _bump_bucket(buckets, f"context:{tok}", fid, symbol=symbol, trade=tr, retired_event=sell_event)
    cohorts=_finalize_failure_buckets(buckets)
    return {"source": "paper_fund_price_replay.evolution_events + paper sell trades", "policy": "paper/historical only; risk context and score cap only; never creates order authority", "high_return_threshold_pct": 40, "retired_high_return_fund_count": len(retired_high), "cohorts": cohorts[:40], "top_cohorts": cohorts[:10]}

def main():
    reg=load('/tmp/fund_registry_latest.json'); formal_funds=reg.get('funds') or []
    research_funds=reg.get('validating_funds') or []
    formal_ids={f.get('id') for f in formal_funds if f.get('id')}
    research_funds=[f for f in research_funds if f.get('id') not in formal_ids]
    funds=formal_funds + research_funds
    hidden_no_admission_count=len(research_funds)
    trade_packet=load('/tmp/fund_trade_history_latest.json')
    replay_packet=load('/tmp/paper_fund_price_replay_latest.json')
    if not trade_packet:
        trade_packet=replay_packet
    replay_standings_by_id={r.get('id'): r for r in replay_packet.get('standings') or [] if isinstance(r, dict) and r.get('id')}
    rows=[]
    role_quality={}
    style_role_quality={}
    issue_action_quality={}
    issue_strategy_rows=issue_strategy_outcomes(formal_funds, trade_packet, 0)
    for f in funds:
        r=dict(f)
        profile=strategy_profile(r)
        ranking_eligible=is_ranking_eligible(r)
        r['strategy_effectiveness']=profile
        quality=quality_components(r, profile)
        r.update(quality)
        duplicate_penalty=float(r.get('duplicate_quality_penalty') or 0.0)
        if duplicate_penalty:
            r['pre_duplicate_quality_score']=r['longevity_adjusted_quality_score']
            r['longevity_adjusted_quality_score']=round(float(r['longevity_adjusted_quality_score'])-duplicate_penalty,2)
            r['duplicate_validation_label']='duplicate_shadow'
            r['duplicate_validation_reason']='same_style_same_holdings_similar_role_mix_representative_already_selected'
            r['recommendation_overlay_weight']=round(float(r.get('recommendation_overlay_weight') if r.get('recommendation_overlay_weight') is not None else 1.0)*float(r.get('duplicate_overlay_multiplier') or 0.2),3)
        r['fund_quality_score']=r['longevity_adjusted_quality_score']
        replay_row=replay_standings_by_id.get(r.get('id')) or {}
        replay_quality=replay_row.get('quality_after_duplicate_penalty')
        if replay_quality is not None:
            try:
                replay_quality=round(float(replay_quality), 2)
                replay_pre_duplicate=replay_row.get('longevity_adjusted_quality_score')
                r['pre_evaluator_quality_score']=r.get('longevity_adjusted_quality_score')
                r['quality_after_duplicate_penalty']=replay_quality
                if replay_pre_duplicate is not None:
                    r['pre_duplicate_quality_score']=round(float(replay_pre_duplicate), 2)
                r['longevity_adjusted_quality_score']=replay_quality
                r['fund_quality_score']=replay_quality
                r['longevity_quality_policy']=replay_packet.get('ranking_policy') or r.get('longevity_quality_policy')
            except (TypeError, ValueError):
                pass
        r['ranking_eligible']=ranking_eligible
        if not f.get('admission_eligible'):
            r['tier']='probation'
            r['tier_reason']='fixed_d3y_admission_evidence_missing'
            r['tier_label']='no_admission'
        else:
            r['tier']='champion' if r['fund_quality_score']>=40 else ('candidate' if r['fund_quality_score']>=10 else ('watch' if r['fund_quality_score']>=0 else 'retire_pressure'))
            if r['tier'] == 'champion' and fund_age_days(r) < 60:
                r['tier_label']='young_champion'
                r['tier_reason']='champion_score_but_age_under_60_parent_clone_probation'
            elif r['tier'] == 'champion' and fund_age_days(r) < 90:
                r['tier_label']='maturing_champion'
                r['tier_reason']='champion_score_but_consensus_age_weight_reduced_until_90d'
            else:
                r['tier_label']=r['tier']
            validation_profile = r.get('fund_validation_profile') or r.get('fund_performance_anomaly') or {}
            if validation_profile.get('status') == 'quarantine':
                r['tier'] = 'quarantine'
                r['tier_label'] = 'quarantine'
                r['tier_reason'] = 'execution_feasibility_breach_requires_replay_repair'
                r['ranking_eligible'] = False
                r['recommendation_overlay_weight'] = 0.0
                r['validation_label'] = 'quarantine'
                r['validation_reason'] = 'execution_capacity_or_position_integrity_breach'
            elif validation_profile.get('status') == 'pending_validation':
                r['validation_label'] = 'pending_validation'
                r['validation_reason'] = 'extreme_or_concentrated_return_requires_cutoff_slippage_execution_review'
            if r.get('duplicate_rank', 1) > 1 and r.get('tier') in ('champion','candidate'):
                r['tier_label']='duplicate_shadow'
                r['tier_reason']='duplicate fund shadowed; representative keeps full recommendation weight'
        if not ranking_eligible:
            apply_research_authority_boundary(r)
        rows.append(r)
        if not r.get('ranking_eligible'):
            continue
        ret=float(r.get('return_pct') or 0)
        for action,count in (profile.get('issue_context_mix') or {}).items():
            ientry=issue_action_quality.setdefault(action, {'fund_count':0,'holding_count':0,'return_sum':0.0,'positive_fund_count':0,'unrealized_pnl_sum':0.0})
            ientry['fund_count'] += 1
            ientry['holding_count'] += int(count or 0)
            ientry['return_sum'] += ret
            ientry['unrealized_pnl_sum'] += float((profile.get('unrealized_pnl_by_issue_action') or {}).get(action) or 0)
            if ret > 0: ientry['positive_fund_count'] += 1
        for role,count in (profile.get('strategy_mix') or {}).items():
            entry=role_quality.setdefault(role, {'fund_count':0,'trade_count':0,'return_sum':0.0,'positive_fund_count':0})
            entry['fund_count'] += 1
            entry['trade_count'] += int(count or 0)
            entry['return_sum'] += ret
            if ret > 0: entry['positive_fund_count'] += 1
            sk=(r.get('style') or 'unknown', role)
            sentry=style_role_quality.setdefault(sk, {'style':r.get('style'),'strategy_role':role,'fund_count':0,'trade_count':0,'return_sum':0.0,'positive_fund_count':0})
            sentry['fund_count'] += 1
            sentry['trade_count'] += int(count or 0)
            sentry['return_sum'] += ret
            if ret > 0: sentry['positive_fund_count'] += 1
    rows=sorted(rows,key=lambda x:(bool(x.get('ranking_eligible')), x.get('longevity_adjusted_quality_score', x.get('fund_quality_score', -999))),reverse=True)
    for entry in role_quality.values():
        entry['avg_return_pct']=round(entry['return_sum']/entry['fund_count'],2) if entry['fund_count'] else None
        entry['positive_rate_pct']=round(entry['positive_fund_count']/entry['fund_count']*100,2) if entry['fund_count'] else None
        entry.pop('return_sum',None)
    style_role_rows=[]
    for entry in style_role_quality.values():
        entry['avg_return_pct']=round(entry['return_sum']/entry['fund_count'],2) if entry['fund_count'] else None
        entry['positive_rate_pct']=round(entry['positive_fund_count']/entry['fund_count']*100,2) if entry['fund_count'] else None
        entry.pop('return_sum',None)
        style_role_rows.append(entry)
    issue_action_rows=[]
    for entry in issue_action_quality.values():
        entry['avg_return_pct']=round(entry['return_sum']/entry['fund_count'],2) if entry['fund_count'] else None
        entry['positive_rate_pct']=round(entry['positive_fund_count']/entry['fund_count']*100,2) if entry['fund_count'] else None
        entry['unrealized_pnl_sum']=round(entry['unrealized_pnl_sum'],2)
        entry.pop('return_sum',None)
        issue_action_rows.append(entry)
    issue_action_rows=sorted(([{'issue_action':k, **v} for k,v in issue_action_quality.items()]), key=lambda x:(x.get('avg_return_pct') if x.get('avg_return_pct') is not None else -999, x.get('holding_count') or 0), reverse=True)
    role_quality_rows=sorted(([{'strategy_role':k, **v} for k,v in role_quality.items()]), key=lambda x:(x.get('avg_return_pct') if x.get('avg_return_pct') is not None else -999, x.get('trade_count') or 0), reverse=True)
    style_role_rows=sorted(style_role_rows, key=lambda x:(x.get('avg_return_pct') if x.get('avg_return_pct') is not None else -999, x.get('trade_count') or 0), reverse=True)
    formal_rows=[r for r in rows if r.get('ranking_eligible')]
    research_rows=[r for r in rows if not r.get('ranking_eligible')]
    research_isolation_ok=all(research_evaluation_is_isolated(r) for r in research_rows)
    failure_regime_model=high_return_failure_regimes(formal_funds, replay_packet)
    warnings=[]
    if rows and not any((r.get('strategy_effectiveness') or {}).get('strategy_mix') for r in rows):
        warnings.append('strategy_mix_missing_from_fund_registry; run updated paper_fund_price_replay_agent')
    if not formal_rows and research_rows:
        warnings.append('formal_fund_league_safety_blocked_research_evaluation_active')
    if research_rows and not research_isolation_ok:
        warnings.append('research_evaluation_authority_boundary_failed')
    near_champions=[
        {
            'fund_id': r.get('id'),
            'style': r.get('style'),
            'tier': r.get('tier'),
            'fund_quality_score': r.get('fund_quality_score'),
            'longevity_adjusted_quality_score': r.get('longevity_adjusted_quality_score'),
            'return_pct': r.get('return_pct'),
            'mdd_pct': r.get('mdd_pct'),
            'age_days': r.get('age_days'),
            'ranking_eligible': r.get('ranking_eligible'),
            'reason': 'near_champion_quality_30_plus_for_threshold_review',
        }
        for r in sorted(rows, key=lambda x: float(x.get('fund_quality_score') or -999), reverse=True)
        if r.get('ranking_eligible') and r.get('tier') != 'champion' and float(r.get('fund_quality_score') or 0) >= 30
    ][:8]
    summary={
        'fund_count':len(formal_rows),
        'formal_evaluation_count':len(formal_rows),
        'research_evaluation_count':len(research_rows),
        'registered_input_count':len(funds),
        'core_operation_status':('normal' if formal_rows else ('safety_blocked_research_active' if research_rows and research_isolation_ok else 'core_output_unavailable')),
        'research_authority_isolation_ok':research_isolation_ok,
        'hidden_non_admitted_fund_count':hidden_no_admission_count,
        'hidden_no_admission_fund_count':hidden_no_admission_count,
        'ranking_eligible_count':sum(1 for r in rows if r.get('ranking_eligible')),
        'admission_eligible_count':sum(1 for r in rows if r.get('admission_eligible')),
        'probation_count':sum(1 for r in rows if r.get('tier')=='probation'),
        'champion_count':sum(1 for r in rows if r.get('tier')=='champion'),
        'candidate_count':sum(1 for r in rows if r.get('tier')=='candidate'),
        'near_champion_count':len(near_champions),
        'near_champions':near_champions,
        'top_fund':formal_rows[0] if formal_rows else None,
        'top_strategy_roles':role_quality_rows[:6],
        'top_style_strategy_pairs':style_role_rows[:6],
        'top_issue_actions':issue_action_rows[:6],
        'top_issue_strategy_pairs':issue_strategy_rows[:8],
        'high_return_failure_regimes':failure_regime_model.get('top_cohorts') or [],
        'validation_flagged_fund_count':sum(1 for r in rows if ((r.get('fund_validation_profile') or r.get('fund_performance_anomaly') or {}).get('status') not in (None, 'normal'))),
        'duplicate_shadow_count':sum(1 for r in rows if int(r.get('duplicate_rank') or 1)>1),
        'duplicate_group_count':len({r.get('duplicate_cluster_id') for r in rows if r.get('duplicate_cluster_id')}),
    }
    packet={
        'run_at':datetime.now(timezone.utc).isoformat(),
        'mode':'fund_performance_evaluator',
        'real_trading':False,
        'authority':'paper_only_fund_quality_gate',
        'ranking_policy':{
            'score':'longevity_adjusted_quality_score',
            'recent_return_cap_pct':25,
            'survival_bonus_requires':'age>=60/90 with acceptable drawdown; paper trade events/day is risk context only',
            'admission_required':True,
            'duplicate_guard':'same style/holdings/role-mix funds keep one representative at full weight; duplicates become shadow-weighted',
            'effect':'only fixed D-3Y admitted funds enter evaluations; replacement_seed/d3y_validating funds are tracked outside the ranked fund league and cannot influence champion/candidate tiers or recommendation overlay',
        },
        'summary':summary,
        'evaluations':formal_rows,
        'research_evaluations':research_rows,
        'research_lane_policy':{
            'purpose':'measure blocked funds so research continues while formal admission evidence is repaired',
            'authority':RESEARCH_ZERO_AUTHORITY,
            'promotion_condition':'only after independent formal D-3Y admission succeeds; research results cannot self-promote',
        },
        'strategy_role_quality':role_quality_rows,
        'style_strategy_role_quality':style_role_rows,
        'issue_action_quality':issue_action_rows,
        'issue_strategy_outcomes':issue_strategy_rows,
        'high_return_failure_regime_model':failure_regime_model,
        'issue_strategy_outcome_model':{
            'source':'fund holdings plus fund trade history',
            'purpose':'Measure which issue actions led funds to choose which strategy roles and how those choices performed.',
            'promotion_policy':'paper evidence only; thin samples cannot upweight live decisions without repeated validation.',
        },
        'warnings':warnings,
        'next_actions':['Favor champion/candidate fund styles; keep retire_pressure funds from influencing recommendations.','Review near_champions when champion_count is zero; keep threshold strict but avoid losing durable high-quality fund evidence.','Use strategy_role_quality to separate fund DNA from tactical strategy roles.','Use issue_strategy_outcomes to learn which issue types should route to trend, breakout, mean-reversion, or defensive roles after enough samples.','Route extreme/concentrated high-return funds to cutoff/slippage validation before promoting them as aggressive committee evidence.'],
    }
    attach_contract(packet,'fund_performance_evaluator_agent',status='degraded' if warnings else 'ok',outputs={'fund_count':len(formal_rows),'research_evaluation_count':len(research_rows),'strategy_role_count':len(role_quality_rows),'issue_strategy_pair_count':len(issue_strategy_rows),'failure_regime_count':len(failure_regime_model.get('cohorts') or [])},metrics=packet['summary'],warnings=warnings,next_actions=packet['next_actions'])
    write_json_and_static('/tmp/fund_performance_evaluator_latest.json', packet)
    print(json.dumps(packet,ensure_ascii=False,indent=2))
if __name__=='__main__': main()
