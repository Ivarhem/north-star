"""Price-reference decisions and calculations, independent of persistence.

Inputs must come from validated publication/evidence adapters. Results are reference
price observations, not fills or investment profit. IDs and legacy semantics are stable.
"""
import math
from .domain import identity, instant, utcnow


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


