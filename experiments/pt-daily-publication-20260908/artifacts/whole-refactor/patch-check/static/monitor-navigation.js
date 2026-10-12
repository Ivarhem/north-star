/* Presentation routing only. Existing panels/loaders remain the single owners. */
(() => {
  'use strict';
  const groups = {
    today: {label: '오늘 분석', target: 'overview', tabs: ['overview', 'evidence', 'symbols'], details: ['disclosures']},
    validation: {label: '성과 검증', target: 'validation', tabs: ['validation'], details: ['validation-raw', 'strategy-raw', 'walkforward', 'backtests']},
    paper: {label: '모의 운용', target: 'portfolio', tabs: ['portfolio', 'fund-inventory'], details: ['fund-trades']},
    operations: {label: '운영 상태', target: 'org', tabs: ['org', 'funds', 'details'], details: ['research-raw', 'org-raw', 'universe']}
  };
  const names = {'disclosures':'공시 자료', 'validation-raw':'사후 근거 상세', 'strategy-raw':'전략 관측', walkforward:'워크포워드 검증', backtests:'백테스트', 'fund-trades':'Fund 거래 상세', 'research-raw':'연구 실행', 'org-raw':'조직 실행', universe:'분석 대상 종목'};
  let current = 'today';
  const remembered = {};
  function selectDetail(detail) {
    if (!names[detail]) return;
    document.querySelectorAll('.inner-tab').forEach(b => {
      const selected = b.dataset.detailTab === detail;
      b.classList.toggle('active', selected); b.setAttribute('aria-pressed', String(selected));
    });
    document.querySelectorAll('.detail-tab-panel').forEach(p => p.classList.toggle('active', p.dataset.detailTabPanel === detail));
    try { localStorage.setItem('paper_trader_detail_tab', detail); } catch (_) {}
  }
  function sync(tab, detail) {
    if (tab === 'details') {
      detail ||= document.querySelector('.inner-tab.active')?.dataset.detailTab;
      current = Object.keys(groups).find(k => groups[k].details.includes(detail)) || 'operations';
    } else current = Object.keys(groups).find(k => groups[k].tabs.includes(tab)) || 'today';
    remembered[current] = {tab, detail};
    document.querySelectorAll('[data-main-group]').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.mainGroup === current)));
    document.querySelectorAll('.monitor-tab').forEach(b => {
      b.hidden = !groups[current].tabs.includes(b.dataset.tab);
      b.setAttribute('aria-pressed', String(b.dataset.tab === tab));
    });
    document.querySelectorAll('[data-group-detail]').forEach(b => {
      b.hidden = !groups[current].details.includes(b.dataset.groupDetail);
      b.setAttribute('aria-pressed', String(tab === 'details' && b.dataset.groupDetail === detail));
    });
    document.getElementById('today-scopes').hidden = current !== 'today';
    if (document.activeElement?.hidden) document.querySelector(`[data-main-group="${current}"]`)?.focus();
  }
  function go(tab, detail) {
    if (detail) selectDetail(detail);
    switchMonitorTab(tab);
    sync(tab, detail);
  }
  window.monitorNavigation = {sync, go, selectDetail, groups};
  const sub = document.getElementById('group-detail-links');
  for (const [key, label] of Object.entries(names)) {
    const b = document.createElement('button'); b.type = 'button'; b.textContent = label;
    b.dataset.groupDetail = key; b.addEventListener('click', () => go('details', key)); sub.append(b);
  }
  document.querySelectorAll('[data-main-group]').forEach(b => b.addEventListener('click', () => {
    const k = b.dataset.mainGroup, saved = remembered[k];
    go(saved?.tab || groups[k].target, saved?.detail);
  }));
  document.querySelectorAll('[data-today-scope]').forEach(b => b.addEventListener('click', () => {
    window.selectInvestmentEvidenceScope?.(b.dataset.todayScope);
    go('evidence');
  }));
  document.addEventListener('click', e => {
    const b = e.target.closest('.inner-tab');
    if (b) { selectDetail(b.dataset.detailTab); sync('details', b.dataset.detailTab); }
  });
  try { selectDetail(localStorage.getItem('paper_trader_detail_tab')); } catch (_) {}
  sync(document.querySelector('.monitor-tab.active')?.dataset.tab || 'overview');
})();
