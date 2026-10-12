# paper-trader 투자 에이전트 PRD

버전: 0.1 / 기준일: 2026-09-09 / 제품 책임자: 사용자 / 실행 책임자: 동일 Native Goal

이 문서는 제품 요구사항 정본이다. [승인 입력 기준선](../../PRD_BASELINE_20260909.md)과 [현재 Goal](../../GOAL_BRIEF.md)을 반영한다. 입력 사본과 과거 WHOLE/M5 명세는 증거로 보존하며 현행 실행 목록으로 병행 관리하지 않는다. 현재 범위는 P0 문서 정렬뿐이며 P1 런타임 구현을 시작하지 않는다. 기존 구현·운영·성과의 상태는 각 증거와 관측 시각을 따른다.

## 1. 제품 목적과 사용자

사용자가 정한 자금과 위험 한도 안에서 투자 판단·주문·성과 평가를 자동으로 수행하고, 제한된 관리만으로 지속 가능한 수익을 추구하는 투자 에이전트를 만든다.

상위 목표는 경제적 자유에 기여하는 것이다. 첫 사용자는 본인 자금의 투자 판단과 운영을 위임하려는 사용자다. 제품은 정보 수집·분석·매수/매도/보류 판단·위험 검사·실행·성과 평가·운영 상태 확인을 연결한다. 수익은 보장하지 않으며, 기능 완성과 투자 성과를 분리한다.

추천종목·이슈·급등주는 판단에 쓰이는 근거 범위다. 터미널 UI는 판단·손익·위험·실패를 이해하고 통제하는 화면이다. 블로그·분석 서비스 판매·방문자 확보는 현재 핵심 성공 지표에서 제외하고 별도 사업 후보로 보관한다. 파일/템플릿 판매는 사용자 제외 요청을 유지한다.

## 2. 성공 기준과 현재 미정 사항

| 구분 | 평가 기준 | 판정 조건 |
|---|---|---|
| 수익성 | 비용을 반영한 실현·미실현 손익, 순수익률, 비교 기준 결과 | 모의/실제 결과를 구분한다. 외부 입출금은 수익으로 집계하지 않는다. 기간·비용·비교 조건이 부족하면 미판정이다. |
| 손실 통제 | 최대 낙폭, 설정한 노출·손실 한도 위반, 정지·복구 결과 | 한도와 계산 기준을 평가 시작 전에 고정한다. 미설정 값을 임의로 채워 실거래를 허용하지 않는다. |
| 자율성 | 사용자 개입 횟수·시간, 운영 실패·복구, 추가 운영 비용 | 관측하지 않은 시간·비용은 0이 아니다. 거래가 없는 정상 보류와 처리 실패를 구분한다. |
| 검증 가능성 | 판단→위험 판정→주문 의도→체결/미체결→평가의 식별자 연결 | 당시 사용 가능한 입력·전략·정책·비용 버전으로 추적 가능해야 한다. 사후 수정은 이력으로 남긴다. |

수익 목표, 최소 평가 기간/표본, 비교 기준, 운용 자금, 종목/시장 범위, 손실·노출 한도, 허용 관리 시간은 아직 투자 운용 기준으로 확정되지 않았다. 현재 개발에 쓰는 예제와 합성 값은 사용자 운용 한도의 승인이 아니다. 미정 사항은 준비 작업을 막지 않지만 해당 조건의 성과 판정 또는 실거래 전환을 막는다.

## 3. 단계와 실행 범위

- **P0 현재 작업 — PRD 관리 기준선:** 이 PRD를 정본으로 등록하고, 아래 요구사항의 실제 담당 모듈·기존 검사·미구현/미검증 범위를 연결한다. 다음 P1 작업의 범위와 완료 기준을 작성한다. 문서 및 프로젝트 안내만 변경한다.
- **P1 다음 개발 후보 — 모의투자 검증 경로:** 고정한 판단 하나를 모의 주문/체결·비용·성과까지 연결하는 최소 경로를 만든다. 기존 가격 변화 관측이 주문/체결이나 포트폴리오 손익을 이미 구현한 것인지 먼저 구분한다. 정확한 변경 범위는 P0의 좁은 확인 결과로 확정한다.
- **P2 이후 검증 — 반복 모의 운영:** 전략·평가 기준을 사전에 고정하고 이후 관측으로 수익·손실·관리 부담을 평가한다. 짧은 합성 검사 또는 과거 결과에 맞춘 변경은 수익성 입증이 아니다.
- **P3 향후 전환 — 제한된 실거래:** 계정·시장·자금·위험 한도·시작/중단 조건과 구체적인 실주문 권한이 정해진 뒤 별도 검증한다. 이 PRD 승인과 P0 실행은 실주문, 계좌 조회, 브로커 호출, 인증정보 접근 또는 거래 모드 전환 승인이 아니다.

현재 운영 중인 웹·일일 cycle·기존 보호성 거래 감시는 P0에서 변경하지 않는다. 정기 운영이 활성이라는 사실은 현재 제품에 실거래 기능이 있다는 증거가 아니다.

## 4. 요구사항과 수용 기준

| ID | 요구사항 | 수용 기준 |
|---|---|---|
| PT-001 | 판단·평가 기준 고정 | 전략/정책 버전, 입력 범위, 평가 기간, 비용 가정, 비교 기준을 결과 관측 전에 기록한다. 결과를 본 뒤 바꾸면 새로운 평가로 구분한다. |
| PT-002 | 판단 근거 연결 | 추천·이슈·급등주와 판단 ID가 연결된다. 출처·원본 기준 시각·사용 시각·사실/해석/가설을 추적한다. 시간 순서만으로 인과나 투자 우위를 확정하지 않는다. |
| PT-003 | 분석과 조회 분리 | 분석 저장소와 조회 저장소를 분리한다. 완료 결과만 원자 게시하며, 분석 실패/중단 중에도 마지막 완료 결과와 그 원래 시점을 조회할 수 있다. 조회가 분석을 시작하지 않는다. |
| PT-004 | 판단과 거래 실행 분리 | 매수·매도·보류 판단은 주문 의도와 구분한다. 위험 검사와 실행 모드 확인을 거쳐야 주문 단계로 진행한다. 처리 실패/자료 부족은 주문 성공이나 정상 보류로 위장하지 않는다. |
| PT-005 | 위험 한도와 정지 | 필수 자금/노출/손실 한도·데이터 조건을 확인하고 위반 시 위험을 늘리는 신규 주문을 차단한다. 기존 주문 취소·위험 축소·보호성 감시는 정해진 별도 정책에 따른다. 정지·재시작·중복 요청·응답 불명 상황을 검증한다. 분석 자격 검사를 포트폴리오 위험 통제로 간주하지 않는다. |
| PT-006 | 추적 가능한 모의 주문·체결 | 주문 의도, 가정한 체결 시점/가격, 수량, 비용, 미체결/부분체결, 결과의 연결을 유지한다. 체결 가정을 명시하고 알 수 없는 체결은 성공으로 만들지 않는다. 재처리해도 동일 주문/체결이 중복되지 않는다. |
| PT-007 | 비용 포함 성과 평가 | 실현/미실현 손익·순수익률·최대 낙폭·거래 수·비교 결과를 같은 평가 범위로 계산한다. 판단 뒤 가격 변화를 실제 체결 수익이나 포트폴리오 수익으로 부르지 않는다. 미관측·누락·평가 불가는 0이 아니다. |
| PT-008 | 저관리 운영과 복구 | 최근 정상 완료, 현재 실행, 실패 이유, 복구 시도 및 사용자 개입을 확인한다. 중복 실행과 공급자 제한을 존중하며, 응답이 불명확한 거래를 무조건 재전송하지 않는다. |
| PT-009 | 기록·인증·모드 경계 | 기존 실제 기록·인증·보호성 감시는 보존한다. 모의/실거래 저장 및 실행 경로를 구분한다. 실거래의 미정 필수 조건이나 권한이 있으면 전환하지 않는다. |
| PT-010 | 판단을 이해하고 통제하는 UI | 모의/실제, 최신/오래됨, 완료/부분/실패/보류가 구분된다. 근거와 평가 결과를 연결하고 지정한 데스크톱·모바일 화면에서 주요 내용과 조작이 겹치거나 잘리지 않는다. |

## 5. 요구사항과 구현의 연결

<a id="module-map"></a>

아래는 v0.1의 요구별 현재 모듈 지도다. **구현 있음**은 해당 지원 경로에 한정하며 요구 전체 충족을 뜻하지 않는다. **미구현**은 현재 제품 경로에 책임 모듈/상태가 없다는 뜻이다. **미검증**은 코드 또는 예제가 있어도 실제 입력/운영/평가 증거가 부족한 상태다. 등록·로컬 구현·검사·배포·회차 관측·투자 성과는 서로 다른 단계다. 아래 검사 경로는 기존 증거를 재사용하며 P0에서 실행하지 않았다.

| ID | 담당 모듈·실제 책임 | 기존 검사·증거 | 현재 구현 상태 | 실제 관측 상태 | 남은 간격 |
|---|---|---|---|---|---|
| PT-001 | [domain](../terminal/domain.py)의 ID/버전, [analysis](../terminal/analysis.py)의 정책·입력 hash, [auto_performance](../terminal/auto_performance.py)의 `make_decisions` 비용·가격 기준 고정 | [test_autonomy](../tests_terminal/test_autonomy.py) `test_cost_fixed_and_revision_holds_with_last_valid_result`; E1 | 정책·판단 당시 비용·입력 연결은 구현. 평가 캠페인의 사전 기간·비교 기준·자금 고정은 미구현 | E2의 게시 관측은 평가 계획 검증이 아님 | 평가 ID/전략/기간/비교 기준/비용·통화·초기자금 선언과 사후 변경의 새 평가 구분 필요 |
| PT-002 | [acquisition](../terminal/acquisition.py), [news_entities](../terminal/news_entities.py), [events](../terminal/events.py), [producer](../terminal/producer.py), [query](../terminal/query.py)의 원문 이름·다대다·근거/판단 연결 | [test_news_link](../tests_terminal/test_news_link.py) `test_real_rss_to_bidirectional_query_with_original_name_evidence`, `test_decision_uses_commit_observation_not_evaluation_and_rejects_intervening_bar`; E1 | 세 범주 근거 연결·원문 시각·실제 게시 후 판단 시각 구현. 기업 이름 연결은 인과 확정이 아님 | E2 뉴스300/기업연결8 관측. 실제 가격 추천과 완전한 거래 판단 연결은 미검증 | 주문까지 decision_id 연결 확장. 가격 제한으로 실가격 근거 경로의 운용 확인 남음 |
| PT-003 | [analysis_store](../terminal/analysis_store.py) 분석/outbox, [publication](../terminal/publication.py) 짧은 조회 DB 트랜잭션·멱등 영수증, [query](../terminal/query.py) readonly | [test_publication](../tests_terminal/test_publication.py) `test_transaction_failure_last_good_and_outbox_recovery`, `test_query_while_analysis_write_locked_and_readonly_enforced`; [test_product](../tests_terminal/test_product.py) `test_http_auth_assets_root_path_and_pure_get`; E1/E3 | 분리·원자 게시·마지막 유효 보존 구현 및 합성 검사. 전체 요구의 반복 운영 충족은 미검증 | E2 부분 회차 게시. 저장 장애를 실제 운영에서 주입한 증거는 없음 | P1 체결/평가 projection도 같은 원자 게시·재처리 경계 사용. 범주 만료 배너는 PT-010과 별도 보완 |
| PT-004 | [qualification.evaluate](../terminal/qualification.py) 연구 자격, [service.cycle](../terminal/service.py) 분석/게시 조합. [execution.supervise](../terminal/execution.py)는 프로세스 관리 | [test_prices](../tests_terminal/test_prices.py) `test_forged_pass_price_shortage_and_scope_failure`; [test_execution](../tests_terminal/test_execution.py) `test_semantic_blocked_is_not_process_failure_or_unknown` | 연구 recommend/hold/blocked와 배치 결과 구분은 있음. 매수·매도·보류→주문 의도→거래 실행 모드 검사는 미구현 | 배치 partial/잠금 해제(E2)는 주문 실행 증거가 아님 | P1 paper 전용 주문 의도·위험 receipt·체결 상태 연결 필요. 배치 execution을 거래 실행기로 부르지 않음 |
| PT-005 | [qualification](../terminal/qualification.py) 가격·거래량·변동 위험, [policy](../terminal/policy.py) 자료 유효성, [execution](../terminal/execution.py) 배치 중지 | [test_autonomy](../tests_terminal/test_autonomy.py) `test_stale_out_of_range_collection_contradiction_and_hash_forgery`; [test_execution](../tests_terminal/test_execution.py) `test_paused_missing_malformed_unknown_policy_never_starts_child`; E1 | 자료/분석 보호 있음. 현금·포지션·미체결 예약 노출·손실 한도 기반 주문 위험 통제는 미구현 | 실제 사용자 한도/정지·취소 정책 미정. 분석 검사 통과로 갈음 불가 | P1 합성 자금/노출/손실·예약액 검사와 정지 후 신규 위험 차단. 실거래 취소/위험 축소는 P3 별도 정책 |
| PT-006 | [paper_store](../terminal/paper_store.py) `capture/put_prices/save_results`는 판단·가격·정정·관측 결과 저장. 주문 의도/수량/현금/체결을 소유하는 모듈 없음 | [test_autonomy](../tests_terminal/test_autonomy.py) `test_automatic_first_wait_next_completion_and_reexecution`; [test_news_link](../tests_terminal/test_news_link.py) `test_same_price_split_metadata_correction_blocks_but_unrelated_raw_change_does_not`; E1 | 가격 관측 멱등 저장 있음. 모의 주문·체결/부분/미체결과 잔고 원장은 미구현 | 실제 체결 또는 모의 주문 실행 증거 없음. 과거 archive 행도 새 구현 증거 아님 | P1의 주 대상: intent/fill/현금·포지션 변경·정정 이력·중복 방지 |
| PT-007 | [auto_performance.calculate](../terminal/auto_performance.py) 가정 종가 대비 후속 가격 변화, [performance.evaluate](../terminal/performance.py) 합성 수동 관측, [paper_store](../terminal/paper_store.py) bounded projection | [test_autonomy](../tests_terminal/test_autonomy.py) `test_normal_zero_is_not_missing_data_or_waiting`; [test_provider_throttle](../tests_terminal/test_provider_throttle.py) `test_price_limit_retains_last_good_original_identity_decisions_and_return`; E1 | 왕복 비용을 뺀 관측 수익률 있음. 주문 기반 실현/미실현 손익·자본 수익률·최대 낙폭·거래 수·동일 범위 비교는 미구현 | 합성 4.8%는 테스트 결과. 실제 입력 성과·수익성은 미검증 | P1 체결/잔고/equity 기반 평가. 외부 입출금 제외, 누락은 미평가, 기존 관측과 집계 분리 |
| PT-008 | [execution](../terminal/execution.py) 중지·잠금·timeout·종료 receipt, [provider_throttle](../terminal/provider_throttle.py) host 대기, [service.recover](../terminal/service.py) 게시 복구 | [test_provider_throttle](../tests_terminal/test_provider_throttle.py) `test_twelve_quotes_stop_after_one_429_and_independent_rss_publishes`, `test_persisted_cooldown_in_new_cycle_then_one_normal_request_at_expiry`; [test_execution](../tests_terminal/test_execution.py) `test_old_report_is_not_new_success`; E1/E2 | 배치·공급자 제한/부분 상태 구현. 거래 응답 불명 재조정 및 개입 시간/비용 측정은 미구현 | E2 429 1회 뒤11요청 중지·잠금 해제·매일17:10 예약 활성. 다음 반복 회차는 관측하지 않음 | P1 주문 commit/retry 복구를 멱등 검증. 저관리 수준은 P2 기간 관측 필요 |
| PT-009 | [auth](../terminal/auth.py), [web](../terminal/web.py), [archive](../terminal/archive.py), [migration](../terminal/migration.py); `service.observe`는 수동 verified 입력을 격리 합성에 제한 | [test_product](../tests_terminal/test_product.py) `test_http_auth_assets_root_path_and_pure_get`; [test_autonomy](../tests_terminal/test_autonomy.py) `test_no_manual_verified_flag_in_production`; [test_archive](../tests_terminal/test_archive.py); E1/E3 | readonly archive/기존 인증 형식/paper 경계 구현. 실거래 계정·권한·브로커/모드 전환은 미구현·미승인 | E2 기존 인증500은 잔여 결함. 보호성 감시 보존은 경계 요구이며 P0에서 실행 상태를 재조회하지 않음 | P1 paper 전용 namespace와 live 거절 유지. 실제 계정·실주문 조건은 P3에서 별도 확정 |
| PT-010 | [assets/components](../terminal/assets/components.js), [assets/views](../terminal/assets/views.js), [query](../terminal/query.py): 개요/근거/관측 성과/운영 표시 | [test_ui](../tests_terminal/test_ui.mjs), [browser harness](../tests_terminal/browser.mjs), E1 renderer7/E3 과거 UI 검사 | 근거·부분/실패/정상0·과거 게시 표현 구현. 주문·현금·포지션·포트폴리오 통제 UI는 미구현 | E2 18:03 공개 UI 전환. 이슈 묶음 만료 배너 문제 남음. P0의 새 화면 검사는 없음 | P1 기존 성과 화면 안에 paper 실행/잔고/평가 최소 표시. PT-003/008 연계 만료/상태 결함은 별도 후보 |

### 기존 증거와 시점

- **E1 — 로컬 고정69개, 2026-09-09 19:33 KST 완료 기록:** [M5 복구 보고서](../../M5_PROVIDER_THROTTLE_IMPLEMENTATION_REPORT.md), [검증 결과](../../artifacts/m5-provider-throttle/validation-results.json), [release 검증](../../artifacts/m5-provider-throttle/release-verification.json), [고정 source manifest](../../artifacts/m5-provider-throttle/final-candidate/source-manifest.json). Python50·실제 renderer Node7, forward/rollback/bundle 검증의 기존 기록이다. 배포 recovery68 대비 마지막 복구는 검사/문서만 변경했고 런타임 동일로 기록됐다. P0의 새 실행 결과가 아니다.
- **E2 — operator 관측 인계:** [현재 Goal](../../GOAL_BRIEF.md), [operator 전달 기록](../../artifacts/m5-provider-throttle/operator-reported-status.json). 2026-09-09 18:03 KST UI 전환, 18:04 뉴스300/기업연결8/가격429 1회 후11개 중지/partial·잠금 해제. 일일17:10 KST cycle 활성, 다음 계획은9/10. 미래 예약은 수행 사실이 아니다. worker는 운영에 재접속하지 않았다.
- **E3 — 이전 한정 검증:** [뉴스 연결 보고서](../../M5_NEWS_LINK_IMPLEMENTATION_REPORT.md), [뉴스 검증](../../artifacts/m5-news-link/validation-results.json), [M5 입력 연결 보고서](../../M5_INTEGRATION_FIX_REPORT.md). 독립 Ubuntu/Chrome 수치는 해당 후보·해상도·시점의 증거만 뜻한다. 현 PRD의 모의 주문/포트폴리오 요구가 통과한 증거로 옮기지 않는다.

현재 소스에서 `paper_store.initialize`의 테이블은 auto_paper_decisions/prices/price_revisions/adjustments/results/current/meta다. `auto_performance.calculate`는 기준 가격 비율에서 비용을 빼며 체결 수량·현금·포지션을 계산하지 않는다. `service.observe`의 별도 수동 입력도 합성 격리에 한정된다. 이것이 PT-004/006/007을 미구현 또는 부분으로 분류한 직접 근거다.

## 6. 현재 P0 완료 조건

1. `docs/PRD.md`가 제품 요구사항 정본이며 목적·10개 요구 ID·현재/다음 범위·미정 조건·변경 기록을 포함한다.
2. 10개 요구 모두 실제 모듈과 증거 또는 미구현 사유로 연결된다. 등록/구현/검증/배포/운영 관측/투자 성과를 구분한다.
3. `AGENTS.md`와 README의 첫 안내가 PRD와 모듈 지도를 가리킨다. 새 요구는 다음 후보, 현재 범위의 결함은 해당 요구 ID에 연결하는 규칙을 반영한다. 기존 paper-only 및 운영/보안 경계는 유지한다.
4. 다음 P1의 목적·관련 요구 ID·변경할 최소 모듈·입출력·검사·미정 사항을 한 절로 확정한다. 새 전략/공급자/조직/전체 UI 개편을 자동 추가하지 않는다.
5. 변경 목록과 문서 참조 점검을 기록하고 `status.json`에 P0 완료를 보고한다. 런타임/운영/계좌/예약 변경이 없음을 확인한다. 새 테스트 프레임워크나 전체 회귀를 돌릴 필요는 없다.

P0 완료는 PRD 기준선 완료다. 투자 에이전트 전체 완성, 실거래 가능, 수익성 입증으로 표시하지 않는다.

## 7. PRD 변경 규칙

- 작업은 `PRD 버전 + 관련 요구 ID + 이번 완료 조건`을 참조한다. 실제로 달라진 요구와 관련 모듈만 읽고 갱신하며, 구체적인 영향이 확인되면 조사 범위를 넓힌다.
- 새 아이디어는 다음 후보에 넣는다. 기존 요구를 충족하는 결함은 현재 작업에서 처리한다. 사용자의 명시적 우선순위/방향 변경은 교체되는 범위와 이유를 적고 반영한다.
- 현재 범위의 정상적인 구현 선택마다 승인을 다시 요구하지 않는다. 실거래 등 새로운 구체 권한이 필요한 단계는 필요한 결정안을 먼저 완성한다.
- 수용 기준을 결과에 맞춰 약화하지 않는다. 요구 의미가 바뀌면 버전·날짜·이유·영향 ID를 기록하고 기존 기준/결과는 보존한다.
- 모듈화의 완료 기준은 변경 책임과 입출력 경계가 명확해지는 것이다. 전체 리팩토링을 기본 작업으로 사용하지 않는다.
- 한 번에 현재 작업 하나를 유지한다. 문서 수·파일 수·검사 수·프로세스 생존을 제품 가치나 투자 성과로 평가하지 않는다.

## 8. 다음 후보와 변경 기록

우선 후보: P1 모의 주문·체결·평가의 실제 간격 해소. 실제 시세 공급자 제한, 기사 묶음 만료 배너, 기존 인증 500은 기존 관측 이슈이며 관련 요구와 영향만 연결한다. 이번 P0에서 운영 재요청이나 결함 수정을 시작하지 않는다.

변경 CR-001 / 2026-09-09: 사용자가 최종 목적을 저관리 자동 투자 에이전트로 명확히 하고 PRD 관리와 Goal 정렬을 승인했다. 기존 분석 도구·게시 중심의 목표를 이 목적의 지원 기능으로 배치했다. 판매 수금/방문자 지표를 본 제품의 주 지표로 사용하지 않는다. 이전 기록과 비용·실패·보류 이력은 보존하며 실거래 권한은 확대하지 않았다.

변경 CR-002 / 2026-09-09 / v0.1 초기 정본 반영: PT-001–PT-010을 기존 모듈·검사·시점 있는 증거·남은 간격에 매핑했다. P1은 아래의 paper 전용 최소 거래 경로로 명세했다. 요구 의미와 수용 기준은 입력 기준선을 유지한다. WHOLE/M5 연속 구현은 현재 P0 범위가 아니며 P1 코드는 이번에 작성하지 않는다.

## 9. 다음 P1 최소 작업 명세 — 아직 실행하지 않음

### 목적·범위

PT-004/005/006/007을 중심으로, PT-001/002/003/008/009/010의 기존 경계를 유지한다. **검증된 게시 판단 하나 → 위험 판정 → 모의 주문 → 가정 체결 → 현금/포지션 → 평가**를 합성 입력에서 끝까지 연결한다. 한 통화·한 종목·현금 매수 후 전량/일부 매도·공매도/신용 없음으로 시작한다. 주문 없이 보류하는 경로도 포함한다. 종목 선정 알고리즘·새 전략·공급자·조직·전체 UI 개편은 추가하지 않는다.

P1은 기존 `automatic-eod` 관측을 체결로 바꾸지 않는다. 별도의 `paper_simulation` 평가 ID/문서 종류로 구분하며 archive·기존 판단/가격 관측의 원래 의미를 보존한다. 기존 분석 DB의 작은 별도 테이블과 조회 DB 투영을 사용하며 새 서버/DB/범용 실행 프레임워크를 만들지 않는다. 최초 P1 검증은 합성 자료·명시적 격리 명령만, 운영 cycle·예약에 자동 연결하지 않는다.

### 최소 책임 모듈과 입출력 (신규 경로는 예정이며 현재 파일이 아님)

| 경계 | 최소 변경 후보 | 입력 → 출력 / 제한 |
|---|---|---|
| 계약·조합 | 기존 `terminal/domain.py`, `terminal/service.py`, `terminal/cli.py` | 버전 있는 평가 선언·실제 게시 receipt/record/decision ID → paper 전용 시뮬레이션 명령. 기존 `cycle`/`observe`의 결과 의미는 유지. CLI의 `--isolated`만으로 가격·위험 검증을 생략하지 않음 |
| 주문 전 위험 | 신규 예정 `terminal/paper_risk.py` | 사전 고정 한도·현금·보유/예약 노출·손실·자료 유효성·paper 모드 → 통과/보류/실패 receipt와 이유. 연구 자격 receipt를 계좌 위험 pass로 복사하지 않음 |
| 가정 체결 | 신규 예정 `terminal/paper_execution.py` | 위험 receipt와 불변 buy/sell intent·이후 완료 가격·명시 체결/수량/비용 가정 → fill/partial/unfilled/unknown. 외부 IO·브로커·계정·주문 API 없음 |
| 상태 저장·복구 | 신규 예정 `terminal/paper_order_store.py`; 기존 `service.initialize`에서 명시 초기화 | intent/risk/fill/잔고 변경·outbox를 분석 DB에 원자 저장. intent_id/fill_id의 유일성과 예약 금액으로 중복 차감 방지. 기존 `paper_store`는 가격 관측 소유를 유지 |
| 평가 | 신규 예정 `terminal/paper_portfolio.py` | 고정 평가 선언·현금/체결·시점별 유효 평가 가격 → 실현/미실현 손익·equity·순수익률·최대 낙폭·거래 수·동일 범위 benchmark. IO 없는 계산. 미확인 입력은 null/미평가 |
| 게시·표현 | 기존 `publication.publish_document`, `query.documents`, `assets/views.js`/공통 요소 재사용 | 불변 평가 버전과 현재 요약을 게시. 기존 성과 화면 안에 paper·가정 체결·수량/현금/포지션·보류 이유·평가 범위 표시. GET이 계산하지 않음. generic 조회 API로 충분하면 새 endpoint를 만들지 않음 |

기존 batch `execution.py`는 작업의 lease/중지/timeout만 맡는다. P1 구현 시 거래 상태를 여기에 섞지 않는다. 위 후보 밖 편집은 실제 입출력 의존이 확인될 때 이유·영향 ID를 기록한 뒤 좁게 조정한다.

### 고정할 데이터·전이 계약

1. 평가 선언: evaluation_id, mode=paper, strategy/policy/input/cost/fill-model 버전, 초기 합성 자금·통화·종목, 평가 기간·비교 기준·출금/입금 정책을 관측 전에 고정한다. 변경은 새 평가 ID다. 운영 자금 승인이 아니다.
2. 판단/의도: publication_id/record_id/decision_id와 실제 게시 확인 시각, 판단 당시 이용 가능한 source hash/collected_at, buy/sell/hold·수량·유효기간·위험 receipt를 고정한다. 보류·부적격·만료·자료 실패는 주문 의도를 만들지 않는다. 매도는 기존 paper 보유량 이내이며 청산 시점/규칙도 평가 전에 명시한다.
3. 체결: 가정은 **의도 이후 첫 사용 가능한 완료 봉의 가격을 참고한 모의 체결**로 표시한다. 의도 이전 종가에 소급 체결하지 않는다. 원본 봉/마감/수집/확인 시각·통화·조정 기준을 분리하고 수량 상한·부분체결·잔량 유효기간·비용을 명시한다. 단지 가격이 있다는 이유로 전량 체결을 확정하지 않는다. 미정 가정은 unknown/보류다.
4. 현금/포지션: 체결 이벤트와 수수료·예약/해제를 같은 트랜잭션으로 반영한다. 매수 비용 포함 가용 현금 부족, 포지션/총노출/손실 한도 초과, 중복 매도·음수 포지션을 차단한다. P1은 신용·공매도·환전·실제 외부 입출금을 지원하지 않는다. 합성 입금이 있으면 투자 수익에서 제외한다.
5. 복구: 처리 중단은 pending/unknown으로 남기고 저장된 intent/fill/게시 영수증을 먼저 대조한다. 같은 요청을 새 체결로 재전송하지 않는다. 위험 증가 중지와 취소/잔량 해제는 별도 전이로 테스트한다. 사후 정정은 최초 자료를 덮지 않고 영향 있는 가격/기준 변경의 평가를 보류한다.
6. 평가: 체결당 비용을 한 번 반영하고 실현/미실현·현금·포지션·equity를 함께 대조한다. 동일 평가 기간/통화의 사전 고정 benchmark와 비교한다. 거래 수는 fill 수와 정의를 구분한다. 평가 시점 누락은 낙폭0/수익0을 만들지 않으며 기존 완료 평가와 최신 실패를 분리 게시한다.

### P1 최소 수용 검사 (예정)

| 사례 | 검증할 계약 / 요구 |
|---|---|
| S1 매수→부분/전량 매도 양성 | 게시한 판단 하나에서 ID와 원문 시점을 유지해 위험·의도·체결·현금·포지션·비용·실현/미실현 평가까지 재조회로 확인 (PT-001/002/004/006/007) |
| S2 실패와 정상 보류 | 정상 hold/0주문, 자료 누락/만료, 가격429, 비용·한도 미정, mode=live 요청을 구분하고 위험 증가/주문 생성을 막음 (PT-004/005/009) |
| S3 미래 정보·위조 | 판단/의도 이전 봉·수집 시각 모순·위조 source hash·통화/가격 기준 변경·미완료 봉을 체결 근거로 거절 (PT-001/002/006) |
| S4 위험·체결 상태 | 수수료 포함 현금 부족·예약액 포함 노출 초과·손실 중지·과매도; 부분체결/미체결/unknown/잔량 취소에서 현금 보존·이중 차감 없음 (PT-005/006) |
| S5 중단·재시도 | intent 커밋 후, fill/잔고 커밋 후, 평가 게시 후 중단 각각에서 같은 ID 재처리로 중복 주문/체결/수수료/게시가 없고 이전 완료 결과 유지 (PT-003/006/008) |
| S6 평가/조회/UI | 고정 합성 경로의 손익/equity/낙폭/비교를 독립 수작업 기대값과 대조. 입금≠수익, null≠0. 조회 DB readonly·분석 쓰기 중 일관성·paper 표시/가정/이전 유효 결과를 실제 renderer에서 확인 (PT-003/007/009/010) |

P1 완료는 위 경로의 코드·합성 검증·변경 영향/rollback 인계다. 실제 일일 반복 모의 운영의 평가 표본·관리 시간 측정은 P2이며 실거래는 P3이다. 검사 수나 합성 손익은 수익성의 기준이 아니다.

### 미정 조건·다음 후보

사용자 실제 운용 자금·시장/종목 범위·손실/노출 한도·허용 관리 시간·목표 수익·평가 기간/최소 표본·비교 기준은 아직 미정이다. P1 합성 검사에는 명시된 비운영 값을 둘 수 있지만 실제 운용 설정으로 자동 복사하지 않는다. 체결 수량/유동성 가정, 슬리피지·세금/수수료, 매도/정지·재시작 정책, 평가 주기와 benchmark 선정은 P1 평가 선언에서 값과 근거를 고정해야 하며 누락 상태도 수용 검사에 포함한다. 준비 문서는 진행할 수 있지만 이 값이 없는 실제 평가의 성공 판정이나 거래 전환은 불가하다.

기존 잔여 항목: 공급자 제한 해제 확인(PT-008/002), 실제 시세 기반 관측 검증(PT-001/007), 기사 묶음 만료 배너(PT-003/010), 기존 외부 인증500(PT-009/010). 실제 최소 valid_until/정책 hash 또는 middleware 원인이 완전히 대조되지 않은 부분은 미확인으로 유지한다. 현재 P0/P1 명세에 TTL 연장·운영 재수집·인증 변경·강제 실행을 포함하지 않는다. 새 작업으로 선정할 때 해당 요구 ID와 별도 완료 기준을 붙인다.
