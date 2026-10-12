import fcntl
import json
import os
import traceback
import urllib.error
import unittest
from unittest.mock import patch
from pathlib import Path
from terminal.kis_transport import Client,KISError,validate_url,NoRedirect,BASE,TOKEN_PATH,ENV_NAMES,send
from terminal.kis_prices import request
from terminal import session_calendar
from tests_terminal.test_kis_prices import fixture,calendar,NOW,env,response
from tests_terminal.support import temporary


class KISTransport(unittest.TestCase):
    def setUp(self):
        self.tmp=temporary();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
        p,m=fixture();packet=session_calendar.generate(p,'transport',NOW,calendar)
        policy=session_calendar.evaluation_policy(p,packet,'transport',NOW,True)
        self.url=request(m['price_sources'][0],policy,NOW)['url']
        self.reply={'status':200,'body':json.dumps(response('005930.KS')).encode()}

    def test_exact_capabilities_no_account_environment_or_redirects(self):
        calls=[]
        class LimitedEnv:
            def get(inner,key):
                self.assertIn(key,ENV_NAMES);return env().get(key)
        c=Client(env=LimitedEnv(),sender=lambda *args:calls.append(args[0:2]) or self.reply)
        self.assertEqual(c.fetch(self.url)['status'],200)
        for url in (self.url.replace(':9443',':443'),self.url.replace('openapi.','evil.'),
                    BASE+'/uapi/domestic-stock/v1/trading/order-cash',self.url+'&CANO=forbidden',
                    self.url.replace('https://','http://'),self.url+'#fragment'):
            with self.assertRaisesRegex(KISError,'kis_'):c.fetch(url)
        with self.assertRaises(KISError):c._send('POST','/uapi/domestic-stock/v1/trading/order-cash',{})
        with self.assertRaises(KISError):c._send('GET',TOKEN_PATH,{})
        self.assertEqual(len(calls),1)
        self.assertIsNone(NoRedirect().redirect_request(None,None,302,'',{},'https://evil.example'))

    def test_auth_http_business_failures_no_refresh_and_no_secret_text(self):
        replies=[{'status':401,'body':b'synthetic-secret'}, {'status':403}, {'status':500},
                 {'status':200,'body':b'{"rt_cd":"1","msg_cd":"OTHER","msg1":"synthetic-secret"}'},
                 {'status':200,'body':b'synthetic-secret'}]
        for reply in replies:
            calls=[];c=Client(env=env(),sender=lambda *args:calls.append(args[0]) or reply)
            try:c.fetch(self.url)
            except KISError:
                self.assertNotIn('synthetic-secret',traceback.format_exc())
            else:self.fail('must fail')
            with self.assertRaises(KISError):c.fetch(self.url)
            self.assertEqual(calls,['GET'])
        def broken(*_):raise RuntimeError('synthetic-secret headers token')
        try:Client(env=env(),sender=broken).fetch(self.url)
        except KISError:self.assertNotIn('synthetic-secret',traceback.format_exc())

    def test_http_business_rate_and_retry_after_preserved_without_body(self):
        for reply in ({'status':429,'retry_after':'60','body':b'synthetic-secret'},
                      {'status':200,'body':b'{"rt_cd":"1","msg_cd":"EGW00201","msg1":"synthetic-secret"}'}):
            c=Client(env=env(),sender=lambda *_:reply)
            result=c.fetch(self.url)
            self.assertEqual(result['status'],429);self.assertNotIn('synthetic-secret',json.dumps(result))
        self.assertEqual(result['original_response_status'],200)

    def test_token_cache_single_issuance_reuse_expiry_lock_and_spacing(self):
        e=env();e.pop('KIS_ACCESS_TOKEN');cache=self.root/'token.json';e['KIS_TOKEN_CACHE']=str(cache)
        calls=[];slept=[]
        def sender(method,url,headers,body):
            calls.append((method,url))
            if method=='POST':
                self.assertEqual(url,BASE+TOKEN_PATH)
                self.assertEqual(set(json.loads(body)),{'grant_type','appkey','appsecret'})
                return {'status':200,'body':b'{"access_token":"synthetic-new-token","expires_in":86400}'}
            return self.reply
        c=Client(env=e,sender=sender,clock=lambda:NOW,monotonic=lambda:1,sleeper=slept.append)
        c.fetch(self.url);c.fetch(self.url)
        self.assertEqual([m for m,u in calls],['POST','GET','GET']);self.assertEqual(slept,[1,1])
        self.assertEqual(cache.stat().st_mode&0o777,0o600)
        Client(env=e,sender=sender,clock=lambda:NOW).fetch(self.url)
        self.assertEqual([m for m,u in calls],['POST','GET','GET','GET'])
        fd=os.open(str(cache)+'.lock',os.O_RDWR)
        try:
            fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
            with self.assertRaisesRegex(KISError,'busy'):Client(env=e,sender=sender,clock=lambda:NOW).fetch(self.url)
        finally:os.close(fd)
        self.assertTrue(Path(str(cache)+'.lock').exists())
        Client(env=e,sender=sender,clock=lambda:'2026-09-11T22:00:00Z').fetch(self.url)
        self.assertEqual([m for m,u in calls].count('POST'),2)

    def test_token_failure_rate_bad_permissions_and_symlink_never_request_again(self):
        e=env();e.pop('KIS_ACCESS_TOKEN');cache=self.root/'token.json';e['KIS_TOKEN_CACHE']=str(cache)
        calls=[]
        c=Client(env=e,sender=lambda *args:calls.append(args[0]) or {'status':401})
        for _ in range(2):
            with self.assertRaisesRegex(KISError,'token_acquisition_failed'):c.fetch(self.url)
        self.assertEqual(calls,['POST'])
        r=Client(env=e,sender=lambda *_:{'status':429,'retry_after':'120'}).fetch(self.url)
        self.assertEqual(r,{'status':429,'retry_after':'120'})
        cache.write_text('unsafe-cache');cache.chmod(0o644)
        with self.assertRaises(KISError):Client(env=e,sender=lambda *_:self.fail('must not send')).fetch(self.url)
        self.assertEqual(cache.read_text(),'unsafe-cache')
        cache.unlink();other=self.root/'other';other.write_text('preserved');cache.symlink_to(other)
        with self.assertRaises(KISError):Client(env=e,sender=lambda *_:self.fail('must not send')).fetch(self.url)
        self.assertEqual(other.read_text(),'preserved')

    def test_explicit_configuration_never_defaults_enabled_or_retries(self):
        for key,value in [('KIS_ENABLE_READONLY',None),('KIS_HTTP_GET_RETRIES','1'),
                          ('KIS_MIN_REQUEST_INTERVAL_SECONDS','0'),('KIS_BASE_URL','https://other.example')]:
            e=env();e[key]=value
            with self.assertRaises(KISError):Client(env=e)

    def test_success_quote_echoing_auth_material_is_never_returned(self):
        data=response('005930.KS');data['unexpected']='synthetic-secret'
        c=Client(env=env(),sender=lambda *_:{'status':200,'body':json.dumps(data).encode()})
        with self.assertRaisesRegex(KISError,'contains_auth_material'):c.fetch(self.url)

    def test_low_level_transport_also_refuses_other_routes_and_never_reads_error_body(self):
        with patch('urllib.request.build_opener',side_effect=AssertionError('network must not start')):
            for method,url in [('POST',BASE+'/orders'),('GET',BASE+TOKEN_PATH),('DELETE',self.url),('POST','https://evil.example/oauth2/tokenP')]:
                with self.assertRaises(KISError):send(method,url,{},None)
        class ErrorBody:
            def read(inner,*_):self.fail('error body must not be read')
            def close(inner):pass
        error=urllib.error.HTTPError(self.url,429,'synthetic-secret',{'Retry-After':'90'},ErrorBody())
        class Opener:
            def open(inner,*args,**kwargs):raise error
        with patch('urllib.request.build_opener',return_value=Opener()):
            result=send('GET',self.url,{},None)
        self.assertEqual(result,{'status':429,'retry_after':'90'})
