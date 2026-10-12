# UI02 visual-01 구현·로컬 검증 인계

추천 요약·상태타일·실제 콘텐츠를 분리하는 시각 검토 보완을 구현했다. Native 하위 Goal의 코드·로컬 검증·재현가능한 고정 인계는 완료했고, **새 후보의 실제 Chrome·육안수용·운영반영은 operator 담당으로 남는다. release_ready=false다.** UI전체완료·배포완료를 뜻하지 않는다.

## 검토와 변경

이전96개 d0ae9476 후보는 operator Chrome18개 기능검사가 통과했지만, 이슈 full card가 왼쪽에 쌓여 오른쪽 빈열이 남고 모바일 추천요약이 약520px라 시각 UI02는 미통과였다. 로컬 전달된 operator-browser-review.json과 원래 후보/보고서를 보존했다. Mac backup이나 운영데이터를 새로 읽지 않았다.

추천 요약은 제목·사유 한 문장·시각/건수·주CTA로 줄였다. 현재 추천이 없고 기사가 있으면 기사근거보기를 먼저 제공한다. 지난 기사뿐이면 지난기사로 명시한다. 입력미확인/실패·정상0·검사보류·현재유효·이전자료 의미는 유지하고 긴 다음 확인/게시이력은 펼치기로 이동했다.

support-grid에는 이슈·급등주의 같은 구조 상태타일2개만 남겼다. 레코드는 타일 밖, 데이터가 있는 scope만 전체폭 콘텐츠 영역에 최대3개씩 표시한다. preview는 데스크톱3열/모바일1열이며 제목2줄·사실1개2줄·원문시각·유효badge·상세링크만 기본표시한다. 고정높이나 빈공간 늘리기를 쓰지 않는다. 탐색의 full card 및 상세 원문/전체 제목·반대근거·시점·가격제약·사건흐름은 그대로다.

runtime 수정은 assets/components.js·views.js·tokens.css뿐이다. app.js·query/backend/DB/schema/provider/정책/TTL/가격/주문/회계/반복실행/auth/성과 모듈 hash는 불변이다. PRD CR-008에 배치 규정과 Native/operator 완료 경계를 구체화했다.

## 실제 로컬 검증

Node48(기존44유지+새compact/요약/분류/클램프4)와 HTTP/auth/asset/readonly2가 통과했다. 같은 새 합성 입력으로 이전96개와 full card·탐색/상세·성과/운영/이력 HTML16대조가 정확히 일치했다. 실제 앱 핸들러의 필터/더보기/상세복귀 및 기존 P1/P2 renderer를 유지했다. 신규 검사의 최초47/48 실패는 verified-price fixture에 warning을 기대한 검사문제였으며 실제 미확인 fixture와 검증된 fixture의 양성대조를 분리해 바로잡았다. 실패 로그를 보존하고 판정 기준/제품 회계는 바꾸지 않았다.

새 browser harness는 이전18개 기능검사에1440/390 geometry2개를 더한다. 타일내카드0/데이터없는영역0, 전체폭·동일행3카드, 모바일1열과첫viewport CTA, 제목/사실2줄, 문서/타일/요약/card높이를 관측한다. 이전 약520px 요약 대비390px에서400px미만을 검사한다. 제품에 높이를 고정한 것은 아니다. 390×844/1440×900이며 전체페이지 스크린샷을 저장한다.

worker에서는 지시대로 Chrome을 재실행하지 않았다. 새 geometry 값이나 시각 수용을 관측한 것으로 기록하지 않는다. 원래18통과는 이전 후보의 operator근거다. operator는 새20개와육안검토를 수행해야 하며, 그 전 release_ready=false를 유지한다.

## 새 고정 후보

기준96개 대비 수정8개, 추가/삭제0. Manifest `d6b64e12c8a66eccd3d03703da4e9f260c2ede4d385c1c230c0afab4400be976`, source bundle `7681aa43a6d60833d9e68a7c82dacd3600888f3e6c141bc806a32a13a236abf5`. patch적용/rollback/전체hash/archive검증 통과. 이전96개 고정본과18통과/시각미통과 근거는 그대로 보존했다. 합성fixture/실제renderer HTML은 별도 manifest로 고정하며 원래 운영기록·계좌/DB는 bundle에 포함하지 않는다.

[검증](artifacts/ui-recommendations-20260910-01/review/visual-01/validation-results.json) · [변경](UI_CHANGED_FILES.json) · [후보 manifest](artifacts/ui-recommendations-20260910-01/review/visual-01/source-manifest.json) · [operator 명령·복원](artifacts/ui-recommendations-20260910-01/review/visual-01/OPERATOR.md).

운영/서비스/예약/실계좌/실주문/외부시장·모델/메시지/P2-B/P3는 변경·실행하지 않았다. 실제 추천 생성·수익성·저관리 성과는 이 합성 UI 검증과 별개다.
