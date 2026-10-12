# CR014 고정 인계 / Native 운영 미수행

기준은 배포149 manifest `f7dd0121b0c03e84e7b6a98b6d3181cecc9da16722c8076ca848c0dc730d54c3`다. 새 manifest/archive hash는 release.json, exact delta는 changed-files.json이다. UI 구조/CSS, parser/transport, 자격·달력·429·예산/cursor/cache·주문/모의/회계·readonly/auth의 원본hash는 unchanged-source.json에서 확인한다. 가격계획과 공통 가격표현 외 runtime 변경은 없다.

## 격리 재현

기존 Python3.12/Node 환경에서 source를 별도 `$QA/paper-trader`에 배치한다. credentials/cache/운영DB/env파일을 복사하거나 주입하지 않는다. 모든 입력은 합성transport다. fixture 폴더는 새로 만든다.

```sh
cd "$QA/paper-trader"
export PYTHONDONTWRITEBYTECODE=1
"$PYTHON" -B -m unittest \
 tests_terminal.test_kis_research_levels.KISResearchLevels \
 tests_terminal.test_research_price_plan.ResearchPlan \
 tests_terminal.test_kis_prices.KISPrices.test_stale_grace_future_calendar_missing_and_adjusted_basis \
 tests_terminal.test_kis_prices.KISPrices.test_twenty_bars_both_markets_atomic_reread_readonly_references -v
"$PYTHON" -B -m tests_terminal.build_kis_research_fixture ../artifacts/cr014-adjusted-fresh
"$PYTHON" -B -m tests_terminal.build_kis_fixture ../artifacts/cr014-original-fresh
"$PYTHON" -B -m tests_terminal.build_research_plan_fixture ../artifacts/cr014-yahoo-fresh
PT_KIS_RESEARCH_FIXTURE=../artifacts/cr014-adjusted-fresh PT_KIS_FIXTURE=../artifacts/cr014-original-fresh PT_TERMINAL_FIXTURE=../artifacts/cr014-yahoo-fresh \
 "$NODE" --test tests_terminal/test_kis_research_ui.mjs tests_terminal/test_kis_ui.mjs tests_terminal/test_research_plan_ui.mjs
```

최종 Native Python19/Node9통과. KR/US125/100/175와100봉→149.5/140/168.5는 합성값이다. 기존 원주가 null 검사와 Yahoo/binding 검사는 유지하고, 기존 명시 adjusted 양성의 기대만 새 계약에 맞춰 숫자+unknown+comparison 확인으로 바꿨다. 초기 두 실패는 null 기대와 record순서 비교 실수였고, 초기 Node 1실패는 Yahoo fixture env명 오타였다. 원래 로그를 보존했다. 초기 module-level TestCase import가 관련 기존클래스까지 탐색한27검사를 재반복하지 않도록 module import/명시class로 좁혔다. 최종19검사가 현재 고정코드를 검증한다.

실제 Chrome은 사용자 유예 상태이며 Native는 실행/설치/우회하지 않았다. fixtures/*.json과 생성기를 제공하지만 Node renderer를 시각수용으로 부르지 않는다.

## 정책·운영 — operator 담당

1. 배포149 소스와 기존 운영 policy/input/active policy/일관DB 백업을 확인한다. Native는 운영 policy를 읽거나 덮지 않았다. 운영의 다음17:10KST 예약·보호성watcher·원래 중지된14cron/Mac ops는 변경하지 않는다.
2. `policy-delta.json`의 expected version/identity를 실제 선택정책과 대조한 후 두 필드만 변경한 새 파일을 만든다. 새버전+`price_contracts.kis_daily.price_basis=kis_adjusted_close`. 기본 제품정책에는 적용하지 않는다. 국내0/해외1의 조정 요청을 기존 adapter가 생성하며 host/credentials/endpoint/GET 예산은 불변이다. 별도 comparison boolean/새 job은 필요 없다.
3. 같은 정책을 분석 경로와 readDB에 연결하고 `python -B -m terminal.cli --root <selected-root> set-policy`를 실행한다. 같은version/다른hash 거절을 우회하지 않는다. 실제 readDB identity가 `terminal.domain.identity(service.load_policy(selected_policy_path))`와 일치하는지 확인한다. **새 DDL/init/migration은 없다.** 원주가 캐시를 재표기하거나 기존 분석/바인딩/시세/원장을 덮지 않는다.
4. operator가 승인된 bounded quote-only 회차를 판단한다. 실제 API로는 수정주가 모드 선택, 동일 요청·body hash와 symbol/market/session 소속, 후속 독립자격, 새로운 계획 version/comparison 및 original unknown 보존, P/S/T/통화/기준일과 카드/목록/상세를 각각 확인한다. 과거 adjusted와 실제체결가능가격의 동등성·배당/전체행사 반영을 주장하지 않는다. 조건 미달/미산정도 정직하게 구분한다. 입력의 basis 변경은 실제 숫자에 영향을 줄 수 있으므로 과거 원주가 판단을 같은 입력으로 재포장하지 않는다.

## 코드 패치와 롤백

`patch.diff`는 정확149→후보, `rollback.diff`는후보→149다. 격리 code-only 사본에서 `patch -E -p1 --batch -i <절대패치경로>` 양방향 및 전체hash 복원 검증을 마쳤다. state/DB/credentials/운영설정은 포함하지 않았다.

운영 rollback은 원래149 소스와 원래 정책/version/set-policy를 함께 복원한다. 원주가/이전 unavailable 및 신규 adjusted 버전 계획은 역사로 보존한다. DB 복원·삭제나 과거 목표가 재생성은 하지 않는다. 원래 코드의 KIS 미산정은 알려진 제약이므로 rollback을 기능복구라고 부르지 않는다. 신규버전은 기존 version:record_id의 별도 바인딩이며 과거계획을 수정하지 않는다.

실제 Ubuntu QA/배포/수정주가 응답/숫자 연구계획 게시/수익성은 이번 Native 완료와 별개다. final release_ready=false.
