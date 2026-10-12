#!/usr/bin/env python3
from __future__ import annotations
import json,sys
from datetime import datetime, timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from tools.agents.lib.agent_contract import attach_contract
from tools.agents.lib.runtime import read_json, write_json_and_static

def load(p,d=None):
    try: return read_json(p)
    except Exception: return d if d is not None else {}

DEFAULT_MIN_RANKING_AGE_DAYS = 30

def packet_season(packet):
    season = (packet or {}).get('season') or {}
    return season.get('id') or (packet or {}).get('season_id') or 'legacy_pre_season'

def current_season_id(price, hist, live):
    for packet in (price, hist, live):
        sid = packet_season(packet)
        if sid != 'legacy_pre_season':
            return sid
    return 'legacy_pre_season'

def fund_age_days(f):
    try:
        return int(float(f.get('age_days') or 0))
    except Exception:
        return 0

def has_admission_evidence(f):
    return (f.get('admission_status') or '') not in ('no_admission_evidence', 'missing_admission_replay')

def fund_lifecycle_status(f):
    if f.get('admission_eligible'):
        return 'admitted'
    status=f.get('admission_status') or ''
    if status in ('young_d3y_evidence','stale_admission_replay'):
        return 'd3y_validating'
    if status in ('no_admission_evidence','missing_admission_replay'):
        return 'replacement_seed'
    return 'probation'

def admission_runtime_stale(admission):
    stale=admission.get('stale') or (admission.get('staleness') or {}).get('stale')
    status=admission.get('status') or (admission.get('contract') or {}).get('status')
    return bool(stale) or status in ('missing','stale')

def source_min_age(*packets):
    for packet in packets:
        try:
            value = int(float((packet or {}).get('ranking_min_age_days') or (packet or {}).get('min_age_days') or 0))
            if value > 0:
                return value
        except Exception:
            pass
    return DEFAULT_MIN_RANKING_AGE_DAYS


def safe_num(value, default=0.0):
    try:
        return float(value)
    except Exception:
        return default

def retirement_pressure(f):
    reasons = []
    score = 0.0
    ret = safe_num(f.get('return_pct'), 0.0)
    mdd = safe_num(f.get('mdd_pct'), 0.0)
    quality = safe_num(f.get('longevity_adjusted_quality_score') or f.get('fund_quality_score'), 0.0)
    trades = safe_num(f.get('trade_count'), 0.0)
    positions = safe_num(f.get('position_count'), 0.0)
    if ret < 0:
        score = max(score, 100.0)
        reasons.append('negative_return_retire_policy')
    if mdd <= -12:
        score += min(30.0, abs(mdd))
        reasons.append('drawdown_pressure')
    if trades and trades < 30:
        score += 8.0
        reasons.append('thin_trade_evidence')
    if positions == 0:
        score += 6.0
        reasons.append('no_current_positions')
    if quality and quality < 5:
        score += 10.0
        reasons.append('low_quality_score')
    if f.get('fund_lifecycle_status') == 'replacement_seed':
        score += 12.0
        reasons.append('seed_not_validated')
    if not reasons:
        reasons.append('no_retirement_pressure')
    retire_decision = ret < 0
    return {
        'fund_id': f.get('id'),
        'style': f.get('style'),
        'status': f.get('fund_lifecycle_status'),
        'score': round(score, 2),
        'return_pct': f.get('return_pct'),
        'mdd_pct': f.get('mdd_pct'),
        'quality_score': round(quality, 2) if quality else None,
        'reasons': reasons,
        'retire_decision': retire_decision,
        'retirement_stage': 'decision_pending_replacement' if retire_decision else 'review_candidate',
        'policy': 'admitted league only; a negative-return review decision remains pending replacement until an atomic league transition, and is not yet retired',
    }


def build_retirement_candidates(funds):
    admitted_league = [
        f for f in (funds or [])
        if f.get('admission_eligible') is True
        and f.get('fund_lifecycle_status') == 'admitted'
    ]
    pressure_rows=[retirement_pressure(f) for f in admitted_league]
    return sorted(
        [r for r in pressure_rows if r.get('retire_decision') or r.get('score', 0) >= 12],
        key=lambda x:(bool(x.get('retire_decision')), x.get('score', 0)),
        reverse=True,
    )


def build_retirement_lifecycle_events(retirement_candidates):
    events=[]
    for row in retirement_candidates or []:
        if not row.get('retire_decision'):
            continue
        events.append({
            'event':'fund_retirement_decision_pending',
            'fund_id':row.get('fund_id'),
            'style':row.get('style'),
            'return_pct':row.get('return_pct'),
            'mdd_pct':row.get('mdd_pct'),
            'retirement_stage':'decision_pending_replacement',
            'reason':'negative_return_at_retire_review_pending_atomic_replacement',
            'summary':f"{row.get('fund_id')} retirement decision pending replacement: return {row.get('return_pct')}%, mdd {row.get('mdd_pct')}%",
        })
    return events


def execution_feasibility_breach(f):
    return bool(f.get('execution_capacity_breach') or f.get('cash_or_position_integrity_error'))

def apply_feasibility_guard(row):
    if not execution_feasibility_breach(row):
        return row
    reasons=list(row.get('admission_reasons') or [])
    if 'execution_feasibility_breach_quarantine' not in reasons:
        reasons.insert(0, 'execution_feasibility_breach_quarantine')
    row['fund_lifecycle_status']='quarantine'
    row['validation_label']='quarantine'
    row['validation_reason']='execution_capacity_or_position_integrity_breach'
    row['admission_eligible']=False
    row['ranking_eligible']=False
    row['recommendation_overlay_weight']=0.0
    row['admission_status']='quarantine_execution_feasibility_breach'
    row['admission_reasons']=reasons
    row['registry_quarantine_policy']='excluded from admitted and d3y_validating queues only when explicit execution-capacity, cash, or position-integrity breaches are present; high return alone is validation context, not quarantine'
    return row

def strategy_seed_candidates():
    strategies = load('/tmp/strategy_candidates_latest.json', {})
    rows = []
    for row in strategies.get('items') or strategies.get('candidates') or []:
        logic = row.get('logic') or row.get('strategy')
        if not logic:
            continue
        rows.append({
            'logic': logic,
            'family': row.get('family'),
            'market': row.get('market') or 'KR',
            'candidate_state': 'strategy_validated_waiting_for_replacement_slot',
            'data_only': bool(row.get('data_only')),
            'target_min': row.get('target_min'),
            'target_cap': row.get('target_cap'),
            'stop_min': row.get('stop_min'),
            'stop_cap': row.get('stop_cap'),
            'score_min': row.get('score_min'),
            'policy': 'candidate strategy may seed a new paper fund only after D-3Y replay/admission and a retire slot',
        })
    return rows

def main():
    live=load('/tmp/paper_fund_simulator_latest.json',{})
    hist=load('/tmp/paper_fund_historical_replay_latest.json',{})
    price=load('/tmp/paper_fund_price_replay_latest.json',{})
    admission=load('/tmp/fund_admission_replay_latest.json',{})
    admission_stale=admission_runtime_stale(admission)
    admission_by_id=admission.get('by_fund_id') or {}
    min_age=source_min_age(price, hist, live)
    season_id=current_season_id(price, hist, live)
    current_season=(price.get('season') or hist.get('season') or live.get('season') or {'id':season_id,'status':'current'})
    archived_reference=price.get('archived_reference') or {'funds': [], 'champions': []}
    funds=[]
    # The lightweight live simulator often starts as fund_001..N at the initial
    # capital. Once replay artifacts exist, keep that simulator as a fallback
    # only so the fund menu does not look reset after artifact regeneration.
    sources=[]
    hist_overlay_eligible = bool(hist.get('recommendation_overlay_eligible', True)) and (hist.get('coverage_status') in (None, 'complete'))
    if price.get('standings'):
        sources.append((price,'price_replay'))
    if hist_overlay_eligible and hist.get('standings') and (not sources or packet_season(hist) == season_id):
        sources.append((hist,'snapshot_replay'))
    if not sources and live.get('standings'):
        sources.append((live,'live_paper'))
    for src,label in sources:
        for f in src.get('standings') or []:
            row=dict(f); row.pop('ranking_min_age_days', None); row.pop('min_age_days', None); row['source']=label; row['season_id']=row.get('season_id') or packet_season(src); row['season_status']='current' if row.get('season_id') == season_id else 'archive'; row['ranking_eligible']=row['season_status']=='current'
            adm=admission_by_id.get(row.get('id')) or {}
            if adm:
                row['admission_status']=adm.get('admission_status'); row['admission_eligible']=adm.get('admission_eligible'); row['admission_metrics']=dict(adm.get('admission_metrics') or {}); row['admission_metrics'].pop('ranking_min_age_days', None); row['admission_reasons']=adm.get('admission_reasons') or []; row['admission_start_date']=adm.get('admission_start_date'); row['ranking_eligible']=row['ranking_eligible'] and bool(adm.get('admission_eligible'))
                if admission_stale:
                    row['admission_status']='stale_admission_replay'
                    row['admission_eligible']=False
                    row['admission_reasons']=['fund_admission_replay_stale_or_missing'] + list(row.get('admission_reasons') or [])
                    row['ranking_eligible']=False
            else:
                row.setdefault('admission_status','missing_admission_replay'); row.setdefault('admission_eligible',False); row.setdefault('admission_reasons',['fund_missing_from_admission_replay']); row['ranking_eligible']=False
            row['fund_lifecycle_status']=fund_lifecycle_status(row)
            admission_weight=(row.get('admission_metrics') or {}).get('overlay_weight')
            row['recommendation_overlay_weight']=float(admission_weight) if admission_weight is not None else (1.0 if row.get('fund_lifecycle_status') == 'admitted' else 0.0)
            row=apply_feasibility_guard(row)
            funds.append(row)
    by_id={}
    for f in funds:
        key=(f.get('source'),f.get('id')); by_id[key]=f
    current_funds=[f for f in funds if f.get('season_status')=='current']
    archived_funds=list(archived_reference.get('funds') or [])
    archived_champions=list(archived_reference.get('champions') or [])
    for f in archived_funds:
        f.setdefault('source','archived_price_replay')
        f.setdefault('season_status','archive')
        f.setdefault('ranking_eligible',False)
    quarantine_funds=[f for f in current_funds if f.get('fund_lifecycle_status') == 'quarantine']
    league_funds=[f for f in current_funds if f.get('admission_eligible') and f.get('fund_lifecycle_status') != 'quarantine']
    validating_funds=[f for f in current_funds if not f.get('admission_eligible') and has_admission_evidence(f) and f.get('fund_lifecycle_status') != 'quarantine']
    seed_funds=[f for f in current_funds if not has_admission_evidence(f)]
    display_funds=league_funds
    retirement_candidates=build_retirement_candidates(current_funds)
    strategy_seed_rows=strategy_seed_candidates()
    replacement_slots=min(len(retirement_candidates), len(strategy_seed_rows))
    lifecycle_events=build_retirement_lifecycle_events(retirement_candidates)
    for idx, seed in enumerate(strategy_seed_rows[:replacement_slots]):
        retired=retirement_candidates[idx] if idx < len(retirement_candidates) else {}
        lifecycle_events.append({'event':'replacement_seed_ready','retired_fund_id':retired.get('fund_id'),'logic':seed.get('logic'),'market':seed.get('market'),'summary':f"replacement seed ready for {retired.get('fund_id')}: {seed.get('logic')}"})
    retirement_decision_count=sum(1 for r in retirement_candidates if r.get('retire_decision'))
    retire_pending_count=sum(1 for f in current_funds if f.get('fund_lifecycle_status') == 'retire_pending')
    retired_count=sum(1 for f in current_funds if f.get('fund_lifecycle_status') == 'retired')
    replacement_plan={'policy':'snapshot_promotion_batch','retire_candidate_count':len(retirement_candidates),'retirement_review_candidate_count':len(retirement_candidates)-retirement_decision_count,'retire_decision_count':retirement_decision_count,'retire_pending_count':retire_pending_count,'retired_count':retired_count,'strategy_seed_candidate_count':len(strategy_seed_rows),'replacement_slot_count':replacement_slots,'next_transition':'background candidates finish D-3Y replay -> merge with current league -> rank top 30 -> atomically publish new league snapshot -> mark pushed-out funds retire_pending, then retired only after transition completion','compute_policy':'only admitted published-league funds enter retirement review; validating/probation funds remain admission candidates','notify_policy':'notify retirement decision as pending; emit fund_retired only after an actual atomic league transition'}
    top=sorted(display_funds,key=lambda x:(bool(x.get('ranking_eligible')), x.get('longevity_adjusted_quality_score', x.get('return_pct') if x.get('return_pct') is not None else -999)),reverse=True)[:20]
    admission_status_counts={s:sum(1 for f in current_funds if f.get('admission_status')==s) for s in sorted({f.get('admission_status') for f in current_funds if f.get('admission_status')})}
    warnings=[]
    if admission_stale: warnings.append('fund_admission_replay_stale_or_missing; all current funds treated as admission-ineligible')
    if current_funds and not any(f.get('admission_eligible') for f in current_funds): warnings.append('no_current_funds_have_fixed_d3y_admission_evidence')
    packet={'run_at':datetime.now(timezone.utc).isoformat(),'status':'degraded' if (admission_stale or sum(1 for f in current_funds if f.get('admission_eligible')) == 0) else 'ok','mode':'fund_registry','real_trading':False,'authority':'paper_only_fund_org_registry','season':current_season,'season_id':season_id,'archived_reference':{'source_run_at':archived_reference.get('source_run_at'),'season_id':archived_reference.get('season_id'),'fund_count':len(archived_funds),'champion_count':len(archived_champions),'policy':'archive is seed/champion context only; recommendation consumers rank current season funds'},'sources':{'live_run_at':live.get('run_at'),'historical_run_at':hist.get('run_at'),'price_replay_run_at':price.get('run_at'),'admission_replay_run_at':admission.get('run_at')},'fund_count':len(current_funds),'display_fund_count':len(display_funds),'d3y_validating_fund_count':len(validating_funds),'replacement_seed_fund_count':len(seed_funds),'quarantine_fund_count':len(quarantine_funds),'hidden_no_admission_fund_count':len(seed_funds),'admission_eligible_count':sum(1 for f in current_funds if f.get('admission_eligible')),'total_visible_fund_count':len(funds)+len(archived_funds),'admission_policy':{'source':'fund_admission_replay','admission_start_date':admission.get('admission_start_date'),'required_evidence_days':admission.get('required_evidence_days'),'last_run_at':admission.get('last_run_at') or admission.get('run_at'),'next_run_estimate':admission.get('next_run_estimate'),'status':admission.get('status'),'stale':admission_stale,'schedule_kind':(admission.get('staleness') or {}).get('schedule_kind'),'effect':'displayed fund list is the last completed fixed D-3Y league snapshot; background candidates do not appear in the user fund list until promoted'},'ranking_policy':{'effect':'fund list is the last completed full D-3Y top-30 league snapshot; background validating/replacement candidates are excluded from the default UI and overlay authority'},'summary':{'top_fund':next((f for f in top if f.get('ranking_eligible')), top[0] if top else None),'season_id':season_id,'ranking_eligible_count':sum(1 for f in current_funds if f.get('ranking_eligible')),'probation_count':sum(1 for f in display_funds if not f.get('ranking_eligible')),'d3y_validating_fund_count':len(validating_funds),'replacement_seed_fund_count':len(seed_funds),'quarantine_fund_count':len(quarantine_funds),'hidden_no_admission_fund_count':len(seed_funds),'retire_candidate_count':len(retirement_candidates),'retire_decision_count':retirement_decision_count,'retire_pending_count':retire_pending_count,'retired_count':retired_count,'replacement_slot_count':replacement_slots,'strategy_seed_candidate_count':len(strategy_seed_rows),'league_policy':'fund list is the last completed fixed D-3Y top-30 snapshot; candidate lab stays background-only until promotion batch completes','admission_eligible_count':sum(1 for f in current_funds if f.get('admission_eligible')),'admission_status_counts':admission_status_counts,'admission_replay_status':admission.get('status'),'admission_replay_last_run_at':admission.get('last_run_at') or admission.get('run_at'),'admission_replay_next_run_estimate':admission.get('next_run_estimate'),'admission_replay_stale':admission_stale,'archived_reference_count':len(archived_funds),'archived_champion_count':len(archived_champions),'source_counts':{s:sum(1 for f in funds if f.get('source')==s) for s in ['live_paper','snapshot_replay','price_replay']},'top_styles':list(dict.fromkeys([f.get('style') for f in top if f.get('style')]))[:6]},'funds':display_funds,'validating_funds':validating_funds,'replacement_seed_funds':seed_funds,'quarantine_funds':quarantine_funds,'retirement_candidates':retirement_candidates,'lifecycle_events':lifecycle_events,'notify_events':lifecycle_events,'strategy_seed_candidates':strategy_seed_rows,'replacement_plan':replacement_plan,'fund_lifecycle_queues':{'admitted':len(league_funds),'d3y_validating':len(validating_funds),'replacement_seed':len(seed_funds),'quarantine':len(quarantine_funds),'retire_candidate':len(retirement_candidates),'retirement_review':len(retirement_candidates)-retirement_decision_count,'retirement_decision_pending':retirement_decision_count,'retire_pending':retire_pending_count,'retired':retired_count,'replacement_slots':replacement_slots},'all_current_funds':current_funds,'archived_funds':archived_funds,'archived_champions':archived_champions,'top_funds':top,'warnings':warnings,'lifecycle_policy':{'league':'funds contains the last completed fixed D-3Y top-30 league snapshot','replacement':'new strategy-validated funds enter background candidate lab, run D-3Y replay, then compete with existing league funds in a promotion batch','retirement':'only admitted published-league funds enter retirement review; decision means pending replacement, retire_pending means selected by an atomic transition, retired means transition completed','compute':'full D-3Y replay is reserved for candidate/replacement promotion batches or changed inputs; published league snapshots are reused until replaced atomically','overlay':'only the published league snapshot gets recommendation overlay; background candidates are validation/research context only; impossible compounding artifacts are quarantine-only'},'next_actions':['Use the published top-30 fund league snapshot as recommendation overlay authority.','Keep candidate/replacement D-3Y work in the background candidate lab until a promotion batch publishes a new top-30 snapshot.']}
    pit_ingestion=admission.get('pit_ingestion') or {}
    packet['admission_policy'].update({
        'pit_ingestion_status':pit_ingestion.get('status'),
        'pit_covered_date_count':pit_ingestion.get('covered_date_count'),
        'pit_required_date_count':pit_ingestion.get('required_date_count'),
        'pit_remaining_date_count':pit_ingestion.get('remaining_date_count'),
        'pit_estimated_runs_remaining':pit_ingestion.get('estimated_runs_remaining'),
        'pit_credential_configured':pit_ingestion.get('credential_configured'),
    })
    packet['summary'].update({
        'pit_ingestion_status':pit_ingestion.get('status'),
        'pit_covered_date_count':pit_ingestion.get('covered_date_count'),
        'pit_required_date_count':pit_ingestion.get('required_date_count'),
    })
    attach_contract(packet,'fund_registry_agent',status='degraded' if warnings else 'ok',outputs={'fund_count':len(current_funds),'archived_reference_count':len(archived_funds)},metrics=packet['summary'],warnings=warnings,next_actions=packet['next_actions'])
    write_json_and_static('/tmp/fund_registry_latest.json', packet)
    print(json.dumps(packet,ensure_ascii=False,indent=2))
if __name__=='__main__': main()
