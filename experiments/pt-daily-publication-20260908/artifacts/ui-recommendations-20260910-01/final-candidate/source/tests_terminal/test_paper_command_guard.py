"""Managed runner-only terminal commands must never create a later P1 event."""
import json,sqlite3,unittest
from contextlib import closing
from unittest.mock import patch
from terminal import service,paper_simulation
from tests_terminal.paper_repeat_fixture import RepeatFixture,slot,step,at
from tests_terminal.support import temporary


class CommandGuard(unittest.TestCase):
    def setUp(self):
        network=patch('urllib.request.urlopen',side_effect=AssertionError('offline only'))
        network.start();self.addCleanup(network.stop)

    def request(self,f,name):
        with closing(sqlite3.connect(f.a)) as db:
            row=db.execute('SELECT request,event FROM paper_plan_commands WHERE step_id=?',(name,)).fetchone()
        return (json.loads(row[0]),json.loads(row[1]) if row[1] else None) if row else (None,None)

    def snapshot(self,f):
        with closing(sqlite3.connect(f.a)) as db:
            data={t:db.execute('SELECT * FROM '+t+' ORDER BY 1,2').fetchall() for t in ('paper_simulations','paper_simulation_events','paper_simulation_outbox')}
        return data,f.current(),f.r.read_bytes()

    def deny_unchanged(self,f,req):
        before=self.snapshot(f)
        with self.assertRaisesRegex(ValueError,'managed_command_not_executable'):service.simulate_paper(f.a,f.r,req,isolated=True)
        self.assertEqual(before,self.snapshot(f))

    def plan(self,f,with_retry=True):
        f.plan['input_slots']=[slot('first',10),slot('later',11)]
        f.plan['steps']=[step('first-mark',10,'mark',input_slot='first')]
        if with_retry:f.plan['steps'].append(dict(step('retry',11,'mark',input_slot='later'),attempt=2,retry_of='first-mark'))
        f.plan['steps'].append(step('next-hold',12,'hold'))
        f.repeat('register');cid=f.source(10,100)
        return cid

    def test_skipped_exact_request_rejected_with_and_without_retry_input(self):
        for supplied in (False,True):
            with self.subTest(supplied=supplied),temporary() as root:
                f=RepeatFixture(root);cid=self.plan(f);f.repeat(through=at(10),inputs={'first':cid})
                inputs={'later':f.source(11,110)} if supplied else {}
                result=f.repeat(through=at(11),inputs=inputs)
                self.assertEqual(result['recent_steps'][-1]['event']['state'],'skipped')
                req,event=self.request(f,'retry');self.assertEqual(event['origin'],'runner')
                self.assertNotIn('price_candidate_id',req)
                before=self.snapshot(f);self.assertEqual(len(before[0]['paper_simulation_events']),2)
                self.deny_unchanged(f,req)
                result=f.repeat(through=at(12));self.assertEqual(result['state'],'completed');self.assertEqual(result['cursor'],4)
                self.assertEqual(len(self.snapshot(f)[0]['paper_simulation_events']),3)
                self.deny_unchanged(f,req)

    def test_skip_is_terminal_at_prepare_commit_before_runner_progress(self):
        with temporary() as root:
            f=RepeatFixture(root);cid=self.plan(f);f.repeat(through=at(10),inputs={'first':cid})
            def stop(name):
                if name=='after_command_prepare':raise RuntimeError('prepared_skip')
            with self.assertRaises(RuntimeError):f.repeat(through=at(11),checkpoint=stop)
            req,event=self.request(f,'retry')
            self.assertIsNotNone(event);self.assertEqual(event['state'],'skipped')
            self.deny_unchanged(f,req)
            result=f.repeat(through=at(12));self.assertEqual(result['state'],'completed')
            self.assertEqual(result['recovery_attempts'],1);self.assertEqual(len(self.snapshot(f)[0]['paper_simulation_events']),3)

    def test_executionless_failure_is_terminal_before_progress_and_after_recovery(self):
        with temporary() as root:
            f=RepeatFixture(root);cid=self.plan(f,with_retry=False)
            original=paper_simulation.run
            def fail(*args,**kwargs):
                if args[2]['operation']=='mark':raise ValueError('synthetic_execution_not_started')
                return original(*args,**kwargs)
            def stop(name):
                req,event=self.request(f,'first-mark')
                if name=='before_progress_commit' and req:raise RuntimeError('failed_before_progress')
            with patch.object(paper_simulation,'run',side_effect=fail):
                with self.assertRaises(RuntimeError):f.repeat(through=at(10),inputs={'first':cid},checkpoint=stop)
            req,event=self.request(f,'first-mark')
            self.assertIsNotNone(event);self.assertEqual(event['state'],'failed');self.assertEqual(event['origin'],'runner')
            self.deny_unchanged(f,req)
            result=f.repeat(through=at(12));self.assertEqual(result['state'],'partial')
            self.assertEqual(result['last_issue']['event']['reason'],'synthetic_execution_not_started')
            self.assertEqual(len(self.snapshot(f)[0]['paper_simulation_events']),2) # declare + hold, no mark
            self.deny_unchanged(f,req)

    def test_normal_prepared_request_can_commit_and_replay_without_duplicate(self):
        with temporary() as root:
            f=RepeatFixture(root);cid=self.plan(f,with_retry=False);observed=[]
            def direct(name):
                req,event=self.request(f,'first-mark')
                if name=='after_command_prepare' and req:
                    self.assertIsNone(event)
                    doc=service.simulate_paper(f.a,f.r,req,isolated=True);observed.append(doc['last_attempt']['state'])
            f.repeat(through=at(10),inputs={'first':cid},checkpoint=direct)
            self.assertEqual(observed,['completed']);req,_=self.request(f,'first-mark');before=self.snapshot(f)
            service.simulate_paper(f.a,f.r,req,isolated=True);self.assertEqual(before,self.snapshot(f))

    def test_committed_p1_failure_replay_remains_allowed(self):
        with temporary() as root:
            f=RepeatFixture(root);f.plan['input_slots']=[slot('missing',10,'record_failure')]
            f.plan['steps']=[step('bad',10,'mark',input_slot='missing'),step('hold',10,'hold')]
            f.repeat('register');f.repeat(through=at(10));req,event=self.request(f,'bad')
            self.assertEqual(event['state'],'blocked');self.assertNotEqual(event.get('origin'),'runner')
            before=self.snapshot(f);latest=service.simulate_paper(f.a,f.r,req,isolated=True)
            self.assertEqual(latest['last_attempt']['state'],'hold');self.assertEqual(before,self.snapshot(f))
