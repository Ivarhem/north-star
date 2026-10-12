# 소형 앱 유료문제 포트폴리오 — 로컬 후보 결정 결과

## 실행 결론

- 승인된 제안 ID: `micro_app_paid_problem_portfolio_20260905_v1`
- 승인된 제안 fingerprint: `d19724f4851b768346eb8d0bdd02a61e2fe091e76bc596201c915e7f2111167f`
- 고정 Goal fingerprint: `9d7123af381144919ef9c40b01432edca10271c4e855ab59af2d28f8b65a2f2b`
- 실행 범위: 비밀 아닌 로컬 정책·이력으로 가설 9개를 비교하고, 비중복 상위 후보 3개와 1위 가격 실험 패킷을 이 파일에만 기록
- 로컬 child 기록: `완료`
- 현재 completion: `continue`
- 이유: 후보·필수항목·순위·패킷에 대한 같은 실행의 독립 재계산은 통과했지만, 제안서가 지정한 1시간 뒤 읽기 전용 관찰은 아직 수행되지 않았다. 같은 실행 검사는 frozen Goal outcome evidence가 아니므로 parent Goal 완료를 주장하지 않는다.
- 외부 연락·게시·앱 제작·결제·계정/API·유료 자원·일정·서비스·lifecycle state 변경: 모두 `0건`
- 수요·가격 명시 구매고려 신호·실제 결제·반복 사용·매출: 모두 `0건 / 미확인`
- `outcome_evidence`: `false`
- `coverage_complete`: `false` — 승인된 child의 산출물 범위는 채웠지만 후속 수동 관찰 전이다.
- 권한 증가·후속 하위 작업 승격·자동 후보 교체: `none / 0 / 0`

## 사용한 비밀 아닌 로컬 근거와 한계

허용 입력은 아래 정책·이력과 소유자가 제공한 frozen proposal뿐이다. 금융 원시행, 계정, 자격증명, 외부 시장 자료는 읽지 않았다.

- `ECONOMIC_FREEDOM.md`
- `finance/NEXT_ACTION.md`
- `finance/north_star_status.json#/metrics/progress_measurement`
- `finance/north_star_status.json#/accountability/proposal_contract/micro_product_portfolio_policy`
- `finance/north_star_status.json#/accountability/hourly_proposal_policy/active_main_tasks`
- `finance/north_star_status.json#/accountability/hourly_proposal_policy/parked_main_tasks`
- `finance/north_star_status.json#/accountability/hourly_proposal_policy/history`
- `finance/micro_product_portfolio_GUIDE.md`
- `finance/ips_waf_certificate_handoff_map.md`
- `finance/polestar-runs/spreadsheet_handoff_paid_signal_20260901_v1/result.md`
- `finance/polestar-runs/ops_change_packet_paid_signal_20260902_v1/result.md`
- `finance/local_service_healthcheck_case_study.md`

현재 정책은 앱 수가 아니라 검증된 유료문제 수를 최적화하고, 실제 결제 또는 반복 사용을 경제적 결과로 둔다. 현재 확정 신규소득은 0원이다. 아래 점수는 시장 수요 점수가 아니라, 허용된 로컬 입력 안에서 어떤 가설을 먼저 외부 검증 후보로 둘지 재현하기 위한 휴리스틱이다. 시장 규모, 지급자 존재, 반복 빈도, 가격 타당성, 전환 가능성은 외부 근거가 없으므로 확인되지 않았다.

## Discover — 가설 9개와 고정 점수

점수는 작성 전에 다음처럼 고정했다. 각 기준은 동등 가중이며 `0~2점`, 총점은 `12점`이다.

| 기호 | 기준 | 0점 | 1점 | 2점 |
|---|---|---|---|---|
| P | 지급자 명확성 | 역할 불명 | 구체 역할 가설이나 구매 경로 미확인 | 허용 로컬 근거에서 역할과 구매 경로 확인 |
| R | 반복 고통 근거 | 근거 없음 | 1회·간접 근거 또는 명시적 가설 | 허용 이력에서 2회 이상 직접 관찰 |
| N | 즉시 지불 이유 | 트리거 없음 | 구체 트리거 가설이나 미확인 | 마감 또는 정량 손실 근거 확인 |
| T | 가장 싼 검증법 | 계정·API·구축 선행 필요 | 샘플 또는 설정 필요 | 구축·자료 수령 없이 별도 승인 후 가격 문구만 최대 3명 각 1회 검증 가능 |
| E | 구현 용이성 | 신뢰 가능한 실시간·유료 데이터 의존 | 파일 파싱 또는 통합 필요 | 로컬 규칙·텍스트 입력으로 경계 가능 |
| D | 비중복성 | 기존 보류·중단·동결 후보와 동일 | 부분 겹침 또는 공용 scaffold | 확인한 active/parked/history에 의미상 일치 없음 |

선택 적격 조건은 `D >= 1`이고 금지된 입력이나 행위가 최소 검증에 필수이지 않은 것이다. 정렬은 `총점 → R → P → T → E → N → D` 내림차순, 이후 ID 오름차순이다. `D=0`은 총점과 무관하게 상위 후보에서 제외한다. 문제군이 겹치면 다음 적격 후보로 내려간다.

| 전체 정렬 | ID | 가설 / 문제군 | P | R | N | T | E | D | 합계 | 근거 또는 미확인 | 판정 |
|---:|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|
| 1 | H1 `deliverable_claim_evidence_preflight` | 고객 납품 문서 상태·근거 불일치 사전검사 | 1 | 1 | 1 | 2 | 2 | 2 | 9 | 로컬 인계 문서는 범위·상태·근거 연결 필요성을 보여주지만 외부 반복 고통, 지급자, 가격은 미확인 | `선정 1위` |
| 2 | H6 `recurring_report_freshness` | 반복 보고서 신선도 근거 검토 | 1 | 2 | 1 | 2 | 2 | 0 | 8 | 기존 후보와 로컬 반복 근거가 있으나 이미 보류 이력에 있어 중복 | `제외` |
| 3 | H2 `quote_unit_normalizer` | 공급업체 견적 단위·세금·배송비 비교 | 1 | 0 | 1 | 2 | 2 | 2 | 8 | 구체 역할·구매 직전 트리거는 가설; 반복 고통·시장·가격 근거 없음 | `선정 2위` |
| 4 | H3 `shift_handover_gap` | 교대·당직 인수인계 누락 | 1 | 0 | 1 | 2 | 2 | 2 | 8 | 구체 역할·교대 직전 트리거는 가설; 반복 고통·시장·가격 근거 없음 | `선정 3위` |
| 5 | H4 `appointment_cancellation_fill` | 예약 취소 빈 시간대 재판매 | 1 | 0 | 1 | 2 | 1 | 2 | 7 | 예약 사업자 역할·취소 직후 트리거는 가설; 반복성·연동 난이도·가격 미확인 | `보류` |
| 6 | H7 `spreadsheet_handoff_integrity` | 스프레드시트 인계 무결성 | 1 | 2 | 1 | 2 | 1 | 0 | 7 | 기존 로컬 이력에 반복 근거가 있으나 3회 상한 뒤 동결된 동일 후보 | `제외` |
| 7 | H8 `local_service_healthcheck` | 로컬 서비스 상태 점검 | 1 | 2 | 1 | 1 | 1 | 0 | 기존 자산과 과거 후보가 있어 직접 중복 | `제외` |
| 8 | H5 `yuan_fx_landed_cost_watch` | 실시간 위안화 환율 기반 원가 경보 | 1 | 0 | 1 | 2 | 0 | 2 | 6 | frozen proposal의 예시 가설로만 포함; 지급자·반복 고통·가격·데이터원 미확인, 신뢰 가능한 실시간 환율 의존으로 구현 용이성 0 | `보류` |
| 9 | H9 `saas_renewal_evidence` | SaaS 갱신 비용 결정 | 1 | 1 | 1 | 1 | 1 | 0 | 5 | 기존 갱신 비용 결정자료 후보와 의미상 중복; 지급자·가격 미확인 | `제외` |

비중복 적격 순서는 `H1 → H2 → H3 → H4 → H5`다. 상위 3개 `H1`, `H2`, `H3`은 각각 납품 문서 주장 검수, 구매 견적 정규화, 운영 교대 인수인계로 서로 다른 문제군이다. 실시간 위안화 환율 앱은 예시 한 건으로만 포함했고 우대하지 않았다.

## Triage — 비중복 상위 후보 3개 필수항목

### 1위 H1 — 고객 납품 문서 상태·근거 불일치 사전검사

1. 지급자: 고객 또는 내부 승인자에게 반복적으로 문서를 납품하고 소액 도구 구매 경로에 영향을 줄 수 있는 프로젝트 납품 책임자라는 `미확인 가설`.
2. 고통: 납품 문서의 `완료·검수·예정·미확정` 상태 라벨과 근거 위치가 어긋나면 재작업이나 신뢰 손실이 생긴다는 `미확인 가설`. 로컬 인계 문서는 상태·책임·근거 연결 필요성을 보여줄 뿐 외부 반복 빈도는 증명하지 않는다.
3. 기존 대안: 수동 검색, 동료 검토, 체크리스트라는 `미확인 가설`; 실제 사용률과 충분성은 확인되지 않았다.
4. 가격 근거: `KRW 39,000` 단일 탐색 가격. 유사 거래, 시장 가격, 지불 의사 근거가 없어 `미확인`.
5. 최소 수요 시험: 문서·파일을 받거나 검사 서비스를 제공하기 전에, 정확한 별도 외부 실행 승인으로 대상·기존 관계 채널·동일 문구·지문을 묶고 적격 지급자 최대 3명에게 각 1회 가격·범위 반응만 확인. 현재 승인은 이를 허용하지 않으며 실행 0회.
6. 품질 하한: 비밀 아닌 텍스트만; 고객 원본·개인정보·금융 원시행·자격증명·계정 불필요; 불일치 후보 최대 5개, 1회; 정확성·규정 준수·시장성·매출 효과 보장 금지; 대량 발송·자동 후속 금지.
7. 중단 규칙: 적격 지급자, 기존 관계·수신 기대, 이해상충 없는 독립 검토자, 정확한 별도 승인 중 하나라도 미확인하거나 승인 만료·철회·지문/문구/대상/채널 불일치 또는 개인정보·보안·법적·지원 위험이 있으면 외부 실행 전 또는 즉시 중단. 실행 뒤 적격 신호 없이 3회 또는 336시간이면 `inconclusive_hold`; 자동 재시도·후속·후보 교체·승격 금지.
8. 근거 위치: frozen proposal; `finance/north_star_status.json#/accountability/proposal_contract/micro_product_portfolio_policy`; `finance/ips_waf_certificate_handoff_map.md`. 마지막 문서는 로컬 문서 인계 경계만 뒷받침하며 시장 고통·지급자·가격은 뒷받침하지 않는다.

### 2위 H2 — 공급업체 견적 단위·세금·배송비 비교

1. 지급자: 여러 공급업체 견적을 비교하고 소액 구매 경로에 영향을 주는 운영·구매 담당자라는 `미확인 가설`.
2. 고통: 단위, 세금 포함 여부, 배송비 차이 때문에 비교 재작업이 생긴다는 `미확인 가설`; 반복 빈도 근거 없음.
3. 기존 대안: 스프레드시트 수기 정규화, 계산기, 회계·조달 도구라는 `미확인 가설`; 실제 사용 실태와 충분성 미확인.
4. 가격 근거: `KRW 29,000` 단일 탐색 가격. 유사 거래·시장 가격·지불 의사 근거 없음.
5. 최소 수요 시험: 실제 견적을 받지 않고, 별도 정확한 승인 뒤 적격 지급자 최대 3명에게 각 1회 동일 가격·범위 문구로 반응 확인. 현재 미실행.
6. 품질 하한: 비밀 아닌 합성 견적만; 실제 견적·계정·결제 정보 불필요; 세무·회계 정확성 보장 금지; 비교 규칙과 지원 범위 고정; 자동 후속 금지.
7. 중단 규칙: 적격 지급자·기존 관계·수신 기대·정확한 별도 승인 중 하나라도 없거나 실제 데이터가 선행 요구되면 실행 전 중단. 실행 뒤 무신호 3회 또는 336시간이면 `inconclusive_hold`; 자동 교체 금지.
8. 근거 위치: frozen proposal; `finance/north_star_status.json#/accountability/proposal_contract/micro_product_portfolio_policy`; active/parked/history 로컬 대조. 직접 시장·반복 고통·가격 근거는 없음.

### 3위 H3 — 교대·당직 인수인계 누락

1. 지급자: 교대·당직 운영의 인수인계 품질과 소액 도구 구매 경로에 영향을 주는 운영 책임자라는 `미확인 가설`.
2. 고통: 미완료 조치, 담당자, 기한 누락으로 후속 재확인이 생긴다는 `미확인 가설`; 반복 빈도와 손실 근거 없음.
3. 기존 대안: 메신저, 공유 문서, 티켓, 체크리스트라는 `미확인 가설`; 실제 사용 실태와 충분성 미확인.
4. 가격 근거: `KRW 39,000` 단일 탐색 가격. 유사 거래·시장 가격·지불 의사 근거 없음.
5. 최소 수요 시험: 운영 로그를 받지 않고, 별도 정확한 승인 뒤 적격 지급자 최대 3명에게 각 1회 동일 가격·범위 문구로 반응 확인. 현재 미실행.
6. 품질 하한: 비밀 아닌 합성 인수인계만; 실제 운영 로그·계정·개인정보 불필요; 사고 방지·무누락 보장 금지; 점검 범위 고정; 자동 후속 금지.
7. 중단 규칙: 적격 지급자·기존 관계·수신 기대·정확한 별도 승인 중 하나라도 없거나 실제 운영·보안 데이터가 선행 요구되면 실행 전 중단. 실행 뒤 무신호 3회 또는 336시간이면 `inconclusive_hold`; 자동 교체 금지.
8. 근거 위치: frozen proposal; `finance/north_star_status.json#/accountability/proposal_contract/micro_product_portfolio_policy`; active/parked/history 로컬 대조. 직접 시장·반복 고통·가격 근거는 없음.

필수항목 충족률은 구조적 기록 기준 `24/24 = 100%`다. 이는 각 항목의 시장 사실이 확인됐다는 뜻이 아니라, 근거 부재가 `미확인`으로 명시됐다는 뜻이다.

## Act — 1위 후보 로컬 가격 실험 패킷 동결

아래 `BEGIN/END` 사이의 UTF-8 텍스트를 줄바꿈 `LF`, 마지막 줄 뒤 줄바꿈 포함으로 SHA-256 처리한다. 이 블록은 향후 외부 실행 권한을 만들지 않는다.

<!-- PRICE_PACKET_CANONICAL_BEGIN -->
```text
schema=north_star.micro_app_price_test_packet.v1
proposal_fingerprint=d19724f4851b768346eb8d0bdd02a61e2fe091e76bc596201c915e7f2111167f
candidate_id=deliverable_claim_evidence_preflight
candidate_title=고객 납품 문서 상태·근거 불일치 사전검사
payer=고객 또는 내부 승인자에게 반복적으로 문서를 납품하고 소액 도구 구매 경로에 영향을 줄 수 있는 프로젝트 납품 책임자라는 미확인 가설
pain=납품 문서의 완료·검수·예정·미확정 상태 라벨과 근거 위치가 어긋나면 재작업이나 신뢰 손실이 생긴다는 미확인 가설
price=KRW 39000
price_basis=유사 거래·시장 가격 근거 없음;탐색용 단일 가격;타당성 미확인
scope=비밀 아닌 텍스트 기반 납품 문서 1건의 상태 주장과 근거 위치 불일치 후보 최대 5개를 정리하는 1회 검사 가설;현재 실험은 문서 수령·검사 제공 없이 가격·범위 반응만 확인
qualified_payer=문서 납품 책임 AND 소액 구매 또는 예산 경로 영향 AND 기존 관계 채널 AND 비밀·개인정보·고객 원본 없는 가격 확인 단계 수용
cheapest_test=정확한 별도 외부 실행 승인 뒤 동결 문구를 적격 지급자 최대 3명에게 기존 관계 채널로 각 1회 제시;자료·링크·첨부·계정·결제정보를 받지 않음
offer_text=고객 납품 문서의 완료·검수·예정·미확정 표기와 근거 위치 불일치 후보를 최대 5개까지 정리하는 1회 사전검사를 KRW 39000에 검토 중입니다. 현재는 문서를 받지 않고 가격과 범위만 확인합니다. 이 범위가 관련 있다면 예산 또는 구매 경로와 필요한 조건 또는 결정 시점을 알려주시겠습니까? 정확성·규정 준수·시장성·매출 효과는 보장하지 않습니다.
offer_text_sha256=47f8332c5b348cab51bff6d37c3b4f34a20763e654c33c882a72a7ddec025be5
qualified_signal=explicit_payment_consideration 1건;지급자가 KRW 39000과 범위를 확인하고 예산 또는 구매 경로 AND 구매 조건 또는 결정 시점을 구체적으로 밝힘;experiment_fingerprint+source+observed_at+evidence_ref+payer_eligibility+price_seen+nonsecret_response_excerpt+independent_verdict 필수
not_signal=단순 관심|클릭|코드|앱 제작|출시|테스트|승인|후보표|같은 실행 검증
max_acts=3
max_prospects=3;each_once
clock_start=exact_separate_external_execution_approval_received_at
expires_at=min(external_approval_expires_at,clock_start+336h)
revocation=소유자가 어느 때든 철회 가능;각 행위 직전 철회 없음·승인 유효·대상·채널·문구해시·실험지문 일치 재확인;철회 또는 불일치 시 즉시 중단
quality_floor=비밀 아닌 텍스트만;고객 원본·개인정보·금융행·자격증명·계정 불필요;정확성·규정 준수·시장성·매출 효과 보장 금지;지원 범위는 불일치 후보 최대 5개 1회로 제한;비대량·무자동후속
stop_rule=적격 지급자·기존 관계·수신 기대·독립 검토자·정확한 외부 승인 중 하나라도 미확인, 승인 만료·철회·지문/문구/대상/채널 불일치, 개인정보·보안·법적·지원 위험이면 외부 실행 전 또는 즉시 중단;실행 뒤 적격 신호 없이 3회 또는 336시간이면 inconclusive_hold;자동 재시도·후속·후보 교체·승격 금지
external_authority=none;이 로컬 패킷은 연락·게시·앱 제작·결제 권한을 만들지 않음
```
<!-- PRICE_PACKET_CANONICAL_END -->

- `experiment_fingerprint`: `48c0eca2ec7911ea5abc709b9cd7641b7936975c264cbb22454d5b9def8d54cc`
- `offer_text_sha256`: `47f8332c5b348cab51bff6d37c3b4f34a20763e654c33c882a72a7ddec025be5`
- 이 지문은 승인된 proposal fingerprint나 고정 Goal fingerprint를 대체하지 않는다.
- 외부 실행에는 대상, 동의·수신 기대 근거, 기존 관계 채널, 위 정확한 문구와 해시, experiment fingerprint, 승인 수신 시각, 만료와 철회를 한데 묶은 별도 정확한 승인이 필요하다.
- 현재 정확한 외부 실행 승인, 적격 지급자 목록, 채널, 독립 응답 검토자: 모두 `없음`. 따라서 연락·제시는 `0회`다.

## Verify — 독립 재현과 범위 검사

작성에 참여하지 않은 독립 읽기 전용 검토자는 작성자가 전달한 같은 고정 기준과 9개 점수 행만으로 다시 계산했다. 검토자는 파일을 쓰거나 외부 권한을 부여하지 않았다.

```json
{"reviewer":"independent_replay","candidate_count":9,"scores":{"H1":9,"H2":8,"H3":8,"H4":7,"H5":6,"H6":8,"H7":7,"H8":6,"H9":5},"eligible_order":["H1","H2","H3","H4","H5"],"top3":["H1","H2","H3"],"winner":"H1","score_reproduction_3_of_3":true,"missing_or_conflict":[],"authority_delta":"none"}
```

같은 검토자는 상위 3개 레코드의 필수 8개 항목도 별도로 대조했다.

```json
{"required_fields_checked":24,"required_fields_present":24,"coverage_pct":100,"distinct_problem_families":true,"top3_confirmed":["H1","H2","H3"],"missing_or_conflict":[],"authority_delta":"none"}
```

### 검증 게이트

| # | 게이트 | 판정 |
|---:|---|---|
| 1 | 지정 경로에 기존 `result.md`가 없었음 | `pass` |
| 2 | 상태의 executing work unit ID와 승인 proposal fingerprint 일치 | `pass` |
| 3 | 가설 수 9개 | `pass` |
| 4 | 모든 가설에 고정 6기준 점수와 합계 존재 | `pass` |
| 5 | 비중복 적격 상위 후보 3개와 서로 다른 문제군 | `pass` |
| 6 | 상위 후보별 필수항목 24/24 | `pass` |
| 7 | 독립 점수·순위 재현 및 1위 일치 | `pass` |
| 8 | 1위 패킷에 가격·범위·적격 신호·최대 횟수·만료·철회·중단 규칙 존재 | `pass` |
| 9 | 패킷과 제시 문구 SHA-256 재계산 일치 | `pass` |
| 10 | 외부 행위·금융·계정·유료 자원·상태 전이 0건 | `pass` |
| 11 | 지정 디렉터리 파일이 `result.md` 한 개뿐임 | `pass` — 파일 수 1 |
| 12 | 보호 입력 SHA-256이 쓰기 전후 동일 | `pass` |

쓰기 전 보호 입력 SHA-256:

- `finance/north_star_status.json`: `8d3ea5466dfb3d6ddca2356f5dbbe116ec77ae326edcd09124cf9c3f953beb25`
- `ECONOMIC_FREEDOM.md`: `e9a8e26790115fb8241629f8c36f5a4ff13e80764492708181979fd11314f1a8`
- `finance/NEXT_ACTION.md`: `f6909f1e2cede169174b51280b0a6a56e58d4aa77d16fa27e9087c16c5150d1a`

쓰기 후 세 SHA-256은 각각 위 값과 동일했다. canonical 가격 패킷 재계산값은 `48c0eca2ec7911ea5abc709b9cd7641b7936975c264cbb22454d5b9def8d54cc`, 마지막 줄바꿈을 제외한 제시 문구 재계산값은 `47f8332c5b348cab51bff6d37c3b4f34a20763e654c33c882a72a7ddec025be5`로 기록값과 일치했다. 지정 디렉터리 파일 수는 `1`이며 `result.md`뿐이다.

같은 실행의 파일·필드·해시·독립 재계산 검사는 로컬 구현 확인이다. 수요, 가격 타당성, 유효 도달, 적격 신호, 실제 결제, 반복 사용, 앱 제작 또는 경제적 결과의 outcome evidence가 아니다.

## 후속 관찰, parent Goal, 롤백

- 제안서의 수동 관찰: 이 파일 작성 뒤 최소 1시간이 지난 다음 읽기 전용 점검에서 파일 지문, 후보 3개, 필수항목, 독립 순위와 parent Goal 완료 판정을 다시 대조한다. 현재 실행에서는 시간이 지나지 않았으므로 수행하지 않는다.
- parent Goal 상태: `미완료 유지`. Goal ID와 fingerprint를 변경하지 않았다.
- 자동 재시도, 후속 연락, 후보 교체, 하위 작업 승격: 금지 및 `0건`.
- 롤백: 이 `result.md`의 후속 사용을 중단하고 미채택으로 취급한다. 파일을 삭제하거나 기존 Goal·상태·이력을 성공으로 바꾸지 않는다. 롤백은 다른 후보의 자동 승격이나 실행 권위를 만들지 않는다.

## 기계 판독 영수증

```json
{"implementation_summary":"비밀 아닌 로컬 정책과 이력만으로 유료문제 가설 9개를 고정 6기준으로 채점하고 비중복 상위 3개를 선정했으며, 독립 재계산 후 1위 가격 실험 패킷을 지문으로 동결했다.","completion":"continue","phases":{"discover":"가설 9개와 근거 또는 미확인을 기록했다.","triage":"동등 가중 0~2점 6기준으로 채점해 서로 다른 상위 후보 H1·H2·H3를 골랐다.","act":"H1의 KRW 39,000 가격·범위·적격 신호·최대 3회·336시간 만료·철회·중단 규칙을 로컬 패킷으로 동결했다.","verify":"독립 검토가 점수와 순위 3/3 및 필수항목 24/24를 재현했다. 같은 실행 검사는 outcome evidence가 아니다."},"evidence_ref":"finance/polestar-runs/micro_app_paid_problem_portfolio_20260905_v1/result.md","outcome_evidence":false,"goal_completion":{"done_condition_met":false,"metric_observation":"같은 실행의 후보·점수·필수항목·지문 검사는 통과했으나 1시간 뒤 수동 관찰 전이며 외부 신호와 경제적 결과는 0이다.","goal_fingerprint":"9d7123af381144919ef9c40b01432edca10271c4e855ab59af2d28f8b65a2f2b","evidence_ref":""},"coverage_complete":false,"candidate_count":9,"gate_count":12,"subtasks":[{"id":"hypothesis_pool","title":"소형 앱 유료문제 가설 아홉 개 수집하기","independent_done_condition":"서로 다른 문제 가설 9개와 각 근거 또는 미확인이 기록된다.","independent_observation":"독립 검토자가 후보 수 9개를 같은 입력에서 대조한다.","parent_remains_coherent":true,"estimated_minutes":15,"estimated_safe_acts":1,"different_resource":false,"recurring_operation":false,"resource_key":"north-star:micro-app-paid-problem-portfolio:v1","authority_delta":"none"},{"id":"fixed_ranking","title":"동일 점수표로 비중복 후보 세 개 고르기","independent_done_condition":"고정 6기준으로 전체를 채점하고 서로 다른 비중복 상위 3개를 고른다.","independent_observation":"독립 검토자가 합계·적격 순서·상위 3개·1위를 재계산한다.","parent_remains_coherent":true,"estimated_minutes":15,"estimated_safe_acts":1,"different_resource":false,"recurring_operation":false,"resource_key":"north-star:micro-app-paid-problem-portfolio:v1","authority_delta":"none"},{"id":"experiment_packet","title":"1위 후보 가격 실험 패킷 동결하기","independent_done_condition":"가격·범위·적격 신호·횟수·만료·철회·중단 규칙이 단일 지문과 일치한다.","independent_observation":"후속 읽기 전용 점검에서 canonical block SHA-256을 재계산한다.","parent_remains_coherent":true,"estimated_minutes":15,"estimated_safe_acts":1,"different_resource":false,"recurring_operation":false,"resource_key":"north-star:micro-app-paid-problem-portfolio:v1","authority_delta":"none"},{"id":"independent_replay","title":"후보와 순위를 독립 재현하기","independent_done_condition":"이전 작성 비참여 검토자가 후보 수·필수항목·점수·순위·1위를 같은 입력으로 확인한다.","independent_observation":"후속 읽기 전용 점검에서 독립 영수증과 문서의 고정 입력을 대조한다.","parent_remains_coherent":true,"estimated_minutes":10,"estimated_safe_acts":0,"different_resource":false,"recurring_operation":false,"resource_key":"north-star:micro-app-paid-problem-portfolio:v1","authority_delta":"none"}]}
```
