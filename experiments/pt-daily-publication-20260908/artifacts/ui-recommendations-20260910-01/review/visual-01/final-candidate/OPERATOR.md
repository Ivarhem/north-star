# UI02 visual-01 고정 인계

기준은 이전96개 `d0ae9476d6b864b8889776324ba3e2670c7264cea85e221f54017ec8f230bc77`다. `baseline/source`와 `before/operator-browser-review.json`에 소스·18Chrome기능통과/시각미통과를 보존했다. 이전 부모 후보·검사 파일은 수정하지 않았다. 현재 후보는 `final-candidate/source`, 해시는 `source-manifest.json`과 `release-verification.json`을 따른다.

## 구현 의미

추천 요약은 핵심사유 한 문장·건수/시각·주CTA만 기본표시한다. 추천이 없고 현재 기사가 있으면 기사근거보기, 지난 기사만 있으면 지난기사근거보기가 주CTA다. 다음 확인·입력실패와정상0의 구분 설명·분석/게시 이력은 펼치기에 보존했다.

이슈/급등주는 같은 구조의 상태타일만2열/모바일1열로 표시한다. 타일 아래 한쪽 목록을 붙이지 않는다. 실제 데이터가 있는 scope만 별도 전체폭 영역에 최대3개 preview를 배치한다(데스크톱3열/모바일1열). 제목/사실1개는 각각2줄까지만 보이고 원문시각·유효badge·상세링크를 제공한다. 전체 제목·원문/반대근거·가격제약·사건흐름은 기존 탐색/상세 그대로다. backend/TTL/정책/회계/주문/runner/auth는 바뀌지 않았다.

## 합성 재현

고정 후보 source를 cwd로 사용한다. `$UI_QA`는 새 격리 디렉터리의 절대경로로 지정하고 기존 파일을 덮어쓰지 않는다. 기존 Python/Node로 실행하며 설치·운영DB·계좌·외부시장/모델 호출은 필요 없다.

```sh
PYTHONDONTWRITEBYTECODE=1 python -B -m tests_terminal.build_fixture "$UI_QA/base"
node tests_terminal/ui_recommendations_fixture.mjs "$UI_QA/base" "$UI_QA/ui"
PYTHONDONTWRITEBYTECODE=1 python -B -m tests_terminal.build_paper_repeat_fixture "$UI_QA/p2"
PYTHONDONTWRITEBYTECODE=1 python -B -m tests_terminal.build_paper_simulation_fixture "$UI_QA/p1"
PT_RECOMMENDATIONS_FIXTURE="$UI_QA/ui" PT_TERMINAL_FIXTURE="$UI_QA/base" PT_PAPER_REPEAT_FIXTURE="$UI_QA/p2" PT_PAPER_SIMULATION_FIXTURE="$UI_QA/p1" node --test tests_terminal/test_recommendations_ui.mjs tests_terminal/test_recommendations_app.mjs tests_terminal/test_ui.mjs tests_terminal/test_paper_repeat_ui.mjs tests_terminal/test_paper_simulation_ui.mjs
PYTHONDONTWRITEBYTECODE=1 python -B -m unittest tests_terminal.test_product.Product.test_http_auth_assets_root_path_and_pure_get tests_terminal.test_boundaries.Boundaries.test_dependency_direction_and_query_select_boundary -v
```

기대 결과는 Node48/HTTP2 통과다. 로컬 `preserved-render-results.json`은 같은 새 입력으로 이전96개 full card·탐색·상세·성과/운영/이력 HTML16대조의 정확한 일치를 기록한다. 신규 검사에서 가격이 이미 검증된 fixture에 경고를 기대했던1건은 검증/미확인 양성대조를 분리해 바로잡았다. 최초47/48 로그를 보존했으며 가격 보호 기준은 바꾸지 않았다.

## operator 실제 Chrome·육안 수용

```sh
EVIDENCE_CHROME=/path/to/already-permitted/Chrome PT_TERMINAL_FIXTURE="$UI_QA/ui" node tests_terminal/browser.mjs "$UI_QA/browser" --recommendations-only
```

기존18개 상태/탐색/300건무중복/필터복귀/asset/runtime 검사를 유지했고 geometry2개를 더해20개다. 1440×900,390×844를 사용한다. 모든 API/asset은 기존 offline CDP 인터셉트로 공급하며 운영에 요청하지 않는다. worker는 이전 SIGABRT 한계 때문에 이번 Chrome을 다시 실행하거나 설치/우회하지 않았다. 이전 operator18통과는 **기준 후보** 결과이지 새 후보 결과가 아니다.

새 `compact-content-geometry`는 다음을 검사·기록한다.

- 이슈/급등주 타일 순서·타일 내부 카드0개, 자료 없는 scope의 독립 콘텐츠 영역0개.
- 콘텐츠 영역이 screen 전체폭이며 두 타일 뒤에 위치함. 1440에서3개preview가 같은행에 위치하고 겹치지 않음.
- 390에서 카드1열·간격, 주CTA가 최초viewport 안에 완전히 보임. 반복요약은 이전 약520px 대비400px 미만으로 검사하되 제품 CSS로 높이를 고정하지 않음.
- 제목·사실2줄 이하, 문서 전체높이·추천요약높이·타일높이·카드별높이·CTA좌표를 browser-report.geometry에 기록. `*-compact-full-page.png`도 저장.

기능검사 통과 뒤 두 해상도에서 육안으로 균형·가독성·정보보존을 반드시 수용한다. 긴 내용은 상세에서 완전히 읽을 수 있는지, 상태타일이 다시 긴 독립열을 만들지 않는지도 확인한다. **operator 수용 전 release_ready=false**다. 이 Native Goal은 제품 UI 구현·로컬검증·재현가능한고정인계까지 완료하며, UI전체완료/운영배포완료를 선언하지 않는다.

## 최소 소스 적용·rollback

기준96개 복사본에서 `patch -E -p1 < /absolute/path/to/patch.diff` 적용 후 새 manifest 모든SHA256을 비교한다. 새 후보 복사본에서 rollback.diff를 같은 방식으로 적용하면 기준96개가 정확히 복원된다. 소스만 포함하고 DB/schema migration은 없다. 운영 적용은 operator의 별도 검증·시각수용 이후 수행한다. 원래 DB·원장·credentials·기록 삭제/변환이나 예약 변경은 포함하지 않는다.
