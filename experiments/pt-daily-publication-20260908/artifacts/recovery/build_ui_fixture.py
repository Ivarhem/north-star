"""Synthetic org state via actual pure API composition; no app startup or DB."""
import ast
import json
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]/'paper-trader'
sys.path[:0]=[str(ROOT),str(ROOT/'tests')]
from test_status_lifecycle import report_fixture
from tools.agents.lib.pipeline_state import build_pipeline_state, approval_counts, queue_state, recommendation_aggregation, apply_pipeline_state
report=report_fixture()
report['integrity_summary']={'status':'failed','problem_count':6}
model=build_pipeline_state(report)
pipeline=apply_pipeline_state(report,model)
guardian={'contract':{'status':'ok'},'run_at':report['run_at'],
          'action_queue':[{'id':'synthetic-a','status':'approval_required','title':'합성 승인 대기 A'}, {'id':'synthetic-b','status':'approval_required','title':'합성 승인 대기 B'}],
          'pending_approval_items':[{'id':'synthetic-a'},{'id':'synthetic-b'}],
          'approval_required':[],'patch_proposals':[],'classified_findings':[],
          'summary':{'awaiting_user_approval_count':2,'approval_required_count':0}}
guardian['summary'].update(approval_counts(guardian))
evaluation={'run_at':report['run_at'],'verdict':'watch','health_score':58}
integrity={'run_at':report['run_at'],'status':'failed','summary':{'problem_count':6}}
suborg={'suborgs':{'governance_office':{'status':'failed','run_at':report['run_at']}}}
tree=ast.parse((ROOT/'app/main.py').read_text())
fn=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='build_org_brief')
env={'build_pipeline_state':build_pipeline_state,'approval_counts':approval_counts,'queue_state':queue_state,'recommendation_aggregation':recommendation_aggregation}
exec(compile(ast.Module(body=[fn],type_ignores=[]),'<actual API composition>','exec'),env)
brief=env['build_org_brief'](pipeline,{'items':[],'status':'ok'},evaluation,guardian,{},suborg,integrity,{})
assert next(x for x in brief['axes'] if x['id']=='work_queue')['metrics']['ledger_pending_approval_count']==2
out=Path(__file__).with_name('ui-state.json')
out.write_text(json.dumps({'synthetic_only':True,'brief':brief,'pipeline':pipeline,'guardian':guardian,'evaluation':evaluation,'integrity':integrity},ensure_ascii=False,indent=2))
print(out)
