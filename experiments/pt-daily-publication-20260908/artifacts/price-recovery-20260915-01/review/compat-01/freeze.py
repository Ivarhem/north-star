"""CR012 compat source-only freeze; never enumerate application runtime state."""
from pathlib import Path
from datetime import datetime,timezone
import difflib,hashlib,json,os,re,shutil,subprocess,tarfile

A=Path(__file__).resolve().parent
W=A.parents[3];R=W/'paper-trader';C=A/'final-candidate'
B=W/'artifacts/price-recovery-20260915-01/final-candidate'
P=W/'artifacts/recommendation-visibility-20260914-01/final-candidate'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def write(p,data):p.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
def inventory(root):return {str(p.relative_to(root)):sha(p) for p in sorted(root.rglob('*')) if p.is_file()}
def load(p):return json.loads(p.read_text())
baseline=load(B/'source-manifest.json');prod=load(P/'source-manifest.json')
assert len(baseline)==121 and sha(B/'source-manifest.json')=='060b239d407cdd34eae717b4803c8f236168bab8429d2c1430bdd5f2baee62d3'
assert sha(B/'source.tar.gz')=='1359d8a67a2a226f50a590c6a372593ea195792724958fffa68a4e8cc49da23e'
assert inventory(B/'source')==baseline
assert len(prod)==110 and sha(P/'source-manifest.json')=='5038703afb0b05019c2de3f15c91c110fbee2a17adaa81058967df9dae788462'
assert inventory(P/'source')==prod
add={'terminal/kis_credentials.py','tests_terminal/test_kis_compat.py','docs/task-specs/2026-09-15-kis-compat.md',
     'docs/kis-rsym-observations.json','configs/kis-runtime.example.json'}
current={p:sha(R/p) for p in sorted(set(baseline)|add)}
runtime={'terminal/kis_credentials.py','terminal/kis_transport.py','terminal/kis_prices.py','terminal/acquisition.py'}
assert {p for p in current if p.startswith('terminal/') and current[p]!=baseline.get(p)}==runtime
protected={p:h for p,h in baseline.items() if (p.startswith('terminal/') and p not in runtime) or
           (p.startswith('configs/') and p!='configs/kis-eod.example.json')}
assert all(current[p]==h for p,h in protected.items())
ui={p:h for p,h in baseline.items() if p.startswith('terminal/assets/') or
    p in ('tests_terminal/browser.mjs','tests_terminal/build_kis_fixture.py','tests_terminal/test_kis_ui.mjs')}
assert all(current[p]==h for p,h in ui.items())
for p in current:
    if p.endswith('.py') and current[p]!=baseline.get(p):compile((R/p).read_text(),p,'exec')
    if p.endswith('.json') and current[p]!=baseline.get(p):load(R/p)
runtime_example=load(R/'configs/kis-runtime.example.json')
assert set(runtime_example)=={'KIS_ENABLE_READONLY','KIS_BASE_URL','KIS_TOKEN_CACHE_MODE','KIS_TOKEN_CACHE',
                              'KIS_CREDENTIAL_ENV_FILE','KIS_MIN_REQUEST_INTERVAL_SECONDS','KIS_HTTP_GET_RETRIES'}
assert runtime_example['KIS_TOKEN_CACHE_MODE']=='legacy_readonly'
assert runtime_example['KIS_ENABLE_READONLY']=='true' and runtime_example['KIS_HTTP_GET_RETRIES']=='0'
cases=set()
for name,count in [('python-final.log',25),('python-legacy-integration.log',1)]:
    log=(A/name).read_text();assert f'Ran {count} test' in log and log.rstrip().endswith('OK')
    cases.update(re.findall(r'^(test_\S+ \([^)]+\)) \.\.\. ',log,re.M))
assert len(cases)==26
previous=A.parents[1]
for name,count in [('node-cr011.log',51),('node-kis-final.log',2)]:
    log=(previous/name).read_text();assert f'pass {count}' in log and 'fail 0' in log
# Only declared frozen sources: no traversal of R/state, databases or credentials.
C.mkdir(exist_ok=False)
for p in current:
    assert not p.endswith(('.env','.db','.sqlite','.sqlite3')) and not p.startswith(('state/','credentials/','.secrets/'))
    target=C/'source'/p;target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(R/p,target)
write(A/'source-manifest.json',current);write(A/'baseline-manifest.json',baseline)
with tarfile.open(A/'source.tar.gz','w:gz') as tar:
    for p in current:
        info=tar.gettarinfo(str(R/p),arcname=p);info.uid=info.gid=0;info.uname=info.gname='';info.mtime=0
        with (R/p).open('rb') as f:tar.addfile(info,f)
with tarfile.open(A/'source.tar.gz') as tar:
    assert set(tar.getnames())==set(current)
    assert all(m.isfile() and hashlib.sha256(tar.extractfile(m).read()).hexdigest()==current[m.name] for m in tar.getmembers())
tmp=A/'tmp';tmp.mkdir(exist_ok=True)
def diff_bundle(old,oldroot,prefix):
    forward=[];reverse=[];changes=[]
    for p in sorted(set(current)|set(old)):
        if current.get(p)==old.get(p):continue
        before=(oldroot/p).read_text().splitlines(keepends=True) if p in old else []
        after=(R/p).read_text().splitlines(keepends=True) if p in current else []
        forward.extend(difflib.unified_diff(before,after,fromfile='a/'+p if p in old else '/dev/null',tofile='b/'+p if p in current else '/dev/null'))
        reverse.extend(difflib.unified_diff(after,before,fromfile='a/'+p if p in current else '/dev/null',tofile='b/'+p if p in old else '/dev/null'))
        changes.append({'path':p,'operation':'modify' if p in old and p in current else 'add' if p in current else 'delete',
                        'baseline_sha256':old.get(p),'implemented_sha256':current.get(p),'bytes':(R/p).stat().st_size if p in current else 0})
    (A/(prefix+'patch.diff')).write_text(''.join(forward));(A/(prefix+'rollback.diff')).write_text(''.join(reverse))
    target=A/(prefix+'verify-patch');shutil.copytree(oldroot,target)
    for name,expected in [(prefix+'patch.diff',current),(prefix+'rollback.diff',old)]:
        with (A/name).open('rb') as f:
            result=subprocess.run(['patch','-E','-p1'],cwd=target,stdin=f,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,env=dict(os.environ,TMPDIR=str(tmp)))
        (A/(name+'.log')).write_bytes(result.stdout)
        assert result.returncode==0 and inventory(target)==expected,name
    return {'baseline_source':str(oldroot.relative_to(W)),'baseline_source_count':len(old),'application_files':changes,
            'whole_candidate_source_manifest':current,'patch_exact':True,'rollback_exact':True}
changes=diff_bundle(baseline,B/'source','');production_changes=diff_bundle(prod,P/'source','production-')
write(A/'CHANGED_FILES.json',changes);write(A/'PRODUCTION_CHANGED_FILES.json',production_changes)
at=datetime.now(timezone.utc).isoformat()
release={'at':at,'source_count':len(current),'changed_count':len(changes['application_files']),
    'production_changed_count':len(production_changes['application_files']),
    'manifest_sha256':sha(A/'source-manifest.json'),'archive_sha256':sha(A/'source.tar.gz'),
    'baseline_121_preserved':True,'baseline_110_preserved':True,'archive_source_only':True,
    'incremental_and_cumulative_patch_rollback_exact':True,'protected_source_hashes':protected,'unchanged_ui_hashes':ui,
    'release_ready':False}
write(A/'release-verification.json',release)
outcomes={'native_implementation_complete':True,'isolated_validation_complete':True,'native_market_calls':0,
    'operator_existing_kis_probe_success':True,'operator_probe_gets':9,'operator_probe_token_posts':0,
    'this_candidate_operator_python312_verified':False,'this_candidate_deployed':False,
    'actual_recommendation_publication_recovered':False,'actual_browser_acceptance':False,
    'yahoo429_recovered':False,'research_kis_levels_available':False,'investment_performance_verified':False}
validation={'at':at,'status':'native_complete_operator_pending','python':{'runtime':'3.14.7','unique_passed':26,
    'cases':sorted(cases),'final_logs':['python-final.log','python-legacy-integration.log'],
    'superseded_logs':['python-first.log','python-integration-final.log'],
    'initial_failures':'old null rsym expectation after operator mapping; new integration assertion addressed source.provider as price_reference.provider. Both corrected without runtime weakening.',
    'previous_46_not_recounted':True},
    'node':{'executed_this_review':False,'previous_passed_reused':53,'source_hashes_unchanged':ui,
        'previous_logs':['../../node-cr011.log','../../node-kis-final.log']},
    'browser':{'executed':False,'operator_harness':'tests_terminal/browser.mjs --kis-only','unchanged':True,'cases':11},
    'acceptance':{'legacy_readonly_reuse_no_post_no_write':True,'strict_private_file_and_finite_expiry':True,
       'credential_allowlist_no_environment_or_secret_storage':True,'readonly_false_wins':True,
       'managed_explicit_mode_regression':True,'request_grace_boundary_provenance_and_separate_stale_gate':True,
       'tampered_request_rejected_old_source_not_rewritten':True,'credential_to_collect_publish_reread':True,
       'twelve_shipped_instruments_with_observed_rsym_and_synthetic_quotes':True,'auth_rate_cooldown_no_refresh':True},
    'operator_evidence':load(A/'operator-evidence.json'),'release':release,'outcomes':outcomes}
write(A/'validation-results.json',validation)
report=f'''# CR012 compat-01 · 로컬 구현 완료

기존cache 읽기전용·시세 credential 참조·요청 snapshot 시각 보완을 완료했다. 관련 Python26개 통과와121/110 두 기준의 source-only patch/rollback exact 대조를 수행했다. 실제 KIS 접속은 제공된 operator9GET·tokenPOST0 성공 근거가 있으며, 이번 후보의 운영 연결·추천 게시·Chrome/배포·투자성과는 별도 미완료다.

## 최소 변경과 검증

- kis_credentials는 owner/mode600/regular/nosymlink/크기·변경 검증을 하는 읽기 경계다. simple KEY=VALUE/quoted만 파싱해 시세 허용키를 취하고 계좌/주문키를 폐기한다. shell/확장/환경주입·원본수정은 없다. 명시false/0가 true/1보다 우선한다.
- kis_transport의 legacy_readonly는 access_token/expires_at_epoch/issued_at cache를 검증해 읽기만 한다. finite expiry가 현재+60초보다 커야 한다. 없음/만료/불명확에서tokenPOST0, envtoken우회0, cache/lock생성0이다. watcher의발급조율을 보장하지 않으며 cache에없는base_url·issued_at형식을 발명하지 않는다. managed는 별도명시옵션이다.
- acquisition/kis_prices는 실제 사용한 request object/request_at을 그대로 파싱에 넘긴다. grace경계 전 요청/후 수집에서도 raw.request와source_ref는 실제URL을 유지한다. 현재평가에서는전일봉을not_latest_completed_session으로보류한다. 미래/변조요청을거절하고기존source에시각을사후삽입하지않는다.
- 운영예제는 비밀아닌옵션과기존cache/credential경로참조만 담는다. US8 rsym은 제공된9/15관측과원본receipt hash를 명시 연결했다. 실제가격body/secret는받거나복사하지않았다. 통화는contract-derived이며provider echo로표현하지않는다.

관련26개는 새호환10+기존KIS16이다. legacycredential→수집→추천게시→조회와GET1/POST0·secret저장없음/원본불변을확인했다. 최초25 통과로그와추가1 최종통과의합집합을집계한다. 초기설정검사의null기대와새통합test의provider필드위치오류는교정해초기로그도보존했다. 실제runtime결함을검사기대완화로숨긴것이아니다.

UI assets·builder·browser/renderer가첫121후보와hash동일이라기존53renderer를재사용했다. source시간/TTL/달력/qualification/20세션·2R/first-binding/주문/회계/DBschema/readonly/auth/429코드는이번변경없음으로확인했다. 불필요한전수회귀·Chrome/설치는수행하지않았다.

## 고정 인계

{len(current)}파일, 바로전121대비{len(changes['application_files'])}개변경, 운영110대비누적{len(production_changes['application_files'])}개변경.
manifest `{release['manifest_sha256']}`, archive `{release['archive_sha256']}`.
[최종인계](artifacts/price-recovery-20260915-01/review/compat-01/OPERATOR.md) · [검증](artifacts/price-recovery-20260915-01/review/compat-01/validation-results.json) · [변경목록](artifacts/price-recovery-20260915-01/review/compat-01/CHANGED_FILES.json) · [운영누적변경](artifacts/price-recovery-20260915-01/review/compat-01/PRODUCTION_CHANGED_FILES.json).
[최초보고서보존](artifacts/price-recovery-20260915-01/review/compat-01/PRICE_RECOVERY_REPORT.md).
cache/credential/DB/state·운영원문은 archive대상이 아니다. 저장된게시/판단/성과는삭제하거나재해석하지않는다.

## 운영 한계

operator기존접속성공은확인된사실이다. 다만새후보의Ubuntu3.12/시세reference연결·20완료세션자격·실제추천게시·운영배포/Chrome수용은operator가확인한다. 원래Yahoo429가풀렸다고주장하지않는다. KIS기업행위비교unknown은연구목표/손절미산정이며, KIS날짜를기존automatic-eod timestamp후속성과로승격하지않는다. 실제투자수익미검증, release_ready=false. Native는실제credentials/cache/API·서비스/예약/계좌/주문/메시지·권한/예산/카운터에접근하거나변경하지않았다.
'''
(W/'PRICE_RECOVERY_REPORT.md').write_text(report)
progress=load(W/'PRICE_RECOVERY_PROGRESS.json')
progress.update(updated_at=at,last_code_change_at=datetime.fromtimestamp(max((R/p).stat().st_mtime for p in runtime),timezone.utc).isoformat(),
 current_step='compat-01: local implementation, related validation and frozen operator handoff complete',
 completed_steps=['121-source baseline/evidence preserved','operator GET9/tokenPOST0 and observed US8 mapped',
 'legacy readonly cache and credential reference implemented','exact request provenance and separate validity preserved',
 '26 related Python checks passed; unchanged renderer53 reused','126-source handoff and both baseline patch/rollback verified'],
 blockers=[],test_results={'compat_python_unique':26,'previous_python_unique':46,'unchanged_renderer_reused':53,'browser_executed':False},
 outcomes=outcomes,checkpoint_path=str((C/'source-manifest.json').relative_to(W)),next_one='operator fixed-candidate Python3.12/connection/qualification/publication and approved deployment acceptance',release_ready=False)
write(W/'PRICE_RECOVERY_PROGRESS.json',progress);write(A/'progress-final.json',progress)
for name in ('source-manifest.json','source.tar.gz','CHANGED_FILES.json','PRODUCTION_CHANGED_FILES.json','patch.diff','rollback.diff',
             'production-patch.diff','production-rollback.diff','validation-results.json','release-verification.json','OPERATOR.md','operator-evidence.json'):
    shutil.copy2(A/name,C/name)
shutil.copy2(W/'PRICE_RECOVERY_REPORT.md',C/'IMPLEMENTATION_REPORT.md')
# Reviewable checks stay separate from product/source manifest.
links=[]
for p in (R/'README.md',R/'AGENTS.md',R/'docs/PRD.md',R/'docs/kis-quotes.md',W/'PRICE_RECOVERY_REPORT.md',A/'OPERATOR.md'):
    for ref in re.findall(r'\]\(([^)]+)\)',p.read_text()):
        if '://' in ref or ref.startswith('#'):continue
        assert (p.parent/ref.split('#')[0]).resolve().exists(),(str(p),ref)
        links.append(ref)
write(A/'documentation-checks.json',{'passed':True,'relative_links':len(links),'changed_python_compile':True,'changed_json_valid':True,
 'runtime_example_secret_free_keys':sorted(runtime_example)})
assert inventory(C/'source')==current and inventory(B/'source')==baseline and inventory(P/'source')==prod
assert all(sha(R/p)==h for p,h in current.items())
refs=['PRICE_RECOVERY_REPORT.md','PRICE_RECOVERY_PROGRESS.json',
 'artifacts/price-recovery-20260915-01/review/compat-01/OPERATOR.md',
 'artifacts/price-recovery-20260915-01/review/compat-01/validation-results.json',
 'artifacts/price-recovery-20260915-01/review/compat-01/final-candidate/source-manifest.json']
assert all((W/p).exists() for p in refs)
write(W/'status.json',{'phase':'implementation_complete','summary':'CR012 호환 구현·관련Python26 통과·UI53 기존해시검증재사용·126소스 및121/110기준 patch/rollback 고정. legacy cache 읽기전용/POST0·시세credential 허용키·요청시각 보존. 제공된operator9GET 성공과 구분해 새후보배포/실추천게시/Chrome/투자성과는 미완료. 운영·자격·TTL·429·주문/회계·권한/예산 보호 유지.','artifact_refs':refs})
print(json.dumps({k:v for k,v in release.items() if k not in ('protected_source_hashes','unchanged_ui_hashes')},indent=2))

