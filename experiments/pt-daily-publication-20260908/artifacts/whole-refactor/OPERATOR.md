# M5 고정 후보 검증 인계

전체 범위는 WHOLE_REFACTOR_TASK_SPEC.md. M0–M4 로컬 구현과 M5 운영 전환을 구분한다. Native는 SSH/실제 DB/계좌/스케줄/서비스/모델 호출을 하지 않았다. 이전 recovery Q01–Q03, phase2, stage1 manifest/patch/report는 보존된다.

1. WHOLE_REFACTOR_CHANGED_FILES.json의 source_manifest를 새 후보와 대조한다. 기존 경로에 `patch.diff`를 적용하지 말고 격리된 302개 소스 사본에서 적용/역적용 또는 새 source bundle을 검증한다. 원본 운영 보호성 감시는 기존 릴리스 경로를 유지한다.
2. WHOLE_REFACTOR_README.md의 fresh fixture→Python→Node→실제 Chrome 순서와 Ubuntu Python 3.12의 `PT_TEST_REAL_PROCESS_METADATA=1` 검사를 실행한다. Mac worker는 실 프로세스 metadata를 합성으로 대체했음을 잊지 않는다. 자식·손자 시그널/락은 실제 격리 프로세스였지만 OS inventory/subreaper 확인은 아직 아니다.
3. Node와 실제 브라우저가 같은 새 fixture를 사용하는지 확인한다. 목표 4개 폭, 실제 200% 확대, 좁은 긴 한국어, 모든 주요 버튼44px, 본문13px이상, 전체 문서 overflow없음, 표 내부스크롤/초점, 관련 근거 복귀, 확정0/부분/만료/실패/과거 게시를 확인한다. harness의 브라우저 차단을 새로운 설치나 sandbox 해제로 우회하지 않는다.
4. 실제 외부 auth provider의 `/api/v1/auth/me` 역할·cookie·root_path를 확인한다. HTTP source/API 테스트는 ASGI transport로 완료했으며 실제 reverse proxy/TLS/port 배포 QA는 별도다. 로그인 실패를 데이터0으로 해석하지 않는다.
5. MIGRATION_RUNBOOK.md대로 일관된 운영 사본을 이관한다. 원본 DB/원장은 불변이어야 한다. 운영 자료를 Native에 보내지 않는다. 건수/hash/스키마·정정 관계/과거 추천·모의거래·보유의 제한된 독립 대조만 operator가 수행한다.
6. 실제 파일 어댑터 생산자와 공급자 계약을 연결한다. 기본 기사 정책은 사용 가능하지만 가격/세션 계약은 비어 있다. 근거 없는 fresh/default-enabled를 넣지 않는다. 실제 추천 보호 검사 receipt 생산자도 run/input hash를 일치시킨다. 독립 검사가 없는 신호는 보류가 맞다.
7. 제한 회차에 대해 새 execution ID, 원문/분석/평가 시각, 비어 있지 않은 유효 기사 subset, 제외 이유, 원자적 포인터, optional 실패/last-good, CPU/DB 크기/모델 호출을 읽기 전용으로 관측한다. synthetic:true 자료는 운영 복구 증거가 아니다.
8. 그 뒤 필요한 cycle/observe 예약만 재개 여부를 결정한다. recover는 수동. legacy14개와 Mac ops 일괄 복원 금지. 운영 중지 상태와 웹 health가 연구 성공을 뜻하지 않는다.

미완료: 실제 OS 메타데이터·Linux subreaper, 실제 브라우저/확대/프록시, 운영 데이터 이관·공급자 입력/보호 receipt 연결, 실제 배포, 제한 회차의 유효 게시, 필요한 예약 재개, 지속 효과·경제적 결과. 이 항목들은 로컬 테스트 수로 대체하지 않는다.
