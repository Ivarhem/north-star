# 기사 기반 게시 복구 — 로컬 구현 결과

권한 `pt_recovery_article_publication_20260909_01`. 기본 설정을 읽은 실제 파일 생산·재조회·core 게시·CLI 재사용·조회·렌더러 경로에서 **유효 기사 1건 게시 / 2건 제외 / 가격 반응 미확인 / 전체 회차 partial**을 검증했다. 운영 복구 완료를 뜻하지 않는다. 독립 Ubuntu Python 3.12 QA, 실제 브라우저, 배포, 자연 회차의 비어 있지 않은 유효 기사 게시 확인은 operator 대기다. 모듈화는 시작하지 않았다.

기준은 최초 운영 290개다. 후보 298개, 누적 36개 변경(28개 수정·8개 추가), 기준 262개 불변. 직전 writer 후보 294개 대비 이번 변경은 13개다. 이전 Q01·감사·배포·writer 자료는 보존했고, 직전 recovery 보고서/manifest/patch/검증 파일은 이 폴더에 별도 보존했다.

## 실제 경로와 의미

| 생산자 → 소비처 | 구현과 보존 조건 |
|---|---|
| `scripts/run_research_org_cron.sh:127` → `research_pipeline_agent.py` → `core_publication.publish` → `investment_evidence.run` | 스케줄/실행 순서 변경 없음. 기존 core 안에서 실제 원본을 다시 읽는다. 기본 `temporal_policy()`는 `configs/research_pipeline.yaml`의 `evidence_temporal`을 읽는다. CLI의 `run()`과 조회 `read_view()`도 같은 파일/로더를 사용한다. |
| scout의 실제 `parse_pub_date` → 기존 `runtime.write_json_and_static` → `read_inputs` | 발행 시각만 article provider value로 연결. 생성/수집/제목 날짜로 대체하지 않는다. 통합 검사는 외부 RSS 대신 합성 RSS 시각을 이 함수로 변환하고 실제 JSON/state mirror 파일을 저장·재읽는다. DB 저장 adapter만 합성 경계로 대체하며 운영 DB는 열지 않는다. |
| `investment_evidence.build` → `article_publication.prepare/selection` | 각 이슈가 실제 사용한 모든 기사와 가격 관측을 보존. 모든 기사 발행 시각이 편집 조건을 통과해야 그 기록을 선택한다. 기사 없음·일부 기사 만료/미확인·출처 상충·기록 ID 충돌은 제외한다. 다른 정상 기사로 잘못된 근거를 덮지 않는다. |
| `run`의 기존 SQLite transaction → `scope_publications` | issues 포인터에 선택 ID와 판정 근거를 추가한다. 제외된 기록은 불변 snapshot/부분 이력에 남는다. 기존 BEGIN IMMEDIATE, 포인터와 이력의 같은 commit, 실패 rollback, 멱등성 유지. 추천의 critic/regime/risk/committee/lifecycle/integrity/writer/identity 보호와 급등주의 가격 조건은 그대로다. 이 보호가 모든 범주를 전역 차단한다고 설명하지 않는다. |
| `read_view` → `static/investment-evidence.js` | 포인터가 처음 선택한 ID와 조회 당시 적격 ID의 교집합만 현재 반환한다. 만료된 기록은 현재 카드에서 사라지고 원래 포인터/이력은 유지된다. 조회만으로 전에 제외한 기록을 새로 게시하지 않는다. 전체 조회의 fallback에서도 제외 이슈가 새어 나오지 않는다. 명시적인 snapshot 이력 조회에는 제외 기록이 남는다. |

`article_publication.py`, `investment_evidence.py`의 `refresh_coverage/run/read_view`, `source_time.py`의 `valid_age_policy/evaluate`가 핵심 코드다. `core_publication.py`, 추천 알고리즘, writer receipt 및 wrapper lock 구현은 이번 변경에서 불변이다.

## 추가 계약과 호환 매핑

- 설정 `contracts.article`: `daily-news-editorial-24h-v1`, `docs/article_publication_policy.md`, 86,400초. 앱의 일일 뉴스 **편집 범위**이며 공급자 정확성 보증/거래소 사실이 아니다. 정확히 24시간 포함, 미래 시각 허용 오차 추가 없음. timezone 없는 발행, 발행/수집 순서 모순, 미래·오류/미확인 정책은 보류한다. 기존 0초 계약의 의미도 보존한다.
- 기존 `source_time`: provider value/precision, published/modified/fetched, 원래 ID/hash/정정 관계 보존. 이슈 container `run_at` 설명을 ‘자료 수집 시각’에서 ‘생산자 분석 기준 시각’으로 바로잡았다. 없는 최초 수집/시장/캘린더를 만들지 않는다.
- 기록 `publication_basis`: 실제 사용한 article source ID·시각과 가격 관측. 판정 `article_publication.records`: producer 상태/원래 시각, source hash/revision, 모든 기사·가격 판정, 제외 이유. source hash는 분석에 보존한 source 내용의 hash다.
- issues 포인터 `selected_record_ids`, `article_publication`: selected IDs, eligible/excluded/price_pending count, 제외 이유, policy version/hash, as_of. 원래 run ID, input producer/stage identity, source 시각, 분석/게시 시각은 기존 필드에 유지한다.
- `status.coverage.issues.current_usable`는 기존 **전체 입력 AND 계약**을 유지한다. `scope_publications.issues.current_usable`과 그 `current_validity.current_usable`는 **현재 게시 subset**이다. `current_validity.input_current_usable`에 전체 입력 판정을 명시한다. 그래서 기사 subset이 유효해도 전체 시도와 last-success는 partial일 수 있다. 정상 0건 관측과 게시 조건 충족도 별개다.
- API schema의 기존 필드를 삭제하지 않았다. 표현 계약 `article_publication.v1`을 분석 fingerprint에 추가해 최초 새 처리에서 한 번 새 표현을 생성한다. 과거 이력을 다시 쓰지 않는다. 동일 자료/표현에서는 분석 ID·원래 분석 시각을 재사용한다. 판정에는 현재 시간·정책/캘린더를 사용하고 포인터 content ID에는 선택 기록 ID/개정·정책 hash·가격 검증 상태를 포함한다. 매 확인 as_of만으로 snapshot/게시를 복제하지 않는다.
- 정책/시간 변화로 모든 기록이 만료돼도 정상 0건으로 대체하지 않는다. 기존 포인터는 보존하되 현재 유효 false/현재 카드 0, 보류 이유와 부분 이력을 제공한다. 정상 성공 빈 입력만 유효 빈 게시로 이전 게시를 대체한다. 정책이 미확인이면 빈 입력 관측도 게시 보류다.

## 가격과 UI

기사 게시와 가격 증거를 독립 판정한다. 가격 시점/시장/세션/계약이 미확인이면 정상 facts·재검토 문구·가격 수치·기존 narrative를 검증 사실로 노출하지 않는다. 원래 값은 `unverified_price_evidence`에 남기며 UI의 ‘미검증 가격 자료·기존 가설 (현재 사실 아님)’ 상세에서 볼 수 있다. 현재 카드는 기사 제목에 근거한 가설, 원문/정정 확인, 기업 연관만으로 인과를 확정할 수 없다는 반대 근거, ‘가격 반응 확인 필요’를 표시한다. 연결된 추천/급등주에 미검증 이슈 가격 방향을 반대 근거로 복사하지 않는다. 기업 연결 자체는 인과 미확인으로 유지한다.

정확한 가격 시각·시장·명시 계약이 통과하면 기존 가격 관측을 표시한다. 이후 가격 계약만 만료되면 기사 게시를 유지하면서 가격은 다시 미검증으로 분리한다. 실제 운영의 거래 캘린더/장중 가격 정책은 이번에 만들지 않았다.

기존 이슈 화면에 ‘검증된 기사 기반 게시 N건 / 제외 M건’, 가격 확인 필요, 제외 이유를 표시한다. 여기서 검증은 기사 시점·편집 범위 확인이며 투자 판단/수익 확인이 아니라는 문구를 함께 둔다. 전체 입력 제한과 기사 게시를 구분한다. 관련 링크/복귀, 시장/필터, 풍부한 원문 상세는 유지한다. JS 변경에 맞춰 두 HTML의 실제 hash cache key도 갱신했다.

## 실제 검증

Mac supplied Python 3.14.7/Node 24.15.0. 외부 호출 없이 임시 합성 DB·파일만 사용했다.

| 검사 | 관측 결과 |
|---|---|
| 영향 Python | `affected-tests-final.log` 102 통과. 기사/분석/일일 게시/원자성/보호/회복/writer/HTTP·asset·API 연결 포함. |
| 마지막 경계·asset | `final-boundary-tests.log` 50 통과. 새 미확인 정책+0건 경계가 추가됐다. |
| 최종 loader/게시 검사 | `article-seal-tests.log` 8 통과. 위 검사와 겹친다. 합산 고유 검사는 103개이며 160개라고 집계하지 않는다. |
| 실제 renderer | `node-tests-final.log` 36 통과(기사 2 + 기존 근거 24 + UI 우선 10). 합성 생산 파일로 만든 fixture의 1/2 subset, 숨긴 원래 777.77 값, 만료와 이력 조회를 확인. |
| UI/hash/harness | UI contract 통과, browser JS 구문 통과. 실제 브라우저 실행은 worker 제한으로 미수행. 기존 29 + 기사 2 = 31 검사를 operator에게 제공. |
| 패키지 | 배포 290개 기준/기존 보고서 hash 보존, 변경 Python의 3.12 grammar, 변경 파일만 scratch 적용/역적용 bytes 일치. Ubuntu 3.12 실행 검증을 대신하지 않는다. |

새 테스트는 기본 운영 설정을 직접 로드한 뒤 실제 생산 파일 → reread → core → CLI를 실행한다. 성공 정책을 테스트에만 주입하지 않는다. 정확한 가격이 있는 양성 대조에만 명시적인 **합성 가격** 계약을 사용했다. 추천은 실패 무결성/필수 조건으로, 급등주는 가격 미확인으로 계속 게시되지 않는다. 만료/미래/naive/unknown/가격전용/한 기록의 신선+오래된 기사 혼합, 모두 제외와 정상0, 조회 만료, 실패 주입 last-good, 재시도 멱등성을 검사했다.

초기 실패 로그도 삭제하지 않았다. 기본 정책이 더는 `{}`가 아니며 ‘현재 이슈 조회’가 제외 기록을 반환하지 않는 의도된 계약 변화에 기존 검사 4곳을 맞췄다. conflict/stale 원본 보존 검사는 snapshot 이력에서 유지하고 현재 조회 배제도 추가했다. 24시간 경계의 stale fixture는 실제 만료 뒤로 옮겼다. 보호 기준이나 정상0 기대를 낮추지 않았다. 최초 renderer 실패는 동일 snapshot의 타 범주 선택 및 이력 선택 상태 문제를 고치고 전체 관련 36개를 다시 통과했다.

기존 111개 비교의 `test_trade_gate_never_promotes_committee_support` watch/research_watch 동일 1실패는 직전 operator 기준/후보 증거다. 이번에는 해당 broad suite를 다시 돌리지 않았고 새 실패로 섞지 않았다. 상세 로그와 `results.json`을 따른다.

자원은 `resource-results.json`의 합성 한 회차/동일입력 CLI 재확인 측정이다. 모델 호출 0+0, 분석 재사용 9, snapshot 1, revision 9, attempt 2, 범주 포인터 1. DB bytes/측정 시각은 파일의 실제 값을 사용한다. 전체 pipeline 성능/운영 저장 증가·수익은 미측정이다. 합성 성공이나 정상0 포인터를 운영 게시 복구 증거로 쓰지 않는다.

## 인계

`OPERATOR.md`의 최소 검사/브라우저 명령과 자연 관측 항목을 따른다. 추가 런타임 파일 `article_publication.py`, 정책 근거 문서와 실제 config가 반드시 함께 배포돼야 한다. 이전 writer의 `writer_receipts.py`도 누적 patch에 포함된다. 설치가 필요한 새 dependency는 없다. 이후 순서는 운영 회차 검증 후 API 경계 3b → research loop → 추천/저장 분리이며 이번에는 편집하지 않는다.
