import ast,collections,datetime,hashlib,json,re,stat,zipfile
from pathlib import Path
P=Path('/Users/ivarhem/projects/north-star/experiments/pt-daily-publication-20260908/artifacts/universe-restoration-20260915-01/evidence/official')
E=P.parent
receipts={x['filename']:x for x in json.loads((P/'download-receipt.json').read_text())}
specs=[('KOSPI','kospi_code.mst.zip','kospi_code.mst','kis_kospi_code_mst.py'),('KOSDAQ','kosdaq_code.mst.zip','kosdaq_code.mst','kis_kosdaq_code_mst.py'),('NAS','nasmst.cod.zip','NASMST.COD','overseas_stock_code.py'),('NYS','nysmst.cod.zip','NYSMST.COD','overseas_stock_code.py'),('AMS','amsmst.cod.zip','AMSMST.COD','overseas_stock_code.py')]
result={'schema':1,'created_at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'method':'independent standard-library oracle; official parser AST literal arrays only, official source never executed','markets':{},'artifact_hashes':{},'definitions':{'KR_identity_narrow':'[0-9]{6}','KR_identity_alphanumeric':'[A-Z0-9]{6}','KR_stock':'group ST and preferred 0','US_stock':'security type 2; not asserted to equal common shares','US_identifier_narrow':'[A-Z][A-Z0-9]{0,15}','risk_screen':'diagnostic conservative screen, not a claim about product strategy'}}
selected={};identityall={};stockall={};unknown=[]
for market,zname,member,pname in specs:
 source=(P/pname).read_bytes();zipbytes=(P/zname).read_bytes()
 assert hashlib.sha256(source).hexdigest()==receipts[pname]['sha256']
 assert hashlib.sha256(zipbytes).hexdigest()==receipts[zname]['sha256']
 arrays={}
 for n in ast.walk(ast.parse(source.decode('utf-8-sig'))):
  if isinstance(n,ast.Assign):
   for t in n.targets:
    if isinstance(t,ast.Name) and t.id in ('field_specs','part2_columns','columns'):arrays[t.id]=ast.literal_eval(n.value)
 with zipfile.ZipFile(P/zname) as z:
  ii=z.infolist();assert len(ii)==1 and ii[0].filename==member
  i=ii[0];assert stat.S_ISREG(i.external_attr>>16) and not(i.flag_bits&1) and i.file_size<20000000
  assert i.compress_size and i.file_size/i.compress_size<100
  assert z.testzip() is None
  raw=z.read(member)
 lines=raw.splitlines();assert lines and all(lines)
 rows=[];dist={};first_reasons=collections.Counter();all_reasons=collections.Counter();risk_union=collections.Counter();extra={}
 if market.startswith('KOS'):
  widths=arrays['field_specs'];cols=arrays['part2_columns'];assert len(widths)==len(cols)
  tail_len=sum(widths); assert set(map(len,lines))=={61+tail_len}
  for line in lines:
   d={'symbol':line[:9].decode('ascii').strip(),'isin':line[9:21].decode('ascii').strip(),'name':line[21:61].decode('cp949').strip()};off=61
   for c,w in zip(cols,widths):d[c]=line[off:off+w].decode('ascii').strip();off+=w
   assert off==len(line);rows.append(d)
  def key(part):return next(c for c in cols if part in c.replace(' ',''))
  keys={'group':cols[0],'preferred':key('우선주'),'spac':key('SPAC') if market=='KOSPI' else key('기업인수목적'),'halt':key('거래정지'),'liquidation':key('정리매매'),'management':key('관리종목'),'low_liquidity':key('저유동성'),'warning':key('시장경고'),'base':key('기준가'),'volume':key('전일거래량'),'etp':key('ETP')}
  dist={n:dict(collections.Counter(d[c] for d in rows)) for n,c in keys.items() if n not in ('base','volume')}
  stock=[d for d in rows if d[keys['group']]=='ST' and d[keys['preferred']]=='0']
  for d in rows:
   rs=[]
   if d[keys['group']]!='ST':rs.append('not_ST')
   if d[keys['preferred']]!='0':rs.append('not_common_or_unknown')
   if not re.fullmatch('[A-Z0-9]{6}',d['symbol']):rs.append('invalid_six_char_identifier')
   if rs:first_reasons[rs[0]]+=1
   else:first_reasons['stock_identity_eligible']+=1
   all_reasons.update(rs)
  for d in stock:
   rs=[]
   for n in ('spac','halt','liquidation','management','low_liquidity'):
    if d[keys[n]]!='N':rs.append(n+':'+d[keys[n]])
   if d[keys['warning']]!='00':rs.append('warning:'+d[keys['warning']])
   if not d[keys['base']].isdigit() or int(d[keys['base']])<=0:rs.append('no_positive_base')
   if not d[keys['volume']].isdigit() or int(d[keys['volume']])<=0:rs.append('no_positive_prior_volume')
   if not re.fullmatch('[0-9]{6}',d['symbol']):rs.append('outside_numeric_only_identifier')
   risk_union.update(rs)
   if not rs:selected.setdefault(market,[]).append(d['symbol'])
  extra={'tail_width':tail_len,'attribute_fields':len(cols),'raw_row_bytes_without_newline':61+tail_len,'group_ST':sum(d[keys['group']]=='ST' for d in rows),'ST_common':len(stock),'stock_six_digits':sum(bool(re.fullmatch('[0-9]{6}',d['symbol'])) for d in stock),'stock_six_alphanumeric':sum(bool(re.fullmatch('[A-Z0-9]{6}',d['symbol'])) for d in stock),'stock_non_numeric_examples':[{'symbol':d['symbol'],'name':d['name']} for d in stock if not re.fullmatch('[0-9]{6}',d['symbol'])][:30],'risk_exclusions_overlap':dict(risk_union),'diagnostic_risk_screen_pass':len(selected.get(market,[]))}
 else:
  cols=arrays['columns'];assert len(cols)==24
  for line in lines:
   vals=line.decode('cp949').split('\t');assert len(vals)==24
   rows.append({c:v.strip() for c,v in zip(cols,vals)})
  typekey=cols[8]
  assert all(d['National code']=='US' and d['currency']=='USD' and d['Exchange code']==market for d in rows)
  assert all(d['Exchange id']=={'NAS':'22','NYS':'21','AMS':'23'}[market] for d in rows)
  dist={c:dict(collections.Counter(d[c] for d in rows)) for c in [typekey,'DR 여부(Y/N)','data type','Tick size Type',cols[22]]}
  stock=[d for d in rows if d[typekey]=='2']
  for d in rows:
   rs=[]
   if d[typekey]!='2':rs.append('not_stock_type2')
   if not re.fullmatch('[A-Z][A-Z0-9]{0,15}',d['Symbol']):rs.append('outside_narrow_identifier')
   if rs:first_reasons[rs[0]]+=1
   else:first_reasons['stock_identity_eligible']+=1
   all_reasons.update(rs)
  selected[market]=[d['Symbol'] for d in stock if re.fullmatch('[A-Z][A-Z0-9]{0,15}',d['Symbol'])]
  specials=[d for d in stock if not re.fullmatch('[A-Z][A-Z0-9]{0,15}',d['Symbol'])]
  extra={'fields':24,'header_present':False,'first_data_symbol':rows[0]['Symbol'],'type2_stock':len(stock),'type2_narrow_identifier':len(selected[market]),'type2_special_identifiers':len(specials),'special_examples':[{'symbol':d['Symbol'],'name':d['English name']} for d in specials[:30]],'DR_yes_in_type2':sum(d['DR 여부(Y/N)']=='Y' for d in stock),'no_positive_base_in_type2':sum(not re.fullmatch(r'[0-9]+(?:\.[0-9]+)?',d['base price']) or float(d['base price'])<=0 for d in stock)}
 skey='symbol' if market.startswith('KOS') else 'Symbol'
 identities=[d[skey] for d in rows];identityall[market]=identities;stockall[market]=[d[skey] for d in stock]
 dupes={k:v for k,v in collections.Counter(identities).items() if v>1}
 result['markets'][market]={'zip_sha256':receipts[zname]['sha256'],'parser_sha256':receipts[pname]['sha256'],'member':member,'member_bytes':len(raw),'member_sha256':hashlib.sha256(raw).hexdigest(),'member_datetime_without_timezone':i.date_time,'rows':len(rows),'unique_symbols':len(set(identities)),'duplicate_symbols':dupes,'first_exclusion_partition':dict(first_reasons),'overlapping_identity_reasons':dict(all_reasons),'distributions':dist,**extra}
result['totals']={'raw_rows':sum(len(x) for x in identityall.values()),'KR_ST_common':sum(len(stockall[m]) for m in ['KOSPI','KOSDAQ']),'US_type2_stock':sum(len(stockall[m]) for m in ['NAS','NYS','AMS']),'US_narrow_identifier_stock':sum(len(selected[m]) for m in ['NAS','NYS','AMS'])}
result['cross_market_duplicate_symbols']={a+'_'+b:sorted(set(identityall[a])&set(identityall[b])) for a,b in [('KOSPI','KOSDAQ'),('NAS','NYS'),('NAS','AMS'),('NYS','AMS')]}
result['limitations']=['KIS supplied lists are not independent proof of complete exchange listings','Master timestamps are not verified market effective dates','ST+preferred0 is domestic classification only; risk filters have separate counts','US type2 is Stock, not proof of common-share-only membership','Narrow identifier rule intentionally excludes valid-looking slash symbols; never relabel excluded as absent','Master base price is not a confirmed OHLC close and base times prior volume is only a liquidity proxy','US master has no volume field','Official h comments do not enumerate all observed group/preferred/ETP values']
for p in sorted(P.iterdir()):
 if p.is_file() and (p.name.endswith('.py') or p.name.endswith('.h') or p.name.endswith('.zip')):result['artifact_hashes'][p.name]=hashlib.sha256(p.read_bytes()).hexdigest()
ids={'raw':identityall,'stock_classification':stockall,'diagnostic_selected':selected}
for fname,data in [('official-master-oracle-identities.json',ids),('official-master-oracle-report.json',result)]:
 p=E/fname
 encoded=(json.dumps(data,ensure_ascii=False,indent=2)+'\n').encode()
 with p.open('xb') as f:f.write(encoded)
print(json.dumps({'report':str(E/'official-master-oracle-report.json'),'totals':result['totals'],'markets':{k:{a:v[a] for a in ['rows','unique_symbols','duplicate_symbols','first_exclusion_partition']+(['group_ST','ST_common','stock_six_digits','stock_six_alphanumeric','stock_non_numeric_examples','risk_exclusions_overlap','diagnostic_risk_screen_pass'] if k.startswith('KOS') else ['type2_stock','type2_narrow_identifier','type2_special_identifiers','special_examples','DR_yes_in_type2','no_positive_base_in_type2'])} for k,v in result['markets'].items()},'cross_market_duplicate_symbols':result['cross_market_duplicate_symbols']},ensure_ascii=False))
