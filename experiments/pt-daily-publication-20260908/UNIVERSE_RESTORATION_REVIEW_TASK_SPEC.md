# CR013 review-01 — 실제 공식 목록·실패 후 순환 계약 보완

같은 승인된 종목발굴 복원의 배포 전 결함 보완이다. W/UNIVERSE_RESTORATION_TASK_SPEC.md와 현재 PRD/첫 최종후보의 범위를 유지하고 새로운 전면감사·새Goal·새전략을 만들지 않는다. 유일 제품 작성자로 아래 결함을 수정하고 관련 검사·고정 인계까지 연속 수행한다. 운영/API/계좌/주문/credentials/예약·서비스/외부모델/Chrome/다른Goal·예산·원장은 기존대로 Native 실행 금지다.

먼저 UNIVERSE_RESTORATION_OPERATOR_REVIEW.json, UNIVERSE_RESTORATION_OPERATOR_OBSERVATION.json을 읽는다. 조기검토의 코드 hash와 현재 최종본을 대조해 이미 해결된 항목은 재수정하지 않는다. 관련 evidence/official-master-oracle-report.json과 identities.json은 공식 원문에서 독립 파싱한 operator 검증이며 파서 실행·시장추정이 아니다. 이 수치는 현재 지원/위험필터 결과와 구별한다.

1. UR-01: 국내 공식 보통주 2604개 중 영문 포함6자리56개가 있다. 현재 numeric-only 규칙으로 다른현행조건까지 통과하는25개도 누락됐다. 공식 short symbol·ISIN·KOSPI/KOSDAQ 귀속을 유지하며 [0-9A-Z]6자 정상식별자를 registry→dynamic capability→KIS request/response normalization→재검증→저장·조회/이슈매칭에 필요한 경계까지 지원한다. 임의symbol/prefix/URL를허용하지 않는다. actual 0120G0.KS의원심볼0120G0은 KIS stck_shrn_iscd와 일치하고100봉이응답했다. 이 증거를 무시하고 ‘허용목록밖’으로 남기지 않는다. 공식2604개 중 해당56개가 오직 숫자regex때문에 탈락하지 않는 것을 집계하고 다른명시위험제외는 별도로 계산한다. 합성영숫자·malformed·시장치환검사로 보호를확인한다.

2. UR-02: 공식master의 알려진 관리종목/정리매매 플래그가 parser에서 소실되었다. 조기코드supported에 managementY85개·liquidationY5개가 남았고 중복가능하다. 008290은 둘다Y다. 공식필드원문/값/분류를보존해 지원범위/품질·자격의 명시적 제외 또는 보류로 연결한다. 중요한 알려진 경고를 disclosure_risk=None으로 지우지 않는다. 관리·정리·거래정지·SPAC 등 현재선별에쓰는flag의Y/N/unknown과실제값을구분하고 부족·미확인은무위험으로채우지않는다. 독립oracle전체행과새이유별분모를대조한다. known-risk가가격이좋다는이유로최종추천에통과하지않는합성통합검사를포함한다. 미국등정보없는시장을모두임의로위험있음/없음으로바꾸거나새공시서비스를붙이지않는다.

3. UR-03: KIS Client.failed가 business failure 등을지속상태로보존하는데collector가그뒤종목들도inflight/failed처리하며순서를소비한다. 실제네트워크미시도를요청실패로세고커서를밀면복구후미분석종목을건너뛴다. provider전체sticky실패와종목별실패정책을명확히하고,sticky상태는다음종목claim전에중지하여나머지를미시도deferred로보존한다. 시도수는실제HTTPattempt경계와일치시키고,token/client사전거절·timeout불명·예약복구와분리한다. 네트워크1실패→뒤종목미시도→재개시해당종목순환기회보존검사로확인한다. 오류후무한재시도/429우회/tokenPOST는추가하지않는다.

operator 실제입력보완: 2026-09-15 17:20:55~58KST 정확4시세GET이성공했고tokenPOST/계좌/주문/재시도/토큰쓰기0이다. 0120G0 identity=0120G0, NAS COST=DNASCOST, NYS KO=DNYSKO, AMS BTG=DAMSBTG. 증거는evidence/operator-identity-probe.json SHA7c2a1c037c7ab7d2e14b3b9254adc3db50509bee22aa87b16ce9b4aa55e5f734. 기존US8 DNAS 응답과합쳐3거래소의관찰된dailyprice규칙이있다. master realtime은D접두없으며dailyprice관찰된응답과구별한다. 이근거를operator명시운영정책/예제의검증된prefix규칙과연결할수있다. 표본외전체종목API성공이나공식문서보장으로꾸미지않고,매실제응답은정확symbol·venue·identity검사를계속한다. US응답에는아직그시장당일세션이안끝난9/15행도있었다. 날짜최신행이있다는이유로완료세션으로통과시키지말고기존calendar/grace/기간계약을유지한다. 이관찰은신규추천/시세자격게시/운영배포성공이아니다.

4. UR-04: 새 동적 종목의 추천↔이슈 연결 이관도 누락돼 있다. acquisition은 수집 전 policy.news_entities를 고정하고, 동적가격을추가해도명칭매핑을확장하지않는다. producer는bundle.news_entities, analysis는policy.news_entities로재검증하며news_entities.validate에는회사20개상한이남았다. 기존등록회사는유지되지만새종목의정확회사명이기사에있어도연결이생기지않는다. 이번복원계약의기존추천/이슈/급등주연결을동적범위까지잇는결함수정이다. 검증된registry와이번정밀분석대상에서유래한명확한공식명칭을,출처/registry/run식별자가묶인동일계약으로수집→producer→독립분석에전달한다. producer에만매핑을추가해재검증을우회하지않는다. 기존검증된수동별칭은유지할수있고이유없는새브랜드추정/티커단독일반단어/모호한짧은명칭은연결하지않는다. 모든뉴스를커버한다고주장하지않고정확한명칭근거가없는기사는미연결로남긴다. 정책20회사상한은명시유한분석대상/입력크기한도로대체하고무제한비용을만들지않는다. 신규국내/미국종목각1개정확회사명→추천/이슈연결및독립재검증,모호한명칭/티커단독미연결,기존연결유지합성검사로확인한다. 새로운뉴스서비스/LLM/공시서비스범위는추가하지않는다.

U0~U3 기존성공근거를재사용하고필요한영향검사만추가한다. 우선실제공식파일파서집계·영숫자/위험표시·sticky실패경계검사, 해당통합/renderer/readonly회귀다. 무관한수익엔진/전체테스트를확장하지않는다. 첫후보/초기실패로그는보존하고수정원인과새근거를기록한다. 진행기록updated_at/last_code_change_at은실제코드변경을반영하고수정완료전완료라하지않는다.

최종 인계는 artifacts/universe-restoration-20260915-01/review-01/final-candidate에source/source-manifest.json/source.tar.gz/changed-files.json/validation-results.json/OPERATOR.md를고정한다. report와진도·PRD·운영input/policy예제도최종참조로맞춘다. current운영126파일기준변경집합과첫CR013후보대비수정집합을각각제공한다. 운영schema추가/기존metadata·조회자료보존·set-policy·역호환롤백은정확한명령과기준으로설명한다. operator는이후독립Ubuntu검증·배포·실제제한회차를실행한다. Native가해당운영/실시세/시각수용/성과까지완료했다고기록하지않고같은Goal complete인계한다.
