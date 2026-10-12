# 미수행 운영 관측 절차

UI operator 검증은 직전 동결 후보에서 실제 수행되었고 15/28 통과, 13/28 실패다.
현재 수정 후보의 재검증과 배포는 미수행이다. 보존본은
`artifacts/ui-review-01/operator-browser-after/`, 수정 근거는
UI_BROWSER_CORRECTION_REPORT.md를 참조한다. 원래 baseline의 `--baseline` 통과는
새 UI 기준 합격이 아니다. 아래 운영 관측 미수행 상태와 로컬 UI 관측을 구분한다.

이 문서는 다음 확인 순서다. 이번 Goal의 실제 운영 관측/배포/자연 실행 receipt는 없다.
이전 단계의 사실은 `references/PHASE1_OPERATOR_RESULT.json`에 한정한다. 그 receipt에
첫 단계 배포 후 전체 자연 pipeline 관측이 없었다는 제한도 그대로 유지한다.

## 적용 전/후 읽기 전용 확인

- operator가 실제 host/account/service root를 확인한다. 현재 서비스 PID/배포 hash,
  활성 writer/lock 소유자, 실제 crontab/systemd timer와 시간대/설정 조건을 조회한다.
  문서에 적힌 20:05 같은 계획시각을 현재 일정이나 실제 실행으로 대체하지 않는다.
- 운영 application hash를 SOURCE_BASELINE/CHANGED_FILES와 비교하고 DEPLOYMENT.md의
  파일·SQLite backup과 rollback 준비를 먼저 수행한다. 계좌/credentials 조회는 필요하지 않다.
- 격리 Python 3.12에서 README 명령을 실행한다. Mac 3.14 실행/3.12 grammar pass를
  실제 3.12 runtime pass로 간주하지 않는다. 로컬 TestClient auth fixture와 운영 auth도 구분한다.
- 기존 URL에서 unauthenticated 거부/로그인 redirect, 권한 있는 operator의 evidence
  scope/history, pipeline compact/full state version, 정적 JS의 실제 응답 hash/cache key를 확인한다.
- UI 후속 실제 브라우저 QA는 README의 `browser_ui_priority.mjs` 전후 명령으로 수행한다.
  먼저 smoke와 rich fixture를 생성하고 EVIDENCE_CHROME/출력/소스 경로를 확인한다.
  native worker는 지정 Chromium 시작을 시도했지만 sandbox SIGTRAP으로 렌더 전에 종료됐다.
  `artifacts/ui-browser-probe/browser-report.json`에 실제 stderr가 있다. DOM 모형 검사는
  실제 렌더링과 다르다. UI-01~14 시각·키보드 검사와 스크린샷은 operator가 채운다.

## 다음 자연 일일 실행

operator가 확인한 **다음 실제 예약** 이후 읽기 전용으로 아래를 수집한다. 실행되지 않으면
not_observed와 실제 이유를 남긴다. manual run이나 fixture를 자연 실행이라고 기록하지 않는다.

| 관측 | 읽을 기존 자료/새 필드 |
|---|---|
| trigger, 시작/완료 | 실제 scheduler log의 trigger ID(없으면 null), wrapper/pipeline 명시 run_id/started_at/ended_at |
| 입력/거래 세션 | 네 공개 연구 input의 원래 run_id/run_at/source_date/provider_value/precision/market, 관측별 current_validity.required_session/calendar_version/contract_version/reason |
| 핵심 게시 | pipeline.steps의 core_daily_publication started_at/ended_at/receipt.commit_completed_at과 evidence scope_publications의 published_at/content_id/snapshot_id/run_id/input_provenance. published_at은 transaction 내부 준비 시각, commit 완료는 receipt의 관측 |
| 뒤따른 연구 | 같은 pipeline steps의 research_hypothesis/experiment runner/judge/ledger 및 최종 pipeline state_model.last_attempt |
| 마지막 유효 결과 | 범주별 snapshot_id/원래 분석·게시시각, retained_from_previous_attempt, reused_in_current_attempt, current_validity. last_attempt와 last_valid_result를 따로 읽음 |
| 정상 0/실패 | 정상 empty에는 명시 성공 상태와 게이트 통과; 실패는 unavailable/partial이고 이전 유효 게시를 지웠는지 확인 |
| 자원 | evidence attempts.metrics의 모델 호출/토큰/재사용, 동일 구간 table count와 파일 바이트 증분, 실제 stage 소요. 읽을 수 없으면 null+이유 |

evidence DB는 `state/investment_evidence.sqlite3`만 읽기 전용 URI (`mode=ro`)로 열고
짧은 read transaction으로 조회한다. 예: `SELECT scope,snapshot_id,published_at,payload
FROM scope_publications`, `SELECT id,attempted_at,state,snapshot_id,payload FROM attempts
ORDER BY id DESC LIMIT 20`. application main DB/계좌/브로커에는 이 점검이 필요하지 않다.
이력 전체를 export하거나 대량 scan하지 않는다. immutable source/analysis 비교는 실제
관련 snapshot ID 두 개에 한정한다. DB read/HTTP 수집시각은 source 시각과 별도로 기록한다.

관측 결과 템플릿:

```json
{
  "deployment_verified": null,
  "natural_execution_observed": false,
  "trigger_id": null,
  "pipeline_run_id": null,
  "input_session_context": null,
  "core_published_at_by_scope": null,
  "post_publication_research_outcome": null,
  "last_valid_preserved": null,
  "additional_model_calls": null,
  "stored_rows_and_bytes_delta": null,
  "unmeasured_reason": "operator observation pending"
}
```

합성 fault 주입을 운영에 반복하지 않는다. 의도적으로 운영 장애를 만들지 않고 자연 실행의
실제 실패/재사용 상태만 관측한다. 장기 효과/사용자 수요/유료 사용/투자수익은 이 절차와
이번 구현 검증에서 입증하지 않았다. canonical 상태/금융 결과 기록은 controller만 담당한다.
