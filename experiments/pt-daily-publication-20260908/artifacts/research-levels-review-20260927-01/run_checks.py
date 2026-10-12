"""One owner-requested bounded review: existing synthetic tests, no source edits."""
import json,os,platform,subprocess,sys
from datetime import datetime,timezone
from pathlib import Path
A=Path(__file__).resolve().parent;W=A.parents[1];R=W/'paper-trader'
NODE='/Users/ivarhem/.nvm/versions/node/v24.15.0/bin/node'
now=lambda:datetime.now(timezone.utc).isoformat()
tests=[
 'tests_terminal.test_kis_research_levels.KISResearchLevels',
 'tests_terminal.test_research_price_plan.ResearchPlan',
 'tests_terminal.test_kis_prices.KISPrices.test_stale_grace_future_calendar_missing_and_adjusted_basis',
 'tests_terminal.test_kis_prices.KISPrices.test_twenty_bars_both_markets_atomic_reread_readonly_references',
 'tests_terminal.test_paper_command_guard.CommandGuard',
 'tests_terminal.test_paper_repeat.PaperRepeat.test_A1_future_ids_not_needed_binding_fixed_and_immutable',
 'tests_terminal.test_paper_repeat.PaperRepeat.test_A2_ownership_live_direct_command_and_budget',
 'tests_terminal.test_paper_repeat.PaperRepeat.test_B2_interruptions_recover_in_new_runner_without_duplicate_effects',
 'tests_terminal.test_paper_repeat.PaperRepeat.test_B2_concurrent_execution_lock_and_stale_progress_cas',
 'tests_terminal.test_daily_selection.DailySelection.test_rank_risk_order_duplicates_and_plan_independence',
]
checks=[('python',[sys.executable,'-B','-m','unittest',*tests,'-v'],{})]
for label,module in [('adjusted','build_kis_research_fixture'),('original','build_kis_fixture'),('yahoo','build_research_plan_fixture')]:
    checks.append((label+'-fixture',[sys.executable,'-B','-m','tests_terminal.'+module,str(A/(label+'-fixture'))],{}))
checks.append(('renderer',[NODE,'--test','tests_terminal/test_kis_research_ui.mjs','tests_terminal/test_kis_ui.mjs','tests_terminal/test_research_plan_ui.mjs'],
 {'PT_KIS_RESEARCH_FIXTURE':str(A/'adjusted-fixture'),'PT_KIS_FIXTURE':str(A/'original-fixture'),'PT_TERMINAL_FIXTURE':str(A/'yahoo-fixture')}))
results=[]
for name,cmd,env in checks:
    start=now();result=subprocess.run(cmd,cwd=R,env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1',**env),capture_output=True,text=True,timeout=150)
    (A/(name+'.log')).write_text(result.stdout+result.stderr)
    results.append(dict(check=name,command=cmd,env=env,started_at=start,completed_at=now(),exit_code=result.returncode,log=name+'.log'))
    (A/'checks.json').write_text(json.dumps(dict(owner_request='pt_owner_review_20260927_1790515649915',
        scope='read-only bounded CR014 and P2-A safety review',python=sys.version,platform=platform.platform(),checks=results,
        product_edits=False,browser_executed=False,production_accessed=False),ensure_ascii=False,indent=2)+'\n')
    print(name,result.returncode,flush=True)
    if result.returncode and name.endswith('fixture'):break
