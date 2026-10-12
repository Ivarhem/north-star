"""Freeze the bounded retry guard review; explicit source inventory, no runtime DB."""
import difflib,hashlib,json,os,re,shutil,subprocess,tarfile
from datetime import datetime,timezone
from pathlib import Path
V=Path(__file__).resolve().parent;A=V.parents[1];W=A.parents[1];R=W/'paper-trader'
B=A/'final-candidate';C=V/'final-candidate'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def write(p,v):p.write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n')
def inventory(root):return {str(p.relative_to(root)):sha(p) for p in root.rglob('*') if p.is_file()}
def changes(base,current,root):return [{'path':p,'operation':'modify' if p in base else 'add','baseline_sha256':base.get(p),'implemented_sha256':current[p],'bytes':(root/p).stat().st_size} for p in sorted(current) if base.get(p)!=current[p]]
at=datetime.now(timezone.utc).isoformat();base=json.loads((B/'source-manifest.json').read_text());original=inventory(B)
assert len(base)==92 and sha(B/'source-manifest.json')=='d090e703120e2b916c2fc910b3aa57ceb1fd48fd23dd3a5f6d50b929048e8738'
assert inventory(B/'source')==base
paths=set(base)|{'tests_terminal/test_paper_command_guard.py'}
current={p:sha(R/p) for p in sorted(paths)};delta=changes(base,current,R)
assert {d['path'] for d in delta}=={'terminal/paper_runner.py','terminal/paper_run_store.py','tests_terminal/test_paper_command_guard.py','README.md','docs/PRD.md','docs/paper-repeat.md'}
assert 'Ran 52 tests' in (V/'contracts.log').read_text() and (V/'contracts.log').read_text().rstrip().endswith('OK')
assert 'FAILED (failures=4)' in (V/'before-tests.log').read_text()
operator=Path('/Users/ivarhem/backups/polestar-pt-daily-publication-20260908/p2a-implementation-20260909-01')
evidence=V/'operator-evidence';evidence.mkdir(exist_ok=True);receipts=[]
for name in ('operator-final/skipped-direct.json','operator-final/accounting/operator-accounting.json','operator-final/retry-probe.py.stdout','browser-first-correct/browser-qa-report.json'):
    p=operator/name;dest=evidence/p.name;shutil.copy2(p,dest)
    receipts.append({'original_path':str(p),'copy':str(dest.relative_to(W)),'sha256':sha(p),'performed_by':'operator','candidate':'original 92-file candidate; not this new review'})
accounting=json.loads((evidence/'operator-accounting.json').read_text());browser=json.loads((evidence/'browser-qa-report.json').read_text())
assert accounting['status']=='passed' and len(accounting['checks'])==16 and all(x['passed'] for x in accounting['checks'])
assert browser['status']=='passed' and len(browser['cases'])==12
protected={p:h for p,h in base.items() if current[p]==h}
ui={p:h for p,h in base.items() if p.startswith('terminal/assets/') or p.endswith(('test_paper_repeat_ui.mjs','test_paper_simulation_ui.mjs','browser_paper_repeat.mjs','build_paper_repeat_fixture.py'))}
assert all(current[p]==h for p,h in ui.items())
for p in ('paper_risk.py','paper_execution.py','paper_portfolio.py','paper_simulation.py','service.py','query.py','publication.py'):
    assert current['terminal/'+p]==base['terminal/'+p]
if C.exists():
    assert inventory(C/"source")==current and json.loads((C/"source-manifest.json").read_text())==current
else:
    C.mkdir(exist_ok=False);forward=[];reverse=[]
    for p in sorted(paths):
        dest=C/'source'/p;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(R/p,dest)
        if current[p]==base.get(p):continue
        before=(B/'source'/p).read_text().splitlines(keepends=True) if p in base else []
        after=(R/p).read_text().splitlines(keepends=True)
        forward.extend(difflib.unified_diff(before,after,fromfile='a/'+p if p in base else '/dev/null',tofile='b/'+p))
        reverse.extend(difflib.unified_diff(after,before,fromfile='a/'+p,tofile='b/'+p if p in base else '/dev/null'))
    write(C/'source-manifest.json',current);(C/'patch.diff').write_text(''.join(forward));(C/'rollback.diff').write_text(''.join(reverse))
    with tarfile.open(C/'source.tar.gz','w:gz') as tar:
        for p in sorted(paths):
            info=tar.gettarinfo(str(R/p),arcname=p);info.uid=info.gid=0;info.uname=info.gname='';info.mtime=0
            with (R/p).open('rb') as f:tar.addfile(info,f)
target=V/'verify-patch';shutil.copytree(B/'source',target) if not target.exists() else None;assert inventory(target)==base;tmp=V/'tmp';tmp.mkdir(exist_ok=True)
for name,expected in [('patch.diff',current),('rollback.diff',base)]:
    with (C/name).open('rb') as f:result=subprocess.run(['patch','-E','-p1'],cwd=target,stdin=f,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,env=dict(os.environ,TMPDIR=str(tmp)))
    (V/(name+'.log')).write_bytes(result.stdout);assert result.returncode==0 and inventory(target)==expected,name
with tarfile.open(C/'source.tar.gz') as tar:
    assert set(tar.getnames())==paths
    assert all(m.isfile() and hashlib.sha256(tar.extractfile(m).read()).hexdigest()==current[m.name] for m in tar.getmembers())
assert inventory(B)==original and inventory(C/'source')==current
release={'at':at,'baseline_count':92,'candidate_count':93,'changed_count':6,'baseline_manifest_sha256':sha(B/'source-manifest.json'),'candidate_manifest_sha256':sha(C/'source-manifest.json'),'source_bundle_sha256':sha(C/'source.tar.gz'),'forward_exact':True,'rollback_exact':True,'bundle_exact':True,'previous_candidate_unchanged':True,'workspace_matches_candidate':True,'unchanged_source_count':len(protected),'ui_hashes_unchanged':ui,'protected_source_hashes':protected}
write(V/'release-verification.json',release)
prior=json.loads((A/'baseline/source-manifest.json').read_text())
manifest={'at':at,'baseline_count':82,'baseline_manifest_sha256':sha(A/'baseline/source-manifest.json'),'candidate_count':93,'application_files':changes(prior,current,R),'review_baseline_count':92,'review_baseline_manifest_sha256':sha(B/'source-manifest.json'),'review_application_files':delta,'whole_candidate_source_manifest':current,'candidate_manifest_sha256':release['candidate_manifest_sha256'],'source_bundle_sha256':release['source_bundle_sha256'],'current_candidate':str(C.relative_to(W)),'production_deployed':False,'schedules_changed':False,'p2b_p3_started':False}
write(W/'P2A_CHANGED_FILES.json',manifest)
tests=re.findall(r'^(test_\S+) \(([^)]+)\) \.\.\. ',(V/'contracts.log').read_text(),re.M);assert len(tests)==52
validation={'at':at,'status':'passed','review':'pt_investment_agent_p2a_retry_20260909_01','synthetic_only':True,'before':{'source_manifest_sha256':sha(B/'source-manifest.json'),'log':'before-tests.log','tests_run':5,'failed_assertions_including_subtests':4,'operator_reproduction':'operator-evidence/skipped-direct.json'},'after':{'runtime':'Python 3.14.7','passed':52,'new_guard':5,'p2a':23,'p1':24,'log':'contracts.log','tests':[{'name':n,'path':p} for n,p in tests]},'previous_evidence':{'initial_worker_validation':'before/validation-results.json','operator_receipts':receipts,'operator_accounting_checks':16,'operator_browser_cases':12,'scope_note':'Prior candidate operator evidence preserved; new UI/HTML/renderer and accounting implementation hashes unchanged. No worker browser run or new independent accounting run.'},'release':release,'remaining_limits':['new fixed candidate independent QA/deployment not performed by worker','one currency/asset synthetic path; no operating repeat or financial outcome evidence','P2-B/P3 not started'],'production_deployed':False,'schedules_changed':False,'external_market_model_calls':0,'economic_success_verified':False}
write(V/'validation-results.json',validation)
write(A/'validation-results.json',{'status':'passed','current_review':str((V/'validation-results.json').relative_to(W)),'current_candidate':str(C.relative_to(W)),'prior_validation_preserved':str((V/'before/validation-results.json').relative_to(W)),'review_results':validation})
report=f'''# P2-A 관리 명령 종료 경계 보완 — retry-01

skip 또는 P1 실행 없는 실패로 끝난 관리 명령의 exact request가 직접 P1 호출로 새 event·revision·조회 게시를 만들던 결함을 수정했다. 기존 입력 없는 불필요 retry 처리, P1 회계·반올림, UI는 보존했다. 원래 보고서는 artifacts/p2a-repeat/review/retry-01/before/P2A_IMPLEMENTATION_REPORT.md에 보존했다.

## 원인과 수정

paper_run_store.authorize가 request hash만 확인했고 runner 종료 상태를 확인하지 않았다. 또한 skip/실행 없는 실패는 진행점 reconcile 때만 저장되어 그 전 중단에는 prepared 요청만 남았다. 이제 prepare의 같은 BEGIN IMMEDIATE 안에서 skip을 고정한다. 실행 없는 실패도 실제 P1 event 부재 확인과 종료 기록을 같은 transaction에서 수행한다. authorize는 runner 종료 명령의 신규 P1 실행을 managed_command_not_executable로 거절한다. 실제 커밋된 정확한 P1 정상/실패 event의 재생과 게시 실패 복구는 유지한다. 종료 기록은 실제 P1 event를 덮어쓸 수 없다.

런타임 변경은 terminal/paper_run_store.py와 terminal/paper_runner.py뿐이다. schema·회계 정책·guard 권한을 추가/완화하지 않는다. 공유 분석 DB의 기존 BEGIN IMMEDIATE가 종료 결정과 P1 쓰기를 직렬화한다. 준비된 정상 명령은 실행할 수 있고, 종료된 명령은 진행점 저장 전에도 재실행하지 못한다.

## 실제 검증과 보존

수정 전 신규5개 실행에서 assertion4건(입력 유/무 subtest 포함)이 실패했다. 수정 후 신규5 + P2-A23 + P1 24 =52개 통과. 입력 유/무 skip→다음 회차, 준비 직후 중단, 실행 없는 실패→진행점 전 중단, exact request 거절 후 P1 event/상태/outbox/revision/조회 문서 및 조회DB bytes 불변, 정상 준비 명령 직접 실행, 정상/실패 event 재생을 검증했다. 기존 커밋/게시/진행점 중단복구·경쟁 잠금·원본 보호·readonly 회귀도 통과했다.

operator의 이전 후보 회계16·실제 Chrome1440/390px 12case 및 retry probe·실패 재현을 복사/hash로 연결했다. 새 브라우저나 회계13/16 전수 대조를 worker에서 다시 실행하지 않았다. UI/HTML 생성기/renderer/harness, P1 risk/execution/portfolio와 조회/게시/서비스 파일 hash는 이전 후보와 동일하다. 이전 반올림7 검사는 보존하며 계산 변경이 없어 반복하지 않았다. 기존92개 후보·원래 P1 rounding-01·과거 QA는 덮어쓰지 않았다.

## 새 고정 인계

기준92개 대비 수정5/추가1, 새93개. Manifest `{release['candidate_manifest_sha256']}`, bundle `{release['source_bundle_sha256']}`. patch 적용→93개 전수hash, rollback→92개 전수hash, archive 모든entry 검증 통과. 누적 변경 목록은 P1 기준82개와 이번92개 기준 delta를 구분한다. DB/계좌/운영 원문은 포함하지 않는다.

[검증](artifacts/p2a-repeat/review/retry-01/validation-results.json), [변경 목록](P2A_CHANGED_FILES.json), [새 manifest](artifacts/p2a-repeat/review/retry-01/final-candidate/source-manifest.json), [operator 절차](artifacts/p2a-repeat/review/retry-01/OPERATOR.md), [PRD](paper-trader/docs/PRD.md).

로컬 수정·합성 검증·고정 인계 완료다. 새 후보의 독립 QA/운영 배포·예약·계좌·실주문·시장/모델 호출은 worker가 수행하지 않았다. 실제 운영·저관리·수익성 성공을 뜻하지 않으며 P2-B/P3는 미착수다.
'''
(W/'P2A_IMPLEMENTATION_REPORT.md').write_text(report)
operator_note=f'''# retry-01 고정 후보 검증·복원

새 후보: `final-candidate/source/`, manifest `{release['candidate_manifest_sha256']}`, source.tar.gz `{release['source_bundle_sha256']}`. 적용 기준은 원래 `artifacts/p2a-repeat/final-candidate/source/`의92개이며 manifest `{release['baseline_manifest_sha256']}`다. 원본은 수정하지 말고 새 격리 디렉터리에 복사한 뒤 patch를 적용한다. worker는 운영 적용을 실행하지 않았다.

기존 Python3.12에서 새 candidate/source를 cwd로 다음 합성 검사만 실행한다. 설치·환경변경·실제 데이터·외부호출이 필요 없다. TMPDIR도 허용된 격리 폴더를 사용한다.

```sh
PYTHONDONTWRITEBYTECODE=1 python -B -m unittest tests_terminal.test_paper_command_guard tests_terminal.test_paper_repeat tests_terminal.test_paper_simulation -v
```

기대52개 통과. 신규5개는 exact request 직접호출 차단과 P1 event/revision/조회 bytes 불변, 준비/종료/진행점 중단, 정상 준비 실행과 커밋 실패 재생을 포함한다. 실제 프로세스 종료검사는 합성 child의 exit77만 사용한다. 최초 결함은 before-tests.log와 operator-evidence/skipped-direct.json, 이전 불필요 retry probe는 operator-evidence/retry-probe.py.stdout에 보존했다.

`patch -E -p1 < /absolute/path/to/final-candidate/patch.diff`를 기준92개 **복사본**에서 실행하고 source-manifest.json의 모든 파일 SHA256을 대조한다. 새후보 복사본에서 rollback.diff를 같은 방식으로 적용하면 정확히92개로 복원된다. 이는 소스 rollback만 검증한 것이며 DB/기록 삭제나 운영 rollback 명령이 아니다. 이전 코드에는 이 종료 guard 결함이 있으므로 복원본을 안전한 관리 명령 실행으로 간주하지 않는다. DB schema 변경은 없다.

UI 원본/생성기/harness hash는 release-verification.json에 이전 후보와 동일함을 기록했다. operator 이전 browser-first-correct 1440/390px12case와 회계16이 통과했고 사본은 operator-evidence에 있다. UI HTML은 새로 만들지 않았고 변경 영향 없는 전수 브라우저/회계 검사를 요구하지 않는다. 새 runtime guard의 독립 QA는 이번52개 명령으로 수행한다.

합성 성공은 실제 투자 성과가 아니다. 운영 서비스/예약/배포/실계좌/실주문/외부 시장·모델/P2-B/P3는 이번 worker 범위 밖이다.
'''
(V/'OPERATOR.md').write_text(operator_note)
old_operator=(A/'OPERATOR.md').read_text()
if not old_operator.startswith('> 최신 관리 명령'): (A/'OPERATOR.md').write_text('> 최신 관리 명령 종료 경계 인계는 [retry-01](review/retry-01/OPERATOR.md)를 따른다. 아래는 원래92개 후보 당시 기록이며 그대로 보존한다.\n\n'+old_operator)
last_code=datetime.fromtimestamp(max((R/d['path']).stat().st_mtime for d in delta if d['path'].endswith('.py')),timezone.utc).isoformat()
progress={'updated_at':at,'last_code_change_at':last_code,'phase':'implementation_complete','completed_checkpoints':['A','B','C','retry-01 terminal command guard'],'current_one':'종료 명령 직접 P1 실행 차단·관련52검사·새93개 고정 인계 완료','next_one':'operator 새 고정 후보 독립 QA; P2-B/P3 자동 착수 없음','blockers':[],'checkpoint_path':str((V/'release-verification.json').relative_to(W)),'test_results':{'review_passed':52,'new_guard':5,'p2a':23,'p1':24,'prior_operator_accounting':16,'prior_operator_browser':12,'prior_checks_not_rerun':True},'previous_progress':str((V/'before/P2A_IMPLEMENTATION_PROGRESS.json').relative_to(W)),'production_deployed':False,'schedules_changed':False,'operator_pending':['new fixed candidate independent QA'],'artifact_refs':['P2A_IMPLEMENTATION_REPORT.md','P2A_CHANGED_FILES.json',str((V/'validation-results.json').relative_to(W)),str((C/'source-manifest.json').relative_to(W))]}
write(W/'P2A_IMPLEMENTATION_PROGRESS.json',progress)
refs=['P2A_IMPLEMENTATION_REPORT.md','P2A_IMPLEMENTATION_PROGRESS.json','P2A_CHANGED_FILES.json','paper-trader/docs/PRD.md',str((V/'validation-results.json').relative_to(W)),str((V/'OPERATOR.md').relative_to(W)),str((C/'source-manifest.json').relative_to(W)),str((C/'source.tar.gz').relative_to(W))]
for ref in refs:assert (W/ref).is_file(),ref
checked=[]
for p in (R/'README.md',R/'docs/PRD.md',R/'docs/paper-repeat.md',W/'P2A_IMPLEMENTATION_REPORT.md'):
    for ref in re.findall(r'\]\(([^)]+)\)',p.read_text()):
        if '://' in ref or ref.startswith('#'):continue
        assert (p.parent/ref.split('#')[0]).resolve().exists(),(p,ref);checked.append(ref)
write(V/'documentation-checks.json',{'status':'passed','links_checked':len(checked)})
write(W/'status.json',{'phase':'implementation_complete','summary':'P2-A 종료 관리 명령의 직접 P1 재실행 차단과 원자적 skip/실행 없는 실패 저장 완료. 관련52개 검사 통과, 기존 정상/실패 event 재생·복구·UI·회계 보호 보존. 기준92→새93개 patch/rollback/hash 검증. 새 후보 운영·예약·계좌·실주문·외부호출·P2-B/P3 미수행; 합성 손익은 실제 수익 아님.','artifact_refs':refs})
for p,name in [(W/'P2A_IMPLEMENTATION_REPORT.md','IMPLEMENTATION_REPORT.md'),(W/'P2A_CHANGED_FILES.json','changed-files.json'),(V/'OPERATOR.md','OPERATOR.md'),(V/'validation-results.json','validation-results.json'),(V/'release-verification.json','release-verification.json'),(V/'documentation-checks.json','documentation-checks.json')]:shutil.copy2(p,C/name)
assert inventory(B)==original and inventory(C/'source')==current and all(sha(R/p)==h for p,h in current.items())
print(json.dumps({k:release[k] for k in ('candidate_count','changed_count','candidate_manifest_sha256','source_bundle_sha256','previous_candidate_unchanged','forward_exact','rollback_exact')},indent=2))
