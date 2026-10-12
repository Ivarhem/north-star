"""Pure P1 paper capital risk. Research eligibility is not order authority."""
from decimal import Decimal,InvalidOperation,ROUND_HALF_UP
from .domain import instant


def decimal(value):
    if isinstance(value,bool):raise ValueError('numeric_contract')
    try:d=Decimal(str(value))
    except InvalidOperation:raise ValueError('numeric_contract') from None
    if not d.is_finite():raise ValueError('numeric_contract')
    return d


def money(value):return str(decimal(value).quantize(Decimal('.000001'),rounding=ROUND_HALF_UP))


def validate(d):
    required=('evaluation_id','declared_at','start_at','end_at','strategy_version','research_policy','currency','symbol','market',
              'initial_cash','max_exposure','max_loss','max_position_shares','max_orders','fee_buy','fee_sell','slippage_bps',
              'max_fill_shares','volume_fraction','order_ttl_seconds','valuation_times','benchmark','cost_version','fill_version',
              'cost_method','rounding','exit_rule','transfer_policy')
    if any(k not in d for k in required):raise ValueError('declaration_incomplete')
    if d.get('mode')!='paper' or d.get('synthetic') is not True:raise ValueError('isolated_paper_only')
    if d['cost_method']!='weighted_average_including_buy_fees' or d['rounding']!='six_decimals_half_up':raise ValueError('accounting_policy_unknown')
    if d['exit_rule']!='explicit_reduce_only' or d['transfer_policy']!='synthetic_deposits_only':raise ValueError('transition_policy_unknown')
    if not instant(d['declared_at'])<=instant(d['start_at'])<instant(d['end_at']):raise ValueError('evaluation_time_order')
    for k in ('initial_cash','max_exposure','max_loss'):
        if decimal(d[k])<=0:raise ValueError('risk_limits_missing')
    for k in ('fee_buy','fee_sell','slippage_bps'):
        if decimal(d[k])<0:raise ValueError('cost_policy_invalid')
    if decimal(d['slippage_bps'])>=10000:raise ValueError('slippage_policy_invalid')
    for k in ('max_position_shares','max_orders','max_fill_shares','order_ttl_seconds'):
        if type(d[k]) is not int or not 0<d[k]<=(604800 if k=='order_ttl_seconds' else 100000):raise ValueError('quantity_policy_invalid')
    if d['max_orders']>100 or not 0<decimal(d['volume_fraction'])<=1:raise ValueError('simulation_bound')
    times=d['valuation_times']
    if not isinstance(times,list) or not 1<=len(times)<=100 or times!=sorted(set(times),key=instant):raise ValueError('valuation_schedule_invalid')
    if any(not instant(d['start_at'])<instant(t)<=instant(d['end_at']) for t in times):raise ValueError('valuation_time_order')
    if d['benchmark']!='same_asset_buy_hold_before_fees':raise ValueError('benchmark_unknown')
    if any(not isinstance(d[k],str) or not d[k].strip() for k in ('evaluation_id','strategy_version','currency','symbol','market','cost_version','fill_version')):raise ValueError('declaration_identity_missing')


def reservation(o,d):
    return decimal(money(o['reference_price']))*o['remaining']+decimal(money(d['fee_buy'])) if o['side']=='buy' and o['status'] in ('open','partial','unknown','unfilled') else Decimal(0)


def reserved(state,exclude=None):return sum((reservation(o,state['declaration']) for o in state['orders'] if o['intent_id']!=exclude),Decimal(0))


def assess(state,side,quantity,price,*,exclude=None):
    # Admission uses the same fixed unit price/fee as the persisted intent/fill.
    d=state['declaration'];reasons=[];price=decimal(money(price))
    if type(quantity) is not int or quantity<=0 or side not in ('buy','sell'):return ['order_shape_invalid']
    if price<=0:return ['price_invalid']
    if side=='sell':
        held=sum(o['remaining'] for o in state['orders'] if o['intent_id']!=exclude and o['side']=='sell' and o['status'] in ('open','partial','unknown','unfilled'))
        return ['oversell'] if quantity>state['quantity']-held else []
    if state['stopped']:reasons.append('risk_increase_stopped')
    other=reserved(state,exclude)
    if decimal(state['cash'])-other<price*quantity+decimal(money(d['fee_buy'])):reasons.append('cash_or_reservation_limit')
    pending=sum(o['remaining'] for o in state['orders'] if o['intent_id']!=exclude and o['side']=='buy' and o['status'] in ('open','partial','unknown','unfilled'))
    if state['quantity']+pending+quantity>d['max_position_shares']:reasons.append('position_limit')
    if price*(state['quantity']+quantity)+other>decimal(d['max_exposure']):reasons.append('exposure_limit')
    pnl=decimal(state['cash'])+price*state['quantity']-decimal(d['initial_cash'])-decimal(state['deposits'])
    if pnl<=-decimal(d['max_loss']):reasons.append('loss_limit')
    return reasons
