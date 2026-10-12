# M4 이관·되돌리기와 M5 operator 전환

## 현재 사실

Native는 격리 소스만 교체했다. 기존 운영 298개 복구 배포·302개 미배포 stage1 기록은 별도 보존된다. `artifacts/whole-refactor/baseline`은 시작 당시 302개 소스의 해시 검증 사본이다. 운영 DB·auth 파일·계좌·스케줄은 조회/변경하지 않았다. 새 배치 정책은 paused다. 자연 게시 성공은 미확인이다.

## 반드시 별도 릴리스 디렉터리로 전환

이 patch는 **실행 중인 서비스 디렉터리에 적용하지 않는다**. 신규 후보에서 구형 app/agents/static/wrappers를 퇴역시켰다. 기존 보호성 거래 감시의 경로와 런타임은 원래 릴리스에 고정한다. 이 감시를 새 후보로 옮기거나 끄지 않는다. operator는 외부 서비스·cron 의존 경로를 M5에서 재확인한다. 확인 전 구형 디렉터리 삭제/일괄 rsync --delete/모든 cron 복원 금지.

1. operator가 현재 서비스/프록시·인증 provider·보호성 감시·중지 예약의 경로와 파일 hash를 기록한다. 이 문서는 실행 영수증이 아니다.
2. 현재 원본 DB는 SQLite backup 방식으로 WAL을 포함한 일관된 사본을 만든다. 계좌/인증 데이터는 기존 접근 통제 내에서 보존한다. 원본을 새 앱과 동시 writable 공유하지 않는다.
3. 새 고정 소스를 별도 디렉터리에 놓고 기존 허용 Python 3.12 환경을 사용한다. 설치·서비스 제어는 Native가 하지 않았다. 기존 인증 파일 경로와 session secret은 환경으로 연결한다. 비밀을 새 소스에 복사하지 않는다. `APP_ROOT_PATH`와 로그인/로그아웃 cookie path, pjtmgr 로그인 응답의 실제 역할 매핑을 operator가 확인한다.
4. 명시적 `python -m terminal.cli init`로 새 analysis/read DB를 만든다. `python -m terminal.cli migrate --source <일관된-원본사본>`은 모든 사용자 테이블의 값·타입·DDL을 analysis DB에 보존한다. 원문 row는 새 게시로 승격하지 않는다. 모의거래/보유/자산/추천 역사 중 명시한 공개 필드만 인증된 조회 DB의 과거 이력 화면에 투영한다. unknown 테이블/원장/정정 관계는 원형 보존하며 기본 UI에 노출하지 않는다.
5. migration receipt의 테이블별 건수/hash를 검증한다. 동일 사본 재시도는 reused=true; 내용이 바뀐 같은 사본 경로는 오류로 보류한다. 새 일관된 사본을 다른 명시 경로로 사용한다. 부분 실패는 새 target 트랜잭션 롤백, source 무변경. 원본 DB에 ALTER/DELETE/VACUUM을 실행하지 않는다.
6. 격리 API/auth·프로세스 수명·실제 브라우저 검사 후 프록시의 웹 upstream만 제한 전환한다. 구형 내부 UI/API 소비자는 아래 새 경계로 명시적으로 전환한다. 외부 미확인 소비자가 있으면 해당 전환을 보류한다.
7. 배치는 계속 paused. 검증된 공급자 파일 어댑터 입력(기사 실제 발행 시각)을 준비하고 operator가 정책에 근거 있는 활성화 참조를 넣은 제한 cycle 한 회차만 실행한다. 전역 enabled 설정을 Native가 변경하지 않는다. 추천·급등주는 실제 가격 계약/캘린더와 필수 gate receipt가 없으면 보류가 정상이다.
8. **비어 있지 않은 유효 기사 게시**, source/run/stage identity, subset/제외/만료/last-good, 추가 호출과 저장 증가, 보호성 감시 불변을 실제 회차에서 확인한 뒤 필요한 cycle/observe 예약만 검토한다. recover는 수동 전용. 14개 legacy cron과 Mac ops 자동 복원 금지.

## 소비자·작업 매핑

| 이전 | 새 경계 | 전환/보존 |
|---|---|---|
| monitor/monitor-mobile-live, 18개 탭 | `/` 개요·근거·성과·운영 | 프록시 링크를 새 루트로 변경 |
| 근거/추천/조직 각종 GET | `/api/overview`, `/api/scopes/*`, `/api/evidence/*`, `/api/performance`, `/api/operations` | 조회 DB readonly. 구형 endpoint shim 없음 |
| 연구·freshness·이슈맥락 반복 wrapper | `terminal.cli run cycle --input <bundle>` | RSS/Atom 조건부 취득 또는 공급자 파일 한 번 읽고 ID로 중복 정규화/분석 재사용 |
| 관찰·장후·검증 보고 반복 | `terminal.cli run observe --input <paper-observation>` | 판단 이후 관측, 명시 비용, 실제 주문 없음 |
| 게시 실패 재시도 | `terminal.cli recover` | 같은 실행 잠금/중지/timeout. 수동 전용 |
| Mac paper-trader-ops | `terminal.cli preview cycle --input ...` 계획 계약 | preview는 입력도 안 읽고 원격 실행도 안 함. Mac 파일은 수정 안 함 |
| 보호성 kis watcher/monitor | 기존 운영 릴리스 그대로 | 재설계의 실행/배포 대상에서 제외, operator 독립 확인 |

## Rollback

새 배치를 중지한 채 웹 upstream을 기존 검증 릴리스로 되돌린다. 원본 DB/auth/보호성 감시는 원래 경로에 남아 있으므로 되돌리기 때 DB를 덮거나 역이관하지 않는다. 새 analysis/read DB는 실패 조사용으로 보존한다. 새 관측 이력의 역병합은 별도 검증 없는 자동 실행 금지. 소스 검토용 역patch는 제공하지만 운영 원장 복구 도구가 아니다.
