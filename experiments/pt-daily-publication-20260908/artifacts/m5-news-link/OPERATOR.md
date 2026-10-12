# 뉴스 연결 후보 인계

Native는 로컬 제품 코드/합성 검증만 완료한다. F4 고정60개, 기존 QA/배포 기록과 browser29/30 실패 관측을 보존한다. 운영 UI 전환·실제 공급자/DB·제한 실행·예약 재개는 수행하지 않았다. 기존 일일 배치 중지 상태를 유지한다.

## 고정 후보 및 적용

`M5_NEWS_LINK_CHANGED_FILES.json`의 before는 F4 고정60개다. `M5-news-fixed-candidate/source-manifest.json`, source.tar.gz, patch.diff, rollback.diff를 검증한다. 새 별도 릴리스 사본에서 검토하고 운영 소스에 직접 patch하지 않는다. DB/계좌/비밀 자료는 bundle에 포함하지 않는다.

실행기·paused jobs·기본 정책·calendar/가격 어댑터·auth·웹 서버·archive 저장·CSS 토큰은 unchanged hash로 확인한다. 수정한 AGENTS는 현재 module routing과 실제 독립 검사 의미를 안내하며 새 주문/운영/승인 권한을 부여하지 않는다.

## 필요한 독립 검사

후보 paper-trader 경로, 기존 허용 Python3.12/Node 환경에서 아래 명령을 실행한다. 모든 출력 폴더는 새 이름을 쓴다. 설치나 외부 API 요청은 없다.

```sh
PYTHONDONTWRITEBYTECODE=1 python -B -m unittest tests_terminal.test_news_link tests_terminal.test_autonomy tests_terminal.test_publication tests_terminal.test_prices tests_terminal.test_events tests_terminal.test_acquisition tests_terminal.test_boundaries tests_terminal.test_product -v
python -B -m tests_terminal.build_fixture /authorized/output/base-new
python -B -m tests_terminal.build_autonomy_fixture /authorized/output/auto-new
python -B -m tests_terminal.build_news_fixture /authorized/output/news-new
PT_TERMINAL_FIXTURE=/authorized/output/base-new PT_AUTONOMY_FIXTURE=/authorized/output/auto-new PT_NEWS_FIXTURE=/authorized/output/news-new node --test tests_terminal/test_ui.mjs
EVIDENCE_CHROME=/already/permitted/browser PT_TERMINAL_FIXTURE=/authorized/output/base-new PT_NEWS_FIXTURE=/authorized/output/news-new node tests_terminal/browser.mjs /authorized/output/browser-new --news-only
```

현재 관련 Python 계약79개, Node31개다. worker는 영향78개 통과 뒤 마지막 게시시각/조회 경계36개를 다시 검증했다(중복을 더해114개라고 집계하지 않는다). 새로운 news 검사13개에 의미 있는 실제 RSS/HTTP·게시 구간/메타데이터 사례가 있다. 기존111개 구형 bucket 실패는 다른 역사적 suite이며 이번 실패를 그것으로 분류하지 않는다.

`--news-only`는390/1440에서 회사명 근거·추천 왕복/목록 scope+search 보존,다대다/선행 가격,모호한 시장,archive 페이지·간격·복귀를 검사하고 runtime 오류0을 확인하는9개다. archive 복귀는 숨겨진 로그인 h1이 아닌 `#screen h1`, URL `#performance`, 실제 API 요청을 함께 확인한다. 첫 페이지의 두 링크 간격도 geometry로 확인한다. 같은 제품 HTML/CSS/JS를 CDP 합성 API와 연결한다. 기존 보고서 통과 숫자는 수정하지 않는다. worker의 browser 제한을 우회하거나 다른 브라우저를 설치하지 않았다.

## 실제 설정과 제한 실행

`configs/news-watch.example.json`을 검토한 정책의 `news_entities`로 넣고 최상위 정책 version을 갱신한다. 명시적 set-policy를 통해 활성 정책 hash를 갱신한다. 기본 정책을 Native가 바꾸지 않았다. 이름/별칭은 실제 기업 구성 데이터이며 계좌나 보유종목에서 읽지 않는다.

`configs/news-acquisition.example.json`의3개 broad RSS URL은 `.invalid` 자리표시자다. 기존 허용 실제 URL로 교체한다. 예제는 삼성전자/엔비디아의 가격 관찰 목록과 이름 규칙을 제공하며 실제 RSS에 이름이 없으면 링크가 없는 것이 정상이다. 동명이인/시장 모호함은 미확정이고 기사당 최대100개 구절을 확인한다. 광범위한 경제 기사를 특정 종목에 강제로 붙이지 않는다.

F4의 EOD/달력/모의 정책은 [news-links.md](../../paper-trader/docs/news-links.md)와 [eod-research.md](../../paper-trader/docs/eod-research.md)를 따른다. 실제 exchange_calendars4.13.2 및 가격 공급자 검증은 앞선 SDK probe/operator 절차 그대로다. 이번 worker가 실제 SDK·RSS·시세를 실행한 것은 아니다.

operator가 각 DB의 일관된 사본을 보존한 후 후보의 명시적 init으로 `auto_paper_price_revisions`, `auto_paper_adjustments`와 인덱스를 추가한다. 기존 row를 삭제하거나 원래 원장/계좌를 수정하지 않는다. 원래60개 후보의 receipt에 평가 시각만 있으면 이를 신규 실제 게시 시각으로 backfill하지 않는다. 기존 자동 판단/성과 이력도 소급 수정하지 않는다.

독립 QA 뒤 operator의 기존 승인 범위에서 제한 cycle을 수행하고 다음을 읽기 전용으로 확인한다.

- 원문 기업 이름/구절·raw hash·발행/수집·mapping hash가 실제 RSS→record→API에 유지되는지. 기사→추천/급등주와 반대 방향,모호함/오래된 기사 표시가 정확한지.
- 기사 이전 일봉이 선행 배경으로 나오며 session_close_at/원래 봉 provider_at/collected_at이 다른지. 같은 회사 언급을 기사 영향으로 표시하지 않는지.
- receipt.evaluated_at,stored_at(준비),committed_at(커밋 후 관측),commit_observation과 모의 decided_at. 원자적 공개 이후의 봉만 후속 성과인지. 실제 장애를 주입하지 않고 합성 실패 검사로 확인한다.
- 같은 가격의 raw 정정이 별도 기록되고 가격 기준에 영향을 주는 분할은 보류되는지. 무관한 hash 변화는 성과를 지우지 않는지. 최초 원문과 last-valid가 남는지.
- 유효한 비어 있지 않은 기사,정당한 추천/급등주 또는 명확한 보류,첫 판단과 이후 실제 완료 관측의 성과,추가 요청/저장 증가를 구분한다.

운영 UI/auth/proxy 전환과 필요한 daily cycle 하나의 예약 재개는 최종 검증 뒤 operator가 계속한다. 과거14개 cron과 Mac 작업을 통째로 복원하지 않는다. 실주문/계좌/메시지 경로는 이 후보에 추가하지 않았다.

## rollback

검토용 소스 사본은 `patch -E -p1 < rollback.diff`로 원래60개 hash를 복원한다. 운영 취소는 operator가 이전 릴리스와 호환 DB 사본으로 전환한다. 새 정정/게시 확인 이력을 지우지 않고 별도 보존한다. 서로 다른 DB가 동시에 원자적 백업이었다고 주장하지 않는다. 배치 중지는 유지하며 기존 보호성 감시는 건드리지 않는다.
