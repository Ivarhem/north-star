"""Explicit source-only calendar candidate, exact deployed146 roundtrip. No operation IO."""
import difflib,hashlib,json,os,shutil,subprocess,tarfile
from pathlib import Path
from datetime import datetime,timezone
A=Path(__file__).resolve().parent;W=A.parents[2];R=W/'paper-trader'
B=A.parent/'review-01/final-candidate';F=A/'final-candidate'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
now=lambda:datetime.now(timezone.utc).isoformat()
def dump(p,x):p.write_text(json.dumps(x,ensure_ascii=False,sort_keys=True,indent=2)+'\n')
assert sha(B/'source-manifest.json')=='f8d5c26d13853f64f94a9f23d8fb5da2a507197dac15b8a92fa3776b8438c901'
assert sha(B/'source.tar.gz')=='2606677492fb458d737edeadd9d2102036f04cdeaf10cd2e28bd35acfac422d6'
old=json.loads((B/'source-manifest.json').read_text());assert len(old)==146
modified={'terminal/session_calendar.py','terminal/universe_cycle.py','terminal/universe_store.py','README.md','docs/PRD.md'}
added={'tests_terminal/test_calendar_corrections.py','docs/calendar-corrections.md','configs/xkrx-closed-sessions.example.json'}
for path,h in old.items():
    assert sha(B/'source'/path)==h
    if path not in modified:assert sha(R/path)==h,path
dest=F/'source';dest.mkdir(parents=True,exist_ok=False)
paths=sorted(set(old)|added);new={};changes=[];forward=[];backward=[]
for path in paths:
    src=R/path;assert src.is_file() and not src.is_symlink()
    target=dest/path;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(src,target);new[path]=sha(target)
    if old.get(path)==new[path]:continue
    assert path in modified|added
    changes.append(dict(path=path,operation='modify' if path in old else 'add',baseline_sha256=old.get(path),implemented_sha256=new[path],bytes=target.stat().st_size))
    before=(B/'source'/path).read_text().splitlines(True) if path in old else [];after=target.read_text().splitlines(True)
    forward.extend(difflib.unified_diff(before,after,fromfile='a/'+path if path in old else '/dev/null',tofile='b/'+path))
    backward.extend(difflib.unified_diff(after,before,fromfile='a/'+path,tofile='b/'+path if path in old else '/dev/null'))
dump(F/'source-manifest.json',new);dump(F/'baseline-manifest.json',old)
dump(F/'changed-files.json',{'baseline_source_count':146,'baseline_manifest_sha256':sha(B/'source-manifest.json'),'source_count':len(new),'application_files':changes})
dump(F/'unchanged-source.json',{p:h for p,h in old.items() if new[p]==h})
(F/'patch.diff').write_text(''.join(forward));(F/'rollback.diff').write_text(''.join(backward))
scratch=A/'roundtrip';scratch.mkdir(exist_ok=False)
for path in old:
    target=scratch/path;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(B/'source'/path,target)
roundtrip=[]
for filename,expected in [('patch.diff',new),('rollback.diff',old)]:
    result=subprocess.run(['patch','-E','-p1','--batch','-i',str(F/filename)],cwd=scratch,env=dict(os.environ,TMPDIR=str(scratch)),capture_output=True,text=True)
    (F/(filename+'.log')).write_text(result.stdout+result.stderr)
    assert result.returncode==0,result.stderr
    assert {str(p.relative_to(scratch)):sha(p) for p in scratch.rglob('*') if p.is_file()}==expected
    roundtrip.append(dict(patch=filename,exact_manifest_restored=True,count=len(expected)))
with tarfile.open(F/'source.tar.gz','w:gz') as ar:
    for path in paths:ar.add(dest/path,arcname=path,recursive=False)
with tarfile.open(F/'source.tar.gz') as ar:
    assert ar.getnames()==paths
    assert all(m.isfile() and hashlib.sha256(ar.extractfile(m).read()).hexdigest()==new[m.name] for m in ar.getmembers())
result=json.loads((A/'validation-results.json').read_text());assert result['exit_code']==0
result.update(passed=15,failed=0,new_focused_tests=7,reused_related_tests_run=8,patch_roundtrip=roundtrip,
              unchanged_source_count=len(old)-len(modified),no_schema_change=True,ui_and_protected_contracts_unchanged=True,
              synthetic_only=True,production_deployed=False,operator_qa_complete=False,actual_provider_recovery_verified=False)
dump(F/'validation-results.json',result)
for file in ('focused-tests.log','OPERATOR.md'):shutil.copyfile(A/file,F/file)
evidence=Path('/Users/ivarhem/backups/polestar-pt-daily-publication-20260908/universe-restoration-20260915-01/calendar-correction-01/official-closure-evidence.json')
shutil.copyfile(evidence,F/'official-closure-evidence.json')
dump(F/'release.json',dict(frozen_at=now(),source_count=len(new),changed_files=len(changes),
 manifest_sha256=sha(F/'source-manifest.json'),archive_sha256=sha(F/'source.tar.gz'),official_evidence_sha256=sha(F/'official-closure-evidence.json'),
 source_excludes=['state','credentials','cache','databases','article bodies','operating configuration'],
 local_implementation_complete=True,release_ready=False,operator_qa_complete=False,production_deployed=False,actual_provider_recovery_verified=False))
last=datetime.fromtimestamp(max((R/p).stat().st_mtime for p in modified if p.endswith('.py')),timezone.utc).isoformat()
dump(W/'CALENDAR_CORRECTION_PROGRESS.json',dict(updated_at=now(),last_code_change_at=last,current_step='고정 인계 완료 · operator 독립 검증 대기',
 completed_steps=['배포146 모든hash 대조','명시 휴장 예외와 원본/보정 증거 구현','저장 context·캐시 정확 규칙 검증','집중15검사 통과','code-only 정/역patch 및 archive hash 대조'],
 blockers=[],test_results={'passed':15,'failed':0},checkpoint_path=str(F.relative_to(W)),
 production_deployed=False,actual_provider_recovery_verified=False,operational_limits=['Ubuntu 독립 QA/선택 정책 활성화/실제 회차/추천 회복 미검증','Chrome 사용자 유예 유지','투자성과 미검증']))
print((F/'release.json').read_text())
