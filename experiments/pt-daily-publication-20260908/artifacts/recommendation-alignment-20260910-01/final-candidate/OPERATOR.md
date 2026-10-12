# CR-010 연구 가격 계획 고정 인계

Native 범위는 설명용 공식·최초 불변 기록·게시/readonly 조회/표시·합성 검사까지다. 새로운 전략 선정/주문 정책/예약/후속20세션 평가 엔진이 아니다. `formula_implemented=true`와 실제입력429해제/실추천생성/운영배포/투자성과는 별도 상태다.

## 설치 없는 독립 검사

고정 `final-candidate/source` 루트에서 기존 Python3.12+웹 검사 의존성과 Node를 사용한다. 출력은 허용된 **새** 격리 경로로 지정하며 원본DB/계좌를 연결하지 않는다.

```sh
PYTHONDONTWRITEBYTECODE=1 python -B -m unittest tests_terminal.test_research_price_plan tests_terminal.test_price_reference tests_terminal.test_prices tests_terminal.test_provider_throttle tests_terminal.test_boundaries tests_terminal.test_product.Product.test_http_auth_assets_root_path_and_pure_get -v
PYTHONDONTWRITEBYTECODE=1 python -B -m tests_terminal.build_research_plan_fixture /AUTHORIZED_NEW_DIRECTORY/generated
node tests_terminal/ui_recommendations_fixture.mjs /AUTHORIZED_NEW_DIRECTORY/generated /AUTHORIZED_NEW_DIRECTORY/ui
PT_TERMINAL_FIXTURE=/AUTHORIZED_NEW_DIRECTORY/ui PT_RECOMMENDATIONS_FIXTURE=/AUTHORIZED_NEW_DIRECTORY/ui node --test tests_terminal/test_ui.mjs tests_terminal/test_recommendations_ui.mjs tests_terminal/test_recommendations_app.mjs tests_terminal/test_price_reference_ui.mjs tests_terminal/test_research_plan_ui.mjs
PT_TERMINAL_FIXTURE=/AUTHORIZED_NEW_DIRECTORY/ui EVIDENCE_CHROME=/EXISTING_PERMITTED_CHROME node tests_terminal/browser.mjs /AUTHORIZED_NEW_DIRECTORY/browser --research-plan
```

Python 최종 선택집합43개, Node43개. browser는 기존 UI20개+연구계획 현재/지난/19개미산정/정상0/429의1440·390 총10개로30개다. CDP에서 실제 asset/API를 합성 자료로 가로채고 모든 실제 시세/계좌 요청을 막는다. 최초 숫자 카드의 P125/S100/T175·2026-09-09 기준일·회사명/코드·연구시나리오 문구와 상세 원문/근거/정밀도/최초기록을 확인한다. 19개에서는 기존 추천이 유지되고 숫자 계획만 미산정이어야 한다. 모바일/데스크톱 겹침·가로넘침·전체폭 compact3/20건 탐색·필터 복귀를 직접 확인한다. Worker는 알려진 Chrome SIGABRT를 재실행하지 않았으며 시각수용을 주장하지 않는다.

## 두 기준과 최소 전환

- 바로 전 미배포101개: `baseline101/source-manifest.json`, bf647f99…
- 사용자 제공 운영96개: `baseline96/source-manifest.json`, d6b64e12… (Native 운영접근 없음)
- `patch-from-101.diff`/`rollback-to-101.diff`: 직전 후보 대비.
- `patch-from-96.diff`/`rollback-to-96.diff`: 실제 운영 기준 대비 누적.
- `CHANGED_FILES.json`: 두 기준별 path/operation/old/new hash 및 전체 후보 manifest. `source.tar.gz`는 제품 소스만 포함한다.

먼저 격리 사본에서 patch/rollback을 적용하고 전체 manifest를 대조한다. 실제 배포는 operator가 승인된 절차로 수행한다. 새 의존성/DDL/migration은 없다. 기존 SQLite analyses.payload에는 input/metadata를 유지한 채 최초 연구계획 부가 키만 추가한다. 기존 candidate/generation은 수정하지 않는다. 이전 소스는 추가JSON키를 무시하므로 데이터 삭제 없이 소스 rollback이 가능하며 실제 기존데이터 연결/백업/복원 검증은 operator 몫이다. `init`을 운영DB에 실행하거나 합성DB를 운영DB로 대체하지 않는다. 계정/인증/config/429정책/예약을 덮어쓰지 않는다.

## 실제입력·배포와 후속 범위

운영17:10/18:23KST 첫Yahoo429+11중지, 기사299개라는 사용자 제공 집계를 보존한다. US8/KR4 범위를 바꾸지 않았고9월8일 legacy US자료를 대체 입력으로 가져오지 않았다. API키 없는 검증된 독립 공급원도 아직 없다. 재시도는 소진됐으므로 즉시·반복 호출, host/session 전환, 쿨다운 해제를 하지 않는다. 정상 운영 검증은 operator의 기존 승인/쿨다운/예약 충돌 조건을 따른다.

실제 정상 입력에서 기대20완료세션과 동일한 종가·price_basis/통화·원본hash·수집/마감 근거가 있어야 숫자 계획을 만든다. 입력 부족이면 추천자격과 분리된 정확한 미산정 이유를 확인한다. 실제 추천이 발생하면 원래 P/S/T/기준일/최초계획id를 보존한다. 이후20세션 결과비교와 모의체결·비용·현금/포지션 평가 연결은 PRD의 후속 작업이며 이번에 완료되지 않았다. 실제 시장 입력·추천 공개·운영배포·투자수익의 각 결과를 별도로 기록한다.
