import {test} from 'node:test';import assert from 'node:assert/strict';import fs from 'node:fs';import path from 'node:path';
import {performance} from '../terminal/assets/views.js';
const folder=process.env.PT_PAPER_SIMULATION_FIXTURE;
if(!folder)throw Error('Generate a fresh PT_PAPER_SIMULATION_FIXTURE first');
const f=JSON.parse(fs.readFileSync(path.join(folder,'paper-simulation.json'),'utf8'));
const render=x=>performance({items:[x]});
test('S1/S6 real projection renders paper accounting and meaningful cost values',()=>{
 const html=render(f.full);for(const text of ['합성 격리 · 실거래 아님','1,437','601.2','38.2','46.8','2,085','4.25%','모의 매수','모의 매도','가격 관측과 합성 모의 체결 평가'])assert.ok(html.includes(text),text);
 assert.match(html,/체결된 주문 \/ 체결 건수/);assert.equal(f.full.metrics.total_pnl,'85.000000');
});
test('S1 judgment evidence and original source times remain visible and traceable',()=>{
 const html=render(f.full);assert.match(html,/판단 근거/);assert.match(html,/원본 마감/);assert.match(html,/수집 확인/);assert.ok(html.includes(f.full.anchor.decision_id));assert.ok(html.includes(f.full.anchor.raw_hash));
 assert.ok(f.full.anchor.evidence.facts.length);assert.match(html,/원문 열기/);
});
test('S4 partial fills show requested quantity remaining and actual fee',()=>{
 const html=render(f.partial);assert.match(html,/일부 가정 체결/);assert.match(html,/10 \/ 6/);assert.match(html,/4주 × 100 · 비용 2/);assert.equal(f.partial.metrics.quantity,4);
});
test('S6 missing intermediate marks are unknown drawdown not zero',()=>{
 const html=render(f.gaps);assert.match(html,/중간 평가 시점 2개 미확인/);assert.match(html,/<dt>최대 낙폭<\/dt><dd>미확인<\/dd>/);assert.notEqual(f.gaps.metrics.equity,null);
});
test('S2 normal hold with zero orders is different from price failure and last-good',()=>{
 assert.match(render(f.hold),/정상 보류 · 주문 없음/);assert.match(render(f.hold),/기록된 모의 주문 0건/);
 const html=render(f.blocked);assert.match(html,/사용 가능한 가격 자료가 없어/);assert.match(html,/이전 유효 평가 보존: 총손익 85/);assert.match(html,/<dt>자산 합계 \/ 총손익<\/dt><dd>미확인 \/ 미확인<\/dd>/);
});
test('read-only simulation UI escapes source text and has no order submission controls',()=>{
 const v=structuredClone(f.full);v.anchor.evidence.title='<img src=x onerror=alert(1)>';
 const html=render(v);assert.match(html,/&lt;img/);assert.doesNotMatch(html,/<button|<form|onerror=alert\(1\)>/);
});
test('export actual renderer HTML with existing tokens; not an actual browser claim',()=>{
 const out=path.join(folder,'rendered');fs.mkdirSync(out,{recursive:true});const css=fs.readFileSync(new URL('../terminal/assets/tokens.css',import.meta.url),'utf8');
 for(const [name,value] of Object.entries(f)){if(name==='synthetic_only')continue;fs.writeFileSync(path.join(out,name+'.html'),`<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><style>${css}</style><main>${render(value)}</main></html>`);}
});
