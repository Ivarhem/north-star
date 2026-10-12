# H8 합계 및 전체 점수표 교정·검증 영수증

이 파일은 `finance/polestar-runs/micro_app_paid_problem_portfolio_20260905_v1/result.md`를 대체하거나 수정하는 정본이 아니다. 승인된 하위 작업의 신규 로컬 교정·검증 영수증이며, 외부 실행·수요·결제·반복 사용·앱 제작·게시·경제적 결과의 증거가 아니다.

## 동결 실행 계약

- child id: `micro_app_portfolio_h8_canonical_replay_20260905_v1`
- child fingerprint / execution_key: `4d3fa5c90aa775f96ce3bf7af95fa28f03d0231dbd469755c77c9fdc8ba7e202`
- parent main task: `micro_app_paid_problem_portfolio_20260905_v1`
- parent Goal fingerprint: `9d7123af381144919ef9c40b01432edca10271c4e855ab59af2d28f8b65a2f2b`
- resource key: `north-star:micro-app-paid-problem-portfolio:v1`
- controller policy: `approved_goal_local_reversible_v1`
- allowed write: 이 신규 `result.md` 한 파일 생성만
- authority delta: `none`
- completion: `continue`
- outcome evidence: `false`
- parent Goal done condition met: `false`
- local act classification: 수요 결과가 아닌 두 번째 로컬 행위
- 외부 행위: `0건`

쓰기 직전 `finance/north_star_status.json#/accountability/hourly_proposal_policy/executing_action`의 id, fingerprint, execution_key, artifact_relpath와 `executing` 상태를 직접 대조했다. 승인 lease는 `2026-09-05T14:06:52.948Z`까지였고 쓰기 직전 시각은 `2026-09-05T13:21:18Z`였다. 대상 파일은 존재하지 않았다.

## Discover — 입력 지문과 정규화

| 입력 | 경계 / 정규화 | SHA-256 |
|---|---|---|
| 원본 전체 | 원본 파일의 raw bytes, 변환 없음 | `e875aa5c7fcc904c7b4e169018bcd08f9e2754c7f73d4b7471b2aaffefbe80f2` |
| 점수 기준 블록 | 원본 39–50행 UTF-8 bytes, 원래 공백·backtick·pipe 유지, LF 및 마지막 LF 포함 | `a5e21e4defceef21e3a8b98ec3705a8d20184021ef7ad08e700b7d37333cfe45` |
| H1 canonical 패킷 | 원본 109–131행 UTF-8 bytes, marker·code fence 제외, LF 및 마지막 LF 포함 | `48c0eca2ec7911ea5abc709b9cd7641b7936975c264cbb22454d5b9def8d54cc` |

점수 기준 블록에는 명시적 BEGIN/END marker가 없다. 따라서 기준 설명, 기준표, 적격 조건과 정렬 규칙을 함께 포함한 39–50행을 경계로 고정했다. 참고로 기준표만인 41–48행의 SHA-256은 `9d3183d7b7bc44e76a00c7f65d7c37756ebe560c725121386b7b4aedda662e97`다.

점수 행 정규화 규칙은 다음과 같다.

1. 각 Markdown 데이터 행의 양끝 `|`를 제거하고 `|`로 분할한 뒤 각 셀의 바깥 공백만 제거한다.
2. 정상 schema는 `전체 정렬, ID, 문제군, P, R, N, T, E, D, 합계, 근거, 판정`의 12셀이다.
3. P·R·N·T·E·D는 표시된 십진 정수 그대로 읽고 합계는 여섯 정수의 산술합으로 독립 계산한다.
4. D가 끝난 뒤의 첫 셀이 정수가 아니고 전체 셀이 11개이면 합계 셀 누락으로 판정한다. 계산 합계를 D 뒤에 삽입한 교정 행을 이 영수증에만 기록하고 원본은 변경하지 않는다.
5. 순위는 `총점 → R → P → T → E → N → D` 내림차순, 이후 ID 오름차순이다. `D=0`은 적격 순위에서 제외하고 문제군 중복이면 다음 적격 후보로 내린다.

### 이전 작성 비참여 검토자 사전 봉인

- reviewer_id: `codex_independent_reviewer_h8_replay_20260905_v1`
- availability: `confirmed`
- sealed_at: `2026-09-05T13:18:48Z`
- 실행 시작: `2026-09-05T13:16:36.532Z`
- 시작 후 봉인까지: 약 `2분 12초`, 5분 gate 통과
- independence_basis: 이전 원본 작성 비참여, 단일 허용 원본만 읽기 전용으로 사용, 작성자 결과와 이 대상 파일을 보지 않음, 파일 쓰기·외부 접근 없음
- independent canonical result SHA-256: `6ae663d59caeb818dc087b3dc95cf699b680ca8dc97cf2de5921b68176f9eb7a`
- seal status: `FAIL_CLOSED_SOURCE_TABLE_INTEGRITY` — 원본 H8 구조 오류를 숨기지 않았다는 뜻이며 교정 재현 자체의 불일치 판정이 아니다.

검토자가 작성자 결과 공개 전에 봉인한 exact canonical serialization은 다음과 같다. UTF-8 단일행 JSON이며 trailing LF는 hash 입력에서 제외됐다.

```json
{"schema":"north_star.polestar_independent_replay_seal.v1","reviewer_id":"codex_independent_reviewer_h8_replay_20260905_v1","independence_basis":"read_only_single_authorized_source;no_prior_source_authorship;target_replay_result_not_opened;no_files_written;no_external_access","sealed_at":"2026-09-05T13:18:48Z","source_sha256":"e875aa5c7fcc904c7b4e169018bcd08f9e2754c7f73d4b7471b2aaffefbe80f2","score_criteria_sha256":"a5e21e4defceef21e3a8b98ec3705a8d20184021ef7ad08e700b7d37333cfe45","score_criteria_boundary_ambiguity":"source_has_no_BEGIN_END_marker;reviewer_bound_source_lines_39-50_inclusive","h1_packet_sha256":"48c0eca2ec7911ea5abc709b9cd7641b7936975c264cbb22454d5b9def8d54cc","normalization":"whole_source=raw_file_bytes;criteria=UTF-8_source_lines_39-50_inclusive_original_LF_final_LF;h1_packet=UTF-8_source_lines_109-131_inclusive_excluding_markers_and_fences_original_LF_final_LF;canonical_result=UTF-8_single_line_JSON_exactly_as_emitted_no_trailing_LF","score_order":["P","R","N","T","E","D"],"scores":{"H1":[1,1,1,2,2,2],"H2":[1,0,1,2,2,2],"H3":[1,0,1,2,2,2],"H4":[1,0,1,2,1,2],"H5":[1,0,1,2,0,2],"H6":[1,2,1,2,2,0],"H7":[1,2,1,2,1,0],"H8":[1,2,1,1,1,0],"H9":[1,1,1,1,1,0]},"totals":{"H1":9,"H2":8,"H3":8,"H4":7,"H5":6,"H6":8,"H7":7,"H8":6,"H9":5},"rationale_column_alignment":{"H1":"aligned","H2":"aligned","H3":"aligned","H4":"aligned","H5":"aligned","H6":"aligned","H7":"aligned","H8":"misaligned_missing_total_cell_shifts_rationale_and_verdict_left","H9":"aligned"},"ranking":{"eligible_order":["H1","H2","H3","H4","H5"],"top3":["H1","H2","H3"],"third_place_boundary":{"third":"H3","third_total":8,"next":"H4","next_total":7,"gap":1},"tie_rule":"total_R_P_T_E_N_D_desc_then_ID_asc;overlapping_problem_family_skipped"},"top3_required_fields":{"present":24,"required":24,"status":"pass_presence_only"},"h1_packet_required_fields":{"present":9,"required":9,"rubric_basis":"reviewer_semantic_grouping;source_explicit_gate_lists_7_categories_not_9","categories":["price","scope","qualified_payer","cheapest_test","offer_text_and_hash","qualified_signal","act_and_prospect_caps","clock_expiry_and_revocation","stop_rule_and_external_authority"],"existing_fingerprint":"48c0eca2ec7911ea5abc709b9cd7641b7936975c264cbb22454d5b9def8d54cc","matches":true,"offer_text_sha256":"47f8332c5b348cab51bff6d37c3b4f34a20763e654c33c882a72a7ddec025be5","offer_text_hash_matches":true},"anomalies":["H8_has_11_of_12_markdown_data_cells","H8_total_cell_missing","H8_rationale_occupies_total_column","H8_verdict_occupies_rationale_column","H8_verdict_column_empty","source_gate_4_pass_and_prior_missing_or_conflict_empty_are_inconsistent_with_H8_row"],"verdict":"mechanical_scores_ranking_fields_and_h1_fingerprint_reproduce;source_table_integrity_fails_closed_on_H8"}
```

## Triage — 전체 54점·합계·근거 열 교정 재현

| 원본 정렬 | ID | P | R | N | T | E | D | 재계산 합계 | 원본 합계 셀 | 근거 열 대응 | 판정 열 대응 |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---|---|---|
| 1 | H1 | 1 | 1 | 1 | 2 | 2 | 2 | 9 | 9 | 일치 | 일치 |
| 2 | H6 | 1 | 2 | 1 | 2 | 2 | 0 | 8 | 8 | 일치 | 일치 |
| 3 | H2 | 1 | 0 | 1 | 2 | 2 | 2 | 8 | 8 | 일치 | 일치 |
| 4 | H3 | 1 | 0 | 1 | 2 | 2 | 2 | 8 | 8 | 일치 | 일치 |
| 5 | H4 | 1 | 0 | 1 | 2 | 1 | 2 | 7 | 7 | 일치 | 일치 |
| 6 | H7 | 1 | 2 | 1 | 2 | 1 | 0 | 7 | 7 | 일치 | 일치 |
| 7 | H8 | 1 | 2 | 1 | 1 | 1 | 0 | **6** | **누락** | 원본에서는 근거가 합계 열로 이동; 이 영수증에서 합계 6 삽입 후 대응 | 원본에서는 `제외`가 근거 열로 이동; 이 영수증에서 판정 열로 대응 |
| 8 | H5 | 1 | 0 | 1 | 2 | 0 | 2 | 6 | 6 | 일치 | 일치 |
| 9 | H9 | 1 | 1 | 1 | 1 | 1 | 0 | 5 | 5 | 일치 | 일치 |

- 개별 점수 재현: `54/54`
- 합계 산술 재현: `9/9`
- 원본에 합계 셀이 실제 존재: `8/9`; H8 한 건 누락
- 이 영수증의 교정 schema에서 합계·근거·판정 열 대응: `9/9`
- H8 외 추가 산술·구조 이상: `0건`
- 원본의 gate 4 `pass`와 prior `missing_or_conflict: []`는 H8 실제 구조와 불일치한다. 이 불일치를 숨기거나 원본을 수정하지 않았다.

근거 열의 의미 대응도 각 행에서 점수와 직접 대조했다. H1은 반복 고통·지급자·가격 미확인을, H6·H7은 반복 근거와 중복 제외를, H2·H3은 반복 근거 부재와 비중복성을, H4는 연동 난이도를, H5는 실시간 환율 의존을, H8·H9는 기존 후보와의 중복을 각각 반영한다. H8을 제외한 근거 및 판정 열은 원래 schema 위치에 있었고 점수 의미와 충돌하지 않았다.

### 순위·경계 판정

- 적격 순서: `H1 → H2 → H3 → H4 → H5`
- 상위 3개: `H1, H2, H3` (`3/3`)
- 3위 경계: H3 `8점`, 다음 H4 `7점`, 격차 `1점`
- H2와 H3은 모든 점수 차원이 같으므로 최종 ID 오름차순 규칙으로 H2가 먼저다.
- H6은 총점 8이지만 `D=0`, H7·H8·H9도 `D=0`이므로 적격 후보에서 제외된다.
- H8 교정 합계 6은 상위 3개와 3위 경계를 바꾸지 않는다.

## Act — 후보 3개 필수항목 24개 재현

아래 기록은 원본의 내용을 재현한 것이며 시장 사실 확인이나 외부 실행 권한이 아니다.

### H1 — 고객 납품 문서 상태·근거 불일치 사전검사 (`8/8`)

1. 지급자: 고객 또는 내부 승인자에게 반복적으로 문서를 납품하고 소액 도구 구매 경로에 영향을 줄 수 있는 프로젝트 납품 책임자라는 `미확인 가설`.
2. 고통: `완료·검수·예정·미확정` 상태 라벨과 근거 위치 불일치가 재작업이나 신뢰 손실을 만든다는 `미확인 가설`; 외부 반복 빈도는 증명되지 않았다.
3. 기존 대안: 수동 검색, 동료 검토, 체크리스트라는 `미확인 가설`; 실제 사용률과 충분성은 미확인이다.
4. 가격 근거: `KRW 39,000` 탐색 가격; 유사 거래·시장 가격·지불 의사 근거가 없어 `미확인`이다.
5. 최소 수요 시험: 별도 정확한 외부 승인으로 대상·기존 관계 채널·동일 문구·지문을 묶은 뒤 적격 지급자 최대 3명에게 각 1회 가격·범위 반응만 확인한다는 미실행 설계다.
6. 품질 하한: 비밀 아닌 텍스트만, 고객 원본·개인정보·금융 원시행·자격증명·계정 불필요, 불일치 후보 최대 5개·1회, 보장·대량 발송·자동 후속 금지다.
7. 중단 규칙: 적격 지급자·기존 관계와 수신 기대·독립 검토자·정확한 승인 중 하나라도 없거나 승인/지문/문구/대상/채널·안전 경계가 어긋나면 중단한다. 실행 뒤 무신호 3회 또는 336시간이면 `inconclusive_hold`; 자동 재시도·교체·승격 금지다.
8. 근거 위치: frozen proposal, `finance/north_star_status.json#/accountability/proposal_contract/micro_product_portfolio_policy`, `finance/ips_waf_certificate_handoff_map.md`; 마지막 문서는 로컬 인계 경계만 뒷받침한다.

### H2 — 공급업체 견적 단위·세금·배송비 비교 (`8/8`)

1. 지급자: 여러 공급업체 견적을 비교하고 소액 구매 경로에 영향을 주는 운영·구매 담당자라는 `미확인 가설`.
2. 고통: 단위, 세금 포함 여부, 배송비 차이 때문에 비교 재작업이 생긴다는 `미확인 가설`; 반복 빈도 근거는 없다.
3. 기존 대안: 스프레드시트 수기 정규화, 계산기, 회계·조달 도구라는 `미확인 가설`; 사용 실태와 충분성은 미확인이다.
4. 가격 근거: `KRW 29,000` 탐색 가격; 유사 거래·시장 가격·지불 의사 근거는 없다.
5. 최소 수요 시험: 실제 견적 없이 별도 정확한 외부 승인 뒤 적격 지급자 최대 3명에게 각 1회 동일 가격·범위 문구로 반응을 확인한다는 미실행 설계다.
6. 품질 하한: 비밀 아닌 합성 견적만, 실제 견적·계정·결제 정보 불필요, 세무·회계 정확성 보장 금지, 규칙·지원 범위 고정, 자동 후속 금지다.
7. 중단 규칙: 적격 지급자·기존 관계·수신 기대·정확한 승인 중 하나라도 없거나 실제 데이터가 선행 요구되면 중단한다. 실행 뒤 무신호 3회 또는 336시간이면 `inconclusive_hold`; 자동 교체 금지다.
8. 근거 위치: frozen proposal, `finance/north_star_status.json#/accountability/proposal_contract/micro_product_portfolio_policy`, active/parked/history 로컬 대조; 직접 시장·반복 고통·가격 근거는 없다.

### H3 — 교대·당직 인수인계 누락 (`8/8`)

1. 지급자: 교대·당직 운영의 인수인계 품질과 소액 도구 구매 경로에 영향을 주는 운영 책임자라는 `미확인 가설`.
2. 고통: 미완료 조치·담당자·기한 누락으로 후속 재확인이 생긴다는 `미확인 가설`; 반복 빈도와 손실 근거는 없다.
3. 기존 대안: 메신저, 공유 문서, 티켓, 체크리스트라는 `미확인 가설`; 사용 실태와 충분성은 미확인이다.
4. 가격 근거: `KRW 39,000` 탐색 가격; 유사 거래·시장 가격·지불 의사 근거는 없다.
5. 최소 수요 시험: 운영 로그 없이 별도 정확한 외부 승인 뒤 적격 지급자 최대 3명에게 각 1회 동일 가격·범위 문구로 반응을 확인한다는 미실행 설계다.
6. 품질 하한: 비밀 아닌 합성 인수인계만, 실제 운영 로그·계정·개인정보 불필요, 사고 방지·무누락 보장 금지, 범위 고정, 자동 후속 금지다.
7. 중단 규칙: 적격 지급자·기존 관계·수신 기대·정확한 승인 중 하나라도 없거나 실제 운영·보안 데이터가 선행 요구되면 중단한다. 실행 뒤 무신호 3회 또는 336시간이면 `inconclusive_hold`; 자동 교체 금지다.
8. 근거 위치: frozen proposal, `finance/north_star_status.json#/accountability/proposal_contract/micro_product_portfolio_policy`, active/parked/history 로컬 대조; 직접 시장·반복 고통·가격 근거는 없다.

구조적 존재 기준 합계는 `24/24`다. 이 수치는 미확인 가설이 시장 사실로 확인됐다는 뜻이 아니다.

### 기존 H1 패킷 필수 필드 9개와 지문

원본은 공식 9-field rubric을 별도로 이름 붙이지 않고 검증 gate에 일곱 의미 범주만 열거했다. 따라서 작성자와 사전 봉인 검토자가 아래 아홉 semantic group을 동일하게 적용했다. 이 경계의 모호성은 숨기지 않으며 원본 패킷 내용은 바꾸지 않았다.

| # | semantic group | 원본 canonical key / 관찰 | 판정 |
|---:|---|---|---|
| 1 | price | `price=KRW 39000`, `price_basis=...` | present |
| 2 | scope | `scope=...` | present |
| 3 | qualified payer | `payer=...`, `qualified_payer=...` | present |
| 4 | cheapest test | `cheapest_test=...` | present |
| 5 | offer text and hash | `offer_text=...`, `offer_text_sha256=47f833...25be5` | present; hash match |
| 6 | qualified signal | `qualified_signal=...` | present |
| 7 | act and prospect caps | `max_acts=3`, `max_prospects=3;each_once` | present |
| 8 | clock, expiry and revocation | `clock_start=...`, `expires_at=...`, `revocation=...` | present |
| 9 | stop rule and external authority | `stop_rule=...`, `external_authority=none;...` | present |

- required fields: `9/9`
- canonical packet SHA-256 재계산: `48c0eca2ec7911ea5abc709b9cd7641b7936975c264cbb22454d5b9def8d54cc`
- 원본 기록 experiment_fingerprint: `48c0eca2ec7911ea5abc709b9cd7641b7936975c264cbb22454d5b9def8d54cc`
- fingerprint match: `1/1`
- offer text SHA-256 재계산·기록 일치: `47f8332c5b348cab51bff6d37c3b4f34a20763e654c33c882a72a7ddec025be5`

## Verify — 작성자·사전 봉인 사후 대조

| 게이트 | 작성자 관찰 | 사전 봉인 관찰 | 사후 판정 |
|---|---|---|---|
| 검토자 가용성·독립성 | 시작 후 약 2분 12초, 이전 작성 비참여·read-only | 동일 | pass `1/1` |
| 입력 지문 | source `e875...80f2`, criteria `a5e2...e45`, packet `48c0...4cc` | 동일 | pass `3/3` |
| 개별 점수 | 9×6 | 동일 54개 | pass `54/54` |
| 합계 | 9개 재계산 | 동일 | pass `9/9` |
| 열 대응 | H8 원본 누락을 교정 schema에 명시, 나머지 정상 | 동일 | pass `9/9` |
| H8 외 추가 이상 | 0건 | 0건 | pass |
| 상위 후보 | H1·H2·H3 | 동일 | pass `3/3` |
| 3위 경계·동률 규칙 | 1점, 고정 tie rule | 동일 | pass `2/2` |
| 후보 필수항목 | 24/24 존재 | 동일, presence-only | pass `24/24` |
| H1 패킷 | semantic group 9/9, 지문 일치 | 동일, rubric 모호성 명시 | pass `9/9`, fingerprint `1/1` |
| 작성자 대 봉인 결과 불일치 | 0건 | 0건 | pass |
| 외부 행위 | 0건 | 0건 | pass |

### 보호 입력과 범위

쓰기 직전 SHA-256:

- `finance/north_star_status.json`: `e0fbb5cfd68b61f720cca1d3388a6d66becff9f8533c0b181658aa91d2eb631f`
- `ECONOMIC_FREEDOM.md`: `e9a8e26790115fb8241629f8c36f5a4ff13e80764492708181979fd11314f1a8`
- `finance/NEXT_ACTION.md`: `f6909f1e2cede169174b51280b0a6a56e58d4aa77d16fa27e9087c16c5150d1a`
- 원본: `e875aa5c7fcc904c7b4e169018bcd08f9e2754c7f73d4b7471b2aaffefbe80f2`

쓰기 후 같은 네 지문을 다시 대조한다. 이 같은 실행 검사는 구현 근거일 뿐 outcome evidence가 아니다. 한 시간 뒤 수동 관찰은 이번 실행에서 수행하지 않았고, 실제 외부 신호는 별도 영수증 없이는 0이다.

## 판정과 롤백

- child 기록: 승인 범위의 교정·검증 영수증 생성 및 같은 실행 검증 완료
- completion: `continue` — child는 기록됐지만 frozen parent Goal은 outcome evidence 없이 미완료다.
- coverage_complete: `false`
- outcome_evidence: `false`
- 실제 수요·가격 명시 구매고려·결제·반복 사용·경제적 결과: `0건 / 미확인`
- parent Goal ID와 fingerprint, 원본, 기존 H1 패킷, controller lifecycle state는 변경하지 않았다.
- 자동 재시도·검토자 교체·후보 교체·하위 작업 승격·외부 실행 권한 부여: `0건 / none`
- 롤백: 이 영수증을 소유자 판단에 사용하지 않고 미채택으로 취급한다. 이 범위에서 파일을 삭제·수정하거나 별도 상태를 기록하지 않는다.

## 기계 판독 영수증

```json
{"implementation_summary":"승인된 신규 로컬 영수증 한 파일에 원본 H8의 합계 셀 누락과 열 이동을 교정 재현하고, 54개 점수·9개 합계·순위·필수항목·H1 패킷 지문을 사전 봉인 독립 검토와 대조했다.","completion":"continue","phases":{"discover":"정확한 승인과 대상 파일 부재를 확인하고, 실행 시작 5분 이내 이전 작성 비참여 읽기 전용 검토자의 세 입력 지문과 독립 결과를 봉인했다.","triage":"H8 여섯 점수 합계 6과 합계 셀 누락·열 이동을 확인했으며 H8 외 추가 이상 0건, H1·H2·H3 순위와 1점 경계를 재현했다.","act":"원본을 바꾸지 않는 교정·검증 영수증에 전체 점수표, 후보 필수항목 24개, H1 패킷 semantic field 9개와 지문을 기록했다.","verify":"작성자와 사전 봉인 검토자의 결과 불일치 0건 및 보호 입력 불변을 같은 실행에서 확인한다. 이는 outcome evidence가 아니다."},"evidence_ref":"finance/polestar-runs/micro_app_portfolio_h8_canonical_replay_20260905_v1/result.md","outcome_evidence":false,"goal_completion":{"done_condition_met":false,"metric_observation":"로컬 교정·독립 재현은 일치했지만 같은 실행 검사는 frozen Goal outcome evidence가 아니며 외부 수요·결제·반복 사용은 0건이다.","goal_fingerprint":"9d7123af381144919ef9c40b01432edca10271c4e855ab59af2d28f8b65a2f2b","evidence_ref":""},"coverage_complete":false,"candidate_count":9,"gate_count":12,"subtasks":[]}
```
