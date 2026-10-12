# 수정 명세 4 (주기와 신선도)

`loops/TASK-v0.md` 의 원칙은 그대로다. 아래만 고친다. `loops/ops/`, `loops/REVIEW-*.json`, `loops/NOTES-*.md`, 실제 `ledger.jsonl`·`state.json`·`metrics/`·`runs/` 는 건드리지 않는다(L1 은 이미 실제 회차 1건이 기록돼 있다. 그대로 둔다).

1. L1 관측 시각을 17:45 KST 로 바꾼다. 운영 배치는 17:10 에 시작하고 제한 시간이 1830초, 뒤따르는 리그가 최대 120초라 최악의 경우 17:42 쯤 끝난다. `spec.yaml` 의 `cadence` 와 `knobs.observation_time` 을 `17:45:00` 으로 고친다. 초기값이라고 적는다.
2. `knobs.max_input_age_hours` 를 2 로 바꾼다. 운영 저널은 휴장일·주말에도 매일 1건 남는다(확인된 사실). 26 이면 그날 배치가 실패해도 전날 요약으로 `no_new_session` 건너뜀이 되어 입력 누락이 무인 완료로 잡힌다. 2 면 당일 회차만 통과한다. 초기값이라고 적는다. README 에 "정해진 시각이 아닌 때 수동 실행하면 input_stale 이 난다" 를 한 줄 적는다.
3. `loops/.gitignore` 에 `*/runs/` 를 추가한다(회차 산출물은 git 에 넣지 않는다).
4. 이 값에 의존하는 테스트와 fixture 사용을 고친다. "전날 요약만 있고 당일 회차가 없으면 input_stale(D1)" 테스트를 추가한다.

테스트 전부 통과, compileall. 최종 답에 바뀐 파일과 통과 수를 적는다.
