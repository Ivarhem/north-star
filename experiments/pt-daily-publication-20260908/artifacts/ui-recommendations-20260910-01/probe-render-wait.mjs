// Exercise the actual harness predicate under a delayed hashchange/render.
// This is an offline scheduler double, not a real-browser result.
import fs from 'node:fs/promises';import assert from 'node:assert/strict';import vm from 'node:vm';
const source=await fs.readFile(new URL('../../paper-trader/tests_terminal/browser.mjs',import.meta.url),'utf8');
const fn=source.match(/^async function waitForCardCount.*$/m)[0];
let rows=20,busy='false',probes=0;
const state={document:{querySelector:()=>({getAttribute:()=>busy}),querySelectorAll:()=>Array(rows)}};
state.wait=async(predicate,count)=>{
  assert.equal(predicate(count),false,'old idle page must not satisfy next page');probes++;
  busy='true';assert.equal(predicate(count),false);probes++;
  rows=count;assert.equal(predicate(count),false,'new DOM before completion must wait');probes++;
  busy='false';assert.equal(predicate(count),true);probes++;
};
vm.createContext(state);vm.runInContext(fn+';this.check=waitForCardCount',state);
await state.check(40);await state.check(60);
const result={status:'passed',actual_harness_function:true,transition_checks:probes,transitions:['20->40','40->60'],old_idle_page_rejected:true,actual_browser:false};
await fs.writeFile(new URL('./render-wait-results.json',import.meta.url),JSON.stringify(result,null,2)+'\n');console.log(JSON.stringify(result));
