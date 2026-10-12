# F4 고정 후보 인계 — operator 전용 절차

Native 작업은 로컬 구현·합성 검증까지만 완료한다. 운영 UI 전환/제한 실행/예약 재개는 수행하지 않았다. 이전 F1~F3 51개 후보와 operator의 실제 Linux/브라우저 증거를 보존한다. 이 문서는 운영 권한을 새로 만들거나 배치 중지를 해제하지 않는다.

## 1. 독립 후보 확인

`M5_AUTONOMY_CHANGED_FILES.json`의 최초51개 baseline hash와 `M5-autonomy-fixed-candidate/source-manifest.json`/`source.tar.gz` hash를 검증한다. 변경 patch는 paper-trader root 상대경로다. 새 별도 릴리스 디렉터리를 쓰고 현재 서비스/원래 DB에 바로 덮어쓰지 않는다. 실행기·auth·CSS·paused jobs·기본 기사 정책이 unchanged 목록과 일치해야 한다.

운영 사전 백업은 operator가 수행한다. 분석/조회 DB를 각각 일관된 사본으로 보존하고 두 DB 동시 원자적 사본이라고 주장하지 않는다. 사용자/계좌/운영 원문은 Native에 보내지 않는다. 원래32GiB archive는 이전 F1 등록/readonly 페이지 계약 그대로다.

## 2. Ubuntu3.12 관련 검사

기존 허용 격리 runtime에서 후보 `paper-trader`를 작업 경로로 사용한다. 설치·실제 공급자 호출은 이 검사에 필요 없다.

```sh
PYTHONDONTWRITEBYTECODE=1 python -B -m unittest tests_terminal.test_autonomy tests_terminal.test_publication tests_terminal.test_boundaries tests_terminal.test_product tests_terminal.test_prices tests_terminal.test_events tests_terminal.test_acquisition -v
python -B -m tests_terminal.build_fixture /authorized/isolated/output/base-new
python -B -m tests_terminal.build_autonomy_fixture /authorized/isolated/output/auto-new
PT_TERMINAL_FIXTURE=/authorized/isolated/output/base-new PT_AUTONOMY_FIXTURE=/authorized/isolated/output/auto-new node --test tests_terminal/test_ui.mjs
EVIDENCE_CHROME=/already/permitted/browser PT_TERMINAL_FIXTURE=/authorized/isolated/output/base-new PT_AUTONOMY_FIXTURE=/authorized/isolated/output/auto-new node tests_terminal/browser.mjs /authorized/isolated/output/browser-new --autonomy-only
```

모든 출력 폴더는 새 이름이다. 대상 Python 계약66개(autonomy21+기존 영향45), Node26개다. 브라우저 좁은 검사는390/1440 각4개+오류0 확인으로9개다. 제품 HTML/CSS/JS와 실제 자동 cycle의 합성 조회 응답만 CDP로 연결한다. 최초21개 autonomy에는 커밋3지점 중단 subtest가 포함된다. worker 최종 기록은 영향64개 선행 통과 후 수정 부위21개/강화 경계1개 재검증이며 66개를 한 번에 돌렸다고 쓰지 않는다.

기존 실행기·archive·전체 native200% 검증은 코드가 바뀌지 않았다. 이 변경에서 그 큰 검사를 반복할 필요는 없다. worker 브라우저 제한을 우회하거나 설치하지 않았다. 실제 확대·레이아웃은 operator가 확인한다.

## 3. SDK·정책 확인

operator 인계에 따르면 별도 runtime `/service/services/paper_trader_releases/runtime-20260909-m5`에 exchange_calendars4.13.2가 설치되어 있다. 보고된 wheel SHA256은 `fc5a2ad0d61b5c3a6539a3061cd4cbb55c59f4a903455cec7926e4b798919996`다. Native가 이 환경이나 파일을 확인한 것은 아니다. `requirements-calendar.txt`는 선택 의존성 고정이며 worker 설치는 없었다.

```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=. python -B /handoff/artifacts/m5-autonomy/probe_calendar.py
```

probe는 설치된 SDK의 XKRX/NASDAQ→XNYS,2026-08-10~09-11 각24세션, KR08-17/US09-07 휴일, KR09-09 06:30UTC 종료를 검사한다. 가격/API/DB/서비스에는 접근하지 않는다. 실패하면 해당 가격 범주는 보류하고 버전·alias·시간대·범위의 실제 오류를 기록한다. 결과를 성공 receipt처럼 미리 채우지 않는다.

`configs/eod-research.example.json`을 검토한 설정으로 복사하고 `configs/daily-acquisition.example.json`의 실제 종목/시장/통화/exchangeName을 대조한다. 예제 두 종목/60분 유예/345600초 시효/20bps는 operator 연구 가정이다. 기본 `terminal-policy.json`은 여전히 기사 전용이며 자동으로 바뀌지 않았다. 계약이 없을 때 이를 건너뛰어 추천을 만들지 않는다. RSS 배열은 예제에서 비어 있으므로 실제 뉴스 수집원은 별도 명시한다.

새 DB에는 검토된 정책으로 명시적 `terminal.cli init`를 수행한다. 기존 새제품 DB에는 같은 명령이 F4 테이블만 추가하며 기존행/metadata를 덮지 않는다. 기존 활성 정책을 바꾸려면 최상위 version을 새로 부여하고 `terminal.cli set-policy`를 별도로 수행한다. 정책 hash와 매 회차 달력 evidence_hash는 다르다. GET이 달력을 생성하게 연결하지 않는다.

## 4. 제한 실제 cycle와 다음 회차 관측

운영 중지는 최종 통합 판단까지 유지한다. operator의 기존 승인 범위에서만 실행 참조/정책을 검토한 제한 cycle을 수행한다. Native는 이 절차를 실행하지 않았다. 실행 명령은 `python -m terminal.cli run cycle --input <reviewed-acquisition.json>` 하나다. 기존 supervisor/잠금/시간 제한/종료 확인을 사용한다. 실제입력에 `--isolated`를 쓰지 않는다. 별도 observe 예약은 필요 없으며 운영 수동 `verified:true` JSON은 거절된다.

읽기 전용으로 다음을 관측한다.

- actual run/stage ID와 수집·분석·게시 시각, 각 범주 게시/제외 이유. 유효한 **비어 있지 않은** 기사 게시를 확인한다. 추천0은 평가된 정상0인지 부족/차단인지 구분한다.
- 달력 requested/resolved ID, source/package/range/generated_at/sessions_hash/evidence_hash 및 안정 정책 hash. Yahoo provider_at/regularMarketTime/세션 metadata, calendar close, collected_at, 거래일, 제외된 미완료 봉과15:00/15:30 차이를 대조한다.
- 추천 게시 receipt와 불변 자동 판단 pub/record ID, entry_known_at<=decided_at, 고정 가격·통화·basis·cost. 첫 회차는 대기가 정상이며 0% 성공이 아니다.
- **이후 실제 완료 봉**의 원문 hash/마감이 판단 이후이고 관측 성과가 계산되는지 확인한다. 단일일 초기 성공으로 자동 성과 전체 운영 성공을 선언하지 않는다. 늦게 들어온 봉·정정·분할은 보류/이력 보존을 대조한다.
- 같은 입력 재실행에 중복 판단/성과 행 증가가 없는지, 실패 시 이전 유효 성과/범주 포인터가 남는지 확인한다. 장애 주입은 합성 환경만 사용한다.
- 회차별 조회 투영100/검토200/보류 backlog, analysis/read DB 행·바이트 증가, 실제 요청 수. 추가 모델 호출은 구현에 없다. 장기 디스크 증가/CPU와 응답성은 실제 관측값으로 남긴다.

UI root/Caddy upstream·인증 전환은 별도 운영 검증 후 operator가 수행한다. 구형14cron/Mac ops 복원은 하지 않는다. 충분한 회차 검증 뒤 필요한 일일 cycle 하나만 예약 검토한다(예:17:10KST, operator 결정). 보호성 감시는 이전 경계를 유지한다.

## 5. 취소·복구·rollback

추천/판단/성과 커밋 직후 중단 복구는 다음 cycle에 자동 수행한다. 게시 outbox의 수동 recover만으로 성과 복구 완료라고 쓰지 않는다. 장기간 backlog는 한 cycle에100개씩 처리되므로 처리되지 않은 수를 관측한다. lock 파일을 삭제해 우회하지 않는다.

후보 취소 시 예약을 계속 중지하고 이전 고정 릴리스와 DB 사본으로 되돌리는 것은 operator 책임이다. patch 검토 사본에는 `patch -E -p1 < rollback.diff`를 사용한다. `-E`는 추가 파일의 빈 잔여물을 제거한다. Native는 정방향/역방향 전체 hash와 bundle을 격리 사본으로 검증한다. 운영 데이터 삭제·VACUUM·기존 원장에 자동 판단 합산은 하지 않는다. 새 F4 이력은 보존한 별도 DB로 남긴다.
