# 실제 브라우저 검토 후 한정 수정

검토 ID: `pt_ui_browser_fix_20260908_01`. 같은 Goal·workspace에서 단계2를 보존했다.
이번 수정은 UI 크기/정보 위계와 합성 harness에 한정된다. 운영 적용은 하지 않았다.

## 읽은 증거와 진단

operator가 동결한 후보의 실제 브라우저 결과는 **28개 중 15개 통과, 13개 실패**다.
원본은 사용자가 지정한 `ui-qa-final-01`이며 작업공간 보존본은
`artifacts/ui-review-01/operator-browser-after/`다. before의 `--baseline` 통과는 새
수용 기준 통과가 아니다. 두 operator 실행의 fixture hash는 같지만 검사 경로/개수가
달라 247회 등의 요청 수를 개선율 비교에 사용하지 않는다.

직접 읽은 실제 이미지는 `mobile-recommendations-top.png`,
`mobile-recommendations-card.png`, `mobile-validation.png`, `desktop-issues-card.png`다.
카드 내 제목·수치·해석·반대 근거는 읽을 수 있지만 상단 scope가 두 번 나오고 정상
상태의 시각/coverage 반복이 분석을 아래로 밀었다. overview/validation/org의 작은
문구는 보고서에서 11px 배지, 12px eyebrow, 12.5px 요약으로 확인했다.

## 수정과 검증

| 발견 | 원인/수정 | 실행한 검증과 미완료 |
| --- | --- | --- |
| UI-01 44px 미달 | legacy `.ui-system button`의 `min-height:34px!important; padding:7px 11px!important`가 새 일반 선언을 이겼다. main/scope 버튼에 더 높은 구체성의 44px 최소 높이·명시 행간/패딩을 적용 | cache/HTTP/구문 검사. 새 실제 높이는 operator 확인 전; harness가 computed minHeight/padding/fontSize/lineHeight를 저장하도록 보강 |
| UI-03/04/05 작은 글자 | touched 패널의 배지·tag·eyebrow 13px, 요약 15px에 우선순위 명시. 큰 제목/수치 및 카드 정보는 유지 | 기존 수치·DOM·asset 검사 유지. 390/1440/320 실제 크기·넘침 재검증 필요 |
| UI-11 SyntaxError | 선택자 안의 따옴표를 Runtime.evaluate 문자열 안에 다시 넣어 구문이 깨졌다. `inPage(fn, ...args)`가 JSON 인자를 직렬화 | 이전 expression의 SyntaxError 재현, 새 helper로 따옴표/역슬래시/한국어 selector 실제 VM 실행 통과. market+scope+정확한 ticker 복귀 assertion 유지/보강 |
| UI-08/09/10 연쇄 실패 | 실패한 related-return 검사가 KR 시장을 남겼다. 동일 fixture/제품 DOM에서 dirty KR이면 generic zero/1개, 독립 all이면 명시 정상0/2개 보존을 재현 | 기대를 낮추지 않았다. `resetScenario`는 새 query의 문서 탐색, fixture/API failure 상태 초기화, 이전 문서 소멸 및 `.ie-status` 렌더를 기다린 뒤 all/빈 ticker/recommendations를 단언. zero/last-good 제품 판단식 불변 |
| 중복 영역 탐색 | 상단 3개를 유일한 표시·키보드 scope로 사용. 내부 legacy shortcut은 hidden alias로 프로그램 연결 호환 보존; 상단이 없는 기존 내장 화면에는 내부 3개 표시 | 단일 canonical/alias 동작 회귀. 초점 복귀가 숨긴 alias를 선택하지 않도록 수정 |
| 정상 상태 블록 반복 | 정상은 짧은 상태와 한 문단, 상세 하나. 원본 시각/coverage/처리량은 상세에 보존. partial/failed/stale/retained는 이전 유효 시각·누락 범위를 계속 기본 표시 | 정상 축약과 원본 전체 값, 기존 stale/partial/identity 회귀 통과. 결과별 자료/추천/분석 시각·권한·반대 근거·재검토 조건은 변경하지 않음 |

새 브라우저 수용 검사는 기존 28개 기준을 유지하며 normal status 직계 문단 1개와
실제로 보이는 scope 버튼 3개도 확인한다. 실패한 앞 검사에 의존하지 않도록 상태별
새 문서를 사용한다. 원래 시장 필터의 정상 동작을 변경해 합성 기대값을 맞추지 않았다.

최종 검사 수/결과는 `artifacts/ui-acceptance-results.json`이다. 단계2 24개와
전후 111개(동일한 기존 bucket 실패 1개), Node, HTTP/auth/assets, 정적 로딩 계약을
재실행한다. 두 patch의 내용 hash와 적용·역적용 검증도 갱신한다. UI 기준은 계속
phase2 283개이고 누적 기준은 원래 279개다. 이번 수정 전 patch/manifest/보고서는
`artifacts/ui-review-01/`에 남겼다.

## 반영 상태

이 문서의 수정 후보는 **배포 준비 완료가 아니다**. worker 브라우저 제한을 우회하거나
재시도하지 않았다. operator의 실제 통과 항목은 직전 동결 후보의 증거이며 수정한
바이트의 통과 증거로 재사용하지 않는다. corrected candidate의 실제 스크린샷·44px/
13px·정보 위계·상태 격리 재검사는 README 명령으로 operator가 수행한다.

반영 순서는 이번 로컬 수정/patch 검토 → operator 실제 브라우저와 시각 확인 →
기존 승인된 운영 절차로 최소 적용이다. 이 Goal에서 배포 시각을 확정하거나 운영
변경·스케줄·계좌/주문·수익 관측을 실행하지 않았다.
