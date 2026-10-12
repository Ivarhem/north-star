# P1 rounding-01 고정 인계

최신 후보는 이 문서 옆 `final-candidate/source/`, `source-manifest.json`, `source.tar.gz`다. 이전 P1 `../../final-candidate`의81개와 manifest `536458a2238f4836bee80e883e71a7004dcc401dd224ad5d95e4104677fc9011`는 수정하지 않았다. `patch.diff`/`rollback.diff`는 그81개 기준, `cumulative.patch.diff`/`cumulative.rollback.diff`는 원래 P1 시작70개 기준이다. 적용/되돌리기 모두 합성 소스 복사본에서 hash 대조했다. 운영 적용 명령은 실행하지 않았다.

런타임은 paper_risk/paper_execution만 변경했다. 가격은 슬리피지 후, 수수료는 명시 선언에서 six_decimals_half_up으로 먼저 확정한다. 위험·수량·반환 체결·회계가 동일한 금액을 사용한다. 반환 체결의 단가×수량+비용으로 예산을 검사하며0이 되는 가격은 미체결이다. 수수료 반올림은 기존 정밀도 규칙이며 새로운 면제 정책이 아니다. 기존 회계/transaction/잔량 취소/조회/UI/automatic-eod는 해시 불변이다.

## 좁은 재검증

기존 허용 Python(3.12 호환, worker3.14.7)/Node를 사용한다. 설치·네트워크·운영 DB 없이 새 합성 폴더에서 실행한다. `R`은 고정 source 절대 경로, `Q`는 허용된 검사 폴더, `PY`/`NODE`는 기존 실행 파일이다.

```sh
cd "$R"
PYTHONDONTWRITEBYTECODE=1 "$PY" -B -m unittest tests_terminal.test_paper_rounding tests_terminal.test_paper_simulation -v
PYTHONDONTWRITEBYTECODE=1 "$PY" -B -m tests_terminal.build_paper_simulation_fixture "$Q/ui-fresh"
PT_PAPER_SIMULATION_FIXTURE="$Q/ui-fresh" "$NODE" --test tests_terminal/test_paper_simulation_ui.mjs
```

이 review의 `operator-evidence`에는 원래 독립 probe/고정 회계 oracle을 변경 없이 복사했다. 아래 `REVIEW`는 이 문서가 있는 디렉터리다. 독립 probe의 임시 SQLite는 반드시 허용 Q 안으로 지정한다. 운영 DB를 인자로 주지 않는다.

```sh
mkdir -p "$Q/tmp"
PYTHONDONTWRITEBYTECODE=1 "$PY" -B "$REVIEW/operator-evidence/rounding_probe.py" --terminal-dir "$R/terminal"
TMPDIR="$Q/tmp" PYTHONDONTWRITEBYTECODE=1 "$PY" -B "$REVIEW/operator-evidence/accounting_integration_probe.py" --candidate-root "$R"
```

worker 결과: 신규7+기존P1 24=31통과, 독립 회계13대조 일치, renderer7통과. 원래 재현은2주×0.333335, 비용0, 현금0.333334. 실제 합성 서비스 경로는2주×160.000003, 현금160.000002와 초과 잔량예약 취소를 저장·조회하고 재처리해도 체결1건이다. before-tests.log는 수정 전 결함 재현이며 삭제하지 않았다. 기존72검사와 처음 operator13대조는 역사적 근거로 유지한다. 새 후보에 대한 Ubuntu/실브라우저 독립 검증과 운영 반영은 별도다.

## 보존·되돌리기 경계

패치는 소스만 포함한다. 기존 실제 기록/DB를 지우거나 과거 체결을 재계산하지 않는다. 이전 후보로 되돌리면 원래 반올림 결함도 돌아오므로 수정본 적용 여부는 operator 검토 사항이다. 예약/서비스/인증/계좌/실주문/시장·모델 호출을 변경하지 않았다. P2/P3를 시작하지 않으며 합성 손익은 실제 수익이 아니다.
