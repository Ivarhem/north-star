# UI 문구·조직·에이전트 상태 감사

감사 ID: `pt_ui_semantics_org_audit_20260909_01`. 제품 수정 없는 감사이며, 후속 개선을 시작하지 않았다.

**서비스가 실행 중이라는 근거는 있지만, 조직과 분석 게시가 모두 정상인 상태는 아니다.** 추천 자격은 보수적으로 차단되어 있다. 그와 별개로 게시 identity 연결 결함, 비활성 기능의 일부 산출물만 남은 경우의 무결성 판정 문제, 조직 요약의 상태·승인 수 불일치가 확인됐다. `returncode=0`은 투자 판단 성공이 아니다.

## 범위와 증거

- operator 배포 receipt: [UI_OPERATOR_DEPLOYMENT_RESULT.json](UI_OPERATOR_DEPLOYMENT_RESULT.json). 실제 배포 완료는 **2026-09-08 22:45:54 KST** (`13:45:54.992488Z`). 기존 DEPLOYMENT.md의 QA 대기는 과거 기록이다. 이번 감사가 배포하거나 운영 상태를 변경한 것은 아니다.
- 제공된 운영 표본 기준: **2026-09-09 07:55:03 KST** (`2026-09-08T22:55:03.590061Z`), 추가 정제본 07:55:59 KST. 당시 health 200, source drift 0, active batches 0. 현재 시각의 무중단 가용성이나 이후 실행을 확인한 것은 아니다.
- 표본은 최근 **8,000행 상한**, 99개 **관측된** 에이전트 이름, 이 중 최근 48시간 4,579행이다. 전체 등록 목록/실제 cron 목록/모든 실행을 뜻하지 않는다. 가장 오래된 포함 행은 2026-09-05T11:34:08Z. 가려진 값은 실제 null이 아니다.
- 입력: 허용된 evidence root의 `compact-evidence.json`, `initial-runtime.json`, `runtime-operational-sanitized.json`. 필요한 운영 집계만 [runtime-selected.json](artifacts/ui-semantics-org-audit-20260909/runtime-selected.json)에 뽑았고 입력 SHA-256을 기록했다. 계좌·주문·생산 DB·API·SSH를 조회하지 않았다.
- 제품 290개 및 기존 최상위 상태·manifest·배포 기록은 변경하지 않았다. [hash-verification.json](artifacts/ui-semantics-org-audit-20260909/hash-verification.json). 별도 [UI_AUDIT_PROGRESS.json](UI_AUDIT_PROGRESS.json)에만 감사 진행을 기록한다.

## 우선순위별 확인 사항

기계 판독 상세: [findings.json](artifacts/ui-semantics-org-audit-20260909/findings.json). 아래 경로는 모두 `paper-trader/` 기준이다. 각 항목의 관측 사실과 원인 추론을 분리했다.

| 우선순위 | 항목 | 확인 및 영향 | 원문 → 권장 문구 |
|---|---|---|---|
| P1 / F01 | 게시 입력의 cycle identity 연결 누락 | 실제 receipt에 `recommendation_run_identity_unverified`. 생산자는 `run_at`만 저장하고, 실행기는 메모리/색인에 단계 시작 시각을 pipeline ID로 붙인다. 게시기는 원본을 다시 읽으며 전체 cycle ID를 요구한다. 보호는 올바르게 차단하지만 생산자 연결이 미완성이다. | `부분·과거·시점 미확인 자료`만 표시 → `추천 게시 보류: 원본 추천의 파이프라인 실행 식별자 연결 미확인`을 구체적 사유로 제공 |
| P1 / F02 | default_off 산출물 혼합 잔존 | 임시본은 없고 보존 static이 있으면 양쪽 모두 검사한다. 존재하지 않는 임시본에서 readable 1개+보호 5개가 실패한다. 두 파일 모두 없을 때만 not_applicable이다. 현재 결과에는 포함하지 않는 비활성 기능의 부재가 전체 무결성을 막는다. | `Integrity 6/5` → `기본 실행 제외 기능의 임시본 없음 · 보존본 보호 확인 결과`를 분리 |
| P2 / F03 | 승인 수 집계 대상 불일치 | guardian 이번 분류 승인 0, 원장 승인 대기 2는 서로 다른 집계다. 상세는 2를 쓰지만 조직 4축 요약은 빈 신규 목록 길이 0을 쓴다. | `승인 0` / `사용자 승인 2` → `원장 승인 대기 2 · 이번 검사 신규 승인 요구 0` |
| P2 / F04 | governance 상태 축약 손실 | 점수 58, watch, 무결성 문제 6이어도 `needs_intervention`만 아니면 suborg `ok`. 주 화면의 실행 점검 필요와 도메인 `ok`가 모순된다. | `governance · ok` → `감독·무결성: 점검 필요 · 건강점수 58 / 무결성 문제 6` |
| P2 / F05 | 의미상 실패와 관찰을 degraded로 합침 | rc=0이면 contract `watch`, `partial`, `failed` 모두 단계 `degraded`. 실제 integrity failed도 실행 표본은 degraded다. 실패가 성공으로 바뀌지는 않지만 실패의 종류와 심각도를 UI에서 잃는다. | `품질 저하` → `검사 실패 · 프로세스 종료 0 (검사 결과 failed)`처럼 각 축 분리 |
| P3 / F06 | enum 번역·skip 맥락 누락 | `failed_optional`은 neutral 색상의 `Failed Optional`, `skipped`는 `Skipped`, `partial`은 `Partial`. unknown은 실제 진행 증거 없이 `확인 중`. skip 시각도 latest로 표시한다. | `선택 단계 실행 실패`, `이번 회차 실행 제외(정책·이유)`, `부분 완료`, `미확인`, `마지막 상태 기록` |

**F01 추적:** [recommendation_agent.main](paper-trader/tools/agents/recommendation_agent.py:4060) → 원본 추천 artifact → [run_agent](paper-trader/tools/agents/research_pipeline_agent.py:477) → [build_artifact_lineage](paper-trader/tools/agents/lib/stage_manifest.py:391) → 원본을 다시 읽는 [게시 호출](paper-trader/tools/agents/research_pipeline_agent.py:863) → [publish](paper-trader/tools/agents/lib/core_publication.py:29) → [evidence.run](paper-trader/tools/agents/lib/investment_evidence.py:613) → [evidence_view](paper-trader/app/evidence_routes.py:14) → [UI 상태](paper-trader/static/investment-evidence.js:105). 실제 원본 추천 전체는 제공되지 않았으므로 특정 필드가 운영에서 null이었다고 주장하지 않는다. 현재 생산 코드의 identity 미연결과 실제 guard 실패가 일치한다. 원본 세대 생성 시 cycle/stage identity를 각각 보존해야 하며 기존 이력에 사후 identity를 채우거나 guard를 약화하면 안 된다.

**F02 추적:** [선언된 두 경로·보호 필드](paper-trader/tools/agents/lib/stage_manifest.py:20) → [feature_state](paper-trader/tools/agents/lib/feature_state.py:22)의 `all(..._missing)` → [integrity.main](paper-trader/tools/agents/paper_trader_integrity_agent.py:152) → [pipeline safety](paper-trader/tools/agents/lib/pipeline_state.py:80) → [integrity API](paper-trader/app/main.py:2513) / core guard → 조직·근거 표시. **남은 별도 중복 검사 경로로 확인된 것은 아니다. 공통 수명주기 함수의 혼합 존재 경계 문제다.** 최신 실패 시각 `22:26:03Z`는 배포보다 늦고 monitor hash도 배포본이다. 임시본 누락 6개만 실패하고 static 보호 검사는 실패하지 않은 관측은 합성 mixed-presence 재현과 일치한다. 존재하는 보존본의 true/누락 보호값, 파싱 실패는 계속 차단해야 한다.

**F03 추적:** [guardian 이번 승인 목록](paper-trader/tools/agents/org_improvement_guardian_agent.py:887) / [원장 승인 합계](paper-trader/tools/agents/org_improvement_guardian_agent.py:893) → guardian latest artifact → [build_org_brief 작업 축](paper-trader/app/main.py:2434) → [요약 승인 표시](paper-trader/static/monitor.js:4101); 별도 [상세 승인 표시](paper-trader/static/monitor.js:4402)는 원장 합계를 우선한다. 운영 큐 두 항목도 approval_required다. 가려진 ID를 진짜 중복 ID로 해석하지 않고, 합성 서로 다른 ID로 원래 함수를 호출해 요약 0/상세 2를 재현했다. 실제 승인 상태를 변경한 것은 없다.

**F04 추적:** [evaluation_verdict](paper-trader/tools/agents/org_evaluator_agent.py:29) → [governance_summary](paper-trader/tools/agents/suborg_summary_agent.py:374) → research_org_suborg_summary artifact → [build_org_brief domains](paper-trader/app/main.py:2422) → [도메인 카드](paper-trader/static/monitor.js:4108). watch/needs_attention/unknown을 보존하고 산출물 생성 성공과 조직 건강을 별도 필드로 표시할 필요가 있다. 주 실행 축은 integrity 문제와 partial을 확인해 점검 필요를 유지한다.

**F05/F06 추적:** [integrity contract](paper-trader/tools/agents/paper_trader_integrity_agent.py:260) → [run_agent 상태 분기](paper-trader/tools/agents/research_pipeline_agent.py:487) → [save_agent_run_artifact](paper-trader/app/database.py:1434) / pipeline.steps → [agentStrategyDescriptions](paper-trader/static/monitor.js:2715) → [agentStatusBadge](paper-trader/static/monitor.js:2867) → [라벨·색상](paper-trader/static/monitor.js:2753). 계약 원문은 보존돼 있어 복구 가능한 표시 손실이다. `skipped`에는 default_off뿐 아니라 일일·장후 정책이 있으므로 일괄 실패로 바꾸면 안 된다. `degraded=참고` 예외도 두 전략 에이전트의 특정 경고에 한정되어 있다.

## 정상 보호와 결함의 구별

| 관측 | 판정 |
|---|---|
| 최신 pipeline partial, core present, recommendations 0 | core present는 추천 배열의 집계가 가능하다는 뜻이다. 필수 게이트 통과나 현재 유효 게시 성공을 뜻하지 않는다. 정상 0건과 게시 불가를 구분해야 한다. |
| required_failure_count 0이지만 required gates blocked | 실제 `recommendation_market_context`가 60초 timeout/rc124/산출물 없음. 그 당일 입력을 필요로 하는 두 추천 생산자의 소비 계약이 차단된다. [result_state](paper-trader/tools/agents/lib/pipeline_state.py:64)의 보수적 전파이며 필요한 보호다. optional 이름을 이유로 이 의존성을 무시하면 안 된다. |
| runtime writer 4개 | 최신 종료 보고서의 market_issue_narrative 1개, prediction_market_signal 3개. integrity가 읽은 이전 pipeline 집계는 6개였다. 검사 시점/세대가 다르며 두 수를 동일 실행의 동일 측정처럼 합치지 않는다. 경로가 가려져 있어 실제 미선언 쓰기인지 다른 프로세스 오귀속인지는 미확정이다. allowlist 확대 근거가 없다. |
| fund organization status ok + formal 0/research 30 | [build_fund_org_summary_artifact](paper-trader/tools/agents/lib/pipeline_context_contracts.py:829)의 ok는 등록 fund 존재를 뜻한다. 운영 상태는 safety_blocked_research_active, ranking eligible 0, 격리 보호 true. [fundHealthView](paper-trader/static/monitor.js:3283)와 [성과 패널](paper-trader/static/monitor.js:3561)은 `안전 차단 · 연구평가 진행`을 명시한다. 여기의 top-level ok만으로 추천 가능하다고 읽으면 안 되지만, 현재 전용 UI는 핵심 구분을 제공한다. |
| guardian 이번 승인 0 / 원장 대기 2 | producer 두 수 자체가 산술 오류는 아니다. 사용자에게 모집단 차이를 숨기는 요약 소비처가 F03이다. |
| 기본 제외 6개·저빈도 5개라는 architecture 요약 | 정책 분류의 집계다. 중단 장애의 개수가 아니다. 코드의 default_off 및 daily_after_20_kst 정책과 구분해 읽었다. 실제 전체 cron 등록을 확인한 수치로 사용하지 않는다. |

## 자연 실행에서 확인된 phase2 상태

표시 경로의 책임은 다음과 같다. `monitor-navigation.js`의 오늘/검증/모의/운영 분류는 기존 탭을 연결하는 탐색 코드이며 상태를 계산하지 않는다. HTML의 로딩 문구도 최종 건강 판정이 아니다.

| 표시 | API와 산출 근거 | 의미 경계 |
|---|---|---|
| 마지막 시도·마지막 유효 결과 | `/api/research/pipeline/latest` → build_pipeline_state/apply_pipeline_state → pipeline latest 및 status artifact → renderOrgBrief/lifecycleStateText | 마지막 실패가 이전 유효 결과를 지우지 않는다. 다음 실행은 명시적 근거 없으면 미확인이다. |
| 작업 대기 0/미확인 | `/api/research/org/brief/latest` → build_org_brief/queue_state → guardian 계약과 실제 목록 | 네 목록과 성공 계약이 모두 있어야 0이 확정된다. 입력 가림은 이 API의 실제 누락으로 간주하지 않았다. |
| 조직·에이전트 카드 | 같은 brief API와 `/api/research/pipeline/latest?detail=full`, evaluator/guardian API → suborg_summary, domain supervisors, pipeline.steps | 역할 카탈로그와 마지막 단계 상태를 합친 표시다. 스케줄러 등록 검사나 실행 중 프로세스 목록이 아니다. |
| 분석 갱신·현재 유효성·범주별 원래 시각 | `/api/investment-evidence` → evidence_routes.evidence_view/read_view → investment_evidence.sqlite3 attempts/snapshots/scope_publications | read_view가 현재 시각에 재판정하며 원래 분석 시각은 보존한다. API 조회를 모델 분석 생성으로 세지 않는다. |
| 태스크 snapshot 집계 | scripts/agent_task_state.compact_snapshot → 최신 artifact 저장·mirror | 이번 감사의 운영 보조 증거다. 감사한 monitor JS/navigation/HTML에서 이 snapshot을 직접 소비하는 경로는 찾지 못했다. completed 49를 UI의 에이전트 성공 수로 치환할 수 없다. |

일반 artifact 저장 경로는 [write_json_shared](paper-trader/tools/agents/lib/agent_contract.py:32)의 latest artifact DB 저장과 파일 mirror, [runtime.read_json](paper-trader/tools/agents/lib/runtime.py:44)의 저장소/파일 선택이다. integrity와 일부 API는 명시된 tmp 파일을 직접 읽으므로 동일 이름이라도 저장소·세대가 항상 같다고 가정하지 않았다.

전체 cycle ID `2026-09-08T22:15:06.083366Z`는 **9월 9일 07:15:06 KST**다. 종료 `22:32:14.757834Z`는 **07:32:14 KST**, 약 1,028.674초다. 태스크 이벤트에 cron/worker 실행 기록이 있지만, 모든 artifact를 고유 cron trigger ID로 결합한 증거는 제공되지 않았다.

core 단계가 `22:30:38.990026Z` 시작, `22:30:39.770753Z` commit 완료했다. cycle 시작부터 약 **933.687초** 후이며 후속 연구가 끝나기 약 **94.987초** 전이다. 이것은 **부분 분석 저장 시각**이다. 유효 게시 성공 시각으로 보고하면 안 된다. 단계 경계는 [pipeline 호출부](paper-trader/tools/agents/research_pipeline_agent.py:856)와 일치한다. 과거 합성 성능 수치와 환경이 달라 개선율 비교를 하지 않았다.

실제 receipt: `state=partial`, `processing_state=updated`, `current_usable=false`, `publication_state=partial_or_retained`. 추천 coverage는 unavailable이고 gate_reason은 `required_gates_blocked;integrity_blocked;undeclared_writer;recommendation_run_identity_unverified`다. 이슈와 급등주는 각각 partial이다. `unaffected_record_count`는 추천 12/이슈 24/급등 156으로, 현재 추천 자격 수나 성공 게시 수가 아니다. 모델 호출 0, 신규 분석 174/변경 36/재사용 67, 신규 출처 4, 처리 약 0.753초가 receipt에 기록됐다. 토큰·행/바이트 순증분은 이 표본에 없어 미측정이다.

`validity_policy={}`가 관측됐다. 소스 계약은 [contract](paper-trader/tools/agents/lib/source_time.py:37), 세션 판정은 [completed_session](paper-trader/tools/agents/lib/source_time.py:61), 현재 유효성은 [evaluate](paper-trader/tools/agents/lib/source_time.py:93)에서 구분한다. 달력 근거 없는 날짜 일봉을 fresh로 만들지 않는 순수 호출을 확인했다. 이슈·급등주 모든 개별 출처의 실패 원인은 깊이 제한/가림 때문에 확정하지 않는다. 특히 수집 시각을 공급자 시각으로 간주해 신선도를 회복시키면 안 된다.

[evidence.run](paper-trader/tools/agents/lib/investment_evidence.py:588)은 기존 BEGIN IMMEDIATE 안에서 분석 및 범주 포인터를 처리하고 유효한 범주만 전환한다. [read_view](paper-trader/tools/agents/lib/investment_evidence.py:662)는 읽기 시 유효성을 재평가하면서 분석 시각·이력과 분리한다. 이번 runtime receipt는 경로 실행과 재사용을 입증한다. **실제 last-good 선택 결과, 범주별 보존 포인터와 HTTP 반환, 재시도 멱등성, 자연 실행의 저장 증가까지 새로 확인한 증거는 없다.** pipeline의 last_valid_result도 근거 저장소의 last-good과 다른 모델이다. 코드 구현/과거 검증을 이번 자연 실행 성공으로 대신하지 않았다.

근거 화면의 `오늘 유효 자료 갱신 완료`는 가격의 당일 생성이나 실시간 시세를 뜻하지 않는다. [read_view 재판정](paper-trader/tools/agents/lib/investment_evidence.py:677) 결과를 받는 표시다. 문구는 `현재 기준 사용 가능한 자료 · 분석 갱신 완료`, checked_no_change는 `현재 기준 사용 가능 · 기존 분석 재사용`이 더 정확하다. 이는 용어 개선 제안이며 이번 표본에서 그 문구가 잘못 표시됐다고 확정한 별도 장애는 아니다. 분석/원본/수집/저장/재확인 시각의 구분과 개별 카드의 한계·반대 근거는 보존해야 한다.

## 조직·작업·에이전트 건강

99개 관측 이름의 마지막 기록은 ok 69/degraded 30이며 표본 내 unfinished는 0이다. 이는 현재 99개 프로세스가 실행 중이라는 뜻이 아니다. [MANAGEMENT_TREE](paper-trader/tools/agents/suborg_summary_agent.py:18), [managed_agent_details](paper-trader/tools/agents/domain_supervisor_lib.py:307)는 관리 관계·역할 설명이다. 실행은 [run_agent](paper-trader/tools/agents/research_pipeline_agent.py:451)의 명령과 산출물 계약이다. UI의 `Agents 106`은 skip/core를 포함한 이번 pipeline 단계 수이고 `Active`는 전략 상태의 수다. LLM 상주 프로세스 수가 아니다. 등록/실행 예정/마지막 시도/실제 완료를 나누는 명칭이 필요하다.

orchestrator의 [execution_model](paper-trader/tools/agents/research_org_orchestrator.py:168)은 원장 라우팅이며 queued는 owner 수락·완료 증거 전까지 실행 아님을 명시한다. 최신 agenda 5/직접 조치 0, hypothesis 10/plan 1/judgment 1이다. `Autonomous research loop`보다는 `연구 가설·실험·평가 기록 (직접 실행·권한과 별도)`가 오해를 줄인다. 스크립트 조직 역할이 독립 자율 LLM이라는 근거는 없다.

작업 snapshot은 **07:39:43 KST**, 표본 기준 약 **15분 20초 전**이다. 51개 태스크의 최신 상태 집계가 completed 49/failed 1/skipped 1, active 0이다. [compact_snapshot](paper-trader/scripts/agent_task_state.py:94)의 contract ok는 snapshot 구성 성공이며 51개 모두 성공했다는 뜻이 아니다. 완료 수는 실행 이력 총수가 아니라 태스크별 현재 상태 수다. 표본에 실제 대기 SLA·전체 스케줄이 없어 15분을 임의 stale로 판정하지 않았다. 실패 1건의 원인이 최신 pipeline timeout과 같다고 단정하지도 않았다.

반복 비생산성은 **관측 사실과 원인 미확정**으로 나눈다. 48시간 discovery_validation 48회 중 degraded 44회, active_strategy_balancer와 historical replay는 각각 48/48 degraded. 그러나 historical replay의 경고는 짧은 추천 이력에 대한 진단이며 이를 무용한 실행으로 단정하면 안 된다. 최신 judge는 240조합 처리/감사 표본 0을 이유로 needs_more_samples를 기록했다. planner는 반복 실험 18개를 억제했고, 최신 ledger는 신규 1/반복 1/delta 1이다. 모든 반복이 차단 실패라는 근거도, delta 1이 실제 성과 개선이라는 근거도 없다. 검증 대상·스냅샷·데이터 증분과 evaluator 결과를 함께 추적해야 원인을 좁힐 수 있다. 최근 ok가 표본에 없다는 사실은 태생부터 성공하지 못했다는 뜻이 아니다.

## 오프라인 재현과 다음 작업 제안

재현물은 제품 함수를 AST/Node VM으로 선택해 호출한다. Python main/app startup·DB 초기화·subprocess·fetch·브로커·네트워크는 실행하지 않는다. 합성 값과 허용된 운영 집계를 사용한다. browser는 실행하지 않았고 설치·sandbox 우회도 하지 않았다. UI 결과는 실제 렌더 함수의 문자열 출력이며 운영 브라우저 캡처로 주장하지 않는다.

workspace 루트에서 operator도 아래 명령을 실행할 수 있다. 표준 출력만 생성하며 전체 회귀 suite를 실행하지 않는다.

```sh
PYTHONDONTWRITEBYTECODE=1 /Users/ivarhem/backups/polestar-investment-evidence-20260908/qa-venv/bin/python artifacts/ui-semantics-org-audit-20260909/probe.py
/Users/ivarhem/.nvm/versions/node/v24.15.0/bin/node artifacts/ui-semantics-org-audit-20260909/probe.mjs
```

결과: [Python 순수 함수 재현 통과](artifacts/ui-semantics-org-audit-20260909/python-results.json), [Node 실제 표시 함수 재현 통과](artifacts/ui-semantics-org-audit-20260909/node-results.json). 통과는 **문제 재현과 대조군 확인 성공**이다. 제품 결함 수정 통과가 아니다. 기존 111-test의 watch/research_watch 1개 실패를 수정·기대값 변경·재실행하지 않았다. Python 3.14.7/Node 24.15.0에서 수행했으며 이번 감사에서 Ubuntu 3.12를 실행하지 않았다. 최초 Node probe 상대경로 오류는 감사 스크립트 안에서만 수정 후 재실행했다.

다음 Goal 제안은 **“현재 유효 게시 연결과 상태 의미 일치”** 하나로 제한한다. 먼저 F01 cycle/stage identity를 실제 저장·재조회까지 연결하고 F02 혼합 존재 계약을 정리한다. 이어 F03/F04/F05 집계·표시와 F06 한국어 문구를 같은 의미 계약으로 맞춘다. acceptance는 정상 0/실패/보존 결과/unknown/skip/watch를 고정 입력으로 구분하고, 필수 소비 실패·unsafe history·미선언 writer를 계속 차단하며, operator 자연 실행에서 범주별 원래 identity/현재 유효성/last-good을 확인하는 것이다. 배포는 별도 operator 영역이고 이번 감사는 이 제안을 시작하지 않았다. 추천 알고리즘·보호 기준·승인·주문 권한을 바꾸는 작업은 포함하지 않는다.
