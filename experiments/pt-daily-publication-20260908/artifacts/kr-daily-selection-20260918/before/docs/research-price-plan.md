# 연구 가격 시나리오 / research-close-low20-2r-v1

추천·분석가격/기준일·목표/손절·근거·시장 동향은 최종 자동 투자 목적의 중간 판단을 사용자가 평가하는 필수 기능이다. 이번 구현은 **기존 추천에 설명용 관찰 기준을 연결**한다. 추천 선정·순위·주문/회계는 이 값을 읽지 않는다. 기존 legacy optimizer/auditor/fund 모델의 복원이 아니다.

## 공식과 표시

P는 실제 분석에 쓰인 최근 완료 거래일 종가다. 분석일을 포함한 최근20개 완료 거래세션 종가의 최저가 S, R=P−S>0, T=P+2R을 계산한다. 예: 종가100…118,125 → P125/S100/R25/T175. 21개 자료의 첫 저점은 최신20창 밖이면 제외한다. 같은 입력에 통화 단위 배수만 바꾸면 P/S/T도 그 배수로 변한다.

`목표가` T와 `손절가` S 옆에 “20거래일 종가 저점 기준 · 손익비 2:1 연구 시나리오”를 표시한다. 20과2R은 초기 연구 정책 선택값으로 최적성·수익성·기업가치·상승예측을 보증하지 않는다. 미래평가는 가격 기준 거래일보다 뒤이며 최초 기록 시각보다 엄격히 나중에 마감되는 거래일 중 처음20개 완료 종가가 T이상/S이하인지 비교하는 기준만 최초 기록에 고정했다. 최초 기록과 같은 시각에 마감된 세션은 제외한다. 장중 도달·실제 체결·비용 포함 손익이 아니다. 이번에 미래 평가를 실행하지 않는다.

Decimal 원본 십진 표현으로 공식을 계산하고 정확한 P/S/R/T 문자열을 보존한다. S/T 표시값은 소수6자리 half-up이며 표시 P/S/T가 0<S<P<T를 만족하지 않으면 미산정한다. 관계를 맞추려고 숫자를 밀어 올리거나 위험거리를 보정하지 않는다. 분석가격 P의 원래 숫자는 그대로 보존한다. 주문/회계 반올림은 바뀌지 않는다.

## 출처·세션 검증

`analysis.analyze`가 이미 검증한 evaluation policy/calendar를 순수 `research_price_plan.build`에 전달한다. 다시 원본 해시·EOD source_validity·통화/종목/시간대/단위와 price_basis를 확인한다. 분석 완료 기준시각 이후 자료와 수집은 허용하지 않는다. 기대하는 최신20완료세션 목록과 입력의 최신20 거래일이 정확히 같아야 한다. 단순 평일 계산은 없고, 기존 달력의 출처/버전/회차 evidence 및20세션 hash를 저장한다.

정상 Yahoo 경로는 기존 `prices.parse_chart`의 `indicators.quote[0].close`를 그대로 사용한다. `adjclose`로 조용히 바꾸지 않는다. `yahoo_chart_close`라는 명시 공급자 계약의 의미를 보존하며 원시 무조정/배당조정 가격이라고 임의로 부르지 않는다. 같은 검증된 price_basis의20개 종가만 비교한다. 알려진 기간 내 split 또는 명시 비교 불가능 기업행사 자료가 있으면 보류한다. 응답에 기업행사가 없다는 사실이 모든 기업행사 검증 완료를 뜻하지 않는다. 공급자 최종성·실시간 가격 보증을 추가하지 않는다.

20미만, 세션 누락/중복/역순/미래/미완성, 가격 비정상, 원본 정밀도 미확인, 기준/통화 불일치, 기업행사 비교불가, R0, 반올림 관계붕괴는 각각 미산정 사유를 남긴다. 미산정은 추천 자격 탈락과 별개다. 19개만 있어도 기존 추천 검사를 통과하면 추천과 분석가격은 공개하고 목표/손절만 “완료 종가20거래일 미만”으로 표시한다. 기본 price adapter·대상/범위·가격정책·429는 변경하지 않는다.

## 불변 기록과 저장 경계

1. 분석은 `research_price_plan`에 공식 정책/해시, 원본 snapshot/source/hash, 공급자·시장·거래소·통화·단위·가격기준, 거래일 범위20/창 hash, P/S/R/T와향후20세션 비교정의를 만든다.
2. `analysis_store.stage`의 기존 BEGIN IMMEDIATE 트랜잭션 안에서 해당 analysis ID의 JSON에 `research_price_plans[version:record_id]`를 **최초 한 번 추가**한다. 기존 input/metadata는 변경하지 않는다. 기존 분석에 계획이 없었던 경우에도 과거에 알고 있었다고 꾸미지 않고 실제 최초 저장의 `generated_at=utcnow()`를 별도로 남긴다. `basis_at/analysis_completed_at/collected_at`은 원래 분석/수집에 맞춘다. 새 최초 바인딩은 `future_evaluation.not_before_at=generated_at`을 plan ID 해시 계산 전에 같은 트랜잭션에서 고정한다.
3. 같은 입력·분석 ID·계획 버전의 재시도는 첫 바인딩을 재사용한다. 미산정 사유도 최초 기록으로 보존한다. 새 입력/정책으로 새 분석이 생기면 새 계획을 만들고 과거 candidate/generation은 그대로다. 공식 버전과 정책 해시는 유지한다. 관찰 시작 계약은 별도 `start_contract_version=after_first_binding_v1`로 식별한다. 예전 계약으로 이미 바인딩된 계획은 시작 경계를 소급 추가하지 않으며, UI는 경계 미기록과 소급 평가 불가를 표시한다.
4. 후보의 plan과 `price_reference.target_price/stop_price/levels_*`를 함께 고정한다. 기존 후보 재읽기→원자적 publication→readonly query는 JSON을 전달한다. GET·화면은 계산하지 않는다. 게시 직전 중단에도 outbox/바인딩을 재사용한다.

분석 JSON의 부가 키만 추가하므로 DDL/migration/새 테이블/초기화 변경은 없다. 이전 게시에 계획을 소급 삽입하지 않는다. 원래 분석 ID, source/정책 hash, 추천 자격·근거는 새 필드 외 동일하다. 자동 관측과 P1/P2는 이 계획을 소비하지 않는다.

## 최초 기록 이후 관찰 시작 계약 / binding-01 (2026-09-10)

새 `future_evaluation.start=first_20_sessions_after_basis_day_and_first_binding`은 두 조건의 AND다:

- 거래소의 원래 `trading_day > basis_trading_day` (`trading_day_comparison='>'`).
- 검증된 해당 세션의 `session_close_at > not_before_at` (`session_close_comparison='>'`). 서로 다른 UTC offset은 실제 시점으로 비교해야 한다.

두 조건 모두 엄격한 부등호이며, 최초 기록과 같은 시각의 마감도 제외한다. 둘을 만족하는 세션 중 시간순 처음20개를 관찰한다. 기준일 뒤20개를 먼저 고른 후 일부를 버리는 뜻이 아니다. 장 시작·수집·분석 완료시각을 세션 마감으로 대체하지 않는다. 예: 기준일9/9, 최초 기록9/12 06:30Z라면 9/10·9/11 마감과 정확히9/12 06:30Z 마감은 관찰 대상이 아니다. 재시도/복구/조회는 처음 경계를 이동하지 않는다.

수정 전 107개 후보에는 이 경계가 없었다. 그 후보의 독립 Python/Node 및 Chrome30 통과는 사용자 제공 사실이며 이번 신규 후보의 Chrome 수용으로 대체하지 않는다. 기존 과거계획·후보·가격은 수정하지 않는다. 계획의 시작 정의만 저장했으며 세션 선택/성과 계산 엔진은 여전히 미구현이다.

## 후속 관측의 미구현 범위

`auto_performance.verified_points`와 `paper_store`의 완료시각·원본/정정·중복보존을 재사용할 수 있지만 현재 첫 후속관측은 연구계획20세션 평가가 아니다. 후속 단계는 첫 plan/publication을 고정하고20완료종가 수집순서독립/부족·미성숙/정정·기업행사·목표/손절/미충족을 검사해야 한다. 이후 P1 모의체결·비용·현금/포지션 결과를 별도 원장 의미로 연결한다. 실제 계좌 수익과 구분한다. 새 평가엔진·예약은 이번에 만들지 않았다.

[검사](../tests_terminal/test_research_price_plan.py) · [actual renderer 검사](../tests_terminal/test_research_plan_ui.mjs) · [binding-01 고정 인계](../../artifacts/recommendation-alignment-20260910-01/review/binding-01/OPERATOR.md). Chrome/운영429해제·실추천·배포·투자성과는 operator 별도 확인이며 합성 성공으로 대체하지 않는다.
# CR014 보완 / 2026-09-16

아래 CR010 산식/불변 최초기록 계약은 유지한다. [KIS 동일응답 수정종가 계약](kis-research-levels.md)에 한해 `research-close-low20-2r-kis-adjusted-v1`을 별도 바인딩한다. 원주가 미산정·기업행사 coverage unknown·기존 Yahoo 규칙·선정/주문 비사용은 그대로다. 공식 요청모드는 수정주가 요청이라는 의미만 확인하며 배당/전체기업행사/체결가능가격을 보증하지 않는다. 과거 버전의 unavailable 계획/세대는 변경하지 않는다.
