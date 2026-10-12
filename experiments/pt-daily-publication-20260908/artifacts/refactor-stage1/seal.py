"""Seal local stage1 evidence and maintenance handoff; no operational changes."""
import hashlib,json,re
from pathlib import Path
from datetime import datetime,timezone
W=Path(__file__).resolve().parents[2];O=Path(__file__).parent
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
read=lambda p:json.loads(p.read_text())
def write(path,data):path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
m=read(W/'REFACTOR_STAGE1_CHANGED_FILES.json')
assert all(sha(W/'paper-trader'/p)==h for p,h in m['source_manifest'].items())
assert len(m['unchanged_baseline_files'])==293
counts={'affected-tests.log':56,'lifecycle-seal.log':17,'probe-cleanup-test.log':1,'policy-seal-test.log':1}
unique=set()
for name,count in counts.items():
    text=(O/name).read_text();assert re.search(r'Ran '+str(count)+r' tests?\b',text) and text.rstrip().endswith('OK'),name
    unique.update(re.findall(r'^(test_\w+) \(([^)]+)\)',text,re.M))
assert len(unique)==62,len(unique)
result={'schema':'paper_trader.refactor_stage1_validation.v1','at':datetime.now(timezone.utc).isoformat(),
 'local_implementation':'complete','release_ready':False,'scope':'research batch execution management only',
 'environment':{'python':'3.14.7 supplied Mac QA','processes':'actual synthetic child/grandchild; synthetic metadata provider',
                'real_os_metadata':'blocked by sandbox; not bypassed','ubuntu_python312':'operator_pending'},
 'tests':{name:{'passed':count,'sha256':sha(O/name)} for name,count in counts.items()},
 'unique_passed':62,'note':'56 affected plus 5 added lifecycle cases and one metadata-probe cleanup case; reruns overlap.',
 'shell_syntax':'both shim and private worker passed bash -n',
 'package':m['verification'],'manifest_sha256':sha(W/'REFACTOR_STAGE1_CHANGED_FILES.json'),
 'baseline_files':298,'candidate_files':302,'changed_files':9,'unchanged_files':293,
 'preserved_evidence_hashes':m['preserved_evidence_hashes'],
 'blockers':[{'scope':'actual OS metadata/Linux subreaper independent QA',
              'command':['ps','-axo','pid=,ppid=,lstart=,stat='],
              'observed_error':"PermissionError: [Errno 1] Operation not permitted: 'ps'",
              'handling':'No bypass. Default runtime fails closed before research child; local tests inject synthetic PID metadata and verify actual signaling/termination/flock.',
              'operator_command':'PT_TEST_REAL_PROCESS_METADATA=1 PYTHONPATH=paper-trader:paper-trader/tests <existing-qa-python3.12> -m unittest -v test_research_execution'}],
 'acceptance':{'all_known_research_entries':'guarded; shell/main/private worker tested; supplied Mac remote route terminates at same guard',
               'paused_unknown_no_research_child':'passed','legacy_lock_collision_and_inode':'passed',
               'term_int_timeout_child_grandchild_cleanup':'passed with synthetic metadata and actual OS processes',
               'reentry_after_cleanup_and_last_success':'passed','argument_environment_semantics':'passed',
               'analysis_stage_writer_body':'unchanged AST except additive batch_execution_id',
               'actual_os_attribution_backend':'operator_pending'},
 'operations':{'source_reference':'references/REFACTOR_MAINTENANCE_EVIDENCE.json','source_checked_at':'2026-09-09T03:23:38.848426+00:00',
               'native_operational_reads_or_changes':False,'schedules_reactivated':False,'stage1_deployed':False,
               'natural_publication_accepted':False,'other_bundles_started':False,'economic_success':'not_claimed'},
 'known_111_failure':'supplied deployed baseline/candidate same one test_trade_gate_never_promotes_committee_support; not rerun',
 'resource_measurement':{'production_overhead':None,'reason':'No operating batch or OS metadata backend execution; isolated fixture tests only','external_model_calls':0}}
write(O/'validation-results.json',result)
progress={'phase':'implementation_complete','current_bundle':1,'summary':'연구 배치 실행 관리 모듈·호환 진입점 로컬 완료. 고유62검사와 분석 본문 불변/patch 검증 통과. 실제 OS 귀속·Linux subreaper QA는 sandbox 제한으로 operator 대기. 운영 중지 유지, 다음 묶음 미착수.',
 'completed_substeps':['새298개 baseline 대조','공통 paused/unknown 정책 및 모든 연구 진입 guard','기존 flock 상속·background 위임·전체 timeout','SIGTERM/SIGINT·별도 세션 grandchild 정리 및 종료 이후 receipt','분석/단계/writer 본문 보존·진단 consumer 연결','합성 프로세스와 영향 회귀·최소 patch 인계'],
 'next_one':'operator 묶음1 독립 검토/실제 OS metadata 검사 뒤 묶음2 수집·갱신/이슈 맥락 진입점 조사; 이번에는 착수하지 않음',
 'blockers':result['blockers'],'operations':result['operations'],'validation':{'unique_passed':62,'candidate_files':302,'changed_files':9,'operator_backend_pending':True},
 'artifact_refs':['REFACTOR_ROADMAP.md','REFACTOR_STAGE1_REPORT.md','REFACTOR_STAGE1_CHANGED_FILES.json','artifacts/refactor-stage1/patch.diff','artifacts/refactor-stage1/validation-results.json','artifacts/refactor-stage1/OPERATOR.md']}
write(W/'REFACTOR_PROGRESS.json',progress)
readme=W/'README.md';saved=O/'README-before.md'
if not saved.exists():saved.write_bytes(readme.read_bytes())
readme.write_text('''# 유지보수 중 실행 관리 리팩토링 — 묶음1

제공 operator receipt상 복구298개는 2026-09-09 12:09 KST 배포됐고, 12:23 KST
주요 배치·예약의 중지가 확인됐다. Native는 운영을 재조회/재활성화하지 않았다.
자연 게시 성공을 기다리는 이전 순서는 전체 이관 후 통합/제한 재개 단계로 옮겼다.

이번에는 연구 실행 관리만 추출했다. 공통 정책은 명시적인 paused이며 shell/직접main/
private worker를 같은 guard에 연결했다. 분석·기사·추천·writer·게시 코드는 유지한다.
[묶음1 보고서](REFACTOR_STAGE1_REPORT.md), [로드맵](REFACTOR_ROADMAP.md),
[실행 가능한 격리 검사·operator 인계](artifacts/refactor-stage1/OPERATOR.md)를 따른다.
고유62개 검사 통과, 새298기준9개 변경/후보302개 patch의 적용·역적용 hash 검증 완료.

worker의 ps sandbox 차단은 우회하지 않았다. 실제 synthetic 프로세스는 검증했지만
실제 OS metadata/Linux subreaper는 operator Python3.12 검증 전이다. 배치 재활성화와
2번 이후 묶음은 시작하지 않았다. 아래는 이전 구현/검증 시점의 기록이다.

---

'''+saved.read_text())
status={'phase':'implementation_complete','summary':progress['summary'],'artifact_refs':['README.md','REFACTOR_PROGRESS.json',*progress['artifact_refs']]}
assert all((W/p).is_file() for p in status['artifact_refs'])
assert all(sha(W/p)==h for p,h in m['preserved_evidence_hashes'].items())
write(W/'status.json',status)
print('PASS: unique62, baseline298/candidate302, changed9, protected evidence preserved, maintenance handoff complete')
