"""Pure, bounded official-name rules for this run's selected registry members."""
import re
from .domain import identity
from .news_entities import validate
VERSION='universe-company-name-match-v1'

def clear_name(name,row):
    if not isinstance(name,str) or not 3<=len(name)<=80:return False
    folded=re.sub(r'\s+',' ',name).strip().casefold()
    if folded in (row['symbol'].casefold(),row['provider_symbol'].casefold()):return False
    if folded in {'company','holdings','group','stock','inc','corp','주식회사','기업','회사'}:return False
    letters=re.sub(r'[^A-Za-z가-힣]','',name)
    return len(letters)>=3 if re.search(r'[가-힣]',letters) else len(letters)>=6

def build(registry,specs,base,run_id):
    manual=validate(base)
    if len(manual)>400 or len(specs)>400:raise ValueError('universe_news_target_limit')
    companies={(r['market'],r['symbol']):dict(r,aliases=list(r.get('aliases',[]))) for r in manual}
    entries={r['key']:r for r in registry['rows']} if registry else {}
    selected=[];omitted=[]
    for spec in specs:
        key=spec['market']+':'+spec['symbol'];row=entries.get(key)
        if not row or not row['supported'] or row['entry_hash']!=spec['registry_entry_hash'] or registry['registry_id']!=spec['registry_id']:
            raise ValueError('universe_news_registry_conflict')
        selected.append({'key':key,'entry_hash':row['entry_hash']})
        official=row.get('official_names',[row['name']])
        safe=list(dict.fromkeys(n for n in official if clear_name(n,row)))
        if not safe:omitted.append({'key':key,'reason':'official_name_ambiguous_or_short'});continue
        name=safe[0]
        target=(row['market'],row['symbol'])
        evidence={'registry_id':registry['registry_id'],'run_id':run_id,'entry_hash':row['entry_hash'],
                  'source_ref':row['source_url'],'line_sha256':row['line_sha256'],'official_names':official}
        if target in companies:
            c=companies[target]
            for n in safe:
                if n not in [c['name'],*c['aliases']]:c['aliases'].append(n)
            c['registry_evidence']=evidence
        else:companies[target]={'name':name,'market':row['market'],'symbol':row['symbol'],'aliases':safe[1:], 'registry_evidence':evidence}
    result={'version':VERSION,'source_ref':'docs/universe-restoration.md#review-01',
            'companies':[companies[k] for k in sorted(companies)],
            'binding':{'run_id':run_id,'registry_id':registry['registry_id'] if registry else None,'selected':selected,
                       'manual_mapping_hash':identity(base or {})},'excluded_names':omitted}
    validate(result)
    return result
