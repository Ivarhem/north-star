#!/usr/bin/env python3
from __future__ import annotations
import argparse, json, os, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from app.database import init_db, list_universe_members
from tools.agents.lib.agent_contract import attach_contract
from tools.agents.lib.runtime import read_json, write_json
from tools.agents.lib.kis_client import KisClient, env_bool, kis_code, output_rows, utc_now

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

RISK_ENDPOINTS=[]

def configured_risk_endpoints():
    endpoints=[]
    short_path=os.getenv('KIS_SHORT_SALE_PATH')
    short_tr=os.getenv('KIS_TR_ID_SHORT_SALE_DAILY')
    if short_path and short_tr:
        endpoints.append(('short_sale_daily', short_path, 'KIS_TR_ID_SHORT_SALE_DAILY', short_tr))
    credit_path=os.getenv('KIS_CREDIT_BALANCE_PATH')
    credit_tr=os.getenv('KIS_TR_ID_CREDIT_BALANCE')
    if credit_path and credit_tr:
        endpoints.append(('credit_balance', credit_path, 'KIS_TR_ID_CREDIT_BALANCE', credit_tr))
    return endpoints

def quote_context_for_symbol(symbol: str) -> dict:
    try:
        packet=read_json('/tmp/kis_quote_reference_latest.json')
    except Exception:
        return {}
    for item in packet.get('items') or []:
        if str(item.get('symbol') or '').upper() == symbol.upper():
            return item.get('quote_context') or {}
    return {}

def risk_from_quote(symbol: str, ctx: dict) -> dict | None:
    if not ctx:
        return None
    flags=[]
    if ctx.get('vi_code') and ctx.get('vi_code') != 'N': flags.append('vi_active')
    if ctx.get('overtime_vi_code') and ctx.get('overtime_vi_code') != 'N': flags.append('overtime_vi_active')
    if ctx.get('market_warning_code') and ctx.get('market_warning_code') != '00': flags.append(f"market_warning_{ctx.get('market_warning_code')}")
    if ctx.get('short_over') == 'Y': flags.append('short_overheated')
    if ctx.get('short_sale_available') == 'Y': flags.append('short_sale_available')
    return {'kind':'quote_embedded_risk','source':'kis_inquire_price_quote_context','flags':flags,'vi_code':ctx.get('vi_code'),'overtime_vi_code':ctx.get('overtime_vi_code'),'market_warning_code':ctx.get('market_warning_code'),'short_over':ctx.get('short_over'),'short_sale_available':ctx.get('short_sale_available'),'authority':'risk_context_only'}

def main():
    ap=argparse.ArgumentParser(description='KIS read-only KR short-sale/credit/market-risk context')
    ap.add_argument('--symbols'); ap.add_argument('--limit',type=int,default=80); ap.add_argument('--output',default='/tmp/kis_risk_context_latest.json')
    args=ap.parse_args(); init_db(); symbols=split_csv(args.symbols) or candidate_symbols(args.limit); client=KisClient()
    if not client.settings.configured: return disabled_packet('kis_risk_context_agent','kis_risk_context',symbols,args.output)
    endpoints = configured_risk_endpoints() if env_bool('KIS_ENABLE_RISK_CONTEXT', False) else []
    if not endpoints:
        items=[]
        for sym in symbols:
            ctx = quote_context_for_symbol(sym)
            risk = risk_from_quote(sym, ctx)
            if risk:
                items.append({'symbol':sym,'contexts':[risk],'summary':{'flags':risk.get('flags') or []},'authority':'risk_context_only_no_direct_recommendation'})
        packet={'run_at':utc_now(),'mode':'kis_risk_context','provider':'korea_investment_openapi','real_trading':False,'authority':'risk_context_only_no_direct_recommendation','summary':{'symbol_count':len(symbols),'item_count':len(items),'error_count':0,'provider_status':'quote_embedded_risk_only'},'items':items,'errors':[],'warnings':['Dedicated KIS short-sale/credit endpoints are not enabled; using quote-embedded VI/warning/short flags only.']}
        attach_contract(packet,'kis_risk_context_agent',status='ok',outputs={'item_count':len(items)},metrics=packet['summary'],warnings=packet['warnings'],next_actions=['Confirm KIS short-sale/credit endpoint paths before enabling deeper risk context.'])
        write_json(args.output, packet); print(json.dumps(packet,ensure_ascii=False,indent=2)); return
    items=[]; errors=[]
    for sym in symbols:
        code=kis_code(sym); contexts=[]
        for name,path,env_tr,default_tr in endpoints:
            try:
                payload=client.get(os.getenv(name.upper()+'_PATH',path), os.getenv(env_tr,default_tr), {'FID_COND_MRKT_DIV_CODE':'J','FID_INPUT_ISCD':code})
                contexts.append({'kind':name,'rows':output_rows(payload)[:20]})
            except Exception as exc:
                errors.append({'symbol':sym,'kind':name,'error':type(exc).__name__,'message':str(exc)[:240]})
        if contexts: items.append({'symbol':sym,'contexts':contexts,'authority':'risk_context_only_no_direct_recommendation'})
    packet={'run_at':utc_now(),'mode':'kis_risk_context','provider':'korea_investment_openapi','real_trading':False,'authority':'risk_context_only_no_direct_recommendation','summary':{'symbol_count':len(symbols),'item_count':len(items),'error_count':len(errors)},'items':items,'errors':errors,'warnings':['KIS risk context should create caution/tail-risk notes, not direct score boosts.']}
    attach_contract(packet,'kis_risk_context_agent',status='degraded' if errors else 'ok',outputs={'item_count':len(items)},metrics=packet['summary'],warnings=packet['warnings']+[e['message'] for e in errors[:3]],next_actions=['Use as tail-risk/liquidity caution and validate before score weighting.'])
    write_json(args.output, packet); print(json.dumps(packet,ensure_ascii=False,indent=2))
if __name__=='__main__': main()
