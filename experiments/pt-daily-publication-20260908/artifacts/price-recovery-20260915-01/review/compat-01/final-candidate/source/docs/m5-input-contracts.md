# M5 입력·보관 계약

이 문서는 설정 스키마이며 실제 공급자·거래소 검증 영수증이 아니다. 기본 기사 24시간 편집 정책은 유지한다. 운영 가격 계약과 캘린더를 발명하지 않으므로 기본 `price_contracts`와 `calendars`는 비어 있다. operator가 실제 응답과 근거를 검토해 명시적으로 채운다. 합성 fixture의 거래일은 현실 달력 근거가 아니다.

## 명시적 가격 취득

`terminal.cli run cycle --input <manifest.json>`의 `pt.acquisition.v1` 입력:

```json
{
  "schema": "pt.acquisition.v1",
  "feeds": [],
  "price_limit": 10,
  "price_sources": [{
    "adapter": "yahoo_chart", "symbol": "OPERATOR_SYMBOL",
    "market": "OPERATOR_MARKET", "exchange": "OPERATOR_EXCHANGE",
    "provider_exchange": "EXACT_RESPONSE_EXCHANGE",
    "timezone": "OPERATOR_IANA_ZONE", "currency": "OPERATOR_CURRENCY",
    "provider_delay_unit": "minutes"
  }]
}
```

위 값은 placeholder이며 실행 가능한 운영 설정이 아니다. `provider_delay_unit`은 응답의 `exchangeDataDelayedBy` 단위를 operator가 확인해 `minutes`/`seconds` 중 지정한다. 필드 또는 단위가 없으면 지연은 미확인이다. 이를 0초로 바꾸지 않는다. 원래 지연 값·단위·초 환산값을 함께 보존한다. 응답 필드 의미가 바뀌면 어댑터 검토가 필요하다.

- 고정 HTTPS Yahoo chart endpoint의 `interval=1d&range=1mo`만 사용한다. `symbol`은 URL escape한다. 수집 symbol 최대20, 입력의 `price_limit`은 1–20. 중복 URL은 한 번 취득한다. RSS 최대20개 URL. 응답당 최대2MB, 요청 timeout15초, 가격 최대64개 bar. 전체 작업 시간 제한·중지·잠금은 기존 실행기에서 적용한다.
- 응답 `meta.symbol/exchangeName/exchangeTimezoneName/currency/dataGranularity`를 명시 설정과 비교한다. 종목 코드로 시장을 추론하지 않는다. 불일치는 `quote_market_ownership_conflict`이며 해당 가격 취득만 실패한다.
- 공급자 epoch bar label은 UTC timestamp로 그대로 보존한다. 명시한 거래소 timezone으로 거래일을 매핑한다. 거래일에 대응하는 검증된 session close가 없거나 아직 완료되지 않은 bar는 분석 관측 목록에서 제외하고 원래 응답·제외 이유에 남긴다. `provider_at`은 bar label이지 종가가 실제 확정된 순간을 새로 관측했다는 뜻이 아니다. `session_close_at`은 달력 근거에서 온 값이다. `regularMarketTime`도 별도 `provider_reported_at`에 남긴다.
- 공급자 응답 원문 구조와 정규화한 관측은 `raw`에 남고 SHA-256으로 연결된다. 파일 교환 입력은 기존 `pt.source_bundle.v1`의 동일 source 필드를 사용한다. raw_hash가 주어졌는데 원문 재계산과 다르면 해당 자료를 보류한다. 해시는 로컬 무결성 검사이며 공급자 서명/정확성 보증은 아니다.
- 정상 응답에 가격이 없거나, 달력 미확인으로 관측이 모두 제외되면 자료 부족이다. 이를 정상 추천0으로 처리하지 않는다. 하나의 가격 실패가 기사 범주에 전파되지 않는다. 전체 입력 실패/부분 상태와 범주 게시 상태는 별도다.

## 가격 정책 스키마

F4부터 예약 일봉 연구는 [eod-research.md](eod-research.md)의 `usage=eod_research`와 매 회차 `calendar_rules` 계약을 사용한다. 아래 지연 필수/정적 세션 형식은 용도 미표기 구계약의 보수적 동작 설명이다. EOD는 실시간 지연 미확인을 보존하면서 완료 세션·수집 시각·확인 유예로 별도 판정한다. 장중 가격은 EOD 계약으로 통과할 수 없다. 실제 예제는 `configs/eod-research.example.json`이며 정적 calendars를 매일 수동 채울 필요가 없다.

`configs/terminal-policy.json`의 동일 파일을 CLI 수집→생산→평가→게시가 사용한다. 별도 테스트 전용 기본 정책이 없다. 아래 자리표시자를 operator 근거로 채운다.

```json
{
  "price_contracts": {
    "yahoo_chart": {
      "version": "REVIEWED_VERSION", "source_ref": "REVIEWED_CONTRACT_REFERENCE",
      "unit": "price_per_share", "max_age_seconds": 345600,
      "max_provider_delay_seconds": 900,
      "allowed_source_prefixes": ["https://query1.finance.yahoo.com/v8/finance/chart/EXACT_ESCAPED_SYMBOL?"],
      "instruments": {"OPERATOR_SYMBOL": {
        "market": "OPERATOR_MARKET", "exchange": "OPERATOR_EXCHANGE",
        "timezone": "OPERATOR_IANA_ZONE", "currency": "OPERATOR_CURRENCY"
      }}
    }
  },
  "calendars": {
    "OPERATOR_EXCHANGE": {
      "version": "REVIEWED_CALENDAR_VERSION", "source_ref": "VERIFIABLE_SESSION_REFERENCE",
      "market": "OPERATOR_MARKET", "timezone": "OPERATOR_IANA_ZONE",
      "valid_until": "TIMEZONE_AWARE_COVERAGE_END",
      "sessions": [{"trading_day": "YYYY-MM-DD", "close": "TIMEZONE_AWARE_CLOSE"}]
    }
  }
}
```

숫자 예시도 운영 사실이 아니다. 유효기간·지연 허용치는 operator가 검토한다. source_ref/version 없는 정책은 허용 근거가 아니다. 거래일 중복·마감 순서 모순은 `calendar_conflict`, 세션 범위 밖은 `calendar_out_of_coverage`, 계약 없음은 `provider_contract_missing`, 지연 미확인은 `provider_delay_unverified`다. 최신 완료 세션의 거래일과 비교하며 다음 완료 세션/캘린더 coverage 끝/명시 최대 연령 중 가장 빠른 시각에 만료한다. 주말·휴일·DST·단축장은 명시한 세션 근거로만 처리한다. 역사 가격 6개 이상에 대해서도 각 거래일과 완료 세션, timestamp의 현지 거래일이 일치해야 한다. 결측 세션을 평일 계산으로 채우지 않는다.

정책 변경은 최상위 version도 바꾼 뒤 명시적 `terminal.cli set-policy`로 조회 정책을 갱신한다. 과거 게시의 정책 hash/version이 다르면 만료로 보인다. 새 정책으로 실제 입력을 재평가·게시해야 현재 유효가 된다.

## 독립 자격 평가

`qualification.evaluate`는 정규화된 현재 생산 결과를 받아 매번 독립 계산한다. 입력의 `gate_assessments`, `trade_eligible`, 기술 score만으로 승인하지 않는다. critic/committee 등의 가상 조직 역할을 복제하지 않았다. 수행하는 검사는 다음과 같다.

1. 버전 있는 평가 규칙, 현재 run/stage와 source/raw hash 연결.
2. 시장·종목·통화·단위·출처 범위, 가격 유효기간/달력/지연 근거.
3. 최소6개 유한 양수 가격, 순서/미래 정보/거래일 일치, 유한 비음수 거래량.
4. 일일 변화와 관측 간 최대 절대 변동, 평균 거래량. 기본 편집 규칙은 일일10%·구간15% 상한, 평균10,000주 이상이다. 수익률을 보장하는 최적 임계값이 아니라 보수적 연구 제외 기준이다.
5. 원문에 연결된 반대 근거와 실제 생산자 재계산 결과 일치. 입력 문구/score를 바꿔 같은 ID로 내도 `producer_content_mismatch`다.

새 평가 결과에는 run_id, 별도 `:qualification` stage ID, 입력 hash, policy hash/version, 검사별 관측/이유를 저장한다. 게시 후보 저장→재조회→내용 해시 확인→원자적 포인터 변경은 유지한다. immutable 후보/조회 writer 검사는 `publication.publish`의 실제 트랜잭션 경계이며 존재하지 않는 외부 writer 승인으로 대체하지 않는다. 중지·잠금·종료 계약은 기존 실행기에서 유지된다.

모든 보호가 충족된 가격 입력이 추세 기준을 충족하지 않으면 정상 추천0이다. 정보부족·위조·실패·미확인은 0건 성공이 아니다. 추천은 연구 참고 자격이며 실주문 권한이 아니다. 급등주는 별도 변화 기준5%와 동일 가격 품질 검사를 통과해야 설명으로 게시한다.

## 사건 추출

모델 없이 원문 문장 하나(최대240자), 명시된 주체/주제, 실제 기사 발행 시각을 추출한다. 발행 시각을 사건 발생 시각으로 바꾸지 않는다. 공통 주체·고정 주제 키워드·명시된 시장/종목으로 최대3개 선행 보도를 연결한다. 같은 문장·같은 시각·미확인 시각은 시간순 사건 연결로 승격하지 않는다. 키워드 연결은 인과 추론이 아니다. 연결한 모든 기사도 게시 유효성 검사를 통과해야 하므로 새로운 기사 하나로 오래된 근거가 세탁되지 않는다.

같은 명시 시장·종목의 가격 관측이 있으면 시점을 별도로 보여준다. 미검증 가격 수치는 현재 사실/사건 흐름에서 제외하고 미검증 참고 자료로만 남긴다. 사실·전망·인과를 자동 확정하지 않으며 화면에 추출 규칙의 한계와 연결 자료 부족을 표시한다.
