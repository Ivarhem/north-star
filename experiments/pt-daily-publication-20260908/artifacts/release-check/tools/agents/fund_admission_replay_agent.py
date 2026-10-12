#!/usr/bin/env python3
from __future__ import annotations
import argparse,json,sys
from datetime import date,datetime,timezone,timedelta
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from tools.agents.lib.agent_contract import attach_contract
from tools.agents.lib.runtime import read_json, write_json_and_static

def load(path):
    try: return read_json(path)
    except Exception: return {}

def parse_day(value):
    try: return date.fromisoformat(str(value)[:10]) if value else None
    except Exception: return None

def minus_years(day, years):
    try: return day.replace(year=day.year-years)
    except ValueError: return day.replace(month=2, day=28, year=day.year-years)

def num(value, default=0.0):
    try: return float(value)
    except Exception: return default

def parse_dt(value):
    try:
        if not value: return None
        text=str(value).replace('Z','+00:00')
        dt=datetime.fromisoformat(text)
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except Exception:
        return None

def artifact_modified_at(path):
    try: return datetime.fromtimestamp(Path(path).stat().st_mtime, timezone.utc)
    except Exception: return None

FRESHNESS_STALE_AFTER_HOURS = 84
def freshness_metadata(*, run_at, input_paths):
    input_rows=[]
    stale_inputs=[]
    for p in input_paths:
        packet=load(p)
        source_run=parse_dt(packet.get('run_at')) or artifact_modified_at(p)
        age_hours=round(max(0.0,(run_at-source_run).total_seconds())/3600,2) if source_run else None
        row={'path':p,'exists':Path(p).exists(),'run_at':packet.get('run_at'),'modified_at':source_run.isoformat() if source_run else None,'age_hours':age_hours}
        if not row['exists'] or source_run is None:
            stale_inputs.append(f'{p} missing_or_unreadable')
        elif age_hours is not None and age_hours > FRESHNESS_STALE_AFTER_HOURS:
            stale_inputs.append(f'{p} stale_{age_hours}h')
        input_rows.append(row)
    status='missing' if any(not x['exists'] for x in input_rows) else ('stale' if stale_inputs else 'ok')
    next_run=(run_at+timedelta(hours=24)).isoformat()
    return {'status':status,'stale':bool(stale_inputs),'stale_after_hours':FRESHNESS_STALE_AFTER_HOURS,'last_run_at':run_at.isoformat(),'next_run_estimate':next_run,'schedule_kind':'pipeline_batch_stage','schedule_note':'D-3Y fund admission replay runs inside research_pipeline_agent batch after paper fund replay artifacts; it is not a standalone daemon/order process.','input_artifacts':input_rows,'stale_reasons':stale_inputs}

def packet_season(packet):
    season=(packet or {}).get('season') or {}
    return season.get('id') or (packet or {}).get('season_id') or 'legacy_pre_season'

def recommendation_authority(packet):
    execution=(packet or {}).get('execution_integrity') or {}
    point_in_time=(packet or {}).get('point_in_time_integrity') or {}
    blockers=[]
    if (packet or {}).get('recommendation_eligible') is not True:
        blockers.append('source_recommendation_ineligible')
    if execution.get('passed') is not True:
        blockers.append('source_execution_integrity_unverified')
    if point_in_time.get('passed') is not True:
        blockers.append('source_point_in_time_integrity_unverified')
    return {'usable':not blockers,'blockers':blockers}

def current_funds_from(packet, source, season_id):
    out=[]
    first_seen_by_id={}
    for event in packet.get('evolution_events') or []:
        event_day=event.get('date')
        for fund_id in event.get('debuted') or []:
            if fund_id and event_day:
                first_seen_by_id.setdefault(fund_id, event_day)
    packet_start=packet.get('start_date') or packet.get('replay_start_date')
    for f in packet.get('standings') or packet.get('funds') or []:
        row=dict(f); row.setdefault('source',source); row.setdefault('season_id', packet_season(packet))
        row['_batch_replay_start_date'] = packet_start
        row['_batch_replay_end_date'] = packet.get('end_date') or packet.get('latest_replay_date')
        history=row.get('history') or []
        history_first=(history[0] or {}).get('date') if history else None
        explicit_first=first_seen_by_id.get(row.get('id')) or history_first
        if explicit_first and not row.get('admission_first_seen_date'):
            row['admission_first_seen_date'] = explicit_first
        elif packet_start and not row.get('parent_id') and int(num(row.get('generation'), 1)) <= 1 and not row.get('admission_first_seen_date'):
            row['admission_first_seen_date'] = packet_start
        elif packet_start and not row.get('season_start_date'):
            row['season_start_date'] = packet_start
        if row.get('season_id') == season_id: out.append(row)
    return out

def first_seen_date(fund, end_day):
    for key in ('admission_first_seen_date','first_seen_date','entry_date','start_date','debut_date'):
        parsed=parse_day(fund.get(key))
        if parsed:
            return parsed
    age=int(num(fund.get('age_days'),0))
    generation=int(num(fund.get('generation'),1))
    # Do not give child/replacement funds the season start date just because the
    # replay spans D-3Y. Without an explicit debut event, use their own observed
    # age conservatively so they stay watch-only until they have full evidence.
    if end_day and age > 0 and (fund.get('parent_id') or generation > 1):
        return date.fromordinal(max(1, end_day.toordinal()-age))
    packet_start=parse_day(fund.get('season_start_date') or fund.get('replay_start_date'))
    if packet_start and not (fund.get('parent_id') or generation > 1):
        return packet_start
    if end_day and age > 0:
        return date.fromordinal(max(1, end_day.toordinal()-age))
    return None

def admission_for_fund(fund, *, end_day, admission_start_date, required_days, replay_coverage_days=0):
    batch_start=parse_day(fund.get('_batch_replay_start_date'))
    batch_end=parse_day(fund.get('_batch_replay_end_date')) or end_day
    batch_evidence_days=max(0,(batch_end-batch_start).days) if batch_start else None
    batch_admitted=bool(fund.get('source') == 'price_replay' and batch_start and batch_start <= admission_start_date and batch_evidence_days >= required_days)
    first_seen=first_seen_date(fund,end_day)
    individual_evidence_days=max(0,(end_day-first_seen).days) if first_seen else None
    age_days=int(num(fund.get('age_days'),0))
    if batch_admitted:
        status='admitted'
        reasons=['fixed_d3y_batch_replay_snapshot_satisfied']
        effective_days=batch_evidence_days
    else:
        effective_days=max(0, individual_evidence_days or 0)
        status='admitted'; reasons=[]
        if not first_seen:
            status='no_admission_evidence'; reasons.append('missing_first_seen_or_age_evidence')
        elif first_seen > admission_start_date:
            status='young_d3y_evidence'; reasons.append('first_seen_after_fixed_d3y_start')
        if effective_days < required_days:
            if status == 'admitted': status='young_d3y_evidence'
            reasons.append('evidence_days_below_required_3y_window')
    if status == 'admitted' and num(fund.get('return_pct'),0) <= -50:
        status='admitted_watch'; reasons.append('admitted_but_large_drawdown_return')
    if not reasons: reasons.append('fixed_d3y_evidence_window_satisfied')
    admitted=status in ('admitted','admitted_watch')
    overlay_weight=1.0 if admitted else 0.0
    return {'fund_id':fund.get('id'),'style':fund.get('style'),'source':fund.get('source'),'season_id':fund.get('season_id'),'admission_status':status,'admission_eligible':admitted,'admission_start_date':admission_start_date.isoformat(),'admission_end_date':end_day.isoformat(),'first_seen_date':first_seen.isoformat() if first_seen else None,'admission_metrics':{'required_evidence_days':required_days,'observed_evidence_days':individual_evidence_days,'age_days':age_days,'effective_evidence_days':effective_days,'batch_evidence_days':batch_evidence_days,'batch_replay_start_date':batch_start.isoformat() if batch_start else None,'batch_replay_end_date':batch_end.isoformat() if batch_end else None,'replay_coverage_days':int(replay_coverage_days or 0),'return_pct':fund.get('return_pct'),'mdd_pct':fund.get('mdd_pct'),'trade_count':fund.get('trade_count'),'overlay_weight':overlay_weight},'admission_reasons':reasons}

def main():
    ap=argparse.ArgumentParser(description='Fixed D-3Y paper fund admission replay from existing replay artifacts')
    ap.add_argument('--output',default='/tmp/fund_admission_replay_latest.json')
    ap.add_argument('--years',type=int,default=3)
    args=ap.parse_args()
    run_at=datetime.now(timezone.utc)
    price_path='/tmp/paper_fund_price_replay_latest.json'
    admission_price_path='/tmp/paper_fund_price_replay_admission_backfill_latest.json'
    hist_path='/tmp/paper_fund_historical_replay_latest.json'
    live_path='/tmp/paper_fund_simulator_latest.json'
    price=load(price_path); admission_price=load(admission_price_path); hist=load(hist_path); live=load(live_path)
    canonical_season_id=next((packet_season(p) for p in (price,hist,live) if packet_season(p)!='legacy_pre_season'),'legacy_pre_season')
    canonical_authority=recommendation_authority(price)
    admission_authority=recommendation_authority(admission_price)
    # Admission backfill is a separate background artifact.  Use it as the
    # current-fund source only when it represents the same season as the
    # canonical replay; otherwise it can filter every canonical fund out.
    admission_price_usable = (
        bool(admission_price.get('backfill_replay', {}).get('enabled'))
        and not admission_price.get('_read_error')
        and packet_season(admission_price) == canonical_season_id
        and admission_authority['usable']
    )
    admission_source = admission_price if admission_price_usable else price
    input_paths=[price_path, admission_price_path, hist_path, live_path]
    freshness=freshness_metadata(run_at=run_at,input_paths=list(dict.fromkeys(input_paths)))
    season_id=canonical_season_id
    end_day=parse_day(admission_source.get('end_date') or admission_source.get('latest_replay_date') or price.get('end_date') or price.get('latest_replay_date') or hist.get('end_date') or hist.get('latest_replay_date')) or datetime.now(timezone.utc).date()
    admission_start=minus_years(end_day,int(args.years)); required_days=max(1,(end_day-admission_start).days)
    funds=[]; seen=set()
    hist_overlay_eligible = bool(hist.get('recommendation_overlay_eligible', True)) and (hist.get('coverage_status') in (None, 'complete'))
    source_packets=[(admission_source,'price_replay')]
    if hist_overlay_eligible:
        source_packets.append((hist,'snapshot_replay'))
    source_packets.append((live,'live_paper'))
    for packet,source in source_packets:
        for fund in current_funds_from(packet,source,season_id):
            key=(fund.get('source'),fund.get('id'))
            if key in seen: continue
            seen.add(key); funds.append(fund)
    replay_coverage_days=int(num(price.get('trading_days') or hist.get('trading_days') or 0))
    rows=[admission_for_fund(f,end_day=end_day,admission_start_date=admission_start,required_days=required_days,replay_coverage_days=replay_coverage_days) for f in funds if f.get('id')]
    if not canonical_authority['usable']:
        for row in rows:
            row['admission_status']='blocked_source_integrity'
            row['admission_eligible']=False
            row['admission_metrics']['overlay_weight']=0.0
            row['admission_reasons']=list(dict.fromkeys(canonical_authority['blockers'] + (row.get('admission_reasons') or [])))
    by_id={r['fund_id']:r for r in rows if r.get('fund_id')}; status_counts={}
    for r in rows: status_counts[r.get('admission_status') or 'unknown']=status_counts.get(r.get('admission_status') or 'unknown',0)+1
    admitted_count=sum(1 for r in rows if r.get('admission_eligible'))
    warnings=[]
    if freshness.get('stale_reasons'): warnings.extend(freshness.get('stale_reasons') or [])
    if not canonical_authority['usable']:
        warnings.extend(canonical_authority['blockers'])
    if not rows: warnings.append('no_current_funds_found_for_admission_replay')
    if rows and admitted_count == 0: warnings.append('no_funds_have_fixed_d3y_admission_evidence')
    runtime_status='degraded' if warnings else 'ok'
    packet={'run_at':run_at.isoformat(),'last_run_at':run_at.isoformat(),'next_run_estimate':freshness['next_run_estimate'],'status':runtime_status,'stale':freshness['stale'],'staleness':freshness,'mode':'fund_admission_replay','real_trading':False,'authority':'paper_only_fixed_d3y_fund_admission_no_orders','season_id':season_id,'asof_date':end_day.isoformat(),'admission_start_date':admission_start.isoformat(),'admission_end_date':end_day.isoformat(),'admission_years':int(args.years),'required_evidence_days':required_days,'replay_coverage_days':replay_coverage_days,'admission_price_source_path':admission_price_path if admission_price_usable else price_path,'admission_backfill_usable':admission_price_usable,'admission_backfill_season_id':packet_season(admission_price),'canonical_price_source_path':price_path,'canonical_recommendation_authority':canonical_authority,'admission_backfill_recommendation_authority':admission_authority,'point_in_time_universe_coverage':((price.get('point_in_time_integrity') or {}).get('historical_universe_coverage') or {}),'fund_count':len(rows),'admitted_count':admitted_count,'status_counts':status_counts,'by_fund_id':by_id,'funds':rows,'summary':{'fund_count':len(rows),'admitted_count':admitted_count,'status_counts':status_counts,'pit_universe_covered_dates':(((price.get('point_in_time_integrity') or {}).get('historical_universe_coverage') or {}).get('covered_date_count') or 0),'pit_universe_required_dates':(((price.get('point_in_time_integrity') or {}).get('historical_universe_coverage') or {}).get('required_date_count') or 0),'status':runtime_status,'last_run_at':run_at.isoformat(),'next_run_estimate':freshness['next_run_estimate'],'stale':freshness['stale'],'schedule_kind':freshness['schedule_kind'],'policy':'only execution- and point-in-time-valid fixed D-3Y price replay snapshots can enter the displayed fund league'},'warnings':warnings,'next_actions':['Ingest authoritative dated universe snapshots and produce a recommendation-eligible D-3Y replay before admitting funds.'] if admitted_count == 0 else []}
    pit_ingestion=load('/tmp/krx_pit_universe_ingestion_latest.json')
    pit_summary=pit_ingestion.get('summary') or {}
    packet['pit_ingestion']={
        'status':pit_ingestion.get('status'),
        'covered_date_count':pit_summary.get('covered_date_count'),
        'required_date_count':pit_summary.get('required_date_count'),
        'remaining_date_count':pit_summary.get('remaining_date_count'),
        'estimated_runs_remaining':pit_summary.get('estimated_runs_remaining'),
        'credential_configured':pit_summary.get('credential_configured'),
    }
    packet['summary'].update({
        'pit_ingestion_status':pit_ingestion.get('status'),
        'pit_universe_covered_dates':pit_summary.get('covered_date_count',packet['summary'].get('pit_universe_covered_dates')),
        'pit_universe_required_dates':pit_summary.get('required_date_count',packet['summary'].get('pit_universe_required_dates')),
        'pit_ingestion_estimated_runs_remaining':pit_summary.get('estimated_runs_remaining'),
    })
    if admitted_count == 0 and pit_ingestion.get('status') == 'blocked_configuration':
        packet['next_actions']=['Configure approved KRX OPEN API access; the scheduled ingestor remains fail-closed without credentials.']
    attach_contract(packet,'fund_admission_replay_agent',status=runtime_status,outputs={'fund_count':len(rows),'admitted_count':admitted_count},metrics=packet['summary'],warnings=warnings,next_actions=packet['next_actions'])
    write_json_and_static(args.output, packet)
    write_json_and_static(ROOT/'state/latest'/Path(args.output).name, packet)
    print(json.dumps(packet,ensure_ascii=False,indent=2))
if __name__=='__main__': main()
