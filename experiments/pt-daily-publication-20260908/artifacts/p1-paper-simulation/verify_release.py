import hashlib,json,os,shutil,subprocess,tarfile,re
from pathlib import Path
W=Path(__file__).resolve().parents[2];A=W/'artifacts/p1-paper-simulation';C=A/'final-candidate'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def inventory(root):return {str(p.relative_to(root)):sha(p) for p in root.rglob('*') if p.is_file()}
base=json.loads((A/'baseline/source-manifest.json').read_text());current=json.loads((C/'source-manifest.json').read_text())
assert inventory(C/'source')==current and inventory(A/'baseline/source')==base
assert all(sha(W/'paper-trader'/p)==h for p,h in current.items())
target=A/'verify-patch';shutil.copytree(A/'baseline/source',target)
tmp=A/'tmp';tmp.mkdir(exist_ok=True);env=dict(os.environ,TMPDIR=str(tmp))
for name,diff,expected in [('forward','patch.diff',current),('rollback','rollback.diff',base)]:
    with (C/diff).open('rb') as stream:
        run=subprocess.run(['patch','-E','-p1'],cwd=target,stdin=stream,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,env=env)
    (A/(name+'.log')).write_bytes(run.stdout)
    assert run.returncode==0 and inventory(target)==expected,(name,run.returncode)
bundle=A/'verify-bundle';bundle.mkdir()
with tarfile.open(C/'source.tar.gz') as tar:
    assert set(tar.getnames())==set(current)
    for item in tar.getmembers():
        assert item.isfile() and item.name in current
        dest=bundle/item.name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(tar.extractfile(item).read())
assert inventory(bundle)==current
protected=['terminal/auto_performance.py','terminal/paper_store.py','terminal/execution.py','terminal/acquisition.py','terminal/provider_throttle.py','terminal/prices.py','terminal/policy.py','terminal/qualification.py','terminal/domain.py','terminal/query.py','terminal/web.py','terminal/auth.py','terminal/archive.py','terminal/migration.py','configs/terminal-jobs.json','configs/terminal-policy.json','terminal/assets/tokens.css','start.sh']
assert all(current[p]==base[p] for p in protected)
oldprd=(A/'baseline/source/docs/PRD.md').read_text();prd=(W/'paper-trader/docs/PRD.md').read_text()
def requirements(s):return [x for x in s.splitlines() if re.match(r'\| PT-\d{3} \| (판단·평가 기준 고정|판단 근거 연결|분석과 조회 분리|판단과 거래 실행 분리|위험 한도와 정지|추적 가능한 모의 주문·체결|비용 포함 성과 평가|저관리 운영과 복구|기록·인증·모드 경계|판단을 이해하고 통제하는 UI) \|',x)]
assert requirements(prd)==requirements(oldprd) and len(requirements(prd))==10
assert [x for x in prd.splitlines() if re.match(r'\| S[1-6] ',x)]==[x for x in oldprd.splitlines() if re.match(r'\| S[1-6] ',x)]
prior=W/'artifacts/m5-provider-throttle/final-candidate';m=json.loads((prior/'source-manifest.json').read_text());assert inventory(prior/'source')==m
result={'source_count':len(current),'forward_exact':True,'rollback70_exact':True,'bundle_exact':True,'workspace_matches_candidate':True,
        'original_PT001_010_and_S1_S6_unchanged':True,'prior_M5_69_unchanged':True,'protected_hashes':{p:current[p] for p in protected}}
(A/'release-verification.json').write_text(json.dumps(result,indent=2)+'\n');print('patch / rollback / bundle / PRD criteria / protected modules: passed')
