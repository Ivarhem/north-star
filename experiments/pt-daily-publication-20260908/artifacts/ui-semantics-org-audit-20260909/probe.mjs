// Pure function extraction only: no browser, fetch, server, storage or app startup.
import fs from 'node:fs';
import vm from 'node:vm';
import assert from 'node:assert/strict';
const root = new URL('../../', import.meta.url);
const source = fs.readFileSync(new URL('paper-trader/static/monitor.js',root),'utf8');
const ctx = {AGENT_STRATEGY_CATALOG:{}, out:{}, escapeHtml:String, pct:String, setHtml:(id,s)=>ctx.out[id]=s};
vm.createContext(ctx);
function take(name) {
  const start=source.indexOf(`function ${name}(`);
  const end=source.indexOf('\nfunction ', start+1);
  vm.runInContext(source.slice(start,end),ctx);
}
for(const name of ['normalizeAgentKey','humanizeAgentName','agentStrategyDescriptions','supervisorStatusClass','supervisorStatusLabel','isStrategyValidationWatchAgent','agentStatusBadge','lifecycleStateText','lifecyclePolicyText','queueEmptyText']) take(name);
const start=source.indexOf('function renderOrgBrief('), end=source.indexOf('\nconst monitorFetchers',start);
vm.runInContext(source.slice(start,end),ctx);
const labels=Object.fromEntries(['ok','watch','degraded','failed','failed_optional','partial','skipped','unknown'].map(s=>[s,ctx.agentStatusBadge(s)]));
assert.equal(labels.failed_optional.className,'neutral');
assert.equal(labels.failed_optional.label,'Failed Optional');
assert.equal(labels.skipped.label,'Skipped');
assert.equal(labels.partial.label,'Partial');
ctx.renderOrgBrief({axes:[{id:'work_queue',metrics:{open:2,manual_review:0,approval:0}}],domains:[{id:'governance',state:'ok'}]});
assert.match(ctx.out['org-axis-status'],/승인 0/);
assert.match(ctx.out['org-domain-summary'],/<strong>ok<\/strong>/);
assert.match(ctx.queueEmptyText({aggregation_status:'unknown',count:null}),/처리 대기 미확인/);
assert.match(ctx.queueEmptyText({aggregation_status:'ok',count:0}),/처리 대기 없음/);
const roles=ctx.agentStrategyDescriptions([{agent:'shadow_recommendations',status:'skipped',ended_at:'2026-09-08T22:26:00Z'}]);
assert.equal(roles[0].last_run,'2026-09-08T22:26:00Z');
console.log(JSON.stringify({mode:'offline_actual_UI_functions',assertions:'passed',labels,rendered:ctx.out,skip_metadata:roles[0]},null,2));
