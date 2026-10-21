# 수정 명세 10 (첫 목표: 석 달 연속 월 순현금흐름 0 이상)

`loops/TASK-v0.md` 의 원칙은 그대로다. 실제 `ledger.jsonl`·`state.json`·`metrics/`·`runs/`·`outbox/`, `loops/inbox/` 의 기존 파일, `loops/ops/`, `loops/REVIEW-*.json`, `loops/NOTES-*.md`, `finance/` 는 건드리지 않는다. git 명령은 실행하지 않는다.

사용자 결정: `loops/inbox/20261021-first-objective.json`. 기존 `objective.yaml` 은 "목표 금액·기한" 구조라 1단계 목표(비율·연속 조건)를 담지 못한다. 구조를 바꾼다.

## 1. `loops/objective.yaml` 새 구조

```yaml
status: set                 # unset | deferred | set
decided_at: 2026-10-21
revisit_after: null
source: "loops/inbox/20261021-first-objective.json"
long_term_direction: "노동소득 없는 월 USD 10,000 (ECONOMIC_FREEDOM.md). 금액·기한 미정"
stage1:
  metric: monthly_net_cashflow_krw     # 그달 수입 - 그달 지출(대출 상환 포함), 이체 전
  baseline:
    mean_krw: -842588
    median_krw: -905217
    surplus_months: 2
    months: 11
    through: 2026-07-29
    source: "조언 스레드, 맥북 north-star/finance 기준"
  target:
    threshold_krw: 0          # net >= threshold
    consecutive_months: 3
  window: {from: 2026-11, to: 2027-01}
  input: loops/inputs/monthly-cashflow.jsonl
auxiliary: [monthly_income_krw, loan_balance_krw]   # 목표값 없음, 관측만
```
기존 `target_monthly_nonlabor_net_cashflow_krw`, `deadline` 키는 지운다. 맨 위 주석을 새 구조 설명으로 바꾼다(필드 뜻, 사람이나 원격 세션이 사용자 결정을 받아 고치고 실행기는 읽기만 함).

## 2. 월 입력 `loops/inputs/monthly-cashflow.jsonl`

- 빈 파일로 만든다. `loops/inputs/README.md`(5줄 이내)에 한 줄 형식을 적는다: `{"month": "YYYY-MM", "income_krw": int, "expense_krw": int, "loan_repayment_krw": int, "loan_balance_krw": int|null, "unit_input": "만원", "recorded_at": ISO8601, "source": "..."}`. `expense_krw` 는 대출 상환을 포함한 지출 합계. 원 단위 정수로 저장(사용자는 만 원 단위로 줌). 같은 달 줄이 다시 오면 나중 줄이 이긴다(정정). 원자료가 아니라 월 합계만 둔다.
- `bin/polestar-publish` 의 게시 경로에 `loops/inputs` 를 추가한다.

## 3. `aggregate.py` 의 `objective`

- 검증: `status` 와 날짜 필드(`decided_at`, `revisit_after`)는 지금 규칙 유지. 알려진 최상위 키는 `status, decided_at, revisit_after, source, long_term_direction, stage1, auxiliary`. `status: set` 이면 `stage1` 이 필수이고, `stage1.metric` 은 `monthly_net_cashflow_krw`, `target.threshold_krw` 는 int(bool 제외), `target.consecutive_months` 는 1 이상 int, `window.from`/`to` 는 `YYYY-MM` 이고 from <= to, `input` 은 `loops/` 아래 상대 경로. 틀리면 지금처럼 `invalid_objective`.
- `decision_due` 규칙: `set` 이고 `stage1` 이 유효하면 false(reason `set`). `unset`, `deferred` 는 지금 규칙 그대로. (이제 `set_incomplete` 는 "set 인데 stage1 없음" 에 쓴다.)
- 진행 계산(결정적): `stage1.input` 파일을 읽어 월별 마지막 줄을 쓴다. 줄 형식이 틀리면 그 줄은 무시하고 `input_errors` 에 줄 번호를 넣는다. 창 안 각 월에 대해 `net_krw = income_krw - expense_krw`. 결과 `progress`:
  - `months`: 창 안 월 목록 `[{month, net_krw|null, meets|null}]`(입력 없으면 null)
  - `consecutive_met`: 창 시작부터 끊기지 않고 기준을 넘은 달 수
  - `state`: `awaiting_input`(창 안 입력이 하나도 없음), `on_track`(지금까지 입력된 달이 전부 기준 이상이고 아직 창이 안 끝남 또는 마지막 달 입력 전), `missed`(창 안에 기준 미만 달이 하나라도 있음), `achieved`(창의 모든 달 입력, 전부 기준 이상, consecutive_met >= consecutive_months), `input_overdue`(asof 의 KST 날짜가 어떤 창 안 월의 다음 달 `knobs.monthly_input_grace_days`(초기값 10)일을 지났는데 그 월 입력이 없음. 다른 상태보다 이것을 함께 표시: `overdue_months` 목록)
  - 평가 판정은 기록만 하고 다른 행동은 하지 않는다.
  - 보조 관측: 창과 무관하게 최근 3개월의 `income_krw`, `loan_balance_krw` 를 `auxiliary` 로 넣는다.
- 결과를 `aggregate.json` 의 `objective` 에 넣는다(원래 필드 + `decision_due`, `decision_due_reason`, `revisit_days`, `progress`).

## 4. `propose.md`

- `decision_due` 가 false 이고 `progress` 가 있으면 보고서 "목표 지표 변화" 절에 1단계 목표 진행을 적는다: 기준치, 창 안 월별 순현금흐름, 연속 달성 수, 상태. 입력이 없으면 "입력 대기(첫 입력 12월 초 예정)" 처럼 상태만 쓰고 수치를 만들지 않는다.
- `progress.state` 가 `input_overdue` 면 결정 요청이 아니라 알림 문장 한 줄로 쓴다("<월> 월 숫자 입력이 없음"). 같은 내용을 결정 요청으로 만들지 않는다.
- 모의운용 성과를 목표 진행으로 쓰지 않는다.

## 5. 테스트

새 구조 검증(정상, stage1 누락, metric 틀림, window 역순, threshold bool), decision_due false(set), 진행 계산(입력 없음 awaiting_input, 11월만 + 이상 on_track, 한 달 미만 missed, 세 달 모두 이상 achieved, 같은 달 정정 줄은 나중 줄, 형식 틀린 줄 무시와 input_errors, 12월 11일 KST 에 11월 입력 없음 input_overdue), publish 경로에 loops/inputs 포함, L0 `--no-models` 통합 실행에서 실제 `loops/objective.yaml` 로 decision_due false. 기존 objective 테스트는 새 구조에 맞게 고친다.

테스트 전부 통과, compileall(확장자 없는 실행 파일 포함). 최종 답에 바뀐 파일과 통과 수, 명세와 다르게 한 점을 적는다.

## 추가 수정 (AGY 검토, disagree)

1. `progress.state` 는 목표 상태만 나타낸다: `awaiting_input` / `on_track` / `missed` / `achieved`. 판정 순서는 `missed`(창 안에 기준 미만 달이 하나라도 있음) → `achieved` → `awaiting_input` → `on_track`. 입력 지연은 state 를 덮어쓰지 않고 `overdue_months`(목록)와 `input_overdue`(bool)로 따로 표시한다. 명세 3절의 "다른 상태보다 이것을 함께 표시" 는 병기라는 뜻이다.
2. `missed` 가 되면 그 창의 달성은 더 이상 가능하지 않다는 뜻으로 `final: true` 를 둔다. `achieved` 도 `final: true`. 나머지는 false.
3. `propose.md`: 목표 상태(state)와 입력 지연 알림(input_overdue)을 둘 다 적는다. missed 면 어느 달이 기준 미만이었는지 적는다. 입력 지연은 결정 요청이 아니라 알림 한 줄.
4. 테스트: `overdue_overrides_missed` 테스트를 "missed 와 input_overdue 병기" 로 고친다. 새 프롬프트 규칙(`objective.progress`, `input_overdue` 알림, 결정 요청 금지, 모의운용 성과 배제) 문구를 확인하는 테스트를 추가한다.
