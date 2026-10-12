# M5 provider throttle — 최종 복구 인계

최종 소스는 `final-candidate/source/`, 인벤토리는 `final-candidate/source-manifest.json`이다. `patch.diff`/`rollback.diff`는 최초 F5 66개 기준이다. 중단 시점 68개에 대한 최소 변경은 `recovery-only.patch`/`recovery-only-rollback.diff`와 최상위 `M5_PROVIDER_THROTTLE_CHANGED_FILES.json`의 `recovery_application_files`를 사용한다. 68개는 복구 시작 시 로컬에서 해시를 고정한 자료이며 operator reviewed-05의 원격 해시를 worker가 재조회한 것은 아니다.

이번 복구에서 제품 변경은 README, 누락된 docs/provider-throttle.md, 수익률 검사뿐이다. 런타임·정책·CSS·진입점은 68개 시작본과 해시가 동일하다. 운영 소스/DB/서비스/예약에는 접근하지 않았다. 배포가 이미 이루어졌다는 사용자 전달을 따르며 재배포·예약 변경을 worker가 수행하지 않는다.

## 설치 없는 격리 검증

기존 Python3.12/Node 환경에서 paper-trader root를 cwd로 사용한다. 신규 폴더 이름을 사용하고 운영 DB 경로를 넘기지 않는다. runtime/network/실제 기사 호출은 없다.

```sh
PYTHONDONTWRITEBYTECODE=1 python -B -m unittest tests_terminal.test_provider_throttle tests_terminal.test_acquisition tests_terminal.test_autonomy tests_terminal.test_news_link tests_terminal.test_boundaries.Boundaries.test_dependency_direction_and_query_select_boundary -v
PYTHONDONTWRITEBYTECODE=1 python -B -m unittest tests_terminal.test_product.Product.test_http_auth_assets_root_path_and_pure_get -v
PYTHONDONTWRITEBYTECODE=1 python -B ../artifacts/m5-provider-throttle/build_throttle_fixture.py ../artifacts/m5-provider-throttle/operator-fresh-ui
PT_THROTTLE_FIXTURE=../artifacts/m5-provider-throttle/operator-fresh-ui node --test ../artifacts/m5-provider-throttle/test_throttle_ui.mjs
```

50 Python + 7 Node다. HTTP 검사는 TestClient이며 로컬 서버 포트를 열지 않는다. 실제 renderer HTML 4개가 fixture의 `rendered/`에 생성된다. 기존 허용 브라우저에서 필요한 경우 확인할 수 있다. 이번 복구는 시각 디자인/런타임을 바꾸지 않았고 전수 Chrome 검사·설치·sandbox 우회를 수행하지 않았다. 과거 browser 관측을 새 후보의 실제 렌더 검증으로 재집계하지 않는다.

## 전달받은 운영 상태와 한계

사용자 전달: reviewed-05 68개가 이미 배포됐고 2026-09-09 18:04 KST 회차는 뉴스 300개/기업 연결 8개 게시, Yahoo429 1회 이후 11개 요청 중지, 잠금 해제, 의미상 partial이었다. 공개 UI와 일일 17:10 KST cycle은 활성이라고 전달됐다. 독립 검사 108개 중 107개 통과/수익률 정확 일치 1개 실패, 별도 1e-12 검사로 후속 assertions 통과도 전달됐다. 원격 증거/운영 내용은 이번 worker가 읽지 않았다.

Yahoo 제한 해제 여부, 이후 일일 실행과 자원 추이, 가격 추천/새 모의성과의 실제 생산, 장기 운영·경제적 성과는 별도 관측이다. 뉴스 게시 성공은 모든 가격 기능의 정상 동작을 의미하지 않는다. 동작 중인 운영 예약을 문서상의 옛 paused 예제에 맞춰 변경하지 않는다.

후속 전용 문제:

1. 이슈의 개별 valid_until 최솟값이 범주 유효기간이 되고, query가 이 값을 범주 만료에 사용한다(`terminal/analysis.py:97`, `terminal/query.py:44`). 일부 기사의 조기 만료가 전체 만료 배너로 나타날 가능성은 코드상 확인했다. 실제 회차의 최소 시각/정책 hash 대조는 미완료이며 원인 확정이 아니다. 이 복구에서 TTL 확대·시각 갱신·재수집·강제 실행을 하지 않았다.
2. 기존 pjtmgr 무인증 auth/me 500은 operator가 별도 middleware 결함으로 기록했다고 전달됐다. 여기의 합성 로컬 auth/GET 검사는 운영 외부 middleware의 정상성을 입증하지 않는다. 인증 코드는 변경하지 않았다.

## 적용·되돌리기 주의

기준 일치 확인 뒤 operator가 필요한 검증/파일 적용을 결정한다. 기존 artifact·대기 테이블·원장/DB를 삭제하지 않는다. `init`은 기존 analysis DB에 provider_cooldowns를 추가하는 명시적 스키마 경로이며 운영에서 실행 여부는 operator 소관이다. 현재 배포된 런타임은 복구 시작본과 같으므로 이번 문서/검사 변경만을 이유로 운영 재실행이 필요하다고 주장하지 않는다.

66개 구형 버전은 429 대기를 시행하지 않으므로 그 버전으로 돌린 뒤 수집을 계속하는 것은 cooldown 보존이 아니다. 운영 중지를 포함한 별도 operator 절차 없이는 그 rollback을 실행하지 않는다. 68개로의 recovery-only rollback은 런타임에 영향이 없지만 잘못된 정확 일치 검사를 되돌린다는 의미다.
