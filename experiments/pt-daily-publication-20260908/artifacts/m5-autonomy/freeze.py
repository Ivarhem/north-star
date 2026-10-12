"""Freeze only the explicit product source inventory, never runtime databases."""
import difflib
import hashlib
import json
import shutil
import tarfile
from datetime import datetime,timezone
from pathlib import Path

W=Path(__file__).resolve().parents[2];R=W/'paper-trader';A=W/'artifacts/m5-autonomy'
base=json.loads((A/'baseline/source-manifest.json').read_text())
prior=W/'artifacts/m5-integration-fix/M5-fixed-candidate'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert len(base)==51
assert all(sha(A/'baseline/source'/p)==h and sha(prior/'source'/p)==h for p,h in base.items())
assert (A/'baseline/source-manifest.json').read_bytes()==(prior/'source-manifest.json').read_bytes()
paths=set(base)|{"requirements-calendar.txt"}
for folder in ('terminal','tests_terminal','docs','configs'):
    paths.update(str(p.relative_to(R)) for p in (R/folder).rglob('*') if p.is_file() and '__pycache__' not in p.parts)
assert all(Path(p).suffix not in ('.db','.sqlite3','.pyc') for p in paths)
current={p:sha(R/p) for p in sorted(paths) if (R/p).is_file()}
out=A/'M5-autonomy-fixed-candidate';out.mkdir(exist_ok=False)
changes=[];forward=[];reverse=[]
for p in sorted(set(base)|set(current)):
    if base.get(p)==current.get(p):continue
    before=(A/'baseline/source'/p).read_text().splitlines(keepends=True) if p in base else []
    after=(R/p).read_text().splitlines(keepends=True) if p in current else []
    forward.extend(difflib.unified_diff(before,after,fromfile='a/'+p if p in base else '/dev/null',tofile='b/'+p if p in current else '/dev/null'))
    reverse.extend(difflib.unified_diff(after,before,fromfile='a/'+p if p in current else '/dev/null',tofile='b/'+p if p in base else '/dev/null'))
    changes.append({'path':p,'operation':'modify' if p in base and p in current else 'add' if p in current else 'delete',
                    'baseline_sha256':base.get(p),'implemented_sha256':current.get(p),'bytes':(R/p).stat().st_size if p in current else 0})
for p in current:
    dest=out/'source'/p;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(R/p,dest)
(out/'source-manifest.json').write_text(json.dumps(current,indent=2)+'\n')
(out/'patch.diff').write_text(''.join(forward));(out/'rollback.diff').write_text(''.join(reverse))
with tarfile.open(out/'source.tar.gz','w:gz') as tar:
    for p in current:
        info=tar.gettarinfo(str(R/p),arcname=p);info.uid=info.gid=0;info.uname=info.gname='';info.mtime=0
        with (R/p).open('rb') as stream:tar.addfile(info,stream)
manifest={'created_at':datetime.now(timezone.utc).isoformat(),'baseline_count':len(base),'candidate_count':len(current),
          'baseline_manifest_sha256':sha(A/'baseline/source-manifest.json'),'candidate_manifest_sha256':sha(out/'source-manifest.json'),
          'source_bundle_sha256':sha(out/'source.tar.gz'),'application_files':changes,'whole_candidate_source_manifest':current,
          'unchanged_files':{p:h for p,h in current.items() if base.get(p)==h},'prior51_and_M5_fixed_checkpoint_unchanged':True,
          'production_deployed':False,'schedules_enabled':False}
(W/'M5_AUTONOMY_CHANGED_FILES.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({k:manifest[k] for k in ('baseline_count','candidate_count','candidate_manifest_sha256','source_bundle_sha256')},indent=2))
