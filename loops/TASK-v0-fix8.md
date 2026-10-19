# 수정 명세 8 (AGY 검토 반영, 목표 파일)

`loops/TASK-v0-fix7.md` 의 범위와 금지 사항은 그대로다. 아래만 고친다.

1. `aggregate.py` 의 `objective`: 형식 검증을 넓힌다.
   - `target_monthly_nonlabor_net_cashflow_krw` 는 null 또는 0보다 큰 정수(bool 제외)만 허용. 아니면 `invalid_target`.
   - `source` 는 null 또는 문자열. 아니면 `invalid_source`.
   - 알려진 키(`target_monthly_nonlabor_net_cashflow_krw`, `deadline`, `status`, `decided_at`, `revisit_after`, `source`) 밖의 키가 있으면 `invalid_key`.
   - 반환값이 JSON 으로 직렬화 가능한지 `json.dumps` 로 확인하고 실패하면 `invalid_format`. 어떤 입력에서도 aggregate 가 죽지 않는다.
2. 반환값에 `revisit_days`(knobs 값)를 넣는다. 프롬프트의 `<revisit 기본 일수>` 를 모델이 찾게 하지 말고, `objective.revisit_days` 를 쓰라고 바꾼다.
3. `deferred_without_date` 일 때 프롬프트는 같은 결정 요청을 반복하지 말고 "보류 날짜가 기록되지 않음. objective.yaml 의 decided_at 또는 revisit_after 확인 필요" 로 쓰게 한다(invalid_objective 와 같은 방식).
4. 테스트: 형식 오류 테스트에서 오류 코드를 정확히 단언하고 반환 키가 `{error, decision_due, decision_due_reason}` 뿐인지 확인. 새 검증(금액 문자열·bool·음수, 알 수 없는 키, 비직렬화 값) 추가. 통합 테스트용 `setUp` 이 `loops/objective.yaml` 도 임시 루트로 복사하게 하고, `polestar-run L0-weekly-review --no-models` 실행 뒤 aggregate.json 의 objective 가 unset·decision_due true 인지 확인.

테스트 전부 통과, compileall. 최종 답에 바뀐 파일과 통과 수를 적는다.
