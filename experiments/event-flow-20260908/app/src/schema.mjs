// Pure validation also runs before source content is rendered in the offline page.
export const TYPES = Object.freeze({
  direct_reference: { label: '직접 참조', description: '원문이 앞선 사건이나 같은 사업을 명시적으로 참조합니다. 경제적 인과의 증명이 아닙니다.' },
  attributed_interpretation: { label: '귀속된 해석', description: '표시된 주체가 제시한 해석입니다. 확인된 원인으로 단정하지 않습니다.' },
  co_occurrence: { label: '동시 발생', description: '명시된 기간에 함께 관찰했습니다. 직접 연결은 미확인입니다.' },
  temporal: { label: '시간적 선후', description: '시간 순서만 표시합니다. 앞선 사건이 원인이라는 뜻이 아닙니다.' }
});
const check = (value, message) => { if (!value) throw new Error(message); };
const object = x => x && typeof x === 'object' && !Array.isArray(x);
function keys(x, allowed, where) {
  check(object(x), where + ': 객체 필요');
  for (const k of Object.keys(x)) check(allowed.includes(k), where + ': 허용되지 않은 필드 ' + k);
}
function str(x, where, max = 1200) {
  check(typeof x === 'string' && x.trim().length > 0 && x.length <= max && !/[\u0000-\u0008\u000b\u000c\u000e-\u001f]/u.test(x), where + ': 문자열 오류');
}
export function validDay(x) {
  return typeof x === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(x) && Number(x.slice(0, 4)) >= 2000 && Number.isFinite(Date.parse(x)) && new Date(x).toISOString().slice(0, 10) === x;
}
const day = (x, where) => check(validDay(x), where + ': 실제 YYYY-MM-DD 날짜 필요');
export function safeUrl(x) {
  try { const u = new URL(x); return typeof x === 'string' && !/[\s\\]/u.test(x) && u.protocol === 'https:' && !!u.hostname && !u.username && !u.password; } catch { return false; }
}
const arr = (x, where, max = 1000) => check(Array.isArray(x) && x.length <= max, where + ': 배열 오류');
function strings(x, where, nonempty = false) {
  arr(x, where); if (nonempty) check(x.length > 0, where + ': 비어 있음');
  x.forEach(v => str(v, where)); check(new Set(x).size === x.length, where + ': 중복');
}
function records(x, where) {
  arr(x, where); const map = new Map();
  for (const r of x) {
    check(object(r) && typeof r.id === 'string' && /^[a-z][a-z0-9_]{1,99}$/.test(r.id), where + ': ID 오류');
    check(!map.has(r.id), where + ': 중복 ID ' + r.id); map.set(r.id, r);
    check(Number.isSafeInteger(r.revision) && r.revision >= 1, r.id + ': revision 오류');
    if (r.revision > 1 || r.correction_note !== undefined) str(r.correction_note, r.id + ': correction_note');
  }
  return map;
}
function refs(ids, map, where, nonempty = true) {
  strings(ids, where, nonempty); for (const id of ids) check(map.has(id), where + ': 없는 참조 ' + id);
}
// Unknown event times remain unknown, including to callers of this helper.
export function eventSortKey(e) { return e.event_time === null ? null : e.event_date + 'T' + e.event_time; }
export function compareEvents(a, b) {
  // Total display order: actual instants, plus a UTC date-bucket anchor for day-only
  // records. The anchor is layout-only: never persist it or use it as relation evidence.
  const position = e => e.date_precision === 'minute' ? Date.parse(eventSortKey(e)) : Date.parse(e.event_date + 'T00:00:00Z');
  const precision = e => e.date_precision === 'day' ? 0 : 1;
  return position(a) - position(b) || precision(a) - precision(b) || (a.id < b.id ? -1 : a.id > b.id ? 1 : 0);
}
export function validatePacket(p, today = new Date().toISOString().slice(0, 10)) {
  keys(p, ['schema_version','language','dataset_mode','display_notice','review','sources','events','edges','flows','market_data'], 'packet');
  check(p.schema_version === 'event_flow.packet.v1' && p.language === 'ko' && p.dataset_mode === 'historical_sample', '지원하지 않는 schema/language/mode');
  str(p.display_notice, 'display_notice');
  keys(p.review, ['reviewed_on','reviewer','method'], 'review'); day(p.review.reviewed_on, 'reviewed_on');
  check(p.review.reviewed_on <= today, '미래 검토일'); str(p.review.reviewer, 'reviewer'); str(p.review.method, 'method');
  const sm = records(p.sources, 'sources'), em = records(p.events, 'events'), rm = records(p.edges, 'edges'), fm = records(p.flows, 'flows');
  check(fm.size <= 3, '흐름은 최대 3개');
  const allIds = [...sm.keys(), ...em.keys(), ...rm.keys(), ...fm.keys()]; check(new Set(allIds).size === allIds.length, '종류 간 ID 중복');
  for (const s of sm.values()) {
    keys(s, ['id','revision','correction_note','publisher','title','url','published_date','publication_time','known_update_date','reviewed_on','source_type','rights_status','date_note'], s.id);
    str(s.publisher, 'publisher', 200); str(s.title, 'source title', 400); check(safeUrl(s.url), s.id + ': HTTPS URL 필요');
    day(s.published_date, 'published_date'); day(s.reviewed_on, 'source reviewed_on');
    check(s.published_date <= s.reviewed_on && s.reviewed_on <= p.review.reviewed_on, s.id + ': 출처 검토 순서 오류');
    check(s.publication_time === null, 'v1 출처 게시 시각은 미확인(null)만 지원');
    if (s.known_update_date !== null) { day(s.known_update_date, 'known_update_date'); check(s.known_update_date >= s.published_date && s.known_update_date <= s.reviewed_on, '출처 갱신 날짜 오류'); }
    check(s.source_type === 'primary_company_announcement', 'v1은 당사자 공개 발표만 지원');
    check(s.rights_status === 'review_required', 'v1은 이용권 확인을 주장하지 않음');
    if (s.date_note !== undefined) str(s.date_note, 'date_note');
  }
  for (const e of em.values()) {
    keys(e, ['id','revision','correction_note','title','event_date','event_time','date_precision','date_basis','event_type','occurrence','planned_date','actors','summary','status_caveat','source_ids','fact_status','independent_verification','market_reaction'], e.id);
    str(e.title, 'event title', 180); str(e.summary, 'summary', 700); str(e.status_caveat, 'status_caveat'); str(e.event_type, 'event_type', 100);
    day(e.event_date, 'event_date');
    check(['day','minute'].includes(e.date_precision), '날짜 정밀도 오류');
    if (e.date_precision === 'day') check(e.event_time === null, '일 단위 사건의 시각은 null');
    else check(typeof e.event_time === 'string' && /^(?:[01]\d|2[0-3]):[0-5]\d(?:Z|[+-](?:0\d|1[0-4]):[0-5]\d)$/.test(e.event_time) && Number.isFinite(Date.parse(eventSortKey(e))), '분 단위는 시각과 시간대 필수');
    check(['announcement_date','event_explicitly_same_day_as_publication','explicit_event_date_in_two_company_sources','explicit_event_date','scheduled_date'].includes(e.date_basis), '날짜 근거 오류');
    check(['observed','planned'].includes(e.occurrence), '발생/예정 구분 필요');
    if (e.occurrence === 'observed') check(e.event_date <= p.review.reviewed_on && e.date_basis !== 'scheduled_date', '미래 일을 발생한 사실로 기록할 수 없음');
    else check(e.date_basis === 'scheduled_date', '예정 사건은 scheduled_date 필수');
    if (e.planned_date !== null) { day(e.planned_date, 'planned_date'); check(e.planned_date >= e.event_date, '계획 대상일이 발표보다 빠름'); }
    refs(e.source_ids, sm, e.id); strings(e.actors, 'actors', true);
    if (e.date_basis === 'explicit_event_date_in_two_company_sources') {
      const publishers = new Set(e.source_ids.map(id => sm.get(id).publisher.normalize('NFKC').trim().replace(/\s+/g, ' ').toLowerCase()));
      check(e.source_ids.length >= 2 && publishers.size >= 2, '두 기업 날짜 근거에는 서로 다른 게시자의 실제 출처가 2개 이상 필요');
    }
    check(e.fact_status === 'confirmed_in_primary_source' && e.independent_verification === false, '독립 검증을 주장하지 않음');
    check(e.market_reaction === null, '검증된 시세가 없음');
  }
  const owners = new Map(), edgeOwners = new Set();
  for (const f of fm.values()) {
    keys(f, ['id','revision','correction_note','title','summary','historical_sample','event_ids','edge_ids','open_questions','background'], f.id);
    str(f.title, 'flow title', 180); str(f.summary, 'flow summary', 700); check(f.historical_sample === true, '과거 표본 표시 필수');
    refs(f.event_ids, em, f.id, false); refs(f.edge_ids, rm, f.id, false); strings(f.open_questions, 'open_questions');
    strings(f.background, 'background', true);
    for (const id of f.event_ids) { check(!owners.has(id), 'v1은 흐름 간 사건 공유를 지원하지 않음'); owners.set(id, f.id); }
    for (const id of f.edge_ids) { check(!edgeOwners.has(id), '연결 중복 소속'); edgeOwners.add(id); }
  }
  check(owners.size === em.size && edgeOwners.size === rm.size, '흐름에 포함되지 않은 사건/연결');
  for (const r of rm.values()) {
    keys(r, ['id','revision','correction_note','from','to','type','label','evidence_source_ids','evidence_locator','evidence_summary','causal_claim','verified_relation','review_caveat','attributed_to','observation_window'], r.id);
    check(Object.hasOwn(TYPES, r.type), '지원하지 않는 관계 주장');
    check(em.has(r.from) && em.has(r.to) && r.from !== r.to, '연결 끝점 오류');
    check(owners.get(r.from) === owners.get(r.to), '명시적으로 모델링되지 않은 흐름 간 연결');
    check(fm.get(owners.get(r.from)).edge_ids.includes(r.id), '연결 소속 흐름 오류');
    check(r.causal_claim === false, '인과 주장 지원 안 함');
    str(r.label, 'relation label', 220); str(r.evidence_locator, 'evidence_locator'); str(r.evidence_summary, 'evidence_summary');
    refs(r.evidence_source_ids, sm, r.id);
    if (r.review_caveat !== undefined) str(r.review_caveat, 'review_caveat');
    const a = em.get(r.from), b = em.get(r.to);
    if (r.type !== 'co_occurrence') check(a.date_precision === 'minute' && b.date_precision === 'minute' ? Date.parse(eventSortKey(a)) <= Date.parse(eventSortKey(b)) : a.event_date <= b.event_date, '연결 시간 순서 오류');
    // A layout bucket or ID tie-break cannot establish an unknown intraday sequence.
    if (r.type === 'temporal' && (a.date_precision === 'day' || b.date_precision === 'day')) check(a.event_date < b.event_date, '시각 미확인: 같은 날짜의 시간적 선후를 표시 순서로 입증할 수 없음');
    if (r.type === 'direct_reference') {
      check(r.verified_relation === 'same_program_explicit_follow_up', '직접 참조의 검증 근거 필요');
      check(r.evidence_source_ids.some(id => b.source_ids.includes(id)), '후속 사건 출처의 직접 근거 필요');
    } else if (r.type === 'attributed_interpretation') {
      str(r.attributed_to, '해석 주체 필수'); check(r.verified_relation === 'attributed_account', '귀속 해석 근거 유형 오류'); str(r.review_caveat, '해석 한계 필요');
    } else {
      check(r.verified_relation === 'time_only', '시간 관계만 허용'); str(r.review_caveat, '관계 미확인 한계 필요');
      if (r.type === 'co_occurrence') {
        keys(r.observation_window, ['start','end'], 'observation_window'); day(r.observation_window.start, 'window start'); day(r.observation_window.end, 'window end');
        check(r.observation_window.start <= a.event_date && r.observation_window.start <= b.event_date && r.observation_window.end >= a.event_date && r.observation_window.end >= b.event_date && r.observation_window.end <= p.review.reviewed_on, '관찰 기간 오류');
      }
    }
  }
  keys(p.market_data, ['status','prices','returns','reason'], 'market_data');
  check(p.market_data.status === 'unavailable' && p.market_data.prices === null && p.market_data.returns === null, 'v1 시세는 unavailable/null이어야 함');
  str(p.market_data.reason, 'market reason');
  return p;
}
export function normalizeSeed(seed) {
  check(seed?.schema_version === 'event_flow.evidence_seed.v1' && seed.dataset_mode === 'historical_sample', '알 수 없는 seed schema');
  const copy = (o, names) => Object.fromEntries(names.filter(k => Object.hasOwn(o, k)).map(k => [k, o[k]]));
  const base = names => o => ({ ...copy(o, names.split(' ')), revision: 1 });
  return {
    schema_version: 'event_flow.packet.v1', language: seed.language, dataset_mode: seed.dataset_mode, display_notice: seed.display_notice,
    review: { reviewed_on: seed.reviewed_on, reviewer: 'supplied_public_source_packet', method: 'sources-review.md의 공개 기업 발표 검토 표본' },
    sources: seed.sources.map(base('id publisher title url published_date publication_time known_update_date reviewed_on source_type rights_status date_note')),
    events: seed.events.map(e => ({ ...base('id title event_date event_time date_precision date_basis event_type actors summary status_caveat source_ids fact_status independent_verification market_reaction')(e), occurrence: 'observed', planned_date: null })),
    edges: seed.edges.map(base('id from to type label evidence_source_ids evidence_locator evidence_summary causal_claim verified_relation review_caveat')),
    flows: seed.flows.map(f => ({ ...base('id title summary historical_sample event_ids edge_ids open_questions')(f), background: [f.summary, ...f.open_questions] })),
    market_data: seed.market_data
  };
}
export function canonical(value) {
  if (Array.isArray(value)) return '[' + value.map(canonical).join(',') + ']';
  if (value && typeof value === 'object') return '{' + Object.keys(value).sort().map(k => JSON.stringify(k) + ':' + canonical(value[k])).join(',') + '}';
  return JSON.stringify(value);
}
export function canonicalPacket(p) {
  const q = structuredClone(p);
  for (const name of ['sources','events','edges','flows']) q[name].sort((a,b) => a.id.localeCompare(b.id));
  return q;
}
export function safeJson(value) { return JSON.stringify(value).replace(/[<>&\u2028\u2029]/g, c => '\\u' + c.charCodeAt(0).toString(16).padStart(4,'0')); }
