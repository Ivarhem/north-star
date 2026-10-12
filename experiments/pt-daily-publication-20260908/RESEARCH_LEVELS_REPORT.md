# CR014 — KIS 동일응답 수정종가 연구가격 인계

2026-09-16. 승인된 로컬 구현·합성 검증을 완료했다. 실제 운영 policy/API/credentials/cache/DB/계좌/주문/서비스/예약에 접근하거나 변경하지 않았다. 실제 숫자 연구계획 게시·Ubuntu 독립 QA·배포·Chrome·투자성과는 operator 확인이 남아 있다.

## 구현과 보호

제공된 operator 진단은 KR20/US47 현재 추천이 모두 원주가·기업행사 미확인 때문에 미산정이라는 것이다. UI 누락이 아니라 연구계획의 모든 KIS 입력 보류가 원인이었다. 기존 parser가 지원하던 명시 수정주가 요청과 독립 재검증을 사용해, **하나의 검증된 응답 내 수정종가 비교**만 새 연구계획 버전으로 허용했다.

- runtime 변경은 `terminal/research_price_plan.py`와 `terminal/assets/components.js` 두 파일뿐이다. 요청시간이 명시된 정확한 request/body/hash·종목·시장·완료세션 재검증을 통과한 kis_adjusted_close만 계산한다. 원주가/명시비교불가/불분명·변조 근거는 미산정이다.
- 비교 계약 `kis-provider-adjusted-same-response-v1`, 계획 `research-close-low20-2r-kis-adjusted-v1`에 원래 request/body/response/source/raw/window hash·모드·한계를 남긴다. P/S/R/T 산식·정밀도와 최초 바인딩 이후 관찰 시작 경계는 불변이다.
- `corporate_action_comparability=unknown`을 그대로 둔다. 배당·모든 기업행사 반영·조정 알고리즘·지연·체결가능가격을 확인했다고 표현하지 않는다. raw action flag와 events 부재로 안전을 추론하지 않는다.
- 기존 version:record_id 계획/세대는 불변이며 새 의미는 별도 버전 바인딩이다. 기본 원주가 정책과 Yahoo 의미는 유지했다. DDL/새테이블/새 job 없음.
- 카드/목록/상세는 숫자·통화·기준일·20거래일/2R 표시를 유지하고 KIS 수정종가 및 상세 한계를 설명한다. 원주가 미산정의 라벨/이유를 숨기지 않는다. CSS/화면 구조는 불변이다.

선정/위험/주문/automatic performance/회계/readonly/auth가 새계획을 읽지 않는 AST 검사와 소스hash 불변을 확인했다. 동일 입력에서 연구계획을 보류한 대조와 계산한 대조의 자격·비표시 후보 내용이 동일하다. 주문/회계 전수검사는 반복하지 않았다. 운영자가 원주가→수정주가 정책을 선택하면 입력 가격 자체가 달라질 수 있으므로 이를 동일입력의 성과로 포장하지 않는다.

## 실제 검증

[최종 결과](artifacts/research-levels-20260916-01/final-candidate/validation-results.json): Python3.14.7 **19통과/0실패**(신규7·CR01010·기존KIS2), Node24 actual renderer **9통과/0실패**(신규3·원주가2·Yahoo4). 설치/실제 시장·모델 호출 없음. 새 합성 fixture를 생성하고 실행했다. Node는 실Chrome 시각수용이 아니다.

| 경계 | 실제 검사 |
|---|---|
| KR/US 생산→판단→불변 저장→원자 게시→조회 | P125/S100/T175, eligible 자격, unknown 유지, 출처/계획hash 및 재시도 동일 |
|100봉·정책 전환 캐시 | 동적17종목의100봉 중 마지막20만 P149.5/S140/T168.5 계산; 이전 원주가 캐시재사용0, 새 합성 시세17요청 |
| 안전 실패 | 원주가, 위조모드/본문/source/hash/기업행사검증 주장/요청시각누락, 혼합 basis, 명시 comparison_incompatible,19봉/미래/누락/중복 응답 거절 |
| 산식 | P=S·표시반올림붕괴 보류, 기존20/21창·배수·가격관계 검증 |
| 불변성 | 이전 unavailable 세대 그대로, 최초 기록/지연 바인딩/legacy 미소급·중단복구·재시도 불변 |
| readonly/auth | 무인증401, 인증조회 기존계획 반환, build/collect 금지 상태에서 GET, 두 DB bytes 불변 |
| 화면 | overview/list/detail 숫자·기준일·통화·연구표시/출처·한계, 원주가 unavailable 유지, Yahoo 기존표시 유지 |

초기 module-level TestCase import 때문에 기존 관련 클래스까지27검사가 탐색됐다.25통과/2실패는 (1) 기존 adjusted-null 기대 (2) 저장순서와 조회순서가 같다는 새 테스트 가정이었다. 전자는 새 계약의 숫자+비교근거+unknown 양성검증으로, 후자는 record_id별 대조로 수정했다. module import/명시 class로 범위를 좁혔다. 초기 renderer5통과/1실패는 Yahoo fixture 환경변수명 오타였고 올바른 PT_TERMINAL_FIXTURE로 새 fixture 재생성 후9통과했다. 초기 실패 출력과 최종 raw 로그는 보존했다. 기존 FastAPI/Starlette deprecation 경고도 로그에 남겼다.

## 고정 인계

- 출발149파일 전체가 배포 manifest `f7dd0121b0c03e84e7b6a98b6d3181cecc9da16722c8076ca848c0dc730d54c3`과 수정 전 일치했다.
- [후보](artifacts/research-levels-20260916-01/final-candidate/release.json): **154파일**, 변경12(수정7+추가5), 나머지142hash 동일. manifest `fa1a2009712085cfa9cea1304540c453645504545430c623e5b6e383dd6c7d72`, archive `5ae3e9c856f518bc2d44da73fa545fac286ec18a773b400adaa11ec2777905da`.
- [정확 변경 목록](RESEARCH_LEVELS_CHANGED_FILES.json), source/archive, 정·역패치 및 전체hash 복원 검증, 최종 로그, 합성fixture JSON/재생성기, [OPERATOR 명령](artifacts/research-levels-20260916-01/final-candidate/OPERATOR.md)을 제공한다. 운영 설정·DB·credentials/cache/state는 bundle에 없다.
- 정책 제안은 [policy-delta.json](artifacts/research-levels-20260916-01/final-candidate/policy-delta.json)의 **새 version + kis_adjusted_close 두 필드만**이다. 추가 comparison config가 필요하지 않다. 실제 파일에 적용하지 않았다. operator는 원래 정책 identity 대조→새 정책 선택→readDB set-policy 동기화→독립 QA/배포/제한회차를 맡는다.

PRD·AGENTS·README 및 [제품 계약](paper-trader/docs/kis-research-levels.md)을 현재 CR014에 맞췄다. 과거149 인계와 원래 unavailable 기록은 보존한다. Native 구현 완료는 실제 숫자 게시 또는 수익 성공의 완료가 아니다. release_ready=false.
