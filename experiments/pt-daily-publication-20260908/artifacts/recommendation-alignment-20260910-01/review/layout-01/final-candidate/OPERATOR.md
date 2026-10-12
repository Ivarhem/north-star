# layout-01 고정 후보 검증·인계

runtime 변경은 `tokens.css`의 overview 미리보기 트랙과 `components.js`의 ‘연구 목표가·연구 손절가’ 명칭뿐이다. 1/2/3개의 실제 카드 수만큼 같은 폭의 implicit grid 열을 만들고 760px 이하에서는 한 열로 쌓는다. 높이나 카드 내부간격을 늘리지 않았다. 섹션0 생략·max3·목록20개·검색/복귀와 기존 숫자/통화/기준일·연구 시나리오 설명을 보존한다.

출발점은 binding-01 manifest `ffc6fa7bda756c916e6037b31a32d27e1531ebe77f9c084db4bd8b3f8c94b010`이다. 이전107 최초 후보와 binding-01 소스/검사/archive는 보존했다. 새 `source-manifest.json`과 `final-candidate/source`를 사용한다. `CHANGED_FILES.json`에 직전 binding-01 및 운영96 기준의 exact old/new hash를 구분했다.

## 로컬 결과와 재사용 경계

새 폴더에 수집→분석→저장→조회 합성 fixture를 생성하고 Node23개를 통과했다. 별도의0/1/2/3건 복제 packet은 UI geometry 전용이며 분석/게시 입력이나 실추천 실적이 아니다. `rendered/layout-*.html`은 actual renderer 출력이다. CSS/문구 외 runtime 차이가 없고 Python/backend/config/바인딩·권한·주문/회계와 UI 실행/탐색 코드 해시를 보존했다. binding-01의 Python10/Node4 및 operator Chrome30 기능통과는 기존 증거로 재사용하며 전체 Python/회계/runner 검사를 다시 돌리지 않았다.

Native는 실제 Chrome을 실행하지 않았다. 기존 worker SIGABRT를 재시도/설치/우회하지 않는다. 이전 Chrome30 기능통과에도 시각수용은 실패했다는 사용자 제공 검토를 보존한다. 이번 후보의 실제 Chrome/육안 수용 전 release_ready=false다.

## 허용된 runtime으로 재현

고정 후보 `final-candidate/source`에서 아래를 실행한다. 기존 Python/Node를 사용하고 `PT_LAYOUT_QA`는 허용된 **새 폴더**로 지정한다. 기존 증거 폴더를 덮어쓰지 않는다. 설치·시장/모델 호출은 필요 없다.

```sh
PYTHONDONTWRITEBYTECODE=1 python -B -m tests_terminal.build_research_plan_fixture "$PT_LAYOUT_QA/generated"
node tests_terminal/ui_recommendations_fixture.mjs "$PT_LAYOUT_QA/generated" "$PT_LAYOUT_QA/ui"
PT_TERMINAL_FIXTURE="$PT_LAYOUT_QA/ui" PT_RECOMMENDATIONS_FIXTURE="$PT_LAYOUT_QA/ui" node --test tests_terminal/test_recommendations_ui.mjs tests_terminal/test_research_plan_ui.mjs tests_terminal/test_price_reference_ui.mjs
node --check tests_terminal/browser.mjs
PT_TERMINAL_FIXTURE="$PT_LAYOUT_QA/ui" EVIDENCE_CHROME="$PT_EXISTING_CHROME" node tests_terminal/browser.mjs "$PT_LAYOUT_QA/browser" --research-plan
```

Chrome 총38case: 기존30개를 보존하고 1440/390 × 0/1/2/3건8개를 추가했다. 각 추천/이슈/급등주 섹션에서 카드 수, 섹션 전체폭, `(grid width − gap × (n−1))/n` 카드폭, 같은 행/같은 간격, 끝 카드 우측과 grid 끝 정렬을 검사한다. 모바일은 전체폭1열과 순차 쌓임을 검사한다. 0건에는 콘텐츠 섹션이 없어야 한다. 최대 오차1~1.5px는 서브픽셀 배치 허용이며 고정3열의 1건/2건은 통과할 수 없다. `browser-report.json.geometry`에 실제 폭/높이/문서 높이와 각 카드 rect를 기록한다.

육안으로 1440의1/2/3건이 빈 독립 열 없이 각 섹션을 채우는지, 390의 가독성·순서·버튼/가격 항목 넘침 여부를 확인한다. 긴 본문 간격/높이로 대칭을 흉내 내지 않았는지도 확인한다. `--research-plan`에 사용하는 fixture는 반드시 새 생성본이어야 하며 누락 시 검사 실패한다.

## 적용과 rollback

운영자는 승인 범위에서 후보 전체 해시 및 현재 운영 기준을 대조한 뒤 적용한다. 직전 후보 전용 `patch-from-binding-01.diff` / `rollback-to-binding-01.diff`, 운영96 전용 `patch-from-96.diff` / `rollback-to-96.diff`를 제공한다. 두 쌍을 격리 사본에서 `patch -E -p1`로 적용/되돌린 후 전체 source hash 일치를 확인했다. 다른 기준에 강제로 적용하지 않는다. DB migration은 없으며 코드 rollback으로 원래 기록을 삭제하거나 계획 경계를 변경하지 않는다.

새 후보 실제 Chrome/시각수용·배포는 operator 책임이다. Native는 운영 서비스·DB·시세·계좌·주문·예약을 접근/변경하지 않았다. provider429와 실제 추천 생성 미복구는 남아 있으며 로컬 UI 성공은 입력 복구나 투자 수익의 증거가 아니다.
