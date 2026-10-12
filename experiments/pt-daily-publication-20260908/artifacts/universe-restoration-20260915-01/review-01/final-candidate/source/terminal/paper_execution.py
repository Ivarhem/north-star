"""Pure simulated fills on subsequent verified EOD points, never broker execution."""
from decimal import Decimal,ROUND_FLOOR
from .paper_risk import decimal,money,assess,reserved,reservation
from .domain import instant,identity


def fill(state,order,points,as_of):
    d=state['declaration']
    used={x['ended_at'] for x in order['fills']}
    possible=[p for p in points if instant(order['intent_at'])<instant(p['ended_at'])<=instant(as_of)
              and instant(p['collected_at'])<=instant(as_of) and p['ended_at'] not in used
              and instant(p['ended_at'])<=instant(order['expires_at'])]
    possible.sort(key=lambda p:(instant(p['ended_at']),p['id']))
    if not possible:return {'state':'unknown','reason':'subsequent_completed_price_missing'}
    point=possible[0]
    if any(p['ended_at']==point['ended_at'] and p['price']!=point['price'] for p in possible):return {'state':'unknown','reason':'conflicting_price'}
    slip=decimal(d['slippage_bps'])/10000
    # Fix stored terms BEFORE capacity/risk checks, not just when serializing.
    price=decimal(money(decimal(point['price'])*(1+slip if order['side']=='buy' else 1-slip)))
    fee=decimal(money(d['fee_buy'] if order['side']=='buy' else d['fee_sell']))
    if price<=0:return {'state':'unfilled','reason':'price_invalid'}
    volume=point.get('volume')
    if volume is None:return {'state':'unknown','reason':'volume_unknown'}
    volume_cap=int((decimal(volume)*decimal(d['volume_fraction'])).to_integral_value(rounding=ROUND_FLOOR))
    volume_cap=max(0,volume_cap-sum(f['quantity'] for o in state['orders'] for f in o['fills'] if f['ended_at']==point['ended_at']))
    qty=min(order['remaining'],d['max_fill_shares'],volume_cap)
    if order['side']=='buy':
        # Price gaps must fit the original reserved budget AND current risk.
        budget=min(reservation(order,d),decimal(state['cash'])-reserved(state,order['intent_id']))
        qty=min(qty,max(0,int(((budget-fee)/price).to_integral_value(rounding=ROUND_FLOOR))))
    while qty>0 and assess(state,order['side'],qty,price,exclude=order['intent_id']):qty-=1
    if qty<=0:return {'state':'unfilled','reason':'fill_capacity_or_risk_limit'}
    if order['side']=='sell' and price*qty<fee:return {'state':'unfilled','reason':'proceeds_below_fee'}
    body={'intent_id':order['intent_id'],'side':order['side'],'quantity':qty,'price':money(price),'fee':money(fee),
          'ended_at':point['ended_at'],'known_at':point['collected_at'],'recorded_as_of':as_of,'point':point,
          'assumption':'subsequent_completed_close_reference_not_actual_execution'}
    return {'state':'filled' if qty==order['remaining'] else 'partial','reason':'simulated_fill','fill':dict(body,fill_id=identity(body))}
