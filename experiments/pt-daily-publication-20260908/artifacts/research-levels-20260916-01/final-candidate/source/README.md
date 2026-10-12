# CR014 — 검증된 동일응답 수정종가 연구 목표·손절

현재 좁은 작업은 [KIS 연구가격 계약·정책 delta·격리 명령](docs/kis-research-levels.md)이다. 기본 원주가 정책은 그대로이며 동일 응답의 검증된 수정종가에만20종가/2R 연구계획을 별도 버전으로 계산한다. 기업행사 전체 반영은 여전히 미확인이고 선정·주문·실적에 사용하지 않는다. 로컬 합성 검증과 실제 운영 숫자 게시를 구분한다. 이전 증거는 아래에 보존한다.

# CR013 calendar correction — 명시된 휴장 세션 보완

현재 좁은 후속은 [닫힌 세션 계약과 실행 명령](docs/calendar-corrections.md)이다. XKRX 두 휴장일의 검토 근거를 정책 예외와 생성 증거로 보존한다. `python -B -m unittest tests_terminal.test_calendar_corrections -v`는 합성100봉으로 엄격한 누락 검사를 검증한다. 실제 시세/운영/Chrome은 호출하지 않는다. 새 정책 버전·조회DB set-policy는 operator 인계 절차이며 제품 기본 정책을 자동 변경하지 않는다.

# CR013 review-01 — 식별·위험·미시도 순환·회사명 연결 보완

현재 인계는 [review-01 OPERATOR](../artifacts/universe-restoration-20260915-01/review-01/final-candidate/OPERATOR.md)와 [발굴 계약](docs/universe-restoration.md#review-01)이다. 공식 영숫자 국내 코드를 지원하고 관리/정리매매 경고를 제외사유로 보존한다. KIS 지속 실패 뒤 실제 미시도는 순환 순서를 소비하지 않는다. 이번 대상의 공식 국문/영문명과 원래 별칭을 같은 registry/run 계약으로 독립 재검증하여 추천↔이슈에 연결한다.

격리 검증: python -B -m unittest tests_terminal.test_universe_review -v. 회사명/위험 실제 renderer용 새 fixture는 python -B -m tests_terminal.build_universe_review_fixture ../artifacts/<새폴더>, 이어 PT_UNIVERSE_REVIEW_FIXTURE=../artifacts/<새폴더> node --test tests_terminal/test_universe_review_ui.mjs. 테스트는 합성 cache/RSS/시세와 제공 oracle만 사용한다. 공식 추가4GET는 operator 표본 근거이지 Native API호출/전체시장검증이 아니다. 예제는 관측 D접두규칙을 명시하며 XASE 달력·운영/Chrome은 여전히 operator 확인 항목이다. 과거 후보/로그는 아래 원래시점 기록으로 보존한다.

# CR013 — 공식 목록 기반 종목 발굴 복원

현재 승인 범위는 [발굴 계약·설정·경계](docs/universe-restoration.md), [PRD CR013](docs/PRD.md), [고정 인계/검증/전환 명령](../artifacts/universe-restoration-20260915-01/OPERATOR.md)다. 공식 KR/US5master 전체를 검증하고, 시장별 예산·순환·캐시로 일봉을 확보한 뒤 기존 독립 추천 자격을 평가한다. 목록 등록 수와 실제 최신 분석 수를 같은 회차 게시/UI에서 분리한다. 조회는 수집·분석을 시작하지 않는다. 고정12 membership은 명시 universe 모드에서만 검증 registry로 대체하며 기존 입력 경로는 유지한다.

빠른 격리 재현(제품 root, 기존 Python/Node; 설치/실제 시세 없음):

```sh
PT_UNIVERSE_EVIDENCE=../artifacts/universe-restoration-20260915-01/evidence/official PYTHONDONTWRITEBYTECODE=1 python -B -m unittest tests_terminal.test_universe -v
python -B -m tests_terminal.build_universe_fixture ../artifacts/my-new-universe-fixture
PT_UNIVERSE_FIXTURE=../artifacts/my-new-universe-fixture node --test tests_terminal/test_universe_ui.mjs
```

fixture 폴더는 새 경로여야 한다. 모든 시세/자격/cache는 합성이며 실제 환경파일을 지정하지 않는다. 공식 파일은 operator가 제공한 공개 사본을 읽을 뿐 새로 내려받지 않는다. 실제 KIS용 [manifest](configs/universe-acquisition.example.json)와 [policy](configs/universe-eod.example.json)는 운영자가 RSS/시장 배분·응답소속 규칙·달력 근거를 확인해 선택한다. US daily rsym 접두규칙은 예제에서 null로 보류하고 XASE 달력도 자동 발명하지 않는다. 신규 metadata 초기화와 readDB `set-policy`는 별도이며 인계 절차를 따른다.

제공된 CR012 운영 receipt의 시세12성공·추천US4는 확인된 이전 운영 결과다. 새 CR013의 확대 범위/실제 실행·Chrome/육안수용·운영반영은 미완료이며 operator 몫이다. Native는 서비스·예약·키/토큰·계좌·실주문·시장/모델에 접근하지 않았다. 합성 추천은 실제 투자 수익이 아니다. 아래는 원래 시점의 이전 인계 기록이며, 과거의 “현재/미확인” 표현을 지금의 운영 사실로 해석하지 않는다.

# CR012 compat-01 — 기존 캐시와 시세 참조 호환

현재 범위는 [호환 계약](docs/kis-quotes.md)과 [compat-01 고정 인계](../artifacts/price-recovery-20260915-01/review/compat-01/OPERATOR.md)다. legacy_readonly는 기존 cache를 검증해 읽기만 하고 실패해도 tokenPOST를 하지 않는다. 자격파일에서는 시세 허용키만 취하며 환경/파일을 변경하지 않는다. 요청 snapshot은 수집·현재평가 시각과 구분한다. [명시 비밀 없는 옵션](configs/kis-runtime.example.json)과 [관측 US8 소속](docs/kis-rsym-observations.json)을 사용한다.

격리 검사: `python -B -m unittest tests_terminal.test_kis_compat tests_terminal.test_kis_transport tests_terminal.test_kis_prices -v`. 모두 합성 cache/credentials와 injected transport를 사용한다. 관련26개 통과; UI/주문/회계/TTL 소스는 첫 후보와 동일해서 기존 renderer53 결과를 재사용한다. Native는 실제 cache/자격정보/시세/운영에 접근하지 않는다. operator 제공9GET·0tokenPOST는 기존 접속 성공이며 새 후보 배포·추천 게시·투자성과는 별도 미확인이다.

## 이전 최초 CR012 인계 기록
아래 현재/미검증 표현은 첫 후보 작성 시점이다. cache 선택과 US8 근거에 관한 최신 계약은 위 compat-01을 따른다.

# CR-012 KIS 시세전용 일봉 입력

현재 승인 범위는 [KIS 가격 계약](docs/kis-quotes.md)과 [CR012 고정 인계](../artifacts/price-recovery-20260915-01/OPERATOR.md)다. 기존12종목을 명시 provider 설정으로 연결하며 Yahoo429/쿨다운을 우회하지 않는다. 원본 날짜와 검증된 세션마감·수집/분석 시각을 분리하고 실제 자격/원자게시/readonly 조회를 재사용한다. 기업행위 비교 근거가 미확인이면 연구 목표·손절은 숫자 없이 사유를 표시한다. 키·토큰·운영·실제 API는 operator만 접근한다.

로컬 실행: `python -B -m unittest tests_terminal.test_kis_prices tests_terminal.test_kis_transport -v`. 새 workspace artifacts 폴더를 PT_KIS_QA로 지정한 뒤 `python -B -m tests_terminal.build_kis_fixture "$PT_KIS_QA"`, `PT_KIS_FIXTURE="$PT_KIS_QA" node --test tests_terminal/test_kis_ui.mjs`. 설치·시장/모델 호출은 없다. policy/manifest/env 명세와 해외 rsym 확인 항목은 계약 문서를 따른다. 실제 API·추천 게시·Chrome·이번 배포·투자성과는 별도 미검증이다.

CR011은 사용자 제공 기록상 2026-09-15 09:16:41 KST 배포됐으며 당시 브라우저 시각수용은 미완료다. 아래 CR011 및 이전 문서는 작성 당시의 증거로 보존한다.

# CR-011 추천 상시 노출·공통 가독성

현재 작업은 [2026-09-14 추천 가시성 인계](../artifacts/recommendation-visibility-20260914-01/OPERATOR.md)다. 추천 주CTA와 결과/상태 영역을 항상 유지하고 최근 시도 완료/마지막 게시를 구분한다. 공통 카드·메타·가격/통화·상태 표현을 개선하며 가격 계산/바인딩/자격/429/주문/readonly 보호는 유지한다. 수집 종료를 시도 완료로 오인하지 않도록 동일 회차 실행 영수증의 완료시각을 작은 readonly projection으로 연결한다.
새 fixture 생성→Node renderer/app→readonly HTTP→operator Chrome77case 순서는 인계 문서에 있다. Native는 운영·Chrome·시세를 호출하지 않는다. 실제 공급자429 복구, 추천 게시, 새 후보 배포/시각 수용은 별도 미완료다. 아래 이전 CR은 당시 인계 기록이다.

# CR010 layout-01 — 실제 미리보기 수에 맞는 폭

현재 인계는 [layout-01 검증/실행/rollback 안내](../artifacts/recommendation-alignment-20260910-01/review/layout-01/OPERATOR.md)다. 데스크톱1/2/3건을 각각 전체폭1열/동일폭2열/3열로 표시하고 모바일1열을 유지한다. 가격 표시는 ‘연구 목표가·연구 손절가’다. 기존20거래일·2R 계산과 최초기록 경계는 변경하지 않았다.
새 합성 fixture 생성→Node renderer→operator 기존 Chrome38case 순서를 따른다. Native는 Chrome/운영을 실행하지 않는다. 이전30기능통과는 새 시각수용이나 배포 완료가 아니며 429입력·실추천생성 복구도 별도다.

## 이전 binding-01 인계 기록

# CR-010 binding-01 — 최초 기록 이후 관찰

현재 인계는 [binding-01 실행·검증 안내](../artifacts/recommendation-alignment-20260910-01/review/binding-01/OPERATOR.md)다. 새 연구계획은 가격 기준일 이후이고 최초 기록 시각보다 엄격히 나중에 마감되는 처음20거래일만 향후 관찰하도록 경계를 고정한다. 같은 시각 마감은 제외한다. 과거 바인딩·P/S/T·추천/주문 조건은 보존하며 이후 평가 엔진은 구현하지 않는다. 이전107 후보의 operator Chrome30 통과와 이번 후보 검증은 구분한다. 실제 입력429 복구·실추천·이번 배포·투자성과는 미확인이다.

로컬 재현은 제품 폴더에서 `python -B -m unittest tests_terminal.test_research_price_plan -v` 후 안내의 **새 폴더** fixture 생성→Node renderer 순서로 수행한다. Chrome은 operator가 기존 허용 환경에서 실행한다.

## 이전 CR-010 최초 인계 기록

# 연구 가격 계획 — PRD CR-010

추천과 가격·근거는 최종 자동 투자 목적을 검증하는 필수 중간 기능이다. 현재 구현은 [20거래일 종가저점·2R 연구 시나리오](docs/research-price-plan.md)의 최초 기록과 표시다. 기존 추천조건/주문은 이 값을 사용하지 않는다. [고정 후보·검사·operator 인계](../artifacts/recommendation-alignment-20260910-01/OPERATOR.md)를 따른다. 실제 입력429 복구·추천 생성·Chrome·배포·미래20세션 비교·투자성과는 별도 미완료다.

## 이전 CR-009 인계 당시 기록

# 추천 가격 연결 복구 — PRD CR-009

현재 승인 범위는 분석에 사용한 가격·기준일·출처를 게시와 조회/카드에 연결하는 작업이다. [가격 계약](docs/price-reference.md)과 [고정 인계/검사](../artifacts/recommendation-recovery-20260910-01/OPERATOR.md)를 따른다. 429 보호와 자격·TTL·주문/회계는 유지한다. 현재 전략에 호환되는 목표/손절 산식이 없어 숫자 대신 미산출 사유를 표시한다. 실제 공급자 입력 복구·추천 게시·Chrome/운영 수용은 미완료다.

## 이전 UI/P2-A 인계 당시 기록

아래의 당시 현재/미완료 문구는 원래 시점의 기록이다. 이번 작업의 운영 배포 사실을 뜻하지 않는다.

현재 UI02 시각 보완 인계는 [visual-01](../artifacts/ui-recommendations-20260910-01/review/visual-01/OPERATOR.md)이다. 상태타일과 전체폭 compact preview를 분리했고, 이전 Chrome18기능통과/시각미통과 기록은 보존한다. Native는 로컬 구현·검증·고정 인계까지, operator는 실제 Chrome·육안수용·배포를 맡는다. 그 전 release_ready=false다.

# Paper Trader — 추천 상태·콘텐츠 균형 UI 검토

현재 범위는 PRD v0.1 CR-007 / PT-003·010이다. 추천 판단 대기와 정상0, 현재 유효·지난 자료를 구분하며 영역별 미리보기3건과 목록20건씩 더보기를 제공한다. backend/TTL/주문/회계/운영은 변경하지 않는다. [이번 UI 인계](../artifacts/ui-recommendations-20260910-01/OPERATOR.md)를 따른다. 아래 P1/P2-A 기록은 과거 구현·검증 근거로 보존한다.

# Paper Trader 투자 에이전트 — PRD v0.1 / P2-A 합성 반복 실행

현재 승인 범위는 [P2-A 실행 계약](docs/paper-repeat.md)과 PRD 10절의 사전 고정 합성 계획·입력 바인딩·복구·readonly 성과 상태다. P1 rounding-01을 재사용하며 운영 cycle/예약에 연결하지 않는다. 이전 P1의 P2 자동착수 금지는 이 합성 개발에 한해 대체됐고 P2-B/P3는 제외한다. [P2-A 보고서](../P2A_IMPLEMENTATION_REPORT.md), [검증/후보](../artifacts/p2a-repeat/OPERATOR.md), [진도](../P2A_IMPLEMENTATION_PROGRESS.json)를 따른다.

최신 관리 명령 종료 경계 보완은 [retry-01 인계](../artifacts/p2a-repeat/review/retry-01/OPERATOR.md)를 따른다. 원래 92개 후보는 비교 기준으로 보존하며, skip/실행 없는 실패가 직접 P1 호출로 새 효과를 만들지 못하게 한다. 관련 검사 명령은 `python -B -m unittest tests_terminal.test_paper_command_guard tests_terminal.test_paper_repeat tests_terminal.test_paper_simulation -v`다. UI·회계 계산은 변경하지 않았다.

P2-A 재현은 paper-trader에서 기존 Python/Node로 새 합성 폴더에 실행한다. 설치·시장/모델 호출은 없다:

```sh
PYTHONDONTWRITEBYTECODE=1 python -B -m unittest tests_terminal.test_paper_repeat tests_terminal.test_paper_simulation tests_terminal.test_paper_rounding -v
PYTHONDONTWRITEBYTECODE=1 python -B -m tests_terminal.build_paper_repeat_fixture ../artifacts/p2a-repeat/operator-fresh
PT_PAPER_REPEAT_FIXTURE=../artifacts/p2a-repeat/operator-fresh node --test tests_terminal/test_paper_repeat_ui.mjs
```

아래는 기존 P1/M5 인계 기록이다. 원래 구현·배포·실제 관측은 해당 시점의 증거로 보존하며 P2-A 검증과 합치지 않는다. 합성 반복 검사는 실제 운용·수익성 입증이 아니다.

먼저 [제품 PRD 정본](docs/PRD.md)과 [요구 ID별 모듈·검증 지도](docs/PRD.md#module-map)를 읽는다. 최종 목적은 사용자 자금·위험 한도 안의 저관리 자동 투자 에이전트다. P0 문서 정렬을 보존하고, 사용자 후속 승인으로 P1의 합성 격리 모의 주문·부분체결·현금/포지션·비용 포함 평가·복구를 구현했다. 기존 배치 실행 관리와 automatic-eod 가격 관측은 별도이며 실주문 기능은 없다. P2 반복 운영/P3 실거래를 자동 시작하지 않는다.

작업에는 `PRD 버전 + 관련 PT-요구 ID + 이번 완료 조건`을 붙인다. 실제 영향 모듈과 검사만 확인하고, 새 아이디어는 다음 후보에 둔다. 요구 의미를 바꿀 때 버전·날짜·이유·영향 ID를 기록하며 이전 기준/결과는 보존한다. 원래 paper-only·실주문/브로커/계좌·운영 접근 경계와 보호성 감시는 유지한다. PRD의 최종 제품 목적은 실주문 권한이 아니다.

현재 코드는 `terminal/`에 있으며 분석/조회 DB가 분리된 단일 프로젝트다. 투자 에이전트 전체는 미완성이다. [P1 실행 계약](docs/paper-simulation.md), [구현 보고서](../P1_IMPLEMENTATION_REPORT.md), [진도](../P1_IMPLEMENTATION_PROGRESS.json), [검증 결과](../artifacts/p1-paper-simulation/validation-results.json)를 따른다. [P0 정렬 보고서](../PRD_ALIGNMENT_REPORT.md)와 [당시 문서 검사](../artifacts/prd-alignment/checks.json)는 이전 증거로 보존했다. P1에서는 합성 격리 검사만 실행하며 아래 옛 운영 전환 예제는 실행 목록이 아니다.

P1 최소 재현(새 폴더 사용, 설치/네트워크 없음):

```sh
PYTHONDONTWRITEBYTECODE=1 python -B -m unittest tests_terminal.test_paper_simulation tests_terminal.test_paper_rounding -v
PYTHONDONTWRITEBYTECODE=1 python -B -m tests_terminal.build_paper_simulation_fixture ../artifacts/p1-paper-simulation/operator-fresh
PT_PAPER_SIMULATION_FIXTURE=../artifacts/p1-paper-simulation/operator-fresh node --test tests_terminal/test_paper_simulation_ui.mjs
```

실제 합성 수집·게시 판단에서 주문/체결/평가를 생성한다. 선언·명령 예제와 실제 renderer HTML은 생성 폴더에 있다. `paper-simulate --isolated`는 별도 합성 명령이며 일일 cycle/예약에 연결하지 않았다. 문서화된 비용·체결·위험 가정 없이 기본 자금을 만들어 진행하지 않는다. 조회 화면에는 실행 버튼을 추가하지 않았다. 기존 Python3.12 환경에서 새 의존성 없이 검증할 수 있고, worker의 실제 브라우저 검증은 하지 않았다.

P1 반올림 보완의 최신 고정 후보와 좁은 재검증은 [review 인계](../artifacts/p1-paper-simulation/review/rounding-01/OPERATOR.md)를 따른다. 기존81개 고정본과 처음 검사 결과는 보존했다. 위험/수량 검사가 저장할 가격·수수료를 먼저 확정하도록 수정했으며 회계 방식과 화면은 유지한다.

**현재 운영 인계(2026-09-09):** operator가 18:03 KST 터미널 UI 전환, 18:04 뉴스300/기업연결8·가격429 1회 후11개 요청 중지·잠금 해제·partial을 관측했고, 매일17:10 KST cycle 하나를 활성화했다. 다음9/10 예약은 계획이지 실행 증거가 아니다. [현재 Goal의 인계](../GOAL_BRIEF.md)와 [operator 전달 기록](../artifacts/m5-provider-throttle/operator-reported-status.json)을 따른다. worker는 이번 P1에서도 운영을 재조회하거나 변경하지 않는다. 공급자 제한 해제·실제 모의성과·기사 묶음 만료 배너·기존 인증500은 미확인/잔여 항목이며 투자 성과는 입증되지 않았다.

이하 M5 절의 “미배포/운영 검증 대기”는 해당 후보를 작성한 당시 기록이다. 현재 상태 판단에는 위 시점 있는 인계를 우선하고, 로컬 기본 paused 설정을 운영 예약 상태로 해석하지 않는다. 원래 소스·고정 후보·실제 기록·인증·보호성 감시는 보존한다. 역사적 인계는 [이관 runbook](../MIGRATION_RUNBOOK.md), [M5 입력 연결 인계](../artifacts/m5-integration-fix/OPERATOR.md)를 참조하며 현재 P1 실행 목록이 아니다.

## 격리 검증

명령은 `paper-trader`에서 실행한다. 기존 Python 환경을 사용하며 이 작업에서 설치하지 않는다. Mac에서 사용한 Python은 `/Users/ivarhem/backups/polestar-investment-evidence-20260908/qa-venv/bin/python`(3.14.7), Node는 `/Users/ivarhem/.nvm/versions/node/v24.15.0/bin/node`(24.15.0)다. 아래 `python`/`node`를 해당 경로 또는 operator의 허용 Ubuntu Python 3.12/Node로 치환한다.

```sh
PYTHONDONTWRITEBYTECODE=1 python -B -m unittest tests_terminal.test_archive tests_terminal.test_prices tests_terminal.test_events tests_terminal.test_publication tests_terminal.test_boundaries tests_terminal.test_product tests_terminal.test_acquisition -v
python -B -m tests_terminal.build_fixture ../artifacts/m5-integration-fix/operator-fresh-01
PT_TERMINAL_FIXTURE=../artifacts/m5-integration-fix/operator-fresh-01 node --test tests_terminal/test_ui.mjs
```

fixture/output 디렉터리는 **새 이름**을 사용한다. 생성기는 기존 경로를 덮어쓰지 않는다. 실제 기본 기사 정책을 사용하는 별도 default DB와, 양성 대조 전용 합성 캘린더 DB를 함께 생성한다. Node 검사는 반드시 생성 뒤 실행한다. 테스트의 임시 쓰기는 이 체크아웃 상위 `artifacts/whole-refactor/tmp` 안에 한정한다.

43개 이전 후보의 operator Python3.12 실제 프로세스48·Node17·Chrome28·native200%7 검사는 통과했다고 인계받았다. 실행기/토큰 CSS는 이번 변경 대상이 아니므로 그 큰 검사를 worker에서 반복하지 않았다. 새 후보의 변경된 페이지·사건 화면은 operator 브라우저 재검증이 남아 있다. worker에서 브라우저와 실제 OS 프로세스 목록 검증은 제한되어 있다. operator는 이미 허용된 환경에서만 아래를 실행한다. 설치·sandbox 해제·다른 실행 도구 우회는 포함하지 않는다.

```sh
EVIDENCE_CHROME=/path/to/already-permitted-chrome PT_TERMINAL_FIXTURE=../artifacts/m5-integration-fix/operator-fresh-01 node tests_terminal/browser.mjs ../artifacts/m5-integration-fix/operator-browser-01
```

브라우저 harness는 제품 HTML/CSS/JS와 실제 생산자/저장/조회로 만든 합성 API 응답만 로드한다. 모든 요청을 CDP에서 처리하며 외부 통신과 변경 요청을 허용하지 않는다. 1280·1440·1920·390px, 근거 이동/복귀·키보드·표·실패·0·만료의 스크린샷/검사 보고서를 만든다. 200%는 CSS viewport 대응 검사와 별도로 실제 브라우저 확대를 operator가 육안 확인한다. Node의 HTML 산출물을 실제 브라우저 통과로 부르지 않는다.

## 명시적 명령

```sh
python -m terminal.cli init
python -m terminal.cli register-archive --source /path/to/readonly-backup.sqlite3 --kind main --snapshot-at <actual-aware-snapshot-time> --sha256 <verified-backup-hash>
python -m terminal.cli preview cycle --input /path/to/normalized-source-bundle.json
python -m terminal.cli run cycle --input /path/to/normalized-source-bundle.json
python -m terminal.cli recover
```

`configs/terminal-jobs.json`은 paused다. run/recover는 이 상태에서 child를 만들지 않는다. preview는 입력 파일도 읽지 않고 명령 계획만 반환한다. `_worker`는 실제 상속된 잠금 소유/조상/회차가 검증되어야만 실행된다. Mac의 기존 `--dry-run` 코드는 실행하거나 수정하지 않았고 새 계약으로 퇴역한다.

실제 활성화 참조·일정·서비스/프록시 전환은 operator 책임이다. 신규 source bundle은 `pt.source_bundle.v1`, 직접 근거 envelope는 `pt.terminal.v1`, 자동 모의성과는 cycle에 연결된다. `pt.paper_observation.v1` 수동 입력은 합성 격리 검사에만 허용한다. 합성 자료는 `synthetic:true`이며 별도 테스트 저장소의 `--isolated`에서만 게시한다. 이 옵션은 실제 모델/시장 API를 호출하는 옵션이 아니다.

## 계약과 유지보수

- `domain`, `ingestion`, `producer/analysis`, `policy`, `analysis_store`, `publication`, `query`, `performance`, `execution`, `cli`, `auth/web`, `assets`의 책임을 분리했다. 의존 위반 검사가 이를 고정한다.
- 수집은 **명시적 RSS/Atom·Yahoo chart 일봉·파일 교환 어댑터**다. `pt.acquisition.v1` 입력의 `feeds` 배열은 HTTPS 피드 URL만 지정한다. cycle 안에서 한 피드를 한 번 읽고 ETag/Last-Modified의 304 응답에는 원래 수집 시각을 보존한다. Atom updated를 published로 바꾸지 않는다. 실제 피드는 operator가 설정하며 Native 검사는 합성 응답만 사용했다. 생산자는 실제 원문·발행/공급자 시각을 받아 기사 근거와 투명한 5회 가격 평균/변화 가설을 만든다. 모델 호출과 실주문 기능은 없다. 실제 feed 주소와 가격 제공자/운영 계약 연결은 operator가 검증할 입력 경계다.
- `qualification.evaluate`가 현재 run/input/source hash·시점/세션·시장/단위·거래량·변동 위험·반대 근거·생산자 재계산 일치를 독립 검사한다. 입력 pass boolean/기술 점수만으로 자격을 부여하지 않는다. 검사 결과와 이유는 후보→조회→상세에 함께 전달된다. 새 규칙은 가상의 LLM 위원회가 아니다. 설정 형식과 검증 한계는 [입력 계약](docs/m5-input-contracts.md)을 따른다.
- 과거 이력은 `register-archive`로 명시 등록한 불변 SQLite backup에서 최대100행씩 읽는다. 전체행 JSON 재이관은 제거했다. `PT_READ_DB`의 archive metadata로만 접근하며 URL로 경로/원문/계좌 필드를 지정할 수 없다.
- 기본 정책은 기사 발행 후 24시간. 실제 가격 정책은 operator의 명시 설정을 요구한다. [완료 일봉 예제](docs/eod-research.md)와 매 회차 달력 생산 경로를 제공하며 기본 설정에 자동 활성화하지 않았다. 추천·급등주는 그 근거가 없으면 보류한다. 모든 사용 기사 시점을 검증하고 기사 기반 기록 subset만 게시한다. 미검증 가격은 확인된 사실 영역에 들어가지 않는다.
- 동일 분석은 `analysis_id`로 재사용하며 원래 분석 실행·시각·출처를 유지한다. 새 확인 회차는 `publication_run_id`로 구분한다. 저장된 후보를 다시 읽어 내용 hash를 확인한 뒤 게시한다. 지연된 옛 회차는 최신 포인터를 덮지 못한다.
- 분석/outbox와 조회 DB의 동시 커밋을 가정하지 않는다. 조회 DB의 짧은 트랜잭션에서 generation/records/pointer/receipt를 함께 공개하고 outbox ack는 별도로 멱등 처리한다. 실패/제외/unknown은 정상0을 만들지 않으며 마지막 유효 게시가 남는다.
- `query`는 mode=ro와 query_only 연결로 SELECT만 수행한다. HTTP GET은 분석·외부 요청·DDL/DML을 하지 않는다. 읽을 수 없으면 자료 미확인이다. 정책 hash/버전 또는 만료 시각이 달라지면 과거 게시로 표시한다.
- 모의성과는 판단 시점에 해당 추천이 실제 게시되었는지 조회 이력과 대조하고, 이후 첫 검증 관측과 명시한 왕복 비용으로 계산한다. 실제 체결/수익/시장 충격을 주장하지 않는다. 과거 거래·원장은 migration archive로 보존한다.
- 인증은 기존 PBKDF2 local user 형식·pjtmgr POST login/GET me 계약·HMAC v2 cookie를 지원한다. session secret이 없으면 앱 생성 실패. 인증 없는 데이터 GET은 401. 외부 인증은 로그인 POST에서만 일어난다. 기본 secure cookie와 root_path를 operator 프록시에서 검증한다.

`start.sh`는 기존 환경의 uvicorn만 실행한다. 의존성 설치·환경 파일 탐색·DB 생성·배치 실행을 하지 않는다. `PAPER_TRADER_SESSION_SECRET`, `PAPER_TRADER_AUTH_USERS` 또는 pjtmgr 설정, `APP_ROOT_PATH`, `PT_READ_DB`, `PT_PYTHON`을 운영 경계에서 명시한다. 실제 서비스 시작은 이 worker가 하지 않는다.


## 이전 M5 F4 인계: 일일 cycle의 자동 모의 관측

해당 F4 후보의 로컬 변경과 당시 남은 운영 검사는 `../M5_AUTONOMY_IMPLEMENTATION_REPORT.md`, `../artifacts/m5-autonomy/OPERATOR.md`에 있다. 기존 F1~F3 기록도 이전 후보의 증거다. 아래는 네트워크/실시세/설치 없이 수행했던 관련 검사 절차다.

```sh
PYTHONDONTWRITEBYTECODE=1 python -B -m unittest tests_terminal.test_autonomy tests_terminal.test_publication tests_terminal.test_boundaries tests_terminal.test_product tests_terminal.test_prices tests_terminal.test_events tests_terminal.test_acquisition -v
python -B -m tests_terminal.build_fixture ../artifacts/m5-autonomy/operator-base-01
python -B -m tests_terminal.build_autonomy_fixture ../artifacts/m5-autonomy/operator-auto-01
PT_TERMINAL_FIXTURE=../artifacts/m5-autonomy/operator-base-01 PT_AUTONOMY_FIXTURE=../artifacts/m5-autonomy/operator-auto-01 node --test tests_terminal/test_ui.mjs
```

두 fixture는 별도 새 폴더로 생성한다. 자동 fixture는 실제 cycle을 세 번 호출해 대기→성과→원본 정정 보류를 생성하며 수동 observe JSON으로 통과시키지 않는다. 관련 브라우저만 operator가 검사하려면:

```sh
EVIDENCE_CHROME=/path/to/already-permitted-chrome PT_TERMINAL_FIXTURE=../artifacts/m5-autonomy/operator-base-01 PT_AUTONOMY_FIXTURE=../artifacts/m5-autonomy/operator-auto-01 node tests_terminal/browser.mjs ../artifacts/m5-autonomy/operator-browser-01 --autonomy-only
```

390/1440px의 EOD 원문/차이·고정 비용·대기/관측/정정 보류를 실제 페이지에서 검사한다. `--autonomy-only`를 생략하면 기존 화면 회귀도 함께 실행한다. worker는 실제 브라우저를 실행하지 않았다.

설정 계약은 [eod-research.md](docs/eod-research.md), 선택 의존성은 `requirements-calendar.txt`다. `configs/eod-research.example.json`/`daily-acquisition.example.json`은 operator 검토용이다. 운영 예약은 cycle 하나만 검토하고 수동 observe 예약은 추가하지 않는다. paused 설정·인증·실행기·서비스·운영 DB는 이번 변경 대상이 아니다.


## M5 뉴스 연결 보완 — 최신 인계

`../M5_NEWS_LINK_IMPLEMENTATION_REPORT.md`와 `../artifacts/m5-news-link/OPERATOR.md`는 F5 뉴스 연결 후보의 인계 기록이다. [뉴스 연결 계약](docs/news-links.md)은 이름 매핑·모호함·원문 재검증·사건 순서·실제 게시 시각·가격 메타데이터 정정을 설명한다. F4 고정60개와 이전 QA/배포 기록은 보존했다.

`configs/news-watch.example.json`을 검토한 정책의 `news_entities`로 넣고 최상위 version을 갱신한다. `news-acquisition.example.json`의 broad RSS URL 세 개는 실제 허용 URL로 교체하는 자리표시자다. 관찰기업은 계좌에서 읽지 않는다. 이 설정을 worker가 활성화하거나 실제 피드를 호출하지 않았다.

```sh
PYTHONDONTWRITEBYTECODE=1 python -B -m unittest tests_terminal.test_news_link tests_terminal.test_autonomy tests_terminal.test_publication tests_terminal.test_prices tests_terminal.test_events tests_terminal.test_acquisition tests_terminal.test_boundaries tests_terminal.test_product -v
python -B -m tests_terminal.build_fixture ../artifacts/m5-news-link/operator-base-new
python -B -m tests_terminal.build_autonomy_fixture ../artifacts/m5-news-link/operator-auto-new
python -B -m tests_terminal.build_news_fixture ../artifacts/m5-news-link/operator-news-new
PT_TERMINAL_FIXTURE=../artifacts/m5-news-link/operator-base-new PT_AUTONOMY_FIXTURE=../artifacts/m5-news-link/operator-auto-new PT_NEWS_FIXTURE=../artifacts/m5-news-link/operator-news-new node --test tests_terminal/test_ui.mjs
```

모든 fixture 폴더는 새 이름을 쓴다. Node31개는 실제 생산/저장/조회 fixture의 renderer를 사용한다. operator의 기존 허용 Chrome에서 관련9개 실제 화면 검사:

```sh
EVIDENCE_CHROME=/path/to/already-permitted-browser PT_TERMINAL_FIXTURE=../artifacts/m5-news-link/operator-base-new PT_NEWS_FIXTURE=../artifacts/m5-news-link/operator-news-new node tests_terminal/browser.mjs ../artifacts/m5-news-link/operator-browser-new --news-only
```

390/1440의 기업 링크·목록 복귀/필터 유지·다대다/모호함·선행 가격·archive 페이지 이동/간격을 확인한다. 숨겨진 로그인 제목이 아니라 `#screen h1`과 실제 URL/API를 확인한다. 기존 browser 실패 보고서는 수정하지 않았다. worker는 Chrome을 실행하거나 설치·sandbox 우회하지 않는다.

새 명시적 init은 모의 가격 원본의 정정 근거 테이블/인덱스를 추가한다. 전체 원장을 재이관하거나 지우지 않는다. 운영 반영/실제 UI/제한 cycle/예약 재개는 operator 검증 뒤의 별도 단계다.

## M5 공급자 429 제한과 사용량 중단 복구

[공급자 대기 계약](docs/provider-throttle.md)에 host별 중지·Retry-After·1시간 앱 기본 대기·뉴스/시세 구분·분석 DB 초기화와 rollback 제약을 명시했다. 최신 고정 후보는 `../artifacts/m5-provider-throttle/final-candidate/`, 실제 검사와 인계는 `../M5_PROVIDER_THROTTLE_IMPLEMENTATION_REPORT.md` 및 `../artifacts/m5-provider-throttle/OPERATOR.md`다. 새 의존성이나 실제 공급자 요청은 필요 없다.

```sh
PYTHONDONTWRITEBYTECODE=1 python -B -m unittest tests_terminal.test_provider_throttle tests_terminal.test_acquisition tests_terminal.test_autonomy tests_terminal.test_news_link tests_terminal.test_boundaries.Boundaries.test_dependency_direction_and_query_select_boundary -v
PYTHONDONTWRITEBYTECODE=1 python -B ../artifacts/m5-provider-throttle/build_throttle_fixture.py ../artifacts/m5-provider-throttle/operator-fresh-ui
PT_THROTTLE_FIXTURE=../artifacts/m5-provider-throttle/operator-fresh-ui node --test ../artifacts/m5-provider-throttle/test_throttle_ui.mjs
```

fixture는 기존 폴더를 덮어쓰지 않는 새 경로로 생성한다. 모든 입력은 합성이며 운영 기사·계좌·DB를 읽지 않는다. 현재 수익률 수식을 반올림하지 않고 관측값에는 `delta=1e-12`, 미관측에는 `None`을 검사한다.

2026-09-09 사용자 전달에 따르면 operator는 중단 당시 reviewed-05 68개 소스를 배포했고, 18:04 회차에서 뉴스 300개/기업 연결 8개 게시·Yahoo429 1회 뒤 11개 중지·잠금 해제·의미상 partial을 관측했다. 공개 UI와 매일 17:10 KST cycle 활성도 전달됐다. 이는 worker가 운영에 접근해 재검증한 결과가 아니다. 이번 복구는 검사와 문서만 마무리하며 운영 설정을 변경하지 않는다. 공급자 제한 해제·지속 운용·경제적 성과는 미확인이다. 이슈 전체 만료 배너와 기존 무인증 auth/me 500은 별도 후속 문제로 남긴다.
