# 수정 명세 2 (실제 저널 경로 결함)

`loops/TASK-v0.md` 의 원칙은 그대로다. 아래만 고친다.

1. `loops/L1-pt-observe/collect.py` 의 실제 저널 경로가 운영에서 실패한다. `journalctl -o json` 은 4096바이트를 넘는 필드를 `null` 로 내보낸다(검토자가 이 기기에서 확인: 리그 요약 줄은 약 20KB 이고 `MESSAGE` 가 null 로 나옴). 지금 코드는 `None.startswith` 에서 예외가 난다. 테스트가 전부 `--input-file` 경로라서 잡히지 않았다.
   - journalctl 호출에 `--all` 을 추가한다(검토자 확인: `--all` 을 주면 `MESSAGE` 가 문자열로 온다).
   - `MESSAGE` 가 문자열도 바이트 배열도 아닌 줄은 건너뛰되, python 이 쓴 줄(`SYSLOG_IDENTIFIER` 가 `python`)인데 `MESSAGE` 가 null 이면 예외 대신 명시적 실패(`RuntimeError('journal_message_truncated')`)로 처리한다. systemd 가 쓴 Starting/Finished 줄은 조용히 건너뛴다.
   - 저널 JSON 줄을 파싱하는 부분을 함수로 분리하고, 저널 형식 입력(문자열 MESSAGE, 바이트 배열 MESSAGE, null MESSAGE, systemd 줄)을 직접 넣는 테스트를 추가한다.
2. `loops/.gitignore` 를 새로 만들어 `.lock` 과 `*.tmp` 를 제외한다. 상위 `.gitignore` 는 건드리지 않는다.

테스트 전부 통과, compileall, 실제 원장·상태·metrics·outbox 는 빈 초기 상태 유지. 최종 답에 바뀐 파일과 통과 수를 적는다.
