"""Explicit RSS/Atom adapter. Never imported by query or executed on a GET.

Conditional acquisition preserves the original fetch/publication time on 304.
Only this command adapter performs network IO; tests supply an offline fetcher.
"""
import email.utils
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from . import analysis_store
from .domain import identity,instant,utcnow
from .provider_throttle import Requests,RateLimited

MAX_BYTES=2_000_000


def fetch(url,headers):
    headers=dict(headers);headers.setdefault("Accept","application/atom+xml,application/rss+xml,application/xml")
    request=urllib.request.Request(url,headers=headers)
    try:
        with urllib.request.urlopen(request,timeout=15) as response:
            body=response.read(MAX_BYTES+1)
            if len(body)>MAX_BYTES:raise ValueError("feed_too_large")
            return {"status":response.status,"body":body,"etag":response.headers.get("ETag"),"modified":response.headers.get("Last-Modified")}
    except urllib.error.HTTPError as exc:
        if exc.code==429:
            retry_after=exc.headers.get('Retry-After') if exc.headers else None
            exc.close()  # Do not read, retain or log a provider response body.
            return {"status":429,"retry_after":retry_after}
        if exc.code==304:return {"status":304,"body":b""}
        raise


def published(value):
    if not value:return None
    try:return instant(value).isoformat()
    except ValueError:
        try:
            parsed=email.utils.parsedate_to_datetime(value)
            return parsed.isoformat() if parsed.tzinfo else None
        except (ValueError,TypeError):return None


def parse(body,url,collected_at):
    if len(body)>MAX_BYTES or b"<!DOCTYPE" in body.upper() or b"<!ENTITY" in body.upper():
        raise ValueError("unsupported_feed_document")
    root=ET.fromstring(body)
    sources=[]
    # RSS and Atom field meanings remain distinct: updated is never published.
    entries=root.findall("./channel/item") or root.findall("{http://www.w3.org/2005/Atom}entry")
    if root.tag not in ("rss","{http://www.w3.org/2005/Atom}feed"):
        raise ValueError("unsupported_feed_format")
    for entry in entries:
        atom=entry.tag.startswith("{")
        ns="{http://www.w3.org/2005/Atom}" if atom else ""
        def text(key):return "".join(entry.find(ns+key).itertext()).strip() if entry.find(ns+key) is not None else ""
        link=next((x.get("href") for x in entry.findall(ns+"link") if x.get("rel","alternate")=="alternate"),None) if atom else text("link")
        if not link:
            link=url
        link=urllib.parse.urljoin(url,link)
        raw={"title":text("title"),"summary":text("summary") or text("content") if atom else text("description"),
             "original_published_value":text("published" if atom else "pubDate"),"original_modified_value":text("updated") if atom else None,
             "xml":ET.tostring(entry,encoding="unicode")}
        sources.append({"source_id":identity({"ref":link,"raw":raw}),"kind":"article","source_ref":link,"feed_ref":url,
                        "raw":raw,"title":raw["title"],"published_at":published(raw["original_published_value"]),
                        "modified_at":published(raw["original_modified_value"]),"precision":"timestamp" if published(raw["original_published_value"]) else None,
                        "collected_at":collected_at,"first_collected_at":None,"market":None,"exchange":None,"timezone":None})
    return sources


def collect(analysis_db,manifest,run_id,*,fetcher=fetch,clock=utcnow,policy=None,calendar_loader=None,kis_client=None,
            master_fetcher=None,monotonic=None,universe_checkpoint=None):
    kwargs=dict(fetcher=fetcher,clock=clock,policy=policy,calendar_loader=calendar_loader,kis_client=kis_client,
                master_fetcher=master_fetcher,monotonic=monotonic,universe_checkpoint=universe_checkpoint)
    if manifest.get('universe') is True:
        from .universe_cycle import run
        return run(analysis_db,manifest,run_id,_collect,kwargs)
    return _collect(analysis_db,manifest,run_id,**kwargs)


def _collect(analysis_db,manifest,run_id,*,fetcher=fetch,clock=utcnow,policy=None,calendar_loader=None,kis_client=None,
             master_fetcher=None,monotonic=None,universe_checkpoint=None):
    if manifest.get("schema")!="pt.acquisition.v1":raise ValueError("acquisition_contract")
    started=clock();sources={};errors=[];success=0
    # Construct/read credentials only after the durable host cooldown check.
    client=kis_client
    def selected_fetch(url,headers):
        nonlocal client
        from .kis_prices import BASE
        if url.startswith(BASE+'/'):
            if client is None:
                from .kis_transport import Client
                client=Client()
            return client.fetch(url,headers)
        return fetcher(url,headers)
    requests=Requests(analysis_db,run_id,selected_fetch,clock)
    from .service import load_policy
    from .session_calendar import generate,evaluation_policy
    selected=policy if policy is not None else load_policy()
    from .recommendation_selection import rules as selection_rules
    selection_config=selection_rules(selected)
    if selection_config:
        specs=manifest.get('price_sources',[])+[s for s in manifest.get('supplied_sources',[]) if s.get('kind') in ('daily_bar','intraday_price')]
        if any(s.get('market') not in selection_config['markets'] for s in specs):raise ValueError('acquisition_market_paused')
    from .news_entities import validate,attach
    news_rules=selected.get('news_entities')
    validate(news_rules)
    calendar=generate(selected,run_id,started,calendar_loader) if selected.get("calendar_rules") else None
    if calendar:analysis_store.save_calendar(analysis_db,calendar)
    evaluated=evaluation_policy(selected,calendar,run_id,started,trusted=True)
    feeds=list(dict.fromkeys(manifest.get("feeds",[])))
    if len(feeds)>20:raise ValueError("feed_limit_exceeded")
    for url in feeds:
        parsed=urllib.parse.urlparse(url)
        if parsed.scheme!="https" or not parsed.hostname or parsed.username or parsed.password:
            raise ValueError("explicit_https_feed_required")
        cached=analysis_store.cached_feed(analysis_db,url)
        headers={}
        if cached and cached.get("etag"):headers["If-None-Match"]=cached["etag"]
        if cached and cached.get("modified"):headers["If-Modified-Since"]=cached["modified"]
        try:
            response=requests.fetch(url,headers)
            if response["status"]==304:
                if not cached:raise ValueError("cache_missing_for_304")
                body=cached["body"];collected_at=cached["collected_at"]
            elif response["status"]==200:
                body=response["body"];collected_at=clock()
            else:raise ValueError("feed_response_failed")
            rows=parse(body,url,collected_at)
            if manifest.get('universe') is not True:rows=[attach(s,news_rules) for s in rows]
            if response["status"]==200:
                analysis_store.cache_feed(analysis_db,url,response,collected_at)
            for row in rows:sources[row["source_id"]]=row
            success+=1
        except RateLimited as exc:
            errors.append(dict(exc.evidence,source_ref=url,scopes=['issues'],input_kind='news'))
        except (OSError,ValueError,ET.ParseError):
            errors.append({"source_ref":url,"reason":"collection_failed","scopes":["issues"]})
    for row in manifest.get("supplied_sources",[]):
        if row["source_id"] in sources and sources[row["source_id"]]!=row:raise ValueError("source_alias_conflict")
        sources[row["source_id"]]=row
    state="complete" if feeds and not errors else "partial" if success else "failed" if errors else "unknown"
    scopes=dict(manifest.get("supplied_scope_states",{}))
    if feeds or errors:scopes["issues"]=state
    else:scopes.setdefault("issues","unknown")
    coverage=None
    if manifest.get('universe') is True:
        from .universe_cycle import collect_prices
        from .universe_master import fetch as master_download
        import time
        rows,price_errors,price_state,coverage=collect_prices(analysis_db,dict(manifest,_universe_policy=selected),run_id,
            evaluated,clock,calendar,kis_client,master_fetcher or master_download,monotonic or time.monotonic,universe_checkpoint)
        for row in rows:sources[row['source_id']]=row
        errors+=price_errors;scopes.update(recommendations=price_state,gainers=price_state)
        from . import universe_store
        from .universe_names import build as name_rules
        saved=universe_store.get(analysis_db,'universe_runs',run_id)
        registry=universe_store.get(analysis_db,'universe_registry',saved['registry_id']) if saved['registry_id'] else None
        news_rules=name_rules(registry,saved['specs'],selected.get('news_entities'),run_id)
        sources={sid:attach(s,news_rules) if s.get('kind')=='article' else s for sid,s in sources.items()}
    elif manifest.get("price_sources") is not None:
        from .prices import chart_url, parse_chart, MAX_SYMBOLS
        specs=manifest["price_sources"]
        limit=manifest.get("price_limit",MAX_SYMBOLS)
        if type(limit) is not int or not 1<=limit<=MAX_SYMBOLS or not isinstance(specs,list) or len(specs)>limit:
            raise ValueError("quote_universe_limit")
        if any(s.get('adapter')=='kis_daily' for s in specs) and len(specs)>12:
            raise ValueError('kis_quote_universe_limit')
        seen=set();price_success=0;price_errors=0
        for spec in specs:
            ref="configured_quote"
            try:
                is_kis=spec.get('adapter')=='kis_daily'
                if is_kis:
                    from .kis_prices import request,parse as parse_kis
                    actual_request=request(spec,evaluated,clock())
                    ref=actual_request['url']
                else:ref=chart_url(spec)
                if ref in seen:continue
                seen.add(ref)
                response=requests.fetch(ref,{"Accept":"application/json"})
                if response["status"]!=200:raise ValueError("quote_response_failed")
                row=parse_kis(response['body'],spec,evaluated,clock(),actual_request=actual_request) if is_kis else parse_chart(response["body"],spec,evaluated,clock())
                if calendar:row["calendar_evidence_hash"]=calendar["evidence_hash"]
                sources[row["source_id"]]=row;price_success+=1
            except RateLimited as exc:
                price_errors+=1
                errors.append(dict(exc.evidence,source_ref=ref,scopes=['recommendations','gainers'],input_kind='price'))
            except (OSError,ValueError,KeyError,TypeError,IndexError,OverflowError) as exc:
                price_errors+=1
                # Parser errors from arbitrary provider fields must not enter logs.
                code=str(exc) if isinstance(exc,ValueError) else 'quote_response_invalid'
                if spec.get('adapter')=='kis_daily' and (not code.startswith('kis_') or not code.replace('_','').isalnum()):
                    code='kis_quote_response_invalid'
                errors.append({"source_ref":ref,"reason":code,"scopes":["recommendations","gainers"]})
        price_state="complete" if price_success and not price_errors else "partial" if price_success else "failed" if price_errors else "unknown"
        scopes.update(recommendations=price_state,gainers=price_state)
    return {"schema":"pt.source_bundle.v1","run_id":run_id,"started_at":started,"completed_at":clock(),
            "sources":list(sources.values()),"scopes":scopes,**({"universe_evidence":coverage} if coverage else {}),"collection_errors":errors,"calendar_evidence":calendar,"news_entities":news_rules,"synthetic":manifest.get("synthetic") is True}
