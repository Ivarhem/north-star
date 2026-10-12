# paper-trader 투자 에이전트 PRD

버전: 0.1 / 기준일: 2026-09-09 / 제품 책임자: 사용자 / 실행 책임자: 동일 Native Goal

CR017 / 2026-09-18 / PT-007·008: 사용자 요청으로 [Polestar 기준의 기능 시드](seed-map.md)를 정리하고 관측 근거 검증·계산을 DB/게시 orchestration에서 분리한다. 제품 요구·결과 의미·현재 정책·기존 기능은 유지한다. 이번 로컬 리팩터링의 작성자는 현재 승인된 사용자 세션이며 기존 native Goal/컨트롤러 소유권은 변경하지 않는다. 수용 범위는 [작업 명세](task-specs/2026-09-18-modular-seeds.md)다. 기존 PRD 미구현 항목은 단위별 다음 후보로 관리한다.

CR016 / 2026-09-18 / PT-002·003·008·010: 사용자 승인으로 한국장 전용 수집·분석, 독립 검증 후 20거래일 수익률 순위, 한국시간 하루 최대10종목 최초 게시 명단 고정을 적용한다. 기존 추천/선정 보존 범위는 이 명시 정책에서만 변경한다. 원문·시각·위험·연구가격의 선정 비사용과 US 과거 이력은 유지한다. 같은 후보군의 발굴 점수는 비교 관측이며 옛 위원회 입력 부재는 평가 불가다. [CR016 명세](task-specs/2026-09-18-kr-daily-selection.md)를 따른다. 실제 배포·자연 실행·수익성은 별도 증거로 구분한다.

CR015 / 2026-09-18 / PT-002·003·010: 사용자 승인으로 [UI 설계](UI_DESIGN.md)의 핵심 정보 우선·상세 펼침·필터 비교표를 적용한다. 카드의 종목명/티커, 분석 기준가/기준일, 연구 목표/손절, 짧은 근거를 우선하며 기존 색상과 데이터 의미를 보존한다. CR011의 구체적 배치를 보완하되 추천 결과 상시 노출·상태 구분, CR014 가격 계약 및 모든 운영 경계는 유지한다. 수용은 [검증 명세](task-specs/2026-09-18-ui-readability.md)를 따른다. 로컬 화면 검증은 실제 배포·사용성 성과·수익 검증과 별개다.

CR014 / 2026-09-16 / PT-002·003·007·010: operator 관측 KR20/US47 추천의 모든 목표/손절은 원주가·기업행사 미확인으로 unavailable이었다. [동일응답 수정종가 연구계약](kis-research-levels.md)은 명시 kis_adjusted_close 정책과 기존 KIS provenance 검증에 한해서 새 버전 연구계획을 허용한다. 기존20완료종가/2R·최초기록 이후 경계·원주가 보류·Yahoo·과거 계획·선정/주문 비사용은 보존한다. 수용은 KR/US 실제 생산경로 합성 통합·숫자/한계 renderer·100봉의 마지막20·원주가 캐시/위조 거절·불변 저장·readonly/auth다. 기본정책과 운영은 미변경; 실제 수정주가 회차/숫자 게시/Chrome/수익성은 로컬 완료와 별개다. 모듈 변경은 research_price_plan과 components, 기존 parser/자격/회계는 유지한다.

CR013 calendar correction / 2026-09-15 / PT-002·003·008·010: 100일봉 수집에서 드러난 XKRX 06-03·07-17 휴장 누락을 [닫힌 세션 예외](calendar-corrections.md)로 보완한다. 수용 기준은 검토한 날짜만 요청기간 선정 전에 제거, 패키지 원본/보정 근거/hash 분리, 저장·캐시의 정확한 정책 identity, 다른 누락 거절, 빈 선언의 기존 동작 및 과거 기록 불변이다. 기존 review-01 146파일과 operator Python39/Node7/config37 증거는 보존한다. 새 합성 검사는 실제 provider 성공·전체 발굴 복구·배포·투자 수익 입증이 아니다. 운영 선택 정책을 제품 기본 정책으로 바꾸지 않는다.

이 문서는 제품 요구사항 정본이다. [승인 입력 기준선](../../PRD_BASELINE_20260909.md)과 [현재 Goal](../../GOAL_BRIEF.md)을 반영한다. 입력 사본과 과거 WHOLE/M5 명세는 증거로 보존하며 현행 실행 목록으로 병행 관리하지 않는다. P0/P1 완료 증거를 보존하고 사용자 후속 승인으로 아래 P2-A 합성 반복 실행 구현·격리 검증을 완료했다. P2-B/P3·운영 활성화는 현재 범위가 아니다. 기존 구현·운영·성과의 상태는 각 증거와 관측 시각을 따른다.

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

- **P0 완료 — PRD 관리 기준선:** 이 PRD를 정본으로 등록하고, 아래 요구사항의 실제 담당 모듈·기존 검사·미구현/미검증 범위를 연결한다. 다음 P1 작업의 범위와 완료 기준을 작성한다. 문서 및 프로젝트 안내만 변경한다.
- **P1 현재 완료·인계 — 합성 격리 모의투자 검증 경로:** 고정한 판단 하나를 모의 주문/체결·비용·성과까지 연결하는 최소 경로를 만든다. 기존 가격 변화 관측이 주문/체결이나 포트폴리오 손익을 이미 구현한 것인지 먼저 구분한다. 정확한 변경 범위는 P0의 좁은 확인 결과로 확정한다.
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

아래는 v0.1의 P1 반영 모듈 지도다. P0 당시 지도와 정본은 artifacts/p1-paper-simulation/baseline/source/docs/PRD.md 및 PRD_ALIGNMENT_REPORT.md에 보존한다. **구현 있음**은 해당 지원 경로에 한정하며 요구 전체 충족을 뜻하지 않는다. **미구현**은 현재 제품 경로에 책임 모듈/상태가 없다는 뜻이다. **미검증**은 코드 또는 예제가 있어도 실제 입력/운영/평가 증거가 부족한 상태다. 등록·로컬 구현·검사·배포·회차 관측·투자 성과는 서로 다른 단계다. E1–E3는 과거 증거이며 P1 검사는 이번 합성 격리 실행 결과다.

| ID | 담당 모듈·실제 책임 | 기존/이번 검사·증거 | 현재 구현 상태 | 실제 관측 상태 | 남은 간격 |
|---|---|---|---|---|---|
| PT-001 | [paper_risk.validate](../terminal/paper_risk.py), [paper_simulation](../terminal/paper_simulation.py): 평가/전략/가격정책/비용/기간/비교 선언 고정 | [P1 검사](../tests_terminal/test_paper_simulation.py) S2/S5 선언 불변·시간 순서; E1/P1 | 합성 평가 선언과 당시 게시 판단 연결 구현. 선언 변경은 새 ID | P1 합성만 검증. 실제 운용 기준 미정 | P2의 사전 평가 기간/표본/실제 비교 조건 및 사용자 운용 한도 확정 |
| PT-002 | [producer](../terminal/producer.py)/[news_entities](../terminal/news_entities.py)/[events](../terminal/events.py), [paper_simulation.anchor](../terminal/paper_simulation.py) → 판단/주문/fill 근거 ID | 기존 뉴스 연결 E1/E3 + P1 S1/S3 원문/시각/위조 | 원래 게시 record·decision·원문 hash·확인 시각을 P1 주문/성과까지 보존 | E2 뉴스300/기업연결8, P1 실제 거래 없음 | 실제 가격·투자 판단 운영 검증, 인과/우위는 미입증 |
| PT-003 | [analysis_store](../terminal/analysis_store.py), [paper_order_store](../terminal/paper_order_store.py), [publication](../terminal/publication.py), [query](../terminal/query.py) | 기존 publication/readonly E1/E3 + P1 S5/S6 원자 상태/outbox·역전 게시·분리 조회 | 분석/조회 분리 유지, P1 상태/이벤트/outbox 원자 저장과 단조 revision 게시 | P1 중단은 합성 주입. 운영 장애 검증 아님 | P2 장기 보존/부하, 기사 묶음 만료 문제 별도 |
| PT-004 | [paper_simulation](../terminal/paper_simulation.py) 조합, [paper_risk](../terminal/paper_risk.py), [paper_execution](../terminal/paper_execution.py); batch [execution](../terminal/execution.py)는 불변 | P1 S1/S2/S4 모드·위험→intent→fill/partial/hold | paper 모의 주문·체결을 배치 실행 및 automatic-eod와 분리 구현 | synthetic isolated만 허용, live/일반 모드 거절 | 실거래 실행/브로커 전환은 미구현·미승인 |
| PT-005 | [paper_risk.assess](../terminal/paper_risk.py), [paper_execution.fill](../terminal/paper_execution.py), 기존 [qualification](../terminal/qualification.py)/[policy](../terminal/policy.py) | P1 S2/S3/S4 현금·예약·노출·수량·손실·가격 gap·정지/취소 | 합성 현금/포지션 한도, 체결 직전 재검사, 위험 증가 중지 구현. 연구 자격과 구분 | 사용자 실제 운용 한도 미정, 운영 정지/주문 시험 없음 | 실제 취소/거래 응답 불명·보호성 감시 통합은 P3 별도 |
| PT-006 | [paper_execution](../terminal/paper_execution.py), [paper_order_store](../terminal/paper_order_store.py) | P1 S1/S4/S5 부분/미체결/unknown/취소·동시 재시도 | 의도·가정 가격/수량/비용·잔량·현금/포지션의 추적/멱등 저장 구현 | 완료 봉/거래량 비율을 쓴 합성 가정 체결. 실제 주문서 재현 아님 | P2에서 체결 가정 검토와 반복 표본 필요 |
| PT-007 | [paper_portfolio](../terminal/paper_portfolio.py) 비용 포함 이동평균 회계; [auto_performance](../terminal/auto_performance.py)/[paper_store](../terminal/paper_store.py)는 기존 관측 | P1 S6 독립 회계 2000→998→1437/총손익85, 평가 누락·입금·정정 | paper 실현/미실현/equity/순수익률/표본 낙폭/비교 구현. 입금≠수익, 누락 지표 null | 합성 손익만 검증. 실제 입력 성과·수익성 미확인 | 입출금 조정 수익률·연속 장중 낙폭·실제 평가 기간/비용은 미구현/미정 |
| PT-008 | 기존 [execution](../terminal/execution.py)/[provider_throttle](../terminal/provider_throttle.py), P1 [paper_order_store](../terminal/paper_order_store.py)와 단조 게시 | E1/E2 제한 존중; P1 S5 세 커밋 중단·동시 같은 명령·역전 방지 | 배치 대기/복구 유지, 명시 합성 주문 재처리 구현 | E2 429 뒤11중지·일일예약 활성 인계. P1 예약 연결 없음 | 개입 시간/관리 비용·장기 자동 복구 측정은 P2 |
| PT-009 | 기존 [auth](../terminal/auth.py)/[archive](../terminal/archive.py)/[migration](../terminal/migration.py), [service.simulate_paper](../terminal/service.py) | E1/E3 원본/인증 경계 + P1 S2/S6 live 거절·synthetic 게시 확인·HTTP readonly | 기존 기록/인증 보존, 별도 paper 테이블/문서. 계좌/브로커 경로 없음 | 운영 접근 없음. 기존 외부 인증500 잔여 | P3 계정·한도·실주문 권한/전환 검사 미승인, 인증 결함 별도 |
| PT-010 | [assets/paper-simulation](../terminal/assets/paper-simulation.js), [assets/views](../terminal/assets/views.js), 기존 [query](../terminal/query.py) | P1 실제 renderer7/합성 HTTP, 기존 UI E1/E3 | 기존 성과 화면에 paper 주문·잔고·비용·근거·미확인/이전유효 표시. 주문 실행 UI 없음 | 실제 P1 브라우저/운영 전환은 미실행. E2의 옛 UI 전환과 구분 | operator의 허용 환경 화면 확인, P2/P3 통제 범위 별도 |

### 기존 증거와 시점

- **E1 — 로컬 고정69개, 2026-09-09 19:33 KST 완료 기록:** [M5 복구 보고서](../../M5_PROVIDER_THROTTLE_IMPLEMENTATION_REPORT.md), [검증 결과](../../artifacts/m5-provider-throttle/validation-results.json), [release 검증](../../artifacts/m5-provider-throttle/release-verification.json), [고정 source manifest](../../artifacts/m5-provider-throttle/final-candidate/source-manifest.json). Python50·실제 renderer Node7, forward/rollback/bundle 검증의 기존 기록이다. 배포 recovery68 대비 마지막 복구는 검사/문서만 변경했고 런타임 동일로 기록됐다. P0의 새 실행 결과가 아니다.
- **E2 — operator 관측 인계:** [현재 Goal](../../GOAL_BRIEF.md), [operator 전달 기록](../../artifacts/m5-provider-throttle/operator-reported-status.json). 2026-09-09 18:03 KST UI 전환, 18:04 뉴스300/기업연결8/가격429 1회 후11개 중지/partial·잠금 해제. 일일17:10 KST cycle 활성, 다음 계획은9/10. 미래 예약은 수행 사실이 아니다. worker는 운영에 재접속하지 않았다.
- **E3 — 이전 한정 검증:** [뉴스 연결 보고서](../../M5_NEWS_LINK_IMPLEMENTATION_REPORT.md), [뉴스 검증](../../artifacts/m5-news-link/validation-results.json), [M5 입력 연결 보고서](../../M5_INTEGRATION_FIX_REPORT.md). 독립 Ubuntu/Chrome 수치는 해당 후보·해상도·시점의 증거만 뜻한다. 현 PRD의 모의 주문/포트폴리오 요구가 통과한 증거로 옮기지 않는다.

현재 소스에서 `paper_store.initialize`의 테이블은 auto_paper_decisions/prices/price_revisions/adjustments/results/current/meta다. `auto_performance.calculate`는 기준 가격 비율에서 비용을 빼며 체결 수량·현금·포지션을 계산하지 않는다. `service.observe`의 별도 수동 입력도 합성 격리에 한정된다. 이는 P0 당시 PT-004/006/007의 간격이었다. P1에서 별도 paper_order_store/paper_execution/paper_portfolio를 추가해 합성 경로를 연결했고 기존 관측 모듈 자체를 주문 원장으로 바꾸지 않았다.

## 6. P0 완료 조건 (당시 기준 보존)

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

변경 CR-002 / 2026-09-09 / v0.1 초기 정본 반영: PT-001–PT-010을 기존 모듈·검사·시점 있는 증거·남은 간격에 매핑했다. P1은 아래의 paper 전용 최소 거래 경로로 명세했다. 요구 의미와 수용 기준은 입력 기준선을 유지한다. WHOLE/M5 연속 구현은 P0 범위에서 제외했다. 아래 CR-003의 후속 P1 승인으로 현재 구현 범위가 갱신됐다.

## 9. P1 최소 작업 명세 — 합성 격리 구현·검증 완료

### 목적·범위

PT-004/005/006/007을 중심으로, PT-001/002/003/008/009/010의 기존 경계를 유지한다. **검증된 게시 판단 하나 → 위험 판정 → 모의 주문 → 가정 체결 → 현금/포지션 → 평가**를 합성 입력에서 끝까지 연결한다. 한 통화·한 종목·현금 매수 후 전량/일부 매도·공매도/신용 없음으로 시작한다. 주문 없이 보류하는 경로도 포함한다. 종목 선정 알고리즘·새 전략·공급자·조직·전체 UI 개편은 추가하지 않는다.

P1은 기존 `automatic-eod` 관측을 체결로 바꾸지 않는다. 별도의 `paper_simulation` 평가 ID/문서 종류로 구분하며 archive·기존 판단/가격 관측의 원래 의미를 보존한다. 기존 분석 DB의 작은 별도 테이블과 조회 DB 투영을 사용하며 새 서버/DB/범용 실행 프레임워크를 만들지 않는다. 최초 P1 검증은 합성 자료·명시적 격리 명령만, 운영 cycle·예약에 자동 연결하지 않는다.

### 최소 책임 모듈과 입출력 (P1 구현 반영)

| 경계 | 최소 변경 후보 | 입력 → 출력 / 제한 |
|---|---|---|
| 계약·조합 | 기존 `terminal/domain.py` 재사용, `terminal/service.py`/`terminal/cli.py` 연결, 신규 `terminal/paper_simulation.py` | 버전 있는 평가 선언·실제 게시 receipt/record/decision ID → paper 전용 시뮬레이션 명령. 기존 `cycle`/`observe`의 결과 의미는 유지. CLI의 `--isolated`만으로 가격·위험 검증을 생략하지 않음 |
| 주문 전 위험 | 신규 구현 `terminal/paper_risk.py` | 사전 고정 한도·현금·보유/예약 노출·손실·자료 유효성·paper 모드 → 통과/보류/실패 receipt와 이유. 연구 자격 receipt를 계좌 위험 pass로 복사하지 않음 |
| 가정 체결 | 신규 구현 `terminal/paper_execution.py` | 위험 receipt와 불변 buy/sell intent·이후 완료 가격·명시 체결/수량/비용 가정 → fill/partial/unfilled/unknown. 외부 IO·브로커·계정·주문 API 없음 |
| 상태 저장·복구 | 신규 구현 `terminal/paper_order_store.py`; 기존 `service.initialize`에서 명시 초기화 | intent/risk/fill/잔고 변경·outbox를 분석 DB에 원자 저장. intent_id/fill_id의 유일성과 예약 금액으로 중복 차감 방지. 기존 `paper_store`는 가격 관측 소유를 유지 |
| 평가 | 신규 구현 `terminal/paper_portfolio.py` | 고정 평가 선언·현금/체결·시점별 유효 평가 가격 → 실현/미실현 손익·equity·순수익률·최대 낙폭·거래 수·동일 범위 benchmark. IO 없는 계산. 미확인 입력은 null/미평가 |
| 게시·표현 | 기존 `publication.publish_document`, `query.documents`, `assets/views.js`/공통 요소 재사용 | 불변 평가 버전과 현재 요약을 게시. 기존 성과 화면 안에 paper·가정 체결·수량/현금/포지션·보류 이유·평가 범위 표시. GET이 계산하지 않음. generic 조회 API로 충분하면 새 endpoint를 만들지 않음 |

기존 batch `execution.py`는 작업의 lease/중지/timeout만 맡는다. P1 구현 시 거래 상태를 여기에 섞지 않는다. 위 후보 밖 편집은 실제 입출력 의존이 확인될 때 이유·영향 ID를 기록한 뒤 좁게 조정한다.

### 고정할 데이터·전이 계약

1. 평가 선언: evaluation_id, mode=paper, strategy/policy/input/cost/fill-model 버전, 초기 합성 자금·통화·종목, 평가 기간·비교 기준·출금/입금 정책을 관측 전에 고정한다. 변경은 새 평가 ID다. 운영 자금 승인이 아니다.
2. 판단/의도: publication_id/record_id/decision_id와 실제 게시 확인 시각, 판단 당시 이용 가능한 source hash/collected_at, buy/sell/hold·수량·유효기간·위험 receipt를 고정한다. 보류·부적격·만료·자료 실패는 주문 의도를 만들지 않는다. 매도는 기존 paper 보유량 이내이며 청산 시점/규칙도 평가 전에 명시한다.
3. 체결: 가정은 **의도 이후 첫 사용 가능한 완료 봉의 가격을 참고한 모의 체결**로 표시한다. 의도 이전 종가에 소급 체결하지 않는다. 원본 봉/마감/수집/확인 시각·통화·조정 기준을 분리하고 수량 상한·부분체결·잔량 유효기간·비용을 명시한다. 단지 가격이 있다는 이유로 전량 체결을 확정하지 않는다. 미정 가정은 unknown/보류다.
4. 현금/포지션: 체결 이벤트와 수수료·예약/해제를 같은 트랜잭션으로 반영한다. 매수 비용 포함 가용 현금 부족, 포지션/총노출/손실 한도 초과, 중복 매도·음수 포지션을 차단한다. P1은 신용·공매도·환전·실제 외부 입출금을 지원하지 않는다. 합성 입금이 있으면 투자 수익에서 제외한다.
5. 복구: 처리 중단은 pending/unknown으로 남기고 저장된 intent/fill/게시 영수증을 먼저 대조한다. 같은 요청을 새 체결로 재전송하지 않는다. 위험 증가 중지와 취소/잔량 해제는 별도 전이로 테스트한다. 사후 정정은 최초 자료를 덮지 않고 영향 있는 가격/기준 변경의 평가를 보류한다.
6. 평가: 체결당 비용을 한 번 반영하고 실현/미실현·현금·포지션·equity를 함께 대조한다. 동일 평가 기간/통화의 사전 고정 benchmark와 비교한다. 거래 수는 fill 수와 정의를 구분한다. 평가 시점 누락은 낙폭0/수익0을 만들지 않으며 기존 완료 평가와 최신 실패를 분리 게시한다.

### P1 최소 수용 검사 (기준 보존·실행 결과는 아래)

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


### P1 실행 결과와 인계

CR-003 / 2026-09-09 / v0.1 구현상태 갱신: 사용자 “다음 구현 가자” 및 현재 GOAL_BRIEF의 P1-A/B/C 승인에 따라 합성 paper 경로를 구현했다. 원래 PT-001–010과 S1–S6 수용 기준은 유지한다. 조합 책임을 paper_simulation으로 좁게 추가했으며 domain의 기존 순수 primitive는 수정하지 않았다. P0의 문서 전용 제한은 이 승인 범위에서 대체됐다.

P1-A 주문/위험/부분체결, P1-B 회계/정정/복구, P1-C readonly API/최소 성과 패널의 소스와 체크포인트를 제공한다. [구현 계약과 실행 예제](paper-simulation.md), [P1 보고서](../../P1_IMPLEMENTATION_REPORT.md), [진도](../../P1_IMPLEMENTATION_PROGRESS.json), [검증](../../artifacts/p1-paper-simulation/validation-results.json)을 따른다. S1–S6는 tests_terminal/test_paper_simulation.py의 명명된 사례와 실제 renderer 검사에 연결된다. 기존 가격 관측·원본·운영 서비스/예약/보호성 감시는 수정/실행하지 않았다.

P1 단위/통합 검사는 합성 경로의 계약 확인이며 수익성 입증이 아니다. 실제 브라우저 환경의 기하/가독성, 운영 반영, 반복 표본·사용자 관리 시간, 실제 계정/실주문은 미검증/미승인이다. P2/P3를 자동 시작하지 않는다.

CR-004 / 2026-09-09 / PT-004/005/006/007 반올림 계약 수정: 독립 검토에서 반올림 전 수량 판정과 반환 단가의 불일치를 재현했다. 기존 six_decimals_half_up 규칙을 위험/예약/수량 검사에도 일관 적용했다. 원본과 과거 체결은 보존하고 새 회계 정책을 추가하지 않았다. `paper_risk`/`paper_execution` 두 순수 모듈만 런타임 변경이며, `tests_terminal/test_paper_rounding.py` 7개(실제 합성 서비스·재조회·잔량 취소 포함)와 기존 P1 24개가 통과했다. 독립 회계13대조와 새 fixture renderer7도 통과했다. 기존 관련72개 검사는 당시 근거로 보존하며 이번에 전수 반복하지 않았다. 최신 [review 결과](../../artifacts/p1-paper-simulation/review/rounding-01/validation-results.json)와 [새 고정 인계](../../artifacts/p1-paper-simulation/review/rounding-01/OPERATOR.md)를 참조한다. P1 국소 보완 완료는 운영 반영이나 합성 손익의 실제 수익성을 뜻하지 않는다.

## 10. P2-A 합성 반복 실행·복구·조회

CR-005 / 2026-09-09: 사용자 “승인할게” 및 현재 GOAL_BRIEF에 따라 P1의 P2 자동착수 금지를 **합성 P2-A 개발에 한해** 대체한다. PT-001/006/008이 중심이고 PT-003/004/005/007/009/010 보호는 유지한다. P1 rounding-01 82개 고정본을 기준으로 삼는다. 실제 반복 운영(P2-B), 예약/배포, 실계좌·실주문(P3), 외부 시장/모델 호출은 제외한다.

평가 선언·계획 ID·회차/가상시각·행동/수량/종료 규칙을 실행 전에 고정한다. 미래 가격 ID를 요구하지 않고 고정 입력 슬롯의 첫 후보 ID/hash를 영속 바인딩한다. P1의 명령 event `(evaluation_id, command_id, request_hash)`가 성공 판정 근거이며 재생 반환 문서의 다른 last_attempt를 사용하지 않는다. 대기와 영속 실패, 같은 명령 복구와 새 입력을 쓰는 유한한 사전 약정 재시도를 구분한다. 평가별 단독 계획/실행 잠금·진행점 단조 증가와 기존 위험/반올림/300명령/100주문/100평가시점 한도를 유지한다.

| 책임 | 최소 모듈 / 기존 경계 | 요구 |
|---|---|---|
| 계획·슬롯·고정 명령 | [paper_plan](../terminal/paper_plan.py) 순수 계약 | PT-001/004/006 |
| 소유권·바인딩·진행점 | [paper_run_store](../terminal/paper_run_store.py) 기존 분석 DB의 별도 테이블 | PT-003/006/008/009 |
| 반복 실행·event 대조·복구 | [paper_runner](../terminal/paper_runner.py) → 기존 paper_simulation | PT-004/005/006/008 |
| readonly 성과 게시·표현 | 기존 publication/query/성과 패널 + [paper-repeat](../terminal/assets/paper-repeat.js) | PT-003/007/010 |

| 기준 | 수용 조건 |
|---|---|
| A1 계획/입력 | 불변 선언·고정 버전·가용 시각 슬롯, 미래 ID 없이 등록; 첫 바인딩 이후 교체/변조 거절 |
| A2 소유권/예산 | 같은 평가의 다른 계획/계획 변조/live 거절, 명령·주문·평가 한도를 실행 전에 확인 |
| B1 반복/회계 | 매수10 의도→D1 4주부분체결/6취소→2주매도→D2 체결→D3평가, 현금1817/2주/원가201/실현18/미실현15/총손익33/1.65%/비용3/예약0/체결2 |
| B2 멱등/경쟁/복구 | 의도·잔고·게시 커밋 및 진행점 저장 전 중단을 새 실행기로 복구; 동일/경쟁 실행에 중복·후퇴 없음 |
| B3 실패 의미 | 미래/미완료/누락/429/정정/만료 구분; 실패→hold→실패 재생에서 원래 event 실패 유지. 새 입력은 명시적 유한 attempt |
| C1 조회/개입 | 최근 정상 회차·보류/실패·잔량·복구·기록된 개입 구분, 가상 시각≠실제 관측 시각, 미관측 시간/비용 null. GET은 실행/쓰기를 하지 않음 |
| C2 인계 | fresh 합성 fixture·실제 renderer·관련 P1 회귀, source/manifest/patch/rollback. 실제 브라우저 미실행이면 operator 절차로 명시 |

표본 낙폭 기대값은 4÷2037×100%, 같은 자산 비교는 −10%다. 이는 사전 고정 합성 회계 대조이며 전략/실제 수익·저관리 성과를 입증하지 않는다. 과거 §9의 P1 완료·미검증 기록은 당시 증거로 보존한다.

### P2-A 현재 구현·검증 근거

[실행 계약/공개 API](paper-repeat.md), [P2-A 검사](../tests_terminal/test_paper_repeat.py), [진도](../../P2A_IMPLEMENTATION_PROGRESS.json), [결과](../../artifacts/p2a-repeat/validation-results.json), [고정 인계](../../artifacts/p2a-repeat/OPERATOR.md)가 현재 근거다. P2-A23+기존P1/반올림31의54개 관련 계약을 확인했고 최종 회차 표시 보완 뒤 P2-A23개를 다시 확인했다(중복). 새 fixture의 renderer13(P2-A6/P1 7)과 독립 고정 회계24필드 대조가 통과했다. 실제 합성 child exit77 후 같은 잠금 inode로 복구했고 명령/체결 중복이 없었다. 입력/계획/event 변조, 동일 회차 경쟁, 실패→hold→실패 재생, 첫 바인딩 고정과 명시 유한 attempt를 확인했다. 이전 P1 rounding-01 82개와 그 검사/회계13 증거는 보존했다.

이 결과는 합성 P2-A 구현 완료다. 실제 Ubuntu/브라우저 기하·native200%·운영 배포·일일 반복 표본·사용자 관리 시간/비용·수익성은 별도 미검증이다. operator의 기존 허용 브라우저로 실행할 좁은 harness를 제공하며 worker는 sandbox 우회/설치를 하지 않았다. P2-B/P3는 미착수다.

CR-006 / 2026-09-09 / PT-003/006/008 관리 명령 종료 경계: 이전 문단은 최초 인계 당시 기록이다. 이후 operator는 기존 92개 후보에서 회계·체결·예약·반복 16대조, 실제 Chrome 1440/390px 12case를 통과했지만, skipped 요청의 직접 P1 재실행으로 새 event가 생성되는 합성 결함을 재현했다. retry-01은 요청 준비와 skip 종료를 원자적으로 저장하고, 실행 없는 실패도 P1 event 부재 확인과 같은 transaction에 고정한다. 직접 P1 진입은 runner 종료 영수증을 검사하며 실제 커밋된 정상/실패 P1 event의 동일 요청 복구는 보존한다. 입력 없는 불필요 retry의 대기 해소는 기존 구현을 유지했다.

수정 전 신규 5개 검사 실행에서 실패 assertion 4건을 보존했고, 수정 후 신규 5 + P2-A 23 + P1 24 = 52개가 통과했다. 앞선 P1 반올림 7개/회계·renderer 근거는 해당 순수 모듈과 UI hash 불변으로 연결하며 무관한 전체 회귀를 반복하지 않았다. [새 경계 검사](../tests_terminal/test_paper_command_guard.py), [review 검증](../../artifacts/p2a-repeat/review/retry-01/validation-results.json), [최신 고정 인계](../../artifacts/p2a-repeat/review/retry-01/OPERATOR.md)를 참조한다. 새 후보의 운영 배포·예약·계좌·실주문·외부 호출은 미수행이며 실제 투자 수익/관리 부담은 미입증이다. P2-B/P3는 시작하지 않았다.

## 11. 추천 상태와 콘텐츠 균형 UI

CR-007 / 2026-09-10 / PT-003·010. 사용자 UI 개선 승인으로 이번 작업에 한해 P2-A 전용 범위를 대체한다. v0.1의 요구·P0/P1/P2-A 증거는 유지하며 추천 판단이나 TTL 정책을 바꾸지 않는다. 이전 P1/P2-A의 09:08 KST 운영 배포는 artifacts/p2a-repeat/operator-production-20260910-01.json의 operator 근거이며 새 UI 배포와 별개다.

| 기준 | 수용 조건 |
|---|---|
| UI-01 | 전체 폭 추천 요약: 자료미확인/가격수집실패·정상0·검사보류·현재 유효·과거/만료 구분. current_validity=current 레코드만 현재 추천 수로 표시. 429는 추천 판단 대기와 확인 불가 사유·마지막 분석 시각·다음 정기 분석 안내. 회복/거래 가능성 추정 금지 |
| UI-02 | 보조 이슈/급등주 2열, 좁은 화면1열. overview 영역당 최대3건, 전체 목록20건씩 더보기. 기존 검색/필터/상세복귀/원문/로그인/성과/운영 유지. 중복 경고와 이력은 요약·상세에 보존 |
| UI-03 | 개별 유효/지난/미확인 건수 구분, 현재 자료 우선. 그룹expired만으로 전부 만료 표시 금지. 실제 기업 언급만 표시하며 추천으로 바꾸지 않음 |
| UI-04 | 합성300기사(183current/117expired)·추천/급등주0·429, 정상0/유효추천/보존/전부만료/필터0을 실제 renderer와 1440/390px Chrome에서 검사. 더보기·scope·상세복귀, 기존 P1/P2 renderer·readonly/auth 영향검사. backend/TTL hash 불변 |

운영·예약·외부 시장/모델·계좌·실주문·P2-B/P3는 제외한다. 합성 화면과 실제 운영 성과는 구분한다. 현재 작업 기록은 UI_IMPLEMENTATION_PROGRESS.json, 최종 근거는 UI_IMPLEMENTATION_REPORT.md와 artifacts/ui-recommendations-20260910-01에 남긴다.

### CR-007 로컬 구현 결과

추천 전체 폭 요약, 개별 current_validity 건수, 2열/1열 보조 패널, 영역별3건 미리보기와 목록20건씩 더보기·필터 복귀를 구현했다. 동일 합성300기사 입력의 첫 화면 카드는300→3, 첫 목록은300→20이며 모든300건 접근을 검사했다. Node44개(실제 renderer·앱 핸들러의 DOM/HTTP double·기존P1/P2 포함), HTTP/auth/readonly2개 통과. backend/정책/TTL/주문/회계/runner는 hash 불변이다.

실제 Chrome은 페이지가 열리기 전 SIGABRT로 종료됐다. geometry/스크린샷/실제 브라우저 이벤트는 관측하지 못했으며 UI-04의 해당 수용 항목은 operator 검증 대기다. DOM double 검사를 실제 브라우저 검사로 대체하지 않는다. 설치·sandbox 우회 없이 [새 고정 인계](../../artifacts/ui-recommendations-20260910-01/OPERATOR.md)와 [검증 결과](../../artifacts/ui-recommendations-20260910-01/validation-results.json)를 제공한다. 새 UI 운영 배포·실제 추천 생성·수익성은 이번 결과가 아니다.

### CR-008 / 2026-09-10 — UI02 시각 수용 구체화

operator가 d0ae9476 후보96개에 Chrome 기능18개 통과를 확인했지만, 큰 이슈카드의 왼쪽 누적/빈 오른쪽 열과 모바일 추천요약 약520px로 시각수용은 실패했다. CR-007의 카드 수 제한만으로 균형 요구를 충족하지 못한 점을 보완한다. 기존 계약과 검증 기록은 유지한다.

- 추천 요약: 제목·핵심사유 한 문장·시각/현재건수·주CTA만 우선. 현재 추천이 없고 기사자료가 있으면 기사근거가 주CTA다. 긴 다음 확인 설명과 분석/게시 이력은 펼치기에 보존한다.
- support-grid: 이슈/급등주 동형 상태타일2개(제목·현재/지난건수·분석시각·전체보기). 429 설명/이력은 펼치기. 타일 안에 레코드 목록을 넣지 않는다.
- 데이터가 있는 scope만 별도 전체폭 콘텐츠 영역에 최대3개 overview전용 preview를 표시한다. 데스크톱3열/모바일1열이며 빈scope의 콘텐츠 열을 만들지 않는다. 제목/사실1개는 각각 최대2줄, 원문시각·유효badge·상세링크를 기본표시한다. 전체 제목/사실·반대근거/가격제약/사건흐름은 기존 탐색/상세에 보존한다.
- geometry검사:1440의3카드 같은행·전체폭·빈독립열없음,390의주CTA첫화면노출·타일순서, 전체/카드높이 관측. 고정높이/공백늘리기 금지. 기존18기능검사는 유지한다.

이번 Native 하위 Goal은 UI코드·의미있는 로컬검증·재현가능한 고정인계까지 완료한다. worker Chrome은 재실행/설치/우회하지 않는다. 실제 Chrome·육안수용·운영반영은 operator가 수행하며 그 전 release_ready=false다. 이는 UI04 기준삭제나 UI전체/배포완료 선언이 아니다. [operator 검토](../../artifacts/ui-recommendations-20260910-01/operator-browser-review.json)와 [새 인계](../../artifacts/ui-recommendations-20260910-01/review/visual-01/OPERATOR.md)를 따른다.

CR-008 로컬 검증: Node48개(새 compact/요약/분류분리4개 추가, 기존44개 유지), HTTP/auth/readonly2개 통과. 이전96개 renderer와 탐색/full card/상세/성과/운영/이력 HTML16대조가 정확히 일치했다. 새 harness는 이전18개 기능검사에1440/390 geometry2개를 더해20개를 제공하며 타일/문서/요약/card높이와CTA위치를 기록한다. Native에서 실제높이를 관측한 것은 아니고 Chrome재실행은 하지 않았다. Native 구현 인계 완료와 operator시각수용·release_ready는 별도다.

## CR-009 / 2026-09-10 — 추천 가격 정보 연결

PT-002/003/010. CR-007/008의 UI 배치와 P0/P1/P2-A 증거를 보존하며 이번 범위에서 분석·저장 가격 투영을 허용한다. 자격/입력 성공/게시/운영 복구는 독립 상태다.

- 실제 수집→자격→분석→저장 재조회→게시→readonly 조회→카드/상세에 분석가격·원래 거래일/정밀도·출처·통화와 분석 완료 시각을 연결한다. 재사용은 원래 시각을 유지한다.
- 추천/과거추천/정상0/429실패를 구분하고 max3 미리보기·20건 탐색·모바일을 유지한다.
- 기존 산식을 조사한다. 현재 전략에 검증된 목표/손절 정책이 없으면 명시 미산출/null로 표시하고 임의 비율이나 타 전략 수치를 복제하지 않는다. 숫자 목표/손절 복구 완료로 주장하지 않는다.
- 합성 정상/보류/오래된 자료/통화·단위·시점 오류·재사용/429 및 renderer를 검사한다. 실제Chrome/운영입력·추천게시 검증은 operator이며 Native는 외부 호출·서비스·예약·주문에 접근하지 않는다.

현재 인계: artifacts/recommendation-recovery-20260910-01 (workspace 상대), RECOMMENDATION_RECOVERY_PROGRESS.json.

CR-009 로컬 근거: 관련 Python38개(37개 묶음+추가EOD1개, 경계 재검사1개는 중복), actual Node renderer/app40개 통과. 최초 Node 환경변수 누락으로2개 검사파일 로딩 실패한 로그를 보존하고 설정 수정 후40개를 확인했다. 기존 추천 레코드의 모든 필드는 새 price_reference 외 기준과 동일했다. [가격 추적/공백](price-reference.md), [새 검증](../../artifacts/recommendation-recovery-20260910-01/validation-results.json), [operator 인계](../../artifacts/recommendation-recovery-20260910-01/OPERATOR.md). 입력 복구·숫자 목표/손절·실제Chrome/운영 추천 생성은 미완료이며 로컬 게시/표시로 대체하지 않는다.

## CR-010 / 2026-09-10 — 목적 정렬과 연구 가격 계획

최종 목표는 사용자 자금·위험 한도 안에서 자동 투자와 제한된 관리로 지속 가능한 수익을 추구하는 것이다. 추천 종목·분석가격/기준일·목표/손절·근거·시장 동향은 그 목표를 검증하는 필수 중간 기능이다. 삭제/숨김/의미 변경은 회귀로 취급하고 먼저 영향·대체수단을 설명한다.

순서: 실제 입력 복구 → 추천·가격·근거 공개 → 당시 판단 불변 보존 → 이후 가격 결과 비교 → 기존 모의 체결/비용/성과 연결. 종목 추세를 시장 전체 동향으로 확대하거나 가격 변화/모의손익/실제계좌 수익을 혼동하지 않는다.

이번 PT-002/003/007/010 범위는 research-close-low20-2r-v1: P=최근 완료 종가, S=최신20완료 세션 종가 최저, R=P-S>0, T=P+2R. 20와2R은 새 초기 연구 정책이며 legacy복원·예측·최적성/수익성 검증·주문 가격이 아니다. 기존 추천조건은 그대로이며 순수 연구 모듈과 불변 plan을 가격 표시로만 연결한다. 원본·계약·달력/TTL·429·자격·paper/order/accounting·readonly/auth는 보존한다.

수용: 정상20/21·배수·미래입력·누락/중복/순서/미완성·가격/통화/조정기준·기업행사·R0·반올림 관계를 검사한다. 저장 재조회·원자적 게시·readonly API·renderer에 숫자 P/S/T와기준/정책/출처가 연결되고 이전 계획·기존 추천/주문/회계 결과는 불변이다. DDL/migration은 없다. 101/운영96 양쪽 기준의 patch와고정후보를 제공한다.

후속20거래일 관측(이번 미구현): 최초plan을 기준으로 다음20완료 세션 종가 중 T이상/S이하/둘다미충족/아직미성숙·자료부족을 구분하고 원본수정/분할·기준변경/중복/순서역전/중단복구를 검증해야 한다. 장중도달/실제체결로 해석하지 않는다. auto_performance.verified_points와paper_store의원본/시각/정정/재사용 원리는재사용 후보지만 현재 첫후속관측은20세션 시나리오평가가 아니다. P1 체결·비용 평가연결도별도 완료기준이며 이번에자동연결하지 않는다.

정렬상태: 제품 PRD/실행 GOAL_BRIEF는 이번 요청과정렬됨. config.objective는operator담당으로Native미수정/미검증. 내부Native objective는이전P2-A문구가관측되었고카운터보존의미가확인되지않아변경하지않음. 새Goal/campaign/예산/누적사용량을만들거나초기화하지않음.

CR-010 로컬 검증: Python43개 고유(42개 묶음+계획 HTTP1개), Node43개 통과. 최종 미산정 시각 표시 연결 변경 후관련15개를 중복 재확인했다. 최초fixture의거래일/마감복합모순과시간역전실패2개는 원래로그를보존하고 각보호조건을분리해검사했다. [계약/모듈지도](research-price-plan.md)·[검증](../../artifacts/recommendation-alignment-20260910-01/validation-results.json)·[operator 인계](../../artifacts/recommendation-alignment-20260910-01/OPERATOR.md). 실제Chrome30개/시각수용·입력복구·실제추천·배포·후속20세션관측·투자성과는미완료다.


## CR-010 binding-01 / 2026-09-10 — 최초 기록 이후 관찰 경계

PT-002/003/007/010의 단일 의미 보완이다. 분석가격 기준일과 최초 계획 기록시각을 구분하고, 최초 바인딩에서 `future_evaluation.not_before_at=generated_at`을 불변 저장한다. 관찰 시작 계약 `after_first_binding_v1`은 **trading_day > basis_trading_day AND session_close_at > not_before_at**이다. 동시 마감도 제외하며 두 조건을 만족하는 처음20거래일을 향후 관찰한다. 재시도·재조회·복구로 하한을 바꾸지 않는다.

기존 P/S/T, 공식/정책 버전, 추천조건과 출처/달력/TTL/429/주문/회계/readonly/auth는 보존한다. 이미 바인딩된 과거계획에 경계를 소급 추가하지 않는다. 상세는 신규 경계를 설명하고 예전 계약에는 경계 미기록을 명시한다. 이후20세션 평가 엔진·성과 생성은 이번 범위가 아니다.

검증: 수정 전107에서 누락 재현, 수정 후 관련 Python10개(지연바인딩/재시도/과거계약/게시복구/readonly HTTP 포함) 통과. 새 fixture의 actual renderer 결과와 최종 해시는 [binding-01 검증](../../artifacts/recommendation-alignment-20260910-01/review/binding-01/validation-results.json)에 고정한다. 이전107의 독립 Python/Node·실제Chrome30 통과는 사용자 제공 operator 관측이며 이전 로컬 보고서의 Chrome 대기를 대체한다. 이번 수정본 Chrome/시각수용·운영배포는 operator가 별도 수행한다. provider429·실추천생성0·후속평가미구현·투자성과미검증은 계속 남는다.

## CR-010 layout-01 / 2026-09-10 — 미리보기 실제 건수별 폭

PT-003/010 시각 수용 보완이다. 이전 binding-01의 Python10/Node4 및 operator Chrome30 기능통과는 보존한다. 사용자 제공 시각 검토에서 데스크톱1건이 고정3열의 한 칸만 차지한 문제가 확인되어 시각 수용은 미통과였다.
overview의 각 추천/이슈/급등주 섹션은 비어 있으면 생략하고, 최대3개 실제 미리보기 수에 따라 데스크톱1건 전체폭·2건 동일폭2열·3건 동일폭3열로 표시한다. 모바일은1열이다. 높이/내부간격으로 빈 공간을 늘리지 않는다. 전체목록/검색/상세복귀·원문·근거·가격시각을 보존한다.
가격 항목은 ‘연구 목표가’, ‘연구 손절가’이며 기존20거래일 저점·2R 설명과 숫자·통화를 보존한다. legacy 적정가 예측 복원이 아니다. 산식·최초바인딩·선정·게시/TTL/429·DB/readonly/auth·주문/회계는 변경하지 않는다.
수용 검사는 fresh 합성0/1/2/3건 actual renderer와 1440/390 Chrome geometry다. 기존30기능검사에8개 실제 카드 폭/행/빈 섹션 검사를 추가한38case를 operator에게 제공한다. Native는 알려진Chrome차단을 재시도하지 않는다. 실제 시각 수용/배포와 입력429·실추천생성 복구는 별도 상태다.
[layout-01 결과와 명령](../../artifacts/recommendation-alignment-20260910-01/review/layout-01/OPERATOR.md).

layout-01 로컬 검증 기록: 새 fixture의 관련 Node23개 통과(추천 UI14·연구계획4·가격표시5). Chrome harness 문법 확인 완료, 실제38case/육안수용은 operator 대기. Python/backend는 binding-01과 해시불변으로 기존 검증을 재사용한다.

## CR-011 / 2026-09-14 — 추천 가시성과 공통 가독성 (PT-002/003/010)

사용자 보고: 추천이 여전히 없고 UI 개선이 체감되지 않는다. 9/14 01:06UTC operator 관측에 따르면9/11~13 08:10UTC 일일회차는 실제 실행됐지만 첫Yahoo NVDA429 이후11요청을 중지했다. 추천/급등주는 입력실패/0기록·포인터없음, 이슈300/298/298만 게시했다. process0/semantic partial은 추천 성공이 아니다. 9/13 09:10UTC retry_at는 요청 허용 하한이며 재실행 예약이 아니다. 9/10 maintenance next_execution_at는 과거 기록이다. 이 관측은 제공받은 사실이며 Native가 운영에 접속한 결과가 아니다.

이번 명시 승인으로 ‘빈 scope 전부 생략’·기사 우선 주CTA·공통 카드 스타일 무변경 제약을 대체한다. 추천 요약→추천 결과/상태→보조 타일 순서를 고정하고 추천목록 링크를 상시 노출한다. 입력실패/정상0/현재/과거/미확인을 구분한다. 최근 시도 완료(동일 회차·cleanup 검증 실행 영수증의 attempt_completion.completed_at)와 마지막 게시(current.published_at)를 분리하고 없음/미확인을 보존한다. 재사용 원래 분석시각으로 최신회차 완료를 채우지 않는다. partial 게시를 전체 성공으로 바꾸지 않는다.

공통 tokens/components로 제목·보조메타·가격숫자/통화·오류와 본문·버튼/아이콘의 읽기 순서를 정리한다. 기존1/2/3열·모바일1열·max3·목록20/검색/상세복귀·연구목표/손절·가격기준일·원문/근거를 보존한다. 가격 입력 대신 기사를 추천하거나 가짜가격/타임스탬프를 만들지 않는다. 기존 query에는 동일 pipeline_run_id·cleanup·시각 순서를 확인한 실행 완료 projection만 추가한다. run_completed_at은 실제로 수집 종료라 완료 표시에서 제외한다. 분석/DB schema/자격/정책/출처/달력/TTL/429/바인딩/paper/order/accounting/readonly/auth·예약은 변경하지 않는다.

수용: 새 합성429+최초미게시+기사298, 정상0, 유효1/2/3, 실패+이전성공, 만료, 미확인 상태를 actual renderer/app에서 검사한다. 최근51개 관련 Node 및 readonly/auth HTTP1개 통과; 마지막 ‘제한 기록’ 문구의 좁은 재검증은 최종 결과에 별도 기록한다. Chrome77case(1440/390 및640CSSpx200%근사)와 실제200%육안은 operator가 수행한다. Native는 알려진Chrome차단을 재시도하지 않는다. 공급자429·실추천 생성·실제브라우저수용·운영배포·경제성과는 로컬구현과 별도다.

[CR011 작업/수용](task-specs/2026-09-14-recommendation-visibility.md) · [고정 인계](../../artifacts/recommendation-visibility-20260914-01/OPERATOR.md).

CR011 최종 시각 추적 보완: 최초 UI 검사 후 producer.completed_at이 acquisition 종료임을 확인했다. query는 operations.last_attempt의 pipeline_run_id 일치·execution_started/cleanup_verified/lock_released·게시시도 이후/조회시각 이전 completed_at을 확인할 때만 완료시각을 projection한다. 그 외 미확인과 기존 게시 시도 기록을 구분한다. 최종 새 fixture Node51·시각 projection3/readonly HTTP1을 검증하고 기존 로그와 차이를 보존한다.


## CR-012 / 2026-09-15 — 기존 KIS 시세 전용 연결 (PT-002/003/008/009/010)

사용자 “반영 및 복구 진행해 줘”와 GOAL_BRIEF의 좁은 입력 복구 승인이다. CR011 110파일 manifest 5038703afb0b05019c2de3f15c91c110fbee2a17adaa81058967df9dae788462는 제공된 기록상9/15 09:16:41KST 배포됐다. 시각수용은 미완료다. Yahoo9/11~14 첫요청429와11중지는 정상 보호이며 실제 가격·추천 복구는 미확인이다.

교체: Yahoo만 선택 가능했던 수집 경계에 명시 kis_daily 어댑터를 추가한다. 기본 공급자/실패후 fallback은 바꾸지 않는다. 한국4/미국8의 기존 symbol·시장·거래소·시간대·통화와 KIS 원심볼을 대조한다. 국내 일봉/해외 dailyprice 성공원본·요청기간·조정기준·hash·수집시각을 저장하고 날짜 정밀도/세션마감/분석시각을 분리한다. 날짜를 공급자 timestamp로 꾸미지 않는다.

| 요구 | 실제 모듈 | 이번 수용/제한 |
|---|---|---|
| PT-002 가격 입력 | kis_transport, kis_prices, acquisition | 정확2시세GET/tokenPOST, 명시env, bounded12종목/20완료세션, 원문 소속/정규화 대조. 실제API는 operator |
| PT-003 근거/가격 | producer, price_observations, qualification, price_reference, research_price_plan | 기존 선정/위험을 유지하고 날짜 정렬에 달력종료만 별도로 사용. 기업행위unknown은 목표·손절 미산정 |
| PT-008/009 보호/지속성 | provider_throttle, 기존 store/publication/query | HTTP429/업무rate의 회차간중지·비밀오류가림·마지막게시·정상0/실패·readonly/auth. schema/주문/회계/실행기 미변경 |
| PT-010 표시 | 기존 CR011 + components의 미산정 사유1개 | 시세출처/기준일/통화/연구수준 사유를 actual renderer에서 확인. UI구조/CSS불변 |

수용은 합성 국내/미국20봉→기존 분석→저장/재조회→원자게시→readonly가격출처, 정상0/부분/실패/마지막유효, auth/HTTP429/EGW00201/12종목중지/회차대기, 위조/소속/중복/미래/휴장/stale/기준불일치/기업행위unknown와Yahoo회귀다. 검사파일 tests_terminal/test_kis_prices.py, test_kis_transport.py, test_kis_ui.mjs 및 관련 기존 회귀를 사용한다.

[가격 계약/한계](kis-quotes.md) · [작업 명세](task-specs/2026-09-15-kis-price-recovery.md) · [인계/검증](../../artifacts/price-recovery-20260915-01/OPERATOR.md). 실제 rsym 대응과 기업행위 코드/완전성은 operator 증거가 필요하다. KIS 날짜 후속관측을 기존 automatic-eod timestamp 성과로 통과시키지 않는다. P2-B/P3·새 평가엔진/주문·운영예약·계좌·외부시장/모델 Native호출은 범위 밖이다. 합성 통과는 실제 공급자복구·추천·투자수익의 증거가 아니다.

CR012 로컬 검증 기록: 관련 Python 고유46개(새 KIS16 + 기존 가격/연구계획/429/수집30), fresh actual renderer53개(CR01151 + KIS2) 통과. 최종 byte provenance16·transport8 재검사 통과를 중복 집계하지 않는다. 날짜/원본/body hash·원자게시·readonly/auth·회차간쿨다운·비밀가림과 정상0/실패를 확인했다. 실제 Chrome KIS11case는 syntax 확인만 했고 실행하지 않았다. 실제 KIS 접근/최신추천/배포/투자성과는 별도 미검증이다.

## CR-012 compat-01 / 2026-09-15 — 운영 입력 호환 보완

PT-002/003/008/009/010 범위의 배포 전 결함 수정이다. 최초121고정본과46Python/53renderer 증거를 보존한다. operator 제공09:23:43·09:33:39KST 국내1/미국8 시세GET 성공·tokenPOST0·기존cache 재사용·US8 rsym 확인은 실제 접속/소속 근거다. Native 합성 결과와 구분하며20세션 자격/추천 게시/이번 후보 배포 성공으로 확대하지 않는다. 앞선 null rsym/접속 미검증 기록은 당시 상태다.

| 요구/경계 | 구현 | 수용 |
|---|---|---|
| PT-002·008·009 cache | kis_credentials.read_private, kis_transport.Client | 명시 legacy_readonly·owner600/regular/nosymlink/size/변경검사·finite expiry>현재+60초. 없음/만료/불명확에서도 tokenPOST0·cache/lock/환경 변경0 |
| PT-002·008 자격정보 | kis_credentials.settings/parse_credentials | KIS_CREDENTIAL_ENV_FILE의 시세키만 사용. 단순 KEY=VALUE/quoted만 허용·중복/확장/모순 고정오류. false/0가 true/1보다 우선. 계좌/주문키 폐기 |
| PT-002·003 출처 | acquisition, kis_prices.request/parse/verify_source | 실제 사용 request snapshot/request_at 고정. grace 경계 뒤에도 URL/기간 불변, 현재 freshness는 별도 보류. 옛 source에 시각 사후 삽입 금지 |
| PT-003·010 보존 | 기존 price_reference/UI/연구계획 | 날짜/달력 close/수집/분석 구분. 기업행위 unknown 미산정 유지. UI·20세션/2R/TTL/주문/회계/readonly/auth 불변 |

관련26Python 검사 통과:10호환 + 기존KIS16. 초기 예제검사는 새로 확인된 US8 설정에 맞춰 missing-identity 거절 대조를 유지했고, 새 통합검사의 provider 조회 위치 오류는 실제 source/price_reference 경계로 교정했다. 두 초기 로그와 최종 통과를 보존한다. 기존 UI53개는 소스 hash 불변 근거로 재사용하며 Chrome을 새로 실행하지 않았다.

legacy issued_at 형식/host metadata는 발명하지 않는다. cache 발급자가 watcher라는 운영 경계에서 읽기 snapshot만 보장하며 별도 lock의 발급 조율을 주장하지 않는다. [가격 계약](kis-quotes.md)과 [compat-01 인계](../../artifacts/price-recovery-20260915-01/review/compat-01/OPERATOR.md)를 따른다. Yahoo429·실추천 게시·기업행위 비교 가능성·KIS날짜 후속성과·실브라우저/배포·투자성과는 별도 미완료다.

## CR-013 / 2026-09-15 — 공식 목록과 전체 범위 선별 복원

PT-002/003/008/010. 고정 KR4/US8은 시범 입력이며 구형 DB 전체 종목 발굴의 이관 누락이었다. 12종목 제한을 검증된 공식 registry/명시 정책으로 대체한다. 실제 시장 전수 일봉 수집이 과거에 있었다고 주장하지 않는다. CR012 운영 receipt는 시세12성공/추천US4 게시를 확인하며, 새 CR013의 운영 성과와 구분한다.

U0 기능/포맷/비용 정의 → U1 공식5master와 동적 시세권한 → U2 유한수집·순환·캐시/중단복구·독립자격·같은회차 커버리지 → U3 readonly/UI/검증·고정 인계를 같은 Goal에서 진행한다.
전체 명부 확보와 최신 일봉 정밀 분석은 별도 분모다. KR ST/보통주, ETF·우선주·SPAC·정지·미확인을 분리한다. US type2는 등록 주식이며 보통주 전수라고 부르지 않는다.
최대400GET/명시시장별 시간예산/1초이상 간격을 쓰되 기존1800초 실행기와429/토큰읽기전용·TTL·달력·source위조검사·원자게시·readonly/auth·주문/회계 보호를 유지한다.
목록가격/거래량은 선별용 메타이며 현재 일봉이 아니다. 80봉 미만은 구형 정밀rank 미충족, 120/252 부족은 미산정, 공시 부재는 위험 미확인이다. 기존 추천 조건/연구목표·손절 선정 비사용을 유지한다.
수용: 실제공식5파일 전행 분류 대조, ZIP/시장/중복/시각 위조 거절, KR4/US8초과 합성 수집→자격→게시→GET/UI, 순환/예산/중단·중복/캐시/429·부분/정상0/마지막유효, 커버리지 분모·회차 일치·인증 무쓰기. Chrome/실제 확대 범위/배포는 operator.

| 요구 | 구현 경계 | 검증·미완료 |
|---|---|---|
| PT-002 전체 목록/지원 | universe_master/fields/store, 정확5 URL와 registry 원문 hash | 실제 제공17179행, KR2402/US6229 지원 분류. 원문 조회시각은 거래 기준일 아님 |
| PT-002·008 유한 입력/복구 | universe_cycle, kis_prices/transport, 저장된 slot/sequence/cache | 합성 KR6/US11·순환·중단/재시도·429·캐시 원시시각. 확대 미국 응답규칙/AMS 달력 운영 근거 필요 |
| PT-003 독립 선별/근거 | universe_screen, 기존 producer/qualification/analysis | 최근20 추천 입력 유지, 최대100봉 discovery20/60,120/252 부족 null. 공시unknown, 연구가격 미산정 보호 |
| PT-003·010 게시/조회 | service 원본 대조→기존 publication/query→assets/universe/views | 같은 candidate coverage, 실패 시 이전게시·회차차이 표시, 정상0 분리, readonly/auth·가격·출처·검색/복귀 |

U0–U3 로컬 구현을 완료했다. 관련 Python 고유47개(새 universe17 + KIS26 + acquisition3 + 의존경계1), fresh renderer/app26개(새범위5 + 기존상태/탐색21) 통과. 초기 검사 기대 두 곳(순환7회차 대신10회차, 기존허용 종목 요청에 대한 부정 대조)을 고치고 원래 의미/보호는 유지했다. Node 초기 두 기대도 actual KIS 연구미산정/카드 selector로 교정했고 실제가격/이력/반대근거 보존 검사는 유지했다. 전체 원장/회계/runner 회귀를 불필요 재실행하지 않고 해당 소스 hash를 대조한다. 자세한 로그·한계는 [인계](../../artifacts/universe-restoration-20260915-01/OPERATOR.md), [계약/마이그레이션](universe-restoration.md)에 있다.

새 소스의 실제 Chrome16case는 operator용 재현 명령만 제공하고 실행하지 않았다. 200%는 harness의640CSSpx/2x근사와 별도로 native 확대 육안수용이 필요하다. 실제 확대 시세/발굴/정책 전환/예약 회차는 이번 합성 통과로 입증하지 않는다. 이전 CR012US4 운영추천·현재 CR013미배포·투자성과 미검증을 구분한다. 전체 대상 최신분석은 미처리차집합0과 동일회차 검사 근거가 있을 때만 표시한다.

### CR013 review-01 / 2026-09-15

PT-002·003·008·010의 배포 전 결함 수정이다. 위 첫140후보/47Python·26Node는 당시 근거로 보존한다. `UNIVERSE_RESTORATION_REVIEW_TASK_SPEC.md`의 네 항목을 다음처럼 보완했다.

| 결함 | 실제 경계 | 수용 근거 |
|---|---|---|
| UR01 영숫자 국내 코드 누락 | universe_master registry v2→동적 KIS capability→원문 소속/시점 재검증→게시/조회 | 공식2604보통주 중 영숫자56개를 숫자만으로 제외하지 않음. 다른 기존조건 통과25개 복원; 합성0120G0.KS 정상 및 malformed/시장위조 거절 |
| UR02 알려진 관리·정리 위험 소실 | 원문 risk_flags(field/raw_value/state)와 registry지원·instrument 재검증 | oracle 전체 Y/N분포 일치; 008290 관리/정리 모두Y 제외. 국내지원2341은 risk후분모, US6229변경없음. 공시unknown과 알려진 경고는 별도 |
| UR03 sticky 실패 뒤 미시도 순서 소비 | universe_cycle의 claim 전 client.failed 확인, universe_store sequence의 실제시도 경계 | business실패1GET/뒤16deferred, 미시도cursor불변·복구기회/게시; token사전거절0GET, 전송timeout시도1/unknown |
| UR04 새 회사명 연결 누락 | universe_names→acquisition/producer→service 저장registry 재생성→analysis독립 원문추출 | 신규KR/US공식 국문·영문명과 기존별칭 양방향연결. registry/run/entry·행hash/수동mappinghash고정, 위조·짧은이름·티커·동명모호함 거절 |

20회사 제한은 명시400수동/400선택대상·합산최대800회사·800000bytes로 교체했다. dynamic최대11이름은 원래수동별칭9와 공식명칭2의 유한 합이다. 브랜드 추정/새뉴스/LLM은 없다. 기사전수커버리지를 주장하지 않는다. 관측4GET(0120G0/COST/KO/BTG, tokenPOST0)의 정확한 증거는 docs/universe-identity-observations.json과 원본SHA에 연결하고 예제에 D접두규칙을 명시했다. 표본외 API성공이나 공식보증이 아니며 매응답 exact identity/완료calendar/grace/기간 검사는 유지한다. XASE 달력의 실제 검증은 여전히 operator에게 남는다.

로컬 최종검증: review6 + 관련33 Python 모두 통과, actual renderer7(새회사명/위험2는 새생성fixture, 기존범위5는 보존fixture 재생) 통과. 첫 review 통합실패는 합성 policy 변경 후 readDB activepolicy/새version 전환이 빠진 검사 설정 문제였으며, 보호를 변경하지 않고 명시 전환했다. 최초 renderer의 ‘관련 항목’ 기대를 기존 실제 제목 ‘연결된 분석’에 맞추고 양방향 실제record 링크 검사는 그대로 유지했다. 실패로그는 보존한다. 기존 무관한 회계/runner/Chrome 전수검사를 반복하지 않았다.

[review-01 고정 인계](../../artifacts/universe-restoration-20260915-01/review-01/final-candidate/OPERATOR.md). 첫140/운영126 두 기준 변경·rollback과 metadata보존·새 policy version+set-policy를 함께 인계한다. Native 구현 완료와 실제 Ubuntu/Chrome·배포·확대회차·투자성과는 별도다.
