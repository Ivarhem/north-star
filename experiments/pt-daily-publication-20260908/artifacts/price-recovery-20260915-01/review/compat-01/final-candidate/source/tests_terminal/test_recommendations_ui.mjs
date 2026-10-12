import {test} from 'node:test';import assert from 'node:assert/strict';import fs from 'node:fs';import path from 'node:path';
import * as views from '../terminal/assets/views.js';
import {recordCounts,currentFirst,scopeStatus,card,compactPreview} from '../terminal/assets/components.js';
const folder=process.env.PT_RECOMMENDATIONS_FIXTURE;
if(!folder)throw Error('Generate a fresh UI fixture first');
const f=JSON.parse(fs.readFileSync(path.join(folder,'fixture.json'),'utf8')),s=f.ui_scenarios;
const text=h=>h.replace(/<[^>]*>/g,' '),cards=h=>(h.match(/data-record=/g)||[]).length;
test('UI01 rate limit is waiting not a completed zero; no fabricated recovery time',()=>{
  const html=views.overview(s.rate_limited);assert.match(html,/추천 판단 대기/);assert.match(html,/가격 자료를 받지 못해 추천 분석을 완료하지 못했어/);assert.match(html,/09\. 09\. 18:04 KST/);assert.match(html,/예약 시각이나 자동 복구 보장이 아니야/);
  assert.doesNotMatch(text(html.split('data-scope="issues"')[0]),/조건 충족 0건|관망 추천|매수 대상 없음|거래 가능/);assert.doesNotMatch(html,/traceback|synthetic-rate-limit/);
});
test('UI01 zero unknown blocked current and expired are distinct',()=>{
  for(const [name,expected] of [['normal_zero','추천 · 조건 충족 0건'],['unknown','추천 판단 대기'],['blocked','추천 · 검사 보류'],['valid','현재 유효 추천 1건'],['all_expired','추천 · 이전 자료 · 만료']])assert.ok(views.overview(s[name]).includes(expected),name);
  assert.match(views.overview(s.previous),/이전 게시 자료는 원래 시각과 유효 상태/);
});
test('UI01 current count uses record validity not old eligible_count',()=>{
  const p=structuredClone(s.valid);p.scopes.recommendations.current.eligible_count=999;
  p.scopes.recommendations.records.push({...p.scopes.recommendations.records[0],current_validity:'expired'});
  assert.match(views.overview(p),/현재 유효 추천 1건/);assert.doesNotMatch(views.overview(p),/현재 유효 추천 999/);
});
test('UI02 full width recommendation then two status tiles and separate populated content',()=>{
  const h=views.overview(s.rate_limited);assert.equal(cards(h),3);assert.ok(h.indexOf('recommendation-summary')<h.indexOf('support-grid'));
  for(const scope of ['recommendations','issues','gainers'])assert.ok(h.includes('href="#evidence?scope='+scope+'"'));
  assert.match(h,/미리보기 3건 \/ 전체 300건/);assert.match(h,/원래 게시/);
  const content=h.indexOf('class="overview-content"'),tiles=h.slice(h.indexOf('class="support-grid"'),content);
  assert.equal(cards(tiles),0);assert.equal((tiles.match(/support-tile/g)||[]).length,2);
  assert.equal((h.match(/data-content-scope=/g)||[]).length,2);assert.match(h,/data-content-scope="issues"/);
});
test('UI02 compact excerpt omits full warnings and counterevidence only on overview',()=>{
  const r=currentFirst(s.rate_limited.scopes.issues.records)[0],h=compactPreview(r);
  assert.equal((h.match(/class="preview-fact"/g)||[]).length,1);assert.ok(h.includes(r.facts[0].text));
  assert.doesNotMatch(h,/class="counter"|class="notice"|사건 흐름|가격 반응 확인 필요/);
  assert.ok(h.includes(r.title));assert.match(h,/원문 09\. 09\./);assert.match(h,/badge good/);assert.match(h,/전체 근거 보기/);
  const full=card(r);assert.match(full,/주요 반대 근거/);assert.equal(r.price_state,'verified');assert.doesNotMatch(full,/가격 반응 확인 필요/);
  const unverified=f.default.scopes.issues.records[0];assert.equal(unverified.price_state,'confirmation_needed');assert.match(card(unverified),/가격 반응 확인 필요/);assert.doesNotMatch(compactPreview(unverified),/class="notice"/);
  assert.match(views.detail(r),/원문과 시점/);for(const c of r.counterevidence)assert.ok(views.detail(r).includes(c.text));
});
test('UI02 recommendation summary has one reason and recommendation-first CTA (CR011 supersedes article-first) with detail disclosure',()=>{
  const h=views.overview(s.rate_limited).split('<div class="support-grid"')[0];
  const visible=h.split('<details')[0];assert.equal((visible.match(/class="summary-reason"/g)||[]).length,1);
  assert.doesNotMatch(visible,/다음 정기|class="notice"|조건을 통과한 종목이 없/);assert.match(visible,/primary-cta" href="#evidence\?scope=recommendations">추천 목록·상태 보기/);
  assert.match(h,/예약 시각이나 자동 복구 보장이 아니야/);assert.match(h,/조건을 통과한 종목이 없다는 뜻/);
  assert.match(views.overview(s.all_expired).split('<details')[0],/관련 기사 근거 보기/);
});
test('UI02 each populated scope has its own full-width bounded content; empty recommendations retain status slot (CR011)',()=>{
  const h=views.overview(f.overview);
  for(const scope of ['recommendations','issues','gainers'])assert.ok(h.includes(`data-content-scope="${scope}"`));
  assert.equal((h.match(/class="preview-cards"/g)||[]).length,3);
  const empty=structuredClone(s.unknown);Object.values(empty.scopes).forEach(g=>g.records=[]);
  assert.equal((views.overview(empty).match(/data-content-scope=/g)||[]).length,1);assert.match(views.overview(empty),/data-content-scope="recommendations"/);
});
test('UI02 clamps are overview-only and full source text is preserved for detail',()=>{
  const r={...s.rate_limited.scopes.issues.records[117],title:'긴 제목 '.repeat(60),facts:[{text:'긴 원문 근거 '.repeat(60)}]};
  const h=compactPreview(r);assert.ok(h.includes(r.title));assert.ok(h.includes(r.facts[0].text));
  assert.ok(views.detail(r).includes(r.title));assert.ok(views.detail(r).includes(r.facts[0].text));
  const css=fs.readFileSync(new URL('../terminal/assets/tokens.css',import.meta.url),'utf8');
  assert.match(css,/\.compact-preview \.preview-title,\.compact-preview \.preview-fact\{[^}]*-webkit-line-clamp:2/);
  assert.doesNotMatch(css,/\.compact-preview\{[^}]*(?:height|min-height):/);
});
test('UI02 layout fixtures preserve actual 0/1/2/3 previews per populated scope and links',()=>{
  for(const count of [0,1,2,3]){
    const data=f.preview_layout_scenarios[count],html=views.overview(data);
    assert.equal(cards(html),count*3);
    assert.equal((html.match(/data-content-scope=/g)||[]).length,count?3:1);
    for(const scope of ['recommendations','issues','gainers']){
      assert.ok(html.includes('href="#evidence?scope='+scope+'"'));
      for(const r of data.scopes[scope].records)assert.ok(html.includes('#evidence/'+r.record_id+'?from=overview'));
    }
  }
  // Static CSS scope guard; actual track widths are asserted by the Chrome harness.
  const css=fs.readFileSync(new URL('../terminal/assets/tokens.css',import.meta.url),'utf8');
  assert.match(css,/\.preview-cards\{display:grid;grid-auto-flow:column;grid-auto-columns:minmax\(0,1fr\)/);
  assert.match(css,/@media\(max-width:760px\)\{\.preview-cards\{grid-auto-flow:row\}/);
  assert.doesNotMatch(css,/\.preview-cards\{[^}]*grid-template-columns:repeat\(3/);
});
test('UI03 group expiry cannot erase 183 individually current articles',()=>{
  const group=s.rate_limited.scopes.issues;assert.deepEqual(recordCounts(group.records),{current:183,expired:117,unknown:0});
  assert.equal(scopeStatus(group).state,'current');const h=views.overview(s.rate_limited);assert.match(h,/현재 유효 183건 · 지난 자료 117건/);
  assert.ok(h.includes('data-record="synthetic-article-117"'));assert.ok(!h.includes('data-record="synthetic-article-000"'));
  assert.deepEqual(group.records[0].current_validity,'expired');
});
test('UI03 all expired and unknown are not promoted; genuine mentions only',()=>{
  assert.equal(scopeStatus(s.all_expired.scopes.issues).counts.current,0);
  const r=s.rate_limited.scopes.issues.records[117];assert.match(card(r),/원문 이름 일치/);
  assert.doesNotMatch(card({...r,entities:[]}),/원문 이름 일치/);
  assert.equal(recordCounts([{current_validity:'unknown'}]).unknown,1);
});
test('UI02 twenty at a time keeps every record reachable and preserves filter return',()=>{
  for(let n=20;n<=300;n+=20){const h=views.browse(s.rate_limited,{scope:'issues',search:'공급',shown:String(n)});assert.equal(cards(h),n);assert.ok(h.includes('from=evidence%3Fscope%3Dissues%26search%3D'));if(n<300)assert.match(h,/20건 더보기/);else assert.doesNotMatch(h,/20건 더보기/);}
  assert.equal(cards(views.browse(s.rate_limited,{scope:'issues',shown:'bad'})),20);
  assert.equal(cards(views.browse(s.rate_limited,{scope:'issues',shown:'-20'})),20);
});
test('UI02 filter zero is not analysis zero and list preserves all evidence',()=>{
  assert.match(views.browse(s.rate_limited,{search:'no-match'}),/필터 결과 0건/);assert.match(views.browse(s.rate_limited,{search:'no-match'}),/전체 분석의 정상 0건을 뜻하지 않아/);
  const r=currentFirst(s.rate_limited.scopes.issues.records)[0],html=views.detail(r,'evidence?scope=issues&search=공급&shown=40');
  for(const t of ['확인된 사실','반대 근거','해석과 검증할 가설','원문과 시점','shown=40'])assert.ok(html.includes(t));
});
test('UI04 actual rendered HTML snapshots for every state and filtered list',()=>{
  const out=path.join(folder,'rendered');fs.mkdirSync(out,{recursive:true});const shell=fs.readFileSync(new URL('../terminal/assets/index.html',import.meta.url),'utf8'),css=fs.readFileSync(new URL('../terminal/assets/tokens.css',import.meta.url),'utf8');
  for(const [name,html] of [...Object.entries(s).map(([n,d])=>[n,views.overview(d)]),['list',views.browse(s.rate_limited,{scope:'issues'})],['search-zero',views.browse(s.rate_limited,{search:'no-match'})]])fs.writeFileSync(path.join(out,name+'.html'),shell.replace('<link rel="stylesheet" href="assets/tokens.css">','<style>'+css+'</style>').replace('<p>자료를 불러오는 중이야.</p>',html).replace('<script type="module" src="assets/app.js"></script>',''));
});
