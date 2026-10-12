"""Synthetic only: real collector/producer/stores/publication -> P1 simulation."""
import copy,json,sqlite3
from pathlib import Path
from contextlib import closing
from terminal import service,query,acquisition
from terminal.producer import produce
from tests_terminal.test_autonomy import setup_policy,loader,response_at,NOW


class SimulationFixture:
    def __init__(self,root):
        self.root=Path(root);self.a=self.root/'state/terminal/analysis.sqlite3';self.r=self.root/'state/terminal/read.sqlite3'
        self.p,self.manifest,self.response=setup_policy();service.initialize(self.a,self.r,self.p)
        self.initial=self.source(9,120,'initial')
        with closing(sqlite3.connect(self.a)) as db:self.decision=json.loads(db.execute('SELECT payload FROM auto_paper_decisions ORDER BY decided_at,id LIMIT 1').fetchone()[0])
        from terminal import analysis_store
        c=analysis_store.candidate(self.a,self.initial)
        self.declaration={'evaluation_id':'synthetic-eval','mode':'paper','synthetic':True,'declared_at':NOW,'start_at':NOW,'end_at':'2026-09-14T08:10:00+00:00',
          'strategy_version':c['strategy_version'],'research_policy':self.p,'currency':'KRW','market':'KR','symbol':'SYNTH','initial_cash':'2000',
          'max_exposure':'2500','max_loss':'500','max_position_shares':20,'max_orders':20,'fee_buy':'2','fee_sell':'1','slippage_bps':'0',
          'max_fill_shares':10,'volume_fraction':'0.01','order_ttl_seconds':400000,
          'valuation_times':[f'2026-09-{i:02}T06:30:00+00:00' for i in (10,11,12)],'benchmark':'same_asset_buy_hold_before_fees',
          'cost_version':'synthetic-cost-v1','fill_version':'synthetic-eod-fill-v1','cost_method':'weighted_average_including_buy_fees',
          'rounding':'six_decimals_half_up','exit_rule':'explicit_reduce_only','transfer_policy':'synthetic_deposits_only'}
        self.commands=[];self.known={9:120};self.count=0

    def source(self,day,price,run=None,transform=None,limited=False):
        values=[100,101,102,103,104,111,120,100,110,108,107,106][:day-2]
        for previous,value in getattr(self,'known',{}).items():
            if previous<=day:values[previous-3]=value
        values[-1]=price
        if hasattr(self,'known'):self.known[day]=price
        data=response_at(self.response,day,values);at=f'2026-09-{day:02}T08:10:00+00:00'
        if transform:transform(data)
        raw=copy.deepcopy(self.manifest);raw['supplied_sources'][0].update(published_at=at,collected_at=at)
        b=acquisition.collect(self.a,raw,run or f'price-{day}-{price}',policy=self.p,clock=lambda:at,calendar_loader=loader,
                              fetcher=lambda *_:{'status':429} if limited else {'status':200,'body':json.dumps(data).encode()})
        result=service.cycle(self.a,self.r,produce(b),policy=self.p,as_of=at,isolated=True)
        return result['receipts'][0]['candidate_id']

    def request(self,operation,at=NOW,**fields):
        self.count+=1
        return dict(schema='pt.paper_simulation.v1',synthetic=True,mode='paper',evaluation_id=self.declaration['evaluation_id'],
                    command_id='command-'+str(self.count),operation=operation,as_of=at,**fields)

    def run(self,operation,at=NOW,checkpoint=None,**fields):
        req=self.request(operation,at,**fields);self.commands.append(req)
        return service.simulate_paper(self.a,self.r,req,isolated=True,checkpoint=checkpoint)

    def declare(self):return self.run('declare',declaration=self.declaration,decision_id=self.decision['decision_id'])

    def buy(self,quantity=10):return self.run('order',side='buy',quantity=quantity)['last_attempt']['intent_id']

    def mark(self,day,cid):return self.run('mark',f'2026-09-{day:02}T08:10:00+00:00',price_candidate_id=cid,slot=f'2026-09-{day:02}T06:30:00+00:00')

    def accounting(self):
        self.declare();buy=self.buy();p10=self.source(10,100)
        self.run('fill','2026-09-10T08:10:00+00:00',intent_id=buy,price_candidate_id=p10);self.mark(10,p10)
        sell=self.run('order','2026-09-10T08:10:00+00:00',side='sell',quantity=4)['last_attempt']['intent_id']
        p11=self.source(11,110);self.run('fill','2026-09-11T08:10:00+00:00',intent_id=sell,price_candidate_id=p11);self.mark(11,p11)
        p12=self.source(12,108);return self.mark(12,p12)

    def current(self):return next(d for d in query.documents(self.r,'performance') if d.get('kind')=='paper_simulation')
