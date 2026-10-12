# 운영 쓰기 귀속·보호 요약 추가 보완

권한: `pt_recovery_writer_guard_fix_20260909_01`. 로컬 구현/검증 완료,
operator 독립 QA·복구 배포·새 자연 회차 관측은 미완료다. 모듈화는 시작하지 않았다.
직전 recovery-qa-01의 통합9/Node44/HTTP10/브라우저29 통과는 그 동결 후보에 관한
operator 관측이며 이번 후보의 브라우저 통과를 뜻하지 않는다. release_ready=false를 유지한다.

## 확인한 실제 경로

`recovery-writer-paths-exact.json` 관측은 2026-09-09 08:40 KST,
대상은 **2026-09-08T22:15:06Z = 2026-09-09 07:15:06 KST** 시작 회차다.
네 경로를 새 회차 관측으로 쓰거나 과거 PID 귀속이 증명됐다고 소급하지 않았다.

| 관측 단계/UTC 구간 | 변경 경로 | 실제 별도 생산 경로 |
|---|---|---|
| narrative / 22:19:33–43 | /tmp/opendart_financials_latest.json | freshness wrapper → opendart_financial_agent → runtime.write_json → agent_contract.write_json_shared |
| prediction / 22:19:43–49 | state/latest/data_steward_latest.json | freshness wrapper → data_steward → domain_supervisor_lib.emit_supervisor → runtime.write_json_and_static → 공통 file writer |
| prediction / 같은 구간 | /tmp/upper_limit_backfill_latest.json, static/upper_limit_backfill_latest.json | freshness wrapper 뒤쪽 Python 집계 블록의 직접 write_text 두 곳 |

narrative의 scout 병합 선언은 별개의 실제 쓰기여서 유지했다. 이번 네 경로를
narrative/prediction의 선언이나 ignore/allowlist에 추가하지 않았다.

## 변경 증거와 판정

새 `tools/agents/lib/writer_receipts.py`는 **파일 최종 write/rename 구간만** 짧은
공유 flock으로 감싸고, payload 없이 다음 증거를 append한다.

- OS가 반환한 PID/PPID/session ID, pipeline/stage ID(없으면 null), stage별 nonce.
- 정확한 절대 경로, 변경 전후 device/inode/mtime_ns/ctime_ns/size 서명.
- 실제 기록 시각, 버전. 날짜별 `state/writer-audit/YYYY-MM-DD.jsonl`에 기록하고 fsync한다.

공통 `write_json_shared`의 최종 rename/chmod와 wrapper의 upper-limit 두 write를 연결했다.
DB/API/모델 처리·subprocess 대기·전략 계산에는 이 lock을 잡지 않는다. 기존 데이터는
로그로 내보내지 않는다. 파일 서명은 OS metadata의 변경 식별이며 내용 해시나 위변조
방지 전자서명이라고 주장하지 않는다. 같은 OS 계정의 악의적인 receipt 조작을 방어하는
보안 경계가 아니라 협력하는 실제 writer의 동시 변경을 확인하는 장치다.

research observer는 동일 lock 아래 파일 서명과 journal byte cursor를 함께 잡는다.
관측 전/후 cursor 사이 receipt를 읽고 해당 경로의 전체 before→after 연결을 검증한다.
`run_stage_process`가 실제 Popen PID를 얻고 자식에 별도 OS session을 부여한다.
receipt의 PID/session/nonce로 현재 자식과 그 자손을 확인한다.

| 상태 | 조건 | 기존 소비자가 받는 결과 |
|---|---|---|
| verified_external | 현재 자식 PID를 알고, 다른 writer의 receipt 연속성이 관측 시작부터 끝까지 정확히 일치 | 별도 verified_external_writes/count. unexpected_count에서 제외 |
| child_undeclared | 완전한 receipt 연결 안에 현재 stage nonce 또는 실제 child PID/session이 있음 | unexpected_count에 포함, warning_only여도 core 게시 차단 유지 |
| unattributed | receipt 없음/누락/손상, 서명 불일치, 실제 child PID 미확인, 중간 uninstrumented 변경 | unexpected_count에 포함, 보류 유지 |

자식 쓰기 뒤 외부가 마지막에 덮어써도 전체 연결 안의 자식 쓰기를 검출한다.
unrecorded 중간 변경 뒤 정상 외부 receipt가 있어도 앞 서명 불일치로 보류한다.
PID가 존재한다는 이유만으로 외부 변경을 확정하지 않는다. 실제 observed write receipt와
전체 서명 연결이 필요하다. child가 직접 write_text한 미선언 쓰기처럼 공통 writer를
거치지 않는 변경도 unknown으로 남아 게시를 계속 막는다.

`runtime_writer_audit`는 분류·actual stage PID·cursor·해당 receipt metadata(화면 요약 최대80)를
기록한다. 내부 판정은 전체 receipt를 사용한다. `core_publication`/`pipeline_state`의
보호 임계값은 변경하지 않았다. 이들이 사용하는 unexpected_count의 잘못된 전역 귀속을
생산자 증거로 고친 것이다. 구버전 증거에는 receipt가 없으므로 소급해서 차단을 해제하지 않는다.

## lock·timeout·wrapper 영향

freshness wrapper의 기존 market-data lock, research wrapper의 pipeline lock과
`--skip-data-refresh`는 그대로다. 어느 wrapper도 상대 wrapper lock을 취하지 않는다.
receipt lock은 가장 안쪽의 파일 mutation 또는 metadata snapshot에만 잡는다.
이를 보유한 채 기존 outer lock을 기다리거나 subprocess/DB/network를 호출하지 않는다.
상호 대기 순환을 만들지 않으며, 최장2초 후 TimeoutError로 실패한다. 무한 재시도나
스케줄 변경은 없다. 관측 lock을 얻지 못하면 그 시도는 실패하고 게시를 안전하게 통과시키지 않는다.
receipt 기록 중 중단되면 변경 증거가 불완전하므로 다음 관측도 unknown으로 보류한다.
운영 receipt 디렉터리는 참여 프로세스가 동일한 파일·잠금을 읽고 쓸 수 있어야 한다.

별도 child session 때문에 outer wrapper timeout 신호가 자식을 남기지 않도록
main-thread SIGTERM/SIGINT를 실제 소유 child group에 전달한다. stage timeout도 그
group을 종료하고 124/timed_out을 기록한다. 정상 호출 뒤 기존 신호 handler를 복원한다.
중복 종료는 멱등 처리한다. 합성 종료 검사에서 발견한 두 번째 kill 호출 오류는 수정했고
지연된 자식 쓰기가 남지 않음을 재검증했다. OS SIGKILL 자체는 handler가 실행될 수 없는
경우여서 복구 보장을 주장하지 않는다. 이후 발생한 미확정 변경은 계속 보류된다.
정책 실행 제외는 Popen/receipt 관측 경로에 들어가지 않는다.

## 상단 문구와 시각

`static/monitor.js`의 `lifecycleStateText`는 required_gates를 **필수 단계 검사**로만
부른다. 실제 실패 fixture에서 `필수 단계 검사 통과 · 무결성 실패 · 게시 보류`를
함께 표시하고 쓰기 확인/추천 자격은 별도임을 명시한다. unknown은 미확인으로 유지한다.
상단 ISO는 기존 `fmtDateTimeShort`의 한국어/Asia-Seoul 형식을 사용하고 KST를 명시한다.
날짜만 있는 자료는 날짜 그대로다. 정확한 원래 값은 별도 native details에 전부 보존한다.
`build_ui_fixture.py`의 실제 build_pipeline_state→build_org_brief 결과를 실제 renderer로 검사했다.
기존 browser harness의 복구 조직 검사에도 상단 모순 부재·KST·원래 시각 상세를 추가했다.

## 실제 검증

- 영향 Python 83개 통과: writer9, recovery9, lifecycle25, 기존 수용24,
  게시 edge6, HTTP/asset/loading10. 이후 실제 upper backfill 블록 검사 1개 추가,
  writer 전용10개 전부 통과. 고유84개이며 83+10을 합산하지 않는다.
- 실제 renderer Node21개, monitor UI contract, browser harness 문법, shell bash -n 통과.
  actual browser는 재실행하지 않았다. operator가 기존 허용된 환경에서 29개를 다시 확인한다.
- 실제 동시 child/external 프로세스와 barrier를 사용해 외부 쓰기의 게시 가능,
  본인/unknown/혼합 차단을 real isolated SQLite core publication까지 확인했다.
  공통 writer의 opendart·data-steward mirror, wrapper의 실제 upper-backfill 직렬화 블록도 검사했다.
- receipt stale/missing/corrupt·서명 불일치·실제 PID 없음·동일 PID, bounded lock,
  기록 중 예외, stage timeout과 outer termination을 검사했다.
- initial UI cache-key 실패 및 중복 종료 실패 로그를 보존했다. 기준을 낮추지 않고 수정 후 통과했다.
- 111개 broad suite는 이번에는 반복하지 않았다. 직전 operator 기준/후보에서
  `test_trade_gate_never_promotes_committee_support` 한 실패가 동일하다는 증거를 유지한다.
  해당 추천 gate 구현/예상값은 수정하지 않았다.
- Python3.12 문법 파싱, 290개 기준 최소 patch 적용/역적용 hash 통과.
  실제 runtime은 Mac3.14.7/Node24.15.0이고 Ubuntu3.12는 operator 재검증 대상이다.

합성 200개 동일 JSON: 단순 쓰기0.128732초, receipt 포함0.344325초;
200파일 snapshot20회0.162511초, receipt200행/110,490bytes. 추가 모델/외부호출0.
receipt 비용은 새 metadata I/O이며 이 측정으로 운영 지연을 예측하지 않는다.
현재 분석/이력 fingerprint를 바꾸거나 모델 분석을 늘리지 않는다. 기록은 날짜별 append이고
자동 삭제·VACUUM·대량 이관·새 일일 생성 한도는 추가하지 않았다. 운영 보존/용량 정책은 별도 관측한다.

## 인계

누적 manifest/patch는 계속 배포본290개 기준이다. 후보294개, 24개 수정+4개 추가=28개,
266개 기존 파일 hash 불변. 직전 recovery-qa-01 후보와 이번 후보의 변경은13개 파일이다.
`delta-manifest.json`에 before/after를 제공한다. 이전 recovery report/manifest/patch/검증 결과는
이 디렉터리에 원래 bytes로 보존했다. 원래 audit/UI deployment receipt도 불변이다.

`OPERATOR.md`의 명령으로 영향 검사·브라우저 재검증 후 operator가 기존 최소 적용 절차를
수행한다. 생산 서비스/SSH/계좌/실제 모델/DB를 worker가 호출한 사실은 없다.
다음 자연 회차에서 새 receipt가 생성되는 네 경로를 확인해야 하며 이전 08:40 관측에
새 receipt를 붙여 성공이라고 기록하면 안 된다. calendar/공급자 age 정책 부족은 여전히
별도 입력 조건이고, 이 코드 수정으로 가격을 fresh로 승격하지 않는다.
