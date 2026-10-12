"""Freeze only the explicit product inventory; never inspect runtime data."""
from pathlib import Path
from datetime import datetime,timezone
import json,hashlib,shutil,tarfile,difflib,subprocess,os,re

W=Path(__file__).resolve().parents[4]
A=W/'artifacts/recommendation-alignment-20260910-01'
V=Path(__file__).resolve().parent
R=W/'paper-trader'
C=V/'final-candidate'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def write(p,value):p.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n')
def inventory(root):return {str(p.relative_to(root)):sha(p) for p in sorted(root.rglob('*')) if p.is_file()}
baselines={107:A/'final-candidate',96:A/'baseline96'}
base={n:json.loads((p/'source-manifest.json').read_text()) for n,p in baselines.items()}
assert sha(A/'final-candidate/source-manifest.json')=='5b15db4f9f93d6c3802412d394130d4fa3d9426a39bb42ee9fb60a06e3949bf9'
assert sha(A/'final-candidate/source.tar.gz')=='fb4ca3bd50443ba7279ce2850bc8d33fbf972390259b3196c7f8a6128f1339c8'
assert all(inventory(baselines[n]/'source')==m for n,m in base.items())
current={p:sha(R/p) for p in sorted(base[107])}
runtime={'terminal/research_price_plan.py','terminal/analysis_store.py','terminal/assets/components.js'}
assert {p for p in current if p.startswith('terminal/') and current[p]!=base[107][p]}==runtime
protected={p:h for p,h in base[107].items() if (p.startswith('terminal/') and p not in runtime) or p.startswith('configs/')}
assert all(current[p]==h for p,h in protected.items())
assert 'Ran 10 tests' in (V/'python.log').read_text() and (V/'python.log').read_text().rstrip().endswith('OK')
assert 'pass 4' in (V/'node.log').read_text() and 'fail 0' in (V/'node.log').read_text()
assert "KeyError: 'not_before_at'" in (V/'before-reproduction.log').read_text()
C.mkdir(exist_ok=False)
for p in current:
    target=C/'source'/p;target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(R/p,target)
write(V/'source-manifest.json',current)
with tarfile.open(V/'source.tar.gz','w:gz') as archive:
    for p in current:
        info=archive.gettarinfo(str(R/p),arcname=p);info.uid=info.gid=0;info.uname=info.gname='';info.mtime=0
        with (R/p).open('rb') as stream:archive.addfile(info,stream)
with tarfile.open(V/'source.tar.gz') as archive:
    assert set(archive.getnames())==set(current)
    assert all(m.isfile() and hashlib.sha256(archive.extractfile(m).read()).hexdigest()==current[m.name] for m in archive.getmembers())
comparisons={};tmp=V/'tmp';tmp.mkdir(exist_ok=True)
for n,m in base.items():
    forward=[];reverse=[];changes=[]
    for p in sorted(set(m)|set(current)):
        if m.get(p)==current.get(p):continue
        before=(baselines[n]/'source'/p).read_text().splitlines(keepends=True) if p in m else []
        after=(R/p).read_text().splitlines(keepends=True) if p in current else []
        forward.extend(difflib.unified_diff(before,after,fromfile='a/'+p if p in m else '/dev/null',tofile='b/'+p if p in current else '/dev/null'))
        reverse.extend(difflib.unified_diff(after,before,fromfile='a/'+p if p in current else '/dev/null',tofile='b/'+p if p in m else '/dev/null'))
        changes.append({'path':p,'operation':'modify' if p in m and p in current else 'add' if p in current else 'delete','baseline_sha256':m.get(p),'implemented_sha256':current.get(p),'bytes':(R/p).stat().st_size if p in current else 0})
    patch=f'patch-from-{n}.diff';rollback=f'rollback-to-{n}.diff'
    (V/patch).write_text(''.join(forward));(V/rollback).write_text(''.join(reverse))
    write(V/f'baseline-{n}-manifest.json',m)
    target=V/f'verify-{n}';shutil.copytree(baselines[n]/'source',target)
    for name,expected in [(patch,current),(rollback,m)]:
        with (V/name).open('rb') as stream:
            result=subprocess.run(['patch','-E','-p1'],cwd=target,stdin=stream,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,env=dict(os.environ,TMPDIR=str(tmp)))
        (V/(name+'.log')).write_bytes(result.stdout)
        assert result.returncode==0 and inventory(target)==expected,name
    comparisons[str(n)]={'baseline_source':str((baselines[n]/'source').relative_to(W)),'baseline_manifest_sha256':sha(baselines[n]/'source-manifest.json'),'application_files':changes,'patch':patch,'rollback':rollback,'patch_exact':True,'rollback_exact':True}
at=datetime.now(timezone.utc).isoformat()
release={'at':at,'source_count':len(current),'manifest_sha256':sha(V/'source-manifest.json'),'archive_sha256':sha(V/'source.tar.gz'),'archive_exact':True,'prior107_source_and_archive_unchanged':True,'operating96_baseline_unchanged':True,'protected107_source_hashes':protected,'runtime_changed':sorted(runtime),'release_ready':False}
write(V/'release-verification.json',release)
changes={'at':at,'comparisons':comparisons,'whole_candidate_source_manifest':current,'release':release}
write(V/'CHANGED_FILES.json',changes);write(W/'RECOMMENDATION_ALIGNMENT_CHANGED_FILES.json',changes)
fixtures={str(p.relative_to(V)):sha(p) for p in [V/'generated/fixture.json',V/'ui/fixture.json',*sorted((V/'rendered').glob('*.html'))]}
write(V/'fixture-manifest.json',fixtures)
validation={'at':at,'status':'native_implementation_complete_operator_pending','python':{'runtime':'3.14.7','passed':10,'log':'python.log'},'renderer':{'runtime':'Node24.15.0','passed':4,'log':'node.log','fresh_fixture':True},'before':{'expected_failure':True,'reason':'not_before_at missing in frozen107','log':'before-reproduction.log'},'acceptance':{'strict_future_contract':True,'first_binding_hash_includes_cutoff':True,'delayed_binding_and_equal_close_exclusion':True,'retry_and_query_immutable':True,'old_bound_contract_not_retrofitted':True,'P_S_T_unchanged':True,'publication_interruption_recovery':True,'readonly_auth_schema_preserved':True,'operator_handoff':True},'reuse':{'prior107_python_node':'operator passed per user-provided observation; not rerun broadly','prior107_chrome':{'passed':30,'source_manifest':'5b15db4f9f93d6c3802412d394130d4fa3d9426a39bb42ee9fb60a06e3949bf9','evidence_origin':'user summary; no backup access'},'unrelated_order_accounting_runner_policy':'source hashes unchanged; no broad regressions repeated'},'browser':{'worker_executed':False,'syntax_checked':True,'reason':'known SIGABRT; no retry/install/bypass','new_candidate_operator_pending':True,'harness_cases':30},'outcome_states':{'local_binding_fix_complete':True,'real_input_recovered':False,'actual_recommendation_count_last_supplied':0,'production_deployed_by_native':False,'new_candidate_deployment_verified':False,'future_evaluator_implemented':False,'investment_performance_verified':False},'fixtures':fixtures,'release':release}
write(V/'validation-results.json',validation)
rel=str(V.relative_to(W));delta=len(comparisons['107']['application_files']);cumulative=len(comparisons['96']['application_files'])
report=f'''# CR010 binding-01 — 최초 기록 이후 관찰 경계

신규 연구계획 최초 바인딩에 `future_evaluation.not_before_at=generated_at`을 같은 트랜잭션·plan ID 해시 안에 고정했다. 관찰 대상은 **trading_day > basis_trading_day AND session_close_at > not_before_at**을 모두 만족하는 처음20세션이다. 같은 시각 마감은 제외한다. 수집 시각을 마감으로 대체하지 않는다. 평가 엔진은 추가하지 않았다.

원인은 `research_price_plan.build`의 시작 정의에 기준 거래일만 있었고 `analysis_store.stage`의 최초 바인딩에도 관찰 하한이 없었던 것이다. 분석일9/9·최초 기록9/12의 지연 사례에서 이미 끝난 마감을 사전 성과로 삼을 수 있었다. 수정 전107에서 실제 저장 경로의 필드 누락을 재현했다. 새로운 시작 계약은 `after_first_binding_v1`이며 P/S/T 공식 및 정책 해시는 유지한다.

과거 바인딩은 재사용하며 경계를 소급 추가하지 않는다. 동일 입력 재시도/조회와 게시중단 복구는 처음 경계를 보존한다. 상세 문구는 최초 기록 이후·동시 마감 제외를 설명하고 기존 경계 없는 계획은 미기록/소급 평가 불가로 표시한다. 가격 기준일, 원래 분석 완료시각, 최초 기록시각을 별도로 유지한다.

## 검증과 변경 영향

관련 Python10개 통과: 지연/최초바인딩/재시도·기존계약 보존, 원래 P/S/T, 게시복구, authenticated readonly HTTP·두 schema 불변 포함. 새 폴더에서 실제 합성 수집→분석→저장→게시→조회 fixture를 생성하고 actual renderer4개가 통과했다. 현재·지난 숫자/미산정·정상0·429·상세 복귀와 경계 미기록 문구를 검증했다. 정적 HTML6개를 남겼으나 실제 브라우저 관측으로 부르지 않는다.

기존107의 operator Python/Node 및 실제Chrome30 통과는 사용자 제공 사실이다. 이번 수정본 Chrome30/harness에는 현재·지난 계획 상세의 시작 경계 assertions를 추가했다. Native는 worker SIGABRT 때문에 재실행하지 않았고 operator의 실제Chrome/시각수용 전 release_ready=false다. 이전 전체 회계·runner·공급자·429 검사를 반복하지 않았으며 해당 source hashes로 변경 없음을 확인했다.

runtime 변경은 `terminal/research_price_plan.py`, `terminal/analysis_store.py`, `terminal/assets/components.js` 세 파일뿐이다. 검사/문서 포함 직전107 대비 {delta}개 변경, 운영96 대비 누적 {cumulative}개 변경이다. 추천선정/가격검증/달력/TTL/429/주문/회계/query/auth/실행기/configs와 DB 초기화/DDL은 수정하지 않았다.

## 고정 인계와 남은 상태

후보 {len(current)}개, manifest `{release['manifest_sha256']}`, archive `{release['archive_sha256']}`. 두 기준 patch/rollback 전체해시와 archive 검증을 통과했다. 이전107 소스/manifest/archive와 원래 검증을 보존했다. 이전 최상위 보고/진도/status는 이번 review의 before/에도 보존했다.

입력 공급자429·실추천생성0은 사용자 제공 마지막 관측으로 남는다. 실제 입력 복구, 새 후보 운영배포/화면 수용, 후속20세션 평가, 투자 수익은 검증되지 않았다. 권한/내부 objective/예산/누적 카운터·계좌·실주문·외부호출·예약을 변경하지 않았다. 운영자에게 로컬 구현과 재현 가능한 후보만 인계한다.

[검증]({rel}/validation-results.json) · [후보 manifest]({rel}/final-candidate/source-manifest.json) · [변경 목록](RECOMMENDATION_ALIGNMENT_CHANGED_FILES.json) · [명령/Chrome/rollback]({rel}/OPERATOR.md) · [계약](paper-trader/docs/research-price-plan.md).
'''
(W/'RECOMMENDATION_ALIGNMENT_REPORT.md').write_text(report)
progress={'updated_at':at,'last_code_change_at':datetime.fromtimestamp(max((R/p).stat().st_mtime for p in runtime),timezone.utc).isoformat(),'phase':'implementation_complete','current_one':'최초 바인딩 관찰 경계 구현·관련 검증·고정 인계 완료','next_one':'operator 새 후보 Chrome/시각수용·승인된 운영검증','completed_slices':['107 baseline exact','strict cutoff stored before plan hash','prior records and retry preserved','Python10 and fresh renderer4','107/96 patches rollback and archive verified'],'blockers':[],'operational_limits':['provider429 remains','actual recommendations0 per last supplied observation','new Chrome/deployment unverified','future evaluator not implemented','investment performance unverified'],'test_results':validation['python']|{'renderer_passed':4,'new_browser_executed':False},'checkpoint_path':str((C/'source-manifest.json').relative_to(W)),'native_implementation_complete':True,'release_ready':False,'outcome_states':validation['outcome_states']}
write(W/'RECOMMENDATION_ALIGNMENT_PROGRESS.json',progress)
for name in ['source-manifest.json','source.tar.gz','patch-from-107.diff','rollback-to-107.diff','patch-from-96.diff','rollback-to-96.diff','CHANGED_FILES.json','validation-results.json','release-verification.json','fixture-manifest.json','OPERATOR.md']:
    shutil.copy2(V/name,C/name)
shutil.copy2(W/'RECOMMENDATION_ALIGNMENT_REPORT.md',C/'IMPLEMENTATION_REPORT.md')
links=[]
for p in [R/'README.md',R/'AGENTS.md',R/'docs/PRD.md',R/'docs/research-price-plan.md',W/'RECOMMENDATION_ALIGNMENT_REPORT.md']:
    for ref in re.findall(r'\]\(([^)]+)\)',p.read_text()):
        if '://' in ref or ref.startswith('#'):continue
        assert (p.parent/ref.split('#')[0]).resolve().exists(),(str(p),ref)
        links.append(ref)
write(V/'documentation-checks.json',{'passed':True,'local_links_checked':len(links)})
refs=['RECOMMENDATION_ALIGNMENT_REPORT.md','RECOMMENDATION_ALIGNMENT_PROGRESS.json','RECOMMENDATION_ALIGNMENT_CHANGED_FILES.json',rel+'/validation-results.json',rel+'/final-candidate/source-manifest.json',rel+'/OPERATOR.md']
assert all((W/p).is_file() for p in refs)
write(W/'status.json',{'phase':'implementation_complete','summary':'CR010 최초 기록 이후의 엄격한 관찰 경계 고정 완료. Python10·새 fixture renderer4·107/96 patch/rollback 및 archive 검증 통과. 기존 계획·P/S/T·추천/주문/readonly 보호 보존. 실제429입력·추천0·신규Chrome/배포·후속평가·투자성과는 미완료로 분리해 operator 인계.','artifact_refs':refs})
assert inventory(C/'source')==current and all(sha(R/p)==h for p,h in current.items())
assert all(inventory(baselines[n]/'source')==m for n,m in base.items())
print(json.dumps({k:v for k,v in release.items() if k!='protected107_source_hashes'},indent=2))
