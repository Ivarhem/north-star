#!/usr/bin/env python3
from __future__ import annotations
import hashlib, json, sys, collections
from datetime import datetime, timezone, timedelta, date
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from tools.agents.lib.agent_contract import attach_contract
from app.database import latest_artifact
from app.symbols import display_name
from tools.agents.lib.runtime import read_json, write_json_and_static

def artifact_key_from_path(path: str | Path) -> str:
    return Path(path).name.removesuffix('.json')

def load(p,d=None):
    try:
        db_payload = latest_artifact(artifact_key_from_path(p))
        if db_payload is not None:
            return db_payload
    except Exception:
        pass
    try: return read_json(p)
    except Exception: return d if d is not None else {}


def consensus_packet_fingerprint(payload):
    clean={key:value for key,value in (payload or {}).items() if not str(key).startswith('_db_')}
    digest=hashlib.sha256(json.dumps(clean, ensure_ascii=False, sort_keys=True).encode('utf-8')).hexdigest()
    return {'run_at':clean.get('run_at'),'sha256':digest}


def consensus_mirror_fingerprints():
    payloads={}
    try:
        payloads['db']=latest_artifact('fund_recommendation_consensus_latest') or {}
    except Exception:
        payloads['db']={}
    for label, path in (
        ('tmp', Path('/tmp/fund_recommendation_consensus_latest.json')),
        ('static', ROOT/'static/fund_recommendation_consensus_latest.json'),
        ('state_latest', ROOT/'state/latest/fund_recommendation_consensus_latest.json'),
    ):
        try:
            payloads[label]=json.loads(path.read_text(encoding='utf-8'))
        except Exception:
            payloads[label]={}
    return {name:consensus_packet_fingerprint(payload) for name,payload in payloads.items()}


def verify_consensus_mirrors(expected_packet):
    expected=consensus_packet_fingerprint(expected_packet)
    fingerprints=consensus_mirror_fingerprints()
    mismatched={name:value for name,value in fingerprints.items() if value != expected}
    if mismatched:
        raise RuntimeError(f'fund recommendation consensus mirror mismatch: {mismatched}')
    return fingerprints


def publish_packet(packet):
    write_json_and_static('/tmp/fund_recommendation_consensus_latest.json', packet)
    return verify_consensus_mirrors(packet)


def fund_age_days(f):
    try:
        return int(float(f.get('age_days') or 0))
    except Exception:
        return 0

def consensus_age_weight(age_days):
    age=int(age_days or 0)
    if age < 30:
        return 0.0, 'below_ranking_age_excluded'
    if age < 60:
        return 0.35, 'young_30_59d_reduced_weight'
    if age < 90:
        return 0.65, 'maturing_60_89d_partial_weight'
    return 1.0, 'mature_full_weight'

def consensus_admission_weight(fund):
    if fund.get('admission_eligible'):
        return 1.0, 'fixed_d3y_admitted'
    status = fund.get('admission_status') or 'not_admitted_fixed_d3y'
    if status == 'young_d3y_evidence':
        return 0.25, 'young_d3y_watch_only_reduced_weight'
    return 0.0, status


FUNDAMENTAL_AUTHORITY_STYLES={'quality','dividend','financial_safety'}


def validation_capped_overlay_weight(fund):
    base=float(fund.get('recommendation_overlay_weight') if fund.get('recommendation_overlay_weight') is not None else ((fund.get('fund_performance_anomaly') or {}).get('recommendation_overlay_weight', 1.0)))
    profile=fund.get('fund_validation_profile') or fund.get('fund_performance_anomaly') or {}
    if profile.get('status') == 'pending_validation':
        return min(base, 0.25), 'pending_validation_cap_0_25'
    return base, 'configured_overlay_weight'


def style_evidence_weight(style, fundamental_factor):
    if style not in FUNDAMENTAL_AUTHORITY_STYLES:
        return 1.0, 'not_fundamental_authority_style'
    factor=fundamental_factor or {}
    metrics=factor.get('metrics') or {}
    scores=factor.get('scores') or {}
    has_evidence=bool(factor.get('enabled')) and bool(
        any(v is not None for v in metrics.values()) or any(float(v or 0) != 0 for v in scores.values())
    )
    if has_evidence:
        return 1.0, 'fundamental_evidence_present'
    return 0.35, 'missing_fundamental_evidence_cap_0_35'

def yday_utc():
    return (datetime.now(timezone.utc).date()-timedelta(days=1)).isoformat()

def trade_date(tr):
    return str(tr.get('date') or tr.get('run_at') or '')[:10]

def parse_date(value):
    try:
        return date.fromisoformat(str(value)[:10])
    except Exception:
        return None

def replay_recommendation_eligible(price, policy):
    policy = policy or {}
    explicit_keys = (
        'recommendation_eligible',
        'fund_recommendation_eligible',
        'recommendation_consensus_eligible',
        'eligible_for_recommendation',
    )
    if any(price.get(k) is True or policy.get(k) is True for k in explicit_keys):
        return True
    if any(price.get(k) is False or policy.get(k) is False for k in explicit_keys):
        return False
    return bool(price.get('replay_complete_through_end_date') and policy.get('context_lag_allowed'))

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
            entry['allocation_cap_multiplier'] = min(entry['allocation_cap_multiplier'], 0.65)
            entry.setdefault('risk_cap_sources', []).append('paper_trade_events_spike')
    for row in risk.get('post_mortems') or []:
        fid=row.get('fund_id')
        if not fid:
            continue
        tags=set(row.get('cause_tags') or [])
        if not tags:
            continue
        entry=guardrails.setdefault(fid, {'issues': [], 'allocation_cap_multiplier': 1.0, 'blocked': False})
        if 'paper_trade_events_spike' in tags:
            entry['allocation_cap_multiplier']=min(entry['allocation_cap_multiplier'], 0.65)
            entry.setdefault('risk_cap_sources', []).append('paper_trade_events_spike_post_mortem')
        if 'early_profit_trap' in tags:
            entry['allocation_cap_multiplier']=min(entry['allocation_cap_multiplier'], 0.75)
            entry.setdefault('risk_cap_sources', []).append('early_profit_trap_post_mortem')
        if tags:
            entry['issues'].append({'issue':'fund_post_mortem_pattern','cause_tags':sorted(tags)[:8],'drawdown_from_peak_pct':row.get('drawdown_from_peak_pct'),'paper_trade_events_per_day':row.get('paper_trade_events_per_day')})
    for fid, entry in guardrails.items():
        entry['allocation_cap_multiplier'] = round(float(entry.get('allocation_cap_multiplier') or 0), 2)
        entry['risk_cap_sources'] = sorted(set(entry.get('risk_cap_sources') or []))
        entry['policy'] = 'paper_only_allocation_cap_not_standalone_signal'
    return guardrails

def _fund_by_id(funds):
    return {f.get('id'): f for f in funds if f.get('id')}

def support_type_for_row(row):
    buy_count=int(row.get('buy_fund_count') or 0)
    holding_count=int(row.get('holding_fund_count') or 0)
    supporting_count=len(row.get('participating_funds') or [])
    style_count=len(row.get('fund_styles') or {})
    weighted=float(row.get('weighted_score') or 0)
    if buy_count >= 2 and style_count >= 2:
        return 'cross_style_consensus'
    if supporting_count >= 3:
        return 'core_consensus'
    if buy_count >= 1 and weighted >= 1.0:
        return 'specialist_conviction'
    if buy_count >= 1:
        return 'tactical_candidate'
    return 'watch_only_candidate'

def support_breadth_score(row):
    supporting_count=len(row.get('participating_funds') or [])
    style_count=len(row.get('fund_styles') or {})
    buy_count=int(row.get('buy_fund_count') or 0)
    holding_count=int(row.get('holding_fund_count') or 0)
    weighted=float(row.get('weighted_score') or 0)
    score=min(100.0, weighted * 12.0 + buy_count * 12.0 + holding_count * 4.0 + supporting_count * 6.0 + style_count * 5.0)
    return round(score, 2)

def best_supporting_fund(row, top_by_id):
    details=list(row.get('fund_details') or [])
    if details:
        best=max(details, key=lambda d: (float(d.get('quality') or 0), float(d.get('score') or 0)))
        return {
            'fund_id': best.get('fund_id'),
            'style': best.get('style'),
            'quality': best.get('quality'),
            'age_days': best.get('age_days'),
            'age_weight': best.get('age_weight'),
            'source': 'recent_buy',
        }
    best_id=None
    best_quality=-1.0
    for fid in row.get('participating_funds') or []:
        quality=float((top_by_id.get(fid) or {}).get('longevity_adjusted_quality_score') or (top_by_id.get(fid) or {}).get('fund_quality_score') or 0)
        if quality > best_quality:
            best_id=fid
            best_quality=quality
    f=top_by_id.get(best_id) or {}
    if not f:
        return None
    return {
        'fund_id': best_id,
        'style': f.get('style'),
        'quality': round(best_quality, 2),
        'age_days': fund_age_days(f),
        'age_weight': row.get('support_age_quality', {}).get('max_age_weight'),
        'source': 'holding',
    }


def failure_regime_index(perf):
    model=(perf.get('high_return_failure_regime_model') or {})
    cohorts=list(model.get('cohorts') or model.get('top_cohorts') or [])
    return {
        'model_policy': model.get('policy'),
        'model_source': model.get('source'),
        'styles': {str(c.get('bucket')).split(':',1)[1]: c for c in cohorts if str(c.get('bucket') or '').startswith('style:')},
        'symbols': {str(c.get('bucket')).split(':',1)[1]: c for c in cohorts if str(c.get('bucket') or '').startswith('symbol:')},
        'contexts': {str(c.get('bucket')).split(':',1)[1]: c for c in cohorts if str(c.get('bucket') or '').startswith('context:')},
        'cohort_count': len(cohorts),
    }

def fund_health_overlay(symbol):
    packet=load('/tmp/fund_health_regime_latest.json',{})
    row=(packet.get('by_symbol') or {}).get(symbol) or {}
    if not row:
        return {'matched': False, 'risk_multiplier': 1.0, 'policy': 'paper_only_health_regime_no_cap'}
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
        'market_context': row.get('market_context') or {},
        'investor_flow': row.get('investor_flow') or {},
        'policy': 'paper_only_fund_health_regime_caps_consensus_weight_never_enables_trade',
        'source': packet.get('mode'),
    }


def benchmark_regime_snapshot(items, primary_benchmark='^KS11'):
    """Collapse per-symbol benchmark copies into one benchmark observation.

    recommendation_market_context intentionally repeats a benchmark value for
    every covered symbol.  Regime authority must therefore be benchmark-based,
    not dependent on row order or universe size.
    """
    by_benchmark=collections.defaultdict(list)
    row_count=0
    for item in items or []:
        benchmark=str(item.get('benchmark') or '').strip()
        value=item.get('benchmark_20d_pct')
        if not benchmark or value is None:
            continue
        try:
            by_benchmark[benchmark].append(float(value))
            row_count += 1
        except (TypeError, ValueError):
            continue
    collapsed={}
    quality_flags=[]
    for benchmark, values in by_benchmark.items():
        ordered=sorted(values)
        midpoint=len(ordered)//2
        median=ordered[midpoint] if len(ordered)%2 else (ordered[midpoint-1]+ordered[midpoint])/2
        collapsed[benchmark]=round(median, 4)
        if ordered[-1]-ordered[0] > 0.05:
            quality_flags.append(f'inconsistent_duplicate_values:{benchmark}')
    selected=primary_benchmark if primary_benchmark in collapsed else None
    if selected is None and collapsed:
        # A missing KR benchmark is a degraded fallback.  Use the most
        # conservative distinct benchmark and never manufacture risk-on.
        selected=min(collapsed, key=collapsed.get)
        quality_flags.append(f'primary_benchmark_missing:{primary_benchmark}')
    return {
        'benchmark': selected,
        'benchmark_20d_pct': collapsed.get(selected) if selected else None,
        'primary_benchmark': primary_benchmark,
        'row_count': row_count,
        'distinct_benchmark_count': len(collapsed),
        'benchmarks': collapsed,
        'quality_flags': sorted(quality_flags),
    }


def current_market_regime_label():
    market = load('/tmp/market_context_latest.json', {})
    summary = market.get('summary') or {}
    tags = set(summary.get('tags') or [])
    try:
        items = load('/tmp/recommendation_market_context_latest.json', {}).get('items') or []
        snapshot = benchmark_regime_snapshot(items)
        benchmark_return = snapshot.get('benchmark_20d_pct')
    except Exception:
        snapshot = {'benchmark':None,'benchmark_20d_pct':None,'quality_flags':['benchmark_snapshot_error']}
        benchmark_return = None
    context={'source':'recommendation_market_context_latest','avg_benchmark_20d_pct':round(benchmark_return,2) if benchmark_return is not None else None,'tags':sorted(tags),**snapshot}
    if benchmark_return is not None:
        if benchmark_return <= -1.0:
            return 'risk_off', context
        if benchmark_return >= 1.0 and not snapshot.get('quality_flags'):
            return 'risk_on', context
    if any('usdkrw_5d_up' == t for t in tags):
        return 'risk_off', {'source':'market_context_tags','tags':sorted(tags)}
    return 'flat_chop', context


def fund_seed_lane(fund, replay_eligible, using_performance_rows):
    if using_performance_rows and not replay_eligible:
        return 'blocked', 'source_replay_not_recommendation_eligible'
    if fund.get('admission_eligible') is True and fund.get('tier') in ('champion','candidate'):
        return 'admitted', 'fixed_d3y_admitted'
    if fund.get('admission_eligible') is False or fund.get('admission_status'):
        return 'watch_only_zero_authority', fund.get('admission_status') or 'not_admitted_fixed_d3y'
    return 'blocked', 'missing_admission_evidence'


def regime_consensus_multiplier(ledger, current_regime):
    proposals = [p for p in (ledger.get('proposal_only_weight_adjustments') or []) if p.get('strategy_family') == 'fund_consensus']
    selected = None
    for proposal in proposals:
        if proposal.get('market_regime_label') == current_regime:
            selected = proposal
            break
    if not selected:
        return {'matched': False, 'multiplier': 1.0, 'current_regime': current_regime, 'policy': 'no_confirmed_regime_weight_adjustment'}
    multiplier = float(selected.get('weight_multiplier') or 1.0)
    if current_regime == 'flat_chop':
        # Flat/chop has positive excess but weak hit rate in current evidence; cap rather than boost.
        multiplier = min(multiplier, 0.95)
    return {'matched': True, 'multiplier': round(multiplier, 3), 'current_regime': current_regime, 'proposal': selected, 'policy': 'proposal_only_regime_weight_applied_to_score_not_trade_eligibility'}


def stale_consensus_haircut(price, context_lag_days, stale_replay):
    multiplier = 1.0
    reasons=[]
    if stale_replay:
        multiplier=min(multiplier, 0.85); reasons.append('stale_replay')
    try:
        lag=float(context_lag_days or 0)
        if lag >= 2:
            multiplier=min(multiplier, 0.9); reasons.append(f'context_lag_days={lag:g}')
    except Exception:
        pass
    try:
        run_at=parse_date(price.get('run_at'))
        latest=parse_date(price.get('latest_replay_date')) or parse_date(price.get('recommendation_asof_date'))
        if run_at and latest and run_at < latest:
            multiplier=min(multiplier, 0.92); reasons.append('price_replay_run_at_before_latest_replay_date')
    except Exception:
        pass
    return {'matched': multiplier < 1.0, 'multiplier': round(multiplier, 3), 'reasons': reasons, 'policy': 'stale_or_lagged_fund_replay_haircuts_consensus_weight_only'}

def failure_regime_overlay(symbol, styles, failure_index, context_tokens=None):
    styles=styles or {}
    context_tokens=set(context_tokens or [])
    matches=[]
    multiplier=1.0
    sym_match=(failure_index.get('symbols') or {}).get(symbol)
    if sym_match:
        matches.append({'match_type':'symbol','bucket':sym_match.get('bucket'),'severity_score':sym_match.get('severity_score'),'risk_multiplier':sym_match.get('risk_multiplier'),'sample_symbols':sym_match.get('sample_symbols')})
        multiplier=min(multiplier, float(sym_match.get('risk_multiplier') or 0.8))
    for tok in sorted(context_tokens):
        c=(failure_index.get('contexts') or {}).get(tok)
        if not c:
            continue
        matches.append({'match_type':'current_context','bucket':c.get('bucket'),'severity_score':c.get('severity_score'),'risk_multiplier':c.get('risk_multiplier'),'top_context_tokens':c.get('top_context_tokens')})
        multiplier=min(multiplier, float(c.get('risk_multiplier') or 0.85))
    for style in styles:
        c=(failure_index.get('styles') or {}).get(style)
        if not c:
            continue
        matches.append({'match_type':'style','bucket':c.get('bucket'),'severity_score':c.get('severity_score'),'risk_multiplier':c.get('risk_multiplier'),'max_parent_return_pct':c.get('max_parent_return_pct'),'top_context_tokens':c.get('top_context_tokens')})
        multiplier=min(multiplier, float(c.get('risk_multiplier') or 0.85))
    return {
        'matched': bool(matches),
        'risk_multiplier': round(multiplier, 2),
        'matches': sorted(matches, key=lambda x:(x.get('severity_score') or 0), reverse=True)[:6],
        'policy': 'paper_only_high_return_failure_regime_context_caps_fund_consensus_weight_never_enables_trade',
        'source': failure_index.get('model_source'),
    }

FUND_OVERLAY_EXPLANATIONS = {
    'macro_regime_overlay': {
        'label': 'Macro regime / rate-FX overlay',
        'description': 'Fed/BOK rates, US yield curve/real yield, and USD/KRW pressure are reflected as fund-consensus risk context.',
        'policy': 'display_and_fund_consensus_context_only_no_order_or_sizing_authority',
    },
    'fundamental_factor_overlay': {
        'label': 'Fundamental factor/style overlay',
        'description': 'Value, quality, GARP, dividend, and financial-safety paper-fund styles reflect PER/PBR/ROE/EV-EBITDA/dividend yield/debt ratio/operating margin/growth.',
        'styles': ['value', 'quality', 'garp', 'dividend', 'financial_safety'],
        'metrics': ['PER', 'PBR', 'ROE', 'EV/EBITDA', 'dividend yield', 'debt ratio', 'operating margin', 'growth'],
        'policy': 'paper_fund_preference_metadata_only_no_standalone_signal',
    },
}


def strategy_role_context_index(perf):
    """Index fund style -> strategy role quality for fund-first learning.

    Strategy evaluation remains observation-only here. These rows explain which
    tactical roles a fund style has historically used well; they must not grant
    buy authority or bypass risk gates.
    """
    by_style={}
    overall=[]
    for row in perf.get('strategy_role_quality') or []:
        if not isinstance(row, dict):
            continue
        overall.append(dict(row))
    for row in perf.get('style_strategy_role_quality') or []:
        if not isinstance(row, dict):
            continue
        style=str(row.get('style') or 'unknown')
        by_style.setdefault(style, []).append(dict(row))
    def sort_rows(rows):
        return sorted(
            rows,
            key=lambda r: (
                float(r.get('avg_return_pct') or -999999),
                float(r.get('positive_rate_pct') or 0),
                int(r.get('trade_count') or 0),
            ),
            reverse=True,
        )
    return {
        'overall': sort_rows(overall),
        'by_style': {style: sort_rows(rows) for style, rows in by_style.items()},
        'policy': 'strategy_role_quality_is_fund_style_context_only_no_recommendation_authority',
    }


def strategy_role_context_for_styles(styles, index, limit=6):
    styles = list((styles or {}).keys()) if isinstance(styles, dict) else list(styles or [])
    picked=[]
    seen=set()
    for style in styles:
        for row in (index.get('by_style') or {}).get(style, [])[:limit]:
            key=(row.get('style'), row.get('strategy_role'))
            if key in seen:
                continue
            seen.add(key); picked.append(row)
            if len(picked) >= limit:
                break
        if len(picked) >= limit:
            break
    if len(picked) < limit:
        for row in index.get('overall') or []:
            key=(row.get('style'), row.get('strategy_role'))
            if key in seen:
                continue
            seen.add(key); picked.append(row)
            if len(picked) >= limit:
                break
    return {
        'preferred_strategy_roles': [
            {
                'style': r.get('style'),
                'strategy_role': r.get('strategy_role'),
                'fund_count': r.get('fund_count'),
                'trade_count': r.get('trade_count'),
                'positive_fund_count': r.get('positive_fund_count'),
                'avg_return_pct': r.get('avg_return_pct'),
                'positive_rate_pct': r.get('positive_rate_pct'),
            }
            for r in picked
        ],
        'policy': index.get('policy') or 'strategy_role_quality_is_context_only',
        'interpretation': 'preserve conditional strategy-role evidence for fund/style/context learning without restoring strategy-first recommendation authority',
    }

def fund_eligible_strategy_pool_index():
    packet = load('/tmp/fund_eligible_strategy_pool_latest.json', {})
    by_style = packet.get('by_style') or {}
    active = packet.get('fund_eligible_active_strategies') or []
    return {
        'packet': packet,
        'by_style': by_style,
        'active': active,
        'policy': packet.get('policy') or 'fund_eligible_strategy_pool_context_only',
    }


def eligible_strategy_context_for_styles(styles, index, limit=8):
    styles = list((styles or {}).keys()) if isinstance(styles, dict) else list(styles or [])
    picked=[]
    seen=set()
    for style in styles:
        for row in (index.get('by_style') or {}).get(style, [])[:limit]:
            logic=row.get('logic')
            if not logic or logic in seen:
                continue
            seen.add(logic); picked.append(row)
            if len(picked) >= limit:
                break
        if len(picked) >= limit:
            break
    if len(picked) < limit:
        for row in index.get('active') or []:
            logic=row.get('logic')
            if not logic or logic in seen:
                continue
            seen.add(logic); picked.append(row)
            if len(picked) >= limit:
                break
    return {
        'preferred_fund_eligible_strategies': [
            {
                'logic': r.get('logic'),
                'family': r.get('family'),
                'fund_eligible_score': r.get('fund_eligible_score'),
                'registry_status': r.get('registry_status'),
                'samples': r.get('samples'),
                'avg_excess_return_pct': r.get('avg_excess_return_pct'),
                'recent_avg_excess_return_pct': r.get('recent_avg_excess_return_pct'),
                'payoff_class': r.get('payoff_class'),
                'position_size_hint': r.get('position_size_hint'),
            }
            for r in picked
        ],
        'policy': index.get('policy') or 'fund_eligible_strategy_pool_context_only',
        'interpretation': 'bounded strategy shelf available to funds as context only; does not restore strategy-first recommendation authority',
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
    asof=yday_utc()
    perf=load('/tmp/fund_performance_evaluator_latest.json',{})
    registry=load('/tmp/fund_registry_latest.json',{})
    risk=load('/tmp/fund_risk_guardian_latest.json',{})
    risk_guardrails=fund_risk_guardrails(risk)
    failure_index=failure_regime_index(perf)
    role_context_index=strategy_role_context_index(perf)
    eligible_strategy_pool_index=fund_eligible_strategy_pool_index()
    price=load('/tmp/paper_fund_price_replay_latest.json',{})
    fund_replay_complete=bool(price.get('replay_complete_through_end_date'))
    fund_replay_policy=price.get('recommendation_eligibility_policy') or {}
    fund_recommendation_eligible=replay_recommendation_eligible(price, fund_replay_policy)
    recommendation_asof_date=fund_replay_policy.get('recommendation_asof_date') or price.get('latest_replay_date')
    context_asof_date=fund_replay_policy.get('context_asof_date')
    context_lag_days=fund_replay_policy.get('context_lag_days')
    context_lag_policy=fund_replay_policy.get('context_lag_policy')
    live=load('/tmp/paper_fund_simulator_latest.json',{})
    recs=load('/tmp/recommendations_latest.json',{})
    rec_by_symbol={r.get('symbol'):r for r in recs.get('items') or []}
    outcome_ledger=load('/tmp/strategy_context_outcome_ledger_latest.json',{})
    current_regime, current_regime_context = current_market_regime_label()
    regime_overlay = regime_consensus_multiplier(outcome_ledger, current_regime)
    top=[]
    fallback=[]
    perf_rows=list(perf.get('evaluations') or [])
    registry_watch_rows=[]
    if not perf_rows:
        registry_watch_rows=list(registry.get('validating_funds') or []) + list(registry.get('replacement_seed_funds') or [])
    candidate_fund_rows=perf_rows or registry_watch_rows
    eligible=[]
    for f in candidate_fund_rows:
        guard=risk_guardrails.get(f.get('id')) or {}
        if guard.get('blocked'):
            continue
        ff=dict(f)
        if guard:
            ff['fund_risk_guardrail']=guard
        lane, lane_reason=fund_seed_lane(f, fund_recommendation_eligible, bool(perf_rows))
        ff['fund_seed_lane']=lane
        ff['fund_seed_lane_reason']=lane_reason
        if lane == 'admitted':
            eligible.append(ff)
        elif lane == 'watch_only_zero_authority':
            fallback.append(ff)
    top=select_slot_capped_top_funds(eligible, 12)
    no_mature_top_funds = not bool(top)
    if no_mature_top_funds:
        top=sorted(fallback, key=lambda x: (float(x.get('longevity_adjusted_quality_score') or x.get('fund_quality_score') or 0), float(x.get('return_pct') or 0), int(x.get('trade_count') or 0)), reverse=True)[:12]
    top_ids={f.get('id') for f in top if f.get('id')}
    top_quality={f.get('id'):float(f.get('longevity_adjusted_quality_score') or f.get('fund_quality_score') or max(1,float(f.get('return_pct') or 0))) for f in top if f.get('id')}
    top_age_weight={}
    top_age_weight_reason={}
    for f in top:
        if not f.get('id'):
            continue
        w, reason = consensus_age_weight(fund_age_days(f))
        adm_w, adm_reason = consensus_admission_weight(f)
        top_age_weight[f.get('id')] = w * adm_w
        top_age_weight_reason[f.get('id')] = reason if adm_w else adm_reason
    top_quality_cap={f.get('id'):(risk_guardrails.get(f.get('id')) or {}).get('allocation_cap_multiplier', 1.0) for f in top if f.get('id')}
    top_overlay_weight={f.get('id'):validation_capped_overlay_weight(f)[0] for f in top if f.get('id')}
    top_overlay_weight_reason={f.get('id'):validation_capped_overlay_weight(f)[1] for f in top if f.get('id')}
    top_by_id=_fund_by_id(top)
    rows=collections.defaultdict(lambda:{'symbol':None,'buy_fund_count':0,'holding_fund_count':0,'weighted_score':0.0,'participating_funds':[],'fund_styles':collections.Counter(),'style_weighted_scores':collections.Counter(),'fund_weighted_scores':collections.Counter(),'latest_buy_date':None,'sources':collections.Counter(),'buy_reasons':collections.Counter(),'fund_details':[]})
    # Yesterday / latest-available price replay buys. If yesterday has no data, use the latest replay date <= today.
    warnings=['uses_price_replay_top_fund_buy_proxy_until_live_holdings_mature']
    if not perf_rows and registry_watch_rows:
        warnings.append('no_admitted_fund_evaluations; using_d3y_validating_registry_funds_as_watch_only_recommendation_seeds')
    if not fund_recommendation_eligible:
        warnings.append('fund_replay_or_daily_market_context_not_complete; nonadmitted seeds remain zero-authority research-watch only')
    if context_lag_policy == 'allow_latest_complete_context_for_current_day_intraday_replay':
        warnings.append(f'current_day_context_incomplete_using_latest_complete_context: recommendation_asof_date={recommendation_asof_date} context_asof_date={context_asof_date} lag_days={context_lag_days}')
    if fund_replay_policy.get('us_broad_market_status'):
        warnings.append(f"us_broad_market_fund_replay_{fund_replay_policy.get('us_broad_market_status')}")
    if no_mature_top_funds:
        warnings.append('no_mature_champion_or_candidate_funds_after_min_age_gate; using_nonadmitted_zero_authority_watch_only_fund_seeds')
    price_trades=price.get('trades') or []
    dates=sorted({trade_date(t) for t in price_trades if trade_date(t)})
    basis_date=max([d for d in dates if d <= datetime.now(timezone.utc).date().isoformat()] or dates[-1:] or [asof])
    basis_day=parse_date(basis_date)
    expected_basis_date=price.get('latest_replay_date') or recommendation_asof_date
    expected_day=parse_date(expected_basis_date) or (datetime.now(timezone.utc).date()-timedelta(days=1))
    price_run_at=parse_date(price.get('run_at'))
    stale_replay=bool(basis_day and basis_day < expected_day and not price.get('replay_complete_through_end_date'))
    if stale_replay:
        warnings.append(f'price_replay_stale: basis_date {basis_date} older than expected {expected_day.isoformat()}')
    if price_run_at and price_run_at < expected_day:
        warnings.append(f'price_replay_artifact_stale: run_at {price.get("run_at")}')
    stale_haircut = stale_consensus_haircut(price, context_lag_days, stale_replay)
    if stale_haircut.get('matched'):
        warnings.append('fund_consensus_stale_haircut_applied: ' + ','.join(stale_haircut.get('reasons') or []))
    for tr in price_trades:
        if not top_ids: continue
        if tr.get('side')!='buy' or trade_date(tr)!=basis_date: continue
        fid=tr.get('fund_id')
        if fid not in top_ids: continue
        sym=tr.get('symbol')
        if not sym: continue
        row=rows[sym]; row['symbol']=sym
        if fid not in row['participating_funds']:
            row['buy_fund_count']+=1; row['participating_funds'].append(fid)
        cap=float(top_quality_cap.get(fid, 1.0) or 1.0)
        age_weight=float(top_age_weight.get(fid, 1.0) or 0.0)
        overlay_weight=float(top_overlay_weight.get(fid, 1.0) or 0.0)
        style=next((f.get('style') for f in top if f.get('id')==fid), None)
        evidence_weight, evidence_reason=style_evidence_weight(style, tr.get('fundamental_factor') or {})
        contribution=max(1, top_quality.get(fid, 5)/10) * cap * age_weight * overlay_weight * evidence_weight
        row['weighted_score'] += contribution
        if style:
            row['fund_styles'][style]+=1
            row['style_weighted_scores'][style]+=contribution
        row['fund_weighted_scores'][fid]+=contribution
        row['latest_buy_date']=max(row['latest_buy_date'] or trade_date(tr), trade_date(tr))
        row['sources']['price_replay_yday_buy']+=1
        if tr.get('reason'): row['buy_reasons'][tr.get('reason')]+=1
        guard=risk_guardrails.get(fid) or {}
        fund_meta=top_by_id.get(fid) or next((f for f in top if f.get('id')==fid), {})
        admission_metrics=fund_meta.get('admission_metrics') or {}
        row['fund_details'].append({'fund_id':fid,'style':style,'buy_date':trade_date(tr),'buy_price':tr.get('price'),'reason':tr.get('reason'),'score':tr.get('score'),'quality':round(top_quality.get(fid,0),2),'age_days':fund_age_days(fund_meta),'effective_evidence_days':admission_metrics.get('effective_evidence_days'),'required_evidence_days':admission_metrics.get('required_evidence_days'),'admission_status':fund_meta.get('admission_status'),'admission_eligible':fund_meta.get('admission_eligible'),'fund_lifecycle_status':fund_meta.get('fund_lifecycle_status'),'recommendation_overlay_weight':fund_meta.get('recommendation_overlay_weight'),'effective_overlay_weight':overlay_weight,'overlay_weight_reason':top_overlay_weight_reason.get(fid),'style_evidence_weight':evidence_weight,'style_evidence_reason':evidence_reason,'contribution_weight':round(contribution,3),'contribution_formula':'max(1, quality/10) * risk_cap * age_weight * validation_capped_overlay_weight * style_evidence_weight','fund_performance_anomaly':fund_meta.get('fund_performance_anomaly') or {},'age_weight':age_weight,'age_weight_reason':top_age_weight_reason.get(fid),'risk_cap_multiplier':guard.get('allocation_cap_multiplier',1.0),'risk_issues':guard.get('issues') or [],'fundamental_factor':tr.get('fundamental_factor') or {},'daily_market_context_parameter':tr.get('daily_market_context_parameter') or {},'style_overlay_description':FUND_OVERLAY_EXPLANATIONS['fundamental_factor_overlay']['description']})
    # Live holdings as secondary current asset context.
    live_state=load('/tmp/paper_fund_league_state.json',{})
    for f in live_state.get('funds') or []:
        if not top_ids: continue
        fid=f.get('id')
        if fid not in top_ids: continue
        for sym,pos in (f.get('positions') or {}).items():
            row=rows[sym]; row['symbol']=sym
            if fid not in row['participating_funds']: row['participating_funds'].append(fid)
            row['holding_fund_count']+=1
            age_weight=float(top_age_weight.get(fid, 1.0) or 0.0)
            evidence_weight,_=style_evidence_weight(f.get('style'), pos.get('fundamental_factor') or {})
            holding_contribution=max(1,top_quality.get(fid,3)/12) * float(top_quality_cap.get(fid, 1.0) or 1.0) * age_weight * float(top_overlay_weight.get(fid, 1.0) or 0.0) * evidence_weight
            row['weighted_score']+=holding_contribution
            if f.get('style'):
                row['fund_styles'][f.get('style')]+=1
                row['style_weighted_scores'][f.get('style')]+=holding_contribution
            row['fund_weighted_scores'][fid]+=holding_contribution
            row['sources']['live_holding']+=1
    items=[]
    for sym,row in rows.items():
        rec=rec_by_symbol.get(sym) or {}
        fund_ages=[fund_age_days(top_by_id.get(fid) or {}) for fid in row['participating_funds']]
        age_weights=[float(top_age_weight.get(fid, 0.0) or 0.0) for fid in row['participating_funds']]
        positive_fund_count=sum(1 for fid in row['participating_funds'] if float((top_by_id.get(fid) or {}).get('return_pct') or 0) > 0)
        high_quality_fund_count=sum(1 for fid in row['participating_funds'] if float((top_by_id.get(fid) or {}).get('longevity_adjusted_quality_score') or (top_by_id.get(fid) or {}).get('fund_quality_score') or 0) >= 10)
        admitted_support_count=sum(1 for fid in row['participating_funds'] if (top_by_id.get(fid) or {}).get('admission_eligible') is True or (top_by_id.get(fid) or {}).get('admission_status') == 'admitted')
        non_admitted_support_count=sum(1 for fid in row['participating_funds'] if not ((top_by_id.get(fid) or {}).get('admission_eligible') is True or (top_by_id.get(fid) or {}).get('admission_status') == 'admitted'))
        effective_evidence_days=[((top_by_id.get(fid) or {}).get('admission_metrics') or {}).get('effective_evidence_days') for fid in row['participating_funds']]
        support_age_quality={
            'min_age_days': min(fund_ages) if fund_ages else None,
            'avg_age_days': round(sum(fund_ages)/len(fund_ages), 1) if fund_ages else None,
            'max_age_days': max(fund_ages) if fund_ages else None,
            'max_age_weight': max(age_weights) if age_weights else None,
            'positive_fund_count': positive_fund_count,
            'high_quality_fund_count': high_quality_fund_count,
            'admitted_support_count': admitted_support_count,
            'non_admitted_support_count': non_admitted_support_count,
            'all_support_admitted': bool(row['participating_funds']) and non_admitted_support_count == 0,
            'min_effective_evidence_days': min([int(x) for x in effective_evidence_days if x is not None], default=None),
        }
        row['support_age_quality']=support_age_quality
        supporting_fund_styles=dict(row['fund_styles'].most_common())
        raw_style_scores={k: round(v, 3) for k, v in row['style_weighted_scores'].most_common()}
        raw_fund_scores={k: round(v, 3) for k, v in row['fund_weighted_scores'].most_common()}
        raw_total_for_pct=sum(row['style_weighted_scores'].values()) or 0.0
        style_contribution_pct={k: round(v / raw_total_for_pct * 100, 1) for k, v in row['style_weighted_scores'].most_common()} if raw_total_for_pct else {}
        strategy_role_context=strategy_role_context_for_styles(supporting_fund_styles, role_context_index)
        eligible_strategy_context=eligible_strategy_context_for_styles(supporting_fund_styles, eligible_strategy_pool_index)
        current_context_tokens=[]
        for detail in row.get('fund_details') or []:
            ctx=detail.get('daily_market_context_parameter') or {}
            current_context_tokens.extend([str(x) for x in (ctx.get('notes') or []) if x is not None])
            current_context_tokens.extend([str(x) for x in (ctx.get('issue_keywords') or []) if x is not None])
        failure_overlay=failure_regime_overlay(sym, supporting_fund_styles, failure_index, current_context_tokens)
        health_overlay=fund_health_overlay(sym)
        raw_weighted_score=round(row['weighted_score'],2)
        if failure_overlay.get('matched'):
            row['weighted_score'] = row['weighted_score'] * float(failure_overlay.get('risk_multiplier') or 1.0)
        score_after_failure_regime_cap=round(row['weighted_score'],2)
        if health_overlay.get('matched'):
            row['weighted_score'] = row['weighted_score'] * float(health_overlay.get('risk_multiplier') or 1.0)
        score_after_health_regime_cap=round(row['weighted_score'],2)
        if regime_overlay.get('matched'):
            row['weighted_score'] = row['weighted_score'] * float(regime_overlay.get('multiplier') or 1.0)
        score_after_regime_overlay=round(row['weighted_score'],2)
        if stale_haircut.get('matched'):
            row['weighted_score'] = row['weighted_score'] * float(stale_haircut.get('multiplier') or 1.0)
        support_type=support_type_for_row(row)
        support_breadth=support_breadth_score(row)
        best_fund=best_supporting_fund(row, top_by_id)
        item={
            'symbol':sym,
            'asof_date':basis_date,
            'buy_fund_count':row['buy_fund_count'],
            'holding_fund_count':row['holding_fund_count'],
            'supporting_fund_count':len(row['participating_funds']),
            'supporting_fund_styles':supporting_fund_styles,
            'style_weighted_scores':raw_style_scores,
            'style_contribution_pct':style_contribution_pct,
            'fund_weighted_scores':raw_fund_scores,
            'fund_voice_policy':'fund voice = max(1, fund_quality/10) * risk_cap * age_weight * validation_capped_overlay_weight * style_evidence_weight; pending validation and missing required fundamentals only reduce authority',
            'score_cap_multipliers':{'failure_regime':failure_overlay.get('risk_multiplier') if failure_overlay.get('matched') else 1.0,'fund_health_regime':health_overlay.get('risk_multiplier') if health_overlay.get('matched') else 1.0,'regime_consensus':regime_overlay.get('multiplier') if regime_overlay.get('matched') else 1.0,'stale_consensus_haircut':stale_haircut.get('multiplier') if stale_haircut.get('matched') else 1.0},
            'strategy_role_context':strategy_role_context,
            'preferred_strategy_roles':strategy_role_context.get('preferred_strategy_roles') or [],
            'fund_eligible_strategy_context':eligible_strategy_context,
            'preferred_fund_eligible_strategies':eligible_strategy_context.get('preferred_fund_eligible_strategies') or [],
            'best_supporting_fund':best_fund,
            'support_type':support_type,
            'support_breadth_score':support_breadth,
            'support_age_quality':support_age_quality,
            'candidate_generation':'union_of_top_fund_recent_buys_and_holdings',
            'fund_seed_authority':'admitted' if support_age_quality['all_support_admitted'] else 'watch_only_zero_authority',
            'trade_authority_policy':'nonadmitted_or_source_integrity_blocked_fund_support_is_research_watch_only_and_cannot_authorize_buy_or_trade',
            'weighted_score':round(row['weighted_score'],2),
            'raw_weighted_score_before_failure_regime_cap':raw_weighted_score,
            'score_after_failure_regime_cap':score_after_failure_regime_cap,
            'score_after_health_regime_cap':score_after_health_regime_cap,
            'score_after_regime_overlay':score_after_regime_overlay,
            'participating_funds':row['participating_funds'][:12],
            'fund_styles':supporting_fund_styles,
            'latest_buy_date':row['latest_buy_date'],
            'sources':dict(row['sources'].most_common()),
            'buy_reasons':dict(row['buy_reasons'].most_common(4)),
            'fund_details':sorted(row.get('fund_details') or [], key=lambda x:(x.get('quality') or 0), reverse=True)[:12],
            'recommendation_bucket':rec.get('recommendation_bucket'),
            'action_label':rec.get('recommendation_bucket_label') or rec.get('action_label') or rec.get('action'),
            'score':rec.get('score'),
            'trade_eligible':rec.get('trade_eligible'),
            'risk_notes':rec.get('risk_notes'),
            'last_price':rec.get('last_price'),
            'name':rec.get('name') or display_name(sym),
            'market':rec.get('market'),
            'risk_guardrail_policy':'fund risk findings cap fund contribution weight; they do not create standalone trade signals',
            'failure_regime_overlay':failure_overlay,
            'fund_health_regime_overlay':health_overlay,
            'regime_consensus_overlay':regime_overlay,
            'stale_consensus_haircut':stale_haircut,
            'overlay_explanations':FUND_OVERLAY_EXPLANATIONS,
            'risk_capped_funds':[fid for fid in row['participating_funds'] if (risk_guardrails.get(fid) or {}).get('allocation_cap_multiplier', 1.0) < 1.0],
            'failure_regime_capped':bool(failure_overlay.get('matched')),
            'fund_health_regime_capped':bool(health_overlay.get('matched')),
            'caveat':'paper-only fund consensus; not real trading authority',
        }
        items.append(item)
    items=sorted(items,key=lambda x:(x['weighted_score'],x['support_breadth_score'],x['buy_fund_count'],x['holding_fund_count']),reverse=True)
    capped_fund_ids=sorted({fid for x in items for fid in (x.get('risk_capped_funds') or [])})
    failure_regime_capped_symbols=sorted([x.get('symbol') for x in items if x.get('failure_regime_capped')])
    fund_health_regime_capped_symbols=sorted([x.get('symbol') for x in items if x.get('fund_health_regime_capped')])
    support_type_counts=dict(collections.Counter(x.get('support_type') for x in items).most_common())
    validation_capped_fund_ids=sorted(fid for fid, reason in top_overlay_weight_reason.items() if reason != 'configured_overlay_weight')
    missing_fundamental_evidence_contributions=sum(1 for x in items for d in (x.get('fund_details') or []) if d.get('style_evidence_weight', 1.0) < 1.0)
    if validation_capped_fund_ids:
        warnings.append(f'pending_validation_overlay_cap_applied:{len(validation_capped_fund_ids)}')
    if missing_fundamental_evidence_contributions:
        warnings.append(f'missing_required_fundamental_evidence_cap_applied:{missing_fundamental_evidence_contributions}')
    pool_packet=eligible_strategy_pool_index.get('packet') or {}
    packet={'run_at':datetime.now(timezone.utc).isoformat(),'mode':'fund_recommendation_consensus','real_trading':False,'authority':'paper_only_top_fund_union_candidates_committee_reviewed','candidate_generation_policy':'admitted funds may provide recommendation authority; when none exist, nonadmitted or source-integrity-blocked funds may only seed zero-authority research-watch rows','asof_date':basis_date,'price_replay_run_at':price.get('run_at'),'fund_replay_complete_through_end_date':fund_replay_complete,'fund_recommendation_eligible':fund_recommendation_eligible,'fund_replay_start_date':price.get('start_date'),'fund_replay_end_date':price.get('end_date'),'fund_replay_latest_date':price.get('latest_replay_date'),'recommendation_asof_date':recommendation_asof_date,'context_asof_date':context_asof_date,'context_lag_days':context_lag_days,'context_lag_policy':context_lag_policy,'recommendation_eligibility_policy':fund_replay_policy,'stale_replay':stale_replay,'item_count':len(items),'items':items,'summary':{'top_symbols':[x['symbol'] for x in items[:10]],'item_count':len(items),'risk_capped_fund_count':len(capped_fund_ids),'validation_flagged_fund_count':sum(1 for f in top if ((f.get('fund_validation_profile') or f.get('fund_performance_anomaly') or {}).get('status') not in (None, 'normal'))),'failure_regime_capped_symbol_count':len(failure_regime_capped_symbols),'failure_regime_capped_symbols':failure_regime_capped_symbols[:10],'fund_health_regime_capped_symbol_count':len(fund_health_regime_capped_symbols),'fund_health_regime_capped_symbols':fund_health_regime_capped_symbols[:10],'top_weighted_score':items[0]['weighted_score'] if items else None,'support_type_counts':support_type_counts,'top_strategy_roles':(role_context_index.get('overall') or [])[:8],'strategy_role_context_policy':role_context_index.get('policy'),'fund_eligible_strategy_pool_summary':pool_packet.get('summary') or {},'fund_eligible_strategy_pool_policy':pool_packet.get('policy'),'basis':'union of latest available top-fund buys and holdings, normally yesterday close','stale_replay':stale_replay,'fund_recommendation_eligible':fund_recommendation_eligible,'recommendation_asof_date':recommendation_asof_date,'context_asof_date':context_asof_date,'context_lag_days':context_lag_days,'context_lag_policy':context_lag_policy,'current_market_regime':current_regime,'regime_consensus_multiplier':regime_overlay.get('multiplier') if regime_overlay.get('matched') else 1.0,'stale_consensus_haircut_multiplier':stale_haircut.get('multiplier') if stale_haircut.get('matched') else 1.0},'current_market_regime_context':current_regime_context,'regime_consensus_overlay':regime_overlay,'stale_consensus_haircut':stale_haircut,'overlay_explanations':FUND_OVERLAY_EXPLANATIONS,'fund_seed_source': 'admitted_fund_evaluations' if perf_rows else 'nonadmitted_registry_watch_only_zero_authority', 'watch_only_seed_fund_count': len(registry_watch_rows), 'consensus_age_weight_policy':{'ranking_min_age_days':30,'young_30_59d_weight':0.35,'maturing_60_89d_weight':0.65,'mature_90d_plus_weight':1.0,'young_d3y_watch_only_admission_weight':0.25,'fixed_d3y_admission_required_for_buy_authority':True,'effect':'admitted funds provide recommendation authority; all nonadmitted funds, including source-integrity-blocked seeds, remain zero-authority research-watch only; buy/trade gates are never relaxed'},'risk_guardrail_policy':'fund risk findings cap consensus weight/allocation; they do not create standalone buy/sell signals','failure_regime_policy':'paper-only high-return failure cohorts cap/downweight matching fund consensus; never loosens buy/trade eligibility','fund_health_regime_policy':'paper-only recommendation hit-rate, fund crowding, investor-flow absence, and volume/relative-weakness regime caps consensus; never loosens buy/trade eligibility','failure_regime_model':{'source':failure_index.get('model_source'),'policy':failure_index.get('model_policy'),'cohort_count':failure_index.get('cohort_count')},'strategy_role_context':{'policy':role_context_index.get('policy'),'top_strategy_roles':(role_context_index.get('overall') or [])[:12],'style_count':len(role_context_index.get('by_style') or {})},'fund_eligible_strategy_pool':{'policy':pool_packet.get('policy'),'summary':pool_packet.get('summary') or {},'top_active_strategies':(pool_packet.get('fund_eligible_active_strategies') or [])[:15]},'warnings':warnings,'next_actions':['Refresh paper_fund_price_replay before relying on fund recommendation consensus.' if stale_replay else 'Use union fund candidates as the primary recommendation view; committee separates core consensus, specialist conviction, tactical, and watch-only support.']}
    attach_contract(packet,'fund_recommendation_consensus_agent',status='degraded' if (stale_replay or not fund_recommendation_eligible) else 'ok',outputs={'item_count':len(items)},metrics=packet['summary'],warnings=packet['warnings'],next_actions=packet['next_actions'])
    publish_packet(packet)
    print(json.dumps(packet,ensure_ascii=False,indent=2))
if __name__=='__main__': main()
