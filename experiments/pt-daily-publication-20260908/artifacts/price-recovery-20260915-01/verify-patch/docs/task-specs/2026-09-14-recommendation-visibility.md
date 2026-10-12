# CR-011 / PT-002·003·010

GOAL_BRIEF.md의 추천 상시 노출·상태 시각·공통 가독성 보완만 수행한다. 공급자429·뉴스를 가격으로 대체 불가·정상 host 중단은 사용자 제공 운영 관측이며 시장 입력 복구는 별도다.

수용: 추천 summary→항상 존재하는 추천 결과/상태→보조 scope 순서, 추천목록 주CTA 유지. 입력실패/정상0/현재/과거/미확인 구분. 시도 완료는 정확한 pipeline_run_id가 일치하고 cleanup이 확인된 operations 실행 영수증의 completed_at projection, 마지막 게시는 current.published_at(커밋 영수증 projection), 없거나 미제공이면 없음/미확인. 분석 원본 시각을 시도 완료로 둔갑시키지 않는다. retry_at는 요청 허용 하한이지 예약이 아니다.

공통 tokens/components에서 제목·카드/요약/오류·가격·통화·메타·버튼의 계층을 정리한다. 1/2/3열·모바일1열, 가격/연구계획/출처/검색/상세복귀/20건목록은 유지한다. UI 전용 새 fixture와 actual renderer/app, 공유 화면·readonly/auth 영향만 검증한다. operator 1440/390/200% harness를 고정하며 Native는 Chrome 재실행/설치/우회하지 않는다.

실제 추적 결과 run_completed_at은 수집 묶음 종료였으므로 전체 시도 완료로 쓰지 않는다. query에 기존 operations의 동일 회차 영수증을 읽는 작은 readonly attempt_completion projection만 추가한다. 시각 순서·회차·cleanup이 확인되지 않으면 미확인이다. 분석/가격/선정/바인딩/게시/DB schema/권한/주문/회계/config는 변경하지 않는다. 이전 source manifest 대비 whitelist 변경·정방향/rollback·source-only archive를 검증한다. runtime state/DB/credentials는 bundle에서 제외한다. 배포/예약/시장/모델/계좌/실주문/메시지 없음.
