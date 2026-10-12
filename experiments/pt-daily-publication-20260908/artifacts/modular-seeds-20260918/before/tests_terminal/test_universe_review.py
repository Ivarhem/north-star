"""CR013 review regressions: official oracle and injected product paths only."""
import copy,hashlib,json,re,unittest
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit,parse_qs
from terminal import universe_master as master,universe_store as store,acquisition,service,query,publication
from terminal.domain import identity
from terminal.producer import produce
from terminal.kis_transport import Client
from terminal.news_entities import validate,extract,entities
from terminal.universe_names import build as names
from tests_terminal import test_universe as existing
from tests_terminal.universe_fixture import NOW,zip_rows,kr_line,us_line,quote,fake_master,calendar

E=Path(__file__).resolve().parents[2]/'artifacts/universe-restoration-20260915-01/evidence'

class Review(unittest.TestCase):
    setUp=existing.UniverseCycle.setUp
    collect=existing.UniverseCycle.collect
    publish=existing.UniverseCycle.publish

    def test_official_oracle_full_identity_risk_and_alphanumeric_partition(self):
        import os
        e=Path(os.environ.get('PT_UNIVERSE_REVIEW_EVIDENCE',E));official=e/'official'
        receipts={x['filename']:x for x in json.loads((official/'download-receipt.json').read_text())}
        packet=master.build({m:((official/f[0]).read_bytes(),receipts[f[0]]) for m,f in master.FILES.items()},NOW)
        oracle=json.loads((e/'official-master-oracle-report.json').read_text())
        ids=json.loads((e/'official-master-oracle-identities.json').read_text())
        all_kr=[]
        for market in master.FILES:
            rows=[r for r in packet['rows'] if r['listing_market']==market]
            self.assertEqual(sorted(r['provider_symbol'] for r in rows),sorted(ids['raw'][market]))
            if market not in ('KOSPI','KOSDAQ'):continue
            common=[r for r in rows if r['share_class']=='ordinary']
            self.assertEqual(sorted(r['provider_symbol'] for r in common),sorted(ids['stock_classification'][market]))
            for key in ('management','liquidation','halt','spac'):
                self.assertEqual(dict(Counter(r['risk_flags'][key]['raw_value'] for r in rows)),oracle['markets'][market]['distributions'][key])
            all_kr+=common
        alpha=[r for r in all_kr if re.search('[A-Z]',r['provider_symbol'])]
        self.assertEqual((len(all_kr),len(alpha)),(2604,56))
        self.assertTrue(all('provider_symbol_unsupported' not in r['excluded_reasons'] for r in alpha))
        self.assertEqual(sum(r['supported'] for r in alpha),25)
        self.assertEqual(sum(r['supported'] for r in all_kr),2341)
        risk=next(r for r in all_kr if r['provider_symbol']=='008290')
        self.assertEqual({risk['risk_flags'][k]['raw_value'] for k in ('management','liquidation')},{'Y'})
        self.assertFalse(risk['supported'])
        self.assertTrue(all(not r['supported'] or all(v['state']=='no' for v in r['risk_flags'].values()) for r in all_kr))
        probe=e/'operator-identity-probe.json'
        self.assertEqual(hashlib.sha256(probe.read_bytes()).hexdigest(),'7c2a1c037c7ab7d2e14b3b9254adc3db50509bee22aa87b16ce9b4aa55e5f734')

    def test_alpha_actual_path_and_known_risk_not_requested_or_recommended(self):
        self.docs['KOSPI']=zip_rows('KOSPI',[kr_line('KOSPI','0120G0'),kr_line('KOSPI','008290',관리종목='Y',정리매매='Y'),
            kr_line('KOSPI','0120G1',관리종목='?'),kr_line('KOSPI','0120G2',정리매매='?'),kr_line('KOSPI','0120g3').replace('KR0120g30000','KR0120G30000')])
        b=self.collect();self.publish(b)
        symbols={r['symbol'] for r in query.scope(self.r,'recommendations',NOW)['records']}
        self.assertIn('0120G0.KS',symbols)
        self.assertTrue(symbols.isdisjoint({'008290.KS','0120G1.KS','0120G2.KS','0120g3.KS'}))
        requested={parse_qs(urlsplit(u).query).get('FID_INPUT_ISCD',[''])[0] for u in self.calls}
        self.assertTrue(requested.isdisjoint({'008290','0120G1','0120G2','0120g3'}))
        current=query.scope(self.r,'recommendations',NOW)['current']['universe_coverage']['markets']['KR']
        self.assertEqual(current['listing_excluded_reasons']['management_listed'],1)
        self.assertEqual(current['listing_excluded_reasons']['liquidation_listed'],1)
        alpha=next(s for s in b['sources'] if s['symbol']=='0120G0.KS')
        self.assertEqual(alpha['raw']['request']['params']['FID_INPUT_ISCD'],'0120G0')
        bad=copy.deepcopy(b);next(s for s in bad['sources'] if s['symbol']=='0120G0.KS')['market']='US'
        with self.assertRaisesRegex(ValueError,'universe_run_evidence'):self.publish(bad)

    def test_sticky_business_failure_does_not_advance_unattempted_cursor(self):
        b=self.collect('sticky',sender=lambda _: {'status':200,'body':b'{"rt_cd":"1","msg_cd":"NOT_RATE"}'})
        slots=store.slots(self.a,'sticky');first=next(k for k,v in slots.items() if v['network_requested'])
        self.assertEqual(len(self.calls),1);self.assertEqual(Counter(v['state'] for v in slots.values()),{'failed':1,'deferred':16})
        self.assertEqual(set(store.assets(self.a)),{first})
        self.assertEqual(sum(m['network_requested'] for m in b['universe_evidence']['markets'].values()),1)
        self.p['universe']['markets']={m:{'requests':2,'seconds':600,'rotation_fraction':.5} for m in ('KR','US')}
        self.p['version']='synthetic-recovery-budget-v2'
        publication.set_policy(self.r,self.p['version'],identity(self.p))
        recovered=self.collect('recovered');saved=store.get(self.a,'universe_runs','recovered')
        first_spec=saved['specs'][0];self.assertNotEqual(first_spec['market']+':'+first_spec['symbol'],first)
        self.assertEqual(len(self.calls),5);self.publish(recovered)
        self.assertEqual(len(query.scope(self.r,'recommendations',NOW)['records']),4)

    def test_preflight_and_unknown_wire_failure_have_distinct_attempts(self):
        Path(self.e['KIS_TOKEN_CACHE']).write_text('{}')
        b=self.collect('no-token');self.assertEqual(self.calls,[])
        self.assertEqual(store.assets(self.a),{})
        self.assertTrue(all(v['state']=='deferred' for v in store.slots(self.a,'no-token').values()))
        # Repair only this synthetic cache. No real cache/token issuance occurs.
        Path(self.e['KIS_TOKEN_CACHE']).write_text(json.dumps({'access_token':'synthetic-token','expires_at_epoch':2000000000,'issued_at':NOW}))
        def timeout(_):raise TimeoutError('must-not-leak')
        b=self.collect('wire-timeout',sender=timeout)
        self.assertEqual(len(self.calls),1)
        ss=store.slots(self.a,'wire-timeout');self.assertEqual(Counter(v['state'] for v in ss.values()),{'unknown':1,'deferred':16})
        self.assertNotIn('must-not-leak',json.dumps(b))

    def news_setup(self):
        self.docs['KOSPI']=zip_rows('KOSPI',[kr_line('KOSPI','0120G0').replace('합성 기업 0120G0','공식신규기업')])
        line=us_line('NAS','NEWCO').split('\t');line[6]='공식미국기업';line[7]='Distinct New Company'
        self.docs['NAS']=zip_rows('NAS',['\t'.join(line)])
        self.p['news_entities']={'version':'manual-v1','source_ref':'synthetic:manual','companies':[{'name':'기존기업','market':'KR','symbol':'000101.KQ','aliases':['기존별칭']}]}
        self.p['version']='synthetic-news-universe-v2'
        publication.set_policy(self.r,self.p['version'],identity(self.p))
        self.m['feeds']=['https://synthetic.invalid/news']
    def collect_news(self,run='news-review',title=None):
        title=title or '공식신규기업과 Distinct New Company, 기존별칭 공급 계약 발표'
        xml=('<rss><channel><item><title>'+title+'</title><link>https://synthetic.invalid/article</link><pubDate>Tue, 15 Sep 2026 21:00:00 GMT</pubDate><description>'+title+'</description></item></channel></rss>').encode()
        client=Client(env=self.e,sender=lambda method,url,*_: {'status':200,'body':quote(url)},clock=lambda:NOW,sleeper=lambda _:None)
        return acquisition.collect(self.a,self.m,run,policy=self.p,clock=lambda:NOW,calendar_loader=calendar,kis_client=client,
            master_fetcher=fake_master(self.docs),fetcher=lambda *_:{'status':200,'body':xml})
    def test_new_kr_us_names_and_existing_alias_bidirectional_revalidated(self):
        self.news_setup();b=self.collect_news();self.publish(b)
        group=query.scope(self.r,'issues',NOW);self.assertEqual(len(group['records']),1)
        r=group['records'][0];self.assertEqual({t['symbol'] for t in r['entities']},{'0120G0.KS','NEWCO','000101.KQ'})
        self.assertEqual(b['news_entities']['binding']['run_id'],'news-review')
        detail=query.evidence(self.r,r['record_id'],NOW)
        self.assertTrue(any(z['scope']=='recommendations' for z in detail['related']))
        for symbol in ('0120G0.KS','NEWCO'):
            rec=next(x for x in query.scope(self.r,'recommendations',NOW)['records'] if x['symbol']==symbol)
            self.assertTrue(any(z['scope']=='issues' for z in query.evidence(self.r,rec['record_id'],NOW)['related']))
        bad=copy.deepcopy(b);bad['news_entities']['companies'][0]['name']='위조이름'
        with self.assertRaisesRegex(ValueError,'universe_run_evidence'):self.publish(bad)
        # Even if a supplied envelope is persisted, replayed registry rules must agree.
        saved=store.get(self.a,'universe_runs','news-review');saved['bundle']=bad
        store.save_run(self.a,'news-review',identity({'manifest':self.m,'policy':self.p}),saved)
        with self.assertRaisesRegex(ValueError,'universe_news_binding_unverified'):self.publish(bad)

    def test_ticker_short_and_ambiguous_names_stay_unlinked_with_finite_rules(self):
        self.news_setup()
        self.docs['KOSPI']=zip_rows('KOSPI',[kr_line('KOSPI','0120G0').replace('합성 기업 0120G0','주식회사')])
        b=self.collect_news(title='NEWCO 0120G0 주식회사 확장 소식');self.publish(b)
        self.assertEqual(query.scope(self.r,'issues',NOW)['records'][0]['entities'],[])
        self.assertTrue(b['news_entities']['excluded_names'])
        rules={'version':'manual','source_ref':'synthetic:finite','companies':[{'name':'공통이름','market':'US','symbol':'COMP'+str(i)} for i in range(30)]}
        s={'raw':{'title':'공통이름 발표'},'source_ref':'synthetic:news'}
        self.assertEqual(entities(extract(s,rules)),[]);self.assertEqual(extract(s,rules)['state'],'ambiguous')
        rules['companies']*=30
        with self.assertRaisesRegex(ValueError,'news_company_limit'):validate(rules)

if __name__=='__main__':unittest.main()
