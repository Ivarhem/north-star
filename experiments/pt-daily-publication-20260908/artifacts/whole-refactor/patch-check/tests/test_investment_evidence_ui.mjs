// DOM behavior and safe insertion tests. This is NOT browser/visual QA.
import vm from 'node:vm';
import fs from 'node:fs';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import assert from 'node:assert/strict';
import test from 'node:test';

const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const fixture=JSON.parse(fs.readFileSync(path.join(root,'../artifacts/smoke/view.json'),'utf8'));
const script=fs.readFileSync(path.join(root,'static/investment-evidence.js'),'utf8');
function all(node){return [node,...node.children.flatMap(all)];}
// Structural disclosure model, not layout/rendering or keyboard emulation.
function disclosed(node){return node.hidden?'':node._text+(node.tagName==='details'&&!node.open?node.children.filter(n=>n.tagName==='summary'):node.children).map(disclosed).join('\n');}
const cardOf=h=>h.nodes().find(n=>n.tagName==='article');
async function setup(initialFixture = fixture, failInitially = false, hasCanonicalScopes = false) {
  class Node {
    constructor(tag){this.tagName=tag;this.children=[];this.listeners={};this.attributes={};this.dataset={};this._text='';this.open=false;}
    set textContent(v){this.children=[];this._text=String(v);}get textContent(){return this._text+this.children.map(c=>c.textContent).join('');}
    set innerHTML(_){throw new Error('Unsafe HTML insertion');}
    append(...nodes){this.children.push(...nodes);}prepend(n){this.children.unshift(n);}replaceChildren(...nodes){this._text='';this.children=nodes;}
    setAttribute(k,v){this.attributes[k]=String(v);}addEventListener(k,f){(this.listeners[k]??=[]).push(f);}
    async click(){for(const f of this.listeners.click||[])await f({target:this});}
    async change(){for(const f of this.listeners.change||[])await f({target:this});}
  }
  const target=new Node('main');let payload=structuredClone(initialFixture),fail=failInitially,tab='evidence';const requests=[];
  const scopeButtons=hasCanonicalScopes?['recommendations','issues','gainers'].map(key=>{const n=new Node('button');n.dataset.todayScope=key;return n;}):[];
  const document={createElement:t=>new Node(t),getElementById:id=>id==='investment-evidence-content'?target:null,
    querySelector:selector=>selector.includes('root-path')?{content:'/paper-trader'}:null,querySelectorAll:s=>s==='[data-today-scope]'?scopeButtons:[],addEventListener:()=>{}};
  const window={};
  const context={document,window,URL,console,location:{hash:''},switchMonitorTab:value=>{tab=value;},fetch:async(url,options)=>{
    requests.push({url,options});return {ok:!fail,status:fail?503:200,json:async()=>structuredClone(payload)};
  }};
  vm.runInNewContext(script,context,{timeout:2000});await window.loadInvestmentEvidence();
  const findButton=label=>all(target).find(n=>n.tagName==='button'&&n.textContent.startsWith(label));
  return {target,window,requests,context,findButton,scopeButtons,nodes:()=>all(target),setPayload:p=>{payload=p;},fail:()=>{fail=true;},getTab:()=>tab};
}
test('canonical scopes replace duplicate visible controls while legacy shortcuts still select',async()=>{
  const h=await setup(fixture,false,true);
  const aliases=h.nodes().filter(n=>n.dataset.evidenceScope);assert.equal(aliases.length,3);assert.ok(aliases.every(n=>n.hidden));
  assert.equal(h.scopeButtons.filter(n=>n.attributes['aria-pressed']==='true')[0].dataset.todayScope,'recommendations');
  await h.findButton('시장 이슈').click();
  assert.equal(h.scopeButtons.filter(n=>n.attributes['aria-pressed']==='true')[0].dataset.todayScope,'issues');
  assert.ok(h.nodes().filter(n=>n.dataset.evidenceScope).every(n=>n.hidden));
  const standalone=await setup();assert.equal(standalone.nodes().filter(n=>n.dataset.evidenceScope&&!n.hidden).length,3);
});
test('normal global status is compact but one disclosure retains original clocks and per-result evidence',async()=>{
  const h=await setup(),top=h.nodes().find(n=>n.className==='ie-status');
  assert.equal(top.children.filter(n=>n.tagName==='p').length,1);
  assert.doesNotMatch(disclosed(top),/마지막 유효 성공|추천 근거 게시/);
  const d=top.children.find(n=>n.tagName==='details');d.open=true;
  assert.ok(disclosed(top).includes(fixture.status.last_successful_at));assert.ok(disclosed(top).includes(fixture.snapshot.generated_at));
  const r=fixture.snapshot.records.find(r=>r.scope==='recommendations'),card=cardOf(h);
  assert.match(disclosed(card),/자료 기준.*분석 시각/s);assert.match(disclosed(card),/반대·약화 근거/);
  assert.match(disclosed(card),/재검토 조건/);assert.ok(card.textContent.includes(r.analysis_generated_at));
});
test('dirty market explains generic zero and one retained card; independent scenarios preserve exact expectations',async()=>{
  const rich=JSON.parse(fs.readFileSync(path.join(root,'../artifacts/ui-fixture/view.json'),'utf8'));
  const zero=structuredClone(rich);zero.snapshot.records=zero.snapshot.records.filter(r=>r.scope!=='recommendations');delete zero.scope_snapshots;delete zero.scope_publications;
  zero.status.state='updated';zero.status.current_usable=true;zero.status.coverage.recommendations={state:'empty',current_usable:true,inputs:{}};
  const dirty=await setup(rich);const select=dirty.nodes().find(n=>n.attributes['aria-label']==='분석 시장');select.value='KR';await select.change();
  dirty.setPayload(zero);await dirty.window.loadInvestmentEvidence(true);
  assert.doesNotMatch(disclosed(dirty.target),/조건을 충족한 추천 없음/);
  const failed=structuredClone(rich);failed.status.state='failed';failed.status.current_usable=false;
  dirty.setPayload(failed);await dirty.window.loadInvestmentEvidence(true);assert.equal(dirty.nodes().filter(n=>n.tagName==='article').length,1);
  const cleanZero=await setup(zero);assert.match(disclosed(cleanZero.target),/조건을 충족한 추천 없음/);assert.equal(cleanZero.nodes().filter(n=>n.tagName==='article').length,0);
  const cleanFailed=await setup(failed);cleanFailed.fail();await cleanFailed.window.loadInvestmentEvidence(true);
  assert.equal(cleanFailed.nodes().filter(n=>n.tagName==='article').length,2);assert.match(disclosed(cleanFailed.target),/조회 실패/);
});
test('Korean technical facts, source times, counters, root-path and read-only fetch',async()=>{
  const h=await setup();assert.match(h.target.textContent,/MFI: 84/);assert.match(h.target.textContent,/단일 DX/);
  assert.match(h.target.textContent,/사후 맥락/);assert.match(h.target.textContent,/모델 0회/);
  assert.equal(h.requests[0].url,'/paper-trader/api/investment-evidence');assert.equal(h.requests[0].options.credentials,'same-origin');
  assert.equal(h.nodes().filter(n=>n.tagName==='article').length,1);
});
test('rich UI fixture retains all six records, units, sources, formulas and exact raw data',async()=>{
  const rich=JSON.parse(fs.readFileSync(path.join(root,'../artifacts/ui-fixture/view.json'),'utf8'));
  const h=await setup(rich);
  for(const scope of ['recommendations','issues','gainers']) {
    h.window.selectInvestmentEvidenceScope(scope);
    const cards=h.nodes().filter(n=>n.tagName==='article');assert.equal(cards.length,2);
    for(const card of cards) {
      assert.match(disclosed(card),/반대·약화 근거/);assert.match(disclosed(card),/재검토 조건/);
      const raw=card.children.find(n=>n.className==='ie-raw-audit');assert.ok(raw);raw.open=true;
      const data=JSON.parse(raw.children.find(n=>n.tagName==='pre').textContent);
      assert.deepEqual(data.record,rich.snapshot.records.find(r=>r.id===card.dataset.evidenceId));
      const full=card.children.find(n=>n.className==='ie-evidence-audit');full.open=true;
      for(const t of data.record.technical_observations || []) {assert.ok(disclosed(full).includes(t.period_and_basis));assert.ok(disclosed(full).includes(String(t.value)));}
    }
  }
  assert.equal(h.requests.length,1,'scope presentation reuses the loaded result');
});
test('related analysis return preserves explicit market, ticker and scope',async()=>{
  const rich=JSON.parse(fs.readFileSync(path.join(root,'../artifacts/ui-fixture/view.json'),'utf8'));
  const h=await setup(rich);
  let market=h.nodes().find(n=>n.attributes['aria-label']==='분석 시장');market.value='KR';await market.change();
  const ticker=h.nodes().find(n=>n.attributes['aria-label']==='정확한 티커');ticker.value='005930.KS';await ticker.change();
  const original=h.nodes().filter(n=>n.tagName==='article').map(n=>n.dataset.evidenceId);assert.equal(original.length,1);
  await h.findButton('연관 이슈:').click();assert.match(disclosed(cardOf(h)),/시장 이슈/);
  await h.findButton('이전 분석 목록으로 돌아가기').click();
  assert.equal(h.nodes().find(n=>n.attributes['aria-label']==='분석 시장').value,'KR');
  assert.equal(h.nodes().find(n=>n.attributes['aria-label']==='정확한 티커').value,'005930.KS');
  assert.deepEqual(h.nodes().filter(n=>n.tagName==='article').map(n=>n.dataset.evidenceId),original);
});
test('explicit market filter does not infer market from a ticker',async()=>{
  const p=structuredClone(fixture);for(const r of p.snapshot.records){delete r.market;if(r.source_time)r.source_time.market=null;}
  const h=await setup(p);const select=h.nodes().find(n=>n.attributes['aria-label']==='분석 시장');select.value='KR';await select.change();
  assert.equal(h.nodes().filter(n=>n.tagName==='article').length,0);assert.doesNotMatch(h.target.textContent,/조건을 충족한 추천 없음/);
});
test('first fetch failure exposes a retry control without fake success',async()=>{
  const h=await setup(fixture,true);
  assert.ok(h.findButton('다시 조회'));assert.match(h.target.textContent,/조회 실패/);
  assert.equal(h.nodes().filter(n=>n.tagName==='article').length,0);
  assert.doesNotMatch(h.target.textContent,/조건을 충족한 추천 없음/);
});
test('three scopes connect and exact symbol filtering excludes substring matches',async()=>{
  const h=await setup();await h.findButton('연관 이슈:').click();assert.match(h.target.textContent,/중요도 91/);
  await h.findButton('급등 관측 005930.KS').click();assert.match(h.target.textContent,/상승 원인은 미확인/);
  h.window.openInvestmentEvidence('005930');assert.equal(h.nodes().filter(n=>n.tagName==='article').length,0);
  h.window.openInvestmentEvidence('005930.KS');assert.equal(h.nodes().filter(n=>n.tagName==='article').length,1);
  await h.findButton('현재 추천 상세로 이동').click();assert.equal(h.getTab(),'overview');
});
test('untrusted title URL correction note render as text, never HTML',async()=>{
  const h=await setup(),p=structuredClone(fixture);const hostile='<img src=x onerror="globalThis.pwned=1">';
  p.snapshot.sources[0].title=hostile;p.snapshot.sources[0].url='javascript:alert(1)';
  p.corrections=[{target_id:p.snapshot.records.find(r=>r.scope==='recommendations').id,note:hostile,author:'fixture',recorded_at:'2026-09-08'}];
  h.setPayload(p);await h.window.loadInvestmentEvidence(true);
  assert.ok(h.target.textContent.includes(hostile));assert.equal(h.nodes().filter(n=>n.tagName==='img').length,0);
  assert.equal(h.nodes().filter(n=>n.tagName==='a').length,0);assert.equal(h.context.pwned,undefined);
});
test('failed HTTP keeps displayed results and explicit stale warning',async()=>{
  const h=await setup();h.fail();await h.window.loadInvestmentEvidence(true);
  assert.equal(h.nodes().filter(n=>n.tagName==='article').length,1);assert.match(h.target.textContent,/조회 실패.*이전에 조회한 화면을 보존/s);
});
test('failed stage, partial scope and not-run have distinct messages',async()=>{
  const h=await setup(),p=structuredClone(fixture);p.status.state='failed';h.setPayload(p);await h.window.loadInvestmentEvidence(true);
  assert.match(h.target.textContent,/최근 분석 실패/);assert.match(h.target.textContent,/전체 완료본/);
  p.status.state='partial';p.status.coverage.issues.state='unavailable';h.setPayload(p);await h.window.loadInvestmentEvidence(true);
  assert.match(h.target.textContent,/입력 미확보\/불완전/);
  h.setPayload({status:{state:'not_run'},snapshot:null,history:[],corrections:[]});await h.window.loadInvestmentEvidence(true);
  assert.match(h.target.textContent,/아직 실행하지 않음/);assert.equal(h.nodes().filter(n=>n.tagName==='article').length,0);
});
test('history control requests immutable snapshot using encoded query',async()=>{
  const h=await setup();await h.window.loadInvestmentEvidence(true,fixture.snapshot.id);
  assert.equal(h.requests.at(-1).url,'/paper-trader/api/investment-evidence?snapshot_id='+fixture.snapshot.id);
});
test('research-only and original vs retrospective rationale are explicitly separated',async()=>{
  const h=await setup(),p=structuredClone(fixture),r=p.snapshot.records.find(r=>r.scope==='recommendations');
  Object.assign(r,{record_kind:'research_watch',recommended_at:null,candidate_observed_at:'2026-09-08T12:00:00Z',gate_reasons:['검증 gate 미통과'],reason:'나중 사유',rationale_status:'retrospective_revision'});
  r.original_rationale.reason='처음 수집한 사유';
  h.setPayload(p);await h.window.loadInvestmentEvidence(true);
  assert.match(h.target.textContent,/연구 관찰 전용 · 승인 추천 아님/);
  assert.match(h.target.textContent,/최초 수락 사유.*처음 수집한 사유/);
  assert.match(h.target.textContent,/추후 분석 개정.*나중 사유/);
  assert.match(h.target.textContent,/검증 gate 미통과/);
  assert.ok(!h.target.textContent.includes('당시 추천 사유: 나중 사유'));
});
test('stale observations and metadata conflicts remain explicit and safe',async()=>{
  const h=await setup(),p=structuredClone(fixture);
  p.status.state='partial';p.status.processing_state='checked_no_change';p.status.current_usable=false;
  const coverage=p.status.coverage.recommendations;coverage.state='partial';coverage.current_usable=false;
  coverage.inputs.recommendations.observations=[{entity:'005930.KS',kind:'technical',as_of:'2026-09-07',state:'stale'}];
  const s=p.snapshot.sources[0];s.conflicting_fields=['snippet'];s.metadata_variants=[{producer:'news',snippet:'<script>pwned()</script>'}];
  h.setPayload(p);await h.window.loadInvestmentEvidence(true);
  assert.match(h.target.textContent,/자료 유효성 미충족/);assert.match(h.target.textContent,/technical: 2026-09-07 \(stale\)/);
  assert.match(h.target.textContent,/해당 출처 해석 보류/);assert.equal(h.nodes().filter(n=>n.tagName==='script').length,0);
});

test('collapsed card uses actual compact observations, Korean labels and retained contrary evidence',async()=>{
  const h=await setup(),card=cardOf(h),text=disclosed(card);
  assert.match(text,/합성 기업 A/);assert.match(text,/005930.KS/);
  assert.match(text,/가격 71,000/);assert.match(text,/MFI: 84/);assert.match(text,/CMF: -0.15/);
  assert.match(text,/해석/);assert.match(text,/최근 5일 가격 변화 12.5%/);
  assert.match(text,/반대·약화 근거/);
  assert.match(text,/약화 관측: MFI 80 이상 과열 여부 조건에 해당 \(현재 84\)/);
  assert.match(text,/약화 관측: CMF 0 아래 전환 여부 조건에 해당 \(현재 -0\.15\)/);
  // Article price direction must not become recommendation/gainer counterevidence.
  assert.doesNotMatch(text,/뉴스 방향.*상충/);
  for (const r of fixture.snapshot.records.filter(r=>['recommendations','gainers'].includes(r.scope))) {
    assert.doesNotMatch(r.opposing_evidence.join('\n'),/뉴스 방향.*상충/);
    if (r.issue_links?.length) assert.ok(r.opposing_evidence.includes('연결 기사의 예상 영향과 가격 반응은 원문·가격 시점 확인 후 별도로 검토합니다.'));
  }
  assert.match(text,/재검토 조건/);assert.match(text,/현재 84/);
  assert.match(text,/가격 원문 링크\/공급자 입력 미제공/);
  assert.doesNotMatch(text,/recommendation_agent|technical_risk_context|trade_eligible|upstream|negative|typical-price|Wilder|총거래량|단순 TR|\d{4}-\d{2}-\d{2}T/);
  assert.ok(card.children.findIndex(n=>n.className==='ie-interpretation')<card.children.findIndex(n=>n.tagName==='details'));
  assert.equal(h.nodes().filter(n=>n.tagName==='details'&&n.open).length,0);
});
test('native labelled details retain all evidence, exact timestamps, precision and raw fields',async()=>{
  const h=await setup(),card=cardOf(h),r=fixture.snapshot.records.find(r=>r.scope==='recommendations');
  const audit=card.children.find(n=>n.className==='ie-evidence-audit');
  assert.equal(audit.tagName,'details');assert.equal(audit.children[0].tagName,'summary');
  assert.match(audit.children[0].textContent,/全|전체 근거.*계산식.*원본 시각/);
  assert.doesNotMatch(disclosed(card),/typical-price/);audit.open=true;
  for(const t of r.technical_observations) {
    assert.ok(disclosed(audit).includes(t.period_and_basis));
    assert.ok(disclosed(audit).includes(t.source));
    assert.ok(disclosed(audit).includes(String(t.value)));
  }
  assert.ok(disclosed(audit).includes(r.recommended_at));assert.ok(disclosed(audit).includes(r.analysis_generated_at));
  // Exact data is now reachable with one disclosure from the card.
  const raw=card.children.find(n=>n.className==='ie-raw-audit');assert.ok(raw);raw.open=true;
  const restored=JSON.parse(raw.children.find(n=>n.tagName==='pre').textContent);
  assert.deepEqual(restored.record,r);
  assert.deepEqual(restored.sources,fixture.snapshot.sources.filter(s=>r.source_ids.includes(s.id)));
  const provenance=card.children.find(n=>n.className==='ie-provenance');
  assert.equal(provenance.children[0].tagName,'summary');provenance.open=true;
  assert.match(disclosed(card),/사후 맥락/);assert.ok(disclosed(provenance).includes(fixture.snapshot.sources[0].published_at));
});
test('known instants use Asia/Seoul, retain subsecond originals, and distinguish date-only and naive time',async()=>{
  const h=await setup(),p=structuredClone(fixture),r=p.snapshot.records.find(r=>r.scope==='recommendations');
  r.as_of='2026-09-08T18:42:59.123456+00:00';r.analysis_generated_at='2026-09-09T03:43:00+09:00';
  r.recommended_at='2026-09-08';r.technical_as_of='2026-09-08T18:00:00';r.price_as_of=null;
  h.setPayload(p);await h.window.loadInvestmentEvidence(true);
  const text=disclosed(cardOf(h));
  assert.match(text,/자료 기준 2026.09.09 03:42 KST/);
  assert.match(text,/분석 시각 2026.09.09 03:43 KST/);
  assert.match(text,/추천 시각 2026.09.08 \(날짜만 · 시각 미확인\)/);
  assert.match(text,/기술 자료 시각\/시간대 미확인/);
  assert.ok(cardOf(h).textContent.includes(r.as_of));assert.doesNotMatch(text,/123456|T18:42|추천 시각.*00:00/);
});
test('missing observations and publication limits remain visible without invented values',async()=>{
  const h=await setup(),p=structuredClone(fixture),r=p.snapshot.records.find(r=>r.scope==='recommendations');
  r.price=null;r.technical_observations=[];r.as_of=null;r.interpretation='';
  p.snapshot.sources[0].published_at=null;p.snapshot.sources[0].time_class='unknown_time';
  h.setPayload(p);await h.window.loadInvestmentEvidence(true);
  const text=disclosed(cardOf(h));
  assert.match(text,/가격 관측값 미제공/);assert.match(text,/기술 지표 수치 미제공/);
  assert.match(text,/자료 기준 시각 미확인/);assert.match(text,/원문\/시점 확인 필요 1개/);
  assert.doesNotMatch(text,/가격 0|MFI: 0/);
});
test('collapsed research badge and exclusion remain visible with every original reason in details',async()=>{
  const h=await setup(),p=structuredClone(fixture),r=p.snapshot.records.find(r=>r.scope==='recommendations');
  Object.assign(r,{record_kind:'research_watch',recommended_at:null,candidate_observed_at:'2026-09-08',
    gate_reasons:['validation_pending · 검증 자료 부족','risk_blocked · 위험 조건 미충족'],rationale_status:'retrospective_revision'});
  h.setPayload(p);await h.window.loadInvestmentEvidence(true);
  const text=disclosed(cardOf(h));
  assert.match(text,/연구 관찰 전용 · 승인 추천 아님/);assert.match(text,/차단\/제외: 검증 자료 부족 외 1건/);
  assert.match(text,/후보 관측 2026.09.08 \(날짜만 · 시각 미확인\)/);assert.match(text,/사후 개정 있음/);
  assert.doesNotMatch(text,/validation_pending|risk_blocked|추천 시각/);
  for(const reason of r.gate_reasons)assert.ok(cardOf(h).textContent.includes(reason));
});
test('stale no-op last-good and three scope usability stay above disclosures',async()=>{
  const h=await setup(),p=structuredClone(fixture);
  p.status.state='partial';p.status.processing_state='checked_no_change';p.status.current_usable=false;
  p.status.last_successful_at='2026-09-07T12:00:00Z';p.status.coverage.recommendations.state='partial';
  h.setPayload(p);await h.window.loadInvestmentEvidence(true);
  const top=h.nodes().find(n=>n.className==='ie-status'),text=disclosed(top);
  assert.match(text,/부분·과거·시점 미확인 자료/);assert.match(text,/현재 자료 유효성 확인 필요/);
  assert.match(text,/마지막 유효 성공 2026.09.07 21:00 KST/);assert.match(text,/이전 전체 완료본/);
  assert.match(text,/추천 근거: 자료 유효성 미충족/);assert.match(text,/시장 이슈:/);assert.match(text,/급등 관측:/);
  assert.doesNotMatch(text,/checked_no_change|T12:00/);
});
test('new valid zero scope hides previous recommendation cards and preserves its identity',async()=>{
  const h=await setup(),p=structuredClone(fixture);
  const scope=structuredClone(p.snapshot);scope.id='new-zero';scope.records=[];scope.sources=[];
  p.scope_snapshots={recommendations:scope};
  p.scope_publications={recommendations:{snapshot_id:'new-zero',run_id:'zero-run',published_at:'2026-09-08T12:01:00Z',analysis_generated_at:'2026-09-08T12:01:00Z',current_usable:true,current_validity:{state:'empty',current_usable:true}}};
  h.setPayload(p);await h.window.loadInvestmentEvidence(true);
  assert.equal(h.nodes().filter(n=>n.tagName==='article').length,0);
  assert.match(h.target.textContent,/정상 분석 완료 · 0건/);
  assert.match(h.target.textContent,/zero-run/);
});
test('retained category exposes original identity and limitation independently',async()=>{
  const h=await setup(),p=structuredClone(fixture);
  p.scope_publications.recommendations.retained_from_previous_attempt=true;
  p.scope_publications.recommendations.run_id='original-recommendation-run';
  p.scope_publications.recommendations.current_usable=false;
  h.setPayload(p);await h.window.loadInvestmentEvidence(true);
  assert.match(h.target.textContent,/이 범주는 이전 유효 결과/);
  assert.match(h.target.textContent,/original-recommendation-run/);
  assert.match(h.target.textContent,/유효성 확인 필요/);
});
test('explicit dark title and ticker colors exceed 4.5 contrast by declared CSS, not visual QA',async()=>{
  const h=await setup(),css=fs.readFileSync(path.join(root,'static/investment-evidence.css'),'utf8');
  assert.match(css,/#investment-evidence-content \.ie-card \{[^}]*background:#111827/);
  assert.match(css,/#investment-evidence-content \.ie-card h3 \{color:#f8fafc/);
  assert.match(css,/#investment-evidence-content \.ie-symbol \{color:#cbd5e1/);
  const luminance=hex=>hex.match(/[0-9a-f]{2}/g).map(s=>parseInt(s,16)/255).map(v=>v<=0.04045?v/12.92:((v+0.055)/1.055)**2.4).reduce((n,v,i)=>n+v*[0.2126,0.7152,0.0722][i],0);
  for(const fg of ['f8fafc','cbd5e1'])assert.ok((luminance(fg)+0.05)/(luminance('111827')+0.05)>=4.5);
  assert.equal(all(cardOf(h)).find(n=>n.className==='ie-title').tagName,'h3');
  assert.match(css,/summary:focus-visible/);assert.match(css,/@media\(max-width:600px\)/);
});
