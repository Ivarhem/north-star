#!/usr/bin/env python3
from __future__ import annotations
import hashlib, json, os, stat, sys, subprocess
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from tools.agents.lib.agent_contract import attach_contract
from tools.agents.lib.runtime import write_json_and_static

OUT=Path('/tmp/org_improvement_guardian_latest.json')
HISTORY=Path('/tmp/org_improvement_guardian_history.json')
PROPOSALS=Path('/tmp/org_improvement_guardian_patch_proposals.json')
IMPROVEMENT_LEDGER=ROOT/'state'/'improvement'/'org_improvement_ledger.json'
IMPROVEMENT_LATEST=Path('/tmp/org_improvement_ledger_latest.json')
SAFE_FILE_EXECUTABLES=[ROOT/'scripts'/'run_research_org_cron.sh']
AUTO_SCOPE_BY_ACTION={
    'fix_integrity_false_warning':'local_correctness',
    'aggregate_critic_bottlenecks':'observability',
    'kr_audit_cohort_repair_plan':'paper_shadow_research',
    'tighten_research_repeat_suppression':'paper_shadow_research',
    'target_return_arm_sample_backlog':'observability',
}
CRITICAL_PATH_PARTS=(
    'tools/execution/','order_proposal','broker','gateway','.env','secret','credential',
    'app/database.py','configs/research_pipeline.yaml','research_pipeline_agent.py',
    'recommendation_agent.py','investment_committee_agent.py','portfolio_risk_manager_agent.py',
    'strategy_lifecycle_agent.py','fund_consensus_agent.py','fund_recommendation_consensus_agent.py',
    'org_improvement_guardian_agent.py','improvement_executor_agent.py',
)

TERMINAL_IMPROVEMENT_STATES={'applied','rejected','closed','superseded'}
IN_PROGRESS_IMPROVEMENT_STATES={'accepted','running','evaluated'}
VERIFIED_OBSERVATION_ACTIONS={'evidence_flow_order_ok','constant_gate_already_aggregate','agent_health_ok_stale_snapshot_explained','toolbox_classification_present','kr_audit_cohort_repair_controls_active','fund_post_mortem_controls_active','timeout_reprice_retest_no_policy_change','negative_value_chain_feedback_active'}
VERIFIED_DUPLICATE_CLOSURES={'duplicate_verified_no_policy_change','duplicate_verified_active_control'}
REPEAT_CIRCUIT_BREAKER_OBSERVATIONS=24
REPEAT_CIRCUIT_BREAKER_REVIEWS=72
REPEAT_CIRCUIT_BREAKER_REAUDIT_DAYS=7


def semantic_fingerprint(item: dict) -> str:
    volatile={'run_at','updated_at','last_seen_at','recent_repeat_count','repeat_count'}
    compact={key:value for key,value in item.items() if key not in volatile}
    return hashlib.sha256(json.dumps(compact,ensure_ascii=False,sort_keys=True,default=str).encode()).hexdigest()[:16]


def circuit_reaudit_due(row: dict, run_at: str) -> bool:
    try:
        closed=datetime.fromisoformat(str(row.get('closed_at') or '').replace('Z','+00:00'))
        current=datetime.fromisoformat(str(run_at).replace('Z','+00:00'))
        if closed.tzinfo is None: closed=closed.replace(tzinfo=timezone.utc)
        if current.tzinfo is None: current=current.replace(tzinfo=timezone.utc)
        return current - closed >= timedelta(days=REPEAT_CIRCUIT_BREAKER_REAUDIT_DAYS)
    except Exception:
        return False


def improvement_owner(area: str) -> str:
    if area.startswith('fund_'):
        return 'fund_director'
    if area in {'validation_throughput','coverage_balance','lifecycle_stability','autonomous_research'}:
        return 'strategy_director'
    if area.startswith('recommendation_') or area in {'investment_committee','gate_effectiveness','target_return_adjustment'}:
        return 'recommendation_desk_lead'
    if area in {'disclosure_quality','agent_health'}:
        return 'data_steward'
    return 'governance_director'


def improvement_id(source: str, source_key: str) -> str:
    digest=hashlib.sha1(f'{source}|{source_key}'.encode()).hexdigest()[:12]
    return f'improvement_{digest}'


def desired_classification_state(item: dict, repeat_count: int) -> str:
    cls=item.get('class')
    if cls == 'auto_apply_low_risk':
        return 'applied'
    if cls == 'approval_required':
        return 'approval_required'
    if cls == 'patch_proposal':
        return 'proposed'
    if cls == 'manual_review':
        return 'review_due'
    if item.get('action') in VERIFIED_OBSERVATION_ACTIONS:
        return 'closed'
    return 'observing'


def desired_judgment_state(judgment: dict) -> str:
    decision=judgment.get('decision')
    if decision == 'propose_policy_review':
        return 'approval_required' if judgment.get('requires_approval') else 'proposed'
    if decision == 'no_op':
        return 'closed'
    if decision == 'retry_or_inspect':
        return 'review_due'
    if decision == 'evidence_collected':
        return 'evaluating'
    return 'observing'


def classify_patch_autonomy(classification: dict, proposal: dict) -> dict:
    action=str(classification.get('action') or '')
    files=[str(value) for value in (proposal.get('files') or []) if str(value).strip()]
    reasons=[]
    scope=AUTO_SCOPE_BY_ACTION.get(action)
    if not scope:
        reasons.append('action_not_allowlisted')
    if not files:
        reasons.append('file_scope_missing')
    for target in files:
        lowered=target.lower().replace('\\','/')
        if Path(target).is_absolute() or '..' in Path(target).parts or any(part in lowered for part in CRITICAL_PATH_PARTS):
            reasons.append(f'critical_path:{target}')
    if classification.get('requires_approval'):
        reasons.append('source_requires_approval')
    return {
        'schema':'paper_trader.improvement_autonomy.v1',
        'decision':'approval_required' if reasons else 'auto_eligible',
        'scope':scope,
        'authority_delta':'none',
        'production_deployment':False,
        'critical_triggers':list(dict.fromkeys(reasons)),
        'rollback_required':True,
        'execution_owner':'codex_system_review' if not reasons else 'owner',
        'classifier':'fail_closed_action_and_path_allowlist',
    }


def enrich_autonomy_classifications(classifications: list[dict]) -> list[dict]:
    for item in classifications:
        if item.get('class') == 'patch_proposal':
            proposal=build_patch_proposal(item)
            autonomy=classify_patch_autonomy(item,proposal)
            item['autonomy']=autonomy
            item['proposal']=proposal.get('proposal')
            item['files']=proposal.get('files') or []
            item['risk']=proposal.get('risk') or item.get('risk') or 'medium'
            if autonomy['decision'] == 'approval_required':
                item['class']='approval_required'
                item['requires_approval']=True
                item['reason']=f"{item.get('reason') or 'proposal classified'}; fail-closed critical/ambiguous scope"
        elif item.get('class') == 'approval_required':
            item['requires_approval']=True
            item['autonomy']={
                'schema':'paper_trader.improvement_autonomy.v1','decision':'approval_required',
                'scope':None,'authority_delta':'unknown','production_deployment':False,
                'critical_triggers':['source_preclassified_critical'],'rollback_required':True,
                'execution_owner':'owner','classifier':'fail_closed_source_classification',
            }
        elif item.get('class') == 'auto_apply_low_risk':
            item['autonomy']={
                'schema':'paper_trader.improvement_autonomy.v1','decision':'auto_eligible',
                'scope':'bounded_data_enrichment','authority_delta':'none','production_deployment':False,
                'critical_triggers':[],'rollback_required':True,
                'execution_owner':'org_improvement_guardian','classifier':'explicit_bounded_action',
            }
    return classifications


def reconciled_state(prior_state: str | None, desired: str) -> str:
    if prior_state in IN_PROGRESS_IMPROVEMENT_STATES:
        return str(prior_state)
    if prior_state in {'applied','rejected','superseded'}:
        return str(prior_state)
    return desired


def is_verified_duplicate_closure(row: dict) -> bool:
    transition=row.get('last_transition') or {}
    evidence=transition.get('evidence') or {}
    return bool(
        row.get('state') == 'closed'
        and transition.get('actor') == 'codex_daily_review'
        and evidence.get('closure') in VERIFIED_DUPLICATE_CLOSURES
    )


def closed_duplicate_source_keys(packet: dict) -> set[str]:
    return {
        str(row.get('source_key'))
        for row in packet.get('items') or []
        if row.get('source_key') and is_verified_duplicate_closure(row)
    }


def record_automatic_transition(row: dict, target: str, run_at: str, note: str, evidence: dict | None = None) -> None:
    prior=row.get('state')
    if prior == target:
        return
    transition={'at':run_at,'from':prior,'to':target,'actor':'org_improvement_guardian','note':note,'approval_ref':None,'evidence':evidence or {}}
    row.setdefault('transition_history',[]).append(transition)
    row['last_transition']=transition
    row['state']=target
    if target in TERMINAL_IMPROVEMENT_STATES:
        row['closed_at']=run_at
    else:
        row.pop('closed_at',None)


def merge_improvement_ledger(classifications: list[dict], judgments: list[dict], run_at: str) -> dict:
    current=load_json(IMPROVEMENT_LEDGER)
    entries={row.get('id'):dict(row) for row in current.get('items') or [] if row.get('id')}
    seen=[]
    sources=[]
    for item in classifications:
        area=str(item.get('area') or 'unknown')
        source_key=str(item.get('finding_key') or f"{area}|{item.get('action') or item.get('recommendation') or item.get('reason')}")
        sources.append(('guardian_classification',source_key,area,item))
    for judgment in judgments:
        task=str(judgment.get('task') or 'unknown')
        targets=','.join(str(x) for x in judgment.get('targets') or [])
        source_key=f'{task}|{targets}'
        sources.append(('evidence_judge',source_key,'autonomous_research',judgment))
    for source,source_key,area,item in sources:
        item_id=improvement_id(source,source_key)
        previous=entries.get(item_id) or {}
        repeat_count=max(int(previous.get('repeat_count') or 0)+1,int(item.get('recent_repeat_count') or 0))
        desired=desired_judgment_state(item) if source == 'evidence_judge' else desired_classification_state(item,repeat_count)
        prior_state=previous.get('state')
        state=reconciled_state(prior_state,desired)
        fingerprint=semantic_fingerprint(item)
        prior_fingerprint=previous.get('evidence_fingerprint')
        unchanged=bool(prior_fingerprint and prior_fingerprint == fingerprint)
        trial_observation_count=(int(previous.get('trial_observation_count') or 0)+1) if prior_state in IN_PROGRESS_IMPROVEMENT_STATES else 0
        if desired in {'proposed','review_due'} and is_verified_duplicate_closure(previous):
            state='closed'
        circuit_reason=None
        if prior_state in IN_PROGRESS_IMPROVEMENT_STATES and trial_observation_count >= REPEAT_CIRCUIT_BREAKER_REVIEWS and (unchanged or not prior_fingerprint):
            state='review_due'
            circuit_reason='trial_evaluation_overdue_requires_evidence_receipt'
        elif prior_state not in IN_PROGRESS_IMPROVEMENT_STATES and desired == 'observing' and repeat_count >= REPEAT_CIRCUIT_BREAKER_OBSERVATIONS and unchanged:
            state='closed'
            circuit_reason='unchanged_observation_repeat_circuit_breaker'
        elif desired == 'review_due' and repeat_count >= REPEAT_CIRCUIT_BREAKER_REVIEWS and unchanged:
            state='closed'
            circuit_reason='unchanged_review_repeat_circuit_breaker'
        elif str(previous.get('resolution') or '').startswith('unchanged_') and unchanged:
            if circuit_reaudit_due(previous,run_at):
                state='observing'
                circuit_reason='scheduled_repeat_reaudit'
            else:
                state='closed'
                circuit_reason=previous.get('resolution')
        evidence=dict(previous.get('evidence') or {})
        evidence.update({'latest':item})
        proposed_action=item.get('proposal')
        if isinstance(proposed_action,dict):
            proposed_action=proposed_action.get('route') or proposed_action.get('authority')
        row={
            **previous,
            'id':item_id,
            'source':source,
            'source_key':source_key,
            'area':area,
            'title':item.get('title') or item.get('recommendation') or item.get('reason') or item.get('action') or source_key,
            'owner_agent':previous.get('owner_agent') or improvement_owner(area),
            'state':prior_state,
            'risk':item.get('risk') or previous.get('risk') or ('medium' if state in {'proposed','approval_required'} else 'low'),
            'requires_approval':bool(item.get('requires_approval') or state == 'approval_required'),
            'autonomy':item.get('autonomy') or previous.get('autonomy'),
            'files':item.get('files') or previous.get('files') or [],
            'created_at':previous.get('created_at') or run_at,
            'updated_at':run_at,
            'last_seen_at':run_at,
            'repeat_count':repeat_count,
            'trial_observation_count':trial_observation_count,
            'evidence_fingerprint':fingerprint,
            'decision':item.get('decision') or item.get('class'),
            'next_action':proposed_action or item.get('recommendation') or item.get('reason'),
            'evidence':evidence,
            'real_trading':False,
            'authority':'improvement_tracking_only_no_policy_or_trade_mutation',
        }
        row.pop('expiry_reason',None)
        if circuit_reason:
            row['resolution']=circuit_reason
            row['next_action']='Attach a later-run evaluation receipt.' if circuit_reason.startswith('trial_') else ('Run the scheduled bounded re-audit.' if circuit_reason == 'scheduled_repeat_reaudit' else 'Wait for a measurable evidence delta or the bounded re-audit TTL before reopening this item.')
        else:
            row.pop('resolution',None)
        record_automatic_transition(row,state,run_at,'repeat circuit breaker closed unchanged work' if circuit_reason else 'reconciled from current classification or judgment',{'desired_state':desired,'decision':item.get('decision') or item.get('class'),'evidence_fingerprint':fingerprint,'resolution':circuit_reason})
        entries[item_id]=row
        seen.append(item_id)
    for item_id,row in entries.items():
        if item_id in seen or row.get('state') not in {'observing','evaluating','review_due'}:
            continue
        record_automatic_transition(row,'closed',run_at,'source finding absent from current cycle',{'last_seen_at':row.get('last_seen_at')})
        row['state']='closed'
        row['updated_at']=run_at
        row['resolution']='stale_source_cleared'
    items=sorted(entries.values(),key=lambda row:(row.get('state') not in {'approval_required','proposed','review_due'},row.get('updated_at') or ''),reverse=False)[-500:]
    counts=Counter(row.get('state') or 'unknown' for row in items)
    packet={
        'schema':'paper_trader.org_improvement_ledger.v1',
        'run_at':run_at,
        'mode':'persistent_improvement_ledger',
        'real_trading':False,
        'policy':'Guardian classifies and routes only. Scheduled Codex may implement auto_eligible local reversible work; critical/ambiguous work waits for approval. No automatic strategy/recommendation/fund/order mutation.',
        'items':items,
        'current_item_ids':seen,
        'summary':{'item_count':len(items),'state_counts':dict(counts),'review_due_count':counts.get('review_due',0),'internal_review_count':counts.get('review_due',0)+counts.get('proposed',0),'proposed_count':counts.get('proposed',0),'auto_eligible_count':sum(1 for row in items if (row.get('autonomy') or {}).get('decision') == 'auto_eligible' and row.get('state') in {'proposed','review_due'}),'approval_required_count':counts.get('approval_required',0),'awaiting_user_approval_count':counts.get('approval_required',0),'observing_count':counts.get('observing',0),'evaluating_count':counts.get('evaluating',0)},
    }
    attach_contract(packet,'org_improvement_ledger',status='watch' if counts.get('review_due') or counts.get('approval_required') else 'ok',outputs={'item_count':len(items)},metrics=packet['summary'],warnings=[],next_actions=['Scheduled Codex should implement auto_eligible work and record evaluation receipts; approval_required remains blocked.'] if packet['summary']['auto_eligible_count'] else (['Review manual/approval items and record an evidence-backed transition.'] if counts.get('review_due') or counts.get('approval_required') else []))
    IMPROVEMENT_LEDGER.parent.mkdir(parents=True,exist_ok=True)
    temp=IMPROVEMENT_LEDGER.with_suffix('.tmp')
    temp.write_text(json.dumps(packet,ensure_ascii=False,indent=2),encoding='utf-8')
    temp.replace(IMPROVEMENT_LEDGER)
    write_json_and_static(IMPROVEMENT_LATEST,packet)
    return packet


def ledger_action_queue(packet: dict) -> list[dict]:
    active={'review_due','proposed','approval_required'}
    rows=[]
    for item in packet.get('items') or []:
        if item.get('state') not in active:
            continue
        autonomy=item.get('autonomy') or {}
        rows.append({'id':item.get('id'),'area':item.get('area'),'title':item.get('title'),'status':item.get('state'),'priority':95 if item.get('state')=='approval_required' else 85 if item.get('state')=='proposed' else 70,'risk':item.get('risk'),'owner_hint':'codex_system_review' if autonomy.get('decision')=='auto_eligible' else item.get('owner_agent'),'blocked_by':['explicit_approval'] if item.get('requires_approval') else [],'next_action':item.get('next_action'),'files':item.get('files') or [],'autonomy':autonomy,'evidence':{'repeat_count':item.get('repeat_count'),'source':item.get('source'),'expiry_reason':item.get('expiry_reason')}})
    return sorted(rows,key=lambda row:row.get('priority') or 0,reverse=True)


def load_json(path):
    p=Path(path)
    if not p.exists(): return {}
    try: return json.loads(p.read_text(encoding='utf-8'))
    except Exception: return {}


def finding_key(f):
    metric=f.get('metric') or {}
    return '|'.join(str(x or '') for x in [f.get('area'), metric.get('gate'), metric.get('kind') or metric.get('decision') or metric.get('value')])


def toolbox_sections_present(text: str) -> bool:
    required={'manual_research','import_utilities','experimental_labs','legacy_wrappers'}
    return 'toolbox_agents:' in text and all(f'{name}:' in text for name in required)


def recent_repeat_count(key: str, limit=24) -> int:
    if not key or not HISTORY.exists(): return 0
    try: rows=json.loads(HISTORY.read_text(encoding='utf-8'))
    except Exception: return 0
    count=0
    for packet in rows[-limit:]:
        for c in packet.get('classified_findings') or []:
            if c.get('finding_key') == key:
                count += 1
                break
    return count


def lifecycle_blocking_gates(org=None, pipeline=None, committee=None):
    org = org or load_json('/tmp/research_org_evaluation_latest.json')
    pipeline = pipeline or load_json('/tmp/research_pipeline_latest.json')
    committee = committee or load_json('/tmp/investment_committee_latest.json')
    gates=[]
    fund_perf = load_json('/tmp/fund_performance_evaluator_latest.json')
    fund_summary = fund_perf.get('summary') or {}
    formal_funds = int(fund_summary.get('formal_evaluation_count') or fund_summary.get('fund_count') or 0)
    research_funds = int(fund_summary.get('research_evaluation_count') or 0)
    if formal_funds == 0:
        safe_research = research_funds > 0 and fund_summary.get('core_operation_status') == 'safety_blocked_research_active' and fund_summary.get('research_authority_isolation_ok') is True
        gates.append({'gate':'fund_admission_blocked_research_active' if safe_research else 'fund_core_output_unavailable','severity':'high','detail':f'formal fund league 0; zero-authority research evaluations {research_funds}' if safe_research else 'formal fund league and safe research fallback are unavailable','metric':{'formal_evaluation_count':formal_funds,'research_evaluation_count':research_funds,'core_operation_status':fund_summary.get('core_operation_status'),'research_authority_isolation_ok':fund_summary.get('research_authority_isolation_ok')}})
    vc = pipeline.get('validation_first_control') or {}
    coverage = float(vc.get('coverage_pct') or 0)
    if coverage and coverage < 25:
        gates.append({'gate':'validation_coverage','severity':'high','detail':f'coverage {coverage:.2f}% < 25%; validation-first mode active' if vc.get('validation_first_mode') else f'coverage {coverage:.2f}% < 25%','metric':{'coverage_pct':coverage,'validation_first_mode':bool(vc.get('validation_first_mode')),'repeat_suppression_mode':bool(vc.get('repeat_suppression_mode')),'recent_repeat_count':vc.get('recent_repeat_count')}})
    rec = pipeline.get('recommendations_summary') or {}
    if int(rec.get('trade_eligible_count') or 0) == 0 and int(rec.get('item_count') or 0) >= 10:
        gates.append({'gate':'no_trade_eligible_recommendations','severity':'medium','detail':f"0/{rec.get('item_count')} recommendations trade-eligible; keep criteria strict but route evidence gaps to validation",'metric':{'item_count':rec.get('item_count'),'bucket_counts':rec.get('bucket_counts')}})
    after_status = ((pipeline.get('after') or {}).get('strategy_status') or {})
    if int(after_status.get('active') or 0) == 0 and int(after_status.get('repair_active') or 0) + int(after_status.get('validation_active') or 0) > 0:
        gates.append({'gate':'no_qualified_active_promotions','severity':'high','detail':'0 formal active strategies; strategies remain repair/validation-active until quality gates improve','metric':after_status})
    val = pipeline.get('validation_summary') or {}
    best = val.get('best') or {}
    qflags = best.get('quality_flags') or []
    if qflags:
        gates.append({'gate':'audit_quality_flags','severity':'high','detail':'best logic still has quality flags: ' + ', '.join(qflags[:4]),'metric':{'best_logic':val.get('best_logic'),'quality_score':best.get('quality_score'),'quality_grade':best.get('quality_grade'),'avg_excess_return_pct':best.get('avg_excess_return_pct'),'quality_flags':qflags[:8]}})
    cs = committee.get('summary') or {}
    if int(cs.get('approved_count') or 0) == 0 and int(cs.get('support_count') or 0) == 0 and int(cs.get('item_count') or 0) >= 10:
        gates.append({'gate':'committee_zero_approval','severity':'medium','detail':f"committee approved/support 0/{cs.get('item_count')}; feed reject reasons back to validation",'metric':{'item_count':cs.get('item_count'),'research_support_count':cs.get('research_support_count'),'bucket_counts':cs.get('bucket_counts')}})
    return gates


def fund_core_continuity_classification():
    registry = load_json('/tmp/fund_registry_latest.json')
    performance = load_json('/tmp/fund_performance_evaluator_latest.json')
    summary = performance.get('summary') or {}
    registered = len(registry.get('all_current_funds') or registry.get('validating_funds') or registry.get('funds') or [])
    formal = len(performance.get('evaluations') or [])
    research = performance.get('research_evaluations') or []
    authority_keys = {'ranking','recommendation','promotion','allocation','committee_approval','order'}
    isolated = bool(research) and all(
        row.get('research_only') is True and row.get('ranking_eligible') is False
        and float(row.get('recommendation_overlay_weight') or 0) == 0
        and all((row.get('authority') or {}).get(key) == 'none' for key in authority_keys)
        for row in research
    )
    if not registered or formal:
        return None
    return {
        'area':'fund_core_continuity', 'severity':'high',
        'recommendation':'공식 PIT 이력 수집을 복구하되 admission gate는 완화하지 말고, 그동안 zero-authority research lane을 유지한다.',
        'class':'observe' if isolated else 'patch_proposal',
        'action':'fund_safety_blocked_research_fallback_active' if isolated else 'restore_fund_core_continuity',
        'finding_key':'fund_core_continuity:formal_zero',
        'metric':{'registered_fund_count':registered,'formal_evaluation_count':formal,'research_evaluation_count':len(research),'research_authority_isolation_ok':isolated,'core_operation_status':summary.get('core_operation_status')},
        'reason':'formal admission은 source-integrity 때문에 차단됐지만 연구 기능은 권한 없이 계속 동작해야 한다.' if isolated else 'formal output 0 상태에서 격리된 연구 fallback도 없어 핵심 동작이 중단됐다.',
    }


def classify_finding(f):
    area=f.get('area') or 'unknown'; sev=f.get('severity') or 'info'; rec=f.get('recommendation') or ''; metric=f.get('metric') or {}
    key=finding_key(f); repeats=recent_repeat_count(key)
    if area == 'profit_contribution':
        controls = bool(metric.get('feedback_controls_active')) and bool(metric.get('validation_routing_active'))
        if controls:
            return {'area':area,'severity':sev,'recommendation':rec,'class':'observe','action':'negative_value_chain_feedback_active','finding_key':key,'recent_repeat_count':repeats,'metric':metric,'reason':'음수 초과수익을 weak-cluster 억제와 validation routing으로 이미 피드백 중이며 개별 agent 인과 귀속은 미식별 상태임'}
        return {'area':area,'severity':sev,'recommendation':rec,'class':'patch_proposal','action':'route_negative_value_chain_outcomes','finding_key':key,'recent_repeat_count':repeats,'metric':metric,'reason':'임계값 완화 없이 음수 outcome을 weak-cluster 검증/격리 루프로 연결해야 함'}
    if area == 'org_structure' and 'toolbox_agents' in rec:
        config_path=ROOT/'configs'/'research_agents.yaml'
        config_text=config_path.read_text(encoding='utf-8') if config_path.exists() else ''
        if toolbox_sections_present(config_text):
            return {'area':area,'severity':sev,'recommendation':rec,'class':'observe','action':'toolbox_classification_present','finding_key':key,'recent_repeat_count':repeats,'reason':'toolbox agent 분류가 현재 설정에 존재함'}
    if area == 'regime_style_feedback':
        if sev in ('info', 'watch'):
            return {'area':area,'severity':sev,'recommendation':rec,'class':'observe','action':'regime_feedback_loop_active','finding_key':key,'recent_repeat_count':repeats,'metric':metric,'reason':'regime/family/alpha feedback and proposal-only weighting are active; remaining fund_style unknown coverage is tracked as refinement, not a patch blocker'}
        return {'area':area,'severity':sev,'recommendation':rec,'class':'patch_proposal','action':'wire_regime_style_feedback_loop','finding_key':key,'recent_repeat_count':repeats,'metric':metric,'reason':'regime/family fields and outcome feedback coverage are required before sleeve/weight tuning'}
    if area == 'disclosure_quality' and 'title_only_symbols' in metric:
        return {'area':area,'severity':sev,'recommendation':rec,'class':'auto_apply_low_risk','action':'run_disclosure_impact_for_symbols','symbols':metric.get('title_only_symbols') or [],'reason':'공시 영향 평가 누락은 DB assessment 보강만 수행하므로 low-risk'}
    if area == 'ui_integrity':
        return {'area':area,'severity':sev,'recommendation':rec,'class':'patch_proposal','action':'fix_integrity_false_warning','reason':'UI/integrity warning rule patch 필요'}
    if area in ('recommendation_quality','recommendation_gate'):
        metric = f.get('metric') or {}
        dominant = metric.get('dominant_critic_issue') or {}
        critic_high = int(metric.get('critic_high') or 0)
        final_count = int(metric.get('final_recommendations') or metric.get('total') or 0)
        dominant_issue = str(dominant.get('issue') or '')
        dominant_count = int(dominant.get('count') or 0)
        # Aggregation fixed the noisy critic warning, but a repeated dominant blocker should not
        # stay observe-only forever.  If sample/edge shortage is the main reason candidates are
        # blocked, surface a proposal for the validation loop instead of changing thresholds.
        if dominant or '최대 병목은' in rec:
            if critic_high >= max(5, int(final_count * 0.5)) and (
                repeats >= 2 or dominant_count >= final_count or dominant_count >= max(10, int(final_count * 0.8))
            ) and (
                '샘플' in dominant_issue or 'edge' in dominant_issue or dominant_count >= max(10, int(final_count * 0.8))
            ):
                return {'area':area,'severity':sev,'recommendation':rec,'class':'patch_proposal','action':'route_fund_style_context_outcome_observations','finding_key':key,'recent_repeat_count':repeats,'dominant_critic_issue':dominant,'critic_high':critic_high,'final_recommendations':final_count,'reason':'critic 병목 aggregate가 반복되어 threshold 완화가 아니라 fund/style/context outcome 관측 루프로 승격'}
            return {'area':area,'severity':sev,'recommendation':rec,'class':'observe','action':'critic_bottleneck_aggregated','finding_key':key,'recent_repeat_count':repeats,'dominant_critic_issue':dominant,'reason':'critic 병목 aggregate가 적용되어 최대 병목을 next action으로 노출 중'}
        return {'area':area,'severity':sev,'recommendation':rec,'class':'patch_proposal','action':'aggregate_critic_bottlenecks','finding_key':key,'recent_repeat_count':repeats,'reason':'추천 품질 기준 변경은 동작 영향이 있어 proposal 우선'}
    if area == 'gate_effectiveness':
        metric=f.get('metric') or {}
        dominant=float(metric.get('dominant_ratio') or 0)
        total=int(metric.get('total') or 0)
        gate=metric.get('gate')
        if metric.get('downgraded_to_aggregate'):
            return {'area':area,'severity':sev,'recommendation':rec,'class':'observe','action':'constant_gate_already_aggregate','gate':gate,'finding_key':key,'recent_repeat_count':repeats,'dominant_ratio':dominant,'total':total,'reason':'상수 게이트가 이미 aggregate 병목으로 낮춰져 item-level gate noise를 만들지 않음'}
        # If a gate is effectively constant across the recommendation set, it stops being a useful gate.
        # Repeated or complete dominance should produce a concrete patch proposal instead of passive observation.
        if dominant >= 0.95 and total >= 10 and (repeats >= 1 or dominant >= 1.0):
            return {'area':area,'severity':sev,'recommendation':rec,'class':'patch_proposal','action':'downgrade_constant_gate_to_aggregate_signal','gate':gate,'finding_key':key,'recent_repeat_count':repeats,'dominant_ratio':dominant,'total':total,'reason':'게이트가 후보 대부분/전체에 동일 판정을 반복하므로 차단/경고 게이트가 아니라 aggregate 병목 및 validation priority 신호로 낮춰야 함'}
        if sev in ('info','watch'):
            return {'area':area,'severity':sev,'recommendation':rec,'class':'observe','action':'monitor_gate_discrimination','gate':gate,'finding_key':key,'recent_repeat_count':repeats,'dominant_ratio':dominant,'total':total,'reason':'게이트 변별력/낡은 룰 감지는 구조 변경 전 관찰과 구체 권고 우선'}
        return {'area':area,'severity':sev,'recommendation':rec,'class':'patch_proposal','action':'fix_stale_gate_rule','gate':gate,'finding_key':key,'recent_repeat_count':repeats,'reason':'게이트 동작 변경은 proposal 우선'}
    if area == 'recommendation_evidence_flow':
        cls = 'observe' if sev == 'info' else 'patch_proposal'
        action = 'evidence_flow_order_ok' if sev == 'info' else 'fix_recommendation_evidence_pipeline_order'
        return {'area':area,'severity':sev,'recommendation':rec,'class':cls,'action':action,'finding_key':key,'recent_repeat_count':repeats,'reason':'종목추천은 제품 decision surface이고 fund/market/audit는 같은 사이클의 보조 evidence로만 주입되어야 함'}
    if area in ('fund_org_loop','fund_recommendation_link','fund_symbol_consensus'):
        action = 'observe_fund_org_loop'
        cls = 'observe'
        champion_count = int(metric.get('champion_count') or 0)
        candidate_count = int(metric.get('candidate_count') or 0)
        fund_count = int(metric.get('fund_count') or 0)
        if area == 'fund_recommendation_link' and sev in ('action','urgent'):
            action = 'repair_fund_recommendation_overlay'
            cls = 'patch_proposal'
        elif area == 'fund_org_loop' and repeats >= 6 and fund_count >= 20 and champion_count == 0:
            admission=load_json('/tmp/fund_admission_replay_latest.json')
            admission_summary=admission.get('summary') or {}
            status_counts=admission_summary.get('admission_status_counts') or admission_summary.get('status_counts') or admission.get('status_counts') or {}
            blocked=int(status_counts.get('blocked_source_integrity') or admission_summary.get('blocked_source_integrity_count') or 0)
            price=load_json('/tmp/paper_fund_price_replay_latest.json')
            price_summary=price.get('summary') or {}
            pit_passed=bool((price.get('point_in_time_integrity') or {}).get('passed'))
            if blocked or not pit_passed:
                provenance=load_json('/tmp/fund_universe_provenance_latest.json')
                if provenance.get('approval_status') == 'approved_to_implement':
                    return {'area':area,'severity':sev,'recommendation':rec,'class':'observe','action':'await_authoritative_fund_universe_ingestion','finding_key':key,'recent_repeat_count':repeats,'champion_count':champion_count,'candidate_count':candidate_count,'fund_count':fund_count,'blocked_source_integrity_count':blocked,'point_in_time_integrity_passed':pit_passed,'approval_status':provenance.get('approval_status'),'application_status':provenance.get('application_status'),'data_status':provenance.get('data_status'),'gate_status':provenance.get('gate_status'),'reason':'PIT provenance 저장·검증·replay 경로 구현은 승인/반영됐고, 공식 과거 종목군 데이터가 아직 없어 gate를 유지한 채 ingestion을 대기함'}
                action='build_point_in_time_fund_universe_provenance'
                cls='patch_proposal'
                return {'area':area,'severity':sev,'recommendation':rec,'class':cls,'action':action,'finding_key':key,'recent_repeat_count':repeats,'champion_count':champion_count,'candidate_count':candidate_count,'fund_count':fund_count,'blocked_source_integrity_count':blocked,'point_in_time_integrity_passed':pit_passed,'reason':'챔피언 기준이 아니라 과거 시점별 종목군 소속 근거가 없어 admission이 차단됨. 기준 완화 없이 dated universe provenance를 먼저 복구해야 함'}
            action = 'fund_champion_bottleneck_visible'
            cls = 'observe'
        return {'area':area,'severity':sev,'recommendation':rec,'class':cls,'action':action,'finding_key':key,'recent_repeat_count':repeats,'champion_count':champion_count,'candidate_count':candidate_count,'fund_count':fund_count,'reason':'fund-first 구조는 종목추천 품질 엔진이므로 추천 연결 여부를 조직 루프로 추적'}
    if area == 'target_return_adjustment':
        if not metric.get('has_dedicated_evaluator'):
            return {'area':area,'severity':sev,'recommendation':rec,'class':'patch_proposal','action':'add_target_return_adjustment_evaluator','finding_key':key,'recent_repeat_count':repeats,'adjustment_pct_points':metric.get('adjustment_pct_points'),'reason':'목표수익률 보정은 추천 결과에 직접 영향을 주는 가변 파라미터라 별도 paper 성과 evaluator가 필요함'}
        applied_count=int(metric.get('applied_count') or 0); total=int(metric.get('total') or 0)
        if metric.get('arm_sample_backlog_visible'):
            return {'area':area,'severity':sev,'recommendation':rec,'class':'observe','action':'target_return_arm_sample_backlog_visible','finding_key':key,'recent_repeat_count':repeats,'adjustment_pct_points':metric.get('adjustment_pct_points'),'applied_count':applied_count,'total':total,'arm_sample_backlog':metric.get('arm_sample_backlog') or [],'meta_decision':metric.get('meta_decision'),'reason':'arm별 outcome sample backlog와 meta decision이 evaluator/monitor에 노출되어 있으며, 표본 충족 전 자동 변경은 하지 않음'}
        if repeats >= 12 and total > 0 and applied_count >= total:
            return {'area':area,'severity':sev,'recommendation':rec,'class':'patch_proposal','action':'target_return_arm_sample_backlog','finding_key':key,'recent_repeat_count':repeats,'adjustment_pct_points':metric.get('adjustment_pct_points'),'applied_count':applied_count,'total':total,'reason':'전용 evaluator가 있어도 동일 보정 arm이 계속 전원 적용되면 arm별 outcome sample backlog/승격조건을 next action으로 노출해야 함'}
        return {'area':area,'severity':sev,'recommendation':rec,'class':'observe','action':'target_return_adjustment_evaluator_active','finding_key':key,'recent_repeat_count':repeats,'reason':'전용 evaluator가 있어 관찰 모드'}
    if area == 'validation_throughput':
        coverage=float(metric.get('coverage_pct') or 0)
        pipeline = load_json('/tmp/research_pipeline_latest.json')
        vf_control = pipeline.get('validation_first_control') or {}
        validation_first_active = bool(metric.get('validation_first_mode') or vf_control.get('validation_first_mode'))
        current_capacity = metric.get('current_recommendation_capacity') or vf_control.get('current_recommendation_capacity') or {}
        if validation_first_active:
            return {'area':area,'severity':sev,'recommendation':rec,'class':'observe','action':'validation_first_mode_active','finding_key':key,'recent_repeat_count':repeats,'coverage_pct':coverage or float(vf_control.get('coverage_pct') or 0),'current_recommendation_capacity':current_capacity,'reason':'검증 우선 모드와 current recommendation capacity routing이 이미 적용되어 있으며 신규 전략 생성은 허용하고 검증 capacity만 우선 배정함'}
        if coverage < 25 and repeats >= 6:
            return {'area':area,'severity':sev,'recommendation':rec,'class':'patch_proposal','action':'prioritize_validation_capacity_over_low_novelty_generation','finding_key':key,'recent_repeat_count':repeats,'coverage_pct':coverage,'validation_first_mode':validation_first_active,'reason':'검증 우선 모드가 꺼진 상태에서 낮은 커버리지가 반복되면 신규 생성 차단이 아니라 under-tested 추천/전략에 batch/replay capacity를 더 배정해야 함'}
        if coverage < 25 and repeats >= 2:
            return {'area':area,'severity':sev,'recommendation':rec,'class':'patch_proposal','action':'prioritize_validation_capacity_over_low_novelty_generation','finding_key':key,'recent_repeat_count':repeats,'coverage_pct':coverage,'reason':'검증 커버리지 부족이 반복되면 신규 전략 생성 차단보다 검증 capacity/batch 우선순위 제안이 필요'}
        return {'area':area,'severity':sev,'recommendation':rec,'class':'observe','finding_key':key,'recent_repeat_count':repeats,'reason':'검증 처리량 관찰 중'}
    if area == 'coverage_balance' and metric.get('monitor_under_tested_visible'):
        return {'area':area,'severity':sev,'recommendation':rec,'class':'observe','action':'under_tested_monitor_visible','finding_key':key,'recent_repeat_count':repeats,'reason':'저샘플 전략 목록이 monitor validation panel에 노출되어 검증 우선순위 추적 중'}
    if area == 'autonomous_research':
        plan = load_json('/tmp/research_experiment_plan_latest.json')
        planner_suppressed = int(((plan.get('summary') or {}).get('suppressed_repeat_count')) or 0)
        hypothesis_suppressed = int(metric.get('suppressed_repeat_count') or 0)
        effective_suppressed = max(hypothesis_suppressed, planner_suppressed)
        if repeats >= 6 and effective_suppressed == 0 and int(metric.get('ledger_repeat_count') or 0) > int(metric.get('ledger_deduped_repeat_count') or 0):
            return {'area':area,'severity':sev,'recommendation':rec,'class':'patch_proposal','action':'tighten_research_repeat_suppression','finding_key':key,'recent_repeat_count':repeats,'ledger_repeat_count':metric.get('ledger_repeat_count'),'ledger_deduped_repeat_count':metric.get('ledger_deduped_repeat_count'),'planner_suppressed_repeat_count':planner_suppressed,'reason':'자율 연구가 정상 순환하더라도 반복 억제 카운터가 0이면 중복/유사 실험을 더 적극적으로 proposal 단계에서 걸러야 함'}
        return {'area':area,'severity':sev,'recommendation':rec,'class':'observe','action':'monitor_autonomous_research_loop','finding_key':key,'recent_repeat_count':repeats,'suppressed_repeat_count':effective_suppressed,'planner_suppressed_repeat_count':planner_suppressed,'reason':'자율 연구 루프가 반복 실험을 hypothesis/planner 단계에서 억제 중'}
    if area == 'lifecycle_stability':
        blockers = lifecycle_blocking_gates()
        if repeats >= 12 and int(metric.get('completed') or 0) > 0:
            return {'area':area,'severity':sev,'recommendation':rec,'class':'observe','action':'stalled_lifecycle_bottleneck_visible','finding_key':key,'recent_repeat_count':repeats,'completed':metric.get('completed'),'blocking_gates':blockers,'primary_blocking_gate':(blockers[0].get('gate') if blockers else None),'reason':'상태 변화 반복은 lifecycle_bottlenecks와 dashboard card로 노출되어 있으며, 다음 조치는 표시된 blocking gate를 해소하는 것'}
        return {'area':area,'severity':sev,'recommendation':rec,'class':'observe','finding_key':key,'recent_repeat_count':repeats,'blocking_gates':blockers,'primary_blocking_gate':(blockers[0].get('gate') if blockers else None),'reason':'운영 지표 관찰/weight learning 대상이며 즉시 구조 변경 없음'}
    if area == 'investment_committee':
        support_count=int(metric.get('support_count') or 0); approved_count=int(metric.get('approved_count') or 0); trade_eligible_count=int(metric.get('trade_eligible_count') or 0); item_count=int(metric.get('item_count') or 0)
        current_validation = load_json('/tmp/current_recommendation_validation_latest.json')
        selection_policy = str(current_validation.get('selection_policy') or ((current_validation.get('priority_meta') or {}).get('selection_policy')) or '')
        if 'committee_bottleneck' in selection_policy:
            return {'area':area,'severity':sev,'recommendation':rec,'class':'observe','action':'committee_bottleneck_feedback_loop_active','finding_key':key,'recent_repeat_count':repeats,'item_count':item_count,'support_count':support_count,'approved_count':approved_count,'trade_eligible_count':trade_eligible_count,'selection_policy':selection_policy,'reason':'위원회 병목이 current recommendation validation priority에 이미 반영되어 기준 완화 없이 사후성과 샘플을 축적 중'}
        if repeats >= 6 and item_count >= 10 and support_count == 0 and approved_count == 0 and trade_eligible_count == 0:
            return {'area':area,'severity':sev,'recommendation':rec,'class':'patch_proposal','action':'committee_bottleneck_feedback_loop','finding_key':key,'recent_repeat_count':repeats,'item_count':item_count,'support_count':support_count,'approved_count':approved_count,'trade_eligible_count':trade_eligible_count,'reason':'위원회가 계속 전원 보류/거절만 하면 기준 완화가 아니라 어떤 evidence가 부족한지 validation task로 되돌리는 피드백 루프가 필요'}
        return {'area':area,'severity':sev,'recommendation':rec,'class':'observe','finding_key':key,'recent_repeat_count':repeats,'reason':'운영 지표 관찰/weight learning 대상이며 즉시 구조 변경 없음'}
    if area == 'agent_health' and sev == 'info':
        return {'area':area,'severity':sev,'recommendation':rec,'class':'observe','action':'agent_health_ok_stale_snapshot_explained','finding_key':key,'recent_repeat_count':repeats,'reason':'pipeline 산출물이 확인된 정보성 상태이며 조치 대상 아님'}
    if area == 'committee_weights':
        return {'area':area,'severity':sev,'recommendation':rec,'class':'observe','finding_key':key,'recent_repeat_count':repeats,'reason':'운영 지표 관찰/weight learning 대상이며 즉시 구조 변경 없음'}
    if sev in ('urgent','action'):
        return {'area':area,'severity':sev,'recommendation':rec,'class':'approval_required','reason':'전략/조직 동작에 영향 가능성이 있어 승인 필요'}
    return {'area':area,'severity':sev,'recommendation':rec,'class':'manual_review','reason':'자동 적용 규칙 없음'}




def fund_post_mortem_classification():
    risk=load_json('/tmp/fund_risk_guardian_latest.json')
    patterns=risk.get('pattern_summary') or {}
    watched=['early_profit_trap','single_symbol_concentration','paper_trade_events_spike','turnover_spike','style_strategy_mismatch']
    repeated=[]
    for tag in watched:
        data=patterns.get(tag) or {}
        count=int(data.get('count') or 0)
        if count >= 2:
            repeated.append({'tag':tag,'count':count,'examples':(data.get('examples') or [])[:3]})
    if not repeated:
        return None
    repeated=sorted(repeated, key=lambda x:x['count'], reverse=True)
    controls = (risk.get('summary') or {}).get('allocation_controls') or risk.get('allocation_controls') or {}
    if isinstance(controls, list):
        control_patterns = {str(c.get('pattern') or '') for c in controls if isinstance(c, dict)}
    elif isinstance(controls, dict):
        control_patterns = {str(k) for k in controls.keys()}
    else:
        control_patterns = set()
    consensus = load_json('/tmp/fund_recommendation_consensus_latest.json')
    consensus_summary = consensus.get('summary') or {}
    controls_active = (
        bool(control_patterns & {'paper_trade_events_spike','paper_trade_events_high','early_profit_trap'})
        or bool((risk.get('summary') or {}).get('risk_guardrail_policy'))
        or bool(consensus.get('risk_guardrail_policy'))
        or int(consensus_summary.get('risk_capped_fund_count') or 0) > 0
    )
    return {
        'area':'fund_post_mortem_patterns',
        'severity':'watch' if controls_active else 'action',
        'recommendation':'Repeated retired/high-risk fund post-mortem patterns should feed allocation caps, validation priority, and retirement/grace policy review without relaxing buy thresholds.',
        'class':'observe' if controls_active else 'patch_proposal',
        'action':'fund_post_mortem_controls_active' if controls_active else 'fund_post_mortem_pattern_controls',
        'finding_key':'fund_post_mortem_patterns|' + '|'.join(x['tag'] for x in repeated),
        'recent_repeat_count':repeated[0]['count'],
        'dominant_pattern':repeated[0]['tag'],
        'repeated_patterns':repeated,
        'post_mortem_count':(risk.get('summary') or {}).get('post_mortem_count'),
        'controls_active': controls_active,
        'reason':'fund risk pattern controls are active; repeated retirements remain a monitoring and validation-priority signal' if controls_active else 'fund_risk_guardian pattern_summary shows repeated early-profit trap/concentration/turnover/mismatch retirements',
    }



def kr_audit_repair_classification():
    repair=load_json('/tmp/kr_recommendation_audit_repair_latest.json')
    summary=repair.get('summary') or {}
    actions=repair.get('proposed_actions') or []
    if not actions:
        return None
    actionable=[a for a in actions if a.get('action') != 'keep_promotion_blocked']
    no_rows = int(summary.get('kr_audited_rows') or 0) == 0 and int(summary.get('kr_candidate_rows') or 0) == 0
    if not actionable and not no_rows:
        actionable = actions
    repair_run=str(repair.get('run_at') or '')
    recommendations=load_json('/tmp/recommendations_latest.json')
    validation=load_json('/tmp/current_recommendation_validation_latest.json')
    retest=load_json('/tmp/stop_timeout_quarantine_retest_latest.json')
    optimizer=load_json('/tmp/strategy_success_optimizer_latest.json')
    validation_meta=validation.get('priority_meta') or {}
    kr_validation_meta=validation_meta.get('kr_audit_repair_meta') or {}
    recommendation_items=recommendations.get('items') or []
    optimizer_summary=optimizer.get('summary') or {}
    controls={
        'recommendation_quarantine_fresh': bool(repair_run and str(recommendations.get('run_at') or '') >= repair_run),
        'validation_routing_fresh': bool(
            repair_run
            and str(validation.get('run_at') or '') >= repair_run
            and kr_validation_meta.get('available')
            and (kr_validation_meta.get('selected_symbols') or kr_validation_meta.get('selected_logics'))
        ),
        'paper_exit_retest_fresh': bool(
            repair_run
            and str(retest.get('run_at') or '') >= repair_run
            and retest.get('real_trading') is False
        ),
        'strategy_promotion_blocked': bool(
            repair_run
            and str(optimizer.get('run_at') or '') >= repair_run
            and int(optimizer_summary.get('active_count') or 0) == 0
            and int(optimizer_summary.get('trade_eligible_active_count') or 0) == 0
        ),
    }
    controls_active=not no_rows and all(controls.values())
    return {
        'area':'kr_recommendation_audit_repair',
        'severity':'watch' if no_rows or controls_active else 'action',
        'recommendation':'KR recommendation_audit degradation should be routed by cohort: quarantine weak logic-symbol/context pairs, retest reduce_or_exit time-stop exits, and prioritize promising low-sample cohorts without relaxing buy/trade gates.',
        'class':'observe' if no_rows or controls_active else 'patch_proposal',
        'action':'kr_audit_waiting_for_rows' if no_rows else ('kr_audit_cohort_repair_controls_active' if controls_active else 'kr_audit_cohort_repair_plan'),
        'finding_key':'kr_recommendation_audit_repair|' + '|'.join(a.get('action','') for a in actionable[:4]),
        'recent_repeat_count':len(actionable) if actionable else len(actions),
        'summary':summary,
        'proposed_actions':actions[:6],
        'controls_active':controls_active,
        'control_evidence':controls,
        'reason':'KR audit rows are not available yet; keep gates unchanged and continue sampling.' if no_rows else ('KR cohort quarantine, validation routing, paper-only exit retest, and promotion block are all fresh and active.' if controls_active else 'KR audit now has enough rows for failure-cohort routing; this is a proposal surface only and does not promote or trade.'),
    }

def timeout_reprice_classification():
    audit=load_json('/tmp/recommendation_audit_latest.json')
    summary=audit.get('summary') or {}
    by_logic=summary.get('by_logic') or {}
    offenders=[]
    for logic, data in by_logic.items():
        samples=int(data.get('samples') or 0)
        if samples < 20:
            continue
        rate=float(data.get('timeout_reprice_exit_rate_pct') or 0)
        timeout_rate=float(data.get('timeout_rate_pct') or 0)
        if rate >= 12 or timeout_rate >= 30:
            offenders.append({'logic':logic,'samples':samples,'timeout_rate_pct':timeout_rate,'timeout_reprice_exit_rate_pct':rate,'quality_score':data.get('quality_score'),'quality_flags':(data.get('quality_flags') or [])[:6]})
    if not offenders:
        return None
    offenders=sorted(offenders, key=lambda x:(x['timeout_reprice_exit_rate_pct'], x['timeout_rate_pct'], x['samples']), reverse=True)
    retest=load_json('/tmp/stop_timeout_quarantine_retest_latest.json')
    retest_summary=retest.get('summary') or {}
    retest_fresh=bool(
        audit.get('run_at')
        and str(retest.get('run_at') or '') >= str(audit.get('run_at') or '')
        and retest.get('real_trading') is False
    )
    passed_retest=retest_summary.get('best_verdict') == 'candidate_for_out_of_sample_validation'
    tested_no_change=retest_fresh and not passed_retest
    return {
        'area':'timeout_reprice_policy',
        'severity':'watch' if tested_no_change else 'action',
        'recommendation':'Strategies with frequent target/stop non-events should feed fund repricing checkpoints instead of waiting for the full fixed horizon.',
        'class':'observe' if tested_no_change else 'patch_proposal',
        'action':'timeout_reprice_retest_no_policy_change' if tested_no_change else 'fund_timeout_reprice_controls',
        'finding_key':'timeout_reprice_policy|' + '|'.join(x['logic'] for x in offenders[:5]),
        'recent_repeat_count':len(offenders),
        'offenders':offenders[:8],
        'retest_evidence':retest_summary,
        'reason':'Fresh paper-only checkpoint/quarantine retest did not improve EV/tail enough, so current stop/exit policy remains unchanged and promotion stays blocked.' if tested_no_change else 'recommendation_auditor timeout_reprice_profile shows repeated reduce/exit decisions for unresolved target/stop positions',
    }



def build_action_queue(patch_proposals, lifecycle_gates):
    items=[]
    gate_names=[g.get('gate') for g in lifecycle_gates or [] if g.get('gate')]
    priority_by_area={
        'regime_style_feedback': 98,
        'validation_throughput': 95,
        'kr_recommendation_audit_repair': 90,
        'fund_org_loop': 82,
        'fund_post_mortem_patterns': 78,
        'timeout_reprice_policy': 72,
    }
    for idx, proposal in enumerate(patch_proposals or [], start=1):
        area=proposal.get('area') or 'unknown'
        autonomy=proposal.get('autonomy') or {}
        auto_eligible=autonomy.get('decision') == 'auto_eligible'
        items.append({
            'id': f"improvement_{area}_{idx}",
            'area': area,
            'title': proposal.get('title'),
            'status': 'auto_eligible' if auto_eligible else 'proposal_ready',
            'priority': priority_by_area.get(area, 60),
            'risk': proposal.get('risk'),
            'owner_hint': 'codex_system_review' if auto_eligible else 'paper_research_org',
            'blocked_by': [] if auto_eligible else (gate_names if area in ('fund_org_loop','validation_throughput') else []),
            'next_action': proposal.get('proposal'),
            'files': proposal.get('files') or [],
            'autonomy': autonomy,
            'evidence': proposal.get('evidence') or {},
        })
    return sorted(items, key=lambda x: x.get('priority') or 0, reverse=True)

def run(cmd, timeout=120):
    try:
        cp=subprocess.run(cmd, cwd=str(ROOT), text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout)
        return {'cmd':cmd,'returncode':cp.returncode,'stdout_tail':cp.stdout[-1200:],'stderr_tail':cp.stderr[-1200:]}
    except Exception as e:
        return {'cmd':cmd,'returncode':-1,'error':str(e)}


def auto_apply_classification(c):
    if c.get('action') == 'run_disclosure_impact_for_symbols':
        results=[]
        for sym in (c.get('symbols') or [])[:12]:
            results.append(run(['tools/agents/disclosure_impact_agent.py','--symbol',sym,'--limit','20','--output',f'/tmp/disclosure_impact_{sym.replace(".","_")}_latest.json'], timeout=90))
        return {'action':c.get('action'),'symbols':(c.get('symbols') or [])[:12],'results':results,'rollback':'delete rows from disclosure_impact_assessments for affected rcept_no if needed'}
    return None


def build_patch_proposal(c):
    if c.get('action') == 'wire_regime_style_feedback_loop':
        return {'area':c['area'],'title':'Wire regime/style outcome feedback into recommendation learning','risk':'medium','proposal':'Persist market_regime_label, fund_style, strategy_family, and alpha_score_components on recommendation rows; make strategy_context_outcome_ledger aggregate fund style × regime × family outcomes; feed confirmed multipliers back to fund consensus/router as proposal-only weights. Keep trade eligibility unchanged until outcome evidence confirms EV/p10 improvement.','files':['tools/agents/recommendation_agent.py','tools/agents/strategy_context_outcome_ledger_agent.py','tools/agents/org_evaluator_agent.py','tools/agents/org_improvement_guardian_agent.py'],'evidence':c.get('metric') or c.get('evidence') or {}}
    if c.get('action') == 'kr_audit_cohort_repair_plan':
        return {'area':c['area'],'title':'Route KR recommendation audit failures by cohort','risk':'low','proposal':'Use the KR audit repair report to quarantine weak logic-symbol/context pairs, retest timeout_reprice reduce_or_exit exits and time-stops, and prioritize validation for positive but low-sample cohorts. This is a routing/quarantine/experiment proposal only; keep promotion and trade eligibility blocked until audit confidence, excess EV, tail risk, and period-stability gates pass.','files':['tools/agents/kr_recommendation_audit_repair_agent.py','tools/agents/org_improvement_guardian_agent.py','tools/agents/research_pipeline_agent.py'],'evidence':{'summary':c.get('summary'),'proposed_actions':c.get('proposed_actions'),'recent_repeat_count':c.get('recent_repeat_count')}}
    if c.get('action') == 'fund_timeout_reprice_controls':
        return {'area':c['area'],'title':'Reprice unresolved fund positions before fixed horizon timeout','risk':'medium','proposal':'Treat target/stop non-events as a fund repricing problem: add 10/20-day checkpoints that reduce or exit positions when progress-to-target, excess return, or drawdown no longer justifies waiting. Feed high timeout-reprice rates into strategy/fund allocation caps and validation priority; do not relax buy thresholds.','files':['tools/agents/recommendation_auditor.py','tools/agents/fund_risk_guardian_agent.py','tools/agents/fund_performance_evaluator_agent.py','tools/agents/research_pipeline_agent.py'],'evidence':{'offenders':c.get('offenders'),'recent_repeat_count':c.get('recent_repeat_count')}}
    if c.get('action') == 'fund_post_mortem_pattern_controls':
        return {'area':c['area'],'title':'Add controls for repeated fund post-mortem patterns','risk':'medium','proposal':'Use repeated fund retirement patterns to inform conservative/risk committee sizing, prioritize validation of trapped winners and high-paper-event clones, and tune retirement/grace windows. Keep buy thresholds strict; do not make this a trade-eligibility relaxation.','files':['tools/agents/fund_risk_guardian_agent.py','tools/agents/fund_performance_evaluator_agent.py','tools/agents/research_pipeline_agent.py'],'evidence':{'dominant_pattern':c.get('dominant_pattern'),'repeated_patterns':c.get('repeated_patterns'),'post_mortem_count':c.get('post_mortem_count'),'recent_repeat_count':c.get('recent_repeat_count')}}
    if c.get('action') == 'fix_integrity_false_warning':
        return {'area':c['area'],'title':'Fix stale monitor.js cache integrity warning','risk':'low','proposal':'Change paper_trader_integrity_agent to validate that monitor.html references an existing monitor.js cache version, not a hard-coded old patch token.','files':['tools/agents/paper_trader_integrity_agent.py']}
    if c.get('action') == 'aggregate_critic_bottlenecks':
        return {'area':c['area'],'title':'Aggregate Recommendation Critic bottlenecks','risk':'medium','proposal':'Add critic issue aggregation by issue text/code to recommendation_funnel/org_evaluator and promote the top repeated blocker to next_actions.','files':['tools/agents/recommendation_funnel_agent.py','tools/agents/org_evaluator_agent.py']}
    if c.get('action') == 'route_fund_style_context_outcome_observations':
        return {'area':c['area'],'title':'Route fund/style/context outcome observations','risk':'low','proposal':'Keep recommendation authority fund-first, but route batch/replay capacity toward observed outcomes for current fund consensus symbols, fund styles, market regimes, and explanatory strategy families. Treat symbol rows as observations for the fund/style/context ledger, not as recommendation approval evidence.','files':['tools/agents/research_pipeline_agent.py','tools/agents/current_recommendation_validation_worker.py','tools/agents/recommendation_auditor.py','tools/agents/recommendation_agent.py'],'evidence':{'dominant_critic_issue':c.get('dominant_critic_issue'),'critic_high':c.get('critic_high'),'final_recommendations':c.get('final_recommendations'),'recent_repeat_count':c.get('recent_repeat_count')}}
    if c.get('action') == 'repair_fund_recommendation_overlay':
        return {'area':c['area'],'title':'Repair Fund Recommendation Overlay','risk':'low','proposal':'Keep the recommendation surface fund-first: ensure fund_recommendation_consensus/fund_symbol_consensus evidence is present in recommendation validation_basis and visible in the recommendation/fund UI, while strategy-first fallback remains prohibited when fund seeds are absent.','files':['tools/agents/recommendation_agent.py','static/monitor.js'],'evidence':{'recent_repeat_count':c.get('recent_repeat_count')}}
    if c.get('action') == 'build_point_in_time_fund_universe_provenance':
        return {'area':c['area'],'title':'Build dated point-in-time fund universe provenance','risk':'medium','proposal':'Persist dated universe membership snapshots with source/as-of provenance, consume only snapshots available at each replay date, and rerun price/admission replay. Keep source-integrity, champion, recommendation, and trade gates unchanged.','files':['tools/agents/common_universe_agent.py','tools/agents/paper_fund_price_replay_agent.py','tools/agents/fund_admission_replay_agent.py'],'evidence':{'fund_count':c.get('fund_count'),'blocked_source_integrity_count':c.get('blocked_source_integrity_count'),'point_in_time_integrity_passed':c.get('point_in_time_integrity_passed'),'recent_repeat_count':c.get('recent_repeat_count')}}
    if c.get('action') == 'add_target_return_adjustment_evaluator':
        return {'area':c['area'],'title':'Add Target Return Adjustment Evaluator','risk':'medium','proposal':'Add/keep a proposal-only meta evaluator that compares target-return parameter arms and recommends candidate adjustments only after enough paper outcome samples.','files':['tools/agents/target_return_adjustment_evaluator_agent.py','tools/agents/research_pipeline_agent.py','tools/agents/org_evaluator_agent.py'],'evidence':{'adjustment_pct_points':c.get('adjustment_pct_points'),'recent_repeat_count':c.get('recent_repeat_count')}}
    if c.get('action') == 'downgrade_constant_gate_to_aggregate_signal':
        return {'area':c['area'],'title':'Downgrade constant gate to aggregate signal','risk':'medium','proposal':'When a risk/critic gate assigns the same decision to >=95% of candidates, stop treating that decision as an item-level blocker/warning. Preserve it as an aggregate bottleneck, and use validation_priority/chase_risk/bucket fields for item-level differentiation.','files':['tools/agents/recommendation_agent.py','tools/agents/org_evaluator_agent.py'],'evidence':{'gate':c.get('gate'),'dominant_ratio':c.get('dominant_ratio'),'total':c.get('total'),'recent_repeat_count':c.get('recent_repeat_count')}}
    if c.get('action') in ('prioritize_validation_capacity_over_new_generation', 'prioritize_validation_capacity_over_low_novelty_generation'):
        return {'area':c['area'],'title':'Prioritize validation capacity without blocking generation','risk':'low','proposal':'While validation coverage remains below 25% for repeated runs, keep fresh strategy generation allowed, reduce only low-novelty/repeated generation pressure, and allocate the batch budget to under-tested/current recommendation validation.','files':['tools/agents/research_pipeline_agent.py','configs/research_pipeline.yaml'],'evidence':{'coverage_pct':c.get('coverage_pct'),'recent_repeat_count':c.get('recent_repeat_count')}}
    if c.get('action') == 'tighten_research_repeat_suppression':
        return {'area':c['area'],'title':'Tighten autonomous research repeat suppression','risk':'low','proposal':'When ledger repeats exceed deduped repeats but suppressed_repeat_count stays zero, make the hypothesis/planner/runner loop skip near-duplicate experiments or require a measurable delta before rerunning similar plans.','files':['tools/agents/research_hypothesis_agent.py','tools/agents/research_experiment_ledger_agent.py','tools/agents/experiment_planner_agent.py','tools/agents/experiment_runner_agent.py'],'evidence':{'ledger_repeat_count':c.get('ledger_repeat_count'),'ledger_deduped_repeat_count':c.get('ledger_deduped_repeat_count'),'recent_repeat_count':c.get('recent_repeat_count')}}
    if c.get('action') == 'surface_stalled_lifecycle_next_action':
        gates=c.get('blocking_gates') or []
        gate_names=[g.get('gate') for g in gates if g.get('gate')]
        return {'area':c['area'],'title':'Surface stalled lifecycle as an actionable bottleneck','risk':'low','proposal':'If lifecycle state remains unchanged for many cycles, show the concrete blocking gates (validation coverage, audit quality, committee zero approval, or no qualified active promotions) in guardian next_actions/dashboard instead of reporting stability only.','files':['tools/agents/org_improvement_guardian_agent.py','static/monitor.js'],'evidence':{'completed':c.get('completed'),'recent_repeat_count':c.get('recent_repeat_count'),'primary_blocking_gate':c.get('primary_blocking_gate'),'blocking_gates':gates,'blocking_gate_names':gate_names}}
    if c.get('action') == 'committee_bottleneck_feedback_loop':
        return {'area':c['area'],'title':'Feed committee bottlenecks back into validation tasks','risk':'low','proposal':'When committee support/approvals stay at zero, aggregate the top reject reasons and create validation priorities for missing evidence instead of merely observing committee output. Do not weaken approval criteria.','files':['tools/agents/investment_committee_agent.py','tools/agents/org_evaluator_agent.py','tools/agents/current_recommendation_validation_worker.py','tools/agents/recommendation_auditor.py'],'evidence':{'item_count':c.get('item_count'),'support_count':c.get('support_count'),'approved_count':c.get('approved_count'),'trade_eligible_count':c.get('trade_eligible_count'),'recent_repeat_count':c.get('recent_repeat_count')}}
    if c.get('action') == 'target_return_arm_sample_backlog':
        return {'area':c['area'],'title':'Expose target-return arm sample backlog','risk':'low','proposal':'Keep target-return adjustment gated, but surface per-arm sample counts and next required outcomes when one adjustment is applied to all recommendations for repeated cycles.','files':['tools/agents/target_return_adjustment_evaluator_agent.py','tools/agents/org_evaluator_agent.py','static/monitor.js'],'evidence':{'adjustment_pct_points':c.get('adjustment_pct_points'),'applied_count':c.get('applied_count'),'total':c.get('total'),'recent_repeat_count':c.get('recent_repeat_count')}}
    return {'area':c.get('area'),'title':'Manual improvement proposal','risk':'medium','proposal':c.get('recommendation'),'files':[]}

def ensure_executable(path: Path):
    before=None; after=None; changed=False
    if path.exists():
        before=oct(path.stat().st_mode & 0o777)
        mode=path.stat().st_mode
        desired=mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH
        if desired != mode:
            path.chmod(desired); changed=True
        after=oct(path.stat().st_mode & 0o777)
    return {'path':str(path),'exists':path.exists(),'before_mode':before,'after_mode':after,'changed':changed,'rollback':f'chmod {before} {path}' if before else None}


def append_history(packet):
    rows=[]
    if HISTORY.exists():
        try: rows=json.loads(HISTORY.read_text(encoding='utf-8'))
        except Exception: rows=[]
    rows.append(packet)
    HISTORY.write_text(json.dumps(rows[-300:],ensure_ascii=False,indent=2),encoding='utf-8')


def main():
    org=load_json('/tmp/research_org_evaluation_latest.json')
    pipeline=load_json('/tmp/research_pipeline_latest.json')
    committee=load_json('/tmp/investment_committee_latest.json')
    evidence_judge=load_json('/tmp/research_evidence_judge_latest.json')
    findings=org.get('findings') or []
    classifications=[classify_finding(f) for f in findings]
    fund_core = fund_core_continuity_classification()
    if fund_core:
        classifications.append(fund_core)
    fund_pm_classification=fund_post_mortem_classification()
    if fund_pm_classification:
        classifications.append(fund_pm_classification)
    timeout_reprice=timeout_reprice_classification()
    if timeout_reprice:
        classifications.append(timeout_reprice)
    kr_audit_repair=kr_audit_repair_classification()
    if kr_audit_repair:
        classifications.append(kr_audit_repair)
    classifications=enrich_autonomy_classifications(classifications)
    auto_checks=[]
    # Low-risk self-healing: executable bit for scheduled cron wrapper. This is reversible and required for scheduled operation.
    for path in SAFE_FILE_EXECUTABLES:
        auto_checks.append(ensure_executable(path))
    auto_actions=[]
    for c in classifications:
        if c.get('class') == 'auto_apply_low_risk':
            res=auto_apply_classification(c)
            if res: auto_actions.append(res)
    applied=[x for x in auto_checks if x.get('changed')] + auto_actions
    approval_required=[x for x in classifications if x['class']=='approval_required']
    lifecycle_gates=lifecycle_blocking_gates(org,pipeline,committee)
    ledger=merge_improvement_ledger(classifications,evidence_judge.get('judgments') or [],datetime.now(timezone.utc).isoformat())
    suppressed_source_keys=closed_duplicate_source_keys(ledger)
    patch_proposals=[]
    for classification in classifications:
        if classification.get('class') != 'patch_proposal' or classification.get('finding_key') in suppressed_source_keys:
            continue
        proposal=build_patch_proposal(classification)
        if proposal:
            proposal['autonomy']=classification.get('autonomy') or {}
            proposal['source_finding_key']=classification.get('finding_key')
            patch_proposals.append(proposal)
    action_queue=build_action_queue(patch_proposals, lifecycle_gates)
    by_id={item.get('id'):item for item in action_queue if item.get('id')}
    for item in ledger_action_queue(ledger):
        by_id[item.get('id')]=item
    action_queue=sorted(by_id.values(),key=lambda item:item.get('priority') or 0,reverse=True)
    # Always replace the snapshot so a resolved proposal cannot survive as a
    # stale "pending" item after the canonical action queue becomes empty.
    PROPOSALS.write_text(json.dumps({'run_at':datetime.now(timezone.utc).isoformat(),'items':patch_proposals,'action_queue':action_queue},ensure_ascii=False,indent=2),encoding='utf-8')
    Path('/tmp/org_improvement_action_queue_latest.json').write_text(json.dumps({'run_at':datetime.now(timezone.utc).isoformat(),'mode':'org_improvement_action_queue','real_trading':False,'items':action_queue,'summary':{'item_count':len(action_queue),'top_areas':[x.get('area') for x in action_queue[:5]],'auto_eligible_count':sum(1 for x in action_queue if (x.get('autonomy') or {}).get('decision') == 'auto_eligible'),'internal_review_count':sum(1 for x in action_queue if x.get('status') in {'review_due','proposed','auto_eligible'}),'awaiting_user_approval_count':sum(1 for x in action_queue if x.get('status') == 'approval_required'),'policy':'Scheduled Codex owns auto_eligible local reversible work; only critical/ambiguous approval_required waits for the user; no trade/promotion/threshold mutation'}},ensure_ascii=False,indent=2),encoding='utf-8')
    packet={
        'run_at':datetime.now(timezone.utc).isoformat(),
        'mode':'org_improvement_guardian',
        'real_trading':False,
        'policy':{
            'auto_apply_scope':'bounded data repair by Guardian plus policy-classified local reversible implementation by scheduled Codex',
            'approval_required':'money/orders, credentials/private finance, canonical recommendation/risk authority, database/destructive work, schedules, external writes, mission/guardrails, autonomy controller, production deployment, topology, missing rollback, or ambiguous scope',
            'unknown_scope':'approval_required',
            'rollback_recorded':True,
        },
        'inputs':{
            'org_verdict':org.get('verdict'),
            'org_health_score':org.get('health_score'),
            'pipeline_status':pipeline.get('status'),
            'committee_summary':committee.get('summary'),
            'evidence_judge_run_at':evidence_judge.get('run_at'),
            'evidence_judgment_count':len(evidence_judge.get('judgments') or []),
        },
        'classified_findings':classifications,
        'auto_checks':auto_checks,
        'auto_applied':applied,
        'patch_proposals':patch_proposals,
        'action_queue':action_queue,
        'approval_required':approval_required,
        'pending_approval_items': [{ 'id': row.get('id'), 'state': 'approval_required'} for row in ledger.get('items', []) if row.get('state') == 'approval_required'],
        'lifecycle_bottlenecks':lifecycle_gates,
        'summary':{
            'finding_count':len(findings),
            'auto_applied_count':len(applied),
            'patch_proposal_count':len(patch_proposals),
            'auto_eligible_count':sum(1 for x in action_queue if (x.get('autonomy') or {}).get('decision') == 'auto_eligible'),
            'action_queue_count':len(action_queue),
            'approval_required_count':len(approval_required),
            'observe_count':sum(1 for x in classifications if x['class']=='observe'),
            'manual_review_count':sum(1 for x in classifications if x['class']=='manual_review'),
            'ledger_state_counts':(ledger.get('summary') or {}).get('state_counts') or {},
            'ledger_review_due_count':(ledger.get('summary') or {}).get('review_due_count') or 0,
            'internal_review_count':(ledger.get('summary') or {}).get('internal_review_count') or 0,
            'awaiting_user_approval_count':(ledger.get('summary') or {}).get('awaiting_user_approval_count') or 0,
        }
    }
    warnings=[f"approval_required:{x['area']}" for x in approval_required]
    next_actions=[]
    if lifecycle_gates:
        next_actions.append('Lifecycle bottleneck gates: ' + ', '.join(g.get('gate') for g in lifecycle_gates[:4] if g.get('gate')))
    if (ledger.get('summary') or {}).get('review_due_count'):
        next_actions.append(f"Review {(ledger.get('summary') or {}).get('review_due_count')} expired/manual/no-op improvement items in the persistent ledger.")
    if any((x.get('autonomy') or {}).get('decision') == 'auto_eligible' for x in action_queue): next_actions.append('Scheduled Codex should implement auto_eligible queue items without another owner prompt, then attach frozen-evaluator and later-observation receipts.')
    if approval_required: next_actions.append('Review approval_required items before structural changes.')
    attach_contract(packet,'org_improvement_guardian',status='ok',outputs={'auto_applied_count':len(applied),'patch_proposal_count':len(patch_proposals),'action_queue_count':len(action_queue),'approval_required_count':len(approval_required)},metrics=packet['summary'],warnings=warnings,next_actions=next_actions)
    from tools.agents.lib.pipeline_state import approval_counts
    packet["summary"].update(approval_counts(packet))
    write_json_and_static(OUT, packet)
    append_history(packet)
    print(json.dumps(packet,ensure_ascii=False,indent=2))

if __name__=='__main__': main()
