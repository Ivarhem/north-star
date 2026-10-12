# M5 실제 운영 연결에서 확인한 결함 보완
사용자는 전체 재설계/구현 및 기존 UI·기능·구성 교체를 승인했고, 지금 “다음 스텝 진행해 줘”, 추가로 “UI 반영 및 배치 재개까지 이어서 진행해 줘”라고 요청했다. 같은 Native Goal의 좁은 M5 구현 보완이다. M0 전체감사나 기존14작업 체계 복원을 반복하지 않는다. 제품코드 작성자는 여전히 이 Goal 하나다. operator는 별도 고정 후보만 검증/운영 연결한다.

최종43개 후보는 operator가 Mac/Ubuntu 별도경로에 고정했다. Ubuntu Python3.12에서 PT_TEST_REAL_PROCESS_METADATA=1 전체48검사 통과(실제 ps·Linux subreaper·소유자/자식/손자 종료 포함), Mac Node17·actualChrome28·실제 native200%7검사 통과. 이미 통과한 내용은 운영 완료를 뜻하지 않으나 같은 큰 검사를 계속 다시 돌릴 이유도 없다. 아래 실제 누락을 수정하라.

## F1. 32GiB 운영 DB에 현재 이관은 부적절
실측 main paper_trader.db 34,556,915,712bytes/31tables/WAL, 별도 evidenceDB40,890,368bytes/7tables. 가용공간155,617,710,080bytes. 운영 데이터 내용은 제공하지 않으며 읽을 권한도 이 worker에 없다.
현재 migration.py는 모든셀을 typedJSON으로 다시 저장하고 digest리스트로 모든행해시를 누적, history_projection은 테이블전체행을 리스트로 만든다. 32GiB 입력에서 메모리/저장/시간이 과도하며 전체자료 이관을 무조건 웹전환 전 조건으로 세우면 사용자 작업이 막힌다.
원래 자료를 그대로 보존하는 일관된 SQLite backup 사본은 operator가 별도 운영 archive로 만든다. 새제품은 명시적 archive 등록/메타데이터와 필요한 과거화면의 페이지단위 읽기 또는 제한투영을 지원하도록 수정한다. archive는 불변 읽기 전용 과거조회원이며 분석DB와 공유하는 writable입력이 아니다. 새 분석DB로 전체행/JSON을 재복제하지 않아도 원본의 opaque테이블·타입·정정관계가 손실없이 보존되어야 한다. main과evidence두자료를 구분하고 동시에원자적스냅샷이었다고 주장하지 않는다.
페이지 최대행수/메모리경계/안정된cursor·정렬/취소·재시도와사본정체성검사를 구현한다. 공개역사필드는기존허용범위만,계좌/원문확대출력금지. 조회가수집/분석/쓰기실행하지않게하라. 명시적등록명령과Web설정/CLI/MIGRATION_RUNBOOK·검사를갱신하고,대용량모양합성검사에서전체fetchall/행해시리스트/무제한JSON목록이없음을확인한다. 실제32GiB사본은worker에서읽거나생성하지않는다.

## F2. 실제 추천/급등주 생산 경로 완결
새acquisition은RSS/Atom·파일만연결했고 price_contracts/calendars={}이며, producer는외부gate_assessments를전달할뿐 실제평가자가없다. acquisition→bundle에서는그필드도유실된다. 이대로예약만켜면추천기능이계속비어있는구조다.
사용자가구형조직/위원회구조보존을요구하지않았다. 독립적으로실행되는작고검증가능한자격평가모듈을구현하여 실제이회차의입력·출처·원본해시·시각·정책·품질·가격/변동·반증/부족근거·무결성을평가하고근거와이유를기록하라. 예전출력을pass로재포장하거나입력측통과boolean을신뢰하거나gate없이기술점수만으로승격하면안된다. 기존역할명은실제하는검사의의미와일치시키며 가상의LLM위원회/승인으로보이게하지말라. 필요한보호조건을충족할수없다면그항목만실제이유로보류하고다른범주에게전파하지않는다. 조건충족합성양성/위조/실패/정상0/가격부족의실제생산→평가→게시통합검사를포함한다.
공개시세를읽는명시적수집어댑터를RSS와동일한입력계약에연결하라. 예:기존yfinance와같은Yahoo chart의dailybar/명시적파일교환. operator가source/symbol/market/거래소timezone와가격유효기간/거래세션근거를설정한다. 원래관측시각·거래일·미완성bar제외·공급자지연/미확인·단위와시장소유를보존한다. API에세션/정책근거가없다면임의fresh판정금지. sourcecontract와calendar 설정스키마/오류를명확히문서화하여operator가실제응답근거로연결할수있게한다. 범위를제한한tickers/configurablelimit로자원통제,네트워크는mock응답만테스트하며worker가실제조회하지않는다.

## F3. 이슈 설명의 실질적 내용과 UI 이력 문구
현재모든기사가거의그대로facts에들어가고 동일한“기사발표→후속확인→가격관측”문구가events에복제된다. 사용자가원하는사건의연결을분석한것처럼보이면안된다. 원문제목/본문에서실제로추출할수있는사건·주체·시각·근거를간단히정리하고, 같은주체/주제/연관종목의서로다른사건을시간순으로연결한다. 관측된가격변화가있으면그관측과원문시간을함께보여주되동시발생과인과가설을구분하라. 근거없는관계는만들지말고정보부족을명확히표시한다. 모델호출없는첫버전의규칙기반한계도제품문구에서정직하게설명한다. 기존UI크기/토큰은이미실브라우저통과했으므로의미없는전면변경금지.
작은문구보완: 과거거래buy/sell·숫자·ISO시각을공통한국어/숫자/시각formatter로표시. 관련추천/급등주링크에범주표시하여같은항목처럼보이지않게하라.

## 범위와 산출물
기존운영은Caddy의/paper-trader[/]→/paper-trader/monitor리디렉션,strip_prefix→127.0.0.1:8000. 새UI는루트이므로operator가리디렉션/upstream도전환한다. 인증은pjtmgr POSTlogin(login_id/password),GETme permissions계약,기존로컬PBKDF2사용자형식이다. 이worker는Caddy/systemd/운영auth/DB/자격증명/계좌/원장/실시세/모델/메시지/서비스/cron에접근/변경하지않는다. 사용자호스트환경이이미있다는것만근거로권한을확대하지않는다.
W의최종43개 source-manifest와M4-final-fixed-release를수정전기준으로보존하고 새 M5-fixed-candidate manifest/patch/source bundle·관련검사·변경영향표를제공하라. WHOLE_REFACTOR_PROGRESS.json을현재M5보완상태로즉시갱신하고 last_code_change_at/완료소단계/진행하나/다음/실제blocker를남겨라. F1→F2→F3를소단위로끝내며계속진행한다. 최종고정후operator에게인계하되배포/예약재개완료라고보고하지않는다.
