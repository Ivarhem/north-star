# 공개 경계 v1

`terminal/domain.py`는 버전·ID·UTC 시각·직렬화만 소유한다. `acquisition.py`는 명시적 RSS/Atom 취득과 analysis DB의 조건부 응답 캐시, `ingestion.py`는 공급자 원문 정규화와 중복 제거, `analysis.py`는 순수 근거 구성, `policy.py`는 시간/자격 판정, `analysis_store.py`는 분석 DB, `publication.py`는 조회 DB 쓰기, `query.py`는 조회 DB 읽기만 소유한다. `performance.py`는 모의 판단 이후 관측 계산, `execution.py`는 중지/잠금/종료, `cli.py`는 명시적 명령, `web.py/auth.py`는 HTTP/인증 경계다.

의존: domain ← ingestion/policy/analysis/performance ← analysis_store/publication ← CLI. query → domain만; web → query/auth만. UI는 조회 결과를 표현하며 추천 자격을 계산하지 않는다. 분석에서 웹 import 금지. GET에서 쓰기/수집/분석 금지. jobs는 HTTP에 의존하지 않는다.

입력 envelope: schema, run_id, started_at, completed_at, sources[], records[], scopes{}, gate_assessments. 모든 사실은 source_ids를 명시한다. 원문 published_at/collected_at/trading_day/precision/market/exchange/timezone과 분석 started/completed, 저장 시각은 서로 다르다. 누락은 null. 자료 ID는 공급자 원문 hash와 source_ref로 안정화한다.

후보: candidate_id(내용·정책·원문·회차 hash), analysis_id(동일 내용/전략/정책 분석 재사용), run_id, scope, sequence(분석 DB 단조 증가), state, records, excluded, policy_version, valid_until. 게시 subset만 조회로 투영; 제외는 분석 DB에 보존. 비어 있는 complete 입력은 정상0, 모두 제외는 정책 보류. 실패는 별도 시도이며 현재 포인터를 지우지 않는다.

HTTP GET `/api/overview`, `/api/scopes/{scope}`, `/api/evidence/{id}`, `/api/performance`, `/api/operations`는 read-only transaction. `/health`는 과정 생존만. 로그인 POST는 별도 인증 쓰기/외부 인증 경계. 프록시 root_path 유지 가능. 새 내부 API로 소비자 명시 전환, 구형 API 호환층 없음.

작업: `cycle`(정규화 파일→세 범주 분석→outbox→게시), `observe`(모의 판단/관측→성과 게시). init/migrate/recover/policy는 예약하지 않는 관리 명령. preview는 부작용 없음. 둘 모두 같은 중지 정책/잠금/전체 timeout, 기본 paused. 구형 14개 예약과 Mac 실행은 복원하지 않는다.

수집 manifest `pt.acquisition.v1`: feeds(명시적 HTTPS URL), supplied_sources(가격 등 원문 제공), supplied_scope_states. 수집→produce→normalize→stage→reread→publish가 하나의 cycle이며 query는 acquisition을 import하지 않는다. 304의 확인 시각으로 발행/수집 시각을 덮지 않는다. 모든 feed 실패는 실패, 일부 실패는 부분, 빈 정상 feed는 정상0으로 구분한다.
