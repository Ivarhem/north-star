"""Freeze/verify explicit source only; no runtime or account databases included."""
import ast,difflib,hashlib,json,os,re,shutil,subprocess,tarfile
from datetime import datetime,timezone
from pathlib import Path
A=Path(__file__).resolve().parent;W=A.parents[1];R=W/'paper-trader';B=A/'baseline';C=A/'final-candidate'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def write(p,v):p.write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n')
def inventory(root):return {str(p.relative_to(root)):sha(p) for p in root.rglob('*') if p.is_file()}
at=datetime.now(timezone.utc).isoformat();base=json.loads((B/'source-manifest.json').read_text())
old=W/'artifacts/p1-paper-simulation/review/rounding-01/final-candidate'
assert sha(old/'source-manifest.json')=='e0113e991546648e3d4d6c0388cb4b0a38a8710e9792b3236bc951df1ba2ed4c'
assert len(base)==82 and inventory(B/'source')==base and inventory(old/'source')==base
old_hashes=inventory(old)
paths=set(base)
for folder in ('terminal','tests_terminal','docs','configs'):
    paths.update(str(p.relative_to(R)) for p in (R/folder).rglob('*') if p.is_file() and '__pycache__' not in p.parts)
assert len(paths)==92 and all(Path(p).suffix not in ('.db','.sqlite3','.pyc') for p in paths)
current={p:sha(R/p) for p in sorted(paths)}
changed={p for p in paths if current[p]!=base.get(p)}
allowed={'AGENTS.md','README.md','docs/PRD.md','docs/paper-repeat.md','terminal/paper_plan.py','terminal/paper_run_store.py','terminal/paper_runner.py','terminal/paper_simulation.py','terminal/service.py','terminal/cli.py','terminal/publication.py','terminal/assets/paper-repeat.js','terminal/assets/paper-simulation.js','terminal/assets/views.js','tests_terminal/paper_repeat_fixture.py','tests_terminal/test_paper_repeat.py','tests_terminal/build_paper_repeat_fixture.py','tests_terminal/test_paper_repeat_ui.mjs','tests_terminal/browser_paper_repeat.mjs'}
assert changed==allowed,(changed-allowed,allowed-changed)
assert 'Ran 54 tests' in (A/'final-contracts.log').read_text() and (A/'final-contracts.log').read_text().rstrip().endswith('OK')
assert 'Ran 23 tests' in (A/'final-p2a.log').read_text() and (A/'final-p2a.log').read_text().rstrip().endswith('OK')
node=(A/'fixed-node.log').read_text();assert 'tests 13' in node and 'pass 13' in node and 'fail 0' in node
oracle=json.loads((A/'fixed-accounting-oracle.json').read_text());assert oracle['status']=='passed' and oracle['comparison_count']==24
C.mkdir(exist_ok=False)
forward=[];reverse=[];changes=[]
for p in sorted(paths):
    dest=C/'source'/p;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(R/p,dest)
    if p not in changed:continue
    before=(B/'source'/p).read_text().splitlines(keepends=True) if p in base else []
    after=(R/p).read_text().splitlines(keepends=True)
    forward.extend(difflib.unified_diff(before,after,fromfile='a/'+p if p in base else '/dev/null',tofile='b/'+p))
    reverse.extend(difflib.unified_diff(after,before,fromfile='a/'+p,tofile='b/'+p if p in base else '/dev/null'))
    changes.append({'path':p,'operation':'modify' if p in base else 'add','baseline_sha256':base.get(p),'implemented_sha256':current[p],'bytes':(R/p).stat().st_size})
write(C/'source-manifest.json',current);(C/'patch.diff').write_text(''.join(forward));(C/'rollback.diff').write_text(''.join(reverse))
with tarfile.open(C/'source.tar.gz','w:gz') as tar:
    for p in sorted(paths):
        info=tar.gettarinfo(str(R/p),arcname=p);info.uid=info.gid=0;info.uname=info.gname='';info.mtime=0
        with (R/p).open('rb') as f:tar.addfile(info,f)
dest=A/'verify-patch';shutil.copytree(B/'source',dest);tmp=A/'tmp';tmp.mkdir(exist_ok=True);env=dict(os.environ,TMPDIR=str(tmp))
for name,file,expected in [('forward','patch.diff',current),('rollback','rollback.diff',base)]:
    with (C/file).open('rb') as f:result=subprocess.run(['patch','-E','-p1'],cwd=dest,stdin=f,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,env=env)
    (A/(name+'.log')).write_bytes(result.stdout);assert result.returncode==0 and inventory(dest)==expected,name
with tarfile.open(C/'source.tar.gz') as tar:
    assert set(tar.getnames())==paths
    assert all(m.isfile() and hashlib.sha256(tar.extractfile(m).read()).hexdigest()==current[m.name] for m in tar.getmembers())
assert inventory(C/'source')==current and all(sha(R/p)==h for p,h in current.items())
# Preserved original requirement and P1 acceptance rows; P2-A is an addition.
before=(B/'source/docs/PRD.md').read_text();after=(R/'docs/PRD.md').read_text()
for pattern in (r'^\| PT-\d{3} \|',r'^\| S[1-6] '):assert re.findall(pattern+'.*$',before,re.M)==re.findall(pattern+'.*$',after,re.M)
def function(root,name):return ast.dump(next(x for x in ast.parse((root/'terminal/service.py').read_text()).body if isinstance(x,ast.FunctionDef) and x.name==name))
assert all(function(B/'source',name)==function(R,name) for name in ('cycle','recover','observe','simulate_paper'))
protected={p:h for p,h in base.items() if p not in changed};assert all(sha(R/p)==h for p,h in protected.items())
release={'at':at,'baseline_count':82,'source_count':92,'changed_count':len(changes),'source_manifest_sha256':sha(C/'source-manifest.json'),'source_bundle_sha256':sha(C/'source.tar.gz'),
 'forward_exact':True,'rollback_exact':True,'bundle_exact':True,'workspace_matches_candidate':True,'previous_P1_fixed_candidate_unchanged':True,
 'P1_risk_execution_accounting_hashes_preserved':True,'original_PT10_S1_S6_rows_preserved':True,'existing_cycle_recover_observe_simulate_functions_preserved':True,'protected_source_hashes':protected}
write(A/'release-verification.json',release)
manifest={'at':at,'baseline_manifest_sha256':sha(B/'source-manifest.json'),'baseline_count':82,'candidate_count':92,'application_files':changes,
 'whole_candidate_source_manifest':current,'candidate_manifest_sha256':release['source_manifest_sha256'],'source_bundle_sha256':release['source_bundle_sha256'],
 'production_deployed':False,'schedules_changed':False,'p2b_p3_started':False}
write(W/'P2A_CHANGED_FILES.json',manifest)
tests=re.findall(r'^(test_\S+) \(([^)]+)\) \.\.\. ',(A/'final-contracts.log').read_text(),re.M)
assert len(tests)==54
validation={'at':at,'scope':'P2-A synthetic only','status':'passed','python':{'runtime':'3.14.7','unique_contracts_passed':54,'p2a':23,'p1_rounding':31,'final_p2a_rerun':23,'reruns_overlap':True,'logs':['final-contracts.log','final-p2a.log'],'tests':[{'name':n,'path':p} for n,p in tests]},
 'node':{'runtime':'24.15.0','passed':13,'p2a':6,'p1':7,'log':'fixed-node.log','fixture':'ui-fixed','p1_fixture':'p1-ui-final','actual_rendered_html_count':11},
 'independent_accounting':oracle,'real_local_process':{'observed':True,'exit_code':77,'lock_inode_preserved':True,'recovered_without_duplicate_fill':True,'test':'test_B2_real_process_exit_releases_stable_lock_and_recovers'},
 'browser':{'worker_executed':False,'harness_syntax_checked':True,'operator_harness':'tests_terminal/browser_paper_repeat.mjs','limitation':'Inherited worker sandbox limitation; no install/bypass; actual geometry/native200% remains operator QA'},
 'intermediate_failure':{'log':'affected-tests.log','count':1,'cause':'Expiry fixture changed policy after read DB initialization; no initial synthetic decision. Policy moved before initialization, same expiry assertion passes. Not the historical111 failure.'},
 'checkpoints':['A-checkpoint.json','B-checkpoint.json','C-checkpoint.json'],'release':release,
 'production_deployed':False,'operating_schedules_changed':False,'account_or_order_access':False,'external_market_model_calls':0,'p2b_p3_started':False,'economic_success_verified':False,
 'limits':['one currency/asset synthetic plan only','bounded declared commands/attempts; no strategy selection or scheduler','observed intervention samples only; missing time/cost null','Ubuntu/actual browser/operating outcomes not verified by worker']}
write(A/'validation-results.json',validation)
report=f'''# P2-A 합성 반복 실행 구현·검증 인계

PRD v0.1 PT-001/006/008 중심의 승인 범위를 완료했다. P1 rounding-01 82개를 보존하고 검증된 게시 판단을 고정 계획·미래 입력 슬롯·회차 명령·모의 부분체결/취소/매도/평가·조회로 연결했다. 계획은 미래 후보 ID 없이 등록되며 첫 사용 때 후보 ID/전체hash를 불변 바인딩한다. 같은 평가의 다른 계획/미약정 P1 명령·계획/영속 event 변조를 거절한다.

## 구현과 책임

- paper_plan: 선언/가상 시각/행동/수량/시효/종료/유한 attempt·명령 예산 고정. 변경은 새 평가다.
- paper_run_store: 기존 분석 DB의 소유권/슬롯/준비 명령/개입 기록, stable inode flock과 revision CAS. 잠금 파일 삭제나 자동 기한 탈취가 없다.
- paper_runner: 부모 DB transaction을 닫고 P1을 호출한 뒤 evaluation_id+command_id+request_hash의 실제 event를 대조한다. 최신 반환 문서의 다른 last_attempt를 성공 근거로 쓰지 않는다. 입력 대기·영속 실패·동일 명령 복구·새 입력 attempt를 구분한다. 불필요한 성공 후 재시도는 추가 입력 없이 skip한다.
- 기존 성과 조회/작은 paper-repeat 패널: 현재 대기 회차·최근 정상 회차·과거 실패·미결 주문·복구·명시 개입을 표시한다. 가상 시각과 실제 상태 관측 시각은 별도다. 기록0건을 시간/비용0으로 바꾸지 않는다. GET/일일 cycle은 실행기를 호출하지 않는다.

P1 risk/execution/portfolio/order store는 hash 불변이며 반올림·현금·예약·원본·달력·게시 보호와 한도를 유지한다. P1 paper_simulation에는 준비한 관리 계획 명령인지 확인하는 소유권 검사를 추가했다. service.initialize의 명시 schema 추가, 명시 CLI, repeat 문서의 단조 게시 외 기존 운영 경로는 보존했다.

## 실제 검증

관련 Python54개(P2-A23/P1·반올림31), 최종 회차 표시 보완 후 P2-A23개 재확인(중복), 새 실제 renderer13개(P2-A6/P1 7) 통과. 독립 회계24필드가 일치했다. D1 현금1598/4주/원가402/equity1998, D2 현금1817/2주/원가201/실현18/equity2037, D3 미실현15/equity2033/총손익33/1.65%/수수료3/예약0/체결2, 표본낙폭0.196367%/비교−10%다. 합성 손익은 실제 수익이 아니다.

의도·잔고·게시 커밋/진행점 전후 중단을 복구했다. 실제 Mac 합성 child exit77 후 새 호출이 동일 잠금 inode를 획득하여 중복 체결 없이 복구했다. 경쟁 요청은 plan_busy로 차단되고 오래된 진행점 CAS와 과거 투영 교체는 거절됐다. 미래 후보·미완료 봉·누락·429·정정·가격/주문 만료·위조·stop·현금/반올림을 검증했다. 실패→hold→실패 재생의 원래 실패가 보존된다.

중간 affected-tests.log의 만료 fixture 초기화 오류1개를 보존했다. DB 초기화 뒤 정책을 바꿔 초기 합성 판단이 없었던 문제를 초기화 전 고정으로 수정했고 기준을 완화하지 않았다. 기존111 전체는 반복하지 않았고 이 오류와 섞지 않았다. 초기10/18/52 체크는 당시 부분 근거, 최종54와 추가23은 중복을 구분한다.

## 고정 후보와 보존

92개 소스, 기준82개 대비 수정9/추가10. Manifest `{release['source_manifest_sha256']}`, bundle `{release['source_bundle_sha256']}`. source/manifest/archive/patch/rollback의 전체 hash와 적용→복원 대조 통과. 원래 PT10/S1–S6, P1 rounding-01 고정본·독립 회계13 증거와 운영 관련 소스는 보존했다. 실제 DB/계좌/원본을 source archive에 포함하지 않았다.

[실행 계약](paper-trader/docs/paper-repeat.md), [운영자 검사 절차](artifacts/p2a-repeat/OPERATOR.md), [검증](artifacts/p2a-repeat/validation-results.json), [변경 목록](P2A_CHANGED_FILES.json), [고정 manifest](artifacts/p2a-repeat/final-candidate/source-manifest.json)를 참조한다. rollback은 소스만 복원하고 계획/원래 기록을 삭제하지 않는다. 이전 P1에는 관리 계획 소유권 검사가 없으므로 신규 계획을 옛 코드에서 계속 실행하는 호환 전환으로 해석하지 않는다.

## 완료 경계

로컬 P2-A 구현·합성 검증 완료이며 Ubuntu 독립 QA/실제 브라우저 geometry/native200%/운영 배포·예약·계좌·실주문·외부 시장·모델 호출은 미수행이다. 기존 sandbox 제한을 우회하거나 브라우저를 설치하지 않았다. 현재 실제 renderer HTML을 대상으로 하는 operator 전용 좁은 harness와 재현 명령을 인계했다. 실제 반복 모의운영·관리 부담·수익성은 미확인이고 P2-B/P3는 시작하지 않았다.
'''
(W/'P2A_IMPLEMENTATION_REPORT.md').write_text(report)
write(A/'C-checkpoint.json',{'at':at,'checkpoint':'C','state':'implementation_and_local_validation_complete','source_manifest_sha256':release['source_manifest_sha256'],'validation':'validation-results.json','browser_operator_pending':True})
last_code=datetime.fromtimestamp(max((R/p).stat().st_mtime for p in changed if p.endswith(('.py','.js','.mjs'))),timezone.utc).isoformat()
progress={'updated_at':at,'last_code_change_at':last_code,'phase':'implementation_complete','completed_checkpoints':['A','B','C'],
 'current_one':'P2-A 합성 반복 실행·복구·readonly 패널·고정92개 인계 완료','next_one':'operator 독립 QA; P2-B/P3·운영 활성화 자동 착수 없음','blockers':[],
 'checkpoint_path':'artifacts/p2a-repeat/C-checkpoint.json','test_results':{'python_unique':54,'final_p2a_recheck':23,'overlap':True,'renderer':13,'accounting_fields':24},
 'production_deployed':False,'schedules_changed':False,'operator_pending':['Ubuntu QA','actual browser/native200% visual QA'],'artifact_refs':['artifacts/p2a-repeat/validation-results.json','artifacts/p2a-repeat/final-candidate/source-manifest.json','P2A_IMPLEMENTATION_REPORT.md','P2A_CHANGED_FILES.json']}
write(W/'P2A_IMPLEMENTATION_PROGRESS.json',progress)
status={'phase':'implementation_complete','summary':'P2-A 합성 반복 계획·최초 입력 바인딩·고정 명령 event 대조·중복/경쟁 차단·중단 복구·readonly 상태 표시 완료. Python54 및 최종P2-A23재검사(중복), renderer13, 독립회계24필드 통과. 기준82→고정92개 patch/rollback/hash 검증. 운영·예약·계좌·실주문·외부호출·P2-B/P3 미수행; 실제 수익성 미입증.',
 'artifact_refs':['P2A_IMPLEMENTATION_PROGRESS.json','P2A_IMPLEMENTATION_REPORT.md','P2A_CHANGED_FILES.json','paper-trader/docs/PRD.md','paper-trader/docs/paper-repeat.md','artifacts/p2a-repeat/validation-results.json','artifacts/p2a-repeat/OPERATOR.md','artifacts/p2a-repeat/final-candidate/source-manifest.json','artifacts/p2a-repeat/final-candidate/source.tar.gz','artifacts/p2a-repeat/final-candidate/patch.diff']}
# Check local document references after producing their targets.
checked=[]
for p in (R/'README.md',R/'AGENTS.md',R/'docs/PRD.md',R/'docs/paper-repeat.md',W/'P2A_IMPLEMENTATION_REPORT.md'):
    for ref in re.findall(r'\]\(([^)]+)\)',p.read_text()):
        if '://' in ref or ref.startswith('#'):continue
        target=(p.parent/ref.split('#')[0]).resolve();assert target.exists(),(p,ref);checked.append(str(target.relative_to(W)))
write(A/'documentation-checks.json',{'status':'passed','local_links_checked':len(checked),'links':checked})
assert all((W/p).is_file() for p in status['artifact_refs']);write(W/'status.json',status)
for source,name in [(W/'P2A_IMPLEMENTATION_REPORT.md','IMPLEMENTATION_REPORT.md'),(W/'P2A_CHANGED_FILES.json','changed-files.json'),(A/'OPERATOR.md','OPERATOR.md'),(A/'validation-results.json','validation-results.json'),(A/'probe_accounting.py','probe_accounting.py'),(A/'release-verification.json','release-verification.json'),(A/'documentation-checks.json','documentation-checks.json')]:shutil.copy2(source,C/name)
assert old_hashes==inventory(old) and inventory(C/'source')==current and all(sha(R/p)==h for p,h in current.items())
print(json.dumps({'status':'passed','source_count':92,'changes':len(changes),'manifest_sha256':release['source_manifest_sha256'],'bundle_sha256':release['source_bundle_sha256']},indent=2))
