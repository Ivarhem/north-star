# Task Spec: Daily two-axis action routing

Date: 2026-08-09
Status: Complete

## Goal

완료된 현금흐름 분류를 되살리지 않으면서, 다음 30일에 검증할 경제적 선택의 우선순위를 소유자가 10분 안에 정하도록 `daily_action` 트랙에 현황 파악 행동 하나만 연다.

## Context

- Current behavior: 현금흐름 분류는 승인된 추정치로 닫혔고 열린 accountability action은 없지만, 다음 검증 우선순위에 대한 소유자 의향은 확인되지 않았다.
- Desired behavior: 두 제안 축을 평가하되 현황 파악 행동 하나만 열고, 대출·노이즈 버킷·수입화 도메인 트랙은 재개하지 않는다.
- Relevant systems: `finance/north_star_status.json`, North Star validator, daily accountability contract.

## Constraints

- Preserve: aggregate/local only, one open action, owner decision authority, parked-track resume gates, scheduler-owned nudge counters.
- Avoid: 대출 확인 반복, raw finance rows·계정 식별자 요청, 새 개선 후보나 금전 성과 주장, 외부 전송.
- Assumptions: 2026-08-09 KST 상태가 신뢰 가능하고 오늘 action delivery가 아직 기록되지 않았다.

## Acceptance Criteria

- [x] `accountability.active_action`에 고유 ID의 `current_state` 행동 하나만 열리고 `track`은 `daily_action`이다.
- [x] 행동은 2026-08-09에 생성·기한 설정되며 nudge/deferral은 0이고, fresh gap과 바뀔 결정을 명시한다.
- [x] `daily_policy.last_proposed_on`은 2026-08-09이고 기존 도메인 트랙·개선 후보는 바뀌지 않는다.
- [x] 개선 축은 동결 baseline과 후속 관찰 경로 부재로 `intentional_empty` 처리된다.
- [x] JSON 구문, North Star validator, status contract test가 모두 통과한다.

## Plan

- 변경 전 상태와 적격성 게이트를 검증한다.
- status JSON의 오늘 제안일과 sole active action만 좁게 갱신한다.
- 저장 후 validator와 계약 테스트로 검증하고 실패 시 역패치한다.

## Verification

- `python3 finance/validate_north_star_status.py`
- `bash finance/test_north_star_status.sh`
- action 날짜·트랙·카운터·고유성 및 parked-track 불변성 직접 검사

## Rollback

`finance/north_star_status.json`의 `last_proposed_on`과 `active_action`을 변경 전 값으로 되돌리고 스펙을 실패 상태로 기록한다.

## Evaluation

- Changed: 오늘자 `current_state` 행동과 `last_proposed_on`만 operating status에 기록했다.
- Verified: North Star validator, contract test, 단일 open action·고유 ID·카운터·parked-track 불변 invariant가 통과했다.
- Acceptance: 모든 기준 통과.
- Remaining risk: 소유자가 우선순위를 답하기 전에는 후속 도메인 트랙을 열 수 없으며, 금전 성과 변화는 아직 없다.
