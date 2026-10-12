import fs from 'node:fs';
import vm from 'node:vm';
import test from 'node:test';
import assert from 'node:assert/strict';
const source=fs.readFileSync(new URL('../static/monitor.js',import.meta.url),'utf8');
function context(){
  const nodes={};
  const ctx={AGENT_STRATEGY_CATALOG:{},setHtml:(id,s)=>nodes[id]=s,escapeHtml:String,pct:String};
  vm.createContext(ctx);
  vm.runInContext(source.slice(source.indexOf('function fmtDateTimeShort('),source.indexOf('function fundLeagueAsOfView(')),ctx);
  for(const name of ['normalizeAgentKey','humanizeAgentName','agentStrategyDescriptions','supervisorStatusClass','supervisorStatusLabel','isStrategyValidationWatchAgent','agentStatusBadge']){
    const a=source.indexOf(`function ${name}(`),b=source.indexOf('\nfunction ',a+1);
    vm.runInContext(source.slice(a,b),ctx);
  }
  vm.runInContext(source.slice(source.indexOf('function lifecycleStateText('),source.indexOf('const monitorFetchers')),ctx);
  return {ctx,nodes};
}
test('actual domain/approval renderer preserves distinct populations and health',()=>{
  const {ctx,nodes}=context();
  ctx.renderOrgBrief({axes:[{id:'work_queue',metrics:{open:2,ledger_pending_approval_count:2,new_approval_request_count:0}}],domains:[{id:'governance',state:'failed',health_summary:'건강점수 58 · 무결성 문제 6'}]});
  assert.match(nodes['org-axis-status'],/원장 승인 대기 2.*이번 검사 신규 승인 요구 0/);
  assert.match(nodes['org-domain-summary'],/감독·무결성.*검사 실패.*건강점수 58 · 무결성 문제 6/);
  ctx.renderOrgBrief({axes:[{id:'work_queue',metrics:{}}]});
  assert.match(nodes['org-axis-status'],/원장 승인 대기 미확인.*신규 승인 요구 미확인/);
});
test('semantic failure with process exit zero is not flattened into quality degradation',()=>{
  const {ctx}=context();
  const row=ctx.agentStrategyDescriptions([{agent:'paper_trader_integrity',status:'degraded',returncode:0,process_status:'succeeded',semantic_status:'failed',ended_at:'2026-09-08T22:26:03Z'}])[0];
  assert.equal(row.status,'failed');assert.equal(row.process_status,'succeeded');
  assert.equal(ctx.agentStatusBadge(row.status).className,'bad');
  assert.equal(ctx.agentStatusBadge(row.status).label,'실패');
});
test('skip is policy evaluation rather than last actual execution and labels remain Korean',()=>{
  const {ctx}=context();
  const row=ctx.agentStrategyDescriptions([{agent:'shadow_recommendations',status:'skipped',process_status:'not_executed',semantic_status:'not_evaluated',ended_at:'2026-09-08T22:15:00Z',execution_policy:'default_off',skip_reason:'기본 실행 제외'}])[0];
  assert.equal(row.last_run,undefined);assert.equal(row.state_recorded_at,'2026-09-08T22:15:00Z');assert.equal(row.skip_reason,'기본 실행 제외');
  for(const [state,label,color] of [['failed_optional','선택 단계 실행 실패','bad'],['partial','부분 완료','warn'],['skipped','이번 회차 실행 제외','neutral'],['unknown','미확인','neutral'],['watch','관찰','info']]){
    assert.equal(ctx.agentStatusBadge(state).label,label);assert.equal(ctx.agentStatusBadge(state).className,color);
  }
});
test('actual failed-integrity composition cannot claim all protections passed in the headline',()=>{
  const {ctx,nodes}=context();
  const fixture=JSON.parse(fs.readFileSync(new URL('../../artifacts/recovery/ui-state.json',import.meta.url),'utf8'));
  ctx.renderOrgBrief(fixture.brief);
  const html=nodes['org-brief-headline'],visible=html.split('<details>')[0];
  assert.match(visible,/필수 단계 검사 통과/);assert.match(visible,/무결성 실패/);assert.match(visible,/게시 보류/);
  assert.doesNotMatch(visible,/필수 보호 통과|\d{4}-\d\d-\d\dT/);
  assert.match(visible,/KST/);assert.ok(html.includes(fixture.brief.state_model.last_attempt.completed_at));
  ctx.renderOrgBrief({state_model:{result:{}}});
  assert.match(nodes['org-brief-headline'],/필수 단계 검사 미확인.*무결성 미확인.*쓰기 확인 미확인/);
  assert.equal(ctx.lifecycleTimeText('2026-09-08'),'2026-09-08');
  assert.equal(ctx.lifecycleTimeText('2026-09-08T22:15:00'),'시각대 미확인');
});
