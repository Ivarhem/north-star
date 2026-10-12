"""Record local evidence and freeze a final checkpoint. No production operations."""
import hashlib
import json
import shutil
from datetime import datetime,timezone
from pathlib import Path

W=Path(__file__).resolve().parents[2];R=W/"paper-trader";A=W/"artifacts/whole-refactor"
now=datetime.now(timezone.utc).isoformat()
def read(name):return json.loads((A/name).read_text())
manifest=read("source-manifest.json")
assert all(hashlib.sha256((R/name).read_bytes()).hexdigest()==sha for name,sha in manifest.items())
python_log=(A/"complete-python.log").read_text();node_log=(A/"complete-node.log").read_text()
assert "Ran 48 tests" in python_log and "\nOK\n" in python_log
assert "tests 17" in node_log and "fail 0" in node_log
assert read("patch-forward-verification.json")["passed"] and read("patch-reverse-verification.json")["passed"]
checks=[
 ("producer_to_read_model","RSS/Atom/file→normalize→analysis DB→reread→subset publication→query→renderer","test_acquisition; test_publication; test_ui"),
 ("temporal_contract","발행/수정/수집/날짜 정밀도·원래 분석·평가/저장 분리","test_boundaries; test_acquisition"),
 ("no_laundering","모든 사용 기사 검증, 미확인 가격·미래/만료 기사 제외","test_publication; test_boundaries"),
 ("reuse","상세 분석·원래 run/stage/time 보존, 304 수집시각 보존","test_acquisition; test_boundaries"),
 ("validity","조회 중 만료·새 완료 세션·정책 hash/version 변경","test_boundaries; test_publication"),
 ("atomicity","포인터 직전 실패와 read commit 이후 ack 실패 재시도","test_publication"),
 ("ordering","늦은 옛 회차 차단, run identity 충돌 오류","test_publication"),
 ("zero_last_good","정상 hold→추천0 전환, 실패/제외/unknown/last-good 분리","test_publication; test_ui"),
 ("safety","critic/regime/risk/committee/lifecycle/integrity/writer 미확인 시 추천 보류","test_publication"),
 ("pure_query","GET readonly/no init/no network/no subprocess, analysis lock 중 조회","test_product; test_boundaries; test_publication"),
 ("auth","PBKDF2/HMAC, external POST-only login contract, root_path, unauthorized401","test_product"),
 ("execution","paused/unknown/duplicate 차단, 실제 합성 child/별도세션 grandchild 종료","test_execution; test_product"),
 ("semantic_status","process returncode0과 blocked/partial/failed 분리","test_execution; test_ui"),
 ("paper_outcomes","판단시점 실제 게시 연결·이후 관측·명시 비용·미확인 구분","test_product; build_fixture"),
 ("migration","원본 읽기전용, 모든 테이블/타입·opaque 보존, 멱등, 역사만 투영","test_product; build_fixture; test_ui"),
 ("boundaries","단방향 의존·단일 registry·구형 app 진입점 제거","test_boundaries"),
 ("source_release","43개 source-only manifest와 정·역 patch, 302개 baseline 복원","patch-forward/reverse-verification.json")]
pending=[
 {"scope":"M5","item":"actual_browser","reason":"기존 worker sandbox 제한 유지. 실제 Chrome harness/200% native zoom/시각 확인은 operator 미실행"},
 {"scope":"M5","item":"linux_process_inventory","reason":"실제 ps inventory/subreaper 미검증. 로컬은 메타데이터만 합성; OS 자식·신호·잠금은 실제 사용"},
 {"scope":"M5","item":"production_activation","reason":"운영 auth/proxy·DB 사본 이관·실제 feed/가격 계약/보호 receipt 연결·배포·제한 게시 회차·필요 예약 재개 미수행"}]
result={"schema":"pt.whole_refactor_validation.v1","updated_at":now,"authority":"pt_whole_project_redesign_20260909_01",
        "local_implementation":"M0-M4 complete","python":{"passed":48,"failed":0,"log":"artifacts/whole-refactor/complete-python.log","runtime":"3.14.7"},
        "node":{"passed":17,"failed":0,"log":"artifacts/whole-refactor/complete-node.log","runtime":"24.15.0","actual_renderer":True,"actual_browser":False},
        "acceptance":[{"id":key,"contract":contract,"status":"local_pass","evidence":evidence} for key,contract,evidence in checks],
        "operator_pending":pending,"source_manifest_sha256":hashlib.sha256((A/"source-manifest.json").read_bytes()).hexdigest(),
        "resource_comparison":"artifacts/whole-refactor/complete-resources/resource-comparison.json",
        "ui_artifacts":"artifacts/whole-refactor/final-fixture/rendered",
        "production_deployed":False,"schedules_enabled":False,"natural_nonempty_publication_verified":False,"economic_outcome_verified":False,
        "legacy_known_failure":"preserved historical 111-suite watch/research_watch failure; retired suite not rerun or reclassified as a new-product pass"}
(A/"validation-results.json").write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n")
checkpoint=A/"checkpoints/M4-final-fixed-release"
checkpoint.mkdir(parents=True,exist_ok=False)
for name in manifest:
    target=checkpoint/"source"/name;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(R/name,target)
for name in ("source-manifest.json","patch.diff","rollback.diff","validation-results.json"):
    shutil.copyfile(A/name,checkpoint/name)
design=A/"checkpoints/M0-design-record"
design.mkdir(parents=True,exist_ok=False)
for name in ("WHOLE_REFACTOR_TASK_SPEC.md","WHOLE_REFACTOR_PLAN.md","FEATURE_DECISIONS.md","MODULE_MAP.md","CHANGE_IMPACT_TEST_MATRIX.md"):
    shutil.copyfile(W/name,design/name)
(design/"record.json").write_text(json.dumps({"packaged_at":now,"note":"M0 decisions made before M1; this immutable handoff copy was packaged at finalization, not a fabricated earlier checkpoint"},indent=2)+"\n")
p=W/"WHOLE_REFACTOR_PROGRESS.json";progress=json.loads(p.read_text())
code_files=[R/name for name in manifest if name.endswith((".py",".js",".mjs",".css",".html",".json"))]
progress.update(updated_at=now,last_code_change_at=datetime.fromtimestamp(max(x.stat().st_mtime for x in code_files),timezone.utc).isoformat(),
                phase="implementation_complete",current_milestone="M4",current_one="M0–M4 코드·격리 검증·소스/patch/이관 인계 고정 완료",
                next_one="M5 operator 독립 QA 후 제한 회차 검증; 운영 예약 중지 유지",blockers=pending,
                checkpoint_path=str(checkpoint.relative_to(W)),production_deployed=False,schedules_enabled=False,release_ready=False,
                independent_qa_complete=False,natural_publication_verified=False)
progress["completed_slices"]=["M0-design",*progress["completed_slices"],"M4-final-fixed-release"]
progress["test_results"].append({"slice":"final","python_passed":48,"node_passed":17,"patch_forward":"exact 43 hashes","patch_reverse":"exact 302 hashes","validation_ref":"artifacts/whole-refactor/validation-results.json"})
p.write_text(json.dumps(progress,ensure_ascii=False,indent=2)+"\n")
refs=["WHOLE_REFACTOR_PROGRESS.json","WHOLE_REFACTOR_IMPLEMENTATION_REPORT.md","WHOLE_REFACTOR_README.md","WHOLE_REFACTOR_CHANGED_FILES.json","FEATURE_DECISIONS.md","MODULE_MAP.md","CHANGE_IMPACT_TEST_MATRIX.md","MIGRATION_RUNBOOK.md","artifacts/whole-refactor/validation-results.json","artifacts/whole-refactor/patch.diff","artifacts/whole-refactor/OPERATOR.md"]
assert all((W/name).is_file() for name in refs)
(W/"status.json").write_text(json.dumps({"phase":"implementation_complete","summary":"전체 재설계 M0–M4 로컬 구현 완료. Python48·렌더17 검사와 소스43개/원본302개 patch 왕복 해시 검증 통과. 실제 브라우저·Linux·운영 이관/배포·유효 기사 회차·예약 재개는 M5 operator 미완료이며 배치 중지를 유지한다.","artifact_refs":refs},ensure_ascii=False,indent=2)+"\n")
print(json.dumps({"local_complete":True,"source_files":len(manifest),"python":48,"node":17,"operator_pending":len(pending),"checkpoint":str(checkpoint.relative_to(W))}))
