"""Quote-only KIS transport, constructed only by explicit acquisition.

Never returns authentication material or provider error bodies to storage/logging.
No order/account route, redirects, fallback host, auth refresh loop or GET retry.
"""
import fcntl
import json
import math
import os
import stat
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import timedelta
from pathlib import Path
from .domain import instant, utcnow
from .kis_prices import BASE, DOMESTIC, OVERSEAS, TR_IDS, US, KR
from .kis_credentials import settings,read_private

TOKEN_PATH='/oauth2/tokenP'
ENV_NAMES=('KIS_ENABLE_READONLY','KIS_APP_KEY','KIS_APP_SECRET','KIS_ACCESS_TOKEN',
           'KIS_BASE_URL','KIS_TOKEN_CACHE','KIS_MIN_REQUEST_INTERVAL_SECONDS','KIS_HTTP_GET_RETRIES',
           'KIS_TOKEN_CACHE_MODE','KIS_CREDENTIAL_ENV_FILE')
RATE_CODES=frozenset(('EGW00201',))


class KISError(ValueError):
    """Only a fixed application code can escape this boundary."""


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def send(method,url,headers,body,*,instruments=None):
    """Real IO used by operator only. Injection is mandatory in isolated tests."""
    if method=='GET':validate_url(url,instruments)
    elif method!='POST' or url!=BASE+TOKEN_PATH:raise KISError('kis_route_not_allowed')
    try:
        req=urllib.request.Request(url,headers=headers,data=body,method=method)
        opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
        with opener.open(req,timeout=15) as response:
            data=response.read(2_000_001)
            if len(data)>2_000_000:raise KISError('kis_response_too_large')
            return {'status':response.status,'body':data}
    except urllib.error.HTTPError as exc:
        code=exc.code;retry=exc.headers.get('Retry-After') if exc.headers else None
        exc.close()  # Deliberately never read error body or retain response headers.
        return {'status':code,'retry_after':retry}
    except Exception:
        raise KISError('kis_transport_failed') from None


def validate_url(url,instruments=None):
    parsed=urllib.parse.urlsplit(url)
    if parsed.scheme!='https' or parsed.netloc!='openapi.koreainvestment.com:9443' or parsed.fragment or parsed.path not in TR_IDS:
        raise KISError('kis_route_not_allowed')
    catalog=list(instruments.values()) if instruments is not None else []
    q=urllib.parse.parse_qs(parsed.query,keep_blank_values=True)
    if any(len(v)!=1 for v in q.values()):raise KISError('kis_quote_parameters_invalid')
    q={k:v[0] for k,v in q.items()}
    if parsed.path==DOMESTIC:
        if (set(q)!={'FID_COND_MRKT_DIV_CODE','FID_INPUT_ISCD','FID_INPUT_DATE_1','FID_INPUT_DATE_2','FID_PERIOD_DIV_CODE','FID_ORG_ADJ_PRC'}
            or q['FID_COND_MRKT_DIV_CODE']!='J' or q['FID_PERIOD_DIV_CODE']!='D'
            or q['FID_ORG_ADJ_PRC'] not in ('0','1') or q['FID_INPUT_ISCD'] not in ({s['provider_symbol'] for s in catalog if s['market']=='KR'} if instruments is not None else {s[:6] for s in KR})):
            raise KISError('kis_quote_parameters_invalid')
        dates=(q['FID_INPUT_DATE_1'],q['FID_INPUT_DATE_2'])
    else:
        if (set(q)!={'AUTH','EXCD','SYMB','GUBN','BYMD','MODP'} or q['AUTH']!='' or q['EXCD'] not in ('NAS','NYS','AMS')
            or (q['EXCD'],q['SYMB']) not in ({(s['provider_exchange'],s['provider_symbol']) for s in catalog if s['market']=='US'} if instruments is not None else {('NAS',s) for s in US}) or q['GUBN']!='0' or q['MODP'] not in ('0','1')):
            raise KISError('kis_quote_parameters_invalid')
        dates=(q['BYMD'],)
    if any(len(v)!=8 or not v.isdigit() for v in dates):raise KISError('kis_quote_parameters_invalid')
    return parsed.path


def secure_open(path, flags):
    fd=os.open(path,flags|os.O_NOFOLLOW,0o600)
    mode=os.fstat(fd)
    if not stat.S_ISREG(mode.st_mode) or stat.S_IMODE(mode.st_mode)!=0o600 or mode.st_uid!=os.getuid():
        os.close(fd);raise KISError('kis_cache_permissions_invalid')
    return fd


class Client:
    def __init__(self, *, env=None, sender=send, clock=utcnow, monotonic=time.monotonic, sleeper=time.sleep, instruments=None):
        try:values=settings(env if env is not None else os.environ,ENV_NAMES)
        except ValueError as exc:raise KISError(str(exc)) from None
        if values['KIS_ENABLE_READONLY'] not in ('1','true') or values['KIS_BASE_URL']!=BASE:
            raise KISError('kis_readonly_configuration_required')
        self.instruments=instruments
        self.cache_mode=values['KIS_TOKEN_CACHE_MODE']
        if self.cache_mode not in ('legacy_readonly','managed'):raise KISError('kis_cache_mode_required')
        self.key=values['KIS_APP_KEY'];self.secret=values['KIS_APP_SECRET'];self.token=values['KIS_ACCESS_TOKEN']
        if self.cache_mode=='legacy_readonly':self.token=None
        if not self.key or not self.secret:raise KISError('kis_credentials_missing')
        try:
            self.interval=float(values['KIS_MIN_REQUEST_INTERVAL_SECONDS'])
            retries=int(values['KIS_HTTP_GET_RETRIES'])
            if not math.isfinite(self.interval) or not (1 if instruments is not None else 0.1)<=self.interval<=60 or retries!=0:raise ValueError()
        except (ValueError,TypeError):raise KISError('kis_request_policy_invalid') from None
        self.cache=Path(values['KIS_TOKEN_CACHE']) if values['KIS_TOKEN_CACHE'] else None
        self.sender=sender;self.clock=clock;self.monotonic=monotonic;self.sleeper=sleeper
        self.last_request=None;self.failed=None;self.quote_requests=0

    def _send(self,method,path,headers,body=None):
        # Central capability gate even internal callers cannot send orders/accounts.
        if self.cache_mode=='legacy_readonly' and method!='GET':raise KISError('kis_legacy_cache_readonly')
        if not ((method=='POST' and path==TOKEN_PATH) or (method=='GET' and validate_url(BASE+path,self.instruments))):
            raise KISError('kis_route_not_allowed')
        if self.last_request is not None:
            delay=self.interval-(self.monotonic()-self.last_request)
            if delay>0:self.sleeper(delay)
        self.last_request=self.monotonic()
        if method=='GET':self.quote_requests+=1
        try:return self.sender(method,BASE+path,headers,body,instruments=self.instruments) if self.sender is send else self.sender(method,BASE+path,headers,body)
        except Exception:raise KISError('kis_transport_failed') from None

    def _legacy_token(self):
        if self.cache is None:raise KISError('kis_legacy_cache_required')
        try:data=read_private(self.cache,16384)
        except ValueError:raise KISError('kis_legacy_cache_unavailable') from None
        try:
            def pairs(rows):
                result={}
                for k,v in rows:
                    if k in result:raise ValueError()
                    result[k]=v
                return result
            cached=json.loads(data,object_pairs_hook=pairs)
            token=cached['access_token'];expiry=cached['expires_at_epoch']
            if (not isinstance(token,str) or not token or len(token)>12000
                    or any(ord(c)<33 or ord(c)==127 for c in token)
                    or type(expiry) not in (int,float) or not math.isfinite(expiry)
                    or 'issued_at' not in cached):raise ValueError()
        except Exception:raise KISError('kis_legacy_cache_invalid') from None
        if expiry<=instant(self.clock()).timestamp()+60:raise KISError('kis_legacy_cache_expired_or_near_expiry')
        # issued_at has no supplied time-format contract. It is not a validity
        # substitute. BASE is pinned by configuration, not invented cache metadata.
        return token,None

    def _token(self):
        if self.cache_mode=='legacy_readonly':return self._legacy_token()
        if self.token:return self.token,None
        if self.cache is None:raise KISError('kis_token_cache_required')
        # One issuance owner; lock file is permanent. Never unlink an active lock.
        fd=secure_open(str(self.cache)+'.lock',os.O_RDWR|os.O_CREAT)
        try:
            try:fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except BlockingIOError:raise KISError('kis_token_acquisition_busy') from None
            cached=None
            try:
                cf=secure_open(self.cache,os.O_RDONLY)
                with os.fdopen(cf) as f:cached=json.loads(f.read(16385))
            except FileNotFoundError:pass
            except (ValueError,TypeError):raise KISError('kis_token_cache_invalid') from None
            if cached:
                if cached.get('base_url')!=BASE:raise KISError('kis_token_cache_identity_invalid')
                if instant(cached['expires_at'])>instant(self.clock())+timedelta(seconds=60):
                    self.token=cached['access_token'];return self.token,None
            response=self._send('POST',TOKEN_PATH,{'Content-Type':'application/json'},json.dumps({
                'grant_type':'client_credentials','appkey':self.key,'appsecret':self.secret}).encode())
            if response.get('status')==429:return None,{'status':429,'retry_after':response.get('retry_after')}
            if response.get('status')!=200:raise KISError('kis_token_acquisition_failed')
            try:
                data=json.loads(response['body'])
                if data.get('msg_cd') in RATE_CODES:
                    return None,{'status':429,'retry_after':None,'rate_origin':'kis_business_rate_limit','original_response_status':200}
                seconds=int(data['expires_in']);token=data['access_token']
                if not isinstance(token,str) or not token or not 60<seconds<=86400:raise ValueError()
                payload={'base_url':BASE,'expires_at':(instant(self.clock())+timedelta(seconds=seconds)).isoformat(),'access_token':token}
            except Exception:raise KISError('kis_token_response_invalid') from None
            # Locked in-place cache is only authentication state, never analysis DB.
            cf=secure_open(self.cache,os.O_WRONLY|os.O_CREAT)
            os.ftruncate(cf,0)
            with os.fdopen(cf,'w') as f:
                json.dump(payload,f);f.flush();os.fsync(f.fileno())
            self.token=token;return token,None
        finally:os.close(fd)

    def fetch(self,url,headers=None):
        path=validate_url(url,self.instruments)
        if self.failed:raise KISError(self.failed)
        try:
            token,limited=self._token()
            if limited:return limited
            response=self._send('GET',url[len(BASE):],{'Accept':'application/json','authorization':'Bearer '+token,
                'appkey':self.key,'appsecret':self.secret,'tr_id':TR_IDS[path],'custtype':'P'})
            status=response.get('status')
            if status==429:return {'status':429,'retry_after':response.get('retry_after')}
            if status in (401,403):raise KISError('kis_authentication_failed')
            if status!=200:raise KISError('kis_quote_http_failed')
            try:
                body=response['body']
                if not isinstance(body,bytes) or len(body)>2_000_000:raise ValueError()
                data=json.loads(body)
            except Exception:raise KISError('kis_quote_document_invalid') from None
            if data.get('rt_cd')!='0':
                if data.get('msg_cd') in RATE_CODES:
                    return {'status':429,'retry_after':None,'rate_origin':'kis_business_rate_limit','original_response_status':200}
                raise KISError('kis_business_failure')
            if any(str(v).encode() in body for v in (self.key,self.secret,token) if v):
                raise KISError('kis_quote_contains_auth_material')
            return {'status':200,'body':body}
        except KISError as exc:
            self.failed=str(exc);raise
        except Exception:
            self.failed='kis_transport_failed';raise KISError(self.failed) from None
