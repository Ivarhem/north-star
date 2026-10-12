# retry-01 고정 후보 검증·복원

새 후보: `final-candidate/source/`, manifest `4b383b838b960ca138abf92a8ba482bc75d862bf53287f7ea4fe7c37e810b28e`, source.tar.gz `9b76f1b27e99cb795eff21992429dcafd6784212482729fdde3e4ee9a4c27155`. 적용 기준은 원래 `artifacts/p2a-repeat/final-candidate/source/`의92개이며 manifest `d090e703120e2b916c2fc910b3aa57ceb1fd48fd23dd3a5f6d50b929048e8738`다. 원본은 수정하지 말고 새 격리 디렉터리에 복사한 뒤 patch를 적용한다. worker는 운영 적용을 실행하지 않았다.

기존 Python3.12에서 새 candidate/source를 cwd로 다음 합성 검사만 실행한다. 설치·환경변경·실제 데이터·외부호출이 필요 없다. TMPDIR도 허용된 격리 폴더를 사용한다.

```sh
PYTHONDONTWRITEBYTECODE=1 python -B -m unittest tests_terminal.test_paper_command_guard tests_terminal.test_paper_repeat tests_terminal.test_paper_simulation -v
```

기대52개 통과. 신규5개는 exact request 직접호출 차단과 P1 event/revision/조회 bytes 불변, 준비/종료/진행점 중단, 정상 준비 실행과 커밋 실패 재생을 포함한다. 실제 프로세스 종료검사는 합성 child의 exit77만 사용한다. 최초 결함은 before-tests.log와 operator-evidence/skipped-direct.json, 이전 불필요 retry probe는 operator-evidence/retry-probe.py.stdout에 보존했다.

`patch -E -p1 < /absolute/path/to/final-candidate/patch.diff`를 기준92개 **복사본**에서 실행하고 source-manifest.json의 모든 파일 SHA256을 대조한다. 새후보 복사본에서 rollback.diff를 같은 방식으로 적용하면 정확히92개로 복원된다. 이는 소스 rollback만 검증한 것이며 DB/기록 삭제나 운영 rollback 명령이 아니다. 이전 코드에는 이 종료 guard 결함이 있으므로 복원본을 안전한 관리 명령 실행으로 간주하지 않는다. DB schema 변경은 없다.

UI 원본/생성기/harness hash는 release-verification.json에 이전 후보와 동일함을 기록했다. operator 이전 browser-first-correct 1440/390px12case와 회계16이 통과했고 사본은 operator-evidence에 있다. UI HTML은 새로 만들지 않았고 변경 영향 없는 전수 브라우저/회계 검사를 요구하지 않는다. 새 runtime guard의 독립 QA는 이번52개 명령으로 수행한다.

합성 성공은 실제 투자 성과가 아니다. 운영 서비스/예약/배포/실계좌/실주문/외부 시장·모델/P2-B/P3는 이번 worker 범위 밖이다.
