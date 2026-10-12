// Synthetic query-shaped UI scenarios derived from fresh producer/query fixtures.
// Counts mirror the supplied aggregate only; no operating record is copied.
import fs from 'node:fs/promises';
import path from 'node:path';
import {pathToFileURL} from 'node:url';
export function build(base) {
  const clone=x=>structuredClone(x),at='2026-09-09T09:04:00+00:00';
  const failed=scope=>({scope,state:'unavailable',current:null,records:[],last_attempt:{candidate_id:'synthetic-rate-limit-'+scope,analysis_completed_at:at,outcome:'failed',input_state:'failed',input_reasons:[{reason:'provider_rate_limited',input_kind:'price',scopes:['recommendations','gainers'],observed_at:at,retry_at:null,provider_retry_at:null,retry_basis:'unknown'}]}});
  const packet=clone(base.overview),source=base.overview.scopes.issues.records[0];
  packet.scopes.recommendations=failed('recommendations');packet.scopes.gainers=failed('gainers');
  packet.scopes.issues.records=Array.from({length:300},(_,i)=>({...clone(source),record_id:'synthetic-article-'+String(i).padStart(3,'0'),title:`합성 기사 ${String(i).padStart(3,'0')} 공급 확대와 수요 변화에 관한 긴 한국어 제목`,current_validity:i<117?'expired':'current',entities:i%3===0?[{name:'합성기업A',market:'KR',symbol:'TEST'}]:[]}));
  packet.scopes.issues.state='expired';packet.scopes.issues.expired_count=117;
  packet.scopes.issues.current={...packet.scopes.issues.current,eligible_count:300};
  const scenarios={rate_limited:packet};
  for(const name of ['normal_zero','valid','previous','all_expired','unknown','blocked'])scenarios[name]=clone(packet);
  const rec=clone(base.overview.scopes.recommendations);
  Object.assign(scenarios.normal_zero.scopes.recommendations,{...rec,state:'zero',records:[],current:{...rec.current,outcome:'zero',eligible_count:0},last_attempt:{...rec.last_attempt,outcome:'zero',input_state:'complete'}});
  scenarios.valid.scopes.recommendations=rec;
  scenarios.previous.scopes.recommendations={...clone(rec),state:'last_good',last_attempt:failed('recommendations').last_attempt};
  scenarios.all_expired.scopes.recommendations={...clone(rec),state:'expired',records:rec.records.map(r=>({...r,current_validity:'expired'}))};
  scenarios.all_expired.scopes.issues.records.forEach(r=>r.current_validity='expired');
  scenarios.unknown.scopes.recommendations={scope:'recommendations',state:'unavailable',records:[],current:null,last_attempt:null};
  scenarios.blocked.scopes.recommendations={...failed('recommendations'),last_attempt:{outcome:'excluded',analysis_completed_at:at,input_state:'complete',excluded_reasons:['recommendation_not_eligible']}};
  return {...base,ui_scenarios:scenarios,synthetic_ui_note:'300 simulated articles, 183 current/117 expired; operator aggregate only, no live records or outcomes.'};
}
if(import.meta.url===pathToFileURL(process.argv[1]).href){
  const [input,output]=process.argv.slice(2);await fs.mkdir(output,{recursive:true});
  const target=path.join(output,'fixture.json');
  await fs.writeFile(target,JSON.stringify(build(JSON.parse(await fs.readFile(path.join(input,'fixture.json'),'utf8'))),null,2),{flag:'wx'});
  console.log(target);
}
