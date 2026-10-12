import {test} from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import {overview,browse,detail} from '../terminal/assets/views.js';
const root=process.env.PT_KIS_FIXTURE;
if(!root)throw Error('Generate build_kis_fixture in a new isolated folder first');
const f=JSON.parse(fs.readFileSync(path.join(root,'fixture.json'),'utf8'));
const text=s=>s.replace(/<[^>]*>/g,'');
test('KIS actual stored references render date-only original and unknown corporate actions',()=>{
  assert.equal(f.synthetic,true);
  for(const r of f.details){
    const html=detail(r),visible=text(html);
    for(const expected of [r.symbol,'125 '+r.price_reference.currency,'2026-09-09 거래일','기업행위·종가 비교 가능 여부 미확인','연구 목표가','연구 손절가','가격 출처','공급자 원래 시각미제공','반대 근거',r.price_reference.raw_hash])assert.ok(visible.includes(expected),expected);
    assert.ok(html.includes('openapi.koreainvestment.com:9443'));
    assert.equal(r.price_reference.provider_at,null);
    assert.equal(r.price_reference.target_price,null);
    assert.equal(r.price_reference.stop_price,null);
  }
  for(const html of [overview(f.current),browse(f.current,{scope:'recommendations'})]){
    for(const expected of ['NVDA','005930.KS','분석가격','기업행위·종가 비교 가능 여부 미확인'])assert.ok(text(html).includes(expected),expected);
  }
});
test('KIS normal zero and failure with retained prices remain distinct',()=>{
  assert.match(overview(f.zero),/조건 충족 0건/);
  assert.doesNotMatch(text(overview(f.zero)),/125 KRW|125 USD/);
  assert.ok(text(overview(f.failed_last_good)).includes('125 KRW'));
  assert.equal(f.failed_last_good.scopes.recommendations.last_attempt.outcome,'failed');
});
