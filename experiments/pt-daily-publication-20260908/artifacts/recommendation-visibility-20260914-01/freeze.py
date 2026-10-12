"""Freeze explicit product inventory only; no runtime DB/state/credentials."""
from pathlib import Path
from datetime import datetime,timezone
import json,hashlib,shutil,tarfile,difflib,subprocess,os,re
A=Path(__file__).resolve().parent;W=A.parents[1];R=W/'paper-trader';C=A/'final-candidate'
B=W/'artifacts/recommendation-alignment-20260910-01/review/layout-01/final-candidate'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def write(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n')
def inv(root):return {str(p.relative_to(root)):sha(p) for p in sorted(root.rglob('*')) if p.is_file()}
base=json.loads((B/'source-manifest.json').read_text())
assert sha(B/'source-manifest.json')=='75e13b9a9f077279949a054873ae4833bbeb577b3340962d61a84c6e614f0d9f'
assert inv(B/'source')==base
add={'docs/task-specs/2026-09-14-recommendation-visibility.md','tests_terminal/test_visibility_ui.mjs','tests_terminal/test_visibility_timing.py'}
current={p:sha(R/p) for p in sorted(set(base)|add)}
runtime={'terminal/assets/components.js','terminal/assets/views.js','terminal/assets/tokens.css','terminal/query.py'}
assert {p for p in current if p.startswith('terminal/') and current[p]!=base.get(p)}==runtime
protected={p:h for p,h in base.items() if (p.startswith('terminal/') and p not in runtime) or p.startswith('configs/')}
assert all(current[p]==h for p,h in protected.items())
assert 'pass 51' in (A/'node-first.log').read_text() and 'fail 0' in (A/'node-first.log').read_text()
assert 'pass 20' in (A/'node-final-wording.log').read_text() and 'fail 0' in (A/'node-final-wording.log').read_text()
assert 'Ran 4 tests' in (A/'python-timing-http.log').read_text() and (A/'python-timing-http.log').read_text().rstrip().endswith('OK')
assert 'pass 51' in (A/'node-final.log').read_text() and 'fail 0' in (A/'node-final.log').read_text()
assert json.loads((A/'contrast-checks.json').read_text())['passed']
C.mkdir(exist_ok=False)
for p in current:
    dest=C/'source'/p;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(R/p,dest)
write(A/'source-manifest.json',current);write(A/'baseline-manifest.json',base)
with tarfile.open(A/'source.tar.gz','w:gz') as tar:
    for p in current:
        assert not p.endswith(('.db','.sqlite','.sqlite3','.env')) and not p.startswith(('state/','credentials/'))
        info=tar.gettarinfo(str(R/p),arcname=p);info.uid=info.gid=0;info.uname=info.gname='';info.mtime=0
        with (R/p).open('rb') as f:tar.addfile(info,f)
with tarfile.open(A/'source.tar.gz') as tar:
    assert set(tar.getnames())==set(current)
    assert all(m.isfile() and hashlib.sha256(tar.extractfile(m).read()).hexdigest()==current[m.name] for m in tar.getmembers())
forward=[];reverse=[];files=[]
for p in current:
    if base.get(p)==current[p]:continue
    before=(B/'source'/p).read_text().splitlines(keepends=True) if p in base else []
    after=(R/p).read_text().splitlines(keepends=True)
    forward.extend(difflib.unified_diff(before,after,fromfile='a/'+p if p in base else '/dev/null',tofile='b/'+p))
    reverse.extend(difflib.unified_diff(after,before,fromfile='a/'+p,tofile='b/'+p if p in base else '/dev/null'))
    files.append({'path':p,'operation':'modify' if p in base else 'add','baseline_sha256':base.get(p),'implemented_sha256':current[p],'bytes':(R/p).stat().st_size})
(A/'patch.diff').write_text(''.join(forward));(A/'rollback.diff').write_text(''.join(reverse))
target=A/'verify-patch';shutil.copytree(B/'source',target);tmp=A/'tmp';tmp.mkdir(exist_ok=True)
for filename,expected in [('patch.diff',current),('rollback.diff',base)]:
    with (A/filename).open('rb') as f:result=subprocess.run(['patch','-E','-p1'],cwd=target,stdin=f,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,env=dict(os.environ,TMPDIR=str(tmp)))
    (A/(filename+'.log')).write_bytes(result.stdout);assert result.returncode==0 and inv(target)==expected,filename
at=datetime.now(timezone.utc).isoformat()
release={'at':at,'source_count':len(current),'manifest_sha256':sha(A/'source-manifest.json'),'archive_sha256':sha(A/'source.tar.gz'),'source_only_archive_exact':True,'baseline_unchanged':True,'patch_exact':True,'rollback_exact':True,'protected_source_hashes':protected,'runtime_changed':sorted(runtime),'release_ready':False}
write(A/'release-verification.json',release)
changed={'baseline_source':str((B/'source').relative_to(W)),'baseline_manifest_sha256':sha(B/'source-manifest.json'),'application_files':files,'whole_candidate_source_manifest':current,'release':release}
write(A/'CHANGED_FILES.json',changed);write(W/'RECOMMENDATION_VISIBILITY_CHANGED_FILES.json',changed)
fixture_paths=[A/'generated-final/fixture.json',A/'ui-final/fixture.json',*sorted((A/'rendered-final').glob('*.html'))]
fixtures={str(p.relative_to(A)):sha(p) for p in fixture_paths};write(A/'fixture-manifest.json',fixtures)
validation={'at':at,'status':'native_implementation_complete_operator_pending','node':{'runtime':'24.15.0','unique_passed':51,'log':'node-final.log','initial_log':'node-first.log','final_wording_recheck_passed':20,'final_log':'node-final-wording.log'},'readonly_http':{'runtime':'Python3.14.7','passed':4,'timing_projection':3,'http':1,'log':'python-timing-http.log','scope':'401/authorized query returns pinned plan; DB bytes unchanged and GET cannot calculate or fetch'},'contrast':{'explicit_pairs':19,'minimum_ratio':7.265,'log':'contrast-checks.json','not_browser_audit':True},'fresh_fixtures':fixtures,'browser':{'worker_executed':False,'syntax_checked':True,'operator_pending':True,'harness_cases':77,'mode':'--visibility','widths':[1440,390,640],'zoom':'640 CSS px approximation; operator native200% still required','reason':'known worker Chrome block; no retry/install/bypass'},'acceptance':{'recommendation_slot_always':True,'recommendation_primary_CTA_and_before_support':True,'attempt_vs_publication_time_unknown_vs_none':True,'retry_bound_not_schedule':True,'failure_zero_current_preserved_expired_unknown':True,'shared_hierarchy_price_unit_and_metadata':True,'max3_adaptive_and_mobile_rules_preserved':True,'source_prices_links_pinned':True,'readonly_auth':True,'source_only_handoff':True},'reuse':{'binding01':'Python10/plan contract unchanged; no full rerun','layout01':'prior candidate source preserved; empty recommendation/article CTA expectations explicitly superseded by CR011','accounting_runner_provider_policy':'all source hashes unchanged; no broad rerun'},'outcomes':{'product_local_implementation_complete':True,'actual_browser_acceptance':False,'new_candidate_production_deployment_verified':False,'price_provider429_recovered':False,'real_recommendation_publication_recovered':False,'investment_performance_verified':False},'release':release}
write(A/'validation-results.json',validation)
rel=str(A.relative_to(W))
report=f'''# CR-011 추천 가시성·공통 terminal 가독성

로컬 구현·합성 검증·고정 인계를 완료했다. 추천 summary 바로 아래에 결과/상태가 항상 존재하고 추천목록을 주CTA로 유지한다. 유효 추천이 있으면 카드가 보조 이슈/급등주 타일보다 먼저 나온다. 최초429 실패에는 “가격 자료를 받지 못해 추천 분석을 완료하지 못했어”와 최근 시도 실패를 표시한다. 정상0/현재/과거보존/만료/조회미확인을 구분하며 가짜 추천·가격을 만들지 않는다.

## 시간·상태와 실제 미해결 원인

query는 기존 operations의 동일 pipeline_run_id·실행시작·cleanup/lock해제와 시각순서가 확인된 완료영수증만 attempt_completion으로 연결한다. 이 값과 current.published_at을 최근 시도 완료·마지막 게시로 표시한다. 원래 run_completed_at은 실제 생산 경로에서 수집 묶음 완료이므로 전체 시도 완료로 쓰지 않는다. 원래 analysis_completed_at을 최신회차 완료로 대체하지 않는다. current=null은 게시 없음, 필드/조회가 미확인이면 미확인이다. partial은 일부 게시로 표시한다. retry_at는 요청 제한 해제 기준이며 예약·자동복구가 아니다. 오래된 제한은 “호출 제한 기록”으로 표시하고 현재 쿨다운 지속으로 단정하지 않는다. 현행 timer projection이 없으므로 정적 next_execution_at를 사용하지 않는다. 기존 상태 projection만 좁게 확장했고 canonical 기록/결과/TTL은 그대로다.

사용자 제공9/14 01:06UTC 관측상9/11~13 일일회차는 각각 첫Yahoo429와11요청중단, 추천/급등주 입력실패·0기록·포인터없음, 이슈300/298/298이었다. process0은 추천 성공이 아니다. operator가3개UI파일의운영/작업사본SHA일치를확인했다는사실과 이번 전체107 기준선 대조를 구분한다. Native는 운영조회/시세요청을 하지 않았다. 공급원복구는 미해결이다.

## 공유 UI와 보호

tokens/components에서 제목·보조메타·가격숫자/통화·상태와 본문·버튼/아이콘의 계층을 정리했다. 추천 요약은 강조 경계, 실패는 별도 상태색, 본문은 읽기 카드, 보조타일은 낮은 강조로 구분한다. 가격값/통화는 markup만 분리했다. 원래 연구 목표/손절·20일/2R·입력/거래일·분석시각·최초바인딩·원문/반대근거를 보존한다. 고정높이/불필요공백은 없다. desktop1/2/3열, 모바일1열, max3·전체목록20·검색/상세복귀는 유지한다.

runtime 변경은 components.js/views.js/tokens.css와 query.py 네 파일이다. 나머지 terminal/config 해시가 동일하며 자격/선정/출처/달력/TTL/429/분석/저장/게시/DB schema/바인딩/주문/회계/auth/실행기를 바꾸지 않았다. query의 추가 SELECT는 동일 회차 실행완료만 표시하는 projection으로 readonly와 원래 결과를 보존한다. 기존 빈scope전부생략·기사주CTA·공통CSS무변경 제약은 사용자 요청으로 PRD CR-011에서 대체했으며 이전증거를삭제하지않았다.

## 검증·고정·운영 인계

최종 fresh fixture의 actual renderer/app51개 및 시각 projection3/readonly-auth HTTP1개 통과. 초기51개와 문구20개 통과 뒤 최종 소스 추적에서 수집/실행 종료의 차이를 발견해 보완했다. 새 회차 시각 fixture로51개와Python4개를 재검증했고 초기 로그도 보존했다. 반복 수는 고유검사 수에 중복집계하지 않았다. 298기사+최초실패·정상0·유효1/2/3·실패+과거성공·만료·미확인, 가격/시점/출처, 최대3·300전체검색/복귀, 성과·운영·로그인/조회실패를 검사했다. 명시19색상쌍의 최소대비는7.265이며 실제화면 접근성전체검사로 부르지 않는다. 실제 renderer HTML12개와 합성fixture를 고정했다.

후보{len(current)}개, 직전layout-01 대비{len(files)}개 변경. Manifest `{release['manifest_sha256']}`, archive `{release['archive_sha256']}`. source-only archive와patch/rollback 전체해시검증통과. 이전source/증거/status를보존했다. 산식/회계/runner 전체회귀는반복하지않았다.

Chrome77case(기존38+새상태/공유화면39)와1440/390/200%근사·실제200%확인절차를인계한다. Native는알려진Chrome차단을재시도/설치/우회하지않았다. release_ready=false이며 실제브라우저수용·운영배포·가격공급복구·실제추천게시·투자성과는모두별도미검증이다. 운영배포·서비스/예약·계좌·실주문·외부호출·메시지·권한/예산/카운터변경은없다.

[검증]({rel}/validation-results.json) · [최종manifest]({rel}/final-candidate/source-manifest.json) · [변경목록](RECOMMENDATION_VISIBILITY_CHANGED_FILES.json) · [실행/시각/rollback·producer추적]({rel}/OPERATOR.md) · [PRD](paper-trader/docs/PRD.md).
'''
(W/'RECOMMENDATION_VISIBILITY_REPORT.md').write_text(report)
progress=json.loads((W/'RECOMMENDATION_VISIBILITY_PROGRESS.json').read_text());progress.update(updated_at=at,last_code_change_at=datetime.fromtimestamp(max((R/p).stat().st_mtime for p in runtime),timezone.utc).isoformat(),test_results={'node_unique':51,'initial_wording_recheck':20,'timing_projection':3,'readonly_http':1,'contrast_pairs':19,'chrome_executed':False},current_step='3: local implementation and frozen handoff complete',completed_steps=['1: recommendation visibility and attempt/publication contract','2: shared hierarchy and recommendation-first layout','3: isolated renderer/app/HTTP, source freeze and rollback'],blockers=[],phase='implementation_complete',checkpoint_path=str((C/'source-manifest.json').relative_to(W)),next_one='operator Chrome/visual acceptance and approved deployment; provider recovery separate',release_ready=False,outcomes=validation['outcomes'])
write(W/'RECOMMENDATION_VISIBILITY_PROGRESS.json',progress);write(A/'checkpoints/final.json',progress)
for name in ['source-manifest.json','source.tar.gz','patch.diff','rollback.diff','CHANGED_FILES.json','validation-results.json','release-verification.json','fixture-manifest.json','OPERATOR.md']:
    shutil.copy2(A/name,C/name)
shutil.copy2(W/'RECOMMENDATION_VISIBILITY_REPORT.md',C/'IMPLEMENTATION_REPORT.md')
links=[]
for p in [R/'README.md',R/'AGENTS.md',R/'docs/PRD.md',W/'RECOMMENDATION_VISIBILITY_REPORT.md']:
    for ref in re.findall(r'\]\(([^)]+)\)',p.read_text()):
        if '://' in ref or ref.startswith('#'):continue
        assert (p.parent/ref.split('#')[0]).resolve().exists(),(str(p),ref)
        links.append(ref)
write(A/'documentation-checks.json',{'passed':True,'links':len(links)})
refs=['RECOMMENDATION_VISIBILITY_REPORT.md','RECOMMENDATION_VISIBILITY_PROGRESS.json','RECOMMENDATION_VISIBILITY_CHANGED_FILES.json',rel+'/validation-results.json',rel+'/final-candidate/source-manifest.json',rel+'/OPERATOR.md'];assert all((W/p).exists() for p in refs)
write(W/'status.json',{'phase':'implementation_complete','summary':'CR011 추천 영역/주CTA 상시노출·시도완료/마지막게시·제한하한 의미와 공유 가독성 구현. fresh Node51·시각/readonly-auth Python4·source-only patch/rollback 검증 완료. Chrome77/육안/배포·429입력복구·실추천게시는 operator 별도 미완료. readonly 시각 projection만 추가; 정책/자격/바인딩/주문/계좌/권한/예산/운영 미변경.','artifact_refs':refs})
assert inv(C/'source')==current and all(sha(R/p)==h for p,h in current.items()) and inv(B/'source')==base
print(json.dumps({k:v for k,v in release.items() if k!='protected_source_hashes'},indent=2))
