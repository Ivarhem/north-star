# 추천 가격 연결 복구 — CR-009 로컬 인계

분석가격·가격 기준일/시각·통화·원본 출처를 실제 게시 및 readonly 조회와 카드/상세에 연결했다. **운영 입력 복구와 숫자 목표/손절 복구는 미완료**다. Native는 확인 가능한 표시/저장 계약과 안전한 미산출 경로를 구현·격리 검증해 고정 인계한다. 추천 생성 전체 복구/배포/실제 수익 성공을 주장하지 않는다.

## 원인과 변경

사용자 제공 운영17:10/18:23KST 집계는 첫 Yahoo429+11개중지이며 수집 실패가 자격평가보다 먼저다. 이는 모든 종목의 자격 탈락이나 정상0이 아니다. provider_throttle의 host별429중지·영속쿨다운은 의도된 보호다. Native는 실제 요청·운영 확인을 하지 않았고, 이 보호/공급자/정책은 변경하지 않았다.

현재 producer.technical.last는 실제 마지막 close지만 analysis의 명시 레코드에는 별도 가격 projection이 없었다. price_reference가 이를 순수 투영하고 analysis_store는 원래 analysis/source metadata에 맞춰 보존한다. publication/query는 JSON 추가 필드를 기존 원자적·멱등 경로 그대로 전달한다. 이전 이력에 새 값을 소급 쓰거나 GET 계산을 추가하지 않는다.

개요/추천 목록은 종목 이름(공급자 미제공시 명시)·코드·분석가격·거래일·목표/손절의 미산출 사유를 표시한다. 상세에는 공급자 봉 시각, 마감, 수집, 분석 완료, 원래 숫자·통화/단위·조정기준·원본해시·분석 버전을 제공한다. 날짜를 자정 시각으로 바꾸지 않으며 신규 시세로 분석가격을 갱신하지 않는다. compact3/목록20/필터복귀와 이전추천/정상0/실패 구분은 유지한다.

구형 산식은 전략 target 최소/평균/최대, optimizer 채택, 변동성·시장·fund 합의와 stop 최댓값/정규화에 의존한다. 현재 transparent-trend-2는 이에 대응하는 입력/정책이 없다. 현재 전략에 검증된 목표/손절 산식이 없으므로 null과 명시 사유를 보존했다. 임의 비율·타 전략의 수치·기사 숫자로 채우지 않았다. 실제 숫자 목표/손절을 제공하려면 방향·기간·지표·공식/정밀도·정책 버전과 관련 검증의 별도 설계가 필요하다.

[원본 필드/생산자/소비/시점 추적표](paper-trader/docs/price-reference.md), [구형 소스 hash/범위](artifacts/recommendation-recovery-20260910-01/legacy-formula-trace.json), [수용 범위](artifacts/recommendation-recovery-20260910-01/TASK_SPEC.md)를 참조한다. PRD CR009/PT002·003·010에 현재 범위와 공백을 반영했다.

## 검증 사실과 한계

Python38개 고유 검사가 통과했다(37개 묶음+새EOD1, 경계1회 중복 재확인). 실제 합성 수집→생산→독립 자격→저장 재읽기→게시→조회 가격111/정상0, 통화·단위·시점/가격 부족, 원래 분석/수집시각 재사용, EOD지연미제공과15:30마감/수집 분리,429중지/새회차쿨다운/기존유효성과, auth/readonly/paper허위자격 거절을 확인했다. 수정 전후 모든 기존 추천 레코드 필드는 새 price_reference 외 동일했다.

실제 Node renderer/app40개가 통과했다. 최초 실행 스크립트가 기존 UI fixture환경변수를 누락해2개 파일이 로드되지 못했으며 그 실패 로그를 보존하고 설정 수정 후 다시 확인했다. 전체 회계/runner/32GiB archive 검사는 반복하지 않았다. 관련 보호 코드와 configs는 해시 불변이다.

실제 Chrome은 지시대로 재실행하지 않았다. 기존20개기능/배치+1440/390현재/과거/정상0/429가격8개, 총28개 harness와 실제 renderer HTML6개/합성 fixture를 제공한다. syntax만 로컬 확인했고 geometry/실Chrome/육안수용은 operator 미완료다.

## 복구 판정과 인계

| 항목 | 로컬 사실 | 운영/제품 잔여 |
|---|---|---|
| 입력 복구 | 기존 입력·429보호를 합성 검사 | 실제Yahoo 제한 미해결; 독립 공급원 계약/표본 미제공 |
| 정상 자격 판정 | 양성·정상hold0·실패/보류 구분 통과 | 실제 정상시세 뒤 판정 미관측 |
| 추천 게시 | 합성 수집→게시→readonly 조회 성공 | 운영 추천 게시 복구 미관측 |
| 가격 표시 | 분석가격/기준일/출처와 정직한 목표·손절 미산출 표시 | 목표/손절 숫자 산식 공백, 실제Chrome/UI수용 미완료 |

기준96개 → 후보101개, 변경15개. Manifest `bf647f9921bde37bd8530d7dbbbc5bd4556c1891076a28bce060f153d74389bd`. Patch/rollback/archive/전체해시 검증 통과. 이전96후보와 기존검증은 보존했다. 새 DB/외부의존/정책·일정 변경은 없다.

[검증](artifacts/recommendation-recovery-20260910-01/validation-results.json) · [변경](RECOMMENDATION_RECOVERY_CHANGED_FILES.json) · [고정 후보](artifacts/recommendation-recovery-20260910-01/final-candidate/source-manifest.json) · [실행/롤백/운영 판정](artifacts/recommendation-recovery-20260910-01/OPERATOR.md).

운영자에게 이미 소진한 진단재시도의 반복을 요청하지 않는다. 추후 승인된 검증도 쿨다운/예약충돌 조건을 지키는 기존 정상회차 하나로 제한한다. 배포·운영 UI 반영·실제계좌/주문·수익성은 Native가 수행하거나 확인하지 않았다.
