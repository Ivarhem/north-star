# CR013 calendar correction — 로컬 구현 인계

2026-09-15. 같은 Native Goal에서 승인된 달력 보완만 구현·격리 검증했다. 운영 회차·서비스·정책·예약·인증·시세 공급자·계좌에는 접근하거나 변경하지 않았다. 실제 Ubuntu 수용·배포·KR 가격 및 추천 복구·투자성과는 미검증이다.

## 고정 결과

- [최종 후보](artifacts/universe-restoration-20260915-01/calendar-correction-01/final-candidate/release.json): 149파일. manifest `f7dd0121b0c03e84e7b6a98b6d3181cecc9da16722c8076ca848c0dc730d54c3`; archive `bb4b20ce06955118ef7b8bebd63b2ab8450c2fb7d07f73fddee874fbfa81bc29`.
- 출발 작업사본146개가 실제 배포 manifest `f8d5c26d13853f64f94a9f23d8fb5da2a507197dac15b8a92fa3776b8438c901`과 전부 일치함을 수정 전에 확인했다. 이전 archive `2606677492fb458d737edeadd9d2102036f04cdeaf10cd2e28bd35acfac422d6`도 확인했다. 이전 인계는 보존했다.
- 수정5개: `terminal/session_calendar.py`, `terminal/universe_cycle.py`, `terminal/universe_store.py`, `README.md`, `docs/PRD.md`. 추가3개: 닫힌 세션 선택 예제, 계약 문서, 집중 테스트. [정확한 변경/hash](artifacts/universe-restoration-20260915-01/calendar-correction-01/final-candidate/changed-files.json).
- [그 외141파일 hash 불변](artifacts/universe-restoration-20260915-01/calendar-correction-01/final-candidate/unchanged-source.json). UI, KIS 요청·파서·transport/credentials, source/TTL/추천 자격·가격계획·주문·회계·정책 기본값·조회/auth·실행기 모두 유지했다. DDL/새 테이블0이며 기존 universe metadata6도 그대로다.

## 수정과 검증

정책의 거래소별 `closed_session_exceptions`는 날짜·closed 상태·검토 근거/이유·검토시각이 있는 최대32개 선언이다. 잘못된 형식·중복·개방·미검토 시각을 안전하게 거절한다. 패키지 세션 검증 후 선언된 날짜만 제거하고 **그 뒤** 기존 KIS 요청기간 선택이 수행된다. 예외가 없거나 빈 목록이면 기존 세션과 생성 형태를 유지한다.

보정 증거는 원래 패키지 세션/hash, 제거된 세션, 전체 선언 및 rule version에 묶인 correction identity를 남긴다. 정책/rules hash, 생성 증거와 저장 영수증 검증에 포함된다. 캐시와 persisted universe context도 같은 검증을 수행한다. 과거 영수증/시세/요청일/캐시를 새 정책에 맞춰 덮어쓰지 않는다. 기존 `set-policy`의 같은version·다른hash 거절을 유지한다.

[검사 결과](artifacts/universe-restoration-20260915-01/calendar-correction-01/final-candidate/validation-results.json): Python3.14.7, 신규7+기존 영향8 **15통과/0실패**, 12.905초. FastAPI/Starlette 기존 deprecation 경고는 로그에 남겼으며 숨기지 않았다.

| 의미 계약 | 실제 로컬 근거 |
|---|---|
| 두 공식 휴장일이 잘못 열린100봉 창 | 합성 패키지/가격 날짜로 원래 `kis_expected_session_missing` 재현, 보정 후 **동일 무수정 파서**100봉 통과 |
| 보호 불변 | 설명되지 않은 중간 누락,19봉,휴장일 가격,미래봉,변조 요청 거절 |
| 보정·출처 무결성 | 선언 누락/치환, removed 목록/identity/세션 변조 후 재해시도 거절; 완전히 새 패키지 위조는 저장 영수증 불일치로 거절 |
| 과거 및 빈 선언 | 저장 DB bytes 불변, absent/empty, 이미 휴장/범위 밖의 제거0 동작; 범위 이동에도 stable rules hash |
| 정책 변경 | 이전 증거의 새 규칙 사용 거절, 같은version 정책 변경 거절 |
| 영향 회귀 | 달력 실패·위조·alias·유효기간, 범위/추천 원자 게시와 readonly/auth, 원시시각 보존 캐시·다음 세션 재취득, 기존 metadata/정책 활성화 |
| 인계 무결성 | source-only 정패치→149 hash 일치, 역패치→146 정확 복원, archive 멤버/내용 hash 일치 |

초기 신규7검사는 별도로 통과했고 최종15에 포함되어 있으며 고유22개로 합산하지 않는다. 과거 operator Ubuntu39/Node7/config37은 기존 review-01 근거로만 재사용했고 이번에 전수 재실행하지 않았다. UI/브라우저는 변경 없고 사용자 유예를 유지했다.

## 근거와 남은 운영 확인

[공식 근거 사본](artifacts/universe-restoration-20260915-01/calendar-correction-01/final-candidate/official-closure-evidence.json)은 operator의09:22:01UTC 기록이다. 삼성증권 공지는 KOSPI/KOSDAQ 업무규정 제5조를 인용한 주식시장 휴장 근거이고, KRX 공지는 KONEX 범위라는 차이를 문서/예제에 보존했다. 실제 패키지에서 두 날짜가 열려 있다는 관측은 있으나 실패한 운영 응답의 원래 날짜가 저장되지 않아 **모든 KR 실패를 이 두 날짜에 귀속하지 않는다**. 합성의 나머지 날짜 생성도 실제 거래일 정본을 입증하지 않는다.

현재 운영의 진행 중인 guarded cycle은 변경하지 않았다. Operator가 새 버전 정책을 XKRX 조각과 병합해 선택하고 readDB active policy까지 일치시켜야 한다. 선택 정책을 기본 제품 구성에 복사하지 않았다. 진짜 부족 이력/다른 설명되지 않은 누락은 계속 별도 실패다. 실제 다음 회차에서 요청·완료봉·자격·추천/범위 게시를 각각 확인해야 한다. 구현 통과는 전체 시장 복구나 경제적 성공이 아니다.

[OPERATOR 재현·정책선택·롤백 명령](artifacts/universe-restoration-20260915-01/calendar-correction-01/final-candidate/OPERATOR.md), [제품 계약](paper-trader/docs/calendar-corrections.md), [진행 기록](CALENDAR_CORRECTION_PROGRESS.json)을 함께 인계한다. Native 구현 완료, 전체 release_ready=false.
