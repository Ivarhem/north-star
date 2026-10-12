# UI 기능 보존 목록

권한: `owner_chatgpt_20260908_pt_ui_readability_priority`. 기준은
`references/UI_BASELINE.json`의 phase2 완료본 283개 파일이다. 모든 패널은 기존
DOM 한 곳에서 렌더링한다. 주 탐색은 네 목적지이고, 관련 상세 링크는 기존 상세
패널을 선택한다. API를 복제 호출하는 별도 화면은 없다.

브라우저 검토 후 scope는 상단 3개만 표시/키보드 진입점으로 삼는다. 패널 내부의
기존 버튼은 hidden programmatic alias로 남아 legacy 선택 경로를 보존한다. 상단
컨트롤이 없는 내장 화면에서는 내부 3개가 표시된다. 18개 화면/필터는 제거하지 않았다.

기존 `#overview` 등 9개 해시는 유지한다. 상세 목적지는 원래 별도 해시가 없었으며
`#details`와 `paper_trader_detail_tab` 선택 상태로 복귀한다. 신규 탐색은 ARIA tab이
아닌 이름 있는 navigation 버튼과 `aria-pressed`를 사용하므로 Tab/Shift+Tab,
Enter/Space로 조작한다. 원래 메뉴 selector는 제거하지 않았다.

| 기존 selector / 문구 | 새 위치 | 보존된 필터·핵심 동작 | 로컬 검증 |
| --- | --- | --- | --- |
| `[data-tab=overview]` 추천 | 오늘 분석 → 추천 목록 | `#market-filter` KR/US 저장, 추천·보류·차단 카드, 종목 상세·근거 연결 | 도달/selector 확인, 보호 회귀 |
| `[data-tab=evidence]` 투자 근거 | 오늘 분석 → 추천종목·이슈·급등주 / 분석 근거 | 세 scope, 정확한 티커, 이력 select, 부분본, 새로 확인, 출처/정정/원본; 명시 시장 필터·관련 분석 복귀 추가 | rich DOM 6개, 재사용/복귀 검사 |
| `[data-tab=portfolio]` 내 포트폴리오 | 모의 운용 → 내 포트폴리오 | `#portfolio-holding-list`, 판단 이유·보유 상세·참고 비중·신뢰도; 실주문 불가 유지 | 도달/기존 portfolio 회귀 |
| `[data-tab=funds]` Fund 엔진 | 운영 상태 → Fund 엔진 | 엔진 지표·판정, `#fund-performance-extra` | 도달/원래 target 보존 |
| `[data-tab=fund-inventory]` Fund 자산 | 모의 운용 → Fund 자산 | 선택 fund·보유·거래·운용 프로파일, `#fund-performance-cards` | 도달/기존 card contract |
| `[data-tab=validation]` 성과관측 | 성과 검증 → 성과관측 | 이전/다음 20일, 관측 완료/대기, 원래 평가일과 수익률 정의; 빈 지표 disclosure | 도달/empty↔rich 회귀 |
| `[data-tab=org]` 조직 | 운영 상태 → 조직 | 상태/queue/lifecycle, 우선 병목·관찰·조직 진단과 제안 상세 | 도달/상태 회귀 7개 |
| `[data-tab=symbols]` 종목검토 | 오늘 분석 → 종목검토 | `#universe-search`, market/status/sort, 종목 선택·검토·이력·패널 크기; 기존 수동 편입 컨트롤 | 도달/selector 보존; 변경 동작 실행 안 함 |
| `[data-tab=details]` 상세 | 운영 상태 → 상세 | 아래 9개 canonical 패널 및 선택 복원 | 9개 도달/패널 단일 선택 |
| `[data-detail-tab=fund-trades]` Fund 거래이력 | 모의 운용 → Fund 거래 상세 | `#fund-trade-filter`, `#fund-trade-table` | 도달; 운영 상세에도 기존 선택기 유지 |
| `[data-detail-tab=validation-raw]` 사후성과 근거 | 성과 검증 → 사후 근거 상세 | audit-result/symbol 필터, audit/outcome/funnel/calibration/coverage | 도달/target 보존 |
| `[data-detail-tab=strategy-raw]` 전략 관측 | 성과 검증 → 전략 관측 | strategy-search/status-filter/sort, pool 지표와 카드 | 도달/target 보존 |
| `[data-detail-tab=research-raw]` 리서치 실행 | 운영 상태 → 연구 실행 | research-metrics/promoted-table | 도달/target 보존 |
| `[data-detail-tab=org-raw]` 조직 실행 | 운영 상태 → 조직 실행 | org-metrics/roles-table/agent-strategy-cards | 도달/target 보존 |
| `[data-detail-tab=universe]` Universe | 운영 상태 → 분석 대상 종목 | universe-cards/curator-table/scout-table, 종목검토의 검색·필터 유지 | 도달/target 보존 |
| `[data-detail-tab=disclosures]` 공시 | 오늘 분석 → 공시 자료 | disclosure-feature-table/disclosure-table, 원문 연결 | 도달; 운영 상세에도 기존 선택기 유지 |
| `[data-detail-tab=walkforward]` Walk-forward | 성과 검증 → 워크포워드 검증 | walk-forward-table, 기존 결과/기간/정의 | 도달/target 보존 |
| `[data-detail-tab=backtests]` Backtests | 성과 검증 → 백테스트 | backtest-runs-table, 과거 모의 결과 | 도달/target 보존 |

`/paper-trader/monitor`, `/paper-trader/monitor-mobile-live`, root-path,
`/paper-trader/users`, logout와 기존 POST 컨트롤의 목적·권한은 유지한다. 테스트는
수동 편입, 검토 생성, 매수/매도, 로그아웃 등의 실제 외부/운영 변경을 실행하지 않는다.
이 inventory의 도달 검사는 제품 navigation 코드를 실행한 구조/DOM 검사다.
실제 키보드/화면 배치는 Chromium SIGTRAP 때문에 미검증이며 operator harness에
18개 목적지, scope 이동, 클릭/Enter/Tab 복귀 검사를 포함했다.
