// One-time editorial correction based on the previously accepted revision.
// Does not import, collect data, or rewrite historical packets.
import path from 'node:path';
import { ROOT, readAccepted, atomicWrite } from '../src/store.mjs';
import { validatePacket } from '../src/schema.mjs';
const accepted=await readAccepted();
const packet=structuredClone(accepted.current.packet);
const edge=packet.edges.find(e=>e.id==='edge_stargate_oracle_sites');
const event=packet.events.find(e=>e.id==='evt_stargate_sites');
const flow=packet.flows.find(e=>e.id==='flow_stargate_capacity');
if(edge.revision!==1 || event.revision!==2 || flow.revision!==2) throw new Error('이 생성기는 검토 전 revision 1/2/2에만 적용합니다. 기존 scope-correction.json을 재사용하십시오.');
edge.label='신규 부지 중 Oracle 개발분과 연결';
edge.evidence_summary='9월 발표는 7월 계약을 직접 참조한다. 신규 5곳 중 Oracle 개발 3곳에 해당하는 연결이며, 나머지 2곳은 SoftBank·OpenAI 사업이다.';
edge.revision+=1;
edge.correction_note='2026-09-08 원문 재검토: 신규 부지 5곳 전체가 Oracle 계약의 후속인 것으로 읽히지 않도록 Oracle 개발 3곳에 연결 범위를 한정했습니다. 경제적 인과 주장은 추가하지 않았습니다.';
event.status_caveat+=' 5곳 모두 Oracle 계약에 속하는 것은 아닙니다.';
event.revision+=1;
event.correction_note='2026-09-08 원문 재검토: 신규 5곳 중 Oracle 개발 3곳과 SoftBank·OpenAI 사업 2곳을 구분하는 한계를 추가했습니다. 기존 표제·사건 날짜·약 7GW 계획 전체 용량 설명은 보존했습니다.';
flow.background[1]='7월 원문은 1월의 Stargate 약속을 직접 참조하고, 9월 원문은 7월 Oracle 계약에 연결됩니다. 이 연결은 신규 부지 5곳 중 Oracle 개발 3곳에 해당하며, 나머지 2곳은 SoftBank·OpenAI 사업입니다. 같은 사업의 후속 발표라는 근거이지, 발표가 다음 발표를 경제적으로 유발했다는 인과 증명은 아닙니다.';
flow.revision+=1;
flow.correction_note='2026-09-08 원문 재검토: 배경 읽기에서 Oracle 계약과 연결되는 3곳 및 별도 SoftBank·OpenAI 사업 2곳을 구분했습니다. 약 7GW 계획 전체 용량의 한계는 유지했습니다.';
packet.review={
  reviewed_on:'2026-09-08',
  reviewer:'local_implementation_public_source_review',
  method:'event_flow_review_20260908_01: OpenAI 2025-09-23 신규 부지 원문을 2026-09-08 공개 웹 도구로 재확인. 7월 계약 참조 문단, Oracle 개발 3곳과 SoftBank·OpenAI 2곳 문단을 대조하여 연결 범위를 정정. 과거 사건의 신규 발생 또는 당시 시스템 인지를 주장하지 않음.'
};
validatePacket(packet);
await atomicWrite(path.join(ROOT,'app/packets/scope-correction.json'),packet);
console.log('app/packets/scope-correction.json');

