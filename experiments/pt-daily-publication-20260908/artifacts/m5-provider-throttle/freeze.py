"""Explicit source inventories only; excludes all application/runtime databases."""
import difflib,hashlib,json,shutil,tarfile
from datetime import datetime,timezone
from pathlib import Path
W=Path(__file__).resolve().parents[2];R=W/'paper-trader';A=W/'artifacts/m5-provider-throttle'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
base=json.loads((A/'baseline/source-manifest.json').read_text())
recovery=json.loads((A/'recovery-before/source-manifest.json').read_text())
prior=W/'artifacts/m5-news-link/M5-news-fixed-candidate'
assert len(base)==66 and len(recovery)==68
assert (prior/'source-manifest.json').read_bytes()==(A/'baseline/source-manifest.json').read_bytes()
assert all(sha(A/'baseline/source'/p)==h and sha(prior/'source'/p)==h for p,h in base.items())
assert all(sha(A/'recovery-before/source'/p)==h for p,h in recovery.items())
paths=set(recovery)|{'docs/provider-throttle.md'}
current={p:sha(R/p) for p in sorted(paths)}
assert len(current)==69
assert all(sha(R/p)==h for p,h in recovery.items() if p.startswith(('terminal/','configs/')) or p in ('start.sh','AGENTS.md'))
out=A/'final-candidate';out.mkdir(exist_ok=False)
def changes(baseline,root,prefix):
    items=[];forward=[];reverse=[]
    for p in sorted(set(baseline)|set(current)):
        if baseline.get(p)==current.get(p):continue
        before=(root/p).read_text().splitlines(keepends=True) if p in baseline else []
        after=(R/p).read_text().splitlines(keepends=True)
        forward.extend(difflib.unified_diff(before,after,fromfile='a/'+p if p in baseline else '/dev/null',tofile='b/'+p))
        reverse.extend(difflib.unified_diff(after,before,fromfile='a/'+p,tofile='b/'+p if p in baseline else '/dev/null'))
        items.append({'path':p,'operation':'modify' if p in baseline else 'add','baseline_sha256':baseline.get(p),'implemented_sha256':current[p],'bytes':(R/p).stat().st_size})
    (out/(prefix+'patch.diff')).write_text(''.join(forward));(out/(prefix+'rollback.diff')).write_text(''.join(reverse))
    return items
delta=changes(base,A/'baseline/source','')
rd=changes(recovery,A/'recovery-before/source','recovery-only-')
(out/'recovery-only-patch.diff').rename(out/'recovery-only.patch')
assert {x['path'] for x in rd}=={'README.md','docs/provider-throttle.md','tests_terminal/test_provider_throttle.py'}
for p in current:
    dest=out/'source'/p;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(R/p,dest)
(out/'source-manifest.json').write_text(json.dumps(current,indent=2)+'\n')
with tarfile.open(out/'source.tar.gz','w:gz') as tar:
    for p in current:
        info=tar.gettarinfo(str(R/p),arcname=p);info.uid=info.gid=0;info.uname=info.gname='';info.mtime=0
        with (R/p).open('rb') as stream:tar.addfile(info,stream)
report={'created_at':datetime.now(timezone.utc).isoformat(),'baseline_count':66,'recovery_start_count':68,'candidate_count':69,
        'baseline_manifest_sha256':sha(A/'baseline/source-manifest.json'),'recovery_start_manifest_sha256':sha(A/'recovery-before/source-manifest.json'),
        'candidate_manifest_sha256':sha(out/'source-manifest.json'),'source_bundle_sha256':sha(out/'source.tar.gz'),
        'application_files':delta,'recovery_application_files':rd,'whole_candidate_source_manifest':current,
        'unchanged_from_66':{p:h for p,h in current.items() if base.get(p)==h},
        'runtime_configuration_unchanged_from_recovery68':True,'prior66_checkpoint_unchanged':True,
        'worker_production_access':False,'final_candidate_deployment_verified':False,
        'existing_reviewed05_deployment':'operator-reported via owner; not worker reverified'}
(W/'M5_PROVIDER_THROTTLE_CHANGED_FILES.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
shutil.copy2(W/'M5_PROVIDER_THROTTLE_IMPLEMENTATION_REPORT.md',out/'IMPLEMENTATION_REPORT.md')
shutil.copy2(A/'OPERATOR.md',out/'OPERATOR.md')
print(json.dumps({k:report[k] for k in ('candidate_count','candidate_manifest_sha256','source_bundle_sha256')},indent=2))
