# CR014 및 P2-A 안전 경계 재검토 — 2026-09-27

요청 근거: 소유자 “검토를 다시 시작하자”, `pt_owner_review_20260927_1790515649915`. **단일 로컬 검토를 완료했다. 검토 범위에서 새 차단 결함은 발견하지 않았다.** 제품 소스·테스트·운영 설정을 수정하거나 옛 후보로 복원하지 않았다. 같은 Native 세션에서 기존 합성 검사만 실행했고 별도 agent/harness/model/API/브라우저는 사용하지 않았다.

## 현재 소스와 고정 인계의 차이

접속 환경은 `Mac.ivarhem / ivarhem`, 기존 campaign workspace다. 9월16일 고정154파일의 manifest `fa1a2009712085cfa9cea1304540c453645504545430c623e5b6e383dd6c7d72`와 실제 보관 source154 hash를 대조했다. 현재는 그중16개 변경·누락0, 추가15개이며 확인한 제품/문서/검사169파일은 **검토 전후 모두 동일**하다. [정확한 차이·시작 hash](artifacts/research-levels-review-20260927-01/source-before.json), [종료 무변경 증거](artifacts/research-levels-review-20260927-01/source-after.json).

후속 CR015의 UI, CR016의 KR-only 일일 선정 및 게시 제한, CR017의 관측 모듈 분리를 현재 지침과 실제 연결부에서 확인했다. CR014의 “선정 코드 변경 없음”은 당시 비교 기준의 설명이지 현재 전체 소스가154파일과 같다는 뜻이 아니다. 후속 변경은 보존했고 승인 범위를 재감사하거나 옛 동작으로 되돌리지 않았다.

## 발견 사항·판정

| 중요도 | 판정 및 근거 |
|---|---|
| 차단 결함 | 이번 정적 추적·집중 합성 검사에서 발견 없음. 전체 시스템이나 실운영 무결함을 의미하지 않음 |
| 참고: 관련 drift | 연구계획·KIS parser·analysis_store·P2-A/paper 핵심은 CR014와 동일하다. 반면 service/analysis/publication/관측·UI 연결부는 변경됐다. 새 선정 모듈은 원본 수익률로 순위를 정하며 연구가격을 읽지 않는 것을 코드와 변조 대조로 확인 |
| 참고: 역사와 현재 | 기존 Native 보고서의 운영 미완료는 9월16일 인계 당시 사실이다. 이후 로컬 operator acceptance는 배포와 숫자계획 KR17/US40, 회차 partial(시세 응답1실패)을 기록한다. 오늘 운영에 접속하지 않았으므로 그 결과를9월27일의 최신 정상 상태로 확대하지 않음 |
| 잔여 검증 | 실제 Chrome/육안 수용은 제공 operator 기록상 사용자 유예. 현재 배포 소스·실제 자료 신선도·후속 회차는 이번 검토에서 미확인. 기업행사 전체/배당/가격조정 방식·체결가능가격 동등성·투자수익은 검증하지 않음 |

## 계약 추적과 실제 검사

- **동일 응답 및 보류:** [research_price_plan.py:47](paper-trader/terminal/research_price_plan.py:47)의 raw hash·basis·시각/세션 검사 → [동일응답 재검증:88](paper-trader/terminal/research_price_plan.py:88) → [kis_prices.py:81](paper-trader/terminal/kis_prices.py:81)의 정확 요청·본문·소속·봉 정규화 → `verify_source` 재생성 일치. 원주가는 미산정, adjusted만 별도 버전의 비교 계약이며 원래 corporate_action_comparability는 unknown이다. 위조모드/본문/source/hash/검증 주장·요청시각 누락·혼합 basis·불완전 봉은 거절했다. 실제 공급자 진위 검증을 합성 입력으로 대신했다는 뜻은 아니다.
- **산식·불변성:** [research_price_plan.py:117](paper-trader/terminal/research_price_plan.py:117)의 마지막20종가/2R·반올림과 [analysis_store.py:70](paper-trader/terminal/analysis_store.py:70)의 version:record_id 최초 바인딩을 확인했다. 원주가 과거계획·legacy·최초 기록 이후 경계·재시도/중단복구는 유지됐다. 100봉의 마지막20 사용 및 원주가 캐시 재사용 거절도 통과했다.
- **선정/관측/주문 비사용:** [recommendation_selection.py:25](paper-trader/terminal/recommendation_selection.py:25)는 수익률 지표를 사용한다. 연구 목표가를 극단값으로 바꾼 기존 CR016 검사에서도 순위가 동일했다. [observation_model.py:29](paper-trader/terminal/observation_model.py:29)는 게시영수증·원본종가로 관측 판단을 만들고 연구 목표/손절을 읽지 않는다. 관련17개 모듈의 AST 참조 검사와 수동 경로 확인 결과는 [dependency-check.json](artifacts/research-levels-review-20260927-01/dependency-check.json)에 있다. 전체 동적 코드 실행에 대한 형식적 증명은 아니다.
- **P2-A:** [paper_simulation.py:144](paper-trader/terminal/paper_simulation.py:144)의 isolated/synthetic/paper 한정 및 [paper_run_store.py:38](paper-trader/terminal/paper_run_store.py:38)의 정확 요청 hash·runner terminal guard를 확인했다. skipped/실행 없는 failed 요청의 직접 재호출은 새 event/revision/조회를 만들지 못했고 정상 prepared/이미 committed 결과 재생은 유지됐다. 최초 슬롯 바인딩·ownership·6중단 지점 복구·동시 lock/CAS 검사도 통과했다. 실주문/실계좌 검증이 아니다.
- **조회·표현:** 현재 actual renderer에서 KR/US 숫자·원주가 미산정·한계·출처·Yahoo 기존표시를 확인했다. 인증 GET의 비계산·비수집·DB 무쓰기 검사가 통과했다. 현재 카드/CSS를 옛 버전으로 되돌리지 않았으며 브라우저는 실행하지 않았다.

실행 결과: **Python29/29**(CR014/CR010/KIS19 + P2-A command guard5 + 반복안전4 + 선정 독립성1), **Node renderer9/9**, 새 합성 fixture 생성3건 성공. Python3.14.7 / Node24.15.0. FastAPI/Starlette deprecation 경고는 로그에 남겼다. 모든 옛 suite나 운영 시세를 재실행하지 않았다. [실제 명령·시각·exit code](artifacts/research-levels-review-20260927-01/checks.json), [Python 로그](artifacts/research-levels-review-20260927-01/python.log), [renderer 로그](artifacts/research-levels-review-20260927-01/renderer.log). 재현 스크립트는 같은 디렉터리 `run_checks.py`이며 동일 폴더 재사용 대신 새 출력 위치를 사용해야 한다.

## 운영 근거와 종료 범위

[RESEARCH_LEVELS_OPERATOR_ACCEPTANCE.json](RESEARCH_LEVELS_OPERATOR_ACCEPTANCE.json)의 실제 파일 SHA `4a9c33309b554970e1bdf2f9e78da006509e4a03761e968dd2f8f587d669b792`가 operator status 참조와 일치한다. 2026-09-16 03:35UTC 근거이며 당시 read/analysis metadata, 실제 숫자계획57건, cleanup/lock 해제 및 partial을 기록한다. 이 로컬 receipt만 읽었고 참조된 운영호스트/백업원본/개별 금융자료에는 접근하지 않았다.

이번 요청의 결과는 **검토 완료**다. 신규 제품 구현·배포·예약변경·현재 운영수용·경제적 성공 완료가 아니다. CR015~017 변경과 기존 고정 후보/검증 보고서는 그대로 보존한다. 남은 운영 확인은 operator가 현재 권한과 사용자 유예에 따라 별도로 판단해야 한다.
