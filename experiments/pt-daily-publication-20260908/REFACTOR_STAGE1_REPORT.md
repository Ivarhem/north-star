# 연구 배치 실행 관리 — 묶음1

권한 `pt_refactor_paused_batch_stage1_20260909_01`. 로컬 구현·합성 검증을 완료했다.
운영 배치는 사용자 제공 operator 증거에서 중지 상태이며 Native는 재활성화하지 않았다.
새 기준은 `references/REFACTOR_DEPLOYED_BASELINE_20260909.json`의 298개다.
후보302개, 수정5개+추가4개=9개 변경, 기준293개 불변이다. 이전 복구 patch/보고서,
SOURCE_BASELINE 및 운영 중지/배포 receipt는 덮어쓰지 않았다.

## 진입점과 좁은 추출

| 확인한 진입점 | 공통 경로 |
|---|---|
| operator cron 목록의 매시15분 연구 | 기존 `scripts/run_research_org_cron.sh` → `research_execution.main/supervise` → private `research_org_worker.sh` → pipeline.main |
| cron02:02 deep replay | 같은 shim, 기존 heavy/replay-days/background=0/timeout=3600 환경 보존 |
| 수동 shell 기본/background 및 `--foreground` | 같은 manager. paused/unknown을 fork 이전에 거부. 기존 background 환경 선택 유지 |
| 직접 `python tools/agents/research_pipeline_agent.py …` / import 후 main | `pipeline_main` → 소유 lease가 없으면 supervisor 아래 자기 진입점을 실행. lease 검증 뒤 기존 `_run_pipeline` 실행 |
| private shell worker 직접 호출 | 상속 FD·기존 lock inode·실제 조상 PID/start·execution ID·공통 정책 확인 실패 시 78로 거부 |
| Mac에서 위 Ubuntu 연구 진입점 호출 | 대상 shell/main에서 동일하게 검사한다. Mac launch agent 중지는 제공 receipt로 확인. Mac executeJob/개별 작업 호출의 상세 이관은 묶음2이며 이번에 실행/수정하지 않았다 |

격리 paper-trader의 호출 검색에서 실제 전체 pipeline shell 호출은 이 wrapper 경로다.
역할 catalog/regex/AST로 pipeline 파일을 읽는 감독·무결성·추적 consumer도 확인했다.
역할 상수와 add 호출·분석 본문은 남겨 해당 소비 계약을 보존했다. 개별 수집/검증/
보고 agent의 독립 진입점은 전체 연구 pipeline과 구분하며 묶음2 이관 대상이다.
운영 전체 등록 목록이나 Mac 모든 작업을 이번 로컬 검색으로 확인했다고 주장하지 않는다.

`tools/agents/lib/research_execution.py` 하나가 admission·lock·위임·deadline·종료·실행
기록을 담당한다. shell의 task-state/최신 산출물 미러링/기존 환경 로드/분석 인자는
private worker로 옮겼다. 실제 .env/credentials를 읽거나 worker의 분석 부분을 실행한
로컬 검증은 없다. shell shim은 source 상대경로를 사용하며 기존 service 경로에서 동일하게 작동한다.

`research_pipeline_agent.main`은 공통 진입 guard가 됐고 본문은 `_run_pipeline`으로
이름만 옮겼다. report에 `batch_execution_id`만 더했다. 기존 pipeline_run_id와 stage ID를
덮어쓰지 않는다. 기존 run_agent/run_stage_process의 writer/session 처리는 그대로다.
전체 본문 AST는 이 additive ID 하나를 제외하고 기준과 일치한다. 단계 순서·추천/위험/
무결성·기사24h/subset·미확인 가격·게시 원자성·DB 구현은 변경하지 않았다.

기존 진단의 shell pause 문자열 검사는 추출 뒤 shim→manager→worker 경로를 확인하도록
좁게 연결했다. manager가 빠진 가짜 shim은 여전히 실패한다. writer 회귀도 comment가
아닌 실제 worker의 `--skip-data-refresh`와 shim/lease 경로를 검사하도록 옮겼다.

## 정책·잠금·시간·상태 계약

- `configs/research_execution.json`은 **명시적인 paused**다. missing/오류/알 수 없는
  state, enabled지만 operator reference가 없는 경우는 policy_unknown이다. 새 배치는
  생성하지 않는다. 운영 프로세스/스케줄을 보고 enabled로 추정하지 않는다. source-edit
  기존 파일이 존재하고 active이면 추가 중지한다. 연구의 유지보수 정책은 TTL로 해제하지
  않으며 active인 source-edit 보존본도 이 manager가 자동 해제/수정하지 않는다.
- cron에 있던 load>4 보류를 manager의 위임 전 admission으로 보존했다. load를 읽지
  못해도 open으로 간주하지 않는다. 정책/중복/부하 보류는 실행0/75, 미확인 정책은78로
  구분한다. 여기서 실행0은 **child 미생성**이지 추천0 성공을 뜻하지 않는다.
- 기존 `/tmp/paper_trader_pipeline_${USER:-clawd}.lock`의 flock inode를 그대로 사용한다.
  삭제/다른 lock으로 우회하지 않는다. parent의 실제 상속 열린 FD와 살아 있는 조상
  PID/start identity를 검사한다. 환경 문자열 하나로 private worker를 승인하지 않는다.
  background parent는 shared lock을 unlock하지 않고 FD만 닫아 worker 소유를 유지한다.
- timeout 기본1800초, 기존 env로 명시된3600초 등 유지. 전체 worker에 deadline을
  적용하고 SIGTERM/SIGINT를 기록해 모든 관측된 소유 child/별도 세션 descendant에
  TERM, 정리 유예 후 KILL을 보낸다. Linux는 child subreaper로 orphan도 인수한다.
  deadline 뒤 별도 정리 유예/프로세스 조회 시간은 존재하며 작업 budget과 구분한다.
- 실제 child 종료/reap 및 소유 프로세스 없음 확인 → 기존 lock 해제 → terminal receipt
  순서다. cleanup을 증명하지 못하면 cleanup_incomplete로 남기고 다음 입장을 보류한다.
  metadata 확인 실패는 fail-closed이며 생존 PID가 없다고 추정하지 않는다. POSIX ps의
  birth time/PID 관계를 사용하므로 실제 플랫폼 귀속의 독립 검증이 필요하다.
- `state/research_execution/attempts/<ID>.json`와 `status.json`은 실행 관리 metadata다.
  제품 게시의 별도 정본이 아니다. running/interrupted/timeout/failed/partial/unknown/
  not_executed를 구분한다. skip은 last_entry_decision에 남겨 기존 running/실패를 지우지
  않는다. lock 직후 read도 반복해 cleanup 미확인 상태로 재진입하지 않는다.
- process_returncode와 semantic_status는 별개다. 실행 성공만으로 정상 분석을 주장하지
  않는다. 동일 batch_execution_id의 실제 report만 결과로 연결한다. 다른 회차 report나
  실패/부분은 새 last_completed_execution 성공으로 등록하지 않는다. 정상 추천0은
  기존 report가 실제 ok일 때만 보존한다. 제품 last_valid_result/범주 포인터는 손대지 않는다.

## 실제 검증과 제한

supplied Mac Python3.14.7에서 영향56개(새 실행12+writer10+게시9+상태25) 통과 후,
추가 경계가 포함된 실행17개와 metadata probe 정리1개를 검증했다. 중복을 제외한
고유 검사는62개다. `artifacts/refactor-stage1/validation-results.json`과 로그 참조.
전체 Python111/Mac/Node/browser는 반복하지 않았다. 기존111 동일1실패는 제공 운영
기준 증거로 유지하며 이번 새 실패로 묶지 않는다.

실제 synthetic child/grandchild를 만들고 separate session을 확인할 수 있는 PID/SID를
fixture가 기록한다. SIGTERM/SIGINT/전체 timeout 뒤 알려진 PID에 kill(0)이 ESRCH가
되는 것, late-write 없음, 동일 lock inode 재진입, 이전 성공 보존을 검증했다. 상속
descriptor admission/위조 ID 거절, 실제 shell shim/private worker의 paused 거절,
background 위임, 정상0·부분·실패·오래된 report, CLI 반환코드도 검사했다.

**환경 제한:** 실제 `ps -axo pid=,ppid=,lstart=,stat=` 시작은 worker sandbox에서
`PermissionError: [Errno 1] Operation not permitted: 'ps'`로 차단됐다. 우회하지 않았다.
따라서 로컬 과정은 synthetic PID metadata reader를 주입하되 실제 프로세스 신호/종료/
lock을 검증했다. 운영 reader가 통과한 것으로 보고하지 않는다. production 코드에는
synthetic reader/허용 옵션을 넣지 않았다. 실제 reader 미확인 시 신규 child 전에 보류하는
음성 검사도 통과했다. Linux subreaper와 OS 귀속 통합은 operator Python3.12 QA 대기다.

worker는 주문/시장API/모델/알림/SSH/서비스/스케줄/운영DB를 실행하지 않았다.
실제 ps backend·운영 부하/권한·상태 소비는 아직 관측하지 않았다. 실행 관리 metadata
polling의 운영 비용은 null/미측정이다. Mac에서 빠르게 orphan이 된 미관측 프로세스까지
Linux subreaper와 동등하게 회수했다고 주장하지 않는다. 실제 운영 대상은 Ubuntu이며
그 backend 검증 전에 운영 적용/재활성화 완료라고 쓰지 않는다.

## 인계

`artifacts/refactor-stage1/OPERATOR.md`의 synthetic 및 실제 metadata 모드를 사용한다.
patch는 새298개 기준이며 기존 recovery patch와 별개다. 운영 재활성화는 묶음5에서만
검토한다. 다음 한 가지는 묶음2의 수집/갱신·이슈 맥락 진입점 조사이며 이번에는 착수하지 않았다.
