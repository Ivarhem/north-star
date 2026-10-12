import {test} from 'node:test';
import assert from 'node:assert/strict';
test('CR015 actual app restores normalized return URL position and open card without writing data',async()=>{
 const keys=['document','location','fetch','addEventListener','scrollY','scrollTo','requestAnimationFrame'];const old=Object.fromEntries(keys.map(k=>[k,globalThis[k]]));
 const events={},clicks={};let hash='#evidence?scope=recommendations',restored=null;
 const disclosure={open:false},card={dataset:{record:'r1'},querySelector:()=>disclosure};
 const node=()=>({innerHTML:'',hidden:false,setAttribute(){},removeAttribute(){},addEventListener(){},focus(){}});
 const nodes=Object.fromEntries(['#screen','#login','#logout','#content','#login-form','#login-message'].map(k=>[k,node()]));
 nodes['#screen'].querySelectorAll=selector=>selector.includes('[open]')?[{closest:()=>card}]:[card];
 const r={record_id:'r1',scope:'recommendations',symbol:'TEST',title:'합성',facts:[],counterevidence:[],sources:[],events:[],current_validity:'current'};
 const flush=async()=>{for(let i=0;i<4;i++)await new Promise(setImmediate);};
 globalThis.document={querySelector:k=>nodes[k]||null,querySelectorAll:()=>[],addEventListener:(k,fn)=>clicks[k]=fn};
 globalThis.location={get hash(){return hash;},set hash(v){hash=v;events.hashchange?.();}};
 globalThis.addEventListener=(k,fn)=>events[k]=fn;
 globalThis.scrollY=845;globalThis.scrollTo=(x,y)=>restored=y;globalThis.requestAnimationFrame=fn=>fn();
 globalThis.fetch=async(url,options)=>{assert.equal(options.credentials,'same-origin');assert.ok(!options.method);return {status:200,ok:true,json:async()=>url==='api/overview'?{scopes:{recommendations:{scope:'recommendations',records:[r]}}}:r};};
 try {
  await import('../terminal/assets/app.js?readability-position');await flush();
  const href='#evidence/r1?from=evidence%3Fscope%3Drecommendations%26search%3D%26shown%3D20';
  clicks.click({target:{closest:()=>({getAttribute:()=>href})}});location.hash=href;await flush();assert.match(nodes['#screen'].innerHTML,/목록으로 돌아가기/);
  location.hash='#evidence?scope=recommendations&search=&shown=20';await flush();assert.equal(restored,845);assert.equal(disclosure.open,true);
 }finally{for(const k of keys)if(old[k]===undefined)delete globalThis[k];else globalThis[k]=old[k];}
});
