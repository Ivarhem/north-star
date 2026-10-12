# 수정 명세 5 (베이스라인 v0.2 전달 경로)

`loops/TASK-v0.md` 의 원칙은 그대로다. 아래만 고친다. `loops/ops/`, `loops/REVIEW-*.json`, `loops/NOTES-*.md`, 실제 `ledger.jsonl`·`state.json`·`metrics/`·`runs/` 는 건드리지 않는다. 실제 저장소에서 git add/commit/push 를 실행하지 않는다(테스트는 임시 저장소에서만).

## 1. outbox 형식

- 파일 이름을 `loops/outbox/<run_id>.json` 으로 바꾼다. 회차당 최대 1개. 배타 생성(`x`)으로 쓰고, 이미 있으면 덮어쓰지 않고 실패로 처리한다. 쓴 뒤에는 어떤 코드도 고치지 않는다.
- 필드: `run_id`, `loop`, `level`, `code`, `created`(ISO 8601 +09:00), `summary`(한 줄), `detail`, `report`(L0 주간 보고일 때만 본문).
- `detail` 은 다른 기기에서 읽는 사람이 근거를 볼 수 있게 근거를 파일 안에 넣는 필드다. L1 은 `check.json` 의 `anomalies` 와 `metrics` 를 넣는다. 정지 한도 에스컬레이션은 `state.json` 의 카운터를 넣는다. 그 밖에는 null.
- `evidence_path` 필드와 `runs/<date>/evidence-<run_id>/` 복사는 없앤다(`runs/` 는 git 제외라 다른 기기에서 볼 수 없다).
- 파일 크기가 64KB 를 넘으면 `report`/`detail` 을 자르지 말고 회차를 failed(`outbox_too_large`)로 기록한다.

## 2. L0 집계

- `pending_outbox` 와 `processed` 관련 로직을 전부 뺀다. 전달 상태는 이 저장소 밖에서 기록한다. README 의 해당 설명도 지운다.
- `aggregate.json` 의 루프별 항목에 `spec` 을 추가한다: 그 루프 `spec.yaml` 의 `purpose`, `success_metric`, `knobs` 를 그대로 복사. 프롬프트 `propose.md` 에 "루프의 목적과 성공 지표는 aggregate.json 의 spec 을 따른다. 이름에서 추측하지 않는다" 를 한 줄 추가한다.

## 3. inbox

- `loops/inbox/README.md` 를 만든다(3줄 이내): 사용자 결정을 기록하는 폴더이고, 파일은 사람이나 원격 세션이 쓰며 실행기는 v0 에서 읽지 않는다.

## 4. 게시 스크립트 `bin/polestar-publish`

회차가 끝난 뒤 정해진 경로만 커밋해서 미러로 push 하는 결정적 스크립트다. 실행기와 분리한다(실행기는 네트워크를 쓰지 않는다). 인자 없음. Python 3 표준 라이브러리만.

- 루트는 `POLESTAR_ROOT` 또는 실행 파일의 상위 폴더. 모든 git 호출은 `git -C <root>`, 환경변수 `GIT_TERMINAL_PROMPT=0`, 호출마다 시간 제한(push 60초, 나머지 30초).
- 현재 브랜치가 `main` 이 아니면 아무것도 하지 않고 종료 코드 5.
- 게시 경로(고정 목록, 코드 상수): `loops/outbox`, `loops/inbox`, `loops/*/ledger.jsonl`, `loops/*/state.json`, `metrics/operating.jsonl`. 존재하는 것만 대상으로 한다.
- 순서: (1) 게시 경로에 변경이 있으면 `git add -- <경로>` 후 `git commit -m "loops: publish <KST 시각>" -- <경로>` 로 그 경로만 커밋한다. 다른 경로에 스테이징돼 있거나 수정된 파일은 커밋에 들어가면 안 되고 스테이징 상태도 그대로여야 한다. (2) 로컬 `main` 이 `origin/main` 보다 앞서 있으면(이번에 커밋했든 지난번 push 실패분이든) `git push origin main` 을 실행한다.
- 절대 하지 않는 것: `--force`, `--force-with-lease`, `pull`, `fetch` 후 병합, `rebase`, `reset`, `stash`, `checkout`, 브랜치 생성·삭제. push 가 거부되면(원격이 앞서 있음 등) 그대로 실패로 끝낸다. 사람이 해결한다.
- 결과를 `loops/publish.log`(JSON 한 줄 append: `ts`, `committed` bool, `commit` 짧은 해시 또는 null, `pushed` bool, `error` 코드 또는 null)에 남긴다. `loops/.gitignore` 에 `publish.log` 를 추가한다. git 의 stderr 원문은 로그에 넣지 않는다(코드만).
- 종료 코드: 0(게시했거나 할 것이 없음), 4(push 실패), 5(브랜치 아님), 6(commit 실패).
- 같은 저장소에서 동시에 두 번 돌지 않게 `loops/.publish.lock` 에 `flock` 을 건다(잠겨 있으면 최대 60초 기다린다). `.gitignore` 에 추가.

테스트(임시 폴더에 `git init` 한 작업 저장소와 `git init --bare` 원격을 만들어서): 변경 없음 → 0, 커밋 없음. 게시 경로 변경 → 커밋 1개가 원격에 도달. 게시 경로 밖의 스테이징 파일과 미추적 파일이 커밋에 없고 스테이징이 유지됨. 원격이 앞서 있어 push 거부 → 4, 원격 이력 불변, 로컬 커밋은 남음, 다음 실행에서 원격 문제가 풀리지 않으면 다시 4. push 실패 후 원격이 정상이면 다음 실행에서 밀린 커밋이 push 됨. 브랜치가 main 아님 → 5.

## 수용

테스트 전부 통과, compileall(확장자 없는 실행 파일 포함). 최종 답에 바뀐 파일과 통과 수, 명세와 다르게 한 점을 적는다.
