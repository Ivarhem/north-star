# 기사 게시 후보: 격리 검증과 운영 인계

현재 상태는 로컬 구현 완료, release_ready=false다. 원래 290개 배포와 이번 298개 후보를 구분한다. 이전 writer/Q01 후보 위에 누적 patch를 겹쳐 적용하지 않는다. `RECOVERY_CHANGED_FILES.json`의 baseline과 실제 적용 대상 hash를 대조한다. 이번 13개 변경은 `delta-manifest.json`, 누적 36개는 recovery manifest/patch에 있다.

## 설치 없는 최소 격리 검사

campaign root에서 실행한다. Ubuntu에서는 아래 Python을 승인된 Python 3.12 환경, Node를 기존 허용된 Node로 바꾼다. 새 dependency 설치가 필요하지 않다. 기존 FastAPI 등 프로젝트 QA 의존성이 없는 환경에서는 그 blocker를 기록하며 네트워크 설치로 우회하지 않는다. 전체 pipeline/cron/main은 실행하지 않는다.

```sh
export PT_PY=/Users/ivarhem/backups/polestar-investment-evidence-20260908/qa-venv/bin/python
export PT_NODE=/Users/ivarhem/.nvm/versions/node/v24.15.0/bin/node
export PYTHONDONTWRITEBYTECODE=1
export TMPDIR="$PWD/artifacts/tmp"
export PYTHONPATH="$PWD/paper-trader:$PWD/paper-trader/tests"
export PT_WRITER_AUDIT_DIR="$PWD/artifacts/article-publication-review/operator-test-journal"
mkdir -p "$TMPDIR"
"$PT_PY" -m unittest -v test_article_publication test_publication_recovery test_writer_receipts test_daily_publication test_daily_publication_edges.EdgeTests test_monitor_loading_contract test_ui_asset_loading test_investment_evidence_routes

# 실제 기본 config/파일 producer/core/CLI로 합성 fixture 생성. Node 전에 수행한다.
"$PT_PY" artifacts/article-publication-review/build_fixture.py
"$PT_NODE" --test paper-trader/tests/test_article_publication_ui.mjs paper-trader/tests/test_investment_evidence_ui.mjs paper-trader/tests/test_ui_priority.mjs
"$PT_PY" paper-trader/scripts/check_monitor_ui_contract.py
"$PT_NODE" --check paper-trader/scripts/browser_ui_priority.mjs
```

기존 Node 회귀가 읽는 `artifacts/smoke`와 `artifacts/ui-fixture`는 보존된 합성 파일이다. 별도 격리 전달본에 없다면 아래 순서로 생성한다. operator 최초 QA/Q01 원본을 덮어쓰지 말고 별도 QA checkout에서만 생성한다.

```sh
"$PT_PY" paper-trader/scripts/smoke_investment_evidence.py --output artifacts/smoke
"$PT_PY" paper-trader/scripts/ui_priority_fixture.py --output artifacts/ui-fixture
"$PT_PY" paper-trader/scripts/ui_priority_fixture.py --output artifacts/recovery/ui-fixture
"$PT_PY" artifacts/recovery/build_ui_fixture.py
```

Python의 마지막 전체 영향 검사는 102개, 추가 경계 포함 고유 103개 통과다. 위 최소 명령은 그 영향 범위 일부다. 기존 111개를 반복할 필요는 없다. 직전 operator 기준/후보에서 `test_trade_gate_never_promotes_committee_support`만 동일 실패한 사실을 보존한다. 다른 실패는 신규 실패로 기록한다. worker의 Python 3.12 **grammar** 통과는 실제 Ubuntu runtime 통과가 아니다.

## 실제 브라우저

worker sandbox 제한은 유지했다. 이미 허용된 operator 브라우저를 사용하며 필요하면 기존 경로를 `EVIDENCE_CHROME`에 지정한다. 설치, sandbox 해제/우회, 외부 요청을 하지 않는다. harness가 요청을 오프라인 합성 응답으로 처리한다.

```sh
PT_UI_FIXTURE_ROOT="$PWD/artifacts/recovery/ui-fixture" \
  "$PT_NODE" paper-trader/scripts/browser_ui_priority.mjs artifacts/article-publication-review/operator-browser paper-trader --recovery --articles
```

기존 28 + recovery 상단 보호 1 + 기사 2 = 31개를 확인한다. `--baseline`은 후보 검사를 생략하므로 사용하지 않는다. `article-subset.png`에서 390px의 1건 게시/2건 제외/가격 확인 필요, 실제 보이는 카드 1개, 777.77이 기본 사실에 없는지 확인한다. 상세의 ‘미검증 가격 자료’에는 원래 값이 남아야 한다. `article-expired.png`는 현재 카드 0/보류이며 정상0 성공 문구가 아니어야 한다. 기존 `recovery-org.png`의 필수 단계/무결성 실패/게시 보류·KST/원래 시각 조건도 유지한다. 실제 UI 가독성/클릭/레이아웃은 Node 모형 통과만으로 선언하지 않는다.

## 최소 적용·되돌리기: operator 별도 실행

1. 승인된 현재 source가 `references/RECOVERY_DEPLOYED_BASELINE.json`의 290개와 일치하는지 기존 hash 검증으로 확인한다. 다른 변경이 있으면 덮어쓰지 않는다. 원본 변경 대상 bytes·권한·release manifest를 operator 기존 백업 절차로 보관한다. DB/계좌 자료를 worker로 내보내지 않는다.
2. 누적 patch에는 28개 수정·8개 추가가 있다. runtime 추가 `article_publication.py`, `writer_receipts.py`, 앱 `configs/research_pipeline.yaml` 및 `docs/article_publication_policy.md`를 누락하지 않는다. 기준 262개는 불변이다. DB 이력 이관·삭제·VACUUM은 필요 없다.
3. 독립 QA 후 operator의 승인된 checkout에만 적용한다. 다음은 worker가 실행하지 않은 운영 적용 절차다.

```sh
git -C "$PT_TARGET" apply --check "$PWD/artifacts/recovery.patch"
git -C "$PT_TARGET" apply "$PWD/artifacts/recovery.patch"
```

4. manifest의 후보 298개 hash, 두 HTML의 asset hash, 기존 auth/URL/HTTP 동작을 operator receipt에 기록한다. 필요한 운영 작업은 operator 기존 권한/절차를 따른다.
5. 문제 시 이번 변경만 역적용한다. 이후 변경이 있으면 hash를 대조하고 자동 덮어쓰지 않는다. 8개 추가 파일은 역 patch로 제거하며 기존 DB/이력은 보존한다.

```sh
git -C "$PT_TARGET" apply --reverse --check "$PWD/artifacts/recovery.patch"
git -C "$PT_TARGET" apply --reverse "$PWD/artifacts/recovery.patch"
```

worker는 변경 파일만 scratch에 둔 apply/역apply bytes 검증을 완료했다. 실제 서비스/스케줄/운영 DB는 변경하지 않았다. `PT_WRITER_AUDIT_DIR` 시험 설정을 운영 서비스에 옮기지 않는다.

## 다음 자연 회차: 읽기 전용 관측

operator가 기존 스케줄을 확인하고 **다음 실제 자연 실행**을 관측한다. 강제 실행/장애 주입은 하지 않는다. 배포 시각·cycle 시작/완료·원문 발행·분석·게시·조회 시각을 UTC/KST와 함께 따로 기록한다. 기존 승인된 조회 수단으로 아래 metadata/counts/hash만 읽으며 원문/계좌/DB 전체를 수집하지 않는다.

- core receipt `validity_policy`의 기사 version/ref/86400과 조회 정책 hash 일치. 원문 발행에 timezone이 있는지, 미래/만료/순서 모순이 없는지 판정 사유를 확인한다. article policy는 거래 캘린더가 아니다.
- `scope_publications.issues`: 원래 run/input producer/stage identity, selected IDs, eligible/excluded count·이유, price_pending count, 분석/게시/as_of, policy/source hash. **현재 유효 selected ID가 하나 이상이고 조회/화면과 같은 집합**인지 확인한다. 0건 정상 포인터나 synthetic fixture는 게시 복구 증거가 아니다.
- `status` 전체 partial과 기사 subset 유효가 공존할 수 있다. 가격 근거 부족/필수 추천 gate 보류를 성공으로 바꾸지 않는다. 미확인 가격 수치가 현재 facts/검토/기업 연결의 검증된 영향으로 보이지 않아야 한다. 가격 근거가 있다면 해당 독립 검사를 통과했는지 확인한다.
- 시간이 흐른 조회에서 만료한 ID는 현재 집합에서 제외되고 원래 이력/게시 ID는 보존되는지 확인한다. 새 실패/모두 제외는 이전 유효 게시를 정상0으로 덮지 않는다. 범주별 원래 시각·run identity를 합쳐 ‘전체 당일 성공’으로 쓰지 않는다.
- 자연 재시도에서 snapshot/상세 이력/게시 중복 여부, 분석 재사용, 모델 calls/tokens, 행·bytes 증분을 허용된 집계로 기록한다. 읽을 수 없는 값은 null+이유다.
- 이전 writer followup의 receipt session/PID/경로/전후 서명, 본인/외부/미확정 구분과 실제 게시 보류 원인을 관측한다. 과거 08:40 관측의 PID를 소급 확정하지 않는다. 조직/승인/프로세스 상태 개선과 실제 context timeout 여부도 이전 절차에 따라 확인한다.

유효 기사가 없으면 구체적인 입력 부적격 이유를 남긴다. 실제 calendar/가격 계약 부재는 여전히 별도 운영 조건이다. 배포 또는 테스트 통과를 정상 운영·지속 효과·투자 수익으로 보고하지 않는다. 운영 회차 검증 뒤에만 API 경계 3b → research loop → 추천/저장 분리를 진행한다.
