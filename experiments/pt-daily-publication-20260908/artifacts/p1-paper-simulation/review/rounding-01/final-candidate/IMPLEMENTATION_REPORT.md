# P1 반올림 계약 보완 — 최신 검토

2026-09-09 사용자 `pt_investment_agent_p1_rounding_20260909_01` 범위만 완료했다. 런타임 변경은 paper_risk/paper_execution 두 순수 모듈이며 저장·회계·조회·UI·automatic-eod·운영 설정은 변경하지 않았다. 위험/수량 판단 전에 저장 단가·수수료를 six_decimals_half_up으로 확정하여 동일 금액을 사용한다. 새 회계 정책/반올림 회피/과거 기록 변경은 없다.

원래 독립 재현: 현금1.000004에 3주×0.333335=1.000005로 현금 초과. 수정 후2주, 비용0, 원가0.666670, 현금0.333334이며 순수 회계 assertion이 없다. 실제 합성 서비스에서도 소수 경계 입력의 주문→부분체결→현금/잔량 취소→재조회·재처리가 통과했다. 이 재현은 운영 DB 손상 증거가 아니다.

검증: 기존 P1 24+신규7=31통과, 독립 회계13대조 불일치0, 새 fixture 실제 renderer7통과. 원래72관련검사·renderer7·operator 검증은 보존했고 이번에 전체 반복하지 않았다. 수정 전 실패 로그도 보존했다. 0으로 반올림되는 가격, 비용 half-up 경계/매수·매도/슬리피지, 현금·예약·노출과 안전한 잔량 취소를 확인했다.

최신 후보 `artifacts/p1-paper-simulation/review/rounding-01/final-candidate`: 82개, 이전81개에서 6개 변경(런타임2/신규검사1/문서3). Manifest `e0113e991546648e3d4d6c0388cb4b0a38a8710e9792b3236bc951df1ba2ed4c`. 이전81개 및 원래70개 기준 patch/rollback, 번들/전체source hash 검증 통과. 이전 고정본은 불변이다. [좁은 인계](artifacts/p1-paper-simulation/review/rounding-01/OPERATOR.md), [검사](artifacts/p1-paper-simulation/review/rounding-01/validation-results.json)를 따른다.

운영/서비스/예약/계좌/실주문/시장·모델 호출/메시지/P2/P3를 변경·실행하지 않았다. 새 후보 독립 환경 QA와 운영 반영은 operator 영역이며 합성 손익은 실제 수익이 아니다.

---

아래는 초기 P1 구현 당시의 보고서이며 당시81개 최종 후보·검사 관측은 역사적 증거로 보존한다. 최신 후보는 위 review다.

# P1 합성 모의 주문·체결·평가 구현

PRD v0.1 PT-004/005/006/007을 중심으로 S1–S6를 구현했다. P1-A/B/C를 같은 Goal에서 연속 진행했다. 실제 게시 확인과 원래 판단을 대조한 뒤 합성 paper 주문·부분체결·현금/포지션·비용 포함 평가로 연결한다. P0 증거와 원래 PT 요구/S1–S6 기준은 보존했다. P2/P3 또는 운영 활성화는 시작하지 않았다.

## 구현 경계

- `paper_risk`: 선언·회계 규칙·현금/예약/노출/수량/손실 한도 검증. 분석 자격을 자금 위험 통제로 대체하지 않는다.
- `paper_execution`: 이후 첫 완료 봉의 가정 체결, 가격 gap과 비용/예약 재검사, 거래량 비율·부분/미체결/unknown·잔량 처리. 실제 주문/브로커 없음.
- `paper_portfolio`: 비용 포함 이동평균 원가, Decimal 소수6자리 반올림, 실현/미실현·equity·순수익률·표본 최대 낙폭·비교. 입금은 손익에서 제외하고, 미정 수익률/낙폭은 null.
- `paper_order_store`: 기존 분석 DB의 별도3테이블에 상태·불변 명령·outbox. 기존 paper_store/automatic-eod/원본 테이블 의미는 유지한다.
- `paper_simulation`: 작은 명령 조합 경계. 저장된 게시/판단을 재검증하고 저장된 원자료·캘린더·가격 계약에서 체결/평가 근거를 읽는다. 이 추가 모듈은 service/domain에 전체 구현을 몰아넣지 않기 위한 PT-003/004 조정이다. 기존 domain primitive는 재사용하며 변경하지 않았다.
- `service.simulate_paper`, `cli paper-simulate --isolated`: 명시 합성 입력에만 연결한다. 기존 cycle과 예약 registry에는 연결하지 않았다. `publication.publish_document`는 P1 문서에만 단조 revision 검사를 추가하고, query/web은 기존 readonly 경로를 그대로 쓴다.
- `assets/paper-simulation.js`: 기존 성과 화면 안의 읽기 전용 패널. 가정 체결·현금·수량·비용·기준 시각·원래 근거·보류/이전 유효 결과를 보여준다. 새로운 화면/프레임워크/실행 버튼은 없다.

API 투영은 체결마다 전체 계약/원본을 복제하지 않고 출처 ID/hash와 필요한 수량·금액·시각을 반환한다. 전체 정책과 가격 근거는 분석측 불변 상태/기존 원자료에 보존한다. 평가당100주문/300명령/100평가시점/20입금 상한, 입력200KB, 기존 가격64봉·조회 최근100문서 상한을 적용한다. 실제 대량 장기 운영 성능을 보장하는 측정은 아니다.

## 실제 검증

1. 영향 검사72 통과: P1 고유24 + 기존 publication14/automatic EOD21/provider throttle11/HTTP1/의존 경계1. `affected-final.log`.
2. 마지막 조회 투영에서 반복 계약/원본을 줄인 후 P1 전체24를 다시 실행해 통과. `projection-final.log`. 위72와 중복이므로 고유96검사라고 집계하지 않는다.
3. 새 합성 생산→게시→주문→평가 fixture로 실제 renderer Node7 통과, HTML5개 생성. `node-fixed.log`, `ui-fixed/`. 실제 Chrome/모바일 geometry 검사와 동일하지 않다. worker 브라우저를 설치·우회하지 않았다.
4. 첫 검사에서 후보 records가 비어 있을 때 검사 자체의 배열 접근 오류1건이 있었다. excluded까지 포함해 실제 원본 위조 경로를 검사하도록 수정했고 원래 `first-tests.log`를 보존했다. 기존111의 알려진 bucket 실패와 다른 오류이며 이를 묶어 숨기지 않았다. 구형111/대규모 archive/전체 browser 회귀는 실행하지 않았다.

S1 실제 게시 근거→위험→의도→부분체결/잔량취소, S2 live/미정선언/hold/가격부족/429, S3 이전봉/미래수집/달력/위조/기준·분할 정정, S4 예약·gap·손실/수량·정지·과매도·무거래량/만료·전량청산, S5 세 커밋 중단/동시 재시도/역전 게시, S6 독립 회계·누락 평가·입금·조회/HTTP/CLI/UI를 명명된 테스트로 연결했다. 세부 목록은 validation-results.json에 있다.

독립 회계 결과: 초기2000, 매수10×100+비용2 후 현금998; 매도4×110−비용1 후 현금1437, 남은6주 원가601.2, 실현38.2. 가격108에서 미실현46.8, equity2085, 총손익85, 순수익률4.25%. 입금500 뒤 equity2585여도 총손익85로 유지한다. 중간 평가 시점 누락·만료 가격은 전체 낙폭/현재 자산을 정상0으로 만들지 않는다. 이는 **합성 검증값**이며 실제 운용 설정이나 투자 수익이 아니다.

## 체크포인트·변경·검토

`P1_IMPLEMENTATION_PROGRESS.json`의 P1-A/B/C와 `artifacts/p1-paper-simulation/*-checkpoint.json`을 따른다. 시작70개 소스를 baseline에 보존했고 P0 PRD hash는 GOAL_BRIEF의 `5b5a123e792cd5ba77dcc1a6dcdd9140fbce1528193e58a9ac532f6d713f5ce0`과 일치했다. `P1_CHANGED_FILES.json`, `final-candidate/source-manifest.json`, source/, patch/rollback, 검증 결과를 고정한다. 이전69개 후보·P0 문서 검사·WHOLE 진행기록은 그대로 둔다.

실행/데이터 계약은 `paper-trader/docs/paper-simulation.md`, PRD 현재 지도는 `paper-trader/docs/PRD.md`, 재현과 이관/되돌리기는 `artifacts/p1-paper-simulation/OPERATOR.md`에 있다. 새 테이블 초기화는 명시적 init이며 기존 데이터의 대량 이관/삭제가 아니다. 전체 평가 선언을 바꾸거나 기존 관측 데이터를 체결 원장으로 재포장하지 않는다.

## 실제 한계와 다음 경계

로컬 Python3.14.7/Node24.15.0에서 합성 검증했다. 최종 P1의 Ubuntu3.12 독립 검증·실제 브라우저·배포/운영·정기 모의 운용은 worker가 수행하지 않았다. 기존 일일17:10/UI 활성과 9/9 18:04 뉴스/429 부분 회차는 앞선 operator 전달 증거다. 이번 P1 성공으로 갱신하거나 현재 운영 설정을 바꾸지 않았다. 실제 시세 제한·기사 묶음 만료 배너·외부 인증500도 P1에서 수정하지 않았다.

가정 체결 모델은 실제 유동성/호가/시장 충격을 보증하지 않는다. 비용·슬리피지·한도는 명시 합성값, 순수익률/낙폭은 외부 입금이 있으면 별도 현금흐름 평가법이 없어 미판정이다. 최대 낙폭은 선언한 표본에 한정하며 장중 연속 낙폭이 아니다. 영향 있는 가격 정정은 기존 현금/체결을 자동 재작성하지 않고 보류한다. 장기 평가·사용자 관리 시간·지속 수익성·실거래는 미검증이다.

P1 로컬 코드·검사·고정 인계 수용 기준을 완료한 뒤 같은 Native Goal을 닫는다. P2 반복 모의 평가와 P3 구체 권한의 실거래는 자동으로 착수하지 않는다.
