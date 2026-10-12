import copy
import io
import json
import os
import unittest
from datetime import datetime,timezone
from pathlib import Path
from unittest.mock import patch
from terminal import service,query,cli,analysis_store,acquisition
from terminal.domain import identity
from terminal.producer import produce
from tests_terminal.fixtures import NOW,envelope,verified_policy
from tests_terminal.support import temporary


def quote_fixture():
    spec={"adapter":"yahoo_chart","symbol":"SYNTH","market":"KR","exchange":"XKRX","provider_exchange":"SYNTH_EXCHANGE","timezone":"Asia/Seoul","currency":"KRW","provider_delay_unit":"seconds"}
    policy=verified_policy(service.load_policy())
    contract=copy.deepcopy(policy['price_contracts']['synthetic'])
    contract.update(source_ref='synthetic:reviewed-response-contract',allowed_source_prefixes=['https://query1.finance.yahoo.com/v8/finance/chart/SYNTH?'],instruments={'SYNTH':{k:spec[k] for k in ('market','exchange','timezone','currency')}})
    policy['price_contracts']={'yahoo_chart':contract}
    timestamps=[int(datetime(2026,9,i,tzinfo=timezone.utc).timestamp()) for i in range(3,10)]
    response={'chart':{'error':None,'result':[{'meta':{'symbol':'SYNTH','exchangeName':'SYNTH_EXCHANGE','exchangeTimezoneName':'Asia/Seoul','currency':'KRW','dataGranularity':'1d','exchangeDataDelayedBy':0},'timestamp':timestamps,'indicators':{'quote':[{'close':[100,101,102,103,104,111,120],'volume':[100000]*7}]}}]}}
    manifest={'schema':'pt.acquisition.v1','synthetic':True,'feeds':[],'price_sources':[spec], 'supplied_sources':[envelope()['sources'][0]],'supplied_scope_states':{'issues':'complete'}}
    return policy,manifest,response


class Prices(unittest.TestCase):
    def setUp(self):
        self.tmp=temporary();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
        self.a=self.root/'a.db';self.r=self.root/'r.db'
        self.p,self.manifest,self.response=quote_fixture()
        service.initialize(self.a,self.r,self.p)

    def cycle(self,response=None,policy=None,run='quote-run'):
        bundle=acquisition.collect(self.a,self.manifest,run,policy=policy or self.p,clock=lambda:NOW,
            fetcher=lambda *_:{'status':200,'body':json.dumps(response or self.response).encode()})
        raw=produce(bundle)
        return service.cycle(self.a,self.r,raw,policy=policy or self.p,as_of=NOW,isolated=True),bundle

    def test_real_adapter_evaluator_stored_reread_publication(self):
        result,bundle=self.cycle()
        record=query.scope(self.r,'recommendations',NOW)['records'][0]
        self.assertEqual(record['assessment']['state'],'eligible')
        self.assertEqual(record['assessment']['run_id'],'quote-run')
        self.assertEqual(record['sources'][0]['trading_day'],'2026-09-08')
        self.assertEqual(len(record['sources'][0]['raw']['observations']),6)
        self.assertEqual(record['sources'][0]['raw']['excluded_bars'][0]['reason'],'session_incomplete')
        self.assertEqual(len(query.scope(self.r,'gainers',NOW)['records']),1)
        self.assertEqual(query.scope(self.r,'issues',NOW)['state'],'published')
        self.assertTrue(all(r['reused'] for r in self.cycle()[0]['receipts']))
        saved=analysis_store.candidate(self.a,result['receipts'][0]['candidate_id'])
        self.assertEqual(saved['records'][0]['assessment']['input_hash'],record['assessment']['input_hash'])

    def test_forged_pass_price_shortage_and_scope_failure(self):
        _,bundle=self.cycle()
        raw=produce(bundle);raw['run_id']='forged';raw['gate_assessments']={'risk':{'state':'pass'}}
        raw['records'][0]['trade_eligible']=True
        service.cycle(self.a,self.r,raw,policy=self.p,as_of=NOW,isolated=True)
        self.assertEqual(query.scope(self.r,'recommendations',NOW)['last_attempt']['outcome'],'excluded')
        broken=copy.deepcopy(self.response);broken['chart']['result'][0]['indicators']['quote'][0]['volume']=[None]*7
        self.cycle(broken,run='no-volume')
        self.assertIn('volume_unknown',query.scope(self.r,'recommendations',NOW)['last_attempt']['excluded_reasons'])
        self.assertEqual(query.scope(self.r,'recommendations',NOW)['state'],'last_good')
        # Ownership conflict causes collection failure, never confirmed zero.
        broken['chart']['result'][0]['meta']['currency']='USD'
        result,_=self.cycle(broken,run='bad-owner')
        self.assertEqual(result['receipts'][0]['outcome'],'failed')
        self.assertEqual(query.scope(self.r,'issues',NOW)['state'],'published')

    def test_valid_hold_zero_and_default_policy_cannot_invent_calendar(self):
        self.cycle()
        held=copy.deepcopy(self.response);held['chart']['result'][0]['indicators']['quote'][0]['close']=[110,109,108,107,106,105,104]
        result,_=self.cycle(held,run='hold')
        self.assertEqual(result['receipts'][0]['outcome'],'zero')
        self.assertEqual(query.scope(self.r,'recommendations',NOW)['records'],[])
        bundle=acquisition.collect(self.a,self.manifest,'default',clock=lambda:NOW,fetcher=lambda *_:{'status':200,'body':json.dumps(self.response).encode()})
        price=next(s for s in bundle['sources'] if s['kind']=='daily_bar')
        self.assertEqual(price['raw']['observations'],[])
        self.assertIsNone(price['trading_day'])

    def test_limits_delay_and_instrument_conflict(self):
        self.manifest['price_limit']=1;self.manifest['price_sources']*=2
        with self.assertRaisesRegex(ValueError,'limit'):self.cycle()
        self.manifest['price_sources']=self.manifest['price_sources'][:1]
        response=copy.deepcopy(self.response);response['chart']['result'][0]['meta'].pop('exchangeDataDelayedBy')
        result,_=self.cycle(response)
        self.assertEqual(result['receipts'][0]['outcome'],'excluded')
        self.assertIn('provider_delay_unverified',query.scope(self.r,'recommendations',NOW)['last_attempt']['excluded_reasons'])

    def test_provider_delay_units_and_tampered_analysis_are_not_pass_booleans(self):
        from terminal.prices import parse_chart
        spec=self.manifest['price_sources'][0]
        spec['provider_delay_unit']='minutes'
        self.response['chart']['result'][0]['meta']['exchangeDataDelayedBy']=10
        row=parse_chart(json.dumps(self.response).encode(),spec,self.p,NOW)
        self.assertEqual(row['provider_delay_seconds'],600)
        spec.pop('provider_delay_unit')
        self.assertIsNone(parse_chart(json.dumps(self.response).encode(),spec,self.p,NOW)['provider_delay_seconds'])
        spec['provider_delay_unit']='minutes'
        bundle=acquisition.collect(self.a,self.manifest,'tampered',policy=self.p,clock=lambda:NOW,fetcher=lambda *_:{'status':200,'body':json.dumps(self.response).encode()})
        raw=produce(bundle);rec=next(r for r in raw['records'] if r['scope']=='recommendations')
        rec['facts'][0]['text']='invented verification'
        rec['technical']['score']=999
        raw['gate_assessments']={'risk':{'state':'pass'}}
        service.cycle(self.a,self.r,raw,policy=self.p,as_of=NOW,isolated=True)
        group=query.scope(self.r,'recommendations',NOW)
        self.assertIn('producer_content_mismatch',group['last_attempt']['excluded_reasons'])
        self.assertEqual(query.scope(self.r,'issues',NOW)['state'],'published')

    def test_actual_cli_loads_operator_policy_and_same_run_before_publication(self):
        (self.root/'configs').mkdir()
        (self.root/'configs/terminal-policy.json').write_text(json.dumps(self.p))
        manifest=self.root/'manifest.json';manifest.write_text(json.dumps(self.manifest))
        cli.main(['--root',str(self.root),'init'])
        response=io.BytesIO(json.dumps(self.response).encode());response.status=200;response.headers={}
        with patch('terminal.execution.inherited_lease',return_value=True),patch.dict(os.environ,{'PT_RESEARCH_EXECUTION_ID':'cli-quote'}),patch('urllib.request.urlopen',return_value=response),patch('terminal.acquisition.utcnow',return_value=NOW),patch('terminal.service.utcnow',return_value=NOW):
            # collect's default clock is bound at import; inject only the clock, not any production stage.
            original=acquisition.collect
            with patch('terminal.acquisition.collect',side_effect=lambda *a,**kw:original(*a,**kw,clock=lambda:NOW)):
                self.assertEqual(cli.main(['--root',str(self.root),'_worker','cycle','--input',str(manifest),'--isolated']),0)
        record=query.scope(self.root/'state/terminal/read.sqlite3','recommendations',NOW)['records'][0]
        self.assertEqual(record['assessment']['run_id'],'cli-quote')
        self.assertEqual(record['assessment']['policy_hash'],identity(self.p))

if __name__=='__main__':unittest.main()
