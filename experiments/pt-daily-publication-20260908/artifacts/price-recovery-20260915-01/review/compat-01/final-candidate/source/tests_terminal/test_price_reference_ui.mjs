import {test} from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import {overview,browse,detail} from '../terminal/assets/views.js';
import {priceSummary} from '../terminal/assets/components.js';
const f=JSON.parse(fs.readFileSync(path.join(process.env.PT_TERMINAL_FIXTURE,'fixture.json'),'utf8')).price_recovery;
const content=html=>html.replace(/<[^>]*>/g,'');
if(!f)throw Error('Generate fresh build_price_reference_fixture first');
test('actual acquired published price is visible in overview list and detail with unavailable levels',()=>{
  for(const html of [overview(f.current),browse(f.current,{scope:'recommendations'}),detail(f.detail)]){
    for(const text of ['합성 반도체 기업','SYNTH','분석가격','111 KRW / 주','가격 기준일','2026-09-08 거래일','목표가','손절가','연구 가격 기준 미확인'])assert.ok(content(html).includes(text),text);
  }
  const html=detail(f.detail);for(const text of ['분석 완료','2026-09-08T00:00:00+00:00','2026-09-08T06:30:00+00:00','2026-09-09T04:00:00+00:00',f.detail.price_reference.raw_hash,'현재 시세나 실제 체결가격이 아니야'])assert.ok(content(html).includes(text),text);
});
test('expiry and failed-latest preserve original prices; confirmed zero does not show old prices',()=>{
  assert.match(overview(f.past),/이전 자료 · 만료/);assert.doesNotMatch(overview(f.past),/현재 유효 추천 1건/);
  assert.match(content(overview(f.past)),/111 KRW/);assert.match(overview(f.last_good),/이전 게시 자료는 원래 시각/);
  assert.match(overview(f.zero),/조건 충족 0건/);assert.doesNotMatch(content(overview(f.zero)),/111 KRW/);
  assert.match(overview(f.failed),/추천 판단 대기/);assert.match(overview(f.failed),/공급자 호출 제한/);
  assert.doesNotMatch(content(overview(f.failed)),/111 KRW|조건 충족 0건/);
});
test('legacy missing projection never guesses a price from an unrelated source or title',()=>{
  const r=structuredClone(f.detail);delete r.price_reference;r.title='가짜 목표 999';
  const html=priceSummary(r);assert.match(html,/당시 산출 기록 없음/);assert.doesNotMatch(html,/111|999/);
});
test('date-only retains date and tiny positive prices do not display as zero',()=>{
  const r=structuredClone(f.detail);Object.assign(r.price_reference,{precision:'date',provider_at:null,session_close_at:null,analysis_price:0.0000001});
  const html=priceSummary(r);assert.match(html,/2026-09-08 거래일/);assert.doesNotMatch(html,/00:00|0 KRW/);
  assert.match(content(html),/1e-7 KRW/);
});
test('source name escapes markup and readonly renderer never requests a quote',()=>{
  const r=structuredClone(f.detail);r.price_reference.name='<img src=x onerror=alert(1)>';
  assert.doesNotMatch(priceSummary(r),/<img/);assert.match(priceSummary(r),/&lt;img/);
  assert.ok(detail(r).includes('반대 근거'));
});
