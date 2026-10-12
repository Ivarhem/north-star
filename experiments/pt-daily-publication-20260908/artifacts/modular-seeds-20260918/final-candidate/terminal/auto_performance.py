"""Persist and publish automatic reference-price observations."""
from . import analysis_store, paper_store, publication, query
# Compatibility exports for existing callers; storage-free consumers use the units.
from .observation_model import paper_policy_valid, observation_basis, make_decisions, calculate
from .observation_sources import verified_points


def advance(a,r,envelope,time_policy,receipt,*,checkpoint=None):
    def mark(name):
        if checkpoint:checkpoint(name)
    new=0;capture_reasons=[]
    current_candidate=analysis_store.candidate(a,receipt['candidate_id'])
    if not paper_policy_valid(current_candidate.get('paper_policy')):capture_reasons.append('paper_policy_missing')
    for cid in paper_store.pending_jobs(a):
        published=query.receipt(r,cid)
        if not published:continue
        candidate=analysis_store.candidate(a,cid)
        if not paper_policy_valid(candidate.get('paper_policy')):capture_reasons.append('paper_policy_missing')
        decisions=make_decisions(candidate,published)
        if published['outcome'] in ('published','partial') and candidate['records'] and not decisions:
            capture_reasons.append('paper_entry_unverified')
        new+=paper_store.capture(a,cid,decisions)
    mark('after_decision_commit')
    points,reasons=verified_points(envelope['sources'],time_policy,envelope['completed_at'])
    paper_store.put_prices(a,points)
    rows=[]
    for d in paper_store.evaluation_page(a):rows.append(calculate(d,*paper_store.point_choices(a,d)))
    paper_store.save_results(a,rows)
    visible,total,evaluated=paper_store.projection(a)
    current_outcome=receipt['outcome']
    input_limits=[e for e in envelope.get('collection_errors',[]) if e.get('reason')=='provider_rate_limited' and 'recommendations' in e.get('scopes',[])]
    failed=current_outcome not in ('published','partial','zero')
    blocked=any(x['state']=='blocked' for x in visible)
    state=('partial' if failed or capture_reasons or reasons or blocked or input_limits else 'observed' if any(x['state']=='observed' for x in visible)
           else 'waiting' if total else 'zero' if current_outcome=='zero' else 'unavailable')
    document={'id':'automatic-eod','label':'일봉 기준 자동 모의 관측','state':state,'run_id':envelope['run_id'],
              'rows':visible,'total_decisions':total,'evaluated_decisions':evaluated,'new_decisions':new,
              'reviewed_this_cycle':len(rows),'rotating_review_backlog':max(0,total-len(rows)),
              'summary':('모의 비용·진입 정책 확인 필요 · 신규 판단 미생성' if 'paper_policy_missing' in capture_reasons else '현재 가격 입력 확인 필요 · 이전 모의 결과 보존' if failed else '가격 기준 재확인 필요 · 이전 모의 결과 보존' if blocked else '후속 완료 관측 대기' if state=='waiting' else '모의 판단 0건' if state=='zero' else f'모의 판단 {total}건 · 최근 최대100건 표시'),
              'last_attempt':{'outcome':current_outcome,'reasons':sorted(set(capture_reasons+reasons))},
              'input_limits':input_limits,
              'limitation':'판단 당시에 확인한 과거 종가를 가정 진입 기준으로 고정했어. 해당 가격에 실제 체결된 거래가 아니며, 당시 비용·통화·가격 기준을 유지해.'}
    publication.publish_document(r,'performance','automatic-eod',document)
    mark('after_performance_commit')
    return {'state':state,'total_decisions':total,'new_decisions':new,'reasons':document['last_attempt']['reasons']}
