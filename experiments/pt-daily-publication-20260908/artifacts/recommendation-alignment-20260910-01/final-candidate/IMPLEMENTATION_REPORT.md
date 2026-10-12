# CR-010 연구 가격 시나리오·불변 기록 인계

최종 자동 투자·경제적 자유 목적의 중간 검증 기능으로 추천·가격/기준일·목표/손절·근거·시장동향을 PRD에 정렬했다. 이번은 **research-close-low20-2r-v1 공식·최초 기록·게시/조회/표시 구현과 격리 검증 완료**다. 실제 입력 복구/추천 생성/배포/투자성과와 이후20세션 결과비교는 완료되지 않았다.

## 구현과 저장 계약

P=실제 최신완료 종가, S=분석일 포함 기대20완료세션 종가 최저, R=P−S>0, T=P+2R. 합성 예 P125/S100/T175를 실제 mock 수집→생산→검사→저장 재읽기→원자적 게시→readonly API→renderer로 연결했다. 20/2R은 초기 연구 선택이며 legacy optimizer/auditor/fund 복원이나 수익성·예측·주문 가격이 아니다. 기존 추천 조건/순위/주문은 이 값을 소비하지 않는다.

원본hash·EOD price_basis/통화/세션/시각을 확인하고 최신20창이 기대세션과 정확히 일치할 때만 계산한다. 19개, 중복/역순/누락/미래/미완성, 불량가격/기준, 알려진split 비교불가, R0, 소수6자리 및 실제숫자표현 관계붕괴는 정확한미산정이다. 종목 추세를 전체시장동향으로 표현하거나 없는근거를 만들지 않았다. 기존 사실·반대근거·관련분석/원문/시점 접근을 보존했다.

기존 analyses.payload에 버전+record ID별 연구계획을 동일 BEGIN IMMEDIATE 트랜잭션에서 최초 한 번 추가한다. 원래input/metadata와 기존candidate/generation은 바꾸지 않는다. 계획 생성은 실제 최초 저장시각, 분석/수집/거래일은 원래시각이다. 원래101소스가 만든 합성DB에서도 부가키 첫바인딩과 재시도불변을 확인했다. DDL/migration/GET계산은 없다. 향후20세션 관측기준만고정했고 미래성과는 생성하지 않았다.

[계약·모듈/후속완료기준](paper-trader/docs/research-price-plan.md), [PRD](paper-trader/docs/PRD.md), [작업수용](paper-trader/docs/task-specs/2026-09-10-research-price-plan.md)를 참조한다. 내부Goal objective는get_goal에서이전P2-A문구를관측했으며 수정하지않았다. 실행GOAL_BRIEF/PRD는정렬했고operator config는읽거나변경하지않았다. 권한/예산/누적사용량/카운터 조작은없다.

## 실제 검증

Python43개 고유검사, Node43개 통과. 미산정의 산출시각 null 연결 보완뒤15개와 최종숫자표현검사보완뒤8개를 중복확인했다. HTTP는 고정P/S/T/plan의동일응답·무인증401·DB불변·GET계산/외부요청없음을확인했다. source101대비raw producer/게시outcome/기존추천필드가같고 새연구계획 및명시가격수준필드만달랐다. 전체회계/runner/실브라우저를반복하지않고 해당순수모듈해시와소비경계검사를유지했다.

초기2실패는검사fixture가서로다른보호조건을동시에건드린것이었다. 누락거래일의마감불일치를분리했고새입력의시각을앞선게시뒤로맞췄다. 원래로그를보존했고가격시점/게시역전보호를완화하지않았다. 실제 큰정수/부동소수표시에서S/P/T가같아지는경계도미산정으로검사했다.

현재/지난숫자계획·19개미산정·정상0·429의actualrenderer HTML과fresh합성fixture를고정했다. 기존20UI기능/배치+1440/390연구상태10개로Chrome30개를제공한다. workerChrome은알려진SIGABRT때문에재실행/설치/우회하지않았고geometry/육안수용은operator대기다.

## 고정 후보와 운영 한계

후보107개. 101개대비16변경, 운영96개대비누적21변경. Manifest `5b15db4f9f93d6c3802412d394130d4fa3d9426a39bb42ee9fb60a06e3949bf9`. 두기준patch/rollback/archive/전체해시검증통과. 이전101/96고정본과증거는보존했다. `prices.py`, 공급자·달력/TTL·429·자격·auth/query·paper/order/accounting·실행기·configs는101대비해시불변이다.

사용자제공운영17:10/18:23KST Yahoo429+11중지·기사299게시를구별해기록한다. US8/KR4대상/쿨다운/예약은변경하지않았다. 실제입력복구나검증된독립공급원은아직없다. 오래된legacy가격을새입력으로쓰거나외부호출/반복재시도를하지않았다. 운영자승인된Chrome/배포/입력검증은operator책임이다. 이후20세션결과비교→기존모의체결·비용·성과연결은다음검증범위이며이번에구현완료라하지않는다.

[검증](artifacts/recommendation-alignment-20260910-01/validation-results.json) · [두기준변경](RECOMMENDATION_ALIGNMENT_CHANGED_FILES.json) · [최종manifest](artifacts/recommendation-alignment-20260910-01/final-candidate/source-manifest.json) · [실행/rollback/운영인계](artifacts/recommendation-alignment-20260910-01/OPERATOR.md).
