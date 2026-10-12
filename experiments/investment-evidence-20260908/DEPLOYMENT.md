# 운영자 전용 적용·검증·롤백

이 문서는 검토 가능한 적용 절차입니다. 이 작업에서 Ubuntu 접속·서비스 변경·실제 일일 실행은 수행하지 않았습니다. 승인된 coordinating operator가 `/service/services/paper_trader`의 실제 상태를 확인한 뒤 해당 절차를 수행합니다. 전체 저장소 복사, `git reset/clean`, 전체 checkout 교체, 새 cron 등록은 사용하지 않습니다.

1. 실제 호스트·계정·작업 경로, `date`, `timedatectl`, 현재 cron을 확인합니다. 평일 20:05–21:25의 기존 9회 호출과 **서버 timezone**을 기록합니다. 스케줄을 수정하지 않습니다. 현재 `git status --short`와 변경 파일별 SHA-256을 기록하되 credentials/계좌 DB 내용을 campaign으로 가져오지 않습니다.
2. `CHANGED_FILES.json`의 17개 application 파일만 적용 대상입니다. modify 파일은 현재 파일 hash가 `baseline_sha256`과 같아야 합니다. add 파일은 없어야 합니다. 불일치하면 해당 파일을 덮어쓰지 말고 운영자의 격리 staging에서 현재 변경과 `artifacts/implementation.patch`를 병합·재검증합니다. 기존 dirty 변경은 정상 baseline의 일부입니다. 이번 리뷰는 v2 캐시 namespace를 사용하며 v1 DB/스냅샷을 삭제하지 않습니다. 원본 추천 사유가 v1에 있으면 첫 revision에서 수락 사유를 채택하고, 원본 정보집합의 알 수 없는 source revision을 새 정보로 메우지 않습니다.
3. 적용 전, 열거된 기존 파일과 그 파일 모드, 존재/부재 목록을 운영자 관리 백업 디렉터리에 보존합니다. `state/investment_evidence.sqlite3`가 이미 있으면 **SQLite backup API**로 일관된 백업을 만듭니다. 열린 SQLite를 단순 파일 복사하지 않습니다. 다른 DB나 account 파일은 이 배포에 필요하지 않습니다. 백업 목록과 rollback 경로를 기록합니다.
4. 운영자 staging 복사본에서 `python3 scripts/review_manifest.py`로 얻은 hash manifest와 제공 파일을 대조하고 다음 smoke/회귀/HTTP/브라우저 검사를 수행합니다. FastAPI/httpx는 기존 승인된 runtime에서 사용하며 이 기능을 위해 신규 유료 의존성을 도입하지 않습니다. live process를 import하여 테스트하지 않습니다.

```bash
# campaign staging root에서
python3 paper-trader/scripts/smoke_investment_evidence.py
cd paper-trader
TMPDIR="$PWD/../artifacts/tmp" python3 -m unittest discover -s tests -p 'test_investment_evidence*.py' -v
node --test tests/test_investment_evidence_ui.mjs
python3 scripts/check_monitor_ui_contract.py
# FastAPI가 있는 staging에서 기존 pytest runner로 tests/test_watch_validating_visibility.py도 검증
cd ..
EVIDENCE_CHROME=/path/to/existing/chromium node paper-trader/scripts/browser_investment_evidence.mjs
```

5. 검증한 application 파일만 같은 상대 경로에 적용합니다. 제공 patch는 `paper_trader` root 기준입니다. hash 확인 후 `git apply --check < reviewed-implementation.patch`와 `git apply < reviewed-implementation.patch`로 기존 파일 수정·신규 파일 추가를 수행할 수 있습니다. patch 실패 시 bulk copy로 우회하지 않습니다. 적용 후 17개 파일의 hash가 `implemented_sha256`과 같은지 대조합니다. source snapshot의 `.git`, `references/`, `artifacts/`, 합성 DB·JSON, `status.json`은 배포하지 않습니다. Python/JS는 python/node 명령으로 실행하므로 신규 파일 executable bit는 필요하지 않습니다.
6. 기존 service 계정이 application `state/`에 분석 SQLite를 만들 수 있고 FastAPI 계정이 읽을 수 있는지 확인합니다. DB 경로는 `state/investment_evidence.sqlite3`이며 기존 거래 DB와 분리됩니다. cron의 `umask 077`을 그대로 유지합니다. 별도 서비스·포트·scheduler·broker query는 없습니다. 기존 web 서비스의 승인된 정상 reload 절차로 새 route를 로드합니다. credential/auth 설정과 service 정의는 변경하지 않습니다.
7. 기존 DB의 `latest_artifacts` 네 key 및 `state/latest` mirror가 준비된 상태에서 operator가 **evidence agent만** 한 번 실행합니다. 기존 전체 review나 broker research pipeline을 수동 재실행할 필요가 없습니다.

```bash
cd /service/services/paper_trader
.venv/bin/python tools/agents/investment_evidence_agent.py
.venv/bin/python tools/agents/investment_evidence_agent.py
```

`processing_state`의 첫 계산 `updated` / 반복 `checked_no_change`를 확인합니다. top-level `state`는 자료가 오늘 사용 가능한 경우에만 해당 성공 상태이고, 자료가 과거·미상·미래·상충이면 `partial`입니다. 개별 관측시각이 없는 현행 producer는 정상적으로 partial이 될 수 있습니다. 컨테이너 `run_at`을 최신으로 바꿔 이를 해소하지 않습니다. 입력별 availability/upstream status와 `observations`, scope의 `source_errors`/`affected_record_ids`를 확인합니다. `partial/failed` agent는 exit 1을 반환하지만 cron은 기존 리뷰 성공을 유지합니다. 오래된 no-op는 `last_successful_at`을 갱신하지 않습니다. 입력이 없는 것을 유효한 빈 결과로 바꾸지 않습니다. DB key와 workspace mirror만 읽으므로 최신 자료가 `/tmp`에만 존재하는 환경이면 기존 공유 writer의 DB/mirror 동기화 상태를 먼저 확인합니다. 이 구현은 `/tmp`나 broker를 추가 조회하지 않습니다.

8. 실제 `/paper-trader` reverse proxy에서 인증 전 API가 기존 정책에 따라 거부되는지, 인증 후 세 범위·history·정확한 티커 필터·404/422가 정상인지 확인합니다. 정상 결과가 private holdings/balance/order payload를 포함하지 않는지 확인합니다. 인증 secrets를 URL이나 캡처에 넣지 않습니다. 모바일 390px에서 탭/필터/본문/출처 펼침/이력/추천 상세 이동과 가로 overflow, 키보드 조작을 확인합니다. 로컬 DOM 검사는 이 검증을 대신하지 않습니다.
9. 다음 **자연** 장마감 호출에서 기존 performance review 완료와 evidence 단계의 상태를 각각 기록합니다. 9회 반복 중 source/record revision 수가 불필요하게 증가하지 않는지, 마지막 성공·시도·자료시각·처리량, 모델 0회가 유지되는지 확인합니다. 입력 변경 후 새 스냅샷과 이전 근거 열람을 확인합니다. 운영자의 staging에서 손상 입력·동시 호출·disk 실패를 시험하고 이전 완료본 유지 및 명시적 실패 표시를 확인합니다. live 입력을 일부러 손상시키지 않습니다.

리뷰 추가 확인: `active`이면서 실제 +5% 이상인 관측 포함, 음수/누락 gainer 제외, 동일 URL의 누락 보완과 상충 variant 격리, 실행 분만 바뀐 issue의 동일성, research-only gate 사유, 최초 수락 사유와 추후 변경 사유의 분리를 확인합니다. 어제 last_ready는 오늘 유효 성공으로 표시하면 안 됩니다. 출처 일부 상충 시 `최근 부분 분석 보기`/이력에서 나머지 관측이 보존되는지도 확인합니다.

Mac standalone 브라우저 명령 (worker sandbox 밖, 승인된 operator 실행):

```bash
EVIDENCE_CHROME='/Users/ivarhem/Library/Caches/ms-playwright/chromium_headless_shell-1228/chrome-headless-shell-mac-arm64/chrome-headless-shell' \
  node paper-trader/scripts/browser_investment_evidence.mjs artifacts/browser-review02
```

리뷰02 worker에서는 이 binary도 `sandbox_parameters_mac.mm`/SIGTRAP으로 종료됐습니다. fixture와 검사 스크립트는 보존했고 실제 스크린샷/레이아웃 QA는 아직 완료하지 않았습니다.

리뷰02 적용 확인: 전체 최초 배포 목록은 여전히 manifest의 17개입니다. 리뷰01 대비 수정된 6개 파일과 전후 hash는 `artifacts/review02-scope.json`에 별도로 기록했습니다. 데이터 분석기·route·runner는 변경하지 않았으므로 캐시 version/DB migration은 추가하지 않습니다. 리뷰01이 이미 적용된 staging을 갱신할 때도 현재 hash를 대조하고 6개 파일의 변경만 병합합니다. 리뷰02 이전 변경을 가정해서 덮어쓰지 않습니다.

최종 브라우저 report의 computed 제목 대비(4.5:1 이상), 390px 카드의 해석 위치/가로 overflow, 기본 본문에 모듈 경로·전체 계산식·긴 ISO가 없는지 확인합니다. 출처 details 검사는 동일 연결 요소·focus 전후·trusted Enter·toggle·열림·실제 provenance 가시성을 기록합니다. 초기 운영자 실행의 7/8 결과로 최종 성공을 대신하지 말고 time-separation 검사까지 모두 다시 실행합니다. `전체 근거`에서 모든 지표/계산식과 정확한 timestamp를, 기본 화면에서 연구 전용·차단/제외·상충/누락·오래된 자료/이전 완료본 상태를 확인합니다. HTTP 인증/비공개 필드 검사도 기존 승인 runtime에서 다시 실행합니다. 캡처는 synthetic-only로 유지합니다.

UI만 되돌릴 때는 리뷰02 적용 직전의 해당 6개 파일 백업과 모드를 복구하고 hash를 확인합니다. 전체 기능 롤백 절차는 아래와 같습니다. 두 monitor의 근거 CSS/JS cache token을 함께 복구하여 혼합 버전 표시를 피합니다.

## 정정 기록

기존 스냅샷을 수정하지 않고 운영자가 합의된 정정 메모를 추가할 수 있습니다. `target`은 실제 반환된 source/record ID를 사용합니다. 웹에는 읽기 endpoint만 있고 수정 API는 없습니다.

```bash
.venv/bin/python tools/agents/investment_evidence_agent.py \
  --correction-target '<record-or-source-id>' \
  --correction-author '<실제 정정 작성자>' \
  --correction-note '<확인한 정정 내용과 근거>'
```

작성자 문자열은 operator가 입력한 귀속 정보이며 본인 인증/독립 검증 증명이 아닙니다. 비밀·계좌·보유 내역은 메모에 넣지 않습니다.

## 롤백

- 기존 cron 실행이 끝난 시점에 배포 직전 백업으로 **manifest modify 파일만** 복구하고 이번에 생성한 add 파일만 제거합니다. 배포 이후 추가 변경이 있으면 hash를 확인하고 운영자가 병합 복구합니다. 새 추천/거래/다른 소스 변경을 되돌리지 않습니다.
- 기존 web 서비스의 정상 reload 절차로 이전 route/UI를 복원합니다. runner 복구로 evidence 호출이 없어지며 기존 성과 리뷰와 기존 스케줄은 유지됩니다.
- 분석 DB는 static 바깥에 그대로 보존합니다. 코드 롤백을 위해 이력을 삭제할 이유가 없습니다. DB 복구가 필요한 경우 writers가 종료된 상태에서 SQLite 백업을 복원하고 복구 전 파일도 보존합니다. 이 기능은 기존 추천·outcome DB에 schema/migration을 적용하지 않습니다.
- 기존 monitor 및 장마감 리뷰 산출물이 정상인지 확인하고 결과를 기록합니다. 구현/롤백 성공은 수익 또는 경제 목표 완료 증거가 아닙니다.
