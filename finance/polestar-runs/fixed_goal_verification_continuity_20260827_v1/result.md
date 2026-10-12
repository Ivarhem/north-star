# 고정 Goal 검증 실패 연속성 — fail-closed 실행 결과

## 실행 계약

- 승인 proposal: `fixed_goal_verification_continuity_20260827_v1`
- 승인 fingerprint: `07eb437001a2f5d0c4fed3a9d59645b72c8a508b1bb3b8fa29efe6a76cbbdcb9`
- 현재 Goal fingerprint: `b0f238063b7048bdbd4e02b82054fdeaafa8a30d354083e9f344a37f1aa2d3de`
- 허용 쓰기: 이 `result.md` 신규 파일 1개만. `finance/north_star_status.json`과 모든 기존 파일은 읽기 전용이다.
- 금지: 네트워크·외부 서비스·금융/계정 API·자격증명·유료 quota·일정·서비스 재시작·삭제·git commit·lifecycle 상태 변경.
- 목표: 현재 정본, 기존 Goal 연속성 시도, 전이 원인과 비중복을 대조하고, 안전한 최소 변경과 정확한 역패치를 현재 범위에서 확정할 수 있을 때만 전이 수정에 진입한다.
- 완료 기준: 구현 확인과 별개로 첫 자연 적격 런타임 사건을 이전 구현 비참여 검토자가 확인해야 한다. 같은 실행의 검사·validator·문서 존재는 결과 근거가 아니다.
- 중단 기준: 현재 코드 경로·비중복·revision/fingerprint 원자 경계·정확한 역패치 중 하나라도 닫히지 않으면 부분 활성화 없이 중단한다.

## Discover — 현재 기준선과 전이 경계

정본 경로는 proposal의 축약 표기와 달리 `finance/north_star_status.json#/accountability/hourly_proposal_policy` 아래다. 현재 읽기 결과는 다음과 같다.

| 항목 | 현재 값 | 기준선 대조 |
|---|---:|---|
| `active_main_tasks` | 1 | 현재 승인 실행 자체 1건 |
| 현재 승인 실행 제외 active | 0 | 제공된 실행 전 기준선 0건과 일치 |
| `parked_main_tasks` 전체 | 7 | predecessor 1건 포함 |
| `parked_verification_failed` | 6 | 제공된 기준선 6건과 일치 |
| 현재 실행 revision | 1 | 승인 proposal과 일치 |
| 현재 실행 proposal/work-unit fingerprint | `07eb4370…dcb9` | 승인 fingerprint와 일치 |
| 현재 실행 `acts_without_outcome` | 1 | 상한 3 미만 |

정본 `history`에는 `migrated_main_task_to_fixed_goal` 1건과 이후 `parked_verification_failed` 6건이 있다. `loop_policy`도 Main Task를 `goal_until_verified_done_condition`, work unit을 `child_until_independent_owner_outcome`으로 선언한다. 그러나 여섯 parked 레코드는 모두 parent 수준 `status=parked_verification_failed`, `current_work_unit=null`이고 history에도 같은 parent ID의 parked 결과가 남아 있다. 이는 선언된 계층과 실제 persisted 결과 사이의 불일치를 보여주지만, 상태만으로 writer 함수의 현재 분기나 원자 저장 순서를 증명하지는 않는다.

기존 연속성 시도는 고정 Goal 마이그레이션과 정책 선언까지 수행했다. 이번 제안의 의미상 차이는 child verification failure 뒤 parent를 유지하는 전이 자체를 다룬다는 점이다. 다만 허용 workspace에서 구현 수준 비중복은 폐쇄되지 않았다.

현재 workspace의 실행 가능한 소스 검색에서 `finishPolestarExecution`, `evaluatePolestarTick`, `parkTask` 구현은 0건이었다. `verification_failed`, Goal/work-unit 계약과 `max_acts_without_outcome` 관련 코드는 `finance/validate_north_star_status.py`의 validator 규칙만 확인됐다. validator는 persisted 상태를 판정할 뿐 전이 writer가 아니므로, 현재 코드·상태 경로를 하나로 특정한다는 Discover 완료조건을 충족하지 못했다.

## Triage — 수정 전 고정한 gate

적격 실패는 아래를 모두 만족해야 한다. 하나라도 판정 불가면 fail closed다.

1. 유효 승인 아래 실행된 `work_unit`의 결과가 `verification_failed`다.
2. 부모 Goal의 독립 done condition은 아직 충족되지 않았다.
3. 소유자 중단, 안전 차단, Goal 전제 무효, 필수 입력 소실이 없다.
4. 같은 `resource_key`와 같은 Goal 아래에서 원인 하나만 60분 이내 로컬 가역 세부 Task로 다룰 수 있다.
5. `acts_without_outcome < 3`이다.
6. 읽은 revision과 proposal/work-unit fingerprint 및 Goal fingerprint가 저장 직전에도 모두 동일하다.

상한 또는 동결 조건은 `acts_without_outcome >= 3`, Goal 전제 무효, 회복 불가, 필수 입력 소실, 제외된 권한·접근 필요, 안전 차단, stale/동시 변경, 원인·범위 판정 불가다. 이 경우 후속 Task와 새 Goal은 각각 0건이어야 하고 `needs_owner_review` 외 자동 전이를 허용하지 않는다.

유지 대상 Goal 핵심 필드는 `goal.id`, `goal.owner_outcome`, `goal.metric`, `goal.done_condition`, `goal.fingerprint`와 parent `main_task_id`다. 적격 전이가 허용할 수 있는 변화는 실패 work unit 종료 기록 1건과 같은 parent 아래 원인 하나를 다루는 후속 work unit 최대 1건뿐이다. 새 Main Task, Goal 수정, 중복 전달, stale 상태 덮어쓰기, 안전 gate 완화는 0건으로 고정한다.

원자 저장 전제는 현재 revision `1`, proposal/work-unit fingerprint `07eb437001a2f5d0c4fed3a9d59645b72c8a508b1bb3b8fa29efe6a76cbbdcb9`, Goal fingerprint `b0f238063b7048bdbd4e02b82054fdeaafa8a30d354083e9f344a37f1aa2d3de`의 동시 일치다. 하나라도 다르면 저장하지 않고 `needs_owner_review`로 멈춰야 한다.

평가한 gate는 12개다: 승인 범위, 현재 fingerprint/revision, 현재 objective, 실행 전 동등 기준선, 실패 모집단, 의미상 비중복, 구현 수준 비중복, writer 원인 경로, 적격 판정식, 3회 상한·동결, 원자 저장 경계, 정확한 역패치·dry-run 경계. 이 중 구현 수준 비중복, writer 원인 경로, 정확한 역패치·dry-run 경계가 닫히지 않았다.

## Act — 부분 활성화 없이 중단

전이 로직은 적용하지 않았다. 이유는 두 가지가 동시에 결정적이다.

- 승인된 쓰기 범위는 이 신규 결과 파일뿐이라 전이 writer나 기존 테스트를 수정할 권한이 없다.
- 허용 workspace에는 전이 writer 구현이 없어 현재 원인 분기, revision/fingerprint compare-and-write 경계와 정확한 역패치를 직접 확인할 수 없다.

따라서 validator나 상태 파일을 전이 구현으로 오인하지 않았고, fixture·인위적 실패·자동 재시도·새 Goal·후속 Task도 만들지 않았다. 후보 승격은 0건이며 authority delta는 `none`이다.

롤백은 전이 로직이 활성화되지 않았으므로 코드·상태 역패치가 없다. 이 결과를 채택하지 않고 후속 사용을 중단하면 기존 구현과 정본은 그대로 남는다. 이 문서는 삭제나 lifecycle 보정 권한을 만들지 않는다.

## Verify — 구현 확인과 결과 근거 분리

- 대상 파일은 쓰기 전에 존재하지 않았고 대상 디렉터리와 상위 경로는 일반 디렉터리였으며 대상 디렉터리 안 심볼릭 링크는 0개였다.
- 정본 validator는 쓰기 전 `{"status":"pass","problems":[]}`였다. 이는 형식 확인일 뿐 전이 구현이나 런타임 결과 근거가 아니다.
- 전이 코드 변경 0건, lifecycle 상태 변경 0건, 외부·금융·계정·일정·서비스 작업 0건이다.
- 첫 자연 적격 사건, 전후 revision/fingerprint, 부모 Goal 유지, 실패 work unit 종료와 같은 `main_task_id`의 후속 Task는 관찰되지 않았다.
- 따라서 outcome evidence는 `false`, Goal done condition은 `false`, coverage complete는 `false`다. 완료 상태는 `continue`이며 자동 재시도나 후속 제안 권위는 없다.

## 실행 전 SHA-256

- `ECONOMIC_FREEDOM.md`: `e9a8e26790115fb8241629f8c36f5a4ff13e80764492708181979fd11314f1a8`
- `finance/NEXT_ACTION.md`: `fdb30c4b1296deb13259c8e51a2644c4140e519f92cac140fe2cd0408288692c`
- `finance/north_star_status.json`: `e81fddc2c5bab3dd30712a47fc665a9ab86b9648de53bfc510ffad4ea34016a0`
- `finance/validate_north_star_status.py`: `ccb10879aa41a41c28acb24403b4da5d9a30452bfb949bfdfcd7f8ea149248c9`
- `finance/polestar-runs/first_pass_local_outcome_evidence_20260827_v1/result.md`: `a1c079a65257a42f32ca27d8a99859c979b6b9c2b0e749f768b559235ed51b82`

## 평가

- Changed: 이 `result.md` 1개만 생성.
- Acceptance: Discover 원인 경로와 Act 최소 수정 조건 미충족으로 fail closed. 전이 활성화 없음.
- Completion: `continue`.
- Outcome evidence: `false`.
- Goal done condition: `false`.
- Coverage complete: `false`.
- Candidate count: `0`.
- Gate count: `12`.
- Authority delta: `none`.
