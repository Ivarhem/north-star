import test from 'node:test';
import assert from 'node:assert/strict';
import { promises as fs } from 'node:fs';
import path from 'node:path';
import { ROOT, importPacket, readAccepted } from '../src/store.mjs';
import { normalizeSeed, validatePacket, compareEvents, eventSortKey } from '../src/schema.mjs';
import { selectFlow } from '../src/view-model.mjs';
const seed=JSON.parse(await fs.readFile(path.join(ROOT,'evidence-seeds.json'),'utf8'));
const packet=()=>normalizeSeed(structuredClone(seed));
const minute=(id,date,time)=>({id,event_date:date,event_time:time,date_precision:'minute'});
const day=(id,date)=>({id,event_date:date,event_time:null,date_precision:'day'});
const permutations=items=>items.length?items.flatMap((item,i)=>permutations(items.filter((_,j)=>j!==i)).map(tail=>[item,...tail])):[[]];
test('review: explicit instants cross local date boundaries in actual UTC order',()=>{
  const a=minute('event_a','2024-01-02','00:10+09:00'),b=minute('event_b','2024-01-01','23:00Z');
  assert.ok(compareEvents(a,b)<0);
  assert.ok(compareEvents(b,a)>0);
  for(const input of permutations([a,b]))assert.deepEqual(input.sort(compareEvents).map(e=>e.id),['event_a','event_b']);
});
test('review: mixed precision comparator is a transitive total display order for all permutations',()=>{
  const a=minute('event_a','2024-01-01','18:00Z'),b=day('event_b','2024-01-01'),c=minute('event_c','2024-01-01','12:00Z');
  const original=structuredClone([a,b,c]);
  for(const input of permutations([a,b,c]))assert.deepEqual(input.sort(compareEvents).map(e=>e.id),['event_b','event_c','event_a']);
  const values=[a,b,c,day('event_d','2024-01-02'),minute('event_e','2024-01-02','00:10+09:00'),minute('event_f','2024-01-01','00:00Z'),day('event_g','2024-01-01'),minute('event_h','2024-01-01','21:00+09:00')];
  for(const x of values)for(const y of values){
    assert.equal(Math.sign(compareEvents(x,y))+Math.sign(compareEvents(y,x)),0);
    if(x.id!==y.id)assert.notEqual(compareEvents(x,y),0);
    for(const z of values)if(compareEvents(x,y)<=0&&compareEvents(y,z)<=0)assert.ok(compareEvents(x,z)<=0);
  }
  assert.deepEqual([a,b,c],original);
  assert.equal(b.event_time,null);assert.equal(eventSortKey(b),null);
});
test('review: same instant and date-only ties are deterministic without changing seeded day-only order',()=>{
  const a=minute('event_a','2024-01-01','12:00Z'),b=minute('event_b','2024-01-01','21:00+09:00');
  assert.deepEqual([b,a].sort(compareEvents).map(e=>e.id),['event_a','event_b']);
  const p=packet();
  for(const flow of p.flows)assert.deepEqual(selectFlow({current:{packet:p}},flow.id).events.map(e=>e.id),flow.event_ids);
  assert.ok(p.events.every(e=>e.event_time===null));
});
test('review: relation chronology uses evidence precision, never the display bucket or ID tie-break',()=>{
  const p=packet(),a=p.events[0],b=p.events[1],r=p.edges[0];
  Object.assign(a,minute(a.id,'2024-01-01','18:00Z'));Object.assign(b,day(b.id,'2024-01-01'));
  assert.ok(compareEvents(a,b)>0);
  assert.doesNotThrow(()=>validatePacket(p)); // Same-day direct reference still rests on the source.
  Object.assign(r,{type:'temporal',verified_relation:'time_only',review_caveat:'합성 검증용 시간 관계'});
  assert.throws(()=>validatePacket(p),/시각 미확인/);
  Object.assign(a,minute(a.id,'2024-01-02','00:10+09:00'));Object.assign(b,minute(b.id,'2024-01-01','23:00Z'));
  assert.doesNotThrow(()=>validatePacket(p));
  Object.assign(a,minute(a.id,'2024-01-02','10:00Z'));
  assert.throws(()=>validatePacket(p),/시간 순서/);
});
test('review: two-company date evidence rejects one source and same-publisher duplicates',()=>{
  const p=packet(),e=p.events.find(e=>e.id==='evt_wistron_opening');
  assert.doesNotThrow(()=>validatePacket(p)); // Real NVIDIA and Wistron pair remains valid.
  const ids=[...e.source_ids];e.source_ids=[ids[0]];
  assert.throws(()=>validatePacket(p),/서로 다른 게시자/);
  e.source_ids=ids;
  const second=p.sources.find(s=>s.id===ids[1]);second.publisher='NVIDIA';
  assert.throws(()=>validatePacket(p),/서로 다른 게시자/);
  second.publisher='  ＮＶＩＤＩＡ  ';
  assert.throws(()=>validatePacket(p),/서로 다른 게시자/);
  second.publisher='Wistron';assert.doesNotThrow(()=>validatePacket(p));
});
test('review: scope correction imports as revision changes, preserves all earlier snapshots, then replays unchanged',async t=>{
  const dir=await fs.mkdtemp(path.join(ROOT,'app/.test-review-'));t.after(()=>fs.rm(dir,{recursive:true,force:true}));
  const store=path.join(dir,'store');
  await importPacket(path.join(ROOT,'evidence-seeds.json'),{store});
  await importPacket(path.join(ROOT,'app/packets/reviewed-update.json'),{store});
  const prior=await readAccepted(store);
  const corrected=await importPacket(path.join(ROOT,'app/packets/scope-correction.json'),{store});
  assert.equal(corrected.status,'updated');assert.deepEqual(corrected.envelope.history,[...prior.history,prior.current]);
  const p=corrected.envelope.current.packet;
  const e=p.events.find(e=>e.id==='evt_stargate_sites'),r=p.edges.find(e=>e.id==='edge_stargate_oracle_sites'),f=p.flows.find(e=>e.id==='flow_stargate_capacity');
  assert.equal(e.revision,3);assert.equal(r.revision,2);assert.equal(f.revision,3);
  assert.equal(e.title,prior.current.packet.events.find(x=>x.id===e.id).title);assert.equal(e.event_date,'2025-09-23');
  assert.match(e.status_caveat,/5곳 모두 Oracle 계약에 속하는 것은 아닙니다/);
  assert.equal(r.label,'신규 부지 중 Oracle 개발분과 연결');
  assert.match(r.evidence_summary,/Oracle 개발 3곳/);assert.match(r.evidence_summary,/나머지 2곳은 SoftBank·OpenAI/);
  assert.equal(r.type,'direct_reference');assert.equal(r.causal_claim,false);
  assert.deepEqual(r.evidence_source_ids,prior.current.packet.edges.find(x=>x.id===r.id).evidence_source_ids);
  assert.deepEqual(p.sources,prior.current.packet.sources);
  assert.match(f.background[1],/나머지 2곳은 SoftBank·OpenAI/);assert.equal(f.background[2],prior.current.packet.flows.find(x=>x.id===f.id).background[2]);
  assert.equal(corrected.envelope.current.changes.filter(c=>c.type==='added').length,0);
  const bytes=await fs.readFile(path.join(store,'accepted.json'));
  assert.equal((await importPacket(path.join(ROOT,'app/packets/scope-correction.json'),{store})).status,'unchanged');
  assert.deepEqual(await fs.readFile(path.join(store,'accepted.json')),bytes);
});
test('review: contradictory two-company evidence is rejected by import without altering accepted data',async t=>{
  const dir=await fs.mkdtemp(path.join(ROOT,'app/.test-review-'));t.after(()=>fs.rm(dir,{recursive:true,force:true}));
  const store=path.join(dir,'store');await importPacket(path.join(ROOT,'evidence-seeds.json'),{store});
  const before=await fs.readFile(path.join(store,'accepted.json')),p=packet(),e=p.events.find(e=>e.id==='evt_wistron_opening');
  e.source_ids=[e.source_ids[0]];e.revision=2;e.correction_note='합성 잘못된 날짜 근거';
  const input=path.join(dir,'invalid.json');await fs.writeFile(input,JSON.stringify(p));
  await assert.rejects(importPacket(input,{store}),/서로 다른 게시자/);assert.deepEqual(await fs.readFile(path.join(store,'accepted.json')),before);
});

