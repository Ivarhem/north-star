# CR-013 종목 발굴·전체 범위 선별 복원 — 2026-09-15

## 승인과 목적
사용자는 기존 전체 종목 분석 로직이 사라졌는지 확인한 뒤 “진행해 줘”로 누락 기능 복원을 승인했다. 고정 KR4/US8 시범 입력이 운영에 남았고 구형 DB 전체 스캔/발굴을 새 구조로 이관하지 않은 것은 마이그레이션 누락이다. 새 사업/새 Goal/전면 재감사를 시작하지 않는다. 같은 Native Goal의 유일한 제품 작성자로 PRD부터 실제 구현·관련 검증·고정 인계까지 연속 수행한다. 소단계마다 기록하되 반복 승인 대기로 끝내지 않는다. 운영자가 이어서 독립 검증·전환·실제 회차 확인한다.

W=/Users/ivarhem/projects/north-star/experiments/pt-daily-publication-20260908
B=/Users/ivarhem/backups/polestar-pt-daily-publication-20260908
현재 product=W/paper-trader. 정본 docs/PRD.md에 CR-013/PT-002/003/008/010 및 종목 범위 요구를 추가하고 현재 안내·작업 범위를 갱신한다. 오래된 CR012의 ‘12종목만/선정 입력 불변’ 제약은 이 복원 범위에서 대체된다. 실제 운용 한도나 실거래 승인을 창작하지 않는다.

## 확인된 기준선
- W/PRICE_RECOVERY_OPERATOR_ACCEPTANCE.json이 최신 운영 근거다. CR012 compat 고정본 126파일은 terminal-20260915-kis-reviewed-01에 배포됐고 실제 시세12 성공/추천US4/국내4 정상 조건미달. Native 합성 완료와 운영 결과를 구분한다.
- 공식 목록은 artifacts/universe-restoration-20260915-01/evidence/official에 operator가 TLS 검증을 유지한 공개 GET으로 확보했다. download-receipt.json은 URL/HTTP시각/hash를 기록한다. kospi_code.mst.zip, kosdaq_code.mst.zip, nasmst.cod.zip, nysmst.cod.zip, amsmst.cod.zip 및 공식 파서 예제3개다. 이 파일을 읽어 실제 포맷/개수를 검증한다. Native는 네트워크·자격정보·운영시장 호출을 하지 않는다.
- 기존 재사용 후보7개와 원문 hash는 evidence/legacy/manifest.json에 있다. universe_scout/curator는 price_bars에 들어온 모든 일봉 종목을 순회했다. 과거 거래소 전 상장종목의 실제 전수 수집까지 입증된 것은 아니다. universe_discovery의 넓은 static seeds도 전 시장 명부가 아니다.
- 구형 scout는 최소80봉, 20/60/120일 변화·거래량·고점거리 등으로 순위를 만들었다. 252봉이 없는데 252일고점이라고 쓰거나 공시 부재를 위험0으로 보는 결함은 재현하지 않는다. 구형 funnel은 서로 다른 latest.json/결측0을 섞었으므로 구조를 재사용하지 말고 기능을 같은 run/generation에 통합한다.
- 새17:10KST daily cycle은 활성 상태다. 기존 Ubuntu14cron/Mac paper-trader-ops는 계속 중지한다. 분석/조회DB·실제 기록·인증·보호성 watcher·CR011 UI·시세 원본/달력/TTL/429·모의/주문 경계는 유지한다.

## 구현 계약
1. **공식 목록과 종목 registry**: 국내 KOSPI/KOSDAQ, 미국 NAS/NYS/AMS 전체 파일을 파싱한다. source URL, download/raw hash, 조회시각, provider가 실제 제공한 시각/기준일의 유무, 시장/거래소/원심볼/표준심볼/통화/종목유형/지원여부와 제외사유를 저장한다. 조회시각·HTTP Last-Modified를 거래 기준일로 꾸미지 않는다. 국내 주권 ST·보통주를 구분하고 ETF/우선주/SPAC/거래정지 등은 명시적으로 분리한다. 미국 type2 Stock은 ‘등록 주식’이며 보통주 전체라고 확대하지 않는다. 잘못된 시장·중복·심볼충돌·알 수 없는 종류는 명확히 처리한다. 고정 KR4/US8 membership과 전체12 제한을 validated registry/policy 기반의 명시적 지원 범위로 교체하되 임의 URL/계좌/주문 권한을 열지 않는다.
2. **안전하고 재현 가능한 공개 master 수집**: 정확히5개 공식 HTTPS URL만 allowlist로 묶고 TLS 검증, 응답/압축/해제 크기·멤버명·인코딩·필드수·중복 검사를 적용한다. extractall/TLS disable/외부 코드 실행은 금지. KR 고정폭 길이는 시장별 다르고 US TSV는 헤더 없는24필드이며 빈 필드를 보존한다. 실제 원본과 공식 파서 정의로 확인한다. 부분 다운로드/포맷변경 시 완전한 새 registry로 위장하지 않고 마지막 검증본·시각·실패를 유지한다. 새로운 KRX 키를 요구하거나 Yahoo/Naver 우회 수집을 붙이지 않는다.
3. **넓은 선별 + 정밀 분석의 분리**: 전체 등록 종목에 저비용 목록/품질/지원 범위 선별을 적용하고 검증된 후보의 일봉을 기존 KIS GET으로 수집한다. 국내 master 기준가/전일거래량·시총은 목록 선별용이며 현재가·실제거래대금·확정일봉으로 게시하지 않는다. 미국 master에는 거래량/시총이 없으므로 생성하지 않는다. 순수 지표·품질·랭킹·후보/보류·탈락 사유를 작은 모듈로 이관한다. 실제 확보 봉수 내 20/60일 수익률·거래량 변화 등의 구형 기능을 활용하되 120/252일이 부족하면 미산정이다. 기존 추천 자격을 낮춰 KR을 억지로 추천하지 않고, 새 후보가 기존 독립 source/time/quality/risk/counterevidence/integrity 검사를 통과해야 최종 추천이 된다. 누락된 공시나 위험자료는 확인0이 아닌 미확인이다. 연구목표/손절을 선정 입력으로 쓰지 않는다.
4. **유한한 수집·지속적인 범위 확장**: 시장별 설정 가능한 요청/시간 예산, 재현 가능한 순위 및 순환 커서, 성공 자료 캐시·최신성 검사로 하루 한 회차에 통합한다. 같은 상위 소수만 영구 반복하거나 KR4/US8으로 조용히 fallback하지 않는다. 초기 운영안은 KR/US 총400이하 시세GET·1초이상 간격·기존1800초 supervisor 안에 완료 가능한 범위에서 정하고, 시장별 배분/순위와 미분석 종목 순환 몫을 명시한다. 이것은 추천수 제한이나 종목발견수 제한이 아니다. 필요 이력은 공급자 최대100봉 내에서 받아 충분한 실제 거래일이 있을 때만 계산한다. 캐시 재사용은 원시 기준시각/출처·평가시각을 분리하고 stale을 새 분석 성공으로 세지 않는다. 429/업무rate/토큰만료/시간초과는 기존 보호대로 중지·기록하며 retries/토큰발급/다른 공급자로 우회하지 않는다. 커서는 조회 GET에서 변경하지 않고, 중단/재시도에도 누락·굶주림과 중복 요청을 통제한다. ‘전체 일봉 최신분석 완료’는 현재 공식 대상 대비 미처리 차집합이 없을 때만 표시한다.
5. **분석DB→조회DB 원자게시와 UI**: 같은 run/generation 기준으로 시장별 발견 전체, 지원 대상, 이번 예정, 실제 요청, 캐시 재사용, 성공/실패/유예/미분석, 분석 가능, 후보/보류/최종 추천 수와 주요 제외사유·원본시각·마지막완료를 연결한다. 단계별 분모/중복 관계를 명시해 합계가 맞도록 한다. 전체 목록 확보와 정밀 분석 커버리지를 구분한다. ‘0’과 미확인/실패, ‘정상추천0’과 입력실패를 구별한다. 추천목록/상태·관련 이슈/급등주 연결·가격/근거/전체목록·검색·상세/복귀·공통 터미널 UI를 보존한다. UI에 시장별 범위와 현재 분석수가 간결하게 보이고 조회는 분석을 시작하지 않는다. 분석 중/실패 시 마지막 완료 데이터는 원래시각과 함께 조회된다. 범위 정보와 추천이 다른 회차로 섞이면 그 사실을 표시하거나 게시를 거절한다.

## 소단계·완료 판정
U0: PRD 변경·기존기능→새 모듈/대체/의도적 제외 표, 공식 실제파일 포맷·집계·운영비용 가정 확정.
U1: registry/parser·안전한 master 수집·명시적 동적 종목권한/계약 구현 및 검증.
U2: 후보 선별·유한수집·커서/캐시·현재 독립 자격 연결·회차 커버리지 및 원자 게시 구현.
U3: 실제 renderer UI/readonly API·마이그레이션/운영입력·통합 합성검증·최종 고정 후보.
각 소단계 완료시 UNIVERSE_RESTORATION_PROGRESS.json에 updated_at/last_code_change_at, 실제 완료/진행중1개/다음/차단과 검사근거를 기록한다. 코드가 없이 문서만 생겼으면 구현 완료로 표기하지 않는다. 첫 구현 이후 계속 진행한다. 필요한 일반 구현선택은 책임지고 결정한다.

검증: 실제다운로드5파일 parser의 전체행/포함/제외 대조와 합성 깨진ZIP/필드/중복/시장/시간; 국내4초과·미국8초과 후보가 실제 acquisition→분석→원자게시→GET/UI로 흐르는 통합 fixture; 예산/순환공정성/중단·재개/동일회차 재처리·캐시 최신성·429·정상0/부분/실패/이전게시 유지; 동적 KIS원심볼과 요청시장/rsym/source소속 위조거절; 읽기 GET의 무실행·무쓰기/auth; 단계별 분모/사유와 실제 renderer. 테스트는 필요한 경계 위주로 하고 전체 프로젝트 감사/전수검사를 반복하지 않는다. 실 Chrome/육안 수용은 기존 정책상 미완료이며 우회 실행하지 않는다. Node 합성 renderer 검증을 시각수용으로 부르지 않는다.

최종 artifacts/universe-restoration-20260915-01/final-candidate/source, source-manifest.json, source.tar.gz, changed-files.json, validation-results.json, OPERATOR.md와 UNIVERSE_RESTORATION_REPORT.md를 고정한다. 운영자는 기존 배포126파일 기준 diff·Ubuntu 독립 검사·새 input/policy/DBmetadata(필요시 set-policy)·guarded 전환·실제 제한회차·웹 범위 확인을 한다. 운영자료 DB를 덮어쓰거나 과거 원장을 재생성하지 않는 마이그레이션·역방향 호환/롤백 계약을 제공한다. 새정책 파일만 교체하고 readDB의 active policy를 빠뜨리는 결함을 반복하지 않는다. Native가 operator 검증/배포/실제 범위/성과를 완료로 기록하지 않는다.

## 권한 경계
Native는 W 안의 상품코드·합성 검사·공개 내려받은 evidence만 사용한다. 운영호스트/시장/모델 호출, 실제자격파일·token cache 읽기, token POST, 계좌/주문, Telegram/메일, 서비스·예약 변경, 다른Goal·counter·승인원장·tokenBudget 변경은 금지한다. 운영자는 이미 승인된 시세 전용 credential/cache 경로를 유지한다. Native 구현이 끝나면 같은 Goal complete로 고정 인계한다. 운영 반영/실제검증은 root operator가 현재 사용자 승인으로 계속 이어간다. 구형14배치 부활이나 새 경쟁 제품 작성자는 만들지 않는다.
