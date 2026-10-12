# 데이터 계약과 호환 매핑

새 schema는 `investment_evidence.v3_daily_publication`, 시점 판정 schema는
`source_time.v1`이다. 단계 1 `pipeline_state.v1`의 last_attempt/last_valid_result,
기능 수명주기 및 추천 판정 코드는 변경하지 않았다. 기존 이력은 UPDATE하지 않는다.

| 기존 필드/생산자 | 확장 필드와 의미 |
|---|---|
| recommendation `analysis_price_date` / `latest_price_date` | `source_time.provider_value`, 일봉 `trading_date`; 기존 `as_of`도 보존 |
| mover `captured_at` | 실제 코드의 `now()` 수집 시각이므로 `source_time.fetched_at`; 호환 `as_of`는 남지만 공급자 시각 판정에는 사용하지 않음 |
| mover가 명시적으로 제공한 `provider_timestamp` | `source_time.provider_value`; 기존 생산자는 현재 이 값을 제공하지 않음 |
| 기사 `published_at` / `modified_at` | 각각 원래 발행/수정 시각; 최근 수집으로 발행 시각을 교체하지 않음 |
| source ID/URL/revision/content_hash/supersedes | 원래 값, metadata variants, source_revisions 및 정정 관계를 저장. 없는 원문 hash는 null |
| `market`, `exchange`, `exchange_timezone`, `reference_session` | 명시된 값만 매핑. ticker나 서버 날짜에서 시장/시간대를 새로 생성하지 않음 |
| source date/time | `precision`: date/minute/second/fractional_second/unknown. 날짜에 자정·종가 시각을 붙이지 않음 |
| source `first_seen_at` | `source_time.first_collected_at`: upstream 증거가 없으면 null |
| 기존 revision `first_seen_at`, `accepted_at` | 로컬 최초 기록/수락의 호환 필드. `local_first_recorded_at`, `stored_at`로 의미를 명시; 과거 provider 최초 수집이라고 해석하지 않음 |
| `analysis_generated_at`, snapshot `generated_at` | 최초 분석의 실행 기준시각. `analysis_started_at`은 invocation 시작, `analysis_completed_at`/`stored_at`은 실제 처리 clock을 별도 기록. 명시적인 테스트 at는 동결 clock이며 wall 측정과 구분 |
| packet `run_at` | 입력 생산자의 분석/실행 시각. source time이나 원래 run ID로 합성하지 않음 |
| `pipeline_run_id` / lineage.pipeline_run_id | 있는 실행 ID만 사용; 없는 값은 null. 단순 조회시각으로 과거 ID를 만들지 않음 |
| freshness `as_of` | 기존 coverage entry의 as_of는 원래 wrapper 시각. **새 observation.current_validity.as_of**는 현재 판정 기준시각; source_value와 별도 |

## 판정 근거와 운영 의존성

`source_time.evaluate`는 표시용 데이터 신선도만 판단한다. `recommendation_authority=false`,
`cause_status=unproven`을 유지하며 추천/위험 게이트를 통과시키지 않는다.

일봉은 명시된 시장과 해당 시장 캘린더의 최근 **완료** 세션을 비교한다. 캘린더에는
version, source_ref, market, exchange_timezone, coverage_start/end, 순서가 일치하는
session별 open_utc/close_utc가 필요하다. as_of가 coverage 밖이면 unknown이다.
aware 경계, 거래일 중복/순서, 시간대, 열린 날과 session 일자, 공급자 trading_date의
모순을 검사한다. 휴장·단축장·DST는 명시된 세션 경계로 처리한다. 날짜만 있는
최신 완료 일봉은 daily_analysis에 fresh일 수 있지만 intraday_quote에는 쓰지 않는다.

현재 공급된 `configs/research_pipeline.yaml`에 `evidence_temporal` 캘린더 근거가 없다.
기존 KRX PIT universe 날짜 검증은 거래 세션 캘린더와 같지 않다. 운영 calendar를
자동 도입하거나 테스트 휴일을 설치하지 않았다. 지원 가능한 것은 검증된 세션 자료를
받는 평가 코드이며, 운영 의존성은 버전·출처·기간·거래소가 확인된 세션 공급 계약이다.
해당 자료 없이는 `market_missing`, `calendar_evidence_missing`,
`calendar_coverage_unknown` 등 구체적인 제한을 반환한다.

설정 확장 위치는 기존 application config의 선택적
`evidence_temporal.calendars[market]`와 `evidence_temporal.contracts[source_kind]`다.
새 정본/스케줄/수집기를 만들지 않는다. 공급된 네 공개 연구 artifact의 명시적
`validity_contract`도 보존하며 version/source_ref/max_age_seconds가 있어야 시간 제한을
적용한다. 이 문자열은 암호학적 진위 확인이 아니다. operator는 자료 생산자의 계약과
source_ref를 검증해야 한다. 원래 입력이 없으면 이를 채우지 않는다.

장중 값은 시장·초 이하 정밀도의 공급자 시각·유효한 최대 연령 계약이 필요하다.
기존 KR/US mover는 수집시각만 제공하므로 현재 unknown이다. 기사도 발행시각과
별도 age contract로 평가한다. 오래된 기사는 background_only로 남길 수 있고,
최근 수집/시간적 선후관계만으로 직접 인과나 추천 당시 이용 가능성을 주장하지 않는다.
미래/수집 이전·수정 순서 모순은 원래 값을 유지하고 future_time/inconsistent 처리한다.

## 분석 재사용과 현재 유효성

`input_key`는 구현 VERSION과 allowlist projection의 실제 값·명시 시장·거래일·원문
개정/전략/추천 근거를 포함한다. 원래 추천 identity/추천시각은 유지한다. 단순 wrapper
확인 시각, 실행 guard/run ID, 현재 유효성 정책과 fetch-only 시각은 분석 key에서 제외한다.
이슈의 분 단위 upstream ID는 기존 semantic issue identity/provenance 계약을 유지한다.

계약/캘린더는 snapshot 내용 복제의 원인이 아니다. **매 run과 매 read에서 재판정**한다.
현재 정책 hash는 attempt에, contract/calendar version 및 required_session은 각
observation.current_validity에 남는다. 새 세션 완료, as_of 경과, 정책/캘린더 개정 시
같은 snapshot이 stale/unknown으로 바뀔 수 있지만 저장된 원래 분석/이력은 불변이다.
현재성 조회는 DB에 쓰지 않는다. 시도는 기존 attempts에 추가되며 모델 호출로 세지 않는다.

scope `published_at`은 transaction 내 pointer 쓰기 직전 시각이다. 성공 receipt의
`commit_completed_at`과 core step `ended_at`은 실제 COMMIT 반환 후 시각이며 pipeline
결과/CLI 반환에 기록한다. crash가 commit 이후/응답 이전에 발생하면 이 반환 시각은
미확인일 수 있지만 DB의 원자적 pointer는 보존된다. commit 후 시각을 소급해서
transaction 내부 이력에 쓴 것처럼 만들지 않는다.

`scope_publications`는 기존 evidence SQLite에 추가한 작은 포인터 테이블이다.
scope content ID는 해당 record ID/revision 집합이고, 빈 결과는 명시적인 입력 생산
identity/시각을 포함한다. 다른 scope만 변경됐을 때 원래 게시·분석시각을 재발급하지 않는다.

## 조회 호환

전체 `snapshot`, history, corrections, provenance 필드는 보존한다. 기본 snapshot은
기존 전체 마지막 완료본/부분본 호환 선택이다. 추가 `scope_publications`와
`scope_snapshots`는 범주별 유효 게시다. `?scope=...` 조회의 snapshot은 해당 범주의
마지막 유효 게시로 명시적으로 선택한다. `?snapshot_id=...`는 원래 이력을 선택한다.
서로 다른 범주의 자료를 하나의 generation으로 합치지 않는다.

새 UI는 범주별 게시를 우선 사용하므로 정상 추천 0건이 과거 추천에 가려지지 않는다.
각 범주의 원래 run ID/게시시각/분석시각/현재성/이전 결과 보존 여부를 노출한다.
실패 또는 명시적 성공 계약이 없는 빈 배열은 정상 0건으로 게시하지 않는다.

기술 확인 출처: [Python 3.12 datetime](https://docs.python.org/3.12/library/datetime.html),
[NYSE 거래시간/휴장 안내](https://www.nyse.com/markets/hours-calendars).
공개 거래소 안내는 단축장과 세션 구분의 근거로 검토했으며 운영 데이터로 복사하지 않았다.
