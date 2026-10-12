"""Regenerate every UI fixture in a new local checkout, then run Node47 once.

No existing fixture is copied. No production entry point/network is invoked.
Use --output for a NEW directory; reuse/overwrite is deliberately rejected.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from datetime import datetime, timezone

WORK=Path(__file__).resolve().parents[2]
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--output',type=Path,required=True)
args=parser.parse_args()
out=args.output.resolve()
assert out.is_relative_to(WORK) and not out.exists(), 'Use a NEW directory inside the campaign workspace'
out.mkdir(parents=True)
manifest=json.loads((WORK/'RECOVERY_CHANGED_FILES.json').read_text())
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
sources={p:sha(WORK/'paper-trader'/p) for p in manifest['source_manifest']}
for p in sources:
    target=out/'paper-trader'/p
    target.parent.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(WORK/'paper-trader'/p,target)
for p in ['artifacts/article-publication-review/build_fixture.py','artifacts/recovery/build_ui_fixture.py']:
    target=out/p;target.parent.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(WORK/p,target)
env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1',TMPDIR=str(out/'tmp'),
         PT_WRITER_AUDIT_DIR=str(out/'writer-journal'),
         PYTHONPATH=os.pathsep.join([str(out/'paper-trader'),str(out/'paper-trader/tests')]))
(out/'tmp').mkdir()
node=os.environ.get('PT_NODE','node')
commands=[
    ('smoke',[sys.executable,'paper-trader/scripts/smoke_investment_evidence.py','--output','artifacts/smoke']),
    ('ui-priority',[sys.executable,'paper-trader/scripts/ui_priority_fixture.py','--output','artifacts/ui-fixture']),
    ('article',[sys.executable,'artifacts/article-publication-review/build_fixture.py']),
    ('org',[sys.executable,'artifacts/recovery/build_ui_fixture.py']),
    ('node-ui',[node,'--test',*[f'paper-trader/tests/{p}' for p in [
        'test_investment_evidence_ui.mjs','test_status_lifecycle_ui.mjs','test_ui_priority.mjs',
        'test_recovery_ui.mjs','test_article_publication_ui.mjs']]])]
checks=[]
for name,cmd in commands:
    completed=subprocess.run(cmd,cwd=out,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
    (out/(name+'.log')).write_text(completed.stdout)
    checks.append({'name':name,'command':cmd,'exit_code':completed.returncode,'log':name+'.log'})
    print(name,completed.returncode,flush=True)
    if completed.returncode: break
assert all(sha(out/'paper-trader'/p)==h for p,h in sources.items()), 'QA modified source'
views={str(p.relative_to(out)):sha(p) for p in (out/'artifacts').rglob('*.json')}
result={'created_at':datetime.now(timezone.utc).isoformat(),'source_manifest':sources,
        'fixture_hashes':views,'checks':checks,'python':sys.version,'node':node,
        'status':'passed' if len(checks)==5 and not any(c['exit_code'] for c in checks) else 'failed',
        'fresh_fixture_only':True,'source_unchanged':True,'node_runs':sum(c['name']=='node-ui' for c in checks),
        'production_model_network_calls':0}
(out/'fresh-run.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
sys.exit(0 if result['status']=='passed' else 1)
