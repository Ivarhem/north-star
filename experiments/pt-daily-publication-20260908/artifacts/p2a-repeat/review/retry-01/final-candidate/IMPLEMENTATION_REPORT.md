# P2-A 관리 명령 종료 경계 보완 — retry-01

skip 또는 P1 실행 없는 실패로 끝난 관리 명령의 exact request가 직접 P1 호출로 새 event·revision·조회 게시를 만들던 결함을 수정했다. 기존 입력 없는 불필요 retry 처리, P1 회계·반올림, UI는 보존했다. 원래 보고서는 artifacts/p2a-repeat/review/retry-01/before/P2A_IMPLEMENTATION_REPORT.md에 보존했다.

## 원인과 수정

paper_run_store.authorize가 request hash만 확인했고 runner 종료 상태를 확인하지 않았다. 또한 skip/실행 없는 실패는 진행점 reconcile 때만 저장되어 그 전 중단에는 prepared 요청만 남았다. 이제 prepare의 같은 BEGIN IMMEDIATE 안에서 skip을 고정한다. 실행 없는 실패도 실제 P1 event 부재 확인과 종료 기록을 같은 transaction에서 수행한다. authorize는 runner 종료 명령의 신규 P1 실행을 managed_command_not_executable로 거절한다. 실제 커밋된 정확한 P1 정상/실패 event의 재생과 게시 실패 복구는 유지한다. 종료 기록은 실제 P1 event를 덮어쓸 수 없다.

런타임 변경은 terminal/paper_run_store.py와 terminal/paper_runner.py뿐이다. schema·회계 정책·guard 권한을 추가/완화하지 않는다. 공유 분석 DB의 기존 BEGIN IMMEDIATE가 종료 결정과 P1 쓰기를 직렬화한다. 준비된 정상 명령은 실행할 수 있고, 종료된 명령은 진행점 저장 전에도 재실행하지 못한다.

## 실제 검증과 보존

수정 전 신규5개 실행에서 assertion4건(입력 유/무 subtest 포함)이 실패했다. 수정 후 신규5 + P2-A23 + P1 24 =52개 통과. 입력 유/무 skip→다음 회차, 준비 직후 중단, 실행 없는 실패→진행점 전 중단, exact request 거절 후 P1 event/상태/outbox/revision/조회 문서 및 조회DB bytes 불변, 정상 준비 명령 직접 실행, 정상/실패 event 재생을 검증했다. 기존 커밋/게시/진행점 중단복구·경쟁 잠금·원본 보호·readonly 회귀도 통과했다.

operator의 이전 후보 회계16·실제 Chrome1440/390px 12case 및 retry probe·실패 재현을 복사/hash로 연결했다. 새 브라우저나 회계13/16 전수 대조를 worker에서 다시 실행하지 않았다. UI/HTML 생성기/renderer/harness, P1 risk/execution/portfolio와 조회/게시/서비스 파일 hash는 이전 후보와 동일하다. 이전 반올림7 검사는 보존하며 계산 변경이 없어 반복하지 않았다. 기존92개 후보·원래 P1 rounding-01·과거 QA는 덮어쓰지 않았다.

## 새 고정 인계

기준92개 대비 수정5/추가1, 새93개. Manifest `4b383b838b960ca138abf92a8ba482bc75d862bf53287f7ea4fe7c37e810b28e`, bundle `9b76f1b27e99cb795eff21992429dcafd6784212482729fdde3e4ee9a4c27155`. patch 적용→93개 전수hash, rollback→92개 전수hash, archive 모든entry 검증 통과. 누적 변경 목록은 P1 기준82개와 이번92개 기준 delta를 구분한다. DB/계좌/운영 원문은 포함하지 않는다.

[검증](artifacts/p2a-repeat/review/retry-01/validation-results.json), [변경 목록](P2A_CHANGED_FILES.json), [새 manifest](artifacts/p2a-repeat/review/retry-01/final-candidate/source-manifest.json), [operator 절차](artifacts/p2a-repeat/review/retry-01/OPERATOR.md), [PRD](paper-trader/docs/PRD.md).

로컬 수정·합성 검증·고정 인계 완료다. 새 후보의 독립 QA/운영 배포·예약·계좌·실주문·시장/모델 호출은 worker가 수행하지 않았다. 실제 운영·저관리·수익성 성공을 뜻하지 않으며 P2-B/P3는 미착수다.
