# 재생성 fixture 정합성 보완 — 최신 후보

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

# 기사 기반 게시 경로 완성 — 최신 로컬 후보

`pt_recovery_article_publication_20260909_01` 구현을 완료했다. 실제 기본 24시간 기사 편집
정책 → 생산 파일 저장 → 재읽기 → 기록별 subset 게시 → 만료 재검증 → 실제 renderer를
연결했다. 합성 한 회차에서 기사 1건 게시/2건 제외/가격 반응 미확인/전체 partial을 함께
검증했다. 미확인 가격은 현재 사실에서 분리하고 원래 값은 표시가 명확한 상세에 보존한다.
추천/급등주 보호, writer 보완, 원자성·멱등성·last-good과 원래 identity를 유지했다.

최초 배포본290개 기준 후보298개, 누적36개 변경(28개 수정+8개 추가), 불변262개다.
직전 writer 후보 대비13개 변경이다. 고유 Python103개, 실제 renderer Node36개,
HTTP/asset/UI 계약과 적용·역적용 hash 검증이 통과했다. 기존111개 동일1실패는 직전
operator 증거로 보존했고 broad suite를 반복하지 않았다.

[상세 계약·구현·검증](artifacts/article-publication-review/IMPLEMENTATION.md),
[검증 JSON](artifacts/article-publication-review/results.json),
[최소 검사·브라우저·적용·자연 관측](artifacts/article-publication-review/OPERATOR.md)을 읽는다.
Ubuntu3.12 실제 실행/브라우저31개/독립 QA/복구 배포/자연 회차의 비어 있지 않은 유효
기사 게시는 operator 미완료다. release_ready=false이며 운영 복구/수익 성공을 선언하지
않는다. 실제 거래 캘린더/가격 계약 부재는 별도 조건이다. 모듈화는 시작하지 않았다.

이전 writer 보고서/manifest/patch/검증 원본은 `artifacts/article-publication-review/`에
그대로 보존했다. 아래는 이전 시점의 기록이며 당시 ‘최신/대기’와 수치는 현재 후보
상태를 뜻하지 않는다. 현재 인계 기준은 이 절과 위 링크다.

---

# 쓰기 귀속·보호 요약 보완 — 최신 후보

`pt_recovery_writer_guard_fix_20260909_01`의 두 결함을 수정했다. 실제 PID/session과
파일 전후 서명 receipt 연결로 외부 쓰기를 구분하며, 본인 미선언·미확정·혼합 변경은
계속 게시를 막는다. 상단은 필수 단계 검사/무결성/게시를 따로 표시하고 KST 요약과
원래 시각 상세를 제공한다. [상세 보고서](artifacts/writer-guard-review/IMPLEMENTATION.md)와
[재검증 명령](artifacts/writer-guard-review/OPERATOR.md)을 먼저 읽는다.

배포본290개 기준 후보294개, 누적28개 변경(24개 수정+4개 추가), 불변266개다.
직전 operator QA 후보에 대한 변경은13개 파일이다. 영향 Python83개와 추가 writer10개
검증에서 고유84개 통과, 실제 renderer Node21개와 UI/asset 계약 통과. 이전111개
동일1실패는 보존했고 broad suite는 반복하지 않았다. 현재 브라우저/Ubuntu runtime QA,
복구 배포·자연 실행은 operator 대기이며 release_ready=false다. 모듈화 미착수.

이전 recovery 보고서와 manifest/patch/검증 원본은 `artifacts/writer-guard-review/`에
보존했다. 아래는 그 이전 후보의 기록이다. 아래에 남은 prediction 귀속 미확정이라는
문구는 당시 입력 한계다. 이번 구현은 새 쓰기를 증명해 잘못된 차단을 해소하지만,
과거 네 관측의 PID 귀속을 소급 확정하지 않는다. calendar/공급자 age 정책 부족은 계속
별도 운영 조건이며 가격을 fresh로 승격하지 않았다.

---

# 게시 연결·상태 의미 복구 — 로컬 구현 결과

권한 `pt_publication_status_recovery_20260909_01`. 배포본 290개를 기준으로 21개 수정,
검사 파일 2개 추가, 전체 후보 292개다. 제품 작성자는 이 Native Goal 하나다.
F01–F06을 수정하고 실제 원본 파일 생성 → 재조회 → 판정 → 범주 게시 → 실제 UI
렌더 함수까지 합성 한 회차로 연결했다. 운영 정상화나 다음 자연 실행의 성공은 아직 주장하지 않는다.

기준 배포는 `UI_OPERATOR_DEPLOYMENT_RESULT.json`의 2026-09-08 22:45:54 KST다.
그 배포와 이번 복구 후보는 다르다. 과거 문서의 QA 대기 문구는 당시 기록이며,
기존 배포 receipt를 대체하지 않는다. 이번 후보의 독립 QA·배포·자연 관측은 모두 operator 대기다.

## 수정과 생산자·소비처

| 항목 | 실제 연결과 수정 | 검증 |
|---|---|---|
| F01 원본 실행 identity | `research_pipeline_agent.run_agent`가 자식 환경에 전체 cycle ID와 stage 시작 ID를 전달 → `agent_contract.generation_identity`가 확인 → `recommendation_agent.main`의 새 packet 생성 지점(4061행)에만 추가 → 원본 JSON·기존 저장 adapter·static mirror → core loader 재조회 → `core_publication.publish` 원본 cycle 비교. stage lineage의 cycle/stage ID도 분리했다. | `RecoveryTests.test_actual_producer_file_reread_pipeline_and_independent_publication`. 과거 파일에 새 cycle을 붙이지 않고 새 회차 게시를 차단한다. 기존 파일 bytes와 이전 포인터가 유지된다. |
| F02 혼합 보존본 | `feature_state.feature_state`가 실행 제외된 기능의 명시적인 missing mirror만 검사 대상에서 제외한다. 실제 존재하는 static 보존본의 readable/required_false 검사는 유지한다. 이 공통 경로를 사용하는 실제 integrity 검사를 고친 것으로, 오래된 artifact로 치부하지 않았다. | 안전한 tmp 없음/static 있음은 역사 보존만 허용. active·manual 실행 중 미생성, 위험 true/보호값 null 보존본은 차단. 기존 lifecycle 25개 회귀도 유지. |
| F03 승인 모집단 | guardian의 실제 ledger `approval_required` 항목 → `pending_approval_items` → `pipeline_state.approval_counts` → guardian summary 및 `build_org_brief` → `renderOrgBrief`. 이번 검사 `approval_required`와 원장 잔여를 따로 집계한다. 식별자 중복은 제거하고 익명 항목은 임의 합치지 않는다. | 신규 0/원장 2, 동일 ID 중복, 정상 0, 미확인 null. 승인 처리/상태 변경은 없다. |
| F04 조직 건강 | evaluation/integrity → `suborg_summary_agent.governance_health` → governance `status`와 별도 `generation_status` → org brief/domain renderer. 건강 58·무결성 6이면 건강 상태는 failed, 산출물 작성 상태는 ok다. 문제 개수가 없는 입력은 unknown. | 실제 순수 함수와 실제 API 조합 fixture, Node renderer에서 점수·문제·검사 실패를 확인. 펀드 연구 산출과 안전 차단의 기존 분리는 변경하지 않았다. |
| F05 종료·검사·자격 | `run_agent`가 계약 상태 watch/partial/failed를 `semantic_status`로 보존한다. `process_returncode`는 자식 종료값, 기존 `returncode`는 출력 누락/writer 검사까지 반영한 호환 코드다. `process_status`는 전자만 반영한다. DB agent-run payload에도 `stage_outcome`을 넣었다. `execution_counts`와 org API/UI가 프로세스 실패·검사 실패·부분/관찰을 분리한다. 자격 판정 함수와 게이트는 유지했다. | 자식 종료 0 + 출력 누락은 process succeeded/semantic failed/legacy required failure, 실행 실패 수 0·검사 실패 수 1. 계약 failed + 종료 0, watch, partial, timeout도 구분. |
| F06 상태 문구 | 실제 stage 의미를 우선 표시. skip은 정책 판단이며 실행 시각으로 세지 않는다. `last_executed_at`과 `state_recorded_at`을 구분하고 unknown은 미확인으로 표시한다. 단계·전략 수를 상주 프로세스 수로 부르지 않는다. | 실제 `agentStrategyDescriptions`, badge, org renderer Node 검사. 두 HTML의 실제 JS hash cache key 및 기존 UI 계약 통과. |

핵심 코드: `tools/agents/lib/agent_contract.py:14`, `research_pipeline_agent.py:455`,
`tools/agents/lib/feature_state.py:22`, `tools/agents/lib/pipeline_state.py:187`,
`suborg_summary_agent.py:200`, `app/main.py:2341`, `static/monitor.js:2715` 및 `:4103`.
경로의 기본 root는 `paper-trader/`다.

| 이전 UI 표현/의미 | 이번 표시 |
|---|---|
| 승인 0 (원장 잔여와 혼동) | 원장 승인 대기 2 · 이번 검사 신규 승인 요구 0 |
| 감독 조직 정상 (산출 성공을 건강으로 사용) | 감독·무결성 · 검사 실패 · 건강점수 58 · 무결성 문제 6 |
| Failed Optional / Partial / Skipped | 선택 단계 실행 실패 / 부분 완료 / 이번 회차 실행 제외 |
| unknown을 확인 중으로 표시 | 미확인 |
| 상태 기록을 최근 실행으로 표시 | 마지막 실행과 상태 기록을 따로 표시; 실행 제외의 실제 실행 시각은 미확인 |
| 단계/자격 전략 개수를 가동 에이전트처럼 표시 | 파이프라인 단계 수 / 자격 충족 전략 수 |
| 갱신을 새 분석으로 암시 | 현재 기준 유효 자료 · 분석 갱신 완료 또는 기존 분석 재사용 |

기본 화면 보류 사유는 거래 세션 달력 근거 없음, 공급자 시각 미확인, 필수 입력·보호
점검 미통과 등 한국어로 표시한다. 미등록 이유는 안전한 일반 설명으로 표시하며
원본 코드·시각·근거는 상세에 보존한다. 카드의 반대 근거/제약과 18개 기능 탐색은 유지했다.

## 게시 입력과 남은 실제 장애

`recommendation_market_context`는 optional 명칭만 보고 이동하지 않았다. 당일 출력에
의존하는 두 추천 소비자가 있으므로 게시 전 의존성과 60초 outer timeout을 유지한다.
`build_context`는 한 실행 안에서 동일 종목/benchmark bar 조회만 재사용한다. 이전
회차 context를 최신인 것처럼 재활용하지 않는다. 45초 내부 예산에서 SQLite progress
handler와 반복문 검사를 사용하고, 예산이 끝나면 실제 처리분과 `complete=false`,
partial을 저장한다. 필수 소비자는 이 결과로 통과하지 않는다. 전체 추천 알고리즘은 실행하지 않았다.

동일 합성 SQLite 80종목/25개 bar, 실제 main 구간 비교: SELECT 240→161,
0.108739→0.059985초, 결과 80개와 items hash 동일. 직렬화 bytes는 52,378→52,622로
상태 설명 때문에 244 증가했다. 모델 호출/토큰·외부 호출은 0이다.
이는 반복 조회 감소의 인과 증거이며 운영의 60초 timeout 원인을 확정하거나 운영
개선율을 예측하지 않는다. 전체 pipeline 시간·운영 저장 증가량은 미측정/null이다.
정확한 환경/시각/생성 fixture hash는 `artifacts/recovery/context-resource-comparison.json` 참조.

공급자 시점은 다음 경로로 보존했다.

- 뉴스 scout 및 narrative RSS: 공급자가 timezone과 함께 준 발행 시각을 정밀도 그대로
  UTC로 보존하고 원본 문자열·실제 수집 시각을 별도로 유지. 제목에서 얻은 날짜는
  `title_date`이며 발행 시각으로 승격하지 않는다. timezone 없는 발행 시각은 null.
- Yahoo mover: 응답의 `regularMarketTime`, 원본 값, exchange timezone을 보존.
  공급자 시각이 없는 Naver 결과에 수집 시각을 대신 붙이지 않는다.
- issue price confirmation: symbol별 `latest_date`와 daily_bar 의미를 evidence projection에 연결.
  시장이 없으면 ticker로 추정해 채우지 않는다.
- source의 수집 시각 변화만으로 분석 fingerprint/revision을 바꾸지 않는다.
  확인된 수집 이벤트는 provenance에 남기며 동일 분석/이력은 재사용한다.
  원문/분석 시각, 공급자 수정 관계와 현재 validity 재평가는 기존 계약을 유지한다.

현재 운영 `validity_policy={}`에는 검증된 거래 캘린더와 장중 공급자 유효기간 계약이
없다. 이 구현은 이를 임의 생성하지 않는다. 따라서 가격 신선도가 증명되지 않은 범주는
여전히 보류될 수 있다. 유효 입력이 있는 범주의 독립 게시, 정상 0과 실패, 이전 유효
범주의 원래 identity, pointer 전환 직전 장애·멱등성은 기존 24개 수용 사례 및 edge 검사로 보존했다.

writer는 `market_issue_narrative.main`이 실제 입력 scout JSON에 narrative를 병합하는
경로를 합성 파일로 재현했다. 따라서 stage manifest에 그 **구체적인 두 쓰기 경로**만
선언했다. allowlist/ignore pattern은 늘리지 않았다. 구간 스냅샷은 변경 관측이지
프로세스 귀속 증거가 아니라는 메타데이터를 추가했다. prediction 단계의 나머지 3개
경로는 제공 자료에서 redacted여서 귀속/위반을 확정할 수 없다. 미확정 writer 차단은 유지한다.

운영 기준은 2026-09-09 08:06 KST 감사 표본이다. 이후 운영 상태를 직접 조회하지 않았다.
postdeploy 9회 partial/범주 포인터 0이라는 과거 관측을 이번 수정의 성공으로 바꾸지 않는다.
최근 8,000 agent runs·48시간 부분 표본·관측 이름 99개를 전체 등록/스케줄 목록으로 일반화하지 않는다.

## API 호환과 보호

`stage.status`, agent_runs status, `returncode`, 필수/선택 실패 배열은 기존 소비자와
보호를 위해 유지한다. additive process/semantic 필드가 정확한 표시의 기준이다.
`failure_count`는 이제 프로세스 실행 실패 수이고 `counts_version=execution_semantics.v2`를
함께 제공한다. `process_failure_count`, `semantic_failure_count`, `partial_result_count`,
`watch_count`, `gate_problem_count`, `process_failed_agents`가 구분을 제공한다.
기존 `failed_agents`, `required_failure_count`, `optional_watch_count`는 호환용 주의 대상
집계여서 `failure_count`와 길이가 같다는 가정은 하면 안 된다.

core partial은 게시 판정 완료이므로 프로세스 성공/의미 partial이다. core 저장 실패는
실행 실패이며 기존 last-good을 유지한다. 추천 자격은 별도 보호 판정으로 결정한다.
critic/regime/risk/committee/lifecycle, SQLite BEGIN IMMEDIATE/원자 포인터, lock/cron,
서비스/auth/URL, 주문 경로와 정책 설정은 바꾸지 않았다. DB 이관/삭제/VACUUM은 없다.

## 실제 검증과 범위

- 영향 범위 Python 109개 통과. 마지막 process/postflight 분리 후 관련 58개를 재검증해
  통과(새 검사 포함, 중복을 합산하지 않음). 총 고유 검사는 110개다.
- 그 안에 원래 수용 사례 24개, lifecycle 25개, HTTP/API/auth와 asset/loading 회귀가 포함된다.
- Node 실제 renderer 회귀 44개 통과. 별도 동일 생산자 게시 fixture의 추천/이슈/급등
  세 범주를 실제 renderer로 확인했다. 브라우저 layout 증거는 아니다.
- 기준/후보 111개 비교 모두 정확히 기존 `test_trade_gate_never_promotes_committee_support`
  한 건 실패. watch/research_watch 차이이며 trade_eligible=False 유지. 예상값이나 보호를 낮추지 않았다.
- 실제 프로세스 대신 합성 출력 계산을 사용하되 recommendation main의 실제 직렬화/
  저장 호출문과 파일을 실행했다. recommendation DB adapter는 가로채 저장 payload를 확인했고,
  evidence DB는 격리된 실제 SQLite다. 실제 운영 추천 계산/계좌 DB를 실행한 결과는 아니다.
- 변경 Python의 3.12 문법 파싱과 최소 patch 적용/역적용 bytes 검증 통과.
  실행 환경은 supplied Mac Python 3.14.7/Node 24.15.0. Ubuntu 3.12 runtime QA는 operator 몫이다.
- 최종 cache seal 전 키 불일치를 회귀가 검출했고 수정 후 통과했다.
  초기 합성 SQL placeholder 오류도 fixture 수정 후 통과했다. 이전 실패 로그는 보존했다.

결과: `artifacts/recovery/validation-results.json`, `postflight-tests.log`,
`final-targeted-tests.log`, `node-tests.log`, `producer-publication-receipts.json`,
`producer-render-results.json`, `package-verification.json`.

## Operator 인계와 다음 단계

실행 명령·변경분 적용/되돌리기·읽기 전용 관측은 `artifacts/recovery/OPERATOR.md` 및
README의 최신 복구 절을 사용한다. 브라우저 worker는 기존 sandbox 제한 때문에 실행하지 않았다.
기존 허용된 operator 브라우저에서 `--recovery` harness(기존 28개+조직 상태 1개)를
실행하고 스크린샷을 확인해야 한다. 우회/설치/생산 API 호출은 필요 없다.

독립 QA 및 배포 후 자연 한 회차에서 원본 cycle/stage, 범주 pointer/보류,
process/semantic/eligibility, 원장/신규 승인, 무결성 안전 보존본, context 완료/부분,
writer 실제 경로와 시각을 확인한다. 자연 성공 확인 전 운영 정상이라고 표시하지 않는다.

그 검증이 끝난 뒤 단계3b 조회 API 모듈화를 이어갈 수 있다. 이번에는 시작하지 않았다.
경계는 `app/main.py`의 읽기 전용 라우터·순수 projection·artifact reader다. route/auth/root
path, 응답 schema/unknown·0·last-valid, freshness 재평가/원본 시각, UI 18개 소비처,
현재 실패 baseline을 동결한 회귀 기준으로 삼는다. 첫 추출에서는 쓰기 경로/추천 계산/
저장 schema/연구 승인 루프를 옮기지 않는다. 이후 연구·개선 루프, 추천/저장소 분리 순서는
유지하며 operator가 이 후보를 검증·배포하는 동안 같은 파일의 다음 작성자를 만들지 않는다.
