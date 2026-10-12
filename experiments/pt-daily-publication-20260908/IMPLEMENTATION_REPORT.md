# 누적 구현 보고: 단계 2 + 승인된 UI 우선 후속

`pt_ui_browser_fix_20260908_01` 한정 수정을 반영했다. operator 직전 후보의 실제
13/28 실패를 보존하고, 크기·중복 표시·harness 인용/상태 격리를 수정했다. 현재
Node41/HTTP경계16/단계2수용24 통과, 기존111개는 동일 실패1개다.
UI_BROWSER_CORRECTION_REPORT.md를 따르며 현재 후보는 실제 브라우저 재검증 전,
release_ready=false다. 이전 통과 이미지를 현재 변경의 증거로 재사용하지 않는다.

현재 release는 원래 기준에서 22개 application 파일(11개 수정/11개 추가)이며
268개 원래 파일은 hash 불변이다. UI-only는 phase2 완료본에서 13개 파일(6개 수정/7개 추가),
277개 checkpoint 파일 hash 불변이다. UI는 static/scripts/tests만 변경했다.

UI 구현과 검증/한계는 [UI_IMPLEMENTATION_REPORT.md](UI_IMPLEMENTATION_REPORT.md),
18개 목적지는 [UI_FEATURE_INVENTORY.md](UI_FEATURE_INVENTORY.md), 최종 결과는
[artifacts/ui-acceptance-results.json](artifacts/ui-acceptance-results.json)을 따른다.
두 patch의 적용·역적용과 hash는 artifacts/package-validation.json에 기록했다.

단계2 24개 회귀와 기존 위험·수명주기·API/auth 계약을 보존했다. 지정 Chromium은
sandbox SIGTRAP으로 시작하지 못해 실제 화면/대비/키보드/200% 확대를 미검증으로
남겼다. 운영 배포와 자연 실행도 미수행이다. 이번 UI만 명시된 후속 권한으로
구현했으며 다른 API/저장소/추천/연구 루프 개편은 시작하지 않았다.

아래는 UI 착수 전 phase2 완료 기록이다. 아래 14개 파일/24개 Node 검사 및
monitor.js 불변 설명은 당시 checkpoint 기준이며 현재 누적 수치가 아니다.
원문 보고서와 phase2 manifest/patch는 artifacts/phase2-checkpoint에 보존했다.

# 단계 2 구현 보고

승인된 데이터 계약·핵심 일일 게시만 구현했다. 접속은 `Mac.ivarhem` / `ivarhem` /
지정 campaign root로 확인했다. 제공 소스 279개 hash와 git baseline
`67832ddc724dfe532831f95f118e152ab42953ec`가 일치했고 기존 dirty 변경은 없었다.
운영·다른 프로젝트·계좌·credentials를 읽지 않았다.

## 구현

- `source_time.py`에 자료 종류·명시 시장/시간대·거래일·정밀도·provider/발행/수정/수집
  시각 계약과 explicit session 판정을 구현했다. 실제 calendar/provider 의존성이 없으면
  unknown이며, 수집/저장 시각으로 원본을 fresh로 만들지 않는다.
- 기존 투자 근거의 deterministic 분석·원문/정정/최초 근거 이력을 보존하고 현재성 판정을
  분리했다. 같은 입력·다른 확인시각/정책/캘린더는 상세 snapshot 복제 없이 재판정한다.
- 기존 evidence DB에 범주별 게시 참조 하나를 추가했다. 한 transaction에서 details와
  pointers를 commit하고 실패는 마지막 유효 결과를 유지한다. 중첩 재시도, 원래 범주별
  identity, 정상 0건/실패/미확인, 설명 범주와 추천 자격의 경계를 검사한다.
- core commit을 기존 pipeline의 필수 게이트 뒤/후속 연구 루프 앞에 동기 호출로 연결했다.
  historical replay와 context는 실제 admission/추천/위험 소비처가 있어 유지했다.
  연구 stage 삭제, allowlist 확대, 새 프로세스/스케줄/모델 호출은 없다.
- 기존 evidence API에 scope별 읽기 정보를 추가하고 기존 화면에 원래 시점/현재성/정상
  0건을 표시했다. 두 HTML의 evidence JS key는 실제 바이트 hash와 일치한다.
  monitor.js 자체와 그 기존 hash 로딩 계약, auth/URL은 유지했다.

변경은 **기존 10개 수정 + 4개 추가 = application 14개**다. 나머지 baseline
**269개는 hash 불변**이다. CHANGED_FILES.json과 최소 root-relative patch를 제공한다.
추천 계산, committee/risk/regime/lifecycle 코드, production/controller 설정은 변경하지 않았다.

## 검증과 측정

| 검증 | 결과와 근거 |
|---|---|
| 승인 수용 24개 | 24/24 통과, artifacts/acceptance-results.json; 원본 fixture의 의미/예상값을 바꾸지 않음 |
| 기준/변경 회귀 | 각각 111개 중 110 통과, 기존 실패 1개. baseline-tests.log / implemented-tests.log |
| 단계 1 상태 계약 | 위 111개에 기존 25개 그대로 포함. last_attempt/last_valid/unknown/zero/수명주기/auth 회귀 보존 |
| 추가 경계/로딩 | 6개 경계 + 기존 8개 loading = 14/14, edge-loading-tests.log |
| Node UI/DOM | 기존 22개 + 범주별 이전 결과/정상 0건 2개 = 24/24, node-tests.log |
| UI static 계약 | 기존 check_monitor_ui_contract.py 통과, monitor-contract.log |
| HTTP/auth | 실제 FastAPI TestClient, 합성 인증과 root_path. 실패/redirect/필터/scope/history 검사. production auth/lifespan 실행 아님 |
| 원자성/재시도 | 기존 detail 쓰기 후 pointer commit 직전 장애 주입, 동시 reader/다중 writer, 이전 pointer 원문 불변, retry dedup, SQLite integrity_check |
| package | patch 정·역적용, 모든 변경 hash와 baseline 269개 불변, Python 3.12 문법 검사, package-validation.json |

알려진 실패는 `test_trade_gate_never_promotes_committee_support`의 watch/research_watch
기대값 차이다. 기준·변경 모두 동일하며 trade_eligible=False는 유지된다. suite 전체를
성공으로 처리하거나 해당 assertion을 변경하지 않았다.

기존 합성 fixture에는 **명시적인 공급자 관측 시각/연령 계약**을 추가했다. 이는 원래
수집 시각을 provider time으로 해석하던 가정을 없애면서 기존 추천/보류/거절/이력
기대값을 유지하기 위한 것이다. 새 기사의 계약과 정상 빈 결과의 성공 status도 명시했다.
분석 장애 fixture는 wrapper 시간 대신 실제 가격 관측 내용을 바꿔 분석을 유발한다.
수용 fixture 원본은 변경하지 않았다. 승인된 표시 차이는 날짜 자료의 session 판정과
collector-only mover의 unknown 전환이며 추천 수 증가를 개선으로 보지 않는다.

원본 동작은 보존한 baseline engine에서 재현했다. 24개 항목별
`artifacts/baseline-acceptance-probes.json`은 실제 기존 freshness/재사용/rollback/전체
fallback 관측과 당시 없는 인터페이스를 구분한다. 이것을 baseline의 24개 신규
assertion 통과/실패 결과라고 주장하지 않는다. baseline에는 새 calendar/scope checkpoint가 없다.

동일 serialized fixture/런타임에서 9회 처리한 측정은 resource-comparison.json에 있다.
양쪽 모두 snapshot 1, revision 6, attempt 9, 상세 재사용 48회, 모델 호출/토큰 0이다.
변경 후 scope pointer 3행이 추가된다. 생성된 합성 SQLite 파일은
**126,976 → 245,760 bytes**로 증가했다. 현재 시점/범주 메타데이터 보존 비용이며
저장 효율 개선이나 production DB 크기 감소라고 표현하지 않는다.

start→publish 비교의 120,000ms 연구 지연은 fixture clock이다. 실제 engine wall time과
가상 지연은 JSON에 분리했다. baseline에는 pipeline evidence checkpoint가 없어
기존 aftermarket evidence 함수를 합성 연구 뒤에서, 변경 core 함수를 연구 전에 호출한
격리 비교다. historical replay의 실제 118초가 제거됐다는 측정이 아니다. 실제 해당 두
후보는 유지했으며 생산 latency 개선율은 미확인이다.

## 미완료 운영과 한계

실행 runtime은 supplied Mac QA Python 3.14.7/Node v24.15.0이다. 실제 Ubuntu Python
3.12/브라우저 렌더링/운영 HTTP/auth/hash/배포/예약 ingestion/첫 자연 전체 pipeline/
장기 효과는 operator 확인 전이다. 단계 1 배포 receipt를 이번 단계 배포로 재사용하지 않는다.

현재 소스에는 검증된 거래 세션 캘린더가 없고 mover에는 provider quote timestamp가 없다.
따라서 실제 자료는 unknown/partial로 남을 수 있다. 공급 계약 없는 threshold나
월~금 계산을 생산 fallback으로 설치하지 않았다. 정확한 부족 의존성과 지원 계약은
DATA_CONTRACT.md에 있다. 이는 구현 가능한 fail-closed 범위를 완료한 것이며 실제
운영 자료를 fresh로 확인했다는 뜻이 아니다.

원자성은 evidence 일일 publication의 transaction 범위다. 기존 legacy mutable
recommendation/static mirror 전체를 새 저장소로 개편하지 않았다. 이러한 범위와
후속 연구 실패의 전체 시도 상태는 CORE_PUBLICATION_PATH.md에 명시했다.

사용자 수요, 공개 배포, 매출/결제/수익화, 투자 수익 및 경제적 목표는 검증하지 않았다.
후속 세 단계나 별도 agent/model CLI를 시작하지 않았다. Native Goal 완료는 이번
**로컬 구현·검증**만 의미한다.
