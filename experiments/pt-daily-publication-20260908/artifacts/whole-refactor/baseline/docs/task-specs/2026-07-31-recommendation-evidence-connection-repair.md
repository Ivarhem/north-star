# 추천 evidence 연결 복구

Status: Complete

## 목표

추천 원본에 존재하는 수급·국면·상세 사유를 compact API와 UI까지
보존하고, Fund·위원회의 권한을 오해시키지 않는 문구로 표시한다.

## 수용 기준

- [x] compact 추천에 국면, 수급/KIS, 상세 추천 사유가 보존된다.
- [x] Fund 수는 추천 주체가 아니라 보조 후보 근거로 표현된다.
- [x] 위원회 결과가 없으면 `위원회 미평가`로 표시된다.
- [x] research-watch는 계속 매수·추천 권한이 없다.
- [x] 단위·UI 계약·구문 검사와 운영 응답 검증을 통과한다.

## 안전·배포·롤백

- 실주문·브로커 주문 API·게이트·추천 점수는 변경하지 않는다.
- 기존 운영 파일을 백업하고 관련 파일만 배포한다.
- 검사 실패 시 백업을 복원하고 서비스를 재시작한다.

## 평가

- 변경: API가 공용 bounded compact 계약을 사용하도록 연결하고 상세 사유,
  국면, 화이트리스트 KIS/수급 필드를 보존했다. Fund 문구는 보조 근거로
  낮추고 위원회 미평가 상태 및 HTML escaping을 추가했다.
- 검증: 로컬 unittest 5건, watch visibility 4건, UI 계약, JS/Python
  구문, 주문 경계, diff 검사를 통과했다.
- 운영: 15/15 행에서 상세 사유·국면·수급을 확인했고 15/15 모두
  `watch`, `trade_eligible=false`, `visibility_authority=none`이다.
  KIS compact 민감 키 검출은 0건이고 응답은 full watch payload의
  15.4%다.
- 배포: `paper-trader.service` 재시작 후 `/health` 200, 서비스 active.
  캐시 토큰은 `20260731evidenceConnection1`.
- 롤백: `backups/codex-recommendation-evidence-20260731`.
- 수용 결과: PASS (5/5).
