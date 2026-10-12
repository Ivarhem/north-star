"""Stored six-decimal execution terms must be the terms admitted by risk."""
import unittest
from decimal import Decimal
from unittest.mock import patch
from terminal import paper_risk as risk,paper_execution as execution,paper_portfolio as portfolio,service
from tests_terminal.paper_simulation_fixture import SimulationFixture
from tests_terminal.support import temporary


def fixture():
    d={'initial_cash':'1.000004','max_exposure':'10','max_loss':'10','max_position_shares':100,
       'fee_buy':'0','fee_sell':'0','slippage_bps':'0','max_fill_shares':3,'volume_fraction':'1'}
    o={'intent_id':'rounding','intent_at':'2026-01-03T12:00:00Z','side':'buy','remaining':4,
       'reference_price':'.250001','expires_at':'2026-01-03T20:00:00Z','status':'open','fills':[]}
    s={'declaration':d,'orders':[o],'cash':'1.000004','quantity':0,'cost_basis':'0','realized':'0',
       'fees':'0','deposits':'0','stopped':False}
    p={'id':'synthetic','ended_at':'2026-01-03T16:00:00Z','collected_at':'2026-01-03T16:00:01Z',
       'price':'.3333346','volume':100}
    return s,o,p


class PaperRounding(unittest.TestCase):
    def setUp(self):
        network=patch('urllib.request.urlopen',side_effect=AssertionError('offline only'))
        network.start();self.addCleanup(network.stop)

    def fill(self,s,o,p):return execution.fill(s,o,[p],'2026-01-03T16:00:02Z')

    def test_operator_cash_reproduction_uses_stored_price(self):
        s,o,p=fixture();self.assertEqual(risk.reserved(s),Decimal('1.000004'))
        result=self.fill(s,o,p);f=result['fill']
        self.assertEqual(f['quantity'],2);self.assertEqual(f['price'],'0.333335')
        self.assertLessEqual(Decimal(f['price'])*f['quantity']+Decimal(f['fee']),Decimal(s['cash']))
        portfolio.apply_fill(s,f);self.assertEqual(s['cash'],'0.333334');self.assertEqual(s['cost_basis'],'0.666670')

    def test_order_risk_and_reservation_use_rounded_reference_and_fee(self):
        s,o,p=fixture();s['orders']=[];s['cash']='1.000005';s['declaration']['fee_buy']='.0000005'
        self.assertIn('cash_or_reservation_limit',risk.assess(s,'buy',3,'.3333346'))
        o.update(reference_price='.3333346',remaining=3)
        self.assertEqual(risk.reservation(o,s['declaration']),Decimal('1.000006'))
        s['cash']='1.000006';self.assertEqual(risk.assess(s,'buy',3,'.3333346'),[])
        s['declaration']['max_exposure']='1.000004'
        self.assertIn('exposure_limit',risk.assess(s,'buy',3,'.3333346'))

    def test_zero_after_rounding_is_rejected_before_division(self):
        for price in ('0','.00000049','-.0000001'):
            with self.subTest(price=price):
                s,o,p=fixture();p['price']=price
                self.assertEqual(risk.assess(s,'buy',1,price),['price_invalid'])
                self.assertNotIn('fill',self.fill(s,o,p))
        s,o,p=fixture();p['price']='.0000005'
        self.assertEqual(self.fill(s,o,p)['fill']['price'],'0.000001')

    def test_fee_rounding_both_sides_matches_stored_accounting(self):
        for raw_fee in ('.00000049','.0000005','.0000015'):
            for side in ('buy','sell'):
                with self.subTest(fee=raw_fee,side=side):
                    s,o,p=fixture();s['declaration']['fee_'+side]=raw_fee
                    o.update(side=side,remaining=1,reference_price='1');p['price']='.5000005'
                    if side=='sell':s.update(quantity=1,cost_basis='.25')
                    before=Decimal(s['cash']);f=self.fill(s,o,p)['fill']
                    self.assertEqual(f['price'],'0.500001');self.assertEqual(f['fee'],risk.money(raw_fee))
                    expected=before+(1 if side=='sell' else -1)*Decimal(f['price'])-Decimal(f['fee'])
                    portfolio.apply_fill(s,f);self.assertEqual(Decimal(s['cash']),expected)
                    self.assertEqual(s['fees'],risk.money(raw_fee))

    def test_rounded_fee_blocks_overspend_and_proceeds_below_fee(self):
        s,o,p=fixture();s['cash']='0.500000';o.update(remaining=1,reference_price='.5')
        p['price']='.5';s['declaration']['fee_buy']='.0000005'
        self.assertNotIn('fill',self.fill(s,o,p))
        s,o,p=fixture();s.update(quantity=1,cost_basis='0');o.update(side='sell',remaining=1)
        p['price']='.00000149';s['declaration']['fee_sell']='.0000015'
        result=self.fill(s,o,p);self.assertEqual(result['reason'],'proceeds_below_fee');self.assertNotIn('fill',result)

    def test_slippage_is_applied_before_price_is_fixed(self):
        for side,expected in (('buy','0.550001'),('sell','0.450000')):
            s,o,p=fixture();o.update(side=side,remaining=1,reference_price='1');p['price']='.5000005'
            s['declaration']['slippage_bps']='1000';s.update(quantity=1,cost_basis='.25')
            self.assertEqual(self.fill(s,o,p)['fill']['price'],expected)

    def test_service_partial_fill_cancels_unaffordable_remainder_and_replays(self):
        class FractionalFixture(SimulationFixture):
            def source(self,day,price,*args,**kwargs):
                return super().source(day,120.000002 if day==9 else price,*args,**kwargs)
        with temporary() as root:
            f=FractionalFixture(root);f.known[9]=120.000002
            f.declaration.update(initial_cash='480.000008',fee_buy='0',max_fill_shares=3)
            f.declare();oid=f.buy(4);cid=f.source(10,160.0000026)
            doc=f.run('fill','2026-09-10T08:10:00+00:00',intent_id=oid,price_candidate_id=cid)
            order=doc['orders'][0];self.assertEqual(order['fills'][0]['quantity'],2)
            self.assertEqual(order['fills'][0]['price'],'160.000003')
            self.assertEqual(order['status'],'cancelled');self.assertEqual(order['last_reason'],'remaining_reservation_unaffordable')
            self.assertEqual(doc['metrics']['cash'],'160.000002');self.assertEqual(doc['metrics']['reserved'],'0.000000')
            self.assertEqual(f.current(),doc)
            self.assertEqual(service.simulate_paper(f.a,f.r,f.commands[-1],isolated=True),doc)
            self.assertEqual(len(f.current()['orders'][0]['fills']),1)
