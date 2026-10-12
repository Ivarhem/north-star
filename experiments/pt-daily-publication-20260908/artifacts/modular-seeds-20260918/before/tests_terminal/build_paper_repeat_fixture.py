"""Fresh offline P2-A actual projections; never operating records."""
import argparse,json
from pathlib import Path
from unittest.mock import patch
from tests_terminal.paper_repeat_fixture import RepeatFixture,at


def build(folder):
    folder=Path(folder);folder.mkdir(parents=True,exist_ok=False)
    f=RepeatFixture(folder/'full');f.repeat('register');f.repeat(through=at(9));cid=f.source(10,100)
    partial=f.repeat(through=at(10),inputs={'d1':cid})
    for day,price in ((11,110),(12,108)):
        cid=f.source(day,price);f.repeat(through=at(day),inputs={'d'+str(day-9):cid})
    full=f.run_summary()
    (folder/'plan.example.json').write_text(json.dumps(f.repeat_requests[0],ensure_ascii=False,indent=2)+'\n')
    (folder/'requests.json').write_text(json.dumps(f.repeat_requests,ensure_ascii=False,indent=2)+'\n')
    w=RepeatFixture(folder/'waiting');w.repeat('register');waiting=w.repeat(through=at(10))
    b=RepeatFixture(folder/'blocked');b.repeat('register');b.repeat(through=at(9))
    for day,price in ((10,100),(11,110)):
        cid=b.source(day,price);b.repeat(through=at(day),inputs={'d'+str(day-9):cid})
    cid=b.source(12,108,limited=True);blocked=b.repeat(through=at(12),inputs={'d3':cid})
    x=RepeatFixture(folder/'recovery');x.repeat('register')
    def crash(name):
        if name=='before_progress_commit':raise RuntimeError('synthetic interruption')
    try:x.repeat(through=at(9),checkpoint=crash)
    except RuntimeError:pass
    interrupted=x.run_summary();recovered=x.repeat(through=at(9))
    data={'synthetic_only':True,'full':full,'simulation':f.current(),'partial':partial,'waiting':waiting,'blocked':blocked,'interrupted':interrupted,'recovered':recovered}
    (folder/'paper-repeat.json').write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
    print('Fresh P2-A source -> plan/commands/events/recovery -> read projection fixture generated offline')

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('folder')
    with patch('urllib.request.urlopen',side_effect=AssertionError('offline only')):build(parser.parse_args().folder)
