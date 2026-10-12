# 승인된 UI 우선 작업 기록

## pt_ui_browser_fix_20260908_01

operator의 실제 제품 브라우저 28개 중 13개 실패와 4개 지정 화면을 근거로 수정한다.
주 목적지 실제 높이 44px 이상, overview/validation/org 보조 13px 이상을 유지한다.
중복 scope는 하나의 표시/키보드 진입점으로 모으고 정상 상태의 반복 시각은 한 disclosure로
정리한다. 결과별 원래 시각과 partial/stale/failure/권한 제한은 펼치기 밖에 보존한다.
harness Runtime.evaluate 인용 오류를 제거하고 독립 문서/fixture/시장/필터 상태로
0건·이전 결과를 검사한다. 기대 0건/2개와 크기 기준을 낮추지 않는다. worker 브라우저는
재시도/우회하지 않으며 operator가 수정 후보를 다시 렌더한다. 배포 가능 판정은 그 이후다.

- 목적: 완료된 phase2 계약을 보존하고 정보 접근을 줄이지 않으면서 한국어 분석 UI를 읽기 쉽게 만든다.
- 권한/범위: `owner_chatgpt_20260908_pt_ui_readability_priority`, 동일 workspace·Native Goal, sole writer. UI_PRIORITY_BRIEF.md가 이번 UI 작업에 한해 이전 후속 제한을 갱신한다.
- 수용: UI-01~14와 18개 inventory, rich fixture, 기존 회귀, UI-only/누적 manifest와 patch.
- 경계: 운영/SSH/계좌/주문/서비스/스케줄/controller/외부 연구·모델/API 호출 금지. app/tools/configs는 phase2 bytes 보존.
- 검증: 합성 생산자 → Node DOM → 정적 loader 및 in-process HTTP/auth → 단계2 회귀 → patch 적용/역적용. 실제 브라우저 차단은 우회하지 않고 stderr와 operator harness 제공.
- 복구: UI-only reverse는 phase2 checkpoint를 복구. 누적 reverse는 원래 baseline 복구. hash drift가 있으면 operator가 별도 검토.
- 완료 구분: 구현/실행한 로컬 검사 완료와 실제 브라우저/운영 적용/자연 실행은 분리하여 기록한다. 수익 또는 투자 성과 완료를 주장하지 않는다.
