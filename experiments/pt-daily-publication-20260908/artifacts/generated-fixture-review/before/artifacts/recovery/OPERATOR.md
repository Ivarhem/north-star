# 최신 복구 후보 검증·적용·관측

기사 게시 보완을 포함한 후보298개, 최초 배포290개 기준 누적36개 변경이다.
현재 절차는 [기사 게시 OPERATOR.md](../article-publication-review/OPERATOR.md)를 따른다.
기본 정책과 추가 runtime 파일을 함께 적용하고 실제 기사 subset을 자연 회차에서 확인한다.
직전 writer의 receipt/보호 검증도 유지한다. 독립QA·배포·자연실행은 operator 대기다.

이전 절차의 원문은 [OPERATOR-before.md](../article-publication-review/OPERATOR-before.md)에
보존했다. 이전 파일 수/브라우저 검사 수를 현재 후보에 적용하지 않는다.
최신 cumulative manifest는 `RECOVERY_CHANGED_FILES.json`, patch는 `artifacts/recovery.patch`다.
실제 Python3.12/브라우저/최소 적용·역적용/읽기 전용 관측 명령은 위 최신 절차에 포함돼 있다.
