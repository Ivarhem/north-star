# Polestar 루프 실행기 v0

`bin/polestar-run <loop-id> [--date YYYY-MM-DD] [--no-models] [--input-file PATH] [--manual]`

- 루트는 실행 파일의 상위 폴더이며 `POLESTAR_ROOT`로 임시 복사본을 지정할 수 있다.
- 현재 등록 루프는 L1-pt-observe, L0-weekly-review이다. 타이머·외부 전달은 등록하지 않는다.
- `--date`는 입력 관측 기준 날짜와 runs 폴더를 지정한다. 기준 시각은 각 knobs.observation_time(KST)이다.
- 시작·종료·운영 원장 시각과 보존기간 계산은 실제 시계를 사용한다. 과거 재생을 실제 회차 시각으로 가장하지 않는다.
- 회차는 루프 잠금을 얻은 뒤 시작한다. 미등록/비활성 루프는 2, 잠금 충돌은 3이며 회차 원장을 만들지 않는다.
- 실패 회차는 종료 코드 1, 그 외 기록된 회차는 0이다. 정지는 state.json의 halted를 사람이 직접 수정해야 해제된다.
- ledger.jsonl·metrics/operating.jsonl은 비어 있고 state.json은 실행 이력이 없는 초기 기본값이다.
- 같은 날짜의 이전 산출물은 runs/<date>/previous-<run_id>/에 보존한다.
- outbox는 `<run_id>.json`을 회차당 최대 1개 배타 생성하며 이후 수정하지 않는다. L1 근거(anomalies·metrics)와 정지 카운터는 detail에 포함한다. 64KB 초과는 내용을 자르지 않고 outbox_too_large 실패로 기록한다.
- 전달 상태는 저장소 밖에서 관리한다. L0 aggregate의 spec은 각 루프의 purpose·success_metric·knobs를 그대로 담는다.
- inbox는 사용자 결정을 사람이 기록하는 폴더이며 v0 실행기는 읽지 않는다.

## 설정과 해석

- L1 관측 시각은 17:45:00 KST, max_input_age_hours는 2시간을 초기값으로 둔다. 운영 저널은 휴장일·주말에도 매일 1건 남으므로 전날 요약만 있으면 input_stale(D1)이다.
- 정해진 시각이 아닌 때 수동 실행하면 input_stale 이 난다.
- limits의 값은 knobs의 키를 참조한다. 무성과 한도는 베이스라인대로 L1·L0 모두 3회다. 초기 설정 중 명세에 없던 lookback 14일, 전체 10분, 모델 2회, 저널 60초는 구현상의 보수적 설정이며 관측된 최적값이 아니다.
- 무인 완료율은 예정 슬롯의 KST 날짜 단위로 집계한다. lower=max(start, registry의 registered_at)로 두고 registry의 slot(요일·시각) 중 lower <= 슬롯 시각 < end인 날짜 집합 D를 만든다(끝 시각 제외). scheduled_runs는 D의 크기다. 원장은 lower <= started < end인 unattended=true 회차 중 시작 KST 날짜가 D에 있는 것만 사용한다. 날짜마다 ① ok 또는 escalated, 또는 reason이 no_new_session·halted가 아닌 skipped가 하나라도 있으면 완료 ② 그렇지 않고 skipped(no_new_session)이 있으면 휴장 제외 ③ 나머지(failed만 있음, halted, 회차 없음)는 미완료로 분류한다. 같은 날 완료와 휴장 회차가 함께 있으면 완료가 우선하며, 각 날짜는 한 분류에만 속한다. 수동 회차와 슬롯 날짜가 창 밖인 회차는 무시한다. denominator = scheduled_runs - excluded_no_session, unattended_completion_rate = unattended_completed / denominator이며 분모가 0이면 null이다. 완료 수는 항상 분모 이하이므로 비율 상한 캡을 쓰지 않는다. 원장이 없으면 완료·제외는 0이다. aggregate에는 scheduled_runs, excluded_no_session, denominator, unattended_completed, unattended_completion_rate, completion_definition을 기록한다. 2026-10-19 사용자 결정.
- 수익률 대조는 `(equity / initial_capital - 1) * 100`과 보고된 수익률의 percentage-point 차이다.
- 연속 실패는 failed 회차, 무성과는 metric_delta 없는 연속 ok 회차를 센다. skipped는 두 카운터를 그대로 보존한다.
- 하나의 회차에 이상이 여럿이면 check.json에 모두 남기고 D1 우선의 대표 코드로 outbox 1개를 쓴다. 정지 한도에 닿으면 그 코드가 우선한다.
- L0 결정 요청은 `## 결정 요청 N` 제목을 센다. 보고서가 생성되지 않은 --no-models 회차는 skipped이며 metric_delta는 null이다.
- weekly_report D2 파일의 report 필드에 보고서 본문을 복사한다. 검토 불일치는 summary와 운영 원장에 표시한다.
- 토큰 사용량이 불명인 호출이 있으면 합계도 null이다. 호출 자체가 없으면 확인된 0이다.
- 모델 판정은 첫 줄만 읽고 실행하지 않는다. 응답 실패 원문은 비밀 값 마스킹 후 단계 산출물에 보존하고 tokens는 null이다.
- SIGKILL·전원 손실·저장장치 실패까지 두 원장의 원자적 기록을 보장하는 복구 프로토콜은 v0 범위에 없다.

## 검증과 확인하지 않은 항목

`python3 -m unittest discover -s loops -p "test_*.py"`

공통 실행기·L0·L1 테스트는 loops/test_v0.py에, 게시 테스트는 loops/test_publish.py에 둔다. 실행기 임시 복사본은 loops/ 안에서, 게시용 작업 저장소·bare 원격은 시스템 임시 폴더에서 만들고 제거한다.
league-journal.jsonl은 제공된 표본을 그대로 유지했다. zero-fills-streak.jsonl은 합성 fixture다.
수정 명세 1에 제공된 검토자의 이 기기 실측 형식을 반영했다. Claude는 `env -u ANTHROPIC_API_KEY claude -p --output-format json --tools "" --no-session-persistence`로 도구 없이 호출하고 프롬프트는 stdin으로 전달한다. 응답은 type=result, subtype=success, is_error=false, result, usage(input_tokens, output_tokens, cache_read_input_tokens, cache_creation_input_tokens), total_cost_usd, duration_ms를 가진 JSON 객체다. 토큰 합계는 usage의 네 항목을 합한다.
agy 응답 키는 conversation_id, duration_seconds, num_turns, response, status=SUCCESS, usage(input_tokens, output_tokens, thinking_tokens, cache_read_tokens, total_tokens)이며 토큰 합계는 total_tokens를 사용한다. denied_actions는 거부가 있을 때만 나타나며 있으면 실패 처리한다.
이번 수정에서는 네트워크 호출 없이 제공된 형식의 모의 응답과 로컬 셸 인자 전달을 검증했다. 실제 claude/agy 모델 호출은 수행하지 않았다.
실제 systemd 저널 접근·2주 무인 완료율 관측·예약 실행·외부 전달도 수행하지 않았다. 같은 실행의 테스트 통과는 실제 운영 기여의 증거가 아니다.

## 게시

`bin/polestar-publish`는 인자 없이 별도로 실행한다. POLESTAR_ROOT 또는 실행 파일 상위 폴더의 main에서 outbox·inbox·루프별 ledger/state·metrics/operating.jsonl만 커밋하고 origin/main보다 앞선 커밋을 push한다. 다른 스테이징은 보존하며 push 거부는 사람이 해결한다. 실행기는 게시 스크립트를 호출하지 않는다.
결과는 loops/publish.log에 JSON 한 줄로 기록한다. 종료 코드는 0(완료/변경 없음), 4(push 실패), 5(main 아님), 6(commit 또는 준비 실패)이다. loops/.publish.lock을 최대 60초 기다린다.
