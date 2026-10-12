from pathlib import Path
root=Path('paper-trader')
p=root/'static/monitor.html';s=p.read_text()
s=s.replace('<title>Paper Trader Recommendation Console</title>','<title>Paper Trader · 분석과 검증</title>')
s=s.replace('판단 권한과 차단 사유를 먼저 보고, 위원회·Risk Gate·보조 근거는 펼쳐서 확인합니다.','추천과 시장 관측을 읽고, 근거와 한계를 확인하세요. 모의 연구용이며 실주문 권한은 없습니다.')
s=s.replace('>Logout</button>','>로그아웃</button>')
nav='''  <nav class="main-navigation" aria-label="주 목적지">
    <button type="button" data-main-group="today" aria-pressed="true">오늘 분석</button>
    <button type="button" data-main-group="validation" aria-pressed="false">성과 검증</button>
    <button type="button" data-main-group="paper" aria-pressed="false">모의 운용</button>
    <button type="button" data-main-group="operations" aria-pressed="false">운영 상태</button>
  </nav>
'''
s=s.replace('  <nav class="monitor-tabs"',nav+'  <nav class="monitor-tabs"')
s=s.replace('aria-label="monitor sections"','aria-label="현재 목적지의 화면"')
s=s.replace('data-tab="overview">추천<','data-tab="overview">추천 목록<').replace('data-tab="evidence">투자 근거<','data-tab="evidence">분석 근거<')
s=s.replace('  <main class="layout ux-layout">','''  <nav id="group-detail-links" aria-label="관련 상세 화면"></nav>
  <nav id="today-scopes" class="today-scopes" aria-label="오늘 분석 영역">
    <button type="button" data-today-scope="recommendations" aria-pressed="true">추천종목</button>
    <button type="button" data-today-scope="issues" aria-pressed="false">이슈</button>
    <button type="button" data-today-scope="gainers" aria-pressed="false">급등주</button>
  </nav>
  <p id="screen-load-state" class="screen-load-state" role="status" aria-live="polite"></p>
  <main class="layout ux-layout">''')
s=s.replace('      <div id="validation-daily-metrics"','      <details id="validation-observation-details" open><summary>성과 지표·관측 결과 전체 보기</summary>\n      <div id="validation-daily-metrics"')
s=s.replace('      <div id="validation-main-cards" class="audit-card-list"></div>','      <div id="validation-main-cards" class="audit-card-list"></div>\n      </details>')
s=s.replace('  <link rel="stylesheet" href="./static/style.css?v=20260810portfolioDecision1">','  <link rel="stylesheet" href="./static/style.css?v=20260810portfolioDecision1">\n  <link rel="stylesheet" href="./static/monitor-readability.css?v=BUILD">')
s=s.replace('</body>','<script src="./static/monitor-navigation.js?v=BUILD"></script>\n</body>')
p.write_text(s);(root/'static/monitor-mobile-live.html').write_text(s)
p=root/'static/monitor.js';s=p.read_text()
s=s.replace("  if (next === 'evidence') {", "  window.monitorNavigation?.sync(next);\n  if (next === 'evidence') { document.getElementById('screen-load-state')?.replaceChildren();")
s=s.replace('<div class="empty-state">No data yet.</div>','<div class="empty-state">표시할 자료가 없습니다. 아직 수집되지 않았거나 조회되지 않은 상태일 수 있습니다.</div>')
s=s.replace('`<div class="table-wrap"><table class="data-table"><thead><tr>${headers.map((h) => `<th>${h}</th>`)','`<p class="table-scroll-hint">표가 넓으면 이 표 안에서 좌우로 이동하세요. 각 값의 단위는 열 제목과 셀을 확인하세요.</p><div class="table-wrap" role="region" aria-label="${escapeHtml(headers.join(\' · \'))}" tabindex="0"><table class="data-table"><thead><tr>${headers.map((h) => `<th scope="col">${h}</th>`)')
a=s.index('  let inferredNextRunAt =');b=s.index("  setHtml('validation-worker-summary'",a)
s=s[:a]+'''  // A cadence recommendation is not a scheduled-run receipt.
  const nextRun = workerStatus.next_run_at ? fmtDateTime(workerStatus.next_run_at) : '예정 미확인';
  const nextIn = workerStatus.next_run_in_sec == null ? '미확인' : fmtDurationSec(workerStatus.next_run_in_sec);
'''+s[b:]
s=s.replace('다음 예상 ${nextRun}', '다음 예정 ${nextRun}')
s=s.replace('worker.consecutive_failures ?? 0',"worker.consecutive_failures ?? '미확인'").replace('worker.saved?.inserted ?? sim.saved?.inserted ?? 0',"worker.saved?.inserted ?? sim.saved?.inserted ?? '미확인'").replace('worker.saved?.skipped ?? sim.saved?.skipped ?? 0',"worker.saved?.skipped ?? sim.saved?.skipped ?? '미확인'")
marker="  setHtml('validation-daily-metrics', `"
pos=s.index(marker,s.index('function renderValidationMain'))
s=s[:pos]+'''  const observationDetails = document.getElementById('validation-observation-details');
  if (observationDetails && observationDetails.dataset.hasRows !== String(rows.length > 0)) {
    observationDetails.open = rows.length > 0;
    observationDetails.dataset.hasRows = String(rows.length > 0);
  }
  if (!rows.length) setHtml('validation-daily-summary', '아직 비교할 사후성과 자료가 없습니다. 수익률 0%를 뜻하지 않습니다. 관측 완료 여부를 운영 상태에서 확인하거나 상태를 다시 조회하세요. 지표 정의와 진단은 아래에서 펼쳐볼 수 있습니다.');
'''+s[pos:]
s=s.replace('async function loadMonitorData(keys) {','const monitorLoadErrors = new Map();\nasync function loadMonitorData(keys) {')
s=s.replace("    if (result.status === 'rejected') console.warn('monitor data load failed', uniqueKeys[index], result.reason);", "    if (result.status === 'rejected') { monitorLoadErrors.set(uniqueKeys[index], String(result.reason)); console.warn('monitor data load failed', uniqueKeys[index], result.reason); }\n    else monitorLoadErrors.delete(uniqueKeys[index]);")
s=s.replace('  if (!monitorLoadedTabs.has(next)) await loadMonitorData(keys);', '''  const state = document.getElementById('screen-load-state');
  if (!monitorLoadedTabs.has(next)) {
    if (state) state.textContent = '화면 자료를 확인하는 중입니다. 이전 결과가 있으면 유지합니다.';
    await loadMonitorData(keys);
  }''')
s=s.replace('  window.paperTraderMonitorLoaded = true;', '''  if (state && activeMonitorTab() === next) {
    const failures = keys.filter(key => monitorLoadErrors.has(key));
    state.replaceChildren();
    const label = document.createElement('span');
    label.textContent = failures.length ? `일부 자료 조회 실패 (${failures.length}개). 확인된 자료와 이전 결과를 표시합니다. 비어 있는 값은 정상 0건이 아닙니다.` : '화면 조회 완료 · 자료의 원래 시점과 유효성은 각 결과에서 확인하세요.';
    state.append(label);
    const retry = document.createElement('button'); retry.type = 'button'; retry.textContent = '상태 다시 조회';
    retry.addEventListener('click', () => ensureTabLoaded(next, true).catch(console.error)); state.append(retry);
  }
  window.paperTraderMonitorLoaded = true;''')
p.write_text(s)
p=root/'static/investment-evidence.js';s=p.read_text()
s=s.replace("  const el =", "  let market = 'all', back = null;\n  const el =",1)
s=s.replace("    const list = append(parent, 'ul');", "    const list = append(parent, 'ul', null, heading === '핵심 관측' ? 'ie-observations' : '');")
s=s.replace("`가격 ${r.price.toLocaleString('ko-KR')}`", "`가격 ${r.price.toLocaleString('ko-KR')} ${r.currency || '통화 미확인'}`")
s=s.replace("    target.replaceChildren();", """    const active = document.activeElement;
    const focusLabel = target.contains?.(active) && active?.tagName === 'BUTTON' ? active.textContent : null;
    target.replaceChildren();
    document.querySelectorAll('[data-today-scope]').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.todayScope === scope)));""")
s=s.replace("    const inputLabel = append(controls, 'label', '정확한 티커 ');", """    if (back) button(controls, '이전 분석 목록으로 돌아가기', () => { ({scope, filter, focus, market} = back); back = null; render(); });
    const marketLabel = append(controls, 'label', '명시된 시장 ');
    const marketSelect = append(marketLabel, 'select'); marketSelect.setAttribute('aria-label', '분석 시장');
    for (const [value, label] of [['all','전체 시장'],['KR','한국'],['US','미국'],['unknown','시장 미확인']]) { const option = append(marketSelect, 'option', label); option.value = value; }
    marketSelect.value = market;
    marketSelect.addEventListener('change', () => { market = marketSelect.value; focus = ''; render(); });
    const inputLabel = append(controls, 'label', '정확한 티커 ');""")
s=s.replace("r.scope === scope && (!filter", "r.scope === scope && (market === 'all' || (r.market || r.source_time?.market || 'unknown') === market) && (!filter")
s=s.replace("? `${labels[scope]}: 정상 분석 완료 · 0건 (유효한 빈 결과)`", "? `${scope === 'recommendations' ? '조건을 충족한 추천 없음 · ' : ''}${labels[scope]}: 정상 분석 완료 · 0건 (유효한 빈 결과)`")
s=s.replace("!filter && !focus && validity", "!filter && !focus && market === 'all' && validity")
s=s.replace("() => { scope = 'issues'; focus = link.issue_id; filter = ''; render(); }", "() => { back = {scope, filter, focus, market}; scope = 'issues'; focus = link.issue_id; filter = ''; market = 'all'; render(); }")
s=s.replace("() => { scope = linked.scope; filter = linked.symbol; focus = ''; render(); }", "() => { back = {scope, filter, focus, market}; scope = linked.scope; filter = linked.symbol; focus = ''; market = 'all'; render(); }")
s=s.replace("      const raw = fold(card,", "      const raw = fold(shell,")
s=s.replace("    }\n  }\n  async function load", """    }
    if (focusLabel) {
      const restore = [...(target.querySelectorAll?.('button') || [])].find(b => b.textContent === focusLabel);
      (restore || target.querySelector?.('.ie-controls button'))?.focus();
    }
  }
  async function load""")
s=s.replace("target.prepend(warning);", "target.prepend(warning); button(warning, '다시 조회', () => load(true));")
s=s.replace('  window.loadInvestmentEvidence = load;', """  window.selectInvestmentEvidenceScope = value => { if (!labels[value]) return; scope = value; filter = ''; focus = ''; back = null; render(); };
  window.loadInvestmentEvidence = load;""")
p.write_text(s)
