import {test} from 'node:test';import assert from 'node:assert/strict';import fs from 'node:fs';import path from 'node:path';
import {performance} from '../terminal/assets/views.js';
const folder=process.env.PT_PAPER_REPEAT_FIXTURE;
if(!folder)throw Error('Generate a fresh PT_PAPER_REPEAT_FIXTURE first');
const f=JSON.parse(fs.readFileSync(path.join(folder,'paper-repeat.json'),'utf8'));
const render=p=>performance({items:[p]});
test('C1 actual repeat and simulation projections retain independent accounting',()=>{
 const html=performance({items:[f.full,f.simulation]});
 for(const text of ['합성 반복 실행','실제 예약 운용 아님','계획 처리 완료','최근 정상 회차: D3','모의 주문·잔고 평가','1,817','2,033','1.65%'])assert.ok(html.includes(text),text);
 assert.equal(f.simulation.metrics.total_pnl,'33.000000');assert.equal(f.full.open_orders,0);
});
test('C1 partial command processing is not terminal order completion',()=>{
 const html=render(f.partial);assert.equal(f.partial.open_orders,1);assert.match(html,/아직 남은 모의 주문/);assert.match(html,/정상 완료로 기록된 회차가 아직 없어/);
 assert.ok(!html.includes('계획 처리 완료'));
});
test('C1 waiting and price limit retain different explanations and last normal time',()=>{
 assert.match(render(f.waiting),/가격 입력 대기/);assert.match(render(f.blocked),/시세 공급자 호출 제한으로 대기 중/);
 assert.equal(f.waiting.current_cycle,'D1');assert.match(render(f.waiting),/D1 \/ 2 \/ 9/);
 assert.equal(f.blocked.last_normal_cycle.cycle_id,'D2');assert.equal(f.blocked.last_issue.event.reason,'provider_rate_limited');
 assert.match(render(f.blocked),/이후 정상 명령으로 지우지 않아/);
});
test('C1 recorded zero interventions is not zero observed management cost',()=>{
 const html=render(f.full);assert.match(html,/<dt>기록된 개입<\/dt><dd>0건<\/dd>/);
 assert.match(html,/<dt>관측된 개입 시간<\/dt><dd>미관측<\/dd>/);assert.match(html,/<dt>관측된 개입 비용<\/dt><dd>미관측<\/dd>/);
 assert.match(html,/가상 실행 범위/);assert.match(html,/실제 마지막 상태 관측/);
});
test('B2/C1 interrupted and recovered observations are distinct and readonly',()=>{
 assert.match(render(f.interrupted),/중단 · 복구 확인 필요/);assert.equal(f.recovered.recovery_attempts,1);
 assert.match(render(f.recovered),/<dt>실행 요청 \/ 복구 시도<\/dt><dd>2 \/ 1<\/dd>/);
 assert.doesNotMatch(render(f.full),/<form|<button|onclick=/);
 const evil=structuredClone(f.full);evil.plan_id='<script>bad()</script>';assert.ok(!render(evil).includes('<script>bad()'));
});
test('C2 export actual renderer HTML with existing tokens for operator geometry',()=>{
 const css=fs.readFileSync(new URL('../terminal/assets/tokens.css',import.meta.url),'utf8');
 for(const name of ['full','partial','waiting','blocked','interrupted','recovered']){
  const html=performance({items:name==='full'?[f.full,f.simulation]:[f[name]]});
  fs.writeFileSync(path.join(folder,name+'.html'),'<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>P2-A 합성 검사</title><style>'+css+'</style><body><main id="screen">'+html+'</main></body></html>');
 }
 assert.equal(fs.readdirSync(folder).filter(x=>x.endsWith('.html')).length,6);
});
