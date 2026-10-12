# 완료 일봉 연구와 자동 모의 관측 계약

이 문서는 F4의 애플리케이션 연구 정책이다. 60분 유예·최대 유효기간·20bps 비용은 operator가 선택할 **예시 가정**이며 공급자의 확정 보증, 실시간 가격, 체결 또는 수익 보증이 아니다. 기본 `terminal-policy.json`은 변경하지 않았다. operator가 예제를 검토하고 실제 설정으로 채택해야 가격 연구가 활성화된다.

## 실제 cycle 연결

`cli _worker cycle → acquisition.collect → session_calendar.generate/save_calendar → prices.parse_chart → producer.produce → service.cycle → analysis/qualification → analysis DB candidate 재읽기 → publication → auto_performance.advance → paper_store → 조회 DB performance → query/web`다. 수동 observe 호출이나 새로운 예약은 필요 없다. GET은 달력 생성·시세 수집·성과 계산·쓰기 모두 수행하지 않는다. 과거 `observe` 명령은 합성 격리 검사 전용이며 운영에서 외부 `verified:true` 입력은 거절한다.

`configs/daily-acquisition.example.json`은 제한된 두 종목, RSS 배열(예제는 비어 있음)을 제공한다. 실제 뉴스 URL/종목 목록/시장/통화/공급자 exchangeName은 operator가 실제 응답과 대조한다. KSC/NMS도 설정 예시이지 worker가 확인한 운영 값이 아니다. 한 회차에 종목당 chart 요청 한 번, 최대20종목·응답2MB·64봉이다. 네트워크 검사는 전부 mock이었다.

<a id="eod-policy"></a>
## 정책과 달력 근거

`configs/eod-research.example.json`의 `price_contracts.yahoo_chart`에 version/source_ref/usage=`eod_research`/unit/price_basis/confirmation_grace_seconds/max_age_seconds 및 종목별 market/exchange/timezone/currency를 명시한다. 별도 `paper_policy`는 version/source_ref/entry_assumption=`last_confirmed_close_reference`/round_trip_cost_bps를 요구한다. 가격 또는 모의 정책이 없으면 해당 기능만 보류한다. 기사 24시간 정책은 독립적으로 적용된다.

`calendar_rules` 키는 가격 종목의 exchange와 같다. 필수 항목은 provider=`exchange_calendars`, package_version=`4.13.2`, version, source_ref=`https://github.com/gerrymanoim/exchange_calendars`, calendar_id, resolved_id, market, timezone, lookback_days(7~90), lookahead_days(1~14)다. 예제는 XKRX→XKRX/Asia/Seoul, NASDAQ→XNYS/America/New_York다. NASDAQ는 이 버전의 XNYS 별칭이며 독립 NASDAQ 공식 달력이라고 표시하지 않는다.

선택 의존성은 `requirements-calendar.txt`에 고정했다. 설치는 operator 경계다. worker는 설치·실제 SDK 일정 검증을 하지 않았다. 미설치/버전 불일치/생성 실패는 `calendar_dependency_missing_exchange_calendars_4.13.2`, `calendar_dependency_version_mismatch`, `calendar_generation_failed` 등으로 가격 입력을 보류하고 기사 게시를 전역 실패로 바꾸지 않는다. loader의 합성 평일/매일 목록은 운영 달력 증거가 아니다.

매 회차 실제 수집 전에 제한 범위 schedule을 생성하고 분석 DB에 등록한다. packet은 run_id/generated_at/rules_hash/content_hash/evidence_hash와 각 달력의 requested_id/resolved_id/package_version/source_ref/market/timezone/range_start/range_end/sessions_hash를 보존한다. 생성 시각·회차·시장/시간대·범위·원문 hash를 대조한다. 외부에서 packet을 수정 후 hash만 다시 계산해도 로컬 등록 사본과 다르면 거절한다. 이는 현재 로컬 생산 경계의 무결성 검사이며 공급자나 커뮤니티의 사실 정확성에 대한 암호학적 보증은 아니다.

정책 hash는 안정된 설정의 hash다. 매일 바뀌는 범위·생성 시각·세션 packet은 평가/후보의 별도 근거다. GET은 게시 당시 valid_until과 활성 정책 hash만 읽는다. 다음날 달력 갱신이 기사 등 기존 게시의 정책 불일치를 만들지 않는다. 실제 규칙/비용/가격 기준을 변경하면 명시적 `set-policy`와 재평가가 필요하다. 세션 범위 밖에서는 추정한 평일로 연장하지 않는다.

달력은 커뮤니티 구현이지 거래소의 실시간 보증이 아니다. KRX 정규장 09:00~15:30 및 Yahoo 일부 metadata의 15:00 불일치는 사용자/operator 인계 근거다. [KRX 안내 원문](https://global.krx.co.kr/contents/GLB/01/0109/0109000000/guide_to_trading_in_the_korean_stock_market.pdf), [달력 프로젝트](https://github.com/gerrymanoim/exchange_calendars)를 출처로 구분한다. 실제4.13.2 날짜/휴일/특별 세션 확인은 operator probe에 남긴다.

## 시점과 완료 판정

| 필드 | 의미 |
|---|---|
| provider_at / observations.at | 공급자 원래 봉 시각; 수집 시각이나 종가 시각으로 덮어쓰지 않음 |
| trading_day | 명시된 거래소 시간대로 읽은 봉 거래일 |
| session_close_at | 검증한 달력의 그 거래일 종료 |
| provider_reported_at | 원문 regularMarketTime; 세션 마감 정본이 아님 |
| collected_at | 실제 응답 수집 시각; 최초 수집 증거가 없으면 first_collected_at=null |
| provider_delay_raw/unit/seconds | 원문 지연값과 명시 단위. 누락은 null; 단위 근거 없으면 초로 환산하지 않음 |
| raw_hash | 원문 응답·정규화 관측·제외/차이 기록을 포함한 입력 hash |

close+확인유예가 **수집 시각 이전**인 봉만 사용한다. 최신 사용 가능 완료 세션과 거래일을 비교하고 max_age_seconds, 다음 세션 확인 유예, 달력 지원 범위로 유효기간을 제한한다. 미래/순서 모순/오래된 봉은 보류한다. Yahoo tradingPeriods 원래값과 달력 마감 차이는 raw.session_differences에 보존한다. 15:00 공급자 값으로 15:30 세션을 일찍 완료하지 않는다. 16:30 확인 유예 전에는 당일 봉을 제외한다. 장중 가격에 EOD 계약을 재사용하면 거절한다.

<a id="paper-policy"></a>
## 자동 판단·성과·복구

추천 후보를 stage할 때 내구성 있는 paper_job을 같은 분석 트랜잭션에 저장한다. 실제 게시 receipt가 published/partial이고 해당 record가 eligible·미만료일 때만 그 게시 ID/record ID/판단 시각/입력 근거를 고정한다. partial receipt라도 게시되지 않은 제외 기록은 판단이 되지 않는다. 진입가격은 결정 전에 이미 수집한 완료 종가이며 `collected_at <= decided_at`을 검사한다. 과거 종가에 실제 체결됐다고 표시하지 않는다. 동일 종목·가격 기준·동일 봉·전략·모의 정책 재게시는 기존 판단을 재사용하며 원래 게시 ID를 유지한다.

원래 비용·통화·가격 기준·정책·수집/봉 시각을 불변 저장한다. 다음 cycle은 검증한 가격 원문에서 완료 관측을 만든다. 종료가 판단 이후인 첫 봉을 **마감 시각순**으로 선택한다. 재수집은 원래 관측 metadata를 덮지 않고, 늦게 도착한 더 이른 후속 봉은 새 결과 revision으로 기록한다. 이전 결과 이력은 삭제하지 않는다. 진입 봉 정정/동일 봉 가격 충돌/통화·가격 기준 변경/분할 구간은 현재 성과를 보류하고 마지막 유효 성과를 별도 보존한다. 조정종가 혼합이나 분할 수익 보정을 임의 추정하지 않는다.

추천 게시 직후, 판단 저장 직후, 성과 게시 직후 중단되어도 다음 **cycle**이 outbox와 paper_job을 재읽어 중복 없이 복구한다. 운영 명령 `recover`는 게시 outbox 복구까지만 하며 자동 성과의 최종 복구는 다음 cycle에 수행한다. 후보와 receipt가 서로 다른 DB이므로 동시 커밋을 가정하지 않는다. 기존 F4 이전 게시를 새 모의 판단으로 소급 생성하지 않는다.

첫 판단은 후속 완료 관측 대기, 정상 자격0은 모의 판단0, 입력/정책 실패는 partial/unavailable이다. 실패가 기존 결과를 지우거나 정상0으로 바꾸지 않는다. 회차 실패가 이미 커밋된 독립 기사/추천 게시를 취소하지 않는다. 입력 단계 자체가 중단되면 다음 cycle이 복구하며 새로운 성공 성과를 만들지 않는다.

한 번에 pending 후보100개, 판단 재검토200개, 조회 투영 최근100개로 제한한다. 재검토는 오래 확인하지 않은 판단부터 순환한다. 봉 lookup은 asset/basis/ended_at 인덱스와 LIMIT2를 사용하며 전체 자료를 메모리 목록으로 가져오지 않는다. SQLite 이력은 누적 보존하므로 장기 디스크 증가 자체가 없어지는 것은 아니다. 화면은 재검토 대기를 표시하며 모든 판단을 그 회차에 재확인했다고 주장하지 않는다. 원래 archive 역사와 자동 판단은 별도 테이블/조회 영역이다.


후속 뉴스 연결 후보의 시각/정정 계약은 [news-links.md](news-links.md)를 따른다. 모의 판단은 이제 평가 시각이 아닌 커밋 후 관측 영수증 committed_at을 사용하며, 동일 가격의 후속 split metadata도 별도 이력으로 평가한다. 이전 평가시각만 있는 receipt를 소급 완료 시각으로 만들지 않는다.
