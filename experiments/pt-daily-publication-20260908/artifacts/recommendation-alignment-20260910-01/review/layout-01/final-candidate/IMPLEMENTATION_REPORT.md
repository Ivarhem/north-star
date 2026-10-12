# CR010 layout-01 — 실제 콘텐츠 수에 맞는 미리보기 폭

로컬 구현·검증·고정 인계를 완료했다. 기존 고정3열 대신 overview `.preview-cards`에 implicit 동일폭 열을 사용한다. 실제1건은1열전체폭,2건은2열,3건은3열이며 모바일760px 이하는 기존1열이다. 실제 레코드 없는 섹션은 기존처럼 생략한다. 고정높이·내부간격 확대는 없다. 카드의 목표/손절 명칭만 ‘연구 목표가·연구 손절가’로 바꾸고 숫자·통화·기준일·20거래일 저점/2R 설명은 유지했다.

## 원인·변경 경계

operator 사용자 제공 관측: binding-01의 Chrome30 기능검사는 통과했으나 각 scope1건이 고정3열 왼쪽에만 놓여 시각수용은 실패했다. Native는 실제 스크린샷이나 Chrome을 새로 조회/실행하지 않았다. 이번 `tokens.css` 변경은 preview 트랙2곳뿐이고 `components.js` 변경은 두 dt 문구뿐임을 exact 비교했다. backend/Python/configs, 최초바인딩, P/S/T 계산, 선정/게시/429/TTL, 주문/회계, readonly/auth와 app 탐색 코드가 binding-01 대비 해시불변이다.

## 검증

새 합성 수집→생산→저장→조회 fixture와 UI 전용0/1/2/3건 packet을 만들었다. Node23개 통과: 추천 UI14, 연구가격4, 가격표시5. max3/300건 전체목록·검색/상세복귀·현재/지난/정상0/429·원래 숫자/시점·새 명칭을 검증했다. actual renderer HTML을 보존했다. 해당 HTML은 실제 Chrome 렌더/geometry 관측으로 부르지 않는다.

이전 binding-01 Python10/Node4와 operator Chrome30은 기존 증거로 구분해 보존한다. Node의 관련4개는 새 fixture에서도 통과했다. Python/회계/runner/HTTP 전체회귀는 무변경 해시를 근거로 반복하지 않았다. Chrome38case는 기존30에1440/390 ×0/1/2/3의8case를 추가했다. 세 scope 각각의 카드 폭·같은 행·동일 간격·마지막카드 우측 일치·모바일1열/쌓임·문서넘침·원래 UI 상태/탐색을 실제 geometry로 검사하도록 인계한다. Native는 알려진 SIGABRT를 재실행/설치/우회하지 않았다. 실제 시각수용 전 release_ready=false다.

## 고정 후보

source 107개, binding-01 대비10개 변경, 운영96 대비누적23개 변경. manifest `75e13b9a9f077279949a054873ae4833bbeb577b3340962d61a84c6e614f0d9f`, archive `8fea6e76263a9ea4f4c648388de2bb31e2f34bb9c0166c4c3e61e984003d18ba`. 두기준 patch/rollback과 archive 전체해시 검증 통과. 최초107·binding-01 후보/검사/archive 및 원래보고를 보존했다. 이전 최상위 진행/보고/status는 이번 before/에 보존했다.

[검증](artifacts/recommendation-alignment-20260910-01/review/layout-01/validation-results.json) · [최종manifest](artifacts/recommendation-alignment-20260910-01/review/layout-01/final-candidate/source-manifest.json) · [변경목록](RECOMMENDATION_ALIGNMENT_CHANGED_FILES.json) · [Chrome/적용/rollback 명령](artifacts/recommendation-alignment-20260910-01/review/layout-01/OPERATOR.md).

provider429와 실제 추천생성 미복구는 남아 있다. Native는 운영DB·계좌·실주문·시세/모델·서비스·예약·권한/예산/카운터를 접근/변경하지 않았다. 검증후운영반영 승인은 operator가 수행한다. 새후보 실제Chrome/배포·후속평가·투자성과를 로컬검사로 대체하지 않는다.
