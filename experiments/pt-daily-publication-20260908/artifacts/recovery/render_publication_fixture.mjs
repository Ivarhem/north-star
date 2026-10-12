// Reuse existing dependency-free DOM harness with the actual integration view.
// No browser geometry claim and no product/test files are modified.
import fs from 'node:fs';
import path from 'node:path';
import vm from 'node:vm';
import assert from 'node:assert/strict';
import {fileURLToPath} from 'node:url';
const here=path.dirname(fileURLToPath(import.meta.url));
const root=path.resolve(here,'../../paper-trader');
const source=fs.readFileSync(path.join(root,'tests/test_investment_evidence_ui.mjs'),'utf8');
const start=source.indexOf('function all('),end=source.indexOf("test('canonical scopes");
const fixture=JSON.parse(fs.readFileSync(path.join(here,'producer-publication-view.json'),'utf8'));
const context={vm,fixture,script:fs.readFileSync(path.join(root,'static/investment-evidence.js'),'utf8'),URL,console,structuredClone};
vm.createContext(context);vm.runInContext(source.slice(start,end),context);
const h=await context.setup(fixture);
const scopes=[];
for(const [scope,label] of [['recommendations','추천 근거'],['issues','시장 이슈'],['gainers','급등 관측']]) {
  if(scope!=='recommendations') await h.findButton(label).click();
  const cards=h.nodes().filter(n=>n.tagName==='article');
  assert.ok(cards.length>0,scope+' renders generated records');
  assert.ok(fixture.scope_publications[scope].run_id);
  assert.match(h.target.textContent,/자료 기준/);
  scopes.push({scope,cards:cards.length,run_id:fixture.scope_publications[scope].run_id,status:'passed'});
}
fs.writeFileSync(path.join(here,'producer-render-results.json'),JSON.stringify({synthetic_only:true,actual_renderer:true,browser_layout_verified:false,scopes},null,2)+'\n');
console.log('PASS: same generated publication renders all three scopes');
