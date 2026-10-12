// Operator-only geometry of freshly exported actual renderer HTML. No install/bypass.
import {spawn} from 'node:child_process';import fs from 'node:fs/promises';import path from 'node:path';import assert from 'node:assert/strict';
if(!process.env.EVIDENCE_CHROME||!process.env.PT_PAPER_REPEAT_FIXTURE||!process.argv[2])throw Error('Existing permitted EVIDENCE_CHROME, fresh PT_PAPER_REPEAT_FIXTURE and output path required');
const out=path.resolve(process.argv[2]);await fs.mkdir(out,{recursive:true});const profile=await fs.mkdtemp(path.join(out,'profile-'));
const child=spawn(process.env.EVIDENCE_CHROME,['--headless=new','--remote-debugging-pipe','--no-first-run','--no-default-browser-check','--disable-background-networking','--disable-component-update','--disable-sync','--disable-extensions','--disable-breakpad','--disable-crash-reporter','--disable-features=MediaRouter,OptimizationHints','--host-resolver-rules=MAP * ~NOTFOUND','--user-data-dir='+profile,'about:blank'],{stdio:['ignore','ignore','pipe','pipe','pipe']});
let next=0,buffer='',session,stderr='';const pending=new Map(),checks=[],geometry=[];
function rejectAll(e){for(const x of pending.values()){clearTimeout(x.timer);x.reject(e);}pending.clear();}
child.on('error',rejectAll);child.stdio[3].on('error',rejectAll);child.stderr.on('data',b=>stderr+=b.toString());child.on('exit',(c,s)=>rejectAll(Error(`Browser exit ${c}/${s}`)));
function send(method,params={},sid=session){return new Promise((resolve,reject)=>{const id=++next,timer=setTimeout(()=>{pending.delete(id);reject(Error('CDP timeout '+method));},10000);pending.set(id,{resolve,reject,timer});child.stdio[3].write(JSON.stringify({id,method,params,...(sid?{sessionId:sid}:{})})+'\0');});}
child.stdio[4].on('data',b=>{buffer+=b.toString();let i;while((i=buffer.indexOf('\0'))>=0){const raw=buffer.slice(0,i);buffer=buffer.slice(i+1);if(!raw)continue;const msg=JSON.parse(raw),p=pending.get(msg.id);if(p){pending.delete(msg.id);clearTimeout(p.timer);msg.error?p.reject(Error(JSON.stringify(msg.error))):p.resolve(msg.result);}}});
async function page(fn,...args){const r=await send('Runtime.evaluate',{expression:`(${fn.toString()})(${args.map(a=>JSON.stringify(a)).join(',')})`,returnByValue:true,awaitPromise:true});if(r.exceptionDetails)throw Error(JSON.stringify(r.exceptionDetails));return r.result.value;}
async function check(name,fn){try{await fn();checks.push({name,status:'passed'});}catch(e){checks.push({name,status:'failed',reason:e.message});}}
try{
 const target=await send('Target.createTarget',{url:'about:blank'},null);session=(await send('Target.attachToTarget',{targetId:target.targetId,flatten:true},null)).sessionId;
 await send('Page.enable');await send('Network.enable');await send('Network.setBlockedURLs',{urls:['http://*','https://*']});
 const frame=(await send('Page.getFrameTree')).frameTree.frame.id;
 for(const [width,height,scale] of [[1440,900,1],[390,844,1],[640,400,2]]){
  await send('Emulation.setDeviceMetricsOverride',{width,height,deviceScaleFactor:scale,mobile:width===390});
  for(const name of ['full','waiting','blocked','interrupted']){
   await check(`${width}-${name}`,async()=>{
    const html=await fs.readFile(path.join(process.env.PT_PAPER_REPEAT_FIXTURE,name+'.html'),'utf8');await send('Page.setDocumentContent',{frameId:frame,html});
    await page(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r))));
    const g=await page(()=>{const visible=e=>e.checkVisibility()&&e.getBoundingClientRect().width>0;return {width:innerWidth,scrollWidth:document.documentElement.scrollWidth,heading:document.querySelector('#screen h1')?.innerText,small:[...document.querySelectorAll('p,li,dt,dd,summary,span,a')].filter(e=>visible(e)&&e.textContent.trim()&&parseFloat(getComputedStyle(e).fontSize)<13).length,targets:[...document.querySelectorAll('summary')].filter(visible).map(e=>e.getBoundingClientRect().height)};});geometry.push({name,width,...g});
    assert.equal(g.heading,'모의운용 성과');assert.ok(g.scrollWidth<=width+1,JSON.stringify(g));assert.equal(g.small,0);assert.ok(g.targets.every(h=>h>=44));
    assert.ok(await page(()=>{const s=document.querySelector('[data-paper-repeat] summary');s.focus();return document.activeElement===s;}));
    await send('Input.dispatchKeyEvent',{type:'keyDown',key:'Enter',code:'Enter',windowsVirtualKeyCode:13});await send('Input.dispatchKeyEvent',{type:'keyUp',key:'Enter',code:'Enter',windowsVirtualKeyCode:13});
    assert.ok(await page(()=>document.querySelector('[data-paper-repeat] details').open));
    assert.ok(await page(()=>document.documentElement.scrollWidth<=innerWidth+1));
    const shot=await send('Page.captureScreenshot',{format:'png',captureBeyondViewport:false});await fs.writeFile(path.join(out,`${width}-${name}.png`),Buffer.from(shot.data,'base64'));
   });
  }
 }
}catch(e){checks.push({name:'browser_environment',status:'blocked',reason:e.message});}
finally{
 try{await send('Browser.close',{},null);}catch{}if(child.exitCode===null)child.kill();
 const report={status:checks.length&&checks.every(x=>x.status==='passed')?'passed':'not_passed',checks,geometry,stderr,synthetic_only:true,production_verified:false,note:'Actual exported renderer HTML; HTTP/API separately tested. 640px at scale2 is a zoom proxy; native200% and visual overlap review remain operator checks.'};
 await fs.writeFile(path.join(out,'browser-report.json'),JSON.stringify(report,null,2));process.exitCode=report.status==='passed'?0:1;
}
