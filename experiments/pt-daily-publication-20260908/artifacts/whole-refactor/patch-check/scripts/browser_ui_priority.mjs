// Dependency-free Chrome CDP QA. All HTTP requests are fulfilled from synthetic local fixtures.
import {spawn} from 'node:child_process';
import {promises as fs} from 'node:fs';
import path from 'node:path';
import assert from 'node:assert/strict';
import {fileURLToPath} from 'node:url';

const project = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const root = path.resolve(process.argv[3] || project);
const baseline = process.argv.includes('--baseline');
const fixtureRoot = path.resolve(process.env.PT_UI_FIXTURE_ROOT || path.join(project, '../artifacts/ui-fixture'));
const recoveryFixture = process.argv.includes('--recovery') ? JSON.parse(await fs.readFile(path.join(project, '../artifacts/recovery/ui-state.json'), 'utf8')) : null;
const output = path.resolve(process.argv[2] || path.join(project, '../artifacts/ui-browser'));
await fs.mkdir(output, {recursive:true});
const profile = await fs.mkdtemp(path.join(output, 'chrome-profile-'));
const fixture = JSON.parse(await fs.readFile(path.join(fixtureRoot, 'view.json'), 'utf8'));
const recommendationFixture = JSON.parse(await fs.readFile(path.join(fixtureRoot, 'recommendations.json'), 'utf8'));
const outcomes = JSON.parse(await fs.readFile(path.join(fixtureRoot, 'outcomes.json'), 'utf8'));
const worker = JSON.parse(await fs.readFile(path.join(fixtureRoot, 'worker.json'), 'utf8'));
let packet = structuredClone(fixture), apiFailed = false, emptyOutcomes = false;
const child = spawn(process.env.EVIDENCE_CHROME || '/Users/ivarhem/Library/Caches/ms-playwright/chromium_headless_shell-1228/chrome-headless-shell-mac-arm64/chrome-headless-shell', [
  '--headless=new', '--remote-debugging-pipe', '--no-first-run', '--no-default-browser-check',
  '--disable-background-networking', '--disable-component-update', '--disable-sync', '--disable-extensions',
  '--disable-breakpad', '--disable-crash-reporter', '--disable-features=MediaRouter,OptimizationHints',
  '--host-resolver-rules=MAP * ~NOTFOUND', '--user-data-dir='+profile, '--crash-dumps-dir='+profile, 'about:blank'
], {stdio:['ignore','ignore','pipe','pipe','pipe']});
let buffer='', counter=0, session, stderr='';
const pending = new Map(), errors=[], requests=[], checks=[], diagnostics={};
child.stderr.on('data', b => {stderr += b.toString().slice(0,2000);});
function rejectPending(error) { for(const p of pending.values()){clearTimeout(p.timer);p.reject(error);} pending.clear(); }
child.on('error', rejectPending);
child.stdio[3].on('error', rejectPending);
child.on('exit', (code, signal) => rejectPending(new Error(`Chrome exit ${code}/${signal}: ${stderr.slice(0,500)}`)));
function send(method, params={}, sid=session) {
  if (child.exitCode !== null || child.signalCode !== null || child.stdio[3].destroyed) return Promise.reject(new Error('Chrome pipe closed: '+stderr.slice(0,500)));
  return new Promise((resolve,reject) => {
    const id=++counter, timer=setTimeout(()=>{pending.delete(id);reject(new Error('CDP timeout '+method));},10000);
    pending.set(id,{resolve,reject,timer}); child.stdio[3].write(JSON.stringify({id,method,params,...(sid?{sessionId:sid}:{})})+'\0');
  });
}
async function fulfill(params) {
  const url = new URL(params.request.url); requests.push(url.pathname);
  let body, type='application/json', code=200;
  if (url.pathname.endsWith('/monitor') || url.pathname.endsWith('/monitor-mobile-live')) { body=await fs.readFile(path.join(root,'static/monitor.html')); type='text/html'; }
  else if (url.pathname.includes('/static/') && /\.(css|js)$/.test(url.pathname)) {
    const name=path.basename(url.pathname); body=await fs.readFile(path.join(root,'static',name)); type=name.endsWith('.css')?'text/css':'text/javascript';
  } else if (recoveryFixture && url.pathname.endsWith('/api/research/org/brief/latest')) body=JSON.stringify(recoveryFixture.brief);
  else if (recoveryFixture && url.pathname.endsWith('/api/research/org/evaluation/latest')) body=JSON.stringify(recoveryFixture.evaluation);
  else if (recoveryFixture && url.pathname.endsWith('/api/research/org/improvement-guardian/latest')) body=JSON.stringify(recoveryFixture.guardian);
  else if (recoveryFixture && url.pathname.endsWith('/api/research/pipeline/latest')) body=JSON.stringify(recoveryFixture.pipeline);
  else if (recoveryFixture && url.pathname.endsWith('/api/research/integrity/latest')) body=JSON.stringify(recoveryFixture.integrity);
  else if (url.pathname.endsWith('/api/investment-evidence')) { body=JSON.stringify(packet); if(apiFailed)code=503; }
  else if (/recommendations\/latest|recommendations_latest\.json/.test(url.pathname)) body=JSON.stringify(recommendationFixture);
  else if (/evaluation-outcomes|recommendation_evaluation_outcomes/.test(url.pathname)) body=JSON.stringify(emptyOutcomes?{items:[],summary:{}}:outcomes);
  else if (/worker-status|validation_worker_status/.test(url.pathname)) body=JSON.stringify(worker);
  else body=JSON.stringify({items:[],status:'not_run',summary:{},fixture_notice:'synthetic absent upstream'});
  if (params.request.method !== 'GET') { code=403; body='Synthetic harness rejects mutations'; errors.push('Mutation attempted: '+params.request.method+' '+url.pathname); }
  await send('Fetch.fulfillRequest',{requestId:params.requestId,responseCode:code,responseHeaders:[{name:'Content-Type',value:type}],body:Buffer.from(body).toString('base64')});
}
child.stdio[4].on('data', b => {
  buffer += b.toString(); let pos;
  while((pos=buffer.indexOf('\0'))>=0) {
    const raw=buffer.slice(0,pos); buffer=buffer.slice(pos+1); if(!raw)continue;
    const msg=JSON.parse(raw);
    if(msg.id) { const p=pending.get(msg.id);if(p){clearTimeout(p.timer);pending.delete(msg.id);msg.error?p.reject(new Error(JSON.stringify(msg.error))):p.resolve(msg.result);} }
    else if(msg.method==='Fetch.requestPaused') fulfill(msg.params).catch(error=>errors.push(error.message));
    else if(msg.method==='Runtime.exceptionThrown') errors.push(msg.params.exceptionDetails);
  }
});
async function evaluate(expression) {
  const value=await send('Runtime.evaluate',{expression,returnByValue:true,awaitPromise:true});
  if(value.exceptionDetails)throw new Error(JSON.stringify(value.exceptionDetails));return value.result.value;
}
// Serialize arguments as JSON; selectors never pass through nested string quoting.
async function inPage(fn, ...args) {
  return evaluate(`(${fn.toString()})(${args.map(a=>JSON.stringify(a)).join(',')})`);
}
async function check(name, action) { try {await action(); checks.push({name,status:'pass'});} catch(e){checks.push({name,status:'fail',error:e.message});} }
async function settleRender() {await evaluate('new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)))');}
async function eventually(expression) {
  for(let i=0;i<40;i++) {await settleRender();if(await evaluate(expression))return;await new Promise(r=>setTimeout(r,50));}
  assert.fail('Timed out waiting for browser condition: '+expression);
}
async function screenshot(name) { const shot=await send('Page.captureScreenshot',{format:'png',captureBeyondViewport:false});await fs.writeFile(path.join(output,name),Buffer.from(shot.data,'base64')); }
let report;
const captures=[];
let scenarioNumber=0;
async function resetScenario(name, nextPacket=fixture) {
  packet=structuredClone(nextPacket);apiFailed=false;emptyOutcomes=false;
  const query='?scenario='+encodeURIComponent(name)+'-'+(++scenarioNumber);
  await inPage(()=>{window.__previousUIScenario=true;});
  await send('Page.navigate',{url:'https://ui.test/paper-trader/monitor'+query+'#evidence'});
  await eventually(`!window.__previousUIScenario && location.search === ${JSON.stringify(query)} && !!document.querySelector('.ie-status')`);
  await settleRender();
  const initial=await inPage(()=>({market:document.querySelector('[aria-label="분석 시장"]')?.value,
    filter:document.querySelector('[aria-label="정확한 티커"]')?.value,
    cards:document.querySelectorAll('.ie-card').length,
    selected:[...document.querySelectorAll('[data-today-scope]')].find(b=>b.getAttribute('aria-pressed')==='true')?.dataset.todayScope}));
  diagnostics['scenario-'+name]=initial;
  if(!baseline){assert.equal(initial.market,'all');assert.equal(initial.filter,'');assert.equal(initial.selected,'recommendations');}
}
async function capture(name) { await settleRender(); await screenshot(name); captures.push(name); }
async function route(tab) { await evaluate(`switchMonitorTab(${JSON.stringify(tab)}); ensureTabLoaded(${JSON.stringify(tab)})`); await settleRender(); }
async function scopeTo(scope) {
  await evaluate(`(()=>{if(window.selectInvestmentEvidenceScope)window.selectInvestmentEvidenceScope(${JSON.stringify(scope)});else [...document.querySelectorAll('.ie-controls button')].find(b=>b.textContent===${JSON.stringify({recommendations:'추천 근거',issues:'시장 이슈',gainers:'급등 관측'}[scope])})?.click();switchMonitorTab('evidence');return window.loadInvestmentEvidence();})()`);
  await settleRender();
}
async function geometry(label,width) {
  const state=await evaluate(`(()=>{const visible=e=>e.checkVisibility()&&e.getBoundingClientRect().width>0;return {width:innerWidth,scrollWidth:document.documentElement.scrollWidth,height:document.documentElement.scrollHeight,smallText:[...document.querySelectorAll('.tab-panel.active p,.tab-panel.active li,.tab-panel.active span,.tab-panel.active small')].filter(e=>visible(e)&&e.innerText.trim()&&parseFloat(getComputedStyle(e).fontSize)<13).map(e=>({text:e.innerText.slice(0,80),tag:e.tagName,id:e.id,className:e.className,size:getComputedStyle(e).fontSize,lineHeight:getComputedStyle(e).lineHeight})).slice(0,30)}})()`);
  diagnostics[label]=state;
  if(!baseline){assert.ok(state.scrollWidth<=width,`${label}: overflow ${state.scrollWidth}>${width}`);assert.equal(state.smallText.length,0,`${label}: supporting text below 13px`);}
}
try {
  const version=await send('Browser.getVersion',{},null);
  const target=await send('Target.createTarget',{url:'about:blank'},null);
  session=(await send('Target.attachToTarget',{targetId:target.targetId,flatten:true},null)).sessionId;
  await send('Page.enable');await send('Runtime.enable');await send('Fetch.enable',{patterns:[{urlPattern:'*'}]});
  await send('Emulation.setDeviceMetricsOverride',{width:390,height:844,deviceScaleFactor:1,mobile:true});
  await send('Page.navigate',{url:'https://ui.test/paper-trader/monitor#evidence'});
  await eventually('document.querySelectorAll(".ie-card").length >= 2');
  await check('UI-01 four visible main destinations, three scopes',async()=>{
    if(baseline)return;
    const buttons=await evaluate(`[...document.querySelectorAll('[data-main-group]')].map(b=>({label:b.innerText,visible:b.checkVisibility(),left:b.getBoundingClientRect().left,right:b.getBoundingClientRect().right,width:b.getBoundingClientRect().width,height:b.getBoundingClientRect().height,minHeight:getComputedStyle(b).minHeight,padding:getComputedStyle(b).padding,fontSize:getComputedStyle(b).fontSize,lineHeight:getComputedStyle(b).lineHeight}))`);
    diagnostics.mainDestinations=buttons;
    assert.equal(buttons.length,4);assert.ok(buttons.every(b=>b.visible&&b.left>=0&&b.right<=390&&b.height>=44));
    assert.equal(await evaluate(`document.querySelectorAll('[data-today-scope]').length`),3);
    assert.equal(await inPage(()=>[...document.querySelectorAll('[data-today-scope], [data-evidence-scope]')].filter(b=>b.checkVisibility()).length),3);
    const status=await inPage(()=>{const s=document.querySelector('.ie-status');return {paragraphs:[...s.children].filter(n=>n.tagName==='P').length,text:s.innerText,height:s.getBoundingClientRect().height,firstCardTop:document.querySelector('.ie-card').getBoundingClientRect().top};});
    diagnostics.compactStatus=status;assert.equal(status.paragraphs,1,'Normal state has one summary; original clocks remain in details/cards');
  });
  for(const [width,height,label] of [[390,844,'mobile'],[1440,900,'desktop'],[320,844,'narrow']]) {
    await send('Emulation.setDeviceMetricsOverride',{width,height,deviceScaleFactor:1,mobile:width<700});
    for(const scope of ['recommendations','issues','gainers']) {
      await scopeTo(scope);await evaluate('window.scrollTo(0,0)');
      await check(`UI-03/04/05 ${label} ${scope}`,()=>geometry(`${label}-${scope}`,width));
      await capture(`${label}-${scope}-top.png`);
      await evaluate('document.querySelector(".ie-card").scrollIntoView()');await capture(`${label}-${scope}-card.png`);
    }
    for(const tab of ['overview','validation','org']) {
      await route(tab);await evaluate('window.scrollTo(0,0)');
      await check(`UI-03/04/05 ${label} ${tab}`,()=>geometry(`${label}-${tab}`,width));await capture(`${label}-${tab}.png`);
    }
  }
  await send('Emulation.setDeviceMetricsOverride',{width:390,height:844,deviceScaleFactor:1,mobile:true});
  await scopeTo('recommendations');
  await check('UI-02/11 exact facts and original times after one disclosure',async()=>{
    const r=fixture.snapshot.records.find(r=>r.scope==='recommendations');
    const primary=await evaluate('document.querySelector(".ie-card").innerText');
    assert.match(primary,/반대·약화 근거/);assert.match(primary,/재검토 조건/);
    await evaluate('document.querySelector(".ie-evidence-audit > summary").click()');
    assert.equal(await evaluate('document.querySelector(".ie-evidence-audit").open'),true);
    const text=await evaluate('document.querySelector(".ie-evidence-audit").innerText');
    for(const observation of r.technical_observations)assert.ok(text.includes(observation.period_and_basis));
    assert.ok(text.includes(r.analysis_generated_at));
    await evaluate('document.querySelector(".ie-provenance > summary").click()');
    assert.equal(await evaluate('document.querySelector(".ie-source").checkVisibility()'),true);
    for(const sid of r.source_ids)assert.ok((await evaluate('document.querySelector(".ie-provenance").innerText')).includes(fixture.snapshot.sources.find(s=>s.id===sid).title));
    await capture('mobile-expanded.png');
  });
  await check('UI-06 native keyboard disclosure preserves focus and hides closed descendants',async()=>{
    await scopeTo('recommendations');await send('Page.bringToFront');
    await evaluate(`(()=>{const s=document.querySelector('.ie-provenance > summary');s.focus();window.__summary=s;})()`);
    for(const type of ['keyDown','keyUp'])await send('Input.dispatchKeyEvent',{type,key:'Enter',code:'Enter',...(type==='keyDown'?{text:'\r'}:{}),windowsVirtualKeyCode:13});
    await eventually('window.__summary.parentElement.open');
    assert.equal(await evaluate('document.activeElement === window.__summary'),true);
    for(const type of ['keyDown','keyUp'])await send('Input.dispatchKeyEvent',{type,key:'Enter',code:'Enter',...(type==='keyDown'?{text:'\r'}:{}),windowsVirtualKeyCode:13});
    await eventually('!window.__summary.parentElement.open');
    assert.equal(await evaluate('document.querySelector(".ie-source").checkVisibility()'),false);
    for(const type of ['keyDown','keyUp'])await send('Input.dispatchKeyEvent',{type,key:'Tab',code:'Tab',windowsVirtualKeyCode:9});
    assert.equal(await evaluate('!!document.activeElement.closest(".ie-source")'),false);
    for(const type of ['keyDown','keyUp'])await send('Input.dispatchKeyEvent',{type,key:'Tab',code:'Tab',modifiers:8,windowsVirtualKeyCode:9});
    assert.equal(await evaluate('document.activeElement === window.__summary'),true);
    const outline=await evaluate('getComputedStyle(document.activeElement).outlineWidth');assert.notEqual(outline,'0px');
  });
  await check('UI-07 measured text/background contrast',async()=>{
    const ratios=await evaluate(`(()=>{const lum=c=>c.match(/[\\d.]+/g).slice(0,3).map(Number).map(v=>v/255).map(v=>v<=0.04045?v/12.92:((v+.055)/1.055)**2.4).reduce((n,v,i)=>n+v*[.2126,.7152,.0722][i],0);return ['.ie-title','.ie-kind','.ie-time','.ie-caution','.ie-interpretation p'].map(s=>{const e=document.querySelector(s);let p=e;while(p&&getComputedStyle(p).backgroundColor==='rgba(0, 0, 0, 0)')p=p.parentElement;const a=lum(getComputedStyle(e).color),b=lum(getComputedStyle(p).backgroundColor);return {selector:s,foreground:getComputedStyle(e).color,background:getComputedStyle(p).backgroundColor,ratio:(Math.max(a,b)+.05)/(Math.min(a,b)+.05)}})})()`);
    diagnostics.contrast=ratios;assert.ok(ratios.every(x=>x.ratio>=4.5));
  });
  if(!baseline) {
    await check('UI-11 related analysis return restores market and scope',async()=>{
      await resetScenario('related-return');
      await evaluate(`(()=>{const s=document.querySelector('[aria-label="분석 시장"]');s.value='KR';s.dispatchEvent(new Event('change'));})()`);
      await inPage(()=>{const input=document.querySelector('[aria-label="정확한 티커"]');input.value='005930.KS';input.dispatchEvent(new Event('change'));});
      const count=await evaluate('document.querySelectorAll(".ie-card").length');
      await evaluate(`[...document.querySelectorAll('.ie-card button')].find(b=>b.textContent.startsWith('연관 이슈')).click()`);
      await evaluate(`[...document.querySelectorAll('.ie-controls button')].find(b=>b.textContent==='이전 분석 목록으로 돌아가기').click()`);
      assert.equal(await inPage(selector=>document.querySelector(selector).value, '[aria-label="분석 시장"]'),'KR');
      assert.equal(await inPage(selector=>document.querySelector(selector).value, '[aria-label="정확한 티커"]'),'005930.KS');
      assert.equal(await inPage(()=>document.querySelector('[data-today-scope="recommendations"]').getAttribute('aria-pressed')),'true');
      assert.equal(await evaluate('document.querySelectorAll(".ie-card").length'),count);
      await evaluate(`(()=>{const s=document.querySelector('[aria-label="분석 시장"]');s.value='all';s.dispatchEvent(new Event('change'));})()`);
    });
    await check('UI-13 every original destination remains reachable',async()=>{
      const tabs=['overview','evidence','portfolio','funds','fund-inventory','validation','org','symbols','details'];
      for(const tab of tabs){await evaluate(`window.monitorNavigation.go(${JSON.stringify(tab)})`);assert.equal(await evaluate(`document.querySelector('[data-tab-panel="${tab}"]').checkVisibility()`),true);}
      const details=['fund-trades','validation-raw','strategy-raw','research-raw','org-raw','universe','disclosures','walkforward','backtests'];
      for(const d of details){await evaluate(`window.monitorNavigation.go('details',${JSON.stringify(d)})`);assert.equal(await evaluate(`document.querySelector('[data-detail-tab-panel="${d}"]').checkVisibility()`),true);}
    });
    await check('UI-08 empty performance is one message with optional metrics',async()=>{
      await resetScenario('empty-performance');
      emptyOutcomes=true;await evaluate(`switchMonitorTab('validation');ensureTabLoaded('validation',true)`);
      assert.equal(await evaluate('document.querySelector("#validation-observation-details").open'),false);
      assert.match(await evaluate('document.querySelector("#validation-daily-summary").innerText'),/0%를 뜻하지/);await capture('empty-performance.png');emptyOutcomes=false;
    });
    await check('UI-08 normal confirmed zero is explicit',async()=>{
      packet=structuredClone(fixture);packet.snapshot.records=packet.snapshot.records.filter(r=>r.scope!=='recommendations');
      delete packet.scope_snapshots;delete packet.scope_publications;
      packet.status.state='updated';packet.status.current_usable=true;packet.status.coverage.recommendations={state:'empty',current_usable:true,inputs:{}};
      await resetScenario('confirmed-zero',packet);
      assert.match(await evaluate('document.querySelector("#investment-evidence-content").innerText'),/조건을 충족한 추천 없음/);assert.equal(await evaluate('document.querySelectorAll(".ie-card").length'),0);await capture('confirmed-zero.png');
    });
  }
  await check('UI-09/10 failed latest preserves prior original analysis',async()=>{
    packet=structuredClone(fixture);packet.status.state='failed';packet.status.current_usable=false;
    await resetScenario('failed-retained',packet);assert.equal(await evaluate('document.querySelectorAll(".ie-card").length'),2);apiFailed=true;
    await evaluate('window.loadInvestmentEvidence(true)');assert.match(await evaluate('document.querySelector("#investment-evidence-content").innerText'),/조회 실패/);
    assert.equal(await evaluate('document.querySelectorAll(".ie-card").length'),2);await capture('failed-retained.png');apiFailed=false;
  });
  // 200% browser zoom equivalent: halve CSS viewport and double device scale.
  await resetScenario('zoom');
  await send('Emulation.setDeviceMetricsOverride',{width:360,height:450,deviceScaleFactor:2,mobile:false});
  await scopeTo('gainers');await check('UI-05 200 percent CSS viewport',()=>geometry('zoom-200',360));await capture('zoom-200.png');
  if (recoveryFixture) {
    await send('Emulation.setDeviceMetricsOverride',{width:390,height:844,deviceScaleFactor:1,mobile:true});
    await check('RECOVERY F03/F04 actual org renderer preserves approval populations and failed health',async()=>{
      await inPage(()=>window.monitorNavigation.go('org'));
      await eventually('document.querySelector("#org-axis-status").innerText.includes("원장 승인 대기 2")');
      assert.match(await inPage(()=>document.querySelector('#org-axis-status').innerText),/이번 검사 신규 승인 요구 0/);
      const health=await inPage(()=>document.querySelector('#org-domain-summary').innerText);
      assert.match(health,/검사 실패/);assert.match(health,/건강점수 58/);assert.match(health,/무결성 문제 6/);
      const headline=await inPage(()=>document.querySelector('#org-brief-headline').innerText);
      assert.match(headline,/필수 단계 검사 통과/);assert.match(headline,/무결성 실패/);assert.match(headline,/게시 보류/);
      assert.doesNotMatch(headline,/필수 보호 통과|\d{4}-\d\d-\d\dT/);assert.match(headline,/KST/);
      await inPage(()=>Array.from(document.querySelectorAll('#org-brief-headline details')).find(d=>d.querySelector('summary').innerText==='정확한 원래 시각').open=true);
      assert.ok((await inPage(()=>document.querySelector('#org-brief-headline').innerText)).includes(recoveryFixture.brief.state_model.last_attempt.completed_at));
      await inPage(()=>Array.from(document.querySelectorAll('#org-brief-headline details')).find(d=>d.querySelector('summary').innerText==='정확한 원래 시각').open=false);
      await capture('recovery-org.png');
    });
  }
  if (process.argv.includes('--articles')) {
    await send('Emulation.setDeviceMetricsOverride',{width:390,height:844,deviceScaleFactor:1,mobile:true});
    const articleRoot=path.join(project,'../artifacts/article-publication-review');
    const articleView=JSON.parse(await fs.readFile(path.join(articleRoot,'view.json'),'utf8'));
    await resetScenario('article-subset',articleView);await scopeTo('issues');
    await check('ARTICLE current subset and unverified price separation',async()=>{
      const visible=await inPage(()=>document.querySelector('#investment-evidence-content').innerText);
      assert.match(visible,/검증된 기사 기반 게시 1건 \/ 제외 2건/);
      assert.match(visible,/가격 반응 확인 필요/);assert.doesNotMatch(visible,/777\.77/);
      assert.equal(await inPage(()=>document.querySelectorAll('.ie-card').length),1);
      assert.ok((await inPage(()=>document.querySelector('#investment-evidence-content').textContent)).includes('777.77'));
      await geometry('article-subset',390);await capture('article-subset.png');
    });
    const expiredView=JSON.parse(await fs.readFile(path.join(articleRoot,'expired-view.json'),'utf8'));
    await resetScenario('article-expired',expiredView);await scopeTo('issues');
    await check('ARTICLE expired pointer is not a confirmed empty result',async()=>{
      assert.equal(await inPage(()=>document.querySelectorAll('.ie-card').length),0);
      const visible=await inPage(()=>document.querySelector('#investment-evidence-content').innerText);
      assert.match(visible,/기사 게시 보류/);assert.doesNotMatch(visible,/정상 분석 완료 · 0건/);
      await capture('article-expired.png');
    });
  }
  report={status:checks.some(c=>c.status==='fail')||errors.length?'failed':'passed',baseline,browser:version.product,checks,diagnostics,captures,
    source_root:root,fixture_manifest:JSON.parse(await fs.readFile(path.join(fixtureRoot,'manifest.json'),'utf8')),
    intercepted_requests:requests.length,requests,external_requests_sent:0,synthetic_only:true,monitor_exceptions:errors,
    limitation:'Synthetic CDP responses only. Real operating login, Python 3.12 and actual browser toolbar zoom remain operator validation.'};
} catch(e) {report={status:'not_verified',baseline,error:e.message,checks,diagnostics,captures,stderr:stderr.slice(0,2000)};}
finally {
  for(const p of pending.values())clearTimeout(p.timer);
  if (child.exitCode === null && child.signalCode === null && !child.stdio[3].destroyed) try{await send('Browser.close',{},null);}catch{}
  child.kill('SIGTERM');
  await new Promise(resolve=>{if(child.exitCode!==null||child.signalCode!==null)resolve();else{child.once('exit',resolve);setTimeout(()=>{child.kill('SIGKILL');resolve();},1500);}});
  await fs.rm(profile,{recursive:true,force:true});
}
await fs.writeFile(path.join(output,'browser-report.json'),JSON.stringify(report,null,2));
console.log(JSON.stringify(report,null,2));if(report.status!=='passed')process.exitCode=1;
