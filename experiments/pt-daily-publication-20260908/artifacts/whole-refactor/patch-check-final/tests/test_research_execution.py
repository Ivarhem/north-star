"""Offline supervision of real synthetic processes; never run research stages.

Default local mode supplies ONLY synthetic process metadata because worker ps
is sandbox-blocked. PT_TEST_REAL_PROCESS_METADATA=1 uses the real OS reader;
operator must run that variant in the already-authorized QA environment.
"""
import fcntl
import ast
import json
import os
from pathlib import Path
import signal
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch
from tools.agents.lib import research_execution as m

ROOT=Path(__file__).resolve().parents[1]
REAL=os.environ.get('PT_TEST_REAL_PROCESS_METADATA')=='1'
POLICY={'schema':'paper_trader.research_execution.v1','state':'enabled','reason':'synthetic fixture only','operator_reference':'synthetic-test'}

# Writes only the fixture's known PID set. No enumeration workaround or host
# process metadata access; REAL mode below uses production inventory unmodified.
METADATA='''
def synthetic_inventory():
    result={os.getpid():(os.getppid(),'synthetic-owner','S')}
    for p in root.glob('pid-*.json'):
        row=json.loads(p.read_text())
        try: os.kill(row['pid'],0)
        except ProcessLookupError: continue
        result[row['pid']]=(row['ppid'],'synthetic-child','S')
    return result
'''
CHILD='''
import json,os,pathlib,signal,subprocess,sys,time
root=pathlib.Path(sys.argv[1]); mode=sys.argv[2]
def announce():
    p=root/('pid-'+str(os.getpid())+'.json');t=p.with_suffix('.tmp')
    t.write_text(json.dumps({'pid':os.getpid(),'ppid':os.getppid(),'sid':os.getsid(0)}));t.replace(p)
announce()
if mode=='tree':
    grand=subprocess.Popen([sys.executable,'-c',sys.argv[3],str(root),'grand'],start_new_session=True)
    def end(signum,frame):
        try: grand.wait(timeout=2)
        except subprocess.TimeoutExpired: grand.kill();grand.wait()
        raise SystemExit(128+signum)
    signal.signal(signal.SIGTERM,end);signal.signal(signal.SIGINT,end)
    while not (root/'grand-ready').exists(): time.sleep(.01)
    (root/'ready').touch()
    time.sleep(20)
elif mode=='grand':
    (root/'grand-ready').touch();time.sleep(20);(root/'escaped-write').touch()
else:
    report={'batch_execution_id':os.environ['PT_RESEARCH_EXECUTION_ID'],'pipeline_run_id':'synthetic-cycle',
            'status':mode,'recommendations':[],'argv':sys.argv[3:],'env':os.environ.get('PAPER_TRADER_INCLUDE_HEAVY_RETESTS')}
    (root/'report.json').write_text(json.dumps(report))
    sys.exit(3 if mode=='failed' else 0)
'''

class ResearchExecutionTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name);(self.root/'configs').mkdir()
        self.policy=self.root/'configs/research_execution.json'
        self.policy.write_text(json.dumps(POLICY));self.lock=self.root/'pipeline.lock'
    def status(self): return m.read_json(self.root/'state/research_execution/status.json')
    def inventory(self):
        result={os.getpid():(os.getppid(),'synthetic-owner','S')}
        for p in self.root.glob('pid-*.json'):
            row=json.loads(p.read_text())
            try: os.kill(row['pid'],0)
            except ProcessLookupError: continue
            result[row['pid']]=(row['ppid'],'synthetic-child','S')
        return result
    def run_child(self,mode='ok',**kwargs):
        with patch.object(m,'inventory',m.inventory if REAL else self.inventory):
            return m.supervise(self.root,[sys.executable,'-c',CHILD,str(self.root),mode,'--fixture-argument'],
                               lock=self.lock,report_path=self.root/'report.json',grace=.15,**kwargs)
    def test_paused_missing_malformed_unknown_policy_never_starts_child(self):
        for data,reason in [(dict(POLICY,state='paused'),'maintenance_paused'),({},'policy_unknown'),({'state':'enabled'},'policy_unknown'),(dict(POLICY,operator_reference=1),'policy_unknown'),(dict(POLICY,reason=[]),'policy_unknown')]:
            self.policy.write_text(json.dumps(data))
            with patch.object(m.subprocess,'Popen',side_effect=AssertionError('must not spawn')):
                self.assertIn(m.supervise(self.root,['forbidden'],lock=self.lock),(75,78))
            decision=self.status()['last_entry_decision']
            self.assertEqual(decision['reason'],reason);self.assertFalse(decision['execution_started'])
        self.policy.unlink()
        self.assertEqual(m.maintenance(self.root),'policy_unknown')
        self.policy.write_text('broken json');self.assertEqual(m.maintenance(self.root),'policy_unknown')
    def test_existing_legacy_lock_is_preserved_and_no_child(self):
        with self.lock.open('a+') as old:
            old.write('legacy-owner');old.flush();inode=self.lock.stat().st_ino
            fcntl.flock(old,fcntl.LOCK_EX|fcntl.LOCK_NB)
            with patch.object(m.subprocess,'Popen',side_effect=AssertionError('must not spawn')):
                self.assertEqual(m.supervise(self.root,['forbidden'],lock=self.lock),75)
            self.assertEqual(self.lock.read_text(),'legacy-owner');self.assertEqual(self.lock.stat().st_ino,inode)
    def test_zero_partial_failure_identity_and_last_completed_preservation(self):
        with patch.dict(os.environ,{'PAPER_TRADER_INCLUDE_HEAVY_RETESTS':'1'}): self.assertEqual(self.run_child(),0)
        good=self.status()['last_completed_execution'];report=m.read_json(self.root/'report.json')
        self.assertEqual(report['recommendations'],[]);self.assertEqual(report['argv'],['--fixture-argument']);self.assertEqual(report['env'],'1')
        self.assertEqual(self.run_child('partial'),0)
        self.assertEqual(self.status()['last_attempt']['state'],'partial')
        self.assertEqual(self.run_child('failed'),3)
        self.assertEqual(self.status()['last_attempt']['state'],'failed')
        self.assertEqual(self.status()['last_completed_execution'],good)
    def test_old_report_is_not_new_success(self):
        self.run_child();old=(self.root/'report.json').read_bytes()
        with patch.object(m,'inventory',m.inventory if REAL else self.inventory):
            self.assertEqual(m.supervise(self.root,[sys.executable,'-c','pass'],lock=self.lock,report_path=self.root/'report.json'),1)
        self.assertEqual(self.status()['last_attempt']['state'],'unknown');self.assertEqual((self.root/'report.json').read_bytes(),old)
    def test_process_inventory_failure_is_closed_before_child(self):
        with patch.object(m,'inventory',side_effect=PermissionError('synthetic sandbox denial')):
            self.assertEqual(m.supervise(self.root,['forbidden'],lock=self.lock),1)
        self.assertFalse(self.status()['last_entry_decision']['execution_started'])
        with self.lock.open('a') as f: fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
    def test_source_edit_pause_and_invalid_timeout(self):
        (self.root/'state').mkdir();(self.root/'state/batch_pause_guard.json').write_text('{"active":true,"expires_at":"2000-01-01T00:00:00Z"}')
        self.assertEqual(m.maintenance(self.root),'source_edit_paused')
        (self.root/'state/batch_pause_guard.json').write_text('{}')
        self.assertEqual(m.maintenance(self.root),'source_pause_unknown')
        (self.root/'state/batch_pause_guard.json').unlink()
        for timeout in (None,0,-1,float('nan')):
            self.assertEqual(m.supervise(self.root,['forbidden'],lock=self.lock,timeout=timeout),78)
    def tree(self,signum=None):
        self.run_child();good=self.status()['last_completed_execution']
        code='import os,json,pathlib,sys\nfrom tools.agents.lib import research_execution as m\nroot=pathlib.Path(sys.argv[1])\n'+METADATA
        if not REAL: code+='m.inventory=synthetic_inventory\n'
        code+="raise SystemExit(m.supervise(root,[sys.executable,'-c',sys.argv[2],str(root),'tree',sys.argv[2]],lock=root/'pipeline.lock',timeout=float(sys.argv[3]),report_path=root/'report.json',grace=.3))"
        process=subprocess.Popen([sys.executable,'-c',code,str(self.root),CHILD,'15' if signum else '1.5'],stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        try:
            deadline=time.monotonic()+5
            while not (self.root/'ready').exists():
                if process.poll() is not None or time.monotonic()>deadline: self.fail('tree startup failed: '+process.communicate(timeout=1)[1].decode())
                time.sleep(.02)
            time.sleep(.1)  # fixture handshake permits observation of both sessions
            if signum: process.send_signal(signum)
            _,err=process.communicate(timeout=8)
            self.assertEqual(process.returncode,128+signum if signum else 124,err.decode())
            attempt=self.status()['last_attempt']
            self.assertEqual(attempt['state'],'interrupted' if signum else 'timeout')
            self.assertTrue(attempt['cleanup_verified']);self.assertTrue(attempt['lock_released'])
            for p in self.root.glob('pid-*.json'):
                with self.assertRaises(ProcessLookupError): os.kill(json.loads(p.read_text())['pid'],0)
            self.assertFalse((self.root/'escaped-write').exists())
            self.assertEqual(self.status()['last_completed_execution'],good)
            inode=self.lock.stat().st_ino
            self.assertEqual(self.run_child(),0);self.assertEqual(self.lock.stat().st_ino,inode)
        finally:
            if process.poll() is None: process.kill();process.communicate()
    def test_sigterm_cleans_separate_session_grandchild_then_reentry(self): self.tree(signal.SIGTERM)
    def test_sigint_cleans_separate_session_grandchild_then_reentry(self): self.tree(signal.SIGINT)
    def test_total_timeout_cleans_separate_session_grandchild_then_reentry(self): self.tree()
    def test_real_main_and_wrapper_cannot_bypass_pause(self):
        from tools.agents import research_pipeline_agent as pipeline
        self.policy.write_text(json.dumps(dict(POLICY,state='paused')))
        with patch.object(pipeline,'ROOT',self.root),patch.object(pipeline,'_run_pipeline',side_effect=AssertionError('analysis must not start')):
            self.assertEqual(pipeline.main(),75)
        with patch.object(m,'ROOT',self.root),patch.object(sys,'argv',['manager','--wrapper','--foreground']):
            self.assertEqual(m.main(),75)
        with patch.object(m,'ROOT',self.root),patch.object(sys,'argv',['manager','--wrapper']):
            self.assertEqual(m.main(),75)  # background path is also refused before fork
        with patch.dict(os.environ,{'PT_RESEARCH_LEASE_FD':'999999','PT_RESEARCH_EXECUTION_ID':'spoof'}):
            self.assertFalse(m.inherited_lease(self.root))
    def test_actual_shell_shim_and_private_worker_refuse_unowned_start(self):
        for name in ['scripts/run_research_org_cron.sh','scripts/research_org_worker.sh','tools/agents/lib/research_execution.py']:
            target=self.root/name;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/name,target)
        self.policy.write_text(json.dumps(dict(POLICY,state='paused')))
        for name,args,code in [('run_research_org_cron.sh',[],75),('run_research_org_cron.sh',['--foreground'],75),('research_org_worker.sh',[],78)]:
            run=subprocess.run(['bash',str(self.root/'scripts'/name),*args],cwd=self.root,capture_output=True,text=True,timeout=5)
            self.assertEqual(run.returncode,code,run.stderr)
        self.assertFalse((self.root/'report.json').exists())
    def test_lock_busy_and_policy_skip_do_not_overwrite_previous_attempt(self):
        self.run_child('partial');before=self.status()['last_attempt']
        with self.lock.open('a') as handle:
            fcntl.flock(handle,fcntl.LOCK_EX)
            self.assertEqual(m.supervise(self.root,['forbidden'],lock=self.lock),75)
        self.policy.write_text(json.dumps(dict(POLICY,state='paused')))
        self.assertEqual(m.supervise(self.root,['forbidden'],lock=self.lock),75)
        self.assertEqual(self.status()['last_attempt'],before)
    def test_live_inherited_descriptor_admits_only_the_owned_execution(self):
        script="import os,json,pathlib\nfrom tools.agents.lib import research_execution as m\nroot=pathlib.Path("+repr(str(self.root))+")\nm.lock_path=lambda:root/'pipeline.lock'\n"
        if not REAL:
            script+="m.inventory=lambda:{os.getpid():(os.getppid(),'synthetic-child','S'),os.getppid():(0,'synthetic-owner','S')}\n"
        script+="assert m.inherited_lease(root)\nexecution=os.environ['PT_RESEARCH_EXECUTION_ID']\nos.environ['PT_RESEARCH_EXECUTION_ID']='forged'\nassert not m.inherited_lease(root)\n(root/'report.json').write_text(json.dumps({'batch_execution_id':execution,'status':'ok'}))\n"
        with patch.object(m,'inventory',m.inventory if REAL else self.inventory):
            self.assertEqual(m.supervise(self.root,[sys.executable,'-c',script],lock=self.lock,report_path=self.root/'report.json'),0)
    def test_background_delegation_retains_lock_until_child_completion(self):
        self.assertEqual(self.run_child(background=True),0)
        delegated=self.status()['last_entry_decision'];self.assertEqual(delegated['state'],'delegated')
        pid,status=os.waitpid(delegated['worker_pid'],0)
        self.assertEqual(os.waitstatus_to_exitcode(status),0)
        self.assertEqual(self.status()['last_attempt']['state'],'completed')
        with self.lock.open('a') as handle: fcntl.flock(handle,fcntl.LOCK_EX|fcntl.LOCK_NB)
    def test_diagnostic_follows_real_shim_and_missing_manager_is_not_guarded(self):
        from tools.diagnostics.paper_trader_contract_check import wrapper_has_pause_guard
        source=ROOT/'scripts/run_research_org_cron.sh'
        self.assertTrue(wrapper_has_pause_guard(source,source.read_text()))
        target=self.root/'scripts/run_research_org_cron.sh';target.parent.mkdir()
        target.write_text(source.read_text())
        self.assertFalse(wrapper_has_pause_guard(target,target.read_text()))
    def test_direct_script_propagates_admission_returncode(self):
        tree=ast.parse((ROOT/'tools/agents/research_pipeline_agent.py').read_text())
        footer=tree.body[-1]
        with self.assertRaises(SystemExit) as raised:
            exec(compile(ast.Module(body=[footer],type_ignores=[]),'<actual CLI footer>','exec'),{'__name__':'__main__','main':lambda:75})
        self.assertEqual(raised.exception.code,75)
    def test_relative_result_path_is_resolved_from_child_working_root(self):
        with patch.object(m,'inventory',m.inventory if REAL else self.inventory):
            self.assertEqual(m.supervise(self.root,[sys.executable,'-c',CHILD,str(self.root),'ok'],lock=self.lock,report_path='report.json'),0)
        self.assertEqual(self.status()['last_attempt']['semantic_status'],'ok')
    def test_inventory_timeout_reaps_its_metadata_probe(self):
        with patch.object(m.subprocess,'Popen') as spawn:
            process=spawn.return_value
            process.communicate.side_effect=[subprocess.TimeoutExpired('ps',3),('',None)]
            with self.assertRaises(subprocess.TimeoutExpired): m.inventory()
            process.kill.assert_called_once()
            self.assertEqual(process.communicate.call_count,2)

if __name__=='__main__': unittest.main()
