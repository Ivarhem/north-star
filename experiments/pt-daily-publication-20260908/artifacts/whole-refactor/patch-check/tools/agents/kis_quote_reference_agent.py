#!/usr/bin/env python3
from __future__ import annotations
import argparse, json, sys
from datetime import datetime, timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from app.database import get_connection, init_db, list_universe_members
from tools.agents.lib.agent_contract import attach_contract
from tools.agents.lib.runtime import read_json, write_json
from tools.agents.lib.kis_client import KisClient, env_bool, first_output, kis_code, num, pick, utc_now

OUT='/tmp/kis_quote_reference_latest.json'
PRICE_PATH='/uapi/domestic-stock/v1/quotations/inquire-price'
PRICE_TR='FHKST01010100'
AFTER_PATH='/uapi/domestic-stock/v1/quotations/inquire-time-itemchartprice'
AFTER_TR='FHKST03010200'


def split_csv(v): return [x.strip().upper() for x in (v or '').split(',') if x.strip()]
def is_kr(sym): return sym.endswith(('.KS','.KQ'))

def candidate_symbols(limit:int):
    out=[]
    for row in list_universe_members(limit=limit, status='active'):
        sym=str(row.get('symbol') or '').upper()
        if is_kr(sym): out.append(sym)
    try:
        data=read_json('/tmp/recommendations_latest.json')
        for item in data.get('items') or []:
            sym=str(item.get('symbol') or '').upper()
            if is_kr(sym): out.append(sym)
    except Exception: pass
    seen=[]
    for sym in out:
        if sym not in seen: seen.append(sym)
    return seen[:limit]

def parse_reference(symbol, row):
    price=num(pick(row,'stck_prpr','prpr','ovtm_untp_prpr','ovtm_prpr','last','price'))
    regular=num(pick(row,'stck_clpr','clpr','regular_close'))
    after=num(pick(row,'ovtm_untp_prpr','ovtm_prpr','after_hours_close'))
    session='regular'
    reference=price or regular
    if after and after>0:
        reference=after; session='nxt_after_market'
    elif price and price>0:
        reference=price; session='regular'
    quote_context={
        'previous_day_change': num(pick(row,'prdy_vrss')),
        'previous_day_change_pct': num(pick(row,'prdy_ctrt')),
        'accumulated_volume': num(pick(row,'acml_vol')),
        'accumulated_trading_value': num(pick(row,'acml_tr_pbmn')),
        'foreign_holding_rate': num(pick(row,'hts_frgn_ehrt')),
        'foreign_net_buy_qty': num(pick(row,'frgn_ntby_qty')),
        'program_net_buy_qty': num(pick(row,'pgtr_ntby_qty')),
        'vi_code': pick(row,'vi_cls_code'),
        'overtime_vi_code': pick(row,'ovtm_vi_cls_code'),
        'market_warning_code': pick(row,'mrkt_warn_cls_code'),
        'short_over': pick(row,'short_over_yn'),
        'short_sale_available': pick(row,'ssts_yn'),
        'representative_market': pick(row,'rprs_mrkt_kor_name'),
        'sector_name': pick(row,'bstp_kor_isnm'),
        'stock_code': pick(row,'stck_shrn_iscd'),
    }
    compact={'symbol':symbol,'regular_close':regular,'after_hours_close':after,'reference_close':reference,'reference_session':session,'quote_context':{k:v for k,v in quote_context.items() if v not in (None,'')}}
    if env_bool('KIS_INCLUDE_RAW', False):
        compact['raw']=row
    return compact

def update_db(items):
    now=utc_now(); updated=0
    with get_connection() as conn:
        for item in items:
            if not item.get('reference_close'): continue
            row=conn.execute("SELECT date, close FROM price_bars WHERE symbol=? AND timeframe='1d' ORDER BY date DESC LIMIT 1",(item['symbol'],)).fetchone()
            if not row: continue
            base_close = float(row['close'] or 0)
            ref_close = float(item.get('reference_close') or 0)
            if base_close > 0 and ref_close > 0:
                ratio = ref_close / base_close
                if ratio < 0.5 or ratio > 2.0:
                    item['reference_rejected_reason'] = f'kis_reference_outlier_vs_latest_close:{ratio:.3f}'
                    continue
            conn.execute("""
                UPDATE price_bars
                SET regular_close=COALESCE(?, regular_close, close),
                    after_hours_close=?, reference_close=?, reference_session=?, reference_updated_at=?
                WHERE symbol=? AND date=? AND timeframe='1d'
            """,(item.get('regular_close'),item.get('after_hours_close'),item.get('reference_close'),item.get('reference_session'),now,item['symbol'],row['date']))
            updated+=1
    return updated

def main():
    ap=argparse.ArgumentParser(description='KIS read-only KR/NXT quote reference updater')
    ap.add_argument('--symbols')
    ap.add_argument('--limit',type=int,default=80)
    ap.add_argument('--output',default=OUT)
    args=ap.parse_args()
    init_db(); client=KisClient(); symbols=split_csv(args.symbols) or candidate_symbols(args.limit)
    if not client.settings.configured:
        packet={'run_at':utc_now(),'mode':'kis_quote_reference','summary':{'symbol_count':len(symbols),'updated_count':0,'provider_status':'optional_disabled'},'items':[],'warnings':[client.disabled_packet()['reason']],'provider_state':client.disabled_packet(),'authority':'read_only_market_data_context_no_orders'}
        attach_contract(packet,'kis_quote_reference_agent',status='ok',outputs={'updated_count':0},metrics=packet['summary'],warnings=packet['warnings'],next_actions=['Set KIS_ENABLE_READONLY=true and KIS_APP_KEY/KIS_APP_SECRET to enable KR/NXT reference prices.'])
        write_json(args.output, packet); print(json.dumps(packet,ensure_ascii=False,indent=2)); return
    errors=[]; items=[]
    import os
    price_path=os.getenv('KIS_PRICE_PATH',PRICE_PATH); price_tr=os.getenv('KIS_TR_ID_PRICE',PRICE_TR)
    after_path=os.getenv('KIS_AFTER_HOURS_PATH',AFTER_PATH); after_tr=os.getenv('KIS_TR_ID_AFTER_HOURS',AFTER_TR)
    for sym in symbols:
        code=kis_code(sym)
        try:
            base=client.get(price_path, price_tr, {'FID_COND_MRKT_DIV_CODE':'J','FID_INPUT_ISCD':code})
            ref=parse_reference(sym, first_output(base))
            try:
                after=client.get(after_path, after_tr, {'FID_COND_MRKT_DIV_CODE':'J','FID_INPUT_ISCD':code})
                after_ref=parse_reference(sym, first_output(after))
                if after_ref.get('after_hours_close') or after_ref.get('reference_session') == 'nxt_after_market':
                    ref.update({k:v for k,v in after_ref.items() if k!='raw' and v is not None});
                    if env_bool('KIS_INCLUDE_RAW', False): ref['after_raw']=after_ref.get('raw')
            except Exception as exc:
                ref['after_hours_error']=type(exc).__name__
            items.append(ref)
        except Exception as exc:
            errors.append({'symbol':sym,'error':type(exc).__name__,'message':str(exc)[:240]})
    updated=update_db(items)
    packet={'run_at':utc_now(),'mode':'kis_quote_reference','provider':'korea_investment_openapi','real_trading':False,'authority':'read_only_market_data_context_no_orders','summary':{'symbol_count':len(symbols),'item_count':len(items),'updated_count':updated,'error_count':len(errors)},'items':items,'errors':errors,'warnings':['KIS quote data updates latest reference price only; historical OHLC replay remains regular-session until separate intraday/NXT history is stored.']}
    attach_contract(packet,'kis_quote_reference_agent',status='degraded' if errors else 'ok',outputs={'updated_count':updated,'item_count':len(items)},metrics=packet['summary'],warnings=packet['warnings']+[e['message'] for e in errors[:3]],next_actions=['Use reference_session/reference_close for KR latest basis and liquidity guards; do not grant recommendation authority from quote data alone.'])
    write_json(args.output, packet); print(json.dumps(packet,ensure_ascii=False,indent=2))
if __name__=='__main__': main()
