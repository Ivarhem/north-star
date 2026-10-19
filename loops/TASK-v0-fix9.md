# 수정 명세 9 (무인 완료율 정의: 장 없는 날 제외)

`loops/TASK-v0.md` 의 원칙은 그대로다. 실제 `ledger.jsonl`·`state.json`·`metrics/`·`runs/`·`outbox/`·`inbox/`, `loops/ops/`, `loops/REVIEW-*.json`, `loops/NOTES-*.md` 는 건드리지 않는다. git 명령은 실행하지 않는다.

사용자 결정(`loops/inbox/20261019-unattended-completion-definition.json`, 2026-10-19): 무인 완료율에서 장 없는 날의 `skipped`(`no_new_session`) 회차를 뺀다.

## 정의

루프마다 집계 창 `[start, end]` 에서:
- 하한 `lower = max(start, registered_at)`. `registered_at` 은 `loops/registry.yaml` 의 루프 항목에 둔다(L1, L0 둘 다 `2026-10-13T08:51:00+09:00`, 타이머 등록 시각).
- 예정 회차 `scheduled`: 창 안의 정해진 실행 시각 수. 실행 시각은 registry 루프 항목의 `slot: {weekdays: [...], time: 'HH:MM:SS'}` 로 둔다(L1: 매일 `17:45:00`, L0: 월요일(0) `09:00:00`). `lower <= 날짜+시각 <= end` 인 시각만 센다(KST). `expected_runs_per_7d` 는 지우고 이것으로 바꾼다.
- 제외 회차 `excluded`: `lower` 이후 시작했고 `unattended` 가 true 이며 `status == skipped` 이고 `reason == no_new_session` 인 회차. 날짜(started 의 KST 날짜)당 최대 1.
- 분모 `denominator = scheduled - excluded` (0 미만이면 0).
- 분자 `completed`: `lower` 이후 시작했고 `unattended` 가 true 이며 `status` 가 `ok` 또는 `escalated` 인 회차(측정까지 끝난 회차). `reason == halted` 는 제외. 날짜당 최대 1. `no_new_session` 이 아닌 사유의 `skipped`(예: `report_not_generated`)는 지금처럼 분자에 넣는다(이번 결정 범위 밖이라 기존 방식 유지).
- 수동 회차(`unattended` false)와 `lower` 이전 회차는 분자·분모 어디에도 넣지 않는다.
- `unattended_completion_rate = min(completed / denominator, 1.0)`, 분모가 0 이면 null.
- `aggregate.json` 의 루프 항목에 `scheduled_runs`, `excluded_no_session`, `denominator`, `unattended_completed`, `unattended_completion_rate`, `completion_definition`(아래 문장 그대로) 를 둔다. `expected_runs` 는 지운다.
- `completion_definition`: "무인 완료율 = 무인으로 측정까지 끝난 회차(ok, escalated) / (타이머 등록 후 예정 회차 - 장 없는 날 skipped(no_new_session) 회차). 수동 회차 제외. 2026-10-19 사용자 결정"

## 명세 문서

- `loops/L1-pt-observe/spec.yaml` 의 `success_metric` 에 있는 "실행기 무인 완료율" 뒤에 위 정의를 짧게 붙인다(같은 뜻, 한 줄).
- `loops/README.md` 의 무인 완료율 설명을 같은 정의로 바꾼다.

## 테스트

- 실제 1주차 재현: 아래 회차들로 창 `2026-10-12T09:00+09:00 ~ 2026-10-19T09:00+09:00` 을 집계하면 L1 이 `scheduled 6, excluded 2, denominator 4, completed 4, rate 1.0` 이어야 한다. 회차: 10/13 06:10 수동 ok(unattended false), 10/13·14·15·16 17:45 무인 ok, 10/17·18 17:45 무인 skipped(no_new_session).
- 놓친 날: 위에서 10/16 회차를 빼면 `scheduled 6, excluded 2, denominator 4, completed 3, rate 0.75`.
- 실패: 10/15 를 failed 로 바꾸면 completed 3, denominator 4.
- escalated 는 분자에 들어감. halted 는 안 들어감.
- `registered_at` 이전 무인 회차는 무시됨.
- L0: 같은 창에서 월요일 09:00 슬롯 1개(10/19 09:00, end 와 같음)가 예정 회차로 잡힘.

테스트 전부 통과, compileall(확장자 없는 실행 파일 포함). 최종 답에 바뀐 파일과 통과 수, 명세와 다르게 한 점을 적는다.

## 추가 수정 (검토자 1차 검토)

L0 는 자기 회차 안에서 집계하므로 `end` 와 같은 시각의 자기 슬롯은 아직 원장에 없다. 지금 규칙(`at <= end`)이면 L0 는 매주 자기 회차를 예정 회차로 세고 완료로는 못 세서 늘 한 회 모자란다(실제 10/19 데이터 재계산: L0 scheduled 1, completed 0). 예정 회차 조건을 `lower <= at < end` 로 바꾼다(끝 시각 제외). 위 L0 테스트는 "end 와 같은 시각의 슬롯은 세지 않는다" 로 고치고, 한 주 앞 창(10/19 09:00 ~ 10/26 09:00)에서 10/19 09:00 무인 escalated 회차가 scheduled 1, completed 1 로 잡히는 테스트를 추가한다. L1 1주차 재현값(6/2/4/4/1.0)은 그대로여야 한다.

## 추가 수정 2 (AGY 검토, disagree)

집계를 회차 단위가 아니라 **예정 슬롯(날짜) 단위**로 바꾼다. 같은 날 ok 와 no_new_session 이 함께 있거나, 슬롯이 창 밖인 날의 회차가 섞이면 분자·분모가 어긋나기 때문이다.

- 창 안 슬롯: `lower <= at < end` 인 슬롯 날짜 집합 D. `scheduled = |D|`.
- 원장은 `lower <= started < end`(끝 시각 제외)로 읽는다. 무인 회차만 보고, 시작 KST 날짜가 D 에 있는 회차만 쓴다. D 에 없는 날짜의 회차는 무시한다.
- 날짜별 분류(상호 배타, 위에서부터 우선):
  1. 그날 무인 회차 중 status 가 ok 또는 escalated, 또는 reason 이 no_new_session·halted 가 아닌 skipped 인 회차가 하나라도 있음 → 완료(분자 1, 분모 1).
  2. 아니고, 그날 무인 skipped(no_new_session) 회차가 있음 → 제외(분자 0, 분모 0).
  3. 나머지(failed 만 있음, halted, 회차 없음) → 미완료(분자 0, 분모 1).
- `denominator = scheduled - excluded`, 항상 `completed <= denominator`. 비율 계산에서 `min(..., 1.0)` 캡에 기대지 않는다(캡은 지우고, 대신 단언으로 보장하는 테스트를 둔다).
- `loops/README.md` 의 설명을 이 규칙(슬롯 날짜 단위, 끝 시각 제외)으로 고친다.
- 테스트를 고치고 추가한다: 같은 날 ok 와 no_new_session(완료로 셈), 같은 날 failed 와 no_new_session(제외), 같은 날 failed 만(미완료로 분모에 남음), 슬롯이 창 밖인 날의 회차 무시(10/19 08:00 회차는 [10/12 09:00, 10/19 09:00) 창에서 무시), started == end 인 회차는 그 창에서 무시하고 다음 창에서 셈, KST 와 UTC 날짜가 다른 시각(예: `2026-10-13T16:00:00Z` 는 KST 10/14 01:00)으로 날짜 판정, `registered_at` 보다 이른 `start` 를 쓰는 창에서 `start - 1초` 회차 제외. 지역 변수 재사용으로 의도가 흐린 테스트(`test_completion_empty_zero_denominator_and_rate_cap`)를 명확히 고친다. L1 1주차 재현값(6/2/4/4/1.0)과 10/16 누락 시(6/2/4/3/0.75)는 그대로여야 한다.
