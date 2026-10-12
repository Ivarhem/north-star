# Paper-trader 투자 근거 분석기

승인 명세는 [GOAL_BRIEF.md](GOAL_BRIEF.md), 소스는 `paper-trader/`입니다. 기존 추천·시장 이슈·급등 관측을 하나의 출처/개정 저장소로 연결합니다. 계좌·주문·추천 gate에는 쓰지 않습니다. 분석은 기존 계산값과 설명을 사용하는 결정적 처리이며 모델 호출/토큰은 0입니다.

아래 명령은 이 격리 workspace 루트에서 실행합니다. Python 3.10+와 Node.js 18+가 필요하며 기본 검사는 외부 패키지나 네트워크를 사용하지 않습니다.

```bash
mkdir -p artifacts/tmp
python3 paper-trader/scripts/smoke_investment_evidence.py
cd paper-trader
TMPDIR="$PWD/../artifacts/tmp" PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -p 'test_investment_evidence*.py' -v
node --test tests/test_investment_evidence_ui.mjs
python3 scripts/check_monitor_ui_contract.py
cd ..
python3 scripts/review_manifest.py
```

Smoke는 `artifacts/smoke/`에 명확히 합성으로 표시한 입력·9회 실행 receipt·`synthetic-evidence-review01.sqlite3`·조회 JSON을 만듭니다. 고정 합성 시계 `2026-09-08T12:00:00Z`로 재현하며 실제 시장 결과가 아닙니다. 이 디렉터리는 배포하지 않습니다. 재실행해도 같은 revision의 스냅샷을 추가하지 않습니다. 구현 중 알고리즘이 변경된 경우 해당 합성 DB 파일만 삭제한 뒤 smoke를 다시 실행하세요.

리뷰 `investment_evidence_review_20260908_01`을 반영했습니다. 급등 관측의 기준은 방향 태그가 아닌 **실제 유한 등락률 5% 이상**입니다. 이는 표시 범위 기준이며 추천·거래 gate를 변경하지 않습니다. 생산자가 `active` 태그를 남겨도 기준을 충족하면 포함하고, 음수·누락·작은 상승은 제외합니다. 출처 메타데이터의 누락은 보완하고 실제 상충은 해당 출처의 variant로 보존하여 해석을 보류합니다.

`processing_state`는 계산/캐시 재사용 결과이고 `current_usable`은 오늘 사용할 수 있는 자료 여부입니다. KST 오늘 날짜·미래가 아닌 명확한 timestamp를 컨테이너와 개별 가격/지표/출처에서 각각 확인합니다. 날짜만 있으면 장중 시각을 추정하지 않으며, 과거·미상·미래·상충이 있으면 `partial`입니다. 오래된 동일 입력을 확인해도 마지막 실제 유효 성공시각은 갱신하지 않습니다. research watch는 연구 전용으로 표시하며, 최초 수락 사유/정보집합은 고정하고 추후 이유·출처 변경은 사후 개정으로 표시합니다.

후속 운영 코드에서 분석 의미/정규화 규칙을 변경하면 `investment_evidence.py`의 `VERSION`도 변경해야 합니다. 이 값은 입력 캐시 key에 포함되며 이전 완료 스냅샷을 지우지 않고 새 알고리즘 결과를 구분합니다.

실제 agent CLI를 합성 입력으로 실행하는 방법:

```bash
python3 paper-trader/tools/agents/investment_evidence_agent.py \
  --source-db artifacts/smoke/no-production-db.sqlite3 \
  --mirrors artifacts/smoke \
  --store artifacts/smoke/cli-evidence-review01.sqlite3
```

`--source-db`에 지정한 파일이 존재하지 않으면 mirrors만 사용합니다. 기본 source DB는 `DATABASE_PATH` 환경변수 또는 application root의 `paper_trader.db`, mirrors는 `state/latest`, 출력은 `state/investment_evidence.sqlite3`입니다. CLI는 실제 현재시각을 사용하므로 고정 합성 fixture가 과거/미래이면 `partial`과 exit 1이 정상입니다. 기존 cron의 환경을 그대로 사용하고 새 스케줄은 등록하지 않습니다. .env/credential 파일을 추가로 읽는 코드는 없습니다.

기존 FastAPI monitor의 **투자 근거** 탭에서 추천 근거/시장 이슈/급등 관측을 전환합니다. 정확한 티커 필터와 출처·이력, 기업 연결, 추천 당시 시각, 현재 추천 상세 이동을 지원합니다. API는 기존 인증 아래 `GET /paper-trader/api/investment-evidence?scope=recommendations&symbol=005930.KS`, `/history`, `?snapshot_id=<64자 ID>`입니다. root path가 없는 로컬 앱에서는 `/api/...`를 사용합니다. 조회는 분석을 실행하거나 DB를 생성하지 않습니다.

리뷰 `investment_evidence_review_20260908_02`는 화면 표시만 수정했습니다. 기본 카드에는 대비가 명확한 기업명/티커, 추천 또는 연구 전용 구분, 실제 핵심 관측 최대 3개, 저장된 해석의 짧은 발췌, 뉴스·가격 상충을 우선한 반대 근거와 재검토 조건을 표시합니다. 이 개수는 화면 펼침 기준이며 처리·분석 개수를 제한하지 않습니다. 누락값·출처 한계·연구 제외 사유·오래된 자료/이전 완료본 상태는 접힌 화면에서도 보입니다.

`전체 근거·지표 계산식·원본 시각`을 열면 모든 지표·비교 기준·내부 계산 경로·최초 수락 사유·정정을 확인할 수 있습니다. 그 안의 `감사용 전체 필드`는 허용된 record/source 원본 값과 정밀도를 보존합니다. `출처와 시점`은 원문 링크와 추천 후 수집/발표 여부를 별도로 펼칩니다. 기본 시각은 Asia/Seoul의 `2026.09.08 21:00 KST` 형식이며 날짜만/시각 미상 입력은 그대로 구분합니다. ISO 원문·초 이하 정밀도는 상세에 남습니다. 기존 세 범위·정확한 티커·양방향 연결·추천 상세 이동은 유지합니다.

브라우저 검사는 Chrome이 실행 가능한 환경에서 다음 명령으로 수행합니다. CDP로 실제 monitor HTML/CSS/JS를 렌더링하되 모든 HTTP 응답은 로컬 합성 fixture로 대체합니다. 기본 macOS Chrome 경로를 사용하며 Ubuntu에서는 `EVIDENCE_CHROME`에 기존 승인된 Chrome/Chromium 실행 파일을 지정합니다.

```bash
EVIDENCE_CHROME='/Users/ivarhem/Library/Caches/ms-playwright/chromium_headless_shell-1228/chrome-headless-shell-mac-arm64/chrome-headless-shell' \
  node paper-trader/scripts/browser_investment_evidence.mjs artifacts/browser-review02
```

사용자가 지정한 headless shell도 worker sandbox에서 `sandbox_parameters_mac.mm` 오류와 `SIGTRAP`으로 종료되어 스크린샷/시각 QA는 미검증입니다. 위 명령은 승인된 운영자가 sandbox 밖에서 최종 manifest 파일로 독립 실행할 수 있습니다. 브라우저 harness는 같은 연결된 summary/details를 저장하고 포커스·trusted Enter·toggle/렌더 완료·실제 열린 출처 가시성을 각각 검사하며 진단값을 browser-report.json에 남깁니다. 시점 분리 검사는 별도 항목으로 실행합니다. computed 색 대비, 접힌 본문의 내부 경로/계산식 부재, 전체 지표 펼침과 연구/오래된 상태도 확인하며 HTTP 요청은 모두 합성 응답으로 가로챕니다. Node DOM 검사 통과는 시각 QA가 아닙니다. FastAPI/httpx도 없어 HTTP 실행 검사는 1개 skip되었으며 운영자의 기존 staging runtime에서 다시 실행해야 합니다. 상세 검증 결과는 [IMPLEMENTATION_REPORT.md](IMPLEMENTATION_REPORT.md), 적용/검증/복구 절차는 [DEPLOYMENT.md](DEPLOYMENT.md)에 있습니다.

검토 시 [CHANGED_FILES.json](CHANGED_FILES.json)과 [변경 patch](artifacts/implementation.patch)를 사용하세요. 공개 배포·첫 자연 장마감 실행·지속 운영·사용자 수요·수익은 확인하지 않았습니다.
