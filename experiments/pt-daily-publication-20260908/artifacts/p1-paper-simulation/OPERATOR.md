# P1 고정 인계 — 합성 격리 검증만

같은 캠페인의 `final-candidate/source/`, source-manifest.json, patch.diff/rollback.diff, source.tar.gz와 P1_CHANGED_FILES.json을 비교한다. 기준은 P0 완료 후70개 소스다. P0 PRD·원래 요구 및 M5 고정본을 삭제/덮어쓰지 않았다. 서비스/예약/계정/운영 DB/실제 시세/모델에 접근하거나 새 P1을 운영 cycle에 연결하지 않는다.

## 최소 실행

paper-trader root, 이미 허용된 Python3.12/Node 환경에서 실행한다. 새 의존성 설치 없음. 임시/fixture 쓰기는 campaign 안에만 생성된다. 각 fixture 폴더는 새 이름을 사용한다.

```sh
PYTHONDONTWRITEBYTECODE=1 python -B -m unittest tests_terminal.test_paper_simulation -v
PYTHONDONTWRITEBYTECODE=1 python -B -m tests_terminal.build_paper_simulation_fixture ../artifacts/p1-paper-simulation/operator-fresh
PT_PAPER_SIMULATION_FIXTURE=../artifacts/p1-paper-simulation/operator-fresh node --test tests_terminal/test_paper_simulation_ui.mjs
```

관련 기존 경계까지 확인할 필요가 있으면:

```sh
PYTHONDONTWRITEBYTECODE=1 python -B -m unittest tests_terminal.test_paper_simulation tests_terminal.test_publication tests_terminal.test_autonomy tests_terminal.test_provider_throttle tests_terminal.test_product.Product.test_http_auth_assets_root_path_and_pure_get tests_terminal.test_boundaries.Boundaries.test_dependency_direction_and_query_select_boundary -v
```

24 P1 / 영향 전체72 / renderer7이다. 실제 생성한 선언·command 목록은 fixture 폴더에 남는다. 해당 root에 대한 명시 CLI 재처리는 README/docs에 있고 같은 command_id로 재실행해도 최신 outbox를 재사용한다. 새로운 모의 계정/운영 입력을 생성해 실행하는 절차가 아니다.

기존 허용 브라우저에서 필요하면 `rendered/full.html`, `partial.html`, `blocked.html`, `gaps.html`, `hold.html`을 오프라인으로 연다. 기존 tokens.css가 포함된 실제 renderer 결과다. 390px·1280×800·1440×900·1920×1080/확대에서 본문·표 내부 스크롤·키보드 details를 확인할 수 있다. worker는 actual Chrome을 실행/설치/우회하지 않았다. 화면 기하 확인은 Node 문자열 검사의 통과 수에 포함하지 않는다.

## 적용 경계·복구

지금 전달은 코드/합성 검증 후보이며 운영 변경 지시가 아니다. P1 모듈은 원래 cycle·예약 registry에 연결되지 않는다. 기존 운영 활성 여부와 보호성 감시는 보존한다. 운영 적용이 별도 선정되면 operator가 기준 hash/백업·인증/조회 주소·배포 경계를 확인해야 한다. 이 worker는 수행하지 않았다.

새 분석 schema는 paper_simulations/events/outbox 세 테이블 추가뿐이다. 조회는 기존 performance 테이블의 `paper-simulation:<evaluation_id>` namespace다. 원래 automatic-eod와 실제 archive 이력은 재분류하지 않는다. `service.initialize` 또는 명시 init만 DDL을 수행하며 GET은 하지 않는다.

합성 중단 복구는 원래 command_id와 동일 payload를 명시적으로 다시 처리한다. 이미 커밋한 intent/fill/비용은 재생성하지 않고 최신 outbox를 게시한다. 새로운 command_id로 같은 주문을 재생성하는 것은 복구가 아니다. 동일 ID 내용 충돌/낮은 revision 게시를 거절한다.

rollback patch는 소스만 시작70개로 되돌리는 검토 자료다. DB/원장/실제 기록을 삭제하지 않는다. 추가된 P1 테이블은 이전 소스가 사용하지 않아도 유지한다. 조회 DB에 남은 P1 문서를 구형 UI로 운영 표시하는 것은 별도 전환 검토가 필요하며 자동 삭제/자동 서비스 restart를 제공하지 않는다. 실제 서비스 rollback이나 운영 예약 수정은 이 Goal에서 수행하지 않는다.

## 범위 밖

P2 평가 기간·표본·벤치마크/비용의 실제 적합성·관리 시간, P3 계정/실주문 권한·브로커·운용 한도, 가격429 해제 확인·이슈 전체 만료 배너·외부 auth500은 별도다. 합성 손익85 또는 4.25%가 투자 수익성을 입증하지 않는다.
