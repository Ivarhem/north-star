"""Fresh configured two-market/three-RSS fixture; all provider/calendar data synthetic."""
import argparse,copy,json
from pathlib import Path
from terminal import acquisition,service,query
from terminal.producer import produce
from tests_terminal.test_news_link import rss,EARLY
from tests_terminal.test_autonomy import loader,setup_policy


def build(folder):
    folder=Path(folder);folder.mkdir(parents=True,exist_ok=False)
    root=Path(__file__).resolve().parents[1]
    p=service.load_policy(root/'configs/eod-research.example.json')
    p['version']='synthetic-news-ui-v1';p['news_entities']=json.loads((root/'configs/news-watch.example.json').read_text())
    m=json.loads((root/'configs/news-acquisition.example.json').read_text());m['synthetic']=True
    source=setup_policy()[2];responses={}
    for spec in m['price_sources']:
        data=copy.deepcopy(source);r=data['chart']['result'][0]
        r['meta'].update(symbol=spec['symbol'],exchangeName=spec['provider_exchange'],exchangeTimezoneName=spec['timezone'],currency=spec['currency'])
        if spec['market']=='US':
            r['timestamp']=[t+13*3600+1800 for t in r['timestamp']];r['meta'].pop('tradingPeriods')
        responses[spec['symbol']]=data
    def schedule(name,start,end):
        d=loader(name,start,end)
        if name=='NASDAQ':
            d.update(resolved_id='XNYS',timezone='America/New_York')
            for s in d['sessions']:s.update(open=s['trading_day']+'T13:30:00+00:00',close=s['trading_day']+'T20:00:00+00:00')
        return d
    bodies=[rss('삼성전자는 공급 계약을 발표했다.'),rss('NVIDIA는 생산 확대를 발표했다.','Wed, 09 Sep 2026 03:15:00 GMT'),rss('삼성전자와 엔비디아는 반도체 계획을 발표했다.','Wed, 09 Sep 2026 03:30:00 GMT')]
    bodies=[b.replace(b'/story',('/story-'+str(i)).encode()) for i,b in enumerate(bodies)]
    def run(label,policy,manifest):
        a,r=folder/(label+'-analysis.db'),folder/(label+'-read.db');service.initialize(a,r,policy)
        def fetch(url,*_):
            body=json.dumps(responses[next(s for s in responses if '/'+s+'?' in url)]).encode() if '/chart/' in url else bodies[m['feeds'].index(url)]
            return {'status':200,'body':body}
        bundle=acquisition.collect(a,manifest,label,policy=policy,clock=lambda:EARLY,calendar_loader=schedule,fetcher=fetch)
        service.cycle(a,r,produce(bundle),policy=policy,as_of=EARLY,isolated=True)
        overview=query.overview(r,EARLY)
        return overview,{row['record_id']:query.evidence(r,row['record_id'],EARLY) for g in overview['scopes'].values() for row in g['records']}
    overview,evidence=run('news',p,m)
    issue=next(r for r in evidence.values() if r['scope']=='issues' and r['title'].startswith('삼성전자는'))
    multi=next(r for r in evidence.values() if r['scope']=='issues' and len(r['entities'])==2)
    assert {'recommendations','gainers'}<={r['scope'] for r in issue['related']}
    assert {r['market'] for r in overview['scopes']['recommendations']['records']}=={'KR','US'}
    ambiguous_policy=copy.deepcopy(p);ambiguous_policy['news_entities']['companies'].append({'name':'NVIDIA','aliases':[],'market':'EU','symbol':'NVDA.EU'})
    am=copy.deepcopy(m);am['feeds']=[m['feeds'][1]]
    ambiguous_overview,ambiguous_evidence=run('ambiguous',ambiguous_policy,am)
    ambiguous=next(r for r in ambiguous_evidence.values() if r['scope']=='issues')
    packet={'synthetic_only':True,'overview':overview,'evidence':evidence,'issue':issue,'multi':multi,
            'ambiguous':ambiguous,'ambiguous_overview':ambiguous_overview,'ambiguous_evidence':ambiguous_evidence}
    (folder/'news.json').write_text(json.dumps(packet,ensure_ascii=False,indent=2)+'\n')
    return packet

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('folder');build(p.parse_args().folder)
