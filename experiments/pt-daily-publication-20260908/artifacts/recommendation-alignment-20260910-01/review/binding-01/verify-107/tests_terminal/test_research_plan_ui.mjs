import {test} from 'node:test';import assert from 'node:assert/strict';import fs from 'node:fs';import path from 'node:path';
import {overview,browse,detail} from '../terminal/assets/views.js';
const f=JSON.parse(fs.readFileSync(path.join(process.env.PT_TERMINAL_FIXTURE,'fixture.json'),'utf8')).research_scenarios;
if(!f)throw Error('Generate build_research_plan_fixture first');
test('actual published P/S/T and research meaning in overview list and detail',()=>{
 for(const html of [overview(f.current),browse(f.current,{scope:'recommendations'}),detail(f.detail)])
  for(const t of ['합성 연구기업','SYNTH','125 KRW / 주','175 KRW','100 KRW','2026-09-09 거래일','20거래일 종가 저점 기준 · 손익비 2:1 연구 시나리오'])assert.ok(html.includes(t),t);
 const html=detail(f.detail);for(const t of ['수익성이 검증된 값이 아니','이후 결과 비교 기능은 아직 구현되지 않았어','반대 근거','원문과 시점','research-close-low20-2r-v1',f.detail.research_price_plan.input_snapshot_hash])assert.ok(html.includes(t),t);
});
test('past keeps original levels; insufficient history differs from normal zero and 429',()=>{
 assert.match(overview(f.past),/175 KRW/);assert.doesNotMatch(overview(f.past),/현재 유효 추천 1건/);
 assert.match(overview(f.unavailable),/완료 종가 20거래일 미만/);assert.match(overview(f.unavailable),/현재 유효 추천 1건/);
 assert.doesNotMatch(overview(f.unavailable),/175 KRW/);assert.match(overview(f.zero),/조건 충족 0건/);
 assert.match(overview(f.failed),/추천 판단 대기/);assert.doesNotMatch(overview(f.failed),/175 KRW/);
});
test('filter/detail return and bounded overview remain available',()=>{
 const html=browse(f.current,{scope:'recommendations',search:'SYNTH'});
 assert.match(html,/from=evidence%3Fscope%3Drecommendations%26search%3DSYNTH/);
 const back='evidence?scope=recommendations&search=SYNTH';assert.ok(detail(f.detail,back).includes('scope=recommendations&amp;search=SYNTH'));
 assert.ok((overview(f.current).match(/compact-preview/g)||[]).length<=9);
});
