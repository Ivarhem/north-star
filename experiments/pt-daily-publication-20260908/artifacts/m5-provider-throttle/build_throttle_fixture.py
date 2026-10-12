"""Offline actual acquisition/publication/query projections; no product changes."""
import argparse,copy,json,sys
from pathlib import Path
from unittest.mock import patch
W=Path(__file__).resolve().parents[2];sys.path.insert(0,str(W/'paper-trader'))
from terminal import acquisition,service,query
from terminal.producer import produce
from tests_terminal.test_autonomy import setup_policy,loader,response_at,NOW,NEXT
from tests_terminal.test_provider_throttle import feed

def build(folder):
    folder=Path(folder);folder.mkdir(parents=True,exist_ok=False)
    packet={'synthetic_only':True,'scenarios':{}}
    for name,header,kind in [('price_default',None,'price'),('price_delta','120','price'),
                             ('news_date','Wed, 09 Sep 2026 09:10:00 GMT','news')]:
        root=folder/name;root.mkdir();a,r=root/'a.db',root/'r.db'
        p,m,response=setup_policy();m.pop('supplied_sources');m['feeds']=['https://news.invalid/feed']
        service.initialize(a,r,p);calls=[]
        def fetcher(url,_):
            calls.append(url)
            limited=('news.invalid' in url) if kind=='news' else ('yahoo.com' in url)
            return {'status':429,'retry_after':header} if limited else {'status':200,'body':feed(NOW) if 'news.invalid' in url else json.dumps(response).encode()}
        b=acquisition.collect(a,m,name,policy=p,clock=lambda:NOW,calendar_loader=loader,fetcher=fetcher)
        service.cycle(a,r,produce(b),policy=p,as_of=NOW,isolated=True)
        packet['scenarios'][name]={'overview':query.overview(r,NOW),'performance':{'items':query.documents(r,'performance')},'requests':len(calls)}
    root=folder/'preserved';root.mkdir();a,r=root/'a.db',root/'r.db'
    p,m,response=setup_policy();m.pop('supplied_sources');m['feeds']=['https://news.invalid/feed'];service.initialize(a,r,p)
    for index,now in enumerate((NOW,NEXT,NEXT)):
        def fetcher(url,_):
            if 'news.invalid' in url:return {'status':200,'body':feed(now)}
            return {'status':429} if index==2 else {'status':200,'body':json.dumps(response if index==0 else response_at(response,10)).encode()}
        b=acquisition.collect(a,m,'preserved-'+str(index),policy=p,clock=lambda:now,calendar_loader=loader,fetcher=fetcher)
        service.cycle(a,r,produce(b),policy=p,as_of=now,isolated=True)
    packet['scenarios']['preserved']={'overview':query.overview(r,NEXT),'performance':{'items':query.documents(r,'performance')}}
    (folder/'fixture.json').write_text(json.dumps(packet,ensure_ascii=False,indent=2)+'\n')
    print('synthetic throttle projections generated; provider requests 0')

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('folder')
    with patch('urllib.request.urlopen',side_effect=AssertionError('offline only')):build(parser.parse_args().folder)
