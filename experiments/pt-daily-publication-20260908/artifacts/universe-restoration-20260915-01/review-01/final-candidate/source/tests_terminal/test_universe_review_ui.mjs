import {test} from 'node:test';import assert from 'node:assert/strict';import fs from 'node:fs';import path from 'node:path';
import {overview,detail} from '../terminal/assets/views.js';
const f=JSON.parse(fs.readFileSync(path.join(process.env.PT_UNIVERSE_REVIEW_FIXTURE,'fixture.json'),'utf8'));
test('official risk reasons and alphanumeric recommendation remain distinct',()=>{
 const html=overview(f.review_current);
 assert.match(html,/관리종목 1/);assert.match(html,/정리매매 1/);
 const rec=f.review_details.find(r=>r.scope==='recommendations'&&r.symbol==='0120G0.KS');assert.ok(rec);
 const d=detail(rec);for(const value of ['0120G0.KS','공식신규기업','분석가격','연구 목표가','연구 손절가','원문과 시점'])assert.ok(d.includes(value),value);
 assert.ok(!f.review_details.some(r=>r.symbol==='008290.KS'));
});
test('actual new KR US and retained manual name links render in both directions',()=>{
 const issue=f.review_details.find(r=>r.scope==='issues');assert.ok(issue);
 assert.deepEqual(new Set(issue.entities.map(r=>r.symbol)),new Set(['0120G0.KS','NEWCO','000101.KQ']));
 assert.match(detail(issue),/연결된 분석/);
 for(const symbol of ['0120G0.KS','NEWCO']){
  const rec=f.review_details.find(r=>r.scope==='recommendations'&&r.symbol===symbol);
  assert.ok(detail(rec).includes(issue.record_id));assert.ok(detail(issue).includes(rec.record_id));
 }
 assert.equal(f.review_mapping.binding.run_id,'news-review');
 assert.ok(f.review_mapping.companies.some(r=>r.registry_evidence?.official_names.includes('Distinct New Company')));
});
