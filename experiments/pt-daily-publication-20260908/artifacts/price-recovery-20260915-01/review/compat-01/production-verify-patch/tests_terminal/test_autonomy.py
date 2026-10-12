"""F4: actual stages, synthetic provider and calendar only. No network/installation."""
import copy
import io
import json
import os
import sqlite3
import unittest
from contextlib import closing
from datetime import date,datetime,timedelta,timezone
from pathlib import Path
from unittest.mock import patch
from terminal import service,query,publication,acquisition,analysis_store,paper_store,session_calendar,cli
from terminal.producer import produce
from terminal.ingestion import normalize
from terminal.domain import identity,instant
from terminal.policy import source_validity
from terminal.auto_performance import make_decisions,verified_points,calculate
from tests_terminal.test_prices import quote_fixture
from tests_terminal.support import temporary

NOW='2026-09-09T08:10:00+00:00'
NEXT='2026-09-10T08:10:00+00:00'


def loader(name,start,end):
    # Every date is intentionally a synthetic session. Never production calendar evidence.
    days=[];day=date.fromisoformat(start)
    while day<=date.fromisoformat(end):
        days.append({'trading_day':day.isoformat(),'open':day.isoformat()+'T00:00:00+00:00','close':day.isoformat()+'T06:30:00+00:00'})
        day+=timedelta(days=1)
    return {'package_version':'4.13.2','resolved_id':'XKRX','timezone':'Asia/Seoul','sessions':days}


def setup_policy():
    p,manifest,response=quote_fixture();p['version']='synthetic-eod-v1';p['calendars']={}
    p['calendar_rules']={'XKRX':{'provider':'exchange_calendars','package_version':'4.13.2','version':'synthetic-rule-v1',
        'calendar_id':'XKRX','resolved_id':'XKRX','market':'KR','timezone':'Asia/Seoul','source_ref':session_calendar.SOURCE,'lookback_days':40,'lookahead_days':3}}
    p['price_contracts']['yahoo_chart'].update(usage='eod_research',confirmation_grace_seconds=3600,price_basis='yahoo_chart_close')
    p['paper_policy']={'version':'synthetic-paper-v1','source_ref':'synthetic:paper-policy','entry_assumption':'last_confirmed_close_reference','round_trip_cost_bps':20}
    response['chart']['result'][0]['meta'].pop('exchangeDataDelayedBy')
    end=int(datetime(2026,9,9,6,tzinfo=timezone.utc).timestamp())
    response['chart']['result'][0]['meta']['tradingPeriods']={'regular':[[{'start':end-21600,'end':end,'timezone':'KST','gmtoffset':32400}]]}
    return p,manifest,response


def response_at(response,day,prices=None):
    data=copy.deepcopy(response);result=data['chart']['result'][0]
    count=day-2
    values=prices or [100,101,102,103,104,111,120,126,130,132][:count]
    result['timestamp']=[int(datetime(2026,9,i,tzinfo=timezone.utc).timestamp()) for i in range(3,day+1)]
    result['indicators']['quote'][0]={'close':values,'volume':[100000]*count}
    return data


class Autonomy(unittest.TestCase):
    def setUp(self):
        self.tmp=temporary();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
        self.a,self.r=self.root/'a.db',self.root/'r.db'
        self.p,self.manifest,self.response=setup_policy();service.initialize(self.a,self.r,self.p)

    def collect(self,now=NOW,run='first',response=None,calendar_loader=loader):
        manifest=copy.deepcopy(self.manifest)
        article=manifest['supplied_sources'][0];article['published_at']=now;article['collected_at']=now
        return acquisition.collect(self.a,manifest,run,policy=self.p,clock=lambda:now,calendar_loader=calendar_loader,
            fetcher=lambda *_:{'status':200,'body':json.dumps(response or self.response).encode()})

    def cycle(self,now=NOW,run='first',response=None,checkpoint=None):
        bundle=self.collect(now,run,response)
        return service.cycle(self.a,self.r,produce(bundle),policy=self.p,as_of=now,isolated=True,checkpoint=checkpoint)

    def decisions(self):
        with closing(sqlite3.connect(self.a)) as db:return [json.loads(r[0]) for r in db.execute('SELECT payload FROM auto_paper_decisions ORDER BY decided_at,id')]

    def performance(self):return next(x for x in query.documents(self.r,'performance') if x['id']=='automatic-eod')

    def test_missing_delay_eod_positive_intraday_rejected_and_original_times(self):
        self.cycle()
        rec=query.scope(self.r,'recommendations',NOW)['records'][0];s=rec['sources'][0]
        self.assertIsNone(s['provider_delay_seconds']);self.assertIsNone(s['provider_delay_raw'])
        self.assertEqual(s['validity']['usage'],'eod_research');self.assertEqual(s['validity']['realtime_delay_state'],'unknown')
        self.assertEqual(s['provider_at'],'2026-09-09T00:00:00+00:00')
        self.assertEqual(s['session_close_at'],'2026-09-09T06:30:00+00:00')
        self.assertEqual(s['collected_at'],NOW)
        bad=dict(s,kind='intraday_price')
        self.assertEqual(source_validity(bad,self.p,NOW)['reason'],'eod_contract_not_intraday')

    def test_shipped_operator_examples_load_both_markets_with_mock_calendars(self):
        root=Path(__file__).resolve().parents[1]
        p=service.load_policy(root/'configs/eod-research.example.json')
        manifest=json.loads((root/'configs/daily-acquisition.example.json').read_text())
        manifest['synthetic']=True
        publication.set_policy(self.r,p['version'],identity(p))
        responses={}
        for spec in manifest['price_sources']:
            data=copy.deepcopy(self.response);row=data['chart']['result'][0]
            row['meta'].update(symbol=spec['symbol'],exchangeName=spec['provider_exchange'],exchangeTimezoneName=spec['timezone'],currency=spec['currency'])
            row['meta'].pop('tradingPeriods')
            if spec['market']=='US':row['timestamp']=[t+13*3600+1800 for t in row['timestamp']]
            responses[spec['symbol']]=data
        def mock_calendar(name,start,end):
            d=loader(name,start,end)
            if name=='NASDAQ':
                d.update(resolved_id='XNYS',timezone='America/New_York')
                for s in d['sessions']:s.update(open=s['trading_day']+'T13:30:00+00:00',close=s['trading_day']+'T20:00:00+00:00')
            return d
        def fetch(url,*_):
            symbol=next(s for s in responses if '/'+s+'?' in url)
            return {'status':200,'body':json.dumps(responses[symbol]).encode()}
        bundle=acquisition.collect(self.a,manifest,'operator-example',policy=p,clock=lambda:NOW,calendar_loader=mock_calendar,fetcher=fetch)
        service.cycle(self.a,self.r,produce(bundle),policy=p,as_of=NOW,isolated=True)
        records=query.scope(self.r,'recommendations',NOW)['records']
        self.assertEqual({r['market'] for r in records},{'KR','US'})
        self.assertEqual({d['currency'] for d in self.decisions()},{'KRW','USD'})
        self.assertTrue(all(r['sources'][0]['provider_delay_seconds'] is None for r in records))

    def test_provider_1500_never_overrides_1530_or_grace(self):
        bundle=self.collect(now='2026-09-09T06:15:00+00:00')
        price=next(s for s in bundle['sources'] if s['kind']=='daily_bar')
        self.assertEqual(price['trading_day'],'2026-09-08')
        difference=price['raw']['session_differences'][0]
        self.assertEqual(difference['calendar_close'],'2026-09-09T06:30:00+00:00')
        self.assertEqual(datetime.fromtimestamp(difference['provider_period']['end'],timezone.utc).hour,6)
        bundle=self.collect(now='2026-09-09T07:00:00+00:00')
        price=next(s for s in bundle['sources'] if s['kind']=='daily_bar')
        self.assertEqual(price['trading_day'],'2026-09-08')
        self.assertIn('eod_confirmation_pending',[b['reason'] for b in price['raw']['excluded_bars']])

    def test_calendar_rolls_next_day_without_changing_stable_policy_or_prior_issue_validity(self):
        self.cycle();old=query.scope(self.r,'issues',NOW)['current'];policy_hash=identity(self.p)
        first=self.collect();next_bundle=self.collect(NEXT,'next',response_at(self.response,10))
        self.assertNotEqual(first['calendar_evidence']['content_hash'],next_bundle['calendar_evidence']['content_hash'])
        self.assertEqual(identity(self.p),policy_hash)
        self.assertEqual(query.scope(self.r,'issues','2026-09-10T08:09:00Z')['state'],'published')
        service.cycle(self.a,self.r,produce(next_bundle),policy=self.p,as_of=NEXT,isolated=True)
        self.assertEqual(query.scope(self.r,'issues',NEXT)['current']['policy_hash'],old['policy_hash'])

    def test_calendar_missing_tampered_future_and_identity_only_block_prices(self):
        def absent(*_):raise ValueError('calendar_dependency_missing_exchange_calendars_4.13.2')
        raw=produce(self.collect(calendar_loader=absent))
        service.cycle(self.a,self.r,raw,policy=self.p,as_of=NOW,isolated=True)
        self.assertEqual(query.scope(self.r,'issues',NOW)['state'],'published')
        self.assertEqual(query.scope(self.r,'recommendations',NOW)['state'],'unavailable')
        for mutate in (lambda p:p['calendars']['XKRX'].update(timezone='UTC'),lambda p:p.update(generated_at=NEXT),lambda p:p['calendars']['XKRX']['sessions'][0].update(close=NOW)):
            raw=produce(self.collect(run=str(id(mutate))));mutate(raw['calendar_evidence'])
            result=service.cycle(self.a,self.r,raw,policy=self.p,as_of=NOW,isolated=True)
            self.assertEqual(result['receipts'][0]['outcome'],'excluded')
            self.assertEqual(result['receipts'][1]['outcome'],'published')

    def test_stale_out_of_range_collection_contradiction_and_hash_forgery(self):
        original=produce(self.collect())
        mutations=[lambda s:s.update(trading_day='2026-01-01'),lambda s:s.update(collected_at='2026-09-09T07:00:00Z'),
                   lambda s:s.update(collected_at=NEXT),lambda s:s.update(raw_hash='forged')]
        for index,mutate in enumerate(mutations):
            raw=copy.deepcopy(original);raw['run_id']='bad-'+str(index)
            price=next(s for s in raw['sources'] if s['kind']=='daily_bar');mutate(price)
            # Independently exercise source validity with trusted stored calendar too.
            effective=session_calendar.evaluation_policy(self.p,original['calendar_evidence'],'first',NOW,True)
            if index<3:self.assertNotEqual(source_validity(price,effective,NOW)['state'],'fresh')
            result=service.cycle(self.a,self.r,raw,policy=self.p,as_of=NOW,isolated=True)
            self.assertEqual(result['receipts'][0]['outcome'],'excluded')

    def test_automatic_first_wait_next_completion_and_reexecution(self):
        self.cycle();first=self.decisions()[0]
        self.assertEqual(first['entry_price'],120);self.assertEqual(first['decided_at'],NOW)
        self.assertEqual(self.performance()['state'],'waiting');self.assertIn('대기',self.performance()['summary'])
        self.cycle(run='same-bar-new-run');self.assertEqual(len(self.decisions()),1)
        self.cycle(NEXT,'next',response_at(self.response,10))
        row=next(r for r in self.performance()['rows'] if r['decision_id']==first['decision_id'])
        self.assertAlmostEqual(row['net_return_pct'],4.8)
        self.assertEqual(row['observed_at'],'2026-09-10T06:30:00+00:00')
        count=len(self.decisions())
        with closing(sqlite3.connect(self.a)) as db:results=db.execute('SELECT count(*) FROM auto_paper_results').fetchone()[0]
        self.cycle(NEXT,'next',response_at(self.response,10));self.assertEqual(len(self.decisions()),count)
        with closing(sqlite3.connect(self.a)) as db:self.assertEqual(db.execute('SELECT count(*) FROM auto_paper_results').fetchone()[0],results)

    def test_all_three_commit_interruptions_recover_in_next_cycle(self):
        for stage in ('after_recommendation_commit','after_decision_commit','after_performance_commit'):
            with self.subTest(stage=stage),temporary() as tmp:
                self.a,self.r=Path(tmp)/'a.db',Path(tmp)/'r.db';service.initialize(self.a,self.r,self.p)
                def fail(name):
                    if name==stage:raise RuntimeError(stage)
                with self.assertRaisesRegex(RuntimeError,stage):self.cycle(checkpoint=fail)
                first=query.scope(self.r,'recommendations',NOW)['current']['candidate_id']
                self.cycle(NEXT,'next',response_at(self.response,10))
                decisions=[d for d in self.decisions() if d['publication_id']==first]
                self.assertEqual(len(decisions),1)
                row=next(r for r in self.performance()['rows'] if r['decision_id']==decisions[0]['decision_id'])
                self.assertAlmostEqual(row['net_return_pct'],4.8)

    def test_missing_cost_zero_and_failed_latest_preserve_previous_result(self):
        self.p.pop('paper_policy');publication.set_policy(self.r,'no-cost',identity(dict(self.p,version='no-cost')));self.p['version']='no-cost'
        self.cycle();self.assertEqual(self.decisions(),[]);self.assertIn('정책 확인 필요',self.performance()['summary'])
        self.p,_,_=setup_policy();publication.set_policy(self.r,self.p['version'],identity(self.p))
        self.cycle(run='valid');first=self.decisions()[0]
        self.cycle(NEXT,'next',response_at(self.response,10));before=next(r for r in self.performance()['rows'] if r['decision_id']==first['decision_id'])
        raw=produce(self.collect(NEXT,'failed',response_at(self.response,10)));raw['scopes']['recommendations']='failed'
        service.cycle(self.a,self.r,raw,policy=self.p,as_of=NEXT,isolated=True)
        after=next(r for r in self.performance()['rows'] if r['decision_id']==first['decision_id'])
        self.assertEqual(before['net_return_pct'],after['net_return_pct']);self.assertIn('이전 모의 결과 보존',self.performance()['summary'])

    def test_cost_fixed_and_revision_holds_with_last_valid_result(self):
        self.cycle();first=self.decisions()[0]
        self.p['version']='cost-v2';self.p['paper_policy']['version']='cost-v2';self.p['paper_policy']['round_trip_cost_bps']=100
        publication.set_policy(self.r,self.p['version'],identity(self.p))
        self.cycle(NEXT,'new-cost',response_at(self.response,10))
        row=next(r for r in self.performance()['rows'] if r['decision_id']==first['decision_id']);self.assertAlmostEqual(row['net_return_pct'],4.8)
        changed=response_at(self.response,10);changed['chart']['result'][0]['indicators']['quote'][0]['close'][-2]=60
        self.cycle(NEXT,'revision',changed)
        self.assertEqual(self.performance()['state'],'partial')
        self.assertIn('현재 가격 입력 확인 필요',self.performance()['summary'])
        row=next(r for r in self.performance()['rows'] if r['decision_id']==first['decision_id'])
        self.assertIsNone(row['net_return_pct']);self.assertEqual(row['state'],'blocked');self.assertAlmostEqual(row['last_valid_result']['net_return_pct'],4.8)

    def test_no_manual_verified_flag_in_production(self):
        with self.assertRaisesRegex(ValueError,'verified_flags'):
            service.observe(self.a,self.r,{'schema':'pt.paper_observation.v1','decisions':[],'observations':[]})

    def test_valid_current_recommendation_does_not_hide_revision_block_in_performance_summary(self):
        self.cycle();self.cycle(NEXT,'next',response_at(self.response,10))
        changed=response_at(self.response,10)
        changed['chart']['result'][0]['indicators']['quote'][0]['close'][-2]=121
        result=self.cycle(NEXT,'small-revision',changed)
        self.assertEqual(result['receipts'][0]['outcome'],'published')
        self.assertEqual(self.performance()['state'],'partial')
        self.assertIn('가격 기준 재확인 필요',self.performance()['summary'])

    def test_normal_zero_is_not_missing_data_or_waiting(self):
        data=response_at(self.response,9,[110,109,108,107,106,105,104])
        result=self.cycle(response=data)
        self.assertEqual(result['receipts'][0]['outcome'],'zero')
        self.assertEqual(self.performance()['state'],'zero');self.assertEqual(self.performance()['summary'],'모의 판단 0건')
        self.assertEqual(self.decisions(),[])

    def test_first_observation_uses_bar_end_not_ingestion_order_and_keeps_history(self):
        self.cycle();first=self.decisions()[0]
        late=response_at(self.response,12);late['chart']['result'][0]['indicators']['quote'][0]['close'][7]=None
        self.cycle('2026-09-12T08:10:00Z','late-first',late)
        row=next(r for r in self.performance()['rows'] if r['decision_id']==first['decision_id'])
        self.assertEqual(row['observed_at'],'2026-09-11T06:30:00+00:00')
        self.cycle('2026-09-12T08:11:00Z','earlier-backfill',response_at(self.response,12))
        row=next(r for r in self.performance()['rows'] if r['decision_id']==first['decision_id'])
        self.assertEqual(row['observed_at'],'2026-09-10T06:30:00+00:00');self.assertAlmostEqual(row['net_return_pct'],4.8)
        with closing(sqlite3.connect(self.a)) as db:
            old=[json.loads(r[0]) for r in db.execute('SELECT payload FROM auto_paper_results WHERE decision_id=?',(first['decision_id'],))]
        self.assertTrue(any(r['observed_at']=='2026-09-11T06:30:00+00:00' for r in old))
        count=len(self.decisions());self.cycle('2026-09-12T08:12:00Z','recapture',response_at(self.response,12));self.assertEqual(len(self.decisions()),count)

    def test_future_unfinished_or_already_known_bars_never_mature_and_entry_collection_checked(self):
        result=self.cycle();first=self.decisions()[0]
        self.cycle('2026-09-10T06:15:00Z','intraday',response_at(self.response,10))
        row=next(r for r in self.performance()['rows'] if r['decision_id']==first['decision_id'])
        self.assertIsNone(row['net_return_pct']);self.assertEqual(row['state'],'waiting')
        c=analysis_store.candidate(self.a,result['receipts'][0]['candidate_id'])
        c['records'][0]['sources'][0]['collected_at']=NEXT
        self.assertEqual(make_decisions(c,query.receipt(self.r,c['candidate_id'])),[])

    def test_calendar_self_rehashed_forgery_is_not_a_registered_receipt(self):
        raw=produce(self.collect())
        packet=raw['calendar_evidence'];cal=packet['calendars']['XKRX'];cal['sessions'][-1]['close']='2026-09-12T07:00:00Z';cal['sessions_hash']=identity(cal['sessions'])
        packet['content_hash']=identity({k:packet[k] for k in ('rules_hash','calendars','errors')})
        packet['evidence_hash']=identity({k:v for k,v in packet.items() if k!='evidence_hash'})
        result=service.cycle(self.a,self.r,raw,policy=self.p,as_of=NOW,isolated=True)
        self.assertEqual(result['receipts'][0]['outcome'],'excluded');self.assertEqual(result['receipts'][1]['outcome'],'published')

    def test_actual_cli_automatically_produces_paper_without_observe_command(self):
        root=self.root/'cli';(root/'configs').mkdir(parents=True)
        (root/'configs/terminal-policy.json').write_text(json.dumps(self.p));cli.main(['--root',str(root),'init'])
        for now,run,data in ((NOW,'cli-first',self.response),(NEXT,'cli-next',response_at(self.response,10))):
            manifest=root/'input.json';manifest.write_text(json.dumps(self.manifest))
            response=io.BytesIO(json.dumps(data).encode());response.status=200;response.headers={}
            original=acquisition.collect
            with patch('terminal.execution.inherited_lease',return_value=True),patch.dict(os.environ,{'PT_RESEARCH_EXECUTION_ID':run}),patch('urllib.request.urlopen',return_value=response),patch('terminal.service.utcnow',return_value=now):
                with patch('terminal.acquisition.collect',side_effect=lambda *a,**kw:original(*a,**kw,clock=lambda:now,calendar_loader=loader)):
                    self.assertEqual(cli.main(['--root',str(root),'_worker','cycle','--input',str(manifest),'--isolated']),0)
        doc=next(d for d in query.documents(root/'state/terminal/read.sqlite3','performance') if d['id']=='automatic-eod')
        self.assertTrue(any(r['net_return_pct'] is not None for r in doc['rows']))

    def test_bounded_review_and_query_projection(self):
        self.cycle();first=self.decisions()[0]
        copies=[]
        for i in range(450):copies.append(dict(first,decision_id='synthetic-'+str(i)))
        paper_store.capture(self.a,'synthetic-not-published-test-only',copies)
        rows=paper_store.evaluation_page(self.a);self.assertEqual(len(rows),200)
        outcomes=[calculate(d,[],[],False) for d in rows];paper_store.save_results(self.a,outcomes)
        next_ids={d['decision_id'] for d in paper_store.evaluation_page(self.a)}
        self.assertFalse(next_ids & {d['decision_id'] for d in rows})
        self.assertLessEqual(len(paper_store.projection(self.a)[0]),100)

    def test_calendar_supported_nontrading_end_date_is_not_last_session_expiry(self):
        def holiday(*args):
            data=loader(*args)
            data['sessions']=[s for s in data['sessions'] if s['trading_day']<='2026-09-09']
            return data
        packet=session_calendar.generate(self.p,'holiday',NOW,holiday)
        cal=packet['calendars']['XKRX']
        self.assertGreater(instant(cal['valid_until']),instant(NOW))
        self.assertEqual(cal['sessions'][-1]['trading_day'],'2026-09-09')
        self.assertEqual(cal['range_end'],'2026-09-12')

    def test_alias_version_and_timezone_identity_fail_closed(self):
        def wrong(*args):
            data=loader(*args);data['resolved_id']='XNYS';return data
        packet=session_calendar.generate(self.p,'bad-calendar',NOW,wrong)
        self.assertEqual(packet['errors']['XKRX'],'calendar_identity_conflict')
        p=copy.deepcopy(self.p);p['calendar_rules']['XKRX']['calendar_id']='NASDAQ';p['calendar_rules']['XKRX']['resolved_id']='XNYS'
        packet=session_calendar.generate(p,'alias',NOW,wrong)
        cal=packet['calendars']['XKRX']
        self.assertEqual(cal['requested_id'],'NASDAQ');self.assertEqual(cal['resolved_id'],'XNYS')
        self.assertIn('not a live exchange guarantee',cal['limitation'])

    def test_basis_change_holds_previous_performance_and_same_bar_conflict_is_not_picked(self):
        self.cycle();d=self.decisions()[0]
        self.cycle(NEXT,'next',response_at(self.response,10))
        self.p['version']='new-basis';self.p['price_contracts']['yahoo_chart']['price_basis']='other_basis'
        publication.set_policy(self.r,self.p['version'],identity(self.p))
        self.cycle(NEXT,'basis-change',response_at(self.response,10))
        row=next(r for r in self.performance()['rows'] if r['decision_id']==d['decision_id'])
        self.assertIsNone(row['net_return_pct']);self.assertIn('기준 변경',row['reason']);self.assertAlmostEqual(row['last_valid_result']['net_return_pct'],4.8)
        _,points,_,_=paper_store.point_choices(self.a,d)
        changed=dict(points[0],price=999)
        held=calculate(d,[],[points[0],changed],False)
        self.assertIsNone(held['net_return_pct']);self.assertIn('서로 다른 가격',held['reason'])

if __name__=='__main__':unittest.main()
