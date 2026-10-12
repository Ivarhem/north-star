import { validatePacket, TYPES, safeUrl } from './schema.mjs';
import { selectFlow, freshness, changeLabel, updateMessage } from './view-model.mjs';
const app = document.getElementById('app');
function el(tag, text, cls) {
  const n = document.createElement(tag); if (text !== undefined && text !== null) n.textContent = text; if (cls) n.className = cls; return n;
}
function link(text, href) {
  const n = el('a', text);
  if (href.startsWith('#') || safeUrl(href)) n.setAttribute('href', href);
  if (!href.startsWith('#')) { n.target='_blank'; n.rel='noopener noreferrer'; }
  return n;
}
function sourceList(ids, packet) {
  const list = el('ul',null,'sources');
  for (const id of ids) {
    const s=packet.sources.find(x=>x.id===id), item=el('li');
    item.append(link(s.publisher + ' · 원문 ↗',s.url));
    item.append(el('span','게시 '+s.published_date+(s.known_update_date?' · 원문 갱신 '+s.known_update_date:''),'source-note'));
    if(s.date_note) item.append(el('span',s.date_note,'source-note'));
    list.append(item);
  } return list;
}
function timeLabel(iso) {
  return new Date(iso).toLocaleString('ko-KR',{year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',timeZone:'Asia/Seoul',hour12:false})+' KST';
}
function relation(r, p) {
  const d=el('details',null,'edge '+r.type); d.id=r.id;
  d.append(el('summary',TYPES[r.type].label+' · '+r.label+' · 근거 펼치기'));
  const names=id=>p.events.find(e=>e.id===id).title;
  const ends=el('p',null,'endpoints');
  ends.append(link(names(r.from),'#'+r.from),document.createTextNode(r.type==='co_occurrence'?' ↔ ':' — '),link(names(r.to),'#'+r.to)); d.append(ends);
  d.append(el('p',TYPES[r.type].description));
  if(r.attributed_to) d.append(el('p','해석 주체: '+r.attributed_to));
  if(r.observation_window) d.append(el('p','관찰 기간: '+r.observation_window.start+' ~ '+r.observation_window.end));
  d.append(el('p',r.evidence_summary),el('p','근거 위치: '+r.evidence_locator,'muted'));
  d.append(el('p','한계: '+(r.review_caveat||'당사자 발표의 사업 연속성만 확인합니다. 독립 검증이나 경제적 인과관계의 입증이 아닙니다.'),'muted'),sourceList(r.evidence_source_ids,p));
  return d;
}
function eventCard(e,p,envelope) {
  const card=el('article',null,'event'); card.id=e.id; card.tabIndex=-1;
  const date=el('time',e.event_date+(e.event_time?' '+e.event_time:'')); date.dateTime=e.event_date+(e.event_time?'T'+e.event_time:'');
  card.append(date,el('span',' · '+(e.occurrence==='planned'?'예정일 · 발생 미확인':e.date_basis==='announcement_date'?'발표일':'발생일')+(e.date_precision==='day'?' · 시각 미확인':''),'meta'));
  const change=envelope.current.changes.find(c=>c.kind==='events'&&c.id===e.id);
  if(change) card.append(el('div',changeLabel(change),'badge'));
  card.append(el('h2',e.title),el('p',e.summary),el('p',e.status_caveat,'caveat'));
  if(e.planned_date) card.append(el('p','계획 대상일: '+e.planned_date+' · 실제 이행 미확인','notice'));
  card.append(sourceList(e.source_ids,p));
  const extra=el('details'); extra.append(el('summary','날짜·검증 범위'));
  extra.append(el('p','당사자 공개 발표 기준 · 독립 검증 없음','meta'),el('p','자료에 기록한 날짜 근거: '+({
    announcement_date:'발표 날짜. 계약 체결일이나 생산 개시일과 다를 수 있습니다.',
    event_explicitly_same_day_as_publication:'원문이 게시 당일 발생했다고 명시합니다.',
    explicit_event_date_in_two_company_sources:'두 당사자 발표에 사건 날짜가 명시되어 있습니다.',
    explicit_event_date:'원문에 명시된 발생 날짜입니다.',
    scheduled_date:'예정 날짜입니다. 실제 발생은 확인하지 않았습니다.'
  }[e.date_basis]),'meta'));
  if(e.correction_note) extra.append(el('p','정정 사유 (revision '+e.revision+'): '+e.correction_note,'meta'));
  card.append(extra); return card;
}
function sidebar(p) {
  const aside=el('aside'); aside.setAttribute('aria-label','읽는 기준');
  const legend=el('section',null,'box'); legend.append(el('h2','연결을 읽는 법'));
  const ul=el('ul',null,'legend');
  for(const [name,cls,desc] of [['직접 참조','','원문에서 같은 사업을 명시'],['귀속된 해석','interpretation','해석 주체와 한계를 함께 표시'],['동시 발생·시간적 선후','temporal','함께 또는 뒤에 발생 · 원인 미확인']]){
    const li=el('li'), line=el('span',null,cls); line.setAttribute('aria-hidden','true'); li.append(line,document.createTextNode(name+' · '+desc)); ul.append(li);
  }
  legend.append(ul,el('p','세로 줄은 표시 순서를 돕습니다. 인과 화살표가 아닙니다. 시각이 있는 사건은 실제 시각 순으로 정렬합니다. 날짜만 알려진 사건은 해당 UTC 날짜 칸 앞에 배치하며, 이 위치는 실제 시각이나 선후를 뜻하지 않습니다.','meta'));
  const market=el('section',null,'box'); market.id='market'; market.append(el('h2','시장 관찰 · 제공 불가'),el('p',p.market_data.reason,'muted'));
  const scope=el('section',null,'box'); scope.append(el('h2','과거 사례 표본'),el('p',p.display_notice,'muted'),el('p','직접 참조만 확보된 초기 표본입니다. 다른 유형을 채우기 위해 관계를 만들지 않았습니다.','meta'));
  aside.append(legend,market,scope); return aside;
}
function changesView(envelope, attempt, flow) {
  const d=el('details',null,'changes'); const c=envelope.current;
  const ids=new Set([flow.id,...flow.event_ids,...flow.edge_ids,...c.packet.events.filter(e=>flow.event_ids.includes(e.id)).flatMap(e=>e.source_ids),...c.packet.edges.filter(e=>flow.edge_ids.includes(e.id)).flatMap(e=>e.evidence_source_ids)]);
  const changes=c.changes.filter(x=>ids.has(x.id)||x.kind==='metadata');
  d.append(el('summary',envelope.history.length?'최근 반영 내용 · '+changes.length+'건':'초기 자료 안내'));
  d.append(el('p',updateMessage(envelope,attempt)));
  d.append(el('p','자료 반영: '+timeLabel(c.accepted_at)+' · 공개 출처 검토: '+c.packet.review.reviewed_on,'meta'));
  if(attempt) d.append(el('p','최근 입력 처리: '+timeLabel(attempt.finished_at)+' · '+({unchanged:'추가 변경 없음',updated:'반영 완료',initial:'초기 수용',failed:'입력 오류',busy:'동시 실행 거부'}[attempt.status]||'확인 필요'),'meta'));
  const ul=el('ul');
  for(const item of changes) {
    const record=c.packet[item.kind]?.find(x=>x.id===item.id);
    ul.append(el('li',changeLabel(item)+' · '+(record?.title||record?.label||({review:'검토 기록',display_notice:'표본 안내',market_data:'시장 관찰'}[item.id])||item.id)+(item.note?' — '+item.note:'')));
  } d.append(ul);
  if(envelope.history.length) d.append(el('p','이전 정상 반영: '+timeLabel(envelope.history.at(-1).accepted_at)+'. 재입력 확인은 사건이 새로 발생했다는 표시를 만들지 않습니다.','meta'));
  return d;
}
function backgroundView(vm,p) {
  const section=el('article',null,'background'); section.append(el('h2','배경 읽기 · '+vm.flow.title));
  for(const text of vm.flow.background) section.append(el('p',text));
  section.append(el('h3','발표를 따라 읽기'));
  const list=el('ol');
  for(const e of vm.events) {
    const li=el('li'); li.append(el('strong',e.event_date+' · '+e.title),el('p',e.summary),el('p',e.status_caveat,'muted'),sourceList(e.source_ids,p));list.append(li);
  } section.append(list,el('h3','아직 모르는 것'));
  vm.flow.open_questions.forEach(q=>section.append(el('p',q)));
  return section;
}
export function mount(payload) {
  const envelope=payload.envelope, attempt=payload.attempt;
  validatePacket(envelope.current.packet);
  const p=envelope.current.packet;
  if(!Array.isArray(envelope.history)||!Array.isArray(envelope.current.changes)||!Number.isFinite(Date.parse(envelope.current.accepted_at))) throw new Error('저장 정보 오류');
  let selected=p.flows.find(f=>f.id==='flow_stargate_capacity')?.id||p.flows[0]?.id, tab='timeline';
  function render(focus=false) {
    app.replaceChildren();
    if(!p.flows.length) { app.append(el('h1','표시할 사건 흐름이 없습니다'),el('p','수용된 자료가 비어 있습니다. 검토된 패킷을 반영하면 표시합니다.','empty'),el('p',updateMessage(envelope,attempt)),sidebar(p)); return; }
    const vm=selectFlow(envelope,selected), intro=el('section',null,'intro');
    const selector=el('div',null,'selector'), label=el('label','사건 흐름 선택'); label.htmlFor='flow-select';
    const select=el('select'); select.id='flow-select';
    for(const f of p.flows) { const o=el('option',f.title);o.value=f.id;o.selected=f.id===selected;select.append(o); }
    select.addEventListener('change',()=>{selected=select.value;tab='timeline';render();document.getElementById('flow-select').focus();});selector.append(label,select);
    intro.append(selector,el('h1',vm.flow.title),el('p',vm.flow.summary,'context'));
    intro.append(el('p','마지막 자료 반영 '+timeLabel(envelope.current.accepted_at)+' · 마지막 발생/발표 '+(vm.latest||'없음'),'meta'));
    if(freshness(envelope).stale) intro.append(el('p','검토 후 7일 초과 · 이후 사건은 확인하지 않은 과거 자료입니다.','notice'));
    if(attempt?.status==='failed'||attempt?.status==='busy') intro.append(el('p',updateMessage(envelope,attempt),'notice'));
    const nav=el('nav',null,'nav');nav.setAttribute('aria-label','보기 선택');
    for(const [id,title] of [['timeline','타임라인'],['background','배경 읽기']]){
      const b=el('button',title);b.type='button';b.id='nav-'+id;b.setAttribute('aria-pressed',String(tab===id));b.addEventListener('click',()=>{tab=id;render(true);});nav.append(b);
    }
    intro.append(nav,changesView(envelope,attempt,vm.flow));app.append(intro);
    const layout=el('div',null,'layout'), content=el('section');content.setAttribute('aria-label',tab==='timeline'?'날짜순 사건 타임라인':'배경 읽기');
    if(tab==='background') content.append(backgroundView(vm,p));
    else if(!vm.events.length) content.append(el('p','이 흐름에는 아직 수용된 사건이 없습니다.','empty'));
    else {
      const list=el('ol',null,'timeline');
      for(const e of vm.events) {
        const item=el('li');item.append(eventCard(e,p,envelope));
        for(const r of vm.edges.filter(r=>r.to===e.id)) item.append(relation(r,p));
        list.append(item);
      } content.append(list);
    }
    layout.append(content,sidebar(p));app.append(layout);
    if(focus) document.getElementById('nav-'+tab).focus();
    if(location.hash && location.hash!=='#main') document.getElementById(location.hash.slice(1))?.scrollIntoView();
  }
  render();
}
try { mount(JSON.parse(document.getElementById('dataset').textContent)); }
catch { app.replaceChildren(el('h1','자료를 표시할 수 없습니다'),el('p','입력 자료가 올바르지 않습니다. 마지막 정상 빌드를 사용하거나 검토된 입력을 다시 확인해 주세요.','empty error')); }
