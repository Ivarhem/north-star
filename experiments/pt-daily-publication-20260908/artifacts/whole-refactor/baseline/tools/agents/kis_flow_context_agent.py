#!/usr/bin/env python3
from __future__ import annotations
import argparse, json, os, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from app.database import init_db, list_universe_members
from tools.agents.lib.agent_contract import attach_contract
from tools.agents.lib.runtime import write_json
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
            data=json.loads(Path(path).read_text())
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
    Path(output).write_text(json.dumps(packet,ensure_ascii=False,indent=2)); print(json.dumps(packet,ensure_ascii=False,indent=2))

FLOW_ENDPOINTS=[
    ('foreign_institution_total','/uapi/domestic-stock/v1/quotations/foreign-institution-total','KIS_TR_ID_FOREIGN_INSTITUTION_TOTAL','FHPTJ04400000'),
    ('program_trade_today','/uapi/domestic-stock/v1/quotations/investor-program-trade-today','KIS_TR_ID_PROGRAM_TRADE_TODAY','FHPPG04600000'),
]

def quote_context_for_symbol(symbol: str) -> dict:
    try:
        packet=json.loads(Path('/tmp/kis_quote_reference_latest.json').read_text())
    except Exception:
        return {}
    for item in packet.get('items') or []:
        if str(item.get('symbol') or '').upper() == symbol.upper():
            return item.get('quote_context') or {}
    return {}

def provisional_flow_from_quote(symbol: str, ctx: dict) -> dict | None:
    if not ctx:
        return None
    foreign = ctx.get('foreign_net_buy_qty')
    program = ctx.get('program_net_buy_qty')
    if foreign is None and program is None:
        return None
    flags=[]
    try:
        if float(foreign or 0) > 0: flags.append('foreign_net_buy')
        elif float(foreign or 0) < 0: flags.append('foreign_net_sell')
    except Exception: pass
    try:
        if float(program or 0) > 0: flags.append('program_net_buy')
        elif float(program or 0) < 0: flags.append('program_net_sell')
    except Exception: pass
    return {'kind':'quote_embedded_flow','source':'kis_inquire_price_quote_context','foreign_net_buy_qty':foreign,'program_net_buy_qty':program,'foreign_holding_rate':ctx.get('foreign_holding_rate'),'flags':flags,'authority':'provisional_supply_context_only'}

def main():
    ap=argparse.ArgumentParser(description='KIS read-only KR investor/program flow context')
    ap.add_argument('--symbols'); ap.add_argument('--limit',type=int,default=80); ap.add_argument('--output',default='/tmp/kis_flow_context_latest.json')
    args=ap.parse_args(); init_db(); symbols=split_csv(args.symbols) or candidate_symbols(args.limit); client=KisClient()
    if not client.settings.configured: return disabled_packet('kis_flow_context_agent','kis_flow_context',symbols,args.output)
    items=[]; errors=[]
    for sym in symbols:
        code=kis_code(sym); contexts=[]
        for name,path,env_tr,default_tr in FLOW_ENDPOINTS:
            try:
                payload=client.get(os.getenv(name.upper()+'_PATH',path), os.getenv(env_tr,default_tr), {'FID_COND_MRKT_DIV_CODE':'J','FID_INPUT_ISCD':code})
                contexts.append({'kind':name,'rows':output_rows(payload)[:20]})
            except Exception as exc:
                errors.append({'symbol':sym,'kind':name,'error':type(exc).__name__,'message':str(exc)[:240]})
        qctx = quote_context_for_symbol(sym)
        qflow = provisional_flow_from_quote(sym, qctx)
        if qflow:
            contexts.insert(0, qflow)
        if contexts: items.append({'symbol':sym,'contexts':contexts,'summary':{'flags':qflow.get('flags') if qflow else [],'foreign_net_buy_qty':qflow.get('foreign_net_buy_qty') if qflow else None,'program_net_buy_qty':qflow.get('program_net_buy_qty') if qflow else None},'authority':'supply_context_only_no_direct_recommendation'})
    packet={'run_at':utc_now(),'mode':'kis_flow_context','provider':'korea_investment_openapi','real_trading':False,'authority':'supply_context_only_no_direct_recommendation','summary':{'symbol_count':len(symbols),'item_count':len(items),'error_count':len(errors)},'items':items,'errors':errors,'warnings':['KIS flow context is provisional context/validation-priority evidence, not direct buy authority.']}
    attach_contract(packet,'kis_flow_context_agent',status='degraded' if errors else 'ok',outputs={'item_count':len(items)},metrics=packet['summary'],warnings=packet['warnings']+[e['message'] for e in errors[:3]],next_actions=['Feed into supply/market context and evaluate outcome before changing weights.'])
    write_json(args.output, packet); print(json.dumps(packet,ensure_ascii=False,indent=2))
if __name__=='__main__': main()
