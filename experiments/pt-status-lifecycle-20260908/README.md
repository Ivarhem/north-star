# Paper-trader 상태·기능 수명주기 — Goal 1

승인 범위: [GOAL_BRIEF.md](GOAL_BRIEF.md). 실제 운영 소스와 일치한다고 제공된
273개 파일을 격리 git baseline 및 [SOURCE_BASELINE.json](SOURCE_BASELINE.json)과
대조한 뒤 구현했다. 후속 4단계는 [ROADMAP.md](ROADMAP.md)의 미착수 backlog다.

기존 실행 config/manifest에서 기능 정책을 공유한다. shadow 기본 제외 + 미실행 +
출력 없음은 `not_applicable`, 활성/수동 실행의 출력·보호값 누락 및 명시적 위험값은
`blocked`다. 마지막 시도, 보존 결과, 마지막 유효 결과, 과거 실패, 자료 시각과
저장 시각을 분리한다. 집계 미확인은 `null/unknown`, 성공한 0건만 확정 0이다.

## 로컬 검증

현재 디렉터리에서 실행한다. 아래 명령은 합성 fixture와 격리 임시 DB만 사용한다.
패키지 설치나 실 pipeline/cron 실행은 필요하지 않다.

```bash
export PT_QA_PYTHON=/Users/ivarhem/backups/polestar-investment-evidence-20260908/qa-venv/bin/python
export TMPDIR="$PWD/artifacts/tmp"
export PYTHONDONTWRITEBYTECODE=1
mkdir -p "$TMPDIR"
"$PT_QA_PYTHON" artifacts/build_review_fixtures.py
"$PT_QA_PYTHON" paper-trader/scripts/check_monitor_ui_contract.py
PYTHONPATH="$PWD/paper-trader:$PWD/paper-trader/tests" "$PT_QA_PYTHON" -m unittest test_monitor_loading_contract -v
PYTHONPATH="$PWD/paper-trader:$PWD/paper-trader/tests" "$PT_QA_PYTHON" -m unittest test_status_lifecycle -v
node --test paper-trader/tests/test_investment_evidence_ui.mjs paper-trader/tests/test_status_lifecycle_ui.mjs
"$PT_QA_PYTHON" artifacts/check_integrity_fixture.py
"$PT_QA_PYTHON" artifacts/package_implementation.py
bash -n paper-trader/scripts/run_research_org_cron.sh
node --check paper-trader/static/monitor.js
"$PT_QA_PYTHON" artifacts/run_local_tests.py
```

`build_review_fixtures.py`가 `artifacts/smoke/view.json`과 합성 DB를 생성한다. 이 fixture는
투자 근거 DOM suite의 필수 입력이다. source-only 복사본에 해당 JSON이 없으면 **Node 실행
전에 생성 명령을 실행**한다. operator 최초 실행에서 보고된 JSON 누락은 준비 누락이며
제품 회귀의 증거가 아니다. 위 순서는 알려진 기존 Python 실패로 중단되기 전에 fixture와
캐시/UI 계약을 검증하도록 구성했다.

`monitor.js` 변경 시 두 HTML의 `v=sha256-…` 값을 현재 JS 바이트 SHA-256의 앞 16자리로
같이 갱신한다. `check_monitor_ui_contract.py`는 실제 실행 가능한 `./static/monitor.js`
script가 정확히 하나이고 현재 내용 해시와 일치하는지 검사한다. 이전 고정 문자열 허용으로
되돌리지 않는다. 다른 투자 근거 hook·탭·인증 URL·스타일 계약 검사는 그대로 유지된다.

QA Python의 실제 버전은 **3.14.7**이다. Python 3.12 문법 검사는 통과했으며 실제
Ubuntu Python 3.12 런타임 검증은 operator가 수행한다. Node는 v24.15.0이며 의존성
추가 없이 DOM 계약을 검증한다. pytest가 없어 기존 인자 없는 함수형 테스트는
`unittest.FunctionTestCase`로 실행한다. 테스트 본문과 기대값은 그대로 실행한다.

전체 Python 회귀는 **기존 실패 1개 때문에 exit 1**이다:
`test_trade_gate_never_promotes_committee_support`는 `research_watch`를 기대하지만
기준 소스와 구현 소스 모두 상위 bucket 보존 fallback인 `watch`를 반환한다.
`trade_eligible=False`는 유지된다. 새 상태 회귀는 별도 명령으로 모두 통과한다.
기준/변경 후 전체 로그와 비교는 [구현 보고](IMPLEMENTATION_REPORT.md)에 있다.

## 화면 검토

[artifacts/browser-harness.html](artifacts/browser-harness.html)을 열면 실제 monitor
상태 렌더링 함수를 사용한 합성 미확인/확정 0/이후 실패 화면을 볼 수 있다.
외부 리소스는 CSP로 차단되어 있으며 운영 인증이나 실제 데이터가 아니다.

지정 headless shell은 worker sandbox에서 SIGTRAP(-5)으로 종료했다. 이후 operator는
검토 `pt_status_lifecycle_review_20260908_01`에서 sandbox 밖의 browser DOM 및 390×844
스크린샷 실행 성공을 보고했다. 이 보고는 worker가 직접 확인한 렌더링 결과와 구분한다.
이번 수정에서는 차단된 worker browser를 반복하지 않았다. 다음 명령은 operator 재현용으로
보존하며, 운영 인증·실제 데이터 화면 검증을 대신하지 않는다.

```bash
PT_BROWSER=/Users/ivarhem/Library/Caches/ms-playwright/chromium_headless_shell-1228/chrome-headless-shell-mac-arm64/chrome-headless-shell
"$PT_BROWSER" --headless --disable-gpu --user-data-dir="$PWD/artifacts/tmp/browser-profile" --dump-dom "file://$PWD/artifacts/browser-harness.html" > artifacts/operator-browser-dom.html
"$PT_BROWSER" --headless --disable-gpu --user-data-dir="$PWD/artifacts/tmp/browser-profile" --window-size=390,844 --screenshot="$PWD/artifacts/operator-browser.png" "file://$PWD/artifacts/browser-harness.html"
```

## 리뷰·적용

- [IMPLEMENTATION_REPORT.md](IMPLEMENTATION_REPORT.md): 동작, 회귀 근거와 제한.
- [CHANGED_FILES.json](CHANGED_FILES.json): application root 상대 변경 파일·해시.
- [artifacts/implementation.patch](artifacts/implementation.patch): `paper-trader/` root 상대 patch.
- [DEPLOYMENT.md](DEPLOYMENT.md): operator의 적용 전 비교·백업·검증·롤백 절차.

운영 반영, 첫 자연 실행, 장기간 효과, 사용자 수요, 수익은 이번 구현으로 검증되지
않았다. 기존 투자 근거 기능의 선행 배포 사실은 제공된
[references/DEPLOYMENT_EVIDENCE.json](references/DEPLOYMENT_EVIDENCE.json)을 보존한다.
