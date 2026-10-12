"""Offline audit: AST-selected pure production functions, never application startup.
Run with PYTHONDONTWRITEBYTECODE=1. No DB, subprocess, API or network calls.
"""
import ast
import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / 'paper-trader'
sys.path.insert(0, str(ROOT))
from tools.agents.lib.feature_state import feature_state
from tools.agents.lib.stage_manifest import STAGE_DECLARATIONS, load_pipeline_config, build_artifact_lineage, attach_artifact_lineage
from tools.agents.lib.pipeline_state import run_identity, queue_state, recommendation_aggregation
from tools.agents.lib.source_time import contract, evaluate

def selected(path, name, env):
    tree = ast.parse((ROOT / path).read_text())
    fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == name)
    fn.decorator_list = []
    exec(compile(ast.Module(body=[fn], type_ignores=[]), str(ROOT / path), 'exec'), env)
    return env[name]

results = {}
paths = STAGE_DECLARATIONS['shadow_recommendations']['produces']
safe = {'real_trading': False, 'policy': {f.split('.')[-1]: False for f in STAGE_DECLARATIONS['shadow_recommendations']['required_false'] if '.' in f}, 'items': []}
config = load_pipeline_config()
missing = {p: {'_missing': True} for p in paths}
both = feature_state(config, 'shadow_recommendations', missing)
mixed = feature_state(config, 'shadow_recommendations', {paths[0]: {'_missing': True}, paths[1]: safe})
unsafe = copy.deepcopy(safe); unsafe['policy']['external_publish'] = True
bad = feature_state(config, 'shadow_recommendations', {paths[0]: safe, paths[1]: unsafe})
assert both['status'] == 'not_applicable'
assert mixed['status'] == 'blocked' and len(mixed['problems']) == 6 and not mixed['current_included']
assert bad['status'] == 'blocked'
results['F02'] = {'all_missing': both['status'], 'tmp_missing_static_safe': mixed, 'unsafe_history_still_blocked': bad['status']}

# Production run_agent gives build_artifact_lineage the stage start, not cycle start.
cycle = '2026-09-08T22:15:06+00:00'; stage = '2026-09-08T22:24:00+00:00'
disk_payload = {'items': [], 'run_at': stage, 'status': 'ok'}
loaded = json.loads(json.dumps(disk_payload))
lineage = build_artifact_lineage(run_id=stage, stage='recommendation_agent', produced_at=stage, consumes=[])
attach_artifact_lineage(loaded, lineage)
assert run_identity(disk_payload) is None and run_identity(loaded) == stage != cycle
results['F01'] = {'cycle': cycle, 'disk_identity': run_identity(disk_payload), 'indexed_identity': run_identity(loaded), 'guard_accepts_disk': run_identity(disk_payload) == cycle, 'guard_accepts_indexed': run_identity(loaded) == cycle}

env = {'queue_state': queue_state, 'recommendation_aggregation': recommendation_aggregation}
brief = selected('app/main.py', 'build_org_brief', env)
model = {'status':'partial','status_version':'synthetic','result':{'required_gates':'blocked','safety':'blocked'},'last_attempt':{}}
guardian = {'run_at':stage,'contract':{'status':'ok'},'summary':{'approval_required_count':0,'awaiting_user_approval_count':2},'action_queue':[{'id':'a','status':'approval_required'},{'id':'b','status':'approval_required'}],'patch_proposals':[],'approval_required':[],'classified_findings':[]}
out = brief({'state_model':model,'steps':[]}, {'items':[]}, {}, guardian, {}, {}, {}, {})
work = next(a for a in out['axes'] if a['id']=='work_queue')
assert work['metrics']['open'] == 2 and work['metrics']['approval'] == 0
assert queue_state({}, [])['count'] is None
assert queue_state({**guardian,'action_queue':[]}, [])['count'] == 0
results['F03'] = {'axis':work,'detail_approval':guardian['summary']['awaiting_user_approval_count'],'unknown_count':queue_state({}, [])['count'],'known_empty_count':queue_state(guardian, [])['count']}

verdict = selected('tools/agents/org_evaluator_agent.py', 'evaluation_verdict', {})
# Evaluate the actual governance_summary assignment without executing main or I/O.
tree = ast.parse((ROOT/'tools/agents/suborg_summary_agent.py').read_text())
assignment = next(n for n in ast.walk(tree) if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='governance_summary' for t in n.targets))
ev = {'health_score':58,'verdict':verdict(58,[{'severity':'watch'}]),'findings':[{'severity':'watch'}]}
scope = {k:{} for k in ['guardian','architecture','experiment_plan','experiment_results','experiment_escalation','governance_director']}
scope.update(run_at=stage,org_eval=ev,integrity={'status':'failed','summary':{'problem_count':6}},compact_list=lambda rows,n:rows[:n])
exec(compile(ast.Module(body=[assignment],type_ignores=[]),'<production governance assignment>','exec'),scope)
assert scope['governance_summary']['status'] == 'ok'
results['F04'] = scope['governance_summary']

# Exact current stage status statements, preserving semantic contract input.
tree = ast.parse((ROOT/'tools/agents/research_pipeline_agent.py').read_text())
fn = next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='run_agent')
start = next(i for i,n in enumerate(fn.body) if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='status' for t in n.targets))
statuses = {}
for state in ['ok','watch','failed','partial']:
    scope = {'returncode':0,'required':False,'contract_statuses':[state]}
    exec(compile(ast.Module(body=fn.body[start:start+2],type_ignores=[]),'<production status statements>','exec'),scope)
    statuses[state] = scope['status']
assert statuses == {'ok':'ok','watch':'degraded','failed':'degraded','partial':'degraded'}
results['F05'] = statuses
source = contract({'market':'KR'},kind='daily_bar',value='2026-09-08')
freshness = evaluate(source,'2026-09-08T22:55:03+00:00')
assert freshness['state'] != 'fresh' and source['precision'] == 'date'
results['source_time_control'] = {'source':source,'current_validity':freshness}
print(json.dumps({'mode':'offline_pure_production_functions','assertions':'passed','results':results},ensure_ascii=False,indent=2))
