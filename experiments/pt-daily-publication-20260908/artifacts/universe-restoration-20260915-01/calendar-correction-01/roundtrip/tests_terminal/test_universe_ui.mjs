import {test} from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import {overview,browse,detail} from '../terminal/assets/views.js';
import {universePanel} from '../terminal/assets/universe.js';
const root=process.env.PT_UNIVERSE_FIXTURE;
if(!root)throw Error('Generate build_universe_fixture in a new isolated artifact folder');
const f=JSON.parse(fs.readFileSync(path.join(root,'fixture.json'),'utf8'));
const text=s=>s.replace(/<[^>]*>/g,'');
test('real projection wider than KR4 US8 displays counts, denominators and unchanged preview cap',()=>{
 assert.equal(f.synthetic,true);
 const c=f.current.scopes.recommendations.current.universe_coverage;
 assert.equal(c.markets.KR.final_recommendations,6);assert.equal(c.markets.US.final_recommendations,11);
 const html=overview(f.current),t=text(html);
 for(const word of ['종목 발굴 · 분석 범위','국내 범위','미국 범위','등록 8','등록 14','이번 확인 6 / 예정 6','이번 확인 11 / 예정 11','추천 목록 보기','2026-09-15 거래일','연구 목표가','분석가격'])assert.ok(t.includes(word),word);
 assert.equal((html.match(/class="card compact-preview"/g)||[]).length<=3,true);
 assert.ok(html.includes('href="#evidence?scope=recommendations"'));
});
test('scope failure and previous generation explicitly differ; zero remains zero',()=>{
 assert.match(overview(f.failed_last_good),/게시 회차가 달라/);
 assert.match(overview(f.zero),/조건 충족 0건/);
 assert.match(overview(f.partial),/전체 대상의 최신 일봉 분석 완료를 뜻하지 않아/);
 const c=f.failed_last_good.scopes.recommendations.last_attempt.universe_coverage;
 assert.equal(c.markets.KR.network_requested+c.markets.US.network_requested,1);
 assert.equal(f.failed_last_good.scopes.recommendations.current.run_id,'current');
});
test('actual detailed sources preserve prices name dates, discovery nulls and contrary evidence',()=>{
 for(const r of f.details){
  const t=text(detail(r,'evidence?scope=recommendations&search=ZZTEST'));
  for(const word of ['종목 발굴 지표','확보 이력 100개','120거래일 변화미산정','252거래일 고점 거리미산정','공시 위험 자료는 미확인','반대 근거','연구 손절가',r.price_reference.trading_day,r.price_reference.currency,r.price_reference.name])assert.ok(t.includes(word),word);
  assert.equal(r.discovery_metrics.disclosure_risk,null);
  assert.ok(detail(r).includes('openapi.koreainvestment.com:9443'));
 }
});
test('browse still applies scope/search and original detail return path',()=>{
 const html=browse(f.current,{scope:'recommendations',search:'ZZTEST'});
 assert.equal((html.match(/class="card"/g)||[]).length,11);
 assert.ok(html.includes('value="ZZTEST"'));
 const t=detail(f.details.find(r=>r.symbol.startsWith('ZZTEST')),'evidence?scope=recommendations&search=ZZTEST');
 assert.ok(t.includes('href="#evidence?scope=recommendations&amp;search=ZZTEST"'));
});
test('missing coverage is silent, unknown counts are not zero, provider errors do not leak',()=>{
 assert.equal(universePanel({}), '');
 const group=structuredClone(f.current.scopes.recommendations);
 group.last_attempt.universe_coverage.markets.KR.discovered=null;
 group.last_attempt.universe_coverage.markets.KR.success=null;
 group.last_attempt.universe_coverage.markets.KR.cache_reused=null;
 group.last_attempt.universe_coverage.registry_attempt.state='registry_expired';
 const h=universePanel(group);assert.match(h,/등록 미확인/);assert.match(h,/목록 갱신을 완료하지 못했어/);
 assert.match(h,/이번 확인 미확인/);
 assert.doesNotMatch(h,/access_token|KIS_APP_SECRET|traceback|synthetic-token/);
});
