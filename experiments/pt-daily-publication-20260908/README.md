# 현재 작업: 전체 재설계 M0–M4

최신 구현·검증 명령은 [WHOLE_REFACTOR_README.md](WHOLE_REFACTOR_README.md), 진행은 [WHOLE_REFACTOR_PROGRESS.json](WHOLE_REFACTOR_PROGRESS.json)을 참조한다. 아래 내용은 이전 단계의 기록이며 최신 운영 사실을 대신하지 않는다.

---

# 유지보수 중 실행 관리 리팩토링 — 묶음1

제공 operator receipt상 복구298개는 2026-09-09 12:09 KST 배포됐고, 12:23 KST
주요 배치·예약의 중지가 확인됐다. Native는 운영을 재조회/재활성화하지 않았다.
자연 게시 성공을 기다리는 이전 순서는 전체 이관 후 통합/제한 재개 단계로 옮겼다.

이번에는 연구 실행 관리만 추출했다. 공통 정책은 명시적인 paused이며 shell/직접main/
private worker를 같은 guard에 연결했다. 분석·기사·추천·writer·게시 코드는 유지한다.
[묶음1 보고서](REFACTOR_STAGE1_REPORT.md), [로드맵](REFACTOR_ROADMAP.md),
[실행 가능한 격리 검사·operator 인계](artifacts/refactor-stage1/OPERATOR.md)를 따른다.
고유62개 검사 통과, 새298기준9개 변경/후보302개 patch의 적용·역적용 hash 검증 완료.

worker의 ps sandbox 차단은 우회하지 않았다. 실제 synthetic 프로세스는 검증했지만
실제 OS metadata/Linux subreaper는 operator Python3.12 검증 전이다. 배치 재활성화와
2번 이후 묶음은 시작하지 않았다. 아래는 이전 구현/검증 시점의 기록이다.

---

# 재생성 fixture 정합성 보완 — 최신 후보

Q02의 신규 Node1건 실패를 현재 표시 계약에 맞춰 수정했다. 제품 runtime은 그대로이며
테스트1개에서 MFI/CMF 반대근거 양성 검사와 뉴스 방향 비전파 부정 검사를 강화했다.
새 격리 checkout에서 smoke/ui/article/org fixture를 재생성하고 전체 Node47을 한 번
실행해 47통과/0실패를 확인했다. 기존 artifact로 통과시키지 않았다.

원래 운영290개 기준 후보298개, 누적37개 변경이다. Q02 대비 테스트1개 외297개 소스는
hash 불변이다. [상세 결과](artifacts/generated-fixture-review/IMPLEMENTATION.md),
[최신 재생성 명령·인계](artifacts/generated-fixture-review/OPERATOR.md),
[검증 JSON](artifacts/generated-fixture-review/results.json)을 따른다.

Q02의 browser31/기타 검사와 기존111 동일1실패는 별도 증거로 보존했다. 최종 operator
동결/시각 검토·배포·자연 유효 기사 게시 확인은 미완료다. Q02 receipt와 실제 제공
manifest bytes hash의 차이는 기록했고 실제298개 source는 대조해 일치했다.
모듈화 미착수. 아래 내용은 이전 후보 기록이며 현재 수치/절차는 위 링크가 기준이다.

---

# Paper-trader 단계2 · UI · 게시 복구

최신 구현은 **검증된 기사 기반 기록의 게시 경로**다. 기본24시간 편집 정책과 기사별
선택을 실제 저장/재조회/CLI/API/UI에 연결했다. 미확인 가격은 검증 사실과 분리하며,
전체 partial/정상0/제외/만료/마지막 유효 결과 및 추천 보호를 보존한다.

[구현·계약·실제 검사](artifacts/article-publication-review/IMPLEMENTATION.md)와
[최소 실행 명령·fixture 생성 순서·operator 브라우저/적용 절차](artifacts/article-publication-review/OPERATOR.md)를
먼저 읽는다. Python 고유103개·Node36개, UI/HTTP/asset 및 patch 적용·역적용 hash 통과.
현재 누적 [patch](artifacts/recovery.patch)와 [manifest](RECOVERY_CHANGED_FILES.json)는
최초 운영290개 기준36개 변경/후보298개다. 이전 writer 및 Q01 검증은 보존했다.

이번 복구 후보의 Ubuntu3.12/브라우저31개/독립QA/배포/자연 회차의 유효 기사 게시는
operator 확인 전이다. 합성 성공을 운영 복구로 기록하지 않는다. 모듈화 미착수.
아래는 이전 구현 시점의 설명이며 현재 수치/명령은 위 문서를 따른다.

---

# Paper-trader 단계 2 + 승인된 UI 우선 개선

최신 추가 보완은 **쓰기 귀속·보호 요약 복구**다. [결과](artifacts/writer-guard-review/IMPLEMENTATION.md)와
[영향 검사/브라우저 재검증 명령](artifacts/writer-guard-review/OPERATOR.md)을 사용한다.
누적 patch는 배포본290개 기준28개 변경, 후보294개다. 이전 recovery-qa-01 통과 기록은
보존했고, 이번 후보의 독립 QA/배포/자연 관측은 아직 완료하지 않았다.


## 최신: 게시 연결·상태 의미 복구

`pt_publication_status_recovery_20260909_01`의 F01–F06 로컬 구현을 완료했다.
실제 생성 파일 → 재조회 → 범주 게시 → 실제 renderer를 연결해 검증했고, 정상0/실패/
이전 유효 결과와 필수 보호를 유지했다. [RECOVERY_IMPLEMENTATION_REPORT.md](RECOVERY_IMPLEMENTATION_REPORT.md),
[RECOVERY_CHANGED_FILES.json](RECOVERY_CHANGED_FILES.json), [검증·적용·읽기 전용 관측 절차](artifacts/recovery/OPERATOR.md)를 먼저 읽는다.
배포본 290개 기준 최소 변경은 [artifacts/recovery.patch](artifacts/recovery.patch)다.
독립 QA·이번 복구 배포·자연 회차 관측은 operator 미완료 상태다.

빠른 복구 재현은 아래 환경을 설정한 뒤 수행한다. 전체 명령과 기존 Node fixture
생성 순서, 실제 브라우저의 `--recovery` 모드는 위 operator 절차에 있다.

```sh
export PT_PY=/Users/ivarhem/backups/polestar-investment-evidence-20260908/qa-venv/bin/python
export PT_NODE=/Users/ivarhem/.nvm/versions/node/v24.15.0/bin/node
export PYTHONDONTWRITEBYTECODE=1
export TMPDIR="$PWD/artifacts/tmp"
export PYTHONPATH="$PWD/paper-trader:$PWD/paper-trader/tests"
mkdir -p "$TMPDIR"
"$PT_PY" -m unittest -v test_publication_recovery
"$PT_NODE" --test paper-trader/tests/test_recovery_ui.mjs
"$PT_PY" artifacts/recovery/produce_publication_fixture.py
"$PT_NODE" artifacts/recovery/render_publication_fixture.mjs
```

기존 UI+단계2는 `UI_OPERATOR_DEPLOYMENT_RESULT.json`에 기록된
2026-09-08 22:45:54 KST 배포가 완료됐다. 아래 절의 이전 QA/배포 대기 문구는 당시
기록이며 실제 배포 receipt를 뒤집지 않는다. 이전 manifest/patch/감사 증거도 보존했다.
이번 복구 후보에 이전 patch를 다시 적용하지 않는다. 거래 캘린더/유효기간 근거 부족,
prediction writer 귀속 미확정, 실제 context 시간초과 개선 여부는 별도 관측이 필요하다.
단계3b 모듈화는 운영 회차 검증 후의 인계 계획만 남겼으며 시작하지 않았다.

## 이전 단계2·UI 구현 기록

GOAL_BRIEF.md의 데이터 계약·핵심 게시 구현을 보존하고, 명시된 후속 권한
`owner_chatgpt_20260908_pt_ui_readability_priority`에 따라 UI_PRIORITY_BRIEF.md의
가독성 범위를 같은 Goal에서 구현했다. 조회 API/저장소/추천 계산/연구 루프의 후속
개편은 시작하지 않았다. 운영 적용, 실제 Python3.12, 브라우저 QA와 자연 실행은
operator 담당이다. 주문/브로커 실행, 모델/외부 API 호출, 서비스/cron 변경은 없었다.

현재 UI는 오늘 분석·성과 검증·모의 운용·운영 상태로 탐색하며, 원래 18개 화면과
세 분석 scope의 자료·위험·원래 시각을 유지한다. [UI_IMPLEMENTATION_REPORT.md](UI_IMPLEMENTATION_REPORT.md),
[UI_FEATURE_INVENTORY.md](UI_FEATURE_INVENTORY.md), [artifacts/ui-acceptance-results.json](artifacts/ui-acceptance-results.json)을 먼저 읽는다.
실제 Chromium은 sandbox SIGTRAP으로 시작하지 못했다. 아래 harness를 제공하며 실제
스크린샷/레이아웃·키보드 검증은 미완료로 기록했다.

**브라우저 검토 후 수정 `pt_ui_browser_fix_20260908_01`:** operator가 직전 동결
후보를 실제 렌더했고 28개 중 13개 실패를 확인했다. 그 결과와 이미지는
`artifacts/ui-review-01/operator-browser-after/`에 보존했다. 44px/13px legacy
스타일, 중복 scope/정상 상태, harness 인용과 독립 fixture를 수정했다.
[UI_BROWSER_CORRECTION_REPORT.md](UI_BROWSER_CORRECTION_REPORT.md)를 먼저 읽는다.
수정 후보는 operator 재검증 전이며 배포 준비 완료로 표시하지 않는다.

`paper-trader/`가 제품 소스다. 추가 의존성은 없다. 기존 Python 서비스와
dependency-free Node 검사만 사용한다. 이 workspace에서 전체 pipeline이나 cron
wrapper를 실행하지 않는다. 전체 pipeline에는 브로커 관련 경로가 포함돼 있다.

## 재현 순서

아래는 campaign root에서 실행한다. Python은 supplied Mac QA 3.14.7,
Node는 v24.15.0이다. Linux operator는 같은 명령에 격리 QA Python 3.12와 Node를 지정한다.
환경변수는 테스트 임시 파일을 campaign 안에 한정한다. 실제 인증 파일/DB lifespan은 쓰지 않는다.

```sh
export PT_PY=/Users/ivarhem/backups/polestar-investment-evidence-20260908/qa-venv/bin/python
export PT_NODE=/Users/ivarhem/.nvm/versions/node/v24.15.0/bin/node
export TMPDIR="$PWD/artifacts/tmp"
export PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH="$PWD/paper-trader:$PWD/paper-trader/tests"
mkdir -p "$TMPDIR"

# Node보다 먼저 합성 smoke JSON 생성. 운영 store에 실행하지 않는다.
"$PT_PY" paper-trader/scripts/smoke_investment_evidence.py
"$PT_PY" paper-trader/scripts/ui_priority_fixture.py
"$PT_NODE" --test paper-trader/tests/test_investment_evidence_ui.mjs paper-trader/tests/test_status_lifecycle_ui.mjs paper-trader/tests/test_ui_priority.mjs
"$PT_PY" paper-trader/scripts/check_monitor_ui_contract.py
"$PT_PY" -m unittest -v test_daily_publication_edges.EdgeTests test_monitor_loading_contract test_ui_asset_loading

# 동일 입력/환경의 before-after 측정이 acceptance의 선행조건이다.
"$PT_PY" artifacts/measure_resources.py
"$PT_PY" artifacts/run_acceptance.py
"$PT_PY" artifacts/baseline_probes.py
"$PT_PY" artifacts/dependency_inventory.py

# 다음 두 명령은 각각 기존 bucket 기대값 실패 1개로 exit 1이 정상적인 관측값이다.
# 전체 suite를 성공 처리하거나 실패를 무시하는 wrapper를 붙이지 않는다.
"$PT_PY" artifacts/run_regressions.py artifacts/baseline
"$PT_PY" artifacts/run_regressions.py artifacts/phase2-checkpoint/paper-trader
"$PT_PY" artifacts/run_regressions.py paper-trader
"$PT_PY" artifacts/package_release.py
```

## Operator 브라우저 재현 (worker에서는 차단됨)

먼저 위 smoke와 UI fixture를 생성한다. 아래는 허용된 operator 환경에서 실행할
명령이며 실행 완료 receipt가 아니다. 새 브라우저 설치나 sandbox 비활성화는 필요하지 않다.
동일 fixture, 같은 viewport로 실제 제품 두 버전을 렌더한다. 모든 HTTP는 CDP 합성 응답으로
대체하고 GET 이외 요청은 거부한다. root는 계좌/운영 경로가 아닌 아래 소스 복사본이다.

```sh
export EVIDENCE_CHROME=/Users/ivarhem/Library/Caches/ms-playwright/chromium_headless_shell-1228/chrome-headless-shell-mac-arm64/chrome-headless-shell
"$PT_NODE" --check paper-trader/scripts/browser_ui_priority.mjs
"$PT_NODE" paper-trader/scripts/browser_ui_priority.mjs artifacts/ui-browser-before artifacts/phase2-checkpoint/paper-trader --baseline
"$PT_NODE" paper-trader/scripts/browser_ui_priority.mjs artifacts/ui-browser-after paper-trader
```

수정 후보 재검증은 마지막 명령의 출력 경로를 `artifacts/ui-browser-corrected-01`로
지정해 이전 증거를 보존한다. 새 harness는 관련 이동/정상0/실패/확대 시나리오마다
새 문서와 fixture로 시작하며 실제 status 렌더를 기다린다. 관련 이동에서는 시장·scope·
정확한 티커를 확인하고 정상0/보존2개의 기대는 유지한다. before의 `--baseline` 통과를
새 UI 기준 통과로 해석하지 않는다.

각 출력의 `browser-report.json`, `mobile-*-card.png`, `desktop-*.png`, `narrow-*.png`,
`zoom-200.png`, `empty-performance.png`, `confirmed-zero.png`, `failed-retained.png`를
검토한다. 실제 생성된 경로만 증거에 등록한다. baseline에서 새 UI 단언은 적용하지
않지만 같은 화면/fixture의 크기·작은 글자·요청 수를 기록한다. 비교·본문 판독·겹침은
operator가 실제 이미지로 확인한다. harness의 200% 상당 CSS viewport 외에 브라우저
도구의 실제 200% 확대도 수동 확인한다. 실제 운영 로그인 화면은 별도 검증이다.

JS/CSS를 수정했다면 두 HTML의 cache key를 다음 명령으로 갱신한 뒤 loader 검사를 한다.

```sh
"$PT_PY" paper-trader/scripts/update_monitor_assets.py
"$PT_PY" paper-trader/scripts/check_monitor_ui_contract.py
```

## 두 종류의 patch

- phase2 완료본 → UI만: `UI_CHANGED_FILES.json`, `artifacts/ui-only.patch` (13개 파일).
- 원래 운영 기준 → phase2+UI: `CHANGED_FILES.json`, `artifacts/implementation.patch` (22개 파일).

두 patch를 연속 적용하지 않는다. 적용 대상의 실제 hash에 맞는 하나를 고른다.
`artifacts/phase2-checkpoint/`는 구현 완료 보존본이며 운영 배포본을 뜻하지 않는다.

smoke DB는 `artifacts/smoke/synthetic-evidence-review01.sqlite3`의 합성 전용 파일이다.
코드/fixture 개정 후 이전 smoke DB가 남아 있으면 해당 파일을 별도 보관한 뒤 새로
생성한다. 운영 DB 삭제나 VACUUM은 필요하지 않다. clean release 복사본에는 runtime DB를 넣지 않는다.

## 검토할 산출물

- [IMPLEMENTATION_REPORT.md](IMPLEMENTATION_REPORT.md): 변경·회귀·한계
- [DATA_CONTRACT.md](DATA_CONTRACT.md): 기존 필드 매핑, 신선도와 재사용 계약
- [CORE_PUBLICATION_PATH.md](CORE_PUBLICATION_PATH.md): 단계별 소비/생산 의존관계와 게시 경계
- [artifacts/acceptance-results.json](artifacts/acceptance-results.json): 24개 assertion 결과
- [artifacts/resource-comparison.json](artifacts/resource-comparison.json): 합성 시간·행·바이트 측정
- [CHANGED_FILES.json](CHANGED_FILES.json), [artifacts/implementation.patch](artifacts/implementation.patch): 최소 변경분
- [DEPLOYMENT.md](DEPLOYMENT.md), [OPERATOR_OBSERVATION.md](OPERATOR_OBSERVATION.md): operator 적용·복구·자연 실행 확인

현재 제공된 운영 소스에는 이 새 계약을 만족하는 거래 캘린더가 없다. 날짜 일봉은
검증 가능한 세션 자료가 공급될 때 daily use로 판정할 수 있으며, 기본 상태에서는
`calendar_evidence_missing`이다. 기존 mover의 `captured_at`만으로 장중 신선도를
부여하지 않는다. 기능 구현/검사 통과와 현재 자료 확보·공개 배포·수요·수익은 별개다.
