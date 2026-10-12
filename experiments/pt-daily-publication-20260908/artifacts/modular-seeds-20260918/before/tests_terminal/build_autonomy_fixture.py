"""Actual automatic cycle projections using synthetic chart/calendar, no observe JSON."""
import argparse
import copy
import json
from pathlib import Path
from terminal import service,query,acquisition
from terminal.producer import produce
from tests_terminal.test_autonomy import setup_policy,loader,response_at,NOW,NEXT


def build(folder):
    folder=Path(folder);folder.mkdir(parents=True,exist_ok=False)
    a,r=folder/'analysis.db',folder/'read.db';policy,manifest,response=setup_policy()
    service.initialize(a,r,policy)
    def cycle(now,run,data):
        inp=copy.deepcopy(manifest);inp['supplied_sources'][0].update(published_at=now,collected_at=now)
        bundle=acquisition.collect(a,inp,run,policy=policy,clock=lambda:now,calendar_loader=loader,
            fetcher=lambda *_:{'status':200,'body':json.dumps(data).encode()})
        produced=produce(bundle)
        service.cycle(a,r,produced,policy=policy,as_of=now,isolated=True)
        return {'items':query.documents(r,'performance')}
    waiting=cycle(NOW,'automatic-first',response)
    overview=query.overview(r,NOW)
    rec=overview['scopes']['recommendations']['records'][0]
    detail=query.evidence(r,rec['record_id'],NOW)
    observed=cycle(NEXT,'automatic-next',response_at(response,10))
    revised=response_at(response,10);revised['chart']['result'][0]['indicators']['quote'][0]['close'][-2]=121
    blocked=cycle(NEXT,'automatic-revision',revised)
    packet={'synthetic_only':True,'overview':overview,'detail':detail,'waiting':waiting,'observed':observed,'blocked':blocked}
    (folder/'autonomy.json').write_text(json.dumps(packet,ensure_ascii=False,indent=2)+'\n')
    (folder/'policy-synthetic.json').write_text(json.dumps(policy,ensure_ascii=False,indent=2)+'\n')
    return packet

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('folder');build(p.parse_args().folder)
