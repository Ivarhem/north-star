# CR-011 추천 가시성·공통 terminal 가독성

로컬 구현·합성 검증·고정 인계를 완료했다. 추천 summary 바로 아래에 결과/상태가 항상 존재하고 추천목록을 주CTA로 유지한다. 유효 추천이 있으면 카드가 보조 이슈/급등주 타일보다 먼저 나온다. 최초429 실패에는 “가격 자료를 받지 못해 추천 분석을 완료하지 못했어”와 최근 시도 실패를 표시한다. 정상0/현재/과거보존/만료/조회미확인을 구분하며 가짜 추천·가격을 만들지 않는다.

## 시간·상태와 실제 미해결 원인

query는 기존 operations의 동일 pipeline_run_id·실행시작·cleanup/lock해제와 시각순서가 확인된 완료영수증만 attempt_completion으로 연결한다. 이 값과 current.published_at을 최근 시도 완료·마지막 게시로 표시한다. 원래 run_completed_at은 실제 생산 경로에서 수집 묶음 완료이므로 전체 시도 완료로 쓰지 않는다. 원래 analysis_completed_at을 최신회차 완료로 대체하지 않는다. current=null은 게시 없음, 필드/조회가 미확인이면 미확인이다. partial은 일부 게시로 표시한다. retry_at는 요청 제한 해제 기준이며 예약·자동복구가 아니다. 오래된 제한은 “호출 제한 기록”으로 표시하고 현재 쿨다운 지속으로 단정하지 않는다. 현행 timer projection이 없으므로 정적 next_execution_at를 사용하지 않는다. 기존 상태 projection만 좁게 확장했고 canonical 기록/결과/TTL은 그대로다.

사용자 제공9/14 01:06UTC 관측상9/11~13 일일회차는 각각 첫Yahoo429와11요청중단, 추천/급등주 입력실패·0기록·포인터없음, 이슈300/298/298이었다. process0은 추천 성공이 아니다. operator가3개UI파일의운영/작업사본SHA일치를확인했다는사실과 이번 전체107 기준선 대조를 구분한다. Native는 운영조회/시세요청을 하지 않았다. 공급원복구는 미해결이다.

## 공유 UI와 보호

tokens/components에서 제목·보조메타·가격숫자/통화·상태와 본문·버튼/아이콘의 계층을 정리했다. 추천 요약은 강조 경계, 실패는 별도 상태색, 본문은 읽기 카드, 보조타일은 낮은 강조로 구분한다. 가격값/통화는 markup만 분리했다. 원래 연구 목표/손절·20일/2R·입력/거래일·분석시각·최초바인딩·원문/반대근거를 보존한다. 고정높이/불필요공백은 없다. desktop1/2/3열, 모바일1열, max3·전체목록20·검색/상세복귀는 유지한다.

runtime 변경은 components.js/views.js/tokens.css와 query.py 네 파일이다. 나머지 terminal/config 해시가 동일하며 자격/선정/출처/달력/TTL/429/분석/저장/게시/DB schema/바인딩/주문/회계/auth/실행기를 바꾸지 않았다. query의 추가 SELECT는 동일 회차 실행완료만 표시하는 projection으로 readonly와 원래 결과를 보존한다. 기존 빈scope전부생략·기사주CTA·공통CSS무변경 제약은 사용자 요청으로 PRD CR-011에서 대체했으며 이전증거를삭제하지않았다.

## 검증·고정·운영 인계

최종 fresh fixture의 actual renderer/app51개 및 시각 projection3/readonly-auth HTTP1개 통과. 초기51개와 문구20개 통과 뒤 최종 소스 추적에서 수집/실행 종료의 차이를 발견해 보완했다. 새 회차 시각 fixture로51개와Python4개를 재검증했고 초기 로그도 보존했다. 반복 수는 고유검사 수에 중복집계하지 않았다. 298기사+최초실패·정상0·유효1/2/3·실패+과거성공·만료·미확인, 가격/시점/출처, 최대3·300전체검색/복귀, 성과·운영·로그인/조회실패를 검사했다. 명시19색상쌍의 최소대비는7.265이며 실제화면 접근성전체검사로 부르지 않는다. 실제 renderer HTML12개와 합성fixture를 고정했다.

후보110개, 직전layout-01 대비15개 변경. Manifest `5038703afb0b05019c2de3f15c91c110fbee2a17adaa81058967df9dae788462`, archive `a9abfdb58e6accfe33f0a812d08b533adc79d3de6842a055839832e522bc08fe`. source-only archive와patch/rollback 전체해시검증통과. 이전source/증거/status를보존했다. 산식/회계/runner 전체회귀는반복하지않았다.

Chrome77case(기존38+새상태/공유화면39)와1440/390/200%근사·실제200%확인절차를인계한다. Native는알려진Chrome차단을재시도/설치/우회하지않았다. release_ready=false이며 실제브라우저수용·운영배포·가격공급복구·실제추천게시·투자성과는모두별도미검증이다. 운영배포·서비스/예약·계좌·실주문·외부호출·메시지·권한/예산/카운터변경은없다.

[검증](artifacts/recommendation-visibility-20260914-01/validation-results.json) · [최종manifest](artifacts/recommendation-visibility-20260914-01/final-candidate/source-manifest.json) · [변경목록](RECOMMENDATION_VISIBILITY_CHANGED_FILES.json) · [실행/시각/rollback·producer추적](artifacts/recommendation-visibility-20260914-01/OPERATOR.md) · [PRD](paper-trader/docs/PRD.md).
