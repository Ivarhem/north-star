# 최종 fixture 정합성 확인

최신 source 후보298개/원래290 기준 누적37개 변경이다. Q02 대비 제품 runtime은 같고 `tests/test_investment_evidence_ui.mjs` 하나만 달라졌다. Q02 실패 증거와 이전 보고서는 이 폴더에 보존했다.

campaign root에서 기존 허용된 Python/Node를 지정한다. Ubuntu에서는 기존 격리 Python3.12/Node 경로를 사용하며 설치나 sandbox 변경은 없다.

```sh
export PT_PY=/Users/ivarhem/backups/polestar-investment-evidence-20260908/qa-venv/bin/python
export PT_NODE=/Users/ivarhem/.nvm/versions/node/v24.15.0/bin/node
export PYTHONDONTWRITEBYTECODE=1
"$PT_PY" artifacts/generated-fixture-review/run_fresh_node.py --output artifacts/generated-fixture-review/operator-fresh-01
```

출력 폴더는 반드시 새 경로여야 한다. runner는 현재 source와 생성 스크립트만 격리 checkout에 복사해 smoke/ui/article/org fixture를 새로 만든 다음 전체 Node47을 한 번 실행한다. 이전 fixture를 가져오거나 덮어쓰지 않는다. 결과는 새 폴더의 `fresh-run.json`, `node-ui.log`와 생성 fixture에 남는다. 작업공간 밖으로 source/DB를 내보내지 않는다.

현재 source manifest와 생성에 사용한 `fresh-run.json.source_manifest`가 같아야 하며 Node47/0fail/0skip을 확인한다. Q02 대비 테스트1개 변경과 나머지 소스297개 불변은 `delta-manifest.json` 참조. Q02 receipt가 보고한 manifest hash와 제공 파일 bytes hash의 차이도 이 파일에 기록돼 있으므로 operator 최종 seal에서 확인한다. 실제 source 비교는 일치했다.

이번 수정 때문에 Python103/111/browser를 전부 반복할 필요는 없다. Q02 publication9/writer10/article8/HTTP10/browser31과 기존111 동일1실패 증거를 구분해 재사용하되, 최종 동결본과 runtime hash 연결을 남긴다. 기존 유효 가격 양성 대조는 article8 안에 있고 이번에 불변이다. 시각 검토/최종 QA 여부는 operator가 실제 관측으로 기록한다.

누적 배포·백업·역적용·자연 회차 관측은 [기사 게시 OPERATOR](../article-publication-review/OPERATOR.md)의 절차를 따른다. 그 문서의 당시36개 변경 수 대신 최신37개 manifest를 적용한다. 기준290/후보298과 추가8개 파일은 같다. 이전 Q02 후보 위에 원래290 기준 누적 patch를 중복 적용하지 않는다. 기존 서비스/스케줄/auth/계좌는 worker가 변경하지 않았다.

자연 회차의 비어 있지 않은 유효 기사 subset, 범주별 원래 시각/identity, 가격 반응 제한·추천 보호·last-good은 별도 운영 확인이 필요하다. 모듈화는 아직 시작하지 않는다.
