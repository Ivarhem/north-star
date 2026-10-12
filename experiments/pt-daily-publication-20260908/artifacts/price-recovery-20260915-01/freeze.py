"""CR012 explicit source-only freeze. No runtime DB/state/secret discovery."""
from pathlib import Path
from datetime import datetime,timezone
import ast,difflib,hashlib,json,os,re,shutil,subprocess,tarfile
A=Path(__file__).resolve().parent;W=A.parents[1];R=W/'paper-trader';C=A/'final-candidate'
B=W/'artifacts/recommendation-visibility-20260914-01/final-candidate'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def write(p,data):p.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
def inventory(root):return {str(p.relative_to(root)):sha(p) for p in sorted(root.rglob('*')) if p.is_file()}
baseline=json.loads((B/'source-manifest.json').read_text())
assert len(baseline)==110 and sha(B/'source-manifest.json')=='5038703afb0b05019c2de3f15c91c110fbee2a17adaa81058967df9dae788462'
assert inventory(B/'source')==baseline
add={'terminal/kis_prices.py','terminal/kis_transport.py','terminal/price_observations.py',
     'configs/kis-acquisition.example.json','configs/kis-eod.example.json','docs/kis-quotes.md',
     'docs/task-specs/2026-09-15-kis-price-recovery.md','tests_terminal/test_kis_prices.py',
     'tests_terminal/test_kis_transport.py','tests_terminal/build_kis_fixture.py','tests_terminal/test_kis_ui.mjs'}
current={p:sha(R/p) for p in sorted(set(baseline)|add)}
runtime={'terminal/acquisition.py','terminal/producer.py','terminal/qualification.py','terminal/provider_throttle.py',
         'terminal/price_reference.py','terminal/research_price_plan.py','terminal/assets/components.js',
         'terminal/kis_prices.py','terminal/kis_transport.py','terminal/price_observations.py'}
assert {p for p in current if p.startswith('terminal/') and current[p]!=baseline.get(p)}==runtime
protected={p:h for p,h in baseline.items() if (p.startswith('terminal/') and p not in runtime) or p.startswith('configs/')}
assert all(current[p]==h for p,h in protected.items())
old_component=(B/'source/terminal/assets/components.js').read_text()
assert (R/'terminal/assets/components.js').read_text()==old_component.replace('research_corporate_action_incomparable:',"research_corporate_action_unverified:'기업행위·종가 비교 가능 여부 미확인',research_corporate_action_incomparable:")
def technical(p):return ast.dump(next(n for n in ast.parse(p.read_text()).body if isinstance(n,ast.FunctionDef) and n.name=='technical'))
assert technical(R/'terminal/producer.py')==technical(B/'source/terminal/producer.py')
for p in current:
    if p.endswith('.py'):compile((R/p).read_text(),p,'exec')
for name,count in [('python-final.log',45),('python-byte-provenance-final.log',16),('python-transport-final.log',8)]:
    log=(A/name).read_text();assert f'Ran {count} tests' in log and log.rstrip().endswith('OK')
for name,count in [('node-cr011.log',51),('node-kis-final.log',2)]:
    log=(A/name).read_text();assert f'pass {count}' in log and 'fail 0' in log
cases=set()
for name in ('python-final.log','python-byte-provenance-final.log','python-transport-final.log'):
    cases.update(re.findall(r'^(test_\S+ \([^)]+\)) \.\.\. ',(A/name).read_text(),re.M))
assert len(cases)==46,len(cases)
C.mkdir(exist_ok=False)
for p in current:
    destination=C/'source'/p;destination.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(R/p,destination)
write(A/'source-manifest.json',current);write(A/'baseline-manifest.json',baseline)
with tarfile.open(A/'source.tar.gz','w:gz') as tar:
    for p in current:
        assert not p.endswith(('.db','.sqlite','.sqlite3','.env')) and not p.startswith(('state/','credentials/','.secrets/'))
        info=tar.gettarinfo(str(R/p),arcname=p);info.uid=info.gid=0;info.uname=info.gname='';info.mtime=0
        with (R/p).open('rb') as f:tar.addfile(info,f)
with tarfile.open(A/'source.tar.gz') as tar:
    assert set(tar.getnames())==set(current)
    assert all(m.isfile() and hashlib.sha256(tar.extractfile(m).read()).hexdigest()==current[m.name] for m in tar.getmembers())
forward=[];reverse=[];changed=[]
for p in current:
    if current[p]==baseline.get(p):continue
    before=(B/'source'/p).read_text().splitlines(keepends=True) if p in baseline else []
    after=(R/p).read_text().splitlines(keepends=True)
    forward.extend(difflib.unified_diff(before,after,fromfile='a/'+p if p in baseline else '/dev/null',tofile='b/'+p))
    reverse.extend(difflib.unified_diff(after,before,fromfile='a/'+p,tofile='b/'+p if p in baseline else '/dev/null'))
    changed.append({'path':p,'operation':'modify' if p in baseline else 'add','baseline_sha256':baseline.get(p),
                    'implemented_sha256':current[p],'bytes':(R/p).stat().st_size})
(A/'patch.diff').write_text(''.join(forward));(A/'rollback.diff').write_text(''.join(reverse))
target=A/'verify-patch';shutil.copytree(B/'source',target);tmp=A/'tmp';tmp.mkdir(exist_ok=True)
for name,expected in [('patch.diff',current),('rollback.diff',baseline)]:
    with (A/name).open('rb') as f:result=subprocess.run(['patch','-E','-p1'],cwd=target,stdin=f,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,env=dict(os.environ,TMPDIR=str(tmp)))
    (A/(name+'.log')).write_bytes(result.stdout)
    assert result.returncode==0 and inventory(target)==expected,name
at=datetime.now(timezone.utc).isoformat()
release={'at':at,'source_count':len(current),'changed_count':len(changed),'manifest_sha256':sha(A/'source-manifest.json'),
         'archive_sha256':sha(A/'source.tar.gz'),'baseline_source_count':110,'baseline_unchanged':True,
         'patch_exact':True,'rollback_exact':True,'archive_exact_source_only':True,'protected_source_hashes':protected,
         'technical_algorithm_ast_unchanged':True,'ui_change_only_reason_mapping':True,'release_ready':False}
write(A/'release-verification.json',release)
changes={'baseline_source':str((B/'source').relative_to(W)),'baseline_manifest_sha256':sha(B/'source-manifest.json'),
         'application_files':changed,'whole_candidate_source_manifest':current,'release':release}
write(A/'CHANGED_FILES.json',changes)
fixtures={str(p.relative_to(A)):sha(p) for p in (A/'kis-ui-final/fixture.json',A/'generated-ui/fixture.json',A/'cr011-ui/fixture.json')}
write(A/'fixture-manifest.json',fixtures)
outcomes={'native_implementation_complete':True,'isolated_validation_complete':True,'operator_python312':False,
          'actual_kis_api_verified':False,'actual_recommendation_publication_recovered':False,
          'research_kis_levels_available':False,'actual_browser_acceptance':False,'this_candidate_deployed':False,
          'yahoo429_recovered':False,'investment_performance_verified':False}
validation={'at':at,'status':'native_complete_operator_pending','python':{'runtime':'3.14.7','unique_passed':46,
    'cases':sorted(cases),'logs':['python-final.log','python-byte-provenance-final.log','python-transport-final.log'],
    'first_39_log':'python-first.log','repeat_runs_not_added':True},
    'node':{'runtime':'24.15.0','unique_passed':53,'logs':['node-cr011.log','node-kis-final.log']},
    'browser':{'worker_executed':False,'syntax_passed':True,'operator_kis_cases':11,'viewports':[1440,390],
               'cr011_77_and_native200_percent_acceptance':'separate operator scope, not claimed'},
    'acceptance':{'domestic_us_20_completed_to_query':True,'twelve_example_after_explicit_synthetic_identity':True,
      'date_precision_and_byte_provenance':True,'independent_qualification_reparse':True,'zero_failure_partial_last_good':True,
      'http_business_rate_stop_and_persist':True,'token_cache_lock_no_retry_no_secret':True,'exact_quote_token_capabilities':True,
      'malformed_ownership_dates_prices_basis_forgery_rejected':True,'research_unknown_not_invented':True,'yahoo_unchanged_behavior':True,
      'existing_readonly_auth_test_passed':True,'schema_order_accounting_policy_sources_unchanged':True},
    'fixtures':fixtures,'release':release,'outcomes':outcomes,
    'remaining_operator_evidence':['KIS actual response ownership, rsym and zdiv','production quote permission/token-cache compatibility',
       'corporate action meanings and completeness remain unknown','KIS automatic-eod date observations not admitted by existing timestamp contract',
       'actual Chrome, deployment, latest eligible recommendation publication and investment outcomes']}
write(A/'validation-results.json',validation)
report=f'''# CR-012 KIS 시세 전용 일봉 연결

명시 kis_daily 어댑터·시세 전용 transport와 기존 분석→게시→조회 연결의 로컬 구현을 완료했다. 국내/미국20완료봉과12종목 예제를 합성으로 검증했고 추천 자격·정상0·실패/부분·마지막 유효 결과를 구분했다. 실제 API/운영 복구는 확인하지 않았다.

## 무엇이 바뀌었나

`kis_transport`는 정확한 host/두 시세GET/tokenPOST만 허용하고 redirect/proxy/주문·계좌 경로를 거절한다. env는 명시8개 이름만 읽는다. mode600 cache·영구 lock·한 번의 token 발급·명시 간격과0재시도를 적용했다. 인증/전송/업무 실패는 고정 코드만 반환하고 오류 body/keys/token은 DB나 로그로 보내지 않는다. HTTP429·EGW00201은 기존 host cooldown에 연결되어 동일회차11추가 요청과 다음회차 대기 요청이0회이며, 뉴스는 독립적으로 게시된다. 실제 네트워크 테스트는 없었다.

`kis_prices`는 국내6자리와 해외 rsym의 명시 소속을 검사한다. 원본 UTF-8 quote body·바이트SHA/파싱JSON hash·요청기간/조정옵션·정규화 관측·수집시각을 보존한다. 날짜 precision/at=null을 유지하고 별도 검증 calendar close로만 완료·순서를 판단한다. 20개 기대 완료세션, grace3600/maxage345600, 중복/혼합순서/미래/휴장/가격/통화/기준 오류를 검사한다. qualification은 원문을 다시 파싱해 forged normalized source를 차단한다. 기존 technical 함수AST와 실제 자격 한도는 보존했다.

KIS는 Yahoo 모양으로 변환하지 않는다. price_reference는 원래 가격·날짜/출처를 표시하고 연구 계획은 기업행위 비교근거가 불명확해 미산정한다. components에는 그 한국어 사유 한 개만 추가했다. CR011 views/CSS/app/query와 source-time/TTL/first-binding/DBschema/주문/회계/auth/execution/defaultconfigs는 해시불변이다. 새 config예제는 명시 선택용이며 기본 공급자나 실제 운영 설정을 바꾸지 않는다.

## 증거와 구분

Python 고유46개(새KIS16, 기존 가격/연구계획/429/수집30) 통과. 최종 원본바이트16·transport8 재검사를 중복집계하지 않았다. 기존 연구계획10개 안의 readonly/auth HTTP와 schema/불변바인딩/게시중단 보호도 통과했다. 초기 통합 검사에서 발견한 acquisition 파서 별칭 충돌은 수정하고 RSS 회귀까지 확인했다. 실제 renderer는 fresh CR01151개와 KIS2개, 총53개 통과했다. 새 KIS Chrome11case는 문법만 확인했고 실행하지 않았다. 기존 CR01177/실제200%·시각 수용은 operator에게 남긴다. Ubuntu3.12 검증도 operator 영역이다.

후보{len(current)}파일, 기준110 대비{len(changed)}개 변경. manifest `{release['manifest_sha256']}`, archive `{release['archive_sha256']}`. 명시 source-only archive, 적용/rollback 해시 대조 통과. 전체 목록은 [변경목록](artifacts/price-recovery-20260915-01/CHANGED_FILES.json), [최종manifest](artifacts/price-recovery-20260915-01/final-candidate/source-manifest.json), [검증](artifacts/price-recovery-20260915-01/validation-results.json), [실행/운영 확인절차](artifacts/price-recovery-20260915-01/OPERATOR.md)에 있다.

## 남은 운영·제품 한계

- 해외 rsym 실제 소속값과 근거는 operator가 채워야 한다. 공식자료에 없는 코드를 합성해서 운영 config에 넣지 않았다. 실제 token/cache/응답 형식·최신 완료봉·자격/게시 결과는 미검증이다.
- 기업행위 코드/완전성 미확인 때문에 KIS 연구 목표·손절은 unavailable다. 원주가/수정종가 요청 의미는 분리했지만 비교 가능성을 보증하지 않는다. 모르는 코드로 숫자를 만들어 복구 성공이라 하지 않는다.
- 기존 automatic-eod 후속 timestamp 계약은 날짜 KIS 관측을 수용하지 않는다. 기존 판단/성과는 보존하며 새로운 모의성과 완결을 주장하지 않는다. 별도 계약 검토가 필요하다.
- 사용자 제공 CR0119/15 09:16:41KST 배포기록과 이번 미배포 후보는 다르다. Yahoo429/실제추천0 문제, 실제Chrome, KIS 운영접근·추천게시·배포·투자성과는 미완료다. release_ready=false. Native는 실제 시세·운영·계좌·주문·메시지·권한/예산/카운터·예약을 변경하거나 실행하지 않았다.
'''
(W/'PRICE_RECOVERY_REPORT.md').write_text(report)
progress=json.loads((W/'PRICE_RECOVERY_PROGRESS.json').read_text())
progress.update(updated_at=at,last_code_change_at=datetime.fromtimestamp(max((R/p).stat().st_mtime for p in runtime),timezone.utc).isoformat(),
    current_step='C: local implementation, isolated validation and frozen operator handoff complete',
    completed_steps=['A: explicit KIS parser and quote-only transport','B: date/provenance/qualification/publication/read model linkage',
                     'C: related validation, source freeze and exact patch/rollback'],
    blockers=[],operator_pending=validation['remaining_operator_evidence'],test_results={'python_unique':46,'node_unique':53,'browser_executed':False},
    outcomes=outcomes,release_ready=False,checkpoint_path=str((C/'source-manifest.json').relative_to(W)),
    next_one='operator response identity, actual API/Chrome and approved deployment; no Native operations')
write(W/'PRICE_RECOVERY_PROGRESS.json',progress);write(A/'progress-final.json',progress)
for name in ('source-manifest.json','source.tar.gz','CHANGED_FILES.json','patch.diff','rollback.diff','validation-results.json',
             'release-verification.json','OPERATOR.md','provider-doc-evidence.json','fixture-manifest.json'):
    shutil.copy2(A/name,C/name)
shutil.copy2(W/'PRICE_RECOVERY_REPORT.md',C/'IMPLEMENTATION_REPORT.md')
links=[]
for p in (R/'README.md',R/'AGENTS.md',R/'docs/PRD.md',R/'docs/kis-quotes.md',W/'PRICE_RECOVERY_REPORT.md'):
    for ref in re.findall(r'\]\(([^)]+)\)',p.read_text()):
        if '://' in ref or ref.startswith('#'):continue
        assert (p.parent/ref.split('#')[0]).resolve().exists(),(str(p),ref)
        links.append(ref)
write(A/'documentation-checks.json',{'passed':True,'relative_links':len(links),'source_python_compile_passed':True})
assert inventory(C/'source')==current and inventory(B/'source')==baseline
assert all(sha(R/p)==h for p,h in current.items())
refs=['PRICE_RECOVERY_REPORT.md','PRICE_RECOVERY_PROGRESS.json','artifacts/price-recovery-20260915-01/CHANGED_FILES.json',
      'artifacts/price-recovery-20260915-01/validation-results.json','artifacts/price-recovery-20260915-01/final-candidate/source-manifest.json',
      'artifacts/price-recovery-20260915-01/OPERATOR.md']
assert all((W/p).exists() for p in refs)
write(W/'status.json',{'phase':'implementation_complete','summary':'CR012 명시 KIS 국내/미국 일봉·시세전용 transport·원본/날짜/독립자격/게시 연결 구현. 관련 Python46·fresh renderer53 및 source-only patch/rollback 통과. 기업행위 미확인은 목표/손절 미산정. 실제 KIS접근·rsym/응답 확인·Chrome·배포·최신추천/투자성과는 operator 미완료; Yahoo429·주문/계좌/권한/예산/운영 보호 유지.','artifact_refs':refs})
print(json.dumps({k:v for k,v in release.items() if k!='protected_source_hashes'},indent=2))
