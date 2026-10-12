import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {browse,performance} from '../terminal/assets/views.js';
const root=process.env.PT_SELECTION_FIXTURE;
if(!root)throw new Error('PT_SELECTION_FIXTURE required: fresh actual backend fixture');
const data=JSON.parse(readFileSync(`${root}/overview.json`));
const results=JSON.parse(readFileSync(`${root}/performance.json`));
test('KR daily publication renders ten cards, basis, daily selection and ranking limitations',()=>{
 const html=browse(data,{scope:'recommendations'});
 assert.equal((html.match(/data-record=/g)||[]).length,10);
 for(const text of ['하루 최대 10종목','명단 고정','검증 통과 14종목 중 10종목','20거래일 수익률','공시·재무 미확인','분석 기준가'])assert.ok(html.includes(text),text);
 assert.doesNotMatch(html,/ · US/);
});
test('same-cohort comparison discloses selected and nonselected waiting observations',()=>{
 const html=performance(results);
 for(const text of ['추천 선정','비선정 비교군','발굴 점수 상위','자동 승격 없음','미확인','옛 위원회 점수는 입력 부재로 평가 불가'])assert.ok(html.includes(text),text);
 assert.doesNotMatch(html,/>0\.00%/);
});
