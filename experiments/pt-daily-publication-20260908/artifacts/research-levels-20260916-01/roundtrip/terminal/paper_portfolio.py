"""Pure weighted-average paper accounting; six decimal half-up money."""
from decimal import Decimal
from .paper_risk import decimal,money,reserved
from .domain import instant


def apply_fill(state,f):
    quantity=f['quantity'];notional=decimal(f['price'])*quantity;fee=decimal(f['fee'])
    if f['side']=='buy':
        state['cash']=money(decimal(state['cash'])-notional-fee)
        state['cost_basis']=money(decimal(state['cost_basis'])+notional+fee)
        state['quantity']+=quantity
    else:
        allocated=decimal(state['cost_basis']) if quantity==state['quantity'] else decimal(money(decimal(state['cost_basis'])*quantity/state['quantity']))
        state['cash']=money(decimal(state['cash'])+notional-fee)
        state['cost_basis']=money(decimal(state['cost_basis'])-allocated)
        state['quantity']-=quantity
        state['realized']=money(decimal(state['realized'])+notional-fee-allocated)
    state['fees']=money(decimal(state['fees'])+fee)
    assert decimal(state['cash'])>=0 and state['quantity']>=0


def metrics(state,as_of):
    d=state['declaration'];mark=state.get('mark');price=decimal(mark['price']) if mark else None
    if mark and (not mark.get('valuation_valid_until') or instant(mark['valuation_valid_until'])<=instant(as_of)):price=None
    equity=decimal(state['cash'])+price*state['quantity'] if price is not None else None
    pnl=equity-decimal(d['initial_cash'])-decimal(state['deposits']) if equity is not None else None
    # Deposits are supported for conservation, not cash-flow-adjusted return inference.
    net=100*pnl/decimal(d['initial_cash']) if pnl is not None and decimal(state['deposits'])==0 else None
    due=[t for t in d['valuation_times'] if instant(t)<=instant(as_of)]
    observed={m['slot']:m for m in state['marks']}
    missing=[t for t in due if t not in observed]
    drawdown=None
    if due and not missing and decimal(state['deposits'])==0:
        peak=decimal(d['initial_cash']);worst=Decimal(0)
        for t in due:
            value=decimal(observed[t]['equity']);peak=max(peak,value);worst=max(worst,(peak-value)/peak*100)
        drawdown=worst
    benchmark=(price/decimal(state['anchor']['entry_price'])-1)*100 if price is not None else None
    return {'cash':state['cash'],'reserved':money(reserved(state)),'available_cash':money(decimal(state['cash'])-reserved(state)),
            'quantity':state['quantity'],'cost_basis':state['cost_basis'],'realized_pnl':state['realized'],
            'unrealized_pnl':money(price*state['quantity']-decimal(state['cost_basis'])) if price is not None else None,
            'equity':money(equity) if equity is not None else None,'total_pnl':money(pnl) if pnl is not None else None,
            'net_return_pct':money(net) if net is not None else None,'max_drawdown_pct':money(drawdown) if drawdown is not None else None,
            'benchmark_return_pct':money(benchmark) if benchmark is not None else None,
            'fees':state['fees'],'deposits':state['deposits'],'filled_order_count':sum(bool(o['fills']) for o in state['orders']),
            'fill_count':sum(len(o['fills']) for o in state['orders']),'currency':d['currency'],
            'start_at':d['start_at'],'as_of':as_of,'mark_at':mark['ended_at'] if mark else None,
            'missing_valuation_slots':missing,'return_reason':'external_flows_require_separate_return_method' if decimal(state['deposits']) else None,
            'valuation_reason':'current_price_unverified' if price is None else None,
            'drawdown_reason':'valuation_gaps_or_no_samples' if missing or not due else 'external_flows' if decimal(state['deposits']) else None,
            'benchmark_definition':d['benchmark']}
