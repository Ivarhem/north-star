# M5 뉴스 연결 보완 — 로컬 구현·검증 완료

F4 고정60개를 수정 전 기준으로 보존하고, 요청한 RSS 연결·게시 시각·동일 가격 정정·사건 순서·archive UI 결함을 보완했다. 새 후보66개(변경26개: 수정20/추가6)를 고정했다. 운영 UI 전환·실제 입력/제한 실행·예약 재개는 operator에게 남겼다. Native는 운영/계좌/시세/모델/서비스에 접근하지 않았다.

## 확인한 결함과 변경

| 항목 | 수정 전 근거 | 구현·검증 |
|---|---|---|
| 실제 RSS 기업 연결 없음 | 보존60개 source의 parse를 직접 호출: symbol/market/entity_mentions 모두 null (`before-proof.json`) | 명시 이름/별칭+시장/종목 구성, 원문 구절/위치/hash, 다대다와 모호함. 실제 수집→생산→재검증→저장→양방향 query/HTTP/UI |
| 기사와 가격의 시간 역전 | 보존 source의 실제 produce:09/09 12:00·12:30 뒤09/08 09:00, chronological=false | 봉 마감 기준 정렬, 기사 이전 가격은 선행 배경. 원래 봉 label/수집은 별도 보존. ‘가격 자료’ 검증을 기사 ‘반응’으로 표시하지 않음 |
| 평가 시각이 모의 판단 시각 | F4 최종 source에서도 cycle.now→publish.as_of→stored_at→decided_at 경로 잔존 | evaluated_at,게시 준비 stored_at,커밋 후 committed_at 분리. 판단은 실제 공개 후 관측 시각. 그 사이 끝난 실제 합성 수집 봉을 성과로 거절 |
| 같은 가격의 분할 정정 유실 | 최초 point ID/INSERT OR IGNORE가 최초 split_events만 유지 | 최초 point 유지+별도 불변 revisions/adjustments. 영향 구간의 분할 정정은 보류/last-valid,무관 raw 변경은 유지. 가격 변경 보호도 유지 |
| archive harness/간격 | 제공된 operator 관측29/30,숨겨진 로그인 h1을 읽는 기존 helper | `#screen h1`+실제 URL/API 복귀 확인,기존 toolbar 토큰의 링크 간격과 geometry 검사 |
| 낡은 AGENTS routing | 삭제된 app/tools/static 경로,구형 조직 이름 안내 | 현재 module/test/계약 경계로 안내. 독립 품질·위험·원문/생산자 검사를 설명하고 가상 위원회를 실행했다고 표현하지 않음 |

기업명 추출은 source/URL/ticker/actor boolean을 신뢰하는 경로가 아니다. 분석에서 **선택한 실제 정책**과 보존 XML/본문으로 다시 검사하고 전달 packet/record를 비교한다. unrelated 기사에 symbol이나 가격 source_id를 붙여도 추천/급등주 링크가 생기지 않는다. 기본 활성 정책과 작업 설정은 바꾸지 않았다. 이름 규칙을 실제로 사용할 operator 설정 예제를 제공했다.

다대다 연결은 record.entities 및 entity_mentions로 source hash·구절·후보를 함께 전달한다. 여러 시장의 동일 이름은 그 이름만으로 확정하지 않는다. 오래된 게시의 original time/run/current_validity는 유지한다. 원문에서 같은 이름이 나왔다는 사실은 기사 내용이나 인과관계의 검증이 아니다.

게시 데이터/포인터/초기 receipt의 원자적 트랜잭션은 유지한다. 커밋 확인만 이후에 한 번 기록한다. 확인 전 중단은 재실행 때 더 늦은 관측 시각으로 보수적으로 복구한다. 기존 평가 시각만 있는 receipt에 현재 시각을 소급 넣거나 신규 모의 판단으로 재포장하지 않는다. 원래 값은 남겨두고 실제 게시 완료 시각은 미확인으로 조회한다.

## 실제 검증

- Mac Python3.14.7: 영향78개 통과(`affected-python-03.log`). 마지막 legacy receipt/조회 보완 뒤 news13+publication14+boundaries9,36개 통과(`final-boundary.log`). 중복 제외 현재79개 계약을 검증했으며 한 번의79개 실행이라고 주장하지 않는다. F4 세 커밋 중단/비용 고정/정상0/가격 위조/미완료/세션 갱신 보호를 유지했다.
- Node24.15.0: **현재 코드로 별도 새 base/autonomy/news fixture를 생성한 뒤31개 통과**(`node-final.log`). 예제 설정 두 시장·세 RSS 응답을 mock으로 연결했고, actual HTTP에서도 양방향 연결/구절 필드와 readonly GET을 검사했다.
- 같은 입력 재실행 측정: 게시/판단/성과와 새 price_revisions/adjustments를 포함한 모든 측정 테이블 행 증가0(`resource-results.json`). 요청은 합성 chart3회,실제 네트워크0/모델0. 실제 장기 디스크/RSS 비용과 운영 속도는 미측정이다.
- 정방향 patch66개/rollback60개/bundle66개 hash 일치,원래 F4 고정본 불변. 실행기/기본 정책/paused jobs/auth/web/가격·달력/독립 자격 평가/archive/CSS 토큰 hash 불변(`release-verification.json`).
- worker 실제 Chrome 실행은 하지 않았다. 기존 제한을 우회하거나 설치하지 않았다. `browser.mjs --news-only`로390/1440 기업 이동·모호함·선행 가격·archive 간격/복귀의 관련9개를 operator가 검사할 수 있다. Node HTML은 실제 Chrome 통과 증거가 아니다.

중간 실패도 보존했다. 최초 영향 검사에서 tuple 반환 확장에 따른 기존 test unpack 오류와 수동 symbol/봉 시작 시각을 기대하던 사건 fixture가 실패했다. 실제 이름·세션 마감을 가진 fixture로 고치고 기존 반대근거/가격 보호를 유지했다. 사건 검사는 선행 가격을 포함한 전체 순서와 기사끼리의 순서를 각각 확인한다. 첫 Node의 ‘09:00 표시 금지’는 사건 흐름뿐 아니라 반드시 보존해야 할 원문 상세까지 검사하던 오류였으므로, 금지 범위를 실제 사건 목록으로 정확히 좁혔다. 원래 시각은 지우지 않았다. 관련 초기 로그를 삭제하지 않았다. 기존 구형111개의 알려진 bucket 실패와 이번 검사들은 별개다.

## 고정 인계

- [변경 manifest](M5_NEWS_LINK_CHANGED_FILES.json), [검증 JSON](artifacts/m5-news-link/validation-results.json), [수정 전 재현](artifacts/m5-news-link/before-proof.json).
- [source manifest](artifacts/m5-news-link/M5-news-fixed-candidate/source-manifest.json), [patch](artifacts/m5-news-link/M5-news-fixed-candidate/patch.diff), [rollback](artifacts/m5-news-link/M5-news-fixed-candidate/rollback.diff), [source bundle](artifacts/m5-news-link/M5-news-fixed-candidate/source.tar.gz).
- manifest SHA256 `c300570051eb7a93f31814aa48cf0006e6ed640137940c0a7eb7af5f106764e5`.
- bundle SHA256 `83aee11c2f693122c26bfc88aabbfbf8fc5453f53a62a16fdae6d1320896715b`.
- [README](paper-trader/README.md), [데이터·설정 계약](paper-trader/docs/news-links.md), [operator 실행/전환/복원 절차](artifacts/m5-news-link/OPERATOR.md).

operator는 고정 후보의 Ubuntu3.12와 실제 Chrome QA,실제 RSS URL/이름 목록/시세 계약 연결,DB 사본의 명시적 init,제한 cycle과 이후 모의 관측,UI/auth/proxy 전환 및 필요한 예약 재개를 이어서 수행한다. RSS 예제의 `.invalid`는 교체해야 할 URL이며 실제 뉴스 수집 성공이 아니다. 자연 실행·사용자 수요·경제적 성과는 미검증이다. 이번 구현 완료를 운영 재개 완료로 표시하지 않는다.
