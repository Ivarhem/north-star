// Dependency-free Chrome CDP QA. All HTTP requests are fulfilled from synthetic local fixtures.
import {spawn} from 'node:child_process';
import {promises as fs} from 'node:fs';
import path from 'node:path';
import assert from 'node:assert/strict';
import {fileURLToPath} from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const output = path.resolve(process.argv[2] || path.join(root, '../artifacts/browser'));
await fs.mkdir(output, {recursive:true});
const profile = await fs.mkdtemp(path.join(output, 'chrome-profile-'));
const fixture = JSON.parse(await fs.readFile(path.join(root, '../artifacts/smoke/view.json'), 'utf8'));
const recommendationFixture = JSON.parse(await fs.readFile(path.join(root, '../artifacts/smoke/recommendations_latest.json'), 'utf8'));
let packet = structuredClone(fixture), apiFailed = false;
const child = spawn(process.env.EVIDENCE_CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', [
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
  if (url.pathname.endsWith('/monitor')) { body=await fs.readFile(path.join(root,'static/monitor.html')); type='text/html'; }
  else if (url.pathname.includes('/static/') && /\.(css|js)$/.test(url.pathname)) {
    const name=path.basename(url.pathname); body=await fs.readFile(path.join(root,'static',name)); type=name.endsWith('.css')?'text/css':'text/javascript';
  } else if (url.pathname.endsWith('/api/investment-evidence')) { body=JSON.stringify(packet); if(apiFailed)code=503; }
  else if (/recommendations\/latest|recommendations_latest\.json/.test(url.pathname)) body=JSON.stringify(recommendationFixture);
  else body=JSON.stringify({items:[],status:'not_run',summary:{},fixture_notice:'synthetic absent upstream'});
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
async function check(name, action) { try {await action(); checks.push({name,status:'pass'});} catch(e){checks.push({name,status:'fail',error:e.message});} }
async function settleRender() {await evaluate('new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)))');}
async function eventually(expression) {
  for(let i=0;i<40;i++) {await settleRender();if(await evaluate(expression))return;await new Promise(r=>setTimeout(r,50));}
  assert.fail('Timed out waiting for browser condition: '+expression);
}
async function screenshot(name) { const shot=await send('Page.captureScreenshot',{format:'png',captureBeyondViewport:false});await fs.writeFile(path.join(output,name),Buffer.from(shot.data,'base64')); }
let report;
try {
  const version=await send('Browser.getVersion',{},null);
  const target=await send('Target.createTarget',{url:'about:blank'},null);
  session=(await send('Target.attachToTarget',{targetId:target.targetId,flatten:true},null)).sessionId;
  await send('Page.enable'); await send('Runtime.enable'); await send('Fetch.enable',{patterns:[{urlPattern:'*'}]});
  await send('Emulation.setDeviceMetricsOverride',{width:390,height:844,deviceScaleFactor:1,mobile:true});
  await send('Page.navigate',{url:'https://evidence.test/paper-trader/monitor#evidence'});
  for(let i=0;i<80;i++){if(await evaluate('!!document.querySelector(".ie-card")'))break;await new Promise(r=>setTimeout(r,100));}
  await evaluate(`document.querySelector('h1').textContent='합성 fixture 검증 · 실제 시장 자료 아님'`);
  await check('390px real monitor renders shared recommendation evidence',async()=>{
    assert.equal(await evaluate('document.querySelectorAll(".ie-card").length'),1);
    assert.match(await evaluate('document.querySelector(".ie-card").textContent'),/MFI: 84/);
    assert.equal(await evaluate('document.querySelector("[data-tab-panel=evidence]").classList.contains("active")'),true);
    assert.ok(await evaluate('document.documentElement.scrollWidth <= 390'));
  });
  await check('collapsed mobile card contrast, compact observations and interpretation are rendered',async()=>{
    const rendered=await evaluate(`(()=>{
      const card=document.querySelector('.ie-card'),title=card.querySelector('.ie-title'),interpretation=card.querySelector('.ie-interpretation');
      const luminance=color=>color.match(/[\\d.]+/g).slice(0,3).map(Number).map(v=>v/255).map(v=>v<=0.04045?v/12.92:((v+0.055)/1.055)**2.4).reduce((n,v,i)=>n+v*[0.2126,0.7152,0.0722][i],0);
      const fg=getComputedStyle(title).color,bg=getComputedStyle(card).backgroundColor;
      return {text:card.innerText,fg,bg,contrast:(luminance(fg)+0.05)/(luminance(bg)+0.05),interpretationOffset:interpretation.getBoundingClientRect().top-card.getBoundingClientRect().top};
    })()`);
    diagnostics.mobile=rendered;
    assert.ok(rendered.contrast>=4.5);assert.match(rendered.text,/005930.KS/);
    assert.match(rendered.text,/MFI: 84/);assert.match(rendered.text,/CMF: -0.15/);
    assert.match(rendered.text,/뉴스 방향.*상충/);assert.match(rendered.text,/재검토 조건/);
    assert.match(rendered.text,/추천 시각 2026.09.08 10:00 KST/);
    assert.doesNotMatch(rendered.text,/recommendation_agent|technical_risk_context|trade_eligible|typical-price|Wilder|단순 TR|\d{4}-\d{2}-\d{2}T/);
    assert.ok(rendered.interpretationOffset<500,'Interpretation must appear within the first 500px of this card');
  });
  await screenshot('mobile-status-390.png');
  await evaluate('document.querySelector(".ie-card").scrollIntoView()'); await screenshot('mobile-analysis-390.png');
  await check('issue navigation and gainer relation in actual browser',async()=>{
    await evaluate(`[...document.querySelectorAll('.ie-card button')].find(b=>b.textContent.startsWith('연관 이슈')).click()`);
    assert.match(await evaluate('document.querySelector(".ie-card").textContent'),/중요도 91/);
    await evaluate(`[...document.querySelectorAll('.ie-card button')].find(b=>b.textContent.startsWith('급등 관측')).click()`);
    assert.match(await evaluate('document.querySelector(".ie-card").textContent'),/상승 원인은 미확인/);
    assert.ok(await evaluate('document.documentElement.scrollWidth <= 390'));
  });
  await evaluate('document.querySelector(".ie-card").scrollIntoView()');await screenshot('mobile-gainer-390.png');
  await check('exact ticker filter excludes substring',async()=>{
    await evaluate(`window.openInvestmentEvidence('005930');`);
    assert.equal(await evaluate('document.querySelectorAll(".ie-card").length'),0);
    await evaluate(`window.openInvestmentEvidence('005930.KS');`);
    assert.equal(await evaluate('document.querySelectorAll(".ie-card").length'),1);
  });
  await check('real Enter opens the same focused connected source details and visible provenance',async()=>{
    await send('Page.bringToFront');
    diagnostics.keyboardBefore=await evaluate(`(()=>{
      const details=document.querySelector('.ie-card > .ie-provenance'),summary=details.querySelector(':scope > summary');
      window.__evidenceKeyboard={details,summary,enters:0,toggles:0};
      summary.addEventListener('keydown',e=>{if(e.key==='Enter'&&e.isTrusted)window.__evidenceKeyboard.enters++;});
      details.addEventListener('toggle',()=>window.__evidenceKeyboard.toggles++);
      summary.scrollIntoView({block:'center'});summary.focus();
      return {connected:summary.isConnected&&details.isConnected,same:summary.parentElement===details,focused:document.activeElement===summary,documentFocused:document.hasFocus(),open:details.open,label:summary.innerText};
    })()`);
    assert.equal(diagnostics.keyboardBefore.connected,true);assert.equal(diagnostics.keyboardBefore.same,true);
    assert.equal(diagnostics.keyboardBefore.focused,true);assert.equal(diagnostics.keyboardBefore.documentFocused,true);
    assert.equal(diagnostics.keyboardBefore.open,false);
    await send('Input.dispatchKeyEvent',{type:'keyDown',key:'Enter',code:'Enter',text:'\r',windowsVirtualKeyCode:13});
    await send('Input.dispatchKeyEvent',{type:'keyUp',key:'Enter',code:'Enter',windowsVirtualKeyCode:13});
    try {await eventually('window.__evidenceKeyboard.details.open && window.__evidenceKeyboard.toggles>0');}
    finally {
      diagnostics.keyboardAfter=await evaluate(`(()=>{
        const k=window.__evidenceKeyboard,source=k.details.querySelector('.ie-source');
        return {connected:k.details.isConnected&&k.summary.isConnected,same:k.summary.parentElement===k.details&&document.querySelector('.ie-card > .ie-provenance')===k.details,focused:document.activeElement===k.summary,open:k.details.open,enters:k.enters,toggles:k.toggles,visible:!!source&&source.checkVisibility()&&source.getBoundingClientRect().height>0,text:source?.innerText};
      })()`);
    }
    assert.equal(diagnostics.keyboardAfter.connected,true);assert.equal(diagnostics.keyboardAfter.same,true);
    assert.equal(diagnostics.keyboardAfter.focused,true);assert.equal(diagnostics.keyboardAfter.enters,1);
    assert.equal(diagnostics.keyboardAfter.open,true);assert.equal(diagnostics.keyboardAfter.visible,true);
    await screenshot('mobile-expanded-provenance-390.png');
  });
  await check('expanded visible provenance separates later news from recommendation-time evidence',async()=>{
    assert.equal(await evaluate('window.__evidenceKeyboard.details.open'),true);
    assert.equal(await evaluate('window.__evidenceKeyboard.details.querySelector(".ie-source").checkVisibility()'),true);
    assert.match(await evaluate('window.__evidenceKeyboard.details.innerText'),/사후 맥락/);
    assert.match(await evaluate('document.querySelector(".ie-card").innerText'),/추천 시각 2026.09.08 10:00 KST/);
  });
  await check('native evidence disclosure exposes full calculation provenance and exact precision',async()=>{
    await evaluate('document.querySelector(".ie-card > .ie-evidence-audit > summary").click()');await settleRender();
    assert.equal(await evaluate('document.querySelector(".ie-card > .ie-evidence-audit").open'),true);
    const text=await evaluate('document.querySelector(".ie-card > .ie-evidence-audit").innerText');
    for(const t of fixture.snapshot.records.find(r=>r.scope==='recommendations').technical_observations)assert.ok(text.includes(t.period_and_basis));
    assert.match(text,/recommendation_agent.technical_risk_context/);assert.match(text,/2026-09-08T01:00:00\+00:00/);
    await evaluate('document.querySelector(".ie-raw-audit > summary").click()');await settleRender();
    assert.equal(await evaluate('document.querySelector(".ie-raw-audit pre").checkVisibility()'),true);
    assert.deepEqual(await evaluate('JSON.parse(document.querySelector(".ie-raw-audit pre").innerText).record'),fixture.snapshot.records.find(r=>r.scope==='recommendations'));
  });
  await check('hostile source text and URL cannot execute',async()=>{
    packet=structuredClone(fixture);packet.snapshot.sources[0].title='<img src=x onerror="window.pwned=1">';packet.snapshot.sources[0].url='javascript:window.pwned=1';
    await evaluate('window.loadInvestmentEvidence(true)');
    assert.equal(await evaluate('window.pwned === undefined'),true);
    assert.equal(await evaluate('document.querySelectorAll("#investment-evidence-content img, #investment-evidence-content a[href^=javascript]").length'),0);
    assert.match(await evaluate('document.querySelector(".ie-source").textContent'),/onerror/);
  });
  await check('HTTP failure preserves loaded cards with explicit error',async()=>{
    apiFailed=true;await evaluate('window.loadInvestmentEvidence(true)');
    assert.equal(await evaluate('document.querySelectorAll(".ie-card").length'),1);
    assert.match(await evaluate('document.querySelector("#investment-evidence-content [role=alert]").textContent'),/조회 실패/);
    apiFailed=false;
  });
  await check('failed stage shows last complete analysis distinctly',async()=>{
    packet=structuredClone(fixture);packet.status.state='failed';await evaluate('window.loadInvestmentEvidence(true)');
    assert.match(await evaluate('document.querySelector(".ie-status").textContent'),/최근 분석 실패/);
    assert.equal(await evaluate('document.querySelectorAll(".ie-card").length'),1);
  });
  await check('collapsed research-only exclusion and stale last-good stay visible on mobile',async()=>{
    packet=structuredClone(fixture);packet.status.state='partial';packet.status.processing_state='checked_no_change';packet.status.current_usable=false;
    packet.status.last_successful_at='2026-09-07T12:00:00Z';
    Object.assign(packet.snapshot.records.find(r=>r.scope==='recommendations'),{record_kind:'research_watch',recommended_at:null,candidate_observed_at:'2026-09-08',gate_reasons:['validation_pending · 검증 자료 부족']});
    await evaluate('window.loadInvestmentEvidence(true)');await settleRender();
    const text=await evaluate('document.querySelector(".ie-card").innerText');
    assert.match(text,/연구 관찰 전용 · 승인 추천 아님/);assert.match(text,/차단\/제외: 검증 자료 부족/);
    assert.match(text,/후보 관측 2026.09.08 \(날짜만 · 시각 미확인\)/);assert.doesNotMatch(text,/validation_pending|추천 시각/);
    const status=await evaluate('document.querySelector(".ie-status").innerText');
    assert.match(status,/부분·과거·시점 미확인 자료/);assert.match(status,/마지막 유효 성공 2026.09.07 21:00 KST/);
    await evaluate('document.querySelector(".ie-card").scrollIntoView()');await screenshot('mobile-research-only-390.png');
  });
  packet=structuredClone(fixture);await evaluate('window.loadInvestmentEvidence(true)');
  await send('Emulation.setDeviceMetricsOverride',{width:1280,height:900,deviceScaleFactor:1,mobile:false});
  await evaluate('window.scrollTo(0,0)');await screenshot('desktop-1280.png');
  await check('desktop and other original tabs preserved',async()=>{
    assert.ok(await evaluate('document.documentElement.scrollWidth<=1280'));
    assert.equal(await evaluate('document.querySelectorAll(".monitor-tab").length'),9);
    await evaluate(`document.querySelector('[data-tab=overview]').click()`);
    assert.equal(await evaluate(`document.querySelector('[data-tab-panel=overview]').classList.contains('active')`),true);
  });
  report={status:checks.some(c=>c.status==='fail')?'failed':'passed',browser:version.product,checks,intercepted_requests:requests.length,
    external_requests_sent:0,synthetic_only:true,diagnostics,monitor_exceptions:errors,limitation:'HTTP/API responses intercepted fixtures; Ubuntu FastAPI/proxy/auth remains operator validation.'};
} catch(e) {report={status:'not_verified',error:e.message,checks,diagnostics,stderr:stderr.slice(0,1000)};}
finally {
  for(const p of pending.values())clearTimeout(p.timer);
  if (child.exitCode === null && child.signalCode === null && !child.stdio[3].destroyed) try{await send('Browser.close',{},null);}catch{}
  child.kill('SIGTERM');
  await new Promise(resolve=>{if(child.exitCode!==null||child.signalCode!==null)resolve();else{child.once('exit',resolve);setTimeout(()=>{child.kill('SIGKILL');resolve();},1500);}});
  await fs.rm(profile,{recursive:true,force:true});
}
await fs.writeFile(path.join(output,'browser-report.json'),JSON.stringify(report,null,2));
console.log(JSON.stringify(report,null,2));if(report.status!=='passed')process.exitCode=1;
