"""149-baseline source-only freeze; reversible patches in local copies only."""
import difflib,hashlib,json,os,shutil,subprocess,tarfile
from datetime import datetime,timezone
from pathlib import Path
A=Path(__file__).resolve().parent;W=A.parents[1];R=W/'paper-trader';F=A/'final-candidate'
B=W/'artifacts/universe-restoration-20260915-01/calendar-correction-01/final-candidate'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
now=lambda:datetime.now(timezone.utc).isoformat()
def dump(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2,sort_keys=True)+'\n')
assert sha(B/'source-manifest.json')=='f7dd0121b0c03e84e7b6a98b6d3181cecc9da16722c8076ca848c0dc730d54c3'
old=json.loads((B/'source-manifest.json').read_text());assert len(old)==149
modified={'terminal/research_price_plan.py','terminal/assets/components.js','tests_terminal/test_kis_prices.py','README.md','AGENTS.md','docs/PRD.md','docs/research-price-plan.md'}
added={'docs/kis-research-levels.md','docs/task-specs/2026-09-16-kis-research-levels.md','tests_terminal/test_kis_research_levels.py','tests_terminal/build_kis_research_fixture.py','tests_terminal/test_kis_research_ui.mjs'}
for p,h in old.items():
    assert sha(B/'source'/p)==h
    if p not in modified:assert sha(R/p)==h,p
dest=F/'source';dest.mkdir(parents=True,exist_ok=False);new={};changes=[];forward=[];reverse=[]
for p in sorted(set(old)|added):
    assert (R/p).is_file() and not (R/p).is_symlink()
    t=dest/p;t.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(R/p,t);new[p]=sha(t)
    if old.get(p)==new[p]:continue
    assert p in modified|added
    changes.append(dict(path=p,operation='modify' if p in old else 'add',baseline_sha256=old.get(p),implemented_sha256=new[p],bytes=t.stat().st_size))
    before=(B/'source'/p).read_text().splitlines(True) if p in old else [];after=t.read_text().splitlines(True)
    forward.extend(difflib.unified_diff(before,after,fromfile='a/'+p if p in old else '/dev/null',tofile='b/'+p))
    reverse.extend(difflib.unified_diff(after,before,fromfile='a/'+p,tofile='b/'+p if p in old else '/dev/null'))
dump(F/'source-manifest.json',new);dump(F/'baseline-manifest.json',old)
dump(F/'changed-files.json',dict(baseline_count=149,baseline_manifest_sha256=sha(B/'source-manifest.json'),source_count=len(new),application_files=changes))
dump(F/'unchanged-source.json',{p:h for p,h in old.items() if new[p]==h})
(F/'patch.diff').write_text(''.join(forward));(F/'rollback.diff').write_text(''.join(reverse))
scratch=A/'roundtrip';scratch.mkdir(exist_ok=False)
for p in old:
    t=scratch/p;t.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(B/'source'/p,t)
checks=[]
for patch,expected in [('patch.diff',new),('rollback.diff',old)]:
    r=subprocess.run(['patch','-E','-p1','--batch','-i',str(F/patch)],cwd=scratch,env=dict(os.environ,TMPDIR=str(scratch)),text=True,capture_output=True)
    (F/(patch+'.log')).write_text(r.stdout+r.stderr);assert r.returncode==0
    assert {str(p.relative_to(scratch)):sha(p) for p in scratch.rglob('*') if p.is_file()}==expected
    checks.append({'patch':patch,'verified_count':len(expected),'exact_hash_match':True})
with tarfile.open(F/'source.tar.gz','w:gz') as ar:
    for p in new:ar.add(dest/p,arcname=p,recursive=False)
with tarfile.open(F/'source.tar.gz') as ar:
    assert ar.getnames()==list(new)
    assert all(m.isfile() and hashlib.sha256(ar.extractfile(m).read()).hexdigest()==new[m.name] for m in ar.getmembers())
validation=json.loads((A/'validation-final/validation-results.json').read_text());assert all(c['exit_code']==0 for c in validation['checks'])
validation.update(python_passed=19,node_passed=9,failed=0,patch_roundtrip=checks,unchanged_source_count=len(old)-len(modified),
 no_schema_or_default_policy_change=True,actual_numeric_publication_verified=False,operator_qa_complete=False)
dump(F/'validation-results.json',validation)
for p in ('OPERATOR.md','policy-delta.json','initial-final-output.log'):shutil.copyfile(A/p,F/p)
for p in (A/'validation-final').glob('*.log'):shutil.copyfile(p,F/p.name)
shutil.copyfile(A/'renderer.log',F/'initial-renderer.log')
(F/'fixtures').mkdir()
for name in ('adjusted-fixture','original-fixture','yahoo-fixture'):
    shutil.copyfile(A/'validation-final'/name/'fixture.json',F/'fixtures'/(name+'.json'))
dump(F/'release.json',dict(frozen_at=now(),source_count=len(new),changed_files=len(changes),manifest_sha256=sha(F/'source-manifest.json'),archive_sha256=sha(F/'source.tar.gz'),
 local_implementation_complete=True,release_ready=False,operator_qa_complete=False,production_deployed=False,actual_numeric_publication_verified=False,
 excluded=['operating policy','credentials','cache','state','databases','accounts','real provider or article bodies']))
last=datetime.fromtimestamp(max((R/p).stat().st_mtime for p in ('terminal/research_price_plan.py','terminal/assets/components.js')),timezone.utc).isoformat()
dump(W/'RESEARCH_LEVELS_PROGRESS.json',dict(updated_at=now(),last_code_change_at=last,current_step='고정 후보 인계 완료 · operator 검증 대기',
 implementation={'completed':['동일응답 수정종가 계약','불변 버전 바인딩·원주가 hold·unknown 보존','공통 가격표현·근거 한계','정책2필드 제안·source-only 롤백']},
 tests={'python_passed':19,'node_passed':9,'failed':0,'roundtrip':checks,'browser_executed':False},blockers=[],
 checkpoint_path=str(F.relative_to(W)),production_deployed=False,actual_numeric_publication_verified=False,economic_success_verified=False))
shutil.copyfile(F/'changed-files.json',W/'RESEARCH_LEVELS_CHANGED_FILES.json')
print((F/'release.json').read_text())
