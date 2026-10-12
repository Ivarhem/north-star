#!/usr/bin/env python3
from __future__ import annotations
import argparse, json, os, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from app.database import init_db, list_universe_members
from tools.agents.lib.agent_contract import attach_contract
from tools.agents.lib.runtime import read_json, write_json
from tools.agents.lib.kis_client import KisClient, kis_code, output_rows, utc_now

def split_csv(v): return [x.strip().upper() for x in (v or '').split(',') if x.strip()]
def is_kr(sym): return sym.endswith((".KS",".KQ"))
def candidate_symbols(limit:int):
    out=[]
    for row in list_universe_members(limit=limit, status='active'):
        sym=str(row.get('symbol') or '').upper()
        if is_kr(sym): out.append(sym)
    for path in ('/tmp/recommendations_latest.json','/tmp/fund_recommendation_consensus_latest.json','/tmp/investor_flow_seed_latest.json'):
        try:
            data=read_json(path)
            rows=(data.get('items') or [])+(data.get('top_symbols') or [])
            for item in rows:
                sym=str(item.get('symbol') or '').upper()
                if is_kr(sym): out.append(sym)
        except Exception: pass
    seen=[]
    for sym in out:
        if sym not in seen: seen.append(sym)
    return seen[:limit]

def disabled_packet(agent, mode, symbols, output):
    client=KisClient(); state=client.disabled_packet()
    packet={'run_at':utc_now(),'mode':mode,'provider':'korea_investment_openapi','real_trading':False,'authority':'read_only_context_no_orders','summary':{'symbol_count':len(symbols),'item_count':0,'error_count':0,'provider_status':'optional_disabled'},'items':[],'warnings':[state['reason']],'provider_state':state}
    attach_contract(packet,agent,status='ok',outputs={'item_count':0},metrics=packet['summary'],warnings=packet['warnings'],next_actions=['Set KIS_ENABLE_READONLY=true and KIS_APP_KEY/KIS_APP_SECRET to enable this context.'])
    write_json(output, packet); print(json.dumps(packet,ensure_ascii=False,indent=2))

OPINION_ENDPOINTS=[
    ('invest_opinion','/uapi/domestic-stock/v1/quotations/invest-opinion','KIS_TR_ID_INVEST_OPINION','FHKST663300C0'),
]

def main():
    ap=argparse.ArgumentParser(description='KIS read-only sell-side invest opinion context')
    ap.add_argument('--symbols'); ap.add_argument('--limit',type=int,default=80); ap.add_argument('--output',default='/tmp/kis_sellside_opinion_latest.json')
    args=ap.parse_args(); init_db(); symbols=split_csv(args.symbols) or candidate_symbols(args.limit); client=KisClient()
    if not client.settings.configured: return disabled_packet('kis_sellside_opinion_agent','kis_sellside_opinion',symbols,args.output)
    items=[]; errors=[]
    for sym in symbols:
        code=kis_code(sym); rows=[]
        for name,path,env_tr,default_tr in OPINION_ENDPOINTS:
            try:
                payload=client.get(os.getenv(name.upper()+'_PATH',path), os.getenv(env_tr,default_tr), {'FID_COND_MRKT_DIV_CODE':'J','FID_INPUT_ISCD':code})
                rows.extend(output_rows(payload))
            except Exception as exc:
                errors.append({'symbol':sym,'kind':name,'error':type(exc).__name__,'message':str(exc)[:240]})
        if rows: items.append({'symbol':sym,'opinions':rows[:40],'authority':'external_sellside_context_no_direct_recommendation'})
    packet={'run_at':utc_now(),'mode':'kis_sellside_opinion','provider':'korea_investment_openapi','real_trading':False,'authority':'external_sellside_context_no_direct_recommendation','summary':{'symbol_count':len(symbols),'item_count':len(items),'error_count':len(errors)},'items':items,'errors':errors,'warnings':['Sell-side opinions are lagging/coverage-biased; use for divergence, caution, and validation priority only.']}
    attach_contract(packet,'kis_sellside_opinion_agent',status='degraded' if errors else 'ok',outputs={'item_count':len(items)},metrics=packet['summary'],warnings=packet['warnings']+[e['message'] for e in errors[:3]],next_actions=['Surface analyst revisions separately from internal fund/strategy evidence.'])
    write_json(args.output, packet); print(json.dumps(packet,ensure_ascii=False,indent=2))
if __name__=='__main__': main()
