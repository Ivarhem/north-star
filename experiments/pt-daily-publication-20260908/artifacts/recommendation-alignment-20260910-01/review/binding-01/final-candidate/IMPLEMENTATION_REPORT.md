# CR010 binding-01 — 최초 기록 이후 관찰 경계

신규 연구계획 최초 바인딩에 `future_evaluation.not_before_at=generated_at`을 같은 트랜잭션·plan ID 해시 안에 고정했다. 관찰 대상은 **trading_day > basis_trading_day AND session_close_at > not_before_at**을 모두 만족하는 처음20세션이다. 같은 시각 마감은 제외한다. 수집 시각을 마감으로 대체하지 않는다. 평가 엔진은 추가하지 않았다.

원인은 `research_price_plan.build`의 시작 정의에 기준 거래일만 있었고 `analysis_store.stage`의 최초 바인딩에도 관찰 하한이 없었던 것이다. 분석일9/9·최초 기록9/12의 지연 사례에서 이미 끝난 마감을 사전 성과로 삼을 수 있었다. 수정 전107에서 실제 저장 경로의 필드 누락을 재현했다. 새로운 시작 계약은 `after_first_binding_v1`이며 P/S/T 공식 및 정책 해시는 유지한다.

과거 바인딩은 재사용하며 경계를 소급 추가하지 않는다. 동일 입력 재시도/조회와 게시중단 복구는 처음 경계를 보존한다. 상세 문구는 최초 기록 이후·동시 마감 제외를 설명하고 기존 경계 없는 계획은 미기록/소급 평가 불가로 표시한다. 가격 기준일, 원래 분석 완료시각, 최초 기록시각을 별도로 유지한다.

## 검증과 변경 영향

관련 Python10개 통과: 지연/최초바인딩/재시도·기존계약 보존, 원래 P/S/T, 게시복구, authenticated readonly HTTP·두 schema 불변 포함. 새 폴더에서 실제 합성 수집→분석→저장→게시→조회 fixture를 생성하고 actual renderer4개가 통과했다. 현재·지난 숫자/미산정·정상0·429·상세 복귀와 경계 미기록 문구를 검증했다. 정적 HTML6개를 남겼으나 실제 브라우저 관측으로 부르지 않는다.

기존107의 operator Python/Node 및 실제Chrome30 통과는 사용자 제공 사실이다. 이번 수정본 Chrome30/harness에는 현재·지난 계획 상세의 시작 경계 assertions를 추가했다. Native는 worker SIGABRT 때문에 재실행하지 않았고 operator의 실제Chrome/시각수용 전 release_ready=false다. 이전 전체 회계·runner·공급자·429 검사를 반복하지 않았으며 해당 source hashes로 변경 없음을 확인했다.

runtime 변경은 `terminal/research_price_plan.py`, `terminal/analysis_store.py`, `terminal/assets/components.js` 세 파일뿐이다. 검사/문서 포함 직전107 대비 11개 변경, 운영96 대비 누적 21개 변경이다. 추천선정/가격검증/달력/TTL/429/주문/회계/query/auth/실행기/configs와 DB 초기화/DDL은 수정하지 않았다.

## 고정 인계와 남은 상태

후보 107개, manifest `ffc6fa7bda756c916e6037b31a32d27e1531ebe77f9c084db4bd8b3f8c94b010`, archive `74120d0e049f34f960dcfd2ec1e2fc7bd6b34fe08d8413522a829b80c861bb26`. 두 기준 patch/rollback 전체해시와 archive 검증을 통과했다. 이전107 소스/manifest/archive와 원래 검증을 보존했다. 이전 최상위 보고/진도/status는 이번 review의 before/에도 보존했다.

입력 공급자429·실추천생성0은 사용자 제공 마지막 관측으로 남는다. 실제 입력 복구, 새 후보 운영배포/화면 수용, 후속20세션 평가, 투자 수익은 검증되지 않았다. 권한/내부 objective/예산/누적 카운터·계좌·실주문·외부호출·예약을 변경하지 않았다. 운영자에게 로컬 구현과 재현 가능한 후보만 인계한다.

[검증](artifacts/recommendation-alignment-20260910-01/review/binding-01/validation-results.json) · [후보 manifest](artifacts/recommendation-alignment-20260910-01/review/binding-01/final-candidate/source-manifest.json) · [변경 목록](RECOMMENDATION_ALIGNMENT_CHANGED_FILES.json) · [명령/Chrome/rollback](artifacts/recommendation-alignment-20260910-01/review/binding-01/OPERATOR.md) · [계약](paper-trader/docs/research-price-plan.md).
