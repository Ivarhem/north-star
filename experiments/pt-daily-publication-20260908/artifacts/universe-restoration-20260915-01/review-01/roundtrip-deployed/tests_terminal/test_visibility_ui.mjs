import {test} from 'node:test';import assert from 'node:assert/strict';import fs from 'node:fs';import path from 'node:path';
import * as views from '../terminal/assets/views.js';
import {scopeTimeline,inputReason} from '../terminal/assets/components.js';
const f=JSON.parse(fs.readFileSync(path.join(process.env.PT_TERMINAL_FIXTURE,'fixture.json'),'utf8')),s=f.visibility_scenarios;
if(!s)throw Error('Generate fresh visibility fixture');
const text=h=>h.replace(/<[^>]*>/g,''),cards=h=>(h.match(/data-record=/g)||[]).length;
test('CR011 first 429 failure retains recommendation area before 298 articles, not a zero result',()=>{
 const html=views.overview(s.initial_failure);assert.equal(s.initial_failure.scopes.issues.records.length,298);
 const summary=html.slice(0,html.indexOf('data-content-scope="recommendations"'));
 assert.match(summary,/가격 자료를 받지 못해 추천 분석을 완료하지 못했어/);
 assert.match(summary,/최근 시도 실패/);assert.match(summary,/<dt>최근 시도 완료<\/dt><dd>09\. 13\. 17:10 KST/);
 assert.match(summary,/<dt>마지막 게시<\/dt><dd>없음<\/dd>/);
 assert.match(summary,/primary-cta" href="#evidence\?scope=recommendations"/);
 assert.doesNotMatch(summary,/조건 충족 0건|매수 대상 없음|관망 추천|traceback|synthetic-rate/);
 assert.ok(html.indexOf('data-content-scope="recommendations"')<html.indexOf('support-grid'));
 assert.equal(cards(html),3);assert.match(html,/미리보기 3건 \/ 전체 298건/);
 assert.equal(cards(views.browse(s.initial_failure,{scope:'recommendations'})),0);
 assert.match(views.browse(s.initial_failure,{scope:'recommendations'}),/가격 자료를 받지 못해/);
});
test('CR011 completion, original analysis, publication and unknown are distinct',()=>{
 const g=structuredClone(s.failed_preserved.scopes.recommendations);
 g.last_attempt.analysis_completed_at='2001-01-01T00:00:00Z';
 const t=scopeTimeline(g);assert.equal(t.attempt,'2026-09-13T08:10:09+00:00');assert.equal(t.publication,g.current.published_at);
 assert.notEqual(t.attempt,t.publication);assert.equal(scopeTimeline({}).publicationLabel,'미확인');
 assert.equal(scopeTimeline({current:null,last_attempt:null}).publicationLabel,'없음');
 assert.equal(scopeTimeline({last_attempt:{analysis_completed_at:'2001-01-01',run_completed_at:'2026-09-13T08:10:09+00:00'}}).attemptLabel,'미확인');
 const html=views.overview(s.failed_preserved);assert.match(html,/이전 게시 자료는 원래 시각과 유효 상태/);assert.match(text(html),/175 KRW/);
 assert.ok(html.includes('현재 유효 추천 1건'));assert.match(html,/최근 시도 실패/);
});
test('CR011 retry lower bound is not a schedule or assurance; news and price remain distinct',()=>{
 const html=views.overview(s.initial_failure);
 assert.match(html,/요청 제한 해제 기준 09\. 13\. 18:10 KST/);assert.match(html,/예약 시각이나 자동 복구 보장이 아니야/);
 assert.match(html,/시세 공급자 호출 제한 기록/);assert.doesNotMatch(html,/요청 제한으로 대기 중/);
 assert.doesNotMatch(html,/09\. 10\. 17:10|다음 실행.*18:10|자동 복구 완료/);
 assert.match(inputReason({reason:'provider_rate_limited',input_kind:'news'}),/^뉴스 공급자/);
 assert.match(inputReason({reason:'provider_rate_limited',input_kind:'price'}),/^시세 공급자/);
 assert.match(inputReason({reason:'provider_rate_limited'}),/시각 미확인/);
});
test('CR011 valid 1/2/3 recommendation previews precede support tiles and preserve price/source/detail',()=>{
 for(const n of [1,2,3]){
  const data=s['valid'+n],html=views.overview(data),start=html.indexOf('data-content-scope="recommendations"'),end=html.indexOf('support-grid');
  assert.ok(start<end);assert.equal(cards(html.slice(start,end)),n);
  for(const term of ['125 KRW / 주','175 KRW','100 KRW','연구 목표가','연구 손절가','2026-09-09 거래일','20거래일 종가 저점 기준'])assert.ok(text(html).includes(term),term);
  for(const r of data.scopes.recommendations.records){
   assert.ok(html.includes('#evidence/'+r.record_id+'?from=overview'));
   const detail=views.detail({...r,related:f.research_scenarios.detail.related});
   for(const term of ['반대 근거','원문과 시점','가격 출처','최초 기록 시각보다 엄격히 나중에'])assert.ok(detail.includes(term),term);
   assert.ok(detail.includes(r.sources[0].source_ref.replaceAll('&','&amp;')));
  }
 }
});
test('CR011 zero unknown expired retain the recommendation slot without fabricated prices',()=>{
 assert.match(views.overview(s.normal_zero),/조건 충족 0건/);
 assert.match(views.overview(s.unknown),/정상 0건 판정은 아니야/);
 for(const data of [s.normal_zero,s.unknown]){
  const html=views.overview(data),section=html.slice(html.indexOf('data-content-scope="recommendations"'),html.indexOf('support-grid'));
  assert.equal(cards(section),0);assert.doesNotMatch(section,/price-value|125|175/);
 }
 const expired=views.overview(s.expired);assert.doesNotMatch(expired,/현재 유효 추천 1건/);assert.match(text(expired),/175 KRW/);assert.match(expired,/이전 자료 · 만료/);
});
test('CR011 shared rendering retains evidence, performance, operations and old schedule boundaries',()=>{
 assert.match(views.browse(s.valid1,{scope:'recommendations',search:'SYNTH'}),/from=evidence%3Fscope%3Drecommendations%26search%3DSYNTH/);
 const perf=views.performance(f.performance);assert.match(perf,/실거래 수익이 아니야/);
 const ops=views.operations({items:[{state:'completed',process_returncode:0,semantic_status:'partial',next_execution_at:'2001-01-01T00:00:00Z'}]});
 assert.match(ops,/일부 완료/);assert.match(ops,/프로세스 종료/);assert.doesNotMatch(ops,/2001|예약 활성|자동 복구/);
 const css=fs.readFileSync(new URL('../terminal/assets/tokens.css',import.meta.url),'utf8');
 assert.match(css,/grid-auto-flow:column;grid-auto-columns:minmax\(0,1fr\)/);assert.match(css,/\.preview-cards\{grid-auto-flow:row\}/);
 assert.match(css,/\.price-value\{/);assert.match(css,/\.price-unit\{/);assert.doesNotMatch(css,/!important/);
});
