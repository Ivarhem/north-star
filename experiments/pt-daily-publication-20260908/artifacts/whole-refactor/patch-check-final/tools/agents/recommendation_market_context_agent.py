#!/usr/bin/env python3
from __future__ import annotations
import json, math, sqlite3, time
from datetime import datetime, timezone
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from app.database import get_connection
from tools.agents.lib.agent_contract import attach_contract
from tools.agents.lib.runtime import read_json, write_json_and_static

def pct(a,b): return round((a/b-1)*100,2) if a and b else None

def latest_bars(conn,sym,n=65):
    return [dict(r) for r in conn.execute("select date,open,high,low,close,volume from price_bars where timeframe='1d' and symbol=? order by date desc limit ?",(sym,n)).fetchall()][::-1]

def ret(bars,days):
    if len(bars)<=days: return None
    return pct(float(bars[-1]['close']), float(bars[-1-days]['close']))

def vol_ratio(bars,days=20):
    if len(bars)<days+1: return None
    avg=sum(float(x.get('volume') or 0) for x in bars[-1-days:-1])/days
    return round((float(bars[-1].get('volume') or 0)/avg),2) if avg else None

def label_excess(x):
    if x is None: return '자료부족'
    if x>=2: return '시장대비 강함'
    if x<=-2: return '시장대비 약함'
    return '시장수준'

def market_for(sym): return 'KR' if str(sym).endswith('.KS') or str(sym).endswith('.KQ') else 'US'
def bench_for(sym): return '^KS11' if market_for(sym)=='KR' else ('QQQ' if sym in ('QQQ','NVDA','AAPL','MSFT','AMD','TSLA','META','GOOGL','AMZN') else 'SPY')

def disclosures(conn,sym,limit=3):
    rows=[]
    for r in conn.execute("select rcept_dt,report_nm,category,risk_level from disclosure_events where symbol=? order by rcept_dt desc limit ?",(sym,limit)).fetchall():
        rows.append(dict(r))
    return rows

def build_context(conn, common, fund, recs, *, budget_seconds=45, clock=time.monotonic):
    started = clock()
    sources = {}
    for it in (common.get("items") or []) + fund + recs:
        if it.get("symbol"):
            sources.setdefault(it["symbol"], it)
    symbols = list(sources)
    cache = {}
    cache_hits = 0
    def bars_for(sym):
        nonlocal cache_hits
        if sym in cache:
            cache_hits += 1
        else:
            cache[sym] = latest_bars(conn, sym)
        return cache[sym]
    conn.set_progress_handler(lambda: int(clock() - started >= budget_seconds), 1000)
    items=[]; warnings=[]
    try:
        for sym in symbols:
            if clock() - started >= budget_seconds:
                warnings.append("context_budget_exhausted")
                break
            bars=bars_for(sym)
            if not bars:
                warnings.append(f'no_price_bars:{sym}'); continue
            market=sources[sym].get("market")
            bench="^KS11" if market == "KR" else ("QQQ" if sym in ("QQQ","NVDA","AAPL","MSFT","AMD","TSLA","META","GOOGL","AMZN") else "SPY") if market == "US" else None
            if bench is None: warnings.append("market_unverified:" + sym)
            bbars=bars_for(bench) if bench else []
            r5=ret(bars,5); r20=ret(bars,20); br5=ret(bbars,5); br20=ret(bbars,20)
            ex5=round(r5-br5,2) if r5 is not None and br5 is not None else None
            ex20=round(r20-br20,2) if r20 is not None and br20 is not None else None
            vr=vol_ratio(bars)
            disc=disclosures(conn,sym)
            news_summary='최근 공시/뉴스 근거 부족'
            if disc:
                d=disc[0]; news_summary=f"{d.get('report_nm')} · {d.get('rcept_dt')} · risk {d.get('risk_level') or '-'}"
            items.append({'symbol':sym,'market':market,'benchmark':bench,'latest_date':bars[-1]['date'],'latest_close':float(bars[-1]['close']),'return_5d_pct':r5,'return_20d_pct':r20,'benchmark_5d_pct':br5,'benchmark_20d_pct':br20,'excess_5d_pct':ex5,'excess_20d_pct':ex20,'relative_label_5d':label_excess(ex5),'relative_label_20d':label_excess(ex20),'volume_ratio_20d':vr,'volume_label':'거래량 증가' if (vr or 0)>=1.5 else ('거래량 위축' if vr is not None and vr<0.7 else '거래량 보통'),'news_summary':news_summary,'disclosures':disc,'context_line':f"지수 대비 5D {ex5 if ex5 is not None else '-'}%p · 20D {ex20 if ex20 is not None else '-'}%p · 거래량 {vr if vr is not None else '-'}x"})
    except sqlite3.OperationalError as exc:
        if "interrupt" not in str(exc).lower():
            raise
        warnings.append("context_budget_exhausted")
    finally:
        conn.set_progress_handler(None, 0)
    packet={'run_at':datetime.now(timezone.utc).isoformat(),'mode':'recommendation_market_context','real_trading':False,'authority':'paper_only_context_not_recommendation_authority','item_count':len(items),'items':items,'summary':{'symbols':symbols[:20],'warnings':warnings[:10]},'warnings':warnings,'next_actions':['Use market/news context as evidence layer only; keep fund/risk gates separate.']}
    attach_contract(packet,'recommendation_market_context_agent',status='degraded' if warnings else 'ok',outputs={'item_count':len(items)},metrics=packet['summary'],warnings=warnings,next_actions=packet['next_actions'])
    packet["summary"].update(requested_count=len(symbols), processed_count=len(items), benchmark_cache_hits=cache_hits, budget_seconds=budget_seconds, complete=not warnings)
    packet["status"] = "partial" if warnings else "ok"
    packet["contract"]["status"] = packet["status"]
    return packet

def main():
    conn=get_connection()
    try:
        packet=build_context(conn, read_json("/tmp/common_universe_latest.json"), read_json("/tmp/fund_recommendation_consensus_latest.json").get("items") or [], read_json("/tmp/recommendations_latest.json").get("items") or [])
    finally:
        conn.close()
    write_json_and_static('/tmp/recommendation_market_context_latest.json', packet)
    print(json.dumps(packet,ensure_ascii=False,indent=2))
if __name__=='__main__': main()
