"""Recovery regressions: real producer file writes, isolated SQLite and no network."""
import ast
import copy
import io
import json
import os
import sqlite3
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from tools.agents.lib import agent_contract as ac, core_publication as core, investment_evidence as evidence
from tools.agents.lib.feature_state import feature_state
from tools.agents.lib.stage_manifest import load_pipeline_config, STAGE_DECLARATIONS, build_artifact_lineage
from tools.agents.lib.pipeline_state import approval_counts, execution_counts, result_state
from tools.agents import research_pipeline_agent as pipeline, recommendation_market_context_agent as context
from tools.agents import market_news_issue_scout_agent as news, market_issue_narrative_agent as narrative, market_mover_seed_agent as mover
from tools.agents.suborg_summary_agent import governance_health
from test_investment_evidence import sample_inputs, AT
from test_status_lifecycle import report_fixture, shadow_fixture

ROOT = Path(__file__).resolve().parents[1]

class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def produce_recommendation(self, packet, output, env):
        # Execute actual main's generation identity and file serialization statements.
        # Recommendation calculation has fixed synthetic outputs; no algorithm/DB/network runs.
        tree = ast.parse((ROOT/'tools/agents/recommendation_agent.py').read_text())
        fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'main')
        identity = next(n for n in fn.body if isinstance(n, ast.Expr) and 'packet.update(generation_identity())' == ast.unparse(n))
        start = next(i for i,n in enumerate(fn.body) if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='rendered_packet' for t in n.targets))
        scope = {'packet':packet,'generation_identity':ac.generation_identity,'json':json,'Path':Path,
                 'args':SimpleNamespace(output=str(output),publish_latest=True),'ROOT':self.root,
                 'save_recommendation_run':lambda p,**kw: self.saved.append(copy.deepcopy(p)),
                 'export_recommendations_status':lambda p:None}
        (self.root/'static').mkdir(exist_ok=True)
        with patch.dict(os.environ,env,clear=True), redirect_stdout(io.StringIO()):
            exec(compile(ast.Module(body=[identity]+fn.body[start:],type_ignores=[]),'<actual recommendation producer tail>','exec'),scope)

    def test_actual_producer_file_reread_pipeline_and_independent_publication(self):
        inputs=sample_inputs(); report=report_fixture(); self.saved=[]
        output=self.root/'recommendations_latest.json'
        packet=copy.deepcopy(inputs['recommendations'])
        def child(cmd, **kwargs):
            self.produce_recommendation(packet,output,kwargs['env'])
            return SimpleNamespace(returncode=0,stdout='',stderr='')
        with patch.object(pipeline,'run_stage_process',side_effect=child), patch.object(pipeline,'runtime_artifact_snapshot',return_value={}), patch.object(pipeline,'latest_artifact',return_value=None), patch.object(pipeline,'save_agent_run_artifact'):
            step=pipeline.run_agent('recommendation_agent',['synthetic producer'],[str(output)],cycle_started_at=datetime.fromisoformat(report['pipeline_run_id'].replace('Z','+00:00')))
        loaded=json.loads(output.read_text())
        cycle=datetime.fromisoformat(report['pipeline_run_id'].replace('Z','+00:00')).isoformat()
        self.assertEqual(loaded['pipeline_run_id'],cycle)
        self.assertEqual(loaded['stage_run_id'],step['started_at'])
        self.assertEqual(self.saved[0]['pipeline_run_id'],cycle)
        self.assertEqual(json.loads((self.root/'static/recommendations_latest.json').read_text()),loaded)
        self.assertEqual(step['artifact_lineage'][str(output)]['pipeline_run_id'],cycle)
        db=self.root/'evidence.sqlite3'
        def load():
            return {**copy.deepcopy(inputs),'recommendations':json.loads(output.read_text())}
        first=core.publish(db,load,report['steps'],load_pipeline_config(),cycle,report['integrity_summary'],at=AT)
        self.assertEqual(first['publication_state'],'published')
        view=evidence.read_view(db,at=AT)
        self.assertEqual(set(view['scope_publications']),{'recommendations','issues','gainers'})
        for p in view['scope_publications'].values(): self.assertEqual(p['run_id'],cycle)
        count=len(view['history'])
        core.publish(db,load,report['steps'],load_pipeline_config(),cycle,report['integrity_summary'],at=AT)
        self.assertEqual(len(evidence.read_view(db,at=AT)['history']),count)
        # Rereading an old generation under a new cycle never stamps the old file.
        before=output.read_bytes()
        denied=core.publish(db,load,report['steps'],load_pipeline_config(),'2026-09-08T12:01:00Z',report['integrity_summary'],at='2026-09-08T12:01:00Z')
        self.assertIn('recommendation_run_identity_unverified',denied['receipt']['publication_guard']['reason'])
        self.assertEqual(output.read_bytes(),before)
        self.assertEqual(denied['returncode'],0)
        self.assertEqual(denied['semantic_status'],'partial')
        self.assertEqual(evidence.read_view(db,at=AT)['scope_publications']['recommendations']['run_id'],cycle)

    def test_disabled_mixed_history_and_unsafe_or_active_absence(self):
        c=load_pipeline_config(); paths=STAGE_DECLARATIONS['shadow_recommendations']['produces']
        data=shadow_fixture(); data[paths[0]]={'_missing':True}
        self.assertEqual(feature_state(c,'shadow_recommendations',data)['status'],'ok')
        self.assertFalse(feature_state(c,'shadow_recommendations',data)['current_included'])
        self.assertEqual(feature_state(c,'shadow_recommendations',data,executed=True)['status'],'blocked')
        for val in [None,True]:
            unsafe=copy.deepcopy(data);unsafe[paths[1]]['policy']['external_publish']=val
            self.assertEqual(feature_state(c,'shadow_recommendations',unsafe)['status'],'blocked')
        c['agents']['shadow_recommendations']['execution']='normal'
        self.assertEqual(feature_state(c,'shadow_recommendations',data)['status'],'blocked')

    def test_approval_populations_deduplicate_and_preserve_unknown_zero(self):
        g={'contract':{'status':'ok'},'approval_required':[],'pending_approval_items':[{'id':'a'},{'id':'a'},{'id':'b'}]}
        self.assertEqual(approval_counts(g),{'new_approval_request_count':0,'ledger_pending_approval_count':2})
        g['approval_required']=[{'id':'new'},{'id':'new'}]
        self.assertEqual(approval_counts(g)['new_approval_request_count'],1)
        self.assertIsNone(approval_counts({})['ledger_pending_approval_count'])
        self.assertEqual(approval_counts({'contract':{'status':'ok'},'approval_required':[],'pending_approval_items':[]})['ledger_pending_approval_count'],0)

    def test_semantics_health_and_process_failure_counts(self):
        for value in ['watch','partial','failed']:
            self.assertEqual(ac.stage_outcome(0,[value])['semantic_status'],value)
        self.assertEqual(governance_health({'verdict':'watch','health_score':58},{'status':'failed','summary':{'problem_count':6}}),'failed')
        self.assertEqual(governance_health({'verdict':'watch'},{'status':'ok','summary':{'problem_count':0}}),'watch')
        self.assertEqual(governance_health({'verdict':'healthy'},{'status':'ok'}),'unknown')
        self.assertEqual(governance_health({},{}),'unknown')
        rows=[{'returncode':0,**ac.stage_outcome(0,[x])} for x in ['watch','partial','failed']]
        rows.append({'returncode':124,**ac.stage_outcome(124,[])})
        counts=execution_counts({'required_failures':[],'optional_failures':rows})
        self.assertEqual((counts['failure_count'],counts['semantic_failure_count'],counts['partial_result_count']),(1,1,1))

    def test_market_context_caches_identical_benchmark_and_emits_budget_state(self):
        conn=sqlite3.connect(':memory:');self.addCleanup(conn.close);conn.row_factory=sqlite3.Row
        conn.executescript('CREATE TABLE price_bars(symbol,date,timeframe,open,high,low,close,volume); CREATE TABLE disclosure_events(symbol,rcept_dt,report_nm,category,risk_level);')
        for sym in ['ONE','TWO','SPY']:
            conn.executemany('INSERT INTO price_bars VALUES(?,?,?,?,?,?,?,?)',[(sym,f'2026-08-{i:02d}','1d',i,i,i,i,100) for i in range(1,26)])
        common={'items':[{'symbol':'ONE','market':'US'},{'symbol':'TWO','market':'US'}]}
        with patch.object(context,'latest_bars',wraps=context.latest_bars) as reads:
            packet=context.build_context(conn,common,[],[])
        self.assertEqual(packet['status'],'ok');self.assertEqual(reads.call_count,3)
        self.assertEqual(packet['summary']['benchmark_cache_hits'],1)
        timed=context.build_context(conn,common,[],[],budget_seconds=0)
        self.assertEqual(timed['status'],'partial');self.assertFalse(timed['summary']['complete'])
        report=report_fixture();report['steps'].append({'agent':'recommendation_market_context','status':'degraded','returncode':0,'produces':['/tmp/recommendation_market_context_latest.json']})
        self.assertEqual(result_state(report,load_pipeline_config())['required_gates'],'blocked')

    def test_postflight_failure_keeps_actual_process_success_and_blocks_gate(self):
        missing=self.root/'not-produced.json'
        with patch.object(pipeline,'run_stage_process',return_value=SimpleNamespace(returncode=0,stdout='',stderr='')), patch.object(pipeline,'runtime_artifact_snapshot',return_value={}), patch.object(pipeline,'save_agent_run_artifact'):
            step=pipeline.run_agent('synthetic_missing_output',['synthetic'],[str(missing)])
        self.assertEqual(step['process_returncode'],0)
        self.assertEqual(step['process_status'],'succeeded')
        self.assertEqual(step['returncode'],1)  # legacy required-output gate stays closed
        self.assertEqual(step['status'],'failed_required')
        self.assertEqual(step['semantic_status'],'failed')
        counts=execution_counts({'required_failures':[step],'optional_failures':[]})
        self.assertEqual(counts['failure_count'],0)
        self.assertEqual(counts['semantic_failure_count'],1)

    def test_provider_precision_kept_and_missing_time_not_fabricated(self):
        raw='Tue, 08 Sep 2026 12:34:56 +0900'
        self.assertEqual(news.parse_pub_date(raw),'2026-09-08T03:34:56+00:00')
        self.assertEqual(narrative.published_time(raw),news.parse_pub_date(raw))
        self.assertIsNone(news.parse_pub_date('September 8, 2026'))
        self.assertIsNone(mover.yahoo_source_time({})['provider_timestamp'])
        self.assertEqual(mover.yahoo_source_time({'regularMarketTime':0})['provider_timestamp'],'1970-01-01T00:00:00+00:00')

    def test_article_collection_change_preserves_analysis_and_records_collection_evidence(self):
        inputs=sample_inputs();db=self.root/'collection.sqlite3'
        for key in ('issues','news'): inputs[key]['issues'][0]['sources'][0]['fetched_at']=AT
        first=evidence.run(db,lambda:inputs,at=AT)
        for key in ('issues','news'): inputs[key]['issues'][0]['sources'][0]['fetched_at']='2026-09-08T12:01:00Z'
        with patch.object(evidence,'build',side_effect=AssertionError('collection is not analysis')):
            second=evidence.run(db,lambda:inputs,at='2026-09-08T12:01:00Z')
        self.assertEqual(first['snapshot_id'],second['snapshot_id'])
        self.assertEqual(second['processing_state'],'checked_no_change')
        view=evidence.read_view(db,at='2026-09-08T12:01:00Z')
        self.assertEqual(len(view['history']),1)
        self.assertEqual({p.get('fetched_at') for p in view['provenance'] if p.get('fetched_at')},{AT,'2026-09-08T12:01:00Z'})

    def test_real_narrative_writer_paths_are_declared_without_allowlist(self):
        inp=self.root/'market_issue_scout_latest.json';out=self.root/'market_issue_narrative_latest.json'
        inp.write_text(json.dumps({'run_at':AT,'issues':[]}))
        before=inp.read_bytes()
        with patch('sys.argv',['narrative','--input',str(inp),'--output',str(out),'--no-web']), patch.object(narrative,'write_json',side_effect=lambda p,v:Path(p).write_text(json.dumps(v))), redirect_stdout(io.StringIO()):
            narrative.main()
        self.assertTrue(out.exists());self.assertNotEqual(inp.read_bytes(),before)
        self.assertEqual(json.loads(inp.read_text())['run_at'],AT)
        declared=STAGE_DECLARATIONS['market_issue_narrative']['writes']
        self.assertEqual({Path(p).name for p in declared},{inp.name,out.name})
        audit=pipeline.runtime_writer_audit('market_issue_narrative',STAGE_DECLARATIONS['market_issue_narrative'],[],{}, {str(inp):{'size':1},str(out):{'size':2},'/tmp/unrelated.json':{'size':3}})
        self.assertEqual(audit['unexpected_count'],1)
        self.assertEqual(audit['unexpected_writes'],['/tmp/unrelated.json'])

if __name__=='__main__': unittest.main()
