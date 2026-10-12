import {escape,number,time} from './components.js';
const count=v=>Number.isInteger(v)?number(v):'미확인';
const confirmed=m=>Number.isInteger(m.success)&&Number.isInteger(m.cache_reused)?m.success+m.cache_reused:null;
export function universePanel(group){
  const attempt=group?.last_attempt, current=group?.current;
  const coverage=attempt?.universe_coverage||current?.universe_coverage;
  if(!coverage)return '';
  const different=!!current&&coverage.run_id!==current.run_id;
  return `<section class="panel universe-coverage" aria-label="종목 발굴과 분석 범위"><header class="section-heading"><h2>종목 발굴 · 분석 범위</h2><a class="action-link" href="#evidence?scope=recommendations">추천 목록 보기</a></header>
    <p class="subtle">공식 목록 확보와 일봉 정밀 분석은 다른 단계야. 아래는 ${escape(time(coverage.as_of))} 기준 기록이야.</p>
    ${different?'<p class="notice">이번 수집 범위와 보존된 이전 추천의 게시 회차가 달라. 이전 추천의 원래 시각을 확인해.</p>':''}
    ${coverage.registry_attempt?.state!=='complete'?'<p class="notice">공식 목록 갱신을 완료하지 못했어. 마지막 검증 목록의 원래 시각과 사용 가능 여부를 확인해.</p>':''}
    <div class="support-grid">${Object.entries(coverage.markets||{}).map(([market,m])=>`<section class="source"><h3>${market==='KR'?'국내':'미국'} 범위</h3>
      <p>등록 ${count(m.discovered)} · 목록 지원 ${count(m.supported)}</p>
      <p>이번 확인 ${count(confirmed(m))} / 예정 ${count(m.planned)} · 추천 ${count(m.final_recommendations)}</p>
      <p class="subtle">최신 가격 미확인 ${count(m.unprocessed_latest)} · 기준 거래일 ${escape((m.source_days||[]).join(', ')||'미확인')}</p>
      <details><summary>수집·선별 내역</summary><dl>
      <dt>확인된 시세 요청</dt><dd>${count(m.network_requested)}</dd><dt>요청 결과 미확인</dt><dd>${count(m.request_outcome_unknown)}</dd>
      <dt>새 수집 성공 / 캐시 재사용</dt><dd>${count(m.success)} / ${count(m.cache_reused)}</dd>
      <dt>실패 / 유예</dt><dd>${count(m.failed)} / ${count(m.deferred)}</dd>
      <dt>80봉 발굴 분석 가능 / 후보</dt><dd>${count(m.analyzable)} / ${count(m.screen_candidates)}</dd>
      <dt>추천 조건 미달 / 검사 보류</dt><dd>${count(m.qualification_hold)} / ${count(m.qualification_blocked)}</dd>
      <dt>응답 종목 대응 미확인</dt><dd>${count(m.identity_unavailable)}</dd></dl>
      <p>등록 종목은 목록 지원과 제외로 나뉘어. 예정 건수는 새 성공·캐시·실패·유예·결과 미확인의 합이야. 발굴 후보는 최종 추천이 아니고, 미수집 종목을 추천 조건 미달로 세지 않아.</p>
      <p class="subtle">종류·지원 제외: ${Object.entries(m.listing_excluded_reasons||{}).map(([k,v])=>escape(exclusion(k))+' '+count(v)).join(' · ')||'없음'}</p></details></section>`).join('')}</div>
    <p class="subtle">${coverage.full_latest_analysis?'당시 지원 대상 전체의 최신 일봉 분석을 확인했어.':'전체 대상의 최신 일봉 분석 완료를 뜻하지 않아. 순환 확인을 계속해야 해.'} 미국 등록 주식은 보통주 전수 인증이 아니야.</p>
    <details><summary>범위와 게시 시점</summary><p>목록 조회 ${escape(time(coverage.registry_retrieved_at))} · 보존 게시 ${escape(time(current?.published_at))}</p><p>목록의 기준가·거래량은 선별 자료이며 최신 일봉 가격이 아니야. 실제 가격과 근거는 각 추천 상세에서 확인해.</p></details></section>`;
}
function exclusion(k){return ({management_listed:'관리종목',management_unknown:'관리 여부 미확인',liquidation_listed:'정리매매',liquidation_unknown:'정리매매 여부 미확인',not_domestic_stock_ST:'국내 주권 종류 외',preferred_or_class_unknown:'우선주·종류 미확인',spac_or_unknown:'SPAC·미확인',halted_or_unknown:'거래정지·미확인',provider_symbol_unsupported:'시세 심볼 미지원',not_registered_stock_type2:'미국 등록 주식 외',currency_unsupported:'통화 미지원',master_realtime_symbol_conflict:'종목 코드 충돌',cross_market_symbol_collision:'시장 간 심볼 충돌'})[k]||'지원 여부 미확인';}
export function discoveryPanel(r){
 const m=r.discovery_metrics;if(!m)return '';
 const pct=v=>typeof v==='number'?number(v)+'%':'미산정';
 return `<details class="panel"><summary>종목 발굴 지표 · 추천 자격과 별개</summary><p>확보 이력 ${count(m.observations)}개 · 80봉 기준 ${m.state==='analyzable'?'분석 가능':'이력 부족/확인 필요'}</p><dl><dt>20거래일 변화</dt><dd>${pct(m.return_20_pct)}</dd><dt>60거래일 변화</dt><dd>${pct(m.return_60_pct)}</dd><dt>120거래일 변화</dt><dd>${pct(m.return_120_pct)}</dd><dt>252거래일 고점 거리</dt><dd>${pct(m.distance_252_high_pct)}</dd><dt>20/60 평균 거래량 비</dt><dd>${m.volume_20_60_ratio==null?'미산정':number(m.volume_20_60_ratio)}</dd></dl><p>공시 위험 자료는 미확인이야. 위험이 0이라는 뜻이 아니야. 과거 추세·발굴 순위는 가치나 수익을 보증하지 않아.</p></details>`;
}
