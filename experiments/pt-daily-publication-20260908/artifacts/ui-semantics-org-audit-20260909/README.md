# 오프라인 감사 재현

제품 수정용 테스트가 아니라, 배포 코드의 현재 의미를 재현하는 감사 probe다. 실패 동작을 성공적으로 재현한 assertion도 `passed`이므로 제품 정상 판정으로 사용하지 않는다.

workspace 루트에서:

```sh
PYTHONDONTWRITEBYTECODE=1 /Users/ivarhem/backups/polestar-investment-evidence-20260908/qa-venv/bin/python artifacts/ui-semantics-org-audit-20260909/probe.py
/Users/ivarhem/.nvm/versions/node/v24.15.0/bin/node artifacts/ui-semantics-org-audit-20260909/probe.mjs
```

Python은 필요한 함수·문장만 AST로 선택하고, Node는 실제 UI 함수를 VM에서 호출한다. app startup/DB/API/network/subprocess/browser를 실행하지 않는다. 합성 ID와 상태는 운영 데이터의 가린 부분을 복원한 값이 아니다.

`extract_runtime.py`는 사용자 지정 evidence root에서 이미 정제한 집계만 선택한다. 운영 접속 명령이 아니다. 운영 표본이 없는 환경에서는 실행하지 않아도 순수 probe 두 개는 재현 가능하다.

`findings.json`의 F01–F06은 `python-results.json`, `node-results.json`, `runtime-selected.json`을 참조한다. `hashes-before.json`과 `hash-verification.json`은 제품 290개 및 기존 최상위 산출물 보존 증거다. 제품 수정·배포·회귀 suite 재실행은 하지 않았다. 다음 실제 브라우저 확인은 operator의 기존 허용 환경에서 수행하며 이 감사는 브라우저 설치나 sandbox 우회를 요구하지 않는다.
