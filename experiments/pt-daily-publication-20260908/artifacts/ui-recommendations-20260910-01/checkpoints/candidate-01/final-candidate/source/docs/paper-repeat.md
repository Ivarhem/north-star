# P2-A 합성 반복 실행 계약

PRD v0.1 PT-001/006/008 중심, PT-003/004/005/007/009/010 보호. P1 rounding-01의 모의 주문·위험·원본·반올림·회계 계약을 재사용한다. 새 전략/실제 예약/브로커 경로가 아니다. 한 평가의 사전 행동을 합성 가상 시각으로 실행한다. 자동 시장 수집이나 실시간 실행 대기는 없다.

## 인터페이스와 예제

`service.repeat_paper(analysis_db, read_db, request, isolated=True)` 또는 `python -B -m terminal.cli --root SYNTHETIC_ROOT paper-repeat --isolated --input request.json`. root는 테스트가 생성한 격리 root이며 실제 운영 경로를 사용하지 않는다. `service.initialize`의 명시 호출이 기존 두 DB에 별도 plan 테이블을 추가한다. GET은 초기화하지 않는다. 이전 상태/원본/automatic-eod는 변환하지 않는다.

요청 공통은 `schema: pt.paper_repeat.v1`, `mode: paper`, `synthetic: true`와 action이다. 알 수 없는 요청 필드는 거절한다.

| action | 필드 | 의미 |
|---|---|---|
| register | plan | 현재 유효한 기존 합성 게시 판단에 계획을 고정. 같은 ID/내용은 재사용, 변경은 새 평가 ID |
| advance | plan_id, through, inputs(선택) | through까지 고정한 명령만 순서대로 수행. inputs는 슬롯명→저장된 후보 ID. 기다리거나 재수집하지 않음 |
| reconcile | plan_id, step_id | 이미 처리한 단계의 고정 요청 재생·원래 event 대조. 진행점은 바꾸지 않고 복구 시도로 기록 |
| intervention | plan_id, observation | 명시적으로 관측한 개입만 기록. 주문/정책 변경 기능이 아님 |

`tests_terminal.build_paper_repeat_fixture`가 실제 합성 acquisition→producer→게시→판단을 만든 뒤 P2-A를 실행한다. 출력 `plan.example.json`은 register 요청 전체이고 `requests.json`은 이어 실행한 요청들이다. 미래 가격은 등록 시 생성되어 있지 않으며 D1/D2/D3 후보 생성 뒤 해당 advance 입력으로 연결한다. 해당 full root에 같은 requests를 다시 주면 이미 고정한 평가/명령을 재사용한다. 단, through를 과거로 되돌리는 요청은 명시적으로 거절하므로 전체 완료 뒤 재검증에는 마지막 advance 또는 reconcile을 사용한다.

```json
{"schema":"pt.paper_repeat.v1","mode":"paper","synthetic":true,"action":"advance","plan_id":"synthetic-plan","through":"2026-09-10T08:10:00+00:00","inputs":{"d1":"생성된-합성-후보-ID"}}
```

ID 예시는 자리표시자다. 실행 가능한 실제 합성 ID는 생성기의 파일에 있다. 실제 시장 데이터로 바꿔 운영 성과를 주장하는 예제가 아니다.

## 사전 고정 계획

plan은 `schema: pt.paper_plan.v1`, mode/synthetic, plan_id/evaluation_id/decision_id, P1 declaration 전체, `end_rule: no_open_orders`, input_slots, steps를 요구한다. P1 declaration이 평가·가상 기간·전략/정책·비용/체결 버전·자금/위험/수량/평가 시점·종료 규칙을 고정한다. 기존 평가를 새 계획으로 인수하지 않는다. 평가당 계획 하나를 DB UNIQUE로 보장한다.

input_slots의 필드는 slot_id, available_from, available_until, on_missing다. 이 범위는 후보의 analysis_completed_at과 단계 as_of에 대한 가용성 계약이며 P1의 공급자 시각/봉 완료/시효/달력 검사와 별도로 적용한다. 범위 밖 또는 미래 후보는 연결하지 않는다. 후보가 아직 없으면 `wait`는 진행점을 유지한다. `record_failure`는 후보 없음 자체를 첫 바인딩(null)으로 고정하여 P1 실패 event를 남긴다. 원래 슬롯에 나중 자료를 덮어쓰지 않는다.

steps는 step_id/cycle_id/as_of/operation/attempt를 필수로 둔다. 가능한 동작은 hold/order/fill/cancel/mark/stop/resume뿐이다. order는 side/quantity, fill/cancel은 이전 order_step 참조, fill/mark는 input_slot, mark는 선택 valuation_slot을 둔다. 임의 분기나 계산된 종목 선정은 없다. 시각은 단조 증가, 회차는 연속이어야 한다. 실제 실행 시각은 별도 observed_at이며 가상 through와 혼합하지 않는다.

초기 declare를 포함해 최악의 경우300명령 이내다(steps≤299). 등록 시 주문 수≤선언 max_orders≤100, 평가 슬롯≤100을 검사한다. 입력 슬롯≤100, 요청/계획 JSON≤200KB, 실행 호출≤200, 개입 기록≤100이다. 가격당/평가당 기존 P1 한도를 늘리지 않았다. 조회에는 최근20단계 요약만 투영하고 전체 명령/request_hash/event는 분석 DB에 최대300개 보존한다. 계획당 한도를 넘으면 새 평가를 요구하며 기존 이력을 삭제하지 않는다.

명시 재시도는 미리 약정한 후속 fill/mark 단계만 가능하다. attempt는1–3, retry_of는 이전 같은 동작·주문·평가 슬롯, input_slot은 새 슬롯이어야 한다. 앞선 blocked/unknown/unfilled/failed/expired만 후속 attempt를 실행한다. 이미 성공한 경우 새 명령은 skipped로 기록하고 P1을 호출하지 않는다. 정상 부분체결의 후속 봉 처리에는 별도 사전 fill 단계를 사용한다. 실패 이력은 새 성공으로 지우지 않으며 과거 실패가 있으면 전체 계획 상태는 partial로 남는다.

## 바인딩·잠금·세 커밋 복구

첫 사용 전에 후보 ID와 **전체 후보 payload hash**를 paper_plan_bindings에 저장한다. raw source hash·수집 시각·시장/통화·완료 봉·정책/달력 검사는 P1이 계속 수행한다. 첫 바인딩은 동일 슬롯/후보만 재사용하고, 후보 내용 변조나 다른 ID 교체는 거절한다. 최신 후보를 자동 선택하는 코드는 없다. 입력 대기에는 미완료 명령을 만들지 않는다.

명령 ID는 고정 plan_hash와 step_id의 hash다. 불변 계획에 attempt/시각/동작/슬롯이 포함된다. 준비한 request/hash를 먼저 커밋한 뒤, 부모 쓰기 transaction을 종료하고 P1을 호출한다. P1 결과는 해당 evaluation_id+command_id+request_hash의 paper_simulation_events에서 읽는다. 재생이 반환한 최신 문서의 last_attempt는 사용하지 않는다. P1 이벤트가 없는 검증 실패는 origin=runner인 실패로 별도 보존하며 P1 체결 성공처럼 기록하지 않는다.

평가별 stable inode 파일 잠금(`paper-plan-<hash>.lock`, 기존 분석 DB 옆)을 비차단 flock으로 사용한다. 경쟁 실행은 plan_busy로 거절하고 현재 실행의 상태를 덮지 않는다. 잠금 파일을 지우거나 기한을 추정하여 소유권을 빼앗지 않는다. 프로세스 종료 시 OS가 잠금을 해제한다. 계획 진행점은 revision CAS로 저장해 후퇴/건너뛰기를 막는다. 별도 P1 직접 호출도 계획이 준비한 동일 요청만 허용하므로 미약정 주문을 추가할 수 없다.

준비한 hash만으로 종료된 명령을 다시 실행할 수는 없다. 불필요 retry의 skipped 영수증은 요청 준비와 같은 transaction에 저장한다. P1 event가 없는 실행 실패는 event 부재 확인과 같은 transaction에 runner 실패 영수증을 저장한다. 두 경우 모두 진행점 저장 전 중단돼도 직접 P1 호출은 `managed_command_not_executable`로 거절하고 event·잔고 revision·조회 게시를 바꾸지 않는다. 동일 분석 DB의 BEGIN IMMEDIATE가 이 종료 결정과 P1 쓰기를 직렬화한다. 이미 커밋된 정확한 P1 event는 정상/실패 여부와 무관하게 기존 멱등 재생·게시 복구를 유지한다. 종료 영수증으로 기존 P1 event를 덮지 않는다. 새 schema나 실행 권한을 추가하지 않았다.

의도 커밋/체결·잔고 커밋/P1 게시 후 및 진행점 전후 중단을 시험한다. 다음 명시 호출은 동일 request로 P1 게시를 재조정한 뒤 저장 event와 진행점을 맞춘다. 호출이 완료됐어도 open/partial 주문이 남으면 평가 완료가 아니다. 실제 프로세스가 강제 종료된 경우 마지막 running 기록을 살아 있는 프로세스라고 해석하지 않는다. 다음 소유권 획득 시 복구 시도로 관측한다. 새로운 timer/무한 재시도/자동 스케줄을 만들지 않았다.

## 조회와 개입 의미

기존 performance 문서에 별도 `paper_repeat` 요약을 게시하고 paper_simulation 평가와 함께 표시한다. 초기화/계산/수집/쓰기/실행은 GET에서 하지 않는다. repeat 투영도 revision 단조 게시라 늦은 문서가 최신 진행점을 덮지 않는다. `last_normal_cycle`은 그 회차 명령에 실패가 없고 미결 주문이 없는 시점만 갱신하며, 과거 평가 metrics의 원래 as_of를 유지한다. hold만 있는 정상 회차는 metrics가 null일 수 있다. 최근 보류·실패는 별도로 남는다. 명령의 partial과 전체 계획의 partial은 서로 다른 필드다.

개입 observation은 고정 id, kind(inspection/input_supplied/manual_resume), 선택 started_at/ended_at, cost/currency/evidence_ref다. 알려진 시간·비용에는 근거 참조가 필요하고 음수/미래 종료는 거절한다. 같은 id는 중복 집계하지 않는다. 개입 기록0건은 실제 관리 시간0초가 아니다. 측정하지 않은 시간/비용과 불완전 합계는 null이다. 실행 요청·복구 시도 수는 자동 관측된 호출 수이며 사람 개입 횟수나 성공률로 바꾸지 않는다. 실제 사용자 관리 부담이나 경제적 성과는 미측정이다.

## 검사·인계

`tests_terminal.test_paper_repeat`는 PRD A1/A2/B1/B2/B3/C1/C2와 실제 합성→저장→조회 경로를 검사한다. P1 test_paper_simulation/test_paper_rounding도 관련 회귀다. Node test_paper_repeat_ui와 test_paper_simulation_ui는 새 fixture로 실제 renderer를 검사한다. `browser_paper_repeat.mjs`는 operator의 기존 허용 Chrome에서 생성 HTML 기하/키보드/스크린샷을 확인한다. worker에서는 기존 브라우저 sandbox 제한을 우회·설치하지 않는다. 실제 native200%/모바일 가독성과 Ubuntu QA는 별도 관측이다.

자세한 실행 명령/고정 hash/검사 기록/소스 rollback은 [인계](../../artifacts/p2a-repeat/OPERATOR.md), [보고서](../../P2A_IMPLEMENTATION_REPORT.md)를 따른다. 소스 rollback으로 이전 P1 기준으로 돌아갈 수 있지만 신규 plan 기록을 삭제·재작성하지 않는다. 이전 코드에는 계획 소유권 보호가 없으므로 동일 평가를 이전 P1에서 계속 실행하는 것은 호환 복구가 아니다. 운영 적용·기록 이관·P2-B/P3는 이 작업에 포함하지 않는다.

관리 명령 종료 경계의 최신 검사는 `tests_terminal.test_paper_command_guard`이며 [retry-01 인계](../../artifacts/p2a-repeat/review/retry-01/OPERATOR.md)를 따른다. 원래 92개 후보와 당시 검사 결과는 보존한다.
