# CR018 — 실제 입력 기반 독립 모의 투자조직과 유한 개선 시험

Development location has moved to the isolated Ubuntu checkout; see [development handoff](DEVELOPMENT_HANDOFF_20261006.md) and [ownership record](development-ownership.json). This changes development coordination only, not the operating release, financial authority or historical CR018 evidence.

2026-10-06. 사용자가 승인한 현재 작업은 [제품 명세](paper-trader/docs/task-specs/2026-10-06-investment-loop.md)다. 이 사용자 세션이 기존 캠페인에서 native 경로로 구현·검증·승인 범위의 운영 반영을 맡는다. 새 runtime Goal이나 중앙 North Star 상태를 만들거나 수정하지 않는다.

## 목적과 현재 범위

성향별 독립 투자조직이 공통 가격·시장 상황·뉴스 근거를 바탕으로 판단하고, 모의 체결·현금·보유·청산·비용 포함 성과까지 연결한다. 기준군과 시장 상황 참고군의 3성향 조직을 같은 원금·비용으로 비교한다. 뉴스는 첫 시험에서 정보로만 기록한다. 실제 가격의 조정종가 참조와 기업행사 비교 가능성 미확인을 보존한다.

[최종 운영 반영](artifacts/investment-loop-20261006/closure-deployment.json), [실제 첫 입력](artifacts/investment-loop-20261006/first-production-input.json), 기존 cycle 자동 연결을 확인했다. 비교 종료가 운용에 적용되는 보완까지 333개 검사와 독립 검토를 통과했다. 이후 자연 거래일 체결과 경제적 효과는 아직 확인 대상이다. 코드가 존재하거나 서비스가 정상이라는 이유로 투자 목적을 완료 처리하지 않는다.

## 실행 경계

- `paper-trader/terminal/fund_loop.py`: 기존 source/calendar/registry/candidate 근거를 재검증하고 별도 SQLite 원장·고정 snapshot·조회 투영을 관리한다.
- `fund_model.py`: 기준/시장상황 참고 두 비교군의 독립 판단, 미래 세션 가정 체결, 비용·현금·포지션·전체 자본 계산. 위험 중단 및 비교 종료 뒤의 현금·손실·은퇴 자본을 초기화하거나 이체하지 않는다.
- `loop_trial.py`: 한 고정 가설, 이후 거래일 표본, 최소 근거, 관측/시간 예산과 명시적 채택·기각·증거부족 보관. 종료 근거는 고정하고 이후 운용 지표를 분리한다.
- 비교 종료는 `fund_loop`와 `fund_model.close_comparison`이 연결한다. 채택은 context, 기각·보관은 baseline을 남긴다. 비선택군 매수를 즉시 취소·차단하고 기존 보유는 이후 검증 종가에서 청산한다. 만료·입력 실패·중복 실행에도 종료 상태를 원자적으로 저장한다.
- 기존 수집 한도와 검증된 대상 안에서 보유·대기 종목을 우선한다. 기존 cycle 이후 독립 oneshot으로 연결하며 새 timer/LLM/감독 조직을 추가하지 않는다.
- 성과 기반 자동 자본 배분·조직 은퇴·재탄생은 이번 구현 완료 항목이 아니다. 현재 시험의 결과로 검토할 다음 후보로 남긴다.

## 보존할 계약

기존 추천 순위·이슈·급등주 게시, 연구 목표/손절의 비주문 의미, 합성 P1/P2-A, source/hash/calendar/TTL, 429/쿨다운·요청예산, readonly/auth·원자게시·잠금과 과거 원장을 유지한다. 결측·서로 다른 가격 기준은 평가 불가이며 손실이나 0으로 바꾸지 않는다. 첫 의도 이전 가격을 사후 체결하거나 패자 제거로 전체 성과를 부풀리지 않는다.

CR018의 명시 승인으로 과거 실제 입력 모의운용 제외를 이 별도 경로에서만 대체한다. 기존 시세 전용 운영 권한을 계좌·실주문·새 공급자·비밀 공개 권한으로 확대하지 않는다. 이미 승인된 보통 구현·검증·운영 단계마다 재승인을 요구하지 않으며 강제 도구 제어는 준수한다.

사용자의 최신 지시에 따라 실제 거래는 계속 비활성이다. 이후 충분한 비용 후 성과·손실·운영 안정성 근거로 실거래 검토안을 먼저 제안하며, 사용자의 별도 명시 승인 전에는 전환하지 않는다.

## 수용과 증거

관련 새 검사와 영향받은 기존 계약을 검증하고 독립 검토의 결함을 수정한다. 운영 변경 전 소스·설정·서비스와 새 원장을 백업하고 실제 첫 입력·중복 호출·상태 조회를 확인한다. 이후 체결·실험 효과는 자연 거래일의 새 자료를 기다린다. 기록은 `artifacts/investment-loop-20261006/`에 모으고 단일 `status.json`에서 현재 단계와 증거를 가리킨다.

[변경 전 CR014 지시](artifacts/investment-loop-20261006/before/GOAL_BRIEF.md)와 [당시 상태](artifacts/investment-loop-20261006/before/status.json)는 역사 근거로 보존한다. 과거의 Native/operator 분리와 특정 작업 제외를 현재 사용자 승인보다 우선하는 별도 작업으로 해석하지 않는다. 복구 때 새 모의 원장·실험 이력은 남기고 scoped 운영 연결과 변경 소스만 되돌린다.
