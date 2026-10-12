# Goal 1 구현 보고

범위: `polestar_pt_status_lifecycle_20260908`,
`owner_chatgpt_20260908_pt_refactor_roadmap`. 격리 구현과 로컬 검증을 완료했다.
이번 release의 운영 적용·자연 실행 확인은 coordinating operator 단계다.

## 기준과 변경

접속 확인: `Mac.ivarhem`, `ivarhem`, 지정 campaign workspace. 실제 Ubuntu에
접속하지 않았다. 제공된 273개 파일을 SOURCE_BASELINE 및 격리 git HEAD와 비교했다.
기존 dirty 운영 변경을 포함한 baseline을 보존했다. 검토 수정 후 최종 변경은 **기존 12개 수정 +
6개 추가 = 18개 application 파일**이며, 나머지 **261개 baseline hash는 불변**이다.

기존 `configs/research_pipeline.yaml`의 execution/defaults를 `stage_manifest`에서
읽는다. 별도 활성/비활성 정책 목록이나 설정 파일을 만들지 않았다. 기존 선언에
shadow의 두 필수 출력과 5개 명시적 false 보호 필드, AGENTS의 추천 보호 단계 표시를
추가했다. `manual_only`/`manual-only`, `retired`, `default_off`, 정상 실행과 기존
20시 이후 실행 정책을 구분한다. 현재 config의 실행 값 자체는 변경하지 않았다.
cadence 설명만으로 기능을 비활성화하지 않는다.

- `feature_state.py`: 출력 부재·판독 실패·명시적 위험값·실제 실행 증거와 기능 수명주기를
  별도로 판단한다. 기본 제외된 두 출력이 모두 없고 미실행일 때만 N/A다. 출력이 하나라도
  남았거나 수동 실행 증거가 있으면 출력과 보호값을 검사한다. 없는 보호값을 false로 채우지 않는다.
- `pipeline_state.py`: 실행 상태, 마지막 시도/유효 결과/실패, 자료·실행·저장 시각,
  필수 gate/선택 실패/필수 소비처/게시 여부/추천 개수를 공유한다. 버전은 상태 내용 hash이며
  DB 재등록 시각에 영향을 받지 않는다. 새 버전이 나타난 조회 사이의 차이도 식별 가능하다.
- Pipeline과 cron wrapper가 같은 모델을 사용한다. wrapper의 재계산으로 이전 결과와 새 실패를
  한 실행처럼 합치지 않는다. lock/high-load skip은 대기로 표시하고 이미 실행 중인 시도는 보존한다.
  실제 실행의 선언 출력 누락·판독 오류는 subprocess exit 0만으로 통과하지 않는다.
- API compact/full/조직 brief와 화면이 같은 상태 버전을 사용한다. 예전 compact가 다른 버전이면
  같은 full 결과로 compact를 만든다. DB report wrapper도 원본 payload로 정규화한다.
- 추천 compact 및 pipeline의 추천 compact artifact가 같은 집계 모델을 사용한다. 빈 API 입력은
  unknown/null이다. guardian의 성공 계약과 필요한 집계 배열이 모두 있을 때만 확정 0이다.
- 기본 제외된 5월 shadow 결과는 API·pipeline·내부 board의 현재 합계에서 제외한다.
  원본 시각·후보 435·항목 10·보호값을 history에 보존한다. 첫 새 배치 이전의 legacy 요약도
  조회 시 역사 표시를 적용한다. 저장된 과거 파일이나 이력을 지우지 않는다.
- 기존 두 monitor HTML의 URL/탭/인증 구조를 유지하고 공통 JS cache version만 함께 변경했다.
  이전 실패를 `quality-gated` 라벨이 가리던 경로도 제거했다. 정책 상세는 API 정책으로 표시한다.

## 상태 계약의 해석

`state_model.last_attempt`는 최신 실행/대기 시도다. `result`는 보존된 pipeline 결과이며
`result_is_current_attempt`는 명시적인 run identity로만 판단한다. `last_valid_result`는
필수 실행·안전 계약을 통과한 core 결과이고, 자료 신선도나 현재 게시 권한을 뜻하지 않는다.
구 자료가 `last_ok_at`만 제공하면 검증 근거를 `legacy_reported_success`로 표시한다.
시각만으로 구 run_id를 합성하지 않는다. 더 최신 유효 compact 결과가 있을 때 오래된 full이
그 포인터를 되돌리지 못하도록 한다.

`status`는 마지막 시도, `pipeline_status`는 보존 결과의 실행 상태다. 실패 후의 이전 결과가
자체적으로 유효하더라도 현재 `publication`은 blocked다. 서로 다른 시도의 자료를 읽은 경우
현재 게시 상태는 unknown이다. 결과 내부의 `publication`과 현재 모델의 게시 상태를 구분한다.
추천/매매 판정 로직이나 원래 근거를 변경하거나 주문 권한을 추가하지 않았다.

`run_at/completed_at`, `started_at`, `data_as_of/data_precision`, `storage.stored_at`,
`storage.checked_at`, `last_valid_result.completed_at`를 분리한다. 자료 전체를 대표하는 시각이나
다음 실행 시각이 없으면 null이고, 기존 시장별 자료 근거는 `freshness.evidence`에 남긴다.
전역 신선도 상태를 기존 자료가 제공하지 않으면 게시 판단은 unknown이다. 시장별 거래일/일봉
정밀도 알고리즘은 다음 Goal 범위다.

## 수용 조건과 근거

| 조건 | 실제 로컬 검증 |
|---|---|
| 기존 정책 공유, active/default_off/manual 수명주기 | policy/manifest 공유 및 생명주기 회귀 통과 |
| shadow 누락과 보호 위반 분리 | 원본 검사 함수에서 canonical shadow 문제 6개 재현 → N/A, 0개. 양쪽 출력의 모든 보호값을 True/null/0/string으로 바꾼 차단 회귀 통과 |
| 시도·유효 결과·이력 분리 | 08:31 UTC 유효 결과와 이후 18:15 KST 실패 분리, legacy identity 미확인, 과거 실패 보존, 더 최신 compact 결과 보존 |
| 선택/필수 소비처 실패, writer 감사 유지 | context 60초 timeout + admission replay 계약 실패 2개 재현. core 존재와 필수 소비처 차단 분리. opendart 미선언 writer 탐지/차단 유지 |
| 분석·자료·저장 시각 분리 | 08:31 payload와 09:45 DB 등록 시각 분리, 등록 변경 전후 상태 버전 동일, 날짜/naive 시각으로 identity 생성하지 않음 |
| unknown/확정 0과 빈 화면 | API 집계 null/0, 실패/대기/실행 중과 추천 0의 독립성, DOM 미확인/0 문구·다음 행동·미확인 일정 회귀 |
| 비활성 옛 결과 보존 | 2026-05-29 후보 435/항목 10 원본 history 보존, 현재 합산 제외, API 첫 조회 전환 회귀 |
| 결정·근거·기존 UX 보존 및 전달 | 기존 투자 근거 Python/DOM/HTTP, 입력 재사용/이력/마지막 유효 결과, 추천·gate·다음 장 실행·stop-first 회귀 실행. patch 적용/역적용 hash 검증 |

## 검증 결과

- 신규 상태 Python **25/25 통과**, skip 0: [lifecycle-tests.log](artifacts/lifecycle-tests.log).
- 기존+신규 Python **111개 중 110 통과, 기존 실패 1**, error/skip 0:
  [python-tests.log](artifacts/python-tests.log).
- baseline의 같은 기존 회귀 **86개 중 85 통과, 같은 실패 1**:
  [baseline-tests.log](artifacts/baseline-tests.log). 비교 검사에서 **새 회귀 0**:
  [validation-summary.json](artifacts/validation-summary.json).
- Node DOM/UI **22/22 통과**, skip 0. 기존 투자 근거 15 + 상태 UI 7:
  [node-tests.log](artifacts/node-tests.log). DOM 모형 검증이며 실제 렌더링 QA는 아니다.
- FastAPI TestClient의 합성 `/paper-trader` root path, 인증 실패 401, monitor 로그인 303,
  인증 사용자 fixture의 compact/full 일치·잘못된 query 422를 검증했다. 실제 auth 사용자 파일,
  인증 제공자나 DB lifespan을 실행하지 않았다. 기존 투자 근거 HTTP fixture 회귀도 통과했다.
- Python 3.12 문법 파싱, JS 구문, bash 구문, git diff 공백 검사를 통과했다.
  실제 실행 runtime은 QA Python **3.14.7**, Node **v24.15.0**이다.
- 기존 monitor UI 계약 스크립트 및 추가 cache-loading 회귀 **8/8 통과**:
  [review-monitor-after.log](artifacts/review-monitor-after.log), [review-monitor-tests.log](artifacts/review-monitor-tests.log).
- patch 적용 후 변경 파일 hash 일치, 비변경 261개 hash 불변, 역적용 후 원래 273개 복원과
  추가 파일 제거 확인: [package-validation.json](artifacts/package-validation.json).

기존 실패는 `test_trade_gate_never_promotes_committee_support`의 bucket 기대값이다.
기준·구현 모두 `watch`지만 기존 테스트는 `research_watch`를 기대한다. 위원회 소스와 해당
테스트는 baseline 그대로이며 `trade_eligible=False`를 보존한다. 전체 테스트가 통과했다고
표현하지 않는다. 별도의 조직 brief 기존 테스트는 healthy/clear라는 **기존 기대값을 유지**하고,
새 계약상 필요한 명시적인 성공·필수 출력 fixture를 추가했다.

## 미완료 운영과 한계

지정 Chromium을 한 번 실행했지만 `sandbox_parameters_mac.mm:67`에서 SIGTRAP(-5)으로
종료했다. 우회 옵션/설치는 시도하지 않았다. [browser-result.json](artifacts/browser-result.json)에
실제 명령과 stderr를 보존했고, [README](README.md)에 최종 harness의 operator 명령이 있다.
이후 operator는 검토 요청에서 frozen 최종 소스의 browser DOM 및 390×844 스크린샷을
worker sandbox 밖에서 성공적으로 실행했다고 보고했다. 그 보고를 worker의 기존 실패와
구분해 [review-evidence.json](artifacts/review-evidence.json)에 기록했다. Worker는 외부
백업 경로의 원본 로그/스크린샷을 읽거나 차단된 browser를 재실행하지 않았다.

운영 DB·credentials·누락된 runtime config를 가짜 값으로 만들지 않았다. 전체 배치를 실행할
환경은 의도적으로 없으므로 실제 pipeline 동시 writer 귀속, 운영 HTTP/proxy/auth, Python 3.12
런타임, 자연 스케줄 실행·장기 성과는 미확인이다. 미선언 writer 경고를 지우거나 allowlist를
확장하지 않았다. 기존 pause guard와 원장/controller는 변경하지 않았다.

선행 투자 근거 기능은 제공된 [operator 배포 근거](references/DEPLOYMENT_EVIDENCE.json)의
2026-09-08 18:31 KST 배포 사실을 보존한다. **이번 Goal 1 변경의 배포는 수행하지 않았다.**
후속 4단계, 장기 평가, 사용자 수요, 수익화·금융 성과 검증은 미착수/미검증이다.

공개 기술 문서 확인은 [Python 3.12 datetime](https://docs.python.org/3.12/library/datetime.html)의
aware/naive 구분과 [Starlette TestClient](https://www.starlette.io/testclient/)의 root_path/lifespan
계약에 한정했다. 출처 비교나 연구를 위한 shell network 접근은 사용하지 않았다.

## 검토 수정 pt_status_lifecycle_review_20260908_01

Operator가 지적한 release 검사 실패를 같은 격리 소스에서 재현했다:
`FAIL: monitor.html must load the investment evidence monitor cache token`.
[수정 전 로그](artifacts/review-monitor-before.log)를 보존했다. 최초 구현 검증 목록에서
기존 `scripts/check_monitor_ui_contract.py`를 누락한 것이 원인이다. 이 누락을 인정하며
이전의 신규 회귀 통과를 해당 release 계약의 통과로 간주하지 않는다.

검사 스크립트나 기존 assertion들을 삭제하지 않았다. 오직 예전 release 이름
`20260908evidence1`을 요구하던 assertion을 **현재 JS 바이트와 연결된 로딩 계약**으로
교체했다. 두 HTML은 `./static/monitor.js?v=sha256-b00f088427389a90`을 로드한다.
SHA-256 앞 16자리는 캐시 무효화 키이며 보안 인증/서명으로 사용하지 않는다.

새 계약이 보장하는 것은 다음과 같다.

- HTML parser로 확인한 실제 script가 정확히 한 번, 기존 상대 URL로 현재 `monitor.js`를
  로드한다. 주석/template/noscript 안의 문자열이나 JSON용 script는 로딩 증거가 아니다.
- 캐시 키가 현재 JS 바이트 hash와 일치한다. JS가 바뀌면 같은 키는 실패하며 새 내용의
  hash로 두 HTML을 같이 갱신해야 통과한다. 두 페이지가 모두 같은 **오래된 키**여도 실패한다.
- desktop/mobile 키 불일치, 버전 누락, 잘못된 경로/외부 경로, 중복 script,
  실행되지 않는 nomodule 및 실행 순서를 바꾸는 async/defer를 거부한다.
- 기존 두 HTML 동일성, 투자 근거 hook·evidence JS, 모든 탭, 사용자 관리·인증 URL,
  스타일·추천/보호 UI assertion은 유지한다.

추가 Python 회귀 8개는 위 음성 사례와 현재 문서 통과를 검증한다. 별도의 in-process
HTTP fixture가 두 monitor 경로에서 해석한 `/paper-trader/static/monitor.js?v=…` 요청에
대해 200 응답과 **현재 JS 파일 바이트 완전 일치**를 확인했다. 운영 프로세스, 인증 파일,
DB lifespan, 외부 네트워크는 실행하지 않았다. 캐시 계약은 배포 후 proxy/CDN의 실제
캐시 상태까지 입증하지 않으므로 그 확인은 operator 단계다.

검토 수정 후 기존 monitor script exit 0, 로딩 테스트 8/8, 기존 상태 테스트 25/25,
두 DOM suite 22/22를 다시 확인했다. baseline 비교 대상 Python 111개는 기존 위원회
bucket 실패 **정확히 1개만 유지**하며 새 실패·error·skip은 없다. 로딩 테스트 8개는
이 111개와 별도로 실행한 결과다. 수정 전 구현 manifest 기준으로 이번 검토의 HTML/DOM
계약 대상 외 13개 구현 파일 hash가 불변이어서 상태·last-good·추천·보호 의미를 보존했다.

Operator 최초 Node 오류는 복사본에 `artifacts/smoke/view.json`이 없었던 준비 누락이다.
그 JSON을 제품 소스가 생성하지 못했다는 증거로 분류하지 않았다. README는 fixture 생성
명령을 Node뿐 아니라 알려진 exit 1의 전체 Python suite보다 먼저 배치했다. 실제로 해당
생성 명령 후 두 DOM suite를 재실행했다. operator가 snapshot에서 같은 순서로 재현할 수 있다.

Manifest와 root 상대 patch를 다시 생성했고, 18개 변경 파일 hash 일치 및 261개 불변,
patch 정·역적용을 재검증했다. phase 2의 신선도/순서나 전체 UI, 운영 서비스는 변경하지 않았다.
