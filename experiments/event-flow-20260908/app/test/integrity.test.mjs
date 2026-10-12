import test from 'node:test';
import assert from 'node:assert/strict';
import { promises as fs } from 'node:fs';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { normalizeSeed, validatePacket, safeJson, compareEvents } from '../src/schema.mjs';
import { ROOT, importPacket, readAccepted, validateEnvelope } from '../src/store.mjs';
import { selectFlow, freshness, updateMessage } from '../src/view-model.mjs';
import { build } from '../scripts/build.mjs';
const seed=JSON.parse(await fs.readFile(path.join(ROOT,'evidence-seeds.json'),'utf8'));
const packet=()=>structuredClone(normalizeSeed(seed));
async function context(t) {
  const dir=await fs.mkdtemp(path.join(ROOT,'app/.test-'));t.after(()=>fs.rm(dir,{recursive:true,force:true}));
  const input=path.join(dir,'packet.json'),store=path.join(dir,'store');
  return {dir,input,store,write:async p=>fs.writeFile(input,JSON.stringify(p))};
}
test('real seed: two flows, six events, four direct evidence links and preserved publication dates',()=>{
  const p=validatePacket(packet());assert.equal(p.flows.length,2);assert.equal(p.events.length,6);assert.equal(p.edges.length,4);
  for(const r of p.edges) assert.equal(r.causal_claim,false);
  assert.equal(p.sources.find(s=>s.id==='src_wistron_opening').published_date,'2026-07-21');
  assert.equal(p.sources.find(s=>s.id==='src_stargate_sites').known_update_date,'2025-10-22');
});
for(const [name,mutate,match] of [
  ['duplicate events',p=>p.events.push(p.events[0]),/중복 ID/],
  ['dangling source',p=>p.events[0].source_ids=['not_here'],/없는 참조/],
  ['dangling relation',p=>p.edges[0].to='absent',/끝점/],
  ['cross-story edge',p=>p.edges[0].to=p.events[4].id,/흐름 간/],
  ['script URL',p=>p.sources[0].url='javascript:alert(1)',/HTTPS/],
  ['URL credentials',p=>p.sources[0].url='https://secret:password@example.com/',/HTTPS/],
  ['impossible date',p=>p.events[0].event_date='2025-02-30',/날짜/],
  ['ambiguous time',p=>p.events[0].event_time='09:30',/null/],
  ['unknown precision',p=>p.events[0].date_precision='estimated',/정밀도/],
  ['future observed event',p=>p.events.at(-1).event_date='2027-01-01',/미래/],
  ['causal claim',p=>p.edges[0].causal_claim=true,/인과/],
  ['unsupported relation',p=>p.edges[0].type='caused_price_rise',/관계/],
  ['missing later direct evidence',p=>p.edges[0].evidence_source_ids=[p.sources[0].id],/후속 사건 출처/],
  ['unattributed interpretation',p=>{p.edges[0].type='attributed_interpretation';p.edges[0].verified_relation='attributed_account';},/해석 주체/],
  ['unbounded co-occurrence',p=>{Object.assign(p.edges[0],{type:'co_occurrence',verified_relation:'time_only',review_caveat:'직접 연결 미확인'});},/observation_window/],
  ['reverse chronology',p=>{[p.edges[0].from,p.edges[0].to]=[p.edges[0].to,p.edges[0].from];},/시간 순서/],
  ['zero for missing prices',p=>p.market_data.prices=0,/시세/],
  ['fabricated event price',p=>p.events[0].market_reaction={return:0.05},/시세/],
  ['configuration injection',p=>p.command='rm -rf /',/허용되지 않은/],
  ['unsupported independent verification',p=>p.events[0].independent_verification=true,/독립 검증/]
]) test('rejects '+name,()=>{const p=packet();mutate(p);assert.throws(()=>validatePacket(p),match);});
test('future plan dates stay separate from observed announcement dates',()=>{
  const p=packet();p.events[0].planned_date='2030-01-01';validatePacket(p);assert.equal(p.events[0].event_date,'2025-01-21');
  Object.assign(p.events.at(-1),{occurrence:'planned',date_basis:'scheduled_date',event_date:'2027-01-01'});validatePacket(p);
  assert.equal(selectFlow({current:{packet:p}},p.flows[1].id).latest,'2025-10-17');
});
test('minute precision requires timezone and sorts explicit instants',()=>{
  const p=packet(),e=p.events[0];e.date_precision='minute';e.event_time='09:30';assert.throws(()=>validatePacket(p),/시간대/);
  e.event_time='09:30+09:00';validatePacket(p);
  assert.ok(compareEvents({...e,id:'aa',event_time:'09:30+09:00'},{...e,id:'bb',event_time:'01:30Z'})<0);
  assert.ok(compareEvents({...e,id:'aa',event_date:'2025-01-22',event_time:'00:30+09:00'},{...e,id:'bb',event_date:'2025-01-21',event_time:'16:30Z'})<0);
});
test('attribution and observation windows qualify supported non-direct relationships',()=>{
  const p=packet(),r=p.edges[0];
  Object.assign(r,{type:'attributed_interpretation',verified_relation:'attributed_account',attributed_to:'테스트용 해석 주체',review_caveat:'검증용 합성 유형; 제품 표본에 포함하지 않음'});validatePacket(p);
  Object.assign(r,{type:'co_occurrence',verified_relation:'time_only',observation_window:{start:'2025-01-01',end:'2025-08-01'}});validatePacket(p);
  r.observation_window.end='2025-02-01';assert.throws(()=>validatePacket(p),/기간/);
});
test('unsafe source strings remain inert data and cannot close inline JSON',()=>{
  const p=packet();p.events[0].summary='</script><script>globalThis.pwned=1</script><img onerror=alert(1)> & \u2028 $(touch nope)';
  validatePacket(p);const encoded=safeJson(p);assert.ok(!encoded.includes('<'));assert.deepEqual(JSON.parse(encoded),p);
});
test('initial import, real editorial update, replay, retained snapshot and rejected evidence',async t=>{
  const c=await context(t);await c.write(seed);
  const first=await importPacket(c.input,{store:c.store});assert.equal(first.status,'initial');
  const initialBytes=await fs.readFile(path.join(c.store,'accepted.json'),'utf8');
  assert.equal((await importPacket(c.input,{store:c.store})).status,'unchanged');
  assert.equal(await fs.readFile(path.join(c.store,'accepted.json'),'utf8'),initialBytes);
  const next=JSON.parse(await fs.readFile(path.join(ROOT,'app/packets/reviewed-update.json'),'utf8'));await c.write(next);
  const changed=await importPacket(c.input,{store:c.store});assert.equal(changed.status,'updated');assert.equal(changed.envelope.history.length,1);
  assert.equal(changed.envelope.current.packet.events.find(e=>e.id==='evt_stargate_sites').revision,2);
  assert.equal(changed.envelope.current.changes.filter(x=>x.kind==='events').length,1);
  assert.equal(changed.envelope.history[0].digest,first.envelope.current.digest);
  assert.ok(changed.envelope.current.accepted_at.startsWith(new Date().toISOString().slice(0,10)));
  const bytes=await fs.readFile(path.join(c.store,'accepted.json'),'utf8');
  assert.equal((await importPacket(c.input,{store:c.store})).status,'unchanged');
  next.edges[0].evidence_source_ids=['no_such_evidence'];await c.write(next);
  await assert.rejects(importPacket(c.input,{store:c.store}),/없는 참조/);
  assert.equal(await fs.readFile(path.join(c.store,'accepted.json'),'utf8'),bytes);
  const receipts=await Promise.all((await fs.readdir(path.join(c.store,'receipts'))).map(f=>fs.readFile(path.join(c.store,'receipts',f),'utf8').then(JSON.parse)));
  assert.equal(receipts.length,5);assert.equal(receipts.filter(r=>r.status==='failed').length,1);
  receipts.forEach(r=>{assert.equal(r.operator_review_time_ms,null);assert.ok(r.elapsed_ms>=0);});
});
test('unversioned corrections, older revisions and deletion cannot replace good data',async t=>{
  const c=await context(t);const p=packet();await c.write(p);await importPacket(c.input,{store:c.store});
  p.events[0].summary='수정된 설명';await c.write(p);await assert.rejects(importPacket(c.input,{store:c.store}),/revision/);
  p.events[0].revision=2;p.events[0].correction_note='검증용 정정';await c.write(p);await importPacket(c.input,{store:c.store});
  await c.write(packet());await assert.rejects(importPacket(c.input,{store:c.store}),/revision/);
  await c.write({...packet(),sources:[],events:[],edges:[],flows:[]});await assert.rejects(importPacket(c.input,{store:c.store}),/삭제/);
});
test('record array ordering alone is a no-op',async t=>{
  const c=await context(t),p=packet();await c.write(p);await importPacket(c.input,{store:c.store});
  for(const key of ['events','sources','edges','flows']) p[key].reverse();
  await c.write(p);assert.equal((await importPacket(c.input,{store:c.store})).status,'unchanged');
});
test('new real historical events use added markers at acceptance time and replay without duplicates',async t=>{
  const c=await context(t),full=packet(),first=packet();
  const removed=new Set(['evt_stargate_sites','evt_wistron_opening']);
  first.events=first.events.filter(e=>!removed.has(e.id));first.edges=first.edges.filter(e=>!removed.has(e.to));
  for(const f of first.flows){f.event_ids=f.event_ids.filter(id=>!removed.has(id));f.edge_ids=f.edge_ids.filter(id=>first.edges.some(e=>e.id===id));}
  await c.write(first);await importPacket(c.input,{store:c.store});
  for(const f of full.flows){f.revision=2;f.correction_note='후속 공개 발표 사건을 같은 흐름에 추가';}
  await c.write(full);const result=await importPacket(c.input,{store:c.store});
  assert.equal(result.envelope.current.changes.filter(x=>x.kind==='events'&&x.type==='added').length,2);
  assert.equal(result.envelope.current.packet.events.length,6);
  assert.ok(result.envelope.current.accepted_at>'2026-07-21');
  assert.equal((await importPacket(c.input,{store:c.store})).status,'unchanged');
  assert.equal((await readAccepted(c.store)).history.length,1);
});
test('initial empty dataset has no invented stories',async t=>{
  const c=await context(t);await c.write({...packet(),sources:[],events:[],edges:[],flows:[]});
  const r=await importPacket(c.input,{store:c.store});assert.equal(selectFlow(r.envelope),null);assert.equal(r.receipt.processing_counts.events,0);
});
test('held lock rejects overlap and preserves owner lock and failure receipt',async t=>{
  const c=await context(t);await c.write(packet());await fs.mkdir(c.store);await fs.writeFile(path.join(c.store,'.import.lock'),'held');
  await assert.rejects(importPacket(c.input,{store:c.store}),e=>e.receipt.status==='busy');
  assert.equal(await fs.readFile(path.join(c.store,'.import.lock'),'utf8'),'held');assert.equal(await readAccepted(c.store),null);
});
test('racing importers cannot duplicate accepted history',async t=>{
  const c=await context(t);await c.write(packet());
  const results=await Promise.allSettled([importPacket(c.input,{store:c.store}),importPacket(c.input,{store:c.store})]);
  assert.ok(results.some(r=>r.status==='fulfilled'));assert.equal((await readAccepted(c.store)).history.length,0);
  assert.equal((await fs.readdir(path.join(c.store,'receipts'))).length,2);
});
test('invalid JSON and symlink paths preserve accepted bytes',async t=>{
  const c=await context(t);await c.write(packet());await importPacket(c.input,{store:c.store});const before=await fs.readFile(path.join(c.store,'accepted.json'),'utf8');
  await fs.writeFile(c.input,'{');await assert.rejects(importPacket(c.input,{store:c.store}));
  await fs.symlink(c.input,path.join(c.dir,'linked.json'));await assert.rejects(importPacket(path.join(c.dir,'linked.json'),{store:c.store}),/심볼릭/);
  assert.equal(await fs.readFile(path.join(c.store,'accepted.json'),'utf8'),before);
});
test('envelope tampering fails closed',async t=>{
  const c=await context(t);await c.write(packet());const r=await importPacket(c.input,{store:c.store});
  r.envelope.current.packet.events[0].title='변조';assert.throws(()=>validateEnvelope(r.envelope),/무결성/);
});
test('initial, unchanged, failure and stale states distinguish receipt and event dates',async t=>{
  const c=await context(t);await c.write(packet());const {envelope}=await importPacket(c.input,{store:c.store});
  assert.equal(freshness(envelope,Date.parse('2026-09-16')).stale,true);assert.equal(freshness(envelope,Date.parse('2026-09-09')).stale,false);
  assert.match(updateMessage(envelope),/초기/);assert.match(updateMessage(envelope,{status:'unchanged'}),/추가 변경 없음/);
  assert.match(updateMessage(envelope,{status:'failed'}),/마지막 정상/);
});
test('reproducible self-contained export escapes inline data and has no network dependencies',async t=>{
  const c=await context(t),p=packet();p.events[0].summary='</script><script>globalThis.pwned=1</script>';
  await c.write(p);await importPacket(c.input,{store:c.store});
  const out=path.join(c.dir,'index.html');await build({store:c.store,out});const a=await fs.readFile(out,'utf8');await build({store:c.store,out});
  assert.equal(a,await fs.readFile(out,'utf8'));assert.ok(!a.includes(p.events[0].summary));
  assert.equal((a.match(/<script/g)||[]).length,2);assert.ok(!/<script[^>]+src=|<link[^>]+href=|fetch\s*\(/.test(a));
  const json=JSON.parse(a.match(/id="dataset">([\s\S]*?)<\/script>/)[1]);
  assert.equal(json.envelope.current.packet.events.find(e=>e.id===p.events[0].id).summary,p.events[0].summary);
});
test('CLI returns nonzero on invalid input and preserves exact accepted bytes',async t=>{
  const c=await context(t);await c.write(packet());await importPacket(c.input,{store:c.store});
  const prior=await fs.readFile(path.join(c.store,'accepted.json'),'utf8');await fs.writeFile(c.input,'{}');
  const run=spawnSync(process.execPath,[path.join(ROOT,'app/scripts/import.mjs'),c.input,'--store',c.store],{encoding:'utf8'});
  assert.equal(run.status,1);assert.equal(JSON.parse(run.stderr).status,'failed');assert.equal(await fs.readFile(path.join(c.store,'accepted.json'),'utf8'),prior);
});
