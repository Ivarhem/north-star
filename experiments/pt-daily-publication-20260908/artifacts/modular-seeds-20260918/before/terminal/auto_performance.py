"""Automatic publication -> immutable paper decision -> verified later EOD observation."""
import math
from datetime import timedelta
from zoneinfo import ZoneInfo
from .domain import identity,instant,utcnow
from .policy import source_validity
from . import analysis_store,paper_store,publication,query


def paper_policy_valid(p):
    return bool(isinstance(p,dict) and p.get('version') and p.get('source_ref') and
                p.get('entry_assumption')=='last_confirmed_close_reference' and
                type(p.get('round_trip_cost_bps')) in (int,float) and math.isfinite(p['round_trip_cost_bps']) and p['round_trip_cost_bps']>=0)


def observation_basis(source, contract):
    basis={k:source[k] for k in ('provider','symbol','market','currency','unit','price_basis')}
    reference=source['source_ref']
    if source.get('provider')=='kis_daily':
        # Request windows change daily; exact request remains on each evidence point.
        # Symbol/market/basis/contract still bind identity. Old decisions are not rewritten.
        reference=reference.split('?',1)[0]
        basis['observation_contract']='kis-calendar-date-reference-v1'
    basis.update(contract_version=contract['version'],source_ref=reference)
    return basis


def verified_points(sources,time_policy,as_of):
    points=[];reasons=[]
    for s in sources:
        if s.get('kind')!='daily_bar':continue
        try:
            contract=time_policy.get('price_contracts',{}).get(s.get('provider'),{})
            if contract.get('usage')!='eod_research':raise ValueError('paper_requires_eod_research')
            if s.get('integrity_error') or identity(s['raw'])!=s.get('raw_hash'):raise ValueError('source_hash_mismatch')
            validity=source_validity(s,time_policy,as_of)
            if validity['state']!='fresh':raise ValueError(validity['reason'])
            collected=instant(s['collected_at'])
            if collected>instant(as_of):raise ValueError('collection_time_order')
            sessions={x['trading_day']:x for x in time_policy['calendars'][s['exchange']]['sessions']}
            if s.get('provider')=='kis_daily':
                from .kis_prices import verify_source
                if not verify_source(s,time_policy):raise ValueError('paper_kis_source_unverified')
            basis=observation_basis(s,contract)
            basis_hash=identity(basis);asset=identity({k:s[k] for k in ('provider','symbol','market')})
            if len(s['raw'].get('observations',[]))>64:raise ValueError('paper_history_limit')
            for obs in s['raw'].get('observations',[]):
                session=sessions.get(obs.get('trading_day'))
                if not session:continue
                ended=instant(session['close']);at=instant(obs['at']) if obs.get('at') else ended if s.get('provider')=='kis_daily' and s.get('precision')=='date' else instant(None);price=obs.get('close')
                if at.astimezone(ZoneInfo(s['timezone'])).date().isoformat()!=obs['trading_day']:continue
                if ended+timedelta(seconds=contract['confirmation_grace_seconds'])>collected or at>collected:continue
                if obs.get('session_close_at')!=session['close']:continue
                if type(price) not in (int,float) or not math.isfinite(price) or price<=0:continue
                point={'asset':asset,'basis':basis,'basis_hash':basis_hash,'symbol':s['symbol'],'market':s['market'],
                       'provider':s['provider'],'currency':s['currency'],'price_basis':s['price_basis'],
                       'price':price,'trading_day':obs['trading_day'],'ended_at':ended.isoformat(),'provider_at':obs.get('at'),
                       'collected_at':s['collected_at'],'source_ref':s['source_ref'],'source_id':s['source_id'],'raw_hash':s['raw_hash'],
                       'calendar_evidence_hash':time_policy.get('calendar_evidence_hash'),
                       'session_evidence':session,'price_contract':contract,
                       'split_events':s['raw'].get('provider_response',{}).get('chart',{}).get('result',[{}])[0].get('events',{}).get('splits',{})}
                point['id']=identity({k:point[k] for k in ('asset','basis_hash','ended_at','price')})
                points.append(point)
        except (ValueError,KeyError,TypeError,IndexError,AttributeError) as exc:
            reasons.append(str(exc) if isinstance(exc,ValueError) else 'paper_source_invalid')
    return points,sorted(set(reasons))


def make_decisions(candidate,receipt):
    p=candidate.get('paper_policy')
    if receipt['outcome'] not in ('published','partial') or not paper_policy_valid(p) or not receipt.get('committed_at'):return []
    decided=instant(receipt['committed_at']);decisions=[]
    for r in candidate['records']:
        if receipt.get('daily_selection') and r['record_id'] not in receipt['daily_selection']['selected_record_ids']:continue
        if r['qualification']!='eligible' or instant(r['valid_until'])<=decided:continue
        for s in r['sources']:
            if s.get('kind')!='daily_bar' or s.get('validity',{}).get('usage')!='eod_research':continue
            try:
                obs=s['raw']['observations'][-1]
                ended=instant(s['session_close_at']);collected=instant(s['collected_at'])
                if ended>=decided or collected>decided or instant(obs['session_close_at'])!=ended:continue
                contract=candidate.get('price_contracts',{}).get(s.get('provider'))
                if not contract:continue
                basis=observation_basis(s,contract)
                key={'asset':identity({k:s[k] for k in ('provider','symbol','market')}),'basis_hash':identity(basis),
                     'entry_ended_at':ended.isoformat(),'entry_price':obs['close'],'paper_policy_hash':identity(p),
                     'strategy_version':candidate.get('strategy_version')}
                d=dict(key,decision_id=identity(key),record_id=r['record_id'],publication_id=candidate['candidate_id'],
                       decided_at=decided.isoformat(),stored_at=utcnow(),entry_known_at=s['collected_at'],symbol=s['symbol'],market=s['market'],
                       currency=s['currency'],basis=basis,price_contract=contract,policy_version=candidate['policy_version'],
                       input_hash=candidate['input_hash'],source_id=s['source_id'],raw_hash=s['raw_hash'],provider_at=s.get('provider_at'),
                       entry_trading_day=s['trading_day'],paper_policy=p,qualification='eligible',
                       calendar_evidence_hash=s['validity'].get('calendar_evidence_hash'))
                decisions.append(d)
            except (ValueError,KeyError,TypeError,IndexError):continue
    return decisions


def calculate(d,entries,future,basis_changed,metadata_changed=False):
    row={'decision_id':d['decision_id'],'record_id':d['record_id'],'publication_id':d['publication_id'],'symbol':d['symbol'],
         'decided_at':d['decided_at'],'entry_price':d['entry_price'],'entry_known_at':d['entry_known_at'],
         'currency':d['currency'],'price_basis':d['basis']['price_basis'],'paper_policy':d['paper_policy'],
         'observed_at':None,'net_return_pct':None,'state':'waiting','reason':'후속 완료 관측 대기'}
    if any(p['price']!=d['entry_price'] for p in entries):
        return dict(row,state='blocked',reason='진입 기준 봉이 수정되어 가격 기준 재확인 필요')
    if basis_changed:return dict(row,state='blocked',reason='공급자·통화·가격 기준 변경으로 보류')
    if metadata_changed:return dict(row,state='blocked',reason='가격 조정 정보가 추가·정정돼 기준 재확인 필요')
    if not future:
        return dict(row,state='blocked',reason='공급자·통화·가격 기준 변경으로 보류') if basis_changed else row
    first=future[0]
    if len(future)>1 and future[1]['ended_at']==first['ended_at'] and future[1]['price']!=first['price']:
        return dict(row,state='blocked',reason='같은 후속 봉의 서로 다른 가격으로 보류')
    if first.get('split_events'):
        try:
            if any(instant(d['decided_at']).timestamp()<float(e.get('date',key))<=instant(first['ended_at']).timestamp() for key,e in first['split_events'].items()):
                return dict(row,state='blocked',reason='주식 분할 구간의 가격 기준 재확인 필요')
        except (ValueError,TypeError,AttributeError):return dict(row,state='blocked',reason='가격 조정 정보 미확인')
    return dict(row,state='observed',reason='후속 완료 관측',observed_at=first['ended_at'],
                observed_price=first['price'],observation_id=first['id'],source_ref=first['source_ref'],raw_hash=first['raw_hash'],
                net_return_pct=(first['price']/d['entry_price']-1)*100-d['paper_policy']['round_trip_cost_bps']/100)


def advance(a,r,envelope,time_policy,receipt,*,checkpoint=None):
    def mark(name):
        if checkpoint:checkpoint(name)
    new=0;capture_reasons=[]
    current_candidate=analysis_store.candidate(a,receipt['candidate_id'])
    if not paper_policy_valid(current_candidate.get('paper_policy')):capture_reasons.append('paper_policy_missing')
    for cid in paper_store.pending_jobs(a):
        published=query.receipt(r,cid)
        if not published:continue
        candidate=analysis_store.candidate(a,cid)
        if not paper_policy_valid(candidate.get('paper_policy')):capture_reasons.append('paper_policy_missing')
        decisions=make_decisions(candidate,published)
        if published['outcome'] in ('published','partial') and candidate['records'] and not decisions:
            capture_reasons.append('paper_entry_unverified')
        new+=paper_store.capture(a,cid,decisions)
    mark('after_decision_commit')
    points,reasons=verified_points(envelope['sources'],time_policy,envelope['completed_at'])
    paper_store.put_prices(a,points)
    rows=[]
    for d in paper_store.evaluation_page(a):rows.append(calculate(d,*paper_store.point_choices(a,d)))
    paper_store.save_results(a,rows)
    visible,total,evaluated=paper_store.projection(a)
    current_outcome=receipt['outcome']
    input_limits=[e for e in envelope.get('collection_errors',[]) if e.get('reason')=='provider_rate_limited' and 'recommendations' in e.get('scopes',[])]
    failed=current_outcome not in ('published','partial','zero')
    blocked=any(x['state']=='blocked' for x in visible)
    state=('partial' if failed or capture_reasons or reasons or blocked or input_limits else 'observed' if any(x['state']=='observed' for x in visible)
           else 'waiting' if total else 'zero' if current_outcome=='zero' else 'unavailable')
    document={'id':'automatic-eod','label':'일봉 기준 자동 모의 관측','state':state,'run_id':envelope['run_id'],
              'rows':visible,'total_decisions':total,'evaluated_decisions':evaluated,'new_decisions':new,
              'reviewed_this_cycle':len(rows),'rotating_review_backlog':max(0,total-len(rows)),
              'summary':('모의 비용·진입 정책 확인 필요 · 신규 판단 미생성' if 'paper_policy_missing' in capture_reasons else '현재 가격 입력 확인 필요 · 이전 모의 결과 보존' if failed else '가격 기준 재확인 필요 · 이전 모의 결과 보존' if blocked else '후속 완료 관측 대기' if state=='waiting' else '모의 판단 0건' if state=='zero' else f'모의 판단 {total}건 · 최근 최대100건 표시'),
              'last_attempt':{'outcome':current_outcome,'reasons':sorted(set(capture_reasons+reasons))},
              'input_limits':input_limits,
              'limitation':'판단 당시에 확인한 과거 종가를 가정 진입 기준으로 고정했어. 해당 가격에 실제 체결된 거래가 아니며, 당시 비용·통화·가격 기준을 유지해.'}
    publication.publish_document(r,'performance','automatic-eod',document)
    mark('after_performance_commit')
    return {'state':state,'total_decisions':total,'new_decisions':new,'reasons':document['last_attempt']['reasons']}
