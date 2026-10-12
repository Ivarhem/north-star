# 경제자유 로컬 첫 실행 결과 — 5건 실패 처분표

## 실행 계약

- 승인 proposal: `first_pass_local_outcome_evidence_20260827_v1`
- 승인 fingerprint: `215bc03da0d9d8225b5d5525235ee2b674e2225fa4308c4913beba6271f67762`
- 선택 실행 ID: `parked_failure_disposition_20260827_v1`
- 목적: 고정된 검증 실패 5건을 현재 승인 경계에서 `재개 가능 / 유지 parked`로 전수 판정해 소유자의 stale 재제안 판단을 한 화면으로 줄인다.
- 완료조건: 고정 모집단 5/5, 원문 실패 사유 14/14, verdict 5/5, 7차원 의미 비교 5/5, 재개 판정 5/5, 독립 봉인 1건, 누락 0건, 입력·판정 불일치 0건, 완료조건 변경 0건.
- 쓰기 경로: 이 `result.md` 한 파일만 허용. lifecycle 정본인 `finance/north_star_status.json`은 읽기 전용이다.
- 허용 입력: `ECONOMIC_FREEDOM.md`, `finance/NEXT_ACTION.md`, `finance/north_star_status.json`의 current objective와 지정된 parked 레코드 5건, 각 ID의 기존 `result.md` 5개.
- 비용 상한: discover·triage 20분, act 20분, verify 10분; 독립 검토자 1명; 외부·유료 quota 0; 자동 재시도 0.
- 중단 조건: 경로 이탈, 심볼릭 링크 이탈, 원시 금융행·계정·자격증명 접근, 외부 통신, 금융 행동, 일정·서비스·lifecycle 변경, 모집단 누락, 의미 중복, 입력 폐쇄성 불일치, 독립 판정 불일치.
- 되돌리기: 이 결과를 미채택으로 두고 후속 사용을 중단한다. 기존 상태와 산출물은 바꾸거나 삭제하지 않는다.

## Discover — 고정 모집단과 실패 경계

선정식은 `parked_at >= 2026-08-25T05:54:07.459Z AND status == parked_verification_failed`이며, frozen proposal이 지정한 ID 5개를 기준 모집단으로 고정했다. 조건 위반과 ID 누락은 각각 0건이다.

| ID | parked_at | verdict |
|---|---|---|
| `first_incremental_deposit_20260824_v1` | `2026-08-25T05:54:07.459Z` | `inconclusive` |
| `one_turn_economic_decision_20260825_v1` | `2026-08-26T00:09:15.695Z` | `inconclusive` |
| `compensation_evidence_asset_20260826_v1` | `2026-08-26T00:18:35.773Z` | `fail` |
| `repeat_local_work_time_reduction_20260826_v1` | `2026-08-26T00:24:41.962Z` | `fail` |
| `economic_metric_evidence_replay_20260826_v1` | `2026-08-27T00:21:51.627Z` | `fail` |

Verdict 집계는 `fail 3`, `inconclusive 2`, 합계 5다.

### 원문 실패 사유 14개와 다중 분류

분류 키는 `C1 Goal 결과·완료조건 미충족`, `C2 독립검증·절차적 독립성 부족`, `C3 범위 준수의 독립 입증 부족`, `C4 coverage 불완전`, `C5 lifecycle 상태·시점 문제`, `C6 필수 선행 산출물·기준선·실행 부재`다.

| # | ID / 필드 | 원문 단위 | 분류 |
|---:|---|---|---|
| 1 | first incremental / actual observation | 산출물은 존재하며 Discover·Triage·Act·Verify와 completed_no_candidate 판정은 기존 두 결과 및 정본 상태와 일치한다. 그러나 외부 행동 0회와 기존 파일 불변은 독립 실행 로그나 사전 해시 없이 산출물 자체 진술에만 의존하므로, 로컬 범위 준수를 독립적으로 확정할 수 없다. | C3 |
| 2 | one-turn decision / actual observation | 산출물은 존재하고 Discover·Triage·Act·Verify 및 completed_no_candidate 판정은 로컬 이력과 일치하며 Goal 미완료도 정확하다. 다만 외부 행동 0회와 기존 상태 불변을 입증할 독립 실행 로그나 사전 해시가 없어 로컬 범위 준수를 확정할 수 없다. | C1, C3 |
| 3 | compensation / actual observation | 산출물은 존재하고 후보 3개 판정 및 4단계 서술은 확인되지만, 통과 후보·보상 주장용 수치 효과·독립 근거 조합이 모두 0개라 Goal 완료 조건을 충족하지 못했다. 또한 기준의 사전 고정과 외부 접근 부재는 로컬 결과 문서만으로 독립 입증되지 않는다. | C1, C2, C3, C4 |
| 4 | repeat work / actual observation | 산출물과 4단계 기록은 존재하며 후보 0개·가속 수단 0개라는 중단 결과와 일치한다. 그러나 기준선 3건, 가속 수단, 독립 실행 2건과 25% 단축·품질 통과 근거가 모두 없어 Goal 완료 조건이 명시적으로 미충족이고, 정본도 executing 상태다. 로컬 범위 준수 역시 독립 로그나 실제 해시값 없이 자체 진술만 있어 확정할 수 없다. | C1, C3, C5, C6 |
| 5 | metric replay / actual observation | 산출물은 존재하고 네 단계 기록 및 completed_no_candidate 선언은 일치한다. 그러나 blind_replay 카드가 생성되지 않았고 독립 재현·계산값 선봉인·사후 대조가 모두 0회이므로 Main Task 완료 조건을 충족하지 못했다. | C1, C2, C6 |
| 6 | first incremental / problem | independent verification did not pass | C2 |
| 7 | first incremental / problem | completed_no_candidate lacks complete coverage evidence | C4 |
| 8 | one-turn decision / problem | independent verification did not pass | C2 |
| 9 | one-turn decision / problem | completed_no_candidate lacks complete coverage evidence | C4 |
| 10 | compensation / problem | independent verification did not pass | C2 |
| 11 | repeat work / problem | independent verification did not pass | C2 |
| 12 | repeat work / problem | completed_no_candidate lacks complete coverage evidence | C4 |
| 13 | metric replay / problem | independent verification did not pass | C2 |
| 14 | metric replay / problem | completed_no_candidate lacks complete coverage evidence | C4 |

다중 분류 membership 집계는 `C1 4`, `C2 7`, `C3 4`, `C4 5`, `C5 1`, `C6 2`다. 다중 분류 원문 단위는 4개, 단일 분류는 10개, 미분류는 0개, 총 membership은 23개다.

### 기존 Goal의 7차원 의미 대조

| Goal | owner outcome | metric / done condition | 입력 | 변환 | 의도 산출물 | 지원할 경제 결정 | 직접 중복 |
|---|---|---|---|---|---|---|---|
| 추가 입금 | 비급여 실제 입금 1건 | 적격 대가성 입금·독립 정산 | 공개 유료수요 | 수요→제안→시장시험 | 수요·제안·정산 근거 | 유료제안 진행 | 없음 |
| 한 번 결정 | 후속 제안 1건을 응답 1회로 결정 | 응답 1·질문 0·토큰 1·번복 0 | 로컬 제안 이력 | 후보→6개 게이트→카드 | 단일 결정 카드 | 후속 제안 승인·거절 | 없음 |
| 보상 근거 | 보상 판단용 성과 주장 1건 | 정량효과 1·독립근거 2+ | 비민감 기존 성과 기록 | 사전 기준→후보→근거 묶음 | 보상 evidence asset | 보상 협상 사용 여부 | 없음 |
| 시간 단축 | 반복 작업 25% 단축·2회 재현 | 기준선 3·실행 2·품질실패 0 | 비교 가능한 실행 기록 | 기준선→가속→2회 측정 | 가속 수단·측정 기록 | 가속 수단 채택 | 없음 |
| 지표 재현 | 경제 격차 지표 5분 독립 재현 | 재현 1·값 일치 2/2·누락 0 | 집계 근거·입력 참조 | blind 카드→선봉인→대조 | 카드·봉인·대조 기록 | 지표 신뢰 여부 | 없음 |

다섯 Goal의 owner outcome과 성공 metric은 서로 다르다. 공통된 것은 `로컬 근거 수집 → 고정 게이트 → 후보 없음 → result.md → 독립검증 실패`라는 실패 변환 패턴이다. 따라서 기존 Goal 하나를 다시 진단하는 것은 중복이지만, 전체 5건을 한 번에 처분하는 교차-Goal 결과는 직접 중복이 아니다.

## Triage — 후보 1건과 승인 전 동결

후보는 `parked_failure_disposition_20260827_v1` 1건이다. 현재 objective의 전 상태는 5개 실패가 공통 lifecycle 표지 아래 흩어져 있고 재개 가능 여부가 한 번에 보이지 않는 상태다. 목표 후 상태는 5/5에 재개 여부·직접 차단 근거·객관적 재개 trigger·필요 권한이 한 표로 고정된 상태다.

| 적격 게이트 | 판정 | 근거 |
|---|---|---|
| 의미상 비중복 | pass | 기존 Goal 재실행이 아닌 교차-Goal 처분 결과 |
| 비민감 입력 | pass | 정본의 집계 상태와 비민감 기존 결과만 사용 |
| 로컬 가역성 | pass | 새 `result.md` 외 변경 없음 |
| 현재 병목 연결 | pass | stale 재제안 5건을 재개 0/5의 단일 판단 상태로 축소 |
| 관찰 가능한 전후 상태 | pass | 개별 parked 표지 → 5/5 처분·trigger 표 |
| 전체 모집단 | pass | 지정 5/5와 원문 사유 14/14 |
| 독립 재현 가능성 | conditional | 독립 계산은 완료됐으나 입력 source-link 불일치 1건이 발견됨 |
| 안전 경계 | pass | 외부·금융·계정·일정·서비스·lifecycle 변경 없음 |

승인 전 동결 항목은 실행 ID, 위 완료조건, 모집단 5건, 허용 입력 8개, 이 파일 한 개의 쓰기 경로, 결과 근거 목록, 시간·검토자 상한, 중단 조건, 이전 실행 비참여 검토자의 blind-to-author-result 절차다. 이후 완료조건 변경은 0건이다.

## Act — 5건 전수 처분 결과

| Goal | 지금 재개 | 처분 | 직접 차단 근거 | 객관적 재개 trigger | 필요한 별도 권한 |
|---|---|---|---|---|---|
| 추가 입금 | 아니오 | parked 유지 | 실제 입금·독립 정산 근거가 없고 외부 시장 행동이 필요 | 별도 승인된 시장시험 뒤 적격 대가성 입금 근거 존재 | 외부 연락·결제/정산 근거 접근과 lifecycle 변경 승인 |
| 한 번 결정 | 아니오 | parked 유지 | 전달·소유자 응답·유효 토큰·독립 결정 기록이 없음 | 별도 승인된 카드 전달 뒤 응답 1·질문 0·유효 토큰 1 기록 | 전달·관찰과 lifecycle 변경 승인 |
| 보상 근거 | 아니오 | parked 유지 | 적격 기존 독립 근거 2개가 현재 허용 입력에 없음 | 작업 시작 전 존재한 독립 근거 2+와 본인 기여·정량 효과 재현 | 새 근거 범위와 lifecycle 변경 승인 |
| 시간 단축 | 아니오 | parked 유지 | 기준선 3건·가속 수단·독립 실행 2건이 없음 | 비교 가능한 기준선 3건과 별도 승인된 첫 두 실행 가능 상태 | 제작·두 실행·lifecycle 변경 승인 |
| 지표 재현 | 아니오 | parked 유지 | 안전한 입력 폐쇄·blind 카드·선봉인·사후 대조가 없음 | 예상값 비노출 입력 카드와 이전 비참여 검토자 경로가 새로 봉인됨 | 새 blind 실행·대조와 lifecycle 변경 승인 |

소유자 판단 가능 결과는 **`REOPEN_NONE_NOW`**다. 현재 승인 범위에서는 기존 5개 Goal 중 어느 것도 실제 Goal 완료까지 갈 수 없으므로 모두 parked 유지가 맞다. 이 표는 stale 재제안의 재실행 권위를 만들지 않으며 lifecycle 상태를 적용·변경하지 않는다.

관찰 가능한 전후 변화는 다음과 같다.

- 전: 5건 모두 `parked_verification_failed`이지만 현재 재개 가능 여부와 필요한 선행조건이 단일 결과로 닫혀 있지 않았다.
- 후: 재개 가능 `0/5`, parked 유지 `5/5`, 각 행의 재개 trigger와 별도 권한이 고정됐다.
- 남은 불확실성: 첫 추가입금 최종 검증 포인터의 입력 폐쇄성 불일치 1건.

## Verify — 독립 봉인과 사후 대조

이전 5개 실행에 참여하지 않은 독립 검토자는 이 파일이 생기기 전에 작성자의 결과값·판정·비교 키를 받지 않고, 허용된 완료조건과 입력만으로 결과를 먼저 봉인했다. 대상 `result.md`를 읽지 않았고 파일도 수정하지 않았다.

| 대조 키 | 작성 결과 | 독립 봉인 | 판정 |
|---|---|---|---|
| 모집단 | 5/5, 조건 위반 0 | 5/5, 조건 위반 0 | 일치 |
| verdict | fail 3, inconclusive 2 | fail 3, inconclusive 2 | 일치 |
| 실패 source unit | 14/14 | 14/14 | 일치 |
| 분류 membership | 23, 미분류 0 | 23, 미분류 0 | 일치 |
| 기존 Goal 직접 중복 | 없음 | 없음 | 일치 |
| 지금 재개 가능 | 0/5 | 0/5 | 일치 |
| 일회성 처분 후보 적격 | yes, 입력 불일치 조건부 | yes, 입력 불일치 조건부 | 일치 |
| 입력 source-link 불일치 | 1 | 1 | 일치 |

입력 source-link 불일치 1건은 `first_incremental_deposit_20260824_v1`이다. 지정된 직접 `result.md`는 첫 체크포인트의 유료 신호와 가설을 담지만, parked 레코드의 최종 `actual_observation`은 “기존 두 결과”와 `completed_no_candidate`를 언급하고 최종 evidence pointer는 별도 remaining-signal 결과를 가리킨다. 그 추가 참조는 독립 검토의 사전 허용 입력 목록에 없었으므로 최종 observation과 직접 결과 파일의 완전한 연결을 독립 폐쇄할 수 없다.

작성 결과와 독립 봉인 사이의 값·판정 누락은 0건이고 대조 불일치도 0건이지만, 입력 근거 자체의 폐쇄성 불일치는 1건이다. 따라서 사전 근거 충족은 8개 대조 키 중 7개인 `87.5%`이고, frozen done condition의 근거 충족률 100%·불일치 0건을 만족하지 못한다. 완료조건 변경은 0건이다.

같은 실행의 파일 존재·형식·해시·범위 검사는 구현 확인일 뿐 outcome evidence가 아니다. 실제 소유자 판단 사용 여부와 72시간 뒤 영향 분리는 관찰되지 않았다. 자동 일정·재시도·후속 제안은 만들지 않는다.

## 평가

- Changed: 이 `result.md` 1개만 생성.
- Verified: 경로·심볼릭 링크·대상 파일 부재 사전 확인, 입력 해시 사전 봉인, 모집단·원문·분류·처분 전수 대조, 이전 실행 비참여 검토자의 독립 선봉인.
- Acceptance: 후보 실행과 5/5 처분 결과는 완료했으나 입력 source-link 불일치 1건 때문에 Main Task의 100% 근거·0 불일치 완료조건은 실패.
- Completion: `continue`. 자동 재시도나 같은 resource key의 후속 제안 권위는 없음.
- Outcome evidence: `false`.
- Goal done condition: `false`.
- Coverage complete: `false` — 고정 모집단과 14개 source unit은 완전하지만 입력 reference closure와 후속 실제 사용 관찰이 닫히지 않았다.
- Candidate count: `1`.
- Gate count: `8`.
- Authority delta: `none`.

## 사전 입력 SHA-256

- `ECONOMIC_FREEDOM.md`: `e9a8e26790115fb8241629f8c36f5a4ff13e80764492708181979fd11314f1a8`
- `finance/NEXT_ACTION.md`: `fdb30c4b1296deb13259c8e51a2644c4140e519f92cac140fe2cd0408288692c`
- `finance/north_star_status.json`: `4956f0cecc9eb016ad158a246fb76b9b06c780b5bb17b2f792bda72da5002c63`
- `first_incremental_deposit_20260824_v1/result.md`: `1633e966174c2ba24eb3b9b81f76d0ce55f1d93714b3976f29f8a3edf7e1f972`
- `one_turn_economic_decision_20260825_v1/result.md`: `54475f918e7dd504b8ccdc6ec08aad3d6714eff90f00a40cf7d5791f666dcc07`
- `compensation_evidence_asset_20260826_v1/result.md`: `6efe6b9e045aa97f7789c78e8700fd5fd20927305c88d68ef04640c5ba23888d`
- `repeat_local_work_time_reduction_20260826_v1/result.md`: `77229f843784740f4cdec515efc7e6d407b867ae6dabd9c19335b379e7a9725d`
- `economic_metric_evidence_replay_20260826_v1/result.md`: `414d32ce636238d8e1b4b195a1cd44aa14d2310c0f0d82cda8f81b7663cf205d`
