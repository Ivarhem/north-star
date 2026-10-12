# 사건의 흐름 · AI와 반도체

공개 기업 발표에 근거한 한국어 사건 타임라인과 배경 읽기 도구입니다. **2025~2026년 과거 사례 2개 흐름·6개 사건·4개 직접 참조**를 담았습니다. 오늘의 뉴스, 최신 모니터링, 독립 실적 검증, 투자 조언 또는 시세 서비스가 아닙니다.

## 바로 보기와 실행

완성된 [오프라인 HTML](app/dist/index.html)을 브라우저의 **파일 열기**로 열면 됩니다. macOS Finder에서 파일을 더블클릭해도 됩니다. JavaScript는 켜져 있어야 합니다. 화면·데이터·스타일에 서버, fetch, CORS, CDN, 외부 폰트가 필요하지 않습니다. 원문 링크를 방문할 때만 인터넷이 필요합니다.

아래 명령은 이 작업공간의 루트에서 실행합니다. Node **v24.15.0**으로 검증했습니다. 외부 의존성이 없으므로 npm install을 실행할 필요가 없습니다.

~~~sh
npm test
npm run build
~~~

현재 저장소에는 seed, 표제·배경 정정, Oracle 부지 범위 정정이 순서대로 수용돼 있습니다. 현재 패킷을 다시 넣어 무변경을 확인할 수 있습니다.

~~~sh
npm run import -- app/packets/scope-correction.json
npm run build
~~~

처음부터 별도 로컬 데이터 디렉터리에 재현하려면:

~~~sh
npm run import -- evidence-seeds.json --store app/review-data
npm run import -- app/packets/reviewed-update.json --store app/review-data
npm run import -- app/packets/scope-correction.json --store app/review-data
npm run import -- app/packets/scope-correction.json --store app/review-data
npm run build -- --store app/review-data
~~~

마지막 명령은 app/dist/index.html을 해당 저장소로 다시 만듭니다. 기본 자료로 돌아가려면 npm run build를 실행합니다. 이미 정정된 저장소에 옛 seed나 reviewed-update.json을 넣으면 revision 역행으로 거부하는 것이 정상입니다. 위 초기 재현 순서는 비어 있는 app/review-data에서 시작합니다. 기존 이력은 삭제하지 말고 다른 작업공간 내부 경로를 선택하십시오.

## 읽고 검토하기

- 흐름 선택에서 Stargate와 NVIDIA 미국 생산을 이동합니다. 타임라인은 오래된 사건부터 읽습니다. NVIDIA 후속 두 사건은 모두 초기 계획에서 갈라집니다.
- 날짜는 발표일·발생일·예정일을 구분합니다. 시각을 모르면 미확인으로 표시합니다. 미래 계획 대상일은 발표 날짜와 별개이며, 예정 사건은 마지막 발생/발표 날짜에 포함하지 않습니다.
- 연결의 **근거 펼치기**에서 관계 유형, 앞뒤 사건 링크, 근거 설명·원문 위치·제한·출처를 확인합니다. 직접 참조는 경제적 인과 증명이 아닙니다.
- 직접 참조는 파란 실선, 귀속된 해석은 황색 파선, 동시발생·시간적 선후는 황색 점선이며 각각 글자 라벨이 있습니다. 실제 표본에는 직접 참조만 있습니다. 다른 유형은 합성 테스트로만 확인했습니다.
- **배경 읽기**는 같은 사실과 출처로 문맥을 설명합니다. 별도 일일 기사 생성이나 공개 게시 기능은 없습니다.
- **최근 반영 내용**에는 직전 수용 스냅샷 대비 추가·정정·출처·검토 정보가 나옵니다. 표시 시점은 이번에 자료를 알거나 정정한 시점입니다. 과거 사건이 방금 발생했다는 NEW 표시가 아닙니다.
- 최초 데이터, 동일 입력 무변경, 빈 흐름, 잘못된 데이터, 실패한 import 후 마지막 정상 자료, 검토 후 7일 초과 상태를 구분합니다. 과거 표본을 재입력해도 검토일이 새로워지지 않습니다.
- 시장 관찰은 **제공 불가**입니다. 값 없음에 0, 0%, 임의 수익률을 넣지 않습니다.

표시 정렬은 하나의 일관된 전체 순서를 사용합니다. 시각과 시간대가 명시된 사건은 실제 UTC 시각으로 비교하므로 현지 날짜가 달라도 순서가 뒤집히지 않습니다. 날짜만 있는 사건은 그 날짜의 UTC 표시 칸 시작에 배치합니다. 같은 표시 위치에서는 day 자료를 먼저, 이어 안정 ID 문자 순으로 놓습니다. **이 날짜 칸은 배치 규칙이며 실제 발생 시각이 아닙니다.** event_time은 null로 보존합니다. 관계의 시간 검증은 표시 정렬과 별개이며, 같은 날 시각이 불명확하면 화면 순서로 temporal 선후를 확정하지 않습니다. 원문 직접 참조는 별도 근거로 판단합니다.

2026-09-08 범위 정정에서 Oracle 계약 연결을 신규 5곳 중 Oracle 개발 3곳으로 한정하고, 나머지 2곳은 SoftBank·OpenAI 사업임을 명시했습니다. 기존 약 7GW의 전체 계획 용량 설명은 유지했습니다. 사건의 날짜 2025-09-23은 그대로이며, 시스템이 이 정정을 수용한 시점은 2026-09-08입니다. [공식 원문](https://openai.com/index/five-new-stargate-sites/)

390px용 단일 열과 데스크톱용 두 열 CSS, 본문 16px·보통 라벨 14px, 44px 이상 버튼, 기본 select/details/summary, 본문 건너뛰기와 명시적 focus 스타일을 구현했습니다. **이 환경의 Chrome은 SIGABRT로 종료되어 실제 픽셀 레이아웃·첫 화면·브라우저 키보드·스크린리더 검증은 아직 확인하지 못했습니다.** Node DOM 계약 테스트는 레이아웃 엔진이 아닙니다.

Chrome 실행이 가능한 검토 환경에서는:

~~~sh
npm run qa
~~~

macOS 기본 Chrome 경로를 사용합니다. 다른 위치라면 EVENT_FLOW_CHROME 환경변수에 실행파일 경로를 지정합니다. 이 명령은 임시 프로필을 app/ 안에 만들고, CDP pipe를 사용해 오프라인 390×844/1280×900 화면과 탐색·키보드·상태를 검사한 뒤 브라우저를 종료합니다. 인터넷 요청은 차단합니다. 성공 시 app/qa/에 스크린샷과 browser-report.json을 기록합니다. 현재 browser-report.json은 **not_verified**이며 성공 스크린샷은 없습니다. 수동 검토도 390px에서 첫 사건 요약, 가로 스크롤, Tab/Enter, 연결 펼치기, 두 흐름 전환, 원문·사건 링크를 확인하면 됩니다.

## 검토 패킷 import 계약

app/packets/scope-correction.json이 현재의 완전한 입력 예제입니다. 앞선 reviewed-update.json과 원본 evidence-seeds.json은 보존했습니다. seed는 원래 스키마를 확인한 뒤 normalizeSeed로 변환합니다. prepare-scope-correction.mjs는 당시 수용된 edge/event/flow revision 1/2/2에서만 만드는 일회성 생성기입니다. 이미 반영된 상태에서는 생성기를 재실행하지 말고 정정 패킷을 그대로 사용합니다.

새 패킷은 **전체 스냅샷**, schema_version: event_flow.packet.v1입니다. 키 정의와 검증은 app/src/schema.mjs에 있습니다.

| 부분 | 요구사항 |
|---|---|
| review | reviewed_on, reviewer, method. 검토 주체·방법의 기록이며 전자서명이나 자동 사실검증이 아님 |
| sources | 고유 ID·revision, HTTPS URL, 기업명·제목, 실제 게시/갱신/검토일, 권리 review_required |
| events | 안정된 ID·revision, 날짜·정밀도(day/minute), 날짜 근거, observed/planned, 짧은 자체 요약·한계·출처 ID |
| edges | 실제 사건 끝점, 지원 유형, evidence_source_ids·근거 위치·자체 요약, causal_claim:false |
| flows | 최대 3개, 사건/연결 ID 소속, 배경 문단·미확인 질문 |
| market_data | v1은 unavailable 및 prices/returns:null만 허용 |

date_basis가 explicit_event_date_in_two_company_sources이면 실제 참조 출처가 2개 이상이며 서로 다른 게시자여야 합니다. 게시자 문자열의 유니코드 표기·대소문자·공백 차이는 정규화해 같은 이름으로 비교합니다. 동일 게시자의 두 출처나 한 출처는 거부합니다. 게시자 별칭의 실체나 날짜의 의미적 진실을 인증하는 검사는 아니므로 검토자가 기업 정체성과 원문을 확인해야 합니다. 기존 NVIDIA/Wistron 두 출처 사례는 통과합니다.

지원 관계는 direct_reference, attributed_interpretation, co_occurrence, temporal입니다. 직접 참조에는 후속 사건의 출처를 포함한 근거와 same_program_explicit_follow_up이 필요합니다. 해석에는 attributed_to, attributed_account, 한계가 필요합니다. 시간 관계에는 time_only와 한계, 동시발생에는 두 사건을 포함하는 observation_window가 필요합니다. 흐름 간 참조는 v1에서 지원하지 않으며 거부합니다.

기존 ID를 수정하면 revision을 **정확히 1 증가**시키고 correction_note를 기록합니다. ID 변경이나 기존 ID 삭제는 지원하지 않습니다. 철회가 필요한 사실은 같은 ID를 유지하고 제목·요약·한계를 정정하십시오. 기존 사실과 출처는 이전 스냅샷에서 보존됩니다. 새 ID는 revision 1입니다. 새로운 현실의 사건을 넣기 전에는 사람이 원문·날짜·관계·권리를 검토해야 합니다. 스키마 검증은 문장이 사실이라는 인증이 아닙니다.

~~~sh
npm run import -- app/packets/검토된-다음-패킷.json
npm run build
~~~

입력은 2MB 이하 JSON이며 경로는 작업공간 내부여야 합니다. 심볼릭 링크는 거부합니다. 모든 문구는 untrusted text입니다. DOM textContent로 삽입하고, HTML export JSON의 <, >, &, 유니코드 구분자를 이스케이프합니다. 입력으로 셸 명령·설정·행동 권한을 변경할 수 없습니다. URL은 HTTPS만 허용하고 자격증명이 든 URL도 거부합니다. 본문 전체·이미지·비밀을 넣지 마십시오.

## 원자성, 이력, 실패와 복구

app/data/accepted.json 한 파일에 현재 packet·SHA-256·수용 시각·변경 기록과 이전 스냅샷을 저장합니다. 검증을 마친 뒤 같은 디렉터리의 임시 파일을 fsync하고 rename으로 교체합니다. 읽는 쪽은 완전한 이전 또는 새 스냅샷을 읽습니다. 해시는 손상 검사이며 외부 작성자를 인증하는 서명은 아닙니다.

동일 입력은 데이터 파일과 수용 시각을 바꾸지 않습니다. 레코드 배열 순서만 달라도 동일하게 처리합니다. 실행마다 app/data/receipts/에 상태(initial/updated/unchanged/failed/busy), 건수, 시작·종료 시각, 실제 처리 밀리초, 입력 해시를 기록합니다. operator_review_time_ms:null은 사람의 검토 시간을 자동 측정하지 않았다는 뜻입니다.

잘못된 입력은 exit 1, 이전 데이터 유지, 실패 영수증 보존입니다. build는 수용 데이터만 사용하므로 실패 입력이 화면에 섞이지 않습니다. 마지막 시도의 실패 안내를 HTML에도 반영하려면 실패 후 npm run build를 실행합니다. 영수증 기록이나 commit 직후 파일시스템 오류가 나면 accepted.json의 실제 commit 상태를 우선 확인하십시오. 데이터 파일이 정본이고 영수증은 시도 기록입니다.

.import.lock을 wx로 열어 겹치는 import를 거부합니다. 강제 종료로 남은 잠금은 자동 만료시키지 않습니다. 해당 프로세스가 더는 실행 중이지 않은지 확인한 뒤 **이 작업공간의 해당 lock만** 수동 제거하십시오. 손상된 저장소를 자동 덮어쓰지 않습니다. 복구는 import를 중지하고 accepted.json 전체 백업을 복원한 후 build합니다. 평상시 정정은 새 revision을 사용합니다.

실제 실패 보존/재실행/재현 빌드를 다시 검증하는 명령:

~~~sh
node app/scripts/verify-import-build.mjs
~~~

이 검증은 현재 accepted.json에서 정상 패킷을 app/qa/accepted-replay.json으로 추출하고, 별도 고의 오류 패킷을 만듭니다. 오류 입력을 거부한 뒤 정상 현재 패킷을 재입력하며 accepted.json의 바이트 불변을 확인합니다. 오래된 정정 패킷을 하드코딩하지 않습니다. failed와 unchanged 영수증을 모두 남깁니다. 결과는 app/qa/import-build-verification.json입니다.

## 검증 결과와 파일

2026-09-08 후속 검토 결과: **59 tests passed, 0 failed**, Node runner 1,427.357625ms. 집중 회귀 테스트는 7개 통과, 493.684625ms입니다. 데이터 검증·시간대 경계·혼합 정밀도 정렬의 추이성·두 게시자 근거·정정·실제 과거 사건 추가·중복 방지·원자적 보존·잠금·시세 누락·출처 문자열 주입·오프라인 번들 실행·화면 탐색과 상태를 포함합니다. 실제 브라우저 QA는 사용자 지시에 따라 다시 실행하지 않았고 기존 SIGABRT 보고서를 그대로 보존했습니다. UI 픽셀 레이아웃은 미확인입니다.

집중 테스트 및 이번 검토의 기존 자료 보존 확인 명령:

~~~sh
node --test app/test/review.test.mjs
node app/scripts/verify-review-preservation.mjs
~~~

보존 검증은 이번 검토 직전의 해시 기준선과 실제 정정 import 결과에 고정된 감사입니다. 원본 seed·이전 패킷·기존 영수증·브라우저 실패 보고서 8개 파일과 이전 스냅샷 2개 전체가 보존됐습니다. 새로운 별도 정정 이후에는 이번 감사의 현재 digest 비교가 실패할 수 있습니다.

- app/src/: 검증·저장·뷰 모델·DOM 화면·HTML/CSS 원본
- app/scripts/: import, build, 공개 사실 명료화 패킷 생성, 검증 명령
- app/test/: Node 내장 테스트 및 DOM 계약 하네스
- app/data/: 현재·이전 스냅샷과 처리 영수증
- app/dist/index.html: 자체 포함 빌드
- app/qa/test-results.txt, import-build-verification.json, browser-report.json: 실제 결과
- app/qa/review-focused-results.txt, review-preservation.json, scope-import-result.txt, scope-replay-result.txt: 후속 검토 결과
- IMPLEMENTATION_REVIEW.md: 완료 범위·측정·미검증 사항
- FUTURE_INTEGRATION.md: 향후 가설·paper-trader 연계 전제. 연계는 미구현

동일 수용 데이터와 동일 영수증 상태에서 build를 연속 실행해 바이트 일치를 확인했습니다. 현재 빌드는 83,660 bytes입니다. 입력 확인 영수증이 추가되면 최신 처리 시각을 포함하는 HTML의 해시가 달라질 수 있습니다. 패킷 자체 해시와 사건 수용 시각은 바뀌지 않습니다.

## 운영 전 남은 일

사용자의 향후 방향은 사건·관계 저장 → 당시 영향 가설 기록 → paper-trader의 사전 규칙 시뮬레이션 → Polestar의 결과 비교입니다. [향후 연계 메모](FUTURE_INTEGRATION.md)에 별도 시점, revision 고정, append-only 가설, 미래 정보 유입을 막는 as-of 접근, 입력 계약 확인, 시세·비용 가정과 평가 설계를 기록했습니다. 현재의 2026년 9월 검토 표본은 시스템이 2025년에 알았다는 증거가 아닙니다. 이번에는 paper-trader 계약을 읽거나 연결하지 않았으며 실계좌 연결도 없습니다.

공개 기업 발표의 URL과 짧은 자체 요약만 보관합니다. 공식 사이트라는 이유로 상업적 재사용·자동 수집 권한을 확보했다고 보지 않습니다. 모든 출처는 **review_required**입니다. 공개 운영 전에 출처별 허용 범위를 확인해야 합니다. 시세 데이터와 그 이용권도 확보하지 않았습니다.

자동 수집, 라이선스 연결, 자동 관계 분석, 하루 한 번 runner, launchd/cron, 장기 서비스, 공개 배포는 설치하거나 실행하지 않았습니다. 이 CLI는 사람이 검토한 패킷을 명시적으로 수용하는 도구입니다. 오늘의 뉴스나 자동 감시 기능으로 소개하면 안 됩니다. 이력/영수증은 계속 쌓이므로 실제 운영 전에 보관 정책도 정해야 합니다.

실제 2주 사용 검증에는 별도 운영 범위에 따라 대상 독자·전달 경로·허용 출처·수정 책임자를 정하고, 390px 실기기/브라우저 검수를 마친 후 사용해야 합니다. 사건 맥락을 재구성할 수 있었는지, 근거를 열었는지, 며칠 뒤 다시 읽었는지, 모르는 점을 오해하지 않았는지 확인합니다. 사람의 검토·수정 시간은 별도로 직접 기록해야 합니다. 이 구현은 사용자를 모집하거나 연락하지 않았으며, 수요·반복 사용·지불 의사·실제 결제·수익·운영 비용·주인 노동시간은 **미측정/미확인**입니다. 코드 완료는 경제적 성공이 아닙니다.
