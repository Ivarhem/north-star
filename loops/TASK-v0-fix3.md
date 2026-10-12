# 수정 명세 3 (AGY 독립 검토 반영)

`loops/TASK-v0.md` 의 원칙은 그대로다. 아래 다섯 가지만 고친다. 다른 리팩터링은 하지 않는다. `loops/ops/`, `loops/REVIEW-*.json` 은 건드리지 않는다.

1. `bin/polestar-run` 의 결정 요청 수 세기. `^## 결정 요청 \d+\s*$` 는 모델이 제목 뒤에 설명을 붙이면(`## 결정 요청 1: ...`, `## 결정 요청 1. ...`) 0 으로 센다. `## 결정 요청 <숫자>` 로 시작하는 제목 줄이면 뒤에 무엇이 오든 1건으로 센다(단 `## 결정 요청 12` 가 `1` 로 잘못 잡히지 않게 숫자 경계를 지킨다). 테스트 추가.
2. `loops/lib/common.py` 의 `redact`. 환경변수 값이 짧거나 흔한 단어면(`1`, `true`, `Bearer` 등) 응답 본문과 `VERDICT:` 줄까지 치환해 정상 응답을 `invalid` 로 만든다. 값 길이가 12자 미만인 환경변수는 치환 대상에서 뺀다. 또한 판정은 치환 전 원문으로 읽고, 파일에 저장하는 본문만 치환한다. 테스트 추가.
3. `bin/polestar-run` 의 검증 불일치 에스컬레이션. 이미 D2 에스컬레이션(`review_due` 등)이 있으면 `verify_disagreed`(D1)가 묻힌다. 검증 불일치가 나면 기존 에스컬레이션이 D2 일 때 D1 `verify_disagreed` 로 바꾸고, 기존이 D1 이면 그대로 둔다(요약에는 지금처럼 `verification=disagree` 를 붙인다). 테스트 추가.
4. `loops/L0-weekly-review/aggregate.py` 의 outbox 읽기. 0바이트 파일이나 JSON 객체가 아닌 파일이 있으면 예외가 난다. 그런 파일은 미처리 목록에 이름을 넣고 계속 진행한다. 테스트 추가.
5. `loops/test_v0.py` 의 `test_model_limit_and_weekly_schedule`. 지금은 `input_stale` 이상 때문에 통과하는 것이라 "이상 없는 금요일에 verify 만 실행 대상이 되고 analyze 는 조건 미충족으로 건너뛴다"를 검증하지 못한다. 이상이 없는 금요일 입력으로 그 동작을 검증하는 테스트로 고친다(모델은 호출하지 않는다. `max_model_calls` 를 0 으로 둔 임시 명세나 `--no-models` 로 단계별 skip 사유를 확인한다).

참고: AGY 지적 중 "주말에 저널이 없어 input_stale 오탐" 은 반영하지 않는다. 운영 저널에 10/9(휴장), 10/10, 10/11(주말)에도 회차가 매일 1건씩 남아 있는 것을 확인했다.

테스트 전부 통과, compileall, 실제 원장·상태·metrics·outbox 는 빈 초기 상태 유지. 최종 답에 바뀐 파일과 통과 수를 적는다.
