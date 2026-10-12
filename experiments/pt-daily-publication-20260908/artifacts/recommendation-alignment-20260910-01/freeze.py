"""Explicit product-source inventory and two baseline patches, no runtime data."""
import difflib,hashlib,json,os,re,shutil,subprocess,tarfile
from datetime import datetime,timezone
from pathlib import Path
A=Path(__file__).resolve().parent;W=A.parents[1];R=W/'paper-trader';C=A/'final-candidate'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def write(p,v):p.write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n')
def inv(root):return {str(p.relative_to(root)):sha(p) for p in root.rglob('*') if p.is_file()}
base={n:json.loads((A/f'baseline{n}/source-manifest.json').read_text()) for n in (96,101)}
assert all(inv(A/f'baseline{n}/source')==m for n,m in base.items())
assert inv(W/'artifacts/recommendation-recovery-20260910-01/final-candidate/source')==base[101]
assert inv(W/'artifacts/ui-recommendations-20260910-01/review/visual-01/final-candidate/source')==base[96]
added={'terminal/research_price_plan.py','docs/research-price-plan.md','docs/task-specs/2026-09-10-research-price-plan.md',
       'tests_terminal/test_research_price_plan.py','tests_terminal/build_research_plan_fixture.py','tests_terminal/test_research_plan_ui.mjs'}
names=sorted(set(base[101])|added);current={p:sha(R/p) for p in names}
allowed={'terminal/analysis.py','terminal/analysis_store.py','terminal/assets/components.js','terminal/research_price_plan.py'}
assert {p for p in names if p.startswith('terminal/') and current[p]!=base[101].get(p)}==allowed
protected={p:h for p,h in base[101].items() if (p.startswith('terminal/') and p not in allowed) or p.startswith('configs/')}
assert all(current[p]==h for p,h in protected.items())
for log,count in [('python-final.log',42),('python-link-final.log',15),('http-plan.log',1),('research-final.log',8)]:
    content=(A/log).read_text();assert f'Ran {count} tests' in content or (count==1 and 'Ran 1 test' in content)
    assert content.rstrip().endswith('OK'),log
assert 'pass 43' in (A/'node.log').read_text() and 'fail 0' in (A/'node.log').read_text()
assert json.loads((A/'preservation.json').read_text())['recommendation_all_prior_fields_equal']
assert json.loads((A/'upgrade-results.json').read_text())['status']=='passed'
at=datetime.now(timezone.utc).isoformat();C.mkdir(exist_ok=False)
for p in names:
    dest=C/'source'/p;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(R/p,dest)
write(A/'source-manifest.json',current)
with tarfile.open(A/'source.tar.gz','w:gz') as tar:
    for p in names:
        info=tar.gettarinfo(str(R/p),arcname=p);info.uid=info.gid=0;info.uname=info.gname='';info.mtime=0
        with (R/p).open('rb') as f:tar.addfile(info,f)
comparisons={};tmp=A/'tmp';tmp.mkdir(exist_ok=True)
for count,baseline in base.items():
    forward=[];reverse=[];changes=[]
    for p in names:
        if baseline.get(p)==current[p]:continue
        before=(A/f'baseline{count}/source'/p).read_text().splitlines(keepends=True) if p in baseline else []
        after=(R/p).read_text().splitlines(keepends=True)
        forward.extend(difflib.unified_diff(before,after,fromfile='a/'+p if p in baseline else '/dev/null',tofile='b/'+p))
        reverse.extend(difflib.unified_diff(after,before,fromfile='a/'+p,tofile='b/'+p if p in baseline else '/dev/null'))
        changes.append(dict(path=p,operation='modify' if p in baseline else 'add',baseline_sha256=baseline.get(p),implemented_sha256=current[p],bytes=(R/p).stat().st_size))
    patch=f'patch-from-{count}.diff';rollback=f'rollback-to-{count}.diff'
    (A/patch).write_text(''.join(forward));(A/rollback).write_text(''.join(reverse))
    target=A/f'verify-{count}';shutil.copytree(A/f'baseline{count}/source',target)
    for name,expected in [(patch,current),(rollback,baseline)]:
        with (A/name).open('rb') as f:
            run=subprocess.run(['patch','-E','-p1'],cwd=target,stdin=f,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,env=dict(os.environ,TMPDIR=str(tmp)))
        (A/(name+'.log')).write_bytes(run.stdout);assert run.returncode==0 and inv(target)==expected,name
    comparisons[str(count)]={'baseline_manifest_sha256':sha(A/f'baseline{count}/source-manifest.json'),'application_files':changes,'patch':patch,'rollback':rollback,'patch_exact':True,'rollback_exact':True}
with tarfile.open(A/'source.tar.gz') as tar:
    assert set(tar.getnames())==set(current)
    assert all(m.isfile() and hashlib.sha256(tar.extractfile(m).read()).hexdigest()==current[m.name] for m in tar.getmembers())
release=dict(at=at,candidate_count=len(current),manifest_sha256=sha(A/'source-manifest.json'),bundle_sha256=sha(A/'source.tar.gz'),
             archive_exact=True,protected_source_hashes=protected,prior_candidates_unchanged=True,release_ready=False,
             baseline101_change_count=len(comparisons['101']['application_files']),baseline96_change_count=len(comparisons['96']['application_files']))
write(A/'release-verification.json',release)
changes=dict(at=at,comparisons=comparisons,whole_candidate_source_manifest=current,release=release)
write(A/'CHANGED_FILES.json',changes);write(W/'RECOMMENDATION_ALIGNMENT_CHANGED_FILES.json',changes)
fixtures={str(p.relative_to(A)):sha(p) for p in [A/'generated/fixture.json',A/'ui/fixture.json',*sorted((A/'rendered').glob('*.html'))]}
write(A/'fixture-manifest.json',fixtures)
validation=dict(at=at,status='native_implementation_complete_operator_pending',
    python={'runtime':'3.14.7','unique_passed':43,'main':42,'additional_http':1,'repeat_link_checks':15,'repeat_final_research_checks':8,
            'logs':['python-final.log','python-link-final.log','http-plan.log','research-final.log']},
    node={'runtime':'24.15.0','passed':43,'log':'node.log'},
    initial_failures={'log':'python-first.log','count':2,'causes':['gap fixture also changed close timestamp inconsistently','new input used a timestamp older than the preceding publication; existing ordering protection correctly kept last good'],'resolution':'isolated missing-session fixture and monotonic subsequent execution times; protection not weakened'},
    baseline_comparison='preservation.json',upgrade='upgrade-results.json',
    browser={'worker_executed':False,'syntax_checked':True,'reason':'known SIGABRT; no retry/install/bypass','operator_checks':30,'visual_pending':True},
    acceptance={'formula':'P125/S100/R25/T175;20/21 boundary and scaling','invalid_inputs':'missing,duplicate,reverse,future,incomplete,bad price/currency/basis,split,R0,decimal/float display relation -> unavailable',
                'immutable':'first JSON binding, original analysis input/metadata and old candidates retained; atomic failure recovery and readonly HTTP checked',
                'selection':'raw producer and all prior recommendation fields equal; only new plan and declared price level fields differ',
                'schema':'no DDL/migration or initialization change; both SQLite schemas compared',
                'protection':'selector/policy/source/calendar/429/auth/query/order/accounting/runner/config hashes unchanged vs101'},
    alignment={'product_prd':'CR010 aligned','execution_brief':'current GOAL_BRIEF aligned','internal_goal_objective':'observed prior P2-A wording; intentionally unmodified to preserve counters','operator_config_objective':'not inspected or changed'},
    outcome_states={'formula_implemented':True,'real_price_input_recovered':False,'real_recommendation_verified':False,'production_deployed':False,'future20_evaluation_implemented':False,'investment_performance_verified':False},
    fixtures=fixtures,release=release)
write(A/'validation-results.json',validation)
report=f'''# CR-010 연구 가격 시나리오·불변 기록 인계

최종 자동 투자·경제적 자유 목적의 중간 검증 기능으로 추천·가격/기준일·목표/손절·근거·시장동향을 PRD에 정렬했다. 이번은 **research-close-low20-2r-v1 공식·최초 기록·게시/조회/표시 구현과 격리 검증 완료**다. 실제 입력 복구/추천 생성/배포/투자성과와 이후20세션 결과비교는 완료되지 않았다.

## 구현과 저장 계약

P=실제 최신완료 종가, S=분석일 포함 기대20완료세션 종가 최저, R=P−S>0, T=P+2R. 합성 예 P125/S100/T175를 실제 mock 수집→생산→검사→저장 재읽기→원자적 게시→readonly API→renderer로 연결했다. 20/2R은 초기 연구 선택이며 legacy optimizer/auditor/fund 복원이나 수익성·예측·주문 가격이 아니다. 기존 추천 조건/순위/주문은 이 값을 소비하지 않는다.

원본hash·EOD price_basis/통화/세션/시각을 확인하고 최신20창이 기대세션과 정확히 일치할 때만 계산한다. 19개, 중복/역순/누락/미래/미완성, 불량가격/기준, 알려진split 비교불가, R0, 소수6자리 및 실제숫자표현 관계붕괴는 정확한미산정이다. 종목 추세를 전체시장동향으로 표현하거나 없는근거를 만들지 않았다. 기존 사실·반대근거·관련분석/원문/시점 접근을 보존했다.

기존 analyses.payload에 버전+record ID별 연구계획을 동일 BEGIN IMMEDIATE 트랜잭션에서 최초 한 번 추가한다. 원래input/metadata와 기존candidate/generation은 바꾸지 않는다. 계획 생성은 실제 최초 저장시각, 분석/수집/거래일은 원래시각이다. 원래101소스가 만든 합성DB에서도 부가키 첫바인딩과 재시도불변을 확인했다. DDL/migration/GET계산은 없다. 향후20세션 관측기준만고정했고 미래성과는 생성하지 않았다.

[계약·모듈/후속완료기준](paper-trader/docs/research-price-plan.md), [PRD](paper-trader/docs/PRD.md), [작업수용](paper-trader/docs/task-specs/2026-09-10-research-price-plan.md)를 참조한다. 내부Goal objective는get_goal에서이전P2-A문구를관측했으며 수정하지않았다. 실행GOAL_BRIEF/PRD는정렬했고operator config는읽거나변경하지않았다. 권한/예산/누적사용량/카운터 조작은없다.

## 실제 검증

Python43개 고유검사, Node43개 통과. 미산정의 산출시각 null 연결 보완뒤15개와 최종숫자표현검사보완뒤8개를 중복확인했다. HTTP는 고정P/S/T/plan의동일응답·무인증401·DB불변·GET계산/외부요청없음을확인했다. source101대비raw producer/게시outcome/기존추천필드가같고 새연구계획 및명시가격수준필드만달랐다. 전체회계/runner/실브라우저를반복하지않고 해당순수모듈해시와소비경계검사를유지했다.

초기2실패는검사fixture가서로다른보호조건을동시에건드린것이었다. 누락거래일의마감불일치를분리했고새입력의시각을앞선게시뒤로맞췄다. 원래로그를보존했고가격시점/게시역전보호를완화하지않았다. 실제 큰정수/부동소수표시에서S/P/T가같아지는경계도미산정으로검사했다.

현재/지난숫자계획·19개미산정·정상0·429의actualrenderer HTML과fresh합성fixture를고정했다. 기존20UI기능/배치+1440/390연구상태10개로Chrome30개를제공한다. workerChrome은알려진SIGABRT때문에재실행/설치/우회하지않았고geometry/육안수용은operator대기다.

## 고정 후보와 운영 한계

후보{len(current)}개. 101개대비{release['baseline101_change_count']}변경, 운영96개대비누적{release['baseline96_change_count']}변경. Manifest `{release['manifest_sha256']}`. 두기준patch/rollback/archive/전체해시검증통과. 이전101/96고정본과증거는보존했다. `prices.py`, 공급자·달력/TTL·429·자격·auth/query·paper/order/accounting·실행기·configs는101대비해시불변이다.

사용자제공운영17:10/18:23KST Yahoo429+11중지·기사299게시를구별해기록한다. US8/KR4대상/쿨다운/예약은변경하지않았다. 실제입력복구나검증된독립공급원은아직없다. 오래된legacy가격을새입력으로쓰거나외부호출/반복재시도를하지않았다. 운영자승인된Chrome/배포/입력검증은operator책임이다. 이후20세션결과비교→기존모의체결·비용·성과연결은다음검증범위이며이번에구현완료라하지않는다.

[검증](artifacts/recommendation-alignment-20260910-01/validation-results.json) · [두기준변경](RECOMMENDATION_ALIGNMENT_CHANGED_FILES.json) · [최종manifest](artifacts/recommendation-alignment-20260910-01/final-candidate/source-manifest.json) · [실행/rollback/운영인계](artifacts/recommendation-alignment-20260910-01/OPERATOR.md).
'''
(W/'RECOMMENDATION_ALIGNMENT_REPORT.md').write_text(report)
progress=dict(updated_at=at,last_code_change_at=datetime.fromtimestamp(max((R/p).stat().st_mtime for p in allowed),timezone.utc).isoformat(),phase='implementation_complete',
    completed_slices=['101/96 baseline preserved','PRD CR010 and module boundary','pure20-session scenario','first immutable JSON binding and recovery','numeric/current/past/unavailable UI','Python43/Node43/upgrade and prior-output comparison','two patches/rollback/source archive fixed'],
    current_one='로컬 공식·불변 기록·게시/조회/표시·검증·고정 인계 완료',next_one='operator Chrome30개·시각수용/승인된 배포·실제입력 상태 확인',
    outcome_states=validation['outcome_states'],test_results={'python_unique':43,'node':43,'browser_worker_executed':False},
    operational_limits=['Yahoo429 unresolved','actual recommendation publication unobserved','operator Chrome/deployment pending','future20 comparison and investment outcomes not implemented/verified'],
    checkpoint_path=str((C/'source-manifest.json').relative_to(W)),native_implementation_complete=True,release_ready=False)
write(W/'RECOMMENDATION_ALIGNMENT_PROGRESS.json',progress)
for name in ['source-manifest.json','source.tar.gz','patch-from-101.diff','rollback-to-101.diff','patch-from-96.diff','rollback-to-96.diff','CHANGED_FILES.json','validation-results.json','release-verification.json','fixture-manifest.json','OPERATOR.md']:
    shutil.copy2(A/name,C/name)
shutil.copy2(W/'RECOMMENDATION_ALIGNMENT_REPORT.md',C/'IMPLEMENTATION_REPORT.md')
links=[]
for p in [R/'README.md',R/'AGENTS.md',R/'docs/PRD.md',R/'docs/research-price-plan.md',W/'RECOMMENDATION_ALIGNMENT_REPORT.md']:
    for ref in re.findall(r'\]\(([^)]+)\)',p.read_text()):
        if '://' in ref or ref.startswith('#'):continue
        assert (p.parent/ref.split('#')[0]).resolve().exists(),(p,ref);links.append(ref)
write(A/'documentation-checks.json',{'status':'passed','local_links_checked':len(links)})
refs=['RECOMMENDATION_ALIGNMENT_REPORT.md','RECOMMENDATION_ALIGNMENT_PROGRESS.json','RECOMMENDATION_ALIGNMENT_CHANGED_FILES.json','paper-trader/docs/PRD.md','paper-trader/docs/research-price-plan.md',str((A/'validation-results.json').relative_to(W)),str((C/'source-manifest.json').relative_to(W)),str((A/'OPERATOR.md').relative_to(W))]
assert all((W/p).is_file() for p in refs)
write(W/'status.json',{'phase':'implementation_complete','summary':'기존 추천조건과 분리된20거래일 종가저점·2R 연구가격(P/S/T)·최초 불변기록·게시/readonly조회/UI 구현. Python43·Node43·101합성DB 첫바인딩/기존결과보존·두기준patch/rollback검증 완료. 실제429입력복구·실추천·Chrome/배포·후속20세션평가·투자성과는미완료. Native로컬인계완료이며운영/권한/예산/주문·계좌·외부호출미변경.','artifact_refs':refs})
assert inv(C/'source')==current and all(sha(R/p)==h for p,h in current.items())
print(json.dumps({k:v for k,v in release.items() if k!='protected_source_hashes'},indent=2))
