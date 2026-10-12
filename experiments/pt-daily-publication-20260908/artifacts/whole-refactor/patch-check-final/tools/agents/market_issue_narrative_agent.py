#!/usr/bin/env python3
from __future__ import annotations
import argparse, json, re, sys, urllib.parse, urllib.request
from datetime import datetime, timezone
from pathlib import Path
from xml.etree import ElementTree
from email.utils import parsedate_to_datetime
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from tools.agents.lib.agent_contract import attach_contract
from tools.agents.lib.runtime import write_json

def utc_now(): return datetime.now(timezone.utc).isoformat()
def strip_html(s): return re.sub(r'\s+',' ',re.sub(r'<[^>]+>',' ',s or '')).strip()

def published_time(value):
    try:
        dt = parsedate_to_datetime(value)
        return dt.astimezone(timezone.utc).isoformat() if dt.tzinfo is not None else None
    except (TypeError, ValueError):
        return None

def google_news_url(query, market='US'):
    locale={'KR':('ko','KR','KR:ko'),'US':('en-US','US','US:en')}.get(str(market or 'US').upper(),('en-US','US','US:en'))
    hl,gl,ceid=locale
    return 'https://news.google.com/rss/search?q='+urllib.parse.quote(query)+f'&hl={hl}&gl={gl}&ceid={ceid}'

def google_news_search(query, max_results=3, timeout=6, market='US'):
    url=google_news_url(query,market)
    req=urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'})
    with urllib.request.urlopen(req,timeout=timeout) as r:
        xml=r.read(500000)
    out=[]
    root=ElementTree.fromstring(xml)
    for item in root.findall('.//item'):
        title=strip_html(item.findtext('title') or '')
        link=item.findtext('link') or url
        if title:
            out.append({'title':title,'url':link.strip(),'source':'google_news_rss','market_locale':str(market or 'US').upper(),
                        'published_at':published_time(item.findtext('pubDate')), 'provider_date_raw':item.findtext('pubDate'), 'fetched_at':utc_now()})
        if len(out)>=max_results: break
    return out

def ddg_search(query, max_results=3, timeout=6):
    url='https://duckduckgo.com/html/?q='+urllib.parse.quote(query)
    req=urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'})
    with urllib.request.urlopen(req,timeout=timeout) as r:
        html=r.read(500000).decode('utf-8','ignore')
    out=[]
    for m in re.finditer(r'<a rel="nofollow" class="result__a" href="([^"]+)">(.*?)</a>',html,re.S):
        href=m.group(1); title=strip_html(m.group(2))
        href=urllib.parse.unquote(re.sub(r'^.*uddg=','',href).split('&')[0]) if 'uddg=' in href else href
        if title: out.append({'title':title,'url':href})
        if len(out)>=max_results: break
    return out

def issue_search_queries(issue):
    market=str(issue.get('market') or 'KR').upper()
    label=str(issue.get('label') or issue.get('theme_hint') or '시장 이슈')
    names=[]
    for member in (issue.get('members') or [])[:3]:
        raw=str(member.get('name') or member.get('symbol') or '').strip()
        if raw:
            names.append(re.sub(r'\.(KS|KQ)$','',raw,flags=re.I))
    if market == 'US':
        queries=[f'{name} stock news today' for name in names]
        queries.append(f'{label} stocks moving today market news')
    else:
        queries=[f'{name} 주가 급등 이유' for name in names]
        queries.append(f'오늘 {label} 급등 이유')
    return list(dict.fromkeys(query.strip() for query in queries if query.strip()))

def heuristic(issue):
    label=issue.get('label') or issue.get('theme_hint') or '시장 이슈'
    hint=str(issue.get('theme_hint') or label)
    if '증권' in hint or '금융' in hint:
        cause='증시 상승 기대, 거래대금 증가 기대, 브로커리지/IB 수익 개선 기대가 함께 반영됐을 가능성'
    elif '전자' in hint or '반도체' in hint:
        cause='글로벌 반도체/AI 사이클, 원화/수출 민감도, 국내 대형 기술주 수급 개선 기대가 반영됐을 가능성'
    elif '전기' in hint or '전력' in hint:
        cause='AI 인프라·전력망 투자 기대와 전력기기 수요 기대가 반영됐을 가능성'
    elif '바이오' in hint or '제약' in hint:
        cause='개별 임상/허가/수급 이슈 또는 바이오 섹터 순환매 가능성'
    elif '조선' in hint or '중공업' in hint:
        cause='수주/선가/환율 기대와 산업재 순환매 가능성'
    else:
        cause='동일 방향 가격·거래량 움직임이 포착된 모멘텀 클러스터로, 명확한 외부 원인은 추가 뉴스 확인 필요'
    return f"{label}: {cause}. 평균 1D {issue.get('avg_1d_return_pct')}%, 5D {issue.get('avg_5d_return_pct')}%, 거래량 {issue.get('avg_volume_spike')}배."

def synthesize(issue, results):
    base=heuristic(issue)
    titles=' / '.join([r['title'] for r in results[:2]])
    if titles:
        return base + ' 검색 근거 후보: ' + titles
    return base

def main():
    ap=argparse.ArgumentParser(description='Add narrative/source hints to dynamic market issue clusters')
    ap.add_argument('--input',default='/tmp/market_issue_scout_latest.json')
    ap.add_argument('--output',default='/tmp/market_issue_narrative_latest.json')
    ap.add_argument('--no-web',action='store_true')
    args=ap.parse_args()
    scout=json.loads(Path(args.input).read_text(encoding='utf-8')) if Path(args.input).exists() else {'issues':[]}
    enriched=[]; provider_failures=[]; provider_empty_results=[]
    for issue in scout.get('issues') or []:
        market=str(issue.get('market') or 'KR').upper()
        queries=issue_search_queries(issue)
        q=queries[0] if queries else str(issue.get('label') or 'market news')
        results=[]
        if not args.no_web:
            seen=set()
            for query in queries:
                try:
                    query_results=google_news_search(query,3,6,market=market)
                except Exception as exc:
                    provider_failures.append({'provider':'google_news_rss','issue_id':issue.get('issue_id'),'market':market,'query':query,'error':str(exc)})
                    continue
                for result in query_results:
                    identity=result.get('url') or result.get('title')
                    if identity in seen:
                        continue
                    seen.add(identity)
                    results.append(result)
                    if len(results)>=3:
                        break
                if len(results)>=3:
                    break
            if not results:
                provider_empty_results.append({'provider':'google_news_rss','issue_id':issue.get('issue_id'),'market':market})
            if not results:
                try:
                    results=ddg_search(q,3,2)
                except Exception as exc:
                    provider_failures.append({'provider':'duckduckgo','issue_id':issue.get('issue_id'),'market':market,'error':str(exc)})
        row=dict(issue)
        row['narrative_query']=q
        row['narrative_queries']=queries
        row['narrative_sources']=results
        row['narrative']=synthesize(issue,results)
        row['narrative_confidence']=round(min(0.9,(issue.get('confidence') or 0.4)+(0.12 if results else 0)),2)
        row['narrative_status']='web_supported' if results else 'heuristic_only'
        enriched.append(row)
    web_supported_count=sum(1 for x in enriched if x.get('narrative_status')=='web_supported')
    heuristic_only_count=len(enriched)-web_supported_count
    provider_failure_counts={}
    for failure in provider_failures:
        provider=failure.get('provider') or 'unknown'
        provider_failure_counts[provider]=provider_failure_counts.get(provider,0)+1
    packet={
        'run_at':utc_now(),
        'mode':'market_issue_narrative',
        'real_trading':False,
        'authority':'optional_explanation_only_never_recommendation_or_risk_authority',
        'issues':enriched,
        'source_health':{
            'provider_failure_counts':provider_failure_counts,
            'provider_failures':provider_failures[:10],
            'provider_empty_results':provider_empty_results[:10],
            'primary_provider':'google_news_rss_market_localized',
            'fallback_provider':'duckduckgo_2s_timeout',
            'heuristic_only_isolated':bool(heuristic_only_count),
        },
        'summary':{
            'issue_count':len(enriched),
            'web_supported_count':web_supported_count,
            'heuristic_only_count':heuristic_only_count,
            'provider_failure_count':len(provider_failures),
            'top_issues':[{'label':x.get('label'),'impact_score':x.get('impact_score'),'narrative_status':x.get('narrative_status'),'narrative':x.get('narrative')} for x in enriched[:5]],
        },
    }
    warnings=[]
    if heuristic_only_count:
        warnings.append(f'external narrative evidence unavailable for {heuristic_only_count}/{len(enriched)} issues; heuristic-only explanations are isolated from recommendation authority')
    status='watch' if warnings else 'ok'
    attach_contract(
        packet,
        'market_issue_narrative_agent',
        status=status,
        outputs={'issue_count':len(enriched),'web_supported_count':web_supported_count,'heuristic_only_count':heuristic_only_count},
        metrics={'issue_count':len(enriched),'web_supported_count':web_supported_count,'heuristic_only_count':heuristic_only_count,'provider_failure_count':len(provider_failures)},
        warnings=warnings,
        next_actions=['Keep heuristic-only narratives isolated and retry bounded external providers next cycle.'] if warnings else [],
    )
    write_json(args.output, packet)
    # Also merge narrative back into scout latest for downstream consumers.
    merged=dict(scout); merged['issues']=enriched; merged['narrative_run_at']=packet['run_at']
    Path(args.input).write_text(json.dumps(merged,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(packet,ensure_ascii=False,indent=2))
if __name__=='__main__': main()
