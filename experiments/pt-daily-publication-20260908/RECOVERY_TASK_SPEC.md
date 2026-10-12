# 게시 연결·상태 의미 복구

권한: pt_publication_status_recovery_20260909_01. 단독 제품 writer, 격리 paper-trader만 수정. 기준은 references/RECOVERY_DEPLOYED_BASELINE.json의 290개 배포 파일이다.

수용 기준: F01 실제 원본 생성·저장·재조회 후 cycle/stage identity 일치 및 과거 원본 불변; F02 비활성 혼합 보존 허용/위험 보존 차단; F03 원장 대기와 신규 요구·ID 중복·unknown/0 구분; F04 산출 성공과 건강 분리; F05 프로세스/의미/자격 상태 및 실행 실패 집계 분리; F06 실제 renderer의 한국어 상태/skip 이유/실행 시점 구분. 정상0·부분·보존 결과·원자성·멱등성·필수 소비 보호를 유지한다.

추가 입력 경로: market context의 반복 DB 읽기를 조사하고 기존 시간 제한 안에서 재사용/명시적 불완전 결과를 제공한다. 공급자 시각을 보존하되 캘린더·age 계약을 만들어 fresh로 승격하지 않는다. writer의 시간 구간 변화는 원인 증거와 구분하며 미확정 경로는 잔여 장애로 기록한다.

검증: 새 생산자 파일 통합 검사, 영향받은 기존 게시/수명주기/UI/HTTP·asset 검사, 기존111 비교의 동일1실패 분리. 외부 API·모델·DB·계좌·주문·SSH·서비스·cron 실행 없음. 브라우저 재실행/우회 없음. operator용 기존 합성 browser harness 유지.

인계: RECOVERY_PROGRESS.json, RECOVERY_IMPLEMENTATION_REPORT.md, 배포본 기준 manifest/patch 및 전체후보 source hash. 역 patch와 백업 기준을 제공한다. 단계3b 조회 API 경계/회귀 기준만 인계하며 배포·자연 회차 검증 중 병렬 편집을 시작하지 않는다.
