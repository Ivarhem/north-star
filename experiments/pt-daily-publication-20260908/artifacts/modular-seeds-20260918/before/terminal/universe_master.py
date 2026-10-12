"""Official KIS master parser/transport. No code execution or archive extraction."""
import hashlib,io,json,math,re,stat,zipfile
from pathlib import Path
import urllib.request,urllib.error
from .domain import identity,instant
ROOT='https://new.real.download.dws.co.kr/common/master/'
FILES={'KOSPI':('kospi_code.mst.zip','kospi_code.mst'),'KOSDAQ':('kosdaq_code.mst.zip','kosdaq_code.mst'),
       'NAS':('nasmst.cod.zip','NASMST.COD'),'NYS':('nysmst.cod.zip','NYSMST.COD'),'AMS':('amsmst.cod.zip','AMSMST.COD')}
URLS={ROOT+v[0]:k for k,v in FILES.items()}
US_EXCHANGES={'NAS':('22','NASDAQ'),'NYS':('21','XNYS'),'AMS':('23','XASE')}
FIELDS=json.loads((Path(__file__).with_name('universe_fields.json')).read_text())
VERSION='kis-master-registry-v2'
MAX_ZIP=4_000_000;MAX_RAW=16_000_000;MAX_ROWS=10000

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None

def fetch(url,headers):
    if url not in URLS:raise ValueError('master_url_not_allowed')
    try:
        req=urllib.request.Request(url,headers={'Accept':'application/zip'})
        # Default SSL context verifies TLS. No proxy, redirects or alternate host.
        with urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect()).open(req,timeout=15) as r:
            body=r.read(MAX_ZIP+1)
            if len(body)>MAX_ZIP:raise ValueError('master_zip_limit')
            return {'status':r.status,'body':body,'modified':r.headers.get('Last-Modified')}
    except urllib.error.HTTPError as exc:
        status=exc.code;retry=exc.headers.get('Retry-After') if exc.headers else None;exc.close()
        return {'status':status,'retry_after':retry}
    except Exception:raise ValueError('master_transport_failed') from None

def unpack(body,market):
    if market not in FILES or not isinstance(body,bytes) or not 0<len(body)<=MAX_ZIP:raise ValueError('master_zip_invalid')
    try:
        with zipfile.ZipFile(io.BytesIO(body)) as z:
            members=z.infolist()
            if len(members)!=1:raise ValueError()
            m=members[0];mode=m.external_attr>>16
            if m.filename!=FILES[market][1] or m.is_dir() or stat.S_ISLNK(mode) or m.flag_bits&1 or not 0<m.file_size<=MAX_RAW:raise ValueError()
            if m.compress_type not in (zipfile.ZIP_STORED,zipfile.ZIP_DEFLATED):raise ValueError()
            with z.open(m) as f:raw=f.read(MAX_RAW+1)
            if len(raw)!=m.file_size:raise ValueError()
        raw.decode('cp949')
        return raw
    except Exception:raise ValueError('master_archive_or_encoding_invalid') from None

def numeric(value):
    if not value:return None
    try:
        v=float(value)
        return v if math.isfinite(v) and v>=0 else None
    except ValueError:return None

def flag(field,value):
    return {'field':field,'raw_value':value,'state':'yes' if value=='Y' else 'no' if value=='N' else 'unknown'}

def parse(body,market,receipt,as_of):
    url=ROOT+FILES[market][0]
    if receipt.get('url')!=url or receipt.get('status')!=200 or receipt.get('sha256')!=hashlib.sha256(body).hexdigest():
        raise ValueError('master_receipt_invalid')
    if instant(receipt.get('retrieved_at'))>instant(as_of):raise ValueError('master_retrieval_in_future')
    raw=unpack(body,market);lines=raw.decode('cp949').splitlines()
    if not 1<=len(lines)<=MAX_ROWS:raise ValueError('master_row_limit')
    rows=[];seen=set();raw_digest=hashlib.sha256(raw).hexdigest()
    for index,line in enumerate(lines):
        if len(line)>4096:raise ValueError("master_line_limit")
        reasons=[]
        if market in ('KOSPI','KOSDAQ'):
            fmt=FIELDS[market.lower()];widths=fmt['field_specs'];size=sum(widths)
            # Prefix is code9 + ISIN12 + variable Korean name; suffix fixed ASCII fields.
            if len(line)<=21+size:raise ValueError('master_fixed_width_invalid')
            prefix,tail=line[:-size],line[-size:]
            if not tail.isascii():raise ValueError('master_fixed_width_invalid')
            code,isin,name=prefix[:9].strip(),prefix[9:21].strip(),prefix[21:].strip()
            if not code or not re.fullmatch(r'[A-Z0-9]{12}',isin) or not name:raise ValueError('master_identity_invalid')
            pos=0;f={}
            for label,n in zip(fmt['part2_columns'],widths):f[label]=tail[pos:pos+n].strip();pos+=n
            keys=('그룹코드','우선주','SPAC','거래정지','기준가','전일거래량','시가총액') if market=='KOSPI' else (
                '증권그룹구분코드','우선주 구분 코드','기업인수목적회사여부','거래정지 여부','주식 기준가','전일 거래량','전일기준 시가총액 (억)')
            group,preferred,spac,halted,base,volume,cap=[f[k] for k in keys]
            risk_fields={'management':'관리종목','liquidation':'정리매매','halt':'거래정지','spac':'SPAC'} if market=='KOSPI' else {
                'management':'관리 종목 여부','liquidation':'정리매매 여부','halt':'거래정지 여부','spac':'기업인수목적회사여부'}
            risk_flags={k:flag(field,f[field]) for k,field in risk_fields.items()}
            for k in ('management','liquidation'):
                if risk_flags[k]['state']!='no':reasons.append(k+'_listed' if risk_flags[k]['state']=='yes' else k+'_unknown')
            if group!='ST':reasons.append('not_domestic_stock_ST')
            if preferred!='0':reasons.append('preferred_or_class_unknown')
            if spac!='N':reasons.append('spac_or_unknown')
            if halted!='N':reasons.append('halted_or_unknown')
            if not re.fullmatch(r'[0-9A-Z]{6}',code):reasons.append('provider_symbol_unsupported')
            symbol=code+('.KS' if market=='KOSPI' else '.KQ')
            row=dict(symbol=symbol,provider_symbol=code,market='KR',exchange='XKRX',listing_market=market,
                     timezone='Asia/Seoul',currency='KRW',name=name,official_names=[name],standard_code=isin,
                     security_type=group,share_class='ordinary' if group=='ST' and preferred=='0' else 'other_or_unknown',
                     preferred_code=preferred,spac=spac,halted=halted,risk_flags=risk_flags,expected_master_rsym=None,
                     metadata={'reference_price':numeric(base),'previous_volume':numeric(volume),'market_cap':numeric(cap),
                               'market_cap_unit':'100_million_KRW','purpose':'listing_screen_only_not_daily_quote',
                               'disclosure_risk':None,'provider_basis_day':None})
        else:
            f=line.split('\t')
            if len(f)!=24:raise ValueError('master_tsv_field_count')
            f=[x.strip() for x in f]
            if f[0]!='US' or f[1]!=US_EXCHANGES[market][0] or f[2]!=market:raise ValueError('master_market_conflict')
            code=f[4]
            if not code or not f[5] or not (f[6] or f[7]):raise ValueError('master_identity_invalid')
            if f[8]!='2':reasons.append('not_registered_stock_type2')
            if f[9]!='USD':reasons.append('currency_unsupported')
            if not re.fullmatch(r'[A-Z0-9][A-Z0-9.-]{0,19}',code):reasons.append('provider_symbol_unsupported')
            if f[5]!=market+code:reasons.append('master_realtime_symbol_conflict')
            row=dict(symbol=code,provider_symbol=code,market='US',exchange=US_EXCHANGES[market][1],listing_market=market,
                     timezone='America/New_York',currency=f[9],name=f[6] or f[7],official_names=list(dict.fromkeys(x for x in (f[6],f[7]) if x)),standard_code=None,
                     security_type=f[8],share_class='registered_stock_not_common_certification' if f[8]=='2' else 'other_or_unknown',
                     expected_master_rsym=f[5],risk_flags={k:flag(None,None) for k in ('management','liquidation','halt','spac')},metadata={'reference_price':numeric(f[12]),'previous_volume':None,'market_cap':None,
                     'purpose':'listing_screen_only_not_daily_quote','disclosure_risk':None,'provider_basis_day':None})
        key=row['market']+':'+row['symbol']
        if key in seen:raise ValueError('master_duplicate_symbol')
        seen.add(key)
        row.update(key=key,supported=not reasons,excluded_reasons=reasons,
                   source_url=url,download_sha256=receipt['sha256'],raw_sha256=raw_digest,
                   retrieved_at=receipt['retrieved_at'],http_last_modified=receipt.get('http_last_modified'),
                   provider_at=None,provider_basis_day=None,line_number=index+1,line_sha256=hashlib.sha256(line.encode('cp949')).hexdigest())
        row['entry_hash']=identity(row);rows.append(row)
    return rows

def files_for(markets):
    if not markets or not set(markets)<= {'KR','US'}:raise ValueError('master_market_scope_invalid')
    return {k:v for k,v in FILES.items() if ('KR' if k in ('KOSPI','KOSDAQ') else 'US') in markets}

def build(documents,as_of,markets=('KR','US')):
    required=files_for(markets)
    if set(documents)!=set(required):raise ValueError('master_five_files_required' if len(required)==5 else 'master_scoped_files_required')
    rows=[];receipts={}
    for market in required:
        body,receipt=documents[market]
        rows.extend(parse(body,market,receipt,as_of));receipts[market]=receipt
        if len(rows)>40000:raise ValueError("master_total_row_limit")
    # Cross-exchange same standard symbol cannot become an ambiguous quote owner.
    counts={}
    for row in rows:counts[row['key']]=counts.get(row['key'],0)+1
    for row in rows:
        if counts[row['key']]>1:
            row.update(supported=False,excluded_reasons=row['excluded_reasons']+['cross_market_symbol_collision'])
            row['entry_hash']=identity({k:v for k,v in row.items() if k!='entry_hash'})
    packet={'schema':VERSION,'rows':rows,'receipts':receipts,'retrieved_at':min(r['retrieved_at'] for r in receipts.values()),
            'completed_at':as_of,'provider_basis_day':None}
    packet['registry_id']=identity(packet)
    return packet

def instrument(row,registry_id,policy):
    if not row.get('supported'):raise ValueError('registry_instrument_excluded')
    if row['market']=='KR' and (not re.fullmatch(r'[0-9A-Z]{6}',row['provider_symbol']) or
        any(row.get('risk_flags',{}).get(k,{}).get('state')!='no' for k in ('management','liquidation','halt','spac'))):
        raise ValueError('registry_domestic_risk_unverified')
    x={k:row[k] for k in ('symbol','provider_symbol','market','exchange','timezone','currency')}
    x.update(registry_id=registry_id,registry_entry_hash=row['entry_hash'],provider_exchange=row['listing_market'],
             name=row['name'],adapter='kis_daily',identity_source_ref=row['source_url']+'#'+row['line_sha256'])
    if row['market']=='US':
        rule=policy.get('universe',{}).get('daily_rsym_rules',{}).get(row['listing_market'],{})
        if rule.get('mode')!='prefix_master' or not rule.get('source_ref') or rule.get('prefix') not in ('','D'):
            raise ValueError('registry_daily_identity_rule_missing')
        x['expected_rsym']=rule['prefix']+row['expected_master_rsym']
        x['daily_identity_rule_ref']=rule['source_ref']
    return x
