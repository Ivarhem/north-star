"""Only local synthetic/source copies. No runtime database or production paths."""
import hashlib,json,os,shutil,subprocess,tarfile
from pathlib import Path

W=Path(__file__).resolve().parents[2];A=W/'artifacts/m5-autonomy';C=A/'M5-autonomy-fixed-candidate'
baseline=json.loads((A/'baseline/source-manifest.json').read_text())
current=json.loads((C/'source-manifest.json').read_text())
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def inventory(root):return {str(p.relative_to(root)):sha(p) for p in root.rglob('*') if p.is_file()}
assert inventory(A/'baseline/source')==baseline
assert inventory(C/'source')==current
assert all(sha(W/'paper-trader'/p)==h for p,h in current.items())
assert inventory(W/'artifacts/m5-integration-fix/M5-fixed-candidate/source')==baseline
assert sha(W/'artifacts/m5-integration-fix/M5-fixed-candidate/source-manifest.json')=='8a9fa1fe7e6e977282167fa58b6add261b8556bdf6cb5b7608e4369793ba22dd'
target=A/'verify-forward';shutil.copytree(A/'baseline/source',target)
tmp=A/'tmp';tmp.mkdir(exist_ok=True);env=dict(os.environ,TMPDIR=str(tmp))
for name,diff in [('apply','patch.diff'),('rollback','rollback.diff')]:
    with (C/diff).open('rb') as stream:
        run=subprocess.run(['patch','-E','-p1'],cwd=target,stdin=stream,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,env=env)
    (A/(name+'.log')).write_bytes(run.stdout)
    assert run.returncode==0,(name,run.stdout.decode())
    assert inventory(target)==(current if name=='apply' else baseline),name
bundle=A/'verify-bundle';bundle.mkdir(exist_ok=False)
with tarfile.open(C/'source.tar.gz') as tar:
    assert set(tar.getnames())==set(current)
    for member in tar.getmembers():
        assert member.isfile() and member.name in current
        dest=bundle/member.name;dest.parent.mkdir(parents=True,exist_ok=True)
        dest.write_bytes(tar.extractfile(member).read())
assert inventory(bundle)==current
protected=['configs/terminal-jobs.json','configs/terminal-policy.json','terminal/execution.py','terminal/auth.py','terminal/assets/tokens.css','terminal/archive.py','terminal/migration.py','terminal/publication.py','terminal/web.py','start.sh']
assert all(current[p]==baseline[p] for p in protected)
result={'forward_60_match':True,'rollback_exact51_match':True,'bundle_60_match':True,'prior51_unchanged':True,
        'current_workspace_matches_fixed_candidate':True,'protected_files_unchanged':{p:current[p] for p in protected}}
(A/'release-verification.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
