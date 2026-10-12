"""Bounded offline CR014 acceptance; preserve logs, fresh fixture directories only."""
import json,os,platform,subprocess,sys
from datetime import datetime,timezone
from pathlib import Path
A=Path(__file__).resolve().parent;W=A.parents[1];R=W/'paper-trader'
if len(sys.argv)>1:
    if sys.argv[1]!='final':raise ValueError('only_final_label_supported')
    A=A/'validation-final';A.mkdir(exist_ok=False)
NODE='/Users/ivarhem/.nvm/versions/node/v24.15.0/bin/node'
now=lambda:datetime.now(timezone.utc).isoformat()
def dump(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n')
last=datetime.fromtimestamp(max((R/p).stat().st_mtime for p in ['terminal/research_price_plan.py','terminal/assets/components.js']),timezone.utc).isoformat()
dump(W/'RESEARCH_LEVELS_PROGRESS.json',dict(updated_at=now(),last_code_change_at=last,current_step='관련 Python·실제 renderer 합성 검증',
 implementation={'completed':['149기준 hash일치','동일응답 수정종가 비교 계약','원주가 보류·기업행사 unknown 유지','UI 기준/한계 설명']},
 tests={'initial':{'passed':25,'failed':2,'resolved_causes':['낡은 adjusted-null 기대','조회/저장 정렬을 동일하다고 가정한 검사'],'log_excerpt':'artifacts/research-levels-20260916-01/initial-final-output.log'}},
 blockers=[],production_deployed=False,actual_numeric_publication_verified=False))
commands=[('python',[sys.executable,'-B','-m','unittest',
 'tests_terminal.test_kis_research_levels.KISResearchLevels',
 'tests_terminal.test_research_price_plan.ResearchPlan',
 'tests_terminal.test_kis_prices.KISPrices.test_stale_grace_future_calendar_missing_and_adjusted_basis',
 'tests_terminal.test_kis_prices.KISPrices.test_twenty_bars_both_markets_atomic_reread_readonly_references','-v'],{}),
 ('adjusted-fixture',[sys.executable,'-B','-m','tests_terminal.build_kis_research_fixture',str(A/'adjusted-fixture')],{}),
 ('original-fixture',[sys.executable,'-B','-m','tests_terminal.build_kis_fixture',str(A/'original-fixture')],{}),
 ('yahoo-fixture',[sys.executable,'-B','-m','tests_terminal.build_research_plan_fixture',str(A/'yahoo-fixture')],{}),
 ('renderer',[NODE,'--test','tests_terminal/test_kis_research_ui.mjs','tests_terminal/test_kis_ui.mjs','tests_terminal/test_research_plan_ui.mjs'],
 {'PT_KIS_RESEARCH_FIXTURE':str(A/'adjusted-fixture'),'PT_KIS_FIXTURE':str(A/'original-fixture'),'PT_TERMINAL_FIXTURE':str(A/'yahoo-fixture')})]
results=[]
for name,cmd,env in commands:
    start=now();r=subprocess.run(cmd,cwd=R,env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1',**env),capture_output=True,text=True)
    (A/(name+'.log')).write_text(r.stdout+r.stderr)
    results.append(dict(name=name,command=cmd,env=env,started_at=start,finished_at=now(),exit_code=r.returncode,log=name+'.log'))
    dump(A/'validation-results.json',dict(python=sys.version,platform=platform.platform(),checks=results,synthetic_only=True,browser_executed=False,production_deployed=False))
    print(name,r.returncode,flush=True)
    if r.returncode:print(r.stdout+r.stderr);sys.exit(r.returncode)
