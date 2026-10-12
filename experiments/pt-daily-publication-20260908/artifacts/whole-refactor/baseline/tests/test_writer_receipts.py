"""Real isolated child/external writes; no wrappers, networks or production DB."""
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from tools.agents.lib import writer_receipts as wr, core_publication as core
from tools.agents import research_pipeline_agent as pipeline
from tools.agents.lib.stage_manifest import load_pipeline_config
from test_investment_evidence import sample_inputs, AT
from test_status_lifecycle import report_fixture

ROOT=Path(__file__).resolve().parents[1]
WRITER="""
import os,sys
from pathlib import Path
from tools.agents.lib.writer_receipts import recorded_write
p=Path(sys.argv[1])
with recorded_write(p): p.write_text(sys.argv[2])
"""
CHILD="""
import os,sys,time
from pathlib import Path
from tools.agents.lib.writer_receipts import recorded_write
p,ready,release=map(Path,sys.argv[1:4])
if sys.argv[4]=='own':
    with recorded_write(p): p.write_text('own')
ready.write_text(str(os.getpid()))
deadline=time.monotonic()+8
while not release.exists():
    if time.monotonic()>deadline: raise RuntimeError('fixture barrier timeout')
    time.sleep(.01)
"""

class WriterReceiptTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name);self.target=self.root/'synthetic_latest.json'
        self.env=patch.dict(os.environ,{'PT_WRITER_AUDIT_DIR':str(self.root/'audit'),
                                     'PYTHONPATH':str(ROOT),'PYTHONDONTWRITEBYTECODE':'1'})
        self.env.start();self.addCleanup(self.env.stop)

    def capture(self): return wr.capture([self.root],lambda p:str(p.resolve()))

    def simultaneous(self, own=False, external=False, unknown=False):
        ready=self.root/'ready';release=self.root/'release'
        with patch.object(pipeline,'runtime_artifact_snapshot',side_effect=self.capture),patch.object(pipeline,'save_agent_run_artifact'),ThreadPoolExecutor(max_workers=1) as pool:
            future=pool.submit(pipeline.run_agent,'synthetic-stage',[sys.executable,'-c',CHILD,str(self.target),str(ready),str(release),'own' if own else 'none'],[],False,10)
            deadline=time.monotonic()+5
            while not ready.exists():
                if time.monotonic()>deadline: self.fail('child did not reach barrier')
                time.sleep(.01)
            self.child_pid=int(ready.read_text())
            if unknown: self.target.write_text('no receipt')
            if external:
                env=dict(os.environ);env.pop('PT_WRITER_STAGE_TOKEN',None)
                subprocess.run([sys.executable,'-c',WRITER,str(self.target),'external'],env=env,check=True,timeout=5)
            release.touch()
            return future.result(timeout=5)

    def publish(self, step):
        report=report_fixture();inputs=sample_inputs()
        inputs['recommendations']['pipeline_run_id']=report['pipeline_run_id']
        return core.publish(self.root/'evidence.sqlite3',lambda:inputs,report['steps']+[step],load_pipeline_config(),report['pipeline_run_id'],report['integrity_summary'],at=AT)

    def test_actual_external_write_is_verified_and_no_longer_blocks_publication(self):
        step=self.simultaneous(external=True);audit=step['runtime_writer_audit']
        self.assertEqual(audit['unexpected_count'],0)
        self.assertEqual(audit['verified_external_count'],1)
        rows=[json.loads(x) for p in (self.root/'audit').glob('*.jsonl') for x in p.read_text().splitlines()]
        self.assertNotEqual(rows[0]['pid'],self.child_pid)
        self.assertEqual(rows[0]['path'],str(self.target))
        self.assertEqual(self.publish(step)['publication_state'],'published')

    def test_actual_child_undeclared_write_still_blocks_warning_only(self):
        step=self.simultaneous(own=True);a=step['runtime_writer_audit']
        self.assertEqual(a['enforcement'],'warning_only')
        self.assertEqual(a['child_undeclared_writes'],[str(self.target)])
        self.assertIn('undeclared_writer',self.publish(step)['receipt']['publication_guard']['reason'])

    def test_actual_uninstrumented_write_remains_unknown_and_blocks(self):
        step=self.simultaneous(unknown=True)
        self.assertEqual(step['runtime_writer_audit']['unattributed_writes'],[str(self.target)])
        self.assertIn('undeclared_writer',self.publish(step)['receipt']['publication_guard']['reason'])

    def test_external_final_write_cannot_hide_child_or_unknown_intermediate_change(self):
        for own in (True,False):
            with self.subTest(own=own):
                for name in ('ready','release'):
                    (self.root/name).unlink(missing_ok=True)
                step=self.simultaneous(own=own,unknown=not own,external=True)
                self.assertEqual(step['runtime_writer_audit']['unexpected_count'],1)
                self.assertEqual(step['runtime_writer_audit']['verified_external_count'],0)

    def test_corrupt_missing_or_stale_receipt_cannot_clear_changed_path(self):
        before=self.capture()
        with wr.recorded_write(self.target): self.target.write_text('external')
        after=self.capture();rows=wr.interval_receipts(before,after)
        self.assertEqual(wr.classify(self.target,None,after[str(self.target)],rows,'stage',os.getpid()+100000),'verified_external')
        self.assertEqual(wr.classify(self.target,None,after[str(self.target)],rows,'stage',os.getpid()),'child_undeclared')
        self.assertEqual(wr.classify(self.target,None,after[str(self.target)],rows,'stage'),'unattributed')
        for bad in (None,[],[{**rows[0],'before':{'size':99}}],[{**rows[0],'pid':None}]):
            self.assertEqual(wr.classify(self.target,None,after[str(self.target)],bad,'stage'),'unattributed')
        self.target.write_text('later unknown')
        newer=self.capture()
        self.assertEqual(wr.classify(self.target,None,newer[str(self.target)],rows,'stage'),'unattributed')

    def test_timeout_and_exception_do_not_emit_success_receipt_or_replace_source(self):
        self.target.write_text('prior')
        with wr.locked():
            started=time.monotonic()
            with self.assertRaises(TimeoutError):
                with wr.locked(timeout=.03): self.fail('nested lock acquired')
            self.assertLess(time.monotonic()-started,.5)
        before=self.capture()
        with self.assertRaises(RuntimeError):
            with wr.recorded_write(self.target):
                self.target.write_text('incomplete');raise RuntimeError('interrupted writer')
        after=self.capture()
        self.assertEqual(wr.classify(self.target,before[str(self.target)],after[str(self.target)],wr.interval_receipts(before,after),'stage'),'unattributed')

    def test_real_shared_writer_and_static_state_mirrors_emit_exact_receipts(self):
        from tools.agents.lib import runtime
        with patch('app.database.save_latest_artifact'),patch.object(runtime,'ROOT',self.root):
            runtime.write_json(self.root/'opendart_financials_latest.json',{'synthetic':True})
            runtime.write_json_and_static(self.root/'data_steward_latest.json',{'synthetic':True})
        rows=[json.loads(x) for p in (self.root/'audit').glob('*.jsonl') for x in p.read_text().splitlines()]
        self.assertEqual(len(rows),4)
        for r in rows:
            self.assertEqual(r['after'],wr.signature(r['path']))
            self.assertEqual(r['pid'],os.getpid())
        wrapper=(ROOT/'scripts/run_market_data_freshness_cron.sh').read_text()
        self.assertIn('with recorded_write(upper_latest):',wrapper)
        self.assertIn('with recorded_write(upper_static):',wrapper)
        # Existing independent wrapper locks remain untouched; no nested receipt
        # acquisition encloses subprocess/network calls.
        self.assertIn('flock -n "$LOCK" bash -c',wrapper)
        shim=(ROOT/'scripts/run_research_org_cron.sh').read_text()
        worker=(ROOT/'scripts/research_org_worker.sh').read_text()
        self.assertIn('research_execution --wrapper "$@"',shim)
        self.assertIn('  --skip-data-refresh \\',worker)
        self.assertIn('research_execution --verify-worker',worker)

    def test_timeout_stops_owned_child_session_and_records_actual_timeout(self):
        child="import time;time.sleep(4)"
        command="import subprocess,sys,time;subprocess.Popen([sys.executable,'-c',sys.argv[1]]);time.sleep(4)"
        with patch.object(pipeline,'runtime_artifact_snapshot',side_effect=self.capture),patch.object(pipeline,'save_agent_run_artifact'):
            started=time.monotonic()
            step=pipeline.run_agent('timeout-fixture',[sys.executable,'-c',command,child],[],timeout_seconds=.1)
        self.assertLess(time.monotonic()-started,2)
        self.assertEqual(step['process_returncode'],124)
        self.assertTrue(step['process_timed_out'])
        self.assertEqual(step['process_status'],'failed')

    def test_actual_upper_backfill_wrapper_serialization_has_both_receipts(self):
        source=(ROOT/'scripts/run_market_data_freshness_cron.sh').read_text()
        start=source.index('try:\n    upper_packet=')
        end=source.index('price=read(',start)
        (self.root/'static').mkdir()
        namespace={'upper_latest':self.root/'upper_limit_backfill_latest.json',
                   'upper_backfill':{'skipped':True,'reason':'synthetic','results':[]},
                   'pathlib':SimpleNamespace(Path=lambda p:self.root/p),
                   'json':json,'recorded_write':wr.recorded_write}
        exec(compile(source[start:end],'<actual wrapper publication block>','exec'),namespace)
        rows=[json.loads(x) for p in (self.root/'audit').glob('*.jsonl') for x in p.read_text().splitlines()]
        self.assertEqual({r['path'] for r in rows},{str(self.root/'upper_limit_backfill_latest.json'),str(self.root/'static/upper_limit_backfill_latest.json')})
        self.assertTrue(all(r['after']==wr.signature(r['path']) for r in rows))

    def test_outer_wrapper_termination_forwards_to_owned_session(self):
        marker=self.root/'late-write';ready=self.root/'signal-ready'
        child="import pathlib,sys,time;pathlib.Path(sys.argv[1]).touch();time.sleep(.5);pathlib.Path(sys.argv[2]).touch()"
        parent="import os,sys;from tools.agents.research_pipeline_agent import run_stage_process;run_stage_process([sys.executable,'-c',sys.argv[1],sys.argv[2],sys.argv[3]],cwd=os.getcwd(),text=True,capture_output=True,timeout=5,env=dict(os.environ))"
        process=subprocess.Popen([sys.executable,'-c',parent,child,str(ready),str(marker)],env=dict(os.environ),stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        try:
            deadline=time.monotonic()+4
            while not ready.exists():
                if time.monotonic()>deadline: self.fail('signal fixture not ready')
                time.sleep(.01)
            process.terminate();_,stderr=process.communicate(timeout=2)
            time.sleep(.6)
            self.assertFalse(marker.exists())
            self.assertEqual(process.returncode,143,stderr.decode())
        finally:
            if process.poll() is None: process.kill();process.communicate()

if __name__=='__main__': unittest.main()
