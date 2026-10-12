"""Explicit source-only inventory. No production or runtime data access."""
from pathlib import Path
from datetime import datetime,timezone
import json,hashlib,shutil,tarfile,difflib,subprocess,os,re
V=Path(__file__).resolve().parent;W=V.parents[3];A=W/'artifacts/recommendation-alignment-20260910-01';R=W/'paper-trader';C=V/'final-candidate'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def write(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n')
def inv(root):return {str(p.relative_to(root)):sha(p) for p in sorted(root.rglob('*')) if p.is_file()}
roots={'binding-01':A/'review/binding-01/final-candidate','96':A/'baseline96'}
base={n:json.loads((root/'source-manifest.json').read_text()) for n,root in roots.items()}
assert sha(roots['binding-01']/'source-manifest.json')=='ffc6fa7bda756c916e6037b31a32d27e1531ebe77f9c084db4bd8b3f8c94b010'
assert sha(roots['binding-01']/'source.tar.gz')=='74120d0e049f34f960dcfd2ec1e2fc7bd6b34fe08d8413522a829b80c861bb26'
assert sha(A/'final-candidate/source-manifest.json')=='5b15db4f9f93d6c3802412d394130d4fa3d9426a39bb42ee9fb60a06e3949bf9'
assert sha(A/'final-candidate/source.tar.gz')=='fb4ca3bd50443ba7279ce2850bc8d33fbf972390259b3196c7f8a6128f1339c8'
assert inv(A/'final-candidate/source')==json.loads((A/'final-candidate/source-manifest.json').read_text())
assert all(inv(roots[n]/'source')==m for n,m in base.items())
current={p:sha(R/p) for p in sorted(base['binding-01'])}
runtime={'terminal/assets/components.js','terminal/assets/tokens.css'}
assert {p for p in current if p.startswith('terminal/') and current[p]!=base['binding-01'][p]}==runtime
protected={p:h for p,h in base['binding-01'].items() if (p.startswith('terminal/') and p not in runtime) or p.startswith('configs/')}
assert all(current[p]==h for p,h in protected.items())
assert 'pass 23' in (V/'node.log').read_text() and 'fail 0' in (V/'node.log').read_text()
assert json.loads((V/'css-impact.json').read_text())['passed']
C.mkdir(exist_ok=False)
for p in current:
    dest=C/'source'/p;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(R/p,dest)
write(V/'source-manifest.json',current)
with tarfile.open(V/'source.tar.gz','w:gz') as tar:
    for p in current:
        info=tar.gettarinfo(str(R/p),arcname=p);info.uid=info.gid=0;info.uname=info.gname='';info.mtime=0
        with (R/p).open('rb') as f:tar.addfile(info,f)
with tarfile.open(V/'source.tar.gz') as tar:
    assert set(tar.getnames())==set(current)
    assert all(m.isfile() and hashlib.sha256(tar.extractfile(m).read()).hexdigest()==current[m.name] for m in tar.getmembers())
comparisons={};tmp=V/'tmp';tmp.mkdir(exist_ok=True)
for name,m in base.items():
    forward=[];reverse=[];changes=[]
    for p in sorted(set(m)|set(current)):
        if m.get(p)==current.get(p):continue
        before=(roots[name]/'source'/p).read_text().splitlines(keepends=True) if p in m else []
        after=(R/p).read_text().splitlines(keepends=True) if p in current else []
        forward.extend(difflib.unified_diff(before,after,fromfile='a/'+p if p in m else '/dev/null',tofile='b/'+p if p in current else '/dev/null'))
        reverse.extend(difflib.unified_diff(after,before,fromfile='a/'+p if p in current else '/dev/null',tofile='b/'+p if p in m else '/dev/null'))
        changes.append({'path':p,'operation':'modify' if p in m else 'add','baseline_sha256':m.get(p),'implemented_sha256':current.get(p),'bytes':(R/p).stat().st_size})
    patch=f'patch-from-{name}.diff';rollback=f'rollback-to-{name}.diff';(V/patch).write_text(''.join(forward));(V/rollback).write_text(''.join(reverse))
    write(V/f'baseline-{name}-manifest.json',m)
    target=V/f'verify-{name}';shutil.copytree(roots[name]/'source',target)
    for filename,expected in [(patch,current),(rollback,m)]:
        with (V/filename).open('rb') as f:result=subprocess.run(['patch','-E','-p1'],cwd=target,stdin=f,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,env=dict(os.environ,TMPDIR=str(tmp)))
        (V/(filename+'.log')).write_bytes(result.stdout);assert result.returncode==0 and inv(target)==expected,filename
    comparisons[name]={'baseline_source':str((roots[name]/'source').relative_to(W)),'baseline_manifest_sha256':sha(roots[name]/'source-manifest.json'),'application_files':changes,'patch':patch,'rollback':rollback,'patch_exact':True,'rollback_exact':True}
at=datetime.now(timezone.utc).isoformat()
release={'at':at,'source_count':len(current),'manifest_sha256':sha(V/'source-manifest.json'),'archive_sha256':sha(V/'source.tar.gz'),'archive_exact':True,'prior107_and_binding01_unchanged':True,'protected_binding01_hashes':protected,'runtime_changed':sorted(runtime),'release_ready':False}
write(V/'release-verification.json',release)
changed={'at':at,'comparisons':comparisons,'whole_candidate_source_manifest':current,'release':release};write(V/'CHANGED_FILES.json',changed);write(W/'RECOMMENDATION_ALIGNMENT_CHANGED_FILES.json',changed)
fixture_paths=[V/'generated/fixture.json',V/'ui/fixture.json',*sorted((V/'rendered').glob('*.html')),*sorted((V/'ui/rendered').glob('*.html'))]
fixtures={str(p.relative_to(V)):sha(p) for p in fixture_paths};write(V/'fixture-manifest.json',fixtures)
validation={'at':at,'status':'native_implementation_complete_operator_pending','node':{'runtime':'24.15.0','passed':23,'recommendations':14,'research_plan':4,'price_reference':5,'log':'node.log'},'fixture':{'fresh':True,'synthetic_only':True,'producer_to_query':'fixture.log','layout_packets':'0/1/2/3 query-shaped copies for renderer/browser only'},'css_impact':'css-impact.json','reuse':{'binding01_python':{'passed':10,'rerun':False,'reason':'all Python/backend/config hashes identical'},'binding01_node':{'passed':4,'rerun_with_new_fixture':True},'operator_previous_chrome':{'passed':30,'visual_acceptance':False,'evidence_origin':'user supplied review; no backup access'},'broad_accounting_runner_auth':'unchanged source; no broad rerun'},'browser':{'worker_executed':False,'syntax_checked':True,'operator_new_candidate_pending':True,'harness_cases':38,'new_geometry_cases':8,'widths':[1440,390],'counts':[0,1,2,3],'reason':'known SIGABRT; no retry/install/bypass'},'acceptance':{'desktop_content_tracks':'implemented; actual widths pending operator','mobile_one_column':'preserved; actual geometry pending operator','no_empty_section':True,'max3_and_full_list_search_return':True,'research_price_labels_numbers_dates':True,'binding_and_formula_unchanged':True,'source_patch_rollback':True},'outcome_states':{'native_local_implementation_complete':True,'new_candidate_production_deployment_verified':False,'provider429_recovered':False,'actual_recommendation_generation_recovered':False,'future_evaluation_implemented':False,'investment_performance_verified':False},'fixtures':fixtures,'release':release}
write(V/'validation-results.json',validation)
rel=str(V.relative_to(W));delta=len(comparisons['binding-01']['application_files']);cumulative=len(comparisons['96']['application_files'])
report=f'''# CR010 layout-01 — 실제 콘텐츠 수에 맞는 미리보기 폭

로컬 구현·검증·고정 인계를 완료했다. 기존 고정3열 대신 overview `.preview-cards`에 implicit 동일폭 열을 사용한다. 실제1건은1열전체폭,2건은2열,3건은3열이며 모바일760px 이하는 기존1열이다. 실제 레코드 없는 섹션은 기존처럼 생략한다. 고정높이·내부간격 확대는 없다. 카드의 목표/손절 명칭만 ‘연구 목표가·연구 손절가’로 바꾸고 숫자·통화·기준일·20거래일 저점/2R 설명은 유지했다.

## 원인·변경 경계

operator 사용자 제공 관측: binding-01의 Chrome30 기능검사는 통과했으나 각 scope1건이 고정3열 왼쪽에만 놓여 시각수용은 실패했다. Native는 실제 스크린샷이나 Chrome을 새로 조회/실행하지 않았다. 이번 `tokens.css` 변경은 preview 트랙2곳뿐이고 `components.js` 변경은 두 dt 문구뿐임을 exact 비교했다. backend/Python/configs, 최초바인딩, P/S/T 계산, 선정/게시/429/TTL, 주문/회계, readonly/auth와 app 탐색 코드가 binding-01 대비 해시불변이다.

## 검증

새 합성 수집→생산→저장→조회 fixture와 UI 전용0/1/2/3건 packet을 만들었다. Node23개 통과: 추천 UI14, 연구가격4, 가격표시5. max3/300건 전체목록·검색/상세복귀·현재/지난/정상0/429·원래 숫자/시점·새 명칭을 검증했다. actual renderer HTML을 보존했다. 해당 HTML은 실제 Chrome 렌더/geometry 관측으로 부르지 않는다.

이전 binding-01 Python10/Node4와 operator Chrome30은 기존 증거로 구분해 보존한다. Node의 관련4개는 새 fixture에서도 통과했다. Python/회계/runner/HTTP 전체회귀는 무변경 해시를 근거로 반복하지 않았다. Chrome38case는 기존30에1440/390 ×0/1/2/3의8case를 추가했다. 세 scope 각각의 카드 폭·같은 행·동일 간격·마지막카드 우측 일치·모바일1열/쌓임·문서넘침·원래 UI 상태/탐색을 실제 geometry로 검사하도록 인계한다. Native는 알려진 SIGABRT를 재실행/설치/우회하지 않았다. 실제 시각수용 전 release_ready=false다.

## 고정 후보

source {len(current)}개, binding-01 대비{delta}개 변경, 운영96 대비누적{cumulative}개 변경. manifest `{release['manifest_sha256']}`, archive `{release['archive_sha256']}`. 두기준 patch/rollback과 archive 전체해시 검증 통과. 최초107·binding-01 후보/검사/archive 및 원래보고를 보존했다. 이전 최상위 진행/보고/status는 이번 before/에 보존했다.

[검증]({rel}/validation-results.json) · [최종manifest]({rel}/final-candidate/source-manifest.json) · [변경목록](RECOMMENDATION_ALIGNMENT_CHANGED_FILES.json) · [Chrome/적용/rollback 명령]({rel}/OPERATOR.md).

provider429와 실제 추천생성 미복구는 남아 있다. Native는 운영DB·계좌·실주문·시세/모델·서비스·예약·권한/예산/카운터를 접근/변경하지 않았다. 검증후운영반영 승인은 operator가 수행한다. 새후보 실제Chrome/배포·후속평가·투자성과를 로컬검사로 대체하지 않는다.
'''
(W/'RECOMMENDATION_ALIGNMENT_REPORT.md').write_text(report)
progress={'updated_at':at,'last_code_change_at':datetime.fromtimestamp(max((R/p).stat().st_mtime for p in runtime),timezone.utc).isoformat(),'phase':'implementation_complete','current_one':'layout-01 로컬 구현·Node23·고정후보 인계 완료','next_one':'operator Chrome38/육안 수용 후 승인된 운영반영','completed_slices':['binding01 baseline exact','adaptive1/2/3 tracks and research labels','fresh fixture renderer23','CSS/runtime exact change guard','two baseline patch/rollback and archive verified'],'blockers':[],'operational_limits':['actual Chrome/visual acceptance pending','provider429 and actual recommendations unresolved','new deployment unverified','future evaluation and investment outcomes unverified'],'test_results':{'node_passed':23,'python_reused':10,'browser_executed':False,'operator_harness_cases':38},'checkpoint_path':str((C/'source-manifest.json').relative_to(W)),'native_implementation_complete':True,'release_ready':False}
write(W/'RECOMMENDATION_ALIGNMENT_PROGRESS.json',progress)
for name in ['source-manifest.json','source.tar.gz','patch-from-binding-01.diff','rollback-to-binding-01.diff','patch-from-96.diff','rollback-to-96.diff','CHANGED_FILES.json','validation-results.json','release-verification.json','fixture-manifest.json','OPERATOR.md']:
    shutil.copy2(V/name,C/name)
shutil.copy2(W/'RECOMMENDATION_ALIGNMENT_REPORT.md',C/'IMPLEMENTATION_REPORT.md')
links=[]
for p in [R/'README.md',R/'AGENTS.md',R/'docs/PRD.md',W/'RECOMMENDATION_ALIGNMENT_REPORT.md']:
    for ref in re.findall(r'\]\(([^)]+)\)',p.read_text()):
        if '://' in ref or ref.startswith('#'):continue
        assert (p.parent/ref.split('#')[0]).resolve().exists(),(str(p),ref)
        links.append(ref)
write(V/'documentation-checks.json',{'passed':True,'local_links_checked':len(links)})
refs=['RECOMMENDATION_ALIGNMENT_REPORT.md','RECOMMENDATION_ALIGNMENT_PROGRESS.json','RECOMMENDATION_ALIGNMENT_CHANGED_FILES.json',rel+'/validation-results.json',rel+'/final-candidate/source-manifest.json',rel+'/OPERATOR.md'];assert all((W/p).exists() for p in refs)
write(W/'status.json',{'phase':'implementation_complete','summary':'layout-01: 실제1/2/3건 미리보기 동일폭과 연구 목표/손절 명칭 보완. 새 fixture Node23·CSS/backend불변·두기준 patch/rollback/archive 검증 완료. 실제 Chrome38·시각수용/배포는 operator 대기; provider429·실추천 미복구를 유지. 산식/바인딩/주문/계좌/권한·예산·운영 미변경.','artifact_refs':refs})
assert inv(C/'source')==current and all(sha(R/p)==h for p,h in current.items())
assert all(inv(roots[n]/'source')==m for n,m in base.items())
print(json.dumps({k:v for k,v in release.items() if k!='protected_binding01_hashes'},indent=2))
