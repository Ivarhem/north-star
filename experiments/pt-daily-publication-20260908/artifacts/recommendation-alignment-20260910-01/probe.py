"""Run the same synthetic source with a selected frozen/current source root."""
import sys,json
from pathlib import Path
from datetime import datetime,timedelta,timezone
root,out=map(Path,sys.argv[1:]);sys.path.insert(0,str(root.resolve()))
from terminal import service,acquisition,query
from terminal.producer import produce
from tests_terminal.test_autonomy import setup_policy,loader,NOW
out.mkdir(parents=True,exist_ok=False);p,m,response=setup_policy()
data=response['chart']['result'][0];end=datetime(2026,9,9,tzinfo=timezone.utc)
data['timestamp']=[int((end-timedelta(days=19-i)).timestamp()) for i in range(20)]
data['indicators']['quote'][0]={'close':list(range(100,119))+[125],'volume':[100000]*20}
data['meta']['tradingPeriods']={}
a,r=out/'a.sqlite3',out/'r.sqlite3';service.initialize(a,r,p)
raw=produce(acquisition.collect(a,m,'same-input',policy=p,clock=lambda:NOW,calendar_loader=loader,
    fetcher=lambda *_:{'status':200,'body':json.dumps(response).encode()}))
result=service.cycle(a,r,raw,policy=p,as_of=NOW,isolated=True)
print(json.dumps({'raw':raw,'record':query.scope(r,'recommendations',NOW)['records'][0],
                  'outcomes':[x['outcome'] for x in result['receipts']]},ensure_ascii=False,indent=2))
