"""RSS -> actual producer/store/query, plus publication-clock and correction cases."""
import copy,json,sqlite3,unittest
from contextlib import closing
from datetime import datetime,timezone
from pathlib import Path
from unittest.mock import patch
from terminal import acquisition,analysis_store,publication,query,service,paper_store
from terminal.news_entities import extract,entities,validate
from terminal.producer import produce
from terminal.domain import identity,instant
from tests_terminal.test_autonomy import setup_policy,loader,response_at,NOW,NEXT
from tests_terminal.support import temporary

EARLY='2026-09-09T04:00:00+00:00'
MAPPING={'version':'synthetic-names-v1','source_ref':'synthetic:configured-company-names','companies':[
    {'name':'삼성전자','aliases':['Samsung Electronics'],'market':'KR','symbol':'005930.KS'},
    {'name':'엔비디아','aliases':['NVIDIA'],'market':'US','symbol':'NVDA'}]}


def rss(title='삼성전자는 공급 계약을 발표했다.',date='Wed, 09 Sep 2026 03:00:00 GMT'):
    return f'<rss><channel><item><title>{title}</title><description><![CDATA[<p>{title} 이후 실적은 확인이 필요하다.</p>]]></description><link>https://news.example.invalid/story</link><pubDate>{date}</pubDate></item></channel></rss>'.encode()


def news_setup():
    p,m,data=setup_policy();p['news_entities']=copy.deepcopy(MAPPING)
    spec=m['price_sources'][0];spec['symbol']='005930.KS'
    rule=p['price_contracts']['yahoo_chart'];rule['instruments']={'005930.KS':rule['instruments']['SYNTH']}
    rule['allowed_source_prefixes']=['https://query1.finance.yahoo.com/v8/finance/chart/005930.KS?']
    data['chart']['result'][0]['meta']['symbol']='005930.KS'
    m.pop('supplied_sources');m['feeds']=['https://news.example.invalid/broad1','https://news.example.invalid/broad2','https://news.example.invalid/broad3']
    return p,m,data


class NewsLink(unittest.TestCase):
    def setUp(self):
        self.tmp=temporary();self.addCleanup(self.tmp.cleanup);root=Path(self.tmp.name)
        self.a,self.r=root/'a.db',root/'r.db';self.p,self.m,self.data=news_setup();service.initialize(self.a,self.r,self.p)

    def collected(self,body=None,now=EARLY,run='news',data=None,calendar_loader=loader):
        def fetch(url,*_):
            content=json.dumps(data or self.data).encode() if '/chart/' in url else body or rss() if url.endswith('broad1') else b'<rss><channel/></rss>'
            return {'status':200,'body':content}
        return acquisition.collect(self.a,self.m,run,policy=self.p,clock=lambda:now,calendar_loader=calendar_loader,fetcher=fetch)

    def cycle(self,**kw):
        now=kw.get('now',EARLY);raw=produce(self.collected(**kw))
        return service.cycle(self.a,self.r,raw,policy=self.p,as_of=now,isolated=True)

    def test_real_rss_to_bidirectional_query_with_original_name_evidence(self):
        bundle=self.collected();original=next(s for s in bundle['sources'] if s['kind']=='article')
        self.assertIsNone(original['symbol']);self.assertIsNone(original['market'])
        self.assertEqual(entities(original['entity_mentions'])[0]['symbol'],'005930.KS')
        self.assertEqual(original['entity_mentions']['raw_hash'],identity(original['raw']))
        self.cycle();groups=query.overview(self.r,EARLY)['scopes']
        issue=groups['issues']['records'][0];rec=groups['recommendations']['records'][0];gainer=groups['gainers']['records'][0]
        detail=query.evidence(self.r,issue['record_id'],EARLY)
        self.assertEqual({r['scope'] for r in detail['related']},{'recommendations','gainers'})
        self.assertEqual(detail['entity_mentions'],original['entity_mentions'])
        for target in (rec,gainer):self.assertIn(issue['record_id'],[r['record_id'] for r in query.evidence(self.r,target['record_id'],EARLY)['related']])
        source=next(s for s in detail['sources'] if s['kind']=='article')
        self.assertEqual(source['raw'],original['raw']);self.assertEqual(source['published_at'],'2026-09-09T03:00:00+00:00')

    def test_multicompany_names_boundaries_and_ambiguous_market(self):
        def extracted(title,rules=MAPPING):return extract(acquisition.parse(rss(title),'https://feed.invalid/rss',EARLY)[0],rules)
        self.assertEqual({e['symbol'] for e in entities(extracted('엔비디아 NVIDIA와 삼성전자는 생산을 발표했다.'))},{'NVDA','005930.KS'})
        for text in ['초삼성전자서비스 발표','XNVIDIAchip 발표','NVDA 상승','시장 금리 발표']:
            self.assertEqual(entities(extracted(text)),[],text)
        rules=copy.deepcopy(MAPPING);rules['companies'].append({'name':'NVIDIA','aliases':[],'market':'OTHER','symbol':'NVDA.OTHER'})
        packet=extracted('NVIDIA reported earnings.',rules)
        self.assertEqual(packet['state'],'ambiguous');self.assertEqual(entities(packet),[])
        self.assertEqual(len(packet['matches'][0]['targets']),2)
        with self.assertRaisesRegex(ValueError,'ticker_alias'):validate(dict(MAPPING,companies=[dict(MAPPING['companies'][1],aliases=['NVDA'])]))

    def test_mapping_and_match_limits_are_explicit(self):
        with self.assertRaisesRegex(ValueError,'company_limit'):validate(dict(MAPPING,companies=MAPPING['companies']*201))
        source=acquisition.parse(rss('삼성전자 '*150),'https://feed.invalid/rss',EARLY)[0]
        packet=extract(source,MAPPING);self.assertEqual(len(packet['matches']),100);self.assertTrue(packet['truncated'])

    def test_unrelated_article_does_not_accept_supplied_symbol_or_actor(self):
        raw=produce(self.collected(body=rss('일반 경제 전망 발표')))
        article=next(s for s in raw['sources'] if s['kind']=='article');article.update(symbol='005930.KS',market='KR',actor='삼성전자')
        raw['records'][0].update(symbol='005930.KS',market='KR')
        raw['records'][0]['source_ids'].append(next(s['source_id'] for s in raw['sources'] if s['kind']=='daily_bar'))
        service.cycle(self.a,self.r,raw,policy=self.p,as_of=EARLY,isolated=True)
        issue=query.scope(self.r,'issues',EARLY)['records'][0]
        self.assertEqual(issue['entities'],[]);self.assertIsNone(issue['symbol'])
        self.assertEqual(query.evidence(self.r,issue['record_id'],EARLY)['related'],[])

    def test_actual_http_query_retains_name_evidence_and_reverse_link_without_get_writes(self):
        from fastapi.testclient import TestClient
        from terminal.auth import Auth
        from terminal.web import create_app
        self.cycle();issue=query.scope(self.r,'issues',EARLY)['records'][0]
        auth=Auth('synthetic-news-test-secret-long-enough',users={'reader':{'active':True,'roles':['viewer']}})
        before=self.r.read_bytes()
        with TestClient(create_app(self.r,auth=auth,secure_cookie=False)) as client:
            client.cookies.set('pt_session',auth.token({'username':'reader','roles':['viewer'],'source':'local'}))
            with patch('urllib.request.urlopen',side_effect=AssertionError('GET network')),patch('subprocess.Popen',side_effect=AssertionError('GET child')):
                response=client.get('/api/evidence/'+issue['record_id']);self.assertEqual(response.status_code,200)
                packet=response.json();self.assertEqual(packet['entity_mentions'],issue['entity_mentions'])
                rec=next(x for x in packet['related'] if x['scope']=='recommendations')
                reverse=client.get('/api/evidence/'+rec['record_id']).json()
                self.assertIn(issue['record_id'],[x['record_id'] for x in reverse['related']])
        self.assertEqual(before,self.r.read_bytes())

    def test_mapping_original_and_record_forgery_fail_closed_for_issues_only(self):
        for kind in ('packet','mapping','record','raw'):
            raw=produce(self.collected(run=kind))
            article=next(s for s in raw['sources'] if s['kind']=='article')
            if kind=='packet':article['entity_mentions']['matches'][0]['targets'][0]['symbol']='FORGED'
            if kind=='mapping':article['entity_mentions']['mapping_hash']='forged'
            if kind=='record':raw['records'][0]['entities']=[MAPPING['companies'][1]]
            if kind=='raw':article['raw']['title']='무관 기사'
            result=service.cycle(self.a,self.r,raw,policy=self.p,as_of=EARLY,isolated=True)
            self.assertEqual(result['receipts'][1]['outcome'],'excluded',kind)
            self.assertEqual(result['receipts'][0]['outcome'],'published',kind)

    def test_old_news_is_not_current_link_evidence(self):
        self.cycle(body=rss(date='Mon, 07 Sep 2026 03:00:00 GMT'))
        self.assertEqual(query.scope(self.r,'issues',EARLY)['state'],'unavailable')
        rec=query.scope(self.r,'recommendations',EARLY)['records'][0]
        self.assertFalse(any(x['scope']=='issues' for x in query.evidence(self.r,rec['record_id'],EARLY)['related']))

    def test_rehashed_derivation_cannot_override_preserved_rss_xml(self):
        bundle=self.collected(body=rss('일반 경제 기사'))
        source=next(s for s in bundle['sources'] if s['kind']=='article')
        source['raw'].update(title='삼성전자 공급 발표',summary='삼성전자 공급 발표')
        source.pop('entity_mentions');raw=produce(bundle)
        result=service.cycle(self.a,self.r,raw,policy=self.p,as_of=EARLY,isolated=True)
        self.assertEqual(result['receipts'][1]['outcome'],'excluded')
        self.assertEqual(result['receipts'][0]['outcome'],'published')

    def test_completed_close_is_prior_background_sorted_before_article_not_open_label(self):
        self.cycle();issue=query.scope(self.r,'issues',EARLY)['records'][0]
        events=issue['events'];self.assertEqual(events[0]['relationship'],'price_background')
        self.assertEqual(events[0]['reported_at'],'2026-09-08T06:30:00+00:00')
        self.assertEqual(events[0]['provider_at'],'2026-09-08T00:00:00+00:00')
        self.assertEqual(events[0]['collected_at'],EARLY)
        self.assertEqual([instant(e['reported_at']) for e in events],sorted(instant(e['reported_at']) for e in events))

    def test_decision_uses_commit_observation_not_evaluation_and_rejects_intervening_bar(self):
        def delayed_calendar(*args):
            packet=loader(*args)
            for s in packet['sessions']:
                if s['trading_day']=='2026-09-09':s['close']='2026-09-09T08:30:00+00:00'
            return packet
        raw=produce(self.collected(now=NOW,calendar_loader=delayed_calendar))
        committed='2026-09-09T09:00:00+00:00'
        result=service.cycle(self.a,self.r,raw,policy=self.p,as_of=NOW,isolated=True,publication_clock=lambda:committed)
        receipt=result['receipts'][0];self.assertEqual(receipt['evaluated_at'],NOW);self.assertEqual(receipt['committed_at'],committed)
        with closing(sqlite3.connect(self.a)) as db:d=json.loads(db.execute('SELECT payload FROM auto_paper_decisions').fetchone()[0])
        self.assertEqual(d['decided_at'],committed)
        self.assertEqual(query.scope(self.r,'recommendations',committed)['current']['published_at'],committed)
        # Actual adapter produces the bar which ended between evaluation and publication.
        # A later collection cannot make that bar a post-decision outcome.
        collected='2026-09-09T09:40:00+00:00'
        following=self.collected(now=collected,run='between-bar',calendar_loader=delayed_calendar)
        price=next(s for s in following['sources'] if s['kind']=='daily_bar')
        self.assertEqual(price['session_close_at'],'2026-09-09T08:30:00+00:00')
        self.assertEqual(price['collected_at'],collected)
        service.cycle(self.a,self.r,produce(following),policy=self.p,as_of=collected,isolated=True)
        self.assertEqual(paper_store.point_choices(self.a,d)[1],[])
        row=next(r for r in query.documents(self.r,'performance')[0]['rows'] if r['decision_id']==d['decision_id'])
        self.assertEqual(row['state'],'waiting');self.assertIsNone(row['net_return_pct'])

    def test_commit_ack_interruption_recovers_conservatively_without_rewriting_old_receipt(self):
        with patch('terminal.publication.confirm_commit',side_effect=RuntimeError('post-commit-crash')):
            with self.assertRaisesRegex(RuntimeError,'post-commit-crash'):self.cycle(now=NOW)
        first=query.scope(self.r,'recommendations',NOW)['current']['candidate_id']
        self.assertNotIn('committed_at',query.receipt(self.r,first))
        service.recover(self.a,self.r,isolated=True,as_of=NOW,publication_clock=lambda:'2026-09-09T09:00:00Z')
        fixed=query.receipt(self.r,first);self.assertEqual(fixed['commit_observation'],'recovery_observation')
        service.recover(self.a,self.r,isolated=True,as_of=NOW)
        self.assertEqual(query.receipt(self.r,first),fixed)

    def test_legacy_evaluation_timestamp_is_not_repackaged_as_actual_publication(self):
        from terminal.auto_performance import make_decisions
        result=self.cycle(now=NOW);cid=result['receipts'][0]['candidate_id']
        candidate=analysis_store.candidate(self.a,cid)
        old={'candidate_id':cid,'scope':'recommendations','outcome':'published','stored_at':NOW,'reused':False}
        with closing(sqlite3.connect(self.r)) as db,db:db.execute('UPDATE receipts SET payload=? WHERE candidate_id=?',(json.dumps(old),cid))
        self.assertEqual(make_decisions(candidate,old),[])
        publication.publish(self.r,candidate,as_of=NEXT,allow_synthetic=True)
        self.assertEqual(query.receipt(self.r,cid),old)
        current=query.scope(self.r,'recommendations',NOW)['current']
        self.assertIsNone(current['published_at']);self.assertEqual(current['legacy_reference_at'],NOW)

    def test_same_price_split_metadata_correction_blocks_but_unrelated_raw_change_does_not(self):
        self.cycle(now=NOW);self.cycle(now=NEXT,run='next',data=response_at(self.data,10))
        def row():return next(x for x in query.documents(self.r,'performance')[0]['rows'] if x.get('net_return_pct') is not None or x.get('last_valid_result'))
        self.assertAlmostEqual(row()['net_return_pct'],4.8)
        changed=response_at(self.data,10);changed['chart']['result'][0]['meta']['unrelated_note']='updated'
        self.cycle(now=NEXT,run='harmless',data=changed);self.assertAlmostEqual(row()['net_return_pct'],4.8)
        stamp=int(datetime(2026,9,10,0,tzinfo=timezone.utc).timestamp())
        changed['chart']['result'][0]['events']={'splits':{str(stamp):{'date':stamp,'numerator':2,'denominator':1}}}
        self.cycle(now=NEXT,run='split',data=changed)
        current=row();self.assertEqual(current['state'],'blocked');self.assertIsNone(current['net_return_pct'])
        self.assertAlmostEqual(current['last_valid_result']['net_return_pct'],4.8)
        with closing(sqlite3.connect(self.a)) as db:
            self.assertGreater(db.execute('SELECT count(*) FROM auto_paper_price_revisions').fetchone()[0],db.execute('SELECT count(*) FROM auto_paper_prices').fetchone()[0])
            old=json.loads(db.execute('SELECT payload FROM auto_paper_prices WHERE ended_at=?',('2026-09-10T06:30:00+00:00',)).fetchone()[0]);self.assertEqual(old['split_events'],{})

if __name__=='__main__':unittest.main()
