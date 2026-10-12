import fs from 'node:fs';
import path from 'node:path';
import vm from 'node:vm';
import test from 'node:test';
import assert from 'node:assert/strict';
import {fileURLToPath} from 'node:url';
const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'..');
const fixtureRoot=path.join(root,'../artifacts/article-publication-review');
const view=JSON.parse(fs.readFileSync(path.join(fixtureRoot,'view.json'),'utf8'));
const harness=fs.readFileSync(path.join(root,'tests/test_investment_evidence_ui.mjs'),'utf8');
const context={vm,fixture:view,script:fs.readFileSync(path.join(root,'static/investment-evidence.js'),'utf8'),URL,console,structuredClone};
vm.createContext(context);
vm.runInContext(harness.slice(harness.indexOf('function all('),harness.indexOf("test('canonical scopes")),context);
test('actual producer subset renders one article, excludes two and separates unverified prices',async()=>{
  const h=await context.setup(view);await h.findButton('시장 이슈').click();
  assert.equal(h.nodes().filter(n=>n.tagName==='article').length,1);
  const visible=context.disclosed(h.target);
  assert.match(visible,/검증된 기사 기반 게시 1건 \/ 제외 2건/);
  assert.match(visible,/가격 반응 확인 필요/);assert.match(visible,/제외 이유/);
  assert.doesNotMatch(visible,/777\.77/);
  assert.match(h.target.textContent,/777\.77/); // retained only under explicit unverified disclosure
  assert.ok(h.findButton('최근 부분 분석 보기'));
});
test('expired pointer is unavailable, not normal zero; partial history retains excluded records',async()=>{
  const expired=JSON.parse(fs.readFileSync(path.join(fixtureRoot,'expired-view.json'),'utf8'));
  const h=await context.setup(expired);await h.findButton('시장 이슈').click();
  assert.equal(h.nodes().filter(n=>n.tagName==='article').length,0);
  assert.match(context.disclosed(h.target),/기사 게시 보류/);
  assert.doesNotMatch(context.disclosed(h.target),/정상 분석 완료 · 0건/);
  const history=JSON.parse(fs.readFileSync(path.join(fixtureRoot,'history-view.json'),'utf8'));
  history.selectedSnapshot=history.snapshot.id;
  const old=await context.setup(history);await old.window.loadInvestmentEvidence(true,history.snapshot.id);await old.findButton('시장 이슈').click();
  assert.equal(old.nodes().filter(n=>n.tagName==='article').length,3);
});
