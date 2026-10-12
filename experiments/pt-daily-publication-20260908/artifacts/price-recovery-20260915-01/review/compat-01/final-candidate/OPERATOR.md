# CR012 compat-01 · 최종 operator 인계

이 문서는 최초 CR012 인계의 cache/자격정보 주입/US 소속 설정을 대체한다. 이전121파일·검증·첫 인계는 보존한다. Native는 합성 파일·injected transport만 사용했다. 기존 실제 KIS 접속 성공은 아래 operator 제공 증거이며 새 후보의 배포·추천 게시 성공과 다르다.

## 기준과 실제 관측

바로 전121파일 manifest `060b239d407cdd34eae717b4803c8f236168bab8429d2c1430bdd5f2baee62d3`, archive `1359d8a67a2a226f50a590c6a372593ea195792724958fffa68a4e8cc49da23e`. 운영은 제공된 CR011110파일 manifest `5038703afb0b05019c2de3f15c91c110fbee2a17adaa81058967df9dae788462`다. 새 manifest/정확 변경은 [CHANGED_FILES.json](CHANGED_FILES.json), [전체 manifest](source-manifest.json)에 있다.

제공받은09:23:43KST 국내1/NVDA1와09:33:39KST US7의9GET·tokenPOST0, 기존cache 재사용 및 US8 rsym을 [최소 소속 receipt](operator-evidence.json)에 기록했다. 기존 NVDA probe의 날짜 cut-off를 공급자 최신봉 누락으로 해석하지 않는다. currency echo가 없어 명시 instrument contract 통화를 사용한다. Native는 실제 cache/credentials/시세/계좌/운영DB를 읽지 않았다.

## 명시적 시세 설정

[환경 참조 예제](final-candidate/source/configs/kis-runtime.example.json)는 비밀 없는 경로·옵션만 담는다. 파일 자체를 제품이 자동로드하거나 shell source하지 않는다. operator는 기존 승인된 실행 환경에 다음 비밀 아닌 옵션을 명시한다.

```text
KIS_ENABLE_READONLY=true
KIS_BASE_URL=https://openapi.koreainvestment.com:9443
KIS_TOKEN_CACHE_MODE=legacy_readonly
KIS_TOKEN_CACHE=/tmp/paper_trader_kis_token.json
KIS_CREDENTIAL_ENV_FILE=/service/services/paper_trader/.secrets/kis.env
KIS_MIN_REQUEST_INTERVAL_SECONDS=1
KIS_HTTP_GET_RETRIES=0
```

원본 kis.env 전체를 cycle의 EnvFile로 주입하지 않는다. provider 경계가 mode600/현재소유자/regular/nosymlink/64KiB의 파일을 읽고 quote키만 취한다. 계좌/주문키를 다른 프로세스로 전달하지 않는다. KEY=VALUE/단순인용만 허용하며 export·확장·escape·중복·모순은 고정오류다. 파싱 불가일 때 원본을 자동 변환/복사/실행하지 않는다. process와 file 어느 쪽이든 명시false/0이면 중지하고 미설정도 거절한다.

legacy cache는16KiB이하·같은 파일 검사·finite expiry>현재+60초로 읽는다. 성공/실패 모두 tokenPOST0이고 cache/lock 생성·원본내용/mtime 수정·토큰복제0이다. watcher 갱신과의 조율을 보장하는 새 lock은 없다. 갱신 도중 변경 감지/만료/없음/잘못된 schema는 안전 실패이며 다음 정상 실행 외 재시도는 만들지 않는다. issued_at 형식과 없는base_url을 발명하지 않는다. host는 설정과 정확 route로만 고정한다. managed는 전용schema/동일managed 참여자끼리만 쓰는 별도 옵션으로 이번 전환에 선택하지 않는다.

[kis-acquisition 예제](final-candidate/source/configs/kis-acquisition.example.json)와 [정책 예제](final-candidate/source/configs/kis-eod.example.json)를 기존 feeds/관찰목록/정책/달력/보호 설정에 검토 병합한다. US8 expected_rsym은 관측자료를 명시 참조하며 추정 생성하지 않는다. 기존12symbol 그대로, Yahoo 자동fallback/쿨다운초기화/host순환 없음. 예제빈feeds가 운영피드삭제 지시는 아니다.

실제 요청 snapshot은 acquisition에서 기간을 확정한 request_at과 URL/TR/기간 그대로 보존한다. 수집 완료 뒤 재생성하지 않는다. transport 간격 대기 뒤 wire-send 정밀시각을 새로 측정했다고 주장하지 않는다. 현재 유효성은 평가시각을 따르므로 경계 전 요청한 전일봉은 경계 후 stale로 보류될 수 있다.

## 최소 독립 격리 검증

고정 `final-candidate/source`에서, 기존 Python3.12와 설치된 의존성만 사용한다. 모든 credential/cache/시세는 합성, 네트워크 sender는 주입된다.

```sh
PYTHONDONTWRITEBYTECODE=1 python -B -m unittest tests_terminal.test_kis_compat tests_terminal.test_kis_transport tests_terminal.test_kis_prices -v
```

현재 Native Python3.14.7의 관련26개 통과를 [검증 결과](validation-results.json)에 기록했다. 최초25회와 추가 통합1회 최종 통과의 합집합이며 반복 실행을 더하지 않는다. 새 통합에서 credential reference+legacy cache→20봉→독립자격→게시→조회, 정확source_ref와secret저장없음/파일수정없음/GET1·POST0을 확인했다. 초기에 발견한 예제기대 및 통합test field 위치 오류와 교정 후 로그도 보존한다.

UI asset/renderer/harness는 첫121후보와 hash동일이다. 기존 fresh renderer53(CR01151+KIS2) 결과를 재사용하고 이번에 Node/Chrome을 실행했다고 쓰지 않는다. 실제 브라우저 수용은 이전부터 operator 항목이다. 필요시 다음 **operator 전용** 명령으로 새 합성 fixture를 만들어 검토한다. Native의 알려진 Chrome 차단을 재시도/설치/우회하지 않는다.

```sh
PT_KIS_QA="$PWD/../artifacts/kis-compat-qa-01"
PYTHONDONTWRITEBYTECODE=1 python -B -m tests_terminal.build_kis_fixture "$PT_KIS_QA"
PT_KIS_FIXTURE="$PT_KIS_QA" node --test tests_terminal/test_kis_ui.mjs
PT_TERMINAL_FIXTURE="$PT_KIS_QA" EVIDENCE_CHROME="$PT_EXISTING_CHROME" node tests_terminal/browser.mjs "$PT_KIS_QA/browser" --kis-only
```

기존 1440/390 KIS11case·CR011 시각 수용 범위를 없애지 않는다. 관련없는 전체 회계/runner/archive 회귀는 보호소스가 동일해 재실행하지 않았다.

## 적용/되돌리기 경계

- `patch.diff`/`rollback.diff`는 바로 전121기준, `production-patch.diff`/`production-rollback.diff`는 CR011110기준의 누적 변경이다. `CHANGED_FILES.json`와 `PRODUCTION_CHANGED_FILES.json`에 exact old/new hash를 제공한다. 두 forward patch를 중복 적용하지 않는다.
- operator는 현재 source hash 일치·별도 보존을 먼저 확인하고 검토한 경로만 적용한다. 불일치면 강제 덮어쓰지 않는다. source archive는 명시소스만 포함하고 DB/state/credentials/원문·계좌·검사DB는 제외한다. DDL/migration은 없다.
- 운영 설정 전환/서비스/예약/실시세는 operator 권한 경로로만 한다. source rollback과 해당 명시 설정 복원을 함께 검토한다. legacy cache/credential 원본·게시이력·원본·모의판단·성과·쿨다운을 지우거나 시각을 변경하지 않는다. 보호watcher는 실행/수정하지 않는다.
- 배포 후 판정은 input success/실제20세션/자격·정상0/추천게시/조회가격을 각각 본다. process0나 뉴스 게시 또는 기존9GET probe로 새 후보 복구를 단정하지 않는다. 401/403/rate는 재발급·반복시도·host변경하지 않는다.

## 남은 범위

최신20세션 실제 입력·추천 자격/게시·이 후보 배포·실제Chrome 수용은 미완료다. Yahoo429가 풀렸다고 주장하지 않는다. 기업행위 비교근거unknown 때문에 KIS 연구목표/손절은 unavailable이며, KIS 날짜 후속관측을 기존 automatic-eod timestamp 성과로 승격하지 않는다. 투자수익/경제적 목표 완료도 미검증이다. release_ready=false; Native 구현 하위 Goal 완료와 operator 운영 수용은 구분한다.

