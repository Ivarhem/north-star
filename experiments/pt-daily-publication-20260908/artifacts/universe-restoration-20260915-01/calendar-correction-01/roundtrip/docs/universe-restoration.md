# CR013 공식 목록·종목 발굴 계약

2026-09-15 / PRD PT-002·003·008·010. 이 기능은 기존 DB에 쌓인 모든 일봉 종목을 보던 scout/curator의 목적을 복원한다. 과거 거래소 전체 일봉 수집을 입증하거나 구형 mixed-latest funnel을 복제하지 않는다. CR012 compat126 운영 시세12/추천US4 성공은 제공된 운영 receipt의 사실이다. 아래 확대 범위의 실제 실행·배포·시각수용은 별도다.

## 경계와 자료

| 모듈 | 소유 계약 |
|---|---|
| universe_master + universe_fields.json | 공식5 URL, ZIP/문자/시장/행 검사, 불변 registry 및 지원·제외 |
| universe_store | 분석 DB에 registry/raw ZIP/시도/슬롯/순환 sequence/성공 원본 캐시; GET에서 사용하지 않음 |
| universe_cycle | 일일 acquisition 안에서 목록 갱신, 시장별 유한 계획, 첫 요청 claim, 복구/캐시/429 |
| universe_screen | 80봉 발굴·20/60일 변화·거래량·순위, coverage projection; HTTP/DB/주문 없음 |
| kis_prices/kis_transport | registry 소속이 검증된 원심볼·정확 시세GET; 기존 cache 읽기전용·host/path 보호 |
| service→analysis→publication | 저장된 회차 입력 재대조 후 기존 독립 자격 평가; coverage와 추천을 같은 candidate에 저장 |
| query→assets/universe.js | 기존 readonly 조회 결과만 표시. 추천 기본 UI/탐색/가격/출처 보존 |

정확한 원본은 `https://new.real.download.dws.co.kr/common/master/`의 kospi_code.mst.zip, kosdaq_code.mst.zip, nasmst.cod.zip, nysmst.cod.zip, amsmst.cod.zip뿐이다. TLS 검증/redirect 금지, ZIP 4MiB·해제16MiB·한 멤버·한 파일10000행/총40000행·한 줄4096문자 상한. extractall, 외부 파서 실행, 계좌/주문 URL을 허용하지 않는다. KR CP949 고정폭 suffix227/221은 공식 예제 newline 포함228/222와 같다. US CP949 헤더 없는24 TSV에서 빈 필드는 보존한다. 다운로드 또는 파싱 중 일부 실패면 새 목록을 공개하지 않는다. 마지막 검증 목록은 명시 최대연령(예제7일) 내에서만 쓰고 실패 상태를 남긴다.

2026-09-15 제공 파일의 전체17179행: KOSPI2579/지원759, KOSDAQ1823/지원1582, NAS5237/지원3941, NYS2850/지원2033, AMS4690/지원255. KR지원2341·US지원6229. 이는 이 원본 시점의 분류이며 미래 목록 수가 아니다. KR 주권ST·일반종류0·SPAC N·정지N·관리N·정리매매N·6영숫자 코드만 현재 지원한다. ETF/우선주/SPAC/정지/알 수 없는 종류 및 잘못된 코드는 제외사유를 남긴다. US type2 Stock은 등록 주식이며 보통주 전체 인증이 아니다. USD·제한 심볼 구문·원시장/실시간코드 일치가 필요하다. 시장 간 심볼 충돌은 양쪽을 제외한다. 제외사유는 중복될 수 있어 사유별 합은 제외 종목 수와 다를 수 있다.

각 entry는 provider_symbol/표준 symbol/시장/거래소/통화/종류/지원·이유, source URL, 다운로드SHA256, 해제raw SHA256, 행hash, retrieved_at, 실제 HTTP Last-Modified 또는 null을 보존한다. provider_at/provider_basis_day가 없으면 null이다. HTTP/수집일을 거래 기준일로 쓰지 않는다. KR 기준가·전일거래량·시총은 **목록 우선순위용**이며 최신 가격·실거래대금이 아니다. US에 없는 거래량·시총은 null이다. 이름은 검증 registry에서만 연결한다.

## 명시 설정과 미확인 의존성

`configs/universe-acquisition.example.json`을 명시 선택한 때만 universe 경로를 쓴다. 고정12 입력 또는 Yahoo로 자동 fallback하지 않는다. 기존 RSS 목록은 operator가 유지하여 합친다. 기존 기본 config는 수정하지 않는다.

`configs/universe-eod.example.json`의 universe/version/source_ref, 시장별 requests/seconds/rotation_fraction, registry_max_age_seconds를 설정한다. KIS price contract·기존 자격·grace3600·maxage345600·20완료세션/연구2R·날짜 정밀도는 유지한다. 추가 discovery history만 최대100세션/180일 요청에 포함한다. 기존 추천 기술 입력은 최근20봉으로 유지하며 발견 순위/연구가격이 추천 자격을 대체하지 않는다. 120/252일은 현재 공급자100봉 상한으로 미산정이다. 공시 위험은 미확인이며0으로 평가하지 않는다. 기업행위 비교 근거가 없으면 연구 목표/손절도 미산정이다.

US master의 NASNVDA와 dailyprice DNASNVDA를 구분한다. review-01은 기존 NAS8에 추가된 operator4표본(0120G0, COST/DNASCOST, KO/DNYSKO, BTG/DAMSBTG)을 docs/universe-identity-observations.json에 연결한다. 예제 universe.daily_rsym_rules는 세시장 모두 명시 prefix_master / D를 선택하고 관측근거를 참조한다. 이는 표본 기반 운영 정책 선택이며 전체종목 접속 성공·공식 보증이 아니다. 모든 응답은 요청 원심볼·시장·expected_rsym과 정확히 비교한다. 종가+grace 이전의 최신날짜/요청기간 밖 행은 종전대로 거절한다.

XKRX/NASDAQ(alias XNYS)/XNYS 커뮤니티 달력 규칙을 명시했다. AMS→XASE 세션 근거는 이번 제공 자료에 없어 예제에 넣지 않았다. operator가 실제 설치 버전·시장·시간대·휴일/단축장 대응을 확인한 규칙만 추가한다. 누락 시 해당 가격만 보류한다. GET에서 달력을 생성하지 않는다. 달력은 거래소 실시간 보증이 아니다.

## 예산·순환·복구

초기 예제 KR200/US200 계획 상한, 시장별600초, 시세GET 간격>=1초, 순환 몫50%다. 총400은 GET 상한이며 발견/추천 수 한도가 아니다. 캐시도 계획 슬롯을 사용하므로 실제GET은 더 적을 수 있다. 순환은 처음/가장 오래 전에 시도한 sequence→key, 나머지는 확보 지표·목록 메타·key의 결정적 순위다. 확인된 HTTP시도·캐시 또는 전송결과 unknown에서 sequence를 전진시키며, 첫claim 자체·token/client 사전거절·미시도 유예는 전진시키지 않는다. 영구 실패 대상도 순환 시도에는 포함되지만 추천 성공으로 세지 않는다. 8629지원 대상에 400예산으로 매일 전체 최신 분석을 보장하지 않는다. synthetic KR6/US11 제한2+2,10회차에서 전 대상 첫 시도를 확인했다.

기존1800초 supervisor는 그대로다. 가격1200초 외 master 최대75초·기존 feed 최악300초를 가정하면 분석/게시225초 여유라는 설계 가정이지 실측 보장이 아니다. 실제 목록 규모/cache/DB/CPU 비용에 맞춰 operator가 낮춘 예산부터 확인한다. 새 재시도 loop/timer는 없다. US8/KR4 암묵 회귀도 없다.

canonical 분석DB 경로의 영구 `.universe.lock` flock 하나로 직접/별칭 경로 동시 실행을 막고 파일을 지우지 않는다. run_id+manifest+stable policy를 고정하고 첫 선택 목록을 보존한다. 요청 전 inflight commit→원본 저장→완성 bundle 저장. 중간 중단으로 요청 결과를 모르면 같은 회차에서 재전송하지 않고 unknown으로 끝내며 다음 회차 순환에서 다시 평가한다. 성공 저장 뒤 중단은 같은 원본을 재사용한다. 완성 bundle 재실행은 외부 요청0이며 바뀐 입력 hash는 거절한다. 429 및 업무rate는 기존 host cooldown을 회차 간 보존한다. 확인된 GET 수와 중단 중 wire 결과 미확인 수는 분리한다. legacy_readonly cache만 허용하므로 이 경로의 tokenPOST는0이다.

캐시는 원래 source/raw hash/거래일/수집시각/registry/calendar receipt를 유지한다. 현재 registry의 같은 종목 의미, 저장된 과거 registry, 같은 안정 달력 규칙 및 해당 모든 세션의 일치, KIS 원문 재파싱과 현재 freshness를 모두 통과해야 재사용한다. source시각/정책을 새로 꾸미지 않는다. 캐시 원본을 가져온 시각이 새 분석시각이 아니며 stale은 성공 수에 들어가지 않는다.

## 커버리지와 게시

같은 candidate/run_id의 `universe_coverage`는 시장별 발견, 목록지원, 응답소속미확인, 예정, 확인된GET, 결과미확인, 새성공, 캐시, 실패, 유예, 미분석, 현재유효가격 누적,80봉 분석가능/후보, 자격보류/탈락/최종추천과 원래 거래일을 갖는다. `planned=success+cache_reused+failed+deferred+request_outcome_unknown`. `unprocessed_this_run=supported-(success+cache)`. `unprocessed_latest=supported-latest_valid_price_coverage`. GET 수는 상태 합계와 다른 집합이며 캐시·요청 전 실패/유예는GET0이다. `identity_unavailable`은 목록 지원 중 요청 소속 계약 부족한 집합으로 미분석에도 포함된다.

발굴 후보는 기존 recommendation_not_eligible를 우회하지 않는다. `qualification_hold`는 정상 조건미달, 다른 검사 제외는 blocked이며 미수집 대상은 둘에 합치지 않는다. 정상0/실패/unknown을 유지한다. 전체 최신 가격 캐시와 **현재 회차의 전체 최신 분석**은 다르다. 후자는 모든 지원 종목의 검증가격과 현재 회차 자격검사가 실제 존재할 때만 true다.

기존 짧은 조회DB publication transaction에서 추천과 coverage를 함께 공개한다. 포인터 직전 오류/새 회차 실패는 마지막 유효 추천을 보존한다. 실패한 최신 시도 범위와 이전 current가 다르면 UI가 다른 회차임을 표시하고 원래 게시시각을 유지한다. 조회/인증/정책 설정 외 GET은 쓰기·수집·분석을 하지 않는다. 20목록/검색/상세 복귀 및 추천 가격·출처는 유지한다.

## 명시 이관·롤백

기존 분석 DB만 대상으로 `python -m terminal.cli --root <project-root> init-universe`를 실행하면 universe_*6테이블을 추가한다. 원자료/원장 변환·삭제·VACUUM은 하지 않는다. 조회 DB DDL은 바꾸지 않는다. CLI는 root/state/terminal/analysis.sqlite3와 read.sqlite3, root/configs/terminal-policy.json을 사용한다. **정책 파일 교체만으로 끝내지 말고** 같은 새 정책으로 `python -m terminal.cli --root <project-root> set-policy`를 실행해 조회 DB active hash도 바꾼다. 미검증 새 정책을 기존 유효 게시처럼 표시하지 않는다.

운영 변경은 operator만 한다. 이전126소스·원래 config/active policy/DB backup을 먼저 보존한다. rollback은 이전소스+원래input/policy와 그 policy의 set-policy를 함께 복구한다. 추가 analysis metadata는 그대로 두어도 구버전에서 읽지 않는다. DB전체 덮어쓰기나 과거 게시/원장 재생성은 하지 않는다. 기존일일cycle만 전환하며 구형14cron/Mac 작업을 재개하지 않는다. 실행 명령·격리 재현·고정 hash는 이번 OPERATOR.md를 따른다.


## review-01

UR-01은 공식 ST+preferred0 2604개/영숫자56개를 독립 oracle과 전행 대조했다. 56개는 숫자regex만으로 빠지지 않으며 다른기존조건을 통과한25개를 복원했다. 최종 KR2341/US6229 지원 수는 위험필터 적용 후이고, 2604/6689 공식 종류 분모와 다르다. 관리/정리매매는 원필드·raw Y/N/기타·yes/no/unknown을 risk_flags로 보존한다. KR은 management/liquidation/halt/SPAC가 모두 명시 no인 경우만 지원한다. 알려진 관리85·정리5(중복4) 기존지원 위험86개를 제외했다. 미국의 없는 플래그는 unknown이며 해당시장 전체를 임의 위험/무위험으로 판정하지 않는다. 공시위험 unknown은 이 알려진 master 경고를 덮어쓰지 않는다. registry v2부터 이 필드를 검증하며 v1의 위험 증거 없는 KR cache를 승격하지 않는다. 이전 기록을 다시 써서 플래그를 삽입하지 않는다.

UR-03: KIS Client.failed는 HTTP/auth/business/document/transport 실패 후 회차 내 sticky다. 다음 종목 claim 전에 확인해 provider_stopped/deferred를 기록한다. 이 종목들은 GET0·순환sequence불변이다. token/cache 거절도 GET0/deferred다. 전송 후 transport 실패는 GET시도1·unknown이고 원격 처리결과를 꾸미지 않는다. 성공 HTTP 이후 일봉 파서의 종목별 소속/시점 오류는 해당 종목 failed이며 클라이언트가 정상인 다른종목은 계속 검증할 수 있다. 429는 기존 host cooldown이 우선하며 tokenPOST/재시도loop를 추가하지 않았다.

UR-04: universe_names가 저장된 registry와 이번 selected 최대400개에서 정확한 국문/영문 이름만 사용한다. 원래 수동 회사최대400/별칭은 유지하고 합친 동적규칙은 최대800회사·회사별최대11이름·전체800000bytes다. 일반 policy는 회사400/이름9 상한이다. 짧은이름/티커와같은이름/일반종류명은 자동추출에서 제외하며 동명다종목은 ambiguous로 남긴다. 임의 브랜드/티커 추정은 없다. 규칙에는 registry/run/entry/원문행hash/수동mappinghash를 고정한다. acquisition은 이름이 붙기 전의 원문을 보존하고 registry대상이 확정된 뒤 attach, producer는 같은bundle규칙, service는 저장registry/specs에서 규칙을 재생성해 비교, analysis는 그 검증된 context로 원문 언급을 독립 재추출한다. producer만 mapping을 바꿔도 게시할 수 없다. 이전 게시/원문을 수정하지 않으며 현재 정확이름이 없는 기사까지 커버한다고 주장하지 않는다.

운영자는 v2 policy를 선택할 때 새 version과 readDB set-policy를 함께 갱신한다. 같은 version의 다른hash는 여전히 거절한다. review-01은 추가 DDL 없이 CR013의6metadata테이블을 재사용한다. v1 registry와 성공cache/원문/시도는 보존하며 새회차에서 v2로 다시 검증한다. 새 관측접두규칙은 연결됐지만 XASE 달력의 실제 검증, Ubuntu·Chrome·배포·실제 제한회차는 operator에게 남는다.
