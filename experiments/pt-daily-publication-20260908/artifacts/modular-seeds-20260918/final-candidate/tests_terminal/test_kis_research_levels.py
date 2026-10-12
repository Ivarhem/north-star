"""CR014 synthetic-only actual KIS acquisition and persisted research plan tests."""
import copy,json,unittest
from unittest.mock import patch
from terminal import analysis_store,publication,query,service
from terminal.analysis import analyze
from terminal.ingestion import normalize
from terminal.producer import produce
from terminal.domain import identity
from terminal.session_calendar import evaluation_policy
from terminal.research_price_plan import build,KIS_VERSION,KIS_COMPARISON
from tests_terminal import test_kis_prices as kis_tests, test_universe as universe_tests
from tests_terminal.test_kis_prices import NOW,response


def adjusted(test):
    test.p['version']='synthetic-kis-adjusted-research-v1'
    test.p['price_contracts']['kis_daily']['price_basis']='kis_adjusted_close'
    publication.set_policy(test.r,test.p['version'],identity(test.p))


class KISResearchLevels(unittest.TestCase):
    def setUp(self):
        self.t=kis_tests.KISPrices();self.t.setUp();self.addCleanup(self.t.doCleanups)
        adjusted(self.t)

    def records(self):
        bundle=self.t.collect();self.t.publish(bundle)
        return query.scope(self.t.r,'recommendations',NOW)['records'],bundle

    def projected(self):
        raw=normalize(produce(self.t.collect()))
        records=analyze(raw,self.t.p,NOW,calendar_verified=True)[0]['records']
        policy=evaluation_policy(self.t.p,raw['calendar_evidence'],raw['run_id'],NOW,True)
        return records,policy,raw

    def test_kr_us_pipeline_numeric_reloaded_binding_and_readonly_http(self):
        from fastapi.testclient import TestClient
        from terminal.auth import Auth
        from terminal.web import create_app
        records,bundle=self.records();self.assertEqual(len(records),2)
        for r in records:
            p=r['research_price_plan'];s=r['sources'][0]
            self.assertEqual(r['assessment']['state'],'eligible')
            self.assertEqual((p['P'],p['S'],p['T']),(125,100,175))
            self.assertEqual(p['version'],KIS_VERSION)
            self.assertEqual(p['comparison']['version'],KIS_COMPARISON)
            self.assertEqual(p['comparison']['body_sha256'],s['raw']['provider_body_sha256'])
            self.assertEqual(s['raw']['corporate_action_comparability'],'unknown')
            self.assertEqual(p['future_evaluation']['not_before_at'],p['generated_at'])
            self.assertEqual(p['plan_id'],identity({k:v for k,v in p.items() if k!='plan_id'}))
            self.assertEqual(query.evidence(self.t.r,r['record_id'],NOW)['research_price_plan'],p)
        before=query.scope(self.t.r,'recommendations',NOW)
        replay=self.t.publish(bundle);self.assertTrue(all(r['reused'] for r in replay['receipts']))
        self.assertEqual(before['records'],query.scope(self.t.r,'recommendations',NOW)['records'])
        cid=replay['receipts'][0]['candidate_id']
        saved={r['record_id']:r['research_price_plan'] for r in analysis_store.candidate(self.t.a,cid)['records']}
        self.assertEqual(saved,{r['record_id']:r['research_price_plan'] for r in records})
        auth=Auth('synthetic-research-secret-long-enough',users={'reader':{'active':True,'roles':['viewer']}})
        before=[p.read_bytes() for p in (self.t.a,self.t.r)]
        with TestClient(create_app(self.t.r,auth=auth,secure_cookie=False)) as client:
            self.assertEqual(client.get('/api/overview').status_code,401)
            client.cookies.set('pt_session',auth.token({'username':'reader','roles':['viewer'],'source':'local'}))
            with patch('terminal.research_price_plan.build',side_effect=AssertionError('GET calculation')),patch('terminal.acquisition.collect',side_effect=AssertionError('GET collection')):
                got=client.get('/api/evidence/'+records[0]['record_id'])
                self.assertEqual(got.status_code,200)
                self.assertEqual(got.json()['research_price_plan'],records[0]['research_price_plan'])
        self.assertEqual(before,[p.read_bytes() for p in (self.t.a,self.t.r)])

    def test_original_old_plans_unchanged_when_adjusted_policy_activated(self):
        old=kis_tests.KISPrices();old.setUp();self.addCleanup(old.doCleanups)
        result=old.publish(old.collect());cid=result['receipts'][0]['candidate_id']
        saved=analysis_store.candidate(old.a,cid)
        for r in saved['records']:
            self.assertEqual(r['research_price_plan']['reason'],'research_corporate_action_unverified')
        adjusted(old);old.publish(old.collect(run='adjusted'))
        self.assertEqual(analysis_store.candidate(old.a,cid),saved)
        self.assertTrue(all(r['price_reference']['target_price']==175 for r in query.scope(old.r,'recommendations',NOW)['records']))

    def test_same_input_qualification_and_candidates_unchanged_except_display_plan(self):
        _,_,raw=self.projected()
        new=analyze(raw,self.t.p,NOW,calendar_verified=True)
        original_build=build
        def held(record,policy,at):
            p=original_build(record,policy,at)
            return dict(p,state='unavailable',reason='research_corporate_action_unverified',P=None,S=None,R=None,T=None)
        with patch('terminal.analysis.research_plan',side_effect=held):
            held_result=analyze(raw,self.t.p,NOW,calendar_verified=True)
        def selection(candidates):
            out=copy.deepcopy(candidates)
            for c in out:
                c.pop('candidate_id',None)
                for r in c['records']+c['excluded']:
                    r.pop('research_price_plan',None);r.pop('price_reference',None)
            return out
        self.assertEqual(selection(new),selection(held_result))

    def test_forged_modes_body_source_mixed_and_incompatible_rejected(self):
        records,p,_=self.projected()
        for record in records:
            for kind in ('mode','body','source','mixed','incompatible','hash','claimed_actions','missing_request_time'):
                r=copy.deepcopy(record);s=r['sources'][0];raw=s['raw']
                if kind=='mode':raw['request']['params']['FID_ORG_ADJ_PRC' if s['market']=='KR' else 'MODP']='1' if s['market']=='KR' else '0'
                if kind=='body':raw['provider_body_text']=raw['provider_body_text'].replace('125','126')
                if kind=='source':s['symbol']='FORGED'
                if kind=='mixed':raw['observations'][0]['price_basis']='kis_original_close'
                if kind=='incompatible':raw['comparison_incompatible']=True
                if kind=='claimed_actions':raw['corporate_action_comparability']='verified'
                if kind=='missing_request_time':raw['request'].pop('request_at')
                s['raw_hash']='forged' if kind=='hash' else identity(raw)
                with self.subTest(market=s['market'],kind=kind):
                    plan=build(r,p,NOW)
                    self.assertEqual(plan['state'],'unavailable',plan)
                    self.assertIsNone(plan['T']);self.assertIsNone(plan['S'])

    def test_same_response_flat_and_rounding_rejected_without_correcting_prices(self):
        for value,reason in [('flat','research_zero_risk_distance'),('tiny','research_rounding_relation_invalid')]:
            docs={}
            for symbol in ('005930.KS','NVDA'):
                d=response(symbol);key='stck_clpr' if symbol.endswith('.KS') else 'clos'
                for i,row in enumerate(d['output2']):row[key]=str(125 if value=='flat' else 1+(20-i)*.000000001)
                docs[symbol]=d
            raw=normalize(produce(self.t.collect(docs,run=value)))
            rows=analyze(raw,self.t.p,NOW,calendar_verified=True)[0]
            records=rows['records']+rows['excluded'];self.assertEqual(len(records),2)
            for record in records:
                self.assertEqual(record['research_price_plan']['reason'],reason)

    def test_adjusted_incomplete_missing_duplicate_and_mixed_response_never_publishes(self):
        for kind in ('short','future','gap','duplicate','mixed'):
            docs={}
            for symbol in ('005930.KS','NVDA'):
                d=response(symbol);rows=d['output2'];key='stck_bsop_date' if symbol.endswith('.KS') else 'xymd'
                if kind=='short':rows.pop()
                if kind=='future':rows[0][key]='20260910'
                if kind=='gap':rows[-1][key]='20260820'
                if kind=='duplicate':rows[1]=copy.deepcopy(rows[0])
                if kind=='mixed':rows[1]['price_basis']='kis_original_close'
                docs[symbol]=d
            bundle=self.t.collect(docs,run=kind);self.t.publish(bundle)
            group=query.scope(self.t.r,'recommendations',NOW)
            with self.subTest(kind=kind):
                self.assertEqual(group['records'],[])
                self.assertIsNone(group['current'])
                self.assertEqual(bundle['scopes']['recommendations'],'failed')

    def test_universe_latest_twenty_of_hundred_and_old_original_cache_rejected(self):
        t=universe_tests.UniverseCycle();t.setUp();self.addCleanup(t.doCleanups)
        t.publish(t.collect());count=len(t.calls)
        adjusted(t)
        bundle=t.collect('adjusted-new-policy')
        self.assertEqual(len(t.calls),2*count)
        self.assertEqual(sum(c['cache_reused'] for c in bundle['universe_evidence']['markets'].values()),0)
        t.publish(bundle)
        rows=query.scope(t.r,'recommendations',t.at)['records'];self.assertEqual(len(rows),17)
        for r in rows:
            p=r['research_price_plan'];s=r['sources'][0]
            self.assertEqual(len(s['raw']['history_observations']),100)
            self.assertEqual((p['P'],p['S'],p['T']),(149.5,140,168.5))
            self.assertEqual(p['input_count'],20)
            self.assertEqual(p['input_window_hash'],identity(s['raw']['history_observations'][-20:]))


if __name__=='__main__':unittest.main()
