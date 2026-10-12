"""Validate normalized EOD evidence without storage or publication side effects."""
import math
from datetime import timedelta
from zoneinfo import ZoneInfo
from .domain import identity, instant
from .policy import source_validity
from .observation_model import observation_basis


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


