import copy
import json
import unittest
from pathlib import Path
from terminal import acquisition, service, query, analysis_store
from terminal.producer import produce
from tests_terminal.fixtures import NOW, produced, verified_policy
from tests_terminal.test_prices import quote_fixture
from tests_terminal.support import temporary


class PriceReference(unittest.TestCase):
    def setUp(self):
        self.tmp = temporary(); self.addCleanup(self.tmp.cleanup)
        self.a, self.r = Path(self.tmp.name)/'a.db', Path(self.tmp.name)/'r.db'
        self.p, self.manifest, self.response = quote_fixture()
        self.response['chart']['result'][0]['meta']['longName'] = '합성 반도체 기업'
        service.initialize(self.a, self.r, self.p)

    def run_cycle(self, run='reference', now=NOW, mutate=None, response=None):
        bundle = acquisition.collect(self.a, self.manifest, run, policy=self.p, clock=lambda:now,
            fetcher=lambda *_: {'status':200,'body':json.dumps(response or self.response).encode()})
        if mutate: mutate(bundle)
        raw = produce(bundle)
        result = service.cycle(self.a, self.r, raw, policy=self.p, as_of=now, isolated=True)
        return result, query.scope(self.r, 'recommendations', now), raw

    def test_actual_collection_to_stored_reread_query_price_and_undefined_levels(self):
        result, group, raw = self.run_cycle()
        r = group['records'][0]; p = r['price_reference']
        self.assertEqual((p['name'], p['symbol'], p['analysis_price'], p['currency'], p['unit']),
                         ('합성 반도체 기업','SYNTH',111,'KRW','price_per_share'))
        self.assertEqual(p['analysis_price'], raw['records'][1]['technical']['last'])
        self.assertEqual(p['trading_day'],'2026-09-08')
        self.assertEqual(p['provider_at'],'2026-09-08T00:00:00+00:00')
        self.assertEqual(p['session_close_at'],'2026-09-08T06:30:00+00:00')
        self.assertEqual(p['analysis_completed_at'],NOW)
        self.assertNotEqual(p['provider_at'],p['analysis_completed_at'])
        self.assertIsNone(p['target_price']); self.assertIsNone(p['stop_price'])
        self.assertEqual(p['levels_reason'],'strategy_price_levels_undefined')
        saved = analysis_store.candidate(self.a, result['receipts'][0]['candidate_id'])
        self.assertEqual(saved['records'][0]['price_reference'],p)
        self.assertEqual(query.evidence(self.r,r['record_id'],NOW)['price_reference'],p)
        self.assertTrue(all(x['reused'] for x in self.run_cycle()[0]['receipts']))

    def test_recollection_preserves_analysis_price_and_original_analysis_clocks(self):
        _, first, _ = self.run_cycle()
        _, again, _ = self.run_cycle('recollected','2026-09-09T04:05:00Z')
        self.assertEqual(first['records'][0]['price_reference'],again['records'][0]['price_reference'])
        self.assertEqual(again['records'][0]['analysis_completed_at'],NOW)

    def test_eod_without_delay_keeps_bar_label_close_collection_and_basis_separate(self):
        from tests_terminal.test_autonomy import setup_policy, loader, NOW as eod_now
        p,m,response=setup_policy()
        a,r=Path(self.tmp.name)/'eod-a.db',Path(self.tmp.name)/'eod-r.db'
        service.initialize(a,r,p)
        raw=produce(acquisition.collect(a,m,'eod-reference',policy=p,clock=lambda:eod_now,calendar_loader=loader,
            fetcher=lambda *_:{'status':200,'body':json.dumps(response).encode()}))
        service.cycle(a,r,raw,policy=p,as_of=eod_now,isolated=True)
        ref=query.scope(r,'recommendations',eod_now)['records'][0]['price_reference']
        self.assertEqual(ref['analysis_price'],120)
        self.assertEqual(ref['price_basis'],'yahoo_chart_close')
        self.assertEqual(ref['trading_day'],'2026-09-09')
        self.assertEqual(ref['provider_at'],'2026-09-09T00:00:00+00:00')
        self.assertEqual(ref['session_close_at'],'2026-09-09T06:30:00+00:00')
        self.assertEqual(ref['collected_at'],eod_now)

    def test_undefined_levels_ignore_untrusted_target_and_stop(self):
        _,_,raw = self.run_cycle()
        raw['run_id']='forged-levels'
        for r in raw['records']:
            r['stage_execution_id'] = raw['run_id']+(':'+('technical' if r['scope']=='recommendations' else 'gainers'))
            r.update(target_price=999999,stop_price=1,price_reference={'analysis_price':999})
        service.cycle(self.a,self.r,raw,policy=self.p,as_of=NOW,isolated=True)
        p=query.scope(self.r,'recommendations',NOW)['records'][0]['price_reference']
        self.assertEqual(p['analysis_price'],111)
        self.assertIsNone(p['target_price']);self.assertIsNone(p['stop_price'])

    def test_file_input_date_precision_has_no_fabricated_provider_time(self):
        policy=verified_policy(service.load_policy());raw=produced()
        a,r=Path(self.tmp.name)/'file-a.db',Path(self.tmp.name)/'file-r.db'
        service.initialize(a,r,policy)
        service.cycle(a,r,raw,policy=policy,as_of=NOW,isolated=True)
        p=query.scope(r,'recommendations',NOW)['records'][0]['price_reference']
        self.assertEqual(p['trading_day'],'2026-09-08');self.assertEqual(p['precision'],'date')
        self.assertIsNone(p['provider_at']);self.assertIsNone(p['session_close_at'])

    def test_untrusted_currency_unit_and_stale_file_inputs_are_not_recommendations(self):
        for field,value in [('currency','USD'),('unit','total_value'),('trading_day','2026-09-07'),('timezone','America/New_York')]:
            with self.subTest(field=field):
                _,group,_=self.run_cycle(field,mutate=lambda b:next(s for s in b['sources'] if s['kind']=='daily_bar').update({field:value}))
                self.assertIsNone(group['current'])
                self.assertEqual(group['last_attempt']['outcome'],'excluded')
                self.assertNotEqual(group['last_attempt']['outcome'],'zero')

    def test_normal_hold_zero_and_missing_price_are_different(self):
        response=copy.deepcopy(self.response)
        response['chart']['result'][0]['indicators']['quote'][0]['close']=[110,109,108,107,106,105,104]
        _,group,_=self.run_cycle('normal-hold',response=response)
        self.assertEqual(group['state'],'zero');self.assertEqual(group['records'],[])
        _,group,_=self.run_cycle('missing-price',mutate=lambda b:next(s for s in b['sources'] if s['kind']=='daily_bar')['raw'].update(observations=[]))
        self.assertEqual(group['last_attempt']['outcome'],'excluded')
        self.assertEqual(group['state'],'last_good')

    def test_expiry_does_not_change_original_price_or_make_it_current(self):
        _,group,_=self.run_cycle()
        expired=query.scope(self.r,'recommendations','2026-09-10T07:00:00Z')
        self.assertEqual(expired['records'][0]['current_validity'],'expired')
        self.assertEqual(expired['records'][0]['price_reference'],group['records'][0]['price_reference'])

if __name__=='__main__': unittest.main()
