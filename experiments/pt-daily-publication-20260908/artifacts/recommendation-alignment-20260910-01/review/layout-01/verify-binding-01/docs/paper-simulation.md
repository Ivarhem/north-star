# P1 합성 격리 모의 주문 계약

PRD v0.1 PT-001–PT-010 / S1–S6의 P1 구현이다. 기존 automatic-eod는 가격 변화 관측으로 유지한다. `paper_simulation`은 별도 평가 ID와 조회 문서이며 실제 주문·계좌·운영 설정을 사용하지 않는다. 호출은 `service.simulate_paper` 또는 명시적 `paper-simulate --isolated`뿐이다. 일일 cycle·예약·GET에 연결하지 않았다.

## 실행 예제

paper-trader root, 기존 Python/Node 환경, 새 fixture 폴더를 사용한다. 실제 시장 호출·설치·계좌 자료가 없다.

```sh
PYTHONDONTWRITEBYTECODE=1 python -B -m unittest tests_terminal.test_paper_simulation -v
PYTHONDONTWRITEBYTECODE=1 python -B -m tests_terminal.build_paper_simulation_fixture ../artifacts/p1-paper-simulation/operator-fresh
PT_PAPER_SIMULATION_FIXTURE=../artifacts/p1-paper-simulation/operator-fresh node --test tests_terminal/test_paper_simulation_ui.mjs
```

생성기는 실제 합성 수집→생산→게시→판단 고정→P1 명령→조회 투영을 실행한다. `commands.json`은 실행한 명령, `declaration.example.json`은 이미 실행된 첫 선언의 재현 입력이다. 같은 초기화된 합성 root와 같은 command_id로 다음 명령을 실행하면 중복 처리 없이 최신 투영을 확인한다:

```sh
python -B -m terminal.cli --root ../artifacts/p1-paper-simulation/operator-fresh/full paper-simulate --isolated --input ../artifacts/p1-paper-simulation/operator-fresh/declaration.example.json
```

`init`/`service.initialize`는 분석 DB에 `paper_simulations`, `paper_simulation_events`, `paper_simulation_outbox` 세 테이블을 명시적으로 추가한다. 조회 DB에는 기존 performance 테이블을 사용한다. 운영 DB에서 명령을 실행하는 절차가 아니다. 새 root에서 원래 게시 판단을 만들지 않고 임의 decision ID만 넣으면 거절한다.

## 선언과 입력

모든 요청은 `schema=pt.paper_simulation.v1`, `mode=paper`, `synthetic=true`, `evaluation_id`, `command_id`, 시간대 있는 `as_of`, `operation`을 가진다. `isolated=True`와 합성 표시가 모두 필요하며 live·일반 입력은 DB 처리 전에 거절한다. 요청 크기 최대200KB다. `declare`는 아래 선언과 실제 저장된 `decision_id`를 받는다.

선언 필드: `declared_at/start_at/end_at`, strategy_version, research_policy 전체, currency/market/symbol, initial_cash, max_exposure/max_loss/max_position_shares/max_orders, fee_buy/fee_sell/slippage_bps, max_fill_shares/volume_fraction/order_ttl_seconds, valuation_times, benchmark, cost_version/fill_version, cost_method/rounding/exit_rule/transfer_policy. 실제 예시는 합성 생성 파일을 참조한다. 값 누락·잘못된 형식은 오류이며 기본 자금이나 비용을 추정하지 않는다.

고정 구현: 한 통화·종목, `weighted_average_including_buy_fees`, `six_decimals_half_up`, `explicit_reduce_only`, `synthetic_deposits_only`, `same_asset_buy_hold_before_fees`. 소수 수량·공매도·신용·환전·출금은 지원하지 않는다. 수량은 양의 정수, 비용은 체결 건당 명시 금액이며 매수 원가에 배분하고 매도 실현손익에서 차감한다. 반복 부분체결은 각 체결에 비용이 적용된다. Decimal 금액은 소수6자리 ROUND_HALF_UP, 일부 매도의 배분 원가는 같은 규칙으로 반올림하고 전량 매도 시 잔여 원가를 모두 제거한다. 금액/비율은 JSON 문자열로 보존한다. 이 통화/정밀도 선택은 합성 검증 계약이며 실제 시장의 호가·세금 규칙 승인이 아니다.

선언은 최초 command와 함께 불변 저장한다. 선언 변경은 새 평가 ID를 요구한다. 초기 선언은 당시 유효한 synthetic 게시 record와 커밋 영수증·auto_paper_decision을 대조하고 원문 hash·실제 게시 후 판단·수집≤판단·전략/정책/통화/시장/심볼을 검증한다. 판단을 다시 계산한 ID/입력/가격 기준과 맞지 않으면 거절한다. 과거 게시/판단/원문을 새 성공으로 바꾸지 않는다. 시간은 합성 요청의 명시 시각이며 실제 운영 실행 시각 증거가 아니다.

반올림 계약 보완(2026-09-09): 참고 가격과 비용은 예약·주문 위험 검사 전에, 체결 가격은 원본에 슬리피지를 적용한 뒤 수량 한도 검사 전에 소수6자리로 확정한다. 동일한 확정 단가·체결당 수수료를 현금/예약/노출 검사와 반환 체결 및 회계가 사용한다. 총액만 반올림한 값으로 수량을 허용하지 않는다. 확정 단가가0 이하이면 미체결이며, 명시한 비음수 수수료가 반올림으로0이 되는 것은 이 정밀도 계약의 결과다. 원본 가격·비용 선언은 보존한다. 기존 잔량 예약이 체결 후 현금을 넘으면 같은 transaction에서 잔량을 취소한다. 과거 저장 체결을 재계산하거나 수정하지 않는다.

## 상태·체결·평가

| 명령 | 결과와 보호 |
|---|---|
| declare | 평가/원래 판단 고정. 중복 ID+동일 내용은 재사용, 다른 내용 충돌 |
| hold | 정상 보류, 주문 없음. 데이터 실패와 구분 |
| order(side,quantity) | 위험 검사 후 intent_id. buy는 원래 판단의 유효기간 안, sell은 고정한 reduce-only 정책과 실제 paper 보유/예약 수량 안 |
| fill(intent_id,price_candidate_id) | 저장된 후보/원본 hash·회차 달력·EOD 시점/단위/통화 검증. 의도 뒤 첫 완료 봉과 명시 수량/거래량 가정으로 filled/partial/unfilled/unknown |
| cancel(intent_id) | 미체결 잔량 취소·예약 해제. 기존 체결을 삭제하지 않음 |
| stop/resume | 위험 증가 중지/해제. 매도 위험 축소·취소는 별도이고 재개 후에도 주문/체결마다 위험 검사 |
| mark(price_candidate_id,slot 선택) | 최신 유효 완료 가격으로 평가. 선언한 slot과 봉 종료 시각이 일치해야 평가 표본 기록 |
| deposit(amount) | 합성 입금만. 현금 보존식에 포함하고 투자 손익에서 제외. 현금흐름 조정 방법이 없는 순수익률/낙폭은 null |

입력 가격은 요청의 `verified`/price 값이 아니라 저장된 분석 후보와 원자료에서 읽는다. 게시 자격 보류인 가격도 가격 자체가 유효하면 청산/평가 근거가 될 수 있다. 그렇다고 새 추천 자격을 부여하지 않는다. 가격429·미확인·원본/계약/달력 충돌·미래 수집은 보류한다. 기사 범주의 결과는 변경하지 않는다.

현금 예약은 수량×판단 때 참고 가격+매수 비용이다. 체결 직전에 현재 현금·다른 예약·원래 예약 예산·보유/노출/손실 한도를 재검사한다. 가격 상승으로 예산이 부족하면 수량을 줄이거나 미체결이다. 원자료 거래량×volume_fraction의 정수 내림과 max_fill_shares로 제한하고 같은 봉에서 이미 사용한 합성 수량도 차감한다. 잔량은 다음 명시 fill 명령이나 cancel/expiry로 처리한다. 가격만으로 전량 체결을 선언하지 않는다. 실제 주문서/시장 충격 재현 모델은 아니다.

fill의 원래 봉 마감, 원래 공급자 시각, 수집 확인, 명령 평가 시각을 구분한다. 첫 미래 봉은 종료 시각으로 선택하고 같은 의도에 동일 봉을 재사용하지 않는다. fill/비용/잔고는 한 분석 DB 트랜잭션이다. 완료 가격을 장 시작에 알고 있었다고 기록하지 않는다. 가정 체결 가격과 현재 평가 가격도 다르며, 오래된 fill을 나중에 처리하더라도 평가에는 해당 입력의 최신 유효 가격을 사용한다.

사용한 가격이나 진입 기준에 의미 있는 가격/분할 기준 정정이 있으면 새 평가를 보류하고 기존 주문·현금과 이전 유효 결과를 보존한다. 무관한 응답 hash/metadata 변화만으로 체결을 취소하지 않는다. 원본 후보는 기존 분석 이력에, P1 상태/정정 시도는 명령 이벤트와 outbox에 남는다. 정정된 체결을 자동으로 재작성하는 기능은 P1에 없다.

성과는 현금·수량·비용 포함 원가·실현/미실현·equity·입금을 뺀 총손익·순수익률·수수료·주문 수와 fill 수를 각각 제공한다. 비교는 평가 시작 때 이미 알려진 같은 종목 기준 가격 대비 비용 전 보유 결과다. 이는 초과수익이나 투자 우위의 증명이 아니다. 최대 낙폭은 선언한 평가 표본에서 계산한다. 중간 slot 누락은 null이며 현재 equity가 있다고 전체 낙폭을 확정하지 않는다. 현재 가격이 만료되면 equity/미실현 등은 미확인, 과거 완료 평가를 따로 표시한다. 연속 장중 낙폭을 보장하지 않는다.

독립 예시: 현금2000 → 10주×100+비용2로998 → 4주×110−비용1로1437. 남은6주 원가601.2, 실현38.2. 가격108에서 미실현46.8, equity2085, 총손익85, 순수익률4.25%. 값은 합성 수용 검사이며 실제 운용 자금/수익이 아니다.

## 영속화·복구·조회

command_id+평가 ID의 원문 hash가 다르면 거절한다. 상태·명령 이벤트·조회용 outbox를 한 트랜잭션으로 저장한다. intent 커밋 후, fill/잔고 커밋 후, 조회 게시 후 각각 중단해도 같은 명령 재실행은 중복 주문/수수료 없이 최신 outbox를 게시한다. 낮은 revision의 뒤늦은 게시와 동일 revision의 다른 내용은 현재 결과를 덮지 못한다. 분석/조회 DB 동시 커밋을 요구하지 않는다.

SQLite BEGIN IMMEDIATE로 같은 평가의 동시 명령을 직렬화한다. 기존 batch 잠금 파일을 삭제하거나 바꾸지 않는다. 배치 프로세스 supervisor와 paper 거래 상태는 별도 책임이다. 이 명시적 합성 명령은 예약 job으로 등록하지 않으며 실제 batch 유지보수 정책이나 운영 예약을 우회해 연구/외부 수집을 시작하지 않는다.

평가당 최대100주문(선언은 더 작게 가능), 300명령, 100평가시점, 20합성입금이다. 가격 입력은 기존 최대64봉과 수집 상한을 재사용한다. 상태 스냅샷/outbox는 이 상한 안에서 보존한다. 평가를 무기한 이어 붙이지 말고 새 ID로 분리한다. 조회는 기존 performance 최근100문서를 사용한다. P2 장기 보존/자원 정책을 자동 도입하지 않았다.

기존 GET `/api/performance`는 조회 DB의 performance 문서만 읽는다. paper 주문 제어 POST나 새로운 인증/계좌 경로는 없다. 성과 화면의 별도 패널은 ID·원래 판단 근거·부분체결·잔고·평가·이전 유효 결과를 표시하며 실행 버튼을 만들지 않는다.

## 인계·운영 경계

`P1_IMPLEMENTATION_REPORT.md`, `P1_CHANGED_FILES.json`, `artifacts/p1-paper-simulation/validation-results.json`과 final-candidate를 함께 검토한다. 기존 분석 테이블·automatic-eod·archive·인증/운영 정책은 보존한다. 새 schema는 별도 테이블 추가이며 대량 이관/삭제가 없다. rollback 때 기존 DB/실제 기록을 삭제하지 않으며 P1 테이블은 남겨도 이전 소스가 사용하지 않는다. 운영 적용·P2 반복 평가·P3 실거래는 별도 범위이며 이 worker가 진행하지 않았다.
