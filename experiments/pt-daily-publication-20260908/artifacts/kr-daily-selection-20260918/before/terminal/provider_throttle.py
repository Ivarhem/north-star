"""Host-scoped acquisition cooldown. No retry loop, timer or alternate endpoint.

Operational policy, independent of investment validity policy. See
docs/provider-throttle.md. A missing database/table is an initialization error,
never permission to request without checking the durable cooldown.
"""
import re
from datetime import timedelta,timezone
from email.utils import parsedate_to_datetime
from urllib.parse import urlsplit
from . import analysis_store
from .domain import instant

VERSION='pt.provider-throttle.v1'
DEFAULT_WAIT_SECONDS=3600


def receipt(host,observed_at,retry_after,run_id):
    observed=instant(observed_at)
    retry_at=None;basis='application_default';header_state='missing' if retry_after is None else 'invalid'
    # Only recognized Retry-After syntax is persisted; no arbitrary header/body text.
    value=retry_after.strip() if isinstance(retry_after,str) and len(retry_after)<=128 else None
    try:
        if value and re.fullmatch(r'[0-9]+',value):
            retry_at=observed+timedelta(seconds=int(value));basis='provider_delta_seconds'
        elif value:
            parsed=parsedate_to_datetime(value)
            if parsed.tzinfo is not None and parsed>=observed:
                retry_at=parsed;basis='provider_http_date'
    except (ValueError,TypeError,OverflowError):
        retry_at=None
    if retry_at is None:
        retry_at=observed+timedelta(seconds=DEFAULT_WAIT_SECONDS)
        basis='application_default';value=None
    else:header_state='valid'
    return {'version':VERSION,'host':host,'reason':'provider_rate_limited','response_status':429,
            'observed_at':observed_at,'observed_run_id':run_id,'retry_at':retry_at.astimezone(timezone.utc).isoformat(),
            'retry_basis':basis,'retry_after':value,'retry_header_state':header_state,
            'provider_retry_at':None if basis=='application_default' else retry_at.astimezone(timezone.utc).isoformat(),
            'default_wait_seconds':DEFAULT_WAIT_SECONDS if basis=='application_default' else None}


class RateLimited(Exception):
    def __init__(self,evidence,request_state):
        super().__init__('provider_rate_limited')
        self.evidence=dict(evidence,request_state=request_state)


class Requests:
    """One collect invocation, sharing cooldown across feeds and prices by host."""
    def __init__(self,path,run_id,fetcher,clock):
        self.path=path;self.run_id=run_id;self.fetcher=fetcher;self.clock=clock;self.stopped={}

    def fetch(self,url,headers):
        host=urlsplit(url).hostname.lower().rstrip('.')
        if host in self.stopped:raise RateLimited(self.stopped[host],'stopped_this_cycle')
        prior=analysis_store.provider_cooldown(self.path,host)
        if prior and (prior.get('version')!=VERSION or prior.get('host')!=host or prior.get('response_status')!=429):
            raise RuntimeError('provider_cooldown_invalid')
        if prior and instant(self.clock())<instant(prior['retry_at']):
            self.stopped[host]=prior
            raise RateLimited(prior,'persisted_cooldown')
        response=self.fetcher(url,headers)
        if response['status']==429:
            evidence=receipt(host,self.clock(),response.get('retry_after'),self.run_id)
            if response.get('rate_origin')=='kis_business_rate_limit':
                evidence.update(rate_origin='kis_business_rate_limit',original_response_status=200)
            # Persist before returning failure/allowing any later request. Storage
            # failure propagates; a run cannot silently forget a provider's stop.
            analysis_store.save_provider_cooldown(self.path,evidence)
            self.stopped[host]=evidence
            raise RateLimited(evidence,'response_received')
        return response
