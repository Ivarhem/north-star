"""Explicit synthetic repetition of P1 commands; never called by GET or cycle."""
import json,sqlite3
from . import paper_plan as contract,paper_run_store as store,paper_simulation,publication
from .domain import canonical,identity,instant,utcnow,candidate_identity
from .paper_risk import decimal,money

BAD={'blocked','unknown','unfilled','failed','expired'}
OPEN={'open','partial','unknown','unfilled'}


def projection(p,s):
    observations=s['interventions'];times=[x.get('seconds') for x in observations];costs=[x.get('cost') for x in observations]
    remaining=contract.steps(p)[s['cursor']:s['cursor']+1]
    active=remaining[0]['cycle_id'] if remaining and s['state'] in ('running','interrupted','waiting_input','input_rejected') and instant(remaining[0]['as_of'])<=instant(s['through']) else s['current_cycle']
    return {'id':'paper-repeat:'+p['plan_id'],'kind':'paper_repeat','mode':'paper','synthetic':True,
      'plan_id':p['plan_id'],'evaluation_id':p['evaluation_id'],'plan_hash':identity(p),'revision':s['revision'],
      'state':s['state'],'cursor':s['cursor'],'total_commands':len(contract.steps(p)),
      'current_cycle':active,'last_attempt':s['last_attempt'],'last_normal_cycle':s['last_normal_cycle'],
      'last_issue':s['last_issue'],'open_orders':s['open_orders'],'invocations':s['invocations'],'recovery_attempts':s['recoveries'],
      'last_observed_at':s['observed_at'],'virtual_through':s['through'],'recent_steps':list(s['results'].values())[-20:],
      'interventions':{'recorded_count':len(observations),'seconds':sum(times) if times and all(t is not None for t in times) else None,
        'cost':money(sum((decimal(c) for c in costs))) if costs and all(c is not None for c in costs) else None,
        'currency':p['declaration']['currency'],'scope':'explicit_observations_only'},
      'label':'합성 반복 모의 실행','rows':[],
      'summary':'사전에 정한 합성 계획의 처리 기록 · 실제 반복 운용이나 수익성 검증 아님'}


def publish(a,r,key):
    with store.transaction(a) as db:p,s=store.get(db,key);doc=projection(p,s)
    publication.publish_document(r,'performance',doc['id'],doc)
    return doc


def register(a,r,p,clock):
    contract.validate(p);observed=clock()
    with store.transaction(a) as db:
        row=db.execute('SELECT id,plan_hash FROM paper_plans WHERE evaluation_id=? OR id=?',(p['evaluation_id'],p['plan_id'])).fetchone()
        if row:
            if row!=(p['plan_id'],identity(p)):raise ValueError('plan_ownership_or_identity_conflict')
        else:
            if db.execute('SELECT 1 FROM paper_simulations WHERE id=?',(p['evaluation_id'],)).fetchone():raise ValueError('existing_evaluation_not_adopted')
            # Bind only an existing verified publication; future prices are slots.
            paper_simulation.anchor(db,r,{'decision_id':p['decision_id']},p['declaration'])
            s={'revision':1,'cursor':0,'state':'registered','current_cycle':None,'through':p['declaration']['declared_at'],
               'results':{},'open_orders':0,'last_normal_cycle':None,'last_issue':None,'last_attempt':None,
               'invocations':0,'recoveries':0,'interventions':[],'observed_at':observed}
            db.execute('INSERT INTO paper_plans VALUES(?,?,?,?,?)',(p['plan_id'],p['evaluation_id'],identity(p),canonical(p),canonical(s)))
    return publish(a,r,p['plan_id'])


def check_inputs(db,p,inputs):
    if not isinstance(inputs,dict) or set(inputs)-{x['slot_id'] for x in p['input_slots']}:raise ValueError('unknown_input_slot')
    for slot,cid in inputs.items():
        if not isinstance(cid,str) or not cid:raise ValueError('candidate_identity_missing')
        row=db.execute('SELECT candidate_id FROM paper_plan_bindings WHERE plan_id=? AND slot_id=?',(p['plan_id'],slot)).fetchone()
        if row and row[0]!=cid:raise ValueError('input_binding_conflict')


def prepare(a,p,step,inputs,clock):
    with store.transaction(a) as db:
        cid=None
        _,saved=store.get(db,p['plan_id'])
        retry_done=bool(step.get('retry_of') and saved['results'][step['retry_of']]['event']['state'] not in BAD)
        if step.get('input_slot') and not retry_done:
            slot=next(x for x in p['input_slots'] if x['slot_id']==step['input_slot'])
            row=db.execute('SELECT candidate_id,candidate_hash FROM paper_plan_bindings WHERE plan_id=? AND slot_id=?',(p['plan_id'],slot['slot_id'])).fetchone()
            if row:cid,saved_hash=row
            else:cid=inputs.get(slot['slot_id']);saved_hash=None
            if not row and not cid and slot['on_missing']=='wait':raise ValueError('input_waiting')
            if cid:
                raw=db.execute('SELECT payload FROM candidates WHERE id=?',(cid,)).fetchone()
                if not raw:raise ValueError('price_candidate_missing')
                c=json.loads(raw[0]);digest=identity(c)
                if row and digest!=saved_hash:raise ValueError('bound_input_modified')
                if c.get('synthetic') is not True or c.get('scope')!='recommendations' or candidate_identity(c)!=cid:raise ValueError('price_candidate_integrity')
                if not instant(slot['available_from'])<=instant(c['analysis_completed_at'])<=instant(step['as_of']):raise ValueError('input_not_available_at_step')
                if not row:
                    db.execute('INSERT INTO paper_plan_bindings VALUES(?,?,?,?,?)',(p['plan_id'],slot['slot_id'],cid,digest,clock()))
            elif not row:db.execute('INSERT INTO paper_plan_bindings VALUES(?,?,?,?,?)',(p['plan_id'],slot['slot_id'],None,None,clock()))
        req=contract.command(p,step,cid)
        row=db.execute('SELECT request_hash,request FROM paper_plan_commands WHERE plan_id=? AND step_id=?',(p['plan_id'],step['step_id'])).fetchone()
        if row:
            if row[0]!=identity(req) or identity(json.loads(row[1]))!=row[0]:raise ValueError('prepared_command_conflict')
        else:db.execute('INSERT INTO paper_plan_commands VALUES(?,?,?,?,?,NULL)',(p['plan_id'],step['step_id'],req['command_id'],identity(req),canonical(req)))
        if retry_done:store.terminate(db,p,req,{'state':'skipped','reason':'retry_not_needed','origin':'runner','command_id':req['command_id'],'as_of':req['as_of']})
    return req


def execute(a,r,p,step,req,checkpoint):
    with store.transaction(a) as db:
        row=db.execute('SELECT event FROM paper_plan_commands WHERE plan_id=? AND step_id=?',(p['plan_id'],step['step_id'])).fetchone()
        cached=json.loads(row[0]) if row and row[0] else None
        if cached and cached.get('origin')=='runner':return cached
        if step.get('retry_of'):
            _,s=store.get(db,p['plan_id']);earlier=s['results'][step['retry_of']]['event']
            if earlier['state'] not in BAD:return store.terminate(db,p,req,{'state':'skipped','reason':'retry_not_needed','origin':'runner','command_id':req['command_id'],'as_of':req['as_of']})
    try:
        # No parent SQLite transaction across this call. Ignore its latest-document
        # return: replay may refer to a different successful command.
        paper_simulation.run(a,r,req,isolated=True,checkpoint=checkpoint)
    except ValueError as exc:
        with store.transaction(a) as db:
            if store.event(db,p,req):raise # A committed command with failed publication needs recovery.
            return store.terminate(db,p,req,{'state':'failed','reason':str(exc),'origin':'runner','command_id':req['command_id'],'as_of':req['as_of']})
    with store.transaction(a) as db:found=store.event(db,p,req)
    if not found:raise ValueError('durable_command_event_missing')
    return found


def reconcile(a,p,step,req,found,clock,*,advance):
    with store.transaction(a) as db:
        _,s=store.get(db,p['plan_id']);allsteps=contract.steps(p);index=next(i for i,x in enumerate(allsteps) if x['step_id']==step['step_id'])
        if advance and s['cursor']!=index:raise ValueError('plan_progress_conflict')
        # Persist the command event, not the simulation's latest last_attempt.
        row=db.execute('SELECT event FROM paper_plan_commands WHERE plan_id=? AND step_id=?',(p['plan_id'],step['step_id'])).fetchone()
        if row[0] and json.loads(row[0])!=found:raise ValueError('reconciled_event_changed')
        db.execute('UPDATE paper_plan_commands SET event=? WHERE plan_id=? AND step_id=?',(canonical(found),p['plan_id'],step['step_id']))
        observed=clock();receipt={'step_id':step['step_id'],'cycle_id':step['cycle_id'],'attempt':step['attempt'],
             'request_hash':identity(req),'event':found,'observed_at':observed}
        if advance:s['results'][step['step_id']]=receipt;s['cursor']+=1
        s['last_attempt']=dict(state=found['state'],reason=found['reason'],step_id=step['step_id'],as_of=step['as_of'],observed_at=observed)
        if found['state'] in BAD:s['last_issue']=s['results'].get(step['step_id'],receipt)
        row=db.execute('SELECT payload FROM paper_simulations WHERE id=?',(p['evaluation_id'],)).fetchone();sim=json.loads(row[0]) if row else {}
        s['open_orders']=sum(1 for o in sim.get('orders',[]) if o['status'] in OPEN and o['remaining']>0)
        cycle=step['cycle_id'];s['current_cycle']=cycle
        if advance and (s['cursor']==len(allsteps) or allsteps[s['cursor']]['cycle_id']!=cycle):
            group=[s['results'][x['step_id']] for x in allsteps if x['cycle_id']==cycle]
            if cycle!='$declaration' and not s['open_orders'] and all(x['event']['state'] not in BAD for x in group):
                s['last_normal_cycle']={'cycle_id':cycle,'virtual_at':step['as_of'],'observed_at':observed,
                    'simulation_revision':sim.get('revision'),'metrics':(sim.get('last_valid_result'))}
        s['state']='running';s['observed_at']=observed;store.save(db,p,s)


def finish(a,p,clock,state=None,reason=None):
    with store.transaction(a) as db:
        _,s=store.get(db,p['plan_id']);complete=s['cursor']==len(contract.steps(p))
        s['state']=state or (('partial' if s['open_orders'] or any(x['event']['state'] in BAD for x in s['results'].values()) else 'completed') if complete else 'waiting_cycle')
        if not reason and s['last_attempt'] and s['last_attempt']['state']=='running':
            reason='no_pending_commands' if complete else 'awaiting_planned_time'
        if reason:s['last_attempt']={'state':s['state'],'reason':reason,'observed_at':clock(),'as_of':s['through']}
        s['observed_at']=clock();store.save(db,p,s)


def intervention(a,p,request,clock):
    value=request['observation'];allowed={'id','kind','started_at','ended_at','cost','currency','evidence_ref'}
    if set(value)-allowed or not value.get('id') or value.get('kind') not in ('inspection','input_supplied','manual_resume'):raise ValueError('intervention_contract')
    observed=dict(value,observed_at=clock());observed['seconds']=None
    if value.get('started_at') or value.get('ended_at'):
        seconds=(instant(value['ended_at'])-instant(value['started_at'])).total_seconds()
        if seconds<0 or instant(value['ended_at'])>instant(observed['observed_at']) or not value.get('evidence_ref'):raise ValueError('intervention_evidence')
        observed['seconds']=seconds
    if value.get('cost') is not None:
        if decimal(value['cost'])<0 or value.get('currency')!=p['declaration']['currency'] or not value.get('evidence_ref'):raise ValueError('intervention_cost')
        observed['cost']=money(value['cost'])
    with store.transaction(a) as db:
        _,s=store.get(db,p['plan_id']);row=db.execute('SELECT payload FROM paper_plan_interventions WHERE plan_id=? AND id=?',(p['plan_id'],value['id'])).fetchone()
        if row:
            if json.loads(row[0])['input']!=value:raise ValueError('intervention_identity_conflict')
            return
        if len(s['interventions'])>=100:raise ValueError('intervention_limit')
        db.execute('INSERT INTO paper_plan_interventions VALUES(?,?,?)',(p['plan_id'],value['id'],canonical({'input':value,'observed':observed})))
        s['interventions'].append(observed);s['observed_at']=clock();store.save(db,p,s)


def run(a,r,request,*,isolated=False,checkpoint=None,clock=utcnow):
    if not isolated or request.get('mode')!='paper' or request.get('synthetic') is not True:raise ValueError('isolated_paper_plan_only')
    if request.get('schema')!='pt.paper_repeat.v1' or len(canonical(request))>200000:raise ValueError('repeat_request_contract')
    action=request.get('action');check=checkpoint or (lambda *_:None)
    fields={'register':{'plan'},'advance':{'plan_id','through','inputs'},'reconcile':{'plan_id','step_id'},'intervention':{'plan_id','observation'}}
    if action not in fields or set(request)-({'schema','mode','synthetic','action'}|fields[action]):raise ValueError('repeat_request_fields')
    if action=='register':return register(a,r,request['plan'],clock)
    with store.transaction(a) as db:p,s=store.get(db,request['plan_id'])
    with store.lease(a,p['evaluation_id']):
        if action=='intervention':intervention(a,p,request,clock);return publish(a,r,p['plan_id'])
        if action not in ('advance','reconcile'):raise ValueError('repeat_action')
        inputs=request.get('inputs',{})
        with store.transaction(a) as db:
            p,s=store.get(db,p['plan_id']);check_inputs(db,p,inputs)
            through=request.get('through',s['through']);instant(through)
            if not instant(p['declaration']['declared_at'])<=instant(through)<=instant(p['declaration']['end_at']):raise ValueError('repeat_time_range')
            if instant(through)<instant(s['through']):raise ValueError('repeat_time_regression')
            if s['invocations']>=200:raise ValueError('repeat_invocation_limit')
            recovery=action=='reconcile' or s['state'] in ('running','interrupted')
            s['invocations']+=1;s['recoveries']+=int(recovery);s['state']='running';s['through']=through;s['observed_at']=clock()
            s['last_attempt']={'state':'running','reason':'recovery' if recovery else 'explicit_invocation','observed_at':s['observed_at'],'as_of':through}
            store.save(db,p,s)
        try:
            publish(a,r,p['plan_id'])
            if action=='reconcile':
                step=next((x for x in contract.steps(p) if x['step_id']==request['step_id']),None)
                if not step:raise ValueError('plan_step_missing')
                with store.transaction(a) as db:
                    row=db.execute('SELECT request FROM paper_plan_commands WHERE plan_id=? AND step_id=?',(p['plan_id'],step['step_id'])).fetchone()
                    _,s=store.get(db,p['plan_id'])
                    if not row or step['step_id'] not in s['results']:raise ValueError('step_not_reconciled_use_advance')
                    req=json.loads(row[0])
                prepare(a,p,step,{},clock) # Recheck frozen binding, never use latest.
                found=execute(a,r,p,step,req,check);reconcile(a,p,step,req,found,clock,advance=False)
            else:
                while True:
                    with store.transaction(a) as db:_,s=store.get(db,p['plan_id'])
                    steps=contract.steps(p)
                    if s['cursor']==len(steps) or instant(steps[s['cursor']]['as_of'])>instant(through):break
                    step=steps[s['cursor']]
                    try:req=prepare(a,p,step,inputs,clock)
                    except ValueError as exc:
                        finish(a,p,clock,'waiting_input' if str(exc)=='input_waiting' else 'input_rejected',str(exc))
                        return publish(a,r,p['plan_id'])
                    check('after_command_prepare')
                    found=execute(a,r,p,step,req,check)
                    check('before_progress_commit')
                    reconcile(a,p,step,req,found,clock,advance=True)
                    check('after_progress_commit')
            finish(a,p,clock)
            return publish(a,r,p['plan_id'])
        except Exception:
            finish(a,p,clock,'interrupted','command_or_publication_interrupted')
            try:publish(a,r,p['plan_id'])
            except sqlite3.Error:pass
            raise
