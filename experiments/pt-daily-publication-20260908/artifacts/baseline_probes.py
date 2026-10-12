"""Observe phase 2 gaps on the preserved, hash-verified original engine."""
import copy
import hashlib
import json
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch
BASE=Path(__file__).resolve().parent.parent
ROOT=BASE/'artifacts/baseline'
sys.path[:0]=[str(ROOT),str(ROOT/'tests')]
from tools.agents.lib import investment_evidence as e
from test_investment_evidence import sample_inputs,AT
cases=json.loads((BASE/'references/ACCEPTANCE_CASES.json').read_text())['cases']
with tempfile.TemporaryDirectory() as tmp:
    db=Path(tmp)/'baseline.sqlite3'
    inputs=sample_inputs()
    first=e.run(db,lambda:inputs,AT)
    second=e.run(db,lambda:inputs,AT)
    old=e.read_view(db,at=AT)
    inputs['recommendations']['status']='failed'
    inputs['gainers']['items'][0]['volume']=9
    partial=e.run(db,lambda:inputs,AT)
    view=e.read_view(db,at=AT)
    inputs=sample_inputs()
    inputs['gainers']['items'][0]['volume']=8
    build=e.build
    def fail(*args):
        build(*args)
        raise RuntimeError('synthetic after-details fault')
    with patch.object(e,'build',side_effect=fail):
        failed=e.run(db,lambda:inputs,AT)
    retained=e.read_view(db,at=AT)['snapshot']['id']==first['snapshot_id']
    pipeline=(ROOT/'tools/agents/research_pipeline_agent.py').read_text()
    observations=[]
    for index,case in enumerate(cases,1):
        raw=case.get('input') or (case.get('input_variants') or [{}])[0]
        value=raw.get('provider_value') or raw.get('published_at') or raw.get('source_date')
        entry={'id':case['id'],'probe':'original public API and inspected source; not a backported phase 2 implementation'}
        if index<=10:
            entry.update(observed=e.freshness(value,raw.get('as_of') or AT),
                         typed_contract_available=False,calendar_argument_available=False,
                         limitation='Original freshness accepts only as_of/at, uses Korean local date, and cannot evaluate the supplied calendar or material kind.')
        elif index==11:
            entry.update(observed={'source_revision':old['snapshot']['sources'][0]['revision'],
                                   'modified_at_preserved':'modified_at' in old['snapshot']['sources'][0]},
                         limitation='Existing revision history exists; provider modification/hash/supersedes fields are not projected.')
        elif index in (12,13,14):
            entry.update(observed={'first_state':first['state'],'repeat_state':second['state'],'repeat_model_calls':second['metrics']['model_calls'],
                                   'snapshots_after_repeat':len(old['history']),'calendar_contract_version_supported':False},
                         limitation='Reuse exists. Calendar/contract-aware current validity is absent; next local date uses the old freshness algorithm.')
        elif index in (15,16,17):
            entry.update(observed={'in_pipeline_evidence_commit':'publish_daily_core' in pipeline,
                                   'historical_stage_present':"add('paper_fund_historical_replay'" in pipeline,
                                   'context_stage_present':"add('recommendation_market_context'" in pipeline},
                         limitation='No core evidence publication boundary inside baseline pipeline. Actual consumers must still block relocation.')
        elif index in (18,19,20):
            entry.update(observed={'failed_recommendation_input_state':partial['state'],'whole_snapshot_retained':view['snapshot']['id']==first['snapshot_id'],
                                   'scope_publications_available':'scope_publications' in view},
                         limitation='Whole last-complete fallback exists, but category-specific current zero/new valid scope publication is absent.')
        elif index in (21,22):
            entry.update(observed={'after_details_fault_state':failed['state'],'prior_complete_retained':retained,
                                   'writer_lock_before_loader':pipeline is not None and "conn.execute('BEGIN IMMEDIATE')" in (ROOT/'tools/agents/lib/investment_evidence.py').read_text()},
                         limitation='Original transaction is atomic. Phase 2 scope pointer/older timestamp rejection not implemented.')
        elif index==23:
            entry.update(observed={'regression_log':'artifacts/baseline-tests.log','tests':111,'failures':1,'known_failure':'test_trade_gate_never_promotes_committee_support'},
                         limitation='Exact supplied preexisting failure retained; no lowering of assertions.')
        else:
            entry.update(observed={'measurement':'artifacts/resource-comparison.json','production_observed':False},
                         limitation='Synthetic measurements are distinct from operator production observation.')
        observations.append(entry)
    (BASE/'artifacts/baseline-acceptance-probes.json').write_text(json.dumps({'baseline':str(ROOT.relative_to(BASE)),
        'source_manifest':'SOURCE_BASELINE.json','cases':observations},indent=2,ensure_ascii=False))
