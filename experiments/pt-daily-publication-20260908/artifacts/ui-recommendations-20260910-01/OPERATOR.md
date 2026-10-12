# 추천 상태·콘텐츠 균형 UI 고정 인계

기준은 `baseline/source-manifest.json`의 93개(4b383b838b960ca138abf92a8ba482bc75d862bf53287f7ea4fe7c37e810b28e)다. 새 후보는 `final-candidate/source/`, hash는 `source-manifest.json`/`release-verification.json`, 배포 범위는 `UI_CHANGED_FILES.json`에 있다. 운영 P1/P2-A의 09:08 KST 배포는 이전 operator receipt이며 새 UI 배포가 아니다.

## 합성 로컬 검사

고정 후보 `source/`를 cwd로 사용한다. `$UI_QA`는 **기존 파일을 덮어쓰지 않을 새 격리 디렉터리**의 절대 경로, python과 node는 기존 승인된 runtime이다. 실제 DB/기사·시장/계좌/외부 모델은 사용하지 않는다. 설치가 필요 없다.

```sh
PYTHONDONTWRITEBYTECODE=1 python -B -m tests_terminal.build_fixture "$UI_QA/base"
node tests_terminal/ui_recommendations_fixture.mjs "$UI_QA/base" "$UI_QA/ui"
PYTHONDONTWRITEBYTECODE=1 python -B -m tests_terminal.build_paper_repeat_fixture "$UI_QA/p2"
PYTHONDONTWRITEBYTECODE=1 python -B -m tests_terminal.build_paper_simulation_fixture "$UI_QA/p1"
PT_RECOMMENDATIONS_FIXTURE="$UI_QA/ui" PT_TERMINAL_FIXTURE="$UI_QA/base" PT_PAPER_REPEAT_FIXTURE="$UI_QA/p2" PT_PAPER_SIMULATION_FIXTURE="$UI_QA/p1" node --test tests_terminal/test_recommendations_ui.mjs tests_terminal/test_recommendations_app.mjs tests_terminal/test_ui.mjs tests_terminal/test_paper_repeat_ui.mjs tests_terminal/test_paper_simulation_ui.mjs
PYTHONDONTWRITEBYTECODE=1 python -B -m unittest tests_terminal.test_product.Product.test_http_auth_assets_root_path_and_pure_get tests_terminal.test_boundaries.Boundaries.test_dependency_direction_and_query_select_boundary -v
```

관측값은 Node44·Python2 통과다. baseline fixture는 실제 합성 생산/게시/조회 경로로 만든다. ui fixture는 그 공개 shape를 기반으로 제공받은 집계(300=183현재+117지난)를 합성 확장한다. 실제 운영 기사를 복사한 것이 아니며 실제 추천을 생성한 성과가 아니다. P1/P2 생성기는 합성 검사만 수행하고 scheduler를 등록하지 않는다. `test_recommendations_app`은 실제 app.js를 작은 DOM/HTTP double로 실행한 라우팅·폼 검사이며 브라우저 기하를 입증하지 않는다.

## 필수 잔여 Chrome QA

worker에서는 기존 Chrome이 실행 직후 SIGABRT로 종료돼 페이지·geometry·스크린샷을 얻지 못했다. `browser/browser-report.json`을 보존했다. **UI-04 실제 브라우저 항목은 아직 미통과이며 release_ready=false다.** 같은 보호 경계에서 허용된 operator Chrome으로 아래를 실행하고 실제1440/390px 화면을 육안 확인해야 한다. sandbox 비활성화/설치/브라우저 위장/운영 API 접속은 필요 없다.

```sh
EVIDENCE_CHROME=/path/to/already-permitted/Chrome PT_TERMINAL_FIXTURE="$UI_QA/ui" node tests_terminal/browser.mjs "$UI_QA/browser" --recommendations-only
```

모든 페이지/API/asset은 CDP에서 로컬 합성 파일로 응답하며 mutation은 거절한다. `paper-simulation.js`/`paper-repeat.js`까지 실제 import allowlist와 HTTP asset 검사에 포함했다. 기대18개 검사: 7상태×2해상도, scope→필터→20/40/…/300건→상세→필터·표시건수 복귀×2, 모든 asset import, runtime error 없음. 다음을 육안으로도 확인한다.

- 전체 폭 추천 요약이 먼저 보이고 429가 추천 판단 대기·마지막 분석으로 설명되는가. 정상0/보류/유효/만료가 서로 구분되는가.
- 이슈/급등주가 같은 헤더·메타 구조와 간격의 2열이며390px에서는1열인가. 카드·이동 버튼이 겹치거나 잘리지 않는가.
- 그룹expired에서도 현재183/지난117이 정확하며 현재 기사부터3건만 보이는가. 기사 언급기업이 추천으로 보이지 않는가.
- 현재 시각/원문/반대근거/게시이력과 전체목록 접근이 남아 있는가. 필터0을 정상 분석0으로 혼동하지 않는가.

## 소스 적용·복원 검토

93개 기준의 **격리 복사본**에서 `patch -E -p1 < /absolute/path/to/patch.diff`를 적용하고 새 manifest 모든 SHA256을 대조한다. 새 후보 복사본에서 `rollback.diff`를 같은 방법으로 적용해 기준93개와 일치함을 확인했다. DB/schema/TTL/정책 migration은 없다. 이 문서는 worker의 운영 배포 실행 명령이 아니며, 실제 적용은 operator가 Chrome QA 후 별도로 수행한다. 원래 기준·과거 QA와 생산 DB/원장/credentials는 삭제·변경하지 않는다.

원래 Node 검사1건의 일반 자료없음 문구 기대를 '검사 보류' 실제 상태와 current=null 검사로 바꿨다. 실패한 최초 로그 `node-first.log`를 보존하며 판정 기준을 낮추지 않았다. 미관측 Chrome 결과를 Node통과로 합산하지 않는다. 실제 공급자429 해제나 새로운 추천·경제적 성과는 이번 UI 검증으로 확인되지 않는다.

## 화면 전환 대기 보완

더보기 클릭 직후 이전 페이지의 aria-busy=false를 완료로 읽는 경합을 방지했다. 실제 요청 카드 수(20→40→60…)와 렌더 종료를 함께 기다리며 필터 제출도 새 입력 속성이 렌더됐는지 확인한다. 실제 harness 함수의 합성 지연전환8개 대조는 render-wait-results.json에 있다. 원래96개 후보는 checkpoints/candidate-01에 보존했다. 실제 Chrome 검증은 여전히 미완료다.
