# CR-009 고정 후보 검증 인계

현재 공급자429를 해제하거나 새 공급자/전략을 구현한 후보가 아니다. 기존 조건을 통과한 분석가격·기준일·출처의 게시/UI 연결을 복구한다. 숫자 목표/손절은 현재 전략의 검증된 정책이 없어 미산출이며 후속 설계가 필요하다. 외부 공급원 계약/표본은 별도 operator 확인 조건이다.

## 격리 실행

기존 Python3.12+FastAPI 의존성과 Node를 사용한다. 설치/실시세/계좌 접근은 필요 없다. workspace에서 아직 없는 출력 폴더 이름으로:

```sh
PYTHONDONTWRITEBYTECODE=1 PT_NODE=node python -B artifacts/recommendation-recovery-20260910-01/validate.py operator-fresh-01
```

이 명령은 기준/현재 actual synthetic producer 비교, 관련 Python 검사, 새 fixture 생성, 실제 renderer/app 검사를 수행한다. 고정 후보를 별도 경로에서 검증할 때는 아래 명령을 그 `source` 루트에서 실행하고 출력 경로는 허용된 새 격리 디렉터리로 지정한다.

```sh
PYTHONDONTWRITEBYTECODE=1 python -B -m unittest tests_terminal.test_price_reference tests_terminal.test_prices tests_terminal.test_provider_throttle tests_terminal.test_boundaries -v
PYTHONDONTWRITEBYTECODE=1 python -B -m tests_terminal.build_price_reference_fixture /AUTHORIZED_NEW_DIRECTORY/generated
node tests_terminal/ui_recommendations_fixture.mjs /AUTHORIZED_NEW_DIRECTORY/generated /AUTHORIZED_NEW_DIRECTORY/ui
PT_TERMINAL_FIXTURE=/AUTHORIZED_NEW_DIRECTORY/ui PT_RECOMMENDATIONS_FIXTURE=/AUTHORIZED_NEW_DIRECTORY/ui node --test tests_terminal/test_ui.mjs tests_terminal/test_recommendations_ui.mjs tests_terminal/test_recommendations_app.mjs tests_terminal/test_price_reference_ui.mjs
PT_TERMINAL_FIXTURE=/AUTHORIZED_NEW_DIRECTORY/ui EVIDENCE_CHROME=/EXISTING_PERMITTED_CHROME node tests_terminal/browser.mjs /AUTHORIZED_NEW_DIRECTORY/browser --price-recovery
```

브라우저는 모든 요청을 합성 값/고정 asset으로 가로채며 외부 주문/시세 호출을 하지 않는다. 기존 UI 기능·geometry20개 + 현재/과거/정상0/429의1440/390 가격 표시8개, 총28개를 제공한다. 후보 html과 실제 asset import를 사용한다. 원문/분석/수집 시각 상세, null 목표/손절, 가로 넘침/겹침/컨트롤, 추천 카드와 max3/20 탐색 균형을 직접 확인한다. Worker의 알려진 Chrome SIGABRT는 재시도/설치/우회하지 않았으며 실제 Chrome 수용은 pending이다.

## 최소 전환·롤백

`baseline/source-manifest.json`은 운영자가 제공한 d6b64e12…96개와 작업사본이 일치한 기준이다. `final-candidate/source-manifest.json`의 모든 제품 파일을 비교하고 `CHANGED_FILES.json`의 before/after를 대조한다. `patch.diff`/`rollback.diff`는 paper-trader root 상대이며 새 파일 추가 포함. 먼저 별도 소스 사본에 적용하고 전체 해시를 검증한다. 인증/DB/정책/예약 파일을 덮어쓰거나 초기화하지 않는다. 새 의존성/DDL/migration은 없다. 기존 릴리스와 read DB 백업/원래 이력을 보존하며 rollback은 해당 기준 소스 복귀만 한다. 생성된 합성 SQLite 파일을 운영 입력/실적으로 쓰지 않는다.

## 운영 판정 (Native 미수행)

사용자가 제공한 17:10/18:23 KST 회차는 첫 Yahoo429+11중지다. 진단 재시도는 소진했으므로 자동반복 금지. 후보 검증 후에도 쿨다운 해제와 예약 충돌 여부를 operator가 확인한다. 기존 예약이 검증을 충족하면 추가 수동 실행을 하지 않는다. 필요한 한 회차도 Native가 실행하지 않는다.

종료코드와 별도로 (1) 가격 입력 확보/실패·쿨다운 미실행 (2) 실제 자격 통과·보류 건수 (3) 추천 게시 결과/정상0 (4) 실제 조회 카드의 가격/기준일/산출 상태를 기록한다. 재차429면 입력 복구 미완료로 보고하고 요청을 반복하지 않는다. 정상 입력·통과0이면 정상0이며 추천 노출 성공이 아니다. 목표/손절 숫자가 필요한 제품 요구는 별도 대응 정책 설계 전까지 미완료다. 배포·예약·계좌·실주문·수익성 성공을 로컬 fixture로 대체하지 않는다.
