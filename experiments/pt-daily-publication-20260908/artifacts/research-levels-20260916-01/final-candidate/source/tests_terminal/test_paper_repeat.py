import copy,json,sqlite3,unittest
from contextlib import closing
from unittest.mock import patch
from terminal import service,paper_plan,query,paper_run_store
from tests_terminal.paper_repeat_fixture import RepeatFixture,slot,step,at
from tests_terminal.support import temporary


class PaperRepeat(unittest.TestCase):
    def setUp(self):
        self.tmp=temporary();self.addCleanup(self.tmp.cleanup);self.f=RepeatFixture(self.tmp.name)
        network=patch('urllib.request.urlopen',side_effect=AssertionError('offline only'));network.start();self.addCleanup(network.stop)

    def rows(self,table):
        with closing(sqlite3.connect(self.f.a)) as db:return db.execute('SELECT * FROM '+table).fetchall()

    def test_A1_future_ids_not_needed_binding_fixed_and_immutable(self):
        f=self.f;doc=f.repeat('register');self.assertEqual(doc['cursor'],0);self.assertFalse(self.rows('paper_plan_bindings'))
        waiting=f.repeat(through=at(10));self.assertEqual(waiting['state'],'waiting_input');self.assertEqual(waiting['cursor'],2)
        self.assertEqual(waiting['current_cycle'],'D1')
        cid=f.source(10,100);f.repeat(through=at(10),inputs={'d1':cid})
        binding=self.rows('paper_plan_bindings');self.assertEqual(binding[0][2],cid)
        other=f.source(10,101,'new-candidate')
        with self.assertRaisesRegex(ValueError,'input_binding_conflict'):f.repeat(through=at(10),inputs={'d1':other})
        self.assertEqual(binding,self.rows('paper_plan_bindings'))
        f.plan['declaration']['fee_buy']='1'
        with self.assertRaisesRegex(ValueError,'plan_ownership_or_identity_conflict'):f.repeat('register')

    def test_A2_ownership_live_direct_command_and_budget(self):
        f=self.f;req={'schema':'pt.paper_repeat.v1','mode':'live','synthetic':True,'action':'register','plan':f.plan}
        with self.assertRaisesRegex(ValueError,'isolated_paper_plan_only'):service.repeat_paper(f.a,f.r,req,isolated=True)
        f.repeat('register');f.plan['plan_id']='other'
        with self.assertRaisesRegex(ValueError,'ownership'):f.repeat('register')
        with self.assertRaisesRegex(ValueError,'evaluation_owned_by_plan'):f.declare()
        p=copy.deepcopy(f.plan);p['steps']=[step('hold'+str(i),9,'hold') for i in range(300)]
        with self.assertRaisesRegex(ValueError,'command_budget'):paper_plan.validate(p)
        p=copy.deepcopy(f.plan);p['declaration']['max_orders']=1
        with self.assertRaisesRegex(ValueError,'command_budget'):paper_plan.validate(p)

    def test_A2_plan_cannot_adopt_existing_evaluation_or_future_id_fields(self):
        f=self.f;f.declare()
        with self.assertRaisesRegex(ValueError,'existing_evaluation'):f.repeat('register')
        p=copy.deepcopy(f.plan);p['input_slots'][0]['candidate_id']='known-future'
        with self.assertRaisesRegex(ValueError,'input_slot_contract'):paper_plan.validate(p)
        p=copy.deepcopy(f.plan);p['steps'][0]['step_id']='$declare'
        with self.assertRaisesRegex(ValueError,'plan_step_contract'):paper_plan.validate(p)

    def test_B1_independent_repeated_accounting_and_same_cycle_replay(self):
        f=self.f;doc=f.repeat_all();m=doc['metrics']
        expected={'cash':'1817.000000','quantity':2,'cost_basis':'201.000000','realized_pnl':'18.000000','unrealized_pnl':'15.000000',
          'equity':'2033.000000','total_pnl':'33.000000','net_return_pct':'1.650000','fees':'3.000000','reserved':'0.000000','fill_count':2,'benchmark_return_pct':'-10.000000'}
        for k,v in expected.items():self.assertEqual(m[k],v,k)
        self.assertEqual(m['max_drawdown_pct'],'0.196367')
        before=self.rows('paper_simulation_events');outbox=self.rows('paper_simulation_outbox')
        summary=f.repeat(through=at(12));self.assertEqual(summary['state'],'completed');self.assertEqual(summary['cursor'],9)
        self.assertEqual(summary['last_attempt']['state'],'completed');self.assertEqual(summary['last_attempt']['reason'],'no_pending_commands')
        self.assertEqual(before,self.rows('paper_simulation_events'));self.assertEqual(outbox,self.rows('paper_simulation_outbox'))
        self.assertEqual(summary['last_normal_cycle']['cycle_id'],'D3');self.assertEqual(summary['open_orders'],0)

    def test_B2_interruptions_recover_in_new_runner_without_duplicate_effects(self):
        for checkpoint in ('after_command_prepare','after_intent_commit','after_fill_commit','after_publication_commit','before_progress_commit','after_progress_commit'):
            with self.subTest(checkpoint=checkpoint),temporary() as root:
                f=RepeatFixture(root);f.repeat('register')
                if checkpoint=='after_fill_commit':f.repeat(through=at(9))
                cid=f.source(10,100);tripped=[]
                def fail(name):
                    if name==checkpoint and not tripped:tripped.append(name);raise RuntimeError(name)
                with self.assertRaises(RuntimeError):f.repeat(through=at(10),inputs={'d1':cid},checkpoint=fail)
                self.assertEqual(f.run_summary()['state'],'interrupted')
                # Fresh call reconstructs state from DB; no runner object survives.
                req=f.repeat_requests[-1];result=service.repeat_paper(f.a,f.r,req,isolated=True)
                self.assertEqual(result['recovery_attempts'],1)
                for day,price in ((11,110),(12,108)):
                    cid=f.source(day,price);f.repeat(through=at(day),inputs={'d'+str(day-9):cid})
                self.assertEqual(f.current()['metrics']['total_pnl'],'33.000000');self.assertEqual(f.current()['metrics']['fill_count'],2)
                with closing(sqlite3.connect(f.a)) as db:self.assertEqual(db.execute('SELECT count(*) FROM paper_simulation_events').fetchone()[0],9)

    def test_B2_concurrent_execution_lock_and_stale_progress_cas(self):
        import threading
        from concurrent.futures import ThreadPoolExecutor
        f=self.f;f.repeat('register');started=threading.Event();release=threading.Event()
        def pause(name):
            if name=='after_command_prepare':started.set();release.wait(5)
        with ThreadPoolExecutor(max_workers=2) as pool:
            first=pool.submit(f.repeat,through=at(9),checkpoint=pause);self.assertTrue(started.wait(5))
            try:
                with self.assertRaisesRegex(ValueError,'plan_busy'):f.repeat(through=at(9))
            finally:release.set()
            first.result()
        self.assertEqual(len(self.rows('paper_simulation_events')),2)
        with paper_run_store.transaction(f.a) as db:
            p,s=paper_run_store.get(db,f.plan['plan_id']);stale=copy.deepcopy(s);paper_run_store.save(db,p,s)
            with self.assertRaisesRegex(ValueError,'progress_conflict'):paper_run_store.save(db,p,stale)

    def test_B3_failure_hold_old_replay_uses_original_event_not_latest_doc(self):
        f=self.f;f.plan['input_slots']=[slot('missing',10,'record_failure')]
        f.plan['steps']=[step('bad',10,'mark',input_slot='missing'),step('hold',10,'hold')]
        f.repeat('register');summary=f.repeat(through=at(10));self.assertEqual(summary['state'],'partial')
        self.assertEqual(f.current()['last_attempt']['state'],'hold')
        with closing(sqlite3.connect(f.a)) as db:req=json.loads(db.execute("SELECT request FROM paper_plan_commands WHERE step_id='bad'").fetchone()[0])
        latest=service.simulate_paper(f.a,f.r,req,isolated=True);self.assertEqual(latest['last_attempt']['state'],'hold')
        result=f.repeat('reconcile',step_id='bad')
        self.assertEqual(result['last_attempt']['state'],'blocked');self.assertEqual(result['last_issue']['event']['reason'],'price_input_missing')
        self.assertEqual(result['cursor'],3);self.assertEqual(len(self.rows('paper_simulation_events')),3)
        cid=f.source(10,100)
        with self.assertRaisesRegex(ValueError,'binding_conflict'):f.repeat(through=at(10),inputs={'missing':cid})

    def test_B3_finite_new_input_retry_retains_failure(self):
        f=self.f;f.plan['input_slots']=[slot('missing',10,'record_failure'),slot('later',11)]
        f.plan['steps']=[step('bad',10,'mark',input_slot='missing'),step('hold',10,'hold'),
          dict(step('retry',11,'mark',input_slot='later'),attempt=2,retry_of='bad')]
        f.repeat('register');f.repeat(through=at(10));cid=f.source(11,110)
        doc=f.repeat(through=at(11),inputs={'later':cid})
        events={x['step_id']:x['event'] for x in doc['recent_steps']}
        self.assertEqual(events['bad']['state'],'blocked');self.assertEqual(events['retry']['state'],'completed')
        self.assertNotEqual(events['bad']['command_id'],events['retry']['command_id']);self.assertEqual(doc['state'],'partial')

    def test_B3_future_binding_and_modified_bound_input_rejected(self):
        f=self.f;f.repeat('register');cid=f.source(11,110)
        result=f.repeat(through=at(10),inputs={'d1':cid});self.assertEqual(result['last_attempt']['reason'],'input_not_available_at_step')
        self.assertEqual(self.rows('paper_plan_bindings'),[])
        cid=f.source(10,100,'correct-day');f.repeat(through=at(10),inputs={'d1':cid})
        with closing(sqlite3.connect(f.a)) as db,db:
            c=json.loads(db.execute('SELECT payload FROM candidates WHERE id=?',(cid,)).fetchone()[0]);c['evaluated_at']=at(11)
            db.execute('UPDATE candidates SET payload=? WHERE id=?',(json.dumps(c),cid))
        with self.assertRaisesRegex(ValueError,'bound_input_modified'):f.repeat('reconcile',step_id='buy-fill')
        self.assertEqual(f.current()['metrics']['fill_count'],1)

    def test_C1_interventions_unknown_time_cost_and_idempotent_observation(self):
        f=self.f;summary=f.repeat('register');self.assertEqual(summary['interventions']['recorded_count'],0)
        self.assertIsNone(summary['interventions']['seconds']);self.assertIsNone(summary['interventions']['cost'])
        observation={'id':'inspection1','kind':'inspection'};f.repeat('intervention',observation=observation)
        summary=f.repeat('intervention',observation=observation);self.assertEqual(summary['interventions']['recorded_count'],1)
        self.assertIsNone(summary['interventions']['seconds'])
        with self.assertRaisesRegex(ValueError,'intervention_identity_conflict'):f.repeat('intervention',observation=dict(observation,kind='manual_resume'))
        before=self.rows('paper_plan_interventions');query.documents(f.r,'performance');self.assertEqual(before,self.rows('paper_plan_interventions'))

    def test_B2_real_process_exit_releases_stable_lock_and_recovers(self):
        import os,subprocess,sys
        f=self.f;f.repeat('register');f.repeat(through=at(9));cid=f.source(10,100)
        req={'schema':'pt.paper_repeat.v1','mode':'paper','synthetic':True,'action':'advance','plan_id':f.plan['plan_id'],'through':at(10),'inputs':{'d1':cid}}
        path=f.root/'request.json';path.write_text(json.dumps(req))
        code="import os,sys,json; from terminal import service\ndef stop(name):\n if name=='after_fill_commit':os._exit(77)\nservice.repeat_paper(sys.argv[1],sys.argv[2],json.load(open(sys.argv[3])),isolated=True,checkpoint=stop)"
        run=subprocess.run([sys.executable,'-B','-c',code,str(f.a),str(f.r),str(path)],env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1'),capture_output=True,timeout=20)
        self.assertEqual(run.returncode,77,run.stderr.decode())
        lock=next(f.a.parent.glob('paper-plan-*.lock'));inode=lock.stat().st_ino
        self.assertEqual(f.run_summary()['state'],'running')
        result=service.repeat_paper(f.a,f.r,req,isolated=True)
        self.assertEqual(result['recovery_attempts'],1);self.assertEqual(lock.stat().st_ino,inode)
        self.assertEqual(f.current()['metrics']['cash'],'1598.000000');self.assertEqual(f.current()['metrics']['fill_count'],1)
        self.assertEqual(len(self.rows('paper_simulation_events')),6)

    def test_B3_rate_limit_and_price_correction_preserve_last_normal_cycle(self):
        for kind in ('rate_limit','correction'):
            with self.subTest(kind=kind),temporary() as root:
                f=RepeatFixture(root);f.repeat('register');f.repeat(through=at(9))
                for day,price in ((10,100),(11,110)):
                    cid=f.source(day,price);f.repeat(through=at(day),inputs={'d'+str(day-9):cid})
                before=f.run_summary()['last_normal_cycle'];self.assertEqual(before['metrics']['equity'],'2037.000000')
                def correct(data):data['chart']['result'][0]['indicators']['quote'][0]['close'][-2]=111
                cid=f.source(12,108,limited=kind=='rate_limit',transform=correct if kind=='correction' else None)
                result=f.repeat(through=at(12),inputs={'d3':cid})
                self.assertEqual(result['last_issue']['event']['reason'],'provider_rate_limited' if kind=='rate_limit' else 'used_price_corrected')
                self.assertEqual(result['last_normal_cycle'],before);self.assertIsNone(f.current()['metrics']['equity'])
                self.assertEqual(f.current()['last_valid_result']['equity'],'2037.000000')

    def test_B3_old_input_and_unfinished_bar_never_become_current_fill(self):
        for kind in ('old','unfinished'):
            with self.subTest(kind=kind),temporary() as root:
                f=RepeatFixture(root)
                if kind=='old':
                    f.plan['steps']=[step('late-mark',14,'mark',input_slot='old')]
                    f.plan['input_slots']=[dict(slot('old',9),available_until=at(14))]
                    f.repeat('register');result=f.repeat(through=at(14),inputs={'old':f.initial})
                    self.assertEqual(result['last_issue']['event']['state'],'blocked')
                    self.assertEqual(result['last_issue']['event']['reason'],'calendar_out_of_coverage')
                else:
                    f.repeat('register');f.repeat(through=at(9))
                    def future(data):
                        from terminal.domain import instant
                        data['chart']['result'][0]['timestamp'][-1]=int(instant('2026-09-10T23:00:00Z').timestamp())
                    cid=f.source(10,100,transform=future);result=f.repeat(through=at(10),inputs={'d1':cid})
                    self.assertEqual(result['last_issue']['event']['state'],'blocked')
                    self.assertEqual(result['recent_steps'][2]['event']['reason'],'not_latest_completed_session')
                self.assertEqual(f.current()['metrics']['fill_count'],0)

    def test_B3_price_expiry_within_same_session_is_not_unknown_or_zero(self):
        from tests_terminal.test_autonomy import setup_policy
        def short_policy():
            p,m,response=setup_policy();p['price_contracts']['yahoo_chart']['max_age_seconds']=7200
            return p,m,response
        # Fix the policy before DB initialization/publication, not afterward.
        with temporary() as root,patch('tests_terminal.paper_simulation_fixture.setup_policy',side_effect=short_policy):
            f=RepeatFixture(root);late='2026-09-10T10:00:00+00:00'
            f.plan['input_slots']=[dict(slot('d1',10),available_until=late)]
            f.plan['steps']=[dict(step('mark',10,'mark',input_slot='d1'),as_of=late)]
            f.repeat('register');cid=f.source(10,100);result=f.repeat(through=late,inputs={'d1':cid})
            self.assertEqual(result['last_issue']['event']['reason'],'expired');self.assertIsNone(f.current()['metrics']['total_pnl'])

    def test_B3_expired_order_and_stopped_risk_not_round_success(self):
        f=self.f;f.plan['declaration']['order_ttl_seconds']=60
        f.plan['steps']=[step('buy',9,'order',side='buy',quantity=10),step('fill',10,'fill',input_slot='d1',order_step='buy')]
        f.repeat('register');f.repeat(through=at(9));cid=f.source(10,100);result=f.repeat(through=at(10),inputs={'d1':cid})
        self.assertEqual(result['state'],'partial');self.assertEqual(result['last_issue']['event']['state'],'expired');self.assertEqual(result['open_orders'],0)
        with temporary() as root:
            other=RepeatFixture(root);other.plan['steps']=[step('stop',9,'stop'),step('buy',9,'order',side='buy',quantity=1),step('hold',9,'hold')]
            other.repeat('register');result=other.repeat(through=at(9))
            self.assertEqual(result['last_issue']['event']['reason'],'risk_increase_stopped');self.assertEqual(other.current()['orders'],[])

    def test_B3_successful_attempt_does_not_execute_planned_retry(self):
        f=self.f;f.plan['input_slots']=[slot('d1',10),slot('d2',11)]
        f.plan['steps']=[step('mark',10,'mark',input_slot='d1'),dict(step('retry',11,'mark',input_slot='d2'),attempt=2,retry_of='mark')]
        f.repeat('register');cid=f.source(10,100);f.repeat(through=at(10),inputs={'d1':cid})
        result=f.repeat(through=at(11)) # Successful prior attempt needs no new input.
        self.assertEqual(result['recent_steps'][-1]['event']['state'],'skipped')
        self.assertEqual(len(self.rows('paper_simulation_events')),2)

    def test_B2_failed_publication_after_durable_event_does_not_advance_progress(self):
        f=self.f;f.repeat('register')
        from terminal import publication
        original=publication.publish_document
        def fail(path,table,key,doc):
            if doc.get('kind')=='paper_simulation':raise ValueError('synthetic_publication_failure')
            return original(path,table,key,doc)
        with patch.object(publication,'publish_document',side_effect=fail):
            with self.assertRaisesRegex(ValueError,'synthetic_publication_failure'):f.repeat(through=at(9))
        self.assertEqual(f.run_summary()['cursor'],0);self.assertEqual(len(self.rows('paper_simulation_events')),1)
        result=f.repeat(through=at(9));self.assertEqual(result['cursor'],2);self.assertEqual(len(self.rows('paper_simulation_events')),2)

    def test_C1_observed_zero_values_are_distinct_from_missing_and_bounded(self):
        f=self.f;f.repeat('register')
        observation={'id':'zero','kind':'inspection','started_at':'2026-01-01T00:00:00Z','ended_at':'2026-01-01T00:00:00Z','cost':'0','currency':'KRW','evidence_ref':'synthetic:observed-zero'}
        result=f.repeat('intervention',observation=observation)
        self.assertEqual(result['interventions']['seconds'],0);self.assertEqual(result['interventions']['cost'],'0.000000')
        bad=dict(observation,id='negative',cost='-1')
        with self.assertRaisesRegex(ValueError,'intervention_cost'):f.repeat('intervention',observation=bad)

    def test_C1_actual_http_pure_query_during_analysis_write_and_cli(self):
        import io
        from contextlib import redirect_stdout
        from fastapi.testclient import TestClient
        from terminal import cli
        from terminal.auth import Auth
        from terminal.web import create_app
        f=self.f;f.repeat('register');path=f.root/'repeat.json'
        path.write_text(json.dumps({'schema':'pt.paper_repeat.v1','mode':'paper','synthetic':True,'action':'advance','plan_id':f.plan['plan_id'],'through':at(9)}))
        with redirect_stdout(io.StringIO()):self.assertEqual(cli.main(['--root',str(f.root),'paper-repeat','--isolated','--input',str(path)]),0)
        auth=Auth('synthetic-secret-for-p2a-readonly',users={'viewer':{'active':True,'roles':['viewer']}})
        app=create_app(f.r,auth=auth,secure_cookie=False);before=f.r.read_bytes();events=self.rows('paper_simulation_events')
        with TestClient(app) as client,closing(sqlite3.connect(f.a)) as db:
            client.cookies.set('pt_session',auth.token({'username':'viewer','roles':['viewer'],'source':'local'}));db.execute('BEGIN IMMEDIATE')
            with patch('subprocess.Popen',side_effect=AssertionError('query cannot execute')):
                result=client.get('/api/performance');self.assertEqual(result.status_code,200)
                self.assertTrue(any(x.get('kind')=='paper_repeat' for x in result.json()['items']))
                self.assertEqual(client.get('/assets/paper-repeat.js').status_code,200)
            db.rollback()
        self.assertEqual(before,f.r.read_bytes());self.assertEqual(events,self.rows('paper_simulation_events'))

    def test_C1_older_repeat_projection_cannot_replace_progress(self):
        from terminal import publication
        f=self.f;before=f.repeat('register');after=f.repeat(through=at(9))
        publication.publish_document(f.r,'performance',before['id'],before)
        self.assertEqual(f.run_summary(),after)
        with self.assertRaisesRegex(ValueError,'projection_conflict'):
            publication.publish_document(f.r,'performance',after['id'],dict(after,cursor=0))

    def test_C2_dependencies_do_not_schedule_or_execute_from_query(self):
        import ast
        from pathlib import Path
        root=Path(__file__).resolve().parents[1]/'terminal'
        tree=ast.parse((root/'paper_plan.py').read_text())
        names={n.module for n in ast.walk(tree) if isinstance(n,ast.ImportFrom)}
        self.assertEqual(names,{'domain','paper_risk'})
        for name in ('query.py','web.py'):
            self.assertNotIn('paper_runner',(root/name).read_text());self.assertNotIn('repeat_paper',(root/name).read_text())
        tree=ast.parse((root/'service.py').read_text());cycle=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='cycle')
        self.assertNotIn('repeat_paper',ast.unparse(cycle));self.assertNotIn('paper_runner',ast.unparse(cycle))

    def test_A1_recovery_keeps_first_bound_candidate_when_newer_input_exists(self):
        f=self.f;f.repeat('register');f.repeat(through=at(9));original=f.source(10,100)
        def stop(name):
            if name=='after_command_prepare':raise RuntimeError('bound_before_use')
        with self.assertRaises(RuntimeError):f.repeat(through=at(10),inputs={'d1':original},checkpoint=stop)
        newer=f.source(10,150,'new-after-interruption');self.assertNotEqual(original,newer)
        f.repeat(through=at(10))
        self.assertEqual(f.current()['orders'][0]['fills'][0]['price'],'100.000000')
        self.assertEqual(self.rows('paper_plan_bindings')[0][2],original)

    def test_B2_persisted_plan_and_event_hash_tampering_rejected(self):
        f=self.f;f.repeat('register');f.repeat(through=at(9))
        with closing(sqlite3.connect(f.a)) as db,db:
            db.execute("UPDATE paper_simulation_events SET request_hash='tampered' WHERE command_id=?",(paper_plan.command_id(f.plan,'buy'),))
        with self.assertRaisesRegex(ValueError,'plan_event_hash_conflict'):f.repeat('reconcile',step_id='buy')
        self.assertEqual(f.run_summary()['cursor'],2);self.assertEqual(f.current()['metrics']['fill_count'],0)
        with closing(sqlite3.connect(f.a)) as db,db:
            changed=copy.deepcopy(f.plan);changed['declaration']['fee_buy']='0';db.execute('UPDATE paper_plans SET plan=?',(json.dumps(changed),))
        with self.assertRaisesRegex(ValueError,'plan_integrity'):f.repeat(through=at(10))
