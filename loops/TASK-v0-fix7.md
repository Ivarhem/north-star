# 수정 명세 7 (L0 목표 결정 요청)

`loops/TASK-v0.md` 의 원칙은 그대로다. 아래만 고친다. 실제 `ledger.jsonl`·`state.json`·`metrics/`·`runs/`·`outbox/`, `loops/ops/`, `loops/REVIEW-*.json`, `loops/NOTES-*.md` 는 건드리지 않는다. L1 무인 완료율 집계(`unattended_completed`, `unattended_completion_rate`)는 바꾸지 않는다. git 명령은 실행하지 않는다.

배경: 베이스라인 4절은 운영 목표 2(목표 월 비노동 순현금흐름)와 3(달성 기한)을 빈칸으로 두고 L0 의 첫 결정 요청으로 올리기로 했다. 10/19 첫 주간 보고에는 이 요청이 없었다. `aggregate.json` 에 목표 항목이 없고 프롬프트에도 지시가 없기 때문이다. 같은 질문을 매주 반복하지 않게(이전 시도에서 같은 질문 29회) 보류 상태와 재질문 날짜를 둔다.

1. `loops/objective.yaml` 을 새로 만든다.
   ```yaml
   target_monthly_nonlabor_net_cashflow_krw: null
   deadline: null          # YYYY-MM-DD
   status: unset           # unset | deferred | set
   decided_at: null        # YYYY-MM-DD, status 를 바꾼 날
   revisit_after: null     # YYYY-MM-DD, deferred 일 때 다시 묻기 시작하는 날. 기본값은 decided_at + 28일
   source: "베이스라인 4절"
   ```
   파일 맨 위 주석에 각 필드 뜻과 "사람(또는 원격 세션)이 사용자 결정을 받아 고친다. 실행기는 읽기만 한다" 를 적는다. `revisit_after` 기본값 28일은 `loops/L0-weekly-review/spec.yaml` 의 `knobs.objective_revisit_days: 28`(초기값)에 둔다.

2. `loops/L0-weekly-review/aggregate.py`: `loops/objective.yaml` 이 있으면 `result['objective']` 에 넣는다. 원래 필드에 더해 결정적으로 계산한 `decision_due`(bool)와 `decision_due_reason` 을 넣는다. 판단을 모델에 맡기지 않는다.
   - 규칙:
   - `status: set` 이고 두 필드가 모두 채워짐 → `decision_due: false`, reason `set`.
   - `status: set` 인데 필드 중 null 이 있음 → `decision_due: true`, reason `set_incomplete`.
   - `status: unset` → `decision_due: true`, reason `unset`.
   - `status: deferred` 이고 `revisit_after` 가 있음 → 집계 기준 날짜(asof 의 KST 날짜)가 `revisit_after` 이상이면 `true`(reason `revisit_due`), 미만이면 `false`(reason `deferred_until_<날짜>`).
   - `status: deferred` 인데 `revisit_after` 가 없음 → `decided_at` + `knobs.objective_revisit_days` 로 계산해서 같은 규칙. `decided_at` 도 없으면 `true`, reason `deferred_without_date`.
   - 파일이 없음 → `result['objective'] = None`. 형식이 틀림(알 수 없는 status, 날짜 형식 오류, YAML 오류) → `result['objective'] = {'error': '<코드>'}` 이고 `decision_due: true`, reason `invalid_objective`. 예외로 aggregate 를 죽이지 않는다.

3. `loops/L0-weekly-review/prompts/propose.md` 에 규칙을 추가한다.
   - `aggregate.json` 의 `objective.decision_due` 가 true 면 목표 결정을 `## 결정 요청 1` 로 둔다. false 면 목표 결정 요청을 만들지 않는다. 이 판단을 스스로 다시 하지 않는다.
   - 목표 결정 요청의 선택지는 수치를 지어 넣지 않고 정하는 방식으로 제시한다: (1) 직접 입력(금액과 기한을 사용자가 적음), (2) 월 재무 점검 후 결정, (3) 보류. 추천은 근거와 함께 하나만. 각 선택의 결과에 "보류나 재무 점검 후 결정을 고르면 <revisit 기본 일수>일 뒤까지 다시 묻지 않는다" 를 넣는다(일수는 `spec` 의 knobs 값을 쓴다).
   - `decision_due_reason` 이 `invalid_objective` 면 결정 요청 대신 "목표 파일 형식 오류, 확인 필요" 로 쓴다.

4. 테스트(`loops/test_v0.py`): aggregate.json 에 objective 가 들어감. 위 2번 규칙 각각(unset, set 완비, set 불완전, deferred 이고 revisit 전, deferred 이고 revisit 당일, revisit 없이 decided_at 만 있음, 파일 없음, 형식 오류). 프롬프트에 목표 규칙 문구가 들어 있는지 1개.

테스트 전부 통과, compileall(확장자 없는 실행 파일 포함). 최종 답에 바뀐 파일과 통과 수, 명세와 다르게 한 점을 적는다.
