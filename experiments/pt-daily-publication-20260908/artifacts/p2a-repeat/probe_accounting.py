"""Read-only independent oracle over a freshly generated synthetic P2-A fixture."""
import argparse,json,sqlite3
from pathlib import Path
from decimal import Decimal
from contextlib import closing


def probe(folder):
    folder=Path(folder).resolve();fixture=json.loads((folder/'paper-repeat.json').read_text())
    assert fixture['synthetic_only'] is True
    a=folder/'full/state/terminal/analysis.sqlite3';r=folder/'full/state/terminal/read.sqlite3'
    expected={
      'buy-fill':{'cash':'1598','quantity':4,'cost_basis':'402','equity':'1998','fees':'2'},
      'sell-fill':{'cash':'1817','quantity':2,'cost_basis':'201','realized_pnl':'18','equity':'2037','fees':'3'},
      'mark3':{'cash':'1817','quantity':2,'cost_basis':'201','realized_pnl':'18','unrealized_pnl':'15','equity':'2033','total_pnl':'33','net_return_pct':'1.65','fees':'3','reserved':'0','fill_count':2,'benchmark_return_pct':'-10','max_drawdown_pct':'0.196367'}}
    observations=[]
    with closing(sqlite3.connect(a.as_uri()+'?mode=ro',uri=True)) as db:
        requests={step:json.loads(raw) for step,raw in db.execute('SELECT step_id,request FROM paper_plan_commands LIMIT 300')}
        docs=[json.loads(row[0]) for row in db.execute('SELECT payload FROM paper_simulation_outbox ORDER BY revision LIMIT 300')]
        for step,values in expected.items():
            doc=next(x for x in docs if x['last_attempt']['command_id']==requests[step]['command_id'])
            for k,v in values.items():
                actual=doc['metrics'][k];assert actual is not None and Decimal(str(actual))==Decimal(str(v)),(step,k,actual,v)
                observations.append({'step':step,'metric':k,'expected':str(v),'actual':actual})
        counts={t:db.execute('SELECT count(*) FROM '+t).fetchone()[0] for t in ('paper_plans','paper_plan_bindings','paper_plan_commands','paper_simulation_events','paper_simulation_outbox')}
    with closing(sqlite3.connect(r.as_uri()+'?mode=ro',uri=True)) as db:
        row=db.execute("SELECT payload FROM performance WHERE id LIKE 'paper-simulation:%' LIMIT 1").fetchone()
        current=json.loads(row[0]);assert current['metrics']==fixture['simulation']['metrics']
    return {'status':'passed','comparisons':observations,'comparison_count':len(observations),'published_query_equals_final_fixture':True,
            'rows':counts,'analysis_bytes':a.stat().st_size,'read_bytes':r.stat().st_size,
            'synthetic_only':True,'production_or_profitability_verified':False}

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('fixture');args=parser.parse_args()
    print(json.dumps(probe(args.fixture),ensure_ascii=False,indent=2))
