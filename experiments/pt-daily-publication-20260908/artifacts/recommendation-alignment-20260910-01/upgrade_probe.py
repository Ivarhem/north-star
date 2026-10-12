"""101-source synthetic DB → new first plan binding, without DDL/history rewrite."""
import sys,json,sqlite3,shutil
from contextlib import closing
from pathlib import Path
A=Path(__file__).resolve().parent;W=A.parents[1];sys.path.insert(0,str(W/'paper-trader'))
from terminal import service,query
from tests_terminal.test_autonomy import setup_policy,NOW
out=A/'upgrade-synthetic';out.mkdir(exist_ok=False)
for name in ['a.sqlite3','r.sqlite3']:shutil.copy2(A/'probe-before'/name,out/name)
a,r=out/'a.sqlite3',out/'r.sqlite3'
def read():
    with closing(sqlite3.connect(a)) as db:
        return dict(db.execute('SELECT id,payload FROM analyses')),dict(db.execute('SELECT id,payload FROM candidates'))
before,old_candidates=read();assert all('research_price_plans' not in json.loads(v) for v in before.values())
raw=json.loads((A/'probe-before.json').read_text())['raw'];p,_,_=setup_policy()
service.cycle(a,r,raw,policy=p,as_of=NOW,isolated=True)
after,candidates=read()
for key,value in before.items():
    old=json.loads(value);new=json.loads(after[key]);new.pop('research_price_plans',None);assert old==new
assert all(candidates[k]==v for k,v in old_candidates.items())
plan=query.scope(r,'recommendations',NOW)['records'][0]['research_price_plan']
assert plan['P']==125 and plan['S']==100 and plan['T']==175
service.cycle(a,r,raw,policy=p,as_of=NOW,isolated=True)
assert query.scope(r,'recommendations',NOW)['records'][0]['research_price_plan']==plan
(A/'upgrade-results.json').write_text(json.dumps({'status':'passed','synthetic_only':True,'prior_analysis_inputs_metadata_unchanged':True,'prior_candidate_payloads_unchanged':True,'plan_bound_once':True,'PST':[125,100,175]},indent=2)+'\n')
