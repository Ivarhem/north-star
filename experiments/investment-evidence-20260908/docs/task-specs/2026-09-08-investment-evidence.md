# 투자 근거 분석 구현 명세

승인 범위와 완료조건 원본: [GOAL_BRIEF.md](../../GOAL_BRIEF.md).

- compact latest_artifacts와 state/latest의 추천·시장 이슈·뉴스 이슈·mover를 읽는다. 계좌/주문 입력은 제외한다.
- 별도 분석 SQLite에 출처별 개정, 최초 관측·수락·생성시각, 추천시각 및 이전 스냅샷을 보존한다.
- upstream 기술값을 사용하고 중요도/영향, 연관/인과, 사전/사후 맥락을 구분한다.
- 동일 입력 무분석, 동시성 직렬화, 실패 시 전체 완료본 보존, 범위별 coverage와 신선도 상태를 검증한다.
- 기존 모니터에서 세 범위와 추천 상세를 연결하고 안전한 URL/텍스트 및 모바일 렌더링을 검증한다.
- stdlib unittest, 기존 관련 검사, 합성 fixture smoke, baseline hash 변경 manifest, 배포/롤백 지침을 제공한다.
- 운영 적용은 coordinating operator 담당. 주문·스케줄러·gate 변경은 제외한다.
- 롤백은 manifest 파일만 배포 직전 백업으로 복구하며 분석 DB는 보존한다.

## 승인된 구현 리뷰 investment_evidence_review_20260908_01

- best-rank 중복 제거 이후 direction 태그가 달라도 실제 등락률 5% 이상인 관측만 급등 범위로 포함한다.
- 동일 URL의 누락을 병합하고 상충은 해당 출처 variant로 격리한다. 다른 관측과 마지막 전체 완료본을 보존한다.
- scout minute ID를 안정된 semantic identity에 연결하고 실행 provenance를 별도 누적한다.
- 계산/재사용 성공과 현재 자료 유효성을 분리한다. 컨테이너·개별 값·어제 완료본의 시점을 확인하고 오래된 no-op가 마지막 실제 성공시각을 갱신하지 않게 한다.
- research_watch_items의 연구 전용/승인 불가와 실제 surface_exclusion_reasons를 보존한다.
- 최초 수락 사유/수집 정보집합을 고정하고 뒤늦은 사유·기사 개정을 사후 맥락으로만 추가한다.
- 실제 브라우저 실행이 sandbox에서 막히면 지정 binary의 standalone 명령·fixture·실패 보고서를 남기고 시각 QA를 주장하지 않는다.

## 승인된 UI 리뷰 investment_evidence_review_20260908_02

- 리뷰01 데이터 정합성 수정은 그대로 보존하고 화면/harness/test만 변경한다.
- 390px 기본 카드의 명시적 제목 대비 >=4.5:1, 기업/티커·핵심 실제 관측·해석·상충/재검토·연구/누락 표시를 검사한다.
- 모든 지표·계산식·모듈 경로·원본 값/시각/정밀도·개정·gate 이유는 native details로 펼칠 수 있게 보존한다.
- KST compact instant와 날짜만/시점 미상을 구분하고 오래된 자료/이전 완료본/마지막 유효 성공을 기본 표시한다.
- 키보드 harness는 동일 연결 summary/details와 focus, 실제 Enter, event/render 완료, visible provenance 및 사후 시점 분리를 검사한다. 강제 open/키보드 검사 제거로 우회하지 않는다.
- 기본 DOM/CSS 회귀와 core/route/UI 계약을 실행하고, sandbox browser startup 실패는 미검증으로 남겨 운영자가 frozen manifest 파일로 재실행한다.
