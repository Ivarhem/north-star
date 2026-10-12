# 추가 보완 재검증

직전 recovery-qa-01은 미배포다. 최신 누적 `RECOVERY_CHANGED_FILES.json`/`artifacts/recovery.patch`를
사용한다. 이전 후보에 누적 patch를 중복 적용하지 않는다. 운영 source는 원래290개 기준과
대조하며, 기존 `artifacts/recovery/OPERATOR.md`의 백업·최소 적용·역적용 절차를 유지한다.

이번 재검토13개 파일은 `delta-manifest.json` 참조. wrapper schedule/기존 flock 호출은
변경하지 않았고 upper-limit JSON 두 쓰기만 receipt로 감쌌다. 추가 런타임 모듈
`writer_receipts.py`를 누락하면 안 된다. 참여 writer들이 같은 source root의
`state/writer-audit/`를 읽고 쓸 수 있는지도 기존 운영 권한 안에서 확인한다.

campaign root의 supplied QA 환경에서:

```sh
export PT_PY=/Users/ivarhem/backups/polestar-investment-evidence-20260908/qa-venv/bin/python
export PT_NODE=/Users/ivarhem/.nvm/versions/node/v24.15.0/bin/node
export PYTHONDONTWRITEBYTECODE=1
export TMPDIR="$PWD/artifacts/tmp"
export PYTHONPATH="$PWD/paper-trader:$PWD/paper-trader/tests"
export PT_WRITER_AUDIT_DIR="$PWD/artifacts/writer-guard-review/operator-test-journal"
mkdir -p "$TMPDIR"
"$PT_PY" -m unittest -v test_writer_receipts test_publication_recovery test_status_lifecycle test_daily_publication test_daily_publication_edges.EdgeTests test_monitor_loading_contract test_ui_asset_loading
"$PT_PY" artifacts/recovery/build_ui_fixture.py
"$PT_NODE" --test paper-trader/tests/test_recovery_ui.mjs paper-trader/tests/test_status_lifecycle_ui.mjs paper-trader/tests/test_ui_priority.mjs
"$PT_PY" paper-trader/scripts/check_monitor_ui_contract.py
bash -n paper-trader/scripts/run_market_data_freshness_cron.sh
"$PT_NODE" --check paper-trader/scripts/browser_ui_priority.mjs
```

Ubuntu에서는 PT_PY/Node 경로만 승인된 격리 QA runtime으로 지정한다. 이 시험용
PT_WRITER_AUDIT_DIR를 실제 서비스 환경 설정으로 옮기지 않는다. 전체 wrapper/pipeline,
네트워크·실제 모델·운영 DB를 검사 대신 실행하지 않는다.

기존 synthetic browser fixture와 operator가 이미 사용한 브라우저를 사용한다:

```sh
PT_UI_FIXTURE_ROOT="$PWD/artifacts/recovery/ui-fixture" \
  "$PT_NODE" paper-trader/scripts/browser_ui_priority.mjs artifacts/writer-guard-review/operator-browser paper-trader --recovery
```

기존29개이며 복구 상단 검사 내용이 강화됐다. `--baseline`으로 후보 판정을 대신하지 않는다.
새 설치/--no-sandbox/worker 우회 없음. `recovery-org.png`에서 필수 단계 검사 통과와
무결성 실패/게시 보류가 함께 보이고, 상단 KST·상세 원래 ISO가 보존되는지 확인한다.

배포 후 다음 자연 회차에서만, 기존 읽기 전용 metadata 조회로 다음을 기록한다.

1. 새 cycle/stage ID와 stage_pid, 관측 구간·receipt cursor, 정확한 네 경로의
   PID/session/전후 서명 연결. 과거 22:15 회차에 소급하지 않는다.
2. verified_external_count와 blocking unexpected_count를 구분한다. 현재 자식의
   미선언/미확정 변경은 계속 차단되는지 보고한다. 운영 장애를 주입하지 않는다.
3. receipt 작성 실패·lock timeout·관측 불가를 정상0/게시 성공으로 바꾸지 않는다.
   실제 서비스 사용자/경로 권한 문제는 설정 우회 대신 별도 blocker로 기록한다.
4. core 범주별 게시 또는 calendar/age/자격 보류 사유, 이전 유효 결과 identity·원래 시각,
   저장/재사용 행 증가, receipt 행/bytes 증가와 실제 단계 지연을 집계만 남긴다.
5. 원본/분석/수집 시각과 프로세스/검사/자격의 기존 복구 기준도 유지한다.

worker에서 receipt 관련 과거 운영 기록을 생성/고치거나 production을 조회하지 않았다.
실제 운영 정상화와 지속 효과는 자연 회차 증거가 있어야 판단할 수 있다.
