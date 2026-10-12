"""Verify frozen source and patch/rollback on a new code-only isolated copy."""
import hashlib,json,shutil,subprocess,tarfile,os
from pathlib import Path
A=Path(__file__).resolve().parent;W=A.parents[1]
B=W/'artifacts/price-recovery-20260915-01/review/compat-01/final-candidate/source'
base=json.loads((A/'baseline-source-manifest.json').read_text());final=json.loads((A/'source-manifest.json').read_text())
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
checks=[]
for path,value in final.items():
    assert sha(A/'final-candidate/source'/path)==value
    assert sha(W/'paper-trader'/path)==value
checks.append('working_and_frozen_sources_match')
with tarfile.open(A/'source.tar.gz') as ar:
    assert sorted(ar.getnames())==sorted(final)
    for member in ar.getmembers():
        assert member.isfile() and not member.issym() and '..' not in Path(member.name).parts
        assert hashlib.sha256(ar.extractfile(member).read()).hexdigest()==final[member.name]
checks.append('archive_exact_manifest_source_only')
T=A/'patch-roundtrip';T.mkdir(exist_ok=False)
for path in base:
    p=T/path;p.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(B/path,p)
env=dict(os.environ,TMPDIR=str(T))
for patch,expected in [('patch.diff',final),('rollback.diff',base)]:
    p=subprocess.run(['patch','-E','-p1','--batch','-i',str(A/patch)],cwd=T,env=env,capture_output=True,text=True)
    (A/(patch+'.apply.log')).write_text(p.stdout+p.stderr)
    assert p.returncode==0,p.stderr
    for path,value in expected.items():assert sha(T/path)==value,path
    if patch=='rollback.diff':
        for path in final.keys()-base.keys():assert not (T/path).exists(),path
    checks.append(patch+'_exact_hashes_verified')
result={'passed':True,'checks':checks,'production_applied':False}
(A/'handoff-verification.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result))
