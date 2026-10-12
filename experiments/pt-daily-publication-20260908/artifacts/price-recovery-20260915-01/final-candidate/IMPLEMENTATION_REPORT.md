# CR-012 KIS 시세 전용 일봉 연결

명시 kis_daily 어댑터·시세 전용 transport와 기존 분석→게시→조회 연결의 로컬 구현을 완료했다. 국내/미국20완료봉과12종목 예제를 합성으로 검증했고 추천 자격·정상0·실패/부분·마지막 유효 결과를 구분했다. 실제 API/운영 복구는 확인하지 않았다.

## 무엇이 바뀌었나

`kis_transport`는 정확한 host/두 시세GET/tokenPOST만 허용하고 redirect/proxy/주문·계좌 경로를 거절한다. env는 명시8개 이름만 읽는다. mode600 cache·영구 lock·한 번의 token 발급·명시 간격과0재시도를 적용했다. 인증/전송/업무 실패는 고정 코드만 반환하고 오류 body/keys/token은 DB나 로그로 보내지 않는다. HTTP429·EGW00201은 기존 host cooldown에 연결되어 동일회차11추가 요청과 다음회차 대기 요청이0회이며, 뉴스는 독립적으로 게시된다. 실제 네트워크 테스트는 없었다.

`kis_prices`는 국내6자리와 해외 rsym의 명시 소속을 검사한다. 원본 UTF-8 quote body·바이트SHA/파싱JSON hash·요청기간/조정옵션·정규화 관측·수집시각을 보존한다. 날짜 precision/at=null을 유지하고 별도 검증 calendar close로만 완료·순서를 판단한다. 20개 기대 완료세션, grace3600/maxage345600, 중복/혼합순서/미래/휴장/가격/통화/기준 오류를 검사한다. qualification은 원문을 다시 파싱해 forged normalized source를 차단한다. 기존 technical 함수AST와 실제 자격 한도는 보존했다.

KIS는 Yahoo 모양으로 변환하지 않는다. price_reference는 원래 가격·날짜/출처를 표시하고 연구 계획은 기업행위 비교근거가 불명확해 미산정한다. components에는 그 한국어 사유 한 개만 추가했다. CR011 views/CSS/app/query와 source-time/TTL/first-binding/DBschema/주문/회계/auth/execution/defaultconfigs는 해시불변이다. 새 config예제는 명시 선택용이며 기본 공급자나 실제 운영 설정을 바꾸지 않는다.

## 증거와 구분

Python 고유46개(새KIS16, 기존 가격/연구계획/429/수집30) 통과. 최종 원본바이트16·transport8 재검사를 중복집계하지 않았다. 기존 연구계획10개 안의 readonly/auth HTTP와 schema/불변바인딩/게시중단 보호도 통과했다. 초기 통합 검사에서 발견한 acquisition 파서 별칭 충돌은 수정하고 RSS 회귀까지 확인했다. 실제 renderer는 fresh CR01151개와 KIS2개, 총53개 통과했다. 새 KIS Chrome11case는 문법만 확인했고 실행하지 않았다. 기존 CR01177/실제200%·시각 수용은 operator에게 남긴다. Ubuntu3.12 검증도 operator 영역이다.

후보121파일, 기준110 대비22개 변경. manifest `060b239d407cdd34eae717b4803c8f236168bab8429d2c1430bdd5f2baee62d3`, archive `1359d8a67a2a226f50a590c6a372593ea195792724958fffa68a4e8cc49da23e`. 명시 source-only archive, 적용/rollback 해시 대조 통과. 전체 목록은 [변경목록](artifacts/price-recovery-20260915-01/CHANGED_FILES.json), [최종manifest](artifacts/price-recovery-20260915-01/final-candidate/source-manifest.json), [검증](artifacts/price-recovery-20260915-01/validation-results.json), [실행/운영 확인절차](artifacts/price-recovery-20260915-01/OPERATOR.md)에 있다.

## 남은 운영·제품 한계

- 해외 rsym 실제 소속값과 근거는 operator가 채워야 한다. 공식자료에 없는 코드를 합성해서 운영 config에 넣지 않았다. 실제 token/cache/응답 형식·최신 완료봉·자격/게시 결과는 미검증이다.
- 기업행위 코드/완전성 미확인 때문에 KIS 연구 목표·손절은 unavailable다. 원주가/수정종가 요청 의미는 분리했지만 비교 가능성을 보증하지 않는다. 모르는 코드로 숫자를 만들어 복구 성공이라 하지 않는다.
- 기존 automatic-eod 후속 timestamp 계약은 날짜 KIS 관측을 수용하지 않는다. 기존 판단/성과는 보존하며 새로운 모의성과 완결을 주장하지 않는다. 별도 계약 검토가 필요하다.
- 사용자 제공 CR0119/15 09:16:41KST 배포기록과 이번 미배포 후보는 다르다. Yahoo429/실제추천0 문제, 실제Chrome, KIS 운영접근·추천게시·배포·투자성과는 미완료다. release_ready=false. Native는 실제 시세·운영·계좌·주문·메시지·권한/예산/카운터·예약을 변경하거나 실행하지 않았다.
