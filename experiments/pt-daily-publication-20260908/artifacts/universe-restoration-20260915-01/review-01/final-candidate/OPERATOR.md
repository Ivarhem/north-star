# CR013 review-01 고정 인계

146파일, 첫140후보 대비21변경 / 운영126 대비37변경. manifest와 archive SHA는 release.json에 있다. Native는 UR01~04의 코드·격리검증만 완료했다. 실제 Chrome·Ubuntu·운영전환·확대회차·투자성과는 완료하지 않았다. 기존 제공 CR01212시세/US4추천 및 추가4GET 소속 표본과 구분한다.

## 두 기준과 보존

- `patch.diff / rollback.diff`: 첫 CR013140 manifest55970ee9…와의 검토 차이. 첫 후보·이전 로그는 원래 디렉터리에 남는다. 이 기준은 미배포 검토본이다.
- `deployment.patch.diff / deployment.rollback.diff`: 실제운영126 compat manifesta733ea57…와의 누적 차이. 운영자가 실제 일치 확인 후 선택할 기준이다. 현재운영을140이라고 가정하지 않는다.
- `changed-files.json`: 두 기준의 path/operation/old-new hash/bytes. 모든 소스는 source-manifest와 source.tar.gz에 있다. source는 명시146파일만 포함하며 DB/state/cache/credentials/기사본문은 제외했다.
- 두 패치의 정방향/역방향을 각각 별도 code-only 사본에서 실행해 exacthash 복원을 확인했다. 운영에는 적용하지 않았다. public-evidence.tar.gz는 내려받은 공식ZIP/정의·oracle·operator소속 표본이며 실행코드로 사용하지 않는다.

## 관련 격리검증

기존 Python3.12/Node를 사용하고 후보를 별도 `$QA/paper-trader`에 복사한다. `$QA/artifacts`의 새 폴더만 합성자료에 사용한다. 실제 KIS env파일/cache를 지정하지 않는다. 제공 공개 evidence archive는 `$QA/evidence`에 둔다. 공식 예제파서의 실행/TLS비활성/extractall는 금지다.

```sh
cd "$QA/paper-trader"
export PYTHONDONTWRITEBYTECODE=1
export PT_UNIVERSE_EVIDENCE="$QA/evidence/official"
export PT_UNIVERSE_REVIEW_EVIDENCE="$QA/evidence"
"$PYTHON" -B -m unittest tests_terminal.test_universe_review -v
"$PYTHON" -B -m tests_terminal.build_universe_review_fixture ../artifacts/review-fresh
PT_UNIVERSE_REVIEW_FIXTURE=../artifacts/review-fresh "$NODE" --test tests_terminal/test_universe_review_ui.mjs
"$NODE" --check tests_terminal/browser.mjs
```

Native 추가 관련33개 검사 명령은 validation-results.json의 related_command에 있다. 기존 cache/중단/readonly/auth와 KIS 원시시각·기존 RSS9개를 포함한다. 무관한 전체 회계/runner 회귀는 반복하지 않는다. 최초 통합검사의 policy_obsolete 및 changed_policy_requires_new_version 실패는 합성 fixture 설정을 명시 새version/set-policy로 수정한 뒤 통과했다. 제품 보호를 제거하지 않았다. 첫 renderer의 실제 제목과 다른 기대도 수정했고 양방향 record 링크 검사는 유지했다. 초기 로그를 보존한다.

## 실제 Chrome / 육안 — operator만

```sh
PT_TERMINAL_FIXTURE=../artifacts/review-fresh EVIDENCE_CHROME="$PERMITTED_CHROME" "$NODE" tests_terminal/browser.mjs ../artifacts/review-browser --universe-only
```

기존16case harness는 수정하지 않았고 실제 imports/로컬fixture interception을 유지한다. 새 fixture의 current는 신규영숫자·국내/미국회사명·관리/정리제외를 포함하고 정상0/부분/과거유효보존 상태도 보존한다.1440/390 및 실제native200%에서 범위패널의 관리·정리 사유,0120G0.KS 가격/시점,신규회사 기사상세↔추천 링크,기존별칭/미확인·반대근거를 별도 육안 확인한다. Native는 알려진 Chrome차단을 재시도/설치/우회하지 않았다. Node7은 시각수용을 대신하지 않는다.

## 정책과 실제 입력

예제 `configs/universe-eod.example.json`은 version=`operator-universe-screen-v2`와 관측 D접두규칙을 명시한다. docs/universe-identity-observations.json이 원본 SHA7c2a1c…의 operator4표본(0120G0/COST/KO/BTG)을 참조한다. NAS8 기존관측을 합해 세시장별 운영정책 선택 근거로 쓰지만 모든종목 성공/공식보증을 주장하지 않는다. 실제 응답은 매번 원심볼·market/venue·exact identity를 검증한다. 새 날짜 행이 있어도 완료세션/3600유예/기간을 통과하지 못하면 보류한다. XASE 달력 실제검증은 남아 있으므로 근거 없이 다른 거래소로 매핑하지 않는다.

기존RSS/수동news_entities를 유지해 새manifest/policy에 합친다. 공식이름은 이번 selected≤400만 자동연결하며 수동≤400, 합산≤800회사/800000bytes다. 자동별칭은 공식국문/영문 원문명 외에는 추가하지 않는다. 짧거나 모호한 이름/티커 단독은 미연결이다. 기존원문/원래발행·수집시각을 수정하지 않는다. 연구가격/추천/주문 자격은 기존 조건이다.

KR source registry v2는 관리/정리매매/정지/SPAC의 필드·raw Y/N/unknown을 보존한다. 이4플래그가 명시no여야 지원한다. 미국의 정보없음은 unknown이며 새 위험판정으로 전체제외하지 않는다. 새 지원수 KR2341/US6229는 원문분류2604/6689와 다르다. 예산상한/50%순환/1초간격/1800초 supervisor는 유지한다. KIS sticky 실패 뒤 실제미시도는 deferred·sequence불변이며 token사전거절0GET, 전송 후 결과불명은 attempted/unknown이다.429쿨다운/재시도0/tokenPOST0은 그대로다.

## metadata / active policy / rollback

operator가126 운영원본 source/config/input/active-policy/일관DB backup을 보존하고 기존 예약과 겹치지 않는 전환 창을 선택한다. Native는 운영상태/예약을 바꾸지 않았다.

1. 후보146 및 선택된 manifest/policy를 기존 데이터 root에 연결한다. `state/terminal/analysis.sqlite3`, `read.sqlite3`를 빈 DB로 바꾸지 않는다. 인증/보호성watcher/기존 quote-only credential 참조를 유지한다.
2. 후보코드로 `python -m terminal.cli --root <selected-root> init-universe`를 실행한다.126→CR013의6개 universe_* 분석metadata만 명시적으로 추가한다. 이미 첫CR013메타가 있으면 동일 명령은 멱등이고 review-01의 추가DDL은0이다. 일반 `init`으로 운영상태를 재생성하지 않는다. v1 registry/cache/시도는 삭제/사후수정하지 않고 위험증거가 없는 가격을 v2현재입력으로 승격하지 않는다.
3. `<selected-root>/configs/terminal-policy.json`에 새 **version과 내용**을 함께 선택하고 `python -m terminal.cli --root <selected-root> set-policy`를 실행한다. readDB active hash와 실제 선택정책 hash를 대조한다. 파일만 교체하거나 같은version 다른hash를 강제하지 않는다.
4. 기존 guarded일일 cycle로 제한회차의 실제시도/미시도·시장분모·새registry/risk이유·초과12범위·name mapping/run·자격/추천/원자포인터·UI를 확인한다. 정상0/입력실패/부분은 각각 보고한다. prefix표본 성공을 실제추천 생성이라고 쓰지 않는다. CPU/RSS/저장증가·시간예산 및 XASE규칙은 운영관측 항목이다. 별도retry loop/새스케줄/구형14cron은 만들지 않는다.

실제 rollback은 운영126 source와 **원래input/policy 및 그 정책의set-policy**를 함께 복원한다. 누적역패치가 그 기준이다. 새metadata는 남겨도126이 읽지 않으며 DB전체복원/원장삭제/과거게시재생성은 하지 않는다. 실패중인 회차를 새성공으로 등록하지 않는다. 첫140 역패치는 검토 재현용이며 알려진 결함이 있는 미배포 후보를 운영정상본으로 선택하지 않는다.
