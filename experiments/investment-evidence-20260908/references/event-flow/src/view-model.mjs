import { compareEvents } from './schema.mjs';
export function selectFlow(envelope, id) {
  const packet = envelope.current.packet, flow = packet.flows.find(f => f.id === id) || packet.flows[0];
  if (!flow) return null;
  const events = packet.events.filter(e => flow.event_ids.includes(e.id)).sort(compareEvents);
  return { flow, events, edges:packet.edges.filter(e => flow.edge_ids.includes(e.id)), latest:events.filter(e => e.occurrence === 'observed').at(-1)?.event_date ?? null };
}
export function freshness(envelope, now = Date.now()) {
  return { stale:now - Date.parse(envelope.current.packet.review.reviewed_on + 'T00:00:00Z') > 7*86400000, historical:true };
}
export function changeLabel(change) {
  return {initial:'초기 자료', added:'이번에 추가한 자료', corrected:'이번에 정정', updated:'검토 정보 갱신'}[change?.type] || '';
}
export function updateMessage(envelope, attempt = null) {
  if (attempt?.status === 'failed' || attempt?.status === 'busy') return '입력 반영 실패 · 마지막 정상 자료를 유지합니다.';
  if (attempt?.status === 'unchanged') return '동일 입력 · 추가 변경 없음. 아래는 과거 사건을 직전 수용 시점에 알거나 정정한 내용입니다.';
  if (envelope.history.length === 0) return '초기 자료입니다. 새로 발생한 뉴스라는 뜻이 아닙니다.';
  return '직전 수용 자료와 비교한 변경입니다. 과거 사건을 이번에 알거나 정정한 시점을 표시합니다.';
}
