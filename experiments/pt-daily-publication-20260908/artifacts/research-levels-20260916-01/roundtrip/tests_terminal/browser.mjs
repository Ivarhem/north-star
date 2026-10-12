// Operator-only actual Chrome harness. Offline interception; no install or sandbox bypass.
import {spawn} from 'node:child_process';
import fs from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import assert from 'node:assert/strict';
const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'..');
if(!process.env.EVIDENCE_CHROME)throw Error('Set EVIDENCE_CHROME to an already permitted browser; do not install or bypass sandbox');
if(!process.env.PT_TERMINAL_FIXTURE)throw Error('Set PT_TERMINAL_FIXTURE to newly generated fixture');
const fixture=JSON.parse(await fs.readFile(path.join(process.env.PT_TERMINAL_FIXTURE,'fixture.json'),'utf8'));
const autonomy=process.env.PT_AUTONOMY_FIXTURE?JSON.parse(await fs.readFile(path.join(process.env.PT_AUTONOMY_FIXTURE,'autonomy.json'),'utf8')):null;
const news=process.env.PT_NEWS_FIXTURE?JSON.parse(await fs.readFile(path.join(process.env.PT_NEWS_FIXTURE,'news.json'),'utf8')):null;
const priceRecovery=process.argv.includes('--price-recovery');
const visibility=process.argv.includes('--visibility');
const kisOnly=process.argv.includes('--kis-only');
const universeOnly=process.argv.includes('--universe-only');
if(universeOnly&&(!fixture.synthetic||!fixture.current||!fixture.details))throw Error('Generate universe fixture first');
if(kisOnly&&(!fixture.synthetic||!fixture.current||!fixture.details))throw Error('Generate build_kis_fixture first');
const researchPlan=visibility||process.argv.includes('--research-plan');
if(visibility&&!fixture.visibility_scenarios)throw Error('Regenerate visibility fixture');
if(researchPlan&&!fixture.research_scenarios)throw Error('Generate research plan fixture first');
if(priceRecovery&&!fixture.price_recovery)throw Error('Generate price recovery fixture first');
const recommendationsOnly=researchPlan||priceRecovery||process.argv.includes('--recommendations-only');
if(recommendationsOnly&&!fixture.ui_scenarios)throw Error('Generate UI recommendations fixture first');
const newsOnly=process.argv.includes('--news-only');
if(newsOnly&&!news)throw Error('PT_NEWS_FIXTURE required for news-only checks');
const autonomyOnly=process.argv.includes('--autonomy-only');
if(autonomyOnly&&!autonomy)throw Error('PT_AUTONOMY_FIXTURE required for autonomy-only checks');
let performancePacket=fixture.performance;
const output=path.resolve(process.argv[2]);await fs.mkdir(output,{recursive:true});
const profile=await fs.mkdtemp(path.join(output,'profile-'));
const child=spawn(process.env.EVIDENCE_CHROME,['--headless=new','--remote-debugging-pipe','--no-first-run','--no-default-browser-check','--disable-background-networking','--disable-component-update','--disable-sync','--disable-extensions','--disable-breakpad','--disable-crash-reporter','--disable-features=MediaRouter,OptimizationHints','--host-resolver-rules=MAP * ~NOTFOUND','--user-data-dir='+profile,'about:blank'],{stdio:['ignore','ignore','pipe','pipe','pipe']});
let counter=0,buffer='',session,stderr='',packet=(kisOnly||universeOnly)?fixture.current:fixture.overview,apiFailure=false;
const pending=new Map(),checks=[],errors=[],requests=[],geometry=[];
function rejectAll(e){for(const p of pending.values()){clearTimeout(p.timer);p.reject(e);}pending.clear();}
child.on('error',rejectAll);child.stdio[3].on('error',rejectAll);child.stderr.on('data',b=>stderr+=b.toString());child.on('exit',(c,s)=>rejectAll(Error(`Browser exited ${c}/${s}: ${stderr.slice(-600)}`)));
function send(method,params={},sid=session){return new Promise((resolve,reject)=>{const id=++counter,timer=setTimeout(()=>{pending.delete(id);reject(Error('CDP timeout '+method));},10000);pending.set(id,{resolve,reject,timer});child.stdio[3].write(JSON.stringify({id,method,params,...(sid?{sessionId:sid}:{})})+'\0');});}
async function fulfill(p){const u=new URL(p.request.url);requests.push({method:p.request.method,path:u.pathname});let body,type='application/json',code=200;
  if(p.request.method!=='GET'){code=403;body='Offline harness refuses mutation';errors.push('Unexpected mutation');}
  else if(u.pathname.endsWith('/paper-trader/')){type='text/html';body=await fs.readFile(path.join(root,'terminal/assets/index.html'));}
  else if(u.pathname.includes('/assets/')){const name=path.basename(u.pathname);if(!['tokens.css','app.js','components.js','views.js','paper-simulation.js','paper-repeat.js','universe.js'].includes(name))throw Error('Unknown asset');type=name.endsWith('.css')?'text/css':'text/javascript';body=await fs.readFile(path.join(root,'terminal/assets',name));}
  else if(u.pathname.endsWith('/api/overview')){body=JSON.stringify(packet);if(apiFailure)code=503;}
  else if(u.pathname.includes('/api/evidence/')){const id=decodeURIComponent(u.pathname.split('/').pop());const r=((kisOnly||universeOnly)?fixture.details.find(r=>r.record_id===id):null)||(packet===news?.overview?news.evidence[id]:packet===news?.ambiguous_overview?news.ambiguous_evidence[id]:null)||(id===autonomy?.detail.record_id?autonomy.detail:null)||(id===fixture.event_detail?.record_id?fixture.event_detail:null)||(packet===fixture.expired?fixture.expired_evidence:packet===fixture.overview?fixture.evidence:{})[id]||Object.values(packet.scopes).flatMap(g=>g.records).find(r=>r.record_id===id);body=JSON.stringify(r||{error:'not_found'});if(!r)code=404;}
  else if(u.pathname.includes('/api/history/'))body=JSON.stringify(u.searchParams.has('cursor')?fixture.history_next:fixture.history_page);
  else if(u.pathname.endsWith('/api/performance'))body=JSON.stringify(performancePacket);
  else if(u.pathname.endsWith('/api/operations'))body=JSON.stringify(fixture.operations);
  else{code=404;body='{}';}
  await send('Fetch.fulfillRequest',{requestId:p.requestId,responseCode:code,responseHeaders:[{name:'Content-Type',value:type}],body:Buffer.from(body).toString('base64')});}
child.stdio[4].on('data',b=>{buffer+=b.toString();let i;while((i=buffer.indexOf('\0'))>=0){const raw=buffer.slice(0,i);buffer=buffer.slice(i+1);if(!raw)continue;const msg=JSON.parse(raw);if(msg.id){const p=pending.get(msg.id);if(p){clearTimeout(p.timer);pending.delete(msg.id);msg.error?p.reject(Error(JSON.stringify(msg.error))):p.resolve(msg.result);}}else if(msg.method==='Fetch.requestPaused')fulfill(msg.params).catch(e=>errors.push(e.message));else if(msg.method==='Runtime.exceptionThrown')errors.push(msg.params.exceptionDetails);}});
async function page(fn,...args){const r=await send('Runtime.evaluate',{expression:`(${fn.toString()})(${args.map(a=>JSON.stringify(a)).join(',')})`,awaitPromise:true,returnByValue:true});if(r.exceptionDetails)throw Error(JSON.stringify(r.exceptionDetails));return r.result.value;}
async function wait(fn,...args){for(let n=0;n<80;n++){if(await page(fn,...args))return;await new Promise(r=>setTimeout(r,50));}throw Error('Render did not complete');}
async function waitForCardCount(expected){await wait(count=>document.querySelector('#screen')?.getAttribute('aria-busy')==='false'&&document.querySelectorAll('.card').length===count,expected);}
async function check(name,fn){try{await fn();checks.push({name,status:'pass'});}catch(e){checks.push({name,status:'fail',error:e.message});}}
let sequence=0;
async function navigate(hash='overview'){await send('Page.navigate',{url:'https://terminal.test/paper-trader/?scenario='+(++sequence)+'#'+hash});await wait(()=>document.querySelector('#screen')?.getAttribute('aria-busy')==='false');await page(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r))));}
async function measure(name){const g=await page(()=>{const visible=e=>e.checkVisibility()&&e.getBoundingClientRect().width>0;return {width:innerWidth,scrollWidth:document.documentElement.scrollWidth,small:[...document.querySelectorAll('p,li,span,small,dd,dt,button,a')].filter(e=>visible(e)&&e.innerText.trim()&&parseFloat(getComputedStyle(e).fontSize)<13).map(e=>e.innerText.slice(0,70)),targets:[...document.querySelectorAll('nav a,button,input,select,.action-link,.back')].filter(visible).map(e=>({text:e.innerText,height:e.getBoundingClientRect().height})),heading:document.querySelector('#screen h1')?.innerText};});geometry.push({name,...g});assert.ok(g.scrollWidth<=g.width+1,JSON.stringify(g));assert.equal(g.small.length,0,JSON.stringify(g.small));assert.ok(g.targets.every(t=>t.height>=44),JSON.stringify(g.targets));}
async function capture(name){const p=await send('Page.captureScreenshot',{format:'png',captureBeyondViewport:false});await fs.writeFile(path.join(output,name+'.png'),Buffer.from(p.data,'base64'));}
async function archiveFlow(){await navigate('performance');await page(()=>document.querySelector('a[href^="#history/"]').click());await wait(()=>document.body.innerText.includes('다음 이력'));assert.ok(await page(()=>document.body.innerText.includes('1,234,567')&&document.body.innerText.includes('매수')));await measure('archive-first-page');const gap=await page(()=>{const a=[...document.querySelectorAll('#screen .toolbar a')].map(e=>e.getBoundingClientRect());return a.length===2?(a[1].top>=a[0].bottom?a[1].top-a[0].bottom:a[1].left-a[0].right):-1;});assert.ok(gap>=8,'archive link gap '+gap);await capture('archive-first-page-'+await page(()=>innerWidth));await page(()=>[...document.querySelectorAll('a')].find(a=>a.innerText.includes('다음 이력')).click());await wait(()=>document.body.innerText.includes('합성기업C'));assert.ok(await page(()=>!document.body.innerText.includes('합성기업A')));await page(()=>[...document.querySelectorAll('a')].find(a=>a.innerText.includes('성과·보관본')).click());await wait(()=>document.querySelector('#screen h1')?.innerText==='모의운용 성과');assert.equal(await page(()=>location.hash),'#performance');assert.ok(requests.filter(r=>r.path.includes('/api/')).at(-1).path.endsWith('/api/performance'));}

try{
 const target=await send('Target.createTarget',{url:'about:blank'},null);session=(await send('Target.attachToTarget',{targetId:target.targetId,flatten:true},null)).sessionId;
 await send('Page.enable');await send('Runtime.enable');await send('Fetch.enable',{patterns:[{urlPattern:'*'}]});
 if(!autonomyOnly&&!newsOnly&&!recommendationsOnly&&!kisOnly&&!universeOnly){
 for(const [width,height] of [[1280,800],[1440,900],[1920,1080],[390,844]]){
  await send('Emulation.setDeviceMetricsOverride',{width,height,deviceScaleFactor:1,mobile:width===390});packet=fixture.overview;apiFailure=false;
  for(const route of ['overview','evidence','performance','operations'])await check(`${width}-${route}`,async()=>{await navigate(route);await measure(`${width}-${route}`);await capture(`${width}-${route}`);});
  await check(`${width}-detail`,async()=>{await navigate('evidence/'+fixture.overview.scopes.issues.records[0].record_id);await measure(`${width}-detail`);await capture(`${width}-detail`);});
 }
 await check('200-percent-zoom-layout',async()=>{await send('Emulation.setDeviceMetricsOverride',{width:640,height:400,deviceScaleFactor:2,mobile:false});await navigate();await measure('1280-at-200-percent-css-viewport');await capture('zoom-200');});
 await check('keyboard-focus-and-navigation',async()=>{await navigate();await send('Input.dispatchKeyEvent',{type:'keyDown',key:'Tab',code:'Tab',windowsVirtualKeyCode:9});await send('Input.dispatchKeyEvent',{type:'keyUp',key:'Tab',code:'Tab',windowsVirtualKeyCode:9});const focus=await page(()=>({tag:document.activeElement.tagName,outline:getComputedStyle(document.activeElement).outlineStyle}));assert.notEqual(focus.tag,'BODY');assert.notEqual(focus.outline,'none');});
 await check('filter-detail-return',async()=>{await navigate('evidence?scope=issues&search='+encodeURIComponent('공급'));await page(()=>document.querySelector('.card a').click());await wait(()=>!!document.querySelector('.evidence-grid'));await page(()=>document.querySelector('a.back').click());await wait(()=>!!document.querySelector('#filters'));assert.deepEqual(await page(()=>({scope:document.querySelector('[name=scope]').value,search:document.querySelector('[name=search]').value})),{scope:'issues',search:'공급'});});
 await check('unknown-price-explicit',async()=>{packet=fixture.default;await navigate('evidence?scope=issues');assert.ok(await page(()=>document.body.innerText.includes('가격 반응 확인 필요')));});
 await check('expiry-visible',async()=>{packet=fixture.expired;await navigate();assert.ok(await page(()=>document.body.innerText.includes('과거 게시')));});
 await check('confirmed-zero',async()=>{packet=structuredClone(fixture.overview);packet.scopes.issues.state='zero';packet.scopes.issues.records=[];await navigate();assert.ok(await page(()=>document.body.innerText.includes('분석을 마쳤고 해당하는 항목은 0건')));});
 await check('failure-not-zero',async()=>{apiFailure=true;await navigate();assert.ok(await page(()=>document.body.innerText.includes('조회 요청이 실패')));});
 apiFailure=false;packet=fixture.overview;
 await check('archive-page-next-and-return',archiveFlow);
 await check('actual-event-explanation-and-category-links',async()=>{await navigate('evidence/'+fixture.event_detail.record_id);await measure('event-explanation');await capture('event-explanation');assert.ok(await page(()=>['규칙으로 추출','관련 보도 · 인과 미확인','추천종목 ·','급등주 ·','별도 가격 관측'].every(t=>document.body.innerText.includes(t))));});
 }
 if(autonomy){
  apiFailure=false;packet=autonomy.overview;
  for(const width of [390,1440]){
   await send('Emulation.setDeviceMetricsOverride',{width,height:900,deviceScaleFactor:1,mobile:width===390});
   await check(`${width}-eod-source-contract`,async()=>{await navigate('evidence/'+autonomy.detail.record_id);await measure(`${width}-eod-source-contract`);assert.ok(await page(()=>document.body.innerText.includes('완료 일봉 연구용 · 실시간 지연 미확인 가능')));await page(()=>{for(const d of document.querySelectorAll('details'))d.open=true;});await measure(`${width}-eod-source-details`);await capture(`${width}-eod-source-details`);assert.ok(await page(()=>document.body.innerText.includes('공급자')&&document.body.innerText.includes('60')));});
   for(const [state,expected] of [['waiting','후속 완료 관측 대기'],['observed','4.80%'],['blocked','이전 결과 4.80% 보존']])await check(`${width}-automatic-${state}`,async()=>{performancePacket=autonomy[state];await navigate('performance');assert.ok(await page(text=>document.body.innerText.includes(text),expected));await page(()=>{for(const d of document.querySelectorAll('details'))d.open=true;});await measure(`${width}-automatic-${state}`);await capture(`${width}-automatic-${state}`);if(state==='observed')assert.ok(await page(()=>document.body.innerText.includes('왕복 비용 0.2%')&&document.body.innerText.includes('실제 체결')));});
  }
 }
 if(news){
  for(const width of [390,1440]){
   await send('Emulation.setDeviceMetricsOverride',{width,height:900,deviceScaleFactor:1,mobile:width===390});
   packet=news.overview;apiFailure=false;
   await check(`${width}-rss-company-links-and-return`,async()=>{await navigate('evidence/'+news.issue.record_id+'?from='+encodeURIComponent('evidence?scope=issues&search=삼성'));await page(()=>{for(const d of document.querySelectorAll('#screen details'))d.open=true;});await measure(`${width}-rss-company`);await capture(`${width}-rss-company`);assert.ok(await page(()=>document.querySelector('#screen').innerText.includes('기사에 나온 관찰기업 1곳')));const rec=news.issue.related.find(r=>r.scope==='recommendations');await page(id=>[...document.querySelectorAll('#screen a')].find(a=>a.hash.startsWith('#evidence/'+id)).click(),rec.record_id);await wait(()=>!!document.querySelector('#screen .evidence-grid'));await wait(()=>document.querySelector('#screen').innerText.includes('추천 보호 검사 충족'));await page(id=>[...document.querySelectorAll('#screen a')].find(a=>a.hash.startsWith('#evidence/'+id)).click(),news.issue.record_id);await wait(()=>document.querySelector('#screen').innerText.includes('기사에 나온 관찰기업'));await page(()=>document.querySelector('#screen a.back').click());await wait(()=>!!document.querySelector('#filters'));assert.deepEqual(await page(()=>({scope:document.querySelector('[name=scope]').value,search:document.querySelector('[name=search]').value})),{scope:'issues',search:'삼성'});});
   await check(`${width}-rss-multiple-and-background`,async()=>{await navigate('evidence/'+news.multi.record_id);assert.ok(await page(()=>document.querySelector('#screen').innerText.includes('관찰기업 2곳')));const first=await page(()=>document.querySelector('#screen .flow li').innerText);assert.ok(first.includes('기사 이전 배경 가격'));await measure(`${width}-rss-multiple`);await capture(`${width}-rss-multiple`);});
   await check(`${width}-rss-ambiguous`,async()=>{packet=news.ambiguous_overview;await navigate('evidence/'+news.ambiguous.record_id);await page(()=>{for(const d of document.querySelectorAll('#screen details'))d.open=true;});assert.ok(await page(()=>document.querySelector('#screen').innerText.includes('시장·종목 연결 미확정')));await measure(`${width}-rss-ambiguous`);await capture(`${width}-rss-ambiguous`);});
   await check(`${width}-archive-active-return`,async()=>{packet=fixture.overview;performancePacket=fixture.performance;await archiveFlow();const g=await page(()=>{const a=[...document.querySelectorAll('#screen a')];return a.length;});assert.ok(g>0);});
  }
 }
 if(recommendationsOnly){
  for(const width of [1440,390]){
   await send('Emulation.setDeviceMetricsOverride',{width,height:width===390?844:900,deviceScaleFactor:1,mobile:width===390});
   for(const [name,data] of Object.entries(fixture.ui_scenarios))await check(`${width}-recommendations-${name}`,async()=>{
    packet=data;apiFailure=false;await navigate();await measure(`${width}-${name}`);await capture(`${width}-${name}`);
    const counts=await page(()=>[...document.querySelectorAll('#screen .overview-content')].map(e=>({scope:e.dataset.contentScope,n:e.querySelectorAll('.card').length})));assert.ok(counts.every(x=>x.n<=3&&(x.n>0||x.scope==='recommendations')));
    if(name==='rate_limited'){
     assert.equal(await page(()=>document.querySelectorAll('#screen .card').length),3);
     assert.ok(await page(()=>document.querySelector('#screen').innerText.includes('추천 판단 대기')&&document.querySelector('#screen').innerText.includes('현재 유효 183건 · 지난 자료 117건')));
     const rects=await page(()=>[...document.querySelectorAll('.support-grid>.panel')].map(e=>{const r=e.getBoundingClientRect();return {x:r.x,y:r.y,width:r.width,bottom:r.bottom};}));
     if(width>760){assert.equal(rects[0].y,rects[1].y);assert.ok(Math.abs(rects[0].width-rects[1].width)<=1);assert.ok(rects[1].x>rects[0].x+rects[0].width);}
     else {assert.equal(rects[0].x,rects[1].x);assert.ok(rects[1].y>=rects[0].bottom+12);}
     await page(()=>document.querySelector('[data-scope=issues]').scrollIntoView());await capture(`${width}-issues-preview`);
    }
    const expected={normal_zero:'추천 · 조건 충족 0건',valid:'현재 유효 추천 1건',previous:'이전 게시 자료는 원래 시각과 유효 상태',all_expired:'추천 · 이전 자료 · 만료',unknown:'추천 판단 대기',blocked:'추천 · 검사 보류'}[name];
    if(expected)assert.ok(await page(t=>document.querySelector('.recommendation-summary').innerText.includes(t),expected));
   });
   await check(`${width}-compact-content-geometry`,async()=>{
    packet=fixture.ui_scenarios.rate_limited;await navigate();await measure(`${width}-compact-content`);
    const layout=await page(()=>{
     const rect=e=>{const r=e.getBoundingClientRect();return {x:r.x,y:r.y,width:r.width,height:r.height,bottom:r.bottom,right:r.right};};
     return {viewport:{width:innerWidth,height:innerHeight},documentHeight:document.documentElement.scrollHeight,screen:rect(document.querySelector('#screen')),summary:rect(document.querySelector('.recommendation-summary')),cta:rect(document.querySelector('.primary-cta')),
       tileScopes:[...document.querySelectorAll('.support-tile')].map(e=>e.dataset.scope),tiles:[...document.querySelectorAll('.support-tile')].map(rect),tileCardCount:document.querySelectorAll('.support-grid .card').length,
       sections:[...document.querySelectorAll('.overview-content:has(.preview-cards)')].map(e=>({scope:e.dataset.contentScope,...rect(e)})),cards:[...document.querySelectorAll('.compact-preview')].map(rect),
       excerpts:[...document.querySelectorAll('.preview-title,.preview-fact')].map(e=>({height:e.getBoundingClientRect().height,lineHeight:parseFloat(getComputedStyle(e).lineHeight)}))};
    });geometry.push({name:`${width}-compact-layout`,...layout});
    assert.deepEqual(layout.tileScopes,['issues','gainers']);assert.equal(layout.tileCardCount,0);
    assert.deepEqual(layout.sections.map(s=>s.scope),['issues']);assert.equal(layout.cards.length,3);
    assert.ok(Math.abs(layout.sections[0].width-layout.screen.width)<=1,'content must use whole screen width');
    assert.ok(layout.sections[0].y>=Math.max(...layout.tiles.map(r=>r.bottom)),'content must follow both tiles');
    assert.ok(layout.excerpts.every(e=>e.height<=e.lineHeight*2+1),'only two visible excerpt lines');
    if(width>760){assert.ok(layout.cards.every(r=>Math.abs(r.y-layout.cards[0].y)<=1),'three previews on same row');for(let i=1;i<3;i++)assert.ok(layout.cards[i].x>=layout.cards[i-1].right+12);}
    else {assert.ok(layout.cta.y>=0&&layout.cta.bottom<=layout.viewport.height,'primary recommendation CTA in first viewport');assert.ok(layout.cta.height>=44,'primary target remains usable');for(let i=1;i<3;i++){assert.equal(layout.cards[i].x,layout.cards[0].x);assert.ok(layout.cards[i].y>=layout.cards[i-1].bottom+12);}}
    const shot=await send('Page.captureScreenshot',{format:'png',captureBeyondViewport:true});await fs.writeFile(path.join(output,`${width}-compact-full-page.png`),Buffer.from(shot.data,'base64'));
   });
   await check(`${width}-scope-more-filter-detail-return`,async()=>{
    packet=fixture.ui_scenarios.rate_limited;await navigate();
    await page(()=>document.querySelector('.scope-actions a[href="#evidence?scope=issues"]').click());
    await wait(()=>document.querySelectorAll('.browse-cards .card').length===20);
    await page(()=>{document.querySelector('[name=search]').value='공급';document.querySelector('#filters').requestSubmit();});
    await wait(()=>document.querySelector('[name=search]')?.getAttribute('value')==='공급'&&document.querySelector('#screen').getAttribute('aria-busy')==='false');
    await page(()=>document.querySelector('.load-more').click());await wait(()=>document.querySelectorAll('.browse-cards .card').length===40);
    await measure(`${width}-list40`);const ids=await page(()=>[...document.querySelectorAll('.card')].map(c=>c.dataset.record));
    await page(()=>document.querySelector('.card a').click());await wait(()=>!!document.querySelector('.evidence-grid'));await measure(`${width}-detail`);
    assert.ok(await page(()=>document.querySelector('#screen').innerText.includes('원문과 시점')&&document.querySelector('#screen').innerText.includes('반대 근거')));
    await page(()=>document.querySelector('#screen a.back').click());await wait(()=>document.querySelectorAll('.browse-cards .card').length===40);
    assert.deepEqual(await page(()=>[...document.querySelectorAll('.card')].map(c=>c.dataset.record)),ids);
    assert.equal(await page(()=>document.querySelector('[name=scope]').value),'issues');assert.equal(await page(()=>document.querySelector('[name=search]').value),'공급');
    while(await page(()=>!!document.querySelector('.load-more'))){const n=await page(()=>document.querySelectorAll('.card').length);await page(()=>document.querySelector('.load-more').click());await waitForCardCount(Math.min(300,n+20));assert.equal(await page(()=>document.querySelectorAll('.card').length),Math.min(300,n+20));}
    assert.equal(await page(()=>new Set([...document.querySelectorAll('.card')].map(c=>c.dataset.record)).size),300);
    await page(()=>{document.querySelector('[name=search]').value='not-found';document.querySelector('#filters').requestSubmit();});await wait(()=>document.querySelector('.result-count')?.textContent.includes('필터 결과 0건'));
    assert.equal(await page(()=>document.querySelectorAll('.card').length),0);await measure(`${width}-search-zero`);await capture(`${width}-search-zero`);
   });
  }
  await check('recommendation-assets-actually-loaded',()=>{for(const file of ['app.js','views.js','components.js','paper-simulation.js','paper-repeat.js','tokens.css'])assert.ok(requests.some(r=>r.path.endsWith('/assets/'+file)),file);});
 }
 if(priceRecovery){
  for(const width of [1440,390]){
   await send('Emulation.setDeviceMetricsOverride',{width,height:900,deviceScaleFactor:1,mobile:width===390});
   for(const [state,expected] of [['current','현재 유효 추천 1건'],['past','이전 자료 · 만료'],['zero','조건 충족 0건'],['failed','추천 판단 대기']]){
    await check(`${width}-price-recovery-${state}`,async()=>{
     packet=fixture.price_recovery[state];await navigate();await measure(`${width}-price-${state}`);
     assert.ok(await page(t=>document.querySelector('#screen').innerText.includes(t),expected));
     if(['current','past'].includes(state)){
      assert.ok(await page(()=>['분석가격','111 KRW / 주','2026-09-08 거래일','목표가','손절가','연구 가격 기준 미확인'].every(t=>document.querySelector('#screen').innerText.includes(t))));
      await page(()=>document.querySelector('.compact-preview').scrollIntoView());await capture(`${width}-price-card-${state}`);
      await page(()=>document.querySelector('.compact-preview a.back').click());await wait(()=>!!document.querySelector('.evidence-grid'));await measure(`${width}-price-detail-${state}`);
      assert.ok(await page(()=>document.querySelector('#screen').innerText.includes('현재 시세나 실제 체결가격이 아니야')));
      await page(()=>{for(const d of document.querySelectorAll('details'))d.open=true;});await measure(`${width}-price-source-${state}`);await capture(`${width}-price-source-${state}`);
      await page(()=>document.querySelector('#screen a.back').click());await wait(()=>!!document.querySelector('.recommendation-summary'));
     } else assert.ok(await page(()=>!document.querySelector('#screen').innerText.includes('111 KRW')));
     await capture(`${width}-price-${state}`);
    });
   }
  }
 }
 if(visibility){
  for(const width of [1440,390,640]){
   await send('Emulation.setDeviceMetricsOverride',{width,height:width===640?400:900,deviceScaleFactor:width===640?2:1,mobile:width===390});
   for(const [name,data] of Object.entries(fixture.visibility_scenarios))await check(`${width}-visibility-${name}`,async()=>{
    packet=data;await navigate();await measure(`${width}-visibility-${name}`);
    const g=await page(()=>{
     const rect=e=>{const r=e.getBoundingClientRect();return {x:r.x,y:r.y,width:r.width,height:r.height,bottom:r.bottom};};
     const summary=document.querySelector('.recommendation-summary'),result=document.querySelector('[data-content-scope=recommendations]'),tiles=document.querySelector('.support-grid');
     return {summary:rect(summary),result:rect(result),tiles:rect(tiles),cta:rect(summary.querySelector('.primary-cta')),href:summary.querySelector('.primary-cta').getAttribute('href'),cards:result.querySelectorAll('.card').length,summaryText:summary.innerText,documentHeight:document.documentElement.scrollHeight};
    });geometry.push({name:`${width}-visibility-${name}`,...g});
    assert.equal(g.href,'#evidence?scope=recommendations');assert.ok(g.result.y>=g.summary.bottom);assert.ok(g.tiles.y>=g.result.bottom);
    if(name==='initial_failure'){
     assert.equal(g.cards,0);assert.ok(g.summaryText.includes('가격 자료를 받지 못해 추천 분석을 완료하지 못했어'));
     for(const t of ['최근 시도 완료','09. 13. 17:10 KST','마지막 게시','없음','요청 제한 해제 기준','09. 13. 18:10 KST','예약 시각이나 자동 복구 보장이 아니야'])assert.ok(g.summaryText.includes(t),t);
     assert.ok(!g.summaryText.includes('조건 충족 0건'));assert.ok(!g.summaryText.includes('09. 10. 17:10'));
    }
    if(name.startsWith('valid'))assert.equal(g.cards,Number(name.slice(-1)));
    if(width===390)assert.ok(g.cta.bottom<=900,'recommendation link in first mobile viewport');
    const shot=await send('Page.captureScreenshot',{format:'png',captureBeyondViewport:true});await fs.writeFile(path.join(output,`${width}-visibility-${name}.png`),Buffer.from(shot.data,'base64'));
   });
   packet=fixture.visibility_scenarios.valid1;
   for(const route of ['evidence?scope=recommendations','evidence/'+packet.scopes.recommendations.records[0].record_id,'performance','operations'])await check(`${width}-shared-${route.split('?')[0]}`,async()=>{
    await navigate(route);await measure(`${width}-shared-${route}`);
    if(route.startsWith('evidence/')){
     await page(()=>{for(const d of document.querySelectorAll('#screen details'))d.open=true;});await measure(`${width}-detail-open`);
     assert.ok(await page(()=>['원문과 시점','반대 근거','연구 목표가','연구 손절가','125 KRW / 주'].every(t=>document.querySelector('#screen').textContent.includes(t))));
    }
    await capture(`${width}-shared-${route.split('?')[0].replaceAll('/','-')}`);
   });
   await check(`${width}-recommendation-cta-route`,async()=>{
    packet=fixture.visibility_scenarios.initial_failure;await navigate();await page(()=>document.querySelector('.primary-cta').click());await wait(()=>!!document.querySelector('#filters'));
    assert.equal(await page(()=>document.querySelector('[name=scope]').value),'recommendations');
    assert.ok(await page(()=>document.querySelector('.recommendation-summary').innerText.includes('가격 자료를 받지 못해')));
    assert.equal(await page(()=>document.querySelectorAll('.browse-cards .card').length),0);
   });
  }
 }
 if(researchPlan){
  if(!fixture.preview_layout_scenarios)throw Error('Regenerate UI fixture for layout-01');
  for(const width of [1440,390]){
   await send('Emulation.setDeviceMetricsOverride',{width,height:width===390?844:900,deviceScaleFactor:1,mobile:width===390});
   for(const count of [0,1,2,3])await check(`${width}-preview-width-${count}`,async()=>{
    packet=fixture.preview_layout_scenarios[count];await navigate();await measure(`${width}-preview-width-${count}`);
    const layout=await page(()=>{
     const rect=e=>{const r=e.getBoundingClientRect();return {x:r.x,y:r.y,width:r.width,height:r.height,right:r.right,bottom:r.bottom};};
     return {documentHeight:document.documentElement.scrollHeight,sections:[...document.querySelectorAll('#screen .overview-content:has(.preview-cards)')].map(section=>{
      const grid=section.querySelector('.preview-cards');return {scope:section.dataset.contentScope,section:rect(section),grid:rect(grid),gap:parseFloat(getComputedStyle(grid).columnGap),cards:[...grid.children].map(rect)};
     })};
    });geometry.push({name:`${width}-preview-width-${count}`,count,width,...layout});
    assert.deepEqual(layout.sections.map(s=>s.scope),count?['recommendations','issues','gainers']:[]);
    for(const s of layout.sections){
     assert.equal(s.cards.length,count);assert.ok(Math.abs(s.grid.width-s.section.width)<=1,'grid must span section');
     const expected=width>760?(s.grid.width-s.gap*(count-1))/count:s.grid.width;
     for(const [i,card] of s.cards.entries()){
      assert.ok(Math.abs(card.width-expected)<=1.5,`${s.scope} count${count}: ${card.width} != ${expected}`);
      if(width>760){
       assert.ok(Math.abs(card.y-s.cards[0].y)<=1,'cards must share a row');
       assert.ok(Math.abs(card.x-(s.grid.x+i*(expected+s.gap)))<=1.5,'equal columns and gaps');
      }else{
       assert.ok(Math.abs(card.x-s.grid.x)<=1,'mobile single column');
       if(i)assert.ok(card.y>=s.cards[i-1].bottom+s.gap-1,'mobile cards stack without overlap');
      }
     }
     assert.ok(Math.abs(s.cards[0].x-s.grid.x)<=1);
     assert.ok(Math.abs(s.cards.at(-1).right-s.grid.right)<=1.5,'no unused trailing columns');
    }
    const shot=await send('Page.captureScreenshot',{format:'png',captureBeyondViewport:true});await fs.writeFile(path.join(output,`${width}-preview-width-${count}.png`),Buffer.from(shot.data,'base64'));
   });
  }
  for(const width of [1440,390]){
   await send('Emulation.setDeviceMetricsOverride',{width,height:900,deviceScaleFactor:1,mobile:width===390});
   for(const state of ['current','past','unavailable','zero','failed'])await check(`${width}-research-plan-${state}`,async()=>{
    packet=fixture.research_scenarios[state];await navigate();await measure(`${width}-research-${state}`);
    const expected={current:'175 KRW',past:'175 KRW',unavailable:'완료 종가 20거래일 미만',zero:'조건 충족 0건',failed:'추천 판단 대기'}[state];
    assert.ok(await page(t=>document.querySelector('#screen').innerText.includes(t),expected));
    if(['current','past'].includes(state)){
     assert.ok(await page(()=>['125 KRW','100 KRW','연구 목표가','연구 손절가','20거래일 종가 저점 기준 · 손익비 2:1 연구 시나리오'].every(t=>document.querySelector('#screen').innerText.includes(t))));
     if(state==='past')assert.ok(await page(()=>!document.querySelector('.recommendation-summary').innerText.includes('현재 유효 추천 1건')));
     await page(()=>document.querySelector('.compact-preview').scrollIntoView());await capture(`${width}-research-card-${state}`);
     await page(()=>document.querySelector('.compact-preview a.back').click());await wait(()=>!!document.querySelector('.evidence-grid'));
     await page(()=>{for(const d of document.querySelectorAll('details'))d.open=true;});await measure(`${width}-research-detail-${state}`);
     assert.ok(await page(()=>['이후 결과 비교 기능은 아직 구현되지 않았어','가격 기준 거래일보다 뒤이며','최초 기록 시각보다 엄격히 나중에','같은 시각에 마감된 거래일도 제외','관찰 시작 하한'].every(t=>document.querySelector('#screen').innerText.includes(t))));await capture(`${width}-research-detail-${state}`);
     await page(()=>document.querySelector('#screen a.back').click());await wait(()=>!!document.querySelector('.recommendation-summary'));
    }else assert.ok(await page(()=>!document.querySelector('#screen').innerText.includes('175 KRW')));
    await capture(`${width}-research-${state}`);
   });
  }
 }
 if(kisOnly){
  for(const width of [1440,390]){
   await send('Emulation.setDeviceMetricsOverride',{width,height:900,deviceScaleFactor:1,mobile:width===390});
   for(const state of ['current','failed_last_good','zero'])await check(`${width}-kis-${state}`,async()=>{
    packet=fixture[state];await navigate();await measure(`${width}-kis-${state}`);
    assert.ok(await page(()=>!!document.querySelector('.recommendation-summary')));
    const text=await page(()=>document.querySelector('#screen').innerText);
    if(state==='zero'){assert.ok(text.includes('조건 충족 0건'));assert.ok(!text.includes('125 KRW'));}
    else {assert.ok(text.includes('005930.KS')&&text.includes('NVDA'));assert.ok(text.includes('기업행위·종가 비교 가능 여부 미확인'));}
    await capture(`${width}-kis-${state}`);
   });
   for(const r of fixture.details)await check(`${width}-kis-detail-${r.symbol}`,async()=>{
    packet=fixture.current;await navigate('evidence/'+r.record_id+'?from='+encodeURIComponent('evidence?scope=recommendations'));
    await page(()=>{for(const d of document.querySelectorAll('#screen details'))d.open=true;});
    const text=await page(()=>document.querySelector('#screen').innerText);
    for(const expected of ['2026-09-09 거래일','연구 목표가','연구 손절가','기업행위·종가 비교 가능 여부 미확인','공급자 원래 시각','미제공','가격 출처'])assert.ok(text.includes(expected),expected);
    await measure(`${width}-kis-detail-${r.symbol}`);await capture(`${width}-kis-detail-${r.symbol}`);
    await page(()=>document.querySelector('#screen a.back').click());await wait(()=>!!document.querySelector('#filters'));
    assert.equal(await page(()=>document.querySelector('[name=scope]').value),'recommendations');
   });
  }
 }
 if(universeOnly){
  for(const width of [1440,390,640]){
   await send('Emulation.setDeviceMetricsOverride',{width,height:900,deviceScaleFactor:width===640?2:1,mobile:width===390});
   for(const state of ['current','failed_last_good','zero','partial'])await check(`${width}-universe-${state}`,async()=>{
    packet=fixture[state];await navigate();await measure(`${width}-universe-${state}`);
    assert.ok(await page(()=>document.querySelector('.universe-coverage')?.innerText.includes('국내 범위')&&document.querySelector('.universe-coverage')?.innerText.includes('미국 범위')));
    assert.ok(await page(()=>document.querySelectorAll('.overview-content .card').length<=9));
    if(state==='failed_last_good')assert.ok(await page(()=>document.querySelector('.universe-coverage').innerText.includes('게시 회차가 달라')));
    await page(()=>{for(const d of document.querySelectorAll('.universe-coverage details'))d.open=true;});
    await measure(`${width}-universe-expanded-${state}`);await capture(`${width}-universe-${state}`);
   });
   await check(`${width}-universe-browse-detail-return`,async()=>{
    packet=fixture.current;await navigate('evidence?scope=recommendations&search=ZZTEST');
    await page(()=>document.querySelector('.card a').click());await wait(()=>!!document.querySelector('.evidence-grid'));
    assert.ok(await page(()=>document.querySelector('#screen').innerText.includes('종목 발굴 지표')));
    await page(()=>{for(const d of document.querySelectorAll('#screen details'))d.open=true;});
    await measure(`${width}-universe-detail`);
    await page(()=>document.querySelector('#screen a.back').click());await wait(()=>!!document.querySelector('#filters'));
    assert.equal(await page(()=>document.querySelector('[name=search]').value),'ZZTEST');
   });
  }
 }
 await check('no-runtime-errors',()=>assert.deepEqual(errors,[]));
}catch(e){checks.push({name:'browser-environment',status:'blocked',error:e.message});}
finally{try{await send('Browser.close',{},null);}catch{}if(child.exitCode===null)child.kill();const report={status:checks.every(c=>c.status==='pass')?'passed':'not_passed',checks,geometry,errors,requests,stderr,synthetic_only:true,production_verified:false,zoom_note:'640 CSS px / deviceScaleFactor 2 approximates 1280px at 200%; operator must additionally inspect native browser zoom.'};await fs.writeFile(path.join(output,'browser-report.json'),JSON.stringify(report,null,2));process.exitCode=report.status==='passed'?0:1;}
