"""Explicit source-only release inventory. Never walks runtime/state/credentials."""
import ast,hashlib,json,shutil,tarfile,difflib
from pathlib import Path
from datetime import datetime,timezone
W=Path(__file__).resolve().parents[2];A=Path(__file__).resolve().parent;R=W/'paper-trader'
B=W/'artifacts/price-recovery-20260915-01/review/compat-01'
base=json.loads((B/'source-manifest.json').read_text())
assert hashlib.sha256((B/'source-manifest.json').read_bytes()).hexdigest()=='a733ea5719220d5becaa739f3f3b1a33febb31c4bebe974a3ec3267b66943782'
extra=['terminal/universe_fields.json','terminal/universe_master.py','terminal/universe_store.py',
'terminal/universe_screen.py','terminal/universe_cycle.py','terminal/assets/universe.js',
'tests_terminal/universe_fixture.py','tests_terminal/test_universe.py','tests_terminal/build_universe_fixture.py',
'tests_terminal/test_universe_ui.mjs','configs/universe-acquisition.example.json','configs/universe-eod.example.json',
'docs/task-specs/2026-09-15-universe-restoration.md','docs/universe-restoration.md']
paths=sorted(set(base)|set(extra));dest=A/'final-candidate/source'
if dest.exists():raise ValueError('frozen_candidate_already_exists')
dest.mkdir(parents=True)
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
manifest={};changed=[];forward=[];reverse=[];unchanged={}
for path in paths:
    p=R/path;old=B/'final-candidate/source'/path
    assert p.is_file() and not p.is_symlink()
    if path in base:assert sha(old)==base[path]
    q=dest/path;q.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(p,q)
    manifest[path]=sha(q)
    if base.get(path)==manifest[path]:unchanged[path]=manifest[path];continue
    changed.append({'path':path,'operation':'modify' if path in base else 'add','baseline_sha256':base.get(path),
                    'implemented_sha256':manifest[path],'bytes':q.stat().st_size})
    before=old.read_text().splitlines(True) if path in base else [];after=q.read_text().splitlines(True)
    forward.extend(difflib.unified_diff(before,after,fromfile='a/'+path if path in base else '/dev/null',tofile='b/'+path))
    reverse.extend(difflib.unified_diff(after,before,fromfile='a/'+path,tofile='b/'+path if path in base else '/dev/null'))
def dump(name,value):
    (A/name).write_text(json.dumps(value,ensure_ascii=False,indent=2,sort_keys=True)+'\n')
dump('source-manifest.json',manifest);dump('baseline-source-manifest.json',base)
dump('changed-files.json',{'baseline_count':len(base),'source_count':len(manifest),'application_files':changed,'unchanged_source_hashes':unchanged})
(A/'patch.diff').write_text(''.join(forward));(A/'rollback.diff').write_text(''.join(reverse))
with tarfile.open(A/'source.tar.gz','w:gz') as archive:
    for path in paths:archive.add(dest/path,arcname=path,recursive=False)
public=['download-receipt.json','kospi_code.mst.zip','kosdaq_code.mst.zip','nasmst.cod.zip','nysmst.cod.zip','amsmst.cod.zip',
        'kis_kospi_code_mst.py','kis_kosdaq_code_mst.py','overseas_stock_code.py']
with tarfile.open(A/'public-evidence.tar.gz','w:gz') as archive:
    for path in public:archive.add(A/'evidence/official'/path,arcname=path,recursive=False)
protected=[p for p in base if p.startswith(('terminal/paper_','terminal/auto_performance','terminal/assets/paper-'))]
protected+=['terminal/qualification.py','terminal/publication.py','terminal/query.py','terminal/web.py',
'terminal/execution.py','terminal/provider_throttle.py','terminal/kis_credentials.py','terminal/research_price_plan.py',
'terminal/assets/tokens.css','terminal/assets/components.js','terminal/assets/app.js','configs/terminal-jobs.json',
'configs/terminal-policy.json']
for path in protected:assert manifest[path]==base[path],path
def function_ast(file,name):
    return ast.dump(next(n for n in ast.parse(file.read_text()).body if isinstance(n,ast.FunctionDef) and n.name==name),include_attributes=False)
assert function_ast(R/'terminal/producer.py','technical')==function_ast(B/'final-candidate/source/terminal/producer.py','technical')
dump('protected-contracts.json',{'hashes_unchanged':{p:manifest[p] for p in sorted(set(protected))},'producer_technical_ast_unchanged':True,
'policy_change':'Only trusted stored-calendar receipt/session revalidation; configured source/TTL/grace/qualification unchanged.',
'source_bundle_excludes':['state','databases','credentials','token cache','article bodies','operating data']})
dump('release.json',{'frozen_at':datetime.now(timezone.utc).isoformat(),'baseline_manifest_sha256':sha(B/'source-manifest.json'),
'source_count':len(manifest),'changed_count':len(changed),'manifest_sha256':sha(A/'source-manifest.json'),
'source_archive_sha256':sha(A/'source.tar.gz'),'public_evidence_sha256':sha(A/'public-evidence.tar.gz'),
'implementation_complete':True,'operator_qa_complete':False,'release_ready':False,'production_deployed':False})
print(json.dumps({'source_count':len(manifest),'changed_count':len(changed),'changed_paths':[x['path'] for x in changed]},ensure_ascii=False))
