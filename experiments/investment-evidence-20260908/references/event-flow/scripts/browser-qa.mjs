import { spawn } from 'node:child_process';
import { promises as fs } from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';
import assert from 'node:assert/strict';
import { ROOT, atomicWrite } from '../src/store.mjs';
import { safeJson } from '../src/schema.mjs';
const qa=path.join(ROOT,'app/qa'),chrome=process.env.EVENT_FLOW_CHROME||'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
await fs.mkdir(qa,{recursive:true});
const profile=await fs.mkdtemp(path.join(ROOT,'app/.test-chrome-'));
const child=spawn(chrome,[
  '--headless=new','--remote-debugging-pipe','--no-first-run','--no-default-browser-check',
  '--disable-background-networking','--disable-component-update','--disable-sync','--disable-extensions',
  '--disable-breakpad','--disable-crash-reporter','--disable-features=MediaRouter,OptimizationHints',
  '--host-resolver-rules=MAP * ~NOTFOUND','--user-data-dir='+profile,'--crash-dumps-dir='+profile,'about:blank'
],{stdio:['ignore','ignore','pipe','pipe','pipe']});
let stderr='',buffer='',counter=0,session,failures=[];const pending=new Map(),errors=[],requests=[];
child.stderr.on('data',b=>{stderr+=(b.toString()).slice(0,4000);});
child.on('exit',(code,signal)=>{stderr+=' Chrome exited: '+code+' / '+signal;for(const p of pending.values()){clearTimeout(p.timer);p.reject(new Error(stderr));}pending.clear();});
child.on('error',e=>{for(const p of pending.values()) p.reject(e);pending.clear();});
child.stdio[4].on('data',b=>{
  buffer+=b.toString();
  let pos;while((pos=buffer.indexOf('\0'))>=0){
    const raw=buffer.slice(0,pos);buffer=buffer.slice(pos+1);if(!raw)continue;
    const msg=JSON.parse(raw);
    if(msg.id){const p=pending.get(msg.id);if(p){clearTimeout(p.timer);pending.delete(msg.id);msg.error?p.reject(new Error(JSON.stringify(msg.error))):p.resolve(msg.result);}}
    else if(msg.method==='Runtime.exceptionThrown') errors.push(msg.params.exceptionDetails.text);
    else if(msg.method==='Network.requestWillBeSent') requests.push(msg.params.request.url);
  }
});
function send(method,params={},sid=session){
  return new Promise((resolve,reject)=>{
    const id=++counter,timer=setTimeout(()=>{pending.delete(id);reject(new Error('CDP timeout '+method+' '+stderr.slice(0,1500)));},10000);
    pending.set(id,{resolve,reject,timer});child.stdio[3].write(JSON.stringify({id,method,params,...(sid?{sessionId:sid}:{})})+'\0');
  });
}
async function evaluate(expression){
  const r=await send('Runtime.evaluate',{expression,returnByValue:true,awaitPromise:true});
  if(r.exceptionDetails)throw new Error(JSON.stringify(r.exceptionDetails));return r.result.value;
}
async function load(file){
  await send('Page.navigate',{url:pathToFileURL(file).href});
  for(let i=0;i<50;i++){
    if(await evaluate("document.readyState==='complete' && !!document.querySelector('#app h1')"))return;
    await new Promise(r=>setTimeout(r,50));
  }throw new Error('page render timeout');
}
async function capture(name){
  const shot=await send('Page.captureScreenshot',{format:'png',captureBeyondViewport:false});
  await fs.writeFile(path.join(qa,name),Buffer.from(shot.data,'base64'));
}
const checks=[];
function checked(name,fn){return Promise.resolve().then(fn).then(()=>checks.push({name,status:'pass'})).catch(e=>{checks.push({name,status:'fail',error:e.message});failures.push(name);});}
const started=Date.now();
try{
  const version=await send('Browser.getVersion',{},null);
  const target=await send('Target.createTarget',{url:'about:blank'},null);
  session=(await send('Target.attachToTarget',{targetId:target.targetId,flatten:true},null)).sessionId;
  await send('Page.enable');await send('Runtime.enable');await send('Network.enable');
  await send('Network.emulateNetworkConditions',{offline:true,latency:0,downloadThroughput:0,uploadThroughput:0});
  await send('Emulation.setDeviceMetricsOverride',{width:390,height:844,deviceScaleFactor:1,mobile:true});
  const main=path.join(ROOT,'app/dist/index.html');await load(main);
  await checked('390px offline: selected storyline and useful event in first viewport',async()=>{
    const r=await evaluate("({title:document.querySelector('h1').textContent,cards:document.querySelectorAll('.event').length,width:document.documentElement.scrollWidth,first:document.querySelector('.event').getBoundingClientRect().top,summaryBottom:document.querySelector('.event>p').getBoundingClientRect().bottom,bodyFont:getComputedStyle(document.body).fontSize,labelFont:getComputedStyle(document.querySelector('label')).fontSize})");
    assert.match(r.title,/Stargate/);assert.equal(r.cards,3);assert.ok(r.width<=390);assert.ok(r.summaryBottom<844,JSON.stringify(r));assert.equal(r.bodyFont,'16px');assert.equal(r.labelFont,'14px');
  });
  await capture('mobile-390.png');
  await checked('keyboard opens connection evidence with real source and limitation',async()=>{
    await evaluate("document.querySelector('.edge summary').focus()");
    await send('Input.dispatchKeyEvent',{type:'keyDown',key:'Enter',code:'Enter',windowsVirtualKeyCode:13});await send('Input.dispatchKeyEvent',{type:'keyUp',key:'Enter',code:'Enter',windowsVirtualKeyCode:13});
    assert.equal(await evaluate("document.querySelector('.edge').open"),true);
    assert.match(await evaluate("document.querySelector('.edge').textContent"),/한계/);
    assert.equal(await evaluate("document.querySelector('.edge a[target]').href"),'https://openai.com/index/stargate-advances-with-partnership-with-oracle/');
  });
  await checked('local endpoint navigation reaches original event',async()=>{
    await evaluate("document.querySelector('.edge .endpoints a').click()");
    assert.equal(await evaluate('location.hash'),'#evt_stargate_launch');
  });
  await checked('background reading navigation and links work',async()=>{
    await evaluate("document.getElementById('nav-background').click()");
    assert.equal(await evaluate("document.querySelectorAll('.background ol>li').length"),3);
    assert.ok(await evaluate("!!document.querySelector('.background a[href^=\"https://\"]')"));
    assert.equal(await evaluate('document.activeElement.id'),'nav-background');
  });
  await checked('story switch preserves a two-branch flow without fabricated edge',async()=>{
    await evaluate("location.hash='';const s=document.getElementById('flow-select');s.value='flow_nvidia_us_manufacturing';s.dispatchEvent(new Event('change'))");
    assert.equal(await evaluate("document.querySelectorAll('.event').length"),3);
    assert.equal(await evaluate("document.querySelectorAll('.edge').length"),2);
    assert.ok(await evaluate("Array.from(document.querySelectorAll('.edge .endpoints a:first-child')).every(a=>a.hash==='#evt_nvidia_us_plan')"));
    assert.equal(await evaluate('document.activeElement.id'),'flow-select');
    assert.equal(await evaluate('document.documentElement.scrollWidth'),390);
  });
  await evaluate('window.scrollTo(0,0)');await capture('nvidia-mobile-390.png');
  await checked('missing market data displays unavailable without invented zeros',async()=>{
    const text=await evaluate("document.getElementById('market').textContent");assert.match(text,/제공 불가/);assert.ok(!/0%|0원/.test(text));
  });
  await checked('unchanged input and historical correction labels are visible on expand',async()=>{
    await evaluate("document.querySelector('.changes').open=true");
    assert.match(await evaluate("document.querySelector('.changes').textContent"),/추가 변경 없음/);
    assert.match(await evaluate("document.querySelector('.changes').textContent"),/과거 사건/);
  });
  await send('Emulation.setDeviceMetricsOverride',{width:1280,height:900,deviceScaleFactor:1,mobile:false});
  await load(main);
  await checked('desktop layout has no horizontal overflow',async()=>assert.ok(await evaluate('document.documentElement.scrollWidth<=1280')));
  await capture('desktop-1280.png');
  const html=await fs.readFile(main,'utf8'),base=JSON.parse(html.match(/id="dataset">([\s\S]*?)<\/script>/)[1]);
  async function variant(name,mutate){
    const data=structuredClone(base);mutate(data);
    const file=path.join(profile,name+'.html');
    await fs.writeFile(file,html.replace(/(id="dataset">)[\s\S]*?(<\/script>)/,(_m,a,b)=>a+safeJson(data)+b));await load(file);
  }
  await checked('empty feed renders empty state and no invented timeline',async()=>{
    await variant('empty',d=>{for(const k of ['flows','events','edges','sources'])d.envelope.current.packet[k]=[];});
    assert.match(await evaluate("document.getElementById('app').textContent"),/표시할 사건 흐름이 없습니다/);assert.equal(await evaluate("document.querySelectorAll('.event').length"),0);
  });
  await checked('invalid dataset fails closed in the actual browser',async()=>{
    await variant('invalid',d=>d.envelope.current.packet.sources[0].url='javascript:alert(1)');
    assert.match(await evaluate("document.getElementById('app').textContent"),/올바르지/);
    assert.equal(await evaluate("document.querySelectorAll('.event').length"),0);
  });
  await checked('failed update keeps last good events and clear failure notice',async()=>{
    await variant('failed',d=>d.attempt.status='failed');
    assert.equal(await evaluate("document.querySelectorAll('.event').length"),3);assert.match(await evaluate("document.querySelector('.notice').textContent"),/마지막 정상/);
  });
  await checked('stale review warns without claiming fresh monitoring',async()=>{
    await variant('stale',d=>{d.envelope.current.packet.review.reviewed_on='2026-08-06';for(const s of d.envelope.current.packet.sources)s.reviewed_on='2026-08-06';});
    assert.match(await evaluate("document.querySelector('.notice').textContent"),/7일 초과/);
  });
  await checked('unsafe source strings render as text and do not execute scripts',async()=>{
    const hostile='</script><script>globalThis.pwned=1</script><img src=x onerror=alert(1)>';
    await variant('unsafe',d=>d.envelope.current.packet.events.find(e=>e.id==='evt_stargate_launch').summary=hostile);
    assert.equal(await evaluate('globalThis.pwned===undefined'),true);assert.equal(await evaluate("document.querySelectorAll('#app img,#app script').length"),0);
    assert.ok((await evaluate("document.getElementById('app').textContent")).includes(hostile));
  });
  await checked('qualified synthetic interpretation and temporal UI use labels and distinct line styles',async()=>{
    await variant('relation-types',d=>{
      const r=d.envelope.current.packet.edges.find(e=>e.id==='edge_stargate_launch_oracle');
      Object.assign(r,{type:'attributed_interpretation',verified_relation:'attributed_account',attributed_to:'검증용 합성 주체',review_caveat:'합성 UI 테스트; 제품 자료에 포함하지 않음'});
      const s=d.envelope.current.packet.edges.find(e=>e.id==='edge_stargate_oracle_sites');
      Object.assign(s,{type:'co_occurrence',verified_relation:'time_only',review_caveat:'합성 UI 테스트',observation_window:{start:'2025-07-01',end:'2025-10-01'}});
    });
    const r=await evaluate("Array.from(document.querySelectorAll('.edge')).map(e=>({text:e.textContent,style:getComputedStyle(e).borderLeftStyle}))");
    assert.match(r[0].text,/귀속된 해석/);assert.match(r[0].text,/해석 주체: 검증용 합성 주체/);assert.equal(r[0].style,'dashed');
    assert.match(r[1].text,/동시 발생/);assert.equal(r[1].style,'dotted');
  });
  await checked('offline runtime has zero external requests and no JS exceptions',async()=>{
    assert.deepEqual(requests.filter(u=>/^https?:/.test(u)),[]);assert.deepEqual(errors,[]);
  });
  await atomicWrite(path.join(qa,'browser-report.json'),{status:failures.length?'failed':'passed',browser:version.product,started_at:new Date(started).toISOString(),elapsed_ms:Date.now()-started,checks,external_requests:requests.filter(u=>/^https?:/.test(u)),javascript_exceptions:errors});
  console.log(JSON.stringify({status:failures.length?'failed':'passed',checks:checks.length,failed:failures,elapsed_ms:Date.now()-started},null,2));
  if(failures.length)process.exitCode=1;
} catch(e) {
  await atomicWrite(path.join(qa,'browser-report.json'),{status:'not_verified',started_at:new Date(started).toISOString(),elapsed_ms:Date.now()-started,checks,error:e.message,browser_stderr:stderr.slice(0,2000),limitation:'격리 환경에서 Chrome 실행 실패. 실제 렌더링·390px 화면·키보드 브라우저 검증은 미확인.'});
  console.error(e);process.exitCode=1;
}
finally{
  for(const p of pending.values())clearTimeout(p.timer);
  if(child.exitCode===null && child.signalCode===null)try{await send('Browser.close',{},null);}catch{}
  child.kill('SIGTERM');
  await new Promise(resolve=>{if(child.exitCode!==null || child.signalCode!==null)resolve();else {child.once('exit',resolve);setTimeout(()=>{child.kill('SIGKILL');resolve();},2000);}});
  await fs.rm(profile,{recursive:true,force:true});
}
