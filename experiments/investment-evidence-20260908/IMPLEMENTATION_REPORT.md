# 투자 근거 분석기 구현 결과

승인된 source snapshot 안에 작동하는 분석기, 기존 장마감 호출 연결, 기존 모바일 monitor 확장, 검토용 배포 자료를 구현했습니다. 검증에는 합성 계약 입력만 사용했습니다. 현재 시장을 분석했다거나 경제적 성과가 발생했다고 주장하지 않습니다.

리뷰 `investment_evidence_review_20260908_01`의 결함을 재현한 후 수정했습니다. 재현 로그는 `artifacts/review-reproduction.txt`, 수정 후 검증은 `artifacts/review-tests.txt`입니다. 이 보고서는 리뷰01의 v2 데이터 무결성을 보존한 리뷰02 최종 화면을 설명합니다. 리뷰02 변경은 application 6개 파일에 한정되며 분석기/route/runner 및 기존 데이터 회귀 테스트의 bytes는 리뷰01과 동일합니다. 대조: `artifacts/review02-scope.json`.

## 구현과 자료 계약

`tools/agents/lib/investment_evidence.py`는 기존 `latest_artifacts`의 `recommendations_latest`, `market_issue_scout_latest`, `market_news_issue_scout_latest`, `market_mover_seed_latest` 네 key만 읽습니다. 기존 runtime과 같이 DB보다 최신인 `state/latest` mirror는 우선합니다. 계좌·주문·전종목 가격 원자료를 읽거나 broker/model/research pipeline을 재호출하지 않습니다. 허용 필드만 정규화해 hash와 저장에 사용합니다.

검토한 생산자와 반영 사항:

| 기존 생산자 | 반영한 계약 / 주의점 |
| --- | --- |
| `recommendation_agent.py` | `items`/`research_watch_items`의 종류를 분리. research watch는 추천시각 없이 후보 관측시각·연구 전용·gate/제외 사유를 보존하고 `trade_eligible=false`로 고정. 실제 추천도 upstream 승인 여부를 명시하며 임의로 gated 승인이라고 부르지 않음 |
| `market_issue_scout_agent.py` | `issue_id`, `members`, `affected_symbols`, 가격/거래량 클러스터; 거래량 비교는 당일 제외 20일 평균 |
| `market_issue_narrative_agent.py` | scout에 병합된 `narrative_sources`/`narrative` 재사용. `web_supported`도 제목 검색과 가설의 혼합이므로 확정 원인으로 취급하지 않음 |
| `market_news_issue_scout_agent.py` | `sources`, `mentioned_symbols`, `price_confirmation`, 중요도와 예상 방향을 분리. 검색/생산자 관계를 원문 회사 관계의 독립 검증으로 과장하지 않음 |
| `market_mover_seed_agent.py` | producer가 best rank로 중복 제거하면서 active 태그를 남길 수 있음을 재현. 방향과 무관하게 실제 유한 등락률 **5% 이상**만 급등 관측에 포함. 음수/누락/작은 상승은 제외. 표시 범위 기준일 뿐 거래 threshold가 아님 |
| `recommendation_outcome_tracker_agent.py` | 기존 review와 추천/평가 시점 계약을 조사. 코드/hash를 보존하고 기존 리뷰 이후 독립 단계를 호출. 분석을 outcome 성과/forecast로 쓰지 않음 |

기술값은 ATR14 비율, upstream `adx14`, MFI14, CMF20, 5/20일 수익률, 20일 고가 거리, 직전 20일 대비 거래량 배율을 재계산하지 않고 사용합니다. 특히 upstream `adx14`는 14일 DI로부터 구한 **단일 DX**이므로 표준 Wilder ADX와 같다고 표시하지 않습니다. 절대 거래량·가격 원문·시각이 없으면 미제공으로 표시합니다. 거래량으로 기관 매수나 독립 찬성표를 추정하지 않습니다.

## 저장·시점·비용·실패 처리

- 별도 `state/investment_evidence.sqlite3`의 `revisions`, `snapshots`, `attempts`, `corrections`, `provenance`, `original_rationales` 테이블만 갱신합니다. 기존 거래/recommendation/outcome DB는 읽기 연결 또는 미접속입니다.
- 입력 정규화 hash + v2 구현 version을 key로 사용합니다. 같은 입력은 날짜가 바뀌어도 재분석하지 않으며 마지막 확인시각과 freshness는 새로 계산합니다. A→B→A에서도 기존 A를 재사용합니다. `processing_state`와 `current_usable`을 분리하므로 오래된 no-op의 top-level state는 partial이며 마지막 실제 유효 성공시각을 갱신하지 않습니다.
- `BEGIN IMMEDIATE` 안에서 입력을 읽고 캐시 확인·분석·개정·발행을 커밋합니다. 중복 호출은 하나의 완료본만 발행합니다. 처리량/모델 호출/토큰/시간을 attempt별로 기록합니다. 모델 호출과 토큰은 실제로 **0**입니다. 비용 금액은 추정하지 않습니다. [SQLite transaction 문서](https://www.sqlite.org/lang_transaction.html)의 단일 writer 동작을 설계 근거로 사용했습니다.
- 입력 불가/생산자 degraded/과거·미상·미래 관측/출처 상충은 `partial`, 잘못된 JSON/구조 계약은 `failed`입니다. 같은 URL의 누락 메타데이터는 호환되는 값으로 보완합니다. 실제 상충은 variant와 producer provenance, revision 및 `source_errors`로 남기며 해당 source 해석만 보류합니다. 다른 source·scope의 계산을 중단하지 않습니다. partial snapshot은 이력과 `최근 부분 분석 보기`에서 조회할 수 있고 이전 전체 완료본을 대체하지 않습니다. DB 자체가 읽히지 않으면 API는 503으로 상태 불가를 표시합니다.
- 범위별 유효한 빈 결과와 입력 미확보를 구분합니다. 컨테이너 timestamp와 개별 가격·기술값·구성종목·기사 발표 timestamp를 각각 검사합니다. 현재 사용 가능한 범위는 **KST 오늘 날짜이며 미래가 아닌 명확한 timestamp**를 가진 관측으로 제한합니다. 어제 자료는 36시간 이내라도 stale, 오늘 날짜만 알려진 자료는 unknown_time입니다. 주말/휴일을 추정해 어제 자료를 오늘 유효로 승격하지 않습니다. 이는 표시 신뢰도 기준이며 거래 gate가 아닙니다. 현행 producer의 날짜 단위 가격이나 시점 없는 price_confirmation 때문에 정상적으로 partial이 나올 수 있습니다.
- 동일 source URL은 한 번 분석하며 원본 ID/개정/시점 alias와 생산자별 metadata variant를 보존합니다. 상충 필드는 임의 선택하지 않고 비우거나 상충 제목으로 표시합니다. scope별 affected record ID와 영향받지 않은 record 수를 노출합니다. scout의 `..._YYYYMMDD_HHMM` ID는 생산자·유형·시장·cluster prefix·실제 구성종목 관측일로 안정화하며 news는 source identity도 구분합니다. 실행 ID/run만 바뀌면 날짜가 넘어가도 같은 자료의 분석을 재사용하고 별도 provenance에 원본 실행을 누적합니다. 명시적 event ID, 다른 cluster, 실제 관측일, news source의 차이는 유지합니다.
- 최초 관측/수락은 새 분석기가 실제 수집한 시각이며 과거로 소급하지 않습니다. upstream 시각은 별도 보존합니다. 추천시각·가격 기준일·생성시각·발표시각은 서로 다른 필드입니다. 늦게 수집/발표된 source는 사후 맥락, 날짜 단위/미상은 시점 미확인, 7일 초과는 과거 자료로 표시합니다. 모든 record/source의 사전 성과 사용 가능 값은 false입니다.
- 원문이 확인한 주가 원인으로 인정할 입력 계약은 현재 producer에 없습니다. 따라서 기존 종목 관계는 `association`, 급등 원인은 `unknown`입니다. 별도 LLM/API를 추가하지 않았으며 원문을 새로 검증했다고 표시하지 않습니다.
- 원본 추천 identity는 history ID가 있으면 그것을 우선 사용합니다. `original_rationale`에 최초 수락 사유·수락시각·원본 추천시각·당시 수집 source ID/revision·기술 관측을 고정합니다. 이후 사유·출처 revision·기술값 변화는 `retrospective_revision`이며 최초 정보집합에 주입하지 않습니다. 이것은 최초 **수집** 집합이지 추천 당시 이용가능성의 독립 검증이 아닙니다. v1 원본이 있으면 첫 revision의 사유를 채택하고 알 수 없는 옛 source revision을 새 값으로 채우지 않습니다. operator의 추후 정정도 append-only 메모이며 작성자 문자열은 인증 증거가 아닙니다.

## 화면/API

기존 monitor의 **투자 근거** 탭에서 세 범위와 정확한 티커 필터, 이슈↔추천/급등 연결, 현재 추천 상세 이동, 출처/시점/개정 이력을 제공합니다. 한국어 관측 사실·실제 기술값·해석·기업 관계·반대 근거·모르는 점·재검토 조건을 표시합니다. 기존 추천 카드에는 근거 보기 버튼을 추가했습니다. 다른 탭/controls/계좌 UI/거래 권한은 유지합니다.

새 화면은 source 문자열에 `textContent`를 사용하고 http/https 및 credentials 없는 URL만 링크로 만듭니다. API는 기존 FastAPI 앱/router/auth middleware 아래 있으며 인증 예외를 추가하지 않았습니다. `/paper-trader` root path는 기존 설정/metadata를 사용합니다. [FastAPI proxy 문서](https://fastapi.tiangolo.com/advanced/behind-a-proxy/)의 prefix 처리 방식을 따릅니다. 웹 endpoint는 조회 전용입니다.

## 리뷰02 모바일 표시와 검증 harness

운영자가 전달한 초기 실제 렌더링에서는 흰 카드와 밝은 제목의 대비 문제, 계산식/내부 경로 과다 표시, 키보드 검사 1개 실패(7/8 통과)가 보고되었습니다. 이는 운영자 제공 관측이며 worker가 그 브라우저 실행을 재현했다고 주장하지 않습니다.

- 기존 어두운 monitor에 맞춰 카드 배경 `#111827`, 명시적 제목 전경 `#f8fafc`, 티커 `#cbd5e1`을 scoped CSS로 지정했습니다. 선언 색의 제목 대비는 약 17:1이며 DOM/CSS 회귀가 4.5:1 이상을 검사합니다. 실제 computed 색·레이아웃은 브라우저 harness에서 별도 확인합니다.
- 기본 카드는 기업/티커·추천/연구 상태·차단 사유·자료/추천/분석 시각·실제 핵심 관측·해석·반대/재검토·출처/누락 한계를 먼저 표시합니다. 관측 최대 3개와 문장 발췌는 progressive disclosure이며 생성/처리 cap이 아닙니다. 뉴스와 가격 상충을 반대 근거에서 우선하고 중요도를 호재로 바꾸지 않습니다.
- 모든 지표값·전체 계산식·원본 모듈 경로·전체 문장·gate 이유·최초 수락 사유·정정·원본 시각/개정은 `전체 근거` native details에 보존했습니다. 별도 `출처와 시점`에는 원문/추천 후 맥락을, 중첩 `감사용 전체 필드`에는 허용된 record/source와 provenance 원본 값을 제공합니다. textContent와 기존 URL whitelist를 유지합니다.
- 알려진 instant는 Asia/Seoul 분 단위 KST로 표시합니다. 날짜만 있으면 날짜만, timezone 없으면 시각/시간대 미확인으로 표시하며 정확한 ISO와 초 이하 정밀도는 상세에 남깁니다. 기술/가격 관측시각이 컨테이너와 다르면 별도 짧은 시각도 표시합니다.
- research-only/차단 사유, 사후 개정, 미확인값, source 한계, 현재 partial/stale와 마지막 유효 성공은 접힌 기본 화면에 남습니다. 세 범위·정확한 티커·양방향 링크·현재 추천 이동을 보존했습니다. 두 monitor의 근거 CSS/JS cache token은 `20260908review02`입니다.
- 키보드 harness는 특정 `.ie-card > .ie-provenance`와 그 summary를 보관하고 연결/동일성/문서·요소 focus를 기록합니다. CDP 실제 Enter 후 trusted keydown, native toggle, 두 animation frame과 제한된 상태 대기를 거쳐 같은 details.open 및 실제 source 가시성을 확인합니다. JS로 open을 강제하거나 키보드 assertion을 없애지 않았습니다. 시점 분리 검사는 별도 항목이므로 앞 검사의 실패도 보고됩니다. 브라우저의 모든 HTTP는 합성 fixture로 차단/대체하며 외부 요청을 보내지 않습니다.

## 실제 검증

| 검사 | 결과 / 증거 |
| --- | --- |
| 신규 Python 기능·리뷰 회귀·route wiring | 36개 실행 중 35개 통과, FastAPI/httpx HTTP 실행 1개 skip — `artifacts/review-tests.txt` |
| 합성 9회 동일 입력 호출 | 완료 snapshot 1개, 이후 변경 없음, source 1개 공유, 모델 0회 — `artifacts/smoke/receipts.json`, `artifacts/smoke/view.json` |
| 실제 CLI 합성 실행 | 고정 fixture의 미래/과거 시각은 실제 CLI 시계에서 partial, 반복은 processing_state=checked_no_change로 유지 — `artifacts/cli-smoke.txt`, `artifacts/cli-no-change.txt` |
| Node DOM 기능·안전성 | 15개 통과. 접힘/전체 근거·정밀도·KST·선언 색 대비·기본 불확실성/연구 표시 포함. 세 범위 이동, 정확한 티커, 악성 제목/URL/상충 variant, HTTP 실패 보존, research-only/최초 사유/사후 개정/시점 상태 — `artifacts/dom-tests.txt` |
| 기존 추천 계약 | 8개 통과 — `artifacts/existing-recommendation-tests.txt` |
| 기존 장마감 관련 계약 | 7개 통과 — `artifacts/existing-aftermarket-tests.txt` |
| 기존 상태 진실성 검사 | 6개 통과 — `artifacts/existing-status-tests.txt` |
| 기존 UI 계약 | 통과. 새 탭 및 monitor cache token의 기대값을 승인 기능에 맞춰 갱신 — `artifacts/existing-ui-contract.txt` |
| 기존 route/visibility test | FastAPI 미설치로 import 실패. baseline 기능 실패로 단정하지 않음 — `artifacts/existing-route-tests.txt` |
| JS/Python 구문 및 bash syntax | `artifacts/syntax-checks.txt` |
| 변경 범위 보존 | application 17파일 외 모든 `SOURCE_BASELINE.json` hash 일치 — `CHANGED_FILES.json`, `artifacts/manifest-check.txt` |
| 지정 headless shell 실제 렌더링 | **미검증**: worker sandbox의 `sandbox_parameters_mac.mm` I/O 오류와 SIGTRAP, 체크/스크린샷 0개 — `artifacts/browser-review02/browser-report.json` |

신규 테스트는 같은 source 재사용/alias/정정, 동시 첫 실행과 9회 호출, A→B→A 재사용, 이후 뉴스/과거·미상시각 분리, 실제 기술값과 누락값, 양수 중요도/음수 영향, 뉴스·가격 상충, 급등 원인 불명, 부분/실패 시 완료본 유지, 정확한 symbol, private payload 제외, 읽기 전용 upstream, 추후 정정 보존을 검사합니다. 실제 기존 `build_aftermarket_review` 함수도 합성 SQLite와 workspace 안으로 치환한 출력 경로로 실행하여 정상 완료 산출물이 evidence 실패 이후 동일한 bytes로 남는 것을 확인했습니다. 실제 cron/service를 실행한 것은 아닙니다.

총 71개 검사 통과(신규 Python 35 + DOM 15 + 기존 21), HTTP 1개 skip이며 UI 계약도 통과했습니다. 데이터 무결성 리뷰01 테스트를 다시 실행했고 source/route/auth 연결·private whitelist·실패 보존 계약을 유지했습니다. `artifacts/review-validation.json`에 실제 결과를 기록했습니다.

## 남은 운영 증거와 한계

FastAPI/httpx가 없는 로컬 runtime에서 실제 HTTP/auth/proxy 통합은 실행하지 못했습니다. 사용자가 지정한 `chromium_headless_shell-1228`도 worker sandbox에서 SIGTRAP으로 종료되어 모바일 시각/레이아웃/접근성 검증을 주장하지 않습니다. 브라우저 harness는 EPIPE와 startup 실패 report를 보존합니다. 이번 리뷰02에서도 실제 실행을 시도했으나 check와 screenshot은 0개입니다. 따라서 최종 UI의 시각/키보드 동작 통과는 아직 주장하지 않습니다. `README.md`와 `DEPLOYMENT.md`에 sandbox 밖의 정확한 operator 명령을 제공했고 `scripts/browser_investment_evidence.mjs`는 실제 monitor의 390px/1280px 캡처와 동작을 검사하도록 남겼습니다. DOM/소스 검사와 시각 QA를 구분합니다.

coordinating operator가 Ubuntu runtime에서 HTTP·인증·proxy·모바일 렌더링, source latest-artifact/mirror freshness, service 계정의 SQLite 권한, 서버 timezone, 첫 자연 장마감 호출과 반복 no-op, 이후 정정·실패·지속 운영을 확인해야 합니다. 배포/롤백 지침과 파일별 baseline/구현 hash는 `DEPLOYMENT.md`, `CHANGED_FILES.json`에 있습니다. 공개 배포·예약 수집의 실제 작동·장기 평가·사용자 수요·매출은 미관측입니다. native 완료는 승인된 **격리 구현**의 완료만 의미합니다.
