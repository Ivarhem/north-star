# RSS 관찰기업·게시 시각·가격 정정 계약

이 버전은 모델 없이 **원문 이름 일치**를 찾아 관찰종목의 다른 분석으로 연결한다. 기업 이름은 operator 설정이며 계좌/보유종목 조회를 사용하지 않는다. 같은 기업의 언급은 기사 주장·인과관계·투자 수익의 검증이 아니다.

## 설정과 실제 경로

`configs/news-watch.example.json`은 삼성전자/Samsung Electronics와 엔비디아/NVIDIA를 market+symbol에 명시적으로 매핑한다. 이 객체를 검토한 정책 파일의 `news_entities`에 넣는다. 가격 설정은 `eod-research.example.json`과 같다. 기존 정책에서 매핑을 추가·변경하면 최상위 version도 새로 부여하고 operator의 명시적 `set-policy`로 반영한다. 활성 기본 정책/작업 설정은 이번 후보가 바꾸지 않았다.

`configs/news-acquisition.example.json`은 두 공개 가격 관찰 종목과 broad 경제/시장/기업 뉴스 RSS 세 개를 묶는 예제다. `.invalid` URL은 **교체가 필요한 자리표시자**이며 실제 수집원 검증 주장이 아니다. operator가 허용된 실제 HTTPS RSS/Atom URL 세 개로 교체한다. 특정 종목 검색 피드가 아니어도 원문에 등록한 이름이 있을 때만 연결된다. 주소나 대문자 ticker만으로 기업을 판정하지 않는다. 공개 시세와 기사 수집 외 모델 호출은 추가하지 않는다.

실제 경로는 `acquisition.parse/collect → news_entities.attach → producer/events → ingestion.normalize → analysis의 정책/원문 재검증 → stage/재읽기 → publication → query.evidence → web → views`다. 추천·급등주의 기존 가격/품질/위험/원문/생산자 검사와 독립적이다. 새 설정의 기업 이름이 없거나 모호하다고 가격 추천에 pass/fail을 부여하지 않는다. 기사 없는 가격 추천도 원래 보호를 통과해야 한다.

## 이름 판정

- 최대20기업, 기업별 정식 이름+별칭8개, 기사당 최대100개 일치 구절. 기존20피드/20가격 상한은 유지한다. 100개 도달은 truncated로 표시하며 전체 기업을 모두 찾았다고 주장하지 않는다.
- Unicode 단어 경계, 대소문자 무시, 명시된 한국어 조사 경계를 쓴다. `삼성전자는`/`NVIDIA는`은 일치하지만 `초삼성전자서비스`/`XNVIDIAchip`은 일치하지 않는다. 단순한 영문 ticker를 회사 이름 별칭으로 넣으면 거절한다. 동명이인/같은 별칭이 여러 market+symbol을 가리키면 ambiguous 후보를 모두 보존하고 그 일치만으로 링크하지 않는다.
- 서로 다른 이름의 여러 기업이 확인되면 entities 배열로 모두 보존한다. article.symbol/market 하나로 억지 축약하지 않는다. 원문과 무관한 입력 symbol/actor, 조작된 record.entities는 연결 근거가 아니다.
- `entity_mentions`에 규칙 version, mapping_hash, 원본 raw_hash/source_ref, 필드(title/summary/text), 정리된 원문상 start/end, 실제 matched_text, 짧은 excerpt, matched/ambiguous 및 후보들을 저장한다. HTML tag 제거·entity decode·공백 정리 후 구절 위치이며 원래 RSS XML/본문은 raw에 그대로 남는다.
- XML이 있는 RSS는 title/summary가 보존된 XML과 일치하는지도 다시 검사한다. 수집 후 title/summary를 바꾸고 추출 hash만 다시 만들어도 통과하지 않는다. 분석은 **실제 선택 정책**으로 재추출하며 전달된 packet/record의 내용과 비교한다. 로컬 해시 검증은 공급자 서명이나 기사의 사실성 보증이 아니다.

현재 게시 조회에서 추천/급등주와 기사 사이의 연결은 확인된 market+symbol 이름 매핑을 요구한다. 단순히 issue.source_ids에 가격 출처를 추가해 연결을 만들 수 없다. 각 범주의 원래 run/정책/시각/만료 상태를 유지하고, 과거 기사가 최신 기사처럼 연결되지 않도록 기존 current_validity를 표시한다. 새 기사에 오래된 기사를 실제 근거로 연결하면 그 기사들의 시점도 모두 통과해야 한다.

## 사건 순서와 가격 시각

기사 사건의 실제 발생 시각을 발행 시각으로 발명하지 않는다. events는 기사 reported_at과 가격의 session_close_at(장중은 공급자 관측 시각)으로 정렬한다. 기사 이전 완료 종가는 price_background, 즉 선행 배경이다. 기사 뒤 관측도 인과가 확정된 반응이라고 표시하지 않는다. daily bar에 세션 마감이 없으면 장 시작 label을 종가 시각으로 대체하지 않는다.

provider_at/봉 label, session_close_at, collected_at은 별도 유지한다. 사건 흐름에는 종가에 대응하는 마감을 쓰고, 원래 봉 label은 출처 상세에 남긴다. 카드의 가격 원본 시각도 ‘일봉 마감’으로 구분한다. 상세의 ‘가격 자료 관측 확인’은 원문 가격 검증 의미이며 기사 영향 검증이 아니다.

## 게시 확인 이후의 모의 판단

analysis의 evaluated_at과 실제 게시 관측은 분리된다. 새 receipt의 stored_at은 게시 준비 시각, evaluated_at은 평가 기준, committed_at은 **조회 DB 원자적 커밋이 반환된 뒤 관측한 시각**이다. 포인터/데이터/초기 receipt는 기존 한 트랜잭션에서 공개하고, 이후 commit 확인만 별도 트랜잭션으로 한 번 저장한다. GET은 이 영수증을 읽을 뿐 쓰지 않는다.

새 모의 판단의 decided_at은 committed_at을 사용한다. 평가 시작 후 게시 전 끝난 봉은 판단 후 성과가 될 수 없다. 종가 수집이 나중에 이루어져도 봉 마감 순서로 판정한다. 진입자료 collected_at<=decided_at, 당시 고정 비용/가격 기준과 유효기간 보호는 유지한다.

커밋 후 확인 기록 전 중단되면 원래 데이터를 다시 게시하지 않고 재실행 때 더 늦은 확인 시각을 `recovery_observation`으로 남긴다. 원래 커밋 시각을 알았던 것처럼 역산하지 않는다. 보수적으로 늦어진 시각 때문에 판단이 만료되면 생성하지 않는다. 한 번 확인한 시각은 재시도에서 덮지 않는다. 이전 버전의 평가 시각만 있는 영수증은 실제 게시 시각으로 승격하거나 신규 판단 근거로 쓰지 않는다. 원래 값은 저장소에 남고 조회의 legacy_reference_at으로 구분한다. 합성 isolated 검사는 고정 clock을 쓰며 실제 운영 clock을 검증했다고 주장하지 않는다.

## 동일 가격의 후속 정정

최초 auto_paper_prices point와 최초 수집/원본 hash는 유지한다. 같은 point에 후속 raw_hash/split_events가 오면 auto_paper_price_revisions에 별도 불변 정정 근거를 추가한다. 단순 재수집 시각은 revision identity에 넣지 않는다.

split 정보는 출처/원본 hash/수집 시각과 함께 auto_paper_adjustments에 누적한다. 판단의 진입 봉 종료 이후부터 첫 후속 완료 관측까지에 영향을 주는 분할/정정이 있으면 현재 성과를 보류하고 마지막 유효 성과는 보존한다. 형식 미확인 조정 정보도 보류한다. 무관한 응답 필드나 hash 변경만으로 모든 성과를 중단하지 않는다. 같은 가격이어도 분할 정보 추가를 무시하지 않으며, 값이 다른 봉/통화/가격 기준 변경은 기존 검사가 유지된다. 상충하는 조정 근거를 나중 응답에서 사라졌다는 이유로 자동 삭제하지 않는다.

point별 이력은 누적 보존하고 조회 계산은 인덱스+제한 조회를 사용한다. 기존100 pending/200 순환 판단/100 화면 투영 상한을 유지한다. 새 두 테이블/인덱스는 명시적 init에서만 추가한다. 원래 모의 이력/계좌/원장을 이관·삭제·수정하는 기능이 아니다.

## 검증 경계

새 tests_terminal.test_news_link는 실제 모양 RSS→생산→저장→양방향 API, 다대다/모호함/부분문자열/위조/오래된 기사, 실제 clock 구간의 완료 봉, 커밋 확인 중단, 동일 가격의 유의미/무관 정정을 다룬다. build_news_fixture는 예제 설정의 두 시장·세 RSS를 mock으로 생성한다. 실제 피드/시세/SDK/Chrome·운영 UI/예약은 operator가 별도 검증한다.
