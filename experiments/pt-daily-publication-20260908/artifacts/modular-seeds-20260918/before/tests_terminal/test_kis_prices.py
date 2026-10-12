"""CR012: no network/credentials. Real collect/qualification/publication/query."""
import copy
import hashlib
import json
import sqlite3
import unittest
from contextlib import closing
from datetime import date,timedelta
from pathlib import Path
from terminal import acquisition,service,query,analysis_store,session_calendar
from terminal import kis_prices as kp
from terminal.domain import identity
from terminal.producer import produce
from terminal.ingestion import normalize
from terminal.policy import source_validity
from terminal.kis_transport import Client
from tests_terminal.support import temporary
from tests_terminal.test_autonomy import setup_policy,loader

NOW='2026-09-09T22:00:00+00:00'


def calendar(name,start,end):
    d=loader(name,start,end)
    if name=='NASDAQ':
        d.update(resolved_id='XNYS',timezone='America/New_York')
        for s in d['sessions']:s.update(open=s['trading_day']+'T13:30:00+00:00',close=s['trading_day']+'T20:00:00+00:00')
    return d


def fixture(symbols=('005930.KS','NVDA')):
    p,m,_=setup_policy()
    rules=copy.deepcopy(p['calendar_rules']['XKRX'])
    rules.update(calendar_id='NASDAQ',resolved_id='XNYS',market='US',timezone='America/New_York')
    p['calendar_rules']['NASDAQ']=rules
    instruments={s:kp.instrument(s) for s in (*kp.KR,*kp.US)}
    for s in kp.US:instruments[s].update(expected_rsym='SYNTHETIC-NAS-'+s,identity_source_ref='synthetic:response-binding')
    p['price_contracts']['kis_daily']={'version':kp.VERSION,'source_ref':'docs/kis-quotes.md','usage':'eod_research',
        'unit':'price_per_share','price_basis':'kis_original_close','confirmation_grace_seconds':3600,
        'max_age_seconds':345600,'allowed_source_prefixes':[kp.BASE+kp.DOMESTIC+'?',kp.BASE+kp.OVERSEAS+'?'],'instruments':instruments}
    m['price_sources']=[dict(kp.instrument(s),adapter='kis_daily') for s in symbols]
    m['price_limit']=12
    m['supplied_sources'][0].update(published_at=NOW,collected_at=NOW)
    return p,m


def response(symbol,flat=False):
    domestic=symbol in kp.KR
    meta={'stck_shrn_iscd':symbol[:6]} if domestic else {'rsym':'SYNTHETIC-NAS-'+symbol,'zdiv':'4'}
    rows=[]
    for i in range(20):
        day=(date(2026,9,9)-timedelta(days=19-i)).strftime('%Y%m%d')
        close=str(100 if flat else 100+i if i<19 else 125)
        row={'stck_bsop_date':day,'stck_clpr':close,'acml_vol':'100000','flng_cls_code':'unknown','prtt_rate':'','mod_yn':''} if domestic else {'xymd':day,'clos':close,'tvol':'100000'}
        rows.append(row)
    return {'rt_cd':'0','output1':meta,'output2':list(reversed(rows))}


def env():
    return {'KIS_ENABLE_READONLY':'1','KIS_BASE_URL':kp.BASE,'KIS_APP_KEY':'synthetic-key',
        'KIS_APP_SECRET':'synthetic-secret','KIS_ACCESS_TOKEN':'synthetic-token',
        'KIS_MIN_REQUEST_INTERVAL_SECONDS':'1','KIS_HTTP_GET_RETRIES':'0','KIS_TOKEN_CACHE_MODE':'managed'}


class KISPrices(unittest.TestCase):
    def setUp(self):
        self.tmp=temporary();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
        self.p,self.m=fixture();self.a,self.r=self.root/'a.db',self.root/'r.db'
        service.initialize(self.a,self.r,self.p)

    def collect(self,documents=None,now=NOW,run='kis',sender=None):
        def send(method,url,headers,body):
            symbol='005930.KS' if 'FID_INPUT_ISCD=005930' in url else next(s for s in kp.US if 'SYMB='+s+'&' in url)
            return {'status':200,'body':json.dumps((documents or {}).get(symbol,response(symbol))).encode()}
        client=Client(env=env(),sender=sender or send,clock=lambda:now,sleeper=lambda _:None)
        return acquisition.collect(self.a,self.m,run,policy=self.p,clock=lambda:now,
            calendar_loader=calendar,kis_client=client,fetcher=lambda *_:self.fail('unexpected external/feed call'))

    def publish(self,bundle):
        return service.cycle(self.a,self.r,produce(bundle),policy=self.p,as_of=bundle['completed_at'],isolated=True)

    def test_twenty_bars_both_markets_atomic_reread_readonly_references(self):
        def schema(path):
            with closing(sqlite3.connect(path)) as db:return db.execute('SELECT name,sql FROM sqlite_master ORDER BY name').fetchall()
        before=(schema(self.a),schema(self.r));b=self.collect();result=self.publish(b)
        records=query.scope(self.r,'recommendations',NOW)['records']
        self.assertEqual(len(records),2,result)
        self.assertEqual({r['market'] for r in records},{'US','KR'})
        for r in records:
            s=r['sources'][0];ref=r['price_reference']
            self.assertEqual(r['assessment']['state'],'eligible')
            self.assertEqual(ref['analysis_price'],125);self.assertEqual(ref['trading_day'],'2026-09-09')
            self.assertEqual(ref['precision'],'date');self.assertIsNone(ref['provider_at'])
            self.assertEqual(s['collected_at'],NOW);self.assertEqual(s['raw_hash'],identity(s['raw']))
            self.assertEqual(s['raw']['provider_response_hash'],identity(s['raw']['provider_response']))
            self.assertEqual(s['raw']['provider_body_sha256'],hashlib.sha256(s['raw']['provider_body_text'].encode()).hexdigest())
            self.assertNotIn('chart',s['raw']['provider_response'])
            self.assertEqual(ref['levels_reason'],'research_corporate_action_unverified')
            self.assertIsNone(ref['target_price']);self.assertIsNone(ref['stop_price'])
            self.assertEqual(query.evidence(self.r,r['record_id'],NOW)['price_reference'],ref)
        cid=result['receipts'][0]['candidate_id'];saved=analysis_store.candidate(self.a,cid)
        self.assertEqual(saved['records'][0]['price_reference'],records[0]['price_reference'])
        self.assertTrue(all(r['reused'] for r in self.publish(b)['receipts']))
        self.assertEqual(before,(schema(self.a),schema(self.r)))
        self.assertEqual(len(query.scope(self.r,'gainers',NOW)['records']),2)
        for path in (self.a,self.r):
            for secret in (b'synthetic-key',b'synthetic-secret',b'synthetic-token'):
                self.assertNotIn(secret,path.read_bytes())

    def test_normal_zero_partial_failure_and_last_good(self):
        good=self.collect();self.publish(good);last=query.scope(self.r,'recommendations',NOW)['current']
        bad=self.collect(run='auth',sender=lambda *_:{'status':401,'body':b'synthetic-secret'})
        self.publish(bad)
        group=query.scope(self.r,'recommendations',NOW)
        self.assertEqual(group['current'],last);self.assertEqual(group['last_attempt']['outcome'],'failed')
        self.assertEqual(bad['collection_errors'][0]['reason'],'kis_authentication_failed')
        partial=self.collect({'NVDA':dict(response('NVDA'),output1={'rsym':'WRONG','zdiv':'4'})},run='partial')
        self.publish(partial)
        self.assertEqual(len(query.scope(self.r,'recommendations',NOW)['records']),1)
        zero=self.collect({s:response(s,True) for s in ('005930.KS','NVDA')},run='zero')
        self.publish(zero)
        group=query.scope(self.r,'recommendations',NOW)
        self.assertEqual(group['last_attempt']['outcome'],'zero',group)
        self.assertEqual(group['records'],[])

    def test_bad_shape_ownership_days_and_prices(self):
        effective=session_calendar.evaluation_policy(self.p,self.collect()['calendar_evidence'],'kis',NOW,True)
        spec=self.m['price_sources'][0]
        mutations=[lambda d:d['output1'].update(stck_shrn_iscd='000660'),
            lambda d:d['output1'].update(currency='USD'),
            lambda d:d['output2'][0].update(stck_clpr='NaN'),
            lambda d:d['output2'][0].update(stck_clpr='0'),
            lambda d:d['output2'][0].update(stck_bsop_date='20260910'),
            lambda d:d['output2'][0].update(stck_bsop_date=d['output2'][1]['stck_bsop_date']),
            lambda d:d['output2'].pop(),lambda d:d['output2'].__setitem__(0,None),
            lambda d:d['output2'].reverse() or d['output2'].__setitem__(slice(0,2),list(reversed(d['output2'][:2])))]
        for change in mutations:
            d=response('005930.KS');change(d)
            with self.subTest(change=change),self.assertRaises(ValueError):kp.parse(json.dumps(d).encode(),spec,effective,NOW)
        bad=copy.deepcopy(effective);bad['calendars']['XKRX']['sessions']=[s for s in bad['calendars']['XKRX']['sessions'] if s['trading_day']!='2026-09-05']
        with self.assertRaises(ValueError):kp.parse(json.dumps(response('005930.KS')).encode(),spec,bad,NOW)
        for field,value in [('currency','USD'),('provider_symbol','000660'),('exchange','NASDAQ')]:
            with self.subTest(field=field),self.assertRaises(ValueError):kp.request(dict(spec,**{field:value}),effective,NOW)

    def test_stale_grace_future_calendar_missing_and_adjusted_basis(self):
        b=self.collect();effective=session_calendar.evaluation_policy(self.p,b['calendar_evidence'],'kis',NOW,True)
        s=normalize(produce(b))['sources'][-1]
        self.assertNotEqual(source_validity(s,effective,'2026-09-11T22:00:00Z')['state'],'fresh')
        early=self.collect(now='2026-09-09T06:59:00Z')
        self.assertEqual(early['scopes']['recommendations'],'failed')
        self.assertEqual(len(early['sources']),1)
        no_calendar=copy.deepcopy(effective);no_calendar['calendars']={}
        with self.assertRaises(ValueError):kp.request(self.m['price_sources'][0],no_calendar,NOW)
        self.p['price_contracts']['kis_daily']['price_basis']='kis_adjusted_close'
        self.p['version']='synthetic-adjusted-v1'
        publication_policy=__import__('terminal.publication',fromlist=['set_policy'])
        publication_policy.set_policy(self.r,self.p['version'],identity(self.p))
        b=self.collect(run='adjusted');self.publish(b)
        rec=query.scope(self.r,'recommendations',NOW)['records'][0]
        self.assertEqual(rec['price_reference']['price_basis'],'kis_adjusted_close')
        self.assertEqual(rec['price_reference']['target_price'],175)
        self.assertEqual(rec['price_reference']['stop_price'],100)
        self.assertEqual(rec['research_price_plan']['comparison']['basis'],'provider_adjusted_same_response')
        self.assertEqual(rec['sources'][0]['raw']['corporate_action_comparability'],'unknown')

    def test_forged_normalization_not_a_pass_boolean(self):
        b=self.collect();price=next(s for s in b['sources'] if s.get('provider')=='kis_daily')
        price['raw']['observations'][-1]['close']=126
        price['source_id']=identity({'ref':price['source_ref'],'raw':price['raw']})
        self.publish(b)
        group=query.scope(self.r,'recommendations',NOW)
        self.assertEqual(len(group['records']),1)
        self.assertIn('kis_normalization_mismatch',group['last_attempt']['excluded_reasons'])

    def test_shipped_examples_require_explicit_us_evidence_then_twelve_symbols_work(self):
        root=Path(__file__).resolve().parents[1]
        p=service.load_policy(root/'configs/kis-eod.example.json')
        m=json.loads((root/'configs/kis-acquisition.example.json').read_text())
        packet=session_calendar.generate(p,'examples',NOW,calendar)
        effective=session_calendar.evaluation_policy(p,packet,'examples',NOW,True)
        self.assertEqual(len(m['price_sources']),12)
        for spec in m['price_sources']:
            if spec['market']=='US':
                missing=copy.deepcopy(effective)
                missing['price_contracts']['kis_daily']['instruments'][spec['symbol']]['expected_rsym']=None
                with self.assertRaisesRegex(ValueError,'identity_evidence_missing'):kp.request(spec,missing,NOW)
                self.assertTrue(p['price_contracts']['kis_daily']['instruments'][spec['symbol']]['identity_source_ref'].startswith('docs/kis-rsym-observations.json'))
        p['version']='synthetic-shipped-examples-v1'
        self.p=p;self.m=m;self.m['synthetic']=True
        self.a=self.root/'example-a.db';self.r=self.root/'example-r.db';service.initialize(self.a,self.r,p)
        from urllib.parse import urlsplit,parse_qs
        def sender(method,url,*_):
            params=parse_qs(urlsplit(url).query)
            symbol=params['SYMB'][0] if 'SYMB' in params else params['FID_INPUT_ISCD'][0]+'.KS'
            document=response(symbol)
            if symbol in kp.US:document['output1']['rsym']=p['price_contracts']['kis_daily']['instruments'][symbol]['expected_rsym']
            return {'status':200,'body':json.dumps(document).encode()}
        b=self.collect(sender=sender);self.publish(b)
        self.assertEqual(len(query.scope(self.r,'recommendations',NOW)['records']),12)
        self.assertEqual({s['provider'] for s in b['sources']},{'kis_daily'})

    def test_date_intraday_policy_raw_precision_and_basis_forgery_fail_closed(self):
        b=self.collect();e=normalize(produce(b));s=next(s for s in e['sources'] if s.get('provider')=='kis_daily')
        effective=session_calendar.evaluation_policy(self.p,b['calendar_evidence'],'kis',NOW,True)
        self.assertEqual(source_validity(dict(s,kind='intraday_price'),effective,NOW)['reason'],'eod_contract_not_intraday')
        for change in ({'precision':'timestamp','provider_at':s['session_close_at']},{'currency':'USD'},{'collected_at':'2026-09-09T06:30:00Z'},{'price_basis':'kis_adjusted_close'}):
            self.assertFalse(kp.verify_source(dict(s,**change),effective))
        bad=response('005930.KS');bad['output2'][0]['currency']='USD'
        with self.assertRaisesRegex(ValueError,'basis_conflict'):kp.parse(json.dumps(bad).encode(),self.m['price_sources'][0],effective,NOW)

    def test_http_and_business_rate_stop_twelve_cross_cycle_independent_news(self):
        self.m['price_sources']=[dict(kp.instrument(s),adapter='kis_daily') for s in (*kp.KR,*kp.US)]
        self.m['feeds']=['https://independent.example/rss']
        self.m['supplied_sources']=[]
        feed=b'<rss><channel><item><title>Synthetic news</title><link>https://independent.example/1</link><pubDate>Wed, 09 Sep 2026 21:00:00 GMT</pubDate></item></channel></rss>'
        for index,reply in enumerate(({'status':429,'retry_after':'60'},{'status':200,'body':b'{"rt_cd":"1","msg_cd":"EGW00201","msg1":"synthetic-secret"}'})):
            # Isolate each independently initialized database; no cooldown reset.
            self.a=self.root/f'rate-{index}.db';self.r=self.root/f'read-{index}.db';service.initialize(self.a,self.r,self.p)
            calls=[]
            client=Client(env=env(),sender=lambda *args:calls.append(args[0]) or reply,sleeper=lambda _:None)
            def get(now,run):return acquisition.collect(self.a,self.m,run,policy=self.p,clock=lambda:now,calendar_loader=calendar,kis_client=client,fetcher=lambda *_:{'status':200,'body':feed})
            b=get(NOW,'rate');self.assertEqual(calls,['GET'])
            self.assertEqual([x['request_state'] for x in b['collection_errors']],['response_received']+['stopped_this_cycle']*11)
            self.publish(b);self.assertEqual(query.scope(self.r,'issues',NOW)['last_attempt']['outcome'],'published')
            self.assertEqual(query.scope(self.r,'recommendations',NOW)['last_attempt']['outcome'],'failed')
            b=get('2026-09-09T22:00:30Z','wait');self.assertEqual(calls,['GET'])
            self.assertTrue(all(x['request_state'] in ('persisted_cooldown','stopped_this_cycle') for x in b['collection_errors']))
            self.assertNotIn('synthetic-secret',json.dumps(b))
            get('2026-09-10T00:00:00Z','expired');self.assertEqual(calls,['GET','GET'])
