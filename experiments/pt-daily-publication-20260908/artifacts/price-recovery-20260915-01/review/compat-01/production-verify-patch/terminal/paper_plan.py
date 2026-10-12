"""Finite synthetic repeat plan; no IO, strategy selection or future price IDs."""
from .domain import identity,instant,canonical
from .paper_risk import validate as validate_declaration


def validate(p):
    if p.get('schema')!='pt.paper_plan.v1' or p.get('mode')!='paper' or p.get('synthetic') is not True:raise ValueError('isolated_paper_plan_only')
    if len(canonical(p))>200000:raise ValueError('plan_input_limit')
    if set(p)!={'schema','mode','synthetic','plan_id','evaluation_id','decision_id','declaration','end_rule','steps','input_slots'}:raise ValueError('plan_fields')
    for k in ('plan_id','evaluation_id','decision_id'):
        if not isinstance(p.get(k),str) or not 0<len(p[k])<=128:raise ValueError('plan_identity')
    d=p['declaration'];validate_declaration(d)
    if d['evaluation_id']!=p['evaluation_id']:raise ValueError('plan_evaluation_mismatch')
    if p.get('end_rule')!='no_open_orders':raise ValueError('plan_end_rule')
    steps=p['steps'];slots=p['input_slots']
    if not isinstance(steps,list) or not 1<=len(steps)<=299:raise ValueError('plan_command_budget')
    if not isinstance(slots,list) or len(slots)>100:raise ValueError('plan_slot_limit')
    byslot={s['slot_id']:s for s in slots}
    if len(byslot)!=len(slots):raise ValueError('duplicate_input_slot')
    for s in slots:
        if set(s)!={'slot_id','available_from','available_until','on_missing'} or not isinstance(s['slot_id'],str) or not 0<len(s['slot_id'])<=128 or s['on_missing'] not in ('wait','record_failure'):raise ValueError('input_slot_contract')
        if not instant(d['start_at'])<=instant(s['available_from'])<=instant(s['available_until'])<=instant(d['end_at']):raise ValueError('input_slot_time')
    seen={};cycles=[];last=instant(d['declared_at']);orders=0;marks=set()
    for s in steps:
        op=s['operation'];at=instant(s['as_of'])
        allowed={'step_id','cycle_id','as_of','operation','attempt','retry_of','input_slot','order_step','side','quantity','valuation_slot'}
        if set(s)-allowed or not isinstance(s.get('step_id'),str) or not 0<len(s['step_id'])<=128 or s['step_id'].startswith('$') or s['step_id'] in seen:raise ValueError('plan_step_contract')
        if not max(last,instant(d['start_at']))<=at<=instant(d['end_at']):raise ValueError('plan_time_order')
        last=at
        if not isinstance(s.get('cycle_id'),str) or not 0<len(s['cycle_id'])<=128 or s['cycle_id'].startswith('$'):raise ValueError('plan_cycle_identity')
        if not cycles or cycles[-1]!=s['cycle_id']:
            if s['cycle_id'] in cycles:raise ValueError('plan_cycle_order')
            cycles.append(s['cycle_id'])
        if op not in ('hold','order','fill','cancel','mark','stop','resume'):raise ValueError('plan_operation')
        if op=='order':
            orders+=1
            if s.get('side') not in ('buy','sell') or type(s.get('quantity')) is not int or s['quantity']<=0:raise ValueError('plan_order_shape')
        elif 'side' in s or 'quantity' in s:raise ValueError('plan_unused_order_fields')
        if op in ('fill','cancel'):
            if seen.get(s.get('order_step'),{}).get('operation')!='order':raise ValueError('plan_order_reference')
        elif 'order_step' in s:raise ValueError('plan_unused_order_reference')
        if op in ('fill','mark'):
            slot=byslot.get(s.get('input_slot'))
            if not slot or not instant(slot['available_from'])<=at<=instant(slot['available_until']):raise ValueError('plan_input_reference')
        elif 'input_slot' in s:raise ValueError('plan_unused_input')
        if s.get('valuation_slot'):
            if op!='mark' or s['valuation_slot'] not in d['valuation_times'] or instant(s['valuation_slot'])>at:raise ValueError('plan_valuation_slot')
            if s['valuation_slot'] in marks and not s.get('retry_of'):raise ValueError('plan_duplicate_valuation')
            marks.add(s['valuation_slot'])
        attempt=s.get('attempt')
        if type(attempt) is not int or not 1<=attempt<=3:raise ValueError('plan_attempt_limit')
        if attempt>1:
            old=seen.get(s.get('retry_of'),{})
            if op not in ('fill','mark') or old.get('operation')!=op or old.get('attempt')!=attempt-1 or old.get('order_step')!=s.get('order_step') or old.get('valuation_slot')!=s.get('valuation_slot') or old.get('input_slot')==s.get('input_slot'):raise ValueError('plan_retry_contract')
        elif s.get('retry_of'):raise ValueError('plan_retry_contract')
        seen[s['step_id']]=s
    if orders>d['max_orders'] or len(marks)>100:raise ValueError('plan_command_budget')
    return p


def command_id(plan,step_id):return identity({'plan_hash':identity(plan),'step_id':step_id})


def command(p,s,candidate_id=None):
    req={'schema':'pt.paper_simulation.v1','mode':'paper','synthetic':True,'evaluation_id':p['evaluation_id'],
         'command_id':command_id(p,s['step_id']),'operation':s['operation'],'as_of':s['as_of']}
    if s['operation']=='declare':req.update(declaration=p['declaration'],decision_id=p['decision_id'])
    for k in ('side','quantity'):
        if k in s:req[k]=s[k]
    if 'order_step' in s:req['intent_id']=identity({'evaluation_id':p['evaluation_id'],'command_id':command_id(p,s['order_step'])})
    if candidate_id:req['price_candidate_id']=candidate_id
    if s.get('valuation_slot'):req['slot']=s['valuation_slot']
    return req


def steps(p):return [{'step_id':'$declare','cycle_id':'$declaration','operation':'declare','as_of':p['declaration']['declared_at'],'attempt':1}]+p['steps']
