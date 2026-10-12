"""Actual synthetic acquisition/production/stores/query, no market calls."""
import argparse,json
from pathlib import Path
from terminal import service,acquisition,query
from terminal.producer import produce
from tests_terminal.test_research_price_plan import input_fixture
from tests_terminal.test_autonomy import loader,NOW
from tests_terminal.build_price_reference_fixture import build as base_fixture


def build(folder):
    folder=Path(folder);folder.mkdir(parents=True,exist_ok=False)
    packet=base_fixture(folder/'base');p,m,response=input_fixture()
    a,r=folder/'a.sqlite3',folder/'r.sqlite3';service.initialize(a,r,p)
    def run(run_id,body):
        raw=produce(acquisition.collect(a,m,run_id,policy=p,clock=lambda:NOW,calendar_loader=loader,
            fetcher=lambda *_:{'status':200,'body':json.dumps(body).encode()}))
        service.cycle(a,r,raw,policy=p,as_of=NOW,isolated=True)
        return query.overview(r,NOW)
    current=run('research-current',response)
    rid=current['scopes']['recommendations']['records'][0]['record_id']
    detail=query.evidence(r,rid,NOW);past=query.overview(r,'2026-09-15T09:00:00Z')
    # Nineteen complete bars still pass unchanged recommendation gates, but no plan.
    _,_,short=input_fixture(19);unavailable=run('research-short',short)
    packet['research_scenarios']={'current':current,'past':past,'unavailable':unavailable,
        'zero':packet['price_recovery']['zero'],'failed':packet['price_recovery']['failed'],'detail':detail}
    (folder/'fixture.json').write_text(json.dumps(packet,ensure_ascii=False,indent=2)+'\n')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('folder');build(p.parse_args().folder)
