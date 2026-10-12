"""Build cumulative and UI-only patches; verify exact apply/reverse in disposable copies."""
import ast
import difflib
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

BASE=Path(__file__).resolve().parent.parent
ROOT=BASE/'paper-trader'
new=['tests/test_daily_publication.py','tests/test_daily_publication_edges.py',
     'tools/agents/lib/core_publication.py','tools/agents/lib/source_time.py',
     'static/monitor-navigation.js','static/monitor-readability.css',
     'scripts/update_monitor_assets.py','scripts/ui_priority_fixture.py','scripts/browser_ui_priority.mjs',
     'tests/test_ui_priority.mjs','tests/test_ui_asset_loading.py']
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()

def package(manifest_name, old_root, out_manifest, patch_name, check_name):
    baseline=json.loads((BASE/manifest_name).read_text())['files']
    rows=[];pieces=[];unchanged=[]
    for name in sorted(set(baseline)|set(new)):
        path=ROOT/name
        implemented=sha(path)
        if name in baseline and implemented==baseline[name]:
            unchanged.append({'path':name,'sha256':implemented});continue
        old=old_root/name
        if name in baseline:assert sha(old)==baseline[name],name
        if name.endswith('.py'):ast.parse(path.read_text(),feature_version=(3,12))
        rows.append({'path':name,'operation':'modify' if name in baseline else 'add',
                     'baseline_sha256':baseline.get(name),'implemented_sha256':implemented,'bytes':path.stat().st_size})
        pieces.extend(difflib.unified_diff(old.read_text().splitlines(keepends=True) if name in baseline else [],
            path.read_text().splitlines(keepends=True),fromfile='a/'+name if name in baseline else '/dev/null',tofile='b/'+name))
    manifest={'application_root':'paper-trader','baseline_manifest':manifest_name,'application_files':rows,
              'unchanged_baseline_files':unchanged,'unchanged_count':len(unchanged)}
    (BASE/out_manifest).write_text(json.dumps(manifest,indent=2)+'\n')
    patch=BASE/'artifacts'/patch_name;patch.write_text(''.join(pieces))
    check=BASE/'artifacts'/check_name
    if check.exists():shutil.rmtree(check)
    shutil.copytree(old_root,check,ignore=shutil.ignore_patterns('__pycache__','.git'))
    def apply(*args):subprocess.run(['git','-C',str(check),'apply',*args,str(patch)],check=True)
    apply('--check');apply()
    for row in rows:assert sha(check/row['path'])==row['implemented_sha256'],row['path']
    for row in unchanged:assert sha(check/row['path'])==row['sha256'],row['path']
    apply('--reverse','--check');apply('--reverse')
    for name,expected in baseline.items():assert sha(check/name)==expected,name
    for row in rows:
        if row['operation']=='add':assert not (check/row['path']).exists(),row['path']
    return {'application_files':len(rows),'modified':sum(r['operation']=='modify' for r in rows),
            'added':sum(r['operation']=='add' for r in rows),'unchanged_baseline_files':len(unchanged),
            'patch_sha256':sha(patch),'apply_hashes_match':True,'reverse_restores_all_baseline_files':True,
            'python312_grammar':True,'python312_runtime':False}

untracked=subprocess.check_output(['git','-C',str(ROOT),'ls-files','--others','--exclude-standard'],text=True).splitlines()
assert set(untracked)<=set(new),untracked
reports={
    'cumulative':package('SOURCE_BASELINE.json',BASE/'artifacts/baseline','CHANGED_FILES.json','implementation.patch','release-check'),
    'ui_only':package('references/UI_BASELINE.json',BASE/'artifacts/phase2-checkpoint/paper-trader','UI_CHANGED_FILES.json','ui-only.patch','ui-release-check')}
ui=json.loads((BASE/'UI_CHANGED_FILES.json').read_text())
assert all(r['path'].startswith(('static/','scripts/','tests/')) for r in ui['application_files'])
subprocess.run(['git','-C',str(ROOT),'diff','--check'],check=True)
(BASE/'artifacts/package-validation.json').write_text(json.dumps(reports,indent=2)+'\n')
print(json.dumps(reports))
