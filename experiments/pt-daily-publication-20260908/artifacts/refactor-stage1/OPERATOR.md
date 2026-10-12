# 묶음1 독립 검증 — 배치 재활성화 금지

새298개 배포 기준의 stage1 patch만 검토한다. 운영 pause receipt는 제공 증거이며
Native가 재확인/변경하지 않았다. 기존 복구 patch를 덮거나 중복 적용하지 않는다.

격리 campaign root에서 기존 Python3.12 QA runtime을 지정한다. 설치/네트워크/실제
pipeline/cron/브로커를 실행하지 않는다. 테스트가 temporary root에 synthetic enabled
정책을 만들 뿐 제품 `configs/research_execution.json`은 paused로 남아야 한다.

```sh
export PT_PY=/path/to/existing/qa/python3.12
export PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH="$PWD/paper-trader:$PWD/paper-trader/tests"
export TMPDIR="$PWD/artifacts/tmp"
export PT_WRITER_AUDIT_DIR="$PWD/artifacts/refactor-stage1/operator-test-journal"
mkdir -p "$TMPDIR"
# 실제 OS PID/조상 메타데이터와 Linux subreaper를 사용하는 필수 독립 검사:
PT_TEST_REAL_PROCESS_METADATA=1 "$PT_PY" -m unittest -v test_research_execution
"$PT_PY" -m unittest -v test_writer_receipts test_publication_recovery test_status_lifecycle
bash -n paper-trader/scripts/run_research_org_cron.sh
bash -n paper-trader/scripts/research_org_worker.sh
```

Native의 환경 제한을 재현하려면 `PT_TEST_REAL_PROCESS_METADATA`를 생략한 synthetic
metadata 모드18개를 실행한다. 이 모드는 실제 OS reader 검증을 대체하지 않는다.
모든 프로세스는 합성 코드이며 실제 pipeline body는 실행하지 않는다. 기존 worker의
ps 차단을 sandbox 해제/다른 바이너리/외부 서버로 우회하지 않는다.

timeout/SIGTERM/SIGINT receipt의 owned_pids가 실제 살아 있지 않음, cleanup_verified,
lock_released, 같은 inode 즉시 재진입, 이전 성공 보존을 확인한다. 실제 backend에서
추가 실패가 있으면 신규 blocker로 기록하고 배포/재활성화를 중단한다. UI/브라우저와
전체111은 이번 좁은 실행 모듈 검증 때문에 반복할 필요 없다.

`REFACTOR_STAGE1_CHANGED_FILES.json`의 before/after를 새298개 운영 baseline과 비교한다.
수정5개/추가4개, 후보302개다. pause 정책과 새 runtime/worker를 한 묶음으로 적용해야
한다. 변경 대상 bytes·권한을 기존 operator 절차로 백업한다. DB/원문/계좌 전체를
worker로 전달하지 않는다. 독립 검토 뒤 operator가 승인된 checkout에서만 다음을 사용한다.

```sh
git -C "$PT_TARGET" apply --check "$PWD/artifacts/refactor-stage1/patch.diff"
git -C "$PT_TARGET" apply "$PWD/artifacts/refactor-stage1/patch.diff"
# 문제가 있으면 이번 stage1만 역적용. 이후 편집이 있으면 자동 덮어쓰기 금지.
git -C "$PT_TARGET" apply --reverse --check "$PWD/artifacts/refactor-stage1/patch.diff"
git -C "$PT_TARGET" apply --reverse "$PWD/artifacts/refactor-stage1/patch.diff"
```

실제 pause 정책은 enabled로 바꾸지 않는다. cron14개/Mac launch agent를 복원하지 않는다.
웹 서비스·관련 없는 서비스·보호성 거래 감시를 변경하지 않는다. 종료 기록은 실행
metadata이며 제품 게시 최신성/경제적 성공의 증거가 아니다.

남은 순서와 통합/제한 재개 조건은 `REFACTOR_ROADMAP.md`를 따른다. Mac ops의
--dry-run은 현재 원격 실행 위험이 있으므로 사용하지 않는다. preview/execute 분리는
다음 이관 범위에 남겼으며 여기서 수정/실행하지 않았다.
