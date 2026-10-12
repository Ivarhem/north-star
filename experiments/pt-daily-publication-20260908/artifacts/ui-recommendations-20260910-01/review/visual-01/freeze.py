"""Freeze visual-01 only; preserve prior UI candidate and exclude all runtime DBs."""
import difflib,hashlib,json,os,re,shutil,subprocess,tarfile
from datetime import datetime,timezone
from pathlib import Path
V=Path(__file__).resolve().parent;A=V.parents[1];W=A.parents[1];R=W/'paper-trader';B=V/'baseline';C=V/'final-candidate'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def write(p,v):p.write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n')
def inv(root):return {str(p.relative_to(root)):sha(p) for p in root.rglob('*') if p.is_file()}
at=datetime.now(timezone.utc).isoformat();base=json.loads((B/'source-manifest.json').read_text());old=A/'final-candidate';old_hashes=inv(old)
assert sha(B/'source-manifest.json')==sha(old/'source-manifest.json')=='d0ae9476d6b864b8889776324ba3e2670c7264cea85e221f54017ec8f230bc77'
assert len(base)==96 and inv(B/'source')==inv(old/'source')==base
current={p:sha(R/p) for p in sorted(base)};changed={p for p in base if base[p]!=current[p]}
assert changed=={'AGENTS.md','README.md','docs/PRD.md','terminal/assets/components.js','terminal/assets/views.js','terminal/assets/tokens.css','tests_terminal/browser.mjs','tests_terminal/test_recommendations_ui.mjs'},changed
assert 'pass 48' in (V/'node-final.log').read_text() and 'fail 0' in (V/'node-final.log').read_text()
assert 'Ran 2 tests' in (V/'http.log').read_text() and (V/'http.log').read_text().rstrip().endswith('OK')
preserved=json.loads((V/'preserved-render-results.json').read_text());assert preserved['status']=='passed' and len(preserved['checks'])==16
operator=json.loads((V/'before/operator-browser-review.json').read_text());assert operator['manifest_sha256']==sha(B/'source-manifest.json') and operator['chrome_functional_checks_passed']==18 and operator['visual_acceptance_passed'] is False
protected={p:h for p,h in base.items() if p.startswith('terminal/') and not p.startswith('terminal/assets/')};assert all(current[p]==h for p,h in protected.items())
C.mkdir(exist_ok=False);forward=[];reverse=[];changes=[]
for p in sorted(base):
    dest=C/'source'/p;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(R/p,dest)
    if p not in changed:continue
    before=(B/'source'/p).read_text().splitlines(keepends=True);after=(R/p).read_text().splitlines(keepends=True)
    forward.extend(difflib.unified_diff(before,after,fromfile='a/'+p,tofile='b/'+p));reverse.extend(difflib.unified_diff(after,before,fromfile='a/'+p,tofile='b/'+p))
    changes.append({'path':p,'operation':'modify','baseline_sha256':base[p],'implemented_sha256':current[p],'bytes':(R/p).stat().st_size})
write(V/'source-manifest.json',current);(V/'patch.diff').write_text(''.join(forward));(V/'rollback.diff').write_text(''.join(reverse))
with tarfile.open(V/'source.tar.gz','w:gz') as tar:
    for p in sorted(base):
        info=tar.gettarinfo(str(R/p),arcname=p);info.uid=info.gid=0;info.uname=info.gname='';info.mtime=0
        with (R/p).open('rb') as f:tar.addfile(info,f)
target=V/'verify-patch';shutil.copytree(B/'source',target);tmp=V/'tmp';tmp.mkdir(exist_ok=True)
for name,expected in [('patch.diff',current),('rollback.diff',base)]:
    with (V/name).open('rb') as f:run=subprocess.run(['patch','-E','-p1'],cwd=target,stdin=f,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,env=dict(os.environ,TMPDIR=str(tmp)))
    (V/(name+'.log')).write_bytes(run.stdout);assert run.returncode==0 and inv(target)==expected,name
with tarfile.open(V/'source.tar.gz') as tar:
    assert set(tar.getnames())==set(current)
    assert all(m.isfile() and hashlib.sha256(tar.extractfile(m).read()).hexdigest()==current[m.name] for m in tar.getmembers())
assert inv(C/'source')==current and inv(old)==old_hashes
release={'at':at,'baseline_count':96,'candidate_count':96,'changed_count':8,'baseline_manifest_sha256':sha(B/'source-manifest.json'),'candidate_manifest_sha256':sha(V/'source-manifest.json'),'bundle_sha256':sha(V/'source.tar.gz'),'patch_exact':True,'rollback_exact':True,'archive_exact':True,'workspace_matches_candidate':True,'prior_candidate_unchanged':True,'runtime_changes':['terminal/assets/components.js','terminal/assets/views.js','terminal/assets/tokens.css'],'protected_backend_hashes_unchanged':protected,'native_implementation_ready':True,'release_ready':False,'pending':'operator real Chrome20 and visual acceptance'}
write(V/'release-verification.json',release)
fixtures={str(p.relative_to(V)):sha(p) for p in [V/'base-fixture/fixture.json',V/'ui-fixture/fixture.json',V/'p1-fixture/paper-simulation.json',V/'p2-fixture/paper-repeat.json',*sorted((V/'ui-fixture/rendered').glob('*.html'))]}
write(V/'fixture-manifest.json',fixtures)
validation={'at':at,'status':'native_implementation_passed_operator_visual_pending','scope':'UI02 compact overview; native local implementation and fixed handoff only','node':{'runtime':'24.15.0','passed':48,'previous_contracts_retained':44,'new_visual_contracts':4,'log':'node-final.log'},'http':{'runtime':'3.14.7','passed':2,'auth_assets_readonly':True,'log':'http.log'},'full_renderer_preserved':preserved,'first_run_failure':{'log':'node.log','passed':47,'failed':1,'cause':'New test expected unknown-price warning on verified-price fixture; corrected using verified and actual confirmation-needed fixture controls; product gates unchanged'},'previous_operator_review':operator,'new_browser':{'executed_by_worker':False,'reason':'User explicitly forbids rerun after known worker SIGABRT','operator_harness':'tests_terminal/browser.mjs --recommendations-only','expected_checks':20,'prior_functional_checks_preserved':18,'added_geometry_checks':2,'actual_geometry_observed':False,'visual_acceptance_pending':True,'install_or_bypass':False},'acceptance':{'recommendation_summary':'one basic reason and primary article CTA; extended explanation disclosed','status_tiles':'two same-structure tiles; no records inside','content':'populated scopes only, max3 compact previews in whole-width section','excerpt':'title/fact clamp2lines, original time/badge/detail link; full browse/detail HTML exact','geometry':'implemented assertions/height observations, operator pending'},'fixtures':fixtures,'release':release,'production_deployed':False,'schedules_changed':False,'backend_changed':False,'economic_success_verified':False}
write(V/'validation-results.json',validation)
write(W/'UI_CHANGED_FILES.json',{'at':at,'baseline_count':96,'candidate_count':96,'baseline_manifest_sha256':release['baseline_manifest_sha256'],'application_files':changes,'whole_candidate_source_manifest':current,'candidate_manifest_sha256':release['candidate_manifest_sha256'],'source_bundle_sha256':release['bundle_sha256'],'current_candidate':str(C.relative_to(W)),'protected_backend_unchanged':True,'production_deployed':False,'release_ready':False})
report=f'''# UI02 visual-01 구현·로컬 검증 인계

추천 요약·상태타일·실제 콘텐츠를 분리하는 시각 검토 보완을 구현했다. Native 하위 Goal의 코드·로컬 검증·재현가능한 고정 인계는 완료했고, **새 후보의 실제 Chrome·육안수용·운영반영은 operator 담당으로 남는다. release_ready=false다.** UI전체완료·배포완료를 뜻하지 않는다.

## 검토와 변경

이전96개 d0ae9476 후보는 operator Chrome18개 기능검사가 통과했지만, 이슈 full card가 왼쪽에 쌓여 오른쪽 빈열이 남고 모바일 추천요약이 약520px라 시각 UI02는 미통과였다. 로컬 전달된 operator-browser-review.json과 원래 후보/보고서를 보존했다. Mac backup이나 운영데이터를 새로 읽지 않았다.

추천 요약은 제목·사유 한 문장·시각/건수·주CTA로 줄였다. 현재 추천이 없고 기사가 있으면 기사근거보기를 먼저 제공한다. 지난 기사뿐이면 지난기사로 명시한다. 입력미확인/실패·정상0·검사보류·현재유효·이전자료 의미는 유지하고 긴 다음 확인/게시이력은 펼치기로 이동했다.

support-grid에는 이슈·급등주의 같은 구조 상태타일2개만 남겼다. 레코드는 타일 밖, 데이터가 있는 scope만 전체폭 콘텐츠 영역에 최대3개씩 표시한다. preview는 데스크톱3열/모바일1열이며 제목2줄·사실1개2줄·원문시각·유효badge·상세링크만 기본표시한다. 고정높이나 빈공간 늘리기를 쓰지 않는다. 탐색의 full card 및 상세 원문/전체 제목·반대근거·시점·가격제약·사건흐름은 그대로다.

runtime 수정은 assets/components.js·views.js·tokens.css뿐이다. app.js·query/backend/DB/schema/provider/정책/TTL/가격/주문/회계/반복실행/auth/성과 모듈 hash는 불변이다. PRD CR-008에 배치 규정과 Native/operator 완료 경계를 구체화했다.

## 실제 로컬 검증

Node48(기존44유지+새compact/요약/분류/클램프4)와 HTTP/auth/asset/readonly2가 통과했다. 같은 새 합성 입력으로 이전96개와 full card·탐색/상세·성과/운영/이력 HTML16대조가 정확히 일치했다. 실제 앱 핸들러의 필터/더보기/상세복귀 및 기존 P1/P2 renderer를 유지했다. 신규 검사의 최초47/48 실패는 verified-price fixture에 warning을 기대한 검사문제였으며 실제 미확인 fixture와 검증된 fixture의 양성대조를 분리해 바로잡았다. 실패 로그를 보존하고 판정 기준/제품 회계는 바꾸지 않았다.

새 browser harness는 이전18개 기능검사에1440/390 geometry2개를 더한다. 타일내카드0/데이터없는영역0, 전체폭·동일행3카드, 모바일1열과첫viewport CTA, 제목/사실2줄, 문서/타일/요약/card높이를 관측한다. 이전 약520px 요약 대비390px에서400px미만을 검사한다. 제품에 높이를 고정한 것은 아니다. 390×844/1440×900이며 전체페이지 스크린샷을 저장한다.

worker에서는 지시대로 Chrome을 재실행하지 않았다. 새 geometry 값이나 시각 수용을 관측한 것으로 기록하지 않는다. 원래18통과는 이전 후보의 operator근거다. operator는 새20개와육안검토를 수행해야 하며, 그 전 release_ready=false를 유지한다.

## 새 고정 후보

기준96개 대비 수정8개, 추가/삭제0. Manifest `{release['candidate_manifest_sha256']}`, source bundle `{release['bundle_sha256']}`. patch적용/rollback/전체hash/archive검증 통과. 이전96개 고정본과18통과/시각미통과 근거는 그대로 보존했다. 합성fixture/실제renderer HTML은 별도 manifest로 고정하며 원래 운영기록·계좌/DB는 bundle에 포함하지 않는다.

[검증](artifacts/ui-recommendations-20260910-01/review/visual-01/validation-results.json) · [변경](UI_CHANGED_FILES.json) · [후보 manifest](artifacts/ui-recommendations-20260910-01/review/visual-01/source-manifest.json) · [operator 명령·복원](artifacts/ui-recommendations-20260910-01/review/visual-01/OPERATOR.md).

운영/서비스/예약/실계좌/실주문/외부시장·모델/메시지/P2-B/P3는 변경·실행하지 않았다. 실제 추천 생성·수익성·저관리 성과는 이 합성 UI 검증과 별개다.
'''
(W/'UI_IMPLEMENTATION_REPORT.md').write_text(report)
last=datetime.fromtimestamp(max((R/p).stat().st_mtime for p in changed if p.endswith(('.js','.mjs','.css'))),timezone.utc).isoformat()
write(W/'UI_IMPLEMENTATION_PROGRESS.json',{'phase':'implementation_complete','updated_at':at,'last_code_change_at':last,'completed_slices':['baseline96/operator18pass+visualfail preserved','PRD CR008/role boundary','one-reason recommendation and article CTA','two state tiles/populated fullwidth compact content','Node48/HTTP2/exact full-render16','source96/patch/rollback fixed'],'current_one':'Native UI02 구현·로컬검증·고정인계 완료','next_one':'operator 새 Chrome20개 및1440/390 시각수용 후 운영반영 검토','blockers':[],'operator_pending':['new actual Chrome geometry and screenshots','visual UI02 acceptance','deployment'],'checkpoint_path':str((V/'source-manifest.json').relative_to(W)),'test_results':{'node':48,'http':2,'preserved_render':16,'new_worker_browser_executed':False},'native_implementation_complete':True,'release_ready':False,'production_deployed':False,'schedules_changed':False})
refs=['UI_IMPLEMENTATION_REPORT.md','UI_IMPLEMENTATION_PROGRESS.json','UI_CHANGED_FILES.json','paper-trader/docs/PRD.md',str((V/'validation-results.json').relative_to(W)),str((V/'OPERATOR.md').relative_to(W)),str((V/'source-manifest.json').relative_to(W)),str((V/'source.tar.gz').relative_to(W)),str((V/'fixture-manifest.json').relative_to(W))]
assert all((W/p).is_file() for p in refs)
links=[]
for p in (R/'README.md',R/'AGENTS.md',R/'docs/PRD.md',W/'UI_IMPLEMENTATION_REPORT.md'):
    for ref in re.findall(r'\]\(([^)]+)\)',p.read_text()):
        if '://' in ref or ref.startswith('#'):continue
        assert (p.parent/ref.split('#')[0]).resolve().exists(),(p,ref);links.append(ref)
write(V/'documentation-checks.json',{'status':'passed','links_checked':len(links)})
write(W/'status.json',{'phase':'implementation_complete','summary':'UI02 추천요약 압축·동형상태타일/전체폭compactpreview 분리 구현, Node48·HTTP/auth/readonly2·기존fullrenderer16대조 통과. 기준96→새96개(수정8) patch/rollback/hash 및fixture고정 완료. Native 구현 하위Goal 완료; 새Chrome20개·육안수용·배포는operator 담당이고release_ready=false. workerChrome재실행/운영/예약/계좌/실주문/외부호출 없음.','artifact_refs':refs})
for name in ('source-manifest.json','source.tar.gz','patch.diff','rollback.diff','validation-results.json','OPERATOR.md','release-verification.json','fixture-manifest.json','documentation-checks.json','preserved-render-results.json'):shutil.copy2(V/name,C/name)
shutil.copy2(W/'UI_IMPLEMENTATION_REPORT.md',C/'IMPLEMENTATION_REPORT.md');shutil.copy2(W/'UI_CHANGED_FILES.json',C/'changed-files.json')
assert inv(C/'source')==current and inv(old)==old_hashes and all(sha(R/p)==h for p,h in current.items())
assert all(sha(V/p)==h for p,h in fixtures.items())
print(json.dumps({'status':'native_implementation_complete','candidate_count':96,'changes':8,'manifest_sha256':release['candidate_manifest_sha256'],'bundle_sha256':release['bundle_sha256'],'release_ready':False},indent=2))
