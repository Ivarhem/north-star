#!/usr/bin/env python3
from __future__ import annotations
import argparse, json, os, sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from app.database import get_connection
from tools.agents.lib.kis_client import KisClient, output_rows, pick, num
from tools.agents.lib.volatility_policy import stop_context

DEFAULT_STATE = '/tmp/kis_real_position_monitor_state.json'
WATCHER_HEARTBEAT = '/tmp/kis_stop_loss_watcher_heartbeat.json'
NEAR_STOP_PNL_BUFFER_PCT = 1.0
NEAR_STOP_PRICE_BUFFER_PCT = 1.0
WATCH = {
    '001540': {
        'name': '안국약품',
        'loss_levels': [-5.0, -8.0],
        'recovery_levels': [3.0, 5.0],
        'price_below': [9940.0],
        'price_above': [11050.0, 11560.0, 11630.0],
    },
    '002780': {
        'name': '진흥기업',
        'loss_levels': [-3.0, -5.0],
        'recovery_levels': [3.0, 5.0],
        'price_below': [1015.0],
        'price_above': [1121.0, 1163.0, 1193.0],
    },
    '001260': {
        'name': '남광토건',
        'loss_levels': [-3.0, -5.0],
        'recovery_levels': [3.0, 5.0],
        'price_below': [11340.0],
        'price_above': [12500.0, 13010.0, 13250.0],
    },
    '004170': {
        'name': '신세계',
        'loss_levels': [0.0, -3.0],
        'recovery_levels': [3.0, 5.0],
        'price_below': [718000.0],
        'price_above': [760000.0],
    },
    '012160': {
        'name': '영흥',
        'loss_levels': [-5.0, -6.0, -8.0],
        'recovery_levels': [-3.0, 0.0],
        'price_below': [1550.0, 1500.0, 1450.0],
        'price_above': [1622.0, 1700.0],
    },
    '037710': {
        'name': '광주신세계',
        'loss_levels': [-5.0, -6.0, -8.0],
        'recovery_levels': [-3.0, 0.0],
        'price_below': [45000.0, 43000.0],
        'price_above': [46750.0, 50400.0],
    },
    '097800': {
        'name': '윈팩',
        'loss_levels': [-3.0, -5.0, -8.0],
        'recovery_levels': [3.0, 5.0],
        'price_below': [2050.0, 1970.0],
        'price_above': [2200.0, 2300.0],
    },
    '111710': {
        'name': '남화산업',
        'loss_levels': [-3.0, -5.0, -8.0],
        'recovery_levels': [0.0, 3.0],
        'price_below': [6100.0, 5860.0],
        'price_above': [6370.0, 6600.0],
    },
    '122350': {
        'name': '삼기',
        'loss_levels': [-7.0, -8.0, -10.0],
        'recovery_levels': [-5.0, 0.0],
        'price_below': [1750.0, 1650.0, 1600.0],
        'price_above': [1851.0],
    },
    '177350': {
        'name': '베셀',
        'loss_levels': [-3.0, -5.0, -8.0],
        'recovery_levels': [3.0, 5.0],
        'price_below': [750.0, 720.0],
        'price_above': [800.0, 850.0],
    },
}

def utc_now():
    return datetime.now(timezone.utc).isoformat()

def load_state(path: Path) -> dict:
    try:
        return json.loads(path.read_text())
    except Exception:
        return {'sent': {}}

def save_state(path: Path, state: dict) -> None:
    path.write_text(json.dumps(state, ensure_ascii=False, indent=2))

def account_parts(client: KisClient) -> tuple[str, str]:
    acct=(client.settings.account_cano or '').replace('-', '')
    prod=client.settings.account_product_code or ''
    if len(acct) >= 10 and (not prod or len(prod) != 2):
        prod=acct[-2:]
        acct=acct[:-2]
    if not acct or not prod:
        raise RuntimeError('missing KIS account settings')
    return acct, prod

def balance_rows(client: KisClient) -> list[dict]:
    acct, prod = account_parts(client)
    env=(os.getenv('KIS_ENV') or '').lower()
    base=client.settings.base_url.lower()
    tr_id=os.getenv('KIS_TR_ID_BALANCE')
    if not tr_id:
        tr_id = 'VTTC8434R' if ('mock' in base or 'vts' in base or env in {'mock','vts'}) else 'TTTC8434R'
    query={'CANO':acct,'ACNT_PRDT_CD':prod,'AFHR_FLPR_YN':'N','OFL_YN':'','INQR_DVSN':'02','UNPR_DVSN':'01','FUND_STTL_ICLD_YN':'N','FNCG_AMT_AUTO_RDPT_YN':'N','PRCS_DVSN':'00','CTX_AREA_FK100':'','CTX_AREA_NK100':''}
    payload=client.get('/uapi/domestic-stock/v1/trading/inquire-balance', tr_id, query, timeout=15)
    if payload.get('rt_cd') != '0':
        raise RuntimeError(f"KIS balance failed: {payload.get('msg_cd')} {payload.get('msg1')}")
    return output_rows(payload)

def parse_holdings(rows: list[dict]) -> list[dict]:
    out=[]
    for row in rows:
        code=str(pick(row,'pdno','prdt_code','stck_shrn_iscd','isu_cd') or '').zfill(6)
        if code not in WATCH:
            continue
        qty=num(pick(row,'hldg_qty','ord_psbl_qty','evlu_qty','qty')) or 0.0
        if qty <= 0:
            continue
        current=num(pick(row,'prpr','now_pric','stck_prpr'))
        avg=num(pick(row,'pchs_avg_pric','pchs_avg_price','avg_prvs'))
        pnl_rate=num(pick(row,'evlu_pfls_rt','evlu_erng_rt'))
        pnl=num(pick(row,'evlu_pfls_amt','evlu_erng_amt'))
        eval_amt=num(pick(row,'evlu_amt'))
        out.append({'code':code,'name':pick(row,'prdt_name','prdt_name120','hts_kor_isnm') or WATCH[code]['name'],'qty':qty,'sellable_qty':num(pick(row,'ord_psbl_qty')),'current_price':current,'avg_price':avg,'pnl_rate_pct':pnl_rate,'pnl':pnl,'eval_amt':eval_amt})
    return out

def build_alerts(items: list[dict], state: dict, vol_conn=None) -> list[dict]:
    sent=state.setdefault('sent', {})
    alerts=[]
    seen_codes={item['code'] for item in items}
    for item in items:
        code=item['code']; cfg=WATCH[code]; rate=item.get('pnl_rate_pct'); price=item.get('current_price')
        vol_ctx = stop_context(vol_conn, code, min([float(x) for x in (cfg.get('loss_levels') or []) if float(x) < 0], default=None)) if vol_conn is not None else {}
        adjusted_loss_pct = vol_ctx.get('adjusted_stop_loss_pct')
        code_sent=sent.setdefault(code, {})
        if rate is not None:
            for level in cfg.get('loss_levels') or []:
                adjusted_level = adjusted_loss_pct if float(level) < 0 and adjusted_loss_pct is not None else level
                key=f'loss_below_{level}_vol_{adjusted_level}'
                if rate <= adjusted_level and not code_sent.get(key):
                    item_with_context={**item, 'volatility_context': vol_ctx, 'adjusted_loss_level': adjusted_level}
                    alerts.append({'severity':'warning','code':code,'name':item['name'],'kind':'loss_below','level':level,'adjusted_level':adjusted_level,'item':item_with_context})
                    code_sent[key]=utc_now()
            for level in cfg.get('recovery_levels') or []:
                key=f'recovery_above_{level}'
                if rate >= level and not code_sent.get(key):
                    alerts.append({'severity':'info','code':code,'name':item['name'],'kind':'recovery_above','level':level,'item':item})
                    code_sent[key]=utc_now()
        if rate is not None:
            stop_levels = [float(x) for x in (cfg.get('loss_levels') or []) if float(x) < 0]
            if stop_levels:
                stop_level = min(stop_levels)
                adjusted_stop = adjusted_loss_pct if adjusted_loss_pct is not None else stop_level
                key = f'near_loss_stop_{stop_level}_vol_{adjusted_stop}'
                if adjusted_stop < rate <= adjusted_stop + NEAR_STOP_PNL_BUFFER_PCT and not code_sent.get(key):
                    item_with_context={**item, 'volatility_context': vol_ctx, 'adjusted_loss_level': adjusted_stop}
                    alerts.append({'severity':'warning','code':code,'name':item['name'],'kind':'near_loss_stop','level':stop_level,'adjusted_level':adjusted_stop,'item':item_with_context})
                    code_sent[key]=utc_now()
        if price is not None:
            for level in cfg.get('price_below') or []:
                key=f'price_below_{int(level)}'
                if price <= level and not code_sent.get(key):
                    alerts.append({'severity':'warning','code':code,'name':item['name'],'kind':'price_below','level':level,'item':item})
                    code_sent[key]=utc_now()
                near_key=f'near_price_below_{int(level)}'
                upper=float(level) * (1.0 + NEAR_STOP_PRICE_BUFFER_PCT / 100.0)
                if float(level) < price <= upper and not code_sent.get(near_key):
                    alerts.append({'severity':'warning','code':code,'name':item['name'],'kind':'near_price_below','level':level,'item':item})
                    code_sent[near_key]=utc_now()
            for level in cfg.get('price_above') or []:
                key=f'price_above_{int(level)}'
                if price >= level and not code_sent.get(key):
                    alerts.append({'severity':'info','code':code,'name':item['name'],'kind':'price_above','level':level,'item':item})
                    code_sent[key]=utc_now()
    for code, cfg in WATCH.items():
        if code not in seen_codes:
            key=f'{code}:not_held'
            if not sent.get(key):
                alerts.append({'severity':'info','code':code,'name':cfg['name'],'kind':'not_held','level':0,'item':{'code':code,'name':cfg['name'],'qty':0}})
                sent[key]=utc_now()
    return alerts

def format_alerts(alerts: list[dict]) -> str:
    lines=['실계좌 포지션 모니터 알림']
    for a in alerts:
        item=a['item']; rate=item.get('pnl_rate_pct'); price=item.get('current_price')
        if a['kind']=='loss_below':
            adjusted = a.get('adjusted_level', a['level'])
            desc=f"손실률 {rate:.2f}% <= 조정기준 {adjusted:.2f}% (기존 {a['level']:.0f}%)"
        elif a['kind']=='recovery_above':
            desc=f"손익률 {rate:.2f}% >= {a['level']:.0f}%"
        elif a['kind']=='near_loss_stop':
            adjusted = a.get('adjusted_level', a['level'])
            desc=f"손실률 {rate:.2f}% — 조정 손절 기준 {adjusted:.2f}% 근접 (기존 {a['level']:.0f}%)"
        elif a['kind']=='price_below':
            desc=f"현재가 {price:,.0f} <= {a['level']:,.0f}"
        elif a['kind']=='near_price_below':
            desc=f"현재가 {price:,.0f} — 가격 기준 {a['level']:,.0f} 근접"
        elif a['kind']=='price_above':
            desc=f"현재가 {price:,.0f} >= {a['level']:,.0f}"
        else:
            desc='잔고에서 사라짐'
        lines.append(f"- {item.get('name')} `{item.get('code')}`: {desc}, 보유 {item.get('qty')}주, 매도가능 {item.get('sellable_qty')}")
    lines.append('주문은 실행하지 않았어. 매도하려면 종목/수량/가격을 명시해줘.')
    return '\n'.join(lines)

def watcher_stale_alert(path: Path, max_age_seconds: int = 180) -> dict | None:
    try:
        data=json.loads(path.read_text())
        run_at=str(data.get('run_at') or '')
        ts=datetime.fromisoformat(run_at.replace('Z','+00:00'))
        age=(datetime.now(timezone.utc)-ts).total_seconds()
        if age <= max_age_seconds:
            return None
        return {'severity':'warning','code':'WATCHER','name':'KIS stop-loss watcher','kind':'watcher_stale','level':max_age_seconds,'item':{'code':'WATCHER','name':'KIS stop-loss watcher','qty':0,'sellable_qty':None,'current_price':age}}
    except FileNotFoundError:
        return {'severity':'warning','code':'WATCHER','name':'KIS stop-loss watcher','kind':'watcher_missing','level':0,'item':{'code':'WATCHER','name':'KIS stop-loss watcher','qty':0,'sellable_qty':None}}
    except Exception as exc:
        return {'severity':'warning','code':'WATCHER','name':'KIS stop-loss watcher','kind':'watcher_error','level':0,'item':{'code':'WATCHER','name':f'KIS stop-loss watcher error: {type(exc).__name__}','qty':0,'sellable_qty':None}}

def main():
    ap=argparse.ArgumentParser(description='Read-only KIS real position monitor; emits JSON alerts only, no orders.')
    ap.add_argument('--state', default=DEFAULT_STATE)
    ap.add_argument('--watcher-heartbeat', default=WATCHER_HEARTBEAT)
    ap.add_argument('--watcher-max-age-seconds', type=int, default=180)
    ap.add_argument('--once', action='store_true')
    args=ap.parse_args()
    os.environ.setdefault('KIS_ENABLE_READONLY', 'true')
    state_path=Path(args.state)
    state=load_state(state_path)
    client=KisClient()
    rows=balance_rows(client)
    items=parse_holdings(rows)
    with get_connection() as vol_conn:
        alerts=build_alerts(items,state,vol_conn)
    stale=watcher_stale_alert(Path(args.watcher_heartbeat), args.watcher_max_age_seconds)
    if stale:
        sent=state.setdefault('sent', {})
        key=f"watcher:{stale['kind']}"
        if not sent.get(key):
            alerts.append(stale)
            sent[key]=utc_now()
    save_state(state_path,state)
    packet={'run_at':utc_now(),'mode':'kis_real_position_monitor','real_trading':False,'authority':'read_only_balance_price_alert_no_orders','items':items,'alerts':alerts,'alert_text':format_alerts(alerts) if alerts else '', 'summary':{'holding_count':len(items),'alert_count':len(alerts)}}
    print(json.dumps(packet, ensure_ascii=False, indent=2))

if __name__ == '__main__':
    main()
