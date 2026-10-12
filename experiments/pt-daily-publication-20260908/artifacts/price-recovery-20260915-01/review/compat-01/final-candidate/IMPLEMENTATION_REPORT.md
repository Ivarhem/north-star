# CR012 compat-01 · 로컬 구현 완료

기존cache 읽기전용·시세 credential 참조·요청 snapshot 시각 보완을 완료했다. 관련 Python26개 통과와121/110 두 기준의 source-only patch/rollback exact 대조를 수행했다. 실제 KIS 접속은 제공된 operator9GET·tokenPOST0 성공 근거가 있으며, 이번 후보의 운영 연결·추천 게시·Chrome/배포·투자성과는 별도 미완료다.

## 최소 변경과 검증

- kis_credentials는 owner/mode600/regular/nosymlink/크기·변경 검증을 하는 읽기 경계다. simple KEY=VALUE/quoted만 파싱해 시세 허용키를 취하고 계좌/주문키를 폐기한다. shell/확장/환경주입·원본수정은 없다. 명시false/0가 true/1보다 우선한다.
- kis_transport의 legacy_readonly는 access_token/expires_at_epoch/issued_at cache를 검증해 읽기만 한다. finite expiry가 현재+60초보다 커야 한다. 없음/만료/불명확에서tokenPOST0, envtoken우회0, cache/lock생성0이다. watcher의발급조율을 보장하지 않으며 cache에없는base_url·issued_at형식을 발명하지 않는다. managed는 별도명시옵션이다.
- acquisition/kis_prices는 실제 사용한 request object/request_at을 그대로 파싱에 넘긴다. grace경계 전 요청/후 수집에서도 raw.request와source_ref는 실제URL을 유지한다. 현재평가에서는전일봉을not_latest_completed_session으로보류한다. 미래/변조요청을거절하고기존source에시각을사후삽입하지않는다.
- 운영예제는 비밀아닌옵션과기존cache/credential경로참조만 담는다. US8 rsym은 제공된9/15관측과원본receipt hash를 명시 연결했다. 실제가격body/secret는받거나복사하지않았다. 통화는contract-derived이며provider echo로표현하지않는다.

관련26개는 새호환10+기존KIS16이다. legacycredential→수집→추천게시→조회와GET1/POST0·secret저장없음/원본불변을확인했다. 최초25 통과로그와추가1 최종통과의합집합을집계한다. 초기설정검사의null기대와새통합test의provider필드위치오류는교정해초기로그도보존했다. 실제runtime결함을검사기대완화로숨긴것이아니다.

UI assets·builder·browser/renderer가첫121후보와hash동일이라기존53renderer를재사용했다. source시간/TTL/달력/qualification/20세션·2R/first-binding/주문/회계/DBschema/readonly/auth/429코드는이번변경없음으로확인했다. 불필요한전수회귀·Chrome/설치는수행하지않았다.

## 고정 인계

126파일, 바로전121대비14개변경, 운영110대비누적27개변경.
manifest `a733ea5719220d5becaa739f3f3b1a33febb31c4bebe974a3ec3267b66943782`, archive `50046dc9a2db4781473be2129189ab8c0446a6754833988eacf0e848e1f45b4a`.
[최종인계](artifacts/price-recovery-20260915-01/review/compat-01/OPERATOR.md) · [검증](artifacts/price-recovery-20260915-01/review/compat-01/validation-results.json) · [변경목록](artifacts/price-recovery-20260915-01/review/compat-01/CHANGED_FILES.json) · [운영누적변경](artifacts/price-recovery-20260915-01/review/compat-01/PRODUCTION_CHANGED_FILES.json).
[최초보고서보존](artifacts/price-recovery-20260915-01/review/compat-01/PRICE_RECOVERY_REPORT.md).
cache/credential/DB/state·운영원문은 archive대상이 아니다. 저장된게시/판단/성과는삭제하거나재해석하지않는다.

## 운영 한계

operator기존접속성공은확인된사실이다. 다만새후보의Ubuntu3.12/시세reference연결·20완료세션자격·실제추천게시·운영배포/Chrome수용은operator가확인한다. 원래Yahoo429가풀렸다고주장하지않는다. KIS기업행위비교unknown은연구목표/손절미산정이며, KIS날짜를기존automatic-eod timestamp후속성과로승격하지않는다. 실제투자수익미검증, release_ready=false. Native는실제credentials/cache/API·서비스/예약/계좌/주문/메시지·권한/예산/카운터에접근하거나변경하지않았다.
