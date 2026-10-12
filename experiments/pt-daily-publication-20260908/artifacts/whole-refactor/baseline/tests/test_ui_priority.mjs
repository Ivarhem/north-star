// Dependency-free routing/loading/state contracts. Does not claim browser layout.
import fs from 'node:fs';
import vm from 'node:vm';
import test from 'node:test';
import assert from 'node:assert/strict';
const read=name=>fs.readFileSync(new URL('../static/'+name,import.meta.url),'utf8');
const source=read('monitor.js');
const browserSource=fs.readFileSync(new URL('../scripts/browser_ui_priority.mjs',import.meta.url),'utf8');
test('browser inPage evaluates selectors with quotes as arguments, not nested literals',async()=>{
  const expressions=[];
  const ctx={evaluate:async code=>{expressions.push(code);return vm.runInNewContext(code,{document:{querySelector:selector=>({value:selector})}});}};
  const a=browserSource.indexOf('async function inPage('),b=browserSource.indexOf('async function check(',a);
  vm.runInNewContext(browserSource.slice(a,b),ctx);
  for(const selector of ['[aria-label="분석 시장"]','[aria-label="정확한 티커"]',`[data-name="a'quoted\\value"]`]) {
    assert.equal(await ctx.inPage(s=>document.querySelector(s).value,selector),selector);
  }
  assert.equal(expressions.length,3);
  const old='document.querySelector("[aria-label=\"분석 시장\"]").value';
  assert.throws(()=>new vm.Script(old),SyntaxError,'reproduces operator Runtime.evaluate failure');
});
test('browser resetScenario navigates to a new document, awaits render and resets request fixtures',async()=>{
  const calls=[],packet={status:{state:'updated'}};
  const ctx={structuredClone,fixture:packet,apiFailed:true,emptyOutcomes:true,packet:null,scenarioNumber:0,diagnostics:{},baseline:false,assert,
    inPage:async fn=>fn.toString().includes('__previousUIScenario')?calls.push('mark-old-document'):{market:'all',filter:'',cards:2,selected:'recommendations'},
    send:async(method,p)=>{calls.push(method);assert.match(p.url,/scenario=isolated-1#evidence$/);},
    eventually:async expr=>{calls.push('await-new-render');assert.match(expr,/!window.__previousUIScenario/);assert.match(expr,/\.ie-status/);},
    settleRender:async()=>calls.push('settle')};
  const a=browserSource.indexOf('async function resetScenario('),b=browserSource.indexOf('async function capture(',a);
  vm.runInNewContext(browserSource.slice(a,b),ctx);await ctx.resetScenario('isolated');
  assert.deepEqual(calls,['mark-old-document','Page.navigate','await-new-render','settle']);
  assert.equal(ctx.apiFailed,false);assert.equal(ctx.emptyOutcomes,false);assert.deepEqual(ctx.packet,packet);
});
class Node {
  constructor(dataset={}){this.dataset=dataset;this.attributes={};this.children=[];this.listeners={};this.hidden=false;this.active=false;this.textContent='';this.classList={toggle:(_,v)=>this.active=v};}
  setAttribute(k,v){this.attributes[k]=v;}addEventListener(k,f){this.listeners[k]=f;}append(n){this.children.push(n);}replaceChildren(){this.children=[];this.textContent='';}focus(){this.focused=true;}
  click(){return this.listeners.click?.({target:this});}
}
function navigation() {
  const html=read('monitor.html');
  const tabs=[...html.matchAll(/data-tab="([^"]+)"/g)].map(m=>new Node({tab:m[1]}));tabs[0].active=true;
  const details=[...html.matchAll(/data-detail-tab="([^"]+)"/g)].map(m=>new Node({detailTab:m[1]}));details[0].active=true;
  const panels=details.map(b=>new Node({detailTabPanel:b.dataset.detailTab}));
  const main=['today','validation','paper','operations'].map(k=>new Node({mainGroup:k}));
  const scopes=['recommendations','issues','gainers'].map(k=>new Node({todayScope:k}));
  const links=new Node(),today=new Node(),storage=new Map();let selected='overview',scope;
  const document={activeElement:null,createElement:()=>new Node(),getElementById:id=>id==='group-detail-links'?links:today,
    addEventListener:()=>{},querySelector:q=>q==='.monitor-tab.active'?tabs.find(n=>n.active):q==='.inner-tab.active'?details.find(n=>n.active):null,
    querySelectorAll:q=>({'.monitor-tab':tabs,'.inner-tab':details,'.detail-tab-panel':panels,'[data-main-group]':main,'[data-today-scope]':scopes,'[data-group-detail]':links.children}[q]||[])};
  const window={selectInvestmentEvidenceScope:s=>scope=s};
  const ctx={document,window,localStorage:{getItem:k=>storage.get(k),setItem:(k,v)=>storage.set(k,v)},switchMonitorTab:tab=>{selected=tab;window.monitorNavigation.sync(tab);}};
  vm.runInNewContext(read('monitor-navigation.js'),ctx);
  return {tabs,details,panels,main,scopes,links,today,window,storage,selected:()=>selected,scope:()=>scope};
}
test('four groups expose every original tab and detail, with one canonical panel',()=>{
  const h=navigation(),seen=new Set();
  for(const main of h.main){main.click();h.tabs.filter(b=>!b.hidden).forEach(b=>seen.add(b.dataset.tab));h.links.children.filter(b=>!b.hidden).forEach(b=>seen.add(b.dataset.groupDetail));}
  assert.equal(seen.size,18);
  for(const detail of h.details){h.window.monitorNavigation.go('details',detail.dataset.detailTab);assert.equal(h.panels.filter(p=>p.active).length,1);assert.equal(h.panels.find(p=>p.active).dataset.detailTabPanel,detail.dataset.detailTab);}
  assert.equal(h.storage.get('paper_trader_detail_tab'),'backtests');
});
test('three visible scopes route to evidence and group return keeps destination',()=>{
  const h=navigation();
  for(const b of h.scopes){b.click();assert.equal(h.selected(),'evidence');assert.equal(h.scope(),b.dataset.todayScope);}
  h.main[1].click();assert.equal(h.today.hidden,true);h.main[0].click();assert.equal(h.selected(),'evidence');assert.equal(h.today.hidden,false);
  assert.equal(h.scope(),'gainers');
});
test('worker cadence is not evidence for scheduled execution; absent counts remain unknown',()=>{
  const output={};const ctx={setHtml:(k,v)=>output[k]=v,fmtDateTime:x=>String(x),fmtDurationSec:x=>String(x),fmt:x=>String(x),pct:x=>String(x)};
  vm.runInNewContext(source.slice(source.indexOf('function renderValidationWorkerStatus'),source.indexOf('function renderValidationMain')),ctx);
  ctx.renderValidationWorkerStatus({worker:{last_run_at:'2026-09-08',cadence_recommendation:'3m'}});
  assert.match(output['validation-worker-summary'],/예정 미확인/);assert.match(output['validation-worker-metrics'],/실패 미확인/);
  ctx.renderValidationWorkerStatus({next_run_at:'2026-09-09T00:00:00Z'});assert.match(output['validation-worker-summary'],/2026-09-09T00:00:00Z/);
});
test('empty performance folds missing KPIs; rich data opens them; operator choice retained on repeat',()=>{
  const output={},details={dataset:{},open:true};
  const ctx={document:{getElementById:()=>details},setHtml:(k,v)=>output[k]=v,renderOutcomeGrid:()=>{},renderAftermarketReviewPanel:()=>{},renderValidationWorkerStatus:()=>{},renderCards:()=>{},avgNum:()=>null,pct:String,auditFlagLabel:String};
  vm.runInNewContext(source.slice(source.indexOf('function renderValidationMain'),source.indexOf('function evalPayloadForFreshness')),ctx);
  const render=rows=>ctx.renderValidationMain({}, {},{items:rows},{},{},{},{},{},{});
  render([]);assert.equal(details.open,false);assert.match(output['validation-daily-summary'],/0%를 뜻하지/);
  render([{status:'complete',trade_date:'2026-09-08'}]);assert.equal(details.open,true);
  details.open=false;render([{status:'complete',trade_date:'2026-09-08'}]);assert.equal(details.open,false);
});
test('failed endpoints settle, preserve valid cached input and expose retry; ordinary navigation reuses data',async()=>{
  const state=new Node();let calls=0,fail=true;
  const ctx={document:{getElementById:()=>state,createElement:()=>new Node()},console:{warn:()=>{},error:()=>{}},window:{},
    monitorDataCache:{},monitorLoadedTabs:new Set(),monitorTabDataKeys:{overview:['good','bad']},activeMonitorTab:()=> 'overview',
    fetchMonitorDataKey:async k=>{calls++;if(k==='bad'&&fail)throw Error('synthetic');return {items:[1]};},monitorDataSnapshot:()=>({previous:'retained'}),renderMonitor:p=>assert.equal(p.previous,'retained')};
  vm.runInNewContext(source.slice(source.indexOf('const monitorLoadErrors ='),source.indexOf('async function load()')),ctx);
  await ctx.ensureTabLoaded('overview');assert.equal(ctx.window.paperTraderMonitorLoaded,true);assert.match(state.children[0].textContent,/일부 자료 조회 실패/);
  await ctx.ensureTabLoaded('overview');assert.equal(calls,2);
  fail=false;await state.children[1].click();assert.equal(calls,4);assert.doesNotMatch(state.children[0].textContent,/조회 실패/);
});
test('both failed API and failed static snapshot reject, not silently become empty success',async()=>{
  let fallback=null;
  const ctx={api:async()=>{throw Error('synthetic');},staticJson:async()=>fallback};
  vm.runInNewContext(source.slice(source.indexOf('async function apiWithStaticFallback'),source.indexOf('async function apiPost')),ctx);
  await assert.rejects(ctx.apiWithStaticFallback('/api/test','/static/test',{}),/조회 실패/);
  fallback={items:[{id:42}]};const prior=await ctx.apiWithStaticFallback('/api/test','/static/test',{});
  assert.equal(prior.items[0].id,42);assert.equal(prior._artifact_warning.type,'static_fallback');
});
test('table headers and localized scroll have meaningful accessible names',()=>{
  const target={};const ctx={document:{getElementById:()=>target},escapeHtml:s=>s.replaceAll('<','&lt;')};
  vm.runInNewContext(source.slice(source.indexOf('function renderTable('),source.indexOf('function marketOf(')),ctx);
  ctx.renderTable('x',['종목','수익률 (%)'],[{x:1}],()=>'<tr><td>합성</td><td>-123.456</td></tr>');
  assert.match(target.innerHTML,/scope="col"/);assert.match(target.innerHTML,/role="region"/);assert.match(target.innerHTML,/수익률 \(%\)/);assert.match(target.innerHTML,/-123.456/);assert.match(target.innerHTML,/좌우로 이동/);
});
test('performance price preserves decimal precision, declared unit and unknown vs zero',()=>{
  const ctx={escapeHtml:String};vm.runInNewContext(source.slice(source.indexOf('function outcomePriceLabel'),source.indexOf('function sortedOutcomeDates')),ctx);
  assert.equal(ctx.outcomePriceLabel(null),'미확인');assert.equal(ctx.outcomePriceLabel(0),'0');
  const html=ctx.outcomePricePair({entry_close:123456789.123456,event_price:123456700.123456,market:'US'});
  assert.match(html,/123,456,789.123456/);assert.match(html,/USD/);
  assert.match(ctx.outcomePricePair({entry_close:1,event_price:0}),/통화 미확인/);
});
