# P2-A 합성 반복 실행 구현·검증 인계

PRD v0.1 PT-001/006/008 중심의 승인 범위를 완료했다. P1 rounding-01 82개를 보존하고 검증된 게시 판단을 고정 계획·미래 입력 슬롯·회차 명령·모의 부분체결/취소/매도/평가·조회로 연결했다. 계획은 미래 후보 ID 없이 등록되며 첫 사용 때 후보 ID/전체hash를 불변 바인딩한다. 같은 평가의 다른 계획/미약정 P1 명령·계획/영속 event 변조를 거절한다.

## 구현과 책임

- paper_plan: 선언/가상 시각/행동/수량/시효/종료/유한 attempt·명령 예산 고정. 변경은 새 평가다.
- paper_run_store: 기존 분석 DB의 소유권/슬롯/준비 명령/개입 기록, stable inode flock과 revision CAS. 잠금 파일 삭제나 자동 기한 탈취가 없다.
- paper_runner: 부모 DB transaction을 닫고 P1을 호출한 뒤 evaluation_id+command_id+request_hash의 실제 event를 대조한다. 최신 반환 문서의 다른 last_attempt를 성공 근거로 쓰지 않는다. 입력 대기·영속 실패·동일 명령 복구·새 입력 attempt를 구분한다. 불필요한 성공 후 재시도는 추가 입력 없이 skip한다.
- 기존 성과 조회/작은 paper-repeat 패널: 현재 대기 회차·최근 정상 회차·과거 실패·미결 주문·복구·명시 개입을 표시한다. 가상 시각과 실제 상태 관측 시각은 별도다. 기록0건을 시간/비용0으로 바꾸지 않는다. GET/일일 cycle은 실행기를 호출하지 않는다.

P1 risk/execution/portfolio/order store는 hash 불변이며 반올림·현금·예약·원본·달력·게시 보호와 한도를 유지한다. P1 paper_simulation에는 준비한 관리 계획 명령인지 확인하는 소유권 검사를 추가했다. service.initialize의 명시 schema 추가, 명시 CLI, repeat 문서의 단조 게시 외 기존 운영 경로는 보존했다.

## 실제 검증

관련 Python54개(P2-A23/P1·반올림31), 최종 회차 표시 보완 후 P2-A23개 재확인(중복), 새 실제 renderer13개(P2-A6/P1 7) 통과. 독립 회계24필드가 일치했다. D1 현금1598/4주/원가402/equity1998, D2 현금1817/2주/원가201/실현18/equity2037, D3 미실현15/equity2033/총손익33/1.65%/수수료3/예약0/체결2, 표본낙폭0.196367%/비교−10%다. 합성 손익은 실제 수익이 아니다.

의도·잔고·게시 커밋/진행점 전후 중단을 복구했다. 실제 Mac 합성 child exit77 후 새 호출이 동일 잠금 inode를 획득하여 중복 체결 없이 복구했다. 경쟁 요청은 plan_busy로 차단되고 오래된 진행점 CAS와 과거 투영 교체는 거절됐다. 미래 후보·미완료 봉·누락·429·정정·가격/주문 만료·위조·stop·현금/반올림을 검증했다. 실패→hold→실패 재생의 원래 실패가 보존된다.

중간 affected-tests.log의 만료 fixture 초기화 오류1개를 보존했다. DB 초기화 뒤 정책을 바꿔 초기 합성 판단이 없었던 문제를 초기화 전 고정으로 수정했고 기준을 완화하지 않았다. 기존111 전체는 반복하지 않았고 이 오류와 섞지 않았다. 초기10/18/52 체크는 당시 부분 근거, 최종54와 추가23은 중복을 구분한다.

## 고정 후보와 보존

92개 소스, 기준82개 대비 수정9/추가10. Manifest `d090e703120e2b916c2fc910b3aa57ceb1fd48fd23dd3a5f6d50b929048e8738`, bundle `a9a26e5d52c956493c9c69cbaf390480285eb448a7a052793f43d104bc1ce005`. source/manifest/archive/patch/rollback의 전체 hash와 적용→복원 대조 통과. 원래 PT10/S1–S6, P1 rounding-01 고정본·독립 회계13 증거와 운영 관련 소스는 보존했다. 실제 DB/계좌/원본을 source archive에 포함하지 않았다.

[실행 계약](paper-trader/docs/paper-repeat.md), [운영자 검사 절차](artifacts/p2a-repeat/OPERATOR.md), [검증](artifacts/p2a-repeat/validation-results.json), [변경 목록](P2A_CHANGED_FILES.json), [고정 manifest](artifacts/p2a-repeat/final-candidate/source-manifest.json)를 참조한다. rollback은 소스만 복원하고 계획/원래 기록을 삭제하지 않는다. 이전 P1에는 관리 계획 소유권 검사가 없으므로 신규 계획을 옛 코드에서 계속 실행하는 호환 전환으로 해석하지 않는다.

## 완료 경계

로컬 P2-A 구현·합성 검증 완료이며 Ubuntu 독립 QA/실제 브라우저 geometry/native200%/운영 배포·예약·계좌·실주문·외부 시장·모델 호출은 미수행이다. 기존 sandbox 제한을 우회하거나 브라우저를 설치하지 않았다. 현재 실제 renderer HTML을 대상으로 하는 operator 전용 좁은 harness와 재현 명령을 인계했다. 실제 반복 모의운영·관리 부담·수익성은 미확인이고 P2-B/P3는 시작하지 않았다.
