import copy,json,sqlite3,unittest
from pathlib import Path
from contextlib import closing
from unittest.mock import patch
from terminal import service,publication,query,cli
from terminal import paper_risk as risk
from tests_terminal.support import temporary
from tests_terminal.paper_simulation_fixture import SimulationFixture,NOW


class PaperSimulation(unittest.TestCase):
    def setUp(self):
        self.tmp=temporary();self.addCleanup(self.tmp.cleanup);self.f=SimulationFixture(self.tmp.name)
        self.network=patch('urllib.request.urlopen',side_effect=AssertionError('no external calls'));self.network.start();self.addCleanup(self.network.stop)

    def counts(self):
        with closing(sqlite3.connect(self.f.a)) as db:
            return {t:db.execute('SELECT count(*) FROM '+t).fetchone()[0] for t in ('paper_simulation_events','paper_simulation_outbox','auto_paper_decisions','auto_paper_results')}

    def test_S1_actual_publication_risk_intent_partial_fill_and_cancel(self):
        f=self.f;f.declaration['max_fill_shares']=4;f.declare();oid=f.buy()
        cid=f.source(10,100);doc=f.run('fill','2026-09-10T08:10:00+00:00',intent_id=oid,price_candidate_id=cid)
        o=doc['orders'][0];self.assertEqual(o['status'],'partial');self.assertEqual(o['remaining'],6)
        self.assertEqual(o['fills'][0]['quantity'],4);self.assertEqual(doc['metrics']['cash'],'1598.000000')
        self.assertEqual(o['publication_id'],f.decision['publication_id']);self.assertEqual(o['decision_id'],f.decision['decision_id'])
        self.assertEqual(o['risk_receipt']['state'],'pass');self.assertGreater(o['fills'][0]['ended_at'],o['intent_at'])
        doc=f.run('cancel','2026-09-10T08:10:00+00:00',intent_id=oid)
        self.assertEqual(doc['metrics']['reserved'],'0.000000');self.assertEqual(doc['orders'][0]['status'],'cancelled')

    def test_S2_live_missing_policy_and_declared_identity_rejected(self):
        f=self.f;req=f.request('declare',declaration=f.declaration,decision_id=f.decision['decision_id'])
        for altered in (dict(req,mode='live'),dict(req,synthetic=False)):
            with self.assertRaisesRegex(ValueError,'isolated_paper'):service.simulate_paper(f.a,f.r,altered,isolated=True)
        with self.assertRaisesRegex(ValueError,'isolated_paper'):service.simulate_paper(f.a,f.r,req)
        f.declaration.pop('fee_buy')
        with self.assertRaisesRegex(ValueError,'declaration_incomplete'):f.declare()
        self.assertEqual(self.counts()['paper_simulation_events'],0)

    def test_S2_normal_hold_missing_price_and_zero_cash_are_distinct(self):
        f=self.f;f.declare();hold=f.run('hold');self.assertEqual(hold['last_attempt']['state'],'hold');self.assertEqual(hold['orders'],[])
        blocked=f.run('order',side='buy',quantity=20);self.assertEqual(blocked['last_attempt']['reason'],'cash_or_reservation_limit')
        oid=f.buy();unknown=f.run('fill',intent_id=oid)
        self.assertEqual(unknown['last_attempt']['reason'],'price_input_missing');self.assertEqual(unknown['orders'][0]['fills'],[])
        self.assertIsNone(unknown['metrics']['net_return_pct'])

    def test_S3_prior_bar_no_future_fill_or_client_verified_override(self):
        f=self.f;f.declare();oid=f.buy()
        doc=f.run('fill',intent_id=oid,price_candidate_id=f.initial,verified=True,price=1)
        self.assertEqual(doc['last_attempt']['state'],'unknown');self.assertEqual(doc['orders'][0]['fills'],[])
        self.assertEqual(doc['metrics']['cash'],'2000.000000')

    def test_S3_source_forgery_rejected(self):
        f=self.f;f.declare();oid=f.buy();cid=f.source(10,100)
        # Real persisted candidate tampering is detected; no trusting verified:true.
        with closing(sqlite3.connect(f.a)) as db,db:
            c=json.loads(db.execute('SELECT payload FROM candidates WHERE id=?',(cid,)).fetchone()[0]);(c['records']+c['excluded'])[0]['title']='tamper'
            db.execute('UPDATE candidates SET payload=? WHERE id=?',(json.dumps(c),cid))
        doc=f.run('fill','2026-09-10T08:10:00+00:00',intent_id=oid,price_candidate_id=cid)
        self.assertEqual(doc['last_attempt']['reason'],'price_candidate_integrity');self.assertEqual(doc['orders'][0]['fills'],[])

    def test_S3_future_collection_and_future_calendar_rejected(self):
        f=self.f;f.declare();oid=f.buy();cid=f.source(10,100)
        early=f.run('fill',intent_id=oid,price_candidate_id=cid)
        self.assertEqual(early['last_attempt']['reason'],'calendar_evidence_unverified')
        self.assertEqual(early['orders'][0]['fills'],[])
        # Rehashing the stored candidate is insufficient to legitimize altered raw price evidence.
        from terminal.domain import candidate_identity,canonical
        with closing(sqlite3.connect(f.a)) as db,db:
            c=json.loads(db.execute('SELECT payload FROM candidates WHERE id=?',(cid,)).fetchone()[0]);source=(c['records']+c['excluded'])[0]['sources'][0]
            source['collected_at']='2026-09-11T08:10:00Z';c['candidate_id']=candidate_identity(c);changed=c['candidate_id']
            db.execute('INSERT INTO candidates VALUES(?,?,?,?,?)',(changed,c['run_id'],canonical(c),NOW,None))
        doc=f.run('fill','2026-09-10T08:10:00+00:00',intent_id=oid,price_candidate_id=changed)
        self.assertEqual(doc['last_attempt']['reason'],'collection_time_order');self.assertEqual(doc['orders'][0]['fills'],[])

    def test_S3_used_price_correction_preserves_original_accounting_and_last_good(self):
        f=self.f;before=f.accounting();cid=f.source(12,109,'corrected-mark')
        doc=f.run('mark','2026-09-12T08:10:00+00:00',price_candidate_id=cid)
        self.assertEqual(doc['last_attempt']['reason'],'used_price_corrected')
        self.assertIsNone(doc['metrics']['equity']);self.assertEqual(doc['last_valid_result'],before['metrics'])
        self.assertEqual(doc['orders'],before['orders']);self.assertEqual(doc['metrics']['cash'],'1437.000000')

    def test_S4_loss_and_position_limits_expiry_and_reduction_while_stopped(self):
        f=self.f;f.declare();oid=f.buy();cid=f.source(10,100)
        f.run('fill','2026-09-10T08:10:00+00:00',intent_id=oid,price_candidate_id=cid);f.run('stop','2026-09-10T08:10:00+00:00')
        sell=f.run('order','2026-09-10T08:10:00+00:00',side='sell',quantity=10)
        self.assertEqual(sell['last_attempt']['state'],'open')
        oversell=f.run('order','2026-09-10T08:10:00+00:00',side='sell',quantity=1);self.assertEqual(oversell['last_attempt']['reason'],'oversell')
        # Pure risk independent boundary: loss includes fees, external deposits are not gains.
        state={'declaration':f.declaration,'orders':[],'cash':'500','quantity':1,'deposits':'0','stopped':False}
        self.assertIn('loss_limit',risk.assess(state,'buy',1,'100'))
        state.update(cash='10000',quantity=20);self.assertIn('position_limit',risk.assess(state,'buy',1,'100'))

    def test_S4_full_exit_clears_basis(self):
        f=self.f;f.accounting();sell=f.run('order','2026-09-12T08:10:00+00:00',side='sell',quantity=6)['last_attempt']['intent_id']
        cid=f.source(13,107);doc=f.run('fill','2026-09-13T08:10:00+00:00',intent_id=sell,price_candidate_id=cid)
        self.assertEqual(doc['metrics']['quantity'],0);self.assertEqual(doc['metrics']['cost_basis'],'0.000000')
        self.assertEqual(doc['metrics']['cash'],'2078.000000');self.assertEqual(doc['metrics']['total_pnl'],'78.000000')

    def test_S4_zero_volume_and_expiry_release_reservation(self):
        f=self.f;f.declaration['order_ttl_seconds']=90000;f.declare();oid=f.buy()
        def zero_volume(data):data['chart']['result'][0]['indicators']['quote'][0]['volume'][-1]=0
        cid=f.source(10,100,transform=zero_volume)
        doc=f.run('fill','2026-09-10T08:10:00+00:00',intent_id=oid,price_candidate_id=cid)
        self.assertEqual(doc['orders'][0]['status'],'unfilled');self.assertEqual(doc['orders'][0]['fills'],[])
        doc=f.run('fill','2026-09-11T08:10:00+00:00',intent_id=oid,price_candidate_id=cid)
        self.assertEqual(doc['orders'][0]['status'],'expired');self.assertEqual(doc['metrics']['reserved'],'0.000000')

    def test_S2_price_rate_limit_does_not_create_fill_and_preserves_evaluation(self):
        f=self.f;before=f.accounting();cid=f.source(13,107,limited=True)
        doc=f.run('mark','2026-09-13T08:10:00+00:00',price_candidate_id=cid)
        self.assertEqual(doc['last_attempt']['reason'],'provider_rate_limited');self.assertEqual(doc['last_valid_result'],before['metrics'])
        self.assertEqual(doc['orders'],before['orders']);self.assertIsNone(doc['metrics']['total_pnl'])

    def test_S3_basis_and_relevant_split_change_held_but_unrelated_metadata_accepted(self):
        f=self.f;before=f.accounting()
        def unrelated(data):data['chart']['result'][0]['meta']['synthetic_note']='unrelated revision'
        cid=f.source(12,108,'unrelated',transform=unrelated)
        doc=f.run('mark','2026-09-12T08:10:00+00:00',price_candidate_id=cid)
        self.assertEqual(doc['last_attempt']['state'],'completed');self.assertEqual(doc['metrics']['total_pnl'],'85.000000')
        from terminal.domain import instant
        def split(data):data['chart']['result'][0]['events']={'splits':{'s':{'date':instant('2026-09-10T01:00:00Z').timestamp(),'numerator':2,'denominator':1}}}
        cid=f.source(12,108,'split',transform=split)
        doc=f.run('mark','2026-09-12T08:10:00+00:00',price_candidate_id=cid)
        self.assertEqual(doc['last_attempt']['reason'],'used_price_basis_corrected');self.assertIsNone(doc['metrics']['equity'])
        # Pinning protects against a newly offered contract/currency too.
        f.p['version']='basis-change';f.p['price_contracts']['yahoo_chart']['price_basis']='another-basis'
        cid=f.source(13,107,'basis-change')
        doc=f.run('mark','2026-09-13T08:10:00+00:00',price_candidate_id=cid)
        self.assertEqual(doc['last_attempt']['reason'],'price_policy_changed')

    def test_S6_explicit_cli_and_actual_readonly_http_projection(self):
        import io
        from contextlib import redirect_stdout
        from fastapi.testclient import TestClient
        from terminal.auth import Auth
        from terminal.web import create_app
        f=self.f;req=f.request('declare',declaration=f.declaration,decision_id=f.decision['decision_id'])
        path=f.root/'synthetic-command.json';path.write_text(json.dumps(req))
        with redirect_stdout(io.StringIO()):self.assertEqual(cli.main(['--root',str(f.root),'paper-simulate','--isolated','--input',str(path)]),0)
        with self.assertRaisesRegex(ValueError,'isolated_paper'):cli.main(['--root',str(f.root),'paper-simulate','--input',str(path)])
        auth=Auth('synthetic-secret-long-enough-for-p1',users={'viewer':{'active':True,'roles':['viewer']}})
        app=create_app(f.r,auth=auth,secure_cookie=False)
        with TestClient(app) as client:
            client.cookies.set('pt_session',auth.token({'username':'viewer','roles':['viewer'],'source':'local'}))
            before=f.r.read_bytes()
            with patch('subprocess.Popen',side_effect=AssertionError('HTTP must not execute')):
                response=client.get('/api/performance');self.assertEqual(response.status_code,200)
                self.assertTrue(any(x.get('kind')=='paper_simulation' for x in response.json()['items']))
                self.assertEqual(client.get('/assets/paper-simulation.js').status_code,200)
            self.assertEqual(before,f.r.read_bytes())

    def test_S6_dependency_direction_keeps_pure_logic_and_readers_separate(self):
        import ast
        root=Path(__file__).resolve().parents[1]/'terminal'
        for file in ('paper_risk','paper_execution','paper_portfolio'):
            tree=ast.parse((root/(file+'.py')).read_text())
            names={n.name.split('.')[0] for node in ast.walk(tree) if isinstance(node,ast.Import) for n in node.names}
            names|={(node.module or '').split('.')[0] for node in ast.walk(tree) if isinstance(node,ast.ImportFrom)}
            self.assertFalse(names&{'sqlite3','urllib','subprocess','web','query','publication','paper_order_store'})
        for file in ('web','query'):
            self.assertNotIn('paper_simulation',(root/(file+'.py')).read_text())

    def test_S5_concurrent_requests_reserve_once_and_do_not_overspend(self):
        from concurrent.futures import ThreadPoolExecutor
        f=self.f;f.declare();req=f.request('order',side='buy',quantity=10)
        with ThreadPoolExecutor(max_workers=2) as pool:
            results=list(pool.map(lambda _:service.simulate_paper(f.a,f.r,req,isolated=True),range(2)))
        self.assertEqual(results[0],results[1]);self.assertEqual(len(f.current()['orders']),1)
        self.assertEqual(self.counts()['paper_simulation_events'],2)
        denied=f.run('order',side='buy',quantity=10);self.assertEqual(denied['last_attempt']['state'],'blocked')

    def test_S6_old_price_does_not_become_current_valuation_on_later_hold(self):
        f=self.f;before=f.accounting();doc=f.run('hold','2026-09-14T08:10:00+00:00')
        self.assertIsNone(doc['metrics']['equity']);self.assertEqual(doc['metrics']['valuation_reason'],'current_price_unverified')
        self.assertEqual(doc['last_valid_result'],before['metrics'])

    def test_S5_declaration_and_command_order_cannot_be_rewritten(self):
        f=self.f;f.declare()
        with self.assertRaisesRegex(ValueError,'immutable'):f.declare()
        doc=f.run('hold','2026-09-15T08:10:00+00:00');self.assertEqual(doc['last_attempt']['reason'],'command_time_order')
        doc=f.run('hold',NOW);self.assertEqual(doc['last_attempt']['state'],'hold')

    def test_S4_gap_resizes_within_original_reservation(self):
        f=self.f;f.declare();oid=f.buy();cid=f.source(10,150)
        doc=f.run('fill','2026-09-10T08:10:00+00:00',intent_id=oid,price_candidate_id=cid)
        self.assertEqual(doc['orders'][0]['fills'][0]['quantity'],8)
        self.assertEqual(doc['metrics']['cash'],'798.000000');self.assertGreaterEqual(risk.decimal(doc['metrics']['available_cash']),0)

    def test_S4_reservations_stop_and_oversell(self):
        f=self.f;f.declare();f.buy()
        blocked=f.run('order',side='buy',quantity=10);self.assertEqual(blocked['last_attempt']['state'],'blocked')
        f.run('stop');blocked=f.run('order',side='buy',quantity=1);self.assertEqual(blocked['last_attempt']['reason'],'risk_increase_stopped')
        f.run('resume');self.assertEqual(f.current()['last_attempt']['state'],'completed')
        f.run('order',side='sell',quantity=1);self.assertNotEqual(f.current()['last_attempt']['state'],'open')

    def test_S5_all_commit_interruptions_retry_without_duplicates(self):
        f=self.f;f.declare()
        def fail(name):
            if name==target:raise RuntimeError(name)
        for operation,fields,target,at in [('order',{'side':'buy','quantity':10},'after_intent_commit',NOW)]:
            req=f.request(operation,at,**fields)
            with self.assertRaises(RuntimeError):service.simulate_paper(f.a,f.r,req,isolated=True,checkpoint=fail)
            before=self.counts();doc=service.simulate_paper(f.a,f.r,req,isolated=True);self.assertEqual(before,self.counts())
        oid=doc['orders'][0]['intent_id'];cid=f.source(10,100);target='after_fill_commit'
        req=f.request('fill','2026-09-10T08:10:00+00:00',intent_id=oid,price_candidate_id=cid)
        with self.assertRaises(RuntimeError):service.simulate_paper(f.a,f.r,req,isolated=True,checkpoint=fail)
        before=self.counts();doc=service.simulate_paper(f.a,f.r,req,isolated=True);self.assertEqual(before,self.counts());self.assertEqual(doc['metrics']['cash'],'998.000000')
        target='after_publication_commit';req=f.request('hold','2026-09-10T08:10:00+00:00')
        with self.assertRaises(RuntimeError):service.simulate_paper(f.a,f.r,req,isolated=True,checkpoint=fail)
        before=self.counts();old=f.current();self.assertEqual(service.simulate_paper(f.a,f.r,req,isolated=True),old);self.assertEqual(before,self.counts())
        with self.assertRaisesRegex(ValueError,'identity_conflict'):service.simulate_paper(f.a,f.r,dict(req,operation='stop'),isolated=True)

    def test_S6_independent_accounting_2000_998_1437_85(self):
        doc=self.f.accounting();m=doc['metrics']
        for key,value in {'cash':'1437.000000','cost_basis':'601.200000','realized_pnl':'38.200000','unrealized_pnl':'46.800000',
                          'equity':'2085.000000','total_pnl':'85.000000','net_return_pct':'4.250000','fees':'3.000000'}.items():self.assertEqual(m[key],value,key)
        self.assertEqual(m['quantity'],6);self.assertEqual(m['filled_order_count'],2);self.assertEqual(m['fill_count'],2)
        self.assertAlmostEqual(float(m['max_drawdown_pct']),100*12/2097,places=6)

    def test_S6_missing_intermediate_mark_keeps_current_equity_but_unknown_drawdown(self):
        f=self.f;f.declare();oid=f.buy();cid=f.source(10,100)
        f.run('fill','2026-09-10T08:10:00+00:00',intent_id=oid,price_candidate_id=cid)
        cid=f.source(12,108);doc=f.mark(12,cid)
        self.assertIsNotNone(doc['metrics']['equity']);self.assertIsNone(doc['metrics']['max_drawdown_pct']);self.assertEqual(len(doc['metrics']['missing_valuation_slots']),2)

    def test_S6_deposit_not_profit_and_old_projection_cannot_replace_new(self):
        f=self.f;old=f.accounting();doc=f.run('deposit','2026-09-12T08:10:00+00:00',amount='500')
        self.assertEqual(doc['metrics']['equity'],'2585.000000');self.assertEqual(doc['metrics']['total_pnl'],'85.000000')
        self.assertIsNone(doc['metrics']['net_return_pct']);self.assertIsNone(doc['metrics']['max_drawdown_pct'])
        publication.publish_document(f.r,'performance',old['id'],old);self.assertEqual(f.current(),doc)

    def test_S6_readonly_query_during_analysis_write_and_existing_observation_untouched(self):
        f=self.f;before=next(d for d in query.documents(f.r,'performance') if d['id']=='automatic-eod');f.declare();f.run('hold')
        with closing(sqlite3.connect(f.a)) as db:
            db.execute('BEGIN IMMEDIATE')
            with patch('subprocess.Popen',side_effect=AssertionError('GET process')):
                doc=f.current();self.assertEqual(doc['last_attempt']['state'],'hold')
            db.rollback()
        self.assertEqual(next(d for d in query.documents(f.r,'performance') if d['id']=='automatic-eod'),before)

if __name__=='__main__':unittest.main()
