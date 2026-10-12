"""Bounded, explicit company-name matching. No ticker/URL/ownership inference."""
import html
import re
import xml.etree.ElementTree as ET
from .domain import identity,canonical

VERSION='company-name-match-v1'


def validate(rules):
    if not rules:return []
    if not isinstance(rules,dict) or not rules.get('version') or not rules.get('source_ref'):
        raise ValueError('news_mapping_invalid')
    rows=rules.get('companies')
    dynamic=rules.get('version')=='universe-company-name-match-v1'
    if not isinstance(rows,list) or len(rows)>(800 if dynamic else 400) or len(canonical(rules).encode())>800000:raise ValueError('news_company_limit')
    keys=set()
    for row in rows:
        if not isinstance(row,dict) or any(not isinstance(row.get(k),str) or not 1<=len(row[k])<=80 for k in ('name','market','symbol')):
            raise ValueError('news_company_identity_invalid')
        key=(row['market'],row['symbol'])
        if key in keys:raise ValueError('news_company_duplicate')
        keys.add(key)
        aliases=[row['name'],*row.get('aliases',[])]
        if len(aliases)>(11 if dynamic else 9) or any(not isinstance(a,str) or not 2<=len(a)<=80 for a in aliases):raise ValueError('news_alias_invalid')
        # A configured bare ticker is still not a company-name assertion.
        if re.fullmatch(r'[A-Z0-9.^-]{1,12}',row['symbol']) and any(a.casefold()==row['symbol'].casefold() for a in aliases):raise ValueError('news_ticker_alias_not_company_name')
    return rows


def fields(raw):
    if not isinstance(raw,dict):return {}
    return {key:re.sub(r'\s+',' ',html.unescape(re.sub(r'<[^>]*>',' ',raw.get(key,'')))).strip()
            for key in ('title','summary','text') if isinstance(raw.get(key),str)}


def original_consistent(raw):
    if not isinstance(raw,dict) or 'xml' not in raw:return True
    try:
        xml=raw['xml']
        if not isinstance(xml,str) or len(xml)>2_000_000 or '<!DOCTYPE' in xml.upper() or '<!ENTITY' in xml.upper():return False
        node=ET.fromstring(xml);ns='{http://www.w3.org/2005/Atom}' if node.tag.startswith('{') else ''
        def text(k):
            child=node.find(ns+k)
            return ''.join(child.itertext()).strip() if child is not None else ''
        return raw.get('title')==text('title') and raw.get('summary')==(text('summary') or text('content') if ns else text('description'))
    except (ValueError,TypeError,ET.ParseError):return False


def extract(source,rules=None):
    companies=validate(rules);by_alias={}
    for row in companies:
        for alias in dict.fromkeys([row['name'],*row.get('aliases',[])]):
            by_alias.setdefault(alias.casefold(),[]).append(row)
    matches=[];consistent=original_consistent(source['raw'])
    for field,text in (fields(source['raw']) if consistent else {}).items():
        for alias,owners in by_alias.items():
            # Unicode word boundary plus a finite Korean particle list. No partial-name match.
            pattern=r'(?<!\w)'+re.escape(alias)+r'(?=$|[^\w]|(?:은|는|이|가|을|를|의|와|과|에서|에게|으로|도|만)(?=$|[^\w]))'
            for found in re.finditer(pattern,text,re.IGNORECASE):
                targets={ (r['market'],r['symbol']):{k:r[k] for k in ('name','market','symbol')} for r in owners }
                matches.append({'field':field,'start':found.start(),'end':found.end(),'matched_text':found.group(),
                                'excerpt':text[max(0,found.start()-40):found.end()+80],
                                'state':'matched' if len(targets)==1 else 'ambiguous','targets':list(targets.values())})
                if len(matches)>=100:break
            if len(matches)>=100:break
        if len(matches)>=100:break
    return {'version':VERSION,'mapping_hash':identity(rules or {}),'raw_hash':identity(source['raw']),
            'source_ref':source['source_ref'],'state':'not_configured' if not companies else 'ambiguous' if any(m['state']=='ambiguous' for m in matches) else 'matched' if matches else 'unmatched',
            'matches':matches,'limit':100,'truncated':len(matches)>=100,'integrity_error':None if consistent else 'news_original_fields_mismatch'}


def entities(packet):
    targets={}
    for m in (packet or {}).get('matches',[]):
        if m['state']=='matched':
            for t in m['targets']:targets[(t['market'],t['symbol'])]=t
    return [targets[k] for k in sorted(targets)]


def attach(source,rules=None):
    packet=extract(source,rules)
    result=dict(source,entity_mentions=packet,symbol=None,market=None)
    if source.get('entity_mentions') is not None and source['entity_mentions']!=packet:
        result['entity_integrity_error']='news_mentions_mismatch'
    return result
