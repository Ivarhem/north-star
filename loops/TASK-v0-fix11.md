# 수정 명세 11 (L0 집계 창 기준 시각)

`loops/TASK-v0.md` 의 원칙은 그대로다. 실제 `ledger.jsonl`·`state.json`·`metrics/`·`runs/`·`outbox/`·`inbox/`·`inputs/`, `loops/ops/`, `loops/REVIEW-*.json`, `loops/NOTES-*.md`, `bin/polestar-run` 은 건드리지 않는다. git 명령은 실행하지 않는다.

## 문제 (실제 원장으로 확인됨)

정기 L0 회차는 09:00:00.5~09:00:03 에 시작하고, 실행기는 정기 실행의 asof 를 실제 시작 시각으로 넘긴다. `aggregate.py` 는 창을 `[asof - 7일, asof)` 로 잡는다. 그래서 지난주 L0 슬롯(09:00:00)은 창 시작보다 몇 초 일러 빠지고, 이번 주 슬롯(09:00:00)은 창 끝보다 일러 예정 회차로 들어가지만 그 회차의 원장 줄은 아직 없다. 결과는 10/26, 11/2, 11/9 세 번 모두 L0 `scheduled 1, completed 0, rate 0.0`. 실제로는 직전 주 L0 회차가 무인 escalated 로 끝났으니 1/1 이어야 한다.

L1 슬롯(17:45)은 월요일 09:00 근처에 없어서 이 오프셋의 영향을 받지 않는다(10/26 보고의 L1 값은 확인 필요가 아니라 정상). 그래도 테스트로 확인한다.

## 수정

- `aggregate.py` 에서 창 끝을 asof 그대로 쓰지 말고, asof 이하인 가장 최근의 `knobs.observation_time`(L0 spec, KST) 시각으로 내린다(`anchor`). 예: asof 2026-11-09T09:00:02.7 → end 2026-11-09T09:00:00. asof 가 그날 observation_time 보다 이르면 전날 observation_time. 창은 `[end - aggregate_days, end)`. 무인 완료율 슬롯 판정(`lower <= at < end`)과 원장 읽기(`started < end`)는 지금 규칙 그대로 이 end 를 쓴다.
- 다른 집계(원장 회차 수, 에스컬레이션, 운영 지표, objective 의 asof 날짜)도 같은 `end` 를 쓴다. `aggregate.json` 의 `start`/`end` 에 이 값을 쓴다. 실제 asof 는 `asof` 필드로 따로 남긴다.
- 실행기(`bin/polestar-run`)는 고치지 않는다. L1 의 수집·신선도 판정은 실제 시작 시각 기준이 맞다.

## 테스트

- 실제 패턴 재현: L0 원장에 2026-10-19T09:00:00.34 무인 escalated 한 줄, asof 2026-10-26T09:00:00.54 → L0 `scheduled 1, completed 1, rate 1.0`. asof 를 09:00:03 으로 바꿔도 같음.
- asof 가 observation_time 보다 이른 수동 실행(예: 2026-10-26T08:00) → end 2026-10-25T09:00.
- 같은 asof 에서 L1 값이 수정 전과 같은지(17:45 슬롯 영향 없음) 확인하는 테스트.
- 기존 테스트 중 창 경계를 asof 기준으로 가정한 것은 새 규칙에 맞게 고친다. L1 1주차 재현값(6/2/4/4/1.0)은 그대로여야 한다.

테스트 전부 통과, compileall(확장자 없는 실행 파일 포함). 최종 답에 바뀐 파일과 통과 수, 명세와 다르게 한 점을 적는다.
