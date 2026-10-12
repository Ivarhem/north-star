# 재생성 fixture 기반 UI 회귀 1건 정합성 보완

현재 후보는 operator가 recovery-qa-02에 고정했다. 최종298개/변경36개, manifest 18fe411f0505474d52766017d7c659f59c03c0012f627798fb76db39b23a7b45. 원본 제품/운영 배포는 미수행이다. 같은 사용자 승인 범위에서 마지막 한 가지 검사를 보완한다. Native Goal만 제품 작성자다. 운영/모델/SSH/서비스/다른권한을 변경하지 않는다.

Operator는 기존에 보존된 artifacts를 재사용하지 않고 Q02의 현재 코드로 smoke_investment_evidence.py와 ui_priority_fixture.py를 새로 생성했다. 기사 build_fixture.py도 Q02에서 실제로 새로 실행했다. 결과:
- publication9, writer10, article8, assetsHTTP10 통과
- 기본 producer→reread→core→CLI→article fixture 통과
- 실제 브라우저 --recovery --articles 31개 통과
- 기준/후보111은 기존1실패가 정확히 동일
- Node 전체47개 중46통과/1실패. 이는 기존111의 알려진실패가 아닌 이번 새 검사불일치다.

실패는 tests/test_investment_evidence_ui.mjs:169의 collapsed card uses actual compact observations, Korean labels and retained contrary evidence. /뉴스 방향\(부정적\).*상충/ 기대가 재생성된 추천 카드에 없어서 실패한다. 실제 텍스트에는 합성기업A 가격71000/MFI84/CMF-0.15와 두 기술 반대근거가 남아 있지만 ‘뉴스 방향(부정적)...상충’은 없다. 현재 기사 보완이 미검증 이슈 가격 방향을 추천/급등주의 반대근거로 복사하지 않도록 했기 때문으로 보인다. 기존 artifacts/ui-fixture를 재사용한 Native36검사가 이 불일치를 놓쳤다.

근거: /Users/ivarhem/backups/polestar-pt-daily-publication-20260908/recovery-qa-02/artifacts/operator-node-ui.log, operator-qa-result.json, operator-browser/browser-report.json. Q02 실패 증거는 보존한다.

현재 표시 계약을 기준으로 코드 경로를 대조한 뒤 최소 수정한다. 미확인 가격 방향을 되살려 예전 정규식을 만족시키면 안 된다. 실제로 낡은 기대라면 미검증 이슈 방향이 현재 반대근거로 퍼지지 않는다는 명시적 부정 검증으로 바꾸고, 기술 반대근거 보존 및 유효한 근거의 정상 표시 검증은 유지한다. 잘못된 기대 하나를 그냥 삭제하거나 검증을 약하게 하지 않는다. 유효한 가격 근거가 있는 양성 대조는 기존 article 검사로 충분한지 확인하고 꼭 빠진 경우에만 작게 추가한다. 현재 제품 동작이 맞다면 제품 runtime은 바꾸지 않는다.

반드시 별도 새 격리 fixture 폴더에 현재 smoke/ui_priority/article fixture를 재생성한 뒤 전체 Node47개(또는 필요한 새 검사 추가 수)를 한 번 실행한다. 기존 artifacts를 덮어쓰거나 원래 보존 fixture로 통과를 만들지 않는다. Node tests의 fixture 경로가 고정이면 임시 격리 checkout을 만들거나 명시된 fixture root를 지원하는 최소 수단을 사용한다. runtime전체·Python103·111·browser의 불필요한 재반복은 하지 않는다. operator가 최종 동결본 기준으로 검증한다.

원래 운영 baseline290개를 유지해 누적 RECOVERY_CHANGED_FILES.json / artifacts/recovery.patch와 최신 결과·OPERATOR 인계를 갱신한다. 이번 테스트 정합성 변경과 기존 후보/QA 결과를 구분한다. 모듈화는 아직 시작하지 않는다.

