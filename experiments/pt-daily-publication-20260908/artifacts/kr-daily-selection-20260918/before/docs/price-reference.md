CR-010 보완: 아래 CR-009는 이전 산식 공백 조사 기록이다. 현재는 사용자 승인으로 [별도 연구 가격 시나리오](research-price-plan.md)를 연결한다. 구형 전략 복원이 아니며 필요한20완료종가/기준 검증이 없으면 미산정은 유지한다.

# 분석가격과 추천 정보 — CR-009

이 계약은 연구 추천의 표시 정보다. 시세 확보·추천 자격·게시·실제 거래는 서로 다른 상태다. 가격 자체는 전략이 사용한 마지막 `raw.observations[-1].close`이며, 이후의 실시간 가격으로 덮지 않는다. 새 주문/전략/공급자/예약은 만들지 않는다.

## 실제 생산·소비 추적

| 단계/필드 | 생산·검증 | 저장·소비 / 의미 |
|---|---|---|
| 공급자 선택 | `acquisition.collect` → `prices.chart_url`, 단일 명시 Yahoo adapter와 최대20개. `supplied_sources`는 명시 파일 교환 | 호스트/엔드포인트 자동 교체나 대체 공급자 fallback 없음 |
| 429·쿨다운 | `provider_throttle.Requests.fetch` → `analysis_store.save_provider_cooldown` | 같은 host의 나머지는 `stopped_this_cycle`, 다음 회차는 `persisted_cooldown`; 정기 실행 시 만료 후만 일반 요청. 따로 retry loop/요청간격 변경 없음 |
| 가격 원본 | `prices.parse_chart` 응답의 close/volume/일봉 label/통화; 미완성 봉 제외 | `ingestion.normalize` 원본 해시, `qualification.evaluate` 시장·정책·시효·이력·변동/거래량·반대근거·내용 재계산 검사. 가격 존재 자체로 추천 승격하지 않음 |
| 분석가격 | `producer.technical.last`와 같은 마지막 close를 `price_reference.build`가 투영 | `analysis.analyze` → `analysis_store.stage` → 저장 후보 재읽기 → `publication.publish` → `query.scope/evidence` → UI. 기존 `technical.last`는 명시 게시 필드가 없었음 |
| 종목명·코드 | code는 검증한 source.symbol/record.symbol. 이름은 보존된 Yahoo 응답 meta.longName/shortName, 같은 symbol 확인 | 이름 미제공은 미제공으로 표시. 기사 이름을 추천으로 승격하거나 별도 종목 목록을 만들지 않음 |
| 가격 기준일/시각 | `source.trading_day`, `precision`, 원래 `provider_at`, 별도 `session_close_at` | 날짜는 날짜 문자열 그대로. 공급자의 일봉 label은 종가를 이미 알았던 시각이 아님. EOD는 달력 마감/유예/수집을 별도로 표시 |
| 통화·단위·조정기준 | source.currency/unit/price_basis + 공급자 정책의 종목 소유 검사 | 환산 없음. 값은 원본 숫자를 보존. UI는 기존 최대 소수6자리 포맷, 극소 양수는 0으로 보이지 않게 원래 숫자 표기. 정확한 값은 상세. 주문·회계 반올림 변경 없음 |
| 목표가·손절가 | 현재 transparent-trend-2에 산출 정의 없음 | `target_price/stop_price=null`, `levels_state=unavailable`, `levels_reason=strategy_price_levels_undefined`. `levels_policy_version/levels_calculated_at=null`. UI는 “산출 근거 미설정” |
| 분석 완료/재사용 | `analysis_store.stage`가 불변 analyses의 최초 metadata/source를 재사용 | 가격 projection도 동일 원본에 맞춰 구성. 원래 분석 완료/수집/원본 해시 유지. 재확인 시각으로 가격 시점이나 산출 시각을 꾸미지 않음 |

추가 표시 계약 버전은 `analysis-price-reference-v1`이며 `record.price_reference`에 들어간다. 전체 후보 ID는 추가 필드를 포함하므로 새 후보가 되지만 기존 analysis ID·입력·규칙·정책 hash는 바꾸지 않는다. 이전 후보/원본 이력/미완성 outbox를 재작성하지 않는다. 예전 게시에 projection이 없으면 UI는 “당시 산출 기록 없음”; GET이 원본을 재분석하거나 DB를 수정하지 않는다.

## 구형 가격 산식과 현재 공백

보존 소스 `artifacts/recovery-baseline/paper-trader/tools/agents/recommendation_agent.py` (workspace 상대):
- 2350–2373: optimizer 제안과 auditor 채택 여부에 따라 전략 target 조정.
- 2541–2544: 신호 target의 최소/평균/최대값을 target_1/2/3로 구성.
- 2548–2598: 수익률 조정과 시장/변동성/가중합의에 따른 첫 실현가 cap/floor.
- 2599–2606: 신호 stop 최댓값, fund 합의 보정과 시장별 가격 정규화.

따라서 “종가에 일정 비율” 하나로 복원할 수 없다. 현 producer에는 close/5회 평균/변동률/조건점수만 있고 이 구형 신호·승인·fund 원자료는 없다. 현재 전략에 적용 가능한 검증된 목표·손절 정책이 없으므로 과거 산식을 복제하지 않는다. 후속 설계가 필요한 항목: 전략 방향, 보유 기간, 실제 사용 지표, 공식과 정책 버전, 가격 단위/정밀도, 산출 시각, 관계/재현성 검사. 이 작업은 그 새 전략을 구현하지 않는다.

## 독립 파일 입력 경계

기존 `pt.acquisition.v1.supplied_sources`는 보존된 가격 원본을 전달할 수 있다. 운영자가 해당 공급자·종목·시장·거래소시간대·통화·단위·원래 거래일/시각·조정기준·수집근거·원본 해시를 확보하고, `price_contracts`/거래세션 계약을 검증해야 한다. [실제 입력 계약](m5-input-contracts.md), [EOD 계약](eod-research.md)을 따른다. `supplied_scope_states=complete`만으로 자격 검사를 통과하지 않는다. 오래된 파일/캐시는 최근 완료 세션/시효 검사에서 보류된다. Yahoo 제한 중 같은 서비스 host를 바꾸는 우회 경로로 사용하지 않는다.

검증된 별도 공개 공급원 계약과 표본은 이번 입력에 없었다. 실제 Yahoo429 해제 또는 독립 공급원 검증은 operator 조건이며 Native는 실제 조회/요청을 하지 않았다. 합성 가격 게시 성공은 운영 가격 복구가 아니다.

## 검증·전환

`tests_terminal/test_price_reference.py`는 실제 mock 수집→독립 평가→저장 재읽기→게시→조회, 입력오류/정상0, 원래 시각 재사용과 null 목표/손절을 검증한다. `test_price_reference_ui.mjs`는 actual renderer의 개요/목록/상세를 확인한다. 기존 가격/429/경계·선택 EOD/auth/readonly 검사도 유지한다. [고정 인계](../../artifacts/recommendation-recovery-20260910-01/OPERATOR.md)를 참조한다. Chrome/시각수용·실제 추천 게시·실제 투자 수익은 별도이며 이번 로컬 테스트로 증명하지 않는다.
