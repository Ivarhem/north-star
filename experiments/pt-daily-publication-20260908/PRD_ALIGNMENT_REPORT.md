# P0 PRD v0.1 기준선 정렬

현재 실행 범위는 [GOAL_BRIEF.md](GOAL_BRIEF.md)와 [PRD_BASELINE_20260909.md](PRD_BASELINE_20260909.md)의 P0다. 제품 정본은 [paper-trader/docs/PRD.md](paper-trader/docs/PRD.md)로 작성했다. 과거 WHOLE/M5 연속 구현을 재개하지 않았다. 같은 Native Goal의 문서 작업이며 제품 전체 완료·실거래 가능·수익성 입증을 선언하지 않는다.

## 변경 목록

| 파일 | 변경 |
|---|---|
| [docs/PRD.md](paper-trader/docs/PRD.md) | v0.1 정본 추가. 승인된 목적·성공 지표·10개 ID와 수용 기준·P0–P3·미정 조건·변경 규칙 보존. 요구별 현재 모듈/검사/구현/관측/간격, P1 최소 명세·변경 기록 추가 |
| [AGENTS.md](paper-trader/AGENTS.md) | PRD와 요구/모듈 지도 우선 참조, 요구 ID·완료 조건별 변경 규칙, 배치/거래·관측/체결 구분 추가. 원래 Safety/Routing/Gates는 보존 |
| [README.md](paper-trader/README.md) | 현재 P0·PRD 안내를 첫머리에 배치. 역사적 후보 상태와 operator의 시점 있는 UI/일일 cycle 관측을 구분. 현재 문서 작업에서 실행 예제를 실행하지 않음을 명시 |
| 본 보고서 및 [checks.json](artifacts/prd-alignment/checks.json) | 요구10개 매핑·참조·문서 전용 diff/hash 검증 결과 |
| [before.json](artifacts/prd-alignment/before.json), status.json | 직전 고정69개·보호 문서 hash 기록, P0 작업/완료 상태. 이전 WHOLE_REFACTOR_PROGRESS.json은 변경하지 않음 |

## 좁은 확인과 결론

기존 안내/모듈 지도·M5 보고서·고정 후보/검사 기록을 우선 읽고 모호한 책임만 소스로 확인했다. `execution.supervise`는 중지 정책·프로세스 잠금·timeout·자식 종료를 처리한다. 거래 주문을 보내지 않는다. `paper_store.initialize`의 저장 대상은 판단·가격·정정·관측 결과이고, `auto_performance.calculate`/`performance.evaluate`는 가정 진입가격 대비 후속 가격 변화와 비용을 계산한다. 주문 수량·현금·포지션·체결/부분체결 원장은 없다. `qualification.evaluate`의 분석 위험/자료 품질 검사를 포트폴리오 한도 검사로 확대 해석하지 않았다.

따라서 PT-004/005/006/007은 지원 경로 일부와 미구현 부분을 명확히 나눴다. P1은 한 통화·한 종목의 paper 전용 위험→의도→체결→현금/포지션→평가 경로다. 기존 batch 실행기, 기사/시세 수집, 전략, 조직, 전체 UI를 다시 설계하지 않는다. 새 모듈 경로는 PRD에서 ‘예정’으로 표시했고 파일을 만들지 않았다. 현금·노출·손실 한도/비용·체결 가정·기간/비교 기준은 합성 평가 선언에 먼저 고정해야 하며 사용자 실제 운용 승인으로 간주하지 않는다.

## 검증 방법과 상태

[checks.json](artifacts/prd-alignment/checks.json)의 `phase=prd_alignment_complete`가 P0 판정이다. status.json은 상태 전달 계약에 따라 `phase=implementation_complete`로 종료하며 summary에 P0 문서 기준선 완료임을 명시한다. Native Goal도 P0 수용 기준에 대해서만 complete로 닫는다.

검증은 문서 파싱/파일 존재·링크·검사명/원본 요구표 비교와 hash 범위 확인뿐이다. 새 테스트 프레임워크나 런타임 검사·전체 회귀·브라우저·프로세스·네트워크/운영 명령을 실행하지 않았다. 점검 JSON에는 요구10개 각각의 모듈/검사/현재 상태/간격과 변경 파일 before/after hash가 있다. 기준69개 중 제품 안내2개 수정, PRD 문서1개 추가만 허용한다. 모든 기존 런타임·설정·테스트 및 직전 고정 후보/보호 보고서의 hash를 대조한다. 기준 요구표와 변경 규칙을 결과에 맞춰 약화하지 않는다.

실제 점검 결과: 요구10개/매핑10행과 원본 수용 기준·변경 규칙 일치, 문서 링크85개 존재 확인, 인용된 Python 검사명 존재 확인을 통과했다. 기존69개 중 안내2개를 제외한67개 hash는 불변이며 PRD1개만 추가됐다. 직전 고정69개 사본과 보호한 입력/보고서/WHOLE 진행기록도 불변이다. P1 신규 예정 모듈4개는 생성되지 않았다. 런타임·브라우저·회귀 실행은 0회다.

검토자는 PRD 4절(요구), 5절(실제 연결), 9절(P1)을 입력 기준선과 비교하고 checks.json의 `acceptance`, `requirements`, `document_links`, `source_changes`, `protected_evidence_unchanged`를 확인하면 된다. P0 검토를 위해 README의 M5 실행 예제나 운영 명령을 실행할 필요는 없다. 문서 정렬을 되돌릴 필요가 있으면 직전 고정69개의 AGENTS/README와 신규 PRD 변경만 비교한다. 런타임/운영 rollback이나 과거 증거 삭제는 P0 범위가 아니다.

## 이전 검증·운영·성과의 구분

- 직전 M5 로컬 완료는 2026-09-09 19:33 KST, Python50/renderer Node7·forward/rollback 검증으로 기록됐다. P0에서 다시 실행한 검사가 아니다.
- operator 인계는 18:03 KST UI 전환, 18:04 뉴스300/기업연결8/가격429 1회 뒤11개 요청 중지/partial·잠금 해제, 매일17:10 KST cycle 활성이다. 다음9/10 예약은 예정이며 worker가 새 실행을 관측한 것이 아니다.
- 실제 시세 제한 해제·새 모의성과 입력 검증·기사 묶음 만료 배너·기존 인증500은 남아 있다. 해당 PT 요구 ID에만 연결했고 원격 자료 조회·TTL 변경·재수집·수정·강제 실행을 하지 않았다.
- 실제 실현/미실현 손익·자본 기준 성과·최대 낙폭·관리 시간·지속 수익성은 미검증이다. 합성 4.8%나 배치 생존/게시 수를 수익 성공으로 쓰지 않았다.

P0의 결과는 PRD 기준선과 다음 범위 확정이다. P1 구현·P2 반복 모의 평가·P3 별도 권한의 제한 실거래는 완료되지 않았다.
