"""Small stage1 diff from the new deployed298; never overwrite recovery artifacts."""
import ast
import difflib
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
from datetime import datetime, timezone
W=Path(__file__).resolve().parents[2];R=W/'paper-trader';O=Path(__file__).parent
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
base=json.loads((W/'references/REFACTOR_DEPLOYED_BASELINE_20260909.json').read_text())['files']
added=['configs/research_execution.json','scripts/research_org_worker.sh','tools/agents/lib/research_execution.py','tests/test_research_execution.py']
files={p:sha(R/p) for p in sorted(set(base)|set(added))};changes=[];diff=[]
for p,h in files.items():
    if base.get(p)==h: continue
    before=O/'baseline'/p
    if p in base: assert before.exists() and sha(before)==base[p],p
    data=(R/p).read_text()
    if p.endswith('.py'):ast.parse(data,feature_version=(3,12))
    changes.append({'path':p,'operation':'modify' if p in base else 'add','baseline_sha256':base.get(p),
                    'implemented_sha256':h,'bytes':(R/p).stat().st_size})
    diff.append(f'diff --git a/{p} b/{p}\n')
    if p not in base:diff.append('new file mode 100644\n')
    diff.extend(difflib.unified_diff(before.read_text().splitlines(True) if p in base else [],data.splitlines(True),
                                    fromfile='a/'+p if p in base else '/dev/null',tofile='b/'+p))
assert len(changes)==9 and len(files)==302
patch=O/'patch.diff';patch.write_text(''.join(diff))
with tempfile.TemporaryDirectory(dir=O,prefix='patch-check-') as folder:
    scratch=Path(folder)
    for c in changes:
        if c['baseline_sha256']:
            target=scratch/c['path'];target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(O/'baseline'/c['path'],target)
    for args in [('--check',),(),('--reverse','--check'),('--reverse',)]:
        subprocess.run(['git','-C',str(scratch),'apply',*args,str(patch)],check=True,capture_output=True)
        if not args: assert all(sha(scratch/c['path'])==c['implemented_sha256'] for c in changes)
    assert all(sha(scratch/c['path'])==c['baseline_sha256'] if c['baseline_sha256'] else not (scratch/c['path']).exists() for c in changes)

# Compare the full analysis function AST after removing only the additive batch ID.
before=ast.parse((O/'baseline/tools/agents/research_pipeline_agent.py').read_text())
after=ast.parse((R/'tools/agents/research_pipeline_agent.py').read_text())
old=next(n for n in before.body if isinstance(n,ast.FunctionDef) and n.name=='main')
new=next(n for n in after.body if isinstance(n,ast.FunctionDef) and n.name=='_run_pipeline')
new.name='main'
for n in ast.walk(new):
    if isinstance(n,ast.Dict):
        for i in reversed(range(len(n.keys))):
            if isinstance(n.keys[i],ast.Constant) and n.keys[i].value=='batch_execution_id':
                del n.keys[i];del n.values[i]
assert ast.dump(old)==ast.dump(new),'Analysis body changed beyond batch identity'
for name in ('run_agent','run_stage_process'):
    a=next(n for n in before.body if isinstance(n,ast.FunctionDef) and n.name==name)
    b=next(n for n in after.body if isinstance(n,ast.FunctionDef) and n.name==name)
    assert ast.dump(a)==ast.dump(b),name
preserved=['SOURCE_BASELINE.json','RECOVERY_CHANGED_FILES.json','artifacts/recovery.patch',
           'references/REFACTOR_DEPLOYED_BASELINE_20260909.json','references/REFACTOR_MAINTENANCE_EVIDENCE.json']
result={'schema':'paper_trader.refactor_stage1_manifest.v1','created_at':datetime.now(timezone.utc).isoformat(),
        'baseline_ref':'references/REFACTOR_DEPLOYED_BASELINE_20260909.json','baseline_files':298,'candidate_files':302,
        'application_files':changes,'source_manifest':files,'unchanged_baseline_files':{p:h for p,h in base.items() if files[p]==h},
        'patch':{'path':'artifacts/refactor-stage1/patch.diff','sha256':sha(patch)},
        'verification':{'apply_reverse_hashes':'passed','python312_grammar':'passed','analysis_body_except_batch_id':'identical',
                        'run_agent_and_stage_session_code':'identical'},
        'preserved_evidence_hashes':{p:sha(W/p) for p in preserved}}
(W/'REFACTOR_STAGE1_CHANGED_FILES.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({'changed':len(changes),'candidate':len(files),'unchanged':len(result['unchanged_baseline_files']),'apply_reverse':'passed','analysis_body':'preserved'}))
