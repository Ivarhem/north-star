# 행위 산정·상한 처분 소유자 결정 카드

## 동결 실행 계약

- child id: `ops_change_packet_owner_cap_decision_card_20260905_v1`
- child fingerprint / execution_key: `197ce9f7b3005385821985878538e8c325691e8ac3a029599bfb6bf0dffbf4ed`
- artifact: `finance/polestar-runs/ops_change_packet_owner_cap_decision_card_20260905_v1/result.md`
- parent main task: `ops_change_packet_paid_signal_20260902_v1`
- parent Goal fingerprint: `70c6e549b7637ff9e240215f13e98fa15e12a7c79f7faf5fc97e04df5e0a5eab`
- resource key: `north-star:micro-product:ops-change-packet-paid-signal:v1`
- controller policy: `approved_goal_local_reversible_v1`
- authority: 이 신규 파일 한 건 생성만 허용
- authority delta: `none`
- terminal disposition: `awaiting_owner_direction`
- completion: `continue`
- outcome evidence: `false`
- parent Goal complete: `false`

읽기 전용 대조에서 `finance/north_star_status.json#/accountability/hourly_proposal_policy/executing_action`의 id, fingerprint, execution_key, artifact_relpath와 승인 정책이 위 동결값에 정확히 대응했다. 이 카드는 선택, 상한 소비, 카운터 변경, 상태 전이, 외부 실행 또는 부모 Goal 변경을 수행하거나 승인하지 않는다.

## Discover — 공급 자료와 현재성 한계

공급된 `[CONTROLLER_MODE]` 텍스트와 동결 제안은 `loop_iteration=11`, `current_work_unit=null`, `acts_without_outcome=2`, 독립 판정된 `explicit_payment_consideration` 영수증 0건을 주장한다. 이 값들은 공급 스냅샷 값으로만 기록하며, 해당 `[CONTROLLER_MODE]` 객체와 `finance/north_star_status.compact.json`은 이번 실행에서 파일로 검증되지 않았다. 실제로 지정된 compact 파일은 존재하지 않는다.

현재 정본을 읽기 전용으로 대조한 시점에는 같은 Goal이 `loop_iteration=12`, `acts_without_outcome=3`이고 `current_work_unit`은 이 child의 `executing` 기록이다. 이는 공급 스냅샷과 실행 중 정본의 시점이 다르다는 관찰이며, 이번 파일 생성이 세 번째 행위라는 인과나 올바른 회계 규칙을 증명하지 않는다.

부모 Goal 핵심 계약은 현재 정본과 동결 제안에서 다음과 같이 유지된다.

- id: `ops_change_packet_paid_signal_20260902_v1`
- Goal fingerprint: `70c6e549b7637ff9e240215f13e98fa15e12a7c79f7faf5fc97e04df5e0a5eab`
- resource key: `north-star:micro-product:ops-change-packet-paid-signal:v1`
- owner outcome: 동결된 가격 제안에서 가격 명시 구매고려 신호 1건 확보
- metric: 정확한 외부 실행 승인부터 첫 적격 신호까지의 경과시간과 독립 판정된 영수증 1건
- done condition: 정확한 별도 실행 승인 후 336시간 안에 동결 experiment와 일치하는 `explicit_payment_consideration` 1건을 `source`, `observed_at`, `evidence_ref`, 독립 판정으로 확인

## Triage — 결정 필수 항목 7개

분류값은 `확인`, `미확인`, `불일치`만 사용한다. `확인`은 표시한 근거 범위에 한정되며 부모 Goal 결과를 뜻하지 않는다.

| # | 결정 항목 | 공급값 / 현재 관찰 | 분류 | evidence_ref |
|---:|---|---|---|---|
| 1 | 현재 Goal fingerprint | 공급값과 현재 정본 Goal 객체가 모두 `70c6e...a5eab` | `확인` | `[CONTROLLER_MODE]#/goal`; `finance/north_star_status.json#/accountability/hourly_proposal_policy/active_main_tasks/0/goal/fingerprint` |
| 2 | `current_work_unit` | 공급값 `null`; 현재 정본은 이 child `executing` | `불일치` | `[CONTROLLER_MODE]#/current_work_unit`; `finance/north_star_status.json#/accountability/hourly_proposal_policy/active_main_tasks/0/current_work_unit` |
| 3 | `acts_without_outcome` | 공급값 `2`; 현재 정본은 `3` | `불일치` | `[CONTROLLER_MODE]#/acts_without_outcome`; `finance/north_star_status.json#/accountability/hourly_proposal_policy/active_main_tasks/0/acts_without_outcome` |
| 4 | 적격 신호 영수증 | 공급값 `0건`; 현재 정본의 `outcome_receipts`와 `signal_receipts`는 명시 영수증 배열을 제공하지 않음 | `미확인` | `[CONTROLLER_MODE]#/work_unit_history`; `[CONTROLLER_MODE]#/checkpoints`; `finance/north_star_status.json#/accountability/hourly_proposal_policy/active_main_tasks/0` |
| 5 | 행위 산정 정의 | 이 `result.md` 생성의 포함·제외 규칙과 소급 적용 규칙이 없음 | `미확인` | `FROZEN_PROPOSAL#/main_task_contract/this_work_unit_counts_as_act`; `FROZEN_PROPOSAL#/main_task_contract/post_creation_acts_without_outcome` |
| 6 | 명시적 `cap_decision` | 정확한 선택값·source·observed_at·Goal fingerprint·권위 범위를 묶은 소유자 영수증이 공급되지 않음 | `미확인` | `FROZEN_PROPOSAL#/observation`; `finance/north_star_status.json#/accountability/hourly_proposal_policy/history` |
| 7 | 정본 전이 권위 | 이번 권위는 새 파일 생성뿐이며 cap/reset/repair/lifecycle 전이 권위는 없음 | `미확인` | `FROZEN_PROPOSAL#/safety/current_authority`; `finance/north_star_status.json#/accountability/hourly_proposal_policy/executing_action/main_task_contract/authority` |

- 분류 합계: `확인 1`, `미확인 4`, `불일치 2`
- 공급된 acts_without_outcome: `2` — 공급값일 뿐 현재 정본값으로 승격하지 않음
- 공급된 적격 신호 영수증: `0건` — 공급값일 뿐 독립 결과 증거로 승격하지 않음
- 이번 `result.md`의 상한 소비 여부: `미확인`
- 명시적 owner cap decision: `미확인`
- 자동 상태 전이 주장: `0건`

## Triage — 이전 두 종결 시도와 의미상 증분

| 비교 대상 | 목적 | 입력 | 결론 / 산출물 | 이번 카드와의 관계 |
|---|---|---|---|---|
| `ops_change_packet_terminal_hold_reconciliation_20260904_v1` | 상한 회계 불일치를 소유자 결정 초안으로 고정 | 당시 정본의 9개 work unit/checkpoint, 세 재개 영수증, 누락된 compact 파일 | 세 선택지를 설명했으나 회계 원인 미확인, 독립 검토 미수행, `continue` | 선택지 자체는 중복된다. 이번 증분은 공급 스냅샷과 현재 정본의 7개 필드를 `확인/미확인/불일치`로 고정하고 각 선택지의 현재 충족 상태를 한 카드에서 판정하는 것이다. |
| `ops_change_packet_terminal_hold_disposition_20260904_v1` | 최소 소유자 입력으로 상한 보류 처분을 끝낼 수 있게 준비 | 필수 `finance/north_star_status.compact.json` | compact 파일 부재로 쓰기 전 중단, `verification_failed/observe`; `result.md` 없음 | 이전 시도에는 결정 카드 산출물이 없다. 이번 카드는 부재를 제한으로 명시하고 공급값을 현재 정본으로 오인하지 않는 범위에서만 결정 입력을 정리한다. |

의미상 중복 판정 1건: `incremental_non_duplicate_with_overlap`. 세 선택지 명칭과 일반 경계는 첫 산출물과 겹치지만, 이번 카드의 결정 지원 출력은 7개 공급 근거 대응, 공급값과 실행 시점 정본의 불일치, 선택지별 현재 충족 상태를 함께 고정한다. 이 증분은 cap 결정, reset, repair, 상태 전이 또는 외부 실행을 만들지 않는다.

## Act — 소유자 선택 카드

아래 세 선택지는 상호 배타적이며 모두 현재 `미충족`이다. 이 파일에는 선택값을 기입하지 않으며 어떤 선택도 자동 적용하지 않는다.

### 공통 최소 결정 영수증

```text
cap_decision: <KEEP_HOLD | RESET_WITH_REVIEWER | ACCOUNTING_REPAIR_ONLY 중 정확히 하나>
authorizer_role: <인증된 소유자 역할>
source: <인증된 소유자 결정 출처>
observed_at: <ISO-8601>
goal_fingerprint: 70c6e549b7637ff9e240215f13e98fa15e12a7c79f7faf5fc97e04df5e0a5eab
decision_scope_fingerprint: 197ce9f7b3005385821985878538e8c325691e8ac3a029599bfb6bf0dffbf4ed
authority_scope: <선택 해석 범위; 실제 정본 쓰기 권위와 구분>
```

### 선택지 대응 3/3

| 선택지 | 정확한 효과 | 필수 입력 | 현재 충족 상태 | 금지 범위 |
|---|---|---|---|---|
| `KEEP_HOLD` | 새 실행 허용 없이 `awaiting_owner_direction`을 유지하라는 소유자 방향을 기록할 후속 근거가 된다. 이 선택만으로 정본 상태는 바뀌지 않는다. | 공통 영수증 7개 필드, `reason`; 정본에 반영하려면 별도 lifecycle 쓰기 승인과 적용 근거 | `미충족` — 정확한 결정 영수증과 전이 권위 없음 | 카운터 수정, reset/repair, child 생성, 자동 재시도, 후보 교체, 외부 제시·연락, Goal·가격·신호 정의·3회/336시간 상한 변경 |
| `RESET_WITH_REVIEWER` | 사전 정의된 로컬 act 계수 reset과 독립 검토를 묶은 후속 승인 검토 대상이 된다. 선택만으로 reset하거나 검토자를 지정하지 않는다. | 공통 영수증, `act_definition`, `reset_from`, `reset_to`, `allowed_local_acts`(최대 3), `reviewer_id`, `independence_basis`, `conflict_check`, `minimum_access_scope`, `expires_at`; 별도 정본 전이 승인 | `미충족` — 행위 정의, 정확한 reset 값, 독립 검토자, 만료, 전이 권위 없음 | 검토자 없는 reset, 정의 없는 소급 재분류, 외부 실행 전용, 자동 재시도·후보 교체, Goal·가격·신호 정의·3회/336시간 상한 변경 |
| `ACCOUNTING_REPAIR_ONLY` | 특정 로컬 회계 필드의 증거 기반 정정만 후속 승인 검토 대상으로 한정한다. 새 act allowance나 hold 해제는 포함하지 않는다. | 공통 영수증, `field_path`, `observed_value`, `proposed_value`, `derivation_rule`, 포함·제외 receipt 목록, `repair_evidence_ref`, `reviewer_id`, `independence_basis`, `conflict_check`, `expires_at`; 별도 정본 쓰기 승인 | `미충족` — 정정 대상·유도 규칙·영수증 집합·검토자·전이 권위 없음 | 추정값 채움, 과거 영수증 수정·삭제, reset/새 allowance/hold 확정, 외부 실행, 자동 재시도·후보 교체, Goal·가격·신호 정의·상한 변경 |

공통 금지 경계: 이 카드는 선택지 적용, 기존 파일 수정, 정본 상태·카운터·lifecycle 편집, 외부 연락·게시·제안, 금융·계정·자격증명·유료 quota 접근, 일정·서비스·git·삭제 작업을 승인하지 않는다. 후속 효과에는 정확한 별도 승인이 필요하다.

## Verify — 독립 대조 대상과 완료 경계

독립 관찰자는 작성에 참여하지 않고 이 파일과 동일한 공급 자료를 읽기 전용으로 대조한다. 통과 조건은 다음과 같다.

1. 필수 결정 항목 7개가 각각 근거와 `확인/미확인/불일치` 분류를 가진다.
2. `KEEP_HOLD`, `RESET_WITH_REVIEWER`, `ACCOUNTING_REPAIR_ONLY`의 효과·필수 입력·현재 상태·금지 범위가 `3/3` 대응한다.
3. 이전 조정 산출물과의 겹침 및 이번 증분, 이전 처분 산출물 부재가 모두 명시된다.
4. 이 파일 생성의 상한 소비 여부는 `미확인`이다.
5. 미지원 자동 전이·reset·repair·외부 실행 주장은 `0건`이다.
6. 산출물은 이 신규 파일 `1개`, 다른 경로 쓰기 `0건`, 외부 효과 `0건`이어야 한다.

같은 실행의 파일 존재·형식·해시 확인은 구현 검증일 뿐 수요나 부모 Goal outcome evidence가 아니다. 부모 Goal 완료에는 별도 외부 실행 승인 후 동결 experiment와 일치하는 적격 `explicit_payment_consideration` 영수증 1건 및 독립 판정이 필요하다. 그 근거는 이번 범위에 없으므로 `outcome_evidence=false`, `parent_goal_complete=false`, `completion=continue`, `coverage_complete=false`, `subtasks=[]`를 유지한다.

## 롤백 경계

롤백은 이 카드를 후속 결정에 사용하지 않고 미채택 상태로 두는 것이다. 삭제·수정·폐기 표시는 이번 권위에 없으므로 수행하지 않는다. 기존 Goal, 정본 상태, 카운터, 영수증과 이력은 그대로 둔다.
