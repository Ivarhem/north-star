# 기능 시드와 평가 경계

2026-09-18 / CR017. [상위 원칙](../../../../POLESTAR_PRINCIPLES.md)과 [작업 범위](task-specs/2026-09-18-modular-seeds.md)를 따른다. 시드는 재현 가능한 작은 기능 묶음이다. 동작 검사는 경제적 성과 판정이 아니다. 기존 기능을 보존하며 새 실행기·등록부·자동 승격을 추가하지 않는다.

| 단위 | 입력 → 출력 / 주요 책임 | 독립 검사 모듈 (`tests_terminal.` 접두사) | 이후 실제 평가 |
| --- | --- | --- | --- |
| 출처·시세 | 공급자 응답·정책 → 검증된 가격/보류; kis_prices, policy | test_kis_prices, test_prices, test_provider_throttle | 유효 관측 비율, 요청 비용·429·개입 시간 |
| 연구 가격 | 검증된 종가 → 불변 연구 계획; research_price_plan | test_research_price_plan, test_kis_research_levels | 후속20세션 평가는 별도 미구현 후보. 계획 생성≠성과 |
| 추천·게시 | 적격 후보 → 일일 고정 명단·게시 영수증; recommendation_selection, publication | test_daily_selection, test_publication | 선택/비선택 동일 후보군의 후속 관측·비용, 자동 승격 없음 |
| 가격 관측 | 검증된 후속 종가·고정 판단 → 관측/대기/보류 | test_observation_units, test_autonomy | 자료 성숙도·기준 변경 비율; 가격 변화≠체결 손익 |
| 합성 모의 실행 | 고정 요청 → 체결·현금·포지션; paper_simulation와 순수 회계 모듈 | test_paper_simulation, test_paper_rounding | 실입력/기간/비용이 정해진 평가 전에는 경제 성과 미확인 |
| 합성 반복·복구 | 유한 계획·입력 슬롯 → 회차/복구 상태; paper_runner | test_paper_repeat, test_paper_command_guard | 실제 운영의 개입·복구 부담은 별도 관측 |

실행 예: `python3 -B -m unittest tests_terminal.test_observation_units tests_terminal.test_autonomy`. 같은 방법으로 필요한 행의 검사만 실행한다. 공유 경계가 바뀌면 해당 소비자 검사까지 넓힌다. 최종 실행 결과·해시는 캠페인의 `artifacts/modular-seeds-20260918/verification.json`에 기록한다. 표 자체는 통과 주장이나 배포 지시가 아니다.

## 관측 단위의 새 경계

- `observation_sources.verified_points`: 정규화된 출처와 평가 정책을 검증한다. 수집·DB 접근·게시를 하지 않는다.
- `observation_model`: 검증된 게시 후보의 판단 생성과 가격 관측 계산. DB·게시·네트워크에 의존하지 않는다. 판단의 저장 시각은 기존 utcnow 의미를 보존한다. 검증되지 않은 임의 입력을 실제 근거로 승인하는 API가 아니다.
- `auto_performance.advance`: 기존 저장·재시작·게시 순서와 상태를 연결한다. 기존 함수 import는 호환용으로 유지한다.
- `selection_observations`: 계산 단위에 직접 의존한다. automatic-eod 운영 모듈을 끌어오지 않는다.

출처 검증은 계산 입력의 필수 경계다. 모듈 분리는 안전 검사를 선택적으로 끄는 기능이 아니다. 현재 웹·스케줄·DB 형식·문서 ID는 그대로다. 이 단위를 교체할 때 자동 관측과 추천 비교 양쪽의 계약을 검사한다. 삭제 시 두 소비자의 대체·보류 표현을 먼저 마련한다.

## 후보와 판정

기존 구현을 먼저 보존하고 위 검사로 시드를 확보한다. 각 단위의 유지/수정/보관/제거 판단에는 실제 근거·유지 부담·소비자를 기록한다. 이번 로컬 합성 검사만으로 운영 기능을 제거하거나 경제적으로 채택하지 않는다. 정상 버전은 이번 before/final 근거와 연결한다.

남은 기존 후보는 연구계획 후속20세션 평가, 실제 입력의 반복 평가(P2-B), 실거래(P3)다. P3는 별도 권한·위험 조건이 필요하다. 가장 작은 다음 후보는 고정 계획을 소비하는 독립 후속 평가기지만, 기업행사 비교 가능성·정확한 세션 경계·불변 관측 계약을 먼저 정해야 한다. 미확인 부분은 보류하며 기존 첫 후속 종가 관측을 20세션 성과로 바꾸지 않는다. 새 기능은 한 단위씩 범위와 수용 조건을 고정해 진행한다.

이번 개선 효과는 아직 미관측이다. 다음 실제 관측 기능 변경에서 변경 파일/공유 경계 수, 검증 시간, 회귀, 사용자 개입을 비교한다. 현재 측정 기준선이 없으므로 비용 절감 수치를 만들지 않는다. 후보가 없으면 안정 버전을 유지한다.
