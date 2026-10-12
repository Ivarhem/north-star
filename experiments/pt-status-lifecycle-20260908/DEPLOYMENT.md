# Operator 배포·롤백 검토 절차 — 아직 실행하지 않음

이 문서는 coordinating operator용이다. Native 구현 Goal은 Ubuntu에 접속하거나
서비스·cron·계좌·인증정보를 변경하지 않았다. 이번 변경은 코드/조회 계약만 다룬다.
스케줄, 기존 lock/timeout, 주문 권한, 원장·승인 항목, writer allowlist를 보존한다.

## 1. 적용 전 비교

1. Operator가 기존 승인·운영 절차에 따라 호스트/계정/application root를 확인한다.
   제공된 baseline은 2026-09-08 10:06 UTC 운영 hash 확인본이다. 그 이후 운영 변경이
   있으면 자동 덮어쓰지 않고 해당 파일의 새 baseline으로 별도 병합·회귀한다.
2. `SOURCE_BASELINE.json`과 `CHANGED_FILES.json`을 사용해 변경 대상의 현재 SHA-256을
   `baseline_sha256`과 비교한다. `add` 파일은 존재하지 않아야 한다. production dirty
   상태를 `git reset/checkout`으로 되돌리지 않는다. 이전 dirty 변경도 이 baseline의 일부다.
3. patch를 application root를 재현한 **별도 staging 디렉터리**에서 확인한다.

```bash
# PT_STAGE: operator가 준비한 source-only staging root
# PT_RELEASE: 이 산출물 묶음의 위치
git -C "$PT_STAGE" apply --check "$PT_RELEASE/artifacts/implementation.patch"
git -C "$PT_STAGE" apply "$PT_RELEASE/artifacts/implementation.patch"
```

`paper-trader/` 접두사 제거 등의 patch 가공은 필요 없다. 적용 후 모든 변경 파일을
`implemented_sha256`과 비교하고 나머지 baseline 파일은 원래 해시를 유지하는지 확인한다.
로컬 패키지 검증은 정방향 적용·전체 hash 비교·역방향 복원까지 수행했다.

## 2. 검증 및 백업

- Staging에서 Python 3.12로 README의 합성 테스트를 실행한다. 실제 운영 DB, 환경파일,
  cron wrapper 또는 pipeline main을 합성 테스트에 연결하지 않는다. 의도적으로 누락된
  운영 config를 임의 값으로 생성하지 않는다.
- 브라우저 harness를 sandbox 밖에서 실행한다. 이후 운영 적용 시 실제 인증된 9탭,
  `/monitor`, `/monitor-mobile-live`, `/paper-trader` proxy와 기존 URL을 별도로 확인한다.
  검토 01에서 operator가 합성 DOM/390×844 실행 성공을 보고했다. 검토 수정 release는
  README 순서대로 fixture를 먼저 생성하고 기존 monitor 계약·새 로딩 회귀를 실행한다.
  두 HTML의 hash 기반 JS URL과 실제 서비스가 제공하는 바이트도 적용 후 비교한다.
- 알려진 기존 위원회 테스트 실패는 그대로 기록한다. 새 실패나 보호값 변화가 있으면
  중단한다. 회귀 기대값을 바꿔 통과시키지 않는다.
- Operator는 적용 직전 변경 파일 원본, 권한/소유자/실제 hash, 추가 파일 부재 목록을
  고유 release 백업 폴더에 기록한다. 상태 비교에 필요한 기존 pipeline/compact/DB 최신
  artifact의 read-only 관측을 보존하되 인증정보·계좌 데이터는 수집하지 않는다.

## 3. 적용 및 확인

1. Operator의 기존 작업 조정 절차로 동시 코드 writer와 실행 중 배치를 확인한다.
   이 구현은 보호 controller·pause 정책을 변경하지 않는다.
2. 사전 hash 비교를 다시 통과한 정확한 파일만 적용한다. 운영 DB/schema 이관이나
   상태 파일 삭제는 없다. Python API 프로세스는 코드 재로딩이 필요하므로 operator가
   기존 서비스 절차로 반영한다. 스케줄 변경/추가 실행은 이 문서가 자동 수행하지 않는다.
3. 인증 없는 API 401/monitor 로그인 이동, 기존 정적 파일 제공, 인증된 API 응답을 확인한다.
   compact/full/조직 brief의 `state_model.status_version`, `last_attempt.run_id`, status가
   동일 snapshot에서 일치하는지 확인한다. 요청 사이 새 실행이 생긴 버전 차이는 별도로 기록한다.
4. 기본 제외 shadow가 미실행·양쪽 출력 없음이면 N/A인지 확인한다. 실제 위험값 또는
   판독 오류가 있으면 blocked를 유지해야 한다. 테스트 목적으로 운영 위험값을 주입하지 않는다.
5. 이후 실패가 있으면 마지막 유효 결과와 원래 분석 시각이 보존되고 실패 시각이 더 뒤에
   표시되는지 확인한다. DB 재등록 시각이 분석/자료 시각으로 바뀌면 롤백 대상으로 분류한다.
6. 첫 **자연 스케줄 실행**을 기다려 pipeline report, compact mirrors, DB/API의 동일 버전,
   필수 gate, optional 실패, writer 감사, 근거 기능의 입력 재사용·이력·마지막 유효 결과
   유지 여부를 관측한다. 수동 재현/동일 실행 검사와 자연 실행 근거를 분리한다.

신선도 증거의 전역 상태가 없으면 `publication=unknown`이다. 이는 새 시장별 신선도
알고리즘을 적용했다는 뜻이 아니다. 실제 생성 지연/장기 효과/경제 성과는 이후 별도 관측이다.

## 4. 롤백

1. Operator가 보호 위반, 신규 회귀, API/인증 비호환, 불일치 버전을 확인하면 기존 운영
   조정 절차에 따라 이 release의 변경 파일만 백업본으로 복원한다.
2. 적용 후 변경이 없고 현재 hash가 `implemented_sha256`과 일치할 때만 역 patch를 쓸 수 있다.

```bash
git -C "$PT_STAGE" apply --reverse --check "$PT_RELEASE/artifacts/implementation.patch"
git -C "$PT_STAGE" apply --reverse "$PT_RELEASE/artifacts/implementation.patch"
```

3. `add` 파일은 이 release hash와 일치할 때만 제거한다. 이후 운영 변경이 있는 파일은
   덮어쓰지 않고 별도 병합한다. 복원 hash를 baseline/백업과 비교하고 기존 서비스 절차로
   Python 코드를 재로딩한다. 인증/기존 화면과 다음 자연 실행을 다시 확인한다.
4. DB·투자 근거 이력·과거 실패·실행 산출물을 지우거나 이전 성공 상태로 덮어쓰지 않는다.
   새 상태 필드는 additive이므로 코드 롤백과 기록 삭제를 묶지 않는다.

운영 백업·배포·롤백·인증 브라우저 검증은 모두 operator 미수행 단계로 남아 있다.
