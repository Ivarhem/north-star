# CR013 review-01 구현 인계 — 2026-09-15

UR01~04의 로컬 구현·격리검증·새 고정 인계를 완료했다. 첫140파일 후보와 초기 로그는 보존했고, 변경은 첫후보 대비21개 / 실제 운영126 대비37개다. 새 후보146파일의 manifest는 `f8d5c26d13853f64f94a9f23d8fb5da2a507197dac15b8a92fa3776b8438c901`, source archive SHA는 `2606677492fb458d737edeadd9d2102036f04cdeaf10cd2e28bd35acfac422d6`다.

[고정 후보·명령·두 기준 patch/rollback](artifacts/universe-restoration-20260915-01/review-01/final-candidate/OPERATOR.md) · [변경 목록](artifacts/universe-restoration-20260915-01/review-01/final-candidate/changed-files.json) · [검증 결과](artifacts/universe-restoration-20260915-01/review-01/final-candidate/validation-results.json) · [진행 기록](UNIVERSE_RESTORATION_PROGRESS.json).

| 결함 | 수정한 실제 경계 | 검증 |
|---|---|---|
| UR01 숫자 전용 국내코드 | universe_master v2의6영숫자/공식ISIN·귀속→기존 dynamicKIS→원문재검증/저장/조회 | 공식2604보통주 중56영숫자가 regex만으로 빠지지 않음;25개 복원. 합성0120G0.KS 가격/게시와 잘못된코드·시장변조 거절 |
| UR02 관리/정리 위험 소실 | registry에 원필드/raw값/yes·no·unknown, 지원범위와instrument의독립조건 | oracle 전체플래그 분포 일치. 기존지원의 알려진 위험86개 제외(관리85/정리5·중복4);008290 둘다Y. 최종KR2341/US6229; 모호한관리·정리도보류 |
| UR03 실패후미시도cursor | Client.failed를 다음claim전에 확인; sequence는 실제GET/캐시/unknown에서만 진행 | business1GET+16deferred, 뒤종목순서불변·다음회차기회/게시. token사전거절GET0,전송timeout attempted1/unknown. 무한retry/tokenPOST없음 |
| UR04 신규이름미연결 | universe_names의registry/run/entry/행hash·수동hash binding→수집/producer→store 재생성→독립analysis | 신규국내/미국국문·영문명 및 기존별칭 쌍방향query/renderer. 조작mapping/티커/짧은·동명이름 미연결/거절. 최대400선택+400수동·800000bytes |

최종 review6와 관련33, Python39개 통과했다. 관련군에는 실제공식파일, cache/중단/readonly/auth, KIS원본·시각·범위·429, RSS 이름/위조/과거근거 검사가 포함된다. renderer7개 중2개는 새 실제생산→게시→조회 fixture,5개는 보존된 상태fixture 재생이다. 기존 전체 회계/runner/Chrome을 반복하지 않았다. UI의공통layout/views/tokens는 hash동일이고 범위패널의 위험사유 이름만 보완했다.

초기 review19검사의2실패와 다음6검사의3error는 합성fixture가 news policy를 바꾸고 active read policy와 새version을 함께 전환하지 않은 문제였다. 제품의 policy_obsolete/changed_policy_requires_new_version 보호는 올바르게 작동했으며, 검사설정을 명시전환한 뒤 통과했다. 최초 renderer1실패는 기존 실제제목 ‘연결된 분석’과 다른 기대문구 때문이었다. 실제양방향record 링크검사는 유지했다. 모든 초기로그를 새 인계 validation/과 원래review폴더에 보존했다. 기존47Python/26Node 첫결과를 이번39/7로 재라벨하지 않았다.

원래추천 기술산식·자격·KIS transport/price/credential·TTL/달력/grace·429·publication/query/web·연구목표/손절·paper/order/accounting/runner·기본정책/작업설정은 첫140기준 hash를 대조했다. 변경허용은 registry식별/위험,수집상태·cursor,검증된news규칙 전달에 한정된다. 알려진경고를 disclosure unknown으로 덮지 않고, 미국등 없는플래그는 unknown으로 유지한다. 기존 source/시각/게시를 사후수정하지 않았다.

추가 operator4GET(0120G0/COST/KO/BTG·tokenPOST0)은 제공된 SHA7c2a1c… 원본과 docs/universe-identity-observations.json에 연결했다. 예제정책은 세시장 D접두규칙을 명시선택하지만 전체종목접속/공식보증/완료일봉/새추천성공을 의미하지 않는다. 매응답의 exactsymbol/venue/identity·요청기간/완료세션+3600유예는 그대로다. XASE달력 실제검증은 남는다.

새 DDL은0이며 기존CR0136개 분석metadata를 재사용한다. 운영126에서 최초전환시에는 init-universe를 명시실행하고, 새policy version과 readDB set-policy를 함께 적용한다. 이전v1 registry/cache/원장은 보존하되 위험근거없는 원본을 v2현재자료로 승격하지 않는다. 운영rollback은126소스와원래input/policy+그policy의set-policy를 함께 복원한다. 두 기준patch/rollback 모두 별도code-only 사본의 exacthash로 검증했고 운영에는 적용하지 않았다.

실제 Chrome은 실행하지 않았고 기존16case harness/새fixture·1440/390/native200% 육안절차를 넘겼다. Ubuntu독립QA, XASE달력, guarded배포/activepolicy/실제확대회차, 전체규모CPU·RSS/지속저장량은 operator미완료다. 예산·1초간격·1800초 실행기는 보존했고 새로운예약이나구형14cron을 만들지 않았다. 실제 API/자격파일/cache/계좌/주문/모델/메시지·서비스/권한/예산/누적counter는 Native가 접근·변경하지 않았다.

현재 `release_ready=false`다. Native 구현Goal 완료와 CR01212시세/US4추천의 이전운영근거, 새후보운영수용, 실제투자성과는 각각 별개다. 첫보고서는 [보존본](artifacts/universe-restoration-20260915-01/review-01/prior-UNIVERSE_RESTORATION_REPORT.md)에 남아 있다.
