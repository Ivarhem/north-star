# CR-011 추천 상시 노출·공통 가독성 인계

Native 구현/격리검증과 실제 Chrome 수용·운영배포·가격 공급 복구·실제 추천 게시는 각각 별도 상태다. 공급자429는 여전히 미해결이라는 사용자 제공 관측을 유지한다. 기존 보호/자격/정책/달력/TTL/바인딩/주문/회계/configs는 변경하지 않았다. query에는 기존 실행 영수증을 정확한 회차로 대조하는 readonly 완료시각 projection만 추가했다.

## 변경과 교체된 기준

추천 요약 바로 뒤에 추천 결과/상태가 항상 존재하고 추천목록 주CTA를 유지한다. 현재 추천 카드는 보조이슈/급등주 타일보다 먼저 온다. 빈 추천은 설명만 남기며 가짜 카드/가격은 만들지 않는다. 이슈/급등주는 기존 max3 미리보기와 전체목록20·검색/상세복귀를 유지한다. 추천 영역은 목록에서도 실패/상태를 보여준다.

공통 제목·메타·버튼/아이콘·가격숫자/통화·상태/본문 패널의 표현을 tokens/components에서 정리했다. desktop1/2/3열·모바일1열을 유지하고 고정높이/공백확대로 균형을 만들지 않는다. 기존 ‘빈 scope 전부 생략’, ‘기사 주CTA’, ‘공통 스타일 무변경’은 이번 명시 승인으로 대체했다. 이전 후보의 증거와 기대값은 baseline에서 보존한다.

## 시각/상태 producer → consumer 추적

| 표시 | 실제 기존 경로 | 의미 |
|---|---|---|
| 최근 시도 완료 | execution.supervise → CLI가 cleanup 후 operations.last_attempt 게시 → query의 pipeline_run_id·cleanup·시각 대조 → attempt_completion → scopeTimeline | 동일 회차 실행 완료. 수집 묶음 run_completed_at/원래 analysis_completed_at으로 대체하지 않음. 근거 없으면 미확인 |
| 마지막 게시 | publication.confirm_commit의 committed_at → query._scope.current.published_at → scopeTimeline | 실제 커밋 관측 기준. partial은 일부 게시 표시. current=null은 없음, 필드 미제공은 미확인 |
| 원래 분석/가격 기준일 | candidate/record의 원래 분석 및 price_reference → 기존 상세/가격 표시 | 재시도 시각으로 교체하지 않음 |
| 제한 하한 | provider_throttle.receipt의 retry_at/retry_basis/provider_retry_at → input_reasons → inputReason | 요청 제한 해제 기준과 원래 근거. 예약/자동복구 아님. 현재 쿨다운 지속으로도 단정하지 않음 |
| 현재 추천 수 | query의 각 record.current_validity → recordCounts | current만 집계. group eligible_count·process0으로 성공/추천을 만들지 않음 |

추적 과정에서 run_completed_at은 수집 종료임을 확인했다. 기존 operations에서 이 pipeline_run_id의 실행이 시작됐고 cleanup/lock 해제와 완료시각 순서가 확인된 경우에만 query가 attempt_completion을 추가한다. canonical attempts/기록/결과는 수정하지 않으며 새 DDL도 없다. 다른 회차·미완료·미래·게시시도 이전·시각 미제공은 미확인이다. 입력 실패·정상0·정책보류·현재유효·지난자료·조회미확인을 구분한다. readonly 데이터에 현행 timer 증거가 없으므로 next_execution_at를 표시하지 않는다.

## 격리 재검증

고정 `final-candidate/source`에서 기존 허용 Python/Node를 사용한다. `PT_VISIBILITY_QA`는 허용된 **새** 합성 폴더로 지정한다. 설치/외부 API/모델 요청은 없다. Native에서 Chrome을 재실행하지 않는다.

```sh
PYTHONDONTWRITEBYTECODE=1 python -B -m tests_terminal.build_research_plan_fixture "$PT_VISIBILITY_QA/generated"
node tests_terminal/ui_recommendations_fixture.mjs "$PT_VISIBILITY_QA/generated" "$PT_VISIBILITY_QA/ui"
PT_TERMINAL_FIXTURE="$PT_VISIBILITY_QA/ui" PT_RECOMMENDATIONS_FIXTURE="$PT_VISIBILITY_QA/ui" node --test tests_terminal/test_visibility_ui.mjs tests_terminal/test_recommendations_ui.mjs tests_terminal/test_recommendations_app.mjs tests_terminal/test_research_plan_ui.mjs tests_terminal/test_price_reference_ui.mjs tests_terminal/test_ui.mjs
PYTHONDONTWRITEBYTECODE=1 python -B -m unittest tests_terminal.test_visibility_timing tests_terminal.test_research_price_plan.ResearchPlan.test_authenticated_readonly_http_returns_same_fixed_plan -v
node --check tests_terminal/browser.mjs
PT_TERMINAL_FIXTURE="$PT_VISIBILITY_QA/ui" EVIDENCE_CHROME="$PT_EXISTING_CHROME" node tests_terminal/browser.mjs "$PT_VISIBILITY_QA/browser" --visibility
```

새 visibility fixture는 429 최초미게시+기사298, 정상0, 유효1/2/3, 실패+이전성공 보존, 만료, 미확인이다. UI packet 복제는 합성 geometry용이며 실제 추천/성과로 게시한 자료가 아니다. 원래 producer→query로 만든 합성 가격/연구계획 fixture도 함께 사용한다. `.next_execution_at=9/10`의 과거 값이 현재 예약처럼 보이지 않는지 검사한다.

Chrome `--visibility`는 기존38개와 신규39개(8상태+탐색/상세/성과/운영+추천CTA, 1440/390/640 CSS px)의 총77case다. 640×400/scale2는1280의200%에 대한 CSS viewport 근사다. operator는 기존 허용 브라우저의 **실제200% 확대**도 직접 확인하고 근사 검사를 네이티브 확대 증거로 대체하지 않는다. 새 가격 span/통화, 긴 원문/상세, 오류와 본문 구분, 버튼/포커스·수평넘침/가림·모바일 가독성을 확인한다. 스크린샷·geometry·runtime errors·자산 요청을 남긴다. UI 수용 전 release_ready=false다.

## 고정/적용/rollback

직전 layout-01 manifest `75e13b9a9f077279949a054873ae4833bbeb577b3340962d61a84c6e614f0d9f`와 비교했다. `CHANGED_FILES.json`, `patch.diff`, `rollback.diff`는 이 기준 전용이다. 해당 source manifest와 일치하는 운영 후보인지 operator가 먼저 확인한다. 다르면 강제 적용하지 않는다. 패치/역패치를 격리 사본에 `patch -E -p1`로 검증했다.

source archive는 이전 명시 source 목록과 이번 승인된 문서/검사 파일만 포함한다. DB, runtime state, logs, credentials, 계좌/원장·운영 원본은 제외한다. fixture DB는 별도 합성 폴더이며 source archive에 포함하지 않는다. DB migration/기록 변환 없이 source rollback하며 저장된 계획·주문·성과는 삭제/재계산하지 않는다.

Native는 운영 배포/서비스 재시작/시세 요청/쿨다운 초기화/UA·호스트 교체/예약변경/계좌·실주문/메시지를 수행하지 않았다. operator는 승인된 후보 검증 후 반영을 계속한다. 마지막 실제 관측은9/11~13 매일 첫Yahoo429+11중지, 추천/급등주0·실패, 이슈300/298/298 게시다. UI 구현이 이 입력 장애를 해소했다고 보고하지 않는다.
