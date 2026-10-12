"""Low cost discovery metrics. Never recommendation eligibility or order inputs."""
import math
from .domain import instant
def metrics(source):
    rows=source.get('raw',{}).get('history_observations',source.get('raw',{}).get('observations',[]))
    n=len(rows);out={'observations':n,'state':'insufficient_history' if n<80 else 'analyzable',
                    'return_20_pct':None,'return_60_pct':None,'return_120_pct':None,'distance_252_high_pct':None,
                    'candidate':False,'volume_20_60_ratio':None,'disclosure_risk':None,'disclosure_state':'unknown','rank_score':None}
    values=[r.get('close') for r in rows];volumes=[r.get('volume') for r in rows]
    if not rows or any(type(x) not in (int,float) or not math.isfinite(x) or x<=0 for x in values):
        return dict(out,state='invalid_prices')
    for span in (20,60,120):
        if n>span:out[f'return_{span}_pct']=100*(values[-1]/values[-span-1]-1)
    if n>=252:out['distance_252_high_pct']=100*(values[-1]/max(values[-252:])-1)
    if n>=60 and all(type(v) in (int,float) and math.isfinite(v) and v>=0 for v in volumes):
        baseline=sum(volumes[-60:])/60
        if baseline:out['volume_20_60_ratio']=(sum(volumes[-20:])/20)/baseline
    if n>=80:out['rank_score']=sum((out[f'return_{span}_pct'] or 0)*weight for span,weight in ((20,.8),(60,.5),(120,.3)))
    out['candidate']=bool(n>=80 and out['rank_score']>0)
    return out

def selection(rows,history,budget,rotation_fraction):
    # A deterministic half budget always goes to never/least-recently attempted.
    ordered=sorted(rows,key=lambda r:(history.get(r['key'],{}).get('sequence',-1),r['key']))
    rotate=min(len(ordered),max(1,int(budget*rotation_fraction)))
    chosen=ordered[:rotate];keys={r['key'] for r in chosen}
    def rank(row):
        cached=history.get(row['key'],{}).get('source')
        score=metrics(cached).get('rank_score') if cached else None
        meta=row['metadata']
        return (score is not None,score or 0,meta.get('previous_volume') or 0,meta.get('market_cap') or 0)
    ranked=sorted((r for r in rows if r['key'] not in keys),key=lambda r:tuple(-float(v) for v in rank(r))+(r['key'],))
    return chosen+ranked[:max(0,budget-len(chosen))]


def apply_context(policy,context):
    if not context:return policy
    contracts=dict(policy.get('price_contracts',{}))
    contracts['kis_daily']=dict(contracts.get('kis_daily',{}),instruments=context['instruments'])
    return dict(policy,price_contracts=contracts,_registry_bindings=context['bindings'],_revalidated_calendar_hashes=context['calendar_hashes'])


def coverage_projection(coverage,scope,records,excluded,run_id):
    import copy
    if coverage['run_id']!=run_id:raise ValueError('universe_coverage_run_conflict')
    result=copy.deepcopy(coverage)
    result['scope']=scope
    result['full_latest_analysis']=bool(scope=='recommendations' and result.get('full_latest_price_coverage') and all(
        m['supported']==sum(r.get('market')==market and r.get('price_state')=='verified' for r in records+excluded)
        for market,m in result['markets'].items()))
    for market,counts in result['markets'].items():
        if counts['planned']!=sum(counts[k] for k in ('success','cache_reused','failed','deferred','request_outcome_unknown')) or counts['network_requested']>counts['planned']:
            raise ValueError('universe_coverage_denominator_conflict')
        good=[r for r in records if r.get('market')==market]
        bad=[r for r in excluded if r.get('market')==market]
        counts['scope_records']=len(good)
        counts['final_recommendations']=len(good) if scope=='recommendations' else None
        counts['scope_excluded']=len(bad)
        counts['qualification_hold']=sum(r.get('reasons')==['recommendation_not_eligible'] for r in bad)
        counts['qualification_blocked']=len(bad)-counts['qualification_hold']
        counts['scope_reasons']=sorted({z for r in bad for z in r.get('reasons',[])})
    return result
