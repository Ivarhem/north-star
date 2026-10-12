# 게시 연결·상태 의미 복구

사용자 승인: “좋아. 제안 사항 반영해 줘. 그 다음에 모둘화 이어서 진행하면 되는건가?”

같은 Native Goal의 후속 구현이다. 이번 목표는 UI_SEMANTICS_ORG_AUDIT.md에서 재현한 F01–F06을 실제로 수정하고, 현재 유효 게시의 연결을 검증하는 것이다. 이전 읽기 전용 감사 제한은 이번 명시적인 수정 요청으로 해당 범위에서 해제됐다. Native Goal은 paper-trader 제품 코드의 단독 작성자이고, operator는 독립 검증·운영 반영·자연 실행 관측을 맡는다. Mac 일일 리뷰 수정은 별도 담당이 진행하므로 bridge나 north_star_status는 수정하지 않는다.

## 구현

1. F01: 원본 추천 생성→저장→재조회→게시 전 과정에 전체 pipeline_run_id와 stage 실행 식별자를 일관되게 전달한다. 실제 생산자 경로를 검사한다. 이전 결과에 현재 ID를 덧붙여 통과시키지 않는다.
2. F02: default_off·실행 안 함·tmp 없음·안전한 static 보존본 있음 조합을 올바르게 처리한다. 존재하는 보존본은 계속 안전성을 검사한다. 활성/수동 실행·위험한 보존본·보호값 누락 검사를 유지한다. 과거 파일을 삭제하거나 검사를 무력화하지 않는다.
3. F03: 원장 승인 대기와 이번 검사 신규 승인 요구를 분리한다. 현재 2와 0을 같은 '승인'으로 표시하지 않는다. 같은 승인 ID는 중복 집계하지 않는다. unknown과 실제 0을 보존한다. 승인 자체를 처리하지 않는다.
4. F04: 산출물 생성 성공과 조직 건강을 분리한다. watch/needs_attention/failed/unknown을 ok로 축약하지 않는다. 건강점수58·무결성6의 실제 입력과 화면을 대조한다. 이미 정확한 펀드 안전 차단/연구 평가 분리는 유지한다.
5. F05: 프로세스 종료, 검사 결과, 추천 자격을 구분해 기록·표시한다. watch/partial/failed를 모두 degraded로 잃어버리지 않는다. 기존 API 소비자 호환성을 고려한다. failure_count에 경고와 부분 저장을 합쳐 실행 실패 수처럼 보여주지 않는다.
6. F06: Failed Optional/Partial/Skipped/unknown 등의 한국어 의미·심각도·이유를 정확히 표시한다. '확인 중'은 실제 확인 작업이 있을 때만 쓴다. 단계 수를 상주 AI 수처럼, 자격 충족 전략을 실행 프로세스 수처럼 표현하지 않는다. 마지막 상태 기록과 실제 마지막 실행을 구분한다. UI에 디버그 코드나 내부 필드명을 기본 설명으로 늘어놓지 않는다.

## 게시가 실제로 가능하도록 남은 입력 경로 확인

감사 증거는 /Users/ivarhem/backups/polestar-pt-daily-publication-20260908/ui-semantics-org-audit/ 에 있다. postdeploy-publication-health.json은 배포 후9회 partial/범주 포인터0, production-run-identity-proof.json은 실제 원본 identity 누락, core-publication-receipt-proof.json은 보호 판정과 입력 상태를 보여준다. 감사 시점은 2026-09-09 08:06 KST다. 사용자 재무·계좌 원자료는 읽지 않는다.

- recommendation_market_context가 시간 초과하고 필요한 두 추천 소비자가 입력을 못 받았다. 제한을 무작정 늘리거나 optional 이름만 보고 의존성을 제거하지 않는다. 실제 생성/시간초과/소비 계약을 조사하고 예산 내 재사용 또는 명시적인 불가 상태 처리 중 근거 있는 최소 수정을 한다.
- validity_policy가 비어 있고 원본/수집/분석 시점이 혼합될 수 있다. 존재하는 생산자의 공급자 시각·시장/거래일 근거를 보존·연결한다. 거래 세션 근거가 없는 가격을 임의로 fresh로 승격하지 않는다. 현재 입력으로 정당하게 사용 가능한 범주가 있다면 독립 게시가 가능해야 한다. 부적격 범주는 보류 사유를 정확히 보여준다.
- undeclared_writer는 실제 위반인지 귀속/시점 오류인지 미확정이다. 쓰기 추적과 실제 의도된 생산자 경로로 원인을 확인한다. 단순 allowlist 확대를 해결로 삼지 않는다. 확인 못 하면 잔여 장애로 명시한다.
- 필수 critic/regime/risk/committee/lifecycle 보호, 정상 추천0, 부분 결과, 마지막 유효 결과, 원래 시점과 원자적·멱등 게시를 보존한다.

## 검증 및 인계

현재 배포본290개를 references/RECOVERY_DEPLOYED_BASELINE.json과 artifacts/recovery-baseline/paper-trader/에 operator가 보존한다. 감사 재현과 생산자 통합 경로를 바탕으로 작고 의미 있는 검사를 추가한다. 반복 broad suite는 피하되 영향을 받는 게시/상태/UI 검사와 보호 계약은 검증한다. 기존111회귀의 동일1실패(test_trade_gate_never_promotes_committee_support watch/research_watch)를 새 실패와 구분한다. 테스트 기대값/보호 기준을 낮추지 않는다.

특히 실제 원본 파일을 생성한 뒤 다시 읽어 게시하는 통합 검사를 포함한다. 안전한 혼합 보존/위험한 보존/활성 미생성, 신규0·원장2, 검사failed+종료0, 정상0·부분·미확인·정책제외·이전유효결과를 확인한다. actual renderer를 쓰는 Node 검사와 기존 browser harness로 UI도 검증 가능한 상태로 인계한다. 네트워크/운영 DB/실제 계좌/주문/credentials/SSH/서비스 제어는 Native worker 범위에 없다. 브라우저가 sandbox에서 막히면 우회·설치하지 말고 operator에 넘긴다.

RECOVERY_PROGRESS.json에 단계·완료·남은 문제·검증 결과를 갱신한다. RECOVERY_IMPLEMENTATION_REPORT.md, RECOVERY_CHANGED_FILES.json(배포본290개 기준 before/after hash와 전체후보 source manifest), artifacts/recovery.patch, 필요한 합성 입력·재현/검증 명령을 제공한다. 기존 배포 보고서와 감사 증거는 보존한다. 소스·DB 전체를 내보내지 않는다.

완료 조건: 생성→저장→재조회→판정→범주별 게시/보류→UI 설명이 한 회차에서 일치하고 보호 검사가 유지된다. 로컬 구현/독립 QA/운영 반영/자연 실행은 별도 상태다. 실제 자연 실행의 확인 전 정상 운영이라고 보고하지 않는다.

## 후속 모듈화

이 수정과 운영 회차 검증이 끝난 뒤 기존 승인된 단계3b 조회 API 모듈화를 이어간다. 그 후 연구·개선 루프, 추천/저장소 분리 순서다. 이번 worker는 모듈화 계획·기능 경계·회귀 기준을 RECOVERY_IMPLEMENTATION_REPORT에 인계하되, 수정본을 operator가 검증·배포하는 동안 다음 대규모 편집을 시작하지 않는다. 같은 파일의 동시 작성자를 만들지 않는다.

