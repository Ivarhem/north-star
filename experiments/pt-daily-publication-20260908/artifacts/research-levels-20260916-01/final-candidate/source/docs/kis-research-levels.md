# CR014 — 동일 응답의 수정종가 연구 비교

2026-09-16 / PT-002·003·007·010. 이전의 모든 KIS 연구가격 보류를 **정책이 명시한 수정주가 + 동일 응답의 독립 검증**에 한해서 대체한다. 원주가와 불명확한 근거는 계속 미산정이며 과거 후보/계획을 수정하지 않는다.

## 근거와 좁은 의미

Operator가 확인한 [KIS 국내 공식 예제](https://github.com/koreainvestment/open-trading-api/blob/main/examples_llm/domestic_stock/inquire_daily_itemchartprice/inquire_daily_itemchartprice.py)의 `FID_ORG_ADJ_PRC=0`, [해외 공식 검사 예제](https://github.com/koreainvestment/open-trading-api/blob/main/examples_llm/overseas_stock/dailyprice/chk_dailyprice.py)의 `MODP=1`은 수정주가 요청 방식이다. 이것만으로 기업행사 전체 반영·배당·조정 알고리즘·지연 또는 최근 종가와 거래가능 가격의 일치를 입증하지 않는다. Native는 공식 API를 호출하지 않았으며 제공된 operator 계약을 구현했다.

`research-close-low20-2r-kis-adjusted-v1` 계획은 `kis-provider-adjusted-same-response-v1` 비교 계약을 포함한다. 기존 `research-close-low20-2r-v1`의 식/정밀도는 같다: 최근20완료 종가의 P=마지막, S=최소, R=P−S>0, T=P+2R, six_decimals_half_up. 새로운 계획 버전은 비교 허용 근거가 달라졌음을 나타내며 Yahoo 및 원주가 계획 버전은 바꾸지 않는다. 선정/위험/주문/체결/자동성과는 이 필드를 읽지 않는다.

원본 `corporate_action_comparability=unknown`은 그대로다. raw flag00/0/N 또는 사건 목록 없음으로 안전을 추론하지 않는다. 비교 계약은 오직 하나의 검증된 공급자 응답 안에서 수정종가를 비교한다는 뜻이다. 원시 응답을 Yahoo처럼 변환하거나 다른 응답/시점의 봉을 합치지 않는다.

## 생산·검증·저장 경계

기존 KIS acquisition/parser→producer→독립 qualification→analysis 흐름은 유지한다. 연구계획도 `kis_prices.verify_source`로 원래 request/body/hash/정규화/종목·시장·동적registry·요청모드·완료 세션을 재검증한다. 정책과 source가 모두 kis_adjusted_close이어야 하며 원시 `comparison_incompatible`는 거절한다. 변경된 본문/모드·혼합가격·누락/미래 세션·20개 미만·P=S·표시반올림 관계 붕괴는 숫자로 보정하지 않는다.100봉은 정규화된 동일 응답의 마지막20봉만 사용한다.

계획의 comparison에는 버전, provider_adjusted_same_response, 정규화 버전, 원래 요청 hash·모드, 원본문 sha256·응답 hash, source/raw hash,20봉 window hash와 한계를 저장한다. 기존 JSON 안에 저장하므로 DDL은 없다. 최초 generated_at와 future_evaluation.not_before_at 바인딩은 그대로다. 가격 기준일 뒤이면서 최초 기록시각보다 **엄격히 늦게** 마감한20세션만 향후 관찰 대상이며 평가엔진은 이번에 구현하지 않는다.

이전 version:record_id 바인딩/세대는 불변이다. 새로운 버전의 계획은 별도 키로 추가할 수 있지만 이전 unavailable 계획을 계산값으로 다시 쓰지 않는다. 새 정책 활성화 이후 신규 source/basis에 연결해 계산하며 과거 출처를 재표기하지 않는다. 기존 캐시는 kis_prices 재검증의 정책 basis/원래 요청 일치가 필요하므로 원주가 캐시를 수정주가로 재사용하지 못한다.

## 운영 선택은 별도

기본 정책·예제 원주가를 자동 변경하지 않는다. 제안하는 운영 delta는 정확히 다음2필드다(실제 기존 파일은 Native가 열거나 수정하지 않음):

```json
[
  {"op":"replace","path":"/version","value":"operator-terminal-universe-20260916-adjusted-research-v1"},
  {"op":"replace","path":"/price_contracts/kis_daily/price_basis","value":"kis_adjusted_close"}
]
```

별도 비교 활성화 boolean은 필요하지 않다. 명시된 basis와 새계획 version이 계약이다. Operator는 기존운영 버전/identity(20260915-v2 / 24d72fb99739f8acab886d2035676c312d60b326e4e4c560b87d82c4015ddff1)를 먼저 대조하고 이2필드 외 뉴스·달력예외·risk·예산/시세전용권한을 보존한다. 선택한 새 파일과 readDB의 `set-policy`를 같은 버전/hash로 활성화한다. 새 job·provider·예약은 없다. 롤백은 이전 소스와 이전 운영정책/set-policy를 함께 되돌리고 과거/새 계획 및 DB를 삭제하지 않는다.

## 표시·검증·한계

현재 카드/목록/상세와 1/2/3폭을 유지한다. 분석가격·기준일·연구 목표/손절·통화를 표시하고 KIS 수정종가 기준을 설명한다. 상세는 전체 기업행사 미확인·배당/조정/지연/체결가격 한계를 설명한다. 미산정 항목도 라벨·원인을 유지한다. 기업가치 예측이나 주문가격, 수익성 입증으로 표현하지 않는다.

제품 root: `python -B -m unittest tests_terminal.test_kis_research_levels.KISResearchLevels -v`. 새 fixture: `python -B -m tests_terminal.build_kis_research_fixture ../artifacts/<새격리폴더>`; 이어 `PT_KIS_RESEARCH_FIXTURE=../artifacts/<새격리폴더> node --test tests_terminal/test_kis_research_ui.mjs`. 관련 CR010/원주가 검사와 정확결과는 최종 OPERATOR/validation-results에 있다. Node actual renderer는 실Chrome 시각수용이 아니다. 실제 수정주가 응답·배포·숫자 게시·성과 확인은 operator 미완료 항목이다.
