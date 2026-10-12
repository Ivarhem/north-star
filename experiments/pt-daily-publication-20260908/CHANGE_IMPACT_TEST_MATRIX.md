# 변경 영향별 검사

| 변경 | 최소 검사 | 다른 계층 불변 |
|---|---|---|
| 분석 알고리즘 | 순수 분석/원문 연결/반대근거 | HTTP·UI 수정 불필요 |
| 신선도/기사 기간 | 정책/만료/재게시 | 화면 계산식 없음 |
| 수집원 | 어댑터/중복/원문 정밀도 | 게시/조회 독립 |
| 게시 | DB 분리·원자성·멱등·역순·last-good | GET 쓰기 금지 |
| 실행 제한 | 중지/중복/자식 종료/timeout | 분석 판단 독립 |
| UI 규격 | 토큰/실제 렌더/키보드 | 데이터 자격 불변 |
| 성과 | 판단 이후 가격/수수료/미확인 | 미래 정보 혼입 금지 |
| 이관 | 원본 hash/opaque 보존/상한 페이지/취소·재시도/rollback | 원본 DB 무변경 |

최종 통합에서 공개 계약과 의존 위반 검사 확대. 기존 111개의 watch/research_watch 차이는 구형 검사 기록으로 보존하며 새 제품 실패를 그 항목으로 묶지 않는다. 브라우저·실제 Linux 검증 불가 환경은 별도 미검증 항목으로 operator에게 인계한다.

## M5 이번 후보의 선택 검사

| 보완 | 검사 | 재실행하지 않은 경계 |
|---|---|---|
| F1 archive | test_archive, test_product HTTP·원형 보존, Node history, operator browser page-next | 실제32GiB 사본 미접근 |
| F2 가격/자격 | test_prices 실제 CLI+mock 응답, test_publication 원자성·재처리·0/실패, test_boundaries, 기존 RSS | 실행기 코드·중지 config 불변; 이전 실제Linux 결과는 operator 증거 |
| F3 사건/UI | test_events, 새 fixture Node21, 수정된 offline browser harness | tokens.css 규격 불변; 새 실제 렌더는 operator 재검증 |

기존43개 운영 연결 전 후보의48/17/28/native200%7 통과는 사용자 인계 증거다. 새 후보의 로컬49개 영향 검사/Node21 결과와 섞지 않는다. 새 브라우저·Ubuntu 결과는 operator가 별도 기록한다.


## F4 변경 영향

| 변경 | 최소 검사 | 운영 추가 검증 |
|---|---|---|
| EOD·매 회차 달력/수집 | test_autonomy, test_prices, test_acquisition | SDK4.13.2 실제 날짜, 공개 응답/시장 계약 |
| 자동 판단·세 커밋 복구 | test_autonomy, test_publication | Python3.12 제한 회차·다음 완료 관측 |
| readonly/API 경계 | test_boundaries, test_product | 기존 auth/proxy 배포 경계 유지 |
| EOD/비용/last-valid UI | 새 자동 fixture + test_ui.mjs | browser.mjs --autonomy-only |
| 변경 없는 실행기/아카이브/CSS | hash 불변 확인 | 이전 독립 QA 증거를 구분하여 보존 |


| 뉴스 연결 변경 | 관련 검사 |
|---|---|
| 원문 회사명·모호함·위조·양방향 API | test_news_link, test_acquisition, test_events |
| 실제 게시 확인시각·정정 이력 | test_news_link, test_autonomy, test_publication |
| 범주/HTTP/readonly 회귀 | test_boundaries, test_product, test_prices |
| 기업/사건/가격 시각·archive 간격 | 새 base/autonomy/news fixture + Node31, operator browser --news-only9 |

기존 OS 실행기·캘린더 SDK·archive 저장 엔진·CSS 토큰은 이 변경에서 수정하지 않았다. 최초 오류와 후속 수정 결과를 각각 보존한다.
