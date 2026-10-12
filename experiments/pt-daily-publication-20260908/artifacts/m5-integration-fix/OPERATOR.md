# M5 보완 후보 검증·운영 인계

이번 후보는 로컬 구현 완료이며 운영 배포/예약 재개 영수증이 아니다. 이전43개 후보의 Ubuntu 실제 프로세스48, Node17, Chrome28, native200%7 통과 기록은 보존한다. 실행기·중지 config·CSS 토큰·auth는 이번 수정에서 그대로다. 새 후보의 추가 페이지/자격/사건 의미는 이 문서의 작은 검사로 확인한다.

## 고정 소스

`M5-fixed-candidate/source-manifest.json`, `source.tar.gz`, `patch.diff`, `rollback.diff`를 사용한다. 기준은 `baseline/source-manifest.json`의43개다. `M4-final-fixed-release`나 운영298개 복구 보고서를 덮지 않는다. patch는 정확히 이43개를 가진 별도 검증 checkout에만 적용한다. 운영 디렉터리 일괄 덮어쓰기/삭제는 하지 않는다. 전체 후보 manifest와 변경 전후 hash는 `M5_INTEGRATION_CHANGED_FILES.json`에 있다.

## 최소 격리 명령

기존 허용 Python3.12/Node를 사용한다. 설치·실시세·모델·운영DB 접근이 없는 검사다. `paper-trader`에서 실행하며 출력 경로는 새 이름을 쓴다.

```sh
PYTHONDONTWRITEBYTECODE=1 python -B -m unittest tests_terminal.test_archive tests_terminal.test_prices tests_terminal.test_events tests_terminal.test_publication tests_terminal.test_boundaries tests_terminal.test_product tests_terminal.test_acquisition -v
PYTHONDONTWRITEBYTECODE=1 python -B -m tests_terminal.build_fixture ../artifacts/m5-integration-fix/operator-fresh-01
PT_TERMINAL_FIXTURE=../artifacts/m5-integration-fix/operator-fresh-01 node --test tests_terminal/test_ui.mjs
EVIDENCE_CHROME=/path/to/already-permitted-chrome PT_TERMINAL_FIXTURE=../artifacts/m5-integration-fix/operator-fresh-01 node tests_terminal/browser.mjs ../artifacts/m5-integration-fix/operator-browser-01
```

Python 영향 검사49개, Node21개다. browser harness는 기존28개에 archive 다음 페이지/복귀와 실제 사건·범주 링크2개를 추가했다. fixture는 현재 생산자/기본 편집 정책/명시 합성 가격 계약/두 DB/실제 조회를 통해 새로 생성한다. 외부 GET은 CDP가 차단하고 합성 응답으로 채운다. 새 화면의 390px 페이지·사건 흐름을 스크린샷으로 확인하고 native200%도 기존 허용 브라우저에서 확인한다. worker는 browser를 재시도하거나 sandbox를 우회하지 않았다. 브라우저 실패를 코드 통과로 덮지 않는다.

`test_prices`의 실제 CLI 경로 검사는 실행기 소유권을 테스트 대역으로 제공하고 네트워크 응답/시계만 mock한다. 실제 취득 함수·producer·qualification·stage·reread·publication·query를 실행한다. 실제 Linux 잠금·자식 종료는 이번 수정 전 operator 증거와 구분한다. 이 테스트가 운영 프로세스 소유권을 증명하는 것은 아니다.

## 실제 입력 연결

`paper-trader/docs/m5-input-contracts.md`의 price source/contract/calendar 형식을 사용한다. 실제 응답의 exchange/timezone/currency·bar 의미·지연 필드 단위를 먼저 확인한다. defaults의 빈 캘린더를 합성 fixture로 채우지 않는다. 정책 version/source_ref와 출처/단위/보유 범위가 없으면 추천·급등주 보류가 정상이다. 기사24시간 범주는 독립적으로 게시될 수 있다.

`MIGRATION_RUNBOOK.md`에 따라 operator가 main/evidence의 별도 SQLite backup 사본을 생성·검증·읽기 전용 고정하고 명시 등록한다. 원본32GiB 전체를 JSON으로 이관하지 않는다. 등록은 파일 hash 한 번과 metadata 저장이다. UI 조회는 페이지 단위다. archive 초기 등록/실제32GiB 페이지 응답 시간·메모리/백업 일관성은 worker 합성 검사로 대신할 수 없다. 실제 내용/계좌를 worker에게 전달할 필요가 없다.

## 운영 반영·제한 재개 순서

1. 원래 서비스/인증/보호성 감시/배치 중지 상태를 operator가 보존한다. 새 후보는 별도 경로에 둔다.
2. 새 read/analysis DB를 명시 초기화하고 archive를 등록한다. archive 없는 새 웹 개시도 가능하며 기존 원본을 폐기하지 않는다.
3. Caddy의 기존 `/paper-trader[/] → /paper-trader/monitor` 리디렉션과 strip_prefix/upstream을 새 UI 루트 계약에 맞춰 operator가 전환한다. root_path/cookie·pjtmgr `POST login(login_id/password)`/`GET me permissions`·기존 PBKDF2 사용자 계약을 실제 인증 환경에서 검증한다. Native는 해당 설정·credentials에 접근하지 않았다.
4. 사용자 UI 확인 이후에도 배치는 아직 paused다. 검증된 실제 피드/시세 계약이 준비되면 operator가 제한 회차를 진행한다. 승인된 전체 M5 통합/운영 조건 충족 전 정기 예약을 켜지 않는다.
5. 회차 ID, 실제 원문 시각/거래일, 수집/분석/게시 시각, 자격 평가 이유·정책 hash, 범주 포인터·정상0/부분/실패·만료·last-good를 확인한다. 비어 있지 않은 실제 기사 subset과 조건을 충족한 가격 항목의 실제 게시/보류를 확인한다. 빈 정상0 또는 합성 양성만으로 복구 완료라고 쓰지 않는다.
6. 실제 종료/lock 정리와 자원 증가를 확인한 뒤 필요한 cycle/observe만 재개 검토한다. recover는 수동 전용이며 legacy14개/Mac 예약 전체 복원은 하지 않는다.

운영 회차 실패 시 새 배치를 중지한 상태로 이전 검증 릴리스의 웹 upstream으로 되돌린다. 원본 DB·archive·이전 auth/보호 감시는 보존하므로 원장 역이관/삭제가 필요하지 않다. 새 analysis/read DB는 조사용으로 남긴다. 로컬 patch rollback은 소스 복구 검증이며 운영 롤백 수행 기록이 아니다.

소스 patch 검증 시 `patch -E -p1 -i <patch.diff>`, 되돌리기는 `patch -E -p1 -i <rollback.diff>`를 사용한다. Mac BSD patch에서 -E 없이 되돌리면 새 파일8개가 빈 파일로 남는 것이 관측됐다. 해당 첫 로그도 보존했고 -E를 사용한 별도 검증은 정확히 원래43개 파일/해시로 복원됐다.
