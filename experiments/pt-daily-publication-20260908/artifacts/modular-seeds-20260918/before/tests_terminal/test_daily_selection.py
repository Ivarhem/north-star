import copy
import json
import sqlite3
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from contextlib import closing
from terminal import service, publication, query, analysis_store, acquisition
from terminal.domain import identity, candidate_identity
from terminal.recommendation_selection import VERSION, rank, day
from terminal.producer import produce
from tests_terminal import test_universe
from tests_terminal.universe_fixture import fixture, NOW
from tests_terminal.support import temporary


def config():
    return dict(version=VERSION, markets=['KR'], timezone='Asia/Seoul', daily_limit=10,
                rank='return_20_desc_symbol_asc', source_ref='synthetic:selection')


class DailySelection(unittest.TestCase):
    collect = test_universe.UniverseCycle.collect
    publish = test_universe.UniverseCycle.publish

    def setUp(self):
        self.tmp=temporary();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
        self.p,self.m,self.docs,self.e=fixture(self.root,kr=14)
        self.p['universe']['markets'].pop('US')
        self.p['recommendation_selection']=config()
        self.a,self.r=self.root/'a.db',self.root/'r.db'
        service.initialize(self.a,self.r,self.p)
        self.calls=[];self.at=NOW;self.master_calls=[]

    def candidate(self, result):
        return analysis_store.candidate(self.a,result['receipts'][0]['candidate_id'])

    def test_kr_transport_top10_selected_performance_and_same_cohort_shadow(self):
        result=self.publish(self.collect())
        self.assertEqual(len(self.master_calls),2)
        self.assertTrue(all('kospi' in u or 'kosdaq' in u for u in self.master_calls))
        self.assertEqual(len(self.calls),14)
        self.assertTrue(all('FID_INPUT_ISCD' in u for u in self.calls))
        rows=query.scope(self.r,'recommendations',self.at)['records']
        self.assertEqual(len(rows),10)
        self.assertEqual([r['symbol'] for r in rows],sorted(r['symbol'] for r in rows))
        self.assertEqual(len(self.candidate(result)['records']),14)
        with closing(sqlite3.connect(self.a)) as db:
            self.assertEqual(db.execute('SELECT count(*) FROM auto_paper_decisions').fetchone()[0],10)
            self.assertEqual(db.execute('SELECT count(*) FROM selection_observations').fetchone()[0],14)
        doc=next(x for x in query.documents(self.r,'performance') if x['id']=='selection-shadow')
        self.assertTrue(all(r['net_return_pct'] is None for r in doc['rows']))
        self.assertEqual(sum(r['selection']['selected'] for r in doc['rows']),10)
        self.assertEqual(set(query.scope(self.r,'recommendations',self.at)['current']['universe_coverage']['markets']),{'KR'})
        before=self.r.read_bytes();query.overview(self.r,self.at);self.assertEqual(before,self.r.read_bytes())

    def test_same_day_new_candidates_do_not_replace_frozen_names_and_next_day_resets(self):
        result=self.publish(self.collect());first=query.scope(self.r,'recommendations',self.at)['records']
        c=copy.deepcopy(self.candidate(result));c['run_id']='next';c['sequence']+=100
        c['records']=c['records'][10:];c['candidate_id']=candidate_identity(c)
        receipt=publication.publish(self.r,c,as_of=self.at,allow_synthetic=True)
        self.assertEqual(receipt['outcome'],'zero')
        self.assertEqual(receipt['daily_selection']['selected_record_ids'],[])
        self.assertEqual(receipt['daily_selection']['previously_exposed_count'],10)
        self.assertEqual(publication.publish(self.r,c,as_of=self.at,allow_synthetic=True)['candidate_id'],c['candidate_id'])
        c['run_id']='tomorrow';c['sequence']+=1;c['analysis_completed_at']='2026-09-16T22:00:00Z'
        c['valid_until']='2026-09-18T00:00:00Z';c['candidate_id']=candidate_identity(c)
        receipt=publication.publish(self.r,c,as_of=c['analysis_completed_at'],allow_synthetic=True)
        self.assertEqual(len(receipt['daily_selection']['selected_record_ids']),4)
        self.assertEqual(len(first),10)

    def test_transaction_rollback_and_concurrent_same_candidate(self):
        bundle=self.collect()
        with self.assertRaisesRegex(RuntimeError,'crash'):
            self.publish(bundle,fault=lambda: (_ for _ in ()).throw(RuntimeError('crash')))
        self.assertEqual(query.scope(self.r,'recommendations',self.at)['records'],[])
        cid=analysis_store.pending(self.a)[0];c=analysis_store.candidate(self.a,cid)
        with ThreadPoolExecutor(max_workers=2) as pool:
            receipts=list(pool.map(lambda _:publication.publish(self.r,c,as_of=self.at,allow_synthetic=True),range(2)))
        self.assertEqual(len(query.scope(self.r,'recommendations',self.at)['records']),10)
        self.assertEqual({x['candidate_id'] for x in receipts},{cid})
        self.publish(bundle)
        with closing(sqlite3.connect(self.a)) as db:self.assertEqual(db.execute('SELECT count(*) FROM selection_observations').fetchone()[0],14)

    def test_rank_risk_order_duplicates_and_plan_independence(self):
        c=self.candidate(self.publish(self.collect()))
        original=rank(c['records'],self.p)[0]
        changed=copy.deepcopy(c['records'])
        for r in changed:r['research_price_plan']={'target_price':1e100};r['price_reference']={}
        ranked,_=rank(changed,self.p)
        self.assertEqual([r['record_id'] for r in original],[r['record_id'] for r in ranked])
        changed.append(copy.deepcopy(changed[0]));changed[-1]['record_id']='duplicate'
        good,bad=rank(changed,self.p)
        self.assertEqual(len(good),14);self.assertEqual(bad[0]['reasons'],['selection_duplicate_symbol'])
        us=copy.deepcopy(changed[0]);us['market']='US'
        self.assertIn('market_paused',rank([us],self.p)[1][0]['reasons'])

    def test_publication_midnight_and_invalid_policy(self):
        self.assertEqual(day('2026-09-18T15:00:00Z'),'2026-09-19')
        c=self.candidate(self.publish(self.collect()));c['run_id']='late';c['sequence']+=10
        c['valid_until']='2026-09-20T00:00:00Z';c['candidate_id']=candidate_identity(c)
        receipt=publication.publish(self.r,c,as_of='2026-09-16T15:00:00Z',allow_synthetic=True)
        self.assertEqual(receipt['outcome'],'selection_day_expired')
        p=copy.deepcopy(self.p);p['recommendation_selection']['daily_limit']=11
        with self.assertRaisesRegex(ValueError,'policy_invalid'):rank([],p)

    def test_paused_direct_sources_never_call_transport(self):
        m=dict(self.m,universe=False,price_sources=[{'market':'US','symbol':'AAPL'}])
        with self.assertRaisesRegex(ValueError,'market_paused'):
            acquisition.collect(self.a,m,'bad',policy=self.p,fetcher=lambda *_:self.fail('network'),clock=lambda:self.at)

    def test_failed_collection_cannot_publish_zero_or_freeze_day(self):
        result=self.publish(self.collect(master_sender=lambda _: {'status':500}))
        self.assertEqual(result['receipts'][0]['outcome'],'failed')
        self.assertNotIn('daily_selection',result['receipts'][0])
        self.assertEqual(query.scope(self.r,'recommendations',self.at)['records'],[])
        good=self.publish(self.collect('recovered-new-run'))
        self.assertEqual(len(good['receipts'][0]['daily_selection']['selected_record_ids']),10)

    def test_prior_same_day_legacy_publications_are_counted_not_erased(self):
        c=self.candidate(self.publish(self.collect()))
        other=self.root/'legacy.db';publication.initialize(other,self.p['version'],identity(self.p))
        legacy=copy.deepcopy(c);legacy.pop('recommendation_selection');legacy['run_id']='legacy'
        legacy['candidate_id']=candidate_identity(legacy)
        publication.publish(other,legacy,as_of=self.at,allow_synthetic=True)
        c=copy.deepcopy(c);c['sequence']+=100;c['run_id']='migrated';c['candidate_id']=candidate_identity(c)
        receipt=publication.publish(other,c,as_of=self.at,allow_synthetic=True)
        self.assertTrue(receipt['daily_selection']['legacy_day_over_limit'])
        self.assertEqual(receipt['daily_selection']['previously_exposed_count'],14)
        self.assertEqual(len(query.scope(other,'recommendations',self.at)['records']),10)
        with closing(sqlite3.connect(other)) as db:
            self.assertEqual(db.execute('SELECT count(*) FROM records WHERE generation_id=?',(legacy['candidate_id'],)).fetchone()[0],14)

    def test_subsequent_observation_is_not_same_day_and_cohort_not_overwritten(self):
        self.publish(self.collect())
        with closing(sqlite3.connect(self.a)) as db:before=db.execute('SELECT id,decision,metadata FROM selection_observations ORDER BY id').fetchall()
        self.publish(self.collect('same-day'))
        with closing(sqlite3.connect(self.a)) as db:self.assertEqual(before,db.execute('SELECT id,decision,metadata FROM selection_observations ORDER BY id').fetchall())
        self.at='2026-09-16T22:00:00+00:00'
        def stable_quote(url):
            from tests_terminal.universe_fixture import quote
            body=json.loads(quote(url))
            for row in body['output2']:row['stck_clpr']=str(float(row['stck_clpr'])+.5)
            return {'status':200,'body':json.dumps(body).encode()}
        self.publish(self.collect('next-day',sender=stable_quote))
        doc=next(x for x in query.documents(self.r,'performance') if x['id']=='selection-shadow')
        earlier=[r for r in doc['rows'] if r['cohort_day']==day(NOW)]
        self.assertTrue(all(r['state']=='observed' for r in earlier),[(r['state'],r['reason']) for r in earlier])
        self.assertTrue(all(r['observed_at']>r['decided_at'] for r in earlier))
