import {escape,number,time} from './components.js';
import {paperReason} from './paper-simulation.js';
const labels={registered:'계획 등록 · 아직 실행 전',running:'처리 중으로 기록됨',waiting_cycle:'다음 합성 회차 대기',waiting_input:'가격 입력 대기',input_rejected:'입력 확인 필요',interrupted:'중단 · 복구 확인 필요',completed:'계획 처리 완료',partial:'계획 처리에 보류 또는 미결 주문 있음'};
const commandStates={completed:'처리 완료',filled:'가정 체결 완료',open:'모의 주문 대기',partial:'일부 가정 체결',cancelled:'잔량 취소',hold:'정상 보류',blocked:'안전 조건에 따라 보류',unknown:'근거 미확인',unfilled:'미체결',failed:'명령 처리 실패',expired:'유효기간 경과',skipped:'추가 시도 불필요'};
const causes={input_waiting:'약정한 시각에 사용할 가격 입력이 아직 연결되지 않았어.',input_not_available_at_step:'이 회차의 가상 시각에는 알 수 없었던 가격 입력이야.',bound_input_modified:'처음 연결한 가격 근거가 달라져 확인이 필요해.',command_or_publication_interrupted:'명령·게시·진행 기록 사이 처리가 중단됐어. 같은 명령으로 복구를 확인해야 해.',explicit_invocation:'명시적 합성 실행 요청',recovery:'저장된 명령과 진행 기록을 대조하는 복구 시도',retry_not_needed:'앞선 명령이 처리되어 약정한 추가 시도를 실행하지 않았어.'};
const n=x=>x==null?'미관측':number(Number(x));
Object.assign(causes,{no_pending_commands:'약정 명령을 모두 확인했어. 반복 요청으로 주문·체결을 추가하지 않았어.',awaiting_planned_time:'다음에 약정한 합성 시각까지 진행할 명령이 없어.'});
const cycle=x=>x==='$declaration'?'평가 준비':x||'시작 전';
const dt=(k,v)=>`<dt>${escape(k)}</dt><dd>${escape(v)}</dd>`;
const why=x=>causes[x]||paperReason(x);
export function repeatPanel(p){
 const last=p.last_normal_cycle,attempt=p.last_attempt,obs=p.interventions;
 return `<section class="panel" data-paper-repeat="${escape(p.plan_id)}"><header class="section-heading"><h2>합성 반복 실행</h2><span class="badge warn">실제 예약 운용 아님</span></header><p>${escape(p.summary)}</p><p class="notice">${escape(labels[p.state]||'최근 상태 미확인')}${attempt?' · '+escape(why(attempt.reason)):''}</p>
 <dl>${dt('현재 회차 / 처리 명령',cycle(p.current_cycle)+' / '+n(p.cursor)+' / '+n(p.total_commands))}${dt('가상 실행 범위',time(p.virtual_through))}${dt('실제 마지막 상태 관측',time(p.last_observed_at))}${dt('실행 요청 / 복구 시도',n(p.invocations)+' / '+n(p.recovery_attempts))}${dt('남은 모의 주문',n(p.open_orders))}${dt('기록된 개입',n(obs.recorded_count)+'건')}${dt('관측된 개입 시간',n(obs.seconds)+(obs.seconds==null?'':'초'))}${dt('관측된 개입 비용',n(obs.cost)+(obs.cost==null?'':' '+obs.currency))}</dl>
 <p class="subtle">실행 요청 수는 사람의 개입 횟수가 아니야. 개입 기록이 없다고 관리 시간·비용이 0인 것은 아니야. 상태 관측 시각과 합성 평가 시각을 구분해.</p>
 ${p.open_orders?'<p class="notice">명령을 처리했어도 아직 남은 모의 주문이 있어. 체결·취소가 끝난 것으로 표시하지 않아.</p>':''}
 ${last?`<p>최근 정상 회차: ${escape(cycle(last.cycle_id))} · 가상 시각 ${escape(time(last.virtual_at))} · 확인 ${escape(time(last.observed_at))}</p>`:'<p class="empty">정상 완료로 기록된 회차가 아직 없어.</p>'}
 ${p.last_issue?`<p class="notice">이전 보류·실패 보존: ${escape(commandStates[p.last_issue.event.state]||'미확인')} · ${escape(why(p.last_issue.event.reason))} · 원래 가상 시각 ${escape(time(p.last_issue.event.as_of))}. 이후 정상 명령으로 지우지 않아.</p>`:''}
 <details><summary>최근 명령 결과와 복구 근거</summary><p>최근 20개 명령. 같은 명령의 저장된 결과로 대조하며, 최신 화면 상태를 과거 명령의 성공으로 사용하지 않아.</p>
 <div class="table-scroll" tabindex="0" role="region" aria-label="합성 회차별 명령 결과"><table><thead><tr><th>회차</th><th>약정 시도</th><th>저장 결과</th><th>가상 시각</th></tr></thead><tbody>${p.recent_steps.map(x=>`<tr><td>${escape(cycle(x.cycle_id))}</td><td>${escape(n(x.attempt))}</td><td>${escape(commandStates[x.event.state]||'미확인')}</td><td>${escape(time(x.event.as_of))}</td></tr>`).join('')}</tbody></table></div><dl>${dt('계획 / 평가 기록',p.plan_id+' / '+p.evaluation_id)}${dt('고정 계획 해시',p.plan_hash)}${dt('투영 버전',n(p.revision))}</dl></details></section>`;
}
