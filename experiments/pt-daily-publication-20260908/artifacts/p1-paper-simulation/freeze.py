"""Freeze explicit product source only. Never include runtime/account databases."""
import difflib,hashlib,json,shutil,tarfile
from datetime import datetime,timezone
from pathlib import Path
W=Path(__file__).resolve().parents[2];R=W/'paper-trader';A=W/'artifacts/p1-paper-simulation'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
base=json.loads((A/'baseline/source-manifest.json').read_text())
assert len(base)==70 and all(sha(A/'baseline/source'/p)==h for p,h in base.items())
paths=set(base)
for folder in ('terminal','tests_terminal','docs','configs'):
    paths.update(str(p.relative_to(R)) for p in (R/folder).rglob('*') if p.is_file() and '__pycache__' not in p.parts)
assert all(Path(p).suffix not in ('.db','.sqlite3','.pyc') for p in paths)
current={p:sha(R/p) for p in sorted(paths)}
out=A/'final-candidate';out.mkdir(exist_ok=False)
changes=[];forward=[];reverse=[]
for p in sorted(paths):
    if base.get(p)==current[p]:continue
    before=(A/'baseline/source'/p).read_text().splitlines(keepends=True) if p in base else []
    after=(R/p).read_text().splitlines(keepends=True)
    forward.extend(difflib.unified_diff(before,after,fromfile='a/'+p if p in base else '/dev/null',tofile='b/'+p))
    reverse.extend(difflib.unified_diff(after,before,fromfile='a/'+p,tofile='b/'+p if p in base else '/dev/null'))
    changes.append({'path':p,'operation':'modify' if p in base else 'add','baseline_sha256':base.get(p),'implemented_sha256':current[p],'bytes':(R/p).stat().st_size})
for p in current:
    dest=out/'source'/p;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(R/p,dest)
(out/'source-manifest.json').write_text(json.dumps(current,indent=2)+'\n')
(out/'patch.diff').write_text(''.join(forward));(out/'rollback.diff').write_text(''.join(reverse))
with tarfile.open(out/'source.tar.gz','w:gz') as tar:
    for p in current:
        info=tar.gettarinfo(str(R/p),arcname=p);info.uid=info.gid=0;info.uname=info.gname='';info.mtime=0
        with (R/p).open('rb') as stream:tar.addfile(info,stream)
report={'at':datetime.now(timezone.utc).isoformat(),'baseline_count':len(base),'candidate_count':len(current),
        'application_files':changes,'whole_candidate_source_manifest':current,'unchanged_files':{p:h for p,h in current.items() if base.get(p)==h},
        'candidate_manifest_sha256':sha(out/'source-manifest.json'),'source_bundle_sha256':sha(out/'source.tar.gz'),
        'baseline_prd_sha256':base['docs/PRD.md'],'production_deployed':False,'schedules_modified':False,'p2_p3_started':False}
(W/'P1_CHANGED_FILES.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
for source,name in [(W/'P1_IMPLEMENTATION_REPORT.md','IMPLEMENTATION_REPORT.md'),(A/'OPERATOR.md','OPERATOR.md')]:shutil.copy2(source,out/name)
print(json.dumps({k:report[k] for k in ('baseline_count','candidate_count','candidate_manifest_sha256','source_bundle_sha256')},indent=2))
