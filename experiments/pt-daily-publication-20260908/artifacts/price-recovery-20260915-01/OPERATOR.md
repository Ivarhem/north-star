# 최신 CR012 호환 인계

현재 적용 대상은 [compat-01](review/compat-01/OPERATOR.md)이다. 아래 최초121 후보의 캐시·US 소속 미확인 설명은 당시 증거로 보존하며 최신 계약은 compat-01을 따른다. 첫 final-candidate와 source/archive는 변경하지 않았다.

## 이전 최초 인계

# CR012 고정 후보 · operator 인계

Native는 제품 구현·합성 검사만 수행했다. 실제 API/자격증명/운영 DB·서비스·예약·계좌·실주문·Chrome·메시지에는 접근하지 않았다. CR011 배포는 사용자가 제공한9/15 09:16:41KST 기록이며 이번 후보의 배포 증거가 아니다. Yahoo429 복구를 이 합성 결과로 대신하지 않는다.

## 기준과 적용 경계

배포 기준은 CR011 110파일 manifest `5038703afb0b05019c2de3f15c91c110fbee2a17adaa81058967df9dae788462`다. `CHANGED_FILES.json`은 이 기준과 새 후보의 정확한 old/new hash, 전체 source map, 보호 파일 불변을 기록한다. `patch.diff`/`rollback.diff`는 paper-trader root 상대경로다. 고정 source archive는 명시 source 목록만 담고 DB/credentials/state/실제 기사·계좌 원본/검사 DB는 담지 않는다.

operator는 적용 전 운영 source의 기준 일치를 확인하고 불일치 시 강제 패치하지 않는다. source·기존 명시 configuration을 별도로 백업하고 검토한 후보만 적용한다. DB schema·데이터 이관은 없다. 기존 정책 version의 내용 변경을 숨기지 말고 KIS를 포함한 새 명시 version을 사용한다. 원래 feeds/news_entities/자격·paper policy·calendar_rules와 timer/auth/watch 보호는 보존한다. rollback은 이전 source와 해당 운영 configuration을 함께 복원하며 저장된 게시/판단/성과/쿨다운을 삭제하거나 시각을 바꾸지 않는다. 새 정책은 이전 게시의 policy_hash 유효성을 바꿀 수 있으므로 현재 게시/마지막 이력 표시를 별도로 확인한다.

## 환경과 최소 격리 명령

Native Python3.14.7의 검사 결과와 operator Ubuntu Python3.12를 구분한다. 새 패키지는 필요 없다. 기존 runtime의 exchange_calendars4.13.2는 실제 calendar 생산 시 필요하며 테스트는 합성 loader만 쓴다. 고정 `final-candidate/source`에서:

```sh
PYTHONDONTWRITEBYTECODE=1 python -B -m unittest tests_terminal.test_kis_prices tests_terminal.test_kis_transport -v
PYTHONDONTWRITEBYTECODE=1 python -B -m unittest tests_terminal.test_prices tests_terminal.test_research_price_plan tests_terminal.test_provider_throttle tests_terminal.test_acquisition -v
```

허용된 새 폴더를 사용한다. builder는 source의 상위 `artifacts` 아래로 출력을 제한한다. 예를 들어 `PT_KIS_QA="$PWD/../artifacts/kis-qa-01"`로 정하며 기존 폴더를 덮지 않는다.

```sh
PYTHONDONTWRITEBYTECODE=1 python -B -m tests_terminal.build_kis_fixture "$PT_KIS_QA"
PT_KIS_FIXTURE="$PT_KIS_QA" node --test tests_terminal/test_kis_ui.mjs
node --check tests_terminal/browser.mjs
PT_TERMINAL_FIXTURE="$PT_KIS_QA" EVIDENCE_CHROME="$PT_EXISTING_CHROME" node tests_terminal/browser.mjs "$PT_KIS_QA/browser" --kis-only
```

마지막 명령은 **operator 전용**, 기존 허용 Chrome에서만 실행한다. KIS 실제모양 fixture의 1440/390에서 현재·실패+이전게시·정상0, 두 시장 상세의 거래일/출처/미산정사유와 목록 복귀/geometry, runtime errors 총11case를 검사한다. 실제 Chrome은 Native 미실행이다. 창의 실제200% 확대도 기존 CR011 시각 인계대로 확인한다. 이전 --visibility 77case를 교체하거나 통과했다고 쓰지 않는다. KIS-only는 별도의 좁은 보완이다.

CR011 공통 표시 검사가 필요하면 새 폴더에서 build_research_plan_fixture → ui_recommendations_fixture.mjs → 기존 visibility/recommendations/app/research_plan/price_reference/ui Node6파일을 실행한다. 이번 Native에서는51개 모두 새 fixture로 통과했다. CSS/views/app는 기준과 동일하고 components는 미산정 reason 한 개만 추가했다. 이전 UI 시각 수용 미완료는 그대로 별도다.

## 실제 KIS 연결 준비 — operator만 수행

1. `configs/kis-acquisition.example.json`의12symbol와 `configs/kis-eod.example.json`의 kis_daily 계약을 검토한다. 기본 Yahoo 경로는 유지되며 명시 adapter 선택으로만 KIS가 실행된다. 실패 후 자동 provider 순환은 없다. 예제 feeds는 비어 있으므로 기존 운영 feeds를 삭제하지 말고 병합한다. 기본 terminal-policy/jobs/실행 환경은 Native가 바꾸지 않았다.
2. 기존 host 내부 시세 전용 권한과 `.secrets/kis.env`를 operator가 재사용한다. Native에게 키/토큰/계좌를 전달하지 않는다. 이 코드가 읽는 이름은 KIS_ENABLE_READONLY=1, KIS_BASE_URL(정확host), APP_KEY/APP_SECRET/ACCESS_TOKEN, TOKEN_CACHE, MIN_REQUEST_INTERVAL_SECONDS, HTTP_GET_RETRIES뿐이다. 계좌번호는 필요 없다. 기존 watcher를 실행/수정하지 않는다.
3. HTTP_GET_RETRIES=0과 명시 min interval(예시1초)을 실행환경에서 설정한다. 임의 기본 enabled가 없다. 유효한 token env는 그대로 재사용하고401/403에 재발급하지 않는다. env token이 없으면 전용 mode600 cache와 영구 lock으로1회 token취득이 가능하다. cache schema는 제품 docs/kis-quotes.md 참조. **기존 watcher cache를 덮거나 형식을 추정하지 않는다**. 호환되지 않으면 안전하게 실패하므로 operator가 전용 cache 경로/유효 token 주입을 선택한다.
4. 해외 policy의 expected_rsym/identity_source_ref는 null로 인계한다. 공식 docs는 rsym 조합법을 보장하지 않으므로 자동으로 DN… 등의 코드를 조립하지 않는다. 기존 operator 시세 검증에서 EXCD=NAS/SYMB와 실제 rsym,zdiv 대응을 확인한 비밀 없는 receipt를 남긴 뒤 정확한 값을 설정한다. 국내는 응답 output1.stck_shrn_iscd가 요청6자리와 같아야 한다. 잘못된 소속은 수집 실패다.
5. 실제 응답 확인에 필요한 최소 항목: 요청 symbol/provider_symbol/market/exchange/timezone/currency와 조정 flag·조회기간; HTTP/business 성공 여부; output1 국내코드 또는 해외rsym/zdiv; 반환행수/날짜범위·중복/정렬; 마지막 완료봉 거래일·calendar close·grace·수집시각; provider body hash. 키/토큰/headers/account/오류 body는 남기거나 전송하지 않는다. 국내 flng_cls_code/prtt_rate/mod_yn은 원본에 보존하지만 해석·완전성 검증 전에는 연구 목표/손절을 미산정으로 유지한다.
6. 기존 명시 운영 root/policy/입력 경로와 `terminal.cli preview cycle --input …`는 순수 preview다. 실제 `terminal.cli run cycle --input …`은 기존 supervisor/유지보수/lock/timeout을 거치며 operator 승인된 운영 경로로만 수행한다. 직접 `_worker`나 collect로 실행 보호를 우회하지 않는다. Native는 preview/run/실제API를 수행하지 않았다. 예약·재시도·정책 변경은 operator 역할이며 이 문서는 새 실행권한을 만들지 않는다.

## 실제 수용 기준과 남은 한계

- 순수 수집 성공, 독립 자격 평가 수, 정상0/자격거절/실패, 추천·급등주 범주 게시, readonly/UI의 분석가격·원래 거래일/출처를 각각 확인한다. process0/뉴스성공만으로 추천 복구라고 하지 않는다.
- HTTP429 또는 EGW00201이면 첫 제한 이후 같은 host 요청0, 다음 회차 cooldown 중0. Retry-After는 요청 허용 하한이며 예약/자동복구 보장이 아니다. token401/403이나 rate에서 반복 발급/GET/host 변경을 하지 않는다. 전송/인증/문서 실패도 같은 client에서 추가 호출하지 않는다. 다른 뉴스 host는 독립적이다.
- 기업행위 비교 가능성 unknown이면 연구 목표/손절 숫자가 없는 것이 이번 계약의 올바른 결과다. 실제로 숫자가 필요하면 공식 코드 의미/기업행위 범위에 대한 다음 계약 검토가 필요하며 임의0/비율/LLM 추측으로 채우지 않는다.
- 기존 automatic-eod timestamp 후속관측은 KIS 날짜를 합격으로 재해석하지 않는다. 기존 성과를 보존하지만 KIS 모의성과 자동완결은 이번 인계의 성과가 아니다. 실제 투자 수익/자동투자 완성도 주장하지 않는다.
- 실제 KIS 접근·최신 입력·운영 추천 게시·배포·Chrome 시각 수용과 Yahoo429 회복은 별도 operator 결과다. release_ready는 실제 수용 전 false다.
