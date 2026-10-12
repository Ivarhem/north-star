"""Verify source/QA evidence and update only authorized recovery handoff files."""
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
WORK=Path(__file__).resolve().parents[2];OUT=Path(__file__).parent
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
read=lambda p:json.loads(p.read_text())
def write(path,data):path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
delta=read(OUT/'delta-manifest.json');manifest=read(WORK/'RECOVERY_CHANGED_FILES.json')
fresh=read(OUT/'fresh-01/fresh-run.json')
assert fresh['source_manifest']==manifest['source_manifest']
assert all(sha(WORK/'paper-trader'/p)==h for p,h in manifest['source_manifest'].items())
assert fresh['status']=='passed' and fresh['node_runs']==1
log=(OUT/'fresh-01/node-ui.log').read_text()
assert 'tests 47' in log and 'pass 47' in log and 'fail 0' in log and 'skipped 0' in log
assert all(sha(OUT/'before'/p)==h for p,h in delta['prior_files_sha256'].items())
browser=read(OUT/'q02-evidence/artifacts/operator-browser/browser-report.json')
assert browser['status']=='passed' and len(browser['checks'])==31
qa=read(OUT/'q02-evidence/artifacts/operator-qa-result.json')
result={'schema':'paper_trader.generated_fixture_alignment.v1',
        'review':'pt_recovery_generated_fixture_alignment_20260909_01',
        'sealed_at':datetime.now(timezone.utc).isoformat(),'local_status':'passed','release_ready':False,
        'source_delta':delta,'package':read(WORK/'artifacts/recovery/package-verification.json'),
        'fresh_run':'artifacts/generated-fixture-review/fresh-01/fresh-run.json',
        'fresh_run_sha256':sha(OUT/'fresh-01/fresh-run.json'),
        'node':{'passed':47,'failed':0,'skipped':0,'runs':1,'log_sha256':sha(OUT/'fresh-01/node-ui.log')},
        'fixture_generation':fresh['checks'][:4],'fixture_hashes':fresh['fixture_hashes'],
        'runtime_changed':False,'source_files_changed':1,'source_files_unchanged':297,
        'assertions':['MFI84 and CMF-0.15 exact technical counterevidence retained in collapsed card',
                      'no news-direction conflict in card or recommendation/gainer opposing_evidence',
                      'linked records retain explicit source/price-time review limitation'],
        'positive_price_control':'Unchanged test_article_publication.py:66; unverified price hidden, valid explicit price shown, expired price hidden. Q02 article8 passed; not redundantly rerun.',
        'q02_operator_result':qa,'q02_browser':{'status':browser['status'],'checks':31,'rerun_this_review':False},
        'known_111_failure':{'source':'Q02 actual baseline/candidate checks','same_single_failure':'test_trade_gate_never_promotes_committee_support','rerun_this_review':False},
        'prior_local_evidence':'artifacts/generated-fixture-review/before/artifacts/recovery/validation-results.json',
        'prior_36_limitation':'Used old preserved fixtures and missed the current generated contract mismatch. This review regenerates all fixtures in a new checkout.',
        'packaging_correction':'Expected cumulative36 corrected to37 because this previously unchanged baseline test file is now modified; apply/reverse hashes pass.',
        'operation':{'production_modified':False,'external_model_calls':0,'browser_rerun':False,
                     'deployment':'not_performed','natural_nonempty_valid_article_publication':'not_observed',
                     'final_operator_seal':'pending; verify reported-vs-observed Q02 manifest metadata hash',
                     'modularization':'not_started','economic_success':'not_claimed'}}
write(OUT/'results.json',result);write(WORK/'artifacts/recovery/validation-results.json',result)

header='''# 再생성 fixture 정합성 보완 — 최신 후보

Q02의 신규 Node1건 실패를 현재 표시 계약에 맞춰 수정했다. 제품 runtime은 그대로이며
테스트1개에서 MFI/CMF 반대근거 양성 검사와 뉴스 방향 비전파 부정 검사를 강화했다.
새 격리 checkout에서 smoke/ui/article/org fixture를 재생성하고 전체 Node47을 한 번
실행해 47통과/0실패를 확인했다. 기존 artifact로 통과시키지 않았다.

원래 운영290개 기준 후보298개, 누적37개 변경이다. Q02 대비 테스트1개 외297개 소스는
hash 불변이다. [상세 결과](artifacts/generated-fixture-review/IMPLEMENTATION.md),
[최신 재생성 명령·인계](artifacts/generated-fixture-review/OPERATOR.md),
[검증 JSON](artifacts/generated-fixture-review/results.json)을 따른다.

Q02의 browser31/기타 검사와 기존111 동일1실패는 별도 증거로 보존했다. 최종 operator
동결/시각 검토·배포·자연 유효 기사 게시 확인은 미완료다. Q02 receipt와 실제 제공
manifest bytes hash의 차이는 기록했고 실제298개 source는 대조해 일치했다.
모듈화 미착수. 아래 내용은 이전 후보 기록이며 현재 수치/절차는 위 링크가 기준이다.

---

'''.replace('再생성','재생성')
(WORK/'RECOVERY_IMPLEMENTATION_REPORT.md').write_text(header+(OUT/'before/RECOVERY_IMPLEMENTATION_REPORT.md').read_text())
(WORK/'README.md').write_text(header+(OUT/'before/README.md').read_text())
(WORK/'artifacts/recovery/OPERATOR.md').write_text('''# 최신: 재생성 fixture 정합성 보완

[최신 실행·최종 동결 인계](../generated-fixture-review/OPERATOR.md)를 따른다.
새 격리 fixture의 Node47/47 통과, Q02 대비 테스트1개만 변경, 나머지297개 소스 불변이다.
누적298개 후보/37개 변경 patch는 원래 운영290개 기준이다. 이전36개 patch를 중복 적용하지 않는다.
기사 정책/추가 런타임 파일/백업·역적용·자연 관측은 위 최신 절차에서 원래 절차로 연결한다.
기존 OPERATOR 원문은 `../generated-fixture-review/before/artifacts/recovery/OPERATOR.md`에 보존했다.
''')
progress=read(OUT/'before/RECOVERY_PROGRESS.json')
progress.update(phase='implementation_complete',updated_at=result['sealed_at'],review=result['review'],
    summary='재생성 fixture 정합성 보완 완료. runtime 불변, 테스트1개 강화. 새 smoke/ui/article/org 생성 후 Node47/47 한 번 통과. 누적290기준37개 변경·후보298개 patch 검증. 최종 operator 동결/배포/자연 관측 대기.',
    validation={'node_fresh_passed':47,'node_fresh_failed':0,'node_runs':1,
                'runtime_source_unchanged':True,'prior_q02':'publication9/writer10/article8/HTTP10/browser31 통과; Node46/47 신규1불일치를 이번에 수정',
                'known_111_failure':'Q02 기준/후보 정확히 동일1실패; 이번 재실행 없음',
                'broad_python_browser_rerun':False,'patch_apply_reverse':'passed'},
    current_review={'product_source_delta':['tests/test_investment_evidence_ui.mjs'],'other_source_hashes_unchanged':297,
                   'cumulative_changed_files':37,'candidate_files':298},
    previous_review_evidence='artifacts/generated-fixture-review/before/RECOVERY_PROGRESS.json')
progress['artifact_refs']=['RECOVERY_IMPLEMENTATION_REPORT.md','RECOVERY_CHANGED_FILES.json','artifacts/recovery.patch',
    'artifacts/recovery/validation-results.json','artifacts/generated-fixture-review/IMPLEMENTATION.md',
    'artifacts/generated-fixture-review/OPERATOR.md','artifacts/generated-fixture-review/delta-manifest.json']
progress['operations']['independent_qa']='Q02 evidence preserved; final operator seal and visual review pending'
progress['completed']=[s.replace('기준290/후보298 누적36개','기준290/후보298 누적37개') for s in progress['completed']]
progress['remaining_problems'][1]='Q02 검사·browser31 통과 증거 보존; 최종 manifest 동결 확인/시각 검토/배포는 operator 대기'
progress['completed'].append('Q02 stale Node expectation replaced by explicit positive/negative assertions; all fixtures regenerated and Node47 passed once')
write(WORK/'RECOVERY_PROGRESS.json',progress)
status={'phase':'implementation_complete','summary':progress['summary'],'artifact_refs':['README.md','RECOVERY_PROGRESS.json',*progress['artifact_refs']]}
assert all((WORK/p).is_file() for p in status['artifact_refs'])
write(WORK/'status.json',status)
print('PASS: fresh Node47, Q02/source archives,297 unchanged, reports/status updated')
