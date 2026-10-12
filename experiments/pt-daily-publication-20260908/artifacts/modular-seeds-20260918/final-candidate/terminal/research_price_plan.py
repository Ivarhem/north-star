"""Explanation-only close-price scenario. Never used by selection or orders."""
import math
from datetime import timedelta
from decimal import Decimal, ROUND_HALF_UP, InvalidOperation, localcontext
from zoneinfo import ZoneInfo
from .domain import identity, instant
from .policy import source_validity
from .price_observations import observation_time

VERSION = 'research-close-low20-2r-v1'
RULE = {'version':VERSION,'lookback_sessions':20,'reward_risk_multiple':2,
        'observation_sessions':20,'observation_basis':'completed_close',
        'target_comparison':'>=','stop_comparison':'<=',
        'rounding':'six_decimals_half_up','purpose':'research_not_execution'}
KIS_VERSION = 'research-close-low20-2r-kis-adjusted-v1'
KIS_COMPARISON = 'kis-provider-adjusted-same-response-v1'
KIS_LIMITATION = ('Provider-adjusted closes from one verified response only. Corporate-action coverage, '
                  'dividend treatment, adjustment algorithm/delay and tradable-price equivalence remain unknown.')


def build(record, policy, as_of):
    """Only normalized original sources and the verified evaluation calendar enter."""
    result={'version':VERSION,'policy_hash':identity(RULE),'policy':RULE.copy(),
            'state':'unavailable','reason':None,'P':None,'S':None,'R':None,'T':None,
            'analysis_id':record['analysis_id'],'record_id':record['record_id'],
            'analysis_completed_at':record['analysis_completed_at'],'basis_at':record['analysis_completed_at'],
            'generated_at':None,'future_evaluation':{'state':'not_started','sessions':20,
                'start':'first_20_sessions_after_basis_day_and_first_binding',
                'start_contract_version':'after_first_binding_v1',
                'trading_day_comparison':'>','session_close_comparison':'>',
                'not_before_at':None,
                'basis':'completed_close_not_intraday_touch_or_fill','target_comparison':'>=','stop_comparison':'<='}}
    def unavailable(reason): return dict(result,reason=reason)
    try:
        prices=[s for s in record['sources'] if s.get('kind') in ('daily_bar','intraday_price')]
        if len(prices)!=1 or prices[0]['kind']!='daily_bar':return unavailable('daily_close_source_required')
        s=prices[0];raw=s['raw'];contract=policy.get('price_contracts',{}).get(s.get('provider'),{})
        if s.get('provider')=='kis_daily' and s.get('price_basis')=='kis_adjusted_close':
            rule=dict(RULE,version=KIS_VERSION,comparison_contract=KIS_COMPARISON)
            result.update(version=KIS_VERSION,policy=rule,policy_hash=identity(rule))
        result.update(source_id=s['source_id'],raw_hash=s.get('raw_hash'),source_ref=s['source_ref'],
            provider=s.get('provider'),symbol=s.get('symbol'),market=s.get('market'),exchange=s.get('exchange'),
            timezone=s.get('timezone'),currency=s.get('currency'),unit=s.get('unit'),price_basis=s.get('price_basis'),
            collected_at=s.get('collected_at'),provider_at=s.get('provider_at'),precision=s.get('precision'),
            basis_trading_day=s.get('trading_day'),price_contract_version=contract.get('version'),
            price_contract_hash=identity(contract),input_snapshot_hash=identity({'source_id':s['source_id'],'raw_hash':s.get('raw_hash')}))
        if not isinstance(raw,dict) or s.get('raw_hash')!=identity(raw) or s.get('integrity_error'):
            return unavailable('source_hash_mismatch')
        if s.get('precision') not in ('date','timestamp'):
            return unavailable('research_precision_unknown')
        if not s.get('price_basis') or s['price_basis']!=contract.get('price_basis') or contract.get('usage')!='eod_research':
            return unavailable('research_price_basis_unverified')
        cutoff=instant(record['analysis_completed_at'])
        if cutoff>instant(as_of):return unavailable('future_analysis')
        if not s.get('collected_at') or instant(s['collected_at'])>cutoff:return unavailable('research_collection_after_analysis')
        validity=source_validity(s,policy,record['analysis_completed_at'])
        if validity['state']!='fresh':return unavailable(validity['reason'])
        calendar=policy.get('calendars',{}).get(s['exchange'],{})
        sessions=calendar.get('sessions',[])
        grace=contract.get('confirmation_grace_seconds')
        if type(grace) is not int or grace<0:return unavailable('eod_grace_policy_missing')
        completed=[row for row in sessions if instant(row['close'])+timedelta(seconds=grace)<=cutoff]
        if len(completed)<20:return unavailable('research_calendar_history_insufficient')
        expected=completed[-20:];by_day={x['trading_day']:x for x in sessions}
        result.update(calendar_version=calendar.get('version'),calendar_source_ref=calendar.get('source_ref'),
            calendar_evidence_hash=policy.get('calendar_evidence_hash'),session_window_hash=identity(expected),
            expected_trading_days=[x['trading_day'] for x in expected])
        rows=raw.get('observations')
        if not isinstance(rows,list) or len(rows)<20:return unavailable('research_history_insufficient')
        if len(rows)>64:return unavailable('research_history_limit')
        days=[];values=[];times=[]
        for row in rows:
            day=row['trading_day'];at=observation_time(s,row);session=by_day.get(day)
            if not session:return unavailable('research_session_missing')
            if instant(session['close'])+timedelta(seconds=grace)>cutoff or at>cutoff:
                return unavailable('research_session_incomplete_or_future')
            if at.astimezone(ZoneInfo(s['timezone'])).date().isoformat()!=day:return unavailable('bar_timestamp_day_conflict')
            if row.get('session_close_at') and instant(row['session_close_at'])!=instant(session['close']):return unavailable('session_close_conflict')
            if any(k in row and row[k]!=s.get(k) for k in ('currency','unit','price_basis')):
                return unavailable('research_price_basis_conflict')
            value=row['close']
            if type(value) not in (int,float) or not math.isfinite(value) or value<=0:return unavailable('price_quality_invalid')
            days.append(day);times.append(at);values.append(Decimal(str(value)))
        if len(set(days))!=len(days) or any(a>=b for a,b in zip(days,days[1:])) or any(a>=b for a,b in zip(times,times[1:])):
            return unavailable('research_duplicate_or_reversed_days')
        if days[-20:]!=result['expected_trading_days'] or days[-1]!=s['trading_day']:
            return unavailable('research_expected_session_missing')
        if raw.get('comparison_incompatible'):
            return unavailable('research_corporate_action_incomparable')
        if s.get('provider')=='kis_daily':
            if s.get('price_basis')!='kis_adjusted_close':
                return unavailable('research_corporate_action_unverified')
            from . import kis_prices
            # Replays exact request/body/normalization, including mode, ownership,
            # completed sessions and dynamic registry authority. No action flag
            # or absence of events is interpreted as full comparability.
            if not raw.get('request',{}).get('request_at') or not kis_prices.verify_source(s,policy):
                return unavailable('research_adjusted_response_unverified')
            req=raw['request']
            mode='FID_ORG_ADJ_PRC' if s['market']=='KR' else 'MODP'
            expected='0' if s['market']=='KR' else '1'
            if req['params'].get(mode)!=expected:
                return unavailable('research_adjusted_response_unverified')
            result['comparison']={'version':KIS_COMPARISON,'basis':'provider_adjusted_same_response',
                'normalization_version':kis_prices.VERSION,'request_hash':identity(req),
                'body_sha256':raw['provider_body_sha256'],'response_hash':raw['provider_response_hash'],
                'request_mode':{mode:expected},'source_id':s['source_id'],'raw_hash':s['raw_hash'],
                'window_hash':identity(rows[-20:]),'corporate_action_comparability':'unknown',
                'limitation':KIS_LIMITATION}
        else:
            # Yahoo's existing known split protection is unchanged.
            data=raw.get('provider_response',{}).get('chart',{}).get('result',[{}])[0]
            splits=data.get('events',{}).get('splits',{})
            start=instant(by_day[days[-20:][0]].get('open') or rows[-20]['at']).timestamp()
            if any(start<=float(e.get('date',key))<=cutoff.timestamp() for key,e in splits.items()):
                return unavailable('research_corporate_action_incomparable')
        with localcontext() as ctx:
            ctx.prec=340
            p=values[-1];low=min(values[-20:]);risk=p-low;target=p+2*risk
            if risk<=0:return unavailable('research_zero_risk_distance')
            rounded=[v.quantize(Decimal('.000001'),rounding=ROUND_HALF_UP) for v in (p,low,target)]
            displayed=[float(v) for v in rounded]
            if (not (0<rounded[1]<rounded[0]<rounded[2]) or not all(math.isfinite(v) for v in displayed)
                    or not (0<displayed[1]<displayed[0]<displayed[2])):
                return unavailable('research_rounding_relation_invalid')
        result.update(state='calculated',reason='close_low20_2r',P=float(p),S=float(rounded[1]),R=float(risk),T=float(rounded[2]),
            exact={'P':str(p),'S':str(low),'R':str(risk),'T':str(target)},display={'P':str(rounded[0]),'S':str(rounded[1]),'T':str(rounded[2])},
            input_trading_day_start=days[-20],input_trading_day_end=days[-1],input_count=20,
            input_window_hash=identity(rows[-20:]),calculation='S=min(last20 completed closes); R=P-S; T=P+2R',
            limitation='Initial research policy, not validated optimality, valuation, prediction or order price.')
        return result
    except (ValueError,TypeError,KeyError,IndexError,AttributeError,OverflowError,InvalidOperation):
        return unavailable('research_input_malformed')


def link(record, plan):
    """Copy the persisted scenario into display fields; no consumer recalculation."""
    record['research_price_plan']=plan
    ref=record.get('price_reference')
    if ref is not None:
        ref.update(target_price=plan['T'],stop_price=plan['S'],levels_state=plan['state'],
                   levels_reason=plan['reason'],levels_policy_version=plan['version'],
                   levels_calculated_at=plan.get('generated_at') if plan['state']=='calculated' else None,research_plan_id=plan.get('plan_id'))
