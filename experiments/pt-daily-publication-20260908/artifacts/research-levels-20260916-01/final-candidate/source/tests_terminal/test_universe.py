import copy,hashlib,io,json,os,sqlite3,unittest,zipfile,time
from collections import Counter
from pathlib import Path
from unittest.mock import patch
from terminal import service,acquisition,query,publication
from terminal import universe_master as master,universe_store as store
from terminal.universe_screen import metrics
from terminal.domain import identity,instant
from terminal.producer import produce
from terminal.kis_transport import Client,validate_url,KISError
from terminal.kis_prices import parse as parse_quote
from tests_terminal.support import temporary
from tests_terminal.universe_fixture import fixture,quote,fake_master,calendar,NOW,zip_rows,us_line,kr_line

class OfficialMaster(unittest.TestCase):
    def test_master_transport_exact_urls_no_redirect_and_rate_header_only(self):
        import urllib.error
        from unittest.mock import MagicMock
        opener=MagicMock()
        response=opener.open.return_value.__enter__.return_value
        response.status=200;response.headers={'Last-Modified':'opaque-http-date'};response.read.return_value=b'zip-placeholder'
        with patch.object(master.urllib.request,'build_opener',return_value=opener):
            with self.assertRaisesRegex(ValueError,'master_url_not_allowed'):
                master.fetch(master.ROOT+'../account',{'Authorization':'do-not-forward'})
            opener.open.assert_not_called()
            result=master.fetch(master.ROOT+'nasmst.cod.zip',{'Authorization':'do-not-forward'})
            request=opener.open.call_args.args[0]
            self.assertNotIn('Authorization',dict(request.header_items()))
            self.assertEqual(opener.open.call_args.kwargs,{'timeout':15})
            response.read.assert_called_once_with(master.MAX_ZIP+1)
            self.assertEqual(result['modified'],'opaque-http-date')
            opener.open.side_effect=urllib.error.HTTPError(master.ROOT+'nasmst.cod.zip',429,'private-body',{'Retry-After':'61'},None)
            self.assertEqual(master.fetch(master.ROOT+'nasmst.cod.zip',{}),{'status':429,'retry_after':'61'})
        self.assertIsNone(master.NoRedirect().redirect_request(None,None,None,None,None,None))

    def test_all_five_actual_files_receipt_counts_fields_and_exclusions(self):
        evidence=Path(os.environ.get('PT_UNIVERSE_EVIDENCE',Path(__file__).resolve().parents[2]/'artifacts/universe-restoration-20260915-01/evidence/official'))
        receipt=json.loads((evidence/'download-receipt.json').read_text());by={x['filename']:x for x in receipt}
        packet=master.build({m:((evidence/f[0]).read_bytes(),by[f[0]]) for m,f in master.FILES.items()},'2026-09-15T09:00:00Z')
        self.assertEqual(len(packet['rows']),17179)
        expected={'KOSPI':(2579,759),'KOSDAQ':(1823,1582),'NAS':(5237,3941),'NYS':(2850,2033),'AMS':(4690,255)}
        for market,(total,supported) in expected.items():
            rows=[x for x in packet['rows'] if x['listing_market']==market]
            self.assertEqual((len(rows),sum(r['supported'] for r in rows)),(total,supported))
            self.assertTrue(all(r['provider_at'] is None and r['provider_basis_day'] is None for r in rows))
            self.assertTrue(all(not r['supported'] or not r['excluded_reasons'] for r in rows))
        nvda=next(x for x in packet['rows'] if x['key']=='US:NVDA')
        self.assertEqual(nvda['expected_master_rsym'],'NASNVDA')
        self.assertIsNone(nvda['metadata']['previous_volume'])
        self.assertNotEqual(nvda['share_class'],'ordinary')
        # Check supplied definitions via AST literals only, not unsafe example execution.
        import ast
        for key in ('kospi','kosdaq'):
            tree=ast.parse((evidence/f'kis_{key}_code_mst.py').read_text())
            for node in ast.walk(tree):
                if isinstance(node,ast.Assign) and isinstance(node.targets[0],ast.Name) and node.targets[0].id in ('field_specs','part2_columns'):
                    self.assertEqual(ast.literal_eval(node.value),master.FIELDS[key][node.targets[0].id])
    def test_bad_zip_members_encoding_fields_market_duplicate_and_time(self):
        def parse(body,market='NAS',**change):
            receipt={'url':master.ROOT+master.FILES[market][0],'status':200,'sha256':hashlib.sha256(body).hexdigest(),'retrieved_at':NOW}
            receipt.update(change)
            return master.parse(body,market,receipt,NOW)
        for name,data in [('bad.zip',b'not a zip'),('../NASMST.COD',b'x'),('NASMST.COD',b'\xff')]:
            if name=='bad.zip':body=data
            else:
                buff=io.BytesIO()
                with zipfile.ZipFile(buff,'w') as z:z.writestr(name,data)
                body=buff.getvalue()
            with self.subTest(name=name),self.assertRaises(ValueError):parse(body)
        for line in [us_line('NYS','ZZZ'),us_line('NAS','ZZZ')+'\textra',us_line('NAS','ZZZ').replace('US\t','KR\t',1)]:
            with self.assertRaises(ValueError):parse(zip_rows('NAS',[line]))
        with self.assertRaisesRegex(ValueError,'duplicate'):parse(zip_rows('NAS',[us_line('NAS','ZZZ')]*2))
        good=zip_rows('NAS',[us_line('NAS','ZZZ')])
        with self.assertRaises(ValueError):parse(good,retrieved_at='2030-01-01T00:00:00Z')
        with self.assertRaises(ValueError):parse(good,sha256='forged')
        with self.assertRaises(ValueError):master.fetch('https://arbitrary.invalid/master',{})
        self.assertEqual(parse(good)[0]['metadata']['previous_volume'],None)
    def test_cross_market_collision_and_unknown_type_are_excluded(self):
        docs={}
        for market in master.FILES:
            line=kr_line(market,'000001') if market in ('KOSPI','KOSDAQ') else us_line(market,'COLLISION','2')
            body=zip_rows(market,[line]);receipt={'url':master.ROOT+master.FILES[market][0],'status':200,'sha256':hashlib.sha256(body).hexdigest(),'retrieved_at':NOW}
            docs[market]=(body,receipt)
        packet=master.build(docs,NOW)
        self.assertTrue(all('cross_market_symbol_collision' in r['excluded_reasons'] for r in packet['rows'] if r['market']=='US'))
        b=zip_rows('NAS',[us_line('NAS','ZZ','9')]);receipt=dict(docs['NAS'][1],sha256=hashlib.sha256(b).hexdigest())
        self.assertFalse(master.parse(b,'NAS',receipt,NOW)[0]['supported'])

class UniverseCycle(unittest.TestCase):
    def setUp(self):
        self.tmp=temporary();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
        self.p,self.m,self.docs,self.e=fixture(self.root)
        self.a,self.r=self.root/'a.db',self.root/'r.db';service.initialize(self.a,self.r,self.p)
        self.calls=[];self.at=NOW;self.master_calls=[]
    def collect(self,run='wide',sender=None,master_sender=None,checkpoint=None,mono=None):
        def send(method,url,*_):
            self.assertEqual(method,'GET');self.calls.append(url)
            return sender(url) if sender else {'status':200,'body':quote(url)}
        def mf(url,headers):
            self.master_calls.append(url)
            return master_sender(url) if master_sender else fake_master(self.docs)(url,headers)
        client=Client(env=self.e,sender=send,clock=lambda:self.at,sleeper=lambda _:None)
        return acquisition.collect(self.a,self.m,run,policy=self.p,clock=lambda:self.at,calendar_loader=calendar,kis_client=client,
            master_fetcher=mf,universe_checkpoint=checkpoint,monotonic=mono,fetcher=lambda *_:self.fail('unexpected feed/market network'))
    def publish(self,b,**kwargs):return service.cycle(self.a,self.r,produce(b),policy=self.p,as_of=self.at,isolated=True,**kwargs)
    def test_wide_actual_path_atomic_coverage_readonly_and_names(self):
        b=self.collect();self.assertEqual(len(self.calls),17);self.publish(b)
        group=query.scope(self.r,'recommendations',self.at);self.assertEqual(len(group['records']),17)
        self.assertEqual(Counter(r['market'] for r in group['records']),{'KR':6,'US':11})
        coverage=group['current']['universe_coverage']
        self.assertEqual(coverage['run_id'],group['current']['run_id'])
        for market,n in [('KR',6),('US',11)]:
            c=coverage['markets'][market]
            self.assertEqual((c['planned'],c['success'],c['final_recommendations'],c['analyzable']),(n,n,n,n))
            self.assertEqual(c['planned'],sum(c[k] for k in ('success','cache_reused','failed','deferred','request_outcome_unknown')))
        self.assertTrue(coverage['full_latest_analysis'])
        for row in group['records']:
            self.assertEqual(len(row['sources'][0]['raw']['history_observations']),100)
            self.assertEqual(len(row['sources'][0]['raw']['observations']),20)
            self.assertIsNone(row['price_reference']['target_price'])
        from fastapi.testclient import TestClient
        from terminal.auth import Auth
        from terminal.web import create_app
        auth=Auth('synthetic-universe-secret-long-enough',users={'reader':{'active':True,'roles':['viewer']}})
        before={p:p.read_bytes() for p in (self.a,self.r)}
        with patch('terminal.acquisition.collect',side_effect=AssertionError('GET cannot collect')),patch('terminal.service.initialize',side_effect=AssertionError('GET cannot init')):
            with TestClient(create_app(self.r,auth=auth,secure_cookie=False)) as client:
                self.assertEqual(client.get('/api/overview').status_code,401)
                client.cookies.set('pt_session',auth.token({'username':'reader','roles':['viewer'],'source':'local'}))
                got=client.get('/api/overview');self.assertEqual(got.status_code,200)
                self.assertEqual(got.json()['scopes']['recommendations']['current']['universe_coverage'],coverage)
        self.assertEqual(before,{p:p.read_bytes() for p in before})
    def test_idempotent_run_no_requests_and_conflicting_input_rejected(self):
        b=self.collect();self.publish(b);calls=len(self.calls);masters=len(self.master_calls)
        again=self.collect();self.assertEqual(b,again);self.publish(again)
        self.assertEqual((len(self.calls),len(self.master_calls)),(calls,masters))
        self.m['feeds']=['https://no-new-fetch.invalid']
        with self.assertRaisesRegex(ValueError,'input_conflict'):self.collect()
    def test_success_cache_keeps_times_next_session_requires_new_input(self):
        b=self.collect();self.publish(b);original=b['sources'][0]
        self.at='2026-09-15T23:00:00+00:00';reused=self.collect('next-check');self.publish(reused)
        self.assertEqual(len(self.calls),17)
        self.assertEqual(reused['sources'][0]['collected_at'],original['collected_at'])
        self.assertEqual(sum(x['cache_reused'] for x in reused['universe_evidence']['markets'].values()),17)
        self.at='2026-09-16T22:00:00+00:00';new=self.collect('new-session')
        self.assertEqual(len(self.calls),34);self.assertEqual(new['sources'][0]['trading_day'],'2026-09-16')
    def test_budget_rotation_reaches_beyond_initial_top_and_scope_is_partial_coverage(self):
        for v in self.p['universe']['markets'].values():v['requests']=2
        publication.set_policy(self.r,'rotating',identity(dict(self.p,version='rotating')));self.p['version']='rotating'
        seen=set()
        for i in range(10):
            b=self.collect('rotation-'+str(i));seen.update((s['market'],s['symbol']) for s in b['sources'])
            self.assertLessEqual(sum(c['network_requested'] for c in b['universe_evidence']['markets'].values()),4)
            self.assertFalse(b['universe_evidence']['full_latest_analysis'])
        self.assertEqual(len(seen),17)
    def test_claim_crash_unknown_no_duplicate_and_saved_quote_resume(self):
        def crash(_):raise RuntimeError('synthetic crash')
        with self.assertRaises(RuntimeError):self.collect(checkpoint=crash)
        self.assertEqual(self.calls,[])
        b=self.collect();self.assertEqual(len(self.calls),16)
        self.assertEqual(sum(c['request_outcome_unknown'] for c in b['universe_evidence']['markets'].values()),1)
        self.assertEqual(b['scopes']['recommendations'],'partial')
        self.publish(b)
        self.assertEqual(len(query.scope(self.r,'recommendations',self.at)['records']),16)
        # A saved quote is reused after a separate interrupted run.
        self.at='2026-09-16T22:00:00+00:00';count=len(self.calls)
        def after_saved(at):
            if at=='after_quote_saved':raise RuntimeError('saved crash')
        with self.assertRaises(RuntimeError):self.collect('saved',checkpoint=after_saved)
        self.collect('saved');self.assertEqual(len(self.calls)-count,17)
    def test_concurrent_lock_never_unlinked(self):
        alias=self.root/'alias.db';alias.symlink_to(self.a)
        with store.lock(self.a):
            with self.assertRaisesRegex(ValueError,'busy'):self.collect()
            with self.assertRaisesRegex(ValueError,'busy'),store.lock(alias):pass
        self.assertTrue(Path(str(self.a)+'.universe.lock').exists());self.assertEqual(self.calls,[])
        self.collect()

    def test_additive_metadata_migration_and_explicit_read_policy_activation(self):
        from terminal.cli import main
        root=self.root/'operator-synthetic';state=root/'state/terminal';state.mkdir(parents=True)
        a=state/'analysis.sqlite3';r=state/'read.sqlite3'
        with sqlite3.connect(a) as db:
            db.execute('CREATE TABLE preserved(id INTEGER PRIMARY KEY,value TEXT)')
            db.execute("INSERT INTO preserved VALUES(1,'synthetic historical row')")
        publication.initialize(r,'old','oldhash')
        configs=root/'configs';configs.mkdir();(configs/'terminal-policy.json').write_text(json.dumps(self.p))
        before=r.read_bytes()
        self.assertEqual(main(['--root',str(root),'init-universe']),0)
        self.assertEqual(before,r.read_bytes())
        self.assertEqual(main(['--root',str(root),'init-universe']),0)
        with sqlite3.connect(a) as db:self.assertEqual(db.execute('SELECT value FROM preserved').fetchone()[0],'synthetic historical row')
        self.assertEqual(main(['--root',str(root),'set-policy']),0)
        with sqlite3.connect(r) as db:self.assertEqual(dict(db.execute('SELECT key,value FROM metadata'))['policy_hash'],identity(self.p))
    def test_rate_stop_across_cycle_preserves_previous_generation(self):
        first=self.collect();self.publish(first);prior=query.scope(self.r,'recommendations',self.at)['current']
        self.at='2026-09-16T22:00:00+00:00'
        limited=self.collect('rate',sender=lambda _:{'status':429,'retry_after':'3600'});self.publish(limited)
        self.assertEqual(len(self.calls),18)
        self.assertEqual(sum(c['network_requested'] for c in limited['universe_evidence']['markets'].values()),1)
        group=query.scope(self.r,'recommendations',self.at)
        self.assertEqual(group['current']['candidate_id'],prior['candidate_id']);self.assertEqual(group['last_attempt']['outcome'],'failed')
        self.at='2026-09-16T22:01:00+00:00';wait=self.collect('cooldown')
        self.assertEqual(len(self.calls),18);self.assertTrue(all(c['network_requested']==0 for c in wait['universe_evidence']['markets'].values()))
    def test_bad_master_retains_verified_registry_and_no_implicit_twelve_fallback(self):
        b=self.collect();first=b['universe_evidence']['registry_id'];self.publish(b)
        self.at='2026-09-15T23:00:00+00:00'
        bad=self.collect('bad-master',master_sender=lambda _:{'status':200,'body':b'broken zip'})
        self.assertEqual(bad['universe_evidence']['registry_id'],first)
        self.assertEqual(bad['scopes']['recommendations'],'partial')
        self.at='2026-09-23T22:00:00+00:00'
        expired=self.collect('expired-master',master_sender=lambda _:{'status':500})
        self.assertEqual(expired['sources'],[]);self.assertIsNone(expired['universe_evidence']['registry_id'])
    def test_time_budget_and_auth_failure_no_extra_network(self):
        # Exhaust market time before its first request; source counts stay unknown/failure.
        tick=iter(range(0,100000,1000))
        b=self.collect('deadline',mono=lambda:next(tick))
        self.assertEqual(self.calls,[]);self.assertTrue(all(c['deferred']==c['planned'] for c in b['universe_evidence']['markets'].values()))
        auth=self.collect('auth',sender=lambda _:{'status':401})
        self.assertEqual(len(self.calls),1);self.assertEqual(auth['scopes']['recommendations'],'failed')
    def test_normal_zero_and_pre_pointer_failure_are_distinct(self):
        b=self.collect(sender=lambda url:{'status':200,'body':quote(url,flat=True)});self.publish(b)
        self.assertEqual(query.scope(self.r,'recommendations',self.at)['current']['outcome'],'zero')
        self.at='2026-09-16T22:00:00+00:00';new=self.collect('new')
        before=query.scope(self.r,'recommendations',self.at)['current']
        with self.assertRaisesRegex(RuntimeError,'pointer'):self.publish(new,fault=lambda:(_ for _ in ()).throw(RuntimeError('pointer')))
        self.assertEqual(query.scope(self.r,'recommendations',self.at)['current'],before)
        self.publish(new)
        group=query.scope(self.r,'recommendations',self.at)
        self.assertEqual(group['current']['universe_coverage']['run_id'],'new')
    def test_dynamic_quote_owner_and_envelope_tampering_fail_closed(self):
        b=self.collect();raw=produce(b);raw['universe_evidence']['markets']['US']['planned']=0
        with self.assertRaisesRegex(ValueError,'unverified'):service.cycle(self.a,self.r,raw,policy=self.p,as_of=NOW,isolated=True)
        with self.assertRaises(KISError):validate_url(self.calls[0])
        # Static capability remains closed. Catalog cannot authorize an account URL.
        with self.assertRaises(KISError):validate_url('https://openapi.koreainvestment.com:9443/uapi/account',{})
        self.at='2026-09-16T22:00:00+00:00'
        def forged(url):
            d=json.loads(quote(url))
            if 'rsym' in d['output1']:d['output1']['rsym']='DNASWRONG'
            else:d['output1']['stck_shrn_iscd']='999999'
            return {'status':200,'body':json.dumps(d).encode()}
        bad=self.collect('forged',sender=forged)
        self.assertEqual(bad['sources'],[]);self.assertTrue(all(e['reason']=='kis_response_ownership_conflict' for e in bad['collection_errors']))
    def test_scout_actual_history_not_fake_252_or_disclosure_zero(self):
        b=self.collect();source=b['sources'][0];m=metrics(source)
        self.assertIsNotNone(m['return_20_pct']);self.assertIsNotNone(m['return_60_pct'])
        self.assertIsNone(m['return_120_pct']);self.assertIsNone(m['distance_252_high_pct']);self.assertIsNone(m['disclosure_risk'])
        short=copy.deepcopy(source);short['raw']['history_observations']=short['raw']['history_observations'][-79:]
        self.assertEqual(metrics(short)['state'],'insufficient_history')
        short['raw']['history_observations'][-1]['close']=float('nan')
        self.assertEqual(metrics(short)['state'],'invalid_prices')
