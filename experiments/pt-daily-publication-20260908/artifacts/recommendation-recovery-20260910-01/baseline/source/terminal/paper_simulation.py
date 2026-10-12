"""Explicit isolated P1 command composition. Never called by daily cycle or GET."""
import copy,json
from datetime import timedelta
from . import analysis_store,query,publication,paper_order_store as store,paper_risk as risk,paper_execution as execution,paper_portfolio as portfolio
from .domain import identity,instant,candidate_identity
from .session_calendar import evaluation_policy
from .auto_performance import verified_points,make_decisions
from .policy import source_validity


def anchor(db,r,request,d):
    row=db.execute('SELECT payload FROM auto_paper_decisions WHERE id=?',(request['decision_id'],)).fetchone()
    if not row:raise ValueError('published_decision_missing')
    a=json.loads(row[0]);receipt=query.receipt(r,a['publication_id'])
    row=db.execute('SELECT payload FROM candidates WHERE id=?',(a['publication_id'],)).fetchone()
    c=json.loads(row[0]) if row else {}
    if c.get('synthetic') is not True or candidate_identity(c)!=c.get('candidate_id'):raise ValueError('synthetic_publication_required')
    record=next((x for x in c['records'] if x['record_id']==a['record_id']),None)
    if not receipt or receipt['outcome'] not in ('published','partial') or not receipt.get('committed_at'):raise ValueError('publication_unconfirmed')
    reproduced=next((x for x in make_decisions(c,receipt) if x['decision_id']==a['decision_id']),None)
    if not reproduced or any(a.get(k)!=reproduced.get(k) for k in ('entry_price','decided_at','basis_hash','raw_hash','input_hash','entry_known_at')):raise ValueError('decision_binding_mismatch')
    if not record or record['qualification']!='eligible':raise ValueError('decision_ineligible')
    if not instant(receipt['committed_at'])<=instant(a['decided_at'])<=instant(d['declared_at'])<instant(record['valid_until']):raise ValueError('decision_time_or_expiry')
    if instant(a['entry_known_at'])>instant(a['decided_at']):raise ValueError('entry_not_known')
    if any(a[k]!=d[k] for k in ('currency','symbol','market')) or c['policy_hash']!=identity(d['research_policy']) or c['strategy_version']!=d['strategy_version']:raise ValueError('declaration_publication_mismatch')
    source=next((s for s in record['sources'] if s['source_id']==a['source_id']),None)
    if not source or identity(source['raw'])!=a['raw_hash']:raise ValueError('anchor_source_mismatch')
    entry_point={'ended_at':a['entry_ended_at'],'price':a['entry_price'],'split_events':source['raw'].get('provider_response',{}).get('chart',{}).get('result',[{}])[0].get('events',{}).get('splits',{})}
    evidence={k:record.get(k) for k in ('title','facts','counterevidence')}
    evidence.update(source_ref=source['source_ref'],source_at=source.get('session_close_at'),collected_at=source['collected_at'])
    return dict(a,valid_until=record['valid_until'],policy_hash=c['policy_hash'],publication_committed_at=receipt['committed_at'],entry_point=entry_point,evidence=evidence)


def points(a,db,cid,s,as_of):
    if not cid:raise ValueError('price_input_missing')
    row=db.execute('SELECT payload FROM candidates WHERE id=?',(cid,)).fetchone()
    if not row:raise ValueError('price_candidate_missing')
    c=json.loads(row[0]);d=s['declaration']
    if candidate_identity(c)!=c.get('candidate_id') or c.get('synthetic') is not True:raise ValueError('price_candidate_integrity')
    if c['policy_hash']!=identity(d['research_policy']):raise ValueError('price_policy_changed')
    packet=c.get('calendar_evidence')
    if not analysis_store.verified_calendar(a,packet,d['research_policy'],c['run_id'],as_of):raise ValueError('calendar_evidence_unverified')
    p=evaluation_policy(d['research_policy'],packet,c['run_id'],as_of,True)
    sources={x['source_id']:x for r in c['records']+c['excluded'] for x in r.get('sources',[]) if x['kind']=='daily_bar'}
    if any(e.get('reason')=='provider_rate_limited' and 'recommendations' in e.get('scopes',[]) for e in c.get('input_reasons',[])):raise ValueError('provider_rate_limited')
    for source in sources.values():
        row=db.execute('SELECT payload FROM raw_sources WHERE id=?',(source['source_id'],)).fetchone()
        original=json.loads(row[0]) if row else {}
        if any(source.get(k)!=original.get(k) for k in ('raw','raw_hash','source_ref','symbol','market','currency','provider','price_basis')):raise ValueError('registered_source_mismatch')
    values,errors=verified_points(list(sources.values()),p,as_of)
    if errors:raise ValueError(errors[0])
    if not values:raise ValueError('price_input_missing')
    for point in values:
        if point['basis_hash']!=s['anchor']['basis_hash']:raise ValueError('price_basis_changed')
        source=sources[point['source_id']]
        obs=next(x for x in source['raw']['observations'] if x['session_close_at']==point['ended_at'])
        point['volume']=obs.get('volume')
        point['valuation_valid_until']=source_validity(source,p,as_of)['valid_until']
    # Later metadata may correct a previously used bar. Preserve original state,
    # hold new evaluation; unrelated response hashes do not invalidate accounting.
    used=[s['anchor']['entry_point']]+[f['point'] for o in s['orders'] for f in o['fills']]+([s['mark']] if s.get('mark') else [])
    for old in used:
        for new in values:
            if new['ended_at']==old['ended_at'] and risk.decimal(new['price'])!=risk.decimal(old['price']):raise ValueError('used_price_corrected')
            for key,event in new.get('split_events',{}).items():
                at=float(event.get('date',key))
                if instant(s['anchor']['entry_ended_at']).timestamp()<=at<=instant(old['ended_at']).timestamp() and event not in old.get('split_events',{}).values():raise ValueError('used_price_basis_corrected')
    return sorted(values,key=lambda x:instant(x['ended_at']))


def document(s):
    result=portfolio.metrics(s,s['as_of']);attempt=s['last_attempt'];bad=attempt['state'] in ('blocked','unknown','unfilled','failed')
    if bad:
        for k in ('unrealized_pnl','equity','total_pnl','net_return_pct','max_drawdown_pct','benchmark_return_pct'):result[k]=None
    elif result['equity'] is not None:s['last_valid_result']=copy.deepcopy(result)
    orders=copy.deepcopy(s['orders'])
    for order in orders:
        for f in order['fills']:
            point=f.pop('point')
            f['source_evidence']={k:point.get(k) for k in ('id','source_id','raw_hash','source_ref','basis_hash','calendar_evidence_hash','provider_at')}
    declaration={k:v for k,v in s['declaration'].items() if k!='research_policy'}
    declaration['research_policy_hash']=identity(s['declaration']['research_policy'])
    return {'id':'paper-simulation:'+s['declaration']['evaluation_id'],'kind':'paper_simulation','mode':'paper','synthetic':True,
            'label':'격리 모의 주문·잔고 평가','revision':s['revision'],'state':'partial' if bad or result['equity'] is None or result['max_drawdown_pct'] is None else 'completed',
            'summary':'합성 격리 모의 체결 · 실제 체결/투자 수익 아님','evaluation_id':s['declaration']['evaluation_id'],
            'declaration':declaration,'anchor':s['anchor'],'metrics':result,'last_attempt':attempt,
            'last_valid_result':s.get('last_valid_result'),'orders':orders,'transfers':s['transfers'],
            'rows':[],'limitation':'완료 봉을 참고한 가정 체결이며 실제 유동성·체결을 보증하지 않아. 평가 시점 누락은 낙폭 0이 아니야.'}


def apply(a,db,s,req):
    d=s['declaration'];op=req['operation'];at=req['as_of']
    if instant(at)<instant(s['as_of']) or not instant(d['start_at'])<=instant(at)<=instant(d['end_at']):raise ValueError('command_time_order')
    s['as_of']=at
    if op=='hold':return {'state':'hold','reason':'normal_hold_no_order'}
    if op in ('stop','resume'):
        s['stopped']=op=='stop';return {'state':'completed','reason':'risk_increase_stopped' if s['stopped'] else 'paper_resume_risk_rechecked_per_order'}
    if op=='deposit':
        amount=risk.decimal(req['amount'])
        if amount<=0 or len(s['transfers'])>=20:raise ValueError('deposit_contract')
        s['deposits']=risk.money(risk.decimal(s['deposits'])+amount);s['cash']=risk.money(risk.decimal(s['cash'])+amount)
        s['transfers'].append({'command_id':req['command_id'],'amount':risk.money(amount),'at':at,'kind':'synthetic_deposit_not_profit'})
        return {'state':'completed','reason':'synthetic_deposit'}
    if op=='order':
        side=req['side'];qty=req['quantity']
        if len(s['orders'])>=d['max_orders']:raise ValueError('order_limit')
        if side=='buy' and instant(at)>=instant(s['anchor']['valid_until']):raise ValueError('decision_expired')
        # New buy uses the price known at the anchored judgment; bounded TTL
        # prevents treating a stale judgment as a new recommendation.
        price=s['anchor']['entry_price'] if side=='buy' else (s.get('mark') or {}).get('price')
        if price is None:raise ValueError('price_input_missing')
        reasons=risk.assess(s,side,qty,price)
        if reasons:return {'state':'blocked','reason':reasons[0],'reasons':reasons}
        oid=identity({'evaluation_id':d['evaluation_id'],'command_id':req['command_id']})
        o={'intent_id':oid,'intent_at':at,'side':side,'quantity':qty,'remaining':qty,'reference_price':risk.money(price),
           'expires_at':min(instant(at)+timedelta(seconds=d['order_ttl_seconds']),instant(d['end_at'])).isoformat(),
           'status':'open','fills':[],'publication_id':s['anchor']['publication_id'],'record_id':s['anchor']['record_id'],
           'decision_id':s['anchor']['decision_id'],'risk_receipt':{'state':'pass','as_of':at,'declaration_hash':identity(d),'reasons':[]}}
        s['orders'].append(o);return {'state':'open','reason':'paper_intent_recorded','intent_id':oid}
    if op in ('cancel','fill'):
        o=next((x for x in s['orders'] if x['intent_id']==req['intent_id']),None)
        if not o:raise ValueError('intent_missing')
        if o['status'] in ('filled','cancelled','expired'):return {'state':o['status'],'reason':'intent_terminal'}
        if op=='cancel':o['status']='cancelled';return {'state':'cancelled','reason':'unfilled_reservation_released'}
        if instant(at)>instant(o['expires_at']):o['status']='expired';return {'state':'expired','reason':'intent_expired'}
        values=points(a,db,req.get('price_candidate_id'),s,at)
        outcome=execution.fill(s,o,values,at);o['status']=outcome['state'];o['last_reason']=outcome['reason']
        if 'fill' in outcome:
            f=outcome['fill'];portfolio.apply_fill(s,f);o['fills'].append(f);o['remaining']-=f['quantity'];s['mark']=values[-1]
            if risk.reserved(s)>risk.decimal(s['cash']):o['status']='cancelled';o['last_reason']='remaining_reservation_unaffordable'
        return {'state':o['status'],'reason':o['last_reason'],'intent_id':o['intent_id']}
    if op=='mark':
        values=points(a,db,req.get('price_candidate_id'),s,at);mark=values[-1]
        s['mark']=mark
        slot=req.get('slot')
        if slot:
            if slot not in d['valuation_times'] or instant(mark['ended_at'])!=instant(slot) or any(m['slot']==slot for m in s['marks']):raise ValueError('valuation_slot_conflict')
            if instant(slot)<=instant(d['start_at']):raise ValueError('valuation_before_start')
            s['marks'].append({'slot':slot,'equity':risk.money(risk.decimal(s['cash'])+risk.decimal(mark['price'])*s['quantity']),'point':mark})
        return {'state':'completed','reason':'paper_mark_recorded'}
    raise ValueError('paper_operation_unknown')


def run(a,r,request,*,isolated=False,checkpoint=None):
    if not isolated or request.get('synthetic') is not True or request.get('mode')!='paper':raise ValueError('isolated_paper_only')
    if request.get('schema')!='pt.paper_simulation.v1' or not request.get('command_id'):raise ValueError('simulation_command_contract')
    if len(json.dumps(request))>200000:raise ValueError('simulation_input_limit')
    key=request['evaluation_id'];mark=checkpoint or (lambda *_:None)
    with store.transaction(a) as db:
        from .paper_run_store import authorize
        authorize(db,key,request)
        repeated=store.repeated(db,key,request);s=store.state(db,key)
        if repeated:
            doc=store.latest(db,key)
        else:
            if s is None:
                if request['operation']!='declare':raise ValueError('evaluation_missing')
                d=request['declaration'];risk.validate(d)
                if d['evaluation_id']!=key or instant(request['as_of'])!=instant(d['declared_at']):raise ValueError('declaration_time_or_id')
                binding=anchor(db,r,request,d)
                s={'declaration':copy.deepcopy(d),'anchor':binding,'as_of':request['as_of'],'revision':0,'cash':risk.money(d['initial_cash']),
                   'quantity':0,'cost_basis':'0.000000','realized':'0.000000','fees':'0.000000','deposits':'0.000000',
                   'orders':[],'transfers':[],'marks':[],'mark':None,'stopped':False,'last_valid_result':None}
                attempt={'state':'completed','reason':'declaration_pinned'}
            else:
                if request['operation']=='declare':raise ValueError('declaration_immutable_new_evaluation_required')
                if s['revision']>=300:raise ValueError('evaluation_command_limit')
                prior=copy.deepcopy(s)
                try:attempt=apply(a,db,s,request)
                except (ValueError,KeyError,TypeError,OverflowError) as exc:
                    s=prior
                    if instant(s['as_of'])<=instant(request['as_of'])<=instant(s['declaration']['end_at']):s['as_of']=request['as_of']
                    attempt={'state':'blocked','reason':str(exc) if isinstance(exc,ValueError) else 'input_contract_invalid'}
            s['revision']+=1;s['last_attempt']=dict(attempt,command_id=request['command_id'],as_of=request['as_of'])
            doc=document(s);store.commit(db,s,request,doc)
    mark('after_intent_commit' if request['operation']=='order' else 'after_fill_commit' if request['operation']=='fill' else 'after_state_commit')
    # Publisher's monotone revision check prevents old outbox replay overtaking a
    # newer command after the analysis transaction has released its writer lock.
    publication.publish_document(r,'performance',doc['id'],doc)
    mark('after_publication_commit')
    return doc
