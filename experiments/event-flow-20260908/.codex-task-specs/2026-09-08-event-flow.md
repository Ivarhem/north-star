# 승인된 Event Flow 구현

근거: GOAL_BRIEF.md, owner_chatgpt_20260908_implement_event_flow. 승인된 작업공간만 수정하며 단일 작성자로 구현한다.

## 완료조건
- 제공된 공개 표본 2개 흐름을 한국어 모바일 타임라인·연결 근거·배경 읽기로 제공.
- 계획/발표/발생일, 검토일/수집일, 직접 참조/해석/동시발생, 미확보 시세를 구분.
- Node 24 내장 기능만 사용. 검증된 패킷의 원자적 반영, 이전 스냅샷, 수정 이력, 재실행 무변경, 실패 영수증.
- 오프라인 단일 HTML 재현 빌드. 데이터 무결성·정정·시간·XSS·실패 보존 테스트 및 가능한 실제 브라우저 390px/데스크톱 검증.
- README 및 IMPLEMENTATION_REVIEW에 실제 명령/측정/한계 기록. status.json 및 native Goal 완료 처리.

## 구현 결정과 경계
전체 스냅샷 패킷으로 import하며 기존 ID 삭제는 거부하고 revision과 correction_note를 요구한다. accepted.json 한 파일에 현재·이전 데이터·변경 기록을 담아 동일 파일시스템 rename으로 교체한다. 별도 영수증은 시도 기록이며 정본은 accepted.json이다. 충돌 import는 잠금으로 거부한다. 자동 스케줄러는 선택 기능이므로 설치하거나 구현하지 않는다.

## 복구 및 평가
실패 시 accepted.json 유지. 정상 정정은 revision을 올린 패킷으로 반영. 사고 복구는 CLI를 중단한 상태에서 accepted.json 전체 백업을 복원하고 다시 build한다. app/data만 제품 데이터이며 Polestar 상태를 읽거나 쓰지 않는다. 실시간 수집·공개 운영·권리·수요·수익·2주 반복사용은 미검증으로 남긴다.

## 구현 평가
코드·단일 HTML·README·IMPLEMENTATION_REVIEW 제공. 51개 Node 테스트 통과, 실제 초기 수용·후속 정정·무변경 replay·실패 보존·재현 build 완료. Chrome이 격리 환경에서 SIGABRT로 종료되어 실제 390px/desktop 렌더링·브라우저 키보드 확인은 미확인이다. 이 환경 제한은 browser-report.json과 검토 문서에 명시하고 재검증 명령을 제공했다. 자동 수집·운영·경제적 성과는 실행하거나 검증하지 않았다.

## 후속 검토 event_flow_review_20260908_01
같은 Goal과 승인 범위에서 혼합 day/minute 전체 표시 순서, 두 기업 날짜 근거의 실제 출처·게시자 수를 검증한다. 명시 시각은 UTC instant로 정렬하고 day 자료는 날짜의 UTC 표시 칸 시작에 배치한다. 이는 화면 배치용 수치일 뿐 사건 시각으로 저장하거나 관계 증거에 사용하지 않는다. 동률은 정밀도(day 먼저), 안정 ID로 해소한다. 관계 검증은 별도로 유지한다.

현재 수용 packet을 바탕으로 Oracle 3곳 / SoftBank·OpenAI 2곳 범위를 revision 정정한다. updated→unchanged와 이전 snapshot/receipt 보존, 실패 보존, 집중·전체 Node 테스트와 재현 build를 완료한다. 브라우저 QA는 재실행하지 않는다. paper-trader는 향후 역할·시점·as-of·검증 전제만 문서로 남기며 계약 파일 접근·연결·거래 구현은 하지 않는다.

후속 결과: 집중 7개·전체 59개 통과. 실제 scope-correction updated/unchanged, 이전 snapshot 2개 및 기존 영수증·원본·브라우저 보고서 보존 확인. 오류 입력 거부 후 accepted 바이트 불변 및 83,660-byte 재현 빌드 확인. 향후 연계 노트 제공. UI 실렌더링·운영·거래 연계·경제적 성과는 미검증 상태를 유지한다.
