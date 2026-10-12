// Actual app.js handlers with a small DOM/HTTP double. No layout claim; Chrome
// harness separately checks the real DOM, geometry, keyboard and asset imports.
import {test} from 'node:test';import assert from 'node:assert/strict';import fs from 'node:fs';import path from 'node:path';
const f=JSON.parse(fs.readFileSync(path.join(process.env.PT_RECOMMENDATIONS_FIXTURE,'fixture.json'),'utf8'));
test('UI04 actual app routes, form, bounded more, return and auth/read failures',async()=>{
  const globals=['document','location','fetch','addEventListener','FormData'],old=Object.fromEntries(globals.map(k=>[k,globalThis[k]]));
  const element=()=>({innerHTML:'',hidden:false,attrs:{},events:{},setAttribute(k,v){this.attrs[k]=v;},removeAttribute(k){delete this.attrs[k];},addEventListener(k,v){this.events[k]=v;},focus(){}});
  const nodes=Object.fromEntries(['#screen','#login','#logout','#content','#filters','#login-form','#login-message'].map(k=>[k,element()]));
  const nav=['overview','evidence','performance','operations'].map(view=>({...element(),dataset:{view}}));
  const events={},requests=[];let hash='#overview',auth=true,readFailure=false;
  globalThis.document={querySelector:k=>k==='#filters'&&!nodes['#screen'].innerHTML.includes('id="filters"')?null:nodes[k],querySelectorAll:()=>nav};
  globalThis.addEventListener=(name,fn)=>{events[name]=fn;};
  globalThis.location={get hash(){return hash;},set hash(v){hash='#'+v.replace(/^#/,'');events.hashchange?.();}};
  globalThis.FormData=class{constructor(form){this.data=form.data;}[Symbol.iterator](){return this.data[Symbol.iterator]();}};
  globalThis.fetch=async(url,options={})=>{requests.push({url,method:options.method||'GET'});let data,status=auth?200:401;
    if(readFailure)status=503;
    if(url==='api/overview')data=f.ui_scenarios.rate_limited;
    else if(url.startsWith('api/evidence/'))data=Object.values(f.ui_scenarios.rate_limited.scopes).flatMap(g=>g.records).find(r=>r.record_id===decodeURIComponent(url.slice(13)));
    else if(url==='api/performance')data=f.performance;
    else if(url==='api/operations')data=f.operations;
    else throw Error('Unplanned request '+url);
    return {status,ok:status===200,json:async()=>data};
  };
  const flush=async()=>{for(let i=0;i<4;i++)await new Promise(setImmediate);assert.equal(nodes['#screen'].attrs['aria-busy'],'false');};
  const html=()=>nodes['#screen'].innerHTML,cards=()=>[...html().matchAll(/data-record="([^"]+)"/g)].map(m=>m[1]);
  const click=pattern=>{const href=[...html().matchAll(/href="([^"]+)"/g)].map(m=>m[1].replaceAll('&amp;','&')).find(s=>pattern.test(s));assert.ok(href,String(pattern));location.hash=href;};
  try{
    await import('../terminal/assets/app.js?recommendation-ui-test');await flush();assert.equal(cards().length,3);assert.match(html(),/추천 판단 대기/);
    click(/^#evidence\?scope=issues$/);await flush();assert.equal(cards().length,20);
    const form=nodes['#filters'];form.data=[['scope','issues'],['search','공급']];let prevented=false;
    form.events.submit({target:form,preventDefault(){prevented=true;}});await flush();assert.ok(prevented);
    click(/shown=40/);await flush();assert.equal(cards().length,40);const before=cards();
    click(/^#evidence\//);await flush();assert.match(html(),/원문과 시점/);assert.match(html(),/반대 근거/);
    click(/^#evidence\?scope=issues/);await flush();assert.deepEqual(cards(),before);assert.match(location.hash,/shown=40/);assert.ok(decodeURIComponent(location.hash).includes('공급'));
    form.data=[['scope','issues'],['search','not-found']];form.events.submit({target:form,preventDefault(){}});await flush();assert.equal(cards().length,0);assert.match(html(),/필터 결과 0건/);
    location.hash='performance';await flush();assert.match(html(),/모의운용 성과/);
    location.hash='operations';await flush();assert.match(html(),/운영 기록/);
    auth=false;location.hash='overview';await flush();assert.equal(nodes['#login'].hidden,false);assert.equal(nodes['#screen'].hidden,true);
    auth=true;readFailure=true;location.hash='overview';await flush();assert.match(html(),/조회 요청이 실패/);assert.match(html(),/정상 0건을 뜻하지 않아/);
    assert.ok(requests.every(r=>r.method==='GET'));assert.equal(nav.find(n=>n.dataset.view==='overview').attrs['aria-current'],'page');
  }finally{for(const k of globals)if(old[k]===undefined)delete globalThis[k];else globalThis[k]=old[k];}
});
