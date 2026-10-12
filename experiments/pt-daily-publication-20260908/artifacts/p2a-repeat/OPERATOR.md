> 최신 관리 명령 종료 경계 인계는 [retry-01](review/retry-01/OPERATOR.md)를 따른다. 아래는 원래92개 후보 당시 기록이며 그대로 보존한다.

# P2-A 합성 반복 실행 고정 인계

범위는 PRD10절과 GOAL_BRIEF의 합성 P2-A다. 현재 운영/예약/서비스를 변경하거나 실제 계좌/브로커/시장·모델에 연결하지 않는다. 이번 소스는 운영 배포 완료본이 아니다. P2-B/P3는 별도 범위다.

## 기준과 후보

기준은 P1 rounding-01 고정82개(manifest `e0113e991546648e3d4d6c0388cb4b0a38a8710e9792b3236bc951df1ba2ed4c`)다. 기존 경로와 검사·독립 회계13대조는 보존했다. `baseline/source`는 검증한 기준 사본이다. 새 `final-candidate/source`/`source-manifest.json`/`source.tar.gz`와 `patch.diff`/`rollback.diff`를 함께 검토한다. 정확한 새 hash·변경 경계는 P2A_CHANGED_FILES.json와 validation-results.json에 있다. 소스 archive에는 DB·실제 기록·계좌·fixture 데이터베이스가 없다.

현재 런타임 계약: service.repeat_paper 또는 CLI paper-repeat의 명시 isolated 입력 → paper_plan 고정 계약 → paper_run_store 소유권/첫 슬롯 바인딩/준비 명령 → P1(부모 쓰기 transaction 밖) → 정확한 영속 event → 진행점 → readonly 성과 문서. 기존 P1 평가를 새 계획에 인수하지 않는다. 관리 평가에 미약정 직접 P1 명령을 넣으면 거절된다. 세부 필드는 `source/docs/paper-repeat.md`에 있다.

## 최소 검사 (설치·외부 호출 없음)

기존 허용 Python3.12/Node 또는 worker가 사용한 Python3.14.7/Node24.15.0을 지정한다. 아래 R은 고정 source, Q는 새로운 허용 합성 검사 디렉터리다. 테스트의 임시 쓰기도 고정 source와 같은 허용 작업 영역에 생성된다. 운영 DB나 source root를 Q로 지정하지 않는다.

```sh
cd "$R"
PYTHONDONTWRITEBYTECODE=1 "$PY" -B -m unittest tests_terminal.test_paper_repeat tests_terminal.test_paper_simulation tests_terminal.test_paper_rounding -v
PYTHONDONTWRITEBYTECODE=1 "$PY" -B -m tests_terminal.build_paper_repeat_fixture "$Q/repeat-fresh"
PYTHONDONTWRITEBYTECODE=1 "$PY" -B -m tests_terminal.build_paper_simulation_fixture "$Q/p1-fresh"
PT_PAPER_REPEAT_FIXTURE="$Q/repeat-fresh" PT_PAPER_SIMULATION_FIXTURE="$Q/p1-fresh" "$NODE" --test tests_terminal/test_paper_repeat_ui.mjs tests_terminal/test_paper_simulation_ui.mjs
"$PY" -B "$HANDOFF/probe_accounting.py" "$Q/repeat-fresh"
```

`HANDOFF`는 이 문서가 있는 폴더(또는 final-candidate)다. oracle은 선언된 합성 고정값과 원래 단계의 outbox/현재 readonly 조회를 대조한다. 일부매도2주 예시의 총손익33은 실제 수익이 아니다. 가상 시간과 관측된 실제 상태 저장 시간을 구분한다.

`repeat-fresh/plan.example.json`은 실제 합성 게시 판단에 연결된 register 요청이다. `requests.json`에는 회차별 실행한 입력 슬롯/후보 ID가 있다. generator가 이미 실행한 `repeat-fresh/full`에서 최종 advance를 같은 payload로 재생하면 체결을 추가하지 않고 상태 확인 호출만 기록한다. 앞선 through 요청을 완료된 계획에 다시 주면 시간 후퇴로 거절한다. 원래 failed 단계를 확인할 때는 reconcile action을 사용하고 새 입력 재시도는 계획에 명시한 별도 attempt/slot으로만 진행한다.

## 실제 화면 검증

worker는 브라우저 sandbox 제한을 우회·설치하지 않았으며 실제 Chrome 기하 검사를 실행하지 않았다. 기존 허용 Chrome만 사용하는 좁은 harness를 제공한다. 신규6 HTML은 Node의 **현재 실제 renderer**가 만든 결과다. HTTP/인증/read-only 경계는 합성 TestClient 검사로 별도 확인한다.

```sh
PT_PAPER_REPEAT_FIXTURE="$Q/repeat-fresh" EVIDENCE_CHROME="$PERMITTED_CHROME" "$NODE" tests_terminal/browser_paper_repeat.mjs "$Q/browser"
```

데스크톱1440·모바일390·확대대용640 CSS px에서 화면 넘침/13px 미만 본문/44px 미만 disclosure/키보드 Enter와 screenshots를 기록한다. HTTP/HTTPS 차단·새 격리 profile만 사용하며 sandbox disable 옵션은 없다. sandbox 실패는 blocked로 남기고 우회하지 않는다. 실제 native200%에서 겹침·읽기 쉬움·가로 넘침과 정상완료/대기/중단/과거 실패 상태의 의미는 operator가 최종 육안 대조한다. 이전 전체 UI harness/32GiB archive 검사를 이번에 반복할 필요는 없다.

## 검사 증거와 제한

A/B 체크포인트와 최종 로그를 구분한다. 첫10/두번째18은 부분 검증이고 최종 관련 검사는 별도다. 중간 affected-tests.log의 한 오류는 만료 테스트가 DB 초기화 뒤 정책을 바꿔 최초 합성 판단을 만들지 못한 fixture 오류였다. 정책을 초기화 전에 고정했고 기존 기대 expired를 유지하여 재검증했다. 이전 known111 실패와 섞지 않는다. provider429·정정·가격/주문 만료·미완료 봉·실패→hold→실패 재생을 구분한다.

실제 합성 자식 프로세스 exit77(체결 커밋 직후)와 동일 inode 잠금 해제·새 호출 복구를 관측했다. 이는 Mac 로컬 합성 검사이며 Ubuntu 전체 프로세스/운영 장기 안정성을 의미하지 않는다. 사람이 개입한 시간/비용이 관측되지 않았으면 null, 기록된 개입0건은 실제 비용0의 증거가 아니다. 명시 호출 수를 사용자 개입 횟수로 집계하지 않는다.

## rollback / 미완료 운영

검사된 rollback.diff는 소스만 기준82개로 복원한다. 추가한 plan 테이블/명령 기록/잠금 파일이나 P1/원래 기록은 지우지 않는다. 잠금 파일 삭제로 경쟁 실행을 풀지 않는다. 이전 P1에는 관리 계획 소유권 검사가 없으므로 새 평가를 이전 코드에서 계속 진행하지 않는다. 운영 적용/스케줄 전환/실제 평가·관리 부담·수익 관측은 이번 완료 조건 밖이며 이 worker가 수행하지 않았다.
