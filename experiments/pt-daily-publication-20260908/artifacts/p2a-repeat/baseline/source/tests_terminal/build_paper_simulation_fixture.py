"""Fresh synthetic P1 UI projections and explicit command examples. No network."""
import argparse,json
from pathlib import Path
from unittest.mock import patch
from tests_terminal.paper_simulation_fixture import SimulationFixture

def build(folder):
    folder=Path(folder);folder.mkdir(parents=True,exist_ok=False)
    f=SimulationFixture(folder/'full');full=f.accounting()
    (folder/'commands.json').write_text(json.dumps(f.commands,ensure_ascii=False,indent=2)+'\n')
    (folder/'declaration.example.json').write_text(json.dumps(f.commands[0],ensure_ascii=False,indent=2)+'\n')
    blocked=f.run('mark','2026-09-12T08:10:00+00:00')
    p=SimulationFixture(folder/'partial');p.declaration['max_fill_shares']=4;p.declare();oid=p.buy();cid=p.source(10,100)
    partial=p.run('fill','2026-09-10T08:10:00+00:00',intent_id=oid,price_candidate_id=cid)
    g=SimulationFixture(folder/'gaps');g.declare();oid=g.buy();cid=g.source(10,100);g.run('fill','2026-09-10T08:10:00+00:00',intent_id=oid,price_candidate_id=cid)
    cid=g.source(12,108);gaps=g.mark(12,cid)
    z=SimulationFixture(folder/'hold');z.declare();hold=z.run('hold')
    data={'synthetic_only':True,'full':full,'blocked':blocked,'partial':partial,'gaps':gaps,'hold':hold}
    (folder/'paper-simulation.json').write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
    print('P1 synthetic source -> publication -> orders -> accounting projections generated')

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('folder')
    with patch('urllib.request.urlopen',side_effect=AssertionError('offline only')):build(parser.parse_args().folder)
