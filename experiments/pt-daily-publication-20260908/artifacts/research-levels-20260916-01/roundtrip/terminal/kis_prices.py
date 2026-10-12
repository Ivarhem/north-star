"""KIS daily quote contract. Date precision, explicit ownership, bounded one-page GET.

No network, secrets, calendar inference, or Yahoo-shaped compatibility payloads.
"""
import json
import math
import hashlib
from datetime import date, timedelta
from urllib.parse import urlencode
from .domain import canonical, identity, instant

BASE = 'https://openapi.koreainvestment.com:9443'
DOMESTIC = '/uapi/domestic-stock/v1/quotations/inquire-daily-itemchartprice'
OVERSEAS = '/uapi/overseas-price/v1/quotations/dailyprice'
TR_IDS = {DOMESTIC: 'FHKST03010100', OVERSEAS: 'HHDFS76240000'}
VERSION = 'kis-daily-date-v1'
US = ('NVDA', 'AMD', 'AVGO', 'MSFT', 'AAPL', 'GOOGL', 'META', 'TSLA')
KR = ('005930.KS', '000660.KS', '035420.KS', '005380.KS')
FIELDS = ('symbol', 'provider_symbol', 'market', 'exchange', 'timezone', 'currency')


def instrument(symbol):
    if symbol in US:
        return dict(symbol=symbol, provider_symbol=symbol, market='US', exchange='NASDAQ', timezone='America/New_York', currency='USD')
    if symbol in KR:
        return dict(symbol=symbol, provider_symbol=symbol[:6], market='KR', exchange='XKRX', timezone='Asia/Seoul', currency='KRW')
    raise ValueError('kis_instrument_not_authorized')


def request(spec, policy, as_of):
    dynamic=bool(spec.get('registry_id'))
    expected = policy.get('_registry_bindings',{}).get(spec.get('registry_id','')+':'+str(spec.get('market'))+':'+str(spec.get('symbol'))) if dynamic else instrument(spec.get('symbol'))
    if not expected or (dynamic and any(spec.get(k)!=v for k,v in expected.items() if k!='name')):raise ValueError('kis_registry_binding_unverified')
    if spec.get('adapter') != 'kis_daily' or any(spec.get(k) != expected[k] for k in FIELDS):
        raise ValueError('kis_configuration_ownership_conflict')
    contract = policy.get('price_contracts', {}).get('kis_daily', {})
    if not isinstance(contract,dict) or not isinstance(contract.get('instruments'),dict):
        raise ValueError('kis_price_contract_invalid')
    configured = contract.get('instruments', {}).get(spec['symbol'], {})
    if not isinstance(configured,dict):raise ValueError('kis_policy_ownership_conflict')
    if any(configured.get(k) != expected[k] for k in FIELDS if k != 'symbol'):
        raise ValueError('kis_policy_ownership_conflict')
    if (contract.get('version') != VERSION or contract.get('usage') != 'eod_research'
            or contract.get('price_basis') not in ('kis_original_close', 'kis_adjusted_close')
            or contract.get('confirmation_grace_seconds') != 3600 or contract.get('max_age_seconds') != 345600
            or contract.get('unit') != 'price_per_share' or not contract.get('source_ref')):
        raise ValueError('kis_price_contract_invalid')
    adjusted = contract['price_basis'] == 'kis_adjusted_close'
    cal = policy.get('calendars', {}).get(spec['exchange'], {})
    if (cal.get('market') != spec['market'] or cal.get('timezone') != spec['timezone']
            or not cal.get('version') or not cal.get('source_ref') or instant(cal.get('valid_until')) <= instant(as_of)):
        raise ValueError('kis_calendar_unavailable')
    sessions = cal.get('sessions', [])
    if len({s['trading_day'] for s in sessions}) != len(sessions) or any(a['trading_day'] >= b['trading_day'] for a,b in zip(sessions,sessions[1:])):
        raise ValueError('kis_calendar_conflict')
    done = [s for s in sessions if instant(s['close']) + timedelta(seconds=3600) <= instant(as_of)]
    if len(done) < 20:
        raise ValueError('kis_calendar_history_insufficient')
    # A single bounded page; no automatic pagination or provider fallback.
    window = done[-min(100,len(done)):] if dynamic else done[-20:]
    start, end = window[0]['trading_day'], window[-1]['trading_day']
    if (date.fromisoformat(end)-date.fromisoformat(start)).days > (180 if dynamic else 60):
        raise ValueError('kis_request_range_invalid')
    if spec['market'] == 'KR':
        path = DOMESTIC
        params = {'FID_COND_MRKT_DIV_CODE':'J', 'FID_INPUT_ISCD':spec['provider_symbol'],
                  'FID_INPUT_DATE_1':start.replace('-',''), 'FID_INPUT_DATE_2':end.replace('-',''),
                  'FID_PERIOD_DIV_CODE':'D', 'FID_ORG_ADJ_PRC':'0' if adjusted else '1'}
    else:
        if not all(isinstance(configured.get(k),str) and 0<len(configured[k])<=500 for k in ('expected_rsym','identity_source_ref')):
            raise ValueError('kis_response_identity_evidence_missing')
        path = OVERSEAS
        params = {'AUTH':'', 'EXCD':expected.get('provider_exchange','NAS'), 'SYMB':spec['provider_symbol'], 'GUBN':'0',
                  'BYMD':end.replace('-',''), 'MODP':'1' if adjusted else '0'}
    return {'url':BASE+path+'?'+urlencode(params), 'path':path, 'params':params,
            'tr_id':TR_IDS[path], 'start_day':start, 'end_day':end,
            'spec':{k:v for k,v in expected.items() if k!='name'} if dynamic else {k:spec[k] for k in (*FIELDS, 'adapter')}, 'price_basis':contract['price_basis'],
            'request_at':as_of}


def parse(body, spec, policy, collected_at, *, actual_request=None):
    request_at=actual_request.get('request_at') if isinstance(actual_request,dict) else collected_at
    if instant(request_at)>instant(collected_at):raise ValueError('kis_request_time_conflict')
    req = request(spec, policy, request_at)
    if actual_request is not None and req!=actual_request:raise ValueError('kis_request_provenance_mismatch')
    if len(body) > 2_000_000: raise ValueError('kis_response_too_large')
    doc = json.loads(body); canonical(doc)
    if not isinstance(doc, dict) or doc.get('rt_cd') != '0': raise ValueError('kis_business_failure')
    meta, rows = doc.get('output1'), doc.get('output2')
    if not isinstance(meta, dict) or not isinstance(rows, list) or not 20 <= len(rows) <= 100:
        raise ValueError('kis_bar_shape_invalid')
    contract = policy['price_contracts']['kis_daily']; configured = contract['instruments'][spec['symbol']]
    if spec['market'] == 'KR':
        if meta.get('stck_shrn_iscd') != spec['provider_symbol']: raise ValueError('kis_response_ownership_conflict')
        daykey, pricekey, volkey = 'stck_bsop_date', 'stck_clpr', 'acml_vol'
    else:
        if meta.get('rsym') != configured['expected_rsym']: raise ValueError('kis_response_ownership_conflict')
        if not str(meta.get('zdiv','')).isdigit() or not 0 <= int(meta['zdiv']) <= 8: raise ValueError('kis_precision_unknown')
        daykey, pricekey, volkey = 'xymd', 'clos', 'tvol'
    # These fields are not guaranteed in the endpoint schema. When present they
    # must agree; currency otherwise derives from the explicit instrument contract.
    for key, expected in (('currency',spec['currency']),('exchange',spec['exchange']),('symbol',spec['provider_symbol'])):
        if key in meta and meta[key] != expected: raise ValueError('kis_response_ownership_conflict')
    cal = policy['calendars'][spec['exchange']]; sessions = {s['trading_day']:s for s in cal['sessions']}
    observations = []; days = []
    for row in rows:
        if not isinstance(row,dict):raise ValueError('kis_bar_shape_invalid')
        day = row.get(daykey)
        if not isinstance(day,str) or len(day)!=8 or not day.isdigit(): raise ValueError('kis_date_invalid')
        day = date(int(day[:4]),int(day[4:6]),int(day[6:])).isoformat()
        # Overseas can return earlier history than BYMD. It remains in raw only.
        if day > req['end_day']: raise ValueError('kis_future_or_unrequested_bar')
        days.append(day)
        if day < req['start_day']:
            if spec['market']=='KR':raise ValueError('kis_unrequested_bar')
            continue
        session = sessions.get(day)
        if not session or instant(session['close'])+timedelta(seconds=3600)>instant(collected_at):
            raise ValueError('kis_session_unverified_or_incomplete')
        if any(k in row and row[k]!=v for k,v in (('currency',spec['currency']),('unit','price_per_share'),('price_basis',contract['price_basis']))):
            raise ValueError('kis_response_basis_conflict')
        try: value, volume = float(row[pricekey]), float(row[volkey])
        except (ValueError,TypeError,KeyError): raise ValueError('kis_price_invalid') from None
        if not math.isfinite(value) or value<=0 or not math.isfinite(volume) or volume<0:
            raise ValueError('kis_price_invalid')
        observations.append({'at':None, 'trading_day':day, 'session_close_at':session['close'],
                             'close':value, 'volume':volume, 'currency':spec['currency'],
                             'unit':'price_per_share', 'price_basis':contract['price_basis']})
    # Official daily responses list newest first. Permit monotonic ascending too;
    # reject mixed order and duplicates before the explicit chronological conversion.
    if len(set(days))!=len(days) or not (days==sorted(days) or days==sorted(days,reverse=True)):
        raise ValueError('kis_duplicate_or_mixed_order')
    observations.sort(key=lambda r:r['trading_day'])
    expected = [s['trading_day'] for s in cal['sessions'] if req['start_day']<=s['trading_day']<=req['end_day']]
    dynamic=bool(spec.get('registry_id'))
    if (not 20<=len(observations)<=100 or [r['trading_day'] for r in observations]!=expected[-len(observations):]) if dynamic else ([r['trading_day'] for r in observations] != expected or len(observations)!=20):
        raise ValueError('kis_expected_session_missing')
    raw = {'adapter_version':VERSION, 'request':req, 'provider_response':doc,
           'provider_body_text':body.decode('utf-8'), 'provider_body_sha256':hashlib.sha256(body).hexdigest(),
           'provider_response_hash':identity(doc), 'observations':observations,
           'corporate_action_comparability':'unknown',
           'corporate_action_reason':'KIS fields retained; code semantics and complete action coverage not verified'}
    if dynamic:
        raw['history_observations']=observations
        raw['observations']=observations[-20:]
    return dict(source_id=identity({'ref':req['url'],'raw':raw}), source_ref=req['url'],provider='kis_daily',
        kind='daily_bar', **{k:spec[k] for k in FIELDS}, **({'registry_name':configured.get('name')} if dynamic else {}), raw=raw, precision='date',provider_at=None,
        trading_day=observations[-1]['trading_day'],session_close_at=observations[-1]['session_close_at'],
        collected_at=collected_at,first_collected_at=None,provider_reported_at=None,
        provider_delay_raw=None,provider_delay_unit=None,provider_delay_seconds=None,
        unit='price_per_share',price_basis=contract['price_basis'],calendar_version_used=cal['version'])


def verify_source(source, policy):
    """Reproduce normalization at the original collection boundary before eligibility."""
    try:
        raw=source['raw']
        actual=raw['request'] if 'request_at' in raw['request'] else None
        expected=parse(raw['provider_body_text'].encode('utf-8'), raw['request']['spec'], policy, source['collected_at'],actual_request=actual)
        if actual is None:
            # Verify old candidates under their original collection-bound contract;
            # never append a fictitious historical request time to their raw data.
            expected['raw']['request'].pop('request_at')
        # Ingestion replaces the producer's alias with its canonical raw-hash ID.
        expected['source_id']=identity({'ref':expected['source_ref'],'raw_hash':identity(raw)})
        return all(source.get(k)==v for k,v in expected.items())
    except (ValueError,KeyError,TypeError,AttributeError,OverflowError):
        return False
