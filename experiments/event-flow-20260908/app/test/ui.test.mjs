import test,{after} from 'node:test';
import assert from 'node:assert/strict';
import { promises as fs } from 'node:fs';
import path from 'node:path';
import { ROOT } from '../src/store.mjs';
import { build } from '../scripts/build.mjs';
import { renderHTML } from './dom-harness.mjs';
const temp=await fs.mkdtemp(path.join(ROOT,'app/.test-ui-'));
after(()=>fs.rm(temp,{recursive:true,force:true}));
await build({out:path.join(temp,'index.html')});
const html=await fs.readFile(path.join(temp,'index.html'),'utf8');
const base=JSON.parse(html.match(/id="dataset">([\s\S]*?)<\/script>/)[1]);
const cls=(ui,name)=>ui.all().filter(n=>n.className.split(' ').includes(name));
const tags=(ui,tag)=>ui.all().filter(n=>n.tagName===tag);
function altered(change){const p=structuredClone(base);change(p);return renderHTML(html,p);}
test('exact offline bundle executes and shows three Stargate events with date and Korean summary',()=>{
  const ui=renderHTML(html);assert.equal(cls(ui,'event').length,3);assert.match(tags(ui,'h1')[0].textContent,/Stargate/);
  assert.match(cls(ui,'event')[0].textContent,/2025-01-21/);assert.match(ui.app.textContent,/실제 지출액/);
  assert.equal(ui.context.pwned,undefined);
});
test('story selector navigates NVIDIA branch; no TSMC to Wistron edge',()=>{
  const ui=renderHTML(html),s=ui.document.getElementById('flow-select');s.value='flow_nvidia_us_manufacturing';s.dispatch('change');
  assert.equal(cls(ui,'event').length,3);assert.equal(cls(ui,'edge').length,2);
  const endpoints=cls(ui,'endpoints').map(n=>n.children[0].getAttribute('href'));
  assert.deepEqual(endpoints,['#evt_nvidia_us_plan','#evt_nvidia_us_plan']);
  assert.equal(ui.document.activeElement.id,'flow-select');
});
test('background button reveals source-grounded explanation and retains keyboard focus',()=>{
  const ui=renderHTML(html);ui.document.getElementById('nav-background').click();
  assert.equal(cls(ui,'background').length,1);assert.match(ui.app.textContent,/아직 모르는 것/);
  assert.equal(ui.document.activeElement.id,'nav-background');assert.equal(ui.document.activeElement.getAttribute('aria-pressed'),'true');
  ui.document.getElementById('nav-timeline').click();assert.equal(cls(ui,'event').length,3);
});
test('all rendered external source links match reviewed HTTPS sources and safe target attributes',()=>{
  const ui=renderHTML(html),urls=new Set(base.envelope.current.packet.sources.map(s=>s.url));
  for(const a of tags(ui,'a')){
    const href=a.getAttribute('href');
    if(href.startsWith('#'))assert.ok(ui.document.getElementById(href.slice(1)));
    else{assert.ok(urls.has(href));assert.equal(a.rel,'noopener noreferrer');assert.equal(a.target,'_blank');}
  }
});
test('connection disclosure contains label, evidence location, limitation, source and dates',()=>{
  const ui=renderHTML(html),edge=cls(ui,'edge')[0];assert.equal(edge.tagName,'details');
  for(const term of ['직접 참조','근거 위치','한계','게시 2025-07-22','인과'])assert.ok(edge.textContent.includes(term));
});
test('current source-scope correction is visible in relation, event caveat and background',()=>{
  const ui=renderHTML(html),r=ui.document.getElementById('edge_stargate_oracle_sites');
  assert.match(r.textContent,/신규 부지 중 Oracle 개발분과 연결/);
  assert.match(r.textContent,/Oracle 개발 3곳/);
  assert.match(ui.document.getElementById('evt_stargate_sites').textContent,/5곳 모두 Oracle 계약에 속하는 것은 아닙니다/);
  ui.document.getElementById('nav-background').click();
  assert.match(ui.app.textContent,/나머지 2곳은 SoftBank·OpenAI/);
  assert.match(ui.app.textContent,/약 7GW는 신규 부지 5곳만이 아니라 기존 사업을 합친 계획/);
});
test('source-only changes surface when source is used only as relationship evidence',()=>{
  const ui=altered(p=>p.envelope.current.changes=[{kind:'sources',id:'src_nvidia_us_overview',type:'corrected'}]);
  const s=ui.document.getElementById('flow-select');s.value='flow_nvidia_us_manufacturing';s.dispatch('change');
  assert.match(cls(ui,'changes')[0].textContent,/NVIDIA and Partners Build/);
});
test('initial and unchanged input states do not describe historical records as newly occurring events',()=>{
  const initial=altered(p=>{p.envelope.history=[];p.attempt.status='initial';});
  assert.match(cls(initial,'changes')[0].textContent,/초기 자료/);
  const unchanged=altered(p=>p.attempt.status='unchanged');
  assert.match(cls(unchanged,'changes')[0].textContent,/추가 변경 없음/);
  assert.match(cls(unchanged,'changes')[0].textContent,/과거 사건/);
});
test('empty and invalid feeds render explicit states without fallback invented stories',()=>{
  const empty=altered(p=>{for(const k of ['sources','events','edges','flows'])p.envelope.current.packet[k]=[];});
  assert.match(empty.app.textContent,/표시할 사건 흐름이 없습니다/);assert.equal(cls(empty,'event').length,0);
  const invalid=altered(p=>p.envelope.current.packet.edges[0].to='absent');
  assert.match(invalid.app.textContent,/올바르지/);assert.equal(cls(invalid,'event').length,0);
});
test('failed import retains last-good events and an explicit warning',()=>{
  const ui=altered(p=>p.attempt.status='failed');assert.equal(cls(ui,'event').length,3);assert.match(cls(ui,'notice')[0].textContent,/마지막 정상/);
});
test('stale review is distinct from last accepted data time',()=>{
  const ui=altered(p=>{p.envelope.current.packet.review.reviewed_on='2026-08-06';p.envelope.current.packet.sources.forEach(s=>s.reviewed_on='2026-08-06');});
  assert.match(cls(ui,'notice')[0].textContent,/7일 초과/);assert.match(ui.app.textContent,/마지막 자료 반영/);assert.match(ui.app.textContent,/마지막 발생\/발표/);
});
test('market data unavailable is visible; no fake price or return',()=>{
  const ui=renderHTML(html),text=ui.document.getElementById('market').textContent;assert.match(text,/제공 불가/);assert.ok(!/0%|0원/.test(text));
});
test('hostile strings stay literal text in every normal DOM insertion',()=>{
  const hostile='</script><script>globalThis.pwned=1</script><img onerror=alert(1)> $(touch nope)';
  const ui=altered(p=>{p.envelope.current.packet.events.find(e=>e.id==='evt_stargate_launch').summary=hostile;p.envelope.current.packet.sources[0].publisher=hostile;});
  assert.ok(ui.app.textContent.includes(hostile));assert.equal(tags(ui,'img').length,0);assert.equal(tags(ui,'script').length,0);assert.equal(ui.context.pwned,undefined);
});
test('attributed interpretation and co-occurrence have distinct semantic labels and explicit limits',()=>{
  const ui=altered(p=>{
    const r=p.envelope.current.packet.edges.find(e=>e.id==='edge_stargate_launch_oracle');
    Object.assign(r,{type:'attributed_interpretation',verified_relation:'attributed_account',attributed_to:'합성 테스트 주체',review_caveat:'테스트 전용; 원인 미확인'});
    const s=p.envelope.current.packet.edges.find(e=>e.id==='edge_stargate_oracle_sites');
    Object.assign(s,{type:'co_occurrence',verified_relation:'time_only',review_caveat:'테스트 전용',observation_window:{start:'2025-07-01',end:'2025-10-01'}});
  });
  assert.match(cls(ui,'attributed_interpretation')[0].textContent,/해석 주체: 합성 테스트 주체/);
  assert.match(cls(ui,'co_occurrence')[0].textContent,/동시 발생/);assert.match(cls(ui,'co_occurrence')[0].textContent,/관찰 기간/);
});
test('future scheduled event is labelled planned and excluded from latest observed date',()=>{
  const ui=altered(p=>{
    Object.assign(p.envelope.current.packet.events.find(e=>e.id==='evt_stargate_sites'),{occurrence:'planned',date_basis:'scheduled_date',event_date:'2027-01-01'});
  });
  assert.match(cls(ui,'event').at(-1).textContent,/예정일 · 발생 미확인/);assert.match(ui.app.textContent,/마지막 발생\/발표 2025-07-22/);
});
