"""Fresh synthetic adapter→publication→query states for renderer/operator Chrome."""
import argparse
import copy
import json
from pathlib import Path
from terminal import acquisition, service, query
from terminal.producer import produce
from tests_terminal.test_prices import quote_fixture
from tests_terminal.fixtures import NOW
from tests_terminal.build_fixture import build as base_fixture


def build(folder):
    folder=Path(folder);folder.mkdir(parents=True,exist_ok=False)
    packet=base_fixture(folder/'base')
    p,m,response=quote_fixture()
    response['chart']['result'][0]['meta']['longName']='합성 반도체 기업'
    a,r=folder/'analysis.sqlite3',folder/'read.sqlite3'
    service.initialize(a,r,p)
    def run(name,fetcher):
        bundle=acquisition.collect(a,m,name,policy=p,clock=lambda:NOW,fetcher=fetcher)
        service.cycle(a,r,produce(bundle),policy=p,as_of=NOW,isolated=True)
        return query.overview(r,NOW)
    current=run('price-current',lambda *_:{'status':200,'body':json.dumps(response).encode()})
    rid=current['scopes']['recommendations']['records'][0]['record_id']
    detail=query.evidence(r,rid,NOW)
    past=query.overview(r,'2026-09-10T07:00:00Z')
    last_good=run('price-failed',lambda *_:{'status':429,'retry_after':'3600'})
    # A separate DB proves failed-first has no invented prior recommendation.
    a,r=folder/'failure-a.sqlite3',folder/'failure-r.sqlite3'
    service.initialize(a,r,p)
    failed=run('price-failed-first',lambda *_:{'status':429})
    a,r=folder/'zero-a.sqlite3',folder/'zero-r.sqlite3'
    service.initialize(a,r,p)
    held=copy.deepcopy(response)
    held['chart']['result'][0]['indicators']['quote'][0]['close']=[110,109,108,107,106,105,104]
    zero=run('price-normal-zero',lambda *_:{'status':200,'body':json.dumps(held).encode()})
    packet['price_recovery']={'current':current,'past':past,'last_good':last_good,'failed':failed,'zero':zero,'detail':detail,
                              'note':'Synthetic only. Numeric target/stop unavailable; current strategy has no compatible formula.'}
    (folder/'fixture.json').write_text(json.dumps(packet,ensure_ascii=False,indent=2)+'\n')
    return packet

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('folder');build(parser.parse_args().folder)
