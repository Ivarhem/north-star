# UI 우선 구현 결과

동일 Native Goal의 phase2 완료본 위에 가독성 변경을 구현했다. 권한은
`owner_chatgpt_20260908_pt_ui_readability_priority`이며, 시작 기준은
`references/UI_BASELINE.json`이다. 로컬 구현·격리 검증과 운영/시각 검증을 구분한다.

## 구현

- 주 탐색을 **오늘 분석 / 성과 검증 / 모의 운용 / 운영 상태**로 묶었다.
  오늘 분석에는 추천종목·이슈·급등주를 명시했다. 9개 기존 주 화면과 9개 상세는
  단일 패널·기존 hash/selector를 유지한다. 상세 선택과 시장 선택을 보존하고,
  관련 분석에서 이전 scope·시장·필터로 돌아가는 버튼을 추가했다.
- `monitor-navigation.js`는 화면 연결만 담당한다. 기존 데이터 loader/캐시는
  유지한다. 실패를 빈 성공으로 삼던 프런트 fallback에 실패 표시를 추가해
  이전 정상 cache를 지우지 않으며 재시도할 수 있다. 정적 완료본 사용도 표시한다.
- `monitor-readability.css`는 공통 15–16px 본문, 13px 보조 글자, 행간, 제한된
  문단 폭, 줄바꿈, 초점, 44px 컨트롤, 모바일 2×2 주 탐색을 제공한다. 과거
  `!important`의 작은 글자/잘림 규칙은 해당 카드에 한정해 명시적으로 덮어쓴다.
- 분석 카드의 관측을 구분된 숫자 행으로 표현하고 자료/분석 시각·차단·반대
  근거·재검토 조건은 기본 화면에 둔다. 원시 전체 값과 계산식/출처는 각각
  한 번의 native disclosure로 읽을 수 있다. 공급되지 않은 통화/시장은 미확인이다.
- 성과 자료가 없으면 반복 KPI 대신 설명과 펼치기를 먼저 표시한다. 풍부한
  성과 화면은 선택 기간의 8개 이후 행도 보존한다. 가격의 소수 정밀도와 명시된
  통화를 표시하고, null 가격을 0으로 표시하지 않는다. 표의 열 제목·스크롤
  영역에 이름과 안내를 추가했다. 워커 cadence만으로 다음 예정 시각을 만들지 않는다.
- 두 HTML의 실제 JS/CSS bytes에 SHA-256 cache key를 연결했다. 새 검사기는
  실제 태그·순서·유일성·캐시를 검사하며 주석/비활성 태그를 로더로 인정하지 않는다.

## 검증과 한계

최종 결과의 정본은 `artifacts/ui-acceptance-results.json`이다. Node 구조/동작 검사,
정적 자산 검사, in-process HTTP/auth 및 단계2 회귀를 실행했다. rich fixture는 실제
근거 생산자를 통해 생성한 추천/이슈/급등주 각 2개이며 출처 2개, 긴 한국어 제목과
허용 길이 내 긴 티커, 서로 다른 원래 시각, 음수·소수·큰 수치·일부 누락을 포함한다.
이는 합성 자료이며 운영 고객/시장 자료를 복사한 것이 아니다. 모델/외부 API 호출은 0회다.

단계2 수용 사례 24개 통과. phase2 checkpoint와 최종 후보의 111개 검사는 각각
110개 통과와 **동일한 기존 실패 1개**다. 실패는
`test_trade_gate_never_promotes_committee_support`의 watch/research_watch 기대 차이다.
테스트를 제외하거나 기대값을 낮추지 않았다. `trade_eligible=False`와 원래 위험 코드를
보존했다. 원시 JSON disclosure 테스트는 정보 접근을 한 번으로 줄인 실제 구조에 맞춰
카드 직계 disclosure를 요구하도록 강화했고, 모든 원본 값의 deep equality를 유지했다.

**실제 브라우저 시각 검증은 완료되지 않았다.** 지정 Chromium 실행은
`sandbox_parameters_mac.mm:67: Input/output error (5)`와 `SIGTRAP`으로 종료됐다.
증거는 `artifacts/ui-browser-probe/browser-report.json`이다. sandbox를 끄거나 다른
실행 권한을 이용하지 않았다. 전후 실제 스크린샷은 없고, 레이아웃/200% 확대/실제
대비/키보드 관측은 null이다. UI-01~14에서 해당 부분을 통과로 집계하지 않는다.

`scripts/browser_ui_priority.mjs`는 같은 rich fixture로 기존 완료본과 후보의 실제
HTML/JS를 렌더하는 dependency-free CDP harness다. 모든 요청을 합성 응답으로
차단/대체하며 GET 외 동작은 거부한다. 390×844, 1440×900, 320px, 200% 상당 CSS
viewport, rich/empty/failed, 18개 목적지, provenance click, Enter/Tab, market 복귀,
넘침/글자/대비를 기록한다. 코드 구문 검사는 통과했으나 이 sandbox에서는 실행 경로를
검증하지 못했다. operator가 허용된 환경에서 실행하고 실제 브라우저 확대와 시각
점검을 보완해야 한다. 운영 로그인 후 화면 및 Python3.12 runtime도 미검증이다.

## 변경·배포 경계

`UI_CHANGED_FILES.json`과 `artifacts/ui-only.patch`는 phase2 283개 기준의 UI 변경이다.
`CHANGED_FILES.json`과 `artifacts/implementation.patch`는 원래 279개 기준의 누적 변경이다.
두 patch 모두 별도 격리 복사본에서 적용 후 hash와 역적용 복구를 확인한다.
UI 작업은 static/scripts/tests에 한정되며 app/tools/configs 원본 hash는 phase2와 같다.
`artifacts/phase2-checkpoint/`에는 제품과 기존 보고서/manifest/patch를 보존했다.

운영 배포·스케줄 변경·자연 실행 관측·실계좌 확인·사용자 수요·수익은 수행/검증하지
않았다. 조회 API/DB/추천 계산/연구 루프 후속 개편을 시작하지 않았다. 적용·되돌리기는
DEPLOYMENT.md, 브라우저 재현 명령은 README.md를 따른다.
