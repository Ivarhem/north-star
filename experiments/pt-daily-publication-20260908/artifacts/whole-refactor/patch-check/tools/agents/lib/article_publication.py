"""Record-level editorial admission; never price or recommendation authority."""
from copy import deepcopy
import hashlib
import json
from . import source_time

VERSION = 'article_publication.v1'

def selection(records, at, policy, *, confirmed_empty=False):
    contracts = policy.get('contracts') if isinstance(policy, dict) else None
    contracts = contracts if isinstance(contracts,dict) else {}
    article_policy = contracts.get('article') if isinstance(contracts, dict) else None
    article_policy = article_policy if isinstance(article_policy,dict) else None
    policy_known = source_time.valid_age_policy(article_policy)
    results=[]
    duplicate_ids={r['id'] for r in records if sum(x['id']==r['id'] for x in records)>1}
    for raw in records:
        row=deepcopy(raw);reasons=[]
        if row['id'] in duplicate_ids: reasons.append('article_record_identity_conflict')
        if not row.get('articles'): reasons.append('article_evidence_missing')
        if row.get('producer_status') not in ('ok','watch','ready','updated','completed'):
            reasons.append('article_producer_unavailable')
        if not source_time.instant(row.get('producer_at')) or not source_time.instant(at) or source_time.instant(row['producer_at']) > source_time.instant(at):
            reasons.append('article_producer_time_unverified')
        for article in row.get('articles', []):
            if article['source_time'].get('source_kind')!='article': reasons.append('source_kind_unknown')
            judgment=source_time.evaluate(article['source_time'],at,policy=article_policy or {})
            article['current_validity']=judgment
            if judgment['state']!='fresh': reasons.append(judgment['reason'])
            if article.get('conflict'): reasons.append('article_source_conflict')
        prices=[]
        for obs in row.get('prices', []):
            temporal=obs.get('source_time') or {}
            calendars=policy.get('calendars') or {} if isinstance(policy,dict) else {}
            calendars=calendars if isinstance(calendars,dict) else {}
            quote_policy=(contracts or {}).get(temporal.get('source_kind')) or temporal.get('validity_contract')
            prices.append(source_time.evaluate(temporal,at,calendars.get(temporal.get('market')),quote_policy))
        row.update(eligible=not reasons,exclusion_reasons=sorted(set(reasons)),
                   price_verified=bool(prices) and all(p['state']=='fresh' for p in prices),price_validity=prices)
        results.append(row)
    ids=sorted({r['id'] for r in results if r['eligible']})
    return {'schema':VERSION,'as_of':at,'policy_version':(article_policy or {}).get('version'),
            'policy_hash':source_time.policy_fingerprint(policy),'records':results,
            'selected_record_ids':ids,'eligible_count':len(ids),'excluded_count':len({r['id'] for r in results})-len(ids),
            'exclusion_reasons':sorted({reason for r in results for reason in r['exclusion_reasons']} | (set() if policy_known else {'provider_age_contract_missing'})),
            'price_pending_count':sum(r['eligible'] and not r['price_verified'] for r in results),
            'confirmed_empty':bool(confirmed_empty and not results),
            'current_usable':bool(ids) or bool(confirmed_empty and not results and policy_known)}

def prepare(data, inputs, observations, at, policy, confirmed_empty=False, *, source_key):
    sources={s['id']:s for s in data['sources']}
    bases=[]
    for row in data['records']:
        if row['scope']!='issues': continue
        producer=row.get('producer_scope')
        packet=inputs.get(producer) or {}
        basis=deepcopy(row.get('publication_basis') or {})
        current=next((r for r in packet.get('rows',[]) if r['semantic_id']==row['id']),None)
        if current:
            basis['articles']=[{'id':source_key(raw),'title':raw.get('title'),'source_time':dict(deepcopy(raw['source_time']),provider_value=raw.get('published_at'))} for raw in current['sources']]
            basis['prices']=[o for o in observations(producer,[current]) if o['kind']!='source']
        basis.update(id=row['id'],producer_status=packet.get('status'),producer_at=packet.get('as_of'))
        for article in basis.get('articles',[]):
            source=sources.get(article['id']) or {}
            article.update(conflict=bool(source.get('conflicting_fields')) or source.get('source_quality')=='metadata_conflict',
                           source_hash=hashlib.sha256(json.dumps(source,sort_keys=True,ensure_ascii=False).encode()).hexdigest(),source_revision=source.get('revision'))
        bases.append(basis)
    return selection(bases,at,policy,confirmed_empty=confirmed_empty)

def project_records(records, admitted):
    """Read-only projection. Original analyses and unverified data stay auditable."""
    verdicts={r['id']:r for r in (admitted or {}).get('records',[])}
    unsafe_opposing={s for r in records if r.get('scope')=='issues' and not verdicts.get(r['id'],{}).get('price_verified') for s in r.get('opposing_evidence',[])[1:]}
    result=deepcopy(records)
    for row in result:
        if row.get('scope')!='issues':
            row['opposing_evidence']=[s for s in row.get('opposing_evidence',[]) if s not in unsafe_opposing]
            for link in row.get('issue_links',[]):
                link['price_reaction_verified']=verdicts.get(link['issue_id'],{}).get('price_verified',False)
            continue
        verdict=verdicts.get(row['id'],{})
        row['article_publication']={k:verdict.get(k) for k in ('eligible','exclusion_reasons','price_verified')}
        if verdict.get('price_verified'): continue
        keys=('facts','opposing_evidence','reconsideration','narrative','label','importance','member_observations',
              'avg_1d_return_pct','avg_5d_return_pct','avg_volume_spike','price_as_of')
        row.setdefault('unverified_price_evidence',{k:row.get(k) for k in keys})
        for k in ('avg_1d_return_pct','avg_5d_return_pct','avg_volume_spike','price_as_of','importance'): row[k]=None
        row['member_observations']=[];row['narrative']=None
        articles=verdict.get('articles') or []
        row['label']='기사: '+str(articles[0].get('title') or '원문 확인 필요') if articles else '기사 근거 미확인 이슈'
        row['facts']=['기사에 보고된 내용: '+str(a.get('title') or '제목 미제공') for a in articles]
        row['interpretation']='기사 기반 분석 · 가격 반응 확인 필요. 기업 영향은 가설이며 투자 판단이나 수익 확인을 뜻하지 않습니다.'
        row['opposing_evidence']=['기사 내용과 기업 관계만으로 실제 가격 영향이나 인과관계를 확정할 수 없습니다.']
        row['reconsideration']=['기사 원문·정정 여부와 연결 기업의 실제 영향을 확인', '공급자 가격 시각과 거래 세션을 확인한 뒤 가격 반응 재검토']
        row['unknowns']=list(dict.fromkeys(['가격 반응 확인 필요']+row.get('unknowns',[])))
    return result
