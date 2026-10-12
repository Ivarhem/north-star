"""Explicit source-only release: never scan/copy runtime/account databases."""
import difflib,hashlib,json,os,re,shutil,subprocess,tarfile
from datetime import datetime,timezone
from pathlib import Path
A=Path(__file__).resolve().parent;W=A.parents[1];R=W/'paper-trader';B=A/'baseline';C=A/'final-candidate'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def write(p,v):p.write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n')
def inv(root):return {str(p.relative_to(root)):sha(p) for p in root.rglob('*') if p.is_file()}
at=datetime.now(timezone.utc).isoformat()
base=json.loads((B/'source-manifest.json').read_text())
assert len(base)==96 and inv(B/'source')==base
assert sha(B/'source-manifest.json')=='d6b64e12c8a66eccd3d03703da4e9f260c2ede4d385c1c230c0afab4400be976'
old=W/'artifacts/ui-recommendations-20260910-01/review/visual-01/final-candidate/source'
assert inv(old)==base
added={'terminal/price_reference.py','docs/price-reference.md','tests_terminal/test_price_reference.py',
       'tests_terminal/test_price_reference_ui.mjs','tests_terminal/build_price_reference_fixture.py'}
names=sorted(set(base)|added);current={p:sha(R/p) for p in names}
changed={p for p in names if base.get(p)!=current[p]}
runtime={'terminal/analysis.py','terminal/analysis_store.py','terminal/price_reference.py',
         'terminal/assets/components.js','terminal/assets/views.js','terminal/assets/tokens.css'}
assert {p for p in changed if p.startswith('terminal/')}==runtime
protected={p:h for p,h in base.items() if (p.startswith('terminal/') and p not in runtime) or p.startswith('configs/')}
assert all(current[p]==h for p,h in protected.items())
logs=A/'local-01'
assert 'Ran 37 tests' in (logs/'python-contracts.log').read_text() and (logs/'python-contracts.log').read_text().rstrip().endswith('OK')
assert 'Ran 2 tests' in (logs/'eod-boundary-added.log').read_text() and (logs/'eod-boundary-added.log').read_text().rstrip().endswith('OK')
assert 'pass 40' in (logs/'node-renderer-app-corrected.log').read_text() and 'fail 0' in (logs/'node-renderer-app-corrected.log').read_text()
assert json.loads((logs/'preserved-record.json').read_text())['all_prior_recommendation_fields_equal']
C.mkdir(exist_ok=False);forward=[];reverse=[];changes=[]
for p in names:
    dest=C/'source'/p;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(R/p,dest)
    if p not in changed:continue
    before=(B/'source'/p).read_text().splitlines(keepends=True) if p in base else []
    after=(R/p).read_text().splitlines(keepends=True)
    forward.extend(difflib.unified_diff(before,after,fromfile='a/'+p if p in base else '/dev/null',tofile='b/'+p))
    reverse.extend(difflib.unified_diff(after,before,fromfile='a/'+p,tofile='b/'+p if p in base else '/dev/null'))
    changes.append(dict(path=p,operation='modify' if p in base else 'add',baseline_sha256=base.get(p),implemented_sha256=current[p],bytes=(R/p).stat().st_size))
write(A/'source-manifest.json',current);(A/'patch.diff').write_text(''.join(forward));(A/'rollback.diff').write_text(''.join(reverse))
with tarfile.open(A/'source.tar.gz','w:gz') as tar:
    for p in names:
        info=tar.gettarinfo(str(R/p),arcname=p);info.uid=info.gid=0;info.uname=info.gname='';info.mtime=0
        with (R/p).open('rb') as f:tar.addfile(info,f)
target=A/'verify-patch';shutil.copytree(B/'source',target);tmp=A/'tmp';tmp.mkdir(exist_ok=True)
for name,expected in [('patch.diff',current),('rollback.diff',base)]:
    with (A/name).open('rb') as f:
        run=subprocess.run(['patch','-E','-p1'],cwd=target,stdin=f,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,env=dict(os.environ,TMPDIR=str(tmp)))
    (A/(name+'.log')).write_bytes(run.stdout)
    assert run.returncode==0 and inv(target)==expected,name
with tarfile.open(A/'source.tar.gz') as tar:
    assert set(tar.getnames())==set(current)
    assert all(m.isfile() and hashlib.sha256(tar.extractfile(m).read()).hexdigest()==current[m.name] for m in tar.getmembers())
assert inv(C/'source')==current and inv(old)==base
release=dict(at=at,baseline_count=96,candidate_count=len(current),changed_count=len(changes),
             baseline_manifest_sha256=sha(B/'source-manifest.json'),candidate_manifest_sha256=sha(A/'source-manifest.json'),
             bundle_sha256=sha(A/'source.tar.gz'),patch_exact=True,rollback_exact=True,archive_exact=True,
             protected_source_hashes=protected,previous_candidate_unchanged=True,production_deployed=False,release_ready=False)
write(A/'release-verification.json',release)
manifest=dict(at=at,application_files=changes,whole_candidate_source_manifest=current,release=release)
write(A/'CHANGED_FILES.json',manifest);write(W/'RECOMMENDATION_RECOVERY_CHANGED_FILES.json',manifest)
fixtures={str(p.relative_to(A)):sha(p) for p in [logs/'generated/fixture.json',logs/'ui/fixture.json',*sorted((A/'rendered').glob('*.html'))]}
write(A/'fixture-manifest.json',fixtures)
validation=dict(at=at,status='local_implementation_verified_external_conditions_unresolved',
    python={'runtime':'3.14.7','unique_passed':38,'main_suite':37,'added_eod':1,'repeated_boundary':1,'logs':['local-01/python-contracts.log','local-01/eod-boundary-added.log']},
    node={'runtime':'24.15.0','passed':40,'log':'local-01/node-renderer-app-corrected.log'},
    initial_harness_failure={'log':'local-01/node-renderer-app.log','cause':'PT_RECOMMENDATIONS_FIXTURE omitted; two test files could not load; corrected runner environment, no product assertion weakened'},
    prior_recommendation_fields_equal=True,before_after_proof='local-01/preserved-record.json',
    browser={'worker_executed':False,'reason':'known SIGABRT; no retry/install/bypass','syntax_checked':True,'operator_expected_checks':28,'operator_visual_pending':True},
    recovery_axes={'input_recovery':'not recovered in production; Yahoo429 external, independent supplier contract not supplied',
                   'qualification':'synthetic positive and complete hold/zero verified; actual qualification after price recovery unobserved',
                   'recommendation_publication':'synthetic source→stored reread→publication→readonly query verified; production not observed',
                   'price_display':'analysis price/date/source projected and actual renderer tested; numeric target/stop unavailable due incompatible/missing current strategy policy; Chrome pending'},
    fixtures=fixtures,release=release,real_market_calls=0,production_access=False,schedules_changed=False,economic_success_verified=False)
write(A/'validation-results.json',validation)
report=f'''# 추천 가격 연결 복구 — CR-009 로컬 인계

분석가격·가격 기준일/시각·통화·원본 출처를 실제 게시 및 readonly 조회와 카드/상세에 연결했다. **운영 입력 복구와 숫자 목표/손절 복구는 미완료**다. Native는 확인 가능한 표시/저장 계약과 안전한 미산출 경로를 구현·격리 검증해 고정 인계한다. 추천 생성 전체 복구/배포/실제 수익 성공을 주장하지 않는다.

## 원인과 변경

사용자 제공 운영17:10/18:23KST 집계는 첫 Yahoo429+11개중지이며 수집 실패가 자격평가보다 먼저다. 이는 모든 종목의 자격 탈락이나 정상0이 아니다. provider_throttle의 host별429중지·영속쿨다운은 의도된 보호다. Native는 실제 요청·운영 확인을 하지 않았고, 이 보호/공급자/정책은 변경하지 않았다.

현재 producer.technical.last는 실제 마지막 close지만 analysis의 명시 레코드에는 별도 가격 projection이 없었다. price_reference가 이를 순수 투영하고 analysis_store는 원래 analysis/source metadata에 맞춰 보존한다. publication/query는 JSON 추가 필드를 기존 원자적·멱등 경로 그대로 전달한다. 이전 이력에 새 값을 소급 쓰거나 GET 계산을 추가하지 않는다.

개요/추천 목록은 종목 이름(공급자 미제공시 명시)·코드·분석가격·거래일·목표/손절의 미산출 사유를 표시한다. 상세에는 공급자 봉 시각, 마감, 수집, 분석 완료, 원래 숫자·통화/단위·조정기준·원본해시·분석 버전을 제공한다. 날짜를 자정 시각으로 바꾸지 않으며 신규 시세로 분석가격을 갱신하지 않는다. compact3/목록20/필터복귀와 이전추천/정상0/실패 구분은 유지한다.

구형 산식은 전략 target 최소/평균/최대, optimizer 채택, 변동성·시장·fund 합의와 stop 최댓값/정규화에 의존한다. 현재 transparent-trend-2는 이에 대응하는 입력/정책이 없다. 현재 전략에 검증된 목표/손절 산식이 없으므로 null과 명시 사유를 보존했다. 임의 비율·타 전략의 수치·기사 숫자로 채우지 않았다. 실제 숫자 목표/손절을 제공하려면 방향·기간·지표·공식/정밀도·정책 버전과 관련 검증의 별도 설계가 필요하다.

[원본 필드/생산자/소비/시점 추적표](paper-trader/docs/price-reference.md), [구형 소스 hash/범위](artifacts/recommendation-recovery-20260910-01/legacy-formula-trace.json), [수용 범위](artifacts/recommendation-recovery-20260910-01/TASK_SPEC.md)를 참조한다. PRD CR009/PT002·003·010에 현재 범위와 공백을 반영했다.

## 검증 사실과 한계

Python38개 고유 검사가 통과했다(37개 묶음+새EOD1, 경계1회 중복 재확인). 실제 합성 수집→생산→독립 자격→저장 재읽기→게시→조회 가격111/정상0, 통화·단위·시점/가격 부족, 원래 분석/수집시각 재사용, EOD지연미제공과15:30마감/수집 분리,429중지/새회차쿨다운/기존유효성과, auth/readonly/paper허위자격 거절을 확인했다. 수정 전후 모든 기존 추천 레코드 필드는 새 price_reference 외 동일했다.

실제 Node renderer/app40개가 통과했다. 최초 실행 스크립트가 기존 UI fixture환경변수를 누락해2개 파일이 로드되지 못했으며 그 실패 로그를 보존하고 설정 수정 후 다시 확인했다. 전체 회계/runner/32GiB archive 검사는 반복하지 않았다. 관련 보호 코드와 configs는 해시 불변이다.

실제 Chrome은 지시대로 재실행하지 않았다. 기존20개기능/배치+1440/390현재/과거/정상0/429가격8개, 총28개 harness와 실제 renderer HTML6개/합성 fixture를 제공한다. syntax만 로컬 확인했고 geometry/실Chrome/육안수용은 operator 미완료다.

## 복구 판정과 인계

| 항목 | 로컬 사실 | 운영/제품 잔여 |
|---|---|---|
| 입력 복구 | 기존 입력·429보호를 합성 검사 | 실제Yahoo 제한 미해결; 독립 공급원 계약/표본 미제공 |
| 정상 자격 판정 | 양성·정상hold0·실패/보류 구분 통과 | 실제 정상시세 뒤 판정 미관측 |
| 추천 게시 | 합성 수집→게시→readonly 조회 성공 | 운영 추천 게시 복구 미관측 |
| 가격 표시 | 분석가격/기준일/출처와 정직한 목표·손절 미산출 표시 | 목표/손절 숫자 산식 공백, 실제Chrome/UI수용 미완료 |

기준96개 → 후보{len(current)}개, 변경{len(changes)}개. Manifest `{release['candidate_manifest_sha256']}`. Patch/rollback/archive/전체해시 검증 통과. 이전96후보와 기존검증은 보존했다. 새 DB/외부의존/정책·일정 변경은 없다.

[검증](artifacts/recommendation-recovery-20260910-01/validation-results.json) · [변경](RECOMMENDATION_RECOVERY_CHANGED_FILES.json) · [고정 후보](artifacts/recommendation-recovery-20260910-01/final-candidate/source-manifest.json) · [실행/롤백/운영 판정](artifacts/recommendation-recovery-20260910-01/OPERATOR.md).

운영자에게 이미 소진한 진단재시도의 반복을 요청하지 않는다. 추후 승인된 검증도 쿨다운/예약충돌 조건을 지키는 기존 정상회차 하나로 제한한다. 배포·운영 UI 반영·실제계좌/주문·수익성은 Native가 수행하거나 확인하지 않았다.
'''
(W/'RECOMMENDATION_RECOVERY_REPORT.md').write_text(report)
progress=dict(updated_at=at,last_code_change_at=datetime.fromtimestamp(max((R/p).stat().st_mtime for p in runtime),timezone.utc).isoformat(),
    phase='implementation_complete',completed_slices=['baseline96 exact','source and legacy formula trace','price projection and immutable clocks','card/detail price states','Python38/Node40 and baseline field comparison','source/patch/rollback/archive fixed'],
    current_one='승인된 로컬 가격 연결·검증·고정 인계 완료',next_one='operator Chrome수용과 실제 입력 복구/현재 전략 목표·손절 정책 공백 검토',
    confirmed_causes=['supplied operational Yahoo429 precedes qualification','analysis price projection missing','legacy levels lack compatible current strategy inputs/policy'],
    test_results=validation['python']|{'node_passed':40,'worker_browser_executed':False},
    unresolved=['actual provider recovery','numeric target/stop policy','operator Chrome/deployment/publication verification'],
    native_implementation_complete=True,production_recovery_verified=False,production_deployed=False,release_ready=False,
    checkpoint_path=str((C/'source-manifest.json').relative_to(W)))
write(W/'RECOMMENDATION_RECOVERY_PROGRESS.json',progress)
for name in ['source-manifest.json','source.tar.gz','patch.diff','rollback.diff','validation-results.json','OPERATOR.md','CHANGED_FILES.json','release-verification.json','fixture-manifest.json']:
    shutil.copy2(A/name,C/name)
shutil.copy2(W/'RECOMMENDATION_RECOVERY_REPORT.md',C/'IMPLEMENTATION_REPORT.md')
links=[]
for p in [R/'AGENTS.md',R/'README.md',R/'docs/PRD.md',R/'docs/price-reference.md',W/'RECOMMENDATION_RECOVERY_REPORT.md']:
    for ref in re.findall(r'\]\(([^)]+)\)',p.read_text()):
        if '://' in ref or ref.startswith('#'):continue
        assert (p.parent/ref.split('#')[0]).resolve().exists(),(p,ref)
        links.append(ref)
write(A/'documentation-checks.json',{'status':'passed','local_links_checked':len(links)})
refs=['RECOMMENDATION_RECOVERY_REPORT.md','RECOMMENDATION_RECOVERY_PROGRESS.json','RECOMMENDATION_RECOVERY_CHANGED_FILES.json','paper-trader/docs/price-reference.md','paper-trader/docs/PRD.md',str((A/'validation-results.json').relative_to(W)),str((C/'source-manifest.json').relative_to(W)),str((A/'OPERATOR.md').relative_to(W))]
assert all((W/p).is_file() for p in refs)
write(W/'status.json',{'phase':'implementation_complete','summary':'분석가격·기준일/출처를 게시·조회·카드/상세에 연결하고 원래 분석시각 보존. Python38·Node40 및 기존 레코드/보호해시·patch/rollback 검증 완료. 실제 공급자429 입력 복구·운영 추천게시·Chrome 수용은 미완료. 현재 전략의 검증된 목표/손절 산식이 없어 숫자는 미산출로 명시. 로컬 인계 완료이며 전체 추천 복구/수익 성공 아님.','artifact_refs':refs})
assert inv(C/'source')==current and inv(old)==base and all(sha(R/p)==h for p,h in current.items())
print(json.dumps(release,indent=2))
