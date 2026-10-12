import hashlib,json,os,shutil,subprocess,tarfile
from pathlib import Path
W=Path(__file__).resolve().parents[2];A=W/'artifacts/m5-provider-throttle';C=A/'final-candidate'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def inventory(root):return {str(p.relative_to(root)):sha(p) for p in root.rglob('*') if p.is_file()}
base=json.loads((A/'baseline/source-manifest.json').read_text());rec=json.loads((A/'recovery-before/source-manifest.json').read_text());cur=json.loads((C/'source-manifest.json').read_text())
assert inventory(C/'source')==cur
assert all(sha(W/'paper-trader'/p)==h for p,h in cur.items())
assert inventory(W/'artifacts/m5-news-link/M5-news-fixed-candidate/source')==base
tmp=A/'tmp';tmp.mkdir(exist_ok=True);env=dict(os.environ,TMPDIR=str(tmp))
for label,baseline,source,forward,backward in [('cumulative',base,A/'baseline/source','patch.diff','rollback.diff'),('recovery',rec,A/'recovery-before/source','recovery-only.patch','recovery-only-rollback.diff')]:
    target=A/('verify-'+label);shutil.copytree(source,target)
    for name,patch,expected in [('forward',forward,cur),('rollback',backward,baseline)]:
        with (C/patch).open('rb') as stream:
            run=subprocess.run(['patch','-E','-p1'],cwd=target,stdin=stream,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,env=env)
        (A/(label+'-'+name+'.log')).write_bytes(run.stdout)
        assert run.returncode==0 and inventory(target)==expected,(label,name,run.returncode)
bundle=A/'verify-bundle';bundle.mkdir(exist_ok=False)
with tarfile.open(C/'source.tar.gz') as tar:
    assert set(tar.getnames())==set(cur)
    for member in tar.getmembers():
        assert member.isfile() and member.name in cur
        dest=bundle/member.name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(tar.extractfile(member).read())
assert inventory(bundle)==cur
runtime={p:h for p,h in rec.items() if p.startswith(('terminal/','configs/')) or p in ('start.sh','AGENTS.md')}
assert all(cur[p]==h for p,h in runtime.items())
result={'forward69_exact':True,'rollback66_exact':True,'recovery_forward69_exact':True,'recovery_rollback68_exact':True,
        'bundle69_exact':True,'workspace_matches_fixed':True,'prior66_unchanged':True,'recovery68_preserved':inventory(A/'recovery-before/source')==rec,
        'runtime_configuration_unchanged_from_recovery68':True,'runtime_hashes':runtime}
(A/'release-verification.json').write_text(json.dumps(result,indent=2)+'\n');print('forward69 / rollback66+68 / bundle69 / runtime unchanged: passed')
