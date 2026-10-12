# 공개 경계 v1

`terminal/domain.py`는 버전·ID·UTC 시각·직렬화만 소유한다. `acquisition.py`는 명시적 RSS/Atom 취득과 analysis DB의 조건부 응답 캐시, `ingestion.py`는 공급자 원문 정규화와 중복 제거, `analysis.py`는 순수 근거 구성, `policy.py`는 시간/자격 판정, `analysis_store.py`는 분석 DB, `publication.py`는 조회 DB 쓰기, `query.py`는 조회 DB 읽기만 소유한다. `performance.py`는 모의 판단 이후 관측 계산, `execution.py`는 중지/잠금/종료, `cli.py`는 명시적 명령, `web.py/auth.py`는 HTTP/인증 경계다.

의존: domain ← ingestion/policy/analysis/performance ← analysis_store/publication ← CLI. query → domain만; web → query/archive/auth만. UI는 조회 결과를 표현하며 추천 자격을 계산하지 않는다. 분석에서 웹 import 금지. GET에서 쓰기/수집/분석 금지. jobs는 HTTP에 의존하지 않는다.

입력 envelope: schema, run_id, started_at, completed_at, sources[], records[], scopes{}, qualification.evaluate가 계산한 assessment(외부 pass 입력은 무시). 모든 사실은 source_ids를 명시한다. 원문 published_at/collected_at/trading_day/precision/market/exchange/timezone과 분석 started/completed, 저장 시각은 서로 다르다. 누락은 null. 자료 ID는 공급자 원문 hash와 source_ref로 안정화한다.

후보: candidate_id(내용·정책·원문·회차 hash), analysis_id(동일 내용/전략/정책 분석 재사용), run_id, scope, sequence(분석 DB 단조 증가), state, records, excluded, policy_version, valid_until. 게시 subset만 조회로 투영; 제외는 분석 DB에 보존. 기사의 빈 complete 입력은 정상0; 추천0은 유효한 가격 입력의 실제 보류 평가가 필요, 모두 제외는 정책 보류. 실패는 별도 시도이며 현재 포인터를 지우지 않는다.

HTTP GET `/api/overview`, `/api/scopes/{scope}`, `/api/evidence/{id}`, `/api/performance`, `/api/operations`는 read-only transaction. `/health`는 과정 생존만. 로그인 POST는 별도 인증 쓰기/외부 인증 경계. 프록시 root_path 유지 가능. 새 내부 API로 소비자 명시 전환, 구형 API 호환층 없음.

작업: `cycle`(정규화 파일→세 범주 분석→outbox→게시), `observe`(모의 판단/관측→성과 게시). init/register-archive/recover/policy는 예약하지 않는 관리 명령. preview는 부작용 없음. 둘 모두 같은 중지 정책/잠금/전체 timeout, 기본 paused. 구형 14개 예약과 Mac 실행은 복원하지 않는다.

수집 manifest `pt.acquisition.v1`: feeds(명시적 HTTPS URL), supplied_sources(가격 등 원문 제공), supplied_scope_states. 수집→produce→normalize→stage→reread→publish가 하나의 cycle이며 query는 acquisition을 import하지 않는다. 304의 확인 시각으로 발행/수집 시각을 덮지 않는다. 모든 feed 실패는 실패, 일부 실패는 부분, 빈 정상 feed는 정상0으로 구분한다.

## M5 추가 경계

- acquisition → prices: 고정 Yahoo chart 응답을 명시 시장·통화·세션 근거와 대조해 정규화. 가격 계약/달력이 없으면 미확인. 실제 수집은 CLI에서만.
- producer → events: 원문 발췌/주체/키워드/보도 순서. 인과 추론 없음.
- analysis → qualification → policy/producer: 현재 자료의 독립 품질·위험 평가와 재생산 대조. 평가 모듈은 DB/HTTP/네트워크를 모름.
- migration.register → 조회 DB archives metadata: 명시 관리 명령만. 원본 행 복사 없음.
- web → archive.page/catalog: 등록된 readonly backup, 최대100행 keyset 페이지. 조회 DB와 backup 어느 쪽에도 GET 쓰기 없음.
- 외부 gate boolean을 저장된 승인으로 승격하지 않는다. 평가 run/stage·입력/정책 hash를 후보와 함께 보존한다.


## F4 자동 일봉/모의 관측 경계

- acquisition → session_calendar → analysis_store.calendar_evidence: 매 회차 제한 범위의 로컬 등록 근거. 안정 정책과 별도 hash.
- analysis/qualification → policy: EOD 연구 용도와 장중 계약 분리. 원문/세션/수집/분석 시각 별도.
- service.cycle → auto_performance → paper_store: 커밋된 추천 receipt로 불변 판단, 검증한 이후 봉으로 성과. 계좌/주문 원장이 아님.
- auto_performance → publication.publish_document → query.documents: 최근100 투영. GET은 계산/달력 SDK import를 하지 않음.
- paper_store: pending100/순환검토200/최근100/인덱스 첫 봉 LIMIT2. archive는 독립 readonly 과거 조회 유지.


## 뉴스 연결 보완

- acquisition/producer → news_entities: 명시 회사 이름의 원문 위치·다대다/모호함. 분석은 실제 정책으로 재검증한다.
- analysis → record.entities/entity_mentions → readonly query.evidence: 범주 간 기업 연결. source_ids만 추가한 우회 연결은 금지한다.
- events/producer: 세션 마감과 기사 발행으로 정렬. 일봉 label은 별도 원래 값, 기사 이전 종가는 배경이다.
- publication: 원자적 데이터/포인터/초기 receipt 후 commit 확인 metadata를 한 번 저장. auto_performance는 이 시각 이후의 봉만 평가한다.
- paper_store: 최초 point·metadata revisions·영향 있는 adjustment 근거를 분리. 조회 GET은 이에 접근해 계산하지 않는다.
