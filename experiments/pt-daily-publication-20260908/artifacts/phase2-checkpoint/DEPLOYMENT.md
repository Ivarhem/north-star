# Operator용 최소 적용 안내 — 이 workspace에서 배포하지 않음

Native Goal은 코드와 격리 검증까지만 수행했다. 현재 production 파일/DB/서비스/cron,
Polestar controller/adapter/승인 원장은 접근·변경하지 않았다. 다음 절차는 operator의
별도 운영 절차이며 실행 receipt가 아니다.

1. 현재 writer/예약을 확인하고 operator의 기존 안전한 배포 창을 확보한다.
   첫 단계 배포 receipt와 현재 baseline SHA를 비교한다. 이번 workspace의
   SOURCE_BASELINE.json 279개 hash는 처음에 모두 일치했다. 이후 운영 drift가 있으면
   적용을 중단하고 별도 차이를 검토한다. 기존 dirty 변경을 덮어쓰지 않는다.
2. `CHANGED_FILES.json.application_files`의 modify 파일만 원래 hash와 비교한다.
   add 파일이 운영에 이미 있으면 덮어쓰지 않는다. 목록 밖 파일 hash도 SOURCE_BASELINE과
   대조한다. patch는 paper-trader root 상대경로이며 root 문서/합성 DB/로그는 배포하지 않는다.
3. operator가 변경 파일의 metadata와 원래 바이트를 백업한다. 기존 evidence store는
   SQLite backup API로 일관된 백업을 만든다. 작업 중인 DB 파일을 단순 복사하지 않는다.
   main paper_trader DB의 조회·이관·삭제·VACUUM은 이 release에 필요하지 않다.
4. 격리 Python 3.12 QA 복사본에 `git apply --check /release/artifacts/implementation.patch`,
   `git apply /release/artifacts/implementation.patch` 순서로 적용하고 implemented hash를
   확인한다. README의 smoke → Node → loading/HTTP/acceptance 순서를 지킨다.
   baseline과 changed Python 111개 비교는 정확히 알려진 실패 1개가 남아야 한다.
5. 승인된 operator 운영 절차에 따라 동일 최소 patch를 적용하고 기존 방식으로 서비스를
   재시작/health/auth/HTTP/static cache를 확인한다. Native Goal은 이를 실행하지 않았다.
   새 cron, 별도 daemon, 모델 CLI, 의존성 설치, broker 실행은 필요하지 않다.
6. 새 source_time 코드는 Python 3.12 표준 라이브러리만 쓴다. 추가 schema는 기존 evidence
   store의 `scope_publications` 테이블 하나이며 첫 writer connect 때 IF NOT EXISTS로
   생성된다. 기존 테이블/원문 이력은 삭제/대량 수정하지 않는다. API 읽기만으로 migration하지 않는다.

## 되돌리기

operator가 writer를 안전하게 멈춘 상태에서 **현재 hash가 이번 implemented hash와
일치할 때만** `git apply --reverse --check .../implementation.patch` 뒤 역적용한다.
다른 운영 변경이 있다면 자동 역적용하지 않는다. baseline 279개 hash와 add 파일 제거를
확인하고 기존 운영 방식으로 서비스 복구/health를 확인한다.

DB 확장은 additive여서 이전 코드는 추가 테이블을 무시한다. v3로 새로 생성한 이력을
삭제할 필요는 없다. v3 이후 write를 계속 보존할지 백업 시점으로 되돌릴지는 operator가
장애 시점에 판단하고 별도 receipt에 남긴다. 원장/canonical financial 상태는 건드리지 않는다.

운영 캘린더/공급자 시각은 자동 채우지 않았다. 이를 확보하지 않은 상태의 unknown/partial은
정상적인 보수적 동작이다. 외부 운영 결과는 OPERATOR_OBSERVATION.md에 따라 별도 기록한다.
