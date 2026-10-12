#!/usr/bin/env python3
from __future__ import annotations
import argparse,json,math,random,sqlite3,sys,time
from datetime import date as date_cls, datetime, timezone, timedelta
from zoneinfo import ZoneInfo
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from app.config import get_settings
from app.database import (
    daily_market_context_coverage,
    init_db,
    latest_financial_quality,
    list_daily_market_context,
    save_latest_artifact,
)
from tools.agents.lib.agent_contract import attach_contract
from tools.agents.lib.fx import load_usdkrw_series, fx_for_date, normalize_trade_price, price_to_krw, fx_rate_for_symbol
from tools.agents.lib.fund_universe_provenance import coverage_for_dates
from tools.agents.lib.runtime import write_json_and_static, read_json

DEFAULT_CAPITAL=10_000_000.0
DEFAULT_REPLAY_START_DATE='2023-01-01'
REPLAY_BUSINESS_TZ='Asia/Seoul'
DEFAULT_SEASON_ID='fair_start_2023_10m_krw'
ARCHIVE_TOP_LIMIT=20
ARCHETYPES=[
 {'style':'trend','cash_buffer':0.20,'max_positions':6,'risk_per_trade':0.13,'score_min':58,'target_pct':8,'stop_pct':-6},
 {'style':'breakout','cash_buffer':0.12,'max_positions':5,'risk_per_trade':0.15,'score_min':60,'target_pct':10,'stop_pct':-7},
 {'style':'balanced','cash_buffer':0.35,'max_positions':7,'risk_per_trade':0.09,'score_min':55,'target_pct':6,'stop_pct':-5},
 {'style':'defensive','cash_buffer':0.55,'max_positions':4,'risk_per_trade':0.07,'score_min':62,'target_pct':5,'stop_pct':-4},
 {'style':'mean_reversion','cash_buffer':0.25,'max_positions':6,'risk_per_trade':0.11,'score_min':57,'target_pct':6,'stop_pct':-6},
 {'style':'volume_surge','cash_buffer':0.22,'max_positions':6,'risk_per_trade':0.12,'score_min':59,'target_pct':8,'stop_pct':-6},
 {'style':'value','cash_buffer':0.32,'max_positions':7,'risk_per_trade':0.085,'score_min':56,'target_pct':7,'stop_pct':-6},
 {'style':'quality','cash_buffer':0.28,'max_positions':6,'risk_per_trade':0.095,'score_min':58,'target_pct':8,'stop_pct':-5},
 {'style':'garp','cash_buffer':0.24,'max_positions':6,'risk_per_trade':0.10,'score_min':58,'target_pct':9,'stop_pct':-6},
 {'style':'dividend','cash_buffer':0.45,'max_positions':6,'risk_per_trade':0.075,'score_min':57,'target_pct':5,'stop_pct':-4},
 {'style':'financial_safety','cash_buffer':0.50,'max_positions':5,'risk_per_trade':0.07,'score_min':60,'target_pct':5,'stop_pct':-4},
 {'style':'regime_adaptive','cash_buffer':0.30,'max_positions':6,'risk_per_trade':0.105,'score_min':58,'target_pct':8,'stop_pct':-5.5},
 {'style':'convex_momentum','cash_buffer':0.18,'max_positions':5,'risk_per_trade':0.12,'score_min':63,'target_pct':14,'stop_pct':-5.5},
]

# Paper replay friction model. Values are intentionally simple/conservative and
# configurable through CLI args in basis points / tax percent. US capital-gains tax
# is applied per profitable sell as a conservative proxy; real tax treatment may
# differ by account/country/year and this remains paper-only research.
DEFAULT_KR_COMMISSION_BPS=1.5
DEFAULT_KR_SELL_TAX_BPS=15.0
DEFAULT_US_COMMISSION_BPS=5.0
DEFAULT_US_SELL_FEE_BPS=0.30
DEFAULT_US_GAIN_TAX_PCT=22.0
MIN_CASH_UNIT=100.0
DEFAULT_MAX_DAILY_PARTICIPATION_PCT=0.25
DEFAULT_MAX_TRADE_NOTIONAL_KRW=0.0
DEFAULT_MAX_MARKET_CAP_PARTICIPATION_PCT=0.05
DEFAULT_MAX_FUND_EQUITY_MULTIPLE_FOR_SIZING=2.0
DEFAULT_EQUITY_SIZING_BASE_MULTIPLIER=0.8
DEFAULT_MIN_EQUITY_SIZING_MULTIPLIER=0.5
DEFAULT_MAX_EQUITY_SIZING_MULTIPLIER=1.0
DEFAULT_MAX_DAILY_BUYS_PER_FUND=3
DEFAULT_MIN_ADD_COOLDOWN_DAYS=3
DEFAULT_MAX_PYRAMID_ADDS_PER_POSITION=2
DEFAULT_MAX_AVERAGE_DOWN_ADDS_PER_POSITION=1
DEFAULT_MIN_SIGNAL_DECAY_HOLD_DAYS=0
DEFAULT_REBUY_COOLDOWN_DAYS=3
DEFAULT_BLOCK_UPPER_LIMIT_ENTRY=True
DEFAULT_MOMENTUM_CHASE_MAX_CLOSE_RET_PCT=25.0
DEFAULT_GAP_CHASE_MAX_OPEN_RET_PCT=20.0
DEFAULT_GAP_CHASE_MAX_LOW_RET_PCT=10.0
DEFAULT_EVENT_MOMENTUM_BOTH_TOUCHED_CLOSE_TOP_PCT=35.0
DEFAULT_EVENT_MOMENTUM_SATELLITE_POSITION_PCT=8.0
DEFAULT_CONVEX_MIN_BET_MULTIPLIER=0.25
DEFAULT_CONVEX_MAX_BET_MULTIPLIER=2.0
DEFAULT_CONVEX_WIN_MULTIPLIER=2.0
DEFAULT_CONVEX_LOSS_MULTIPLIER=0.5
ATTRIBUTION_STRESS_BPS=(10,25,50)
CHILD_RUNTIME_STATE_KEYS={
    'positions','history','trade_attribution','convex_sizing_state',
    'convex_sizing_ledger','_entry_feasibility_skip_count',
    '_entry_feasibility_skip_reasons',
}

def child_seed_state(parent):
    return {k:v for k,v in dict(parent).items() if k not in CHILD_RUNTIME_STATE_KEYS}

def initial_capital_for_sizing(fund, args) -> float:
    return float(fund.get('initial_capital') or getattr(args, 'initial_capital', DEFAULT_CAPITAL) or DEFAULT_CAPITAL)


def clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def equity_sizing_multiplier(fund, args) -> float:
    base=float(getattr(args, 'equity_sizing_base_multiplier', DEFAULT_EQUITY_SIZING_BASE_MULTIPLIER) or 0.0)
    lo=float(getattr(args, 'min_equity_sizing_multiplier', DEFAULT_MIN_EQUITY_SIZING_MULTIPLIER) or 0.0)
    hi=float(getattr(args, 'max_equity_sizing_multiplier', DEFAULT_MAX_EQUITY_SIZING_MULTIPLIER) or 0.0)
    if hi <= 0:
        return 0.0
    if lo > hi:
        lo, hi = hi, lo
    hist=fund.get('history') or []
    ret=latest_return(fund) if hist else 0.0
    mdd=latest_mdd(fund) if hist else 0.0
    age=float(fund.get('age_days') or 0.0)
    mult=base
    if age < 30:
        mult -= 0.20
    elif age < 60:
        mult -= 0.10
    if ret >= 100.0 and mdd <= 10.0 and age >= 90:
        mult += 0.15
    elif ret >= 30.0 and mdd <= 12.0 and age >= 60:
        mult += 0.10
    elif ret < 0.0:
        mult -= 0.15
    if mdd > 20.0:
        mult -= 0.25
    elif mdd > 12.0:
        mult -= 0.15
    current_dd=abs(float((hist[-1] or {}).get('mdd_pct') or 0.0)) if hist else 0.0
    if current_dd > 8.0:
        mult -= 0.10
    return round(clamp(mult, lo, hi), 3)


def equity_capital_for_sizing(fund, prices, args) -> float:
    equity, _ = value(fund, prices) if prices else (float(fund.get('cash') or 0.0), 0.0)
    return money_floor(equity * equity_sizing_multiplier(fund, args))


def convex_sizing_enabled(fund) -> bool:
    return str(fund.get('style') or '') == 'convex_momentum' or bool(fund.get('convex_sizing_enabled'))


def convex_bucket_key(role: str | None) -> str:
    return str(role or 'unknown')


def convex_bet_multiplier(fund, role: str | None, args) -> float:
    if not convex_sizing_enabled(fund):
        return 1.0
    state=fund.setdefault('convex_sizing_state', {})
    key=convex_bucket_key(role)
    raw=float(state.get(key, state.get('overall', 1.0)) or 1.0)
    lo=float(getattr(args, 'convex_min_bet_multiplier', DEFAULT_CONVEX_MIN_BET_MULTIPLIER) or DEFAULT_CONVEX_MIN_BET_MULTIPLIER)
    hi=float(getattr(args, 'convex_max_bet_multiplier', DEFAULT_CONVEX_MAX_BET_MULTIPLIER) or DEFAULT_CONVEX_MAX_BET_MULTIPLIER)
    if lo > hi:
        lo, hi = hi, lo
    return round(clamp(raw, lo, hi), 3)


def update_convex_sizing_state(fund, role: str | None, pnl: float, args) -> None:
    if not convex_sizing_enabled(fund):
        return
    key=convex_bucket_key(role)
    state=fund.setdefault('convex_sizing_state', {})
    prev=convex_bet_multiplier(fund, key, args)
    factor=float(getattr(args, 'convex_win_multiplier', DEFAULT_CONVEX_WIN_MULTIPLIER) if pnl > 0 else getattr(args, 'convex_loss_multiplier', DEFAULT_CONVEX_LOSS_MULTIPLIER))
    lo=float(getattr(args, 'convex_min_bet_multiplier', DEFAULT_CONVEX_MIN_BET_MULTIPLIER) or DEFAULT_CONVEX_MIN_BET_MULTIPLIER)
    hi=float(getattr(args, 'convex_max_bet_multiplier', DEFAULT_CONVEX_MAX_BET_MULTIPLIER) or DEFAULT_CONVEX_MAX_BET_MULTIPLIER)
    if lo > hi:
        lo, hi = hi, lo
    state[key]=round(clamp(prev*factor, lo, hi), 3)
    state['overall']=round(clamp((float(state.get('overall', 1.0) or 1.0)*0.7) + (state[key]*0.3), lo, hi), 3)
    ledger=fund.setdefault('convex_sizing_ledger', [])
    ledger.append({'role':key,'pnl':round(float(pnl or 0.0),2),'prev_multiplier':round(prev,3),'next_multiplier':state[key]})
    if len(ledger) > 80:
        del ledger[:-80]


def money_floor(v: float, unit: float = MIN_CASH_UNIT) -> float:
    return max(0.0, int(float(v) // unit) * unit)

def signed_money_floor(v: float, unit: float = MIN_CASH_UNIT) -> float:
    value = float(v)
    sign = -1.0 if value < 0 else 1.0
    return sign * (int(abs(value) // unit) * unit)

def money_round(v: float, unit: float = MIN_CASH_UNIT) -> float:
    return round(float(v) / unit) * unit

def is_kr_symbol(sym: str) -> bool:
    return str(sym).endswith('.KS') or str(sym).endswith('.KQ')

def buy_fee(sym: str, notional: float, args) -> float:
    bps = args.kr_commission_bps if is_kr_symbol(sym) else args.us_commission_bps
    return max(0.0, notional * bps / 10000.0)

def sell_costs(sym: str, notional: float, gross_pnl: float, args) -> dict:
    if is_kr_symbol(sym):
        commission = notional * args.kr_commission_bps / 10000.0
        sell_tax = notional * args.kr_sell_tax_bps / 10000.0
        gain_tax = 0.0
    else:
        commission = notional * args.us_commission_bps / 10000.0
        sell_tax = notional * args.us_sell_fee_bps / 10000.0
        gain_tax = max(0.0, gross_pnl) * args.us_gain_tax_pct / 100.0
    total = max(0.0, commission + sell_tax + gain_tax)
    return {'commission':commission,'sell_tax':sell_tax,'gain_tax':gain_tax,'total':total}

def avg(xs): return sum(xs)/len(xs) if xs else None
def pct(a,b): return (a/b-1)*100 if b else 0.0

def num(v, default=None):
    try:
        if v is None: return default
        return float(v)
    except Exception:
        return default

def parse_date_arg(value: str | None, default: date_cls | None = None) -> date_cls | None:
    if not value:
        return default
    try:
        return date_cls.fromisoformat(str(value)[:10])
    except Exception:
        return default


def season_metadata(season_id: str, start_date: date_cls, initial_capital: float) -> dict:
    return {
        'id': season_id,
        'status': 'current',
        'start_date': start_date.isoformat(),
        'initial_capital': float(initial_capital),
        'currency': 'KRW',
        'fair_start_policy': 'all current-season paper funds start day 1 with the same initial capital',
        'archive_policy': 'older long-lived/high-performing funds are retained as archive/seed/champion references, not deleted or ranked against current season',
    }

def archive_reference_from_latest(current_season_id: str, top_limit: int = ARCHIVE_TOP_LIMIT) -> dict:
    prior = read_json('/tmp/paper_fund_price_replay_latest.json')
    if not isinstance(prior, dict) or prior.get('_read_error'):
        prior = read_json(str(ROOT / 'state' / 'latest' / 'paper_fund_price_replay_latest.json'))
    if not isinstance(prior, dict) or prior.get('_read_error'):
        return {'source_found': False, 'funds': [], 'champions': [], 'source_run_at': None}
    prior_season = (prior.get('season') or {}).get('id') or prior.get('season_id') or 'legacy_pre_season'
    if prior_season == current_season_id:
        return {'source_found': False, 'reason': 'latest artifact already belongs to current season', 'funds': [], 'champions': [], 'source_run_at': prior.get('run_at')}
    rows = []
    for f in prior.get('standings') or []:
        row = {k: f.get(k) for k in ('id','style','generation','age_days','return_pct','mdd_pct','equity','current_asset','trade_count','position_count','longevity_adjusted_quality_score','fund_quality_score','strategy_mix','factor_mix') if k in f}
        row.update({'season_id': prior_season, 'source': 'archived_price_replay', 'archive_role': 'legacy_seed_reference'})
        try:
            age = float(row.get('age_days') or 0)
            ret = float(row.get('return_pct') or 0)
            quality = float(row.get('longevity_adjusted_quality_score') or row.get('fund_quality_score') or ret)
        except Exception:
            age = ret = quality = 0.0
        if age >= 500 or (age >= 90 and (ret > 0 or quality > 0)):
            row['archive_role'] = 'longevity_champion_reference' if age >= 500 else 'legacy_champion_reference'
        rows.append(row)
    rows = sorted(rows, key=lambda x: (float(x.get('age_days') or 0), float(x.get('longevity_adjusted_quality_score') or x.get('fund_quality_score') or x.get('return_pct') or 0)), reverse=True)[:top_limit]
    return {'source_found': bool(rows), 'season_id': prior_season, 'source_run_at': prior.get('run_at'), 'start_date': prior.get('start_date'), 'end_date': prior.get('end_date'), 'initial_capital': (prior.get('season') or {}).get('initial_capital') or (prior.get('recommendation_eligibility_policy') or {}).get('initial_capital'), 'funds': rows, 'champions': [r for r in rows if str(r.get('archive_role','')).endswith('champion_reference')]}

def load_factor_snapshot(symbols):
    snapshot={}
    for sym in symbols:
        fq=None
        if str(sym).endswith(('.KS','.KQ')):
            try:
                fq=latest_financial_quality(sym)
            except Exception:
                fq=None
        val=(fq or {}).get('valuation_metrics') or {}
        debt=num((fq or {}).get('debt_ratio_pct'))
        op_margin=num((fq or {}).get('operating_margin_pct'))
        rev_growth=num((fq or {}).get('revenue_growth_pct'))
        op_growth=num((fq or {}).get('operating_income_growth_pct'))
        per=num(val.get('per')); pbr=num(val.get('pbr')); roe=num(val.get('roe_pct')); ev_ebitda=num(val.get('ev_ebitda')); div_yield=num(val.get('dividend_yield_pct')); market_cap=num(val.get('market_cap'))
        value_score=0.0; quality_score=0.0; growth_score=0.0; yield_score=0.0; safety_score=0.0; tags=[]
        if per is not None:
            if 0 < per <= 8: value_score += 8; tags.append('low_per')
            elif per <= 12: value_score += 6
            elif per <= 18: value_score += 2
            elif per >= 35: value_score -= 5; tags.append('expensive_per')
        if pbr is not None:
            if pbr <= 0.8: value_score += 8; tags.append('low_pbr')
            elif pbr <= 1.2: value_score += 6
            elif pbr <= 1.8: value_score += 2
            elif pbr >= 4: value_score -= 4; tags.append('expensive_pbr')
        if ev_ebitda is not None:
            if ev_ebitda <= 6: value_score += 4
            elif ev_ebitda >= 20: value_score -= 3
        if roe is not None:
            if roe >= 18: quality_score += 9; tags.append('high_roe')
            elif roe >= 10: quality_score += 6
            elif roe < 0: quality_score -= 8; safety_score -= 6; tags.append('negative_roe')
        if op_margin is not None:
            if op_margin >= 12: quality_score += 5
            elif op_margin < 0: quality_score -= 7; safety_score -= 5; tags.append('negative_margin')
        if rev_growth is not None:
            if rev_growth >= 12: growth_score += 5; tags.append('revenue_growth')
            elif rev_growth < -15: growth_score -= 5; safety_score -= 3
        if op_growth is not None:
            if op_growth >= 15: growth_score += 4
            elif op_growth < -25: growth_score -= 5
        if debt is not None:
            if debt <= 80: safety_score += 6; tags.append('low_debt')
            elif debt <= 160: safety_score += 2
            elif debt >= 250: safety_score -= 8; tags.append('high_debt')
        if div_yield is not None:
            if div_yield >= 5: yield_score += 7; tags.append('high_yield')
            elif div_yield >= 2: yield_score += 4
            elif div_yield == 0: yield_score -= 2
        if value_score > 0 and quality_score < -2:
            value_score -= 5; tags.append('value_trap_risk')
        if growth_score > 0 and value_score >= 4 and quality_score >= 4:
            tags.append('garp_candidate')
        snapshot[sym]={'symbol':sym,'available':bool(fq or any(v is not None for v in (per,pbr,roe,ev_ebitda,market_cap,div_yield))),'financial_quality':fq,'metrics':{'per':per,'pbr':pbr,'roe_pct':roe,'ev_ebitda':ev_ebitda,'market_cap':market_cap,'dividend_yield_pct':div_yield,'debt_ratio_pct':debt,'operating_margin_pct':op_margin,'revenue_growth_pct':rev_growth,'operating_income_growth_pct':op_growth},'scores':{'value':round(max(-10,min(18,value_score)),2),'quality':round(max(-12,min(18,quality_score)),2),'growth':round(max(-10,min(12,growth_score)),2),'yield':round(max(-5,min(10,yield_score)),2),'financial_safety':round(max(-12,min(12,safety_score)),2)},'tags':tags,'policy':'cached_per_pbr_roe_ev_ebitda_market_cap_dividend_debt_margin_growth_factor_snapshot'}
    return snapshot

def factor_adjustment_for_style(style, factor):
    if not factor or not factor.get('available'):
        return 0.0, []
    s=factor.get('scores') or {}; tags=factor.get('tags') or []
    weights={
        'value': {'value':0.65,'quality':0.20,'financial_safety':0.15},
        'quality': {'quality':0.60,'financial_safety':0.25,'growth':0.15},
        'garp': {'growth':0.35,'quality':0.35,'value':0.30},
        'dividend': {'yield':0.55,'financial_safety':0.30,'quality':0.15},
        'financial_safety': {'financial_safety':0.55,'quality':0.30,'value':0.15},
        'defensive': {'financial_safety':0.25,'quality':0.15},
        'balanced': {'quality':0.15,'value':0.10,'financial_safety':0.10},
    }.get(style, {})
    adj=sum(float(s.get(k) or 0)*w for k,w in weights.items())
    if 'value_trap_risk' in tags and style in ('value','garp','dividend'):
        adj -= 4
    if num((factor.get('metrics') or {}).get('roe_pct')) is not None and num((factor.get('metrics') or {}).get('roe_pct')) < 0 and style in ('quality','financial_safety'):
        adj -= 4
    return round(max(-10,min(12,adj)),2), tags[:6]


def load_general_universe(conn, explicit_symbols: str = '', max_symbols: int = 0):
    if explicit_symbols:
        raw=[x.strip() for x in explicit_symbols.split(',') if x.strip()]
        filtered=[x for x in raw if is_kr_symbol(x)]
        return filtered,'cli_symbols_kr_only'
    # Canonical shared universe: fund does not own a separate seed.
    try:
        data=json.load(open('/tmp/common_universe_latest.json'))
        items=[x for x in (data.get('items') or []) if x.get('symbol') and x.get('tradable', True) and x.get('asset_type') != 'index']
        if items:
            kr=[]; us=[]
            for it in items:
                sym=it.get('symbol')
                row=conn.execute("select count(*) as n from price_bars where timeframe='1d' and symbol=?",(sym,)).fetchone()
                if not (row and row['n']>=80): continue
                (kr if str(sym).endswith(('.KS','.KQ')) else us).append(sym)
            # Phase 1 broad-market fund replay is KR-only. US broad-market analysis
            # remains a disabled placeholder until its scale/cost is handled.
            if not max_symbols or max_symbols <= 0:
                return kr,'common_universe_kr_all_us_pending'
            return kr[:max_symbols],'common_universe_kr_capped_us_pending'
    except Exception:
        pass
    # Fallback only for bootstrap/debug when common universe has not run yet.
    ordered=[]; sources=[]
    for path,label in [('/tmp/recommendations_latest.json','recommendations'),('/tmp/strategy_candidates_latest.json','strategy_candidates'),('/tmp/universe_curator_latest.json','universe_curator')]:
        try:
            data=json.load(open(path)); items=data.get('items') or data.get('candidates') or data.get('selected') or []
            for row in items:
                sym=row.get('symbol') if isinstance(row,dict) else None
                if sym and not str(sym).startswith('^') and sym not in ordered: ordered.append(sym)
            if items: sources.append(label)
        except Exception: pass
    filtered=[]
    for sym in ordered:
        if not is_kr_symbol(sym): continue
        row=conn.execute("select count(*) as n from price_bars where timeframe='1d' and symbol=?",(sym,)).fetchone()
        if row and row['n']>=80: filtered.append(sym)
        if max_symbols and len(filtered)>=max_symbols: break
    return filtered,'fallback_' + ('+'.join(dict.fromkeys(sources)) or 'empty')

def load_market_context_by_date(start_date: str, end_date: str) -> dict[str, dict]:
    rows=list_daily_market_context('KR', start_date=start_date, end_date=end_date)
    return {str(row.get('trade_date')): row for row in rows if row.get('trade_date')}

def market_context_adjustment(style: str, context: dict | None) -> tuple[float, list[str]]:
    if not context:
        return 0.0, []
    adj=0.0; notes=[]
    risk=num(context.get('risk_on_score'))
    volatility=num(context.get('volatility_score'))
    fx_pressure=num(context.get('fx_pressure_score'))
    breadth=num(context.get('market_breadth_pct'))
    if risk is not None:
        if risk >= 65 and style in ('trend','breakout','volume_surge','quality','garp'):
            adj += 1.5; notes.append('risk_on_context')
        elif risk <= 38:
            adj -= 2.0 if style in ('trend','breakout','volume_surge','garp') else 1.0
            notes.append('risk_off_context')
    if volatility is not None and volatility >= 60:
        adj -= 1.0 if style in ('defensive','dividend','financial_safety') else 1.5
        notes.append('high_volatility_context')
    if fx_pressure is not None and fx_pressure >= 58:
        adj -= 0.75
        notes.append('fx_pressure_context')
    if breadth is not None:
        if breadth >= 60 and style in ('trend','breakout','volume_surge'):
            adj += 0.75; notes.append('positive_breadth_context')
        elif breadth <= 40:
            adj -= 0.75; notes.append('weak_breadth_context')
    return round(max(-4.0,min(3.0,adj)),2), notes

STYLE_ORDER=[a['style'] for a in ARCHETYPES]
STYLE_DEFAULTS={a['style']:dict(a) for a in ARCHETYPES}

def apply_style_defaults(fund, style=None, reset_params=False):
    style=style or fund.get('style') or STYLE_ORDER[0]
    fund['style']=style
    if reset_params:
        for k,v in STYLE_DEFAULTS.get(style, {}).items():
            if k != 'style':
                fund[k]=v
    fund['pyramid_enabled']=True
    fund['average_down_enabled']=True
    fund['scale_out_enabled']=style in ('trend','balanced','volume_surge','breakout','quality','garp','regime_adaptive','convex_momentum')
    fund['trailing_stop_enabled']=style in ('trend','breakout','volume_surge','quality','garp','regime_adaptive','convex_momentum')
    fund['allowed_strategy_roles']=strategy_roles_for_style(style)
    # Rebalance buys are not count-limited.  They are naturally bounded by
    # cash buffer, per-trade risk, and max single-symbol exposure.
    fund['max_symbol_exposure_pct']=0.24
    fund['average_down_trigger_pct']=max(2.0, abs(float(fund.get('stop_pct') or -5))*0.45)
    fund['pyramid_trigger_pct']=max(1.0, float(fund.get('target_pct') or 6)*0.35)
    if style == 'convex_momentum':
        fund['convex_sizing_enabled']=True
        fund['average_down_enabled']=False
        fund['pyramid_trigger_pct']=max(1.0, float(fund.get('target_pct') or 10)*0.25)
        fund['max_symbol_exposure_pct']=0.30
    return fund

def seed_funds(n, capital):
    funds=[]
    for i in range(n):
        base=dict(ARCHETYPES[i%len(ARCHETYPES)]); rng=random.Random(3000+i)
        for k,span in [('cash_buffer',0.08),('risk_per_trade',0.035),('score_min',5),('target_pct',2),('stop_pct',1.5)]:
            base[k]=round(base[k]+rng.uniform(-span,span),3)
        base['cash_buffer']=min(max(base['cash_buffer'],0.05),0.75); base['risk_per_trade']=min(max(base['risk_per_trade'],0.03),0.22); base['stop_pct']=min(base['stop_pct'],-1.5)
        apply_style_defaults(base, base['style'])
        base.update({'id':f'price_fund_{i+1:03d}','generation':1,'age_days':0,'status':'active','cash':capital,'initial_capital':capital,'positions':{},'last_exit_by_symbol':{},'last_sell_by_symbol':{},'history':[],'trade_count':0,'realized_pnl':0.0,'total_costs':0.0})
        funds.append(base)
    return funds

def seed_funds_from_standings(path, capital, start_date, limit=0):
    data=read_json(path)
    rows=data.get('standings') if isinstance(data, dict) else None
    if not isinstance(rows, list):
        return []
    out=[]
    keep_keys={
        'style','generation','parent_id','challenger_type','cash_buffer','max_positions','risk_per_trade',
        'score_min','target_pct','stop_pct','pyramid_enabled','average_down_enabled',
        'max_symbol_exposure_pct','scale_out_enabled','trailing_stop_enabled',
        'allowed_strategy_roles',
    }
    for i,row in enumerate(rows):
        if limit and len(out) >= int(limit):
            break
        if not isinstance(row, dict) or not row.get('id'):
            continue
        fund={k:row.get(k) for k in keep_keys if k in row}
        fund['id']=str(row.get('id'))
        fund['style']=fund.get('style') or STYLE_ORDER[i % len(STYLE_ORDER)]
        fund['generation']=int(num(fund.get('generation'), 1) or 1)
        for k,v in STYLE_DEFAULTS.get(fund['style'], {}).items():
            if k != 'style' and fund.get(k) is None:
                fund[k]=v
        apply_style_defaults(fund, fund['style'], reset_params=False)
        fund.update({
            'status':'active',
            'age_days':0,
            'cash':capital,
            'initial_capital':capital,
            'positions':{},
            'last_exit_by_symbol':{},
            'last_sell_by_symbol':{},
            'history':[],
            'trade_count':0,
            'realized_pnl':0.0,
            'total_costs':0.0,
            'admission_first_seen_date':start_date.isoformat(),
            'backfill_source':'current_standing_strategy_definition',
            'backfill_source_run_at':data.get('run_at'),
        })
        out.append(fund)
    return out

def load_issue_context() -> dict:
    try:
        data=read_json('/tmp/next_trade_issue_context_latest.json')
    except Exception:
        return {'by_symbol': {}, 'summary': {}, 'by_action': {}}
    return data if isinstance(data, dict) else {'by_symbol': {}, 'summary': {}, 'by_action': {}}



def adaptive_regime_profile(style: str, issue: dict | None, factor: dict | None, market_context: dict | None, r5: float, r20: float, vol_ratio: float) -> dict:
    if style != 'regime_adaptive':
        return {'enabled': False, 'mode': style, 'score_adjustment': 0.0, 'notes': [], 'target_pct_adjustment': 0.0, 'entry_mode': 'style_default'}
    notes=[]
    risk=num((market_context or {}).get('risk_on_score'))
    volatility=num((market_context or {}).get('volatility_score'))
    breadth=num((market_context or {}).get('market_breadth_pct'))
    issue_action=(issue or {}).get('action')
    factor_tags=set((factor or {}).get('tags') or [])
    defensive_points=0
    aggressive_points=0
    if risk is not None and risk <= 38:
        defensive_points += 2; notes.append('risk_off_shift')
    if volatility is not None and volatility >= 60:
        defensive_points += 1; notes.append('volatility_shift')
    if breadth is not None and breadth <= 40:
        defensive_points += 1; notes.append('weak_breadth_shift')
    if issue_action == 'block_or_avoid':
        defensive_points += 3; notes.append('issue_block_shift')
    elif issue_action in ('caution_only','watch_or_validation_priority'):
        defensive_points += 1; notes.append('issue_caution_shift')
    if {'value_trap_risk','high_debt','negative_roe','negative_margin'} & factor_tags:
        defensive_points += 1; notes.append('fundamental_risk_shift')
    if risk is not None and risk >= 60:
        aggressive_points += 1; notes.append('risk_on_shift')
    if breadth is not None and breadth >= 55:
        aggressive_points += 1; notes.append('breadth_support_shift')
    if vol_ratio >= 1.8 and r5 > 3:
        aggressive_points += 2; notes.append('volume_momentum_shift')
    if r20 > 6:
        aggressive_points += 1; notes.append('trend_support_shift')
    if defensive_points >= 3:
        return {'enabled': True, 'mode': 'financial_safety', 'score_adjustment': -4.0, 'notes': notes, 'target_pct_adjustment': -2.5, 'entry_mode': 'pullback_only'}
    if defensive_points >= 2:
        return {'enabled': True, 'mode': 'quality', 'score_adjustment': -1.5, 'notes': notes, 'target_pct_adjustment': -1.0, 'entry_mode': 'quality_bias'}
    if aggressive_points >= 3:
        return {'enabled': True, 'mode': 'volume_surge', 'score_adjustment': 1.5, 'notes': notes, 'target_pct_adjustment': 2.0, 'entry_mode': 'aggressive_runner_allowed'}
    return {'enabled': True, 'mode': 'balanced', 'score_adjustment': 0.0, 'notes': notes or ['neutral_regime_balance'], 'target_pct_adjustment': 0.0, 'entry_mode': 'balanced'}

def issue_context_for_symbol(symbol: str, issue_context: dict) -> dict:
    row=(issue_context.get('by_symbol') or {}).get(str(symbol).upper()) or {}
    if not isinstance(row, dict):
        return {}
    adj=max(-8.0, min(3.0, float(row.get('context_score_adjustment') or 0)))
    action=row.get('action') or 'neutral_context'
    evidence=row.get('top_evidence') or []
    labels=[str(x.get('label') or x.get('theme_hint') or x.get('source') or '') for x in evidence[:3] if isinstance(x, dict)]
    return {
        'action': action,
        'context_score_adjustment': adj,
        'evidence_count': row.get('evidence_count'),
        'top_labels': labels,
        'reasons': (row.get('reasons') or [])[:4],
        'source_run_at': issue_context.get('run_at'),
        'authority': issue_context.get('authority'),
    }


def issue_strategy_role(style: str, base_role: str, issue: dict) -> str:
    action=issue.get('action')
    labels=' '.join(issue.get('top_labels') or [])
    if action == 'block_or_avoid':
        return 'issue_risk_avoidance'
    if action == 'next_batch_priority':
        if style in ('breakout','volume_surge') or any(k in labels for k in ('강세','모멘텀','AI','반도체','로보')):
            return 'issue_momentum_breakout'
        if style == 'mean_reversion':
            return 'issue_confirmed_reversion'
        return 'issue_confirmed_context'
    if action == 'watch_or_validation_priority':
        return 'issue_watch_validation'
    return base_role


def valid_ohlcv_bar(bar) -> bool:
    if not isinstance(bar, dict):
        return False
    try:
        open_px=float(bar.get('open') or 0)
        high=float(bar.get('high') or 0)
        low=float(bar.get('low') or 0)
        close=float(bar.get('close') or 0)
        volume=float(bar.get('volume') or 0)
    except Exception:
        return False
    return open_px > 0 and high > 0 and low > 0 and close > 0 and volume > 0 and high >= low


def load_prices(conn, symbols, start_date):
    ph=','.join('?' for _ in symbols)
    rows=conn.execute(f"SELECT symbol,date,open,high,low,close,volume FROM price_bars WHERE timeframe='1d' AND symbol IN ({ph}) AND date>=? ORDER BY date,symbol", [*symbols,start_date]).fetchall()
    by_date={}; by_symbol={s:[] for s in symbols}; skipped_invalid=0; prev_close_by_symbol={}
    for r in rows:
        d=dict(r)
        d['open']=float(d.get('open') or 0)
        d['close']=float(d.get('close') or 0); d['high']=float(d.get('high') or 0); d['low']=float(d.get('low') or 0); d['volume']=float(d.get('volume') or 0)
        if not valid_ohlcv_bar(d):
            skipped_invalid+=1
            continue
        d['prev_close']=prev_close_by_symbol.get(d['symbol'])
        prev_close_by_symbol[d['symbol']]=d['close']
        by_date.setdefault(d['date'],{})[d['symbol']]=d; by_symbol.setdefault(d['symbol'],[]).append(d)
    by_date['_invalid_ohlcv_skipped_count']=skipped_invalid
    return by_date,by_symbol

def market_of_symbol(sym):
    sym=str(sym or '')
    return 'KR' if sym.endswith(('.KS','.KQ')) else 'US'

def asset_type_of_symbol(sym):
    sym=str(sym or '')
    etfs={'SPY','QQQ','DIA','IWM','XLK','XLY','XLV','XBI','SMH','SOXX','KRE','XLE','XLF','XLU','TLT','HYG','LQD','EEM','EFA'}
    if sym.startswith('^'): return 'index'
    if sym in etfs or sym.endswith('11'): return 'etf_index'
    return 'stock'

def normalize_signals(signals):
    # Keep the full common universe, but compare raw scores only within similar
    # market/asset buckets so KR stocks, US stocks, ETFs and indices do not
    # compete on incompatible raw volatility/volume scales.
    buckets={}
    for sym,sig in signals.items():
        buckets.setdefault((market_of_symbol(sym), asset_type_of_symbol(sym)), []).append(sig)
    normalized={}
    for bucket,items in buckets.items():
        items=sorted(items,key=lambda x:x.get('score',0),reverse=True)
        n=len(items)
        for rank,sig in enumerate(items):
            pct=1.0 if n==1 else 1.0 - rank/(n-1)
            raw=float(sig.get('score') or 0)
            # percentile is primary; raw score is a small tie/quality adjustment.
            norm=45 + pct*35 + max(-5,min(5,(raw-60)*0.15))
            ns=dict(sig)
            ns['raw_score']=round(raw,2)
            ns['score']=round(norm,2)
            ns['score_normalization']={'bucket':f'{bucket[0]}:{bucket[1]}','rank':rank+1,'bucket_size':n,'percentile':round(pct,4)}
            normalized[ns['symbol']]=ns
    return normalized

def logic_family_for_pool_logic(logic: str) -> str:
    lower = str(logic or '').lower()
    if 'issue' in lower or 'event' in lower or 'theme' in lower:
        return 'event_issue'
    if 'defensive' in lower or 'lowvol' in lower or 'low_vol' in lower or 'dividend' in lower:
        return 'defensive'
    if 'value' in lower or 'valuation' in lower or 'garp' in lower:
        return 'value'
    if 'quality' in lower or 'roe' in lower or 'profit' in lower:
        return 'quality'
    if 'volume' in lower or 'supply_close' in lower:
        return 'volume_surge'
    if 'breakout' in lower:
        return 'breakout'
    if 'volatility' in lower or 'squeeze' in lower:
        return 'volatility'
    if 'momentum' in lower or 'relative_strength' in lower or 'rs_' in lower:
        return 'momentum'
    if 'trend' in lower or 'ma_' in lower:
        return 'trend'
    if 'range' in lower or 'rsi' in lower or 'reversion' in lower or 'pullback' in lower:
        return 'mean_reversion'
    return 'general'


def style_pool_families(style: str) -> set[str]:
    return {
        'trend': {'trend', 'momentum'},
        'breakout': {'breakout', 'volume_surge', 'momentum'},
        'balanced': {'trend', 'mean_reversion', 'quality', 'value'},
        'defensive': {'defensive', 'quality'},
        'mean_reversion': {'mean_reversion', 'value'},
        'volume_surge': {'volume_surge', 'momentum', 'breakout'},
        'value': {'value', 'quality', 'mean_reversion'},
        'quality': {'quality', 'trend', 'momentum'},
        'garp': {'quality', 'value', 'momentum'},
        'dividend': {'defensive', 'value', 'quality'},
        'financial_safety': {'defensive', 'quality', 'value'},
        'regime_adaptive': {'volume_surge', 'breakout', 'momentum', 'quality', 'defensive', 'value'},
    }.get(str(style or ''), {'general'})


def load_fund_eligible_strategy_pool():
    data = read_json('/tmp/fund_eligible_strategy_pool_latest.json')
    if not isinstance(data, dict) or data.get('_read_error'):
        return {'enabled': False, 'by_style': {}, 'by_family': {}, 'summary': {}}
    by_family = {}
    rows = []
    for key in ('fund_eligible_active_strategies', 'candidate_strategies'):
        for row in data.get(key) or []:
            if not isinstance(row, dict):
                continue
            row = dict(row)
            row['_source_lane'] = key.replace('_strategies', '')
            rows.append(row)
    for row in rows:
        fam = row.get('family') or logic_family_for_pool_logic(row.get('logic'))
        by_family.setdefault(fam, []).append(row)
    return {'enabled': True, 'by_style': data.get('by_style') or {}, 'by_family': by_family, 'summary': data.get('summary') or {}, 'burst': data.get('strategy_expansion_burst') or {}}


def logic_supported_by_market(logic: str, market: str = 'KR') -> bool:
    lower = str(logic or '').lower()
    market = str(market or 'KR').upper()
    if market == 'KR' and lower.startswith('us_'):
        return False
    return True


def strategy_pool_rows_for_style(style: str, pool: dict | None, market: str = 'KR') -> list[dict]:
    if not pool or not pool.get('enabled'):
        return []
    direct = list((pool.get('by_style') or {}).get(style) or [])
    families = style_pool_families(style)
    fallback = []
    for fam in families:
        fallback.extend((pool.get('by_family') or {}).get(fam) or [])
    seen = set()
    out = []
    for row in direct + sorted(fallback, key=lambda r: (float(r.get('fund_eligible_score') or 0), int(float(r.get('samples') or 0))), reverse=True):
        logic = row.get('logic')
        if not logic or logic in seen or not logic_supported_by_market(logic, market) or not strategy_pool_logic_allowed_for_style(style, logic):
            continue
        seen.add(logic)
        out.append(row)
        if len(out) >= 8:
            break
    return out


def strategy_pool_logic_allowed_for_style(style: str, logic: str) -> bool:
    lower = str(logic or "").lower()
    if style == "volume_surge":
        return (
            "volume" in lower
            or "supply_close" in lower
            or "surge" in lower
        ) and not any(k in lower for k in ("quality", "value", "defensive", "pullback", "relative_strength", "stable_relative"))
    return True


def strategy_pool_adjustment(style: str, r5: float, r20: float, r60: float, vol_ratio: float, close: float, ma20: float, ma60: float, high20: float, low20: float, pool_rows: list[dict]) -> tuple[float, str | None, list[str]]:
    best = (0.0, None, [])
    for row in pool_rows:
        logic = str(row.get('logic') or '')
        lower = logic.lower()
        lane = row.get('fund_eligible_lane') or row.get('_source_lane') or ''
        lane_mult = 1.0 if lane == 'fund_eligible_active' else 0.55
        adj = 0.0
        tags = []
        if 'volume' in lower or 'supply_close' in lower:
            adj += max(0.0, min(4.0, (vol_ratio - 1.15) * 3.0)) + max(0.0, min(2.0, r5 * 0.18))
            tags.append('strategy_pool_volume')
        if 'momentum' in lower or 'relative_strength' in lower or 'rs_' in lower:
            adj += (2.2 if r20 > 6 and close > ma20 else 0.0) + max(0.0, min(2.0, r60 * 0.06))
            tags.append('strategy_pool_momentum')
        if 'breakout' in lower:
            adj += (3.0 if close >= high20 * 0.99 else 0.0) + max(0.0, min(2.0, (vol_ratio - 1.2) * 2.0))
            tags.append('strategy_pool_breakout')
        if 'quality' in lower or 'roe' in lower or 'profit' in lower:
            adj += (1.8 if ma20 > ma60 else 0.0) + max(0.0, min(1.5, r20 * 0.08))
            tags.append('strategy_pool_quality')
        if 'value' in lower or 'valuation' in lower:
            adj += (1.6 if close > ma60 and r5 < 7 else 0.0) + (1.0 if r20 > -4 else 0.0)
            tags.append('strategy_pool_value')
        if 'defensive' in lower or 'lowvol' in lower or 'dividend' in lower:
            adj += (2.0 if abs(r5) <= 5 and close > low20 * 1.03 else 0.0) + (1.0 if ma20 > ma60 else 0.0)
            tags.append('strategy_pool_defensive')
        if 'volatility' in lower or 'squeeze' in lower:
            range_pos = (close - low20) / max(0.01, high20 - low20)
            adj += (2.4 if vol_ratio > 1.25 and range_pos > 0.62 else 0.0)
            tags.append('strategy_pool_volatility')
        if 'range' in lower or 'reversion' in lower or 'pullback' in lower:
            adj += (2.0 if r5 < 0 and close > ma60 else 0.0) + (1.2 if close < ma20 * 0.98 else 0.0)
            tags.append('strategy_pool_reversion')
        adj = min(6.0, adj * lane_mult)
        if adj > best[0]:
            best = (round(adj, 2), logic, tags[:3])
    return best


def strategy_roles_for_style(style: str) -> list[str]:
    book = {
        "trend": ["trend_following", "pullback_in_uptrend", "winner_pyramiding"],
        "breakout": ["range_breakout", "volume_breakout", "momentum_continuation"],
        "balanced": ["trend_following", "mean_reversion", "defensive_hold"],
        "defensive": ["defensive_trend", "low_volatility_guard", "cash_preservation"],
        "mean_reversion": ["pullback_reversion", "oversold_recovery", "range_reversion"],
        "volume_surge": ["volume_breakout", "supply_close_strength", "momentum_continuation"],
        "value": ["low_valuation_accumulation", "value_quality_recovery", "margin_of_safety"],
        "quality": ["high_roe_compounder", "quality_pullback_uptrend", "profitability_momentum"],
        "garp": ["growth_at_reasonable_price", "quality_growth_breakout", "valuation_supported_momentum"],
        "dividend": ["shareholder_yield_stability", "income_defensive_hold", "dividend_quality"],
        "financial_safety": ["low_leverage_quality", "balance_sheet_defense", "cash_preservation_quality"],
        "regime_adaptive": ["adaptive_volume_breakout", "adaptive_quality_defense", "adaptive_balanced_rotation"],
        "convex_momentum": ["asymmetric_runner", "convex_breakout", "winner_pyramiding"],
    }
    return book.get(style, ["generalist_rotation"])


def choose_strategy_role(style: str, r5: float, r20: float, r60: float, vol_ratio: float, close: float, ma20: float, ma60: float, high20: float, low20: float) -> str:
    if style == "trend":
        if r20 > 6 and r5 > 1:
            return "winner_pyramiding"
        if close > ma60 and r5 < 0 <= r20:
            return "pullback_in_uptrend"
        return "trend_following"
    if style == "breakout":
        if close >= high20 * 0.995 and vol_ratio >= 1.4:
            return "volume_breakout"
        if close >= high20 * 0.995:
            return "range_breakout"
        return "momentum_continuation"
    if style == "balanced":
        if r5 < -3 and close > ma60:
            return "mean_reversion"
        if ma20 > ma60:
            return "trend_following"
        return "defensive_hold"
    if style == "defensive":
        if abs(r5) <= 3 and close > low20 * 1.04:
            return "low_volatility_guard"
        if ma20 > ma60:
            return "defensive_trend"
        return "cash_preservation"
    if style == "mean_reversion":
        if r5 < -5 and close > ma60:
            return "oversold_recovery"
        if close < ma20 * 0.97:
            return "pullback_reversion"
        return "range_reversion"
    if style == "volume_surge":
        if vol_ratio >= 1.8 and close > ma20:
            return "supply_close_strength"
        if vol_ratio >= 1.3:
            return "volume_breakout"
        return "momentum_continuation"
    if style == "value":
        if r20 > 0 and close > ma20:
            return "value_quality_recovery"
        if close < ma20 * 0.98:
            return "margin_of_safety"
        return "low_valuation_accumulation"
    if style == "quality":
        if close > ma20 and r20 > 3:
            return "profitability_momentum"
        if r5 < 0 and close > ma60:
            return "quality_pullback_uptrend"
        return "high_roe_compounder"
    if style == "garp":
        if close >= high20 * 0.99 and vol_ratio >= 1.2:
            return "quality_growth_breakout"
        if r20 > 4 and close > ma60:
            return "valuation_supported_momentum"
        return "growth_at_reasonable_price"
    if style == "dividend":
        if abs(r5) <= 3 and close > low20 * 1.03:
            return "income_defensive_hold"
        return "shareholder_yield_stability"
    if style == "financial_safety":
        if ma20 > ma60:
            return "low_leverage_quality"
        if abs(r5) <= 2:
            return "balance_sheet_defense"
        return "cash_preservation_quality"
    if style == "convex_momentum":
        if close >= high20 * 0.99 and vol_ratio >= 1.5:
            return "convex_breakout"
        if r20 > 6 and r5 > 1:
            return "winner_pyramiding"
        return "asymmetric_runner"
    return "generalist_rotation"


def signal_for(symbol, idx, hist, fund, issue_context=None, factor_snapshot=None, market_context=None, strategy_pool=None):
    if idx < 60: return None
    row=hist[idx]
    if not valid_ohlcv_bar(row): return None
    close=row['close']; prev=hist[:idx+1]
    closes=[x['close'] for x in prev]; vols=[x['volume'] for x in prev]
    ma5=avg(closes[-5:]); ma20=avg(closes[-20:]); ma60=avg(closes[-60:])
    r5=pct(closes[-1],closes[-6]) if len(closes)>6 else 0; r20=pct(closes[-1],closes[-21]) if len(closes)>21 else 0; r60=pct(closes[-1],closes[-61]) if len(closes)>61 else 0
    vol20=avg(vols[-20:]) or 1; vol_ratio=vols[-1]/vol20 if vol20 else 1
    high20=max(x['high'] for x in prev[-20:]); low20=min(x['low'] for x in prev[-20:])
    style=fund['style']; score=50; reason=[]
    issue=issue_context_for_symbol(symbol, issue_context or {})
    factor=(factor_snapshot or {}).get(symbol)
    adaptive=adaptive_regime_profile(style, issue, factor, market_context, r5, r20, vol_ratio)
    signal_style=adaptive.get('mode') if adaptive.get('enabled') else style
    if adaptive.get('enabled'):
        score += float(adaptive.get('score_adjustment') or 0.0)
        reason.append('regime_adaptive:' + str(signal_style))
    strategy_role=choose_strategy_role(signal_style,r5,r20,r60,vol_ratio,close,ma20 or close,ma60 or close,high20,low20)
    pool_rows=strategy_pool_rows_for_style(signal_style, strategy_pool, market_of_symbol(symbol))
    if signal_style=='trend':
        score += (12 if ma5>ma20>ma60 else -10) + min(18,max(-10,r20))*0.8 + min(8,max(-5,r60))*0.25; reason.append('ma/trend')
    elif signal_style=='breakout':
        score += (18 if close>=high20*0.995 else -8) + min(12,vol_ratio*3) + max(0,r5)*0.8; reason.append('20d breakout/volume')
    elif signal_style=='balanced':
        score += (8 if ma20>ma60 else -4) + min(10,max(-8,r20))*0.5 + (4 if vol_ratio>0.8 else -2); reason.append('balanced trend')
    elif signal_style=='defensive':
        score += (8 if ma20>ma60 else -8) - max(0,abs(r5)-6)*1.5 + (4 if close>low20*1.04 else -4); reason.append('low volatility guard')
    elif signal_style=='mean_reversion':
        score += (14 if r5<-4 and close>ma60 else -4) + (8 if close<ma20*0.97 else 0) - max(0,-r60-10)*0.4; reason.append('pullback reversion')
    elif signal_style=='volume_surge':
        score += min(20,(vol_ratio-1)*8) + max(0,r5)*0.7 + (6 if close>ma20 else -4); reason.append('volume surge')
    elif signal_style=='value':
        score += (6 if close>ma60 else -2) + min(8,max(-8,r20))*0.25 - max(0,r5-7)*0.5; reason.append('valuation style base')
    elif signal_style=='quality':
        score += (8 if ma20>ma60 else -3) + min(10,max(-5,r20))*0.45 + (3 if vol_ratio>0.7 else -2); reason.append('quality compounder base')
    elif signal_style=='garp':
        score += (8 if close>ma60 else -4) + min(12,max(-6,r20))*0.55 + min(4,max(0,r5))*0.4; reason.append('growth at reasonable price base')
    elif signal_style=='dividend':
        score += (5 if close>low20*1.03 else -3) - max(0,abs(r5)-5)*1.1 + (3 if ma20>ma60 else -2); reason.append('yield stability base')
    elif signal_style=='financial_safety':
        score += (6 if ma20>ma60 else -5) - max(0,abs(r5)-4)*1.4 + (3 if close>low20*1.05 else -3); reason.append('balance sheet safety base')
    factor_adj,factor_tags=factor_adjustment_for_style(signal_style,factor)
    if factor_adj:
        score += factor_adj; reason.append('fundamental_factor')
    issue_adj=float(issue.get('context_score_adjustment') or 0)
    if issue:
        if issue.get('action') == 'block_or_avoid':
            score -= 18; reason.append('issue:block_or_avoid')
        elif signal_style in ('breakout','volume_surge','trend','quality','garp'):
            score += issue_adj; reason.append('issue_context')
        elif signal_style in ('balanced','mean_reversion','value','dividend','financial_safety'):
            score += min(issue_adj, 1.5); reason.append('issue_context_limited')
        elif signal_style == 'defensive' and issue.get('action') in ('next_batch_priority','watch_or_validation_priority'):
            score -= 1.0; reason.append('issue_chase_risk_defensive_penalty')
        strategy_role=issue_strategy_role(signal_style, strategy_role, issue)
    market_adj,market_notes=market_context_adjustment(signal_style, market_context)
    if market_adj:
        score += market_adj; reason.append('daily_market_context')
    pool_adj,pool_logic,pool_tags=strategy_pool_adjustment(signal_style,r5,r20,r60,vol_ratio,close,ma20 or close,ma60 or close,high20,low20,pool_rows)
    if pool_adj:
        score += pool_adj
        strategy_role = pool_logic or strategy_role
        reason.extend(pool_tags or ['strategy_pool_overlay'])
    prev_close=num(row.get('prev_close'))
    close_ret=pct(close, prev_close) if prev_close else None
    open_ret=pct(row.get('open'), prev_close) if prev_close else None
    low_ret=pct(row.get('low'), prev_close) if prev_close else None
    target_pct=max(3.0, min(14.0, float(fund['target_pct']) + float(adaptive.get('target_pct_adjustment') or 0.0)))
    return {'symbol':symbol,'date':row['date'],'close':close,'score':round(score,2),'reason':reason,'strategy_role':strategy_role,'adaptive_regime_profile':adaptive if adaptive.get('enabled') else None,'allowed_strategy_roles':(fund.get('allowed_strategy_roles') or strategy_roles_for_style(style)) + [r.get('logic') for r in pool_rows[:5] if r.get('logic')],'target':round(close*(1+target_pct/100),2),'stop':round(close*(1+fund['stop_pct']/100),2),'issue_context':issue,'issue_context_parameter':{'enabled':bool(issue),'style_adjustment_applied':round(issue_adj,2),'role_after_issue':strategy_role},'daily_market_context_parameter':{'enabled':bool(market_context),'trade_date':(market_context or {}).get('trade_date'),'coverage_level':(market_context or {}).get('coverage_level'),'context_complete':bool((market_context or {}).get('context_complete')),'style_adjustment_applied':market_adj,'notes':market_notes,'issue_keywords':((market_context or {}).get('issue_keywords') or [])[:6]},'fundamental_factor':{'enabled':bool(factor and factor.get('available')),'style_adjustment_applied':factor_adj,'tags':factor_tags,'scores':(factor or {}).get('scores'),'metrics':(factor or {}).get('metrics'),'policy':(factor or {}).get('policy')},'metrics':{'r5':round(r5,2),'r20':round(r20,2),'r60':round(r60,2),'vol_ratio':round(vol_ratio,2),'prev_close':round(prev_close,2) if prev_close else None,'close_ret_pct':round(close_ret,2) if close_ret is not None else None,'open_ret_pct':round(open_ret,2) if open_ret is not None else None,'low_ret_pct':round(low_ret,2) if low_ret is not None else None}}

def advance_signal_clock(clock, current_signal_cache):
    """Return only previously completed-bar signals, then queue current signals."""
    execution_cache=clock.get('pending') or {}
    clock['pending']=current_signal_cache
    return execution_cache

def value(fund, prices):
    pv=0.0
    fx=prices.get('_fx') or {}
    for sym,pos in fund['positions'].items():
        bar=prices.get(sym); px=(bar.get('close') if isinstance(bar,dict) else bar) if bar is not None else pos['entry_price']; px=normalize_trade_price(sym, float(px)); pv += pos['qty']*price_to_krw(sym, px, fx)
    return money_floor(fund['cash']+pv),money_floor(pv)

def is_event_momentum_position(pos) -> bool:
    role=str(pos.get('strategy_role') or '')
    reasons={str(x) for x in (pos.get('reason') or [])}
    issue=pos.get('issue_context') or {}
    labels=' '.join(str(x) for x in (issue.get('top_labels') or []))
    issue_action=str(issue.get('action') or '')
    return (
        role in {'issue_momentum_breakout', 'issue_watch_validation'}
        or 'volume surge' in reasons
        or '20d breakout/volume' in reasons
        or issue_action in {'next_batch_priority', 'watch_or_validation_priority'}
        or any(k in labels for k in ('강세','상한가','급등','모멘텀'))
    )


def event_momentum_both_touched_decision(pos, bar, args):
    close=float(bar.get('close') or pos['entry_price'])
    high=float(bar.get('high') or close)
    low=float(bar.get('low') or close)
    entry=float(pos.get('entry_price') or close)
    target=float(pos.get('target') or close)
    stop=float(pos.get('stop') or close)
    if high <= low:
        return stop, 'stop_hit_intraday_both_touched_conservative'
    close_top_pct=(high-close)/(high-low)*100.0
    top_threshold=float(getattr(args, 'event_momentum_both_touched_close_top_pct', DEFAULT_EVENT_MOMENTUM_BOTH_TOUCHED_CLOSE_TOP_PCT) or DEFAULT_EVENT_MOMENTUM_BOTH_TOUCHED_CLOSE_TOP_PCT)
    if close >= target:
        return target, 'event_momentum_both_touched_target_close_confirmed'
    if close >= entry and close_top_pct <= top_threshold:
        return None, 'event_momentum_both_touched_hold_strong_close'
    if close < entry or close_top_pct >= 65.0:
        return stop, 'event_momentum_both_touched_stop_weak_close'
    return None, 'event_momentum_both_touched_hold_tight_trailing'


def choose_exit_price(pos, bar, args=None):
    close=float(bar.get('close') or pos['entry_price'])
    high=float(bar.get('high') or close)
    low=float(bar.get('low') or close)
    # With daily bars we do not know intraday order if both target and stop were
    # touched. Official replay is strict: no strategy-specific optimistic override.
    if low <= pos['stop'] and high >= pos['target']:
        return float(pos['stop']), 'stop_hit_intraday_both_touched_conservative'
    if low <= pos['stop']:
        return float(pos['stop']), 'stop_hit_intraday'
    if high >= pos['target']:
        return float(pos['target']), 'target_hit_intraday'
    return close, None


def build_fund_entry_plan(fund, sig, bar):
    signal_close=float(sig.get('close') or 0)
    execution_open=float((bar or {}).get('open') or signal_close)
    execution_close=float((bar or {}).get('close') or execution_open)
    high=float((bar or {}).get('high') or execution_open)
    low=float((bar or {}).get('low') or execution_open)
    style=fund.get('style') or ''
    metrics=sig.get('metrics') or {}
    vol_ratio=float(metrics.get('vol_ratio') or 1.0)
    r5=float(metrics.get('r5') or 0.0)
    adaptive=sig.get('adaptive_regime_profile') or {}
    if adaptive.get('entry_mode') == 'pullback_only':
        pullback_pct=1.2
        mode='adaptive_pullback_only'
    elif style in ('defensive','dividend','financial_safety'):
        pullback_pct=1.4
        if r5 > 5:
            pullback_pct += 0.8
        if vol_ratio > 1.5:
            pullback_pct += 0.4
        mode='wait_for_target_buy_touch'
    elif style in ('balanced','mean_reversion','value'):
        pullback_pct=0.8
        mode='prefer_entry_zone'
    else:
        pullback_pct=0.35
        mode='close_or_shallow_pullback'
    target_buy=round(signal_close*(1-pullback_pct/100),2)
    acceptable_upper=round(signal_close*(1-max(0.2,pullback_pct*0.45)/100),2)
    touched=low <= target_buy
    return {
        'policy':'paper_fund_entry_plan_next_session_only_no_orders',
        'mode':mode,
        'signal_date':sig.get('date'),
        'execution_date':(bar or {}).get('date'),
        'execution_lag_sessions':1,
        'basis_close':round(signal_close,2),
        'execution_open':round(execution_open,2),
        'execution_close':round(execution_close,2),
        'execution_day_high':round(high,2),
        'execution_day_low':round(low,2),
        'target_buy_price':target_buy,
        'acceptable_entry_upper':acceptable_upper,
        'required_touch':'low<=target_buy_price' if style == 'defensive' else 'close_or_low_within_entry_zone',
        'touched':bool(touched),
    }


def entry_feasibility_block_reason(fund, sig, bar, px, entry_reason, args):
    if not valid_ohlcv_bar(bar) or px <= 0:
        return 'invalid_ohlcv_for_entry'
    prev=float((bar or {}).get('prev_close') or 0)
    if prev <= 0:
        return None
    open_px=float(bar.get('open') or 0); high=float(bar.get('high') or 0); low=float(bar.get('low') or 0); close=float(bar.get('close') or 0)
    open_ret=(open_px/prev-1)*100; low_ret=(low/prev-1)*100; close_ret=(close/prev-1)*100; px_ret=(px/prev-1)*100
    style=fund.get('style') or ''
    effective_style=(sig.get('adaptive_regime_profile') or {}).get('mode') or style
    momentum_style=style in ('trend','breakout','volume_surge','quality','garp','regime_adaptive') or effective_style in ('trend','breakout','volume_surge','quality','garp')
    block_limit=bool(getattr(args, 'block_upper_limit_entry', DEFAULT_BLOCK_UPPER_LIMIT_ENTRY))
    if block_limit and close_ret >= 29.0 and open_px == high == low == close:
        return 'upper_limit_locked_no_intraday_liquidity'
    if block_limit and close_ret >= 29.0 and px_ret >= 24.0:
        return 'near_upper_limit_entry_not_proven'
    max_close=float(getattr(args, 'momentum_chase_max_close_ret_pct', DEFAULT_MOMENTUM_CHASE_MAX_CLOSE_RET_PCT) or 0)
    if momentum_style and max_close > 0 and close_ret >= max_close and str(entry_reason).endswith('momentum_open'):
        return 'momentum_open_chase_after_large_daily_move'
    max_open=float(getattr(args, 'gap_chase_max_open_ret_pct', DEFAULT_GAP_CHASE_MAX_OPEN_RET_PCT) or 0)
    max_low=float(getattr(args, 'gap_chase_max_low_ret_pct', DEFAULT_GAP_CHASE_MAX_LOW_RET_PCT) or 0)
    if momentum_style and max_open > 0 and max_low > 0 and open_ret >= max_open and low_ret >= max_low:
        return 'gap_up_day_no_realistic_pullback_entry'
    return None


def entry_feasible(fund, sig, bar, px, entry_reason, args) -> bool:
    reason=entry_feasibility_block_reason(fund, sig, bar, px, entry_reason, args)
    if not reason:
        return True
    fund['_entry_feasibility_skip_count']=int(fund.get('_entry_feasibility_skip_count',0) or 0)+1
    fund.setdefault('_entry_feasibility_skip_reasons', {})[reason]=fund.setdefault('_entry_feasibility_skip_reasons', {}).get(reason,0)+1
    return False


def planned_entry_price(fund, sig, bar):
    plan=build_fund_entry_plan(fund,sig,bar)
    open_px=float((bar or {}).get('open') or 0)
    low=float((bar or {}).get('low') or open_px)
    style=fund.get('style') or ''
    limit_fill=min(open_px, float(plan['target_buy_price'])) if open_px and open_px <= plan['target_buy_price'] else float(plan['target_buy_price'])
    if (sig.get('adaptive_regime_profile') or {}).get('entry_mode') == 'pullback_only':
        if low <= plan['target_buy_price']:
            return limit_fill, plan, 'entry_plan_next_session_adaptive_pullback_touch'
        return None, plan, 'entry_plan_adaptive_risk_off_wait'
    if style in ('defensive','dividend','financial_safety'):
        if low <= plan['target_buy_price']:
            return limit_fill, plan, 'entry_plan_next_session_target_touch'
        return None, plan, 'entry_plan_wait_no_touch'
    if low <= plan['target_buy_price']:
        return limit_fill, plan, 'entry_plan_next_session_target_touch'
    if open_px <= plan['acceptable_entry_upper']:
        return open_px, plan, 'entry_plan_next_session_open_inside_zone'
    if style in ('balanced','mean_reversion','value'):
        return None, plan, 'entry_plan_wait_no_touch'
    return open_px, plan, 'entry_plan_next_session_momentum_open'


def aggressive_runner_target_profile(sig, fund, fill_px):
    style=str(fund.get('style') or '')
    adaptive=sig.get('adaptive_regime_profile') or {}
    effective_style=str(adaptive.get('mode') or style)
    if style not in ('volume_surge','breakout','trend','garp','regime_adaptive','convex_momentum') and effective_style not in ('volume_surge','breakout','trend','garp','convex_momentum'):
        return None
    if style == 'regime_adaptive' and effective_style not in ('volume_surge','breakout','trend','garp'):
        return None
    metrics=sig.get('metrics') or {}
    reason=set(sig.get('reason') or [])
    try:
        vol_ratio=float(metrics.get('vol_ratio') or 0.0)
    except Exception:
        vol_ratio=0.0
    try:
        r5=float(metrics.get('r5') or 0.0)
    except Exception:
        r5=0.0
    base_target=float(fund.get('target_pct') or 0.0)
    try:
        hist=fund.get('history') or []
        fund_return=float(fund.get('return_pct') if fund.get('return_pct') is not None else ((hist[-1] or {}).get('return_pct') if hist else 0.0) or 0.0)
    except Exception:
        fund_return=0.0
    try:
        age=int(fund.get('age_days') or 0)
    except Exception:
        age=0
    confidence=0
    if style in ('volume_surge','convex_momentum') or effective_style in ('volume_surge','convex_momentum'):
        confidence += 1
    if vol_ratio >= 2.5:
        confidence += 1
    if r5 >= 8:
        confidence += 1
    if {'issue_context','daily_market_context'} & reason:
        confidence += 1
    if fund_return >= 100 and age >= 60:
        confidence += 1
    if confidence < 3:
        return None
    runner_pct=max(base_target + 3.0, min(22.0 if style == 'convex_momentum' else 18.0, base_target * (1.85 if style == 'convex_momentum' else 1.65)))
    stretch_pct=max(runner_pct + 2.0, min(29.0 if style == 'convex_momentum' else 28.0, runner_pct * (1.45 if style == 'convex_momentum' else 1.35)))
    if is_kr_symbol(sig.get('symbol')):
        stretch_pct=min(stretch_pct, 29.0)
    return {
        'policy':'aggressive_fund_history_based_runner_target_not_entry_authority',
        'style':style,
        'effective_style':effective_style,
        'confidence_points':confidence,
        'normal_target_pct':round(base_target,2),
        'runner_target_pct':round(runner_pct,2),
        'stretch_target_pct':round(stretch_pct,2),
        'runner_target':round(float(fill_px)*(1+runner_pct/100),2),
        'stretch_target':round(float(fill_px)*(1+stretch_pct/100),2),
        'allowed_action':'hold_runner_or_trim_after_entry_no_upper_limit_chase',
        'risk_note':'stretch target is a holding/trim scenario; it does not permit new near-limit chasing',
    }


def signal_for_entry(sig, fund, fill_px, entry_plan):
    adjusted=dict(sig)
    adjusted['entry_plan']=entry_plan
    adjusted['entry_price']=round(float(fill_px),2)
    adjusted['target']=round(float(fill_px)*(1+float(fund['target_pct'])/100),2)
    adjusted['stop']=round(float(fill_px)*(1+float(fund['stop_pct'])/100),2)
    runner=aggressive_runner_target_profile(sig, fund, fill_px)
    if runner:
        adjusted['aggressive_target_profile']=runner
        adjusted['runner_target']=runner.get('runner_target')
        adjusted['stretch_target']=runner.get('stretch_target')
    return adjusted

def _new_attrib_bucket():
    return {'sell_count':0,'win_count':0,'loss_count':0,'pnl_sum':0.0,'gross_pnl_sum':0.0,'notional_sum':0.0,'entry_notional_sum':0.0,'hold_days_sum':0,'stress_pnl':{str(b):0.0 for b in ATTRIBUTION_STRESS_BPS}}


def _attrib_bucket(store, key):
    key=str(key or 'unknown')
    bucket=store.get(key)
    if not isinstance(bucket, dict) or 'sell_count' not in bucket:
        bucket=_new_attrib_bucket()
        store[key]=bucket
    return bucket


def _update_attrib_bucket(bucket, pnl, gross_pnl, notional, entry_notional, hold_days, stress_pnl):
    bucket['sell_count']+=1
    bucket['win_count']+=1 if pnl > 0 else 0
    bucket['loss_count']+=1 if pnl <= 0 else 0
    bucket['pnl_sum']+=float(pnl or 0)
    bucket['gross_pnl_sum']+=float(gross_pnl or 0)
    bucket['notional_sum']+=float(notional or 0)
    bucket['entry_notional_sum']+=float(entry_notional or 0)
    bucket['hold_days_sum']+=int(hold_days or 0)
    for b,v in stress_pnl.items():
        bucket['stress_pnl'][str(b)]=bucket['stress_pnl'].get(str(b),0.0)+float(v or 0)


def record_trade_attribution(fund, date, sym, pos, qty, gross_pnl, net_pnl, notional, entry_notional, reason):
    hold=held_days(pos, date)
    role=pos.get('strategy_role') or 'unknown'
    month=str(date)[:7]
    stress={}
    round_trip_notional=float(notional or 0)+float(entry_notional or 0)
    for b in ATTRIBUTION_STRESS_BPS:
        stress[str(b)]=signed_money_floor(float(net_pnl or 0) - round_trip_notional*float(b)/10000.0)
    root=fund.get('trade_attribution')
    if not isinstance(root,dict) or any(k not in root for k in ('total','by_symbol','by_month','by_role')):
        root={'total':{},'by_symbol':{},'by_month':{},'by_role':{},'stress_bps':list(ATTRIBUTION_STRESS_BPS)}
        fund['trade_attribution']=root
    for store,key in ((root['by_symbol'],sym),(root['by_month'],month),(root['by_role'],role)):
        _update_attrib_bucket(_attrib_bucket(store,key), net_pnl, gross_pnl, notional, entry_notional, hold, stress)
    total=_attrib_bucket(root, 'total')
    _update_attrib_bucket(total, net_pnl, gross_pnl, notional, entry_notional, hold, stress)


def compact_attrib_bucket(bucket):
    sells=int(bucket.get('sell_count') or 0)
    wins=int(bucket.get('win_count') or 0)
    pnl=float(bucket.get('pnl_sum') or 0.0)
    gross=float(bucket.get('gross_pnl_sum') or 0.0)
    notional=float(bucket.get('notional_sum') or 0.0)
    entry_notional=float(bucket.get('entry_notional_sum') or 0.0)
    hold_sum=int(bucket.get('hold_days_sum') or 0)
    stress={str(k):round(float(v or 0),2) for k,v in (bucket.get('stress_pnl') or {}).items()}
    return {'sell_count':sells,'win_rate_pct':round(wins/sells*100,2) if sells else None,'pnl_sum':round(pnl,2),'gross_pnl_sum':round(gross,2),'avg_pnl':round(pnl/sells,2) if sells else None,'notional_sum':round(notional,2),'entry_notional_sum':round(entry_notional,2),'avg_hold_days':round(hold_sum/sells,2) if sells else None,'stress_pnl':stress}


def top_attrib_rows(rows, limit=12):
    out=[]
    for key,bucket in (rows or {}).items():
        if key in ('total','stress_bps'):
            continue
        item={'key':key, **compact_attrib_bucket(bucket)}
        out.append(item)
    return sorted(out, key=lambda x: x.get('pnl_sum') or 0, reverse=True)[:limit]


def compact_fund_attribution(fund, limit=12):
    attr=fund.get('trade_attribution') or {}
    return {'fund_id':fund.get('id'),'style':fund.get('style'),'stress_bps':attr.get('stress_bps') or list(ATTRIBUTION_STRESS_BPS),'total':compact_attrib_bucket(attr.get('total') or {}),'top_symbols':top_attrib_rows(attr.get('by_symbol'), limit),'top_months':top_attrib_rows(attr.get('by_month'), limit),'top_roles':top_attrib_rows(attr.get('by_role'), limit)}


def sell_qty(fund, date, sym, pos, qty, px, reason, args):
    qty=int(qty)
    if qty<=0: return None
    px=normalize_trade_price(sym, px)
    fx=args._fx if hasattr(args, '_fx') else {}
    exit_krw=price_to_krw(sym, px, fx)
    entry_krw=float(pos.get('entry_price') or px)*float(pos.get('entry_fx') or fx_rate_for_symbol(sym, fx))
    gross_pnl=signed_money_floor((exit_krw-entry_krw)*qty); notional=money_floor(exit_krw*qty); entry_notional=money_floor(entry_krw*qty); costs=sell_costs(sym,notional,gross_pnl,args); costs={k:money_floor(v) for k,v in costs.items()}; net_pnl=signed_money_floor(gross_pnl-costs['total'])
    fund['cash']=money_floor(fund['cash'] + notional-costs['total']); fund['realized_pnl'] += net_pnl; fund['trade_count']+=1; fund['total_costs']=fund.get('total_costs',0.0)+costs['total']
    update_convex_sizing_state(fund, pos.get('strategy_role'), net_pnl, args)
    record_trade_attribution(fund,date,sym,pos,qty,gross_pnl,net_pnl,notional,entry_notional,reason)
    pos['qty']=int(pos.get('qty',0))-qty
    tr={'fund_id':fund['id'],'date':date,'symbol':sym,'side':'sell','price':round(px,2),'price_krw':round(exit_krw,2),'fx_rate':round(fx_rate_for_symbol(sym, fx),4),'qty':qty,'gross_pnl':round(gross_pnl,2),'pnl':round(net_pnl,2),'costs':{k:round(v,2) for k,v in costs.items()},'reason':reason,'strategy_role':pos.get('strategy_role'),'fund_style':fund.get('style'),'fundamental_factor':pos.get('fundamental_factor'),'issue_context':pos.get('issue_context'),'issue_context_parameter':pos.get('issue_context_parameter'),'daily_market_context_parameter':pos.get('daily_market_context_parameter'),'intraday_exit':'intraday' in reason}
    fund.setdefault('last_sell_by_symbol', {})[sym]=date
    if pos['qty']<=0 and sym in fund['positions']:
        fund.setdefault('last_exit_by_symbol', {})[sym]=date
        del fund['positions'][sym]
    return tr


def can_exit_position(pos, date):
    # Entry plans can fill on an intraday low touch. With daily bars, same-day
    # target/stop ordering is unknowable, so enforce at least one overnight hold.
    entry_date=str(pos.get("entry_date") or "")
    return bool(entry_date and str(date) > entry_date)

def execution_capacity_budget(fund, sym, px, bar, args, prices=None) -> float:
    if px <= 0:
        return 0.0
    fx=args._fx if hasattr(args, '_fx') else {}
    px_krw=price_to_krw(sym, px, fx)
    volume=max(0.0, float((bar or {}).get('volume') or 0.0))
    participation_notional=0.0
    if volume > 0:
        participation=max(0.0, float(getattr(args, 'max_daily_participation_pct', DEFAULT_MAX_DAILY_PARTICIPATION_PCT) or 0.0)) / 100.0
        participation_notional=volume * px_krw * participation
    absolute_cap=max(0.0, float(getattr(args, 'max_trade_notional_krw', DEFAULT_MAX_TRADE_NOTIONAL_KRW) or 0.0))
    market_cap_notional=0.0
    market_cap_pct=max(0.0, float(getattr(args, 'max_market_cap_participation_pct', DEFAULT_MAX_MARKET_CAP_PARTICIPATION_PCT) or 0.0)) / 100.0
    if market_cap_pct > 0:
        market_cap=num((((getattr(args, '_factor_snapshot', {}) or {}).get(sym) or {}).get('metrics') or {}).get('market_cap'))
        if market_cap and market_cap > 0:
            market_cap_notional=market_cap * market_cap_pct
    equity_sizing_cap=equity_capital_for_sizing(fund, prices, args) if prices is not None else 0.0
    equity_multiple=max(0.0, float(getattr(args, 'max_fund_equity_multiple_for_sizing', DEFAULT_MAX_FUND_EQUITY_MULTIPLE_FOR_SIZING) or 0.0))
    legacy_initial_cap=initial_capital_for_sizing(fund,args) * equity_multiple if equity_multiple > 0 else 0.0
    sizing_cap=max(equity_sizing_cap, legacy_initial_cap) if legacy_initial_cap > 0 else equity_sizing_cap
    caps=[x for x in (participation_notional, market_cap_notional, absolute_cap, sizing_cap) if x > 0]
    return money_floor(min(caps)) if caps else None

def cap_order_budget(fund, sym, px, bar, requested_budget, args, prices=None) -> float:
    capacity=execution_capacity_budget(fund, sym, px, bar, args, prices)
    requested=money_floor(requested_budget)
    if capacity is None:
        return requested
    if capacity <= 0:
        return 0.0
    return min(requested, capacity)

def days_since(date, prev_date) -> int | None:
    if not prev_date:
        return None
    try:
        return (date_cls.fromisoformat(str(date)[:10]) - date_cls.fromisoformat(str(prev_date)[:10])).days
    except Exception:
        return None

def add_allowed(pos, date, direction, args) -> bool:
    cooldown=int(getattr(args, 'min_add_cooldown_days', DEFAULT_MIN_ADD_COOLDOWN_DAYS) or 0)
    elapsed=days_since(date, pos.get('last_add_date'))
    if cooldown > 0 and elapsed is not None and elapsed < cooldown:
        return False
    if direction == 'pyramid_winner':
        limit=int(getattr(args, 'max_pyramid_adds_per_position', DEFAULT_MAX_PYRAMID_ADDS_PER_POSITION) or 0)
        return True if limit <= 0 else int(pos.get('pyramid_count', 0) or 0) < limit
    if direction == 'average_down':
        limit=int(getattr(args, 'max_average_down_adds_per_position', DEFAULT_MAX_AVERAGE_DOWN_ADDS_PER_POSITION) or 0)
        return True if limit <= 0 else int(pos.get('average_down_count', 0) or 0) < limit
    return True


def sold_symbol_today(fund, sym, date) -> bool:
    return str((fund.get('last_sell_by_symbol') or {}).get(sym) or '') == str(date)


def can_reenter_symbol(fund, sym, date, args) -> bool:
    # Daily bars cannot prove intraday order. After any same-day sell, block
    # re-entry so target/stop exits cannot be paired with optimistic low-touch buys.
    if sold_symbol_today(fund, sym, date):
        return False
    cooldown=int(getattr(args, 'rebuy_cooldown_days', DEFAULT_REBUY_COOLDOWN_DAYS) or 0)
    if cooldown <= 0:
        return True
    elapsed=days_since(date, (fund.get('last_exit_by_symbol') or {}).get(sym))
    return elapsed is None or elapsed >= cooldown

def held_days(pos, date) -> int:
    elapsed=days_since(date, pos.get('entry_date'))
    return int(elapsed or 0)

def buy_position(fund, date, sym, px, sig, budget, args, reason='buy'):
    px=normalize_trade_price(sym, px)
    sig=signal_for_entry(sig, fund, px, sig.get('entry_plan') or {}) if sig.get('entry_plan') else dict(sig)
    fx=args._fx if hasattr(args, '_fx') else {}
    px_krw=price_to_krw(sym, px, fx)
    budget=money_floor(budget)
    qty=int(budget // px_krw)
    if qty < 1: return None
    budget=money_floor(qty * px_krw); fee=money_floor(buy_fee(sym,budget,args)); total_cash=budget+fee
    while qty>0 and total_cash>fund['cash']:
        qty-=1; budget=money_floor(qty * px_krw); fee=money_floor(buy_fee(sym,budget,args)); total_cash=budget+fee
    if qty<1: return None
    fund['cash']=money_floor(fund['cash']-total_cash); fund['trade_count']+=1; fund['total_costs']=fund.get('total_costs',0.0)+fee
    if sym in fund['positions']:
        pos=fund['positions'][sym]; old_qty=int(pos.get('qty',0)); new_qty=old_qty+qty
        pos['entry_price']=normalize_trade_price(sym, ((pos['entry_price']*old_qty)+(px*qty))/new_qty); pos['entry_fx']=round(((float(pos.get('entry_fx') or fx_rate_for_symbol(sym, fx))*old_qty)+(fx_rate_for_symbol(sym, fx)*qty))/new_qty,4); pos['qty']=new_qty; pos['target']=sig['target']; pos['score']=sig['score']; pos['reason']=sig['reason']; pos['strategy_role']=sig.get('strategy_role'); pos['allowed_strategy_roles']=sig.get('allowed_strategy_roles'); pos['fundamental_factor']=sig.get('fundamental_factor'); pos['issue_context']=sig.get('issue_context'); pos['issue_context_parameter']=sig.get('issue_context_parameter'); pos['daily_market_context_parameter']=sig.get('daily_market_context_parameter'); pos['adaptive_regime_profile']=sig.get('adaptive_regime_profile'); pos['aggressive_target_profile']=sig.get('aggressive_target_profile'); pos['runner_target']=sig.get('runner_target'); pos['stretch_target']=sig.get('stretch_target'); pos['add_count']=int(pos.get('add_count',0))+1; pos['last_add_date']=date; pos['max_price']=max(float(pos.get('max_price',px)),px)
        if reason == 'average_down': pos['average_down_count']=int(pos.get('average_down_count',0))+1
        if reason == 'pyramid_winner': pos['pyramid_count']=int(pos.get('pyramid_count',0))+1
    else:
        fund['positions'][sym]={'symbol':sym,'signal_date':sig.get('date'),'entry_date':date,'entry_price':px,'entry_fx':fx_rate_for_symbol(sym, fx),'qty':qty,'target':sig['target'],'stop':sig['stop'],'score':sig['score'],'reason':sig['reason'],'strategy_role':sig.get('strategy_role'),'allowed_strategy_roles':sig.get('allowed_strategy_roles'),'fundamental_factor':sig.get('fundamental_factor'),'entry_plan':sig.get('entry_plan'),'issue_context':sig.get('issue_context'),'issue_context_parameter':sig.get('issue_context_parameter'),'daily_market_context_parameter':sig.get('daily_market_context_parameter'),'adaptive_regime_profile':sig.get('adaptive_regime_profile'),'aggressive_target_profile':sig.get('aggressive_target_profile'),'runner_target':sig.get('runner_target'),'stretch_target':sig.get('stretch_target'),'buy_fee':fee,'add_count':0,'average_down_count':0,'pyramid_count':0,'scale_out_count':0,'max_price':px}
    return {'fund_id':fund['id'],'signal_date':sig.get('date'),'date':date,'execution_lag_sessions':1,'symbol':sym,'side':'buy','price':round(px,2),'price_krw':round(px_krw,2),'fx_rate':round(fx_rate_for_symbol(sym, fx),4),'qty':qty,'budget':round(budget,2),'capacity_model':'daily_traded_value_participation_cap_with_optional_absolute_limits','costs':{'commission':round(fee,2),'total':round(fee,2)},'score':sig['score'],'reason':reason+':' + ','.join(sig['reason']),'strategy_role':sig.get('strategy_role'),'fund_style':fund.get('style'),'fundamental_factor':sig.get('fundamental_factor'),'entry_plan':sig.get('entry_plan'),'adaptive_regime_profile':sig.get('adaptive_regime_profile'),'aggressive_target_profile':sig.get('aggressive_target_profile'),'runner_target':sig.get('runner_target'),'stretch_target':sig.get('stretch_target'),'issue_context':sig.get('issue_context'),'issue_context_parameter':sig.get('issue_context_parameter'),'daily_market_context_parameter':sig.get('daily_market_context_parameter')}


def position_market_value(pos, px, fx=None):
    return money_floor(int(pos.get('qty') or 0) * price_to_krw(pos.get('symbol') or '', float(px or pos.get('entry_price') or 0), fx or {}))

def rebalance_budget(fund, sym, pos, px, prices, args, direction):
    equity,pv=value(fund,prices)
    if equity <= 0 or px <= 0:
        return 0.0
    max_exposure=equity*float(fund.get('max_symbol_exposure_pct') or 0.24)
    current_exposure=position_market_value(pos, px, prices.get('_fx') or {})
    exposure_room=max(0.0, max_exposure-current_exposure)
    if exposure_room <= 0:
        return 0.0
    # Use a smaller slice for rebalance adds than brand-new positions, but do
    # not cap by add count. Repeated adds are allowed until seed/cash/exposure
    # constraints stop them.
    risk_slice=0.55 if (direction == 'pyramid_winner' and convex_sizing_enabled(fund)) else (0.45 if direction == 'pyramid_winner' else 0.40)
    outcome_mult=convex_bet_multiplier(fund, pos.get('strategy_role'), args)
    deployable=max(0.0, equity*(1-float(fund.get('cash_buffer') or 0))-pv)
    requested=min(fund['cash'], exposure_room, equity*float(fund['risk_per_trade'])*risk_slice*outcome_mult, deployable)
    return cap_order_budget(fund, sym, px, prices.get(sym), requested, args, prices)

def step_fund(fund, date, signals, prices, args):
    if fund['status']!='active': return []
    fund['age_days']+=1; trades=[]; daily_buy_count=0
    for sym,pos in list(fund['positions'].items()):
        bar=prices.get(sym)
        if not valid_ohlcv_bar(bar): continue
        close=float(bar.get('close') or pos['entry_price']); high=float(bar.get('high') or close); low=float(bar.get('low') or close)
        pos['max_price']=max(float(pos.get('max_price',pos['entry_price'])), high)
        if not can_exit_position(pos,date):
            continue
        # trailing stop activates only after price moves at least halfway toward target.
        if fund.get('trailing_stop_enabled') and pos['max_price'] >= pos['entry_price']*(1+max(1.0,fund['target_pct']*0.5)/100):
            trail=pos['max_price']*(1-max(2.0,abs(fund['stop_pct'])*0.45)/100)
            pos['stop']=max(float(pos.get('stop',0)), money_floor(trail))
        if low <= pos['stop'] and high >= pos['target']:
            exit_px, exit_reason = choose_exit_price(pos, bar, args)
            if exit_px is None:
                if exit_reason == 'event_momentum_both_touched_hold_tight_trailing':
                    pos['stop']=max(float(pos.get('stop',0)), float(pos.get('entry_price',0)))
                pos['event_momentum_last_intraday_decision']=exit_reason
                continue
            if exit_reason and exit_reason.startswith('event_momentum_both_touched_target') and fund.get('scale_out_enabled') and int(pos.get('scale_out_count',0))<1 and int(pos.get('qty',0))>1:
                qty=max(1,int(pos['qty'])//2)
                tr=sell_qty(fund,date,sym,pos,qty,float(exit_px),'scale_out_'+exit_reason,args)
                if tr: trades.append(tr)
                if sym in fund['positions']:
                    pos=fund['positions'][sym]; pos['scale_out_count']=int(pos.get('scale_out_count',0))+1; pos['stop']=max(float(pos.get('stop',0)), float(pos.get('entry_price',0))); pos['target']=money_floor(float(pos.get('target',close))*(1+max(2.0,fund['target_pct']*0.5)/100))
            else:
                tr=sell_qty(fund,date,sym,pos,pos['qty'],float(exit_px),exit_reason or 'stop_hit_intraday_both_touched_conservative',args)
                if tr: trades.append(tr)
            continue
        if low <= pos['stop']:
            tr=sell_qty(fund,date,sym,pos,pos['qty'],float(pos['stop']),'stop_hit_intraday',args)
            if tr: trades.append(tr)
            continue
        if high >= pos['target']:
            if fund.get('scale_out_enabled') and int(pos.get('scale_out_count',0))<1 and int(pos.get('qty',0))>1:
                qty=max(1,int(pos['qty'])//2)
                tr=sell_qty(fund,date,sym,pos,qty,float(pos['target']),'scale_out_target_hit_intraday',args)
                if tr: trades.append(tr)
                if sym in fund['positions']:
                    pos=fund['positions'][sym]; pos['scale_out_count']=int(pos.get('scale_out_count',0))+1; pos['stop']=max(float(pos.get('stop',0)), float(pos.get('entry_price',0))); pos['target']=money_floor(float(pos.get('target',close))*(1+max(2.0,fund['target_pct']*0.5)/100))
            else:
                tr=sell_qty(fund,date,sym,pos,pos['qty'],float(pos['target']),'target_hit_intraday',args)
                if tr: trades.append(tr)
            continue
        if (sym not in signals or signals[sym]['score'] < fund['score_min']-10) and held_days(pos,date) >= int(getattr(args, 'min_signal_decay_hold_days', DEFAULT_MIN_SIGNAL_DECAY_HOLD_DAYS) or 0):
            tr=sell_qty(fund,date,sym,pos,pos['qty'],float(bar.get('open') or close),'signal_decay_next_session_open',args)
            if tr: trades.append(tr)
    equity,pv=value(fund,prices)
    for sym,pos in list(fund['positions'].items()):
        sig=signals.get(sym); bar=prices.get(sym); px=float((bar or {}).get('open') or 0); signal_close=float((sig or {}).get('close') or 0)
        if not sig or not px or not valid_ohlcv_bar(bar) or sold_symbol_today(fund,sym,date): continue
        if not entry_feasible(fund,sig,bar,px,'rebalance_add',args): continue
        if fund.get('average_down_enabled') and (int(getattr(args, 'max_daily_buys_per_fund', DEFAULT_MAX_DAILY_BUYS_PER_FUND) or 0) <= 0 or daily_buy_count < int(getattr(args, 'max_daily_buys_per_fund', DEFAULT_MAX_DAILY_BUYS_PER_FUND) or 0)) and add_allowed(pos,date,'average_down',args):
            trigger=float(fund.get('average_down_trigger_pct') or max(2.0,abs(fund['stop_pct'])*0.45))
            if signal_close <= pos['entry_price']*(1-trigger/100) and sig['score'] >= max(fund['score_min'], pos.get('score',0)-2):
                budget=rebalance_budget(fund,sym,pos,px,prices,args,'average_down')
                if budget>=min(equity*0.01, initial_capital_for_sizing(fund,args)*0.01):
                    tr=buy_position(fund,date,sym,px,sig,budget,args,reason='average_down')
                    if tr:
                        trades.append(tr); daily_buy_count+=1
        if fund.get('pyramid_enabled') and (int(getattr(args, 'max_daily_buys_per_fund', DEFAULT_MAX_DAILY_BUYS_PER_FUND) or 0) <= 0 or daily_buy_count < int(getattr(args, 'max_daily_buys_per_fund', DEFAULT_MAX_DAILY_BUYS_PER_FUND) or 0)) and add_allowed(pos,date,'pyramid_winner',args):
            trigger=float(fund.get('pyramid_trigger_pct') or max(1.0,fund['target_pct']*0.35))
            if signal_close >= pos['entry_price']*(1+trigger/100) and sig['score'] >= max(fund['score_min']+3, pos.get('score',0)-1):
                budget=rebalance_budget(fund,sym,pos,px,prices,args,'pyramid_winner')
                if budget>=min(equity*0.01, initial_capital_for_sizing(fund,args)*0.01):
                    tr=buy_position(fund,date,sym,px,sig,budget,args,reason='pyramid_winner')
                    if tr:
                        trades.append(tr); daily_buy_count+=1
    equity,pv=value(fund,prices); slots=max(0,int(fund['max_positions'])-len(fund['positions']))
    for sig in sorted(signals.values(), key=lambda x:x['score'], reverse=True):
        daily_buy_limit=int(getattr(args, 'max_daily_buys_per_fund', DEFAULT_MAX_DAILY_BUYS_PER_FUND) or 0)
        if slots<=0 or (daily_buy_limit > 0 and daily_buy_count >= daily_buy_limit): break
        sym=sig['symbol']; bar=prices.get(sym); close=float((bar or {}).get('close') or 0)
        if not close or not valid_ohlcv_bar(bar) or sym in fund['positions'] or sig['score']<fund['score_min'] or not can_reenter_symbol(fund,sym,date,args): continue
        px,entry_plan,entry_reason=planned_entry_price(fund,sig,bar)
        if not px or not entry_feasible(fund,sig,bar,px,entry_reason,args): continue
        equity,pv=value(fund,prices); outcome_mult=convex_bet_multiplier(fund, sig.get('strategy_role'), args); budget=min(fund['cash'], equity*fund['risk_per_trade']*outcome_mult, max(0,equity*(1-fund['cash_buffer'])-pv))
        budget=cap_order_budget(fund,sym,px,bar,budget,args,prices)
        if budget<min(equity*0.015, initial_capital_for_sizing(fund,args)*0.015): continue
        entry_sig=signal_for_entry(sig,fund,px,entry_plan)
        tr=buy_position(fund,date,sym,px,entry_sig,budget,args,reason='new_position_'+entry_reason)
        if tr:
            slots-=1; daily_buy_count+=1; trades.append(tr)
    equity,pv=value(fund,prices); peak=max([h.get('equity',fund['initial_capital']) for h in fund['history']]+[fund['initial_capital'],equity])
    fund['history'].append({'date':date,'equity':round(equity,2),'return_pct':round((equity/fund['initial_capital']-1)*100,2),'mdd_pct':round((equity/peak-1)*100,2),'position_count':len(fund['positions']),'age_days':fund['age_days'],'total_costs':round(fund.get('total_costs',0.0),2)})
    return trades

def style_counts(funds):
    counts={style:0 for style in STYLE_ORDER}
    for f in funds:
        if f.get('status') == 'active':
            counts[f.get('style') or 'unknown']=counts.get(f.get('style') or 'unknown',0)+1
    return counts

def min_style_survivors(active_count):
    if active_count >= len(STYLE_ORDER) * 2:
        return 2
    return 1 if active_count >= len(STYLE_ORDER) else 0

def choose_underrepresented_style(counts, rng, exclude_style=None):
    ordered=sorted(STYLE_ORDER, key=lambda s:(counts.get(s,0), rng.random()))
    for style in ordered:
        if style != exclude_style:
            return style
    return ordered[0] if ordered else exclude_style

def select_retirees(ranked, retire_count, counts, min_survivors):
    selected=[]; grace_skipped=[]
    for f in reversed(ranked):
        if len(selected) >= retire_count:
            break
        style=f.get('style')
        if counts.get(style,0) <= min_survivors:
            continue
        if retirement_grace_eligible(f):
            f['retirement_grace_reason']='long_lived_stable_fund_demoted_before_retirement'
            grace_skipped.append(f)
            continue
        selected.append(f)
        counts[style]=counts.get(style,0)-1
    if len(selected) < retire_count:
        protected={f.get('id') for f in selected}
        for f in reversed(ranked):
            if len(selected) >= retire_count:
                break
            if f.get('id') in protected:
                continue
            selected.append(f)
            if f in grace_skipped:
                f['retirement_grace_reason']='grace_exhausted_needed_retire_count'
    return selected

def latest_return(f):
    try:
        return float((f.get('history') or [{}])[-1].get('return_pct') or 0)
    except Exception:
        return 0.0

def latest_mdd(f):
    try:
        history = [row for row in (f.get('history') or []) if isinstance(row, dict)]
        vals = [float(row.get('mdd_pct')) for row in history if row.get('mdd_pct') is not None]
        if vals:
            return abs(min(vals))
    except Exception:
        pass
    try:
        return abs(float(f.get('mdd_pct') if f.get('mdd_pct') is not None else f.get('max_drawdown_pct') or 0))
    except Exception:
        return 0.0

def current_drawdown_pct(f):
    try:
        return float((f.get('history') or [{}])[-1].get('mdd_pct') or 0)
    except Exception:
        return float(f.get('current_drawdown_pct') or 0)

def paper_trade_events_per_day(f):
    age=max(1.0,float(f.get('age_days') or 0))
    return float(f.get('trade_count') or 0)/age

def turnover_per_day(f):
    # Backward-compatible artifact alias: daily OHLC paper events, not intraday turnover.
    return paper_trade_events_per_day(f)

def fund_duplicate_signature(row):
    holdings=tuple(sorted(str(h.get('symbol')) for h in (row.get('holdings') or []) if h.get('symbol')))
    roles=tuple(sorted((row.get('strategy_mix') or {}).keys()))
    return (row.get('style'), holdings, roles)

def apply_duplicate_fund_guard(standings):
    for row in standings:
        for key in (
            'duplicate_cluster_id',
            'duplicate_representative_fund_id',
            'duplicate_rank',
            'duplicate_group_size',
            'duplicate_guard_policy',
            'duplicate_overlay_multiplier',
            'duplicate_quality_penalty',
            'duplicate_shadow_of',
            'quality_after_duplicate_penalty',
        ):
            row.pop(key, None)
    groups={}
    for row in standings:
        sig=fund_duplicate_signature(row)
        if len(sig) < 3 or not sig[0] or not sig[1]:
            row['quality_after_duplicate_penalty']=row.get('longevity_adjusted_quality_score')
            continue
        groups.setdefault(sig, []).append(row)
    duplicate_groups=[]
    for idx, rows in enumerate(sorted((v for v in groups.values() if len(v) > 1), key=lambda g: -len(g)), 1):
        ranked=sorted(rows, key=lambda r:(bool(r.get('ranking_eligible')), float(r.get('longevity_adjusted_quality_score') or 0), float(r.get('return_pct') or 0)), reverse=True)
        rep=ranked[0]
        cluster_id=f"dup_{idx:03d}"
        duplicate_groups.append({
            'cluster_id': cluster_id,
            'representative_fund_id': rep.get('id'),
            'fund_ids': [r.get('id') for r in ranked],
            'style': rep.get('style'),
            'holdings': sorted(h.get('symbol') for h in (rep.get('holdings') or []) if h.get('symbol')),
            'policy': 'performance_score_unchanged_slot_cap_applied_downstream',
        })
        for rank,row in enumerate(ranked, 1):
            row['duplicate_cluster_id']=cluster_id
            row['duplicate_representative_fund_id']=rep.get('id')
            row['duplicate_rank']=rank
            row['duplicate_group_size']=len(ranked)
            row['duplicate_guard_policy']='same_style_same_holdings_similar_role_mix'
            base_quality=float(row.get('longevity_adjusted_quality_score') or 0.0)
            row['duplicate_overlay_multiplier']=1.0
            row['duplicate_quality_penalty']=0.0
            if rank > 1:
                row['duplicate_shadow_of']=rep.get('id')
            row['quality_after_duplicate_penalty']=round(base_quality, 2)
    for row in standings:
        if 'quality_after_duplicate_penalty' not in row:
            row['quality_after_duplicate_penalty']=row.get('longevity_adjusted_quality_score')
    return duplicate_groups

def return_quality_bonus(ret: float) -> float:
    if ret <= 25.0:
        return 0.0
    # Keep ordinary returns capped, but let durable extreme compounders earn a
    # slow logarithmic bonus. This avoids raw-return domination while no longer
    # treating 1800% and 5000% outcomes as nearly identical.
    bonus = math.log1p(max(0.0, ret - 25.0) / 75.0) * 3.0
    return round(min(12.0, max(0.0, bonus)), 4)


def return_snowball_penalty(f, ret: float) -> float:
    hist = f.get('history') or []
    jumps = []
    prev = None
    for row in hist:
        equity = num(row.get('equity'), None)
        if equity and prev and prev > 0:
            jumps.append((equity / prev - 1.0) * 100.0)
        if equity:
            prev = equity
    max_jump = max(jumps) if jumps else 0.0
    # Penalize obvious one-shot snowballs, not durable high-return compounding.
    if ret >= 300.0 and max_jump >= 80.0:
        return min(4.0, (max_jump - 60.0) / 10.0)
    if ret >= 1000.0 and max_jump >= 45.0:
        return min(2.0, (max_jump - 40.0) / 12.0)
    return 0.0


def longevity_quality_components(f):
    ret=latest_return(f); mdd=latest_mdd(f); age=float(f.get('age_days') or 0); events=paper_trade_events_per_day(f)
    capped_return=max(-40.0, min(ret, 25.0))
    exceptional_return_bonus=return_quality_bonus(ret)
    snowball_penalty=return_snowball_penalty(f, ret)
    stability_penalty=mdd*0.85
    survival_bonus=0.0
    if age >= 90 and mdd <= 12.0 and ret >= -3.0:
        survival_bonus=min(7.0, (age-60.0)/30.0)
    elif age >= 60 and mdd <= 8.0 and ret >= 0.0:
        survival_bonus=min(3.0, (age-45.0)/30.0)
    score=capped_return + exceptional_return_bonus - snowball_penalty - stability_penalty + survival_bonus + min(age,120.0)*0.015
    return {
        'longevity_adjusted_quality_score': round(score,2),
        'survival_bonus': round(survival_bonus,2),
        'stability_penalty': round(stability_penalty,2),
        'exceptional_return_bonus': round(exceptional_return_bonus,2),
        'snowball_penalty': round(snowball_penalty,2),
        'recent_return_capped_pct': round(capped_return,2),
        'recent_return_cap_penalty': round(min(0.0, capped_return + exceptional_return_bonus - snowball_penalty - ret),2),
        'paper_trade_events_per_day': round(events,3),
        'turnover_per_day': round(events,3),
    }

def parent_quality_score(f):
    return float(longevity_quality_components(f).get('longevity_adjusted_quality_score') or 0.0)

def retirement_grace_eligible(f):
    q=longevity_quality_components(f)
    return float(f.get('age_days') or 0) >= 90 and q['survival_bonus'] > 0 and latest_mdd(f) <= 12.0 and latest_return(f) >= -3.0

def add_parent(pool, fund, role, reason):
    if not fund or not fund.get('id'):
        return
    entry=pool.setdefault(fund['id'], {'fund':fund,'roles':[]})
    entry['roles'].append({'role':role,'reason':reason})

def build_mixed_parent_pool(ranked, active, retire_n, champion_min_age, champion_rank_cutoff, champion_challengers, rng):
    pool={}
    mature=[f for f in ranked if f.get('age_days',0)>=60]
    for f in mature[:max(2,retire_n)]:
        add_parent(pool,f,'high_performance_mature','top_return_parent_age_60_plus')
    robust=sorted([f for f in ranked if f.get('age_days',0)>=45], key=lambda f:(parent_quality_score(f), -latest_mdd(f)), reverse=True)[:max(2,retire_n)]
    for f in robust:
        add_parent(pool,f,'robust_mid_pack','quality_score_balances_return_drawdown')
    represented={entry['fund'].get('style') for entry in pool.values()}
    by_style={}
    for f in ranked:
        by_style.setdefault(f.get('style') or 'unknown', []).append(f)
    for style in [s for s in STYLE_ORDER if s not in represented and by_style.get(s)][:max(1,retire_n)]:
        add_parent(pool,by_style[style][0],'diversity_underrepresented_style','preserve_style_dna_outside_top_return_cluster')
    existing_parent_ids={f.get('parent_id') for f in active if f.get('parent_id')}
    champ_min_age=max(60,int(champion_min_age or 0))
    stale_champions=[f for f in ranked[:max(1,int(champion_rank_cutoff or 0))] if f.get('age_days',0)>=champ_min_age and f.get('id') not in existing_parent_ids]
    challenger_parents=stale_champions[:max(0,int(champion_challengers or 0))]
    for f in challenger_parents:
        add_parent(pool,f,'champion_clone','top_rank_age_60_plus_no_existing_clone')
    random_candidates=[f for f in active if f.get('history') and f.get('age_days',0)>=30]
    rng.shuffle(random_candidates)
    for f in random_candidates[:max(1, retire_n//3)]:
        add_parent(pool,f,'random_immigrant','small_random_parent_component_for_exploration')
    ordered=sorted(pool.values(), key=lambda e:(parent_quality_score(e['fund']), latest_return(e['fund'])), reverse=True)
    return ordered, challenger_parents, {
        'policy':'mixed_parent_pool_v1',
        'young_fund_guard':'30-60d funds may contribute only via robust/diversity/random roles; champion clone parents require age>=60',
        'champion_clone_min_age_days':champ_min_age,
        'roles':['high_performance_mature','robust_mid_pack','diversity_underrepresented_style','random_immigrant','champion_clone'],
    }

def evolve(funds,min_age,retire_pct,capital,champion_min_age=90,champion_rank_cutoff=10,champion_challengers=2):
    active=[f for f in funds if f['status']=='active']
    eligible=[f for f in active if f['age_days']>=min_age and f.get('history')]
    if len(eligible)<5: return {'retired':[], 'debuted':[], 'eligible_count':len(eligible)}
    ranked=sorted(eligible,key=lambda f:parent_quality_score(f),reverse=True); n=max(1,int(len(eligible)*retire_pct)); retired=[]; debuted=[]
    next_id=len(funds)+1; rng=random.Random(next_id+len(ranked))
    parent_entries, challenger_parents, parent_policy = build_mixed_parent_pool(ranked, active, n, champion_min_age, champion_rank_cutoff, champion_challengers, rng)
    if not parent_entries:
        parent_entries=[{'fund':f,'roles':[{'role':'fallback_ranked_parent','reason':'mixed_pool_empty'}]} for f in ranked[:max(2,n)]]
    retire_count=min(len(ranked), n+len(challenger_parents))
    pre_style_counts=style_counts(funds)
    working_counts=dict(pre_style_counts)
    min_survivors=min_style_survivors(len(active))
    retirees=select_retirees(ranked, retire_count, working_counts, min_survivors)
    for f in retirees:
        f['status']='retired'; f['retired_at']=datetime.now(timezone.utc).isoformat(); f['retire_reason']='longevity_adjusted_underperformance_after_min_age_trading_days_style_diversity_guarded'; retired.append(f['id'])
    debut_parent_entries=[parent_entries[i%len(parent_entries)] for i in range(n)] + [{'fund':p,'roles':[{'role':'champion_clone','reason':'extra_champion_challenger_slot'}]} for p in challenger_parents]
    challenger_parent_ids={p['id'] for p in challenger_parents}
    child_styles=[]; child_parent_roles=[]
    for parent_entry in debut_parent_entries:
        p0=parent_entry['fund']
        p=dict(p0); child=child_seed_state(p)
        role_names=[r.get('role') for r in parent_entry.get('roles') or []]
        primary_role=role_names[0] if role_names else 'mixed_parent'
        is_challenger=p['id'] in challenger_parent_ids or primary_role == 'champion_clone'
        underrepresented=[s for s in STYLE_ORDER if working_counts.get(s,0) < min_survivors]
        mutate_style = bool(underrepresented) or (is_challenger and rng.random()<0.35) or primary_role == 'random_immigrant'
        if mutate_style:
            new_style=choose_underrepresented_style(working_counts, rng, exclude_style=p.get('style'))
            apply_style_defaults(child, new_style, reset_params=True)
            child['style_mutation_reason']='diversity_reseed' if underrepresented else ('random_immigrant_reseed' if primary_role == 'random_immigrant' else 'champion_challenger_style_probe')
        child.update({'id':f'price_fund_{next_id:03d}','generation':p['generation']+1,'age_days':0,'status':'active','cash':capital,'initial_capital':capital,'positions':{},'last_exit_by_symbol':{},'last_sell_by_symbol':{},'history':[],'trade_count':0,'realized_pnl':0.0,'total_costs':0.0,'convex_sizing_state':{},'convex_sizing_ledger':[],'parent_id':p['id'],'parent_selection_role':primary_role,'parent_selection_roles':parent_entry.get('roles') or [],'challenger_type':'stale_champion_mutation' if is_challenger else ('random_immigrant_seed' if primary_role == 'random_immigrant' else 'bottom_replacement')}); next_id+=1
        child_parent_roles.append({'child_id':child['id'],'parent_id':p['id'],'parent_style':p.get('style'),'parent_age_days':p.get('age_days'),'parent_return_pct':round(latest_return(p),2),'parent_mdd_pct':round(latest_mdd(p),2),'parent_paper_trade_events_per_day':round(paper_trade_events_per_day(p),3),'parent_turnover_per_day':round(paper_trade_events_per_day(p),3),'roles':parent_entry.get('roles') or []})
        span_scale=0.55 if is_challenger else (1.25 if primary_role == 'random_immigrant' else 1.0)
        for k,span in [('cash_buffer',0.06),('risk_per_trade',0.025),('score_min',3),('target_pct',1.2),('stop_pct',1.0)]: child[k]=round(float(child[k])+rng.uniform(-span*span_scale,span*span_scale),3)
        if is_challenger:
            child['pyramid_enabled']=not bool(child.get('pyramid_enabled')) if rng.random()<0.35 else bool(child.get('pyramid_enabled'))
            child['average_down_enabled']=not bool(child.get('average_down_enabled')) if rng.random()<0.35 else bool(child.get('average_down_enabled'))
            child['scale_out_enabled']=not bool(child.get('scale_out_enabled')) if rng.random()<0.35 else bool(child.get('scale_out_enabled'))
            child['trailing_stop_enabled']=not bool(child.get('trailing_stop_enabled')) if rng.random()<0.35 else bool(child.get('trailing_stop_enabled'))
        child['cash_buffer']=min(max(child['cash_buffer'],0.05),0.75); child['risk_per_trade']=min(max(child['risk_per_trade'],0.03),0.22); child['stop_pct']=min(child['stop_pct'],-1.5)
        apply_style_defaults(child, child.get('style'))
        funds.append(child); debuted.append(child['id']); working_counts[child.get('style')]=working_counts.get(child.get('style'),0)+1; child_styles.append(child.get('style'))
    post_style_counts=style_counts(funds)
    return {'retired':retired, 'debuted':debuted, 'eligible_count':len(eligible), 'parent_selection_policy':parent_policy, 'parent_roles':child_parent_roles, 'champion_challengers':[{'parent_id':p['id'],'parent_rank':ranked.index(p)+1,'parent_return_pct':latest_return(p),'parent_age_days':p.get('age_days')} for p in challenger_parents], 'style_diversity':{'min_survivors':min_survivors,'before':pre_style_counts,'after':post_style_counts,'debut_styles':child_styles}}

def main():
    ap=argparse.ArgumentParser(description='Fast historical paper fund replay using price-derived signals only')
    ap.add_argument('--days',type=int,default=0,help='Optional rolling window override. Default 0 uses --start-date.')
    ap.add_argument('--start-date',default=DEFAULT_REPLAY_START_DATE,help='Fund fair-start date. Default: 2023-01-01.')
    ap.add_argument('--end-date',default='',help='Replay end date. Empty means today UTC.')
    ap.add_argument('--max-daily-participation-pct',type=float,default=DEFAULT_MAX_DAILY_PARTICIPATION_PCT,help='Max paper buy notional as percent of daily bar traded value.')
    ap.add_argument('--max-trade-notional-krw',type=float,default=DEFAULT_MAX_TRADE_NOTIONAL_KRW,help='Optional absolute cap for one paper buy order. Default 0 disables it; liquidity participation remains primary.')
    ap.add_argument('--max-market-cap-participation-pct',type=float,default=DEFAULT_MAX_MARKET_CAP_PARTICIPATION_PCT,help='Max paper buy notional as percent of market cap when cached valuation data is available.')
    ap.add_argument('--max-fund-equity-multiple-for-sizing',type=float,default=DEFAULT_MAX_FUND_EQUITY_MULTIPLE_FOR_SIZING,help='Legacy floor cap by initial capital multiple. Use 0 to disable; current-equity sizing cap remains primary.')
    ap.add_argument('--equity-sizing-base-multiplier',type=float,default=DEFAULT_EQUITY_SIZING_BASE_MULTIPLIER,help='Base current-equity multiplier for fund sizing capacity.')
    ap.add_argument('--min-equity-sizing-multiplier',type=float,default=DEFAULT_MIN_EQUITY_SIZING_MULTIPLIER,help='Minimum performance-adjusted current-equity sizing multiplier.')
    ap.add_argument('--max-equity-sizing-multiplier',type=float,default=DEFAULT_MAX_EQUITY_SIZING_MULTIPLIER,help='Maximum performance-adjusted current-equity sizing multiplier.')
    ap.add_argument('--max-daily-buys-per-fund',type=int,default=DEFAULT_MAX_DAILY_BUYS_PER_FUND,help='Max buy/add fills per fund per replay day.')
    ap.add_argument('--min-add-cooldown-days',type=int,default=DEFAULT_MIN_ADD_COOLDOWN_DAYS,help='Minimum days between rebalance adds for the same position.')
    ap.add_argument('--max-pyramid-adds-per-position',type=int,default=DEFAULT_MAX_PYRAMID_ADDS_PER_POSITION,help='Max winner-pyramid adds per open position.')
    ap.add_argument('--max-average-down-adds-per-position',type=int,default=DEFAULT_MAX_AVERAGE_DOWN_ADDS_PER_POSITION,help='Max average-down adds per open position.')
    ap.add_argument('--min-signal-decay-hold-days',type=int,default=DEFAULT_MIN_SIGNAL_DECAY_HOLD_DAYS,help='Minimum holding days before signal-decay close can churn a position.')
    ap.add_argument('--rebuy-cooldown-days',type=int,default=DEFAULT_REBUY_COOLDOWN_DAYS,help='Minimum days before re-buying a symbol after full exit.')
    ap.add_argument('--block-upper-limit-entry', action=argparse.BooleanOptionalAction, default=DEFAULT_BLOCK_UPPER_LIMIT_ENTRY, help='Block paper entries when a daily bar cannot prove liquidity on upper-limit style moves.')
    ap.add_argument('--momentum-chase-max-close-ret-pct',type=float,default=DEFAULT_MOMENTUM_CHASE_MAX_CLOSE_RET_PCT,help='Block momentum close entries after this daily close return percent. 0 disables.')
    ap.add_argument('--gap-chase-max-open-ret-pct',type=float,default=DEFAULT_GAP_CHASE_MAX_OPEN_RET_PCT,help='Block momentum entries when open gap percent is at least this value and low remains elevated. 0 disables.')
    ap.add_argument('--gap-chase-max-low-ret-pct',type=float,default=DEFAULT_GAP_CHASE_MAX_LOW_RET_PCT,help='Block momentum entries when daily low remains this percent above previous close after a large gap. 0 disables.')
    ap.add_argument('--event-momentum-both-touched-close-top-pct',type=float,default=DEFAULT_EVENT_MOMENTUM_BOTH_TOUCHED_CLOSE_TOP_PCT,help='For event-momentum positions, hold/confirm target on both-touched daily bars when close is within this top percent of the day range.')
    ap.add_argument('--event-momentum-satellite-position-pct',type=float,default=DEFAULT_EVENT_MOMENTUM_SATELLITE_POSITION_PCT,help='Documentation cap for event-momentum satellite exposure as percent of equity; existing liquidity/symbol caps still enforce order size.')
    ap.add_argument('--convex-min-bet-multiplier',type=float,default=DEFAULT_CONVEX_MIN_BET_MULTIPLIER,help='Minimum outcome-based bet multiplier for convex_momentum paper funds.')
    ap.add_argument('--convex-max-bet-multiplier',type=float,default=DEFAULT_CONVEX_MAX_BET_MULTIPLIER,help='Maximum outcome-based bet multiplier for convex_momentum paper funds.')
    ap.add_argument('--convex-win-multiplier',type=float,default=DEFAULT_CONVEX_WIN_MULTIPLIER,help='Multiply same-role next bet size after profitable exits for convex_momentum funds.')
    ap.add_argument('--convex-loss-multiplier',type=float,default=DEFAULT_CONVEX_LOSS_MULTIPLIER,help='Multiply same-role next bet size after losing exits for convex_momentum funds.')
    ap.add_argument('--season-id',default=DEFAULT_SEASON_ID,help='Current paper fund season/run id for fair comparison.'); ap.add_argument('--fund-count',type=int,default=30); ap.add_argument('--symbols',default='',help='Optional override. Empty means use canonical common universe.'); ap.add_argument('--max-symbols',type=int,default=0,help='Optional cap; 0 means all common-universe symbols.'); ap.add_argument('--initial-capital',type=float,default=DEFAULT_CAPITAL); ap.add_argument('--min-age-days',type=int,default=30); ap.add_argument('--retire-pct',type=float,default=0.15); ap.add_argument('--evolve-every-days',type=int,default=5); ap.add_argument('--kr-commission-bps',type=float,default=DEFAULT_KR_COMMISSION_BPS); ap.add_argument('--kr-sell-tax-bps',type=float,default=DEFAULT_KR_SELL_TAX_BPS); ap.add_argument('--us-commission-bps',type=float,default=DEFAULT_US_COMMISSION_BPS); ap.add_argument('--us-sell-fee-bps',type=float,default=DEFAULT_US_SELL_FEE_BPS); ap.add_argument('--us-gain-tax-pct',type=float,default=DEFAULT_US_GAIN_TAX_PCT); ap.add_argument('--champion-min-age-days',type=int,default=90); ap.add_argument('--champion-rank-cutoff',type=int,default=10); ap.add_argument('--champion-challengers',type=int,default=2); ap.add_argument('--progress-every-days',type=int,default=25,help='Print replay progress every N trading days; 0 disables.'); ap.add_argument('--seed-from-standings',default='',help='Replay existing fund strategy definitions from day 1 for D-3Y backfill admission.'); ap.add_argument('--use-fund-eligible-strategy-pool',action='store_true',help='Apply latest fund-eligible strategy shelf as paper-only signal overlay during replay.'); ap.add_argument('--disable-evolution',action='store_true',help='Do not retire/debut funds during this replay. Useful for fixed-strategy D-3Y admission backfills.'); ap.add_argument('--output',default='/tmp/paper_fund_price_replay_latest.json')
    args=ap.parse_args()
    business_today=datetime.now(ZoneInfo(REPLAY_BUSINESS_TZ)).date()
    start_date=parse_date_arg(args.start_date, date_cls.fromisoformat(DEFAULT_REPLAY_START_DATE)) or date_cls.fromisoformat(DEFAULT_REPLAY_START_DATE)
    if args.days and args.days > 0:
        start_date=business_today-timedelta(days=args.days)
    end_date=parse_date_arg(args.end_date, business_today) or business_today
    init_db(); conn=sqlite3.connect(get_settings().database_path,timeout=30); conn.row_factory=sqlite3.Row
    symbols, universe_source = load_general_universe(conn,args.symbols,args.max_symbols)
    latest_factor_snapshot=load_factor_snapshot(symbols)
    # Latest financial/factor snapshots are not point-in-time historical inputs.
    # Keep them out of D-3Y signal generation until dated snapshot lookup exists.
    factor_snapshot={}
    args._factor_snapshot=factor_snapshot
    price_start=(start_date-timedelta(days=90)).isoformat(); by_date,by_symbol=load_prices(conn,symbols,price_start); fx_series=load_usdkrw_series(conn,price_start); conn.close()
    market_context_by_date=load_market_context_by_date(start_date.isoformat(), end_date.isoformat())
    market_context_coverage=daily_market_context_coverage('KR', start_date.isoformat(), end_date.isoformat(), 'price_fx_index_issue')
    invalid_ohlcv_skipped_count=int(by_date.pop('_invalid_ohlcv_skipped_count', 0) or 0)
    dates=sorted(d for d in by_date if start_date.isoformat() <= d <= end_date.isoformat())
    pit_universe_coverage=coverage_for_dates(dates, market='KR')
    pit_membership_by_date=pit_universe_coverage.get('membership_by_date') or {}
    idx_by_symbol={s:{row['date']:i for i,row in enumerate(rows)} for s,rows in by_symbol.items()}
    season=season_metadata(args.season_id, start_date, args.initial_capital); archived_reference=archive_reference_from_latest(args.season_id); funds=seed_funds_from_standings(args.seed_from_standings,args.initial_capital,start_date,args.fund_count) if args.seed_from_standings else seed_funds(args.fund_count,args.initial_capital); trades=[]; evol=[]; daily=[]; latest_issue_context=load_issue_context(); issue_context={}; strategy_pool=load_fund_eligible_strategy_pool() if args.use_fund_eligible_strategy_pool else {'enabled': False}
    started_at=time.time(); signal_clock={}
    for day,date in enumerate(dates,1):
        prices={s:r for s,r in by_date[date].items()}; prices['_fx']=fx_for_date(fx_series,date)
        day_market_context=market_context_by_date.get(date)
        # Signal generation is style-specific, but many funds share a style.
        # Cache per (day, style) to avoid recomputing the whole KR universe for
        # every fund seed in long backfills.
        current_style_signal_cache={}
        for f in funds:
            style=f.get('style') or ''
            fsigs=current_style_signal_cache.get(style)
            if fsigs is None:
                fsigs={}
                for sym,hist in by_symbol.items():
                    if (
                        pit_universe_coverage.get('passed')
                        and market_of_symbol(sym) == 'KR'
                        and sym not in (pit_membership_by_date.get(date) or set())
                    ):
                        continue
                    idx=idx_by_symbol.get(sym,{}).get(date)
                    if idx is None: continue
                    sig=signal_for(sym,idx,hist,f,issue_context,factor_snapshot,day_market_context,strategy_pool)
                    if sig: fsigs[sym]=sig
                fsigs=normalize_signals(fsigs)
                current_style_signal_cache[style]=fsigs
        execution_style_signal_cache=advance_signal_clock(signal_clock,current_style_signal_cache)
        for f in funds:
            style=f.get('style') or ''
            fsigs=execution_style_signal_cache.get(style) or {}
            args._fx=prices.get('_fx') or {}
            trades.extend(step_fund(f,date,fsigs,prices,args))
        if (not args.disable_evolution) and day%max(1,args.evolve_every_days)==0:
            r=evolve(funds,args.min_age_days,args.retire_pct,args.initial_capital,args.champion_min_age_days,args.champion_rank_cutoff,args.champion_challengers)
            if r.get('retired') or r.get('debuted'):
                evol.append({'date':date, **r})
        active=[f for f in funds if f['status']=='active']; vals=[f['history'][-1]['return_pct'] for f in active if f['history']]
        daily.append({'date':date,'active_funds':len(active),'avg_return_pct':round(sum(vals)/len(vals),2) if vals else None,'best_return_pct':round(max(vals),2) if vals else None,'worst_return_pct':round(min(vals),2) if vals else None})
        if args.progress_every_days and (day == 1 or day == len(dates) or day % args.progress_every_days == 0):
            elapsed=max(0.1,time.time()-started_at)
            print(json.dumps({'event':'replay_progress','day':day,'trading_days':len(dates),'date':date,'active_funds':len(active),'elapsed_sec':round(elapsed,1)}, ensure_ascii=False), flush=True)
    active=[f for f in funds if f['status']=='active']; standings=[]
    for f in active:
        h=f['history'][-1] if f['history'] else {}
        max_mdd_pct = round(min((float(row.get('mdd_pct') or 0) for row in (f.get('history') or [])), default=0.0), 2)
        current_dd_pct = round(float(h.get('mdd_pct') or 0), 2)
        latest_prices={s:r for s,r in by_date[dates[-1]].items()} if dates else {}; latest_fx=fx_for_date(fx_series,dates[-1]) if dates else fx_for_date(fx_series,None); latest_prices['_fx']=latest_fx
        holdings=[]
        for sym,pos in sorted(f.get('positions',{}).items()):
            bar=latest_prices.get(sym) or {}
            current=normalize_trade_price(sym, float(bar.get('close') or pos.get('entry_price') or 0))
            qty=int(pos.get('qty') or 0)
            entry=float(pos.get('entry_price') or 0)
            target=float(pos.get('target') or 0)
            stop=float(pos.get('stop') or 0)
            fx=latest_prices.get('_fx') or {}; current_krw=price_to_krw(sym,current,fx); entry_krw=entry*float(pos.get('entry_fx') or fx_rate_for_symbol(sym,fx)); market_value=money_floor(qty*current_krw)
            pnl=money_floor((current_krw-entry_krw)*qty)
            pnl_pct=round((current_krw/entry_krw-1)*100,2) if entry_krw else None
            holdings.append({'symbol':sym,'qty':qty,'entry_date':pos.get('entry_date'),'entry_price':round(entry,2),'current_price':round(current,2),'current_price_krw':round(current_krw,2),'entry_fx':pos.get('entry_fx'),'fx_rate':round(fx_rate_for_symbol(sym,fx),4),'target':round(target,2),'stop':round(stop,2),'market_value':market_value,'unrealized_pnl':pnl,'unrealized_pnl_pct':pnl_pct,'score':pos.get('score'),'reason':pos.get('reason'),'strategy_role':pos.get('strategy_role'),'allowed_strategy_roles':pos.get('allowed_strategy_roles'),'fundamental_factor':pos.get('fundamental_factor'),'add_count':pos.get('add_count',0),'average_down_count':pos.get('average_down_count',0),'pyramid_count':pos.get('pyramid_count',0),'last_add_date':pos.get('last_add_date'),'scale_out_count':pos.get('scale_out_count',0),'entry_plan':pos.get('entry_plan'),'issue_context':pos.get('issue_context'),'issue_context_parameter':pos.get('issue_context_parameter'),'daily_market_context_parameter':pos.get('daily_market_context_parameter')})
        quality=longevity_quality_components(f)
        standings.append({'id':f['id'],'season_id':args.season_id,'style':f['style'],'generation':f['generation'],'age_days':f['age_days'],**quality,'ranking_min_age_days':args.min_age_days,'ranking_eligible':int(f.get('age_days') or 0)>=int(args.min_age_days),'equity':h.get('equity'),'current_asset':h.get('equity'),'return_pct':h.get('return_pct'),'mdd_pct':max_mdd_pct,'current_drawdown_pct':current_dd_pct,'position_count':h.get('position_count'),'holdings':holdings,'trade_count':f['trade_count'],'total_costs':round(f.get('total_costs',0.0),2),'parent_id':f.get('parent_id'),'challenger_type':f.get('challenger_type'),'cash_buffer':f['cash_buffer'],'risk_per_trade':f['risk_per_trade'],'score_min':f['score_min'],'target_pct':f['target_pct'],'stop_pct':f['stop_pct'],'pyramid_enabled':f.get('pyramid_enabled',False),'average_down_enabled':f.get('average_down_enabled',False),'max_symbol_exposure_pct':f.get('max_symbol_exposure_pct'),'scale_out_enabled':f.get('scale_out_enabled',False),'trailing_stop_enabled':f.get('trailing_stop_enabled',False),'convex_sizing_enabled':f.get('convex_sizing_enabled',False),'convex_sizing_state':f.get('convex_sizing_state') or {},'convex_sizing_ledger':(f.get('convex_sizing_ledger') or [])[-20:],'allowed_strategy_roles':f.get('allowed_strategy_roles') or strategy_roles_for_style(f.get('style')),'admission_first_seen_date':f.get('admission_first_seen_date'),'backfill_source':f.get('backfill_source'),'backfill_source_run_at':f.get('backfill_source_run_at'),'history':f.get('history') or []})
    standings=sorted(standings,key=lambda x:(bool(x.get('ranking_eligible')), x.get('longevity_adjusted_quality_score', x.get('return_pct') if x.get('return_pct') is not None else -999)),reverse=True)
    trade_strategy_counts={}
    fund_strategy_counts={}
    for tr in trades:
        role=tr.get('strategy_role') or 'unknown'
        trade_strategy_counts[role]=trade_strategy_counts.get(role,0)+1
        fid=tr.get('fund_id')
        if fid:
            fund_strategy_counts.setdefault(fid,{})[role]=fund_strategy_counts.setdefault(fid,{}).get(role,0)+1
    fund_by_id={f.get('id'):f for f in active}
    for row in standings:
        row['strategy_mix']=fund_strategy_counts.get(row.get('id'),{})
        factor_mix={}
        for h in row.get('holdings') or []:
            ff=h.get('fundamental_factor') or {}
            for tag in ff.get('tags') or []:
                factor_mix[tag]=factor_mix.get(tag,0)+1
        row['factor_mix']=factor_mix
    duplicate_fund_groups=apply_duplicate_fund_guard(standings)
    standings=sorted(standings,key=lambda x:(bool(x.get('ranking_eligible')), float(x.get('longevity_adjusted_quality_score') if x.get('longevity_adjusted_quality_score') is not None else (x.get('return_pct') if x.get('return_pct') is not None else -999)), x.get('return_pct') if x.get('return_pct') is not None else -999),reverse=True)
    attribution_top_ids=[row.get('id') for row in standings[:12]]
    fund_attribution={fid: compact_fund_attribution(fund_by_id[fid]) for fid in attribution_top_ids if fid in fund_by_id}
    attribution_stress_summary={}
    for fid,attr in fund_attribution.items():
        total=attr.get('total') or {}
        attribution_stress_summary[fid]={'pnl_sum':total.get('pnl_sum'),'stress_pnl':total.get('stress_pnl'),'sell_count':total.get('sell_count'),'avg_hold_days':total.get('avg_hold_days')}
    entry_feasibility_skip_reasons={}
    for f in funds:
        for reason,count in (f.get('_entry_feasibility_skip_reasons') or {}).items():
            entry_feasibility_skip_reasons[reason]=entry_feasibility_skip_reasons.get(reason,0)+int(count or 0)
    entry_feasibility_skip_count=sum(entry_feasibility_skip_reasons.values())
    warnings=[]
    all_buys=[tr for tr in trades if tr.get('side') == 'buy']
    signal_clock_violations=[
        tr for tr in all_buys
        if not tr.get('signal_date') or str(tr.get('signal_date')) >= str(tr.get('date'))
    ]
    momentum_close_fill_violations=[
        tr for tr in all_buys
        if 'momentum_open' in str(tr.get('reason'))
        and (tr.get('entry_plan') or {}).get('execution_close') == tr.get('price')
        and (tr.get('entry_plan') or {}).get('execution_open') != tr.get('price')
    ]
    both_touched_nonconservative=[
        tr for tr in trades
        if tr.get('side') == 'sell'
        and 'both_touched' in str(tr.get('reason'))
        and 'conservative' not in str(tr.get('reason'))
    ]
    sell_counts_by_fund={}
    for tr in trades:
        if tr.get('side') == 'sell' and tr.get('fund_id'):
            fid=tr['fund_id']; sell_counts_by_fund[fid]=sell_counts_by_fund.get(fid,0)+1
    attribution_count_mismatches=[
        {'fund_id':fid,'attribution_sell_count':int((attr.get('total') or {}).get('sell_count') or 0),'ledger_sell_count':sell_counts_by_fund.get(fid,0)}
        for fid,attr in fund_attribution.items()
        if int((attr.get('total') or {}).get('sell_count') or 0) != sell_counts_by_fund.get(fid,0)
    ]
    execution_integrity={
        'policy':'all official replay buys require completed D signal and D+1-or-later execution',
        'buy_count':len(all_buys),
        'signal_clock_violation_count':len(signal_clock_violations),
        'momentum_close_fill_violation_count':len(momentum_close_fill_violations),
        'both_touched_nonconservative_count':len(both_touched_nonconservative),
        'attribution_count_mismatch_count':len(attribution_count_mismatches),
        'attribution_count_mismatches':attribution_count_mismatches[:20],
        'passed':not any((signal_clock_violations,momentum_close_fill_violations,both_touched_nonconservative,attribution_count_mismatches)),
    }
    latest_available_date=max([d for d in by_date if d <= end_date.isoformat()] or dates[-1:] or [''])
    latest_replay_date=dates[-1] if dates else None
    replay_required_end_date=latest_available_date or end_date.isoformat()
    replay_complete=bool(dates) and bool(replay_required_end_date) and latest_replay_date >= replay_required_end_date
    context_complete_through_end=bool(market_context_coverage.get('row_count')) and market_context_coverage.get('complete_count') == market_context_coverage.get('row_count')
    completed_context_dates=sorted(
        str(row.get('trade_date'))
        for row in market_context_by_date.values()
        if row.get('trade_date') and row.get('context_complete')
    )
    context_asof_date=max([d for d in completed_context_dates if d <= (latest_replay_date or end_date.isoformat())] or [None])
    recommendation_asof_date=latest_replay_date
    context_lag_days=(
        (datetime.fromisoformat(recommendation_asof_date).date() - datetime.fromisoformat(context_asof_date).date()).days
        if recommendation_asof_date and context_asof_date else None
    )
    context_lag_policy='same_day_complete_context_required'
    context_lag_allowed=bool(context_complete_through_end)
    if not context_complete_through_end and replay_complete and latest_replay_date == replay_required_end_date and context_asof_date:
        context_lag_policy='allow_latest_complete_context_for_current_day_intraday_replay'
        context_lag_allowed=bool(context_lag_days is not None and 0 <= context_lag_days <= 4)
    pit_missing_dates=list(pit_universe_coverage.get('missing_dates') or [])
    pit_coverage_summary={k:v for k,v in pit_universe_coverage.items() if k not in {'membership_by_date','missing_dates'}}
    pit_coverage_summary['missing_date_sample']=pit_missing_dates[:5] + (pit_missing_dates[-5:] if len(pit_missing_dates) > 5 else [])
    point_in_time_integrity={
        'latest_factor_snapshot_disabled':True,
        'latest_factor_snapshot_available_count':sum(1 for x in latest_factor_snapshot.values() if x.get('available')),
        'latest_issue_context_disabled':True,
        'latest_issue_context_run_at':latest_issue_context.get('run_at'),
        'daily_market_context_date_aligned':True,
        'historical_universe_membership_point_in_time':bool(pit_universe_coverage.get('passed')),
        'historical_universe_coverage':pit_coverage_summary,
        'selection_window_independent':not bool(args.seed_from_standings),
        'blockers':list(pit_universe_coverage.get('blockers') or []) + (['seed_definitions_selected_on_same_replay_window'] if args.seed_from_standings else []),
    }
    point_in_time_integrity['passed']=not point_in_time_integrity['blockers']
    recommendation_eligible=bool(replay_complete and context_lag_allowed and point_in_time_integrity['passed'])
    if not execution_integrity['passed']:
        warnings.append('execution_integrity_failed')
        recommendation_eligible=False
    if not point_in_time_integrity['passed']:
        warnings.extend(point_in_time_integrity['blockers'])
    if args.days and len(dates)<args.days*0.5: warnings.append('price replay has fewer trading dates than expected')
    if not replay_complete:
        warnings.append(f'fund_replay_incomplete_through_business_today: latest_replay_date={dates[-1] if dates else None} required_end_date={replay_required_end_date}')
    if not context_complete_through_end:
        warnings.append(f'daily_market_context_incomplete: complete={market_context_coverage.get("complete_count")} rows={market_context_coverage.get("row_count")} min_coverage=price_fx_index_issue')
    market_counts={}
    asset_type_counts={}
    for sym in symbols:
        market_counts[market_of_symbol(sym)] = market_counts.get(market_of_symbol(sym),0)+1
        asset_type_counts[asset_type_of_symbol(sym)] = asset_type_counts.get(asset_type_of_symbol(sym),0)+1
    trade_market_counts={}
    for tr in trades:
        sym=tr.get('symbol')
        if sym: trade_market_counts[market_of_symbol(sym)] = trade_market_counts.get(market_of_symbol(sym),0)+1
    issue_action_counts={}
    issue_strategy_counts={}
    issue_trade_pnl={}
    for tr in trades:
        issue=(tr.get('issue_context') or {})
        action=issue.get('action') or 'none'
        if issue:
            issue_action_counts[action]=issue_action_counts.get(action,0)+1
            role=tr.get('strategy_role') or 'unknown'
            issue_strategy_counts[role]=issue_strategy_counts.get(role,0)+1
            if tr.get('side')=='sell':
                bucket=issue_trade_pnl.setdefault(action, {'sell_count':0,'pnl_sum':0.0})
                bucket['sell_count']+=1; bucket['pnl_sum']+=float(tr.get('pnl') or 0)
    for bucket in issue_trade_pnl.values():
        bucket['avg_pnl']=round(bucket['pnl_sum']/bucket['sell_count'],2) if bucket['sell_count'] else None
        bucket['pnl_sum']=round(bucket['pnl_sum'],2)
    fund_market_exposure=[]
    for f in standings:
        exposure={}
        for h in f.get('holdings',[]):
            exposure[market_of_symbol(h.get('symbol'))]=exposure.get(market_of_symbol(h.get('symbol')),0)+float(h.get('market_value') or 0)
        fund_market_exposure.append({'fund_id':f.get('id'),'style':f.get('style'),'return_pct':f.get('return_pct'),'market_value_by_market':exposure})
    market_breakdown={'symbol_counts':market_counts,'asset_type_counts':asset_type_counts,'trade_counts':trade_market_counts,'top_fund_market_exposure':fund_market_exposure[:10]}
    factor_available=sum(1 for x in factor_snapshot.values() if x.get('available'))
    factor_tag_counts={}
    for x in factor_snapshot.values():
        for tag in x.get('tags') or []:
            factor_tag_counts[tag]=factor_tag_counts.get(tag,0)+1
    packet={'run_at':datetime.now(timezone.utc).isoformat(),'mode':'paper_fund_price_direct_replay','real_trading':False,'season':season,'season_id':args.season_id,'archived_reference':archived_reference,'authority':'paper_only_historical_price_replay_no_orders','requested_days':args.days,'start_date':start_date.isoformat(),'end_date':end_date.isoformat(),'business_timezone':REPLAY_BUSINESS_TZ,'replay_complete_through_end_date':replay_complete,'recommendation_eligible':recommendation_eligible,'latest_replay_date':latest_replay_date,'trading_days':len(dates),'symbol_count':len(symbols),'universe_source':universe_source,'universe_symbols':symbols,'fund_count':len(active),'market_breakdown':market_breakdown,'fundamental_factor_model':{'enabled':True,'available_symbol_count':factor_available,'coverage_pct':round(factor_available/len(symbols)*100,2) if symbols else 0,'source':'latest_financial_quality plus cached yfinance valuation metrics','description':'Value, quality, GARP, dividend, and financial-safety fund styles reflect PER/PBR/ROE/EV-EBITDA/dividend yield/debt ratio/operating margin/growth as a capped paper-fund preference overlay.','styles':['value','quality','garp','dividend','financial_safety'],'metrics':['PER','PBR','ROE','EV/EBITDA','dividend yield','debt ratio','operating margin','revenue growth','operating income growth'],'score_policy':'style-specific capped factor overlay; paper fund preference only, no recommendation or order mutation','tag_counts':factor_tag_counts},'issue_context_model':{'source':'/tmp/next_trade_issue_context_latest.json','run_at':issue_context.get('run_at'),'by_action':issue_context.get('by_action'),'score_adjustment_policy':'style-aware, capped +3, block_or_avoid penalty','issue_action_trade_counts':issue_action_counts,'issue_strategy_role_counts':issue_strategy_counts,'issue_sell_pnl':issue_trade_pnl},'daily_market_context_model':{'market':'KR','source':'daily_market_context','coverage':market_context_coverage,'score_adjustment_policy':'style-aware capped -4..+3 overlay from risk_on, volatility, fx pressure, and breadth','us_broad_market_status':'pending_placeholder_disabled'},'strategy_role_counts':trade_strategy_counts,'fund_strategy_model':'fund_style_selects_strategy_role_per_signal_plus_issue_context_parameter_plus_fundamental_factor_preference_plus_daily_market_context_plus_optional_fund_eligible_strategy_pool_overlay','fund_trade_attribution':fund_attribution,'fund_attribution_stress_summary':attribution_stress_summary,'duplicate_fund_groups':duplicate_fund_groups,'duplicate_fund_guard_policy':{'signature':'style + current holdings','representative':'highest eligible quality score','duplicate_overlay_multiplier':1.0,'duplicate_quality_penalty':0.0,'style_max_slots':3,'duplicate_cluster_max_slots':2,'effect':'duplicate/style performance scores are not penalized; downstream exposure uses bounded slots to avoid one style or clone cluster dominating'},'backfill_replay':{'enabled':bool(args.seed_from_standings),'seed_from_standings':args.seed_from_standings or None,'disable_evolution':bool(args.disable_evolution),'use_fund_eligible_strategy_pool':bool(args.use_fund_eligible_strategy_pool),'strategy_pool_summary':strategy_pool.get('summary') if isinstance(strategy_pool,dict) else {},'strategy_pool_burst':strategy_pool.get('burst') if isinstance(strategy_pool,dict) else {},'strategy_pool_market_filter':'KR replay excludes us_* strategy pool logics; US broad-market replay remains disabled','policy':'existing fund strategy definitions may be replayed from the D-3Y start as a fixed backfill admission test; optional strategy pool overlay is paper-only shadow validation'},'score_normalization':'kr_asset_percentile_rank','retire_pct':args.retire_pct,'min_age_days':args.min_age_days,'ranking_min_age_days':args.min_age_days,'evolve_every_days':args.evolve_every_days,'parent_selection_policy':{'policy':'mixed_parent_pool_v1','roles':['high_performance_mature','robust_mid_pack','diversity_underrepresented_style','random_immigrant','champion_clone'],'young_fund_guard':'30-60d funds remain ranking-eligible but cannot dominate parent selection; champion clones require age>=60'},'champion_challenger_policy':{'min_age_days':max(60,args.champion_min_age_days),'rank_cutoff':args.champion_rank_cutoff,'max_challengers_per_evolution':args.champion_challengers},'style_diversity_policy':{'min_survivors_per_style':'2 when active fund count supports at least two per archetype, otherwise 1','retirement_guard':'bottom-ranked funds are skipped when their style is at or below the survivor floor','debut_policy':'new children reseed underrepresented styles before cloning dominant styles'},'ranking_policy':{'season_id':args.season_id,'min_age_days':args.min_age_days,'score':'longevity_adjusted_quality_score','recent_return_cap_pct':25,'survival_bonus_requires':'age>=60/90 with acceptable drawdown and non-bad returns; paper trade events/day is risk context only','effect':'funds younger than min_age_days are probationary for registry/evaluator/consensus ranking; eligible funds rank by longevity-adjusted quality, not raw recent return'},'recommendation_eligibility_policy':{'season_id':args.season_id,'requires_replay_complete_through_end_date':True,'replay_required_end_date':replay_required_end_date,'requires_daily_market_context_coverage':'price_fx_index_issue','context_complete_through_end_date':context_complete_through_end,'recommendation_asof_date':recommendation_asof_date,'context_asof_date':context_asof_date,'context_lag_days':context_lag_days,'context_lag_policy':context_lag_policy,'context_lag_allowed':context_lag_allowed,'recommendation_eligible':recommendation_eligible,'market':'KR','us_broad_market_status':'pending_placeholder_disabled','start_date':start_date.isoformat(),'initial_capital':args.initial_capital,'effect':'fund outputs may influence recommendations only after KR replay is complete and daily_market_context is complete through the recommendation date, or during current-day/intraday replay uses the latest complete trading-day context without fabricating current-day context'},'retirement_policy':'mark_to_market_daily_retire_every_5_trading_days_after_min_age_days_bottom_retire_pct_by_longevity_adjusted_quality_with_style_diversity_guard_and_long_lived_stable_grace_then_new_debut_plus_mixed_parent_pool_with_style_diversity_random_immigrants_and_age60_champion_clone_challengers; paper_trade_events_per_day is retained as execution/risk context, not quality penalty','currency_model':{'base_currency':'KRW','us_assets_marked_to_krw':False,'fx_symbol':'KRW=X','fx_source':(fx_series.get('latest') or {}).get('source'),'latest_usdkrw':(fx_series.get('latest') or {}).get('rate'),'latest_fx_date':(fx_series.get('latest') or {}).get('date')},'capacity_model':{'max_daily_participation_pct':args.max_daily_participation_pct,'max_trade_notional_krw':args.max_trade_notional_krw,'max_market_cap_participation_pct':args.max_market_cap_participation_pct,'sizing_policy':'current_equity_performance_adjusted_multiplier_with_legacy_initial_cap_floor','equity_sizing_base_multiplier':args.equity_sizing_base_multiplier,'min_equity_sizing_multiplier':args.min_equity_sizing_multiplier,'max_equity_sizing_multiplier':args.max_equity_sizing_multiplier,'max_fund_equity_multiple_for_sizing':args.max_fund_equity_multiple_for_sizing,'max_daily_buys_per_fund':args.max_daily_buys_per_fund,'min_add_cooldown_days':args.min_add_cooldown_days,'max_pyramid_adds_per_position':args.max_pyramid_adds_per_position,'max_average_down_adds_per_position':args.max_average_down_adds_per_position,'min_signal_decay_hold_days':args.min_signal_decay_hold_days,'rebuy_cooldown_days':args.rebuy_cooldown_days,'invalid_ohlcv_rows_skipped':invalid_ohlcv_skipped_count,'same_day_reentry_policy':'blocked_after_any_same_day_sell','event_momentum_exit_policy':{'both_touched_close_top_pct':args.event_momentum_both_touched_close_top_pct,'satellite_position_pct':args.event_momentum_satellite_position_pct,'scope':'issue_momentum_breakout, issue_watch_validation, volume_surge, 20d breakout/volume, or strong issue labels only','effect':'avoid automatic stop-first pessimism for upper-limit/theme continuation candidates while preserving conservative handling for ordinary positions'},'convex_momentum_policy':{'enabled':True,'scope':'paper_only_aggressive_fund_style','win_multiplier':args.convex_win_multiplier,'loss_multiplier':args.convex_loss_multiplier,'min_bet_multiplier':args.convex_min_bet_multiplier,'max_bet_multiplier':args.convex_max_bet_multiplier,'budget_effect':'applies to next new-position and pyramid budgets within normal liquidity/equity/exposure caps; losses reduce next same-role budget and wins increase it'},'entry_feasibility_policy':{'block_upper_limit_entry':args.block_upper_limit_entry,'momentum_chase_max_close_ret_pct':args.momentum_chase_max_close_ret_pct,'gap_chase_max_open_ret_pct':args.gap_chase_max_open_ret_pct,'gap_chase_max_low_ret_pct':args.gap_chase_max_low_ret_pct,'skipped_entry_count':entry_feasibility_skip_count,'skip_reasons':entry_feasibility_skip_reasons},'policy':'paper buy notional starts from equity/risk/exposure budget, then is capped by daily traded value participation, cached market-cap participation when available, and current-equity performance-adjusted sizing capacity; legacy initial-capital multiple is retained only as a floor for backward compatibility; trade frequency is bounded by paper execution feasibility defaults and retained as risk context'},'cost_model':{'kr_commission_bps':args.kr_commission_bps,'kr_sell_tax_bps':args.kr_sell_tax_bps,'us_commission_bps':args.us_commission_bps,'us_sell_fee_bps':args.us_sell_fee_bps,'us_gain_tax_pct':args.us_gain_tax_pct,'us_gain_tax_note':'US broad-market fund replay disabled/pending in this phase','exit_price_logic':'daily high/low target/stop; stop first if both touched except event_momentum positions, which use close-position confirmation before hold/target/stop; signal decay exits at close','quantity_logic':'integer shares only; cash/equity/notional/costs floored to 100 KRW unit','position_management':'cash/exposure-bounded repeated averaging-down and pyramiding inside each fund seed; new entries use entry-plan fill modeling; defensive/dividend/financial_safety funds wait for target_buy_price intraday low touch; exits require at least one overnight hold after entry_date; entry_date is not reset by adds; target scale-out max once; trailing stop for trend/breakout/volume/quality/garp funds; event_momentum positions may carry strong both-touched limit-up/theme bars with tight trailing stops','score_normalization':'raw style score converted to percentile within KR asset bucket before fund selection','entry_execution_model':{'policy':'paper_entry_plan_intraday_low_touch_no_orders','defensive_dividend_financial_safety':'wait for target_buy_price; buy only when daily low touches it','balanced_mean_reversion_value':'wait for target buy or close inside acceptable entry zone','momentum_styles':'allow close fill if pullback zone does not touch, but record entry plan'} },'summary':{'top_fund':next((f for f in standings if f.get('ranking_eligible')), standings[0] if standings else None),'bottom_fund':standings[-1] if standings else None,'duplicate_group_count':len(duplicate_fund_groups),'duplicate_shadow_count':sum(max(0, len(g.get('fund_ids') or [])-1) for g in duplicate_fund_groups),'ranking_eligible_count':sum(1 for f in standings if f.get('ranking_eligible')),'probation_count':sum(1 for f in standings if not f.get('ranking_eligible')),'avg_return_pct':round(sum((x.get('return_pct') or 0) for x in standings)/len(standings),2) if standings else None,'trade_count':len(trades),'evolution_events':len(evol),'retired_count':sum(len(x.get('retired') or []) for x in evol),'debut_count':sum(len(x.get('debuted') or []) for x in evol),'champion_challenger_count':sum(len(x.get('champion_challengers') or []) for x in evol),'recommendation_eligible':recommendation_eligible,'season_id':args.season_id,'archived_reference_count':len(archived_reference.get('funds') or []),'archived_champion_count':len(archived_reference.get('champions') or [])},'standings':standings,'daily':daily[-260:],'evolution_events':evol[-50:],'trades':trades[-500:],'warnings':warnings,'next_actions':['Promote top KR replay archetypes into strategy/router candidates after repeated complete-context runs.']}
    packet['capacity_model']['event_momentum_exit_policy']={
        'scope':'all paper-fund styles',
        'effect':'strict stop-first whenever a daily bar touches both stop and target',
    }
    packet['cost_model'].update({
        'exit_price_logic':'standing target/stop orders use daily high/low; stop first whenever both touch; D close signal-decay exits at D+1 open',
        'position_management':'cash/exposure-bounded adds use prior completed-bar signals and next-session open; exits require at least one overnight hold; target scale-out remains bounded',
        'entry_execution_model':{
            'policy':'completed_signal_bar_then_next_session_execution_no_orders',
            'signal_clock':'D completed bar signal may execute only on D+1 or later',
            'limit_styles':'limit price is fixed from D close; D+1 open price improvement or D+1 low touch may fill',
            'momentum_styles':'D+1 open fill only when no planned pullback limit fill occurs; D+1 close is never an entry price',
            'rebalance_adds':'D close trigger with D+1 open execution',
        },
    })
    packet['execution_integrity']=execution_integrity
    packet['point_in_time_integrity']=point_in_time_integrity
    packet['fundamental_factor_model'].update({
        'enabled':False,
        'available_symbol_count':0,
        'coverage_pct':0.0,
        'source':'latest snapshot deliberately disabled in historical replay',
        'description':'Latest financial and valuation snapshots are excluded until dated point-in-time lookup is implemented.',
    })
    packet['issue_context_model'].update({
        'source':'latest next-trade issue context deliberately disabled in historical replay',
        'run_at':latest_issue_context.get('run_at'),
        'score_adjustment_policy':'disabled for historical replay to prevent current-context leakage',
    })
    attach_contract(packet,'paper_fund_price_replay_agent',status='degraded' if warnings else 'ok',outputs={'fund_count':len(active),'trading_days':len(dates)},metrics=packet['summary'],warnings=warnings,next_actions=packet['next_actions'])
    write_json_and_static(Path(args.output), packet)
    try:
        save_latest_artifact(Path(args.output).name.removesuffix('.json'), packet, artifact_path=args.output, status='degraded' if warnings else 'ok', summary=str(packet.get('summary') or '')[:1000])
    except Exception as exc:
        print(json.dumps({'event':'artifact_metadata_save_failed','agent':'paper_fund_price_replay_agent','error':str(exc)}, ensure_ascii=False), file=sys.stderr)
    print(json.dumps(packet,ensure_ascii=False,indent=2))
if __name__=='__main__': main()
