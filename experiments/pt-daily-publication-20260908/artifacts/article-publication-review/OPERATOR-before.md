# 복구 후보 검증·최소 반영·자연 관측

이 문서는 실행 절차다. 이번 worker는 운영 검증/반영/서비스 제어를 수행하지 않았다.
기존 UI 배포 완료 receipt와 이번 미배포 복구 후보를 구분한다.

## 격리 검증

campaign root에서 실행한다. operator Ubuntu QA에서는 PT_PY만 격리 Python 3.12로
지정한다. 전체 pipeline/main/cron 또는 실제 DB를 실행하지 않는다.

```sh
export PT_PY=/Users/ivarhem/backups/polestar-investment-evidence-20260908/qa-venv/bin/python
export PT_NODE=/Users/ivarhem/.nvm/versions/node/v24.15.0/bin/node
export PYTHONDONTWRITEBYTECODE=1
export TMPDIR="$PWD/artifacts/tmp"
export PYTHONPATH="$PWD/paper-trader:$PWD/paper-trader/tests"
mkdir -p "$TMPDIR"

# smoke/fixture를 Node보다 먼저 생성한다. 새 복구 경로에만 저장한다.
"$PT_PY" paper-trader/scripts/smoke_investment_evidence.py --output artifacts/recovery/smoke
"$PT_PY" paper-trader/scripts/ui_priority_fixture.py --output artifacts/recovery/ui-fixture
"$PT_PY" artifacts/recovery/build_ui_fixture.py
"$PT_PY" -m unittest -v test_publication_recovery test_daily_publication test_daily_publication_edges.EdgeTests test_investment_evidence test_investment_evidence_review test_status_lifecycle test_monitor_loading_contract test_ui_asset_loading test_investment_evidence_routes
"$PT_NODE" --test paper-trader/tests/test_recovery_ui.mjs paper-trader/tests/test_investment_evidence_ui.mjs paper-trader/tests/test_status_lifecycle_ui.mjs paper-trader/tests/test_ui_priority.mjs
"$PT_PY" paper-trader/scripts/check_monitor_ui_contract.py
"$PT_PY" artifacts/recovery/produce_publication_fixture.py
"$PT_NODE" artifacts/recovery/render_publication_fixture.mjs
```

기존 Node 회귀는 이미 보존된 `artifacts/smoke`·`artifacts/ui-fixture`를 읽는다.
복구 브라우저는 새 fixture를 명시적으로 지정한다. campaign 전달 시 이 합성 fixture
폴더들도 함께 전달한다. Node의 DOM 모형은 실제 레이아웃/접근성 QA를 대체하지 않는다.

```sh
# 이미 허용된 operator 브라우저 경로를 EVIDENCE_CHROME에 지정한다.
# 새 설치, --no-sandbox, sandbox 해제 금지. 모든 요청은 합성 응답으로 가로챈다.
PT_UI_FIXTURE_ROOT="$PWD/artifacts/recovery/ui-fixture" \
  "$PT_NODE" paper-trader/scripts/browser_ui_priority.mjs artifacts/recovery/operator-browser paper-trader --recovery
```

현재 worker에서는 실행하지 않은 명령이다. 기존 28개+복구 조직 상태 1개가 통과해야 한다.
390/320/1440px의 폰트·버튼·모바일 스크롤, 정상0·실패last-good·부분/보류,
관련 링크 복귀, 원장2/신규0, 건강58/무결성6·검사 실패 스크린샷을 실제로 확인한다.
`--baseline`은 새 수용 기준을 건너뛰므로 후보 판정에 사용하지 않는다.

원래 111개 비교를 재현할 필요가 있으면 아래 둘을 각각 실행한다. 각각 종료1,
`test_trade_gate_never_promotes_committee_support` 정확히 한 실패가 기존 관측이다.
다른 실패는 신규 문제이며 suite 전체를 예외 처리하지 않는다.

```sh
"$PT_PY" artifacts/run_regressions.py artifacts/recovery-baseline/paper-trader
"$PT_PY" artifacts/run_regressions.py paper-trader
```

## 최소 반영과 되돌리기 (operator 권한 내 별도 실행)

`RECOVERY_CHANGED_FILES.json`은 배포본 290개 기준이다. full source_manifest는
292개 hash 목록이며 전체 소스/DB 사본이 아니다. 269개는 hash 불변,
21개 수정+2개 테스트 추가만 `artifacts/recovery.patch`에 들어 있다.

1. 실제 배포 source가 baseline 290개와 모두 일치하는지 확인한다. dirty/mismatch가
   있으면 적용을 중단하고 해당 차이를 대조한다. 이 worker의 성공 보고로 대체하지 않는다.
2. operator의 기존 백업 절차에 따라 변경 대상 21개 원본 bytes·권한과 현재 release
   manifest를 보관한다. 기존 운영 DB/이력은 삭제·이관하지 않는다. 별도 일반 운영 백업은
   operator가 기존 정책에 따라 담당하며 worker로 DB/계좌 자료를 내보내지 않는다.
3. 독립 격리 QA 후 승인된 적용 대상에서 최소 patch를 검토/적용한다. patch는
   paper-trader root 상대경로다. `PT_TARGET`은 operator의 승인된 checkout만 지정한다.

```sh
git -C "$PT_TARGET" apply --check "$PWD/artifacts/recovery.patch"
git -C "$PT_TARGET" apply "$PWD/artifacts/recovery.patch"
```

4. 전체후보 292개 hash와 두 HTML의 JS hash, 기존 auth/URL/HTTP 상태를 확인해
   operator receipt에 시각과 함께 남긴다. 필요한 서비스 운영은 operator 기존 절차만 사용한다.
5. 실패 시 역 patch check/apply로 **이번 변경만** 되돌린다. 이후 다른 변경이 있으면
   자동 덮어쓰지 않고 백업/차이를 대조한다. 2개 추가 검사 파일만 역 patch로 제거된다.
   DB의 기존 유효 결과/이력을 지우지 않는다.

```sh
git -C "$PT_TARGET" apply --reverse --check "$PWD/artifacts/recovery.patch"
git -C "$PT_TARGET" apply --reverse "$PWD/artifacts/recovery.patch"
```

workspace에서는 변경 파일만 담은 임시 scratch에서 apply/역apply 및 bytes 일치를 이미 검증했다.
이 검증은 실제 서비스 적용 receipt가 아니다.

## 다음 자연 실행: 읽기 전용 확인 항목

operator가 기존 스케줄을 읽어 실제 다음 예약을 확인한다. 시간을 임의 가정하거나
전체 pipeline을 강제 실행하지 않는다. UTC/KST를 병기하고 배포 시각·실행 시작·완료·게시를 구분한다.
승인된 기존 operator 조회 절차로 아래 **운영 메타데이터만** 채운다. 계좌·주문·원문·DB 전체는 전달하지 않는다.

| 근거 | 읽을 항목과 판정 |
|---|---|
| 실제 원본 recommendations + stage row | packet pipeline_run_id=전체 회차, stage_run_id=실제 recommendation stage 시작; 원본 run_at·가격 거래일은 별개. 과거 원본 ID 재도장 없음. |
| core receipt 및 범주별 조회 | input/contract/캘린더 version, started/commit_completed_at, 각 scope 원래 run ID·분석/원본 시각·freshness·보류 사유. pointer가 없으면 unavailable, 정상0으로 쓰지 않음. |
| 다음 실패/부분 회차 | 이미 유효한 scope의 이전 ID/시각 보존, 새 유효0은 이전 추천을 대체. 자연 장애를 만들지는 않음. |
| context 단계 | 실제 duration, returncode/process_returncode/semantic, requested/processed/cache_hits/complete, 두 소비자의 dependency 상태. partial이면 필수 게이트 차단 유지. |
| integrity/lifecycle | default_off 미실행 + tmp 없음/static 안전의 검사 통과; 보존본 원래 시각과 보호값 유지. active/위험 파일 검사는 계속 차단. |
| writer 감사 | cycle/stage 시작·종료, 실제 changed path·hash·해당 stage의 선언, 병행 writer의 확인 가능한 실행 근거. narrative 두 경로와 prediction 미확정 3경로를 분리. 경로별 근거 없으면 귀속 미확정으로 남김. |
| 상태/API/UI | 프로세스 종료와 계약 failed/watch/partial, 추천 자격을 각각 확인. 신규 요구와 ledger 잔여를 ID로 중복 제거. 조직 산출 성공과 건강을 분리. |
| 자원 | 추가 모델 호출/토큰, 분석 재사용 수, snapshot/provenance 행·bytes 증분을 허용된 집계로 기록. 읽을 수 없으면 null+이유. 수집 이벤트 행 증가를 신규 모델 분석으로 집계하지 않음. |

검증된 운영 calendar/장중 provider age 계약이 없으면 fresh로 올리지 않는다.
현재로서는 prediction 미확정 writer, calendar/age 의존성, 실제 context timeout 개선을
잔여 항목으로 유지한다. 근거가 생긴 범주의 독립 게시와 나머지 보류가 동시에 정직하게
표시되는지를 확인한다. 배포만 끝났다고 정상 운영/지속 효과/수익 성공을 기록하지 않는다.
