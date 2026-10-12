import {test} from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import {overview,browse,detail} from '../terminal/assets/views.js';
const root=process.env.PT_KIS_RESEARCH_FIXTURE;
if(!root)throw Error('Generate build_kis_research_fixture in a NEW isolated folder');
const f=JSON.parse(fs.readFileSync(path.join(root,'fixture.json'),'utf8'));
const text=s=>s.replace(/<[^>]*>/g,'');
test('KR/US actual projected plans render numeric research values and adjusted basis in all three views',()=>{
 assert.equal(f.synthetic,true);assert.equal(f.details.length,2);
 for(const r of f.details){
  const p=r.research_price_plan;
  assert.deepEqual([p.P,p.S,p.T],[125,100,175]);
  for(const html of [overview(f.current),browse(f.current,{scope:'recommendations'}),detail(r)]){
   for(const x of [r.symbol,'분석가격','125 '+r.price_reference.currency,'연구 목표가','175 '+r.price_reference.currency,'연구 손절가','100 '+r.price_reference.currency,'2026-09-09 거래일','KIS 수정종가 기준','손익비 2:1 연구 시나리오'])assert.ok(text(html).includes(x),x);
  }
 }
});
test('detail retains unknown coverage, first binding, source hash and research-only limitations',()=>{
 for(const r of f.details){
  const html=text(detail(r));
  for(const x of ['기업행사 전체 반영 여부는 미확인','배당 처리·조정 방식과 지연','실주문 가격도 아니야','추천 선정이나 주문에 사용하지 않아','엄격히 나중에 마감',r.research_price_plan.generated_at,r.price_reference.raw_hash])assert.ok(html.includes(x),x);
 }
});
test('original price plans keep unavailable labels and never borrow adjusted levels',()=>{
 const html=text(overview(f.original));
 assert.ok(html.includes('연구 목표가'));assert.ok(html.includes('연구 손절가'));
 assert.ok(html.includes('기업행위·종가 비교 가능 여부 미확인'));
 assert.ok(!html.includes('175 KRW'));assert.ok(!html.includes('175 USD'));
 for(const r of f.original.scopes.recommendations.records)assert.equal(r.price_reference.target_price,null);
});
