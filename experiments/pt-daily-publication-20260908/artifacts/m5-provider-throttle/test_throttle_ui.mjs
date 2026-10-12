import {test} from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import {scopePanel} from '../../paper-trader/terminal/assets/components.js';
import {overview,performance} from '../../paper-trader/terminal/assets/views.js';
const folder=process.env.PT_THROTTLE_FIXTURE;
if(!folder)throw Error('Set PT_THROTTLE_FIXTURE to a freshly generated synthetic folder');
const data=JSON.parse(fs.readFileSync(path.join(folder,'fixture.json'),'utf8')).scenarios;
test('unknown provider wait uses explicit application wait and Korean price label',()=>{
 const html=scopePanel(data.price_default.overview.scopes.recommendations);
 assert.match(html,/시세 공급자 호출 제한으로 대기 중/);assert.match(html,/공급자 대기 시각 미확인 · 앱 기본 대기 기준/);assert.match(html,/18:10 KST/);
 assert.doesNotMatch(html,/분석을 마쳤고 해당하는 항목은 0건/);
});
test('delta Retry-After keeps provider instruction distinct from application default',()=>{
 const html=scopePanel(data.price_delta.overview.scopes.gainers);
 assert.match(html,/공급자 안내 대기 기준 09\. 09\. 17:12 KST/);assert.doesNotMatch(html,/앱 기본 대기/);
});
test('HTTP-date feed limit is news only while price analysis remains published',()=>{
 const html=scopePanel(data.news_date.overview.scopes.issues);
 assert.match(html,/뉴스 공급자 호출 제한으로 대기 중/);assert.match(html,/18:10 KST/);assert.doesNotMatch(html,/시세 공급자 호출 제한/);
 const rec=data.news_date.overview.scopes.recommendations;assert.equal(rec.state,'published');assert.doesNotMatch(scopePanel(rec),/공급자 호출 제한/);
 assert.doesNotMatch(performance(data.news_date.performance),/공급자 호출 제한/);
});
test('price failure allows independently published RSS and is not normal zero',()=>{
 assert.equal(data.price_default.overview.scopes.issues.state,'published');assert.ok(data.price_default.overview.scopes.issues.records.length);
 assert.doesNotMatch(scopePanel(data.price_default.overview.scopes.issues),/공급자 호출 제한/);
 assert.equal(data.price_default.overview.scopes.recommendations.last_attempt.outcome,'failed');
});
test('limited current inputs keep prior return and original recommendation publication',()=>{
 const p=data.preserved.performance.items[0];assert.equal(p.state,'partial');assert.equal(p.new_decisions,0);
 const observed=p.rows.find(r=>r.state==='observed'),waiting=p.rows.find(r=>r.state==='waiting');
 assert.ok(Math.abs(observed.net_return_pct-4.8)<=1e-12);assert.equal(waiting.net_return_pct,null);
 const html=performance(data.preserved.performance);assert.match(html,/4\.80%/);assert.match(html,/시세 공급자 호출 제한으로 대기 중/);assert.match(html,/이전 모의 결과 보존/);
 assert.equal(data.preserved.overview.scopes.recommendations.state,'last_good');assert.match(overview(data.preserved.overview),/이전 게시의 원래 시각을 유지/);
});
test('first failed price acquisition does not fabricate a zero return',()=>{
 const html=performance(data.price_default.performance);assert.match(html,/시세 공급자 호출 제한으로 대기 중/);assert.doesNotMatch(html,/0\.00%|모의 판단 0건/);
 assert.deepEqual(data.price_default.performance.items[0].rows,[]);
});
test('export actual renderer with unchanged tokens for optional operator visual inspection',()=>{
 const out=path.join(folder,'rendered');fs.mkdirSync(out,{recursive:true});const css=fs.readFileSync(new URL('../../paper-trader/terminal/assets/tokens.css',import.meta.url),'utf8');
 for(const [name,d] of Object.entries(data))fs.writeFileSync(path.join(out,name+'.html'),`<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><style>${css}</style><main>${overview(d.overview)}${performance(d.performance)}</main></html>`);
});
