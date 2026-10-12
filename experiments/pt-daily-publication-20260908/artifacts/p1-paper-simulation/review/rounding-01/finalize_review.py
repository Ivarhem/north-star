"""Freeze this bounded review; preserve all previous fixed sources and receipts."""
import difflib,hashlib,json,os,re,shutil,subprocess,tarfile
from datetime import datetime,timezone
from pathlib import Path

V=Path(__file__).resolve().parent;A=V.parents[1];W=A.parents[1];R=W/'paper-trader'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def write(p,v):p.write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n')
def inventory(root):return {str(p.relative_to(root)):sha(p) for p in root.rglob('*') if p.is_file()}
at=datetime.now(timezone.utc).isoformat()
old=A/'final-candidate';baseline=A/'baseline';target=V/'final-candidate'
oldhash='536458a2238f4836bee80e883e71a7004dcc401dd224ad5d95e4104677fc9011'
assert sha(old/'source-manifest.json')==oldhash
base=json.loads((old/'source-manifest.json').read_text());initial=json.loads((baseline/'source-manifest.json').read_text())
assert len(base)==81 and len(initial)==70 and inventory(old/'source')==base and inventory(baseline/'source')==initial
old_files=inventory(old)
paths=set(base)|{'tests_terminal/test_paper_rounding.py'}
current={p:sha(R/p) for p in sorted(paths)}
changed={p for p in paths if current[p]!=base.get(p)}
assert changed=={'terminal/paper_risk.py','terminal/paper_execution.py','tests_terminal/test_paper_rounding.py','docs/PRD.md','docs/paper-simulation.md','README.md'}
tests=(V/'p1-tests.log').read_text();node=(V/'node-tests.log').read_text()
assert 'Ran 31 tests' in tests and tests.rstrip().endswith('OK')
assert 'tests 7' in node and 'pass 7' in node and 'fail 0' in node
rounding=json.loads((V/'rounding-probe-after.json').read_text());account=json.loads((V/'accounting-probe-after.json').read_text())
assert rounding['observation']=='unit_contract_satisfied_for_this_fixture' and not rounding['stored_cost_exceeds_cash']
assert account['observation']=='accounting_matches_for_compared_stages' and len(account['comparisons'])==13 and not account['mismatches']
target.mkdir(exist_ok=False)
for p in paths:
    dest=target/'source'/p;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(R/p,dest)
write(target/'source-manifest.json',current)

def diffs(root,manifest,prefix):
    forward=[];reverse=[]
    for p in sorted(paths):
        if manifest.get(p)==current[p]:continue
        before=(root/p).read_text().splitlines(keepends=True) if p in manifest else []
        after=(R/p).read_text().splitlines(keepends=True)
        forward.extend(difflib.unified_diff(before,after,fromfile='a/'+p if p in manifest else '/dev/null',tofile='b/'+p))
        reverse.extend(difflib.unified_diff(after,before,fromfile='a/'+p,tofile='b/'+p if p in manifest else '/dev/null'))
    (target/(prefix+'patch.diff')).write_text(''.join(forward));(target/(prefix+'rollback.diff')).write_text(''.join(reverse))
diffs(old/'source',base,'');diffs(baseline/'source',initial,'cumulative.')
with tarfile.open(target/'source.tar.gz','w:gz') as tar:
    for p in sorted(paths):
        info=tar.gettarinfo(str(R/p),arcname=p);info.uid=info.gid=0;info.uname=info.gname='';info.mtime=0
        with (R/p).open('rb') as f:tar.addfile(info,f)
env=dict(os.environ,TMPDIR=str(V/'tmp'))
for name,root,manifest,prefix in [('review',old/'source',base,''),('cumulative',baseline/'source',initial,'cumulative.')]:
    dest=V/('verify-'+name);shutil.copytree(root,dest)
    for direction,patch,expected in [('forward',prefix+'patch.diff',current),('reverse',prefix+'rollback.diff',manifest)]:
        with (target/patch).open('rb') as stream:
            result=subprocess.run(['patch','-E','-p1'],cwd=dest,stdin=stream,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,env=env)
        (V/(name+'-'+direction+'.log')).write_bytes(result.stdout)
        assert result.returncode==0 and inventory(dest)==expected,(name,direction)
with tarfile.open(target/'source.tar.gz') as tar:
    assert set(tar.getnames())==paths
    assert all(m.isfile() and hashlib.sha256(tar.extractfile(m).read()).hexdigest()==current[m.name] for m in tar.getmembers())
assert inventory(target/'source')==current and all(sha(R/p)==h for p,h in current.items())
prd=(R/'docs/PRD.md').read_text();prior=(old/'source/docs/PRD.md').read_text()
for expression in (r'^\| PT-\d{3} \|',r'^\| S[1-6] \|'):
    assert re.findall(expression+'.*$',prd,re.M)==re.findall(expression+'.*$',prior,re.M)
assert old_files==inventory(old)
release={'at':at,'candidate_count':len(current),'review_baseline_count':len(base),'p1_baseline_count':len(initial),
 'review_forward_and_rollback_exact':True,'cumulative_forward_and_rollback_exact':True,'bundle_exact':True,
 'workspace_matches_candidate':True,'previous_fixed_candidate_all_hashes_unchanged':True,'PRD_PT10_and_S1_S6_unchanged':True,
 'runtime_changed':['terminal/paper_risk.py','terminal/paper_execution.py'],
 'all_other_prior_source_hashes_unchanged':{p:h for p,h in base.items() if p not in changed},
 'candidate_manifest_sha256':sha(target/'source-manifest.json'),'bundle_sha256':sha(target/'source.tar.gz')}
write(V/'release-verification.json',release)
def changes(manifest):return [{'path':p,'operation':'modify' if p in manifest else 'add','baseline_sha256':manifest.get(p),
 'implemented_sha256':current[p],'bytes':(R/p).stat().st_size} for p in sorted(paths) if manifest.get(p)!=current[p]]
manifest={'at':at,'baseline_count':70,'candidate_count':len(current),'application_files':changes(initial),
 'whole_candidate_source_manifest':current,'review_baseline_manifest_sha256':oldhash,'review_application_files':changes(base),
 'review_candidate_path':str(target.relative_to(W)),'candidate_manifest_sha256':release['candidate_manifest_sha256'],
 'source_bundle_sha256':release['bundle_sha256'],'production_deployed':False,'schedules_modified':False,'p2_p3_started':False}
write(W/'P1_CHANGED_FILES.json',manifest);write(V/'changed-files.json',manifest)
validation={'at':at,'review':'pt_investment_agent_p1_rounding_20260909_01','status':'passed',
 'python':{'runtime':'3.14.7','passed':31,'existing_P1':24,'new_rounding':7,'log':'p1-tests.log'},
 'independent_accounting':{'comparisons':13,'mismatches':0,'log':'accounting-probe-after.json','oracle_unchanged':True},
 'operator_rounding_reproduction':rounding,'renderer':{'node':'24.15.0','passed':7,'fresh_fixture':True,'log':'node-tests.log'},
 'before_reproduction':{'log':'before-tests.log','summary':'7 tests; reported failures=4/errors=1 on old runtime, including synthetic service assertion; not evidence of production DB damage'},
 'prior_evidence':{'affected_72':'../../affected-final.log','renderer_7':'../../node-fixed.log','snapshot':'before/validation-results.json','rerun_all_72':False},
 'release_verification':release,'production_deployed':False,'schedules_changed':False,'external_calls':0,'real_orders':0,
 'p2_p3_started':False,'economic_success_verified':False,'limits':['synthetic one currency/asset only','worker did not perform Ubuntu or actual browser review','no production/account/ledger access or history rewrite']}
write(V/'validation-results.json',validation)
top=json.loads((V/'before/validation-results.json').read_text());top['rounding_review']=validation
top['prior_candidate_manifest_sha256']=top['candidate_manifest_sha256'];top['candidate_manifest_sha256']=release['candidate_manifest_sha256']
top['source_bundle_sha256']=release['bundle_sha256'];top['candidate_count']=len(current);top['changed_count']=len(changes(initial))
top['prior_release_verification']=top['release_verification'];top['release_verification']=release
top['latest_candidate_path']=str(target.relative_to(W));write(A/'validation-results.json',top)
report=(V/'before/P1_IMPLEMENTATION_REPORT.md').read_text()
section=f'''# P1 반올림 계약 보완 — 최신 검토

2026-09-09 사용자 `pt_investment_agent_p1_rounding_20260909_01` 범위만 완료했다. 런타임 변경은 paper_risk/paper_execution 두 순수 모듈이며 저장·회계·조회·UI·automatic-eod·운영 설정은 변경하지 않았다. 위험/수량 판단 전에 저장 단가·수수료를 six_decimals_half_up으로 확정하여 동일 금액을 사용한다. 새 회계 정책/반올림 회피/과거 기록 변경은 없다.

원래 독립 재현: 현금1.000004에 3주×0.333335=1.000005로 현금 초과. 수정 후2주, 비용0, 원가0.666670, 현금0.333334이며 순수 회계 assertion이 없다. 실제 합성 서비스에서도 소수 경계 입력의 주문→부분체결→현금/잔량 취소→재조회·재처리가 통과했다. 이 재현은 운영 DB 손상 증거가 아니다.

검증: 기존 P1 24+신규7=31통과, 독립 회계13대조 불일치0, 새 fixture 실제 renderer7통과. 원래72관련검사·renderer7·operator 검증은 보존했고 이번에 전체 반복하지 않았다. 수정 전 실패 로그도 보존했다. 0으로 반올림되는 가격, 비용 half-up 경계/매수·매도/슬리피지, 현금·예약·노출과 안전한 잔량 취소를 확인했다.

최신 후보 `{target.relative_to(W)}`: {len(current)}개, 이전81개에서 {len(changes(base))}개 변경(런타임2/신규검사1/문서3). Manifest `{release['candidate_manifest_sha256']}`. 이전81개 및 원래70개 기준 patch/rollback, 번들/전체source hash 검증 통과. 이전 고정본은 불변이다. [좁은 인계](artifacts/p1-paper-simulation/review/rounding-01/OPERATOR.md), [검사](artifacts/p1-paper-simulation/review/rounding-01/validation-results.json)를 따른다.

운영/서비스/예약/계좌/실주문/시장·모델 호출/메시지/P2/P3를 변경·실행하지 않았다. 새 후보 독립 환경 QA와 운영 반영은 operator 영역이며 합성 손익은 실제 수익이 아니다.

---

아래는 초기 P1 구현 당시의 보고서이며 당시81개 최종 후보·검사 관측은 역사적 증거로 보존한다. 최신 후보는 위 review다.

'''
(W/'P1_IMPLEMENTATION_REPORT.md').write_text(section+report)
progress=json.loads((V/'before/P1_IMPLEMENTATION_PROGRESS.json').read_text())
progress.update(updated_at=at,last_code_change_at=datetime.fromtimestamp(max((R/p).stat().st_mtime for p in ('terminal/paper_risk.py','terminal/paper_execution.py','tests_terminal/test_paper_rounding.py')),timezone.utc).isoformat(),
 phase='implementation_complete',current_one='P1 단일 반올림 결함 수정·31검사·독립13대조·renderer7·새 후보 고정 완료',
 next_one='operator 새 고정 후보 독립 검토; 운영/P2/P3 자동 시작 없음',blockers=[],
 latest_checkpoint_path=str((V/'validation-results.json').relative_to(W)),latest_candidate_path=str(target.relative_to(W)),
 rounding_review={'completed':True,'at':at,'test_results':validation['python'],'accounting_comparisons':13,'renderer_passed':7})
progress['artifact_refs'] += [str((V/'validation-results.json').relative_to(W)),str((target/'source-manifest.json').relative_to(W))]
write(W/'P1_IMPLEMENTATION_PROGRESS.json',progress)
status={'phase':'implementation_complete','summary':'P1 반올림 계약 국소 보완 완료. 저장 단가·수수료와 위험/수량 판정을 일치시켰다. 기존24+신규7=31검사, 독립회계13대조, fresh renderer7 통과. 이전81개 보존·새82개 후보/patch/rollback 검증. 운영·계좌·실주문·외부호출·P2/P3 변경 없음. 합성 손익은 실제 수익 아님.',
 'artifact_refs':['P1_IMPLEMENTATION_PROGRESS.json','P1_IMPLEMENTATION_REPORT.md','P1_CHANGED_FILES.json','paper-trader/docs/PRD.md',str((V/'validation-results.json').relative_to(W)),str((V/'OPERATOR.md').relative_to(W)),str((target/'source-manifest.json').relative_to(W)),str((target/'patch.diff').relative_to(W)),str((target/'source.tar.gz').relative_to(W))]}
assert all((W/p).is_file() for p in status['artifact_refs']);write(W/'status.json',status)
for source,name in [(W/'P1_IMPLEMENTATION_REPORT.md','IMPLEMENTATION_REPORT.md'),(V/'OPERATOR.md','OPERATOR.md'),(V/'validation-results.json','validation-results.json'),(V/'release-verification.json','release-verification.json'),(V/'changed-files.json','changed-files.json')]:shutil.copy2(source,target/name)
assert old_files==inventory(old) and all(sha(R/p)==h for p,h in current.items())
print(json.dumps({'status':'passed','candidate_count':len(current),'changes_from81':len(changes(base)),'manifest_sha256':release['candidate_manifest_sha256']},indent=2))
