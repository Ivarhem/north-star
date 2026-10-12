"""Only synthetic credential/cache files and injected quote IO; no real host files."""
import copy
import json
import os
import traceback
import unittest
from datetime import datetime,timedelta
from pathlib import Path
from unittest.mock import patch
from terminal import acquisition,service,query,session_calendar
from terminal.domain import instant
from terminal.ingestion import normalize
from terminal.producer import produce
from terminal.kis_credentials import parse_credentials,read_private
from terminal.kis_transport import Client,KISError,BASE,TOKEN_PATH
from terminal import kis_prices as kp
from terminal.policy import source_validity
from tests_terminal.test_kis_prices import fixture,calendar,env,response,NOW
from tests_terminal.support import temporary


class KISCompatibility(unittest.TestCase):
    def setUp(self):
        self.tmp=temporary();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
        self.cache=self.root/'synthetic-cache.json';self.credentials=self.root/'synthetic-credentials'
        self.write_cache()
        self.e=env();self.e.update(KIS_TOKEN_CACHE_MODE='legacy_readonly',KIS_TOKEN_CACHE=str(self.cache),KIS_ENABLE_READONLY='true')
        self.e.pop('KIS_ACCESS_TOKEN')
        self.p,self.m=fixture(('005930.KS',));packet=session_calendar.generate(self.p,'compat',NOW,calendar)
        self.policy=session_calendar.evaluation_policy(self.p,packet,'compat',NOW,True)
        self.req=kp.request(self.m['price_sources'][0],self.policy,NOW)
        self.calls=[]

    def write_cache(self,**changes):
        data={'access_token':'synthetic-cached-token','expires_at_epoch':instant(NOW).timestamp()+3600,'issued_at':'original format not interpreted'}
        data.update(changes);self.cache.write_text(json.dumps(data));self.cache.chmod(0o600)

    def sender(self,method,url,headers,body):
        self.calls.append((method,url,headers))
        return {'status':200,'body':json.dumps(response('005930.KS')).encode()}

    def client(self,**options):return Client(env=self.e,sender=self.sender,clock=lambda:NOW,**options)

    def test_legacy_reuses_reads_rotation_and_never_writes_or_posts(self):
        before=self.cache.read_bytes();mtime=self.cache.stat().st_mtime_ns;names=set(self.root.iterdir())
        c=self.client(sleeper=lambda _:None);c.fetch(self.req['url'])
        self.assertEqual(before,self.cache.read_bytes());self.assertEqual(mtime,self.cache.stat().st_mtime_ns)
        self.assertEqual(names,set(self.root.iterdir()))
        self.assertEqual(self.calls[-1][2]['authorization'],'Bearer synthetic-cached-token')
        self.write_cache(access_token='synthetic-rotated-token')
        c.fetch(self.req['url']);self.assertEqual(self.calls[-1][2]['authorization'],'Bearer synthetic-rotated-token')
        self.assertEqual([r[0] for r in self.calls],['GET','GET'])
        with self.assertRaisesRegex(KISError,'legacy_cache_readonly'):c._send('POST',TOKEN_PATH,{})
        self.assertFalse(Path(str(self.cache)+'.lock').exists())

    def test_legacy_missing_expired_invalid_and_env_token_never_fall_back(self):
        self.e['KIS_ACCESS_TOKEN']='synthetic-bypass-token'
        for value in (None,True,'99999999999',float('nan'),float('inf'),instant(NOW).timestamp()+60,instant(NOW).timestamp()-1):
            self.write_cache(expires_at_epoch=value)
            with self.subTest(expiry_type=type(value).__name__),self.assertRaises(KISError):self.client().fetch(self.req['url'])
        self.cache.unlink()
        with self.assertRaisesRegex(KISError,'legacy_cache_unavailable'):self.client().fetch(self.req['url'])
        self.assertEqual(self.calls,[]);self.assertEqual(list(self.root.iterdir()),[])

    def test_private_file_mode_owner_type_symlink_size_and_changed_snapshot(self):
        self.cache.chmod(0o644)
        with self.assertRaises(ValueError):read_private(self.cache,16384)
        self.cache.chmod(0o600)
        uid=os.getuid()
        with patch('os.getuid',return_value=uid+1),self.assertRaises(ValueError):read_private(self.cache,16384)
        link=self.root/'link';link.symlink_to(self.cache)
        with self.assertRaises(ValueError):read_private(link,16384)
        with self.assertRaises(ValueError):read_private(self.root,16384)
        fifo=self.root/'fifo';os.mkfifo(fifo,0o600)
        with self.assertRaises(ValueError):read_private(fifo,16384)
        self.cache.write_bytes(b'x'*16385)
        with self.assertRaises(ValueError):read_private(self.cache,16384)
        self.write_cache();original_stat=os.stat
        def changed(path,*args,**kwargs):
            if str(path)==str(self.cache):self.cache.write_bytes(b'changed')
            return original_stat(path,*args,**kwargs)
        with patch('os.stat',side_effect=changed),self.assertRaises(ValueError):read_private(self.cache,16384)

    def credential_file(self,text):
        self.credentials.write_text(text);self.credentials.chmod(0o600)
        self.e['KIS_CREDENTIAL_ENV_FILE']=str(self.credentials)

    def test_credential_allowlist_no_environment_write_account_or_order_propagation(self):
        self.e.pop('KIS_APP_KEY');self.e.pop('KIS_APP_SECRET')
        self.credential_file('KIS_APP_KEY="synthetic-key"\nKIS_APP_SECRET=\'synthetic-secret\'\nKIS_ENABLE_READONLY=true\nCANO=synthetic-account\nKIS_ORDER_ENABLED=true\n')
        parsed=parse_credentials(self.credentials.read_bytes())
        self.assertEqual(set(parsed),{'KIS_APP_KEY','KIS_APP_SECRET','KIS_ENABLE_READONLY'})
        before=dict(self.e);body=self.credentials.read_bytes();names=set(self.root.iterdir())
        with patch('os.putenv',side_effect=AssertionError('no environment mutation')):
            self.client().fetch(self.req['url'])
        self.assertEqual(before,self.e);self.assertEqual(body,self.credentials.read_bytes())
        self.assertEqual(names,set(self.root.iterdir()))
        self.assertNotIn('synthetic-account',json.dumps(self.calls))
        self.assertNotIn('KIS_ORDER_ENABLED',json.dumps(self.calls))

    def test_false_at_either_boundary_wins_and_true_one_are_equivalent(self):
        for process,file in [('true','false'),('1','0'),('false','true'),('0','1')]:
            self.e['KIS_ENABLE_READONLY']=process;self.credential_file('KIS_ENABLE_READONLY='+file)
            with self.assertRaisesRegex(KISError,'readonly_configuration'):self.client()
        for process,file in [('true','1'),('1','true')]:
            self.e['KIS_ENABLE_READONLY']=process;self.credential_file('KIS_ENABLE_READONLY='+file)
            self.client().fetch(self.req['url'])
        self.e.pop('KIS_CREDENTIAL_ENV_FILE');self.e.pop('KIS_ENABLE_READONLY')
        with self.assertRaises(KISError):self.client()

    def test_legacy_credential_reference_collect_publish_reread_without_secret_storage(self):
        self.e.pop('KIS_APP_KEY');self.e.pop('KIS_APP_SECRET')
        self.credential_file('KIS_APP_KEY=synthetic-key\nKIS_APP_SECRET=synthetic-secret\nCANO=synthetic-account\n')
        before={p:(p.read_bytes(),p.stat().st_mtime_ns) for p in (self.cache,self.credentials)}
        a,r=self.root/'a.db',self.root/'r.db';service.initialize(a,r,self.p)
        b=acquisition.collect(a,self.m,'legacy',policy=self.p,calendar_loader=calendar,
            clock=lambda:NOW,kis_client=self.client(),fetcher=lambda *_:self.fail('unexpected external call'))
        service.cycle(a,r,produce(b),policy=self.p,as_of=NOW,isolated=True)
        records=query.scope(r,'recommendations',NOW)['records']
        self.assertEqual(len(records),1)
        self.assertEqual(records[0]['sources'][0]['provider'],'kis_daily')
        self.assertEqual(records[0]['price_reference']['source_ref'],self.calls[0][1])
        for secret in ('synthetic-key','synthetic-secret','synthetic-cached-token','synthetic-account'):
            self.assertNotIn(secret,json.dumps(b));self.assertNotIn(secret,json.dumps(records))
            self.assertNotIn(secret.encode(),a.read_bytes());self.assertNotIn(secret.encode(),r.read_bytes())
        self.assertEqual(before,{p:(p.read_bytes(),p.stat().st_mtime_ns) for p in before})
        self.assertEqual([row[0] for row in self.calls],['GET'])
        self.assertFalse(Path(str(self.cache)+'.lock').exists())

    def test_credential_syntax_duplicates_conflicts_and_secret_errors(self):
        invalid=['KIS_APP_KEY=x\nKIS_APP_KEY=x','export KIS_APP_KEY=secret-value','KIS_APP_KEY=$(secret-value)',
                 'KIS_APP_KEY=`secret-value`','KIS_APP_KEY="${secret-value}"','KIS_APP_KEY="secret-value" junk',
                 'source secret-value','KIS_APP_KEY=x;secret-value','KIS_APP_KEY="secret\\value"',
                 'CANO=x\nCANO=y','KIS_APP_KEY="unclosed']
        for text in invalid:
            self.credential_file(text)
            try:self.client()
            except KISError as exc:
                self.assertNotIn('secret-value',str(exc));self.assertNotIn('secret-value',traceback.format_exc())
            else:self.fail('malformed syntax must fail')
        self.credential_file('KIS_APP_KEY=different-key')
        with self.assertRaisesRegex(KISError,'configuration_conflict'):self.client()
        self.credentials.chmod(0o644)
        with self.assertRaisesRegex(KISError,'private_file'):self.client()
        self.assertEqual(self.calls,[])

    def test_request_snapshot_survives_grace_boundary_and_latest_validity_remains_stale(self):
        before='2026-09-09T07:29:59+00:00';after='2026-09-09T07:30:01+00:00';clock=[before]
        document=response('005930.KS')
        for row in document['output2']:
            row['stck_bsop_date']=(datetime.strptime(row['stck_bsop_date'],'%Y%m%d')-timedelta(days=1)).strftime('%Y%m%d')
        def send(method,url,*_):
            self.calls.append(url);clock[0]=after
            return {'status':200,'body':json.dumps(document).encode()}
        a,r=self.root/'a.db',self.root/'r.db';service.initialize(a,r,self.p)
        c=Client(env=env(),sender=send,clock=lambda:clock[0])
        b=acquisition.collect(a,self.m,'boundary',policy=self.p,calendar_loader=calendar,clock=lambda:clock[0],kis_client=c)
        s=next(x for x in b['sources'] if x.get('provider')=='kis_daily')
        self.assertEqual(s['source_ref'],self.calls[0]);self.assertEqual(s['raw']['request']['url'],self.calls[0])
        self.assertEqual(s['raw']['request']['request_at'],before);self.assertEqual(s['collected_at'],after)
        self.assertEqual(s['trading_day'],'2026-09-08')
        policy=session_calendar.evaluation_policy(self.p,b['calendar_evidence'],'boundary',after,True)
        self.assertEqual(source_validity(s,policy,after)['reason'],'not_latest_completed_session')
        normalized=next(x for x in normalize(produce(b))['sources'] if x.get('provider')=='kis_daily')
        self.assertTrue(kp.verify_source(normalized,policy))
        service.cycle(a,r,produce(b),policy=self.p,as_of=after,isolated=True)
        self.assertEqual(query.scope(r,'recommendations',after)['records'],[])
        self.assertIn('not_latest_completed_session',query.scope(r,'recommendations',after)['last_attempt']['excluded_reasons'])

    def test_tampered_requests_and_future_request_time_rejected(self):
        for field,value in [('url',self.req['url']+'&CANO=forbidden'),('end_day','2026-09-08'),('tr_id','order'),('request_at','2026-09-10T22:00:00Z')]:
            req=copy.deepcopy(self.req);req[field]=value
            with self.subTest(field=field),self.assertRaises(ValueError):
                kp.parse(json.dumps(response('005930.KS')).encode(),self.m['price_sources'][0],self.policy,NOW,actual_request=req)

    def test_old_source_no_request_time_is_not_rewritten(self):
        source=kp.parse(json.dumps(response('005930.KS')).encode(),self.m['price_sources'][0],self.policy,NOW)
        source['raw']['request'].pop('request_at')
        from terminal.domain import identity
        source['raw_hash']=identity(source['raw']);source['source_id']=identity({'ref':source['source_ref'],'raw_hash':source['raw_hash']})
        before=copy.deepcopy(source)
        self.assertTrue(kp.verify_source(source,self.policy));self.assertEqual(source,before)
