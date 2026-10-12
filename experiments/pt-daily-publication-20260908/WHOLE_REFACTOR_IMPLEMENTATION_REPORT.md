# M0–M4 로컬 구현 결과

같은 Native Goal에서 전체 재설계 승인에 따라 M0 설계 확정 후 M1–M4를 이어 구현했다. 제안서만 작성하고 중단하지 않았다. 현재 후보는 분석/조회 DB를 분리한 모듈형 단일 프로젝트와 새 근거 터미널이다. **M5 독립 QA·배포·제한 회차·예약 재개는 수행하지 않았다.**

## 구현 경계

- M0: FEATURE_DECISIONS/MODULE_MAP/CHANGE_IMPACT_TEST_MATRIX에 유지·재작성·퇴역과 공개 계약을 확정했다. 구형 UI/내부 API/14개 예약/조직 점수 유지를 목표로 삼지 않았다.
- M1: 명시적 RSS/Atom 또는 파일 어댑터 원자료 → 기사 근거 생산 → 정규화 → 정책 판정 → analysis DB/outbox → **저장한 후보 재읽기** → query DB 원자 게시 → 순수 API → 새 UI를 연결했다. 후보 내용 hash 검증과 정책 hash/버전도 게시 경계에서 재확인한다.
- M2: 추천·급등주·5회 가격 평균/변화의 투명한 기술 근거를 공통 모델로 만들었다. 가격·기사 시점과 모든 실제 사용 출처를 연결한다. 독립적인 필수 gate receipt가 없으면 추천은 보류한다. 원문 수정/거래 세션 변화/조회 중 만료와 같은 분석 재사용을 구분한다. 새 확인 회차에 원래 분석 ID·시각·stage ID를 덮어쓰지 않는다.
- M2 실행: 하나의 registry와 manager 아래 cycle/observe 및 수동 recover를 둔다. cron/수동/Mac 명령 계획은 같은 CLI 계약이다. paused/unknown은 child 생성 전에 거부한다. legacy lock inode를 유지하며 상속 FD·조상·회차를 검증한다. 별도 세션 손자를 포함한 종료/timeout/정리·재진입과 마지막 완료 기록을 구분한다. Mac 구형 dry-run은 실행하지 않았으며 새 preview는 원격/입력 읽기/child 실행이 없다.
- M3: 개요·근거 탐색/상세·모의성과·운영 기록의 네 화면. 공통 토큰·44px 컨트롤·읽기 쉬운 본문·접기/표 내부 스크롤을 사용한다. 같은 원문/동일 시장·종목을 근거로 세 범주를 탐색하되 인과관계로 단정하지 않는다. 정상0·미확인·부분·실패·만료·과거 게시를 구분한다. 모의성과는 판단 시점의 실제 게시 이력에 연결된 추천인지 확인한 뒤 이후 관측/비용 가정으로 계산한다.
- M4: 모든 원본 사용자 테이블의 스키마·값·타입·정정 관계를 일관된 읽기 전용 사본에서 보존하는 멱등 migration을 구현했다. 이관한 모의거래 등 명시한 과거 필드만 조회/UI에 투영하고 현재 추천/보유로 다시 등록하지 않는다. 신규 릴리스에서 구형 app/agents/static/wrappers를 퇴역시켰다. 302개 원본 소스 hash 사본, 기존 보고서/patch, 원래 운영 기준은 보존했다. **실제 보호성 거래 감시는 기존 운영 릴리스에 고정하며 이 삭제 patch를 운영 디렉터리에 적용하면 안 된다.**

## 검증한 사실

- Python 3.14.7 / SQLite 3.53.4 / macOS 환경의 새 계약 검사 **48개 통과**. 원자성 장애 전·후, outbox ack 중단/재시도, 역순 완료, 정상0·제외·unknown, last-good, 정책 변경/시간 경과, 원래 분석 재사용, readonly API/auth/root_path, 분석 DB 잠금 중 조회, 모의 판단 이력 연결, 손실 없는 이관과 공개 필드 제한, 의존 방향을 포함한다.
- 재생성한 `final-fixture`는 실제 source producer→저장→재읽기→게시→조회와 migration/성과 투영을 사용한다. 기본 기사 정책 DB와 합성 캘린더 양성 대조 DB를 분리했다. 이 fixture로 **actual renderer Node 17개 통과**. 한국어 상태·주요 반대 근거·미검증 가격·근거 복귀·관련 범주·과거 이력을 검사하고 실제 HTML 산출물을 저장했다.
- API는 FastAPI ASGI transport로 인증 전401, 로그인/권한/비활성 사용자, API/asset, root_path/cookie, GET 부작용 부재를 검증했다. 실제 포트/TLS/프록시 HTTP 검증은 아니다.
- 실행 검사는 **실제 합성 child/grandchild, 실제 signal/lock**을 사용했다. worker 제한 때문에 프로세스 목록 메타데이터만 fixture로 공급했다. 실제 Linux inventory/subreaper 및 브라우저 실행은 operator 항목이다. 권한 제한을 해제하거나 브라우저를 설치하지 않았다.
- 이전 111회귀의 동일 watch/research_watch 실패는 보존된 기존 기록이다. 새 구조에 퇴역한 UI/에이전트 전체 검사를 억지로 적용하거나 기대값을 수정하지 않았다. 새 검사 실패를 그 기존 실패로 묶지 않았다.

초기 구현 중 드러난 새 문제는 수정 후 검증했다: 프록시 root_path에서 auth/public/cache 분기, 격리 자식의 모듈 경로, SQLite 연결 정리, 새 회차의 원래 분석 시각 보존, 모의성과의 실제 게시 연결, 이전 게시가 없는데 last-good 보존을 말하던 문구. 초기 로그는 남겼다. Patch 검증 시 시스템 임시 디렉터리 쓰기는 거부되어 허용된 workspace TMPDIR로 한정했다. BSD patch의 빈 파일 처리와 빈 테스트 패키지 파일도 실제 hash 비교로 확인/수정했다.

## 자원 측정의 범위

`complete-resources/resource-comparison.json`: 합성 동일 입력의 최초 core 게시 37.58ms, 전체 cycle 59.63ms, 재사용 cycle 37.87ms. 세 receipt 재사용, raw_sources2/analyses1/runs1/candidates3 유지, 분석 DB86,016/조회 DB77,824바이트로 재사용 전후 크기 불변. 분석 DB write lock 중 실제 조회100회 중앙값3.32ms, 최대44.11ms. 추가 모델 호출/토큰0.

이 값은 한 로컬 합성 측정이다. 운영 이전/이후 속도 개선율이 아니다. 별도 단일 DB rollback-journal SELECT는 경합을 보여 주는 **다른 스키마의 대조 예시**이며 직접 속도 비교가 아니다. DB 분리는 CPU/디스크 자원 격리를 증명하지 않는다. 운영 전체 실행·peak RSS·실제 게시 지연은 null과 이유로 기록했다.

## 고정 산출물과 남은 운영 조건

WHOLE_REFACTOR_CHANGED_FILES.json 및 artifacts/whole-refactor/source-manifest.json은 새 소스43개를 포함한다. 기존302개를 기준으로 source-only 정방향/역방향 patch와 신규 source.tar.gz를 제공한다. 불변 M1/M2/M3/M4 체크포인트와 로그를 보존한다. 비manifest 데이터 파일은 읽거나 export/수정/삭제하지 않았다.

실제 제공자 파일 어댑터 연결, 가격 유효기간/거래 세션 정책, 추천 필수 검사 receipt 생산자 연결은 운영 근거가 필요한 조건이다. 기본값으로 fresh/통과를 꾸미지 않는다. 기본 기사24h 정책은 실제 config에 연결되어 있으며 유효 기사 subset 게시 경로가 합성 입력에서 작동한다. **실제 비어 있지 않은 유효 기사 게시 회차는 아직 확인하지 않았다.**

M5에서는 고정 후보를 Ubuntu Python3.12/허용 브라우저/실제 확대·프록시·인증/운영 사본 이관으로 독립 검증한 뒤 제한 회차를 관측한다. 실제 회차 성공 뒤 새 registry에 필요한 예약만 검토한다. 서비스·보호성 감시·운영 데이터의 전환과 되돌리기는 MIGRATION_RUNBOOK.md, 구체적 실행 명령은 WHOLE_REFACTOR_README.md와 artifacts/whole-refactor/OPERATOR.md를 따른다. 투자 수익·사용자 수요·경제적 성공은 이 작업으로 입증하지 않았다.

최종 수집 경로 보완: RSS/Atom 원래 발행값·수정값을 분리하고, 피드 중복 요청 제거·ETag/Last-Modified 304의 원래 수집 시각 보존·모든 수집 실패의 실패 상태·발행 없는 Atom의 제외를 검증했다. 실제 HTTP 피드 요청은 한 번도 실행하지 않았다. 정상적인 watch/reject 결과는 데이터와 필수 보호가 검증된 경우 정상 추천0으로 게시하여 이전 추천을 지운다. 필요한 근거가 없거나 보호 실패인 경우에는 이 규칙을 적용하지 않는다. 정상0의 유효기간도 사용한 자료의 다음 만료 경계를 넘지 않는다.
