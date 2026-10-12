# 운영 쓰기 귀속·보호 요약 추가 보완

같은 사용자 승인 “제안 사항 반영해 줘”의 후속 수정이다. F01–F06 후보는 operator가 recovery-qa-01에 고정했고 통합9·Node44·HTTP10·브라우저29를 통과했다. 기준/후보111개는 기존1실패가 동일하다. 아직 운영에 반영하지 않았고 release_ready=false다. 현재 후보/기존 보고서를 보존하고 아래 두 결함만 보강한다. Native Goal만 제품 작성자다. 운영/SSH/계좌/실제모델 호출/서비스 제어는 하지 않는다.

## 1. 실제 게시를 계속 막는 전역 쓰기 관측의 잘못된 귀속

Operator가 누락됐던 경로 metadata만 Ubuntu에서 직접 확인했다. 원자료나 계좌 자료는 읽지 않았다. 근거: /Users/ivarhem/backups/polestar-pt-daily-publication-20260908/ui-semantics-org-audit/recovery-writer-paths-exact.json. 관측08:40 KST, 대상 cycle2026-09-08T22:15:06Z이다. 새 cycle 자료로 오해하지 않는다.

- market_issue_narrative, 22:19:33–43Z: /tmp/opendart_financials_latest.json
- prediction_market_signal, 22:19:43–49Z: /tmp/upper_limit_backfill_latest.json, state/latest/data_steward_latest.json, static/upper_limit_backfill_latest.json

이 네 경로는 후보가 추가 선언한 narrative scout 두 경로와 다르다. 독립 코드 추적:

- opendart_financial_agent.main:64/69/98 → write_json → opendart_financials. initial-runtime의 해당 artifact updated_at22:19:41.296780Z는 narrative 관측 구간 안이다.
- scripts/run_market_data_freshness_cron.sh:65가 그 생산자, :66이 data_steward를 실행한다.
- data_steward_agent.main:127 → domain_supervisor_lib.emit_supervisor:395 → runtime.write_json_and_static:115–118 → state/latest/data_steward_latest.json.
- 동일 freshness wrapper :139–140이 upper_limit_backfill tmp/static 두 파일을 기록한다.
- narrative/prediction 자체 import·call 경로에는 위 생산자 호출이 확인되지 않았다.
- freshness wrapper와 research wrapper는 서로 다른 lock을 사용하며, research는 --skip-data-refresh로 실행하므로 공존할 수 있다.

현재 runtime_artifact_snapshot은 전역 mtime/size 차이를 current stage에 붙인다. attribution 문구를 바꿔도 core_publication과 pipeline_state는 warning_only의 unexpected_count까지 게시 차단에 사용한다. 따라서 실제 보완이 필요하다. 위 네 건 모두의 PID 귀속이 증명됐다는 뜻은 아니다.

가장 작은 안전한 해결을 구현한다. 실제 child의 미선언 쓰기와 확인된 외부 writer 변경, 귀속 미확인을 구분해야 한다. 실제 쓰기 receipt(회차/PID/정확한경로/변경서명) 검증 또는 관측 구간의 공유 배타 잠금처럼 책임을 보장하는 방법이 필요하다. 기존 wrapper 호출/중첩 잠금/timeout/실행 제외 상태와의 상호작용을 조사해 교착·장기 굶김·무한 재시도를 만들지 않는다. ignore/allowlist 확대, 'warning_only니까 통과', 프로세스가 존재한다는 이유만으로 외부 변경 확정, attribution 설명만 수정하는 방법은 불가하다. 본인 child의 실제 미선언 쓰기는 계속 차단하고 근거 없는 외부 변경도 보류한다. 실제 외부 쓰기·본인 미선언 쓰기·알 수 없는 쓰기의 작고 결정적인 동시성/귀속 검증을 포함한다.

## 2. 상단 '필수 보호 통과'의 잘못된 의미

operator 실제 브라우저 이미지: /Users/ivarhem/backups/polestar-pt-daily-publication-20260908/recovery-qa-01/artifacts/operator-browser/recovery-org.png.
artifacts/recovery/build_ui_fixture.py가 integrity failed/problem6을 actual build_pipeline_state → build_org_brief에 전달했는데 상단 설명에 '필수 보호 통과'가 나온다. static/monitor.js:4091이 result.required_gates를 그 문구로 표시한다. 하단 감독 조직의 failed 수정은 맞지만 상단 의미는 여전히 모순될 수 있다.

필수 단계 검사와 전체 보호(무결성·writer·추천 자격)를 구분한다. required_gates가 전자의 의미라면 문구를 '필수 단계 검사'로 한정하고 무결성 실패/게시 보류를 명확히 함께 보여준다. unknown/자료 없음/부분을 전체 보호 통과로 만들지 않는다. 동일 fixture를 실제 상태 조합과 렌더러로 검증하고 browser 회귀에도 이 조건을 추가한다. 상단의 긴 ISO 시각은 기존 한국어/KST 시각 formatter로 읽기 쉽게 표시하고 원래 정확한 값은 상세에 보존한다. 대규모 UI 개편은 하지 않는다.

## 인계

기존 배포 기준290개를 유지하고 RECOVERY_CHANGED_FILES.json 및 전체후보 source manifest, artifacts/recovery.patch, 보고서/검증 결과를 갱신한다. initial recovery QA와 원래 감사/배포 증거를 지우지 않는다. operator가 재검증할 변경 범위와 실행 명령을 명시한다. 이번에는 이미 통과한 전체 회귀를 반복하기보다 변경에 영향을 받는 쓰기/게시/상태/UI와 보호만 검사하되 새 실패를 숨기지 않는다. 실제 거래 달력/공급자 유효기간 정책 부재는 별도 운영 조건으로 남겨도 되지만, 코드 결함으로 확정된 가짜 writer 차단은 해결해야 한다. 모듈화는 아직 시작하지 않는다.

