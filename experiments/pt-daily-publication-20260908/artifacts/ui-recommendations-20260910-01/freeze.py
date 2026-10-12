"""Explicit UI source freeze and reversible patch verification; no runtime data."""
import difflib,hashlib,json,os,re,shutil,subprocess,tarfile
from datetime import datetime,timezone
from pathlib import Path
A=Path(__file__).resolve().parent;W=A.parents[1];R=W/'paper-trader';B=A/'baseline';C=A/'final-candidate'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def write(p,v):p.write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n')
def inventory(p):return {str(f.relative_to(p)):sha(f) for f in p.rglob('*') if f.is_file()}
at=datetime.now(timezone.utc).isoformat();base=json.loads((B/'source-manifest.json').read_text())
old=W/'artifacts/p2a-repeat/review/retry-01/final-candidate';old_hashes=inventory(old)
assert sha(old/'source-manifest.json')==sha(B/'source-manifest.json')=='4b383b838b960ca138abf92a8ba482bc75d862bf53287f7ea4fe7c37e810b28e'
assert len(base)==93 and inventory(B/'source')==inventory(old/'source')==base
added={'tests_terminal/ui_recommendations_fixture.mjs','tests_terminal/test_recommendations_ui.mjs','tests_terminal/test_recommendations_app.mjs'}
current={p:sha(R/p) for p in sorted(set(base)|added)};changed={p for p,h in current.items() if base.get(p)!=h}
assert changed==added|{'README.md','AGENTS.md','docs/PRD.md','terminal/assets/views.js','terminal/assets/components.js','terminal/assets/tokens.css','tests_terminal/browser.mjs','tests_terminal/test_ui.mjs','tests_terminal/test_product.py'},changed
protected={p:h for p,h in base.items() if p.startswith('terminal/') and not p.startswith('terminal/assets/')}
assert all(current[p]==h for p,h in protected.items())
node=(A/'node-final.log').read_text();assert 'tests 44' in node and 'pass 44' in node and 'fail 0' in node
http=(A/'http-final.log').read_text();assert 'Ran 2 tests' in http and http.rstrip().endswith('OK')
browser=json.loads((A/'browser/browser-report.json').read_text());assert browser['geometry']==[] and browser['checks'][0]['status']=='blocked'
C.mkdir(exist_ok=False);forward=[];reverse=[];changes=[]
for p in sorted(current):
    dest=C/'source'/p;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(R/p,dest)
    if p not in changed:continue
    before=(B/'source'/p).read_text().splitlines(keepends=True) if p in base else []
    after=(R/p).read_text().splitlines(keepends=True)
    forward.extend(difflib.unified_diff(before,after,fromfile='a/'+p if p in base else '/dev/null',tofile='b/'+p))
    reverse.extend(difflib.unified_diff(after,before,fromfile='a/'+p,tofile='b/'+p if p in base else '/dev/null'))
    changes.append({'path':p,'operation':'modify' if p in base else 'add','baseline_sha256':base.get(p),'implemented_sha256':current[p],'bytes':(R/p).stat().st_size})
write(A/'source-manifest.json',current);(A/'patch.diff').write_text(''.join(forward));(A/'rollback.diff').write_text(''.join(reverse))
with tarfile.open(A/'source.tar.gz','w:gz') as tar:
    for p in sorted(current):
        info=tar.gettarinfo(str(R/p),arcname=p);info.uid=info.gid=0;info.uname=info.gname='';info.mtime=0
        with (R/p).open('rb') as f:tar.addfile(info,f)
dest=A/'verify-patch';shutil.copytree(B/'source',dest);tmp=A/'tmp';tmp.mkdir(exist_ok=True)
for name,expected in [('patch.diff',current),('rollback.diff',base)]:
    with (A/name).open('rb') as f:run=subprocess.run(['patch','-E','-p1'],cwd=dest,stdin=f,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,env=dict(os.environ,TMPDIR=str(tmp)))
    (A/(name+'.log')).write_bytes(run.stdout);assert run.returncode==0 and inventory(dest)==expected,name
with tarfile.open(A/'source.tar.gz') as tar:
    assert set(tar.getnames())==set(current)
    assert all(m.isfile() and hashlib.sha256(tar.extractfile(m).read()).hexdigest()==current[m.name] for m in tar.getmembers())
assert inventory(C/'source')==current and inventory(old)==old_hashes
release={'at':at,'baseline_count':93,'candidate_count':len(current),'changed_count':len(changed),'baseline_manifest_sha256':sha(B/'source-manifest.json'),'candidate_manifest_sha256':sha(A/'source-manifest.json'),'bundle_sha256':sha(A/'source.tar.gz'),'forward_exact':True,'rollback_exact':True,'archive_exact':True,'workspace_matches_candidate':True,'previous_candidate_preserved':True,'backend_protected_hashes_unchanged':protected,'runtime_change_paths':[p for p in sorted(changed) if p.startswith('terminal/')],'release_ready':False,'reason':'Actual Chrome UI-04 QA blocked before page render'}
write(A/'release-verification.json',release)
write(W/'UI_CHANGED_FILES.json',{'at':at,'baseline_count':93,'candidate_count':len(current),'baseline_manifest_sha256':release['baseline_manifest_sha256'],'application_files':changes,'whole_candidate_source_manifest':current,'candidate_manifest_sha256':release['candidate_manifest_sha256'],'source_bundle_sha256':release['bundle_sha256'],'backend_protected_unchanged':True,'production_deployed':False,'schedules_changed':False})
validation={'at':at,'status':'local_passed_browser_blocked','synthetic_only':True,'node':{'runtime':'24.15.0','passed':44,'new_ui_renderer':9,'actual_app_handlers_with_dom_double':1,'existing_ui':21,'p1_p2_renderer':13,'log':'node-final.log'},'python':{'runtime':'3.14.7','passed':2,'scope':'ASGI HTTP/auth/all imported assets/read DB unchanged and dependency/readonly boundaries','log':'http-final.log'},'browser':{'status':'blocked','attempted':True,'actual_page_opened':False,'geometry_verified':False,'report':'browser/browser-report.json','reason':'Chrome exited null/SIGABRT before page render','operator_command':'OPERATOR.md','install_or_bypass':False},'acceptance':{'UI-01':'local_renderer_and_app_tests_passed','UI-02':'bounded_count_and_navigation_handlers_passed; actual_layout_pending','UI-03':'individual_validity_counts_and_current_first_passed','UI-04':'node_http_passed; actual_Chrome_1440_390_pending'},'fixture_provenance':'Fresh synthetic producer/query base; 300 generated articles mirror only supplied aggregate (183 current/117 expired); not copied operating records','input_fixture_hashes':{str(p.relative_to(A)):sha(p) for p in (A/'base-fixture/fixture.json',A/'ui-fixture/fixture.json',A/'p1-fixture/paper-simulation.json',A/'p2-fixture/paper-repeat.json')},'render_comparison':json.loads((A/'render-comparison.json').read_text()),'prior_failure':{'log':'node-first.log','passed':29,'failed':1,'cause':'Old generic no-publication phrase assertion replaced by precise excluded-state + current=null assertion; no product gate weakened'},'release':release,'production_deployed':False,'schedules_changed':False,'external_market_model_calls':0,'economic_success_verified':False}
validation['harness_wait_probe']=json.loads((A/'render-wait-results.json').read_text())
write(A/'validation-results.json',validation)
report=f'''# 추천 상태·콘텐츠 균형 UI 구현 인계

PT-003/010, PRD v0.1 CR-007 및 UI-01~04에 맞춰 추천 상태 요약과 제한된 콘텐츠 목록을 구현했다. **로컬 코드·검사는 완료했고 실제 Chrome 수용 검증은 실행 환경 차단으로 남았다. release_ready=false이며 UI-04 전체 통과를 선언하지 않는다.** 운영 반영은 수행하지 않았다.

## 달라진 화면과 의미

첫 화면은 추천 판단 전체 폭 요약 뒤 이슈/급등주 보조2열(760px 이하1열)로 구성한다. 429·입력 실패는 '추천 판단 대기'와 시세 확인 불가·마지막 분석·다음 정기 분석 확인으로 표시한다. 정상0/자격보류/현재 유효/과거·만료를 구분하고 미확인 회복 시각이나 거래 가능성을 만들지 않는다. 현재 추천 수는 개별 current_validity=current 레코드 수다. 이전 eligible_count는 상세의 당시 게시 수로만 표시한다.

이슈의 그룹expired와 별개로 현재183/지난117을 정확히 표시한다. 각 원래 원문/분석 시각을 유지하고 현재 항목부터 보여준다. 기업 이름은 기존 entities가 있을 때만 원문 일치로 표시하며 추천으로 바꾸지 않는다. 모든 판단·TTL·정책은 기존 backend 결과를 그대로 사용한다.

overview 영역별3건, 목록은20건씩 더보기다. 동일 합성300기사 입력으로 이전 첫 화면300카드→3카드, 첫 목록300→20을 확인했고300건 모두 접근 가능하다. 필터·표시건수는 URL에 보존해 상세에서 돌아온 뒤 유지한다. 반복 게시 메타는 펼치기로 모으고 핵심 사실/반대근거/시점·상세/원문 링크를 보존한다. 새 점수·추천 전략·수집원·API는 없다.

## 코드 경계와 검증

runtime 변경은 components.js(표시 상태/개별 건수/최대3건), views.js(전체 폭+보조2열/목록20건/복귀), tokens.css(해당 패널·이동 버튼 스타일)뿐이다. app.js/login·성과/운영 함수·query/backend/schema/provider/정책/TTL/가격/주문/회계/P2 runner는 hash 불변이다. tests_terminal/browser.mjs는 실제 P1/P2 import allowlist와 이번18개 좁은 Chrome 검사를 추가했다.

Node44개 통과: 새 상태 renderer9, 실제 app.js 라우팅/폼 핸들러 DOM·HTTP double1, 기존 UI21, 새 합성 P1/P2 projection renderer13. 20→40→300 접근, scope/검색/상세복귀, 실패/정상0/보존/만료/미확인, 원문·반대근거·성과·운영을 검사했다. Python2개는 ASGI HTTP/auth/모든 import asset과 읽기 전용 DB 불변·의존 방향 검사다. 전체 회계/runner 검사는 backend 불변이라 반복하지 않았다.

최초 Node30개 실행은29통과/1실패였다. 기존 기본 정책 보류 fixture의 일반 자료없음 문구 기대를 새 '검사 보류'와 current=null의 정확한 검증으로 수정했고 실패 로그를 보존했다. 이미 통과한 기대를 삭제하거나 가격 자격을 완화하지 않았다.

더보기 검사가 이전 화면의 idle 상태를 새 렌더 완료로 오인할 수 있는 경합도 보완했다. 실제 harness 함수로20→40→60건 지연전환8개 상태 대조를 통과했고, 요청 카드 수와 렌더 종료를 함께 기다린다. 이 합성 대조는 브라우저 검증이 아니다. 최초96개 후보는 checkpoints/candidate-01에 그대로 보존했다.

Chrome은 기존 `/Applications/Google Chrome.app/Contents/MacOS/Google Chrome`을 offline CDP harness로 실행했지만 페이지 이전 SIGABRT 종료했다. 실제1440/390px 기하·스크린샷·브라우저 이벤트를 관측하지 못했다. Node DOM double은 이 검증을 대신하지 않는다. 설치·sandbox 우회 없이 동일 harness와 실제 renderer HTML9개를 인계한다. operator의 Chrome18개 및 육안 검증 전 릴리스 준비 완료로 취급하지 않는다.

## 고정 후보와 운영 경계

기준93개 대비 수정9/추가3, 새96개. Manifest `{release['candidate_manifest_sha256']}`, bundle `{release['bundle_sha256']}`. patch 적용→96개/rollback→93개 전수hash·archive 전체entry 검증 통과. 이전 P2-A93개와 원래 보고서/검사·배포 receipt는 보존했다. 과거 UI 보고서는 artifacts/ui-recommendations-20260910-01/previous-ui-reports에 보존했다.

이전 P1/P2-A 2026-09-10 09:08 KST 배포는 [operator 기록](artifacts/p2a-repeat/operator-production-20260910-01.json)에서 확인한 과거 근거다. 현재 운영을 접속해 재검증하거나 이번 UI 후보를 배포한 것이 아니다. 운영DB·계좌·실주문·시장/모델·예약·서비스·P2-B/P3는 변경/실행하지 않았다. 합성 결과는 실제 추천 생성·수익성 입증이 아니다.

[검증](artifacts/ui-recommendations-20260910-01/validation-results.json) · [변경 목록](UI_CHANGED_FILES.json) · [실행·복원 인계](artifacts/ui-recommendations-20260910-01/OPERATOR.md) · [후보 manifest](artifacts/ui-recommendations-20260910-01/source-manifest.json) · [PRD](paper-trader/docs/PRD.md).
'''
(W/'UI_IMPLEMENTATION_REPORT.md').write_text(report)
last_code=datetime.fromtimestamp(max((R/p).stat().st_mtime for p in changed if p.endswith(('.js','.mjs','.css','.py'))),timezone.utc).isoformat()
progress={'phase':'implementation_review','updated_at':at,'last_code_change_at':last_code,'completed_slices':['baseline93 exact snapshot','PRD CR-007/UI-01~04','recommendation status and bounded previews','20-row browse/filter/return','Node44 and HTTP2','fixed96 source/patch/rollback'],'current_one':'코드·로컬 검증·고정 인계 완료; 실제 Chrome UI-04 검증은 차단 상태','next_one':'operator 허용 Chrome에서18개 및1440/390px 육안 검증','blockers':[{'reason':'Chrome SIGABRT before page render; no geometry observed','evidence':'artifacts/ui-recommendations-20260910-01/browser/browser-report.json'}],'test_results':{'node_passed':44,'python_passed':2,'browser':'blocked','release_ready':False},'checkpoint_path':'artifacts/ui-recommendations-20260910-01/source-manifest.json','production_deployed':False,'schedules_changed':False,'p2b_p3_started':False}
write(W/'UI_IMPLEMENTATION_PROGRESS.json',progress)
refs=['UI_IMPLEMENTATION_REPORT.md','UI_IMPLEMENTATION_PROGRESS.json','UI_CHANGED_FILES.json','paper-trader/docs/PRD.md','artifacts/ui-recommendations-20260910-01/validation-results.json','artifacts/ui-recommendations-20260910-01/OPERATOR.md','artifacts/ui-recommendations-20260910-01/source-manifest.json','artifacts/ui-recommendations-20260910-01/source.tar.gz','artifacts/ui-recommendations-20260910-01/browser/browser-report.json']
assert all((W/p).is_file() for p in refs)
checked=[]
for p in (R/'README.md',R/'AGENTS.md',R/'docs/PRD.md',W/'UI_IMPLEMENTATION_REPORT.md'):
    for ref in re.findall(r'\]\(([^)]+)\)',p.read_text()):
        if '://' in ref or ref.startswith('#'):continue
        assert (p.parent/ref.split('#')[0]).resolve().exists(),(p,ref);checked.append(ref)
write(A/'documentation-checks.json',{'status':'passed','local_links':len(checked)})
write(W/'status.json',{'phase':'implementation_review','summary':'추천 대기/정상0/보류/유효/과거 구분과300기사 개별 유효건수·3건 미리보기·20건 더보기 구현. Node44·HTTP/auth/readonly2 통과, 기준93→고정96개 hash/patch/rollback 검증. 실제 Chrome은 페이지 전 SIGABRT로 UI-04 기하/브라우저 검증 미완료, operator 절차 인계·release_ready=false. 운영/예약/계좌/실주문/외부호출/P2-B/P3 변경 없음.','artifact_refs':refs})
for name in ('source-manifest.json','source.tar.gz','patch.diff','rollback.diff','validation-results.json','OPERATOR.md','release-verification.json','documentation-checks.json'):shutil.copy2(A/name,C/name)
shutil.copy2(W/'UI_IMPLEMENTATION_REPORT.md',C/'IMPLEMENTATION_REPORT.md');shutil.copy2(W/'UI_CHANGED_FILES.json',C/'changed-files.json')
assert inventory(old)==old_hashes and inventory(C/'source')==current and all(sha(R/p)==h for p,h in current.items())
print(json.dumps({'candidate_count':len(current),'changes':len(changed),'manifest_sha256':release['candidate_manifest_sha256'],'bundle_sha256':release['bundle_sha256'],'backend_unchanged':True,'release_ready':False,'remaining':'actual Chrome UI-04'},indent=2))
