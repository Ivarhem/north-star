"""Update authorized campaign reports, preserving previous review evidence."""
import json
from datetime import datetime, timezone
from pathlib import Path
WORK=Path(__file__).resolve().parents[2]
OUT=Path(__file__).parent
result=json.loads((OUT/'results.json').read_text())
assert result['local_status']=='passed'

header='''# 기사 기반 게시 경로 완성 — 최신 로컬 후보

`pt_recovery_article_publication_20260909_01` 구현을 완료했다. 실제 기본 24시간 기사 편집
정책 → 생산 파일 저장 → 재읽기 → 기록별 subset 게시 → 만료 재검증 → 실제 renderer를
연결했다. 합성 한 회차에서 기사 1건 게시/2건 제외/가격 반응 미확인/전체 partial을 함께
검증했다. 미확인 가격은 현재 사실에서 분리하고 원래 값은 표시가 명확한 상세에 보존한다.
추천/급등주 보호, writer 보완, 원자성·멱등성·last-good과 원래 identity를 유지했다.

최초 배포본290개 기준 후보298개, 누적36개 변경(28개 수정+8개 추가), 불변262개다.
직전 writer 후보 대비13개 변경이다. 고유 Python103개, 실제 renderer Node36개,
HTTP/asset/UI 계약과 적용·역적용 hash 검증이 통과했다. 기존111개 동일1실패는 직전
operator 증거로 보존했고 broad suite를 반복하지 않았다.

[상세 계약·구현·검증](artifacts/article-publication-review/IMPLEMENTATION.md),
[검증 JSON](artifacts/article-publication-review/results.json),
[최소 검사·브라우저·적용·자연 관측](artifacts/article-publication-review/OPERATOR.md)을 읽는다.
Ubuntu3.12 실제 실행/브라우저31개/독립 QA/복구 배포/자연 회차의 비어 있지 않은 유효
기사 게시는 operator 미완료다. release_ready=false이며 운영 복구/수익 성공을 선언하지
않는다. 실제 거래 캘린더/가격 계약 부재는 별도 조건이다. 모듈화는 시작하지 않았다.

이전 writer 보고서/manifest/patch/검증 원본은 `artifacts/article-publication-review/`에
그대로 보존했다. 아래는 이전 시점의 기록이며 당시 ‘최신/대기’와 수치는 현재 후보
상태를 뜻하지 않는다. 현재 인계 기준은 이 절과 위 링크다.

---

'''
(WORK/'RECOVERY_IMPLEMENTATION_REPORT.md').write_text(header+(OUT/'RECOVERY_IMPLEMENTATION_REPORT.md').read_text())

operator=WORK/'artifacts/recovery/OPERATOR.md'
old_operator=OUT/'OPERATOR-before.md'
if not old_operator.exists(): old_operator.write_bytes(operator.read_bytes())
operator.write_text('''# 최신 복구 후보 검증·적용·관측

기사 게시 보완을 포함한 후보298개, 최초 배포290개 기준 누적36개 변경이다.
현재 절차는 [기사 게시 OPERATOR.md](../article-publication-review/OPERATOR.md)를 따른다.
기본 정책과 추가 runtime 파일을 함께 적용하고 실제 기사 subset을 자연 회차에서 확인한다.
직전 writer의 receipt/보호 검증도 유지한다. 독립QA·배포·자연실행은 operator 대기다.

이전 절차의 원문은 [OPERATOR-before.md](../article-publication-review/OPERATOR-before.md)에
보존했다. 이전 파일 수/브라우저 검사 수를 현재 후보에 적용하지 않는다.
최신 cumulative manifest는 `RECOVERY_CHANGED_FILES.json`, patch는 `artifacts/recovery.patch`다.
실제 Python3.12/브라우저/최소 적용·역적용/읽기 전용 관측 명령은 위 최신 절차에 포함돼 있다.
''')

readme=WORK/'README.md'
prior_readme=OUT/'README-before.md'
if not prior_readme.exists(): prior_readme.write_bytes(readme.read_bytes())
readme.write_text('''# Paper-trader 단계2 · UI · 게시 복구

최신 구현은 **검증된 기사 기반 기록의 게시 경로**다. 기본24시간 편집 정책과 기사별
선택을 실제 저장/재조회/CLI/API/UI에 연결했다. 미확인 가격은 검증 사실과 분리하며,
전체 partial/정상0/제외/만료/마지막 유효 결과 및 추천 보호를 보존한다.

[구현·계약·실제 검사](artifacts/article-publication-review/IMPLEMENTATION.md)와
[최소 실행 명령·fixture 생성 순서·operator 브라우저/적용 절차](artifacts/article-publication-review/OPERATOR.md)를
먼저 읽는다. Python 고유103개·Node36개, UI/HTTP/asset 및 patch 적용·역적용 hash 통과.
현재 누적 [patch](artifacts/recovery.patch)와 [manifest](RECOVERY_CHANGED_FILES.json)는
최초 운영290개 기준36개 변경/후보298개다. 이전 writer 및 Q01 검증은 보존했다.

이번 복구 후보의 Ubuntu3.12/브라우저31개/독립QA/배포/자연 회차의 유효 기사 게시는
operator 확인 전이다. 합성 성공을 운영 복구로 기록하지 않는다. 모듈화 미착수.
아래는 이전 구현 시점의 설명이며 현재 수치/명령은 위 문서를 따른다.

---

'''+prior_readme.read_text())

prior_progress=json.loads((OUT/'RECOVERY_PROGRESS.json').read_text())
progress={
 'phase':'implementation_complete','updated_at':datetime.now(timezone.utc).isoformat(),
 'review':'pt_recovery_article_publication_20260909_01',
 'summary':'기본 기사24시간 정책·기록별 subset·미확인 가격 분리·저장/조회/UI 만료 연결 로컬 완료. 고유Python103·Node36·보호/HTTP/asset/patch 검증 통과. 운영 복구는 operator 자연 유효기사 게시 관측 전.',
 'completed':['실제 기본 config -> 생산 파일 -> 재조회 -> core/CLI -> subset 조회 -> 실제 renderer 연결',
              '각 기록의 모든 기사 판정; 미확인/만료/미래/가격전용/상충 제외, 부분 이력 보존',
              '가격 독립 검증과 미확인 수치/가설 분리; 조회 중 가격·기사 만료 재검증',
              '정상0·전부제외·정책미확인 분리, 원자성/멱등성/last-good/원래 identity 유지',
              '추천/급등주 필수 보호 및 이전 writer 구현 불변',
              '기준290/후보298 누적36개 patch 적용·역적용 hash 검증'],
 'validation':{'unique_python_passed':103,'article_final_passed':8,'node_passed':36,
               'http_asset_ui':'passed','patch_and_python312_grammar':'passed',
               'known_111_failure':'직전 operator 기준/후보 동일1실패 증거 보존; 이번 broad 재실행 없음',
               'browser':'현재31검사 harness 제공; worker 미실행/operator 대기'},
 'remaining_problems':['실제 운영 거래 calendar/기본 가격 age 계약 부재; 미확인 가격은 제한 유지',
                       'Ubuntu3.12 runtime/실제 브라우저 독립QA 및 배포 대기',
                       '자연 회차의 비어 있지 않은 현재 유효 기사 subset 미관측',
                       '운영 writer receipt 권한/성능·context 실제 시간초과 개선 및 지속 last-good 미관측'],
 'operations':{'independent_qa':'pending_operator','recovery_deployment':'not_performed',
               'recovery_natural_run':'not_observed','economic_success':'not_claimed','release_ready':False},
 'previous_review':prior_progress.get('writer_guard_review'),
 'previous_review_evidence':'artifacts/article-publication-review/RECOVERY_PROGRESS.json',
 'next_modularization':'운영 회차 검증 후 API경계3b -> research loop -> 추천/저장 분리; 현재 미착수',
 'artifact_refs':['RECOVERY_IMPLEMENTATION_REPORT.md','RECOVERY_CHANGED_FILES.json','artifacts/recovery.patch',
                  'artifacts/recovery/validation-results.json','artifacts/article-publication-review/IMPLEMENTATION.md',
                  'artifacts/article-publication-review/OPERATOR.md','artifacts/article-publication-review/delta-manifest.json']}
(WORK/'RECOVERY_PROGRESS.json').write_text(json.dumps(progress,ensure_ascii=False,indent=2)+'\n')
status={'phase':'implementation_complete','summary':progress['summary'],
        'artifact_refs':['README.md','RECOVERY_PROGRESS.json',*progress['artifact_refs']]}
assert all((WORK/p).is_file() for p in status['artifact_refs'])
(WORK/'status.json').write_text(json.dumps(status,ensure_ascii=False,indent=2)+'\n')
print('Updated authorized recovery status/reports/README; prior reports archived.')
