# 구현 검토 — 2026-09-08 · 후속 검토 반영

승인: owner_chatgpt_20260908_implement_event_flow, GOAL_BRIEF.md. 작업 호스트 Mac.ivarhem, 계정 ivarhem, 승인된 event-flow-20260908 작업공간. Node v24.15.0 내장 기능만 사용. 추가 worker, 패키지 다운로드, 게시, 연락, 지출, 거래, 반복 서비스 설치 또는 Polestar 컨트롤러 변경은 수행하지 않았다.

후속 검토 event_flow_review_20260908_01도 같은 Goal에서 처리했다. 날짜 정렬, 두 게시자의 날짜 근거, Oracle 부지 범위 정정을 완료하고 향후 연계 전제를 문서화했다. 브라우저 QA는 재실행하지 않았다.

## 제공한 동작

| 완료조건 | 구현 및 확인 |
|---|---|
| 실제 사건 흐름 | 공개 표본 2개 흐름, 6개 사건, 8개 출처, 4개 직접 참조. 공급 자료와 4개 공개 원문 대조 |
| 모바일 타임라인 | 세로 사건 목록, 선택 컨트롤, 별도 날짜 기준, 근거 펼치기, 원문 및 앞뒤 사건 링크. 390px/desktop CSS 구현 |
| 관계와 불확실성 | 직접 참조/귀속된 해석/동시발생/시간적 선후 라벨과 선 스타일. 실제 표본에는 직접 참조만 존재. 다른 유형은 합성 테스트 |
| 배경 읽기 | 같은 검토 사실로 작성한 2개 배경 설명과 사건별 출처. 브라우저 번들 DOM 계약 테스트로 화면 이동 확인 |
| 변경 표시 | 초기/추가/정정/무변경, 실제 수용 시각, 검토일과 마지막 사건일 구분. 신규 과거 사건 추가와 재실행 테스트 |
| 실제 import | seed initial → reviewed-update updated → scope-correction updated → 동일 replay unchanged 실행. 현재 edge/event/flow revision은 2/3/3. 새 사건 추가 없음 |
| 무결성·원자성 | 스키마·날짜·출처·관계·revision 검사, wx lock, fsync + rename, 전체 이전 스냅샷 및 changelog 보존 |
| 실패 보존 | 고의 잘못된 evidence ID를 실제 CLI 경로와 같은 import 함수로 거부. 실패·후속 replay 후 accepted.json 바이트 불변 및 실패 영수증 확인 |
| 시세 | unavailable/null만 허용. 시세·수익률·인과 가격 영향 생성 없음 |
| 오프라인 빌드 | app/dist/index.html, 외부 fetch/폰트/CDN 없음. 정확한 번들 스크립트의 Node DOM 실행, 반복 build 바이트 일치 확인 |
| 의미 있는 테스트 | 집중 7 pass / 0 fail, 전체 59 pass / 0 fail. 실제 브라우저 기반 화면 검증은 아래 제한으로 미확인 |

## 후속 검토 수정과 검증

- compareEvents는 명시된 UTC instant 또는 날짜만 있는 자료의 UTC 날짜 표시 칸 위치, 정밀도(day 먼저), 안정 ID를 차례로 비교한다. 두 명시 시각의 시간대 경계 수정은 보존했고, day/minute 비교 순환을 없앴다. 혼합 3개 자료의 모든 순열, 8개 자료의 비교 쌍·추이성, 동일 instant/ID 동률, 기존 day-only 표본을 확인했다. 날짜 칸 위치는 화면 규칙일 뿐이며 사건 시각은 null이다.
- 관계 시간 검증은 compareEvents를 호출하지 않는다. 명시 시각은 실제 timestamp로 비교하며, 시각이 불명확한 같은 날짜의 temporal 선후는 거부한다. 원문 근거가 있는 같은 날짜 직접 참조는 배치 순서와 별개로 유지한다.
- explicit_event_date_in_two_company_sources는 실제 참조 출처 2개 이상과 서로 다른 게시자 이름을 요구한다. 유니코드·대소문자·공백 차이를 정규화한다. 하나의 출처, 같은 게시자의 다른 출처, 전각 이름 변형을 거부하고 기존 NVIDIA/Wistron 사례를 보존했다. 게시자의 별칭과 의미적 진실은 사람이 확인해야 한다.
- [OpenAI 공식 원문](https://openai.com/index/five-new-stargate-sites/)의 Oracle 개발 3곳 및 SoftBank·OpenAI 사업 2곳을 재확인했다. 연결 라벨·근거, 사건 한계, 배경 문단을 revision 정정했다. 기존 표제·2025-09-23 날짜·약 7GW 전체 계획 한계·출처 ID는 보존했다. 실제 수용은 2026-09-08T05:22:49.203Z이며 새로 발생한 사건으로 표시하지 않는다.
- 원본 seed·이전 패킷·기존 영수증·브라우저 실패 보고서 8개 파일과 이전 스냅샷 2개의 전체 객체 해시가 일치한다. app/qa/review-baseline.json 및 review-preservation.json에 보존 근거가 있다. 이전 accepted revision을 다시 쓰지 않았다.
- 검증 helper는 최신 accepted packet을 추출해 재입력하도록 수정했다. README 기본 replay는 scope-correction.json을 사용하며 초기 seed부터 재현하는 순서에 두 정정 패킷을 모두 남겼다.
- FUTURE_INTEGRATION.md에 사건 저장·시점별 가설·paper-trader 시뮬레이션·Polestar 평가 역할과 선행조건을 기록했다. 계약 검사·어댑터·거래·as-of API는 구현하거나 활성화하지 않았다.

## 실제 측정과 증거

- 집중 테스트: app/qa/review-focused-results.txt, 7개 통과, 493.684625ms. 전체: app/qa/test-results.txt, 59개 통과, runner 1,427.357625ms.
- 초기 구현 영수증(보존): seed 처리 62.860ms, 표제·배경 정정 62.880ms, 첫 동일 재실행 53.696ms.
- 이번 부지 범위 정정: updated 79.131ms, 동일 패킷 replay unchanged 56.450ms. scope-import-result.txt 및 scope-replay-result.txt와 실제 영수증으로 확인.
- 최종 실패 보존·정상 현재 packet replay·2회 build 검증 묶음: 189.646ms. app/qa/import-build-verification.json. 거부와 replay 모두 accepted.json 바이트 불변.
- 단일 HTML: 83,660 bytes. 검증 당시 SHA-256 8147b7f4b053b7e1e289eae4cc5cefd7f1c4642c69030596bca3ad893ff3fc77.
- 위 시간은 해당 로컬 실행의 경과 시간이며 일반 성능 보장 또는 사람 검토 시간 측정이 아니다. 전체 구현 노동시간, 모델/API 실제 원가, 전력·호스팅 비용은 측정하지 않았다.
- 원본 packet/event 날짜를 수용 시각으로 바꾸지 않았다. 이전 snapshot과 revision 사유는 accepted.json에 남아 있다.

## 확인하지 못한 것

Google Chrome 152.0.7977.82 실행파일은 확인했지만 이 격리 환경에서 headless 실행이 SIGABRT / exit 134로 즉시 끝났다. app/qa/browser-report.json은 not_verified이며 screenshots는 없다. 따라서 390px 실렌더링, 첫 화면의 실제 배치, 데스크톱 픽셀, 브라우저 키보드 조작, 스크린리더를 검증했다고 주장하지 않는다. Node DOM 하네스는 실제 export JavaScript의 동작·문구·링크·포커스 의도를 검증하며 레이아웃 엔진을 대체하지 않는다. README의 npm run qa와 수동 검토 절차를 Chrome 실행 가능한 환경에 제공했다.

후속 검토에서는 사용자의 지시대로 브라우저 실행을 시도하지 않았으며 실패 보고서의 SHA-256 4e8ebf3a80713d97b17a1b66abfa15bc34593a44e5cf59ee5b500556fe5b0811도 보존했다. 향후 별도 환경 검토 명령은 현재 시각 검증이 완료됐다는 의미가 아니다.

공개 배포, 예약 수집, 장기 평가, 실제 2주 반복 사용, 수요, 유료 전환, 매출·수익은 수행/확인하지 않았다. 출처 재사용 및 자동 수집 권리는 review_required, 시세 제공 권리는 미확보다. 입력 검증은 사실 또는 검토자 신원을 자동 인증하지 않는다. 실제 운영에는 원문 검토·권리 확인·정정 책임·보관 정책이 필요하다.

paper-trader 입력 계약은 이번에 열람하지 않았고 연계·모의거래·실계좌 연결도 없다. 시스템의 2026년 9월 과거 자료 검토는 2025년 당시 인지·가설의 근거가 아니다. 사건/게시/최초관찰/수용/가설 시점 분리, append-only 버전, 미래 정보 유입 방지, 가격과 수수료·슬리피지 가정, 기준선·하방·표본 수·분리 평가 기간을 확인하기 전에는 그러한 결과를 주장할 수 없다.

구현과 로컬 검증을 제공한 상태이며, 위 브라우저 환경 제한과 운영 미검증을 별도로 기록한다. 경제적 자유 또는 경제적 성공을 달성했다는 결과가 아니다.
