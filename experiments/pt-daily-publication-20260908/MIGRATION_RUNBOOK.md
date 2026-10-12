# M5 archive 등록·전환·되돌리기

## 현재 사실

Native는 격리 소스만 교체했다. 기존 운영 298개 복구 배포·302개 미배포 stage1 기록은 별도 보존된다. `artifacts/whole-refactor/baseline`은 시작 당시 302개 소스의 해시 검증 사본이다. 운영 DB·auth 파일·계좌·스케줄은 조회/변경하지 않았다. 새 배치 정책은 paused다. 자연 게시 성공은 미확인이다.

## 반드시 별도 릴리스 디렉터리로 전환

이 patch는 **실행 중인 서비스 디렉터리에 적용하지 않는다**. 신규 후보에서 구형 app/agents/static/wrappers를 퇴역시켰다. 기존 보호성 거래 감시의 경로와 런타임은 원래 릴리스에 고정한다. 이 감시를 새 후보로 옮기거나 끄지 않는다. operator는 외부 서비스·cron 의존 경로를 M5에서 재확인한다. 확인 전 구형 디렉터리 삭제/일괄 rsync --delete/모든 cron 복원 금지.

1. operator가 현재 서비스/프록시·인증 provider·보호성 감시·중지 예약의 경로와 파일 hash를 기록한다. 이 문서는 실행 영수증이 아니다.
2. 현재 원본 DB는 SQLite backup 방식으로 WAL을 포함한 일관된 사본을 만든다. 계좌/인증 데이터는 기존 접근 통제 내에서 보존한다. 원본을 새 앱과 동시 writable 공유하지 않는다.
3. 새 고정 소스를 별도 디렉터리에 놓고 기존 허용 Python 3.12 환경을 사용한다. 설치·서비스 제어는 Native가 하지 않았다. 기존 인증 파일 경로와 session secret은 환경으로 연결한다. 비밀을 새 소스에 복사하지 않는다. `APP_ROOT_PATH`와 로그인/로그아웃 cookie path, pjtmgr 로그인 응답의 실제 역할 매핑을 operator가 확인한다.
4. 명시적 `python -m terminal.cli init`로 새 analysis/read DB를 만든다. 전체 이력을 분석 DB에 복제하던 `migrate` 명령은 제거했다. 운영 main/evidence DB는 각각 operator가 SQLite backup API로 일관된 사본을 만든 뒤 journal/WAL이 없는 독립 파일임을 확인하고 읽기 전용 권한으로 고정한다. 두 DB의 snapshot 시각은 별도로 기록하며 동시에 원자적이었다고 주장하지 않는다.
5. 각 사본은 `python -m terminal.cli register-archive --kind main --source <readonly-main-backup> --snapshot-at <실제-aware-시각> --sha256 <사본-hash>`로 등록한다. evidence는 `--kind evidence`로 별도 등록한다. 등록은 1MiB chunk의 한 번짜리 SHA-256 검증과 작은 메타데이터만 저장한다. 전체 행/타입/opaque 테이블/정정 관계는 원본 SQLite 사본에 그대로 남는다. 실패/취소 시 등록 트랜잭션 전이므로 재시도하며 이전 registry를 지우지 않는다. 같은 사본 재등록은 reused다. analysis DB에 행을 다시 복제하지 않으며 전체 역사 변환이 웹 전환의 선행 조건이 아니다.
6. 격리 API/auth·프로세스 수명·실제 브라우저 검사 후 프록시의 웹 upstream만 제한 전환한다. 구형 내부 UI/API 소비자는 아래 새 경계로 명시적으로 전환한다. 외부 미확인 소비자가 있으면 해당 전환을 보류한다.
7. 배치는 계속 paused. 검증된 공급자 파일 어댑터 입력(기사 실제 발행 시각)을 준비하고 operator가 정책에 근거 있는 활성화 참조를 넣은 제한 cycle 한 회차만 실행한다. 전역 enabled 설정을 Native가 변경하지 않는다. 추천·급등주는 실제 가격 계약/캘린더와 독립 자료·위험 평가를 통과해야 한다. 외부 gate pass boolean은 사용하지 않는다. 설정 스키마·오류·지연 단위는 `paper-trader/docs/m5-input-contracts.md`를 따른다.
8. **비어 있지 않은 유효 기사 게시**, source/run/stage identity, subset/제외/만료/last-good, 추가 호출과 저장 증가, 보호성 감시 불변을 실제 회차에서 확인한 뒤 필요한 cycle 예약만 검토한다. recover는 수동 전용. 14개 legacy cron과 Mac ops 자동 복원 금지.

## 소비자·작업 매핑

| 이전 | 새 경계 | 전환/보존 |
|---|---|---|
| monitor/monitor-mobile-live, 18개 탭 | `/` 개요·근거·성과·운영 | 프록시 링크를 새 루트로 변경 |
| 근거/추천/조직 각종 GET | `/api/overview`, `/api/scopes/*`, `/api/evidence/*`, `/api/performance`, `/api/operations` | 조회 DB readonly. 구형 endpoint shim 없음 |
| 과거 거래/보유/자산/추천 이력 | `/api/history/{archive_id}/{table}?limit=50&cursor=...` | 인증된 페이지 조회, 원본은 별도 readonly archive |
| 연구·freshness·이슈맥락 반복 wrapper | `terminal.cli run cycle --input <bundle>` | RSS/Atom 조건부 취득 또는 공급자 파일 한 번 읽고 ID로 중복 정규화/분석 재사용 |
| 관찰·장후·검증 보고 반복 | `terminal.cli run cycle --input <acquisition>` | 판단 이후 관측, 명시 비용, 실제 주문 없음 |
| 게시 실패 재시도 | `terminal.cli recover` | 같은 실행 잠금/중지/timeout. 수동 전용 |
| Mac paper-trader-ops | `terminal.cli preview cycle --input ...` 계획 계약 | preview는 입력도 안 읽고 원격 실행도 안 함. Mac 파일은 수정 안 함 |
| 보호성 kis watcher/monitor | 기존 운영 릴리스 그대로 | 재설계의 실행/배포 대상에서 제외, operator 독립 확인 |

## Rollback

새 배치를 중지한 채 웹 upstream을 기존 검증 릴리스로 되돌린다. 원본 DB/auth/보호성 감시는 원래 경로에 남아 있으므로 되돌리기 때 DB를 덮거나 역이관하지 않는다. 새 analysis/read DB는 실패 조사용으로 보존한다. 새 관측 이력의 역병합은 별도 검증 없는 자동 실행 금지. 소스 검토용 역patch는 제공하지만 운영 원장 복구 도구가 아니다.

## Archive 조회와 오류 처리

Web 설정은 `PT_READ_DB` 하나에 등록된 archive metadata를 참조한다. HTTP 호출자가 경로를 지정할 수 없다. 등록 사본의 실제 경로는 API catalog에서 제외한다. `/api/performance`는 목록만 반환하고 전체 과거 행을 반환하지 않는다. 성과 화면의 보관본 링크로 과거 페이지에 진입한다. 동일한 사본·테이블·hash에 묶인 keyset cursor를 사용한다. 보통 테이블은 rowid, WITHOUT ROWID 테이블은 기본키 정렬이다. OFFSET/전체 count/전체 fetchall/행별 hash 목록이 없다.

최대100행(기본50), 필드당 최대512자이며 이 제한은 SQLite 안에서 적용된다. 원본 BLOB/미허용 필드는 투영하지 않는다. 잘린 텍스트는 보관본 원형을 바꾸지 않는다. ID cursor는 최대8개/각512자 key까지만 지원하며 지원하지 않는 기본키는 명시적으로 거부한다. 오류를 회피하려 table/필드 allowlist를 넓히지 않는다. 기존 허용 공개 필드 네 테이블은 `archive.FIELDS`가 정본이다.

등록 때 전체 파일 SHA-256을 한 번 검증하며 매 GET마다 32GiB를 hash하지 않는다. 조회 전후 device/inode/bytes/mtime/ctime와 readonly 권한 및 journal 부재를 대조한다. 이 검사는 정상 운영의 사본 교체/수정을 검출하는 보호이며, 특권자가 파일과 메타데이터를 함께 위조하는 상황까지 보증하는 암호 검사는 아니다. 백업의 SQLite 일관성·접근 권한·디스크 수명은 operator 책임이다. 경로 교체나 변경이 감지되면 `archive_identity_changed`로 조회를 거부한다. 새 보관본은 새 경로·실제 snapshot 시각으로 명시 등록한다.

페이지 SQLite 실행 budget 기본1초/최대2초와 progress handler를 사용한다. HTTP disconnect/cancellation도 같은 취소 신호로 연결한다. I/O 중 OS가 멈춘 시간을 엄격한 실시간 deadline으로 보장하지는 않는다. 취소/시간 초과는 `archive_read_cancelled_retry_same_cursor`; 같은 cursor 재시도는 같은 사본의 같은 다음 범위를 읽는다. 파일·현재 게시를 갱신하지 않는다. 취소된 요청에서 읽기 thread가 다음 SQLite progress check에 도달하기까지 짧게 남을 수 있으나 쓰기/배치/자식 프로세스는 없다.

main 약32GiB/evidence 약40MiB라는 크기는 operator가 제공한 metadata다. Native는 실제 사본을 읽거나 그 크기로 생성하지 않았다. 합성 검사와 실제32GiB backup/등록/페이지 응답 시간 검증은 구분한다.

## 현재 고정 후보와 operator 확인

`artifacts/m5-integration-fix/M5-fixed-candidate`가 최신 M5 보완 후보다. 이전 `artifacts/whole-refactor/checkpoints/M4-final-fixed-release`와 그43개 manifest는 변경하지 않는다. 새 후보는 원래43개 기준 patch와 전체 소스 bundle을 제공한다. Caddy의 기존 `/paper-trader[/] → /paper-trader/monitor` 리디렉션을 새 UI 루트로 전환하고, strip_prefix/upstream·cookie path·pjtmgr POST login/GET me 권한을 operator가 검증한다. Native는 이 설정이나 서비스를 만지지 않았다.

새 UI 운영 반영 이후에도 배치 정책은 paused를 유지한다. operator의 실제 공급자·세션 계약 확인, 제한 회차 게시/보류 사유·last-good·자식 종료 검증 후 필요한 예약만 검토한다. 본 보고서의 합성 양성 성공은 운영 게시 복구나 예약 재개의 완료 증거가 아니다.


## F4 최신 전환 조건

`artifacts/m5-autonomy/OPERATOR.md`와 `paper-trader/docs/eod-research.md`가 모의 관측의 최신 계약이다. 별도 observe 예약은 만들지 않는다. 기존51개 후보/운영 원본은 보존하고 새 후보를 별도 릴리스 디렉터리에 검증한다. F4 추가 테이블은 명시적 init에서만 생성한다. init은 기존 보관본/데이터 삭제나 기본 정책 변경을 하지 않는다. 최초 DB에는 검토된 정책 metadata를 생성한다. 기존 DB 정책을 바꾸려면 별도 set-policy 명령을 사용한다.

안정된 정책/선택 SDK/시장·통화·공급자 응답을 operator가 검증한 뒤 제한 cycle을 실행한다. 비어 있지 않은 유효 기사·정당한 추천 또는 구체적 보류·첫 모의 판단 대기·다음 완료 봉 성과와 복구를 확인하고 예약을 검토한다. worker 합성 성공으로 실제 운영 완료를 대체하지 않는다. rollback은 서비스를 이전 고정 릴리스/이전 DB 사본으로 돌리는 operator 작업이다. 새 자동 판단 이력을 삭제하거나 이전 원장에 합쳐 쓰지 않는다.
