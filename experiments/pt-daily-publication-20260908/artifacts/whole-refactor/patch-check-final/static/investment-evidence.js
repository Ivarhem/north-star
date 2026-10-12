/* Existing monitor extension. Source content is inserted only through textContent. */
(() => {
  'use strict';
  const root = document.querySelector('meta[name="root-path"]')?.content.replace(/\/$/, '') || '';
  const labels = {recommendations: '추천 근거', issues: '시장 이슈', gainers: '급등 관측'};
  const states = {updated: '현재 기준 유효 자료 · 분석 갱신 완료', checked_no_change: '현재 기준 유효 자료 · 기존 분석 재사용', partial: '부분·과거·시점 미확인 자료', failed: '최근 분석 실패', not_run: '아직 실행하지 않음'};
  const reasonLabels = {calendar_evidence_missing:'거래 세션 달력 근거 없음',calendar_coverage_unknown:'달력 확인 범위 밖',market_missing:'시장 근거 미확인',precise_provider_time_missing:'공급자 시각 미확인',provider_age_contract_missing:'자료 유효 기간 계약 없음',background_only:'과거 배경 자료',missing_latest_completed_session:'최근 완료 거래일 자료 부족',source_precision_conflict:'자료 시각 정밀도 충돌',required_gates_blocked:'필수 입력·보호 점검 미통과',integrity_blocked:'무결성 검사 미통과',undeclared_writer:'미선언 자료 변경 확인 필요',recommendation_run_identity_unverified:'추천 원본의 실행 식별자 연결 미확인'};
  const times = {later_context: '추천 후 수집/발표: 사후 맥락', unknown_time: '시점 미확인: 사전 성과 사용 불가', post_move_observation: '상승 후 관측: 예측 성과 아님', available_before_recommendation_not_performance_proof: '추천 전 관측 가능: 성과 입증 아님'};
  let data = null, scope = 'recommendations', filter = '', focus = '', loading = false;
  let market = 'all', back = null;
  const el = (tag, value, cls) => { const node = document.createElement(tag); if (value != null) node.textContent = String(value); if (cls) node.className = cls; return node; };
  const append = (parent, tag, value, cls) => { const child = el(tag, value, cls); parent.append(child); return child; };
  const button = (parent, label, action) => { const b = append(parent, 'button', label); b.type = 'button'; b.addEventListener('click', action); return b; };
  const safeUrl = value => { try { const u = new URL(value); return ['https:', 'http:'].includes(u.protocol) && !u.username && !u.password ? u.href : null; } catch (_) { return null; } };
  function lines(parent, heading, values) {
    if (!values?.length) return;
    append(parent, 'h4', heading);
    const list = append(parent, 'ul', null, heading === '핵심 관측' ? 'ie-observations' : ''); values.forEach(value => append(list, 'li', value));
  }
  function fold(parent, title, cls = '') {
    const details = append(parent, 'details', null, cls);
    append(details, 'summary', title);
    return details;
  }
  function shortTime(value) {
    if (!value) return '시각 미확인';
    if (/^\d{4}-\d{2}-\d{2}$/.test(value)) {
      const day = new Date(value + 'T00:00:00Z');
      return Number.isFinite(day.getTime()) && day.toISOString().slice(0,10) === value ? value.replaceAll('-', '.') + ' (날짜만 · 시각 미확인)' : '날짜 미확인';
    }
    if (!/(Z|[+-]\d{2}:\d{2})$/i.test(value)) return '시각/시간대 미확인';
    const instant = new Date(value);
    if (!Number.isFinite(instant.getTime())) return '시각 미확인';
    const parts = Object.fromEntries(new Intl.DateTimeFormat('ko-KR', {timeZone:'Asia/Seoul',year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',hourCycle:'h23'}).formatToParts(instant).map(p => [p.type,p.value]));
    return `${parts.year}.${parts.month}.${parts.day} ${parts.hour}:${parts.minute} KST`;
  }
  const brief = (value, max = 160) => {
    const s = String(value || '').replace(/^해석:\s*/, '').replaceAll('upstream', '기존 자료').replaceAll('trade_eligible', '검토 가능 여부').replaceAll('gate', '검증').replaceAll('negative', '부정적').replaceAll('positive', '긍정적').replaceAll('neutral', '중립적');
    return s.length > max ? s.slice(0,max) + '…' : s;
  };
  const friendlyGate = value => {
    const s = String(value).replace(/^[a-z][a-z0-9_]+\s*·\s*/, '');
    return /^[a-z][a-z0-9_]+$/.test(s) ? '제외 사유 있음 · 상세에서 원문 확인' : brief(s, 100);
  };
  const finite = value => typeof value === 'number' && Number.isFinite(value);
  const technicalNames = {atr14_pct:'14일 변동폭 비율',adx14:'14일 방향 강도 (DX)',mfi14:'MFI',cmf20:'CMF',return_5d_pct:'5일 등락률',return_20d_pct:'20일 등락률',near_20d_high_pct:'20일 고가와의 거리',volume_surge_vs_20d:'20일 평균 대비 거래량'};
  function compactCard(card, r, packet, corrections) {
    const head = append(card, 'header', null, 'ie-card-head');
    append(head, 'h3', r.label || r.name || r.symbol, 'ie-title');
    if (r.symbol) append(head, 'code', r.symbol, 'ie-symbol');
    const research = r.record_kind === 'research_watch';
    append(card, 'p', research ? '연구 관찰 전용 · 승인 추천 아님' : r.scope === 'gainers' ? '급등 관측 · 추천 아님' : r.scope === 'issues' ? '시장 이슈 · 연관 정보' : r.trade_eligible ? '기존 추천 · Paper 검토 가능 · 실주문 권한 없음' : '기존 추천 목록 · 승인 아님/미확인', 'ie-kind');
    if (r.scope === 'recommendations') append(card, 'p', r.gate_reasons?.length ? `차단/제외: ${friendlyGate(r.gate_reasons[0])}${r.gate_reasons.length > 1 ? ` 외 ${r.gate_reasons.length - 1}건` : ''}` : '차단/제외 사유 미제공', 'ie-caution');
    if (r.scope === 'issues' && r.article_publication) append(card, 'p', r.article_publication.price_verified ? '기사 기반 분석 · 가격 시점 확인' : '기사 기반 분석 · 가격 반응 확인 필요', 'ie-caution');
    append(card, 'p', `자료 기준 ${shortTime(r.as_of)}`, 'ie-time');
    if (r.scope === 'recommendations') append(card, 'p', `${research ? '후보 관측' : '추천 시각'} ${shortTime(research ? r.candidate_observed_at : r.recommended_at)}`, 'ie-time');
    append(card, 'p', `분석 시각 ${shortTime(r.analysis_generated_at)}`, 'ie-time');
    const observations = [];
    if (r.scope === 'issues') {
      if (finite(r.importance)) observations.push(`중요도 ${r.importance} · 호재 점수 아님`);
      if (finite(r.avg_1d_return_pct)) observations.push(`구성종목 평균 1일 등락 ${r.avg_1d_return_pct}%`);
      if (finite(r.avg_volume_spike)) observations.push(`구성종목 평균 거래량 ${r.avg_volume_spike}배`);
    } else {
      observations.push(finite(r.price) ? `가격 ${r.price.toLocaleString('ko-KR', {maximumFractionDigits:20})} ${r.currency || '통화 미확인'}` : '가격 관측값 미제공');
      if (finite(r.change_pct)) observations.push(`당일 등락 ${r.change_pct}%`);
      const tech = (r.technical_observations || []).filter(t => finite(t.value));
      const order = ['mfi14','cmf20','atr14_pct','volume_surge_vs_20d','return_5d_pct','return_20d_pct','near_20d_high_pct','adx14'];
      for (const t of [...tech].sort((a,b) => order.indexOf(a.key)-order.indexOf(b.key))) {
        if (observations.length >= 3) break; // Display disclosure only. Full evidence below remains intact.
        observations.push(`${technicalNames[t.key] || '기술 관측'}: ${t.value}${t.unit || ''}`);
      }
      if (!tech.length) observations.push('기술 지표 수치 미제공');
    }
    lines(card, '핵심 관측', observations.length ? observations : ['관측 수치 미제공']);
    if (r.technical_observations?.length && r.technical_as_of !== r.as_of) append(card, 'p', `기술 자료 ${shortTime(r.technical_as_of)}`, 'ie-time');
    if (r.price_as_of && r.price_as_of !== r.as_of) append(card, 'p', `가격 자료 ${shortTime(r.price_as_of)}`, 'ie-time');
    const interpretation = append(card, 'section', null, 'ie-interpretation');
    append(interpretation, 'h4', '해석'); append(interpretation, 'p', brief(r.interpretation, 180) || '해석 입력 미제공');
    if (r.cause_status === 'unknown') append(interpretation, 'p', '상승 원인 미확인 · 연관 이슈는 인과 입증이 아님', 'ie-caution');
    const opposing = r.opposing_evidence || [];
    const specific = opposing.filter(s => /상충/.test(s)).concat(opposing.filter(s => !/상충/.test(s) && /약화 관측|기존 추천 위험|gate\/제외/.test(s)));
    const keyOpposing = [...new Set(specific.length ? specific : opposing)];
    lines(card, '반대·약화 근거', keyOpposing.slice(0,2).map(s => brief(s,150)));
    if (!opposing.length) append(card, 'p', '반대 근거 입력 미제공', 'ie-caution');
    lines(card, '재검토 조건', (r.reconsideration || []).slice(0,2).map(s => brief(s,140)));
    if (!r.reconsideration?.length) append(card, 'p', '재검토 조건 입력 미제공', 'ie-caution');
    const sources = (packet.sources || []).filter(s => r.source_ids.includes(s.id));
    const sourceLimits = sources.filter(s => !safeUrl(s.url) || s.unknowns?.length || s.conflicting_fields?.length || ['unknown_time','historical','future_time'].includes(s.time_class));
    append(card, 'p', sources.length ? `연결 출처 ${sources.length}개 · 원문/시점 확인 필요 ${sourceLimits.length}개 · 사전 성과 입증 아님` : '외부 출처 없음 · 원인/사전 성과 확인 불가', 'ie-caution');
    if (r.unknowns?.length) append(card, 'p', `미확인 ${r.unknowns.length}건: ${r.unknowns.slice(0,2).map(s => brief(s,100)).join(' · ')}${r.unknowns.length > 2 ? ' · 나머지는 전체 근거에서 확인' : ''}`, 'ie-caution');
    if (r.rationale_status === 'retrospective_revision') append(card, 'p', '사후 개정 있음 · 최초 수락 사유/정보집합 보존', 'ie-caution');
    if (corrections.length) append(card, 'p', `정정 기록 ${corrections.length}건 · 전체 근거에서 확인`, 'ie-caution');
  }
  function render() {
    const target = document.getElementById('investment-evidence-content');
    if (!target || !data) return;
    const active = document.activeElement;
    const focusLabel = target.contains?.(active) && active?.tagName === 'BUTTON' ? active.textContent : null;
    const inputFocus = target.contains?.(active) ? active?.getAttribute?.('aria-label') : null;
    target.replaceChildren();
    document.querySelectorAll('[data-today-scope]').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.todayScope === scope)));
    const status = data.status || {}, scoped = !data.selectedSnapshot && data.scope_snapshots?.[scope];
    const packet = scoped && (scope === 'issues' || scoped.id !== data.snapshot?.id) ? scoped : data.snapshot;
    const publication = !data.selectedSnapshot && data.scope_publications?.[scope];
    const limited = ['partial','failed'].includes(status.state) || status.current_usable !== true || publication?.retained_from_previous_attempt || publication?.current_usable === false || packet?.current_usable === false || Object.values(status.coverage || packet?.coverage || {}).some(v => !['available','empty'].includes(v.state) || v.current_usable === false || v.source_errors?.length);
    const top = append(target, 'div', null, 'ie-status'); top.setAttribute('role', 'status');
    append(top, 'strong', states[status.state] || '상태 미확인');
    append(top, 'p', `현재 자료 ${status.current_usable === true ? '유효' : '유효성 확인 필요'} · ${packet?.complete ? '생성 당시 전체 완료본 보존' : '부분 분석/결과 없음'}`);
    if (limited) append(top, 'p', `마지막 유효 성공 ${shortTime(status.last_successful_at)}`, 'ie-time');
    if (['partial','failed'].includes(status.state)) append(top, 'p', packet?.complete ? '최근 자료는 불완전합니다. 이전 전체 완료본을 보존해 표시하며 최신 부분 결과는 별도로 볼 수 있습니다.' : '현재 부분 분석 또는 결과 없음 상태입니다. 전체 완료 결과가 아닙니다.', 'ie-caution');
    const coverageLabels = {available:'유효',empty:'유효한 빈 결과',partial:'자료 유효성 미충족',unavailable:'입력 미확보/불완전'};
    const coverageSummary = Object.entries(status.coverage || packet?.coverage || {}).map(([key,v]) => `${labels[key]}: ${coverageLabels[v.state] || '확인 필요'}`).join(' · ');
    if (limited) append(top, 'p', coverageSummary);
    const scopeCoverage = status.coverage?.[scope] || packet?.coverage?.[scope] || {};
    const articles = scope === 'issues' ? (publication?.article_publication || scopeCoverage.article_publication) : null;
    if (articles && !data.selectedSnapshot) {
      append(top, 'p', `검증된 기사 기반 게시 ${articles.eligible_count}건 / 제외 ${articles.excluded_count}건 · 기사 시점·편집 범위 확인이며 투자 판단·수익 확인이 아닙니다.`, 'ie-caution');
      if (articles.price_pending_count) append(top, 'p', `가격 반응 확인 필요 ${articles.price_pending_count}건`, 'ie-caution');
      if (!articles.current_usable) append(top, 'p', articles.confirmed_empty ? '입력 0건 확인 · 기사 편집 정책 또는 게시 조건 미확인으로 게시 보류' : '기사 게시 보류 · 적격 기사 근거 없음. 정상 0건과 다릅니다.', 'ie-caution');
      const articleReasons = {article_evidence_missing:'기사 근거 없음',article_producer_unavailable:'기사 생산 결과 불완전',article_producer_time_unverified:'분석 기준 시각 미확인',article_source_conflict:'기사 출처 정보 상충',article_record_identity_conflict:'기사 기록 식별자 충돌',precise_provider_time_missing:'발행 시각 또는 시각대 미확인',provider_age_contract_missing:'기사 편집 정책 미확인',background_only:'기사 편집 시간 범위 만료',future_source_or_collection:'미래 발행·수집 시각',source_collection_order_conflict:'발행·수집 순서 모순',source_precision_conflict:'기사 시각 정밀도 충돌'};
      if (articles.exclusion_reasons?.length) append(top, 'p', `제외 이유: ${[...new Set(articles.exclusion_reasons.map(r=>articleReasons[r] || '원문 시점·편집 조건 확인 필요'))].join(' · ')}`, 'ie-caution');
    }
    const limitations = [...(scopeCoverage.limitation_reasons || []), ...(scopeCoverage.gate_reason || '').split(';').filter(Boolean)];
    if (limited && limitations.length) append(top, 'p', `${articles?.current_usable ? '가격·전체 입력 제한' : '현재 범주 보류 사유'}: ${[...new Set(limitations.map(r => reasonLabels[r] || '원본 시점·자료 계약 확인 필요'))].join(' · ')}`, 'ie-caution');
    if (!data.selectedSnapshot && data.scope_publications?.[scope]) {
      const p = data.scope_publications[scope];
      if (limited) append(top, 'p', `${labels[scope]} 분석 ${shortTime(p.analysis_generated_at)} · 현재 ${p.current_usable ? '유효' : '유효성 확인 필요'}`, 'ie-time');
      if (p.retained_from_previous_attempt) append(top, 'p', '이 범주는 이전 유효 결과입니다. 다른 범주의 새 결과와 같은 실행으로 보지 않습니다.', 'ie-caution');
    }
    const banner = fold(top, '처리량·자료 상태·원본 시각', 'ie-status-audit');
    append(banner, 'p', coverageSummary);
    append(banner, 'p', `마지막 유효 성공 ${shortTime(status.last_successful_at)}`, 'ie-time');
    if (!data.selectedSnapshot && data.scope_publications?.[scope]) {
      const p = data.scope_publications[scope];
      append(banner, 'p', `${labels[scope]} generation ${p.snapshot_id} · 실행 ${p.run_id || '미확인'} · 게시 ${p.published_at} · 분석 ${p.analysis_generated_at}`);
    }
    append(banner, 'strong', states[status.state] || status.state);
    append(banner, 'p', `최근 시도 ${status.attempted_at || '없음'} · 마지막 실제 유효 성공 ${status.last_successful_at || '없음'}`);
    append(banner, 'p', `자료 처리: ${status.processing_state || status.state} · 오늘 사용 가능: ${status.current_usable === true ? '예' : '아니오 / 확인 필요'}`);
    append(banner, 'p', `표시 분석 생성 ${packet?.generated_at || '없음'} · ${packet?.complete ? '생성 당시 전체 완료본' : '부분 분석/결과 없음'} · 현재 ${packet?.current_usable ? '유효' : '과거/시점/상충 확인 필요'}`);
    if (['partial', 'failed'].includes(status.state)) append(banner, 'p', '최근 입력 전체 분석이 완료되지 않았습니다. 이전 전체 완료본이 있으면 보존하여 표시합니다.', 'ie-warning');
    const m = status.metrics || {};
    append(banner, 'p', `이번 처리: 신규 출처 ${m.unique_new_sources ?? '-'} · 신규 분석 ${m.new_analyses ?? '-'} · 재사용 ${m.reused_analyses ?? '-'} · 변경 ${m.changed_analyses ?? '-'} · ${m.processing_seconds ?? '-'}초 · 모델 ${m.model_calls ?? '미측정'}회 / ${m.model_tokens ?? '미측정'}토큰`);
    const coverage = status.coverage || packet?.coverage || {};
    for (const [key, value] of Object.entries(coverage)) {
      append(banner, 'p', `${labels[key]}: ${value.state === 'empty' ? '유효한 빈 결과' : value.state === 'unavailable' ? '입력 미확보/불완전' : value.state === 'partial' ? '자료 유효성 미충족' : '오늘 유효한 입력 확보'} · ${Object.values(value.inputs).map(v => `${v.count}건 / ${v.as_of || '기준시각 없음'} / ${v.state}`).join(' · ')}`);
      const invalid = Object.values(value.inputs).flatMap(v => (v.observations || []).filter(o => o.state !== 'fresh').map(o => `${o.entity} ${o.kind}: ${o.as_of || '시점 없음'} (${o.state})`));
      if (invalid.length) { const d = append(banner, 'details'); append(d, 'summary', `${labels[key]} 개별 관측시점 확인 (${invalid.length})`); lines(d, '컨테이너 생성시각과 별도 평가', invalid); }
      if (value.source_errors?.length) append(banner, 'p', `상충 출처 해석 보류: ${value.source_errors.join(', ')}`, 'ie-warning');
    }
    const controls = append(target, 'div', null, 'ie-controls');
    const canonicalScopes = document.querySelectorAll('[data-today-scope]');
    for (const [key, label] of Object.entries(labels)) {
      const b = button(controls, label, () => { scope = key; focus = ''; render(); }); b.setAttribute('aria-pressed', String(scope === key));
      // Retain old programmatic shortcuts; only one visible/keyboard scope control.
      b.dataset.evidenceScope = key;
      b.hidden = canonicalScopes.length === 3;
    }
    if (back) button(controls, '이전 분석 목록으로 돌아가기', () => { ({scope, filter, focus, market} = back); back = null; render(); });
    const marketLabel = append(controls, 'label', '명시된 시장 ');
    const marketSelect = append(marketLabel, 'select'); marketSelect.setAttribute('aria-label', '분석 시장');
    for (const [value, label] of [['all','전체 시장'],['KR','한국'],['US','미국'],['unknown','시장 미확인']]) { const option = append(marketSelect, 'option', label); option.value = value; }
    marketSelect.value = market;
    marketSelect.addEventListener('change', () => { market = marketSelect.value; focus = ''; render(); });
    const inputLabel = append(controls, 'label', '정확한 티커 ');
    const input = append(inputLabel, 'input'); input.value = filter; input.placeholder = '예: 005930.KS'; input.setAttribute('aria-label', '정확한 티커');
    input.addEventListener('change', () => { filter = input.value.trim().toUpperCase(); focus = ''; render(); });
    if (filter || focus) button(controls, '필터 해제', () => { filter = ''; focus = ''; render(); });
    button(controls, '상태 새로 확인', () => load(true));
    if (data.latest_attempt_snapshot_id && (data.latest_attempt_snapshot_id !== packet?.id || articles?.excluded_count)) button(controls, '최근 부분 분석 보기', () => load(true, data.latest_attempt_snapshot_id));
    const selectLabel = append(controls, 'label', '변경 이력 ');
    const select = append(selectLabel, 'select'); select.setAttribute('aria-label', '분석 변경 이력');
    const current = append(select, 'option', '최근 정상 결과'); current.value = '';
    for (const h of data.history || []) { const option = append(select, 'option', `${shortTime(h.generated_at)} · ${h.complete ? '완료' : '부분'}`); option.value = h.id; }
    select.value = data.selectedSnapshot || '';
    select.addEventListener('change', () => load(true, select.value));
    if (!packet) { append(target, 'p', '표시할 분석 결과가 없습니다. 장마감 근거 단계의 입력과 실행 상태를 확인하세요.'); return; }
    append(target, 'p', '현재 자료를 바탕으로 한 관측·해석입니다. 뒤늦게 알려진 사실과 급등 설명은 추천 당시 근거 또는 예측 성과로 사용하지 않습니다.', 'ie-warning');
    const all = packet.records || [];
    const linkedRecords = [...new Map([...(data.snapshot?.records || []), ...Object.values(data.scope_snapshots || {}).flatMap(p=>p.records || []), ...all].map(r=>[r.id,r])).values()];
    const relatedIssues = new Set(all.filter(r => r.symbol === filter).flatMap(r => (r.issue_links || []).map(l => l.issue_id)));
    const rows = all.filter(r => r.scope === scope && (market === 'all' || (r.market || r.source_time?.market || 'unknown') === market) && (!filter || r.symbol === filter || relatedIssues.has(r.id)) && (!focus || r.id === focus));
    if (!rows.length) {
      const validity = data.scope_publications?.[scope]?.current_validity || coverage[scope];
      append(target, 'p', !filter && !focus && market === 'all' && validity?.state === 'empty' && validity?.current_usable === true
        ? `${scope === 'recommendations' ? '조건을 충족한 추천 없음 · ' : ''}${labels[scope]}: 정상 분석 완료 · 0건 (유효한 빈 결과)`
        : '이 범위/필터에 표시할 관측이 없습니다. 위 입력 확보 상태와 구분하여 확인하세요.');
    }
    for (const r of rows) {
      const shell = append(target, 'article', null, 'ie-card'); shell.dataset.evidenceId = r.id;
      const corrections = (data.corrections || []).filter(c => c.target_id === r.id || r.source_ids.includes(c.target_id));
      compactCard(shell, r, packet, corrections);
      const card = fold(shell, '전체 근거·지표 계산식·원본 시각', 'ie-evidence-audit');
      append(card, 'h3', r.label || `${r.name || r.symbol} · ${r.symbol}`);
      if (r.record_kind === 'research_watch') append(card, 'p', `연구 관찰 전용 · 승인 추천 아님 · 후보 관측 ${r.candidate_observed_at || '미확인'}`, 'ie-warning');
      if (r.scope === 'recommendations') lines(card, '기존 gate/제외 사유', r.gate_reasons?.length ? r.gate_reasons : ['gate/제외 사유 입력 미제공']);
      append(card, 'p', `${labels[r.scope]} · 개정 ${r.revision} · 자료 기준 ${r.as_of || '미확인'}`);
      append(card, 'p', `최초 관측 ${r.first_seen_at} · 수락 ${r.accepted_at} · 분석 ${r.analysis_generated_at}`, 'ie-meta');
      if (r.source_time) {
        const t = r.source_time;
        append(card, 'p', `자료 종류 ${t.source_kind} · 시장 ${t.market || '미확인'} · 거래일 ${t.trading_date || '미확인'} · 원본 ${t.provider_value || '미확인'} (${t.precision}) · 수집 ${t.fetched_at || '미확인'}`, 'ie-meta');
      }
      if (r.upstream_id) append(card, 'p', `원본 사건 ID ${r.upstream_id} · 원본 개정 ${r.upstream_revision || '미제공'}`, 'ie-meta');
      if (r.recommended_at) append(card, 'p', `원본 추천 시각 ${r.recommended_at} · 기존 판정 ${r.action || '미제공'} · 승인 가능 ${r.trade_eligible === true ? 'upstream true (실주문 권한 아님)' : '아니오/미확인'}`);
      if (r.original_rationale) {
        append(card, 'p', `최초 수락 사유 (${r.original_rationale.first_accepted_at}): ${r.original_rationale.reason || '입력에 미제공'}`);
        append(card, 'p', '최초 수집 정보집합을 보존합니다. 추천 당시 알려졌음을 독립 검증한 정보집합은 아닙니다.', 'ie-meta');
        if (r.rationale_status === 'retrospective_revision') append(card, 'p', `추후 분석 개정 (${r.analysis_generated_at}): ${r.reason || '사유 미제공'} · 최초 사유/출처 집합은 변경하지 않음`, 'ie-warning');
      }
      lines(card, '관측 사실', r.facts);
      if (r.unverified_price_evidence) {
        const unverified = fold(card, '미검증 가격 자료·기존 가설 (현재 사실 아님)', 'ie-warning');
        lines(unverified, '시점·가격 반응 확인 전 원본 자료', r.unverified_price_evidence.facts || []);
        if (r.unverified_price_evidence.narrative) append(unverified, 'p', `기존 가설: ${r.unverified_price_evidence.narrative}`);
        lines(unverified, '검증 전 비교 가설', r.unverified_price_evidence.reconsideration || []);
      }
      if (r.technical_observations?.length) lines(card, '실제 기술 관측', r.technical_observations.map(t => `${t.label}: ${t.value}${t.unit} · ${t.period_and_basis} · 기준 ${t.as_of || '미확인'} · ${t.source}`));
      append(card, 'h4', '해석과 기업 연결'); append(card, 'p', r.interpretation);
      if (r.narrative) { append(card, 'p', r.upstream_narrative_label); append(card, 'p', r.narrative); }
      const links = append(shell, 'div', null, 'ie-controls');
      for (const link of r.issue_links || []) {
        const issue = linkedRecords.find(x => x.id === link.issue_id);
        button(links, `연관 이슈: ${issue?.label || link.issue_id}`, () => { back = {scope, filter, focus, market}; scope = 'issues'; focus = link.issue_id; filter = ''; market = 'all'; render(); });
        append(card, 'p', `기업 연결 근거: ${link.basis.map(b => `${b.symbol} / upstream ${b.basis}`).join(', ')} (연관, 인과 미확인)`);
      }
      if (r.scope === 'issues') {
        for (const linked of linkedRecords.filter(x => x.issue_links?.some(l => l.issue_id === r.id))) button(links, `${labels[linked.scope]} ${linked.symbol}`, () => { back = {scope, filter, focus, market}; scope = linked.scope; filter = linked.symbol; focus = ''; market = 'all'; render(); });
        append(card, 'p', `원본 기업 관계: ${(r.relations || []).map(b => `${b.symbol} (${b.basis})`).join(', ') || '미제공'}`);
      }
      if (r.scope === 'recommendations') button(links, r.record_kind === 'research_watch' ? '현재 연구 관찰 카드로 이동' : '현재 추천 상세로 이동', async () => {
        if (typeof switchMonitorTab === 'function') switchMonitorTab('overview');
        if (typeof ensureTabLoaded === 'function') await ensureTabLoaded('overview');
        const card = [...document.querySelectorAll('.recommendation-card')].find(c => [...c.querySelectorAll('code')].some(c => c.textContent.trim() === r.symbol));
        if (card) { card.scrollIntoView({block: 'center'}); card.setAttribute('tabindex', '-1'); card.focus(); }
      });
      lines(card, '반대·약화 근거', r.opposing_evidence);
      lines(card, '아직 모르는 점', r.unknowns);
      lines(card, '재검토 조건', r.reconsideration);
      const details = fold(shell, `출처와 시점 (${r.source_ids.length})`, 'ie-provenance');
      for (const sid of r.source_ids) {
        const s = packet.sources.find(x => x.id === sid); if (!s) continue;
        const box = append(details, 'div', null, 'ie-source'); const url = safeUrl(s.url);
        if (url) { const a = append(box, 'a', s.title || '원문'); a.href = url; a.target = '_blank'; a.rel = 'noopener noreferrer'; } else append(box, 'span', s.title || '원문 링크 미확인');
        append(box, 'p', `${s.time_class === 'historical' ? '과거 자료 (7일 초과)' : s.time_class === 'unknown_time' ? '시점 미확인 자료' : s.time_class === 'future_time' ? '미래 발표시각 입력: 사실 확인 필요' : '발표시각 있는 자료'} · 발표 ${s.published_at || '시각 미확인'} · 최초 관측 ${s.first_seen_at} · 수락 ${s.accepted_at} · 개정 ${s.revision}`);
        append(box, 'p', `${s.id} · 원본 ID ${s.upstream_id || '미제공'}`, 'ie-meta');
        if (s.upstream_aliases?.length) append(box, 'p', `생산자별 ID/개정: ${s.upstream_aliases.map(a => `${a.upstream_id || '미제공'} / ${a.upstream_revision || '미제공'}`).join(', ')}`, 'ie-meta');
        if (s.conflicting_fields?.length) {
          append(box, 'p', `해당 출처 해석 보류: ${s.conflicting_fields.join(', ')} 상충`, 'ie-warning');
          for (const v of s.metadata_variants || []) append(box, 'p', `${v.producer} · ${v.source_id || v.id || 'ID 미제공'} · 발표 ${v.published_at || '미제공'} · ${v.title || ''} · ${v.snippet || ''}`);
        }
        append(box, 'p', s.interpretation);
        const temporal = r.temporal_links?.find(l => l.source_id === sid);
        append(box, 'p', times[temporal?.relation] || '시점별 원문 확인 필요 · 사전 성과 입증 불가', 'ie-warning');
        lines(box, '출처 불확실성', s.unknowns);
      }
      for (const c of (data.corrections || []).filter(c => c.target_id === r.id || r.source_ids.includes(c.target_id))) append(card, 'p', `정정 기록 ${c.recorded_at} · ${c.author}: ${c.note}`, 'ie-warning');
      const provenance = (data.provenance || []).filter(p => p.entity_id === r.id);
      if (provenance.length) { const d = append(card, 'details'); append(d, 'summary', `생산자 실행 이력 (${provenance.length})`); lines(d, '동일 사건의 원본 ID·실행시각', provenance.map(p => `${p.upstream_id || 'ID 없음'} · ${p.producer_run_at || '시각 없음'}`)); }
      const raw = fold(shell, '감사용 전체 필드 (원본 값·정밀도 유지)', 'ie-raw-audit');
      append(raw, 'pre', JSON.stringify({record:r,sources:packet.sources.filter(s=>r.source_ids.includes(s.id)),corrections,provenance}, null, 2));
    }
    if (focusLabel) {
      const restore = [...(target.querySelectorAll?.('button') || [])].find(b => !b.hidden && b.textContent === focusLabel);
      (restore || target.querySelector?.('.ie-controls button:not([hidden]), .ie-controls input, .ie-controls select'))?.focus();
    }
    if (inputFocus) [...(target.querySelectorAll?.('input, select') || [])].find(n => n.getAttribute('aria-label') === inputFocus)?.focus();
  }
  async function load(force = false, snapshot = '') {
    if (loading || (data && !force)) { if (data) render(); return; }
    loading = true;
    try {
      const response = await fetch(`${root}/api/investment-evidence${snapshot ? '?snapshot_id=' + encodeURIComponent(snapshot) : ''}`, {credentials: 'same-origin', cache: 'no-store'});
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      data = await response.json(); data.selectedSnapshot = snapshot; render();
    } catch (error) {
      const target = document.getElementById('investment-evidence-content');
      if (data) render();
      if (target) { const warning = el('p', `근거 상태 조회 실패 (${error.message}). ${data ? '이전에 조회한 화면을 보존합니다.' : '결과를 확인하지 못했습니다.'}`, 'ie-warning'); warning.setAttribute('role', 'alert'); target.prepend(warning); button(warning, '다시 조회', () => load(true)); }
    } finally { loading = false; }
  }
  window.selectInvestmentEvidenceScope = value => { if (!labels[value]) return; scope = value; filter = ''; focus = ''; back = null; render(); };
  window.loadInvestmentEvidence = load;
  window.openInvestmentEvidence = sym => { filter = String(sym || '').toUpperCase(); focus = ''; scope = 'recommendations'; if (typeof switchMonitorTab === 'function') switchMonitorTab('evidence'); load(); };
  document.addEventListener('click', event => { const b = event.target.closest('[data-investment-symbol]'); if (b) window.openInvestmentEvidence(b.dataset.investmentSymbol); });
  if (location.hash === '#evidence') load();
})();
