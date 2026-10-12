// Dependency-free DOM insertion contract; not a browser/layout claim.
import fs from 'node:fs';
import {createHash} from 'node:crypto';
import vm from 'node:vm';
import assert from 'node:assert/strict';
import test from 'node:test';
const source=fs.readFileSync(new URL('../static/monitor.js',import.meta.url),'utf8');
const functions=source.slice(source.indexOf('function lifecycleStateText('),source.indexOf('const monitorFetchers'));
function render(brief){
  const nodes={};const escapeHtml=v=>String(v).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
  const ctx={setHtml:(id,html)=>nodes[id]=html,escapeHtml,pct:x=>String(x)};
  vm.runInNewContext(source.slice(source.indexOf('function fmtDateTimeShort('),source.indexOf('function fundLeagueAsOfView(')),ctx);
  vm.runInNewContext(functions,ctx);ctx.renderOrgBrief(brief);return nodes;
}
test('empty/failed aggregation cannot render confirmed zero',()=>{
  for(const brief of [{},{queue_state:{aggregation_status:'unknown',count:0}},{queue_state:{aggregation_status:'failed',count:null}}]){
    const n=render(brief);assert.match(n['org-priority-findings'],/실제 처리 대기 미확인/);
    assert.doesNotMatch(n['org-priority-findings'],/실제 처리 대기 없음/);
    assert.match(n['org-priority-findings'],/마지막 유효 결과 미확인.*다음 실행 미확인.*상태 집계 결과 확인/);
  }
});
test('only successful zero aggregation renders no pending',()=>{
  const n=render({queue_state:{aggregation_status:'ok',count:0,reason:'집계 성공',last_valid_at:'2026-09-08T08:31:56Z'}});
  assert.match(n['org-priority-findings'],/실제 처리 대기 없음/);
});
test('later failed attempt remains visible alongside zero prior recommendation count and historical success',()=>{
  const state={status:'failed',status_version:'synthetic-v1',last_attempt:{completed_at:'2026-09-08T18:15:03+09:00'},
    last_valid_result:{completed_at:'2026-09-08T08:31:56Z'},result:{recommendation_count:0,required_gates:'blocked',publication:'blocked'}};
  const text=render({state_model:state})['org-brief-headline'];
  assert.match(text,/마지막 시도: 실패.*KST.*추천 0.*마지막 유효 결과.*자료 기준 미확인/);
  assert.match(text,/<summary>정확한 원래 시각<\/summary>.*18:15:03.*08:31:56/);
  assert.doesNotMatch(text.split('<details>')[0],/2026-09-08T/);
});
test('unknown count and hostile empty-state reason are rendered safely',()=>{
  const n=render({queue_state:{reason:'<script>pwned()</script>'},axes:[{id:'work_queue',metrics:{open:null}}]});
  assert.match(n['org-axis-status'],/실제 대기 미확인/);assert.doesNotMatch(n['org-priority-findings'],/<script>/);
  assert.match(n['org-priority-findings'],/&lt;script&gt;/);
});
test('all existing tabs and both monitor URLs retain same HTML',()=>{
  const a=fs.readFileSync(new URL('../static/monitor.html',import.meta.url),'utf8');
  const b=fs.readFileSync(new URL('../static/monitor-mobile-live.html',import.meta.url),'utf8');
  assert.equal(a,b);
  const token='sha256-'+createHash('sha256').update(fs.readFileSync(new URL('../static/monitor.js',import.meta.url))).digest('hex').slice(0,16);
  assert.ok(a.includes(`src="./static/monitor.js?v=${token}"`));
  for(const tab of ['overview','org','evidence'])assert.ok(a.includes(tab));
});
test('operating card cannot replace a later failure with quality-gated success',()=>{
  const start=source.indexOf('function currentOrgOperatingState('),end=source.indexOf('function guardianProposalState(',start);
  const ctx={lifecycleStateText:()=> 'fixture'};vm.runInNewContext(source.slice(start,end),ctx);
  const state=ctx.currentOrgOperatingState({status:'failed',state_model:{status:'failed',result:{recommendation_count:10,runtime_writer_audit:{unexpected_count:0}}},after:{strategy_status:{active:0}}});
  assert.equal(state.label,'failed');assert.equal(state.qualityGated,false);
  const empty=ctx.currentOrgOperatingState({});assert.equal(empty.recCount,null);assert.equal(empty.writerOk,false);
});
test('feature lifecycle displayed from API policy, independent of file absence',()=>{
  const text=render({state_model:{feature_policies:{shadow_recommendations:{lifecycle:'default_off',reason:'existing policy reason'}}}})['org-brief-headline'];
  assert.match(text,/shadow_recommendations: 기본 실행 제외 · existing policy reason/);
});
