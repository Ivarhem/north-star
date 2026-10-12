"""Finite daily discovery acquisition. One process, durable first slot claims, no retry loops."""
import copy,hashlib,time
from collections import Counter
from . import universe_master as master,universe_store as store
from .domain import identity,instant
from .provider_throttle import Requests,RateLimited
from .universe_screen import selection,metrics,apply_context
from . import kis_prices,session_calendar
from .policy import source_validity

def rules(policy):
    r=policy.get('universe',{})
    if r.get('version')!='universe-screen-v1' or not r.get('source_ref'):raise ValueError('universe_policy_missing')
    if not 3600<=r.get('registry_max_age_seconds',0)<=604800:raise ValueError('universe_registry_age_policy')
    budgets=r.get('markets',{})
    if not budgets or not set(budgets)<= {'KR','US'}:raise ValueError('universe_market_budget')
    from .recommendation_selection import rules as selection_rules
    selection_config=selection_rules(policy)
    if selection_config and set(budgets)!=set(selection_config['markets']):raise ValueError('universe_selection_market_conflict')
    for b in budgets.values():
        if type(b.get('requests')) is not int or not 1<=b['requests']<=400 or not 16<=b.get('seconds',0)<=600 or not .25<=b.get('rotation_fraction',0)<=1:
            raise ValueError('universe_market_budget')
    if sum(b['requests'] for b in budgets.values())>400 or sum(b['seconds'] for b in budgets.values())>1200:raise ValueError('universe_total_budget')
    return r

def cached_valid(path,source,row,policy,memo=None):
    memo={} if memo is None else memo
    if not source or source.get('provider')!='kis_daily':return None
    spec=source.get('raw',{}).get('request',{}).get('spec',{})
    rid=spec.get('registry_id')
    if not rid:return None
    if rid not in memo:
        packet=store.get(path,'universe_registry',rid)
        memo[rid]={r['key']:r for r in packet['rows'] if r['supported']} if packet else {}
    oldrow=memo[rid].get(row['key'])
    # Same current membership/asset meaning; retrieval metadata may differ.
    fields=('symbol','provider_symbol','market','exchange','timezone','currency','security_type','share_class','expected_master_rsym')
    if not oldrow or any(oldrow[k]!=row[k] for k in fields):return None
    try:original=master.instrument(oldrow,rid,policy)
    except ValueError:return None # old registry without current risk evidence cannot qualify a cache
    context={'bindings':{rid+':'+row['key']:original},'instruments':{row['symbol']:original},'calendar_hashes':[]}
    import sqlite3,json
    from contextlib import closing
    with closing(sqlite3.connect(path)) as db:
        found=db.execute('SELECT payload FROM calendar_evidence WHERE id=?',(source.get('calendar_evidence_hash'),)).fetchone()
    if not found:return None
    packet=json.loads(found[0]);oldcal=packet['calendars'].get(source['exchange'],{})
    if packet.get('evidence_hash')!=source.get('calendar_evidence_hash') or not session_calendar.valid(packet,policy,packet.get('run_id'),packet.get('generated_at')):return None
    current=policy.get('calendars',{}).get(source['exchange'],{})
    olddays={s['trading_day']:s for s in oldcal.get('sessions',[])};days={s['trading_day']:s for s in current.get('sessions',[])}
    obs=source['raw'].get('history_observations',source['raw'].get('observations',[]))
    if packet.get('rules_hash')!=identity(policy.get('calendar_rules',{})) or not obs or any(
        o['trading_day'] not in days or days[o['trading_day']]!=olddays.get(o['trading_day']) for o in obs):return None
    context['calendar_hashes']=[source.get('calendar_evidence_hash')]
    effective=apply_context(policy,context)
    normalized=dict(source,source_id=identity({'ref':source['source_ref'],'raw_hash':identity(source['raw'])}))
    if not kis_prices.verify_source(normalized,effective):return None
    return effective

def refresh(path,run_id,policy,clock,fetcher):
    requests=Requests(path,run_id,fetcher,clock);documents={};error=None
    try:
        for market,(file,_) in master.files_for(rules(policy)['markets']).items():
            url=master.ROOT+file;r=requests.fetch(url,{})
            if r['status']!=200:raise ValueError('master_download_failed')
            receipt={'url':url,'status':200,'sha256':hashlib.sha256(r['body']).hexdigest(),
                     'retrieved_at':clock(),'http_last_modified':r.get('modified'),'provider_basis_day':None}
            documents[market]=(r['body'],receipt)
        packet=master.build(documents,clock(),rules(policy)['markets']);store.save_registry(path,packet,documents)
    except (ValueError,OSError,KeyError,RateLimited) as exc:
        error=exc.evidence if isinstance(exc,RateLimited) else {'reason':'master_refresh_invalid'}
        current=store.get(path,'universe_metadata','current_registry','key')
        packet=store.get(path,'universe_registry',current['id']) if current else None
    note={'run_id':run_id,'at':clock(),'state':'failed_last_registry_preserved' if error else 'complete','error':error,
          'registry_id':packet['registry_id'] if packet else None}
    store.metadata(path,'last_registry_attempt',note)
    if packet and not 0<=(instant(clock())-instant(packet['retrieved_at'])).total_seconds()<=rules(policy)['registry_max_age_seconds']:
        note=dict(note,state='registry_expired',error={'reason':'registry_age_exceeded'});packet=None
    return packet,note

def run(path,manifest,run_id,worker,kwargs):
    policy=kwargs.get('policy')
    if policy is None:
        from .service import load_policy
        policy=load_policy()
        kwargs=dict(kwargs,policy=policy)
    rules(policy)
    digest=identity({'manifest':manifest,'policy':policy})
    with store.lock(path):
        saved=store.run(path,run_id,digest)
        if saved and saved.get('bundle'):return saved['bundle']
        result=worker(path,manifest,run_id,**kwargs)
        saved=store.run(path,run_id,digest)
        saved['bundle']=result;store.save_run(path,run_id,digest,saved)
        return result

def collect_prices(path,manifest,run_id,policy,clock,calendar,kis_client,master_fetcher,monotonic,checkpoint):
    r=rules(policy);digest=identity({'manifest':manifest,'policy':{k:v for k,v in policy.items() if k not in ('calendars','calendar_evidence_hash','calendar_errors')}})
    # The caller passes the stable configured policy separately for run identity.
    stable=manifest['_universe_policy'];digest=identity({'manifest':{k:v for k,v in manifest.items() if k!='_universe_policy'},'policy':stable})
    saved=store.run(path,run_id,digest)
    if not saved:
        packet,note=refresh(path,run_id,policy,clock,master_fetcher)
        hist=store.assets(path);specs=[];supported=[];excluded_rules=Counter()
        if packet:
            for row in packet['rows']:
                if not row['supported'] or row['market'] not in r['markets']:continue
                try:master.instrument(row,packet['registry_id'],policy);supported.append(row)
                except ValueError:excluded_rules[row['market']]+=1
            for market,b in r['markets'].items():
                chosen=selection([row for row in supported if row['market']==market],hist,b['requests'],b['rotation_fraction'])
                specs.extend(master.instrument(row,packet['registry_id'],policy) for row in chosen)
        saved={'started_at':clock(),'registry_id':packet['registry_id'] if packet else None,'registry_attempt':note,
               'specs':specs,'identity_unavailable':dict(excluded_rules)}
        store.save_run(path,run_id,digest,saved)
    packet=store.get(path,'universe_registry',saved['registry_id']) if saved['registry_id'] else None
    entries={row['key']:row for row in packet['rows'] if row['supported']} if packet else {}
    bindings={spec['registry_id']+':'+spec['market']+':'+spec['symbol']:spec for spec in saved['specs']}
    effective=apply_context(policy,{'bindings':bindings,'instruments':{s['symbol']:s for s in saved['specs']},'calendar_hashes':[]})
    client=kis_client
    def fetch(url,headers):
        nonlocal client
        if client is None:
            from .kis_transport import Client
            client=Client(instruments=effective['price_contracts']['kis_daily']['instruments'])
        # An injected client must use the exact registry quote catalog as well.
        client.instruments=effective['price_contracts']['kis_daily']['instruments']
        if client.cache_mode!='legacy_readonly':raise ValueError('kis_universe_readonly_cache_required')
        if client.interval<1:raise ValueError('kis_universe_interval_required')
        return client.fetch(url,headers)
    requests=Requests(path,run_id,fetch,clock)
    memo={};history=store.assets(path);previous=store.slots(path,run_id);halt=False;errors=[];sources=[]
    deadlines={};elapsed=saved.setdefault('elapsed_seconds',{})
    for spec in saved['specs']:
        market=spec['market'];key=market+':'+spec['symbol']
        if market not in deadlines:deadlines[market]=monotonic()+max(0,r['markets'][market]['seconds']-elapsed.get(market,0))
        old=previous.get(key)
        if old:
            if old['state']=='inflight':
                old={'state':'unknown','reason':'request_outcome_unknown_after_interruption','network_requested':None}
                store.slot(path,run_id,key,old)
            if old.get('source'):sources.append(old['source'])
            else:errors.append(dict(old,source_ref='registry:'+key,scopes=['recommendations','gainers'],input_kind='price'))
            continue
        source=history.get(key,{}).get('source')
        cached_policy=cached_valid(path,source,entries[key],effective,memo) if source else None
        if cached_policy and source_validity(source,cached_policy,clock())['state']=='fresh':
            store.slot(path,run_id,key,{'state':'cache','source':source,'network_requested':False});sources.append(source);continue
        # Client failures are sticky for this provider. Never claim another symbol
        # that its transport will refuse without a HTTP attempt.
        if client and client.failed:halt=True
        if halt or deadlines[market]-monotonic()<16:
            slot={'state':'deferred','reason':'provider_stopped' if halt else 'market_time_budget','network_requested':False}
            store.slot(path,run_id,key,slot);errors.append(dict(slot,source_ref='registry:'+key,scopes=['recommendations','gainers'],input_kind='price'));continue
        req=None;claimed=False;t0=monotonic();sent_before=client.quote_requests if client else 0
        try:
            req=kis_prices.request(spec,effective,clock())
            # Check persisted cooldown before claim/transport (no token access while waiting).
            from urllib.parse import urlsplit
            from .analysis_store import provider_cooldown
            prior=provider_cooldown(path,urlsplit(req['url']).hostname)
            if prior and instant(clock())<instant(prior['retry_at']):raise RateLimited(prior,'persisted_cooldown')
            store.slot(path,run_id,key,{'state':'inflight','network_requested':None,'request':req});claimed=True
            if checkpoint:checkpoint('after_request_claim')
            response=requests.fetch(req['url'],{})
            if response['status']!=200:raise ValueError('kis_quote_response_failed')
            source=kis_prices.parse(response['body'],spec,effective,clock(),actual_request=req)
            source['calendar_evidence_hash']=calendar['evidence_hash']
            if source_validity(source,effective,clock())['state']!='fresh':raise ValueError('kis_current_validity_failed')
            slot={'state':'success','source':source,'network_requested':True,'screen':metrics(source)}
            store.slot(path,run_id,key,slot);sources.append(source)
            if checkpoint:checkpoint('after_quote_saved')
        except RateLimited as exc:
            halt=True;slot=dict(exc.evidence,state='failed' if claimed else 'deferred',network_requested=bool(client and client.quote_requests>sent_before))
            store.slot(path,run_id,key,slot);errors.append(dict(slot,source_ref=req['url'] if req else 'registry:'+key,scopes=['recommendations','gainers'],input_kind='price'))
        except (ValueError,OSError,KeyError,TypeError) as exc:
            code=str(exc);code=code if code.startswith('kis_') and code.replace('_','').isalnum() else 'kis_quote_invalid'
            if 'authentication' in code or 'legacy_cache' in code or 'transport' in code or 'credentials' in code:halt=True
            sent=bool(client and client.quote_requests>sent_before)
            state='unknown' if sent and code=='kis_transport_failed' else 'deferred' if claimed and not sent else 'failed'
            slot={'state':state,'reason':code,'network_requested':sent}
            store.slot(path,run_id,key,slot);errors.append(dict(slot,source_ref='registry:'+key,scopes=['recommendations','gainers'],input_kind='price'))
        finally:
            elapsed[market]=elapsed.get(market,0)+max(0,monotonic()-t0)
            store.save_run(path,run_id,digest,saved)
    slots=store.slots(path,run_id);coverage={'version':'universe-coverage-v1','run_id':run_id,'registry_id':saved['registry_id'],
        'registry_attempt':saved['registry_attempt'],'registry_retrieved_at':packet['retrieved_at'] if packet else None,
        'as_of':clock(),'markets':{},'full_latest_analysis':False}
    current_assets=store.assets(path)
    for market in r['markets']:
        rows=[x for x in packet['rows'] if x['market']==market] if packet else []
        ss=[v for k,v in slots.items() if k.startswith(market+':')];counts=Counter(v['state'] for v in ss)
        successful=[v['source'] for v in ss if v.get('source')]
        # Current scope is a subset. No claim of complete registry analysis merely from a successful batch.
        latest_count=0
        for row in rows:
            if not row['supported']:continue
            source=current_assets.get(row['key'],{}).get('source')
            try:
                cp=cached_valid(path,source,row,effective,memo) if source else None
                if cp and source_validity(source,cp,clock())['state']=='fresh':latest_count+=1
            except ValueError:pass
        remaining=sum(x['supported'] for x in rows)-latest_count
        coverage['markets'][market]={'discovered':len(rows) if packet else None,'supported':sum(x['supported'] for x in rows) if packet else None,
            'identity_unavailable':saved['identity_unavailable'].get(market,0),'planned':len(ss),
            'network_requested':sum(v.get('network_requested') is True for v in ss),'request_outcome_unknown':counts['unknown'],
            'success':counts['success'],'cache_reused':counts['cache'],'failed':counts['failed'],'deferred':counts['deferred'],
            'unprocessed_this_run':max(0,sum(x['supported'] for x in rows)-len(successful)) if packet else None,
            'latest_valid_price_coverage':latest_count,'unprocessed_latest':max(0,remaining) if packet else None,
            'analyzable':sum(metrics(s)['state']=='analyzable' for s in successful),'screen_candidates':sum(metrics(s)['candidate'] for s in successful),
            'listing_excluded_reasons':dict(Counter(z for x in rows for z in x['excluded_reasons'])),
            'request_reasons':dict(Counter(v['reason'] for v in ss if v.get('reason'))),
            'source_days':sorted({s['trading_day'] for s in successful})}
    coverage['full_latest_price_coverage']=bool(packet and all(m['unprocessed_latest']==0 for m in coverage['markets'].values()))
    if packet and saved['registry_attempt']['state']!='complete':errors.append({'reason':'registry_refresh_failed_using_last_verified','scopes':['recommendations','gainers'],'input_kind':'registry'})
    if not packet:errors.append({'reason':'universe_registry_unavailable','scopes':['recommendations','gainers'],'input_kind':'price'})
    state='complete' if sources and not errors else 'partial' if sources else 'failed' if errors else 'unknown'
    return sources,errors,state,coverage
