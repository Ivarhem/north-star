# CR013 고정 후보 인계

Native의 구현/격리검증 인계다. CR012 compat126 배포 성공 receipt는 유지한다. 이번 후보의 실제 US 확대 소속규칙·AMS 달력·Ubuntu·Chrome/육안·배포·제한 회차는 완료하지 않았다. 새 예약/구형14cron 재개는 없다. source-manifest.json은 path→SHA256 map, source.tar.gz는 명시된 제품 소스만 포함한다. state/DB/cache/credentials/기사본문은 소스 bundle에 없다. 실제공개 master evidence는 별도 public-evidence.tar.gz 및 receipt로 제공한다.

## 먼저 확인할 운영 입력

1. baseline126 SHA `a733ea5719220d5becaa739f3f3b1a33febb31c4bebe974a3ec3267b66943782`와 대상 운영소스를 확인한다. Native 작업사본은 시작 때126모두 일치했다. 후보/source-manifest 및 changed-files의 before/after를 검증한다. 기존원장/인증/보호 watcher/정책/시세cache는 보존한다.
2. 공식5master는 이미 제공된 URL/시각/hash만 사용해 파싱 검증했다. 새 회차의 다운로드는 정확5HTTPS allowlist다. 앞선 공개 TLS 검증을 끄거나 공식예제의 extractall를 실행하지 않는다.
3. `configs/universe-eod.example.json`의 US daily_rsym_rules는 **미설정 null**이다. NAS/NYS/AMS별 dailyprice 응답 prefix 규칙을 공식 계약 또는 operator가 확인한 일반화 근거에 연결해야 한다. CR012의8 NAS 관측으로 다른 종목/시장을 추정하지 않았다. null 상태면 등록은 보이지만 해당 가격 요청은 identity_unavailable로 보류한다. 다른 형식이면 확인된 규칙에 맞춘 추가 수정이 필요하다.
4. XASE는 검증 달력 근거가 없어 예제 미포함이다. 설치된 exchange_calendars4.13.2의 실제 calendar ID/alias/시장/시간대/휴일·단축장을 검증해 넣는다. XKRX/NASDAQ(alias XNYS)/XNYS도 실제 회차 범위로 확인한다. 미설정은 해당 시장 보류다. Native는 추가 설치/실제시세를 하지 않았다.
5. 기존 quote-only KIS_CREDENTIAL_ENV_FILE와 legacy_readonly cache 참조를 유지한다. 시세필수키 외 환경주입/계좌키/새 token POST는 필요 없다. `KIS_MIN_REQUEST_INTERVAL_SECONDS>=1`, GET 재시도0와 기존 cooldown 유지. 기본예제 KR/US각200계획·600초·50%순환은 예산 상한이며 실제 성능 보장이 아니다. 기존 RSS는 manifest에 그대로 합치고 universe=true를 명시한다. feed0예제를 그대로 써서 기존 뉴스를 잃지 않는다.

## Ubuntu 독립 격리 재현

후보를 별도 `$QA/paper-trader`에 풀고 Python3.12 기존runtime/기존Node를 사용한다. `$QA/artifacts` 안에만 합성 결과를 만들며 실제 env파일/cache를 지정하지 않는다. 아래 경로는 **운영 root가 아닌 QA 경로**다.

```sh
cd "$QA/paper-trader"
export PYTHONDONTWRITEBYTECODE=1
export PT_UNIVERSE_EVIDENCE="$HANDOFF/evidence/official"
"$PYTHON" -B -m unittest tests_terminal.test_universe tests_terminal.test_kis_compat tests_terminal.test_kis_prices tests_terminal.test_kis_transport tests_terminal.test_acquisition tests_terminal.test_boundaries -v
"$PYTHON" -B -m tests_terminal.build_universe_fixture ../artifacts/universe-fresh
PT_UNIVERSE_FIXTURE=../artifacts/universe-fresh "$NODE" --test tests_terminal/test_universe_ui.mjs
"$NODE" --check tests_terminal/browser.mjs
```

이번 실행의 명령과 분리 검사 내역은 validation-results.json에 기록되어 있다. Python47고유 검사는 위 명령에서 중복 없이 실행 가능하다. 다운로드 사본이 별도 전달이면 public-evidence.tar.gz를 `$HANDOFF/evidence/official`에 **operator가** 풀되 원래zip5를 그대로 유지한다. 제공 Python예제는 절대로 실행하지 않는다. 테스트는 official파일을 다시 수집하지 않는다.

기존 상태/탐색 회귀는 fresh 생성 뒤 실행한다.

```sh
"$PYTHON" -B -m tests_terminal.build_research_plan_fixture ../artifacts/research-fresh
"$NODE" tests_terminal/ui_recommendations_fixture.mjs ../artifacts/research-fresh ../artifacts/visibility-fresh
PT_UNIVERSE_FIXTURE=../artifacts/universe-fresh PT_TERMINAL_FIXTURE=../artifacts/visibility-fresh PT_RECOMMENDATIONS_FIXTURE=../artifacts/visibility-fresh "$NODE" --test tests_terminal/test_universe_ui.mjs tests_terminal/test_visibility_ui.mjs tests_terminal/test_recommendations_app.mjs tests_terminal/test_recommendations_ui.mjs
```

이 Node26개는 실제 renderer/app handler를 쓰지만 실제 시각수용은 아니다. 과거 P1/P2 회계/runner 소스는 hash 불변이라 전체 반복하지 않았다.

## 실제 Chrome: operator만

```sh
PT_TERMINAL_FIXTURE=../artifacts/universe-fresh EVIDENCE_CHROME="$PERMITTED_CHROME" "$NODE" tests_terminal/browser.mjs ../artifacts/universe-browser --universe-only
```

새16case는1440/390/640CSSpx2x의 current/failed_last_good/normal_zero/partial 및 상세→필터복귀, 자산/런타임오류를 검사한다. 펼친 범위/지표의 수평넘침·폰트·컨트롤도 관측한다.640CSSpx2x는200%근사이므로 실제 native200%도 별도 육안확인한다. CR011 추천 상시영역·가격/통화/출처/반대근거·1/2/3폭·모바일을 확인한다. Native Chrome SIGABRT는 재시도/설치/우회하지 않았으며 새 실제 Chrome 결과는 없다.

## 전환·제한 회차·되돌리기

소스만 검증한 뒤 즉시 운영 전체범위 성공으로 보고하지 않는다. operator는 기존 예약과 겹치지 않는 전환 창에서 원래126소스·manifest/input/policy·active read policy·일관된DB backup을 보존한다. DB내용을 Native에 보내지 않는다.

1. 고정 후보와 선택한 명시 universe input/policy를 준비한다. 기존 root/state를 새 빈DB로 바꾸지 않는다. 기존 인증/프록시/보호성감시/일일실행기1800초는 유지한다.
2. 후보 코드로 `python -m terminal.cli --root <selected-project-root> init-universe`를 실행해 analysis DB의 universe_*6테이블만 추가한다. `init`을 대신 실행하여 운영상태를 덮지 않는다.
3. root/configs/terminal-policy.json에 검증한 정책을 선택한 뒤 같은 코드로 `python -m terminal.cli --root <selected-project-root> set-policy`를 실행한다. 조회 metadata policy hash와 선택 정책 hash가 같은지 읽기전용으로 대조한다. 정책만 갈아끼우고 readDB active policy를 빠뜨리지 않는다. 새 정책하에서는 옛정책 게시를 current로 꾸미지 않는다.
4. 기존 supervisor와 같은 일일cycle 진입점으로 제한 회차를 관측한다. 새 스케줄/반복 재시도/공급자순환을 만들지 않는다. master5성공/registry현재id, KR/US 발견·지원·미설정·예정/실제GET/캐시/실패·유예·unknown, source거래일,분모합,자격정상0/부분/추천,동일run candidate/포인터/UI를 기록한다. 429면 같은host중지·다음회차cooldown을 존중한다.
5. 실제 자격충족0은 정상0, 가격미확보는 실패/보류다. 전체최신분석 표시는 미처리0의 근거가 있어야 한다. 정상해제/락정리/다음순환과 실제 CPU·RSS/시간/DB증가를 확인해 예산을 조정한다. 새 data재생성/계좌/원장은 범위 밖이다.

rollback은 rollback.diff 또는 이전126소스 + **이전 input/policy 및 그 정책의 set-policy**를 함께 적용한다. 추가 universe_* metadata는 보존하며 구버전에서 무시할 수 있다. DB를 오래된 전체사본으로 덮어 후속이력을 지우지 않는다. 후보의 실행 중 slot/원본/쿨다운 기록도 지우지 않는다. 기존 일일예약을 새legacy14개로 복제하지 않는다.

실제 완료 보고는 목록수집/확대시세/자격/추천게시/화면/후속성과를 각각 기록한다. CR012의12시세·US4추천은 이전 근거이며 CR013의 전체 범위 복구/투자수익은 아직 입증하지 않았다.
