# P2-A 관리 명령 종료 경계

승인 pt_investment_agent_p2a_retry_20260909_01. 기준92개 manifest d090e703120e2b916c2fc910b3aa57ceb1fd48fd23dd3a5f6d50b929048e8738. 미래 입력 없이 불필요 retry를 skip하는 기존 처리는 유지한다.

runner가 실행 없이 skipped/failed로 끝낸 prepared 요청은 직접 P1 호출로 신규 event·revision·조회를 만들 수 없어야 한다. skip은 prepared 저장과 같은 transaction에, 실행 없는 실패는 P1 event 부재 대조와 같은 transaction에 종료를 기록한다. P1 event가 실제 커밋된 동일 요청의 재생·게시 복구는 허용한다. 원본 guard/한도/회계/UI·운영 경계는 유지한다.

회귀는 skip(후속 입력 유/무)→다음 회차, prepare/종료/진행점 사이 중단, 종료 요청의 직접 호출 무변경, 정상 준비 요청의 실행·커밋 후 정상/실패 event 재생을 검증한다. 이전 operator 회계16·Chrome12는 재실행하지 않고 UI/회계 source hash 불변으로 연결한다. 새 후보/patch/rollback은 review 아래만 고정하며 원래92개·증거는 보존한다.
