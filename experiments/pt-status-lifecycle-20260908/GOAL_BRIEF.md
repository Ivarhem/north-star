# Goal 1 — 운영 상태와 기능 수명주기 정합성 복구

## 소유자 요청과 실행 범위
2026-09-08 사용자가 paper-trader 전체 검토 후 “goal로 제안한 내용 수정 진행해 줘”라고 승인했다.
승인된 5단계 개선 순서는 ROADMAP.md에 있다. 이 Native Goal의 활성 구현 범위는 첫 단계다.
권한 ref: owner_chatgpt_20260908_pt_refactor_roadmap
campaign: polestar_pt_status_lifecycle_20260908

제안만 반복하지 말고 격리된 실제 운영 소스에서 수정과 검증을 완료하라.
코드 작성 주체는 이 Native Goal 하나다. coordinating operator는 준비, 검증, 운영 적용을 맡는다.
구현 완료, 운영 반영, 자연 일일 실행, 이후 효과를 구분한다. 문서 생성이나 같은 실행의 검사만으로 운영 개선/경제적 성공을 주장하지 않는다.

## 기준과 작업 환경
- 소스: paper-trader/ 아래 273개 파일. 기존 dirty 운영 변경을 포함하며 2026-09-08 10:06 UTC에 전부 실제 Ubuntu와 hash 일치를 확인했다.
- SOURCE_BASELINE.json과 격리 git baseline이 변경 범위 판정 기준이다.
- 운영 /service/services/paper_trader 는 직접 접근/수정하지 않는다. 현재 snapshot의 AGENTS.md와 관련 하위 지침을 읽는다.
- 실제 새 투자 근거 기능은 이미 18:31 KST 배포됐다. operator result reference를 우선한다. 과거 구현자의 “배포 미실시” 보고는 당시 사실이며 현재 배포 상태를 덮어쓰지 않는다.
- references/PROJECT_REVIEW.md는 전체 검토, references/STATUS_REPRO_CASES.json은 재현할 상태 계약 사례다.
- 운영 DB/계좌/credentials/runtime JSON이 이 작업공간에 없는 것은 의도적이다. 필요한 config나 계약이 없으면 가짜 값을 만들지 말고 구체적으로 보고한다.

## 해결할 문제와 완료 조건
1. 기능 수명주기의 정본:
   기존 stage manifest/execution policy를 조사해 active, default_off/retired, manual-only와 필수 산출물을 검사·상태 API·화면이 공유하게 한다.
   단지 파일이 없다는 이유로 기능을 비활성 처리하면 안 된다. 별도의 중복 정책 목록을 새로 만들기보다 기존 계약을 확장한다.

2. Shadow 누락과 보호 위반:
   현재 shadow_recommendations는 명시적으로 default_off인데 파일 부재가 6개 integrity 문제로 표시된다.
   비활성+미실행+출력없음은 not_applicable과 근거를 반환한다.
   활성 또는 실제 수동 실행에서 필수 산출물/보호값이 없거나 판독 실패면 fail closed를 유지한다.
   명시적인 위험값은 비활성/기본 제외 라벨만으로 무시하지 않는다. false 기본값 주입이나 체크 삭제로 통과시키지 않는다.

3. 실행/결과 상태 정합성:
   동일 run_id와 상태 version의 산출물/API/화면이 같은 판정을 제공하도록 공통 상태 모델을 만든다.
   last_attempt와 last_valid_result를 분리하고, 서로 다른 실행의 상태·시각을 한 실행처럼 결합하지 않는다.
   재현 값: last_run_at/last_ok_at=2026-09-08T08:31:56.832996+00:00,
   last_fail_at=2026-09-08T18:15:03+09:00, old pipeline_run_id=2026-09-08T08:15:05.844659+00:00.
   last_fail_at은 나중 시도일 수 있다. 실패 기록을 삭제하거나 모두 ok로 덮어쓰는 수정은 금지한다.
   구 run_id가 없는 경우 시각만으로 거짓 identity를 합성하지 말고 불명확성을 남긴다.
   실행 중/대기/실패/부분/미확인과 추천 개수는 별개다.

4. 필수·선택 실패:
   optional 실패 2개(context 60초 timeout, admission replay 산출물 계약 위반)가 있는 예를 재현한다.
   core 결과 존재, 필수 단계/안전 조건, 자료 신선도, 추천 자격, 게시 가능 상태를 구분해서 설명한다.
   optional이라는 이유만으로 실제 필수 소비처 실패를 성공으로 축소하지 않는다.
   선언되지 않은 runtime writer 감사를 유지한다. 정당한 출력인지 동시 writer 오귀속인지 입증하지 못한 경고를 지우거나 allowlist를 확장하지 않는다.

5. 시각의 의미:
   자료 기준, 실행 시작/완료, 저장/최종 확인, 마지막 유효 결과 시각을 분리한다.
   payload run_at=08:31:56 UTC, DB updated_at=09:45:19 UTC 예에서 재등록만으로 분석 최신시각을 바꾸지 않는다.
   모르는 시각/정밀도는 unknown/null로 둔다. 시장별 거래일·신선도 알고리즘 변경은 다음 Goal 범위다.

6. 화면의 미확인/0 구분:
   집계가 없거나 실패했는데 “실제 처리 대기 없음”이라고 표시하지 않는다.
   집계 성공과 확정 건수0일 때만 대기 없음이다. 정상 추천0도 실패와 구분한다.
   빈 상태에는 이유, 마지막 유효 결과, 다음 행동/예정 시각을 제공한다. 알 수 없는 다음 실행 시각을 만들어 넣지 않는다.
   현재 탭/인증/URL 호환을 보존한다. 전체9탭 재설계는 다음 Goal에서 수행한다.

7. 비활성 기능의 오래된 출력:
   pipeline에 남은 2026-05-29 shadow 후보435/항목10을 현재 활성/당일 결과에 합산하지 않는다.
   역사 조회는 원래 시각과 비활성/과거 표시로 보존한다. 실패 뒤 마지막 유효 결과 표시도 현재 성공으로 취급하지 않는다.

8. 회귀와 모듈화 경계:
   이번 단계는 공유 기능 정책 + 공통 상태 집계/조회 모델을 추출하는 수준이다.
   고정 입력의 추천/보류/거절·위험/자격 게이트·원본 근거를 보존한다.
   기존 API/인증/실행 일정, 새 투자 근거의 동일 입력 재사용·이력·실패 시 마지막 유효 결과 보존을 유지한다.
   추천 알고리즘, 원장 schema 대량 이관, 광범위 파일 이동, 새 프레임워크, 전체 UI 개편은 섞지 않는다.

## 금지 및 운영 경계
실거래/주문 호출/브로커연동 실행/계좌·credentials 접근/외부 메시지 발송/Ubuntu SSH/서비스·cron 변경을 하지 않는다.
새 모델 CLI를 호출하여 독립 소스 리뷰를 시작하지 않는다. 현재 Native Goal 안에서 주어진 코드를 구현·검증한다.
held Goal, 승인 원장, counters, cooldown, budgets, bridge/controller 보호를 수정하거나 우회하지 않는다.
기존 approval_required 두 항목을 이번 승인으로 임의 승인하지 않는다. 그 작업들은 다른 ID/버전의 별도 권한 대상이다.
일일 생성량 상한을 새로 추가하지 않는다. 자원 관측과 같은 입력 재사용을 선호한다.
설치나 브라우저가 환경에서 차단되면 정확한 blocker와 operator가 재현할 명령을 남기고 같은 차단을 우회하지 않는다.

## 검증과 산출물
- 수정 전 실패/모순을 합성 fixture로 재현하고 수정 후 의미 있는 회귀를 수행한다.
- inactive/active/manual lifecycle, explicit unsafe, missing output, two different attempts, optional/required failures, stale registration, unknown/confirmed zero, old history preservation 사례를 포함한다.
- 기존 투자 근거 Python/DOM/UI contract 회귀와 추천/장마감 관련 필요한 회귀를 실행한다. 테스트 기대값을 구현에 맞춰 약화하지 않는다.
- HTTP/proxy/auth는 로컬 fixture 기반으로 가능한 것만 검증하고 실제 운영 증거와 구분한다.
- operator Mac QA Python: /Users/ivarhem/backups/polestar-investment-evidence-20260908/qa-venv/bin/python
- 실제 headless shell은 /Users/ivarhem/Library/Caches/ms-playwright/chromium_headless_shell-1228/chrome-headless-shell-mac-arm64/chrome-headless-shell 이다. sandbox에서 SIGTRAP 가능. operator가 밖에서 확인할 수 있도록 합성 browser harness와 정확한 명령을 남긴다.
- Python3.12 운영 호환성을 유지한다.
- README.md, IMPLEMENTATION_REPORT.md, DEPLOYMENT.md, CHANGED_FILES.json, artifacts/implementation.patch를 생성한다.
- CHANGED_FILES.json은 application_files rows(path, operation, baseline_sha256, implemented_sha256, bytes)를 포함한다.
- patch는 paper-trader root 상대경로만 포함하고 기존 변경을 보존한다. application_files 외 SOURCE_BASELINE hash 불변을 검증한다.
- 운영 백업·검증·롤백 지침은 실제 수행 여부를 과장하지 않는다. 배포 및 첫 자연 실행 확인은 operator 단계다.
- ROADMAP의 phase1 구현 상태만 근거와 함께 갱신할 수 있다. 후속 단계는 승인된 backlog로 유지하며 이 Goal에서 자동 착수하지 않는다.

