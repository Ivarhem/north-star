"""Synthetic discovery inputs. No credentials, market IO or production database."""
import io,json,zipfile,urllib.parse
from datetime import timedelta
from pathlib import Path
from terminal import universe_master as master
from terminal.domain import instant
from terminal.kis_transport import Client
from tests_terminal.test_kis_prices import fixture as old_fixture,calendar,env
NOW='2026-09-15T22:00:00+00:00'
def zip_rows(market,lines):
    out=io.BytesIO()
    with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:z.writestr(master.FILES[market][1],('\n'.join(lines)+'\n').encode('cp949'))
    return out.getvalue()
def kr_line(market,code,**changes):
    fmt=master.FIELDS[market.lower()];values={k:'0' for k in fmt['part2_columns']}
    for k in values:
        if '여부' in k or k in ('SPAC','거래정지','관리종목','정리매매'):values[k]='N'
    values.update({'그룹코드':'ST','증권그룹구분코드':'ST','우선주':'0','우선주 구분 코드':'0','SPAC':'N','기업인수목적회사여부':'N','거래정지':'N','거래정지 여부':'N'})
    values.update(changes)
    tail=''.join(values[k].rjust(width,'0')[:width] for k,width in zip(fmt['part2_columns'],fmt['field_specs']))
    return code.ljust(9)+'KR'+code+'0000'+'합성 기업 '+code+' '+tail
def us_line(market,symbol,kind='2'):
    f=['']*24
    for i,v in {0:'US',1:master.US_EXCHANGES[market][0],2:market,3:'synthetic exchange',4:symbol,5:market+symbol,6:'합성 '+symbol,7:'Synthetic '+symbol,8:kind,9:'USD',10:'4',12:'100',13:'1',14:'1'}.items():f[i]=v
    return '\t'.join(f)
def fixture(root,kr=6,us=11,budget=40):
    p,m=old_fixture()
    p['version']='synthetic-universe-v1'
    p['universe']={'version':'universe-screen-v1','source_ref':'synthetic:policy','registry_max_age_seconds':604800,
       'daily_rsym_rules':{x:{'mode':'prefix_master','prefix':'D','source_ref':'synthetic:daily-identity-contract'} for x in ('NAS','NYS','AMS')},
       'markets':{x:{'requests':budget,'seconds':600,'rotation_fraction':.5} for x in ('KR','US')}}
    for x in ('XNYS','XASE'):
        p['calendar_rules'][x]=dict(p['calendar_rules']['NASDAQ'],calendar_id='NASDAQ',resolved_id='XNYS')
    for rule in p['calendar_rules'].values():rule['lookback_days']=180
    m.pop('price_sources',None);m.pop('price_limit',None);m['universe']=True
    m['supplied_sources']=[];m['feeds']=[]
    lines={x:[] for x in master.FILES}
    for i in range(kr):
        market='KOSPI' if i%2==0 else 'KOSDAQ'
        lines[market].append(kr_line(market,f'{i+100:06d}'))
    for i in range(us):
        market=('NAS','NYS','AMS')[i%3]
        lines[market].append(us_line(market,'ZZTEST'+str(i)))
    # At least one explicit excluded row in every registry file.
    lines['KOSPI'].append(kr_line('KOSPI','999998',그룹코드='EF'))
    lines['KOSDAQ'].append(kr_line('KOSDAQ','999999',기업인수목적회사여부='Y'))
    for x in ('NAS','NYS','AMS'):lines[x].append(us_line(x,'ZZETF'+x,'3'))
    documents={x:zip_rows(x,ls) for x,ls in lines.items()}
    cache=Path(root)/'synthetic-cache.json';cache.write_text(json.dumps({'access_token':'synthetic-token','expires_at_epoch':instant(NOW).timestamp()+1000000,'issued_at':NOW}));cache.chmod(0o600)
    e=env();e.update(KIS_TOKEN_CACHE_MODE='legacy_readonly',KIS_TOKEN_CACHE=str(cache))
    e.pop('KIS_ACCESS_TOKEN')
    return p,m,documents,e

def quote(url,now=NOW,flat=False):
    q=urllib.parse.parse_qs(urllib.parse.urlsplit(url).query,keep_blank_values=True);kr='FID_INPUT_ISCD' in q
    symbol=q['FID_INPUT_ISCD'][0] if kr else q['SYMB'][0]
    market='KR' if kr else 'US';end=q['FID_INPUT_DATE_2'][0] if kr else q['BYMD'][0]
    from datetime import datetime
    day=datetime.strptime(end,'%Y%m%d').date()
    start=datetime.strptime(q['FID_INPUT_DATE_1'][0],'%Y%m%d').date() if kr else day-timedelta(days=99)
    count=(day-start).days+1;rows=[]
    for i in range(count):
        at=(start+timedelta(days=i)).strftime('%Y%m%d');price=100 if flat else 100+i*.5
        rows.append({'stck_bsop_date':at,'stck_clpr':str(price),'acml_vol':'100000'} if kr else {'xymd':at,'clos':str(price),'tvol':'100000'})
    meta={'stck_shrn_iscd':symbol} if kr else {'rsym':'D'+q['EXCD'][0]+symbol,'zdiv':'4'}
    return json.dumps({'rt_cd':'0','output1':meta,'output2':list(reversed(rows))}).encode()
def fake_master(documents):
    def fetch(url,headers):return {'status':200,'body':documents[master.URLS[url]]}
    return fetch
