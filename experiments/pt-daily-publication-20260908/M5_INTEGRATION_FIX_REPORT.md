# M5 실제 연결 보완 구현 보고

F1–F3를 기존43개 후보 위에서 구현했다. 새 후보는51개 소스, 변경31개(수정23·추가8)다. 운영·계좌·원장·credentials·실제 시세/모델·서비스·예약에는 접근하지 않았다. 운영 UI 반영·실제 입력 검증·배치 재개는 operator가 계속 수행한다.

## F1: 전체 이관 대신 불변 archive

기존 migration의 모든 셀 typedJSON 복제/행 hash 목록/전체 history list를 제거했다. `migration.register`는 operator가 만든 readonly SQLite backup의 SHA-256을1MiB chunk로 검증하고, 종류(main/evidence)·실제 snapshot 시각·파일 identity·허용 table metadata만 별도 조회 DB에 등록한다. 원형 SQLite 파일이 opaque 테이블·값의 타입·정정 관계를 보존한다. 두 사본을 동시 원자적이라고 표시하지 않는다. 전체 행 복제가 웹 전환 선행 조건이 아니다.

`archive.page`는 인증된 `/api/history/{id}/{table}`에서 최대100행 keyset 조회한다. 원래 허용 네 이력 테이블/필드만 투영하고 큰 텍스트는 SQL에서512자로 제한한다. GET에서 파일 경로를 선택하거나 원문/계좌 필드를 늘릴 수 없다. 사본 교체/수정·journal·쓰기권한·잘못된 cursor를 거부한다. 취소/시간 제한 후 동일 cursor로 재시도하며 기존 게시와 archive는 수정하지 않는다. 성과 화면의 archive 목록과 페이지/다음/목록 복귀를 연결했다.

같은 합성12,000행·55,320,576byte 사본에서 기존 방식은 분석 DB75,087,872byte·12,001행 복제를 만들었다. 새 방식의 분석 DB는 초기73,728byte 그대로이고 복제 행0, 조회 metadata DB86,016byte다. 과거 화면의 Python 할당 peak는 전체12,000행24,769,564byte에서100행 페이지160,792byte로 제한됐다. 조회 구간은1.722초→0.022초이며 **서로 다른 반환 범위(전체 대 한 페이지)의 설계 비교**다. 실제32GiB 성능 예측이나 동일 작업 개선율 주장이 아니다. 등록도 한 번짜리 순차 hash이며 실제32GiB 등록 시간은 미측정이다. 전체 측정/미측정 이유는 `resource-comparison.json`에 있다.

## F2: 실제 공개시세 생산과 독립 평가

`acquisition.collect`가 명시한 Yahoo chart symbol을 bounded GET으로 읽는 `prices.parse_chart`와 연결된다. 실제 네트워크는 worker에서 호출하지 않았다. 공급자 응답의 종목·거래소·timezone·통화·daily granularity를 설정과 대조한다. 완료 세션이 없는 bar는 분석 관측에서 제외하고 원문·이유를 보존한다. bar label/거래일/달력 마감/공급자 보고/지연 값·단위/수집 시각은 분리한다. 지연 필드의 단위를 추측해 초로 취급하지 않는다.

`qualification.evaluate`는 현재 정규화 입력을 독립 계산한다. 외부 gate pass/score/trade_eligible을 믿지 않는다. 원문 hash·현재 생산 run/stage·정책·소유 시장/단위·시점·6개 이상 가격/거래량·변동 위험·반대근거와 생산자 재계산 일치를 검사한다. 실제 검사 의미로 명명했고 가상의 LLM 위원회를 만들지 않았다. 자격은 연구 참고용이며 실주문 권한과 별개다. 저장 후보와 조회 항목에 검사별 이유/관측·입력 hash·정책 hash·별도 평가 stage가 남는다.

CLI에서 같은 운영 설정 파일을 수집→분석→평가→게시까지 전달한다. 실제 생산→저장→재조회→게시 통합 검사에서 조건 충족은 추천/급등주 게시, 위조/가격 부족/지연 미확인/소유 불일치는 해당 범주 보류, 유효한 비추천 판단은 정상0으로 확인했다. 가격 취득 실패가 기사 범주에 전파되지 않는다. 원자적 포인터·멱등 outbox·정책/시간 재판정·last-good·이전 분석 identity 보존은 회귀로 확인했다.

기본 가격 계약/캘린더는 여전히 비어 있다. 이는 실제 운영 근거가 제공되지 않은 상태를 정직하게 유지한 것이다. 어댑터/평가 구현 누락은 해소했지만 operator의 실제 계약 연결은 남아 있다. `docs/m5-input-contracts.md`가 설정·유효기간·오류 정본이다. 기사24시간 정책은 유지한다.

## F3: 원문 기반 사건과 UI 의미

`events.extract/issue_records`가 원문 문장·주체·주제를 제한적으로 추출하고, 같은 명시 주체/주제/시장·종목의 서로 다른 선행 보도를 최대3개 연결한다. 반복 가상 경로를 없앴다. 기사 발행 시각을 사건 발생 시각으로 바꾸지 않는다. 원문 링크·시각·추출 한계·연결 부족·인과 미확인을 표시한다. 연결한 모든 기사의 시점이 유효해야 게시되므로 새로운 기사로 과거 근거를 세탁하지 않는다.

같은 시장·종목의 별도 가격 변화와 기사 시각을 함께 보여주되 인과 확정은 하지 않는다. 미검증 가격은 현재 사실/사건 흐름에서 빠지고 별도 참고 자료에 남는다. 관련 링크에 추천종목/주요 이슈/급등주 범주를 표시한다. 과거 거래 방향·숫자·ISO 시각은 공통 한국어/숫자/KST formatter를 사용하며 정확한 원래 값은 셀 title에 보존한다. CSS 토큰·크기/레이아웃 전면 변경은 없다.

## 검증과 제한

- 영향 있는 Python49개 통과: archive4, prices6, events5, publication14, boundaries9, product8, acquisition3.
- 현재 코드로 새 생성한 `fresh-ui-02`를 사용한 실제 renderer Node21개 통과. HTML6종 산출.
- 수정한 offline browser harness 구문 검사 통과. 기존28개에 페이지/사건2개를 추가했다. worker의 실제 Chrome은 실행하지 않았고 operator QA가 남아 있다.
- 43개 이전 후보의 operator Python3.12/실제Linux48·Node17·Chrome28·native200%7 결과는 사용자 인계 근거이며 이번 worker 검사로 재분류하지 않는다. 실행기와 중지 config/auth/CSS 토큰은 hash로 불변 확인한다.
- 구형111개의 알려진 watch/research_watch1실패 기록은 그대로 보존했다. 이번 새로운 검사 실패를 그 항목에 포함하지 않았고 구형 broad suite는 반복하지 않았다.
- 실제32GiB 자료/공급자 지연 단위·가격/세션 계약·운영 auth/프록시 전환·실제 기사 subset·제한 회차·예약 재개·경제적 성과는 미검증이다.

최신 manifest/patch/bundle과 적용·되돌리기 검증은 `M5_INTEGRATION_CHANGED_FILES.json`, `artifacts/m5-integration-fix/M5-fixed-candidate`를 따른다. 운영 절차는 `MIGRATION_RUNBOOK.md`와 `artifacts/m5-integration-fix/OPERATOR.md`에 있다. 별도 운영 작성자나 다음 리팩토링 Goal을 시작하지 않았다.

최종 manifest SHA-256: `8a9fa1fe7e6e977282167fa58b6add261b8556bdf6cb5b7608e4369793ba22dd`. bundle SHA-256: `90e1648c9701c3f46cfd3468b556d0741eb779f81ef7939725a3f19efc9ae29d`. 정방향 적용은51개 hash 일치, `patch -E` rollback은 원래43개/모든 hash 일치를 확인했다. 첫 BSD patch rollback의 빈 파일 잔존은 별도 로그에 보존하고 operator 명령에 -E를 명시했다.
