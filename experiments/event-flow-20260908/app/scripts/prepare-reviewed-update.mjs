// Reproducible local editorial packet; no collection or external access.
import { promises as fs } from 'node:fs';
import path from 'node:path';
import { ROOT, atomicWrite } from '../src/store.mjs';
import { normalizeSeed, validatePacket } from '../src/schema.mjs';
const packet=normalizeSeed(JSON.parse(await fs.readFile(path.join(ROOT,'evidence-seeds.json'),'utf8')));
packet.review={reviewed_on:'2026-09-08',reviewer:'local_implementation_public_source_review',method:'제공된 검토 문서와 2026-09-08 공개 원문 확인. 사건 추가 없이 계획 표제·배경 설명 명료화.'};
const event=packet.events.find(e=>e.id==='evt_stargate_sites');
event.revision=2; event.correction_note='약 7GW가 실제 가동 실적이 아닌 계획 용량임을 표제에서도 명시했습니다. 사건 날짜와 근거는 동일합니다.';
event.title='Stargate 신규 부지 5곳·계획 용량 발표';
const paragraphs={
  flow_stargate_capacity:[
    '이 흐름은 AI 인프라를 확보하려는 계획이 계약과 부지 발표로 이어지는 과정을 보여 줍니다. 2025년 1월의 투자 구상, 7월 Oracle 추가 용량 계약 발표, 9월 신규 부지 발표를 구분해서 읽습니다.',
    '7월 원문은 1월의 Stargate 약속을 직접 참조하고, 9월 원문은 7월 Oracle 계약에 연결됩니다. 따라서 같은 사업의 후속 발표라는 근거가 있습니다. 발표가 다음 발표를 경제적으로 유발했다는 인과 증명은 아닙니다.',
    '발표한 투자 의향은 실제 지출이 아니고, 계획 용량은 가동 용량이 아닙니다. 특히 9월에 설명한 약 7GW는 신규 부지 5곳만이 아니라 기존 사업을 합친 계획입니다. 이후 가동 실적은 이 과거 표본에서 확인하지 않았습니다.'
  ],
  flow_nvidia_us_manufacturing:[
    '반도체 칩 제조와 AI 시스템 제조를 구분하면 이 흐름의 두 갈래가 보입니다. 2025년 4월 계획은 TSMC의 애리조나 생산과 텍사스 협력 공장을 함께 소개했습니다.',
    '10월의 TSMC Blackwell 행사는 칩 제조의 진전이고, 2026년 7월 Wistron 개소는 시스템 제조의 진전입니다. 둘 다 초기 미국 생산 계획과의 연결 근거가 있지만, TSMC 행사가 Wistron 공장 개소를 일으켰다는 연결은 표시하지 않습니다.',
    '4월은 생산 확대 계획의 발표일이지 정확한 칩 생산 개시일이 아닙니다. 10월의 양산 단계 설명과 7월의 공장 개소도 생산량·가동률·수익성을 독립적으로 검증한 결과가 아닙니다.'
  ]
};
for(const flow of packet.flows) {
  flow.background=paragraphs[flow.id]; flow.revision=2;
  flow.correction_note='동일한 검토 사실과 출처를 사용해 배경 읽기를 별도 문단으로 명료화했습니다. 새 사건이나 인과 주장을 추가하지 않았습니다.';
}
validatePacket(packet);
await atomicWrite(path.join(ROOT,'app/packets/reviewed-update.json'),packet);
console.log('app/packets/reviewed-update.json');

