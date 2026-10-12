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
  // Query-shaped copies only for layout geometry; never fed to analysis/publication.
  const previewLayouts={};
  for(const count of [0,1,2,3]){
    const data=clone(base.research_scenarios?.current||base.overview);
    for(const scope of ['recommendations','issues','gainers']){
      const group=data.scopes[scope],sample=group.records[0];
      if(!sample)throw Error('Missing synthetic layout source for '+scope);
      group.records=Array.from({length:count},(_,i)=>({...clone(sample),record_id:`layout-${scope}-${count}-${i}`,current_validity:'current'}));
      if(group.current)group.current={...group.current,eligible_count:count};
    }
    previewLayouts[count]=data;
  }
  const visibility={initial_failure:clone(packet)};
  visibility.initial_failure.scopes.issues.records=visibility.initial_failure.scopes.issues.records.slice(0,298);
  visibility.initial_failure.scopes.issues.current.eligible_count=298;
  for(const scope of ['recommendations','gainers']){
    const g=visibility.initial_failure.scopes[scope];
    g.attempt_completion={state:'confirmed',completed_at:'2026-09-13T08:10:09+00:00',basis:'matched_execution_cleanup'};
    Object.assign(g.last_attempt,{attempted_at:'2026-09-13T08:10:08+00:00',run_completed_at:'2026-09-13T08:10:09+00:00',analysis_completed_at:'2026-09-13T08:10:08+00:00',process_returncode:0,semantic_status:'partial'});
    Object.assign(g.last_attempt.input_reasons[0],{retry_at:'2026-09-13T09:10:00+00:00',retry_basis:'application_default',observed_at:'2026-09-13T08:10:00+00:00'});
  }
  // This stale maintenance value must never be represented as a live schedule.
  visibility.initial_failure.next_execution_at='2026-09-10T08:10:00+00:00';
  for(const n of [1,2,3])visibility['valid'+n]=clone(previewLayouts[n]);
  visibility.normal_zero=clone(base.research_scenarios?.zero||scenarios.normal_zero);
  visibility.failed_preserved=clone(visibility.valid1);
  visibility.failed_preserved.scopes.recommendations.last_attempt=clone(visibility.initial_failure.scopes.recommendations.last_attempt);
  visibility.failed_preserved.scopes.recommendations.state='last_good';
  visibility.failed_preserved.scopes.recommendations.attempt_completion=clone(visibility.initial_failure.scopes.recommendations.attempt_completion);
  visibility.expired=clone(base.research_scenarios?.past||scenarios.all_expired);
  visibility.unknown={scopes:{},state:'unavailable',reason:'read_model_unavailable'};
  return {...base,ui_scenarios:scenarios,preview_layout_scenarios:previewLayouts,visibility_scenarios:visibility,synthetic_ui_note:'300/298 simulated articles; operator aggregates only, no live records or outcomes. Layout/state copies are synthetic query packets only.'};
}
if(import.meta.url===pathToFileURL(process.argv[1]).href){
  const [input,output]=process.argv.slice(2);await fs.mkdir(output,{recursive:true});
  const target=path.join(output,'fixture.json');
  await fs.writeFile(target,JSON.stringify(build(JSON.parse(await fs.readFile(path.join(input,'fixture.json'),'utf8'))),null,2),{flag:'wx'});
  console.log(target);
}
