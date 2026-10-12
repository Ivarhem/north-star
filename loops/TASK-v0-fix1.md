# 수정 명세 1 (1차 검토 결과)

`loops/TASK-v0.md` 의 원칙은 그대로다. 아래 네 가지만 고친다. 다른 리팩터링은 하지 않는다. `loops/ops/` 는 건드리지 않는다.

1. 무인 완료율 정의. 베이스라인 정의는 "사람 개입 없이 측정까지 끝난 회차 / 예정 회차"다.
   - 분자: `unattended` 가 true 이고 `status` 가 `failed` 가 아니며 `reason` 이 `halted` 가 아닌 회차. `escalated` 는 측정이 끝난 회차이므로 포함한다(지금은 빠져 있어서 L0 자기 회차와 D1 이 난 L1 회차가 미완료로 잡힌다).
   - 분모: 예정 회차 수. `loops/registry.yaml` 의 루프마다 `expected_runs_per_7d` 를 둔다(L1 7, L0 1). `aggregate_days` 가 7 이 아니면 비례 계산한다. aggregate 결과에 `runs`, `expected_runs`, `unattended_completed`, `unattended_completion_rate` 를 모두 넣는다.
   - 같은 날짜에 회차가 여러 번이면(수동 재실행 등) 분자는 날짜(started 의 KST 날짜)당 최대 1회로 센다. 비율이 1을 넘지 않게 한다.
2. `max_acts_without_outcome` 는 베이스라인 값 3 으로 맞춘다(L1, L0 둘 다). README 의 해당 설명도 고친다.
3. `spec.yaml` 두 개에 베이스라인 3.1 형식의 설명 필드를 추가한다: `id`, `purpose`, `owner`, `cadence`, `inputs`, `allowed_actions`, `success_metric`, `health_metrics`, `escalate_when`, `stop_when`, `review`. 내용은 `loops/TASK-v0.md` 에 있는 것만 쓰고 새 수치나 약속을 만들지 않는다. 모르는 것은 `확인 필요`. 기존 `schedule` 키는 `cadence` 로 합친다. 실행기가 이 필드들을 해석할 필요는 없다.
4. Claude 호출을 도구 없이 실행한다. 실제 확인된 출력 형식은 아래와 같다(검토자가 이 기기에서 실행해 확인함).
   - 명령: `env -u ANTHROPIC_API_KEY claude -p --output-format json --tools "" --no-session-persistence` (프롬프트는 stdin). `--tools ""` 가 인자 파싱에서 문제가 되면 `--disallowedTools` 로 대체하지 말고 그 사실을 최종 답에 적는다.
   - 출력은 JSON 객체 1개: `type: "result"`, `subtype: "success"`, `is_error: false`, `result: "<본문>"`, `usage: {input_tokens, output_tokens, cache_read_input_tokens, cache_creation_input_tokens}`, `total_cost_usd`, `duration_ms`.
   - agy 출력 키: `conversation_id`, `duration_seconds`, `num_turns`, `response`, `status`("SUCCESS"), `usage: {input_tokens, output_tokens, thinking_tokens, cache_read_tokens, total_tokens}`. `denied_actions` 는 거부가 있을 때만 나온다.
   - README 의 "미검증 가정" 문구를 이 사실에 맞게 고친다.

테스트를 이 변경에 맞게 고치고 추가한다. 수용 기준은 전과 같다(테스트 전부 통과, compileall, 실제 원장·상태·metrics·outbox 는 빈 초기 상태 유지). 최종 답에 바뀐 파일과 테스트 통과 수를 적는다.
