"""Offline HTTP429 across the real acquisition -> paper/publication path."""
import copy
import io
import json
import sqlite3
import unittest
from contextlib import closing
from datetime import timedelta
from email.utils import format_datetime
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from terminal import acquisition,analysis_store,service,query
from terminal.domain import instant
from terminal.producer import produce
from terminal.provider_throttle import receipt,DEFAULT_WAIT_SECONDS,Requests,RateLimited
from tests_terminal.test_autonomy import setup_policy,loader,response_at,NOW,NEXT
from tests_terminal.support import temporary


def feed(now):
    at=format_datetime(instant(now)-timedelta(minutes=10),usegmt=True)
    return f'<rss><channel><item><title>Synthetic supply plan</title><link>https://news.invalid/article</link><description>Supply plan announced.</description><pubDate>{at}</pubDate></item></channel></rss>'.encode()


class ProviderThrottle(unittest.TestCase):
    def setUp(self):
        self.tmp=temporary();self.addCleanup(self.tmp.cleanup);root=Path(self.tmp.name)
        self.a,self.r=root/'a.db',root/'r.db';self.p,self.manifest,self.response=setup_policy()
        self.manifest.pop('supplied_sources');self.manifest['feeds']=['https://news.invalid/feed']
        service.initialize(self.a,self.r,self.p)
        self.network=patch('urllib.request.urlopen',side_effect=AssertionError('offline only'));self.network.start();self.addCleanup(self.network.stop)

    def collect(self,run='first',now=NOW,fetcher=None):
        return acquisition.collect(self.a,self.manifest,run,policy=self.p,clock=lambda:now,calendar_loader=loader,
            fetcher=fetcher or (lambda url,_:{'status':200,'body':feed(now) if 'news.invalid' in url else json.dumps(self.response).encode()}))

    def cycle(self,run='first',now=NOW,fetcher=None):
        b=self.collect(run,now,fetcher)
        return service.cycle(self.a,self.r,produce(b),policy=self.p,as_of=now,isolated=True),b

    def performance(self):return next(x for x in query.documents(self.r,'performance') if x['id']=='automatic-eod')

    def counts(self):
        with closing(sqlite3.connect(self.a)) as db:
            return {t:db.execute('SELECT count(*) FROM '+t).fetchone()[0] for t in ('auto_paper_decisions','auto_paper_prices','auto_paper_results')}

    def test_delta_and_http_date_preserve_response_evidence(self):
        delta=receipt('host.invalid',NOW,'120','run')
        date=receipt('host.invalid',NOW,'Wed, 09 Sep 2026 08:12:00 GMT','run')
        for r in (delta,date):
            self.assertEqual(r['response_status'],429);self.assertEqual(r['observed_at'],NOW)
            self.assertEqual(r['provider_retry_at'],'2026-09-09T08:12:00+00:00')
            self.assertEqual(r['retry_header_state'],'valid');self.assertIsNone(r['default_wait_seconds'])
        self.assertEqual(delta['retry_basis'],'provider_delta_seconds');self.assertEqual(date['retry_basis'],'provider_http_date')

    def test_missing_invalid_past_or_overflow_header_uses_explicit_application_fallback(self):
        for value in (None,'','secret-token-not-a-date','-1','1.5','Wed, 09 Sep 2026 08:09:00 GMT','9'*128,[],17):
            with self.subTest(value=value):
                r=receipt('host.invalid',NOW,value,'run')
                self.assertEqual(r['retry_at'],'2026-09-09T09:10:00+00:00')
                self.assertEqual(r['default_wait_seconds'],DEFAULT_WAIT_SECONDS)
                self.assertIsNone(r['provider_retry_at']);self.assertIsNone(r['retry_after'])
                self.assertEqual(r['retry_header_state'],'missing' if value is None else 'invalid')

    def test_actual_http_error_adapter_does_not_read_body_or_add_disguise(self):
        class Body(io.BytesIO):
            def read(self,*args):raise AssertionError('must not read body')
        body=Body(b'secret body')
        error=HTTPError('https://provider.invalid/data',429,'secret message',{'Retry-After':'120'},body)
        with patch('urllib.request.urlopen',side_effect=error) as transport:
            result=acquisition.fetch(error.url,{'Accept':'application/json'})
        self.assertEqual(result,{'status':429,'retry_after':'120'});self.assertTrue(body.closed)
        request=transport.call_args.args[0]
        self.assertIsNone(request.get_header('User-agent'));self.assertNotIn('secret',str(result))

    def test_twelve_quotes_stop_after_one_429_and_independent_rss_publishes(self):
        self.manifest['price_sources']=[dict(self.manifest['price_sources'][0],symbol='SYNTH'+str(i)) for i in range(12)]
        calls=[]
        def fetcher(url,_):
            calls.append(url)
            return {'status':200,'body':feed(NOW)} if 'news.invalid' in url else {'status':429,'retry_after':'180'}
        result,b=self.cycle(fetcher=fetcher)
        self.assertEqual(len(calls),2);self.assertEqual(sum('yahoo.com' in u for u in calls),1)
        self.assertEqual(len(b['collection_errors']),12)
        self.assertEqual([e['request_state'] for e in b['collection_errors']],['response_received']+['stopped_this_cycle']*11)
        self.assertEqual(result['receipts'][0]['outcome'],'failed');self.assertEqual(result['receipts'][1]['outcome'],'published')
        group=query.scope(self.r,'recommendations',NOW)
        self.assertIsNone(group['current']);self.assertEqual(group['state'],'unavailable')
        self.assertEqual(group['last_attempt']['input_reasons'],b['collection_errors'])
        self.assertEqual(self.performance()['state'],'partial');self.assertEqual(self.performance()['rows'],[])
        self.assertEqual(self.performance()['input_limits'],b['collection_errors'])

    def test_persisted_cooldown_in_new_cycle_then_one_normal_request_at_expiry(self):
        self.manifest['feeds']=[]
        b=self.collect(fetcher=lambda *_:{'status':429,'retry_after':'120'})
        saved=analysis_store.provider_cooldown(self.a,'query1.finance.yahoo.com')
        service.initialize(self.a,self.r,self.p)  # additive init preserves the cooldown
        calls=[]
        def good(url,_):calls.append(url);return {'status':200,'body':json.dumps(self.response).encode()}
        later=self.collect('second','2026-09-09T08:11:59Z',good)
        self.assertEqual(calls,[]);self.assertEqual(later['collection_errors'][0]['request_state'],'persisted_cooldown')
        self.assertEqual(later['collection_errors'][0]['observed_run_id'],'first')
        resumed=self.collect('third','2026-09-09T08:12:00Z',good)
        self.assertEqual(len(calls),1);self.assertEqual(resumed['collection_errors'],[])
        self.assertEqual(analysis_store.provider_cooldown(self.a,saved['host']),saved)
        self.assertEqual(b['collection_errors'][0]['observed_at'],NOW)

    def test_same_cycle_stops_even_after_zero_retry_or_clock_crosses_expiry(self):
        calls=[];now=[NOW]
        requests=Requests(self.a,'first',lambda *args:(calls.append(args) or {'status':429,'retry_after':'0'}),lambda:now[0])
        with self.assertRaises(RateLimited):requests.fetch('https://NEWS.invalid/a',{})
        now[0]=NEXT
        with self.assertRaises(RateLimited) as stop:requests.fetch('https://news.invalid./b',{})
        self.assertEqual(stop.exception.evidence['request_state'],'stopped_this_cycle');self.assertEqual(len(calls),1)

    def test_news_limit_does_not_implicate_prices_or_other_news_host(self):
        self.manifest['feeds']=['https://blocked.invalid/a','https://blocked.invalid/b','https://news.invalid/feed']
        calls=[]
        def fetcher(url,_):
            calls.append(url)
            if 'blocked.invalid' in url:return {'status':429}  # explicit application default
            return {'status':200,'body':feed(NOW) if 'news.invalid' in url else json.dumps(self.response).encode()}
        result,b=self.cycle(fetcher=fetcher)
        self.assertEqual(len(calls),3);self.assertNotIn('https://blocked.invalid/b',calls)
        self.assertEqual([r['outcome'] for r in result['receipts']],['published','partial','published'])
        self.assertTrue(all(e['scopes']==['issues'] and e['input_kind']=='news' for e in b['collection_errors']))
        self.assertEqual(self.performance()['input_limits'],[]);self.assertEqual(self.performance()['state'],'waiting')

    def test_price_limit_retains_last_good_original_identity_decisions_and_return(self):
        self.cycle();self.response=response_at(self.response,10);self.cycle('next',NEXT)
        before=query.scope(self.r,'recommendations',NEXT);performance=self.performance();counts=self.counts()
        def fetcher(url,_):return {'status':200,'body':feed(NEXT)} if 'news.invalid' in url else {'status':429}
        result,b=self.cycle('limited',NEXT,fetcher)
        after=query.scope(self.r,'recommendations',NEXT)
        self.assertEqual(after['state'],'last_good');self.assertEqual(after['current'],before['current']);self.assertEqual(after['records'],before['records'])
        self.assertEqual(self.counts(),counts);self.assertEqual(self.performance()['rows'],performance['rows'])
        observed=[r for r in performance['rows'] if r['state']=='observed']
        self.assertEqual(len(observed),1)
        self.assertIsNotNone(observed[0]['net_return_pct'])
        self.assertAlmostEqual(observed[0]['net_return_pct'],4.8,delta=1e-12)
        waiting=[r for r in performance['rows'] if r['state']=='waiting']
        self.assertEqual(len(waiting),1)
        self.assertIsNone(waiting[0]['net_return_pct'])
        self.assertEqual(self.performance()['state'],'partial');self.assertEqual(self.performance()['new_decisions'],0)
        self.assertEqual(result['receipts'][1]['outcome'],'published')

    def test_normal_zero_remains_distinct_from_rate_limit(self):
        self.response=response_at(self.response,9,[110,109,108,107,106,105,104]);self.cycle('zero')
        self.assertEqual(query.scope(self.r,'recommendations',NOW)['state'],'zero')
        self.assertEqual(self.performance()['state'],'zero')
        def fetcher(url,_):return {'status':200,'body':feed(NOW)} if 'news.invalid' in url else {'status':429}
        self.cycle('limited',NOW,fetcher)
        g=query.scope(self.r,'recommendations',NOW)
        self.assertEqual(g['state'],'last_good');self.assertEqual(g['current']['outcome'],'zero')
        self.assertEqual(g['last_attempt']['outcome'],'failed');self.assertEqual(self.performance()['state'],'partial')
        self.assertNotEqual(self.performance()['summary'],'모의 판단 0건')

    def test_cooldown_storage_failure_stops_collection_instead_of_forgetting_limit(self):
        calls=[]
        def fetcher(url,_):calls.append(url);return {'status':429}
        with patch('terminal.analysis_store.save_provider_cooldown',side_effect=sqlite3.OperationalError('synthetic disk failure')):
            with self.assertRaises(sqlite3.OperationalError):self.collect(fetcher=fetcher)
        self.assertEqual(len(calls),1)

    def test_partial_prices_keep_eligible_records_with_explicit_missing_input(self):
        original=self.manifest['price_sources'][0];self.manifest['price_sources']=[original,dict(original,symbol='SECOND'),dict(original,symbol='THIRD')]
        calls=[]
        def fetcher(url,_):
            calls.append(url)
            if 'SECOND' in url:return {'status':429,'retry_after':'60'}
            return {'status':200,'body':feed(NOW) if 'news.invalid' in url else json.dumps(self.response).encode()}
        result,b=self.cycle(fetcher=fetcher)
        self.assertEqual(len(calls),3);self.assertEqual(result['receipts'][0]['outcome'],'partial')
        self.assertEqual(len(query.scope(self.r,'recommendations',NOW)['records']),1)
        self.assertEqual(self.performance()['state'],'partial');self.assertEqual(self.performance()['total_decisions'],1)

if __name__=='__main__':unittest.main()
