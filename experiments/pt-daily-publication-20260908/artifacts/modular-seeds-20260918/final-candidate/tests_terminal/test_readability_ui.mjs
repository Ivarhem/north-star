import {test} from 'node:test';
import assert from 'node:assert/strict';
import {recommendationCard,recommendationValues} from '../terminal/assets/components.js';
import {browse} from '../terminal/assets/views.js';
const record={record_id:'test-1',scope:'recommendations',symbol:'SYNTH',market:'KR',title:'분석 제목',current_validity:'current',price_state:'verified',analysis_completed_at:'2026-09-09T09:00:00Z',facts:[{text:'근거 하나'},{text:'근거 둘'},{text:'상세에만 있는 셋'}],counterevidence:[{text:'핵심 반대 근거'},{text:'추가 반대 근거'}],price_reference:{name:'합성 기업',state:'observed',analysis_price:125,currency:'KRW',unit:'price_per_share',trading_day:'2026-09-09',levels_state:'calculated',target_price:175,stop_price:100}};
test('CR015 collapsed card prioritizes identity prices date facts and risk; details retain full facts',()=>{
 const html=recommendationCard(record),summary=html.split('<details')[0];
 for(const x of ['합성 기업','SYNTH','분석 기준가','2026-09-09 거래일','연구 목표가','연구 손절가','근거 하나','근거 둘','핵심 반대 근거','실시간 가격 아님'])assert.ok(summary.includes(x),x);
 assert.ok(summary.indexOf('합성 기업')<summary.indexOf('분석 기준가'));
 assert.ok(summary.indexOf('분석 기준가')<summary.indexOf('근거 하나'));
 assert.doesNotMatch(summary,/상세에만 있는 셋|추가 반대 근거|분석 제목/);
 assert.match(html,/<summary>상세 근거 펼치기/);assert.match(html,/상세에만 있는 셋/);assert.match(html,/추가 반대 근거/);
});
test('CR015 missing and expired states remain visible and cannot borrow prices or invent names',()=>{
 const r={...record,current_validity:'expired',price_reference:null};const summary=recommendationCard(r).split('<details')[0];
 assert.match(summary,/유효기간 경과/);assert.match(summary,/현재 추천으로 사용할 수 없는/);assert.match(summary,/기준일 미확인/);assert.match(summary,/당시 산출 기록 없음/);assert.doesNotMatch(summary,/175|125|합성 기업/);
 assert.equal(recommendationValues(r).name,'SYNTH');
});
test('CR015 source text is escaped in collapsed and expanded output',()=>{
 const r=structuredClone(record);r.price_reference.name='<img src=x onerror=alert(1)>';r.facts[0].text='<script>bad()</script>';
 const html=recommendationCard(r);assert.doesNotMatch(html,/<img|<script>/);assert.match(html,/&lt;script&gt;/);
});
test('CR015 name market validity filters select the same records in cards and comparison table',()=>{
 const rows=[record,{...record,record_id:'test-2',market:'US'},{...record,record_id:'test-3',current_validity:'expired'}];const data={scopes:{recommendations:{scope:'recommendations',records:rows}}};
 for(const layout of ['cards','table']){const html=browse(data,{scope:'recommendations',search:'합성 기업',market:'KR',validity:'current',layout,sort:'name'});assert.match(html,/data-record="test-1"/);assert.doesNotMatch(html,/data-record="test-[23]"/);for(const x of ['125','175','100','2026-09-09 거래일','핵심 반대 근거'])assert.ok(html.includes(x));assert.match(html,/market%3DKR%26validity%3Dcurrent%26sort%3Dname/);if(layout==='table')assert.match(html,/layout%3Dtable/);}
});
test('CR015 pagination retains comparison filters and sorting; filter empty is not analysis zero',()=>{
 const rows=Array.from({length:24},(_,i)=>({...record,record_id:`item-${i}`}));const data={scopes:{recommendations:{scope:'recommendations',records:rows}}};const html=browse(data,{scope:'recommendations',market:'KR',layout:'table',sort:'date'});
 assert.equal((html.match(/data-record=/g)||[]).length,20);assert.match(html,/shown=40&amp;market=KR&amp;sort=date&amp;layout=table/);
 assert.equal((browse(data,{scope:'recommendations',shown:'40',layout:'table'}).match(/data-record=/g)||[]).length,24);
 assert.match(browse(data,{search:'없음',layout:'table',scope:'recommendations'}),/전체 분석의 정상 0건을 뜻하지 않아/);
});
