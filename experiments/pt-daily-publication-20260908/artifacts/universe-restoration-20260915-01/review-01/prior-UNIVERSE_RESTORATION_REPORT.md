# CR013 구현 인계 — 2026-09-15

U0–U3의 로컬 코드·격리검증·고정 인계를 완료했다. 공식 KR/US 목록을 파싱하고, 고정 KR4/US8 대신 명시 registry의 지원 종목을 예산·순환·캐시로 확보해 기존 독립 추천 자격과 같은 회차 게시/조회에 연결한다. 이전 CR012 운영 시세12성공·추천US4는 제공된 receipt의 사실이며, 새 확대 범위의 운영 수용과 구분한다. 실제 투자 수익은 검증하지 않았다.

## 결과와 기준선

- 운영 기준126파일 manifest: `a733ea5719220d5becaa739f3f3b1a33febb31c4bebe974a3ec3267b66943782`. 시작 때 작업사본126개 모두 일치했다. 이전 후보/검증/운영 receipt를 덮지 않았다.
- 새140파일·변경29개(기존15수정/14추가), manifest: `55970ee9a50a7f0b37088f1a885b1f7a1fe0b9ed15a1da9a3e97975e5b86c288`.
- source archive SHA256: `d062cba37da796c72b817764af29ecfaff28a58c7eba5c1a95c0e8f76554f5b6`.
- [고정 소스/manifest/patch/rollback](artifacts/universe-restoration-20260915-01/OPERATOR.md), [변경 목록](artifacts/universe-restoration-20260915-01/changed-files.json), [검사 결과](artifacts/universe-restoration-20260915-01/validation-results.json), [진행 기록](UNIVERSE_RESTORATION_PROGRESS.json).

## 구현·검사 대조

| 묶음 | 완료한 동작 | 실제 근거 |
|---|---|---|
| U0 | PRD CR013/PT-002·003·008·010, legacy 목적→새 경계/제외, 포맷·비용 | docs/PRD.md, docs/universe-restoration.md, U0-decisions.md, official-counts.json |
| U1 | 정확5공식URL, 안전ZIP/인코딩/필드/시장/hash, registry/지원·제외, 동적KIS소속 | 제공 실제17179행 대조; KR지원2402/US지원6229. parser4검사와 기존KIS26검사 |
| U2 | 시장별 유한수집/순환, source캐시 원시시각, 첫claim·중단/재시도, 자격·원자게시/coverage | 합성 KR6/US11 전체17가격→17추천. 10회차2+2예산으로17대상 첫시도. 정상0/429·다음회차0요청/실패후이전게시/포인터직전오류/위조거절 |
| U3 | 분석DB6metadata명시추가, set-policy, readonly/auth, 범위UI/탐색/가격상세 | analysis원래row보존/조회DB불변, activepolicy변경검사; fresh Node26 및 patch/rollback exacthash 대조 |

최종 Python 고유47개 통과: universe17 + KIS compat/prices/transport26 + acquisition3 + 의존경계1. 최초45개 실행 후 바뀐 범위5개(4중복+이관1) 및 transport1을 좁게 확인했다. 새범위 renderer5와 기존 CR011/추천탐색·app21, 총26개도 freshfixture로 통과했다. 첫 Python13pass/2fail과 Node3pass/2fail 로그를 남겼다. 이 두 초기 단계는 각각 순환 회차·부정대조 대상, KIS미산정 카드문구·selector 기대 오류를 교정했고 원래 통과/거절 의미와 실제 가격/반대근거 검사를 유지했다.

브라우저 harness syntax는 통과했다. 1440/390/640CSSpx2x의16case와 operator native200% 명령을 제공했고 **Chrome은 실행하지 않았다**. Node는 실제 renderer/app 동작 검증이며 시각수용이 아니다. 이전 Chrome 증거를 새 범위 패널의 수용으로 전용하지 않았다.

## 보존한 경계

`protected-contracts.json`에 자격·publication/query/web·실행기·429·자격파일·연구가격·paper/order/accounting/runner·UI공통tokens/components/app·기존 기본정책/작업설정의 동일 hash를 기록했다. producer의 기술산식 AST도 동일하다. 신규 universe 모드만 KIS에 최대100봉을 요청하고 discovery에 사용하며 기존 추천입력은 최근20봉이다. calendar 증거를 가진 cache만 현재 같은 세션으로 재검증하는 제한적 policy 경계 확장은 포함한다. TTL/grace·달력 출처·기업행위unknown·연구목표 미산정·최초기록·주문조건은 완화하지 않았다.

coverage는 추천과 같은 run/candidate에 들어간다. 최신 실패 범위와 과거유효 추천이 함께 나오면 UI에서 회차차이를 알리고 원래게시시각을 보인다. 미수집을 자격탈락/정상0으로 세지 않는다. 공개 목록 등록과 현재 일봉 전체분석은 별도다. 추천가격/출처/반대근거·20개 목록/검색/상세복귀·CR011상시추천 UI를 유지한다.

분석DB의 universe_*6개는 추가형 metadata이며 조회schema는 그대로다. source/ZIP/시도 cache는 분석측에만 저장한다. `init-universe`와 **readDB set-policy**를 나눠 검증했다. 이전126소스+input/policy+그policy의set-policy를 함께 복원하는 절차를 인계했다. 운영DB 덮어쓰기/원장재생성/삭제는 하지 않는다. 코드만 복사한 새 사본에서 정방향patch와 역방향rollback 모두 정확한 manifest hash를 확인했다.

## 자원과 운영 미완료

합성 fixture 세 상태 생성은8.744초였다. current17GET/17추천의 analysis5,836,800bytes/read1,392,640bytes, 정상0은17GET/analysis5,795,840/read577,536, 부분4GET/4추천은analysis1,998,848/read765,952였다. injected 응답/clock/sleep 조건의 작은 데이터라 운영 처리량이나400GET성능으로 환산하지 않는다. 실제 전체범위 resident-memory, 반복 저장증가, 네트워크/CPU·400예산 회차시간은 null/미측정이다. 해당 이유와 재현 로그는 validation-results.json에 있다.

예제 KR200/US200·1초간격·각600초·50%순환은 유한 상한이다. 공식지원8629대상의 매일 전체최신을 보장하지 않는다. 성공cache를 포함해 현재 최신가격과 실제 회차분석의 차집합을 표시한다. 기존1800초 supervisor는 그대로이며 operator는 제한회차 실제비용으로 예산을 확인해야 한다.

운영에 남은 구체 항목:

1. expanded NAS/NYS/AMS의 master→dailyprice 응답코드 규칙 근거. 제공된 NAS8 관측을 전체로 일반화하지 않았으며 예제 prefix/source_ref는 null이라 해당 요청이 보류된다. 검증된 명시규칙을 넣는 경로와 위조거절은 합성으로 완료했다.
2. AMS/XASE의 설치버전 달력·시장·시간대·세션 근거. 예제에 미확인 달력을 넣지 않았다. 다른 시장/기사에 전역 실패로 전파하지 않는다.
3. Ubuntu독립QA·실제Chrome/육안/native200%·새input/policy/activehash·확대제한회차·배포. `release_ready=false`로 인계한다.

Native는 운영·서비스·예약·시세/모델·실제credential/cache·계좌/주문·메시지·권한/예산/누적counter를 접근/변경하지 않았다. 기존일일17:10과 과거14cron중지는 제공된 운영상태이며 이번에 활성화하거나 복제하지 않았다. 같은 Native 구현 Goal만 완료하고 실제 범위 복구·후속성과는 operator 확인으로 남긴다.
