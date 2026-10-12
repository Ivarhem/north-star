# Q02 재생성 fixture 검사 정합성

`pt_recovery_generated_fixture_alignment_20260909_01` 로컬 완료. 제품 runtime은 변경하지 않았다. `tests/test_investment_evidence_ui.mjs:169`의 낡은 기대를 명시적인 부정/양성 검사로 대체했고, 새 격리 checkout에서 모든 fixture를 재생성한 뒤 전체 Node47을 한 번 실행해 47/47 통과했다.

## 원인과 변경

`investment_evidence.build`의 446–461행은 실제 MFI/CMF 임계치 반대근거를 생성하고, 연결 기사의 영향·가격 반응은 원문/시각 확인 후 별도 검토한다는 문구를 넣는다. 기사 가격 방향을 추천/급등주에 복사하지 않는다. `static/investment-evidence.js:80`의 실제 compact renderer는 상충 근거 또는 기술 약화 근거 중 주요 두 개를 표시한다. 재생성된 추천에 MFI84/CMF-0.15 반대근거가 있는 것이 현재 계약이다. 예전 `/뉴스 방향\(부정적\).*상충/` 기대는 그 계약과 맞지 않았다.

수정한 하나의 테스트에서:

- MFI84 과열과 CMF-0.15 전환이라는 두 **반대근거 문장**이 접힌 카드에 모두 보이는지 검사한다. 기존 가격71000·MFI/CMF 지표·5일 변화·재검토·한국어·상세 구조 검사를 유지했다.
- 뉴스 방향 상충 문구가 현재 카드에 없음을 명시적으로 검사한다. 추천/급등주 원본 `opposing_evidence`에도 없어야 하며, 연결 이슈가 있는 경우 원문·가격 시점의 별도 검토 문구가 남아야 한다. 단순히 낡은 assertion을 삭제한 것이 아니다.
- smoke에는 합성 유효 가격 계약이 있다. 이 부정 검사는 유효한 가격 방향조차 다른 범주의 반대근거로 자동 복사하지 않는 현재 경계를 확인한다. 미확인 가격의 사실 분리·가설 보존은 기존 article fixture/Node 검사에서 별도로 확인한다.

유효 가격 양성 대조는 기존 `test_article_publication.py:66`에 충분하다. 미확인 777.77은 현재 facts/재검토에서 제외하고 보존 상세에 남긴 뒤, 명시적인 합성 가격 시각·시장·계약이 유효하면 값이 표시되고 가격 만료 시 다시 제외되는 것을 검사한다. Q02에서 article8이 통과했고 해당 코드/검사는 이번에 불변이다. 중복 Python 검사를 추가하거나 재실행하지 않았다.

## 재생성과 검증 증거

`run_fresh_node.py --output artifacts/generated-fixture-review/fresh-01`을 supplied Mac Python3.14.7/Node24.15.0으로 실행했다. 새 디렉터리만 허용하며 기존 fixture를 복사하지 않는다. 현재 source와 생성 스크립트만 격리 checkout에 복사하고 smoke → ui_priority → article → org를 실제 현재 코드로 생성한다. 마지막에 기존 전체5개 Node 파일(47개)을 한 번 실행한다. 외부/모델/운영 호출은 없다.

`fresh-01/fresh-run.json`은 실제 명령/종료값/소스·fixture hash/시각을, `fresh-01/node-ui.log`는 47통과·0실패·0skip을 기록한다. 원래 workspace fixture와 Q02 보존 fixture에는 쓰지 않았다. Python103/111 및 실제 browser를 불필요하게 반복하지 않았다.

Q02의 Node46/47 실패, publication9/writer10/article8/HTTP10 통과, 실제 browser31 통과, 기준/후보111의 정확히 같은1실패는 `q02-evidence/`에 보존했다. Q02 browser report는 passed지만 operator QA의 visual_review_complete=false/release_ready=false를 유지한다. 이번 Node 실패를 기존111 실패로 합치지 않았다. 이전 Native36은 오래된 fixture를 사용했기 때문에 새 생성 계약을 검증하지 못했다는 한계를 명시한다. 앞으로 위 fresh runner를 사용한다.

## 배포 목록과 남은 운영

Q02 실제298개 source hash와 이전 workspace manifest가 일치한다. 이번 차이는 테스트1개, 나머지297개 불변이다. 최초 운영290 기준 누적 **37개 변경(29개 수정+8개 추가), 후보298개, 기준261개 불변**이다. 이전36개에 이 테스트가 처음 추가 변경으로 들어가므로 37개가 맞다. 포장 검사에서 이전36개 기대를 잘못 유지한 assertion은 이를 바로잡은 후 적용/역적용 hash 검증을 다시 통과했다. 제품/UI 실행 내용·설정·asset hash는 불변이다.

주의할 증거 불일치가 하나 있다. operator receipt의 manifest hash는 `18fe411f…`인데 제공된 Q02 `RECOVERY_CHANGED_FILES.json`의 실제 bytes hash는 `44da6e4c…`다. Q02 실제298개 파일과 그 manifest/source hash 및 이전 workspace source hash는 모두 대조해 일치했다. metadata hash 차이의 원인은 추정하지 않았다. 두 전체 hash와 비교 결과를 `delta-manifest.json`에 기록했으며 operator가 최종 동결 manifest를 확인해야 한다.

기존 보고서/누적 patch는 `before/`, Q02 증거는 `q02-evidence/`에 보존했다. 최신 `RECOVERY_CHANGED_FILES.json`/`artifacts/recovery.patch`를 사용한다. 최종 동결 검증·시각 검토·배포·자연 회차의 비어 있지 않은 현재 유효 기사 게시는 operator 미완료다. 운영 복구/수익 성공을 선언하지 않는다. 모듈화 미착수.
