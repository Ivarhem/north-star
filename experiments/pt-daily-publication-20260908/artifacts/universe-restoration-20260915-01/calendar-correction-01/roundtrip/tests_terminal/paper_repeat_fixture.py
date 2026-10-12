"""Actual synthetic acquisition/publication + P1 commands composed as a plan."""
import copy
from terminal import service,query
from tests_terminal.paper_simulation_fixture import SimulationFixture,NOW

def at(day):return f'2026-09-{day:02}T08:10:00+00:00'
def slot(name,day,missing='wait'):
    return {'slot_id':name,'available_from':at(day),'available_until':at(day),'on_missing':missing}
def step(name,day,op,**extra):
    return dict(step_id=name,cycle_id='D'+str(day-9),as_of=at(day),operation=op,attempt=1,**extra)


class RepeatFixture(SimulationFixture):
    def __init__(self,root):
        super().__init__(root);d=copy.deepcopy(self.declaration);d['max_fill_shares']=4
        self.plan={'schema':'pt.paper_plan.v1','mode':'paper','synthetic':True,'plan_id':'synthetic-plan',
           'evaluation_id':d['evaluation_id'],'decision_id':self.decision['decision_id'],'declaration':d,'end_rule':'no_open_orders',
           'input_slots':[slot('d1',10),slot('d2',11),slot('d3',12)],
           'steps':[step('buy',9,'order',side='buy',quantity=10),
             step('buy-fill',10,'fill',order_step='buy',input_slot='d1'),step('cancel',10,'cancel',order_step='buy'),
             step('mark1',10,'mark',input_slot='d1',valuation_slot='2026-09-10T06:30:00+00:00'),
             step('sell',10,'order',side='sell',quantity=2),step('sell-fill',11,'fill',order_step='sell',input_slot='d2'),
             step('mark2',11,'mark',input_slot='d2',valuation_slot='2026-09-11T06:30:00+00:00'),
             step('mark3',12,'mark',input_slot='d3',valuation_slot='2026-09-12T06:30:00+00:00')]}
        self.repeat_requests=[]

    def repeat(self,action='advance',checkpoint=None,**extra):
        req=dict(schema='pt.paper_repeat.v1',mode='paper',synthetic=True,action=action,**extra)
        if action=='register':req['plan']=copy.deepcopy(self.plan)
        else:req['plan_id']=self.plan['plan_id']
        self.repeat_requests.append(req)
        return service.repeat_paper(self.a,self.r,req,isolated=True,checkpoint=checkpoint)

    def run_summary(self):return next(x for x in query.documents(self.r,'performance') if x.get('kind')=='paper_repeat')

    def repeat_all(self):
        self.repeat('register');self.repeat(through=at(9))
        for day,price in ((10,100),(11,110),(12,108)):
            cid=self.source(day,price);self.repeat(through=at(day),inputs={'d'+str(day-9):cid})
        return self.current()
