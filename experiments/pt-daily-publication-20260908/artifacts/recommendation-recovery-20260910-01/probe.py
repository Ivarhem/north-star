"""Synthetic before/after check; argv source root and new output directory."""
import sys,json
from pathlib import Path
root,out=map(Path,sys.argv[1:]);sys.path.insert(0,str(root.resolve()))
from terminal import service,acquisition,query
from terminal.producer import produce
from tests_terminal.test_prices import quote_fixture
from tests_terminal.fixtures import NOW
out.mkdir(parents=True,exist_ok=False)
p,m,response=quote_fixture();a,r=out/'a.sqlite3',out/'r.sqlite3'
service.initialize(a,r,p)
raw=produce(acquisition.collect(a,m,'same-synthetic-proof',policy=p,clock=lambda:NOW,
    fetcher=lambda *_:{'status':200,'body':json.dumps(response).encode()}))
service.cycle(a,r,raw,policy=p,as_of=NOW,isolated=True)
rec=query.scope(r,'recommendations',NOW)['records'][0]
print(json.dumps({'synthetic_only':True,'record':rec,'technical_last':next(x for x in raw['records'] if x['scope']=='recommendations')['technical']['last'],
                  'explicit_price_present':'price_reference' in rec},ensure_ascii=False,indent=2))
