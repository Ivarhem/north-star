# CR010 binding-01 인계

신규 계획의 관찰 시작만 보완했다. `trading_day > basis_trading_day` AND `session_close_at > not_before_at`, `not_before_at = generated_at`이다. 같은 시각 마감도 제외하며 두 조건을 만족하는 처음20세션이다. 평가 엔진은 구현하지 않았다. 기존 계획은 소급 수정하지 않는다.

## 고정본과 재사용한 검증

`final-candidate/source`와 `source-manifest.json`이 이번 후보다. `CHANGED_FILES.json`은 직전107/운영96 대비 정확한 old/new 해시와 누적 변경을 담는다. 기존107 원본·archive·검사는 덮어쓰지 않았다. 이전107의 operator Python/Node 및 실제 Chrome30 통과는 이번 요청에 제공된 사실로 기록했다. Native는 backup이나 운영 데이터를 새로 읽지 않았다. 이번 Python10·Node4 결과는 `validation-results.json`과 원래 로그에 분리했다.

이번 소스 변경은 연구계획 시작 계약, 첫 저장, 상세 설명 및 해당 검사/문서다. 추천 선정·P/S/T 공식·가격/정책/TTL/429·주문/회계·query/auth·schema·초기화는 기준107과 같다. 실제 Chrome/시각수용 전 `release_ready=false`다.

## 설치·외부 요청 없는 합성 재검증

고정 후보 `source`에서 실행한다. `python`/`node`는 operator가 이미 검증한 runtime을 사용한다. `PT_BINDING_QA`는 허용된 새 합성 폴더로 지정하고 기존 증거 폴더를 덮어쓰지 않는다.

```sh
PYTHONDONTWRITEBYTECODE=1 python -B -m unittest tests_terminal.test_research_price_plan -v
PYTHONDONTWRITEBYTECODE=1 python -B -m tests_terminal.build_research_plan_fixture "$PT_BINDING_QA/generated"
node tests_terminal/ui_recommendations_fixture.mjs "$PT_BINDING_QA/generated" "$PT_BINDING_QA/ui"
PT_TERMINAL_FIXTURE="$PT_BINDING_QA/ui" node --test tests_terminal/test_research_plan_ui.mjs
node --check tests_terminal/browser.mjs
PT_TERMINAL_FIXTURE="$PT_BINDING_QA/ui" EVIDENCE_CHROME="$PT_EXISTING_CHROME" node tests_terminal/browser.mjs "$PT_BINDING_QA/browser" --research-plan
```

Chrome 명령은 기존30case를 유지하며 현재/지난 계획 상세에서 최초 기록 이후·동시 마감 제외·하한 표시를 추가 확인한다. 1440/390px 가격카드, 상세/복귀, 날짜/시각 구분과 긴 설명의 읽기/넘침을 육안 확인한다. worker는 알려진 SIGABRT 때문에 브라우저를 실행/설치/우회하지 않았다. `rendered/*.html`은 실제 renderer의 정적 출력이며 Chrome geometry 검증을 대신하지 않는다.

수정 전 누락 재현은 `reproduce-before.py`와 `before-reproduction.log`에 보존한다. 신규 regression을 원래107 런타임에만 적용하면 `not_before_at` 부재로 실패한다. 합성 DB만 사용한다.

## 적용·되돌리기 경계

운영자는 실제 source manifest를 먼저 대조하고 자신이 보유한 승인 범위에서 적용한다. `patch-from-107.diff`는 직전 검토본 전용, `patch-from-96.diff`는 운영96 누적 전용이다. 각각 `rollback-to-107.diff`, `rollback-to-96.diff`와 짝을 이룬다. `patch -E -p1` 정방향/역방향을 격리 사본에서 전체 해시로 검증했다. 맞지 않는 기준에 강제로 적용하지 않는다. archive에는 source만 포함한다.

DDL/migration이 없다. rollback도 DB나 이미 저장한 계획을 삭제/변환하지 않는다. 예전 코드의 상세 문구는 새 경계를 설명하지 못하므로 코드 rollback을 관찰 기준 변경이나 평가 권한으로 해석하면 안 된다. 기존 계획에는 하한을 소급 채우지 않으며 미래 평가 구현 시 경계 미기록 계획의 명시적 처리 계약이 필요하다.

## 남은 운영 상태

사용자 제공 관측상 Yahoo429·실추천생성0이 남아 있다. 이번 코드 검증은 실제 입력 복구가 아니다. 실제 추천 생성/운영 배포/후속20세션 평가/투자성과를 확인하지 않았다. 새로운 재시도·쿨다운 해제·호스트 교체·외부 호출·계좌·주문·예약 변경을 하지 않았다. Native Goal은 로컬 구현 인계까지만 완료한다.
