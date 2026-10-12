# 추천 상태·콘텐츠 균형 UI 구현 인계

PT-003/010, PRD v0.1 CR-007 및 UI-01~04에 맞춰 추천 상태 요약과 제한된 콘텐츠 목록을 구현했다. **로컬 코드·검사는 완료했고 실제 Chrome 수용 검증은 실행 환경 차단으로 남았다. release_ready=false이며 UI-04 전체 통과를 선언하지 않는다.** 운영 반영은 수행하지 않았다.

## 달라진 화면과 의미

첫 화면은 추천 판단 전체 폭 요약 뒤 이슈/급등주 보조2열(760px 이하1열)로 구성한다. 429·입력 실패는 '추천 판단 대기'와 시세 확인 불가·마지막 분석·다음 정기 분석 확인으로 표시한다. 정상0/자격보류/현재 유효/과거·만료를 구분하고 미확인 회복 시각이나 거래 가능성을 만들지 않는다. 현재 추천 수는 개별 current_validity=current 레코드 수다. 이전 eligible_count는 상세의 당시 게시 수로만 표시한다.

이슈의 그룹expired와 별개로 현재183/지난117을 정확히 표시한다. 각 원래 원문/분석 시각을 유지하고 현재 항목부터 보여준다. 기업 이름은 기존 entities가 있을 때만 원문 일치로 표시하며 추천으로 바꾸지 않는다. 모든 판단·TTL·정책은 기존 backend 결과를 그대로 사용한다.

overview 영역별3건, 목록은20건씩 더보기다. 동일 합성300기사 입력으로 이전 첫 화면300카드→3카드, 첫 목록300→20을 확인했고300건 모두 접근 가능하다. 필터·표시건수는 URL에 보존해 상세에서 돌아온 뒤 유지한다. 반복 게시 메타는 펼치기로 모으고 핵심 사실/반대근거/시점·상세/원문 링크를 보존한다. 새 점수·추천 전략·수집원·API는 없다.

## 코드 경계와 검증

runtime 변경은 components.js(표시 상태/개별 건수/최대3건), views.js(전체 폭+보조2열/목록20건/복귀), tokens.css(해당 패널·이동 버튼 스타일)뿐이다. app.js/login·성과/운영 함수·query/backend/schema/provider/정책/TTL/가격/주문/회계/P2 runner는 hash 불변이다. tests_terminal/browser.mjs는 실제 P1/P2 import allowlist와 이번18개 좁은 Chrome 검사를 추가했다.

Node44개 통과: 새 상태 renderer9, 실제 app.js 라우팅/폼 핸들러 DOM·HTTP double1, 기존 UI21, 새 합성 P1/P2 projection renderer13. 20→40→300 접근, scope/검색/상세복귀, 실패/정상0/보존/만료/미확인, 원문·반대근거·성과·운영을 검사했다. Python2개는 ASGI HTTP/auth/모든 import asset과 읽기 전용 DB 불변·의존 방향 검사다. 전체 회계/runner 검사는 backend 불변이라 반복하지 않았다.

최초 Node30개 실행은29통과/1실패였다. 기존 기본 정책 보류 fixture의 일반 자료없음 문구 기대를 새 '검사 보류'와 current=null의 정확한 검증으로 수정했고 실패 로그를 보존했다. 이미 통과한 기대를 삭제하거나 가격 자격을 완화하지 않았다.

더보기 검사가 이전 화면의 idle 상태를 새 렌더 완료로 오인할 수 있는 경합도 보완했다. 실제 harness 함수로20→40→60건 지연전환8개 상태 대조를 통과했고, 요청 카드 수와 렌더 종료를 함께 기다린다. 이 합성 대조는 브라우저 검증이 아니다. 최초96개 후보는 checkpoints/candidate-01에 그대로 보존했다.

Chrome은 기존 `/Applications/Google Chrome.app/Contents/MacOS/Google Chrome`을 offline CDP harness로 실행했지만 페이지 이전 SIGABRT 종료했다. 실제1440/390px 기하·스크린샷·브라우저 이벤트를 관측하지 못했다. Node DOM double은 이 검증을 대신하지 않는다. 설치·sandbox 우회 없이 동일 harness와 실제 renderer HTML9개를 인계한다. operator의 Chrome18개 및 육안 검증 전 릴리스 준비 완료로 취급하지 않는다.

## 고정 후보와 운영 경계

기준93개 대비 수정9/추가3, 새96개. Manifest `d0ae9476d6b864b8889776324ba3e2670c7264cea85e221f54017ec8f230bc77`, bundle `a74d13af9030854f766f03a90fcfba7e4aab0bf7a5148b4000aebb192b733eb4`. patch 적용→96개/rollback→93개 전수hash·archive 전체entry 검증 통과. 이전 P2-A93개와 원래 보고서/검사·배포 receipt는 보존했다. 과거 UI 보고서는 artifacts/ui-recommendations-20260910-01/previous-ui-reports에 보존했다.

이전 P1/P2-A 2026-09-10 09:08 KST 배포는 [operator 기록](artifacts/p2a-repeat/operator-production-20260910-01.json)에서 확인한 과거 근거다. 현재 운영을 접속해 재검증하거나 이번 UI 후보를 배포한 것이 아니다. 운영DB·계좌·실주문·시장/모델·예약·서비스·P2-B/P3는 변경/실행하지 않았다. 합성 결과는 실제 추천 생성·수익성 입증이 아니다.

[검증](artifacts/ui-recommendations-20260910-01/validation-results.json) · [변경 목록](UI_CHANGED_FILES.json) · [실행·복원 인계](artifacts/ui-recommendations-20260910-01/OPERATOR.md) · [후보 manifest](artifacts/ui-recommendations-20260910-01/source-manifest.json) · [PRD](paper-trader/docs/PRD.md).
