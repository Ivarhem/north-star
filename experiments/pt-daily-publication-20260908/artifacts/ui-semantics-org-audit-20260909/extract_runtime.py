"""Select only operational aggregates from the supplied, sanitized audit sample."""
import hashlib
import json
from collections import Counter
from pathlib import Path

E = Path('/Users/ivarhem/backups/polestar-pt-daily-publication-20260908/ui-semantics-org-audit')
c = json.loads((E/'compact-evidence.json').read_text())
r = json.loads((E/'runtime-operational-sanitized.json').read_text())
a = {x['key']: x['selected'] for x in r['artifacts']}
p = a['research_pipeline_latest']
steps = p['steps']['items']
core = next(s for s in steps if s['agent'] == 'core_daily_publication')
task = a['agent_task_state_latest']
interesting = {'recommendation_market_context','recommendation_agent','recommendation_agent_after_disclosure','paper_trader_integrity','shadow_recommendations','market_issue_narrative','prediction_market_signal','discovery_validation','paper_fund_historical_replay'}
result = {
 'evidence_at':c['at'], 'sanitized_at':r['at'], 'deployment_at':c['last_deployment'],
 'input_sha256':{f:hashlib.sha256((E/f).read_bytes()).hexdigest() for f in ['compact-evidence.json','initial-runtime.json','runtime-operational-sanitized.json']},
 'limits':['8000 latest run rows, capped; 99 observed names, not complete registration or scheduling inventory','Redacted/missing fields are not evidence of production null','No production API, DB, browser, SSH or account access in this audit'],
 'sample':c['run_sample'], 'observed_names':len(c['agents']),
 'last48h_runs':sum(x['sample_48h_runs'] for x in c['agents']),
 'latest_status_counts':dict(Counter(x['latest']['status'] for x in c['agents'])),
 'unfinished_in_sample':sum(x['unfinished_in_sample'] for x in c['agents']),
 'active_batches':c['active_batches'], 'source_drift':c['source_drift'], 'health':c['health'],
 'pipeline':{k:p.get(k) for k in ['pipeline_run_id','started_at','run_at','status','recommendation_count','recommendation_trade_eligible_count','optional_watch_count','required_failure_count','runtime_writer_summary']},
 'core_publication':core,
 'selected_steps':[{k:s.get(k) for k in ['agent','status','returncode','started_at','ended_at','contract_statuses','warnings','artifact_lineage','runtime_writer_audit']} for s in steps if s['agent'] in interesting],
 'integrity':{k:a['paper_trader_integrity_latest'][k] for k in ['run_at','status','summary','problems']},
 'governance':{k:a['governance_suborg_summary_latest'][k] for k in ['run_at','status','summary']},
 'guardian_summary':a['org_improvement_guardian_latest']['summary'],
 'ledger_summary':a['org_improvement_ledger_latest']['summary'],
 'task_snapshot':{k:task[k] for k in ['run_at','task_count','by_status','active_tasks','contract']},
 'agents':c['agents'],
 'research_progress':{k:a['research_org_orchestrator_latest']['autonomous_research'][k] for k in ['hypothesis_count','plan_count','judgment_count','ledger_new_entries','ledger_repeat_count','ledger_deduped_repeat_count','ledger_delta_count','judgments']},
}
print(json.dumps(result,ensure_ascii=False,indent=2))
