# M5 F4 — 완료 일봉·거래일·자동 모의성과 로컬 구현 완료

이번 후보는 실제 `cycle`에 **수집 → 회차 달력 근거 → 독립 자격 평가 → 추천 게시 → 불변 모의 판단 → 이후 완료 관측 → 성과 조회**를 연결했다. 이전51개 F1~F3 후보는 보존했고 새60개 후보를 고정했다. 실제 공급자/운영 DB/서비스/예약에는 접근하지 않았다. UI 전환·제한 실행·예약 재개·실제 성과 관측은 operator에게 남는다.

## 구현 결과

| 요청 | 실제 변경 | 검증 근거 |
|---|---|---|
| F4a EOD 분리 | prices/policy: 지연값 누락을 null로 유지. EOD는 세션 마감+명시 유예+수집 시각+최신 사용 가능 거래일/시효로 판정. 장중 재사용 거절 | 지연 없는 양성,15:00/15:30 차이,유예 전·오래된 봉·범위 밖·시각 모순·위조 검사 |
| F4b 회차 거래일 | session_calendar: SDK4.13.2 bounded schedule 생성. analysis_store 등록 사본과 내용/회차 hash 대조. 정책 hash와 일일 증거 분리 | 다음날 갱신/기존 기사 유효 유지,SDK 부재·alias/시장/시간대·재hash 위조 거절 |
| F4c 자동 모의성과 | paper_jobs 내구성 intent, auto_performance/paper_store 자동 실행. 실제 게시 receipt 뒤 판단 고정, 이후 봉 종료 순서로 성과 계산 | 실제 CLI cycle 두 회차,커밋3지점 중단 복구,비용 고정,재시도,정상0/대기/실패/last-valid |
| 자료·가격 기준 | 원래 봉·세션·공급자 보고·수집/분석·정책/통화/비용/price_basis 보존 | 결정 전 수집,미완료/이전 봉 거절,동일 봉 충돌·분할/기준 변경·진입 봉 정정 보류 |
| 화면 | EOD 용도/실시간 한계,공급자-달력 차이,고정 비용 disclosure,이전 성과 보존과 현재 보류 설명 | 현재 코드로 새 fixture 생성,실제 renderer26개. operator Chrome9개 harness |
| 자원 경계 | pending100·순환 재검토200·최근 투영100·인덱스 봉 lookup LIMIT2 | 450판단 합성 rotation,동일 입력 재실행의 모든 측정 행 delta0 |

모의 진입은 당시 이미 관측한 과거 종가라는 가정이다. 실제 그 가격에 주문·체결했다는 뜻이 아니다. 비용·통화·가격 기준·정책을 당시 값으로 고정한다. 새로운 외부 `verified:true`를 운영 성과로 신뢰하지 않는다. 구형 수동 observe는 합성 격리 검사 전용이며 일일 예약에는 cycle 하나만 필요하다.

독립 기사 범주는 가격/달력 부족으로 전역 차단되지 않는다. 추천 미게시·만료·보호 미충족은 판단을 만들지 않는다. 정책/가격 실패와 정상0·후속 관측 대기를 구분하고 이전 유효 결과를 지우지 않는다. 커밋 뒤 프로세스가 중단되면 이미 게시된 범주를 실패 출력으로 바꾸지 않으며 다음 cycle이 durable intent를 복구한다.

## 실제 로컬 검증

- Mac Python3.14.7: 기존 영향45개와 최초F4 19개를 합한64개 통과(`affected-python.log`). 이후 수정된 F4 전체21개 통과(`f4-final-03.log`), 강화한 조회 의존 경계1개 통과. 중복을 제외한 현재 관련 계약은66개이며 한 번의 최종66개 실행이라고 주장하지 않는다.
- Node24.15.0: 새 `base-ui-final`/`automatic-ui-final`에서26개 통과(`node-fixed-candidate.log`). 자동 fixture는 실제 수집/생산/재조회/게시 cycle로 대기→관측→가격 정정 보류를 만들었다. HTML4개는 실제 renderer 산출물이며 실제 Chrome 화면 통과를 뜻하지 않는다.
- 예제 설정 두 시장(KR/US)을 실제 설정 파일에서 로드하고 mock calendar/응답으로 서로 다른 거래일·통화의 추천/모의 판단을 확인했다. 테스트 캘린더는 합성이며 현실 휴일 근거가 아니다.
- 자원 측정: 첫 회차0.094초/다음0.096초/동일입력 재시도0.091초. 합성 환경 수치로 운영 속도나 개선율을 주장하지 않는다. 재시도에는 게시 receipt3개 재사용, 모든 측정 테이블의 행 증가0, DB 파일 바이트 증가0. 실제 요청0·모델 호출0. peak RSS와32GiB 실측은 미측정으로 null과 이유를 남겼다.
- 정방향 patch 전체60 hash, rollback 정확히51 hash, bundle60 hash, 원래51개 불변을 격리 사본으로 확인했다. auth/실행기/paused jobs/기본 기사 정책/기존 게시 원자성 구현/웹/CSS/readonly archive는 hash가 그대로다.

개발 중 실패를 숨기지 않았다. 최초F4 로그의 회전 검토 cursor가 이전 대기 판단을 건너뛰는 오류는 indexed review_order로 고쳤다. 첫 Node 기대값의 ‘거래 세션’/실제 ‘거래소 세션’ 차이를 정확한 문구로 수정했고, 비용은 구체적인0.2%로 검사했다. 성과 상단이 기준 보류를 대기로 요약할 수 있던 결함도 고쳤다. 그 과정의 과도한 정정(60) fixture는 추천 입력 자체가 보류된다는 별도 정확한 메시지를 검증하고, 작은 정정(121) fixture를 추가해 **현재 추천 게시 성공과 과거 성과 보류가 공존**하는 상태까지 검사했다. `f4-final.log` 실패와 이후 수정 통과 로그를 함께 보존했다. 동일 입력의 대기 row에 무의미한 null 필드가 추가되며 이력이 생길 수 있던 차이도 제거하고 행 불변을 검사했다.

이전 구형111개 중 알려진 watch/research_watch 실패는 역사적 operator 증거이며 이번66개 계약과 별개다. 이번 작업에서 구형 broad suite·실제 OS 종료/Chrome 전수 검사를 반복하거나 새 실패를 그 실패로 분류하지 않았다.

## 고정 인계

- [변경 manifest](M5_AUTONOMY_CHANGED_FILES.json): 최초51개 before/after/추가 구분,전체60개 source hash.
- [검증 결과](artifacts/m5-autonomy/validation-results.json), [자원 결과](artifacts/m5-autonomy/resource-results.json), [재적용 검증](artifacts/m5-autonomy/release-verification.json).
- [고정 source manifest](artifacts/m5-autonomy/M5-autonomy-fixed-candidate/source-manifest.json), [patch](artifacts/m5-autonomy/M5-autonomy-fixed-candidate/patch.diff), [rollback](artifacts/m5-autonomy/M5-autonomy-fixed-candidate/rollback.diff), [source bundle](artifacts/m5-autonomy/M5-autonomy-fixed-candidate/source.tar.gz).
- manifest SHA256 `e36aaab1df4c578cf4e0e4d8ff39b86c1f3032707fb468348834eb745a60efb5`.
- bundle SHA256 `6b1b6315c6f9bf5eaaaba4540861e22a81443b80fb797deee2cd80e36d8ff2b7`.
- [README](paper-trader/README.md), [설정·시점·자동 성과 계약](paper-trader/docs/eod-research.md), [operator 명령](artifacts/m5-autonomy/OPERATOR.md), [모듈 경계](MODULE_MAP.md), [전환/rollback](MIGRATION_RUNBOOK.md).

## 운영에서 남은 일

Native의 로컬 acceptance는 완료했다. 실제 exchange_calendars4.13.2 설치/날짜·별칭·휴일 검사는 operator 환경에서 probe로 확인해야 한다. operator가 제공한 wheel hash/실제 날짜 관측은 인계 사실이며 Native 직접 관측이 아니다. 커뮤니티 캘린더를 거래소의 실시간 보증으로 표시하지 않는다.

operator는 고정 후보 Ubuntu3.12/해당 브라우저 검증,실제 공급자 응답·일봉 정책·뉴스 수집원 연결,기존 이력 사본 연결,UI/auth/proxy 전환,제한 실제 cycle과 이후 완료 봉 관측,필요 예약 검토를 계속 수행한다. 가격 자료가 부적격이면 해당 사유를 남기며 비어 있지 않은 유효 기사/추천/자동 후속 관측을 실제로 확인하기 전 정상 운영 복구라고 선언하지 않는다. 장기 저장 증가·사용자 수요·경제적 성과는 미검증이다. 이번 worker는 운영 배치를 재개하지 않았다.
