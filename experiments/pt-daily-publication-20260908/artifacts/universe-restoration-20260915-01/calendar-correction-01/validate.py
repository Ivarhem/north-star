"""Offline, focused calendar/cached-context checks; run from campaign workspace."""
import hashlib,json,os,platform,subprocess,sys
from datetime import datetime,timezone
from pathlib import Path

W=Path(__file__).resolve().parents[3]
R=W/'paper-trader';A=Path(__file__).resolve().parent
BASE=W/'artifacts/universe-restoration-20260915-01/review-01/final-candidate'
now=lambda:datetime.now(timezone.utc).isoformat()
def write(path,data):path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
tests=[
 'tests_terminal.test_calendar_corrections',
 'tests_terminal.test_autonomy.Autonomy.test_calendar_rolls_next_day_without_changing_stable_policy_or_prior_issue_validity',
 'tests_terminal.test_autonomy.Autonomy.test_calendar_missing_tampered_future_and_identity_only_block_prices',
 'tests_terminal.test_autonomy.Autonomy.test_calendar_self_rehashed_forgery_is_not_a_registered_receipt',
 'tests_terminal.test_autonomy.Autonomy.test_calendar_supported_nontrading_end_date_is_not_last_session_expiry',
 'tests_terminal.test_autonomy.Autonomy.test_alias_version_and_timezone_identity_fail_closed',
 'tests_terminal.test_universe.UniverseCycle.test_wide_actual_path_atomic_coverage_readonly_and_names',
 'tests_terminal.test_universe.UniverseCycle.test_success_cache_keeps_times_next_session_requires_new_input',
 'tests_terminal.test_universe.UniverseCycle.test_additive_metadata_migration_and_explicit_read_policy_activation',
]
code=['terminal/session_calendar.py','terminal/universe_cycle.py','terminal/universe_store.py']
last=datetime.fromtimestamp(max((R/p).stat().st_mtime for p in code),timezone.utc).isoformat()
write(W/'CALENDAR_CORRECTION_PROGRESS.json',dict(updated_at=now(),last_code_change_at=last,current_step='집중 검증',
 completed_steps=['146파일 baseline 일치','닫힌 세션/저장 검증 구현','합성100봉 수정 전 실패·수정 후 통과 재현'],blockers=[],
 test_results={'initial_focused_python':{'passed':7}},production_deployed=False,actual_provider_recovery_verified=False))
start=now()
result=subprocess.run([sys.executable,'-B','-m','unittest',*tests,'-v'],cwd=R,env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1'),capture_output=True,text=True)
(A/'focused-tests.log').write_text(result.stdout+result.stderr)
out=dict(started_at=start,completed_at=now(),python=sys.version,platform=platform.platform(),command=[sys.executable,'-B','-m','unittest',*tests,'-v'],
 exit_code=result.returncode,tests_requested=tests,log='focused-tests.log',
 source_hashes={p:hashlib.sha256((R/p).read_bytes()).hexdigest() for p in code},
 evidence_limits=['Synthetic schedule reproduces the two operator-observed incorrect sessions, not a real package/date completeness certification.',
 'No provider/network/credentials/operating database/browser access. Prior146 Ubuntu39/Node7/config37 not rerun.'])
write(A/'validation-results.json',out)
print(result.stdout+result.stderr)
sys.exit(result.returncode)
