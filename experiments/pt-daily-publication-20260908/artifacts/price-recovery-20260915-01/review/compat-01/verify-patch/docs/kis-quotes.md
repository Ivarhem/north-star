# KIS 시세 전용 일봉 · CR-012

현재 가격 수집 실패의 확인된 원인은 Yahoo 첫 요청429다. KIS는 명시적으로 선택하는 독립 공급원이며 Yahoo 실패 후 자동 대체 경로가 아니다. 이 구현은 실제 KIS 접근이나 추천 생성 성공의 증거가 아니다. 원래 CR011 화면·시각/TTL·자격·주문/회계·인증 경계를 유지한다.

## 제공된 공식 계약과 한계

operator 제공 공식 예제 사본의 hash와 출처는 인계의 `provider-doc-evidence.json`에 보존한다. [국내 일봉 예제](https://github.com/koreainvestment/open-trading-api/blob/main/examples_llm/domestic_stock/inquire_daily_itemchartprice/inquire_daily_itemchartprice.py), [해외 일봉 예제](https://github.com/koreainvestment/open-trading-api/blob/main/examples_llm/overseas_stock/dailyprice/dailyprice.py)를 따른다. [공식 토큰 예제](https://github.com/koreainvestment/open-trading-api/blob/main/examples_llm/auth/auth_token/chk_auth_token.py)는 expires_in을 초로 정의하며, [공식 저장소](https://github.com/koreainvestment/open-trading-api)는 EGW00201을 초당 거래건수 초과로 설명한다. Native는 공개 문서만 확인했고 실제 API·자격증명은 읽거나 호출하지 않았다.

| 항목 | 요청/원본 | 분석·게시 계약 |
|---|---|---|
| 국내 | GET inquire-daily-itemchartprice, TR FHKST03010100, J/6자리/D, FID_INPUT_DATE_1/2 | stck_shrn_iscd가 요청 종목과 같아야 함. 원래 앱 symbol은 .KS 유지 |
| 미국 | GET dailyprice, TR HHDFS76240000, AUTH 빈값/EXCD NAS/SYMB/GUBN0/BYMD | rsym은 실시간조회 코드. 문자열 조립으로 추정하지 않음. policy의 종목별 expected_rsym과 identity_source_ref가 필요 |
| 원주가/수정 | 국내 FID_ORG_ADJ_PRC=1/0, 미국 MODP=0/1 | kis_original_close / kis_adjusted_close. 응답값을 다른 기준으로 변환하지 않음 |
| 가격/거래량 | 국내 stck_clpr/acml_vol, 미국 clos/tvol | 유한한 양수 종가·비음수 거래량. 문자열을 숫자로 파싱하되 가격을 새로 산출하지 않음 |
| 기준일 | stck_bsop_date / xymd | precision=date, provider_at=null, observation.at=null. 달력 close는 별도 session_close_at |
| 수집/원본 | 성공 시세 body·요청 기간/조정 옵션·수집시각 | 정확 UTF-8 body와 provider_body_sha256, 파싱 JSON의 provider_response_hash, 전체 raw_hash, source ID. headers/token/env/오류 body 제외 |
| 통화/시장 | 12종목의 명시 설정·응답 소속 대조 | KR/XKRX/Asia_Seoul/KRW, US/NASDAQ/America_New_York/USD. 응답에 통화 필드가 없다면 공급자 보고 통화라고 주장하지 않음 |
| 기업행위 | 국내 flng_cls_code/prtt_rate/mod_yn 그대로 보존 | 코드 뜻·완전한 기업행위 범위 미검증. 양쪽 공급자 모두 비교가능성 unknown, 연구 목표·손절 미산정 |

시장별 실제 timezone 문자열은 `Asia/Seoul`, `America/New_York`다. 해외 rsym/zdiv 및 국내 종목코드/기업행위 필드의 실제 응답 유무·형식은 operator가 확인해야 한다. zdiv는 값의 소수점 수 메타데이터로 보존하며 clos에 10의 거듭제곱을 곱하거나 나누지 않는다. 정규화는 날짜 정렬을 명시적으로 수행한다. 원본의 단조 오름/내림은 허용하고 중복·혼합 순서는 거절한다. 응답 최대100행/2MB, 분석 관측은 정확히 최신 완료20세션이다. 해외 BYMD 이전 추가행은 원문에 남기고 관측에는 포함하지 않는다. 국내 요청기간 밖 행은 거절한다.

## 정책·요청 범위

`configs/kis-acquisition.example.json`은 기존 US8/KR4만 포함한다. 각 spec의 adapter=kis_daily가 있어야 선택한다. `configs/kis-eod.example.json`의 별도 kis_daily 계약은 version=kis-daily-date-v1, grace=3600, max_age=345600, usage=eod_research, unit=price_per_share다. 원래 Yahoo 계약/어댑터와 기본 terminal-policy는 바꾸지 않는다. 운영자는 기존 기사 feeds/news_entities/자격 설정을 보존하고 KIS 설정만 병합한다. 예제의 빈 feeds가 기존 피드를 지우라는 뜻은 아니다.

예제 미국 expected_rsym/identity_source_ref는 의도적으로 null이다. operator가 실제 종목·EXCD·응답 rsym의 대응 근거를 남겨 채우기 전에는 미국 요청을 보내지 않는다. 합성 검사에서는 `SYNTHETIC-NAS-…`와 `synthetic:` 근거를 주입하며 운영 예제에 가짜 실제값을 넣지 않는다. 증거 참조는 계좌·토큰 없는 로컬 shape receipt 등의 식별자면 된다.

회차 calendar_rules의 exchange_calendars 4.13.2 근거를 재사용한다. NASDAQ는 XNYS alias라는 기존 한계를 보존한다. 지원 범위/최신20세션·확인유예가 확보되지 않으면 해당 가격만 보류한다. 날짜를 공급자 시각으로 만들지 않는다. 세션마감은 관측 정렬·완료 여부의 경계이며 원본 시각이 아니다. source_validity와 독립 qualification은 그대로 적용되고 KIS는 원문 재파싱과 정규화 대조를 추가한다. 임의 수정한 관측에 다시 hash를 달아도 원문과 불일치하면 자격을 얻지 못한다.

연구계획은 기존20일/2R·최초기록 이후 관찰 규칙 그대로다. KIS 기업행위 근거 미확인 때문에 이번 계약은 숫자 목표/손절을 만들지 않는다. UI에는 “기업행위·종가 비교 가능 여부 미확인”을 표시한다. 자격 통과/정상0/수집 실패/연구가격 미산정은 서로 다른 상태다. 새 평가·주문 정책은 없다. 기존 automatic-eod의 timestamp 관측 검증은 날짜만 있는 KIS 후속 관측을 수용하지 않으며, 이번 작업은 이를 완화하거나 새 성과를 만들지 않는다. 기존 판단/성과 보존과 실패/대기를 유지한다. KIS 모의성과 확장은 별도 계약 검토가 필요하다.

## 시세 전용 transport와 주입

허용 host는 `https://openapi.koreainvestment.com:9443` 하나다. GET은 두 정확한 시세 경로/쿼리 키/12종목, POST는 `/oauth2/tokenP`만 허용한다. redirect/proxy/대체host/주문·계좌 경로는 지원하지 않는다. `Client`는 import 시 env를 읽지 않고 명시 KIS 요청이 기존 영속 host cooldown을 통과한 뒤 만들어진다. 계좌번호 환경변수를 읽지 않는다.

| env | 계약 |
|---|---|
| KIS_ENABLE_READONLY | 반드시 문자열 1. 미설정은 비활성 |
| KIS_BASE_URL | 위 host와 정확히 같아야 함 |
| KIS_APP_KEY / KIS_APP_SECRET | operator가 host 내부에서 주입. 코드/DB/로그에 저장하지 않음 |
| KIS_ACCESS_TOKEN | 제공하면 그대로 재사용. 유효성/만료의 실제 판단은 응답; 401/403에 자동 재발급하지 않음 |
| KIS_TOKEN_CACHE | token env가 없을 때만 사용하는 전용 mode600 파일. 기존 watcher 캐시를 덮지 말고 별도 경로 사용 |
| KIS_MIN_REQUEST_INTERVAL_SECONDS | 명시 유한값 0.1~60. 예시1초. 연속 요청 간격이며 재시도 timer가 아님 |
| KIS_HTTP_GET_RETRIES | 이번 안전 계약은 0만 허용. 기존 값이 양수이면 명시 설정 오류로 중지 |

캐시는 `{"base_url":"https://openapi.koreainvestment.com:9443","expires_at":"timezone 포함 ISO","access_token":"…"}` 형식이며 그룹/다른사용자 접근 불가, 소유자 일치, regular file, symlink 금지다. 기존 캐시 형식을 추측하거나 자동 변환하지 않는다. 최초 토큰이 없으면 고정 lock 파일의 비차단 배타 소유자만 POST1회 수행한다. 만료까지60초 넘게 남은 cache는 재발급 없이 재사용한다. 인증/파싱/전송 실패 후 같은 client는 재시도하지 않는다. token 응답 expires_in은 초이며 유효 범위60초 초과~86400초다. 키/토큰/secret가 성공 quote body에 반사되어도 저장 전 거절한다. 실패는 고정 코드만 노출한다.

HTTP429와 EGW00201은 기존 provider_throttle의 분석측 metadata에 기록한다. 업무 제한은 원HTTP200과 rate_origin을 추가 보존하고 response_status429는 제한 분류로 사용한다. Retry-After 초/HTTP날짜, 없으면 기존 application_default3600초를 적용한다. 이는 공급자 확정 재개 시각이 아니다. 같은 회차 나머지 요청과 대기 중 다음 회차는0회, 만료 후 일반 실행만 접근한다. KIS와 Yahoo는 독립 host지만 자동 순환은 없다. 다른 뉴스 host의 정상 기사는 계속 분석·게시할 수 있다.

## 격리 검사

제품 루트에서 `python -B -m unittest tests_terminal.test_kis_prices tests_terminal.test_kis_transport -v`.
`python -B -m tests_terminal.build_kis_fixture "$PT_KIS_QA"`는 **workspace artifacts 하위 새 폴더**에 실제 합성 입력→게시→조회 fixture만 쓴다. 이어 `PT_KIS_FIXTURE="$PT_KIS_QA" node --test tests_terminal/test_kis_ui.mjs`.
실행 가능한 고정 source·patch/rollback·추가 회귀와 operator 연결 절차는 [이번 인계](../../artifacts/price-recovery-20260915-01/OPERATOR.md)를 따른다.
