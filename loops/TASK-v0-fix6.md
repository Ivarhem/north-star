# 수정 명세 6 (AGY 재검토 반영)

`loops/L1-pt-observe/collect.py` 의 저널 파서만 고친다. python 이 쓴 줄 중 `{` 로 시작하지만 JSON 이 아닌 줄이 있으면 지금은 `json.JSONDecodeError` 로 collect 가 죽는다. 그런 줄은 건너뛴다(요약으로 세지 않는다). 테스트 1개 추가. 다른 파일과 실제 운영 기록, `loops/ops/`, `loops/REVIEW-*.json`, `loops/NOTES-*.md` 는 건드리지 않는다. 테스트 전부 통과와 통과 수를 최종 답에 적는다.
