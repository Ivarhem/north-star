# Task Spec: Decision-first monitor UI

Date: 2026-08-04
Status: Complete

## Goal

추천 화면은 실행 권한·관찰 이유·매수 불가 사유를 먼저 보여주고, 조직 화면은 시스템/권한/성과/작업 상태와 우선 병목을 먼저 보여준다. 상세 증거와 감사 가능성은 유지하되 기본 화면의 정보 나열과 실행 오해를 줄인다.

## Context

- Current behavior: research-watch 카드도 점수 분해, 위원회, 가격 계획이 기본 노출되고 조직 화면은 네 가지 상태 축과 topology/평가/queue가 혼재한다.
- Desired behavior: decision-first recommendation cards and exception-first organization status.
- Relevant systems: compact recommendation API, `monitor.js`, desktop/mobile monitor HTML, component CSS, static UI contract checker.

## Constraints

- Preserve: paper/research-only, broker order authority 없음, `trade_eligible === true`만 paper decision 후보, 원시 증거 2클릭 이내 접근, HTML escaping, KIS read-only 경계.
- Avoid: 주문/전략 threshold 변경, 외부 evidence를 지시로 취급, 30개 동일 fund 결함의 개별 경보 나열, 새로운 대형 CSS override.
- Assumptions: 조직 4축은 여러 compact payload를 합성하는 client view model이 적합하고, 추천 의미 계약은 server-side `decision_brief`로 고정한다.

## Acceptance Criteria

- [x] 추천 첫 화면에 닫을 수 없는 fail-safe 권한 배너가 있고 데이터 미수신도 `주문 권한 없음`으로 표시한다.
- [x] research-watch 기본 카드가 권한, 관찰 이유, 주 차단 사유, 최대 3개 사실, 판단 변화 조건, freshness만 표시하며 본문은 최대 2문장이다.
- [x] research-watch 기본 카드에는 score breakdown, evidence matrix, 가격 계획이 없고 상세는 thesis/validation/risk/provenance 네 그룹이다.
- [x] 가격 시나리오는 paper 분석용 가정으로만 표시하며, entry/stop이 유효 숫자이고 `stop < entry`일 때만 레벨을 노출한다. 그 외에는 비정상 레벨 경고와 이유를 표시한다.
- [x] 조직 첫 화면에 runtime, decision authority, outcome quality, work queue 네 축과 중복 제거된 우선 병목/조치가 보이고 topology/원시 진단은 접힌 diagnostics 안에 있다.
- [x] action과 watch finding이 서로 다른 섹션/라벨로 표시된다.
- [x] desktop/mobile HTML은 동일하고 새 자산 토큰을 공유한다.
- [x] 정적 계약이 카드 팩트 수, 권한 경계, 가격 일관성, 조직 IA, HTML parity를 검증한다.
- [ ] 360px 실제 overflow와 시각 계층은 브라우저가 제공될 때 검증한다. 제공되지 않으면 미검증으로 명시한다.

## Plan

- compact recommendation view model과 조직 client view model을 추가한다.
- 추천/조직 HTML과 renderer를 새 IA로 교체하고 기존 상세 evidence를 재그룹한다.
- 구형 기본 score/evidence CSS 블록을 새 컴포넌트 규칙으로 교체하고 overflow guard를 확장한다.
- 계약/문법/관련 테스트를 갱신하고 production 백업 후 배포·health check한다.

## Verification

- `python3 scripts/check_monitor_ui_contract.py`
- `python3 -m py_compile app/main.py tools/agents/lib/pipeline_context_contracts.py`
- `node --check static/monitor.js`
- `cmp static/monitor.html static/monitor-mobile-live.html`
- 관련 pytest 및 `git diff --check`
- production compact API/health/source inspection; browser available 시 360/390/768/1440 screenshot and overflow checks.

## Rollback

배포 전 production scoped-file 백업을 만들고, 이상 시 해당 파일만 복원한 뒤 서비스가 필요한 변경이면 재시작한다. 데이터/주문/전략 상태는 변경하지 않는다.

## Evaluation

- Changed: server `decision_brief`/global `decision_state`, four-axis `org_brief` endpoint, decision-first recommendation cards, exception-first organization panel, isolated component CSS, synced desktop/mobile HTML, updated contract and focused tests.
- Verified: local/production Python and JavaScript syntax, UI contract, HTML parity, focused unit/fixture tests, production service restart/health/static assets, live artifacts (0 paper candidates, 13 research-watch, 0 authority leaks, 11 invalid price scenarios suppressed; runtime healthy/outcome negative/manual review 1).
- Acceptance: all machine-verifiable criteria pass. Browser screenshot/actual 360px overflow remains unverified because the in-app browser control was unavailable in this session.
- Remaining risk: visual hierarchy and line wrapping need one real-browser pass; raw legacy evidence blocks remain available in the detail drawer and were not structurally rewritten in this scope.
