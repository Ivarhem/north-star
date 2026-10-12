import copy
import json
import sqlite3
import unittest
from contextlib import closing
from datetime import datetime,timedelta,timezone
from pathlib import Path
from unittest.mock import patch
from terminal import acquisition,service,query,analysis_store
from terminal.analysis import analyze
from terminal.domain import identity
from terminal.ingestion import normalize
from terminal.producer import produce
from terminal.research_price_plan import build,VERSION
from terminal.session_calendar import evaluation_policy
from tests_terminal.test_autonomy import setup_policy,loader,NOW
from tests_terminal.support import temporary


def input_fixture(count=20,scale=1):
    p,m,response=setup_policy()
    data=response['chart']['result'][0];end=datetime(2026,9,9,tzinfo=timezone.utc)
    values=[100+i for i in range(count-1)]+[125]
    data['timestamp']=[int((end-timedelta(days=count-1-i)).timestamp()) for i in range(count)]
    data['indicators']['quote'][0]={'close':[v*scale for v in values],'volume':[100000]*count}
    data['meta']['longName']='합성 연구기업';data['meta']['tradingPeriods']={}
    return p,m,response


class ResearchPlan(unittest.TestCase):
    def setUp(self):
        self.tmp=temporary();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
        self.p,self.m,self.response=input_fixture()
        self.a,self.r=self.root/'a.db',self.root/'r.db';service.initialize(self.a,self.r,self.p)

    def raw(self,run='plan',response=None,at=NOW):
        b=acquisition.collect(self.a,self.m,run,policy=self.p,calendar_loader=loader,clock=lambda:at,
                              fetcher=lambda *_:{'status':200,'body':json.dumps(response or self.response).encode()})
        return produce(b)

    def projected(self):
        raw=normalize(self.raw());c=analyze(raw,self.p,NOW,calendar_verified=True)
        record=c[0]['records'][0]
        policy=evaluation_policy(self.p,raw['calendar_evidence'],raw['run_id'],NOW,True)
        return record,policy

    def test_formula_twenty_and_twenty_one_and_scale(self):
        for count,scale,stop in [(20,1,100),(21,1,101),(20,10,1000)]:
            with self.subTest(count=count,scale=scale):
                _,_,response=input_fixture(count,scale)
                raw=normalize(self.raw(f'formula-{count}-{scale}',response))
                plan=analyze(raw,self.p,NOW,calendar_verified=True)[0]['records'][0]['research_price_plan']
                self.assertEqual(plan['state'],'calculated',plan)
                self.assertEqual((plan['P'],plan['S'],plan['T']),(125*scale,stop,125*scale+2*(125*scale-stop)))
                self.assertEqual(plan['input_count'],20);self.assertEqual(plan['future_evaluation']['state'],'not_started')
                self.assertEqual(plan['version'],VERSION)

    def test_actual_store_reread_publication_query_and_schema_unchanged(self):
        def schema(path):
            with closing(sqlite3.connect(path)) as db:return db.execute("SELECT type,name,sql FROM sqlite_master ORDER BY name").fetchall()
        schemas=[schema(self.a),schema(self.r)]
        result=service.cycle(self.a,self.r,self.raw(),policy=self.p,as_of=NOW,isolated=True)
        r=query.scope(self.r,'recommendations',NOW)['records'][0];plan=r['research_price_plan']
        self.assertEqual((r['price_reference']['analysis_price'],r['price_reference']['target_price'],r['price_reference']['stop_price']),(125,175,100))
        self.assertEqual(r['price_reference']['research_plan_id'],plan['plan_id'])
        self.assertEqual(plan['raw_hash'],r['sources'][0]['raw_hash'])
        self.assertIsNotNone(plan['generated_at'])
        self.assertEqual(plan['future_evaluation']['not_before_at'],plan['generated_at'])
        self.assertEqual(plan['plan_id'],identity({k:v for k,v in plan.items() if k!='plan_id'}))
        saved=analysis_store.candidate(self.a,result['receipts'][0]['candidate_id'])['records'][0]
        self.assertEqual(saved['research_price_plan'],plan)
        self.assertEqual(query.evidence(self.r,r['record_id'],NOW)['research_price_plan'],plan)
        self.assertEqual(schemas,[schema(self.a),schema(self.r)])

    def test_first_binding_retry_changed_input_and_old_generation_immutable(self):
        raw=self.raw();result=service.cycle(self.a,self.r,raw,policy=self.p,as_of=NOW,isolated=True)
        cid=result['receipts'][0]['candidate_id'];old=analysis_store.candidate(self.a,cid)
        rerun=service.cycle(self.a,self.r,raw,policy=self.p,as_of=NOW,isolated=True)
        self.assertTrue(rerun['receipts'][0]['reused']);self.assertEqual(old,analysis_store.candidate(self.a,cid))
        # Reconfirmation does not recalculate the first bound plan or its wall-clock timestamp.
        later=self.raw('reconfirmed',at='2026-09-09T08:15:00+00:00')
        service.cycle(self.a,self.r,later,policy=self.p,as_of='2026-09-09T08:15:00+00:00',isolated=True)
        again=query.scope(self.r,'recommendations',NOW)['records'][0]['research_price_plan']
        self.assertEqual(old['records'][0]['research_price_plan'],again)
        newer=copy.deepcopy(self.response);newer['chart']['result'][0]['indicators']['quote'][0]['close'][-1]=126
        later_at='2026-09-09T08:16:00+00:00'
        service.cycle(self.a,self.r,self.raw('changed-input',newer,at=later_at),policy=self.p,as_of=later_at,isolated=True)
        self.assertEqual(old,analysis_store.candidate(self.a,cid))
        self.assertEqual(old['records'][0]['research_price_plan']['P'],125)
        self.assertEqual(query.scope(self.r,'recommendations',NOW)['records'][0]['research_price_plan']['P'],126)

    def test_delayed_first_binding_strict_future_boundary_and_retry(self):
        raw=self.raw();first='2026-09-12T06:30:00+00:00'
        with patch('terminal.analysis_store.utcnow',return_value=first):
            result=service.cycle(self.a,self.r,raw,policy=self.p,as_of=NOW,isolated=True)
        cid=result['receipts'][0]['candidate_id'];saved=analysis_store.candidate(self.a,cid)
        plan=saved['records'][0]['research_price_plan'];future=plan['future_evaluation']
        self.assertEqual(plan['basis_trading_day'],'2026-09-09')
        self.assertEqual(plan['analysis_completed_at'],NOW)
        self.assertEqual(future['not_before_at'],first)
        self.assertEqual(future['start'],'first_20_sessions_after_basis_day_and_first_binding')
        self.assertEqual(future['start_contract_version'],'after_first_binding_v1')
        self.assertEqual((future['trading_day_comparison'],future['session_close_comparison']),('>','>'))
        # Interpret the stored contract on synthetic session ends, not a new evaluation engine.
        # Pre-binding Sep10/11 and equal-to-binding Sep12 cannot become prospective results.
        sessions=[{'day':f'2026-09-{day:02d}','close':f'2026-09-{day:02d}T06:30:00+00:00'} for day in range(9,15)]
        eligible=[s['day'] for s in sessions if s['day']>plan['basis_trading_day'] and datetime.fromisoformat(s['close'])>datetime.fromisoformat(future['not_before_at'])]
        self.assertEqual(eligible,['2026-09-13','2026-09-14'])
        self.assertEqual(future['sessions'],20);self.assertEqual(future['state'],'not_started')
        self.assertEqual((plan['P'],plan['S'],plan['T']),(125,100,175))
        with patch('terminal.analysis_store.utcnow',return_value='2026-09-15T10:00:00+00:00'):
            replay=service.cycle(self.a,self.r,raw,policy=self.p,as_of=NOW,isolated=True)
        self.assertTrue(replay['receipts'][0]['reused'])
        self.assertEqual(saved,analysis_store.candidate(self.a,cid))
        self.assertEqual(query.scope(self.r,'recommendations',NOW)['records'][0]['research_price_plan'],plan)

    def test_previously_bound_legacy_plan_is_not_retrofitted(self):
        raw=self.raw();result=service.cycle(self.a,self.r,raw,policy=self.p,as_of=NOW,isolated=True)
        cid=result['receipts'][0]['candidate_id'];old_candidate=analysis_store.candidate(self.a,cid)
        # Seed only the isolated analysis JSON with the exact historical future-contract shape.
        with closing(sqlite3.connect(self.a)) as db,db:
            aid=old_candidate['analysis_id'];stored=json.loads(db.execute('SELECT payload FROM analyses WHERE id=?',(aid,)).fetchone()[0])
            plans=stored['research_price_plans'];key=next(iter(plans));legacy=plans[key]
            legacy['future_evaluation']={'state':'not_started','sessions':20,'start':'first_completed_session_after_basis_trading_day','basis':'completed_close_not_intraday_touch_or_fill','target_comparison':'>=','stop_comparison':'<='}
            legacy.pop('plan_id');legacy['plan_id']=identity(legacy)
            db.execute('UPDATE analyses SET payload=? WHERE id=?',(json.dumps(stored),aid))
        replay=service.cycle(self.a,self.r,raw,policy=self.p,as_of=NOW,isolated=True)
        reread=analysis_store.candidate(self.a,replay['receipts'][0]['candidate_id'])['records'][0]['research_price_plan']
        self.assertEqual(reread,legacy);self.assertNotIn('not_before_at',reread['future_evaluation'])
        self.assertEqual(old_candidate,analysis_store.candidate(self.a,cid))

    def test_bad_windows_no_correction_and_no_selection_change(self):
        record,policy=self.projected()
        def mutate(kind,r):
            s=r['sources'][0];rows=s['raw']['observations']
            if kind=='short':rows.pop(0)
            elif kind=='duplicate':rows[1]=copy.deepcopy(rows[0])
            elif kind=='reverse':rows[0],rows[1]=rows[1],rows[0]
            elif kind=='gap':rows[0].update(trading_day='2026-08-20',at='2026-08-20T00:00:00+00:00',session_close_at='2026-08-20T06:30:00+00:00')
            elif kind=='future':rows[0]['trading_day']='2026-09-10';rows[0]['at']='2026-09-10T00:00:00+00:00'
            elif kind=='bad-price':rows[0]['close']=-1
            elif kind=='currency':rows[0]['currency']='USD'
            elif kind=='basis':rows[0]['price_basis']='dividend_adjusted'
            elif kind=='missing-basis':s['price_basis']=None
            elif kind=='zero-risk':
                for row in rows:row['close']=125
            elif kind=='rounding':
                for i,row in enumerate(rows):row['close']=1+i*0.000000001
            elif kind=='large-display':
                for i,row in enumerate(rows):row['close']=10**20+i
            elif kind=='split':s['raw']['provider_response']['chart']['result'][0]['events']={'splits':{'1':{'date':int(datetime(2026,9,8,tzinfo=timezone.utc).timestamp())}}}
            s['raw_hash']=identity(s['raw'])
        reasons={'short':'research_history_insufficient','duplicate':'research_duplicate_or_reversed_days','reverse':'research_duplicate_or_reversed_days','gap':'research_expected_session_missing','future':'research_session_incomplete_or_future','bad-price':'price_quality_invalid','currency':'research_price_basis_conflict','basis':'research_price_basis_conflict','missing-basis':'research_price_basis_unverified','zero-risk':'research_zero_risk_distance','rounding':'research_rounding_relation_invalid','split':'research_corporate_action_incomparable'}
        reasons['large-display']='research_rounding_relation_invalid'
        for case,reason in reasons.items():
            with self.subTest(case=case):
                r=copy.deepcopy(record);mutate(case,r);plan=build(r,policy,NOW)
                self.assertEqual(plan['state'],'unavailable',plan);self.assertEqual(plan['reason'],reason)
                self.assertIsNone(plan['S']);self.assertIsNone(plan['T'])
                self.assertEqual(r['qualification'],record['qualification'])

    def test_hash_collection_clock_grace_and_contract_conflicts(self):
        record,policy=self.projected()
        for case in ['hash','clock','grace','currency','intraday']:
            r=copy.deepcopy(record);p=copy.deepcopy(policy);s=r['sources'][0]
            if case=='hash':s['raw_hash']='forged'
            elif case=='clock':s['collected_at']='2026-09-09T08:20:00Z'
            elif case=='grace':r['analysis_completed_at']='2026-09-09T07:00:00Z';s['collected_at']='2026-09-09T07:00:00Z'
            elif case=='currency':s['currency']='USD'
            else:s['kind']='intraday_price'
            with self.subTest(case=case):self.assertEqual(build(r,p,NOW)['state'],'unavailable')

    def test_publication_interruption_keeps_first_bound_plan_and_no_partial_query(self):
        def fail():raise RuntimeError('synthetic-before-pointer')
        with self.assertRaisesRegex(RuntimeError,'synthetic-before-pointer'):
            service.cycle(self.a,self.r,self.raw(),policy=self.p,as_of=NOW,isolated=True,fault=fail)
        self.assertIsNone(query.scope(self.r,'recommendations',NOW)['current'])
        cid=analysis_store.pending(self.a)[0]
        plan=analysis_store.candidate(self.a,cid)['records'][0]['research_price_plan']
        service.recover(self.a,self.r,isolated=True,as_of=NOW)
        self.assertEqual(query.scope(self.r,'recommendations',NOW)['records'][0]['research_price_plan'],plan)

    def test_no_selection_order_or_query_module_consumes_research_plan(self):
        import ast
        root=Path(__file__).resolve().parents[1]/'terminal'
        for module in ('producer','qualification','policy','prices','auto_performance','paper_risk','paper_execution','paper_portfolio','paper_simulation','paper_runner','query','web'):
            tree=ast.parse((root/(module+'.py')).read_text())
            for node in ast.walk(tree):
                if isinstance(node,ast.ImportFrom):self.assertNotEqual(node.module,'research_price_plan',module)
                if isinstance(node,ast.Constant) and isinstance(node.value,str):
                    self.assertNotIn('research_price_plan',node.value,module)

    def test_authenticated_readonly_http_returns_same_fixed_plan(self):
        from unittest.mock import patch
        from fastapi.testclient import TestClient
        from terminal.auth import Auth
        from terminal.web import create_app
        service.cycle(self.a,self.r,self.raw(),policy=self.p,as_of=NOW,isolated=True)
        record=query.scope(self.r,'recommendations',NOW)['records'][0]
        auth=Auth('synthetic-plan-secret-long-enough',users={'reader':{'active':True,'roles':['viewer']}})
        before=[self.a.read_bytes(),self.r.read_bytes()]
        with TestClient(create_app(self.r,auth=auth,secure_cookie=False)) as client:
            self.assertEqual(client.get('/api/overview').status_code,401)
            client.cookies.set('pt_session',auth.token({'username':'reader','roles':['viewer'],'source':'local'}))
            with patch('terminal.research_price_plan.build',side_effect=AssertionError('GET calculation')),patch('urllib.request.urlopen',side_effect=AssertionError('GET network')):
                overview=client.get('/api/overview');self.assertEqual(overview.status_code,200)
                detail=client.get('/api/evidence/'+record['record_id']);self.assertEqual(detail.status_code,200)
                self.assertEqual(detail.json()['research_price_plan'],record['research_price_plan'])
                self.assertEqual(overview.json()['scopes']['recommendations']['records'][0]['price_reference']['target_price'],175)
        self.assertEqual(before,[self.a.read_bytes(),self.r.read_bytes()])

if __name__=='__main__':unittest.main()
