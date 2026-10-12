export const escape = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
export const scopeNames = {recommendations:'추천종목',issues:'주요 이슈',gainers:'급등주'};
export const labels = {published:'현재 게시',partial:'일부 게시',zero:'정상 0건',unavailable:'자료 미확인',excluded:'정책에 따라 보류',failed:'실패',expired:'유효기간 경과',last_good:'이전 유효 게시 보존',unknown:'미확인',paused:'유지보수 중지',not_executed:'정책으로 미실행',running:'실행 중',completed:'실행 완료',interrupted:'중단',timeout:'시간 제한 초과',cleanup_incomplete:'종료 확인 필요',watch:'주의 관찰',skip:'실행 제외',current:'현재 유효',pass:'검사 통과',blocked:'자격 보류'};
export const reasons = {expired:'근거 유효기간 경과',future_source_time:'미래 발행 시각',timezone_missing:'시각의 시간대 미확인',timestamp_missing:'원본 시각 미확인',provider_contract_missing:'가격 유효기간 근거 없음',calendar_missing:'거래 세션 근거 없음',not_latest_completed_session:'최근 완료 세션 자료 아님',article_evidence_missing:'기사 근거 없음',price_evidence_missing:'가격 근거 없음',collection_time_order:'수집·원본 시각 순서 불일치',stage_identity_missing:'분석 실행 기록 미확인',recommendation_not_eligible:'추천 자격 미충족',policy_obsolete:'판정 기준 변경',expired_before_publication:'게시 전 유효기간 경과'};
Object.assign(reasons,{source_hash_mismatch:'원문 해시 불일치',price_ownership_conflict:'가격의 종목·시장·통화 불일치',price_source_not_authorized:'등록한 가격 출처와 불일치',price_expiry_policy_missing:'가격 유효기간 규칙 미설정',provider_delay_unverified:'공급자 지연 시간 미확인',calendar_conflict:'거래 세션 근거 충돌',calendar_out_of_coverage:'거래 세션 근거의 적용 기간 밖',qualification_policy_missing:'자격 평가 규칙 미설정',price_history_insufficient:'가격 관측 이력 부족',volume_unknown:'거래량 미확인',price_quality_invalid:'가격 값 검증 실패',price_risk_limit:'변동 위험 한도 초과',liquidity_below_policy:'거래량 기준 미충족',producer_identity_unverified:'분석 회차 연결 미확인',producer_content_mismatch:'원문에서 재계산한 분석과 불일치',counterevidence_missing:'반대 근거 미제공',bar_session_unverified:'과거 가격의 거래 세션 미확인',bar_day_sequence_invalid:'가격 거래일 순서 불일치',bar_timestamp_day_conflict:'가격 시각과 거래일 불일치',price_observations_invalid:'가격 관측 형식 오류',source_provenance_missing:'가격 출처 또는 수집 시각 미확인',quote_market_ownership_conflict:'공급자 응답의 시장·통화 불일치',quote_response_failed:'공급자 가격 응답 실패',quote_response_invalid:'공급자 가격 응답 형식 오류',collection_failed:'자료 수집 실패',technical_observation_order:'가격 관측 시각 순서 불일치'});
Object.assign(reasons,{news_mentions_mismatch:'원문 이름과 연결 근거 불일치',news_record_mapping_mismatch:'기사와 기업 연결의 재검증 불일치',news_original_fields_mismatch:'RSS 원문과 추출 필드 불일치',calendar_evidence_unverified:'회차 거래일 근거 검증 실패',calendar_binding_mismatch:'회차 달력 근거 연결 불일치','calendar_dependency_missing_exchange_calendars_4.13.2':'거래일 달력 의존성 미설치',calendar_identity_conflict:'거래일 달력 식별자 불일치',eod_confirmation_pending:'장 종료 후 확인 유예 중',eod_contract_not_intraday:'완료 일봉 계약은 장중 가격에 사용할 수 없어',price_basis_unknown:'가격 기준 미설정',session_close_conflict:'봉 종료와 거래소 세션 근거 불일치'});
Object.assign(reasons,{market_paused:'보류 중인 시장',selection_history_unavailable:'20거래일 순위 근거 부족',selection_nonpositive_trend:'20거래일 상승 기준 미충족',selection_day_expired:'게시 전 한국시간 날짜 변경'});
export const reason = code => reasons[code] || (String(code).startsWith('gate_') ? '필수 추천 보호 검사 미통과' : '필요한 근거를 확인하지 못했어.');
export const time = value => {if(!value)return '시각 미확인';const d=new Date(value);return Number.isNaN(d.valueOf())?'시각 미확인':new Intl.DateTimeFormat('ko-KR',{timeZone:'Asia/Seoul',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',hourCycle:'h23'}).format(d)+' KST';};
export function inputReason(input) {
  if(input.reason!=='provider_rate_limited')return reason(input.reason);
  const name=input.input_kind==='price'?'시세':input.input_kind==='news'?'뉴스':'자료';
  const supplier=['provider_delta_seconds','provider_http_date'].includes(input.retry_basis)&&input.provider_retry_at;
  const basis=supplier?`공급자 안내 ${time(input.provider_retry_at)}`:input.retry_basis==='application_default'?'공급자 대기 시각 미확인 · 앱 보수적 대기 기준':'대기 근거 미확인';
  const wait=`요청 제한 해제 기준 ${time(input.retry_at)} · ${basis}`;
  return `${name} 공급자 호출 제한 기록 · ${wait} · 예약 시각이나 자동 복구 보장이 아니야`;
}
export function inputNotices(inputs=[]) {
  return [...new Set(inputs.map(inputReason))].map(text=>`<p class="notice">${escape(text)}</p>`).join('');
}
export const number = value => typeof value==='number' && Number.isFinite(value) ? new Intl.NumberFormat('ko-KR',{maximumFractionDigits:6}).format(value) : value===null||value===undefined?'미확인':String(value);
export const direction = value => ({buy:'매수',sell:'매도',hold:'보유',watch:'관찰',recommend:'추천 검토',reject:'제외'}[String(value).toLowerCase()]||'방향 미확인');
export const badge = (state, text=labels[state]||'미확인') => `<span class="badge ${['failed','cleanup_incomplete'].includes(state)?'bad':['partial','expired','last_good','excluded','unavailable','unknown','paused','blocked'].includes(state)?'warn':['published','current','pass'].includes(state)?'good':''}">${escape(text)}</span>`;
export const list = claims => claims?.length ? `<ul class="facts">${claims.map(c=>`<li>${escape(c.text)}${c.observed_at?'<span class="subtle"> · 관측 '+escape(time(c.observed_at))+'</span>':''}</li>`).join('')}</ul>` : '<p class="subtle">확인된 내용 없음</p>';
export const safeLink = url => {try {const u=new URL(url); return ['https:','http:'].includes(u.protocol)?`<a href="${escape(u.href)}" target="_blank" rel="noopener noreferrer">원문 열기</a>`:'원문 주소 미제공';}catch{return '원문 주소 미제공';}};
const priceValue = value => typeof value==='number'&&Number.isFinite(value)&&value>0 ? (value<0.000001?String(value):number(value)) : '미확인';
const priceAmount = (value,currency,unit='') => `<span class="price-value">${escape(priceValue(value))}</span> <span class="price-unit">${escape(currency||'통화 미확인')}${unit==='price_per_share'?' / 주':''}</span>`;
Object.assign(reasons,{strategy_price_levels_undefined:'산출 근거 미설정',research_price_basis_unverified:'연구 가격 기준 미확인',research_history_insufficient:'완료 종가 20거래일 미만',research_calendar_history_insufficient:'20거래일 달력 근거 부족',research_expected_session_missing:'기대 거래일 종가 누락',research_session_missing:'거래일 근거 누락',research_duplicate_or_reversed_days:'중복 또는 역순 거래일',research_session_incomplete_or_future:'미완성 또는 미래 거래일 포함',research_price_basis_conflict:'종가의 통화·가격 기준 불일치',research_adjusted_response_unverified:'동일 응답의 수정종가 근거 미확인',research_corporate_action_unverified:'기업행위·종가 비교 가능 여부 미확인',research_corporate_action_incomparable:'기업행사로 종가 비교 보류',research_zero_risk_distance:'종가 저점과 분석가격이 같아 미산정',research_rounding_relation_invalid:'표시 정밀도에서 가격 관계가 성립하지 않아 미산정',research_collection_after_analysis:'분석 이후 수집한 가격',research_input_malformed:'연구 가격 입력 형식 미확인',research_precision_unknown:'가격 원본 정밀도 미확인',daily_close_source_required:'완료 일봉 원본 필요',research_history_limit:'연구 가격 입력 범위 초과',future_analysis:'분석 기준시각 모순'});
function researchDetails(plan){
  if(!plan)return '';
  const future=plan.future_evaluation;
  const bound=future?.start_contract_version==='after_first_binding_v1' && future.not_before_at===plan.generated_at && !!future.not_before_at && future.trading_day_comparison==='>' && future.session_close_comparison==='>';
  const observation=bound
    ? '가격 기준 거래일보다 뒤이며, 최초 기록 시각보다 엄격히 나중에 마감되는 거래일만 처음 20개 관찰해. 최초 기록 시각과 같은 시각에 마감된 거래일도 제외해.'
    : '이 과거 계획에는 최초 기록 이후의 관찰 시작 경계가 미기록되어 있어. 기존 가격은 보존하지만 당시 이미 끝난 거래일을 사전 성과로 소급 평가할 수 없어.';
  return `<details><summary>연구 시나리오 계산 근거와 이후 관찰 기준</summary><p>20일과 손익비 2:1은 초기 연구 정책 선택값이야. 최적성·수익성이 검증된 값이 아니고 기업가치 목표·상승 예측·실주문 가격도 아니야.</p><dl>${plan.comparison?.version==='kis-provider-adjusted-same-response-v1'?'<dt>비교 기준</dt><dd>KIS 동일 응답의 수정종가 · 기업행사 전체 반영 여부는 미확인</dd><dt>비교 한계</dt><dd>배당 처리·조정 방식과 지연·현재 거래 가능한 가격과의 일치는 확인되지 않았어.</dd>':''}<dt>입력 거래일</dt><dd>${escape(plan.input_trading_day_start||'미확인')} ~ ${escape(plan.input_trading_day_end||'미확인')} · ${escape(plan.input_count??'미확인')}개</dd><dt>계산</dt><dd>S = 최근20완료 종가 최솟값, R = P − S, T = P + 2R</dd><dt>원래 P / S / R / T</dt><dd>${escape(plan.exact?['P','S','R','T'].map(k=>plan.exact[k]).join(' / '):'미산정')}</dd><dt>처음 기록 시각</dt><dd>${escape(plan.generated_at||'미기록')}</dd><dt>관찰 시작 하한</dt><dd>${escape(bound?future.not_before_at:'미기록')}</dd><dt>연구 정책</dt><dd>${escape(plan.version)}</dd><dt>가격 계약</dt><dd>${escape(plan.price_contract_version||'미확인')}</dd><dt>입력 스냅숏 해시</dt><dd class="mono">${escape(plan.input_snapshot_hash||'미확인')}</dd><dt>거래일 근거</dt><dd>${escape(plan.calendar_source_ref||'미확인')} · ${escape(plan.calendar_version||'미확인')}</dd></dl><p>${observation} 완료 종가가 목표 이상 또는 손절 이하인지 비교하는 기준이며, 수집 시각을 마감 시각으로 대신하지 않아. 장중 도달·체결 손익과 달라. 이후 결과 비교 기능은 아직 구현되지 않았어.</p></details>`;
}
export function priceSummary(record, detailed=false) {
  if(record.scope!=='recommendations')return '';
  const p=record.price_reference,observed=p?.state==='observed';
  const day=p?.trading_day||null;
  // A date is a date, never convert it to an invented midnight timestamp.
  const reference=day?`${day} 거래일`:p?.precision==='timestamp'?time(p.provider_at):'기준일 미확인';
  const amount=observed?priceAmount(p.analysis_price,p.currency,p.unit):'미확인';
  const unavailable=p?reason(p.levels_reason):'당시 산출 기록 없음',planned=p?.levels_state==='calculated';
  const fields=`<div class="price-reference"><p class="subtle">${escape(p?.name||'종목명 미제공')} · ${escape(record.symbol||'종목코드 미확인')}</p><dl class="price-fields"><div class="price-cell"><dt>분석가격</dt><dd>${amount}</dd></div><div class="price-cell"><dt>가격 기준일</dt><dd>${escape(reference)}</dd></div><div class="price-cell"><dt>연구 목표가</dt><dd>${planned?priceAmount(p.target_price,p.currency):escape(unavailable)}</dd></div><div class="price-cell"><dt>연구 손절가</dt><dd>${planned?priceAmount(p.stop_price,p.currency):escape(unavailable)}</dd></div></dl>${p?.price_basis==='kis_adjusted_close'?'<p class="subtle">KIS 수정종가 기준</p>':''}${planned?'<p class="subtle research-plan-label">20거래일 종가 저점 기준 · 손익비 2:1 연구 시나리오</p>':''}</div>`;
  if(!detailed)return fields;
  return `<section class="panel"><h2>분석에 사용한 가격</h2>${fields}<p>분석 당시의 관측 가격이야. 현재 시세나 실제 체결가격이 아니야. 연구 목표·손절은 추천 선정이나 주문에 사용하지 않아.</p><p>분석 완료 ${escape(time(p?.analysis_completed_at||record.analysis_completed_at))}</p>${researchDetails(record.research_price_plan)}${p?`<details><summary>가격 출처·정밀도·산출 기록</summary><dl><dt>가격 출처</dt><dd>${escape(p.source_ref||'미확인')} ${safeLink(p.source_ref)}</dd><dt>원래 가격 값</dt><dd>${escape(p.analysis_price??'미확인')}</dd><dt>가격 정밀도</dt><dd>${escape({date:'날짜',timestamp:'시각'}[p.precision]||'미확인')}</dd><dt>공급자 원래 시각</dt><dd>${escape(p.provider_at||'미제공')}</dd><dt>일봉 마감 시각</dt><dd>${escape(p.session_close_at||'미제공')}</dd><dt>수집 시각</dt><dd>${escape(p.collected_at||'미확인')}</dd><dt>정확한 분석 완료 시각</dt><dd>${escape(p.analysis_completed_at||'미확인')}</dd><dt>가격 기준</dt><dd>${escape(p.price_basis||'조정 여부 미확인')}</dd><dt>분석 규칙</dt><dd>${escape(p.strategy_version||'미확인')}</dd><dt>원본 해시</dt><dd class="mono">${escape(p.raw_hash||'미확인')}</dd></dl></details>`:''}</section>`;
}
export function recommendationValues(record) {
  const p=record.price_reference, planned=p?.levels_state==='calculated';
  return {name:p?.name||record.symbol||'종목명 미확인',
    date:p?.trading_day?`${p.trading_day} 거래일`:p?.precision==='timestamp'?time(p.provider_at):'기준일 미확인',
    basis:p?.state==='observed'?priceAmount(p.analysis_price,p.currency,p.unit):'미확인',
    target:planned?priceAmount(p.target_price,p.currency):'미산정',
    stop:planned?priceAmount(p.stop_price,p.currency):'미산정',
    unavailable:planned?'':p?reason(p.levels_reason):'당시 산출 기록 없음'};
}
export function recommendationCard(record,back='overview') {
  const v=recommendationValues(record);
  const facts=(record.facts||[]).slice(0,2).map(c=>c.text).join(' ');
  return `<article class="card recommendation-card" data-record="${escape(record.record_id)}">
    <header><div class="recommendation-identity"><h3>${escape(v.name)}</h3><p class="subtle">${escape(record.symbol||'종목코드 미확인')} · ${escape(record.market||'시장 미확인')}</p></div>${badge(record.current_validity||'unknown')}</header>
    <p class="research-caption">연구 시나리오 · 실시간 가격 아님</p>
    ${record.selection?`<p class="subtle">후보 순위 ${escape(record.selection.rank)} · 20거래일 수익률 ${escape(Number(record.selection.rank_value).toFixed(2))}% · 공시·재무 미확인</p>`:''}
    <dl class="recommendation-prices"><div class="basis-price"><dt>분석 기준가</dt><dd>${v.basis}</dd><dd class="basis-date">${escape(v.date)}</dd></div><div><dt>연구 목표가</dt><dd>${v.target}</dd></div><div><dt>연구 손절가</dt><dd>${v.stop}</dd></div></dl>
    ${v.unavailable?`<p class="level-unavailable">목표·손절 미산정 · ${escape(v.unavailable)}</p>`:''}
    <section class="recommendation-reason"><h4>추천 근거 요약</h4><p class="reason-excerpt">${escape(facts||'확인된 사실 자료 없음')}</p></section>
    <p class="recommendation-risk"><strong>유의</strong> ${escape(record.counterevidence?.[0]?.text||'반대 근거 미확인')}</p>
    ${record.current_validity!=='current'?'<p class="notice">현재 추천으로 사용할 수 없는 자료야. 유효 상태를 확인해.</p>':''}
    ${record.price_state!=='verified'?'<p class="notice">가격 반응 확인 필요</p>':''}
    <details class="recommendation-detail"><summary>상세 근거 펼치기 <span class="screen-reader">${escape(v.name)}</span></summary><h4>${escape(record.title)}</h4><p class="subtle">분석 완료 ${escape(time(record.analysis_completed_at))}</p><h4>확인된 사실 전체</h4>${list(record.facts)}<h4>반대 근거 전체</h4>${list(record.counterevidence)}${priceSummary(record,true)}<a class="back" href="#evidence/${encodeURIComponent(record.record_id)}?from=${encodeURIComponent(back)}">전체 근거와 사건 흐름 보기 →</a></details>
  </article>`;
}
export function recommendationTable(records,back) {
  return `<div class="table-scroll" tabindex="0" role="region" aria-label="추천 종목 비교"><table class="recommendation-table"><caption>연구 시나리오 비교 · 실시간 가격·실주문 가격 아님</caption><thead><tr>${['종목 / 티커','유효 상태','분석 기준가 / 기준일','연구 목표가','연구 손절가','추천 근거 / 유의 사항','상세'].map(x=>`<th scope="col">${x}</th>`).join('')}</tr></thead><tbody>${records.map(r=>{const v=recommendationValues(r);return `<tr data-record="${escape(r.record_id)}"><th scope="row">${escape(v.name)}<br><span class="subtle">${escape(r.symbol)} · ${escape(r.market)}</span></th><td>${badge(r.current_validity||'unknown')}${r.price_state!=='verified'?'<p class="subtle">가격 반응 확인 필요</p>':''}</td><td>${v.basis}<p class="subtle">${escape(v.date)}</p></td><td>${v.target}</td><td>${v.stop}${v.unavailable?`<p class="subtle">${escape(v.unavailable)}</p>`:''}</td><td class="comparison-reason">${escape(r.facts?.[0]?.text||'확인된 사실 자료 없음')}<p class="recommendation-risk">유의 · ${escape(r.counterevidence?.[0]?.text||'반대 근거 미확인')}</p></td><td><a class="action-link" href="#evidence/${encodeURIComponent(r.record_id)}?from=${encodeURIComponent(back)}">상세<span class="screen-reader"> ${escape(v.name)}</span></a></td></tr>`;}).join('')}</tbody></table></div>`;
}
export function card(record, back='overview', compact=false) {
  if(record.scope==='recommendations')return recommendationCard(record,back);
  const primary=record.sources?.find(s=>s.kind==='article')||record.sources?.[0];
  const originalTime=primary?.kind==='daily_bar'?(primary.session_close_at||primary.raw?.observations?.at(-1)?.session_close_at):primary?.published_at||primary?.provider_at;
  return `<article class="card" data-record="${escape(record.record_id)}"><header><h3>${escape(record.title)}</h3>${badge(record.current_validity||'unknown')}</header><p class="subtle">${record.scope==='issues'&&record.entities?.length?'원문 이름 일치: '+record.entities.map(t=>escape(t.name+' ('+t.market+')')).join(' · '):escape(record.symbol||'시장 이슈')+' · '+escape(record.market||'시장 미확인')}</p>${record.sources?.some(s=>s.validity?.usage==='eod_research')?'<p class="notice">완료 일봉 연구 · 실시간 가격 아님</p>':''}${record.scope==='issues'?'<p class="badge">기사 기반 분석</p>':''}${record.price_state!=='verified'?'<p class="notice">가격 반응 확인 필요</p>':''}<div class="meta"><span>분석 ${escape(time(record.analysis_completed_at))}</span><span>${primary?.kind==='daily_bar'?'일봉 마감':'원문'} ${escape(time(originalTime))}</span></div>${priceSummary(record)}${list(record.facts?.slice(0,compact?1:2))}<div class="counter"><h3>주요 반대 근거</h3>${list(record.counterevidence?.slice(0,compact?1:2))}</div><a class="back" href="#evidence/${encodeURIComponent(record.record_id)}?from=${encodeURIComponent(back)}">근거와 사건 흐름 보기 →</a></article>`;
}
// Presentation of query-supplied validity only; never recalculate policy or TTL.
export function recordCounts(records=[]) {
  return {current:records.filter(r=>r.current_validity==='current').length,
    expired:records.filter(r=>r.current_validity==='expired').length,
    unknown:records.filter(r=>!['current','expired'].includes(r.current_validity)).length};
}
export function currentFirst(records=[]) {
  return records.map((r,i)=>({r,i})).sort((a,b)=>(a.r.current_validity==='current'?0:1)-(b.r.current_validity==='current'?0:1)||a.i-b.i).map(x=>x.r);
}
export const countText = counts => `현재 유효 ${number(counts.current)}건 · 지난 자료 ${number(counts.expired)}건${counts.unknown?` · 유효성 미확인 ${number(counts.unknown)}건`:''}`;
export function scopeStatus(group={}) {
  const rows=group.records||[], counts=recordCounts(rows), a=group.last_attempt;
  const failed=a&&(a.outcome==='failed'||a.input_state==='failed');
  let state,title,message;
  if(counts.current){state='current';title='현재 유효';message=failed?'최근 분석은 완료하지 못했어. 아래 현재 유효 자료는 이전 게시에서 유지 중이야.':'각 항목의 원래 분석과 근거 시각을 확인해.';}
  else if(failed){state='failed';title='판단 대기';message='입력 자료를 확보하지 못해 새 판단을 만들지 못했어. 조건을 통과한 종목이 없다는 뜻은 아니야.';}
  else if(rows.length){state=counts.expired===rows.length?'expired':'unknown';title=counts.expired===rows.length?'이전 자료 · 만료':'유효성 미확인';message='과거 게시 자료를 보존하고 있어. 현재 판단으로 사용할 수 없어.';}
  else if(group.state==='zero'&&group.current){state='zero';title='조건 충족 0건';message='분석을 마쳤고 해당하는 항목은 0건이야.';}
  else if(group.state==='excluded'||['excluded','blocked'].includes(a?.outcome)){state='excluded';title='검사 보류';message='필요한 근거·자격 검사를 충족하지 못해 게시를 보류했어.';}
  else {state='unknown';title='판단 대기';message='게시 가능한 자료를 확인하지 못했어. 정상 0건을 뜻하지 않아.';}
  return {state,title,message,counts,failed};
}
export function publicationDetails(group,extra='') {
  const c=group.current,a=group.last_attempt;
  if(!c&&!a&&!extra)return '';
  return `<details class="publication-details"><summary>분석·게시 이력과 보류 근거</summary>${extra}${a?`<p>최근 시도: ${escape(labels[a.outcome]||reason(a.outcome))}</p><p>게시 시도 기록 ${escape(time(a.attempted_at))}</p><p>입력 묶음 완료 ${escape(time(a.run_completed_at))}</p><p>원래 분석 완료 ${escape(time(a.analysis_completed_at))}</p>${inputNotices((a.input_reasons||[]).filter(x=>!x.scopes||x.scopes.includes(group.scope)))}${a.excluded_reasons?.length?`<p>보류 사유: ${[...new Set(a.excluded_reasons.map(reason))].map(escape).join(' · ')}</p>`:''}`:''}${c?`<dl><dt>원래 게시</dt><dd>${escape(time(c.published_at))}</dd><dt>원래 분석</dt><dd>${escape(time(c.analysis_completed_at))}</dd><dt>당시 게시·제외</dt><dd>${escape(number(c.eligible_count))}건 · ${escape(number(c.excluded_count))}건 (현재 유효 건수와 별개)</dd><dt>원래 실행</dt><dd class="mono">${escape(c.run_id)}</dd><dt>정확한 게시 시각</dt><dd class="mono">${escape(c.published_at)}</dd></dl>`:''}</details>`;
}
// The original analysis timestamp is not the latest run completion timestamp.
export function scopeTimeline(group={}) {
  const a=group.last_attempt,c=group.current;
  const completed=group.attempt_completion?.state==='confirmed'?group.attempt_completion.completed_at:null;
  return {attempt:completed||null,publication:c?.published_at||null,
    publicationLabel:c===null?'없음':c?.published_at?time(c.published_at):'미확인',
    attemptLabel:completed?time(completed):a===null?'기록 없음':'미확인'};
}
export function scopePanel(group, primary=false, articleGroup={}) {
  const status=scopeStatus(group),name=scopeNames[group.scope],timeline=scopeTimeline(group);
  const headline=primary?(status.counts.current?`현재 유효 추천 ${number(status.counts.current)}건`:status.title==='판단 대기'?'추천 판단 대기':`추천 · ${status.title}`):name;
  const limits=(group.last_attempt?.input_reasons||[]).filter(x=>x.reason==='provider_rate_limited'&&(!x.scopes||x.scopes.includes(group.scope)));
  let message=status.message;
  if(primary&&status.failed){
    message=limits.some(x=>x.input_kind==='price')?'가격 자료를 받지 못해 추천 분석을 완료하지 못했어.':'입력 자료를 확인하지 못해 추천 분석을 완료하지 못했어.';
    if(group.records?.length)message+=' 이전 게시 자료는 원래 시각과 유효 상태로 보존하고 있어.';
  }
  const state=status.failed?'failed':status.state,stateLabel=status.failed?'최근 시도 실패':status.title;
  const extra=`<p>${escape(status.message)}</p>${limits.length?'<p>요청 제한 해제 기준이 지났어도 자동 재실행·정상 응답을 뜻하지 않아. 현재 실행 예정 시각은 이 조회 자료로 확인할 수 없어.</p>':''}`;
  return `<section class="panel scope-panel ${primary?'recommendation-summary':'support-tile'}" data-scope="${escape(group.scope)}" data-status="${escape(state)}"><header class="section-heading"><h2>${escape(headline)}</h2>${badge(state,stateLabel)}</header>${primary?`<p class="summary-reason">${escape(message)}</p>`:''}<div class="scope-actions"><a class="action-link ${primary?'primary-cta':''}" href="#evidence?scope=${escape(group.scope)}">${primary?'추천 목록·상태 보기':escape(name)+' 전체조회'} <span class="action-icon" aria-hidden="true">→</span></a>${primary&&articleGroup.records?.length?'<a class="action-link secondary-cta" href="#evidence?scope=issues">관련 기사 근거 보기 <span class="action-icon" aria-hidden="true">→</span></a>':''}</div><div class="summary-meta"><p class="scope-totals">${escape(countText(status.counts))}</p><dl class="status-times"><dt>최근 시도 완료</dt><dd>${escape(timeline.attemptLabel)}</dd><dt>마지막 게시</dt><dd>${escape(timeline.publicationLabel)}${group.current?.outcome==='partial'?' · 일부 게시':''}${group.current?.synthetic?' · 합성 검증 자료':''}</dd></dl></div>${primary&&limits.length?`<p class="limit-summary">${escape(inputReason(limits[0]))}</p>`:''}${group.current?.daily_selection?`<p class="subtle">한국장 · 하루 최대 ${escape(group.current.daily_selection.daily_limit)}종목 · ${escape(group.current.daily_selection.day)} 명단 고정 · 검증 통과 ${escape(group.current.daily_selection.qualified_count)}종목 중 ${escape(group.current.daily_selection.selected_count)}종목 게시</p>`:''}${publicationDetails(group,extra)}</section>`;
}
// Overview-only excerpt. Full cards and evidence detail retain every claim,
// counterargument and price limitation; this preview does not assert causality.
export function compactPreview(record) {
  if(record.scope==='recommendations')return recommendationCard(record,'overview');
  const primary=record.sources?.find(s=>s.kind==='article')||record.sources?.[0];
  const original=primary?.kind==='daily_bar'?(primary.session_close_at||primary.raw?.observations?.at(-1)?.session_close_at):primary?.published_at||primary?.provider_at;
  return `<article class="card compact-preview" data-record="${escape(record.record_id)}"><h3 class="preview-title">${escape(record.price_reference?.name||record.title)}</h3>${priceSummary(record)}<p class="preview-fact">${escape(record.facts?.[0]?.text||'확인된 사실 자료 없음')}</p><div class="meta"><span>${primary?.kind==='daily_bar'?'일봉 마감':'원문'} ${escape(time(original))}</span>${badge(record.current_validity||'unknown')}</div><a class="back" href="#evidence/${encodeURIComponent(record.record_id)}?from=overview">전체 근거 보기 →</a></article>`;
}
export function previewSection(group, always=false) {
  const rows=currentFirst(group.records);
  if(!rows.length){
    if(!always)return '';
    const status=scopeStatus(group);
    const message=status.state==='zero'?'분석을 완료했지만 조건을 충족한 추천은 0건이야.':status.failed?'가격·입력 자료 확인 전에는 새 추천과 가격을 표시할 수 없어.':status.state==='excluded'?'필수 검사를 충족하지 못해 추천 게시를 보류했어.':'현재 확인된 추천 게시 자료가 없어. 정상 0건 판정은 아니야.';
    return `<section class="overview-content recommendation-results" data-content-scope="recommendations"><header class="section-heading"><h2>추천 결과</h2><a class="action-link" href="#evidence?scope=recommendations">추천 목록·상태 보기 →</a></header><p class="result-empty">${escape(message)}</p></section>`;
  }
  return `<section class="overview-content" data-content-scope="${escape(group.scope)}"><header class="section-heading"><h2>${escape(scopeNames[group.scope])} 근거</h2><a class="action-link" href="#evidence?scope=${escape(group.scope)}">전체 ${number(rows.length)}건 보기 →</a></header><p class="subtle">미리보기 ${Math.min(3,rows.length)}건 / 전체 ${number(rows.length)}건 · 현재 유효 자료 우선</p><div class="preview-cards">${rows.slice(0,3).map(compactPreview).join('')}</div></section>`;
}
