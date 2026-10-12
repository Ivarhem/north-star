# Paper-trader 단계 2: 격리 구현 검토

승인 범위는 GOAL_BRIEF.md의 데이터 계약과 핵심 일일 게시 경로다. 운영 적용,
실제 Python 3.12 실행, 브라우저 QA와 다음 자연 실행은 operator가 담당한다.
후속 세 단계, 주문/브로커 실행, 모델/외부 API 호출, 서비스/cron 변경은 수행하지 않았다.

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
"$PT_NODE" --test paper-trader/tests/test_investment_evidence_ui.mjs paper-trader/tests/test_status_lifecycle_ui.mjs
"$PT_PY" paper-trader/scripts/check_monitor_ui_contract.py
"$PT_PY" -m unittest -v test_daily_publication_edges.EdgeTests test_monitor_loading_contract

# 동일 입력/환경의 before-after 측정이 acceptance의 선행조건이다.
"$PT_PY" artifacts/measure_resources.py
"$PT_PY" artifacts/run_acceptance.py
"$PT_PY" artifacts/baseline_probes.py
"$PT_PY" artifacts/dependency_inventory.py

# 다음 두 명령은 각각 기존 bucket 기대값 실패 1개로 exit 1이 정상적인 관측값이다.
# 전체 suite를 성공 처리하거나 실패를 무시하는 wrapper를 붙이지 않는다.
"$PT_PY" artifacts/run_regressions.py artifacts/baseline
"$PT_PY" artifacts/run_regressions.py paper-trader
"$PT_PY" artifacts/package_release.py
```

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
