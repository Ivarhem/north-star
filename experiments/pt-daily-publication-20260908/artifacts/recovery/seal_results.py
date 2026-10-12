"""Validate recorded checks and release bytes; no test expectations are relaxed."""
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path
WORK=Path(__file__).resolve().parents[2]
OUT=Path(__file__).parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text())
def test_count(name,count):
    text=(OUT/name).read_text()
    assert f'Ran {count} tests' in text and text.rstrip().endswith('OK'),name
    return {'path':'artifacts/recovery/'+name,'passed':count,'failed':0,'sha256':sha(OUT/name)}
python=test_count('final-targeted-tests.log',109)
postflight=test_count('postflight-tests.log',58)
node=(OUT/'node-tests.log').read_text()
assert 'pass 44' in node and 'fail 0' in node
assert (OUT/'ui-contract.log').read_text().strip()=='OK: monitor UI contract'
known='test_trade_gate_never_promotes_committee_support'
for name in ['baseline-111.log','candidate-111.log']:
    value=(OUT/name).read_text()
    assert 'Ran 111 tests' in value and 'FAILED (failures=1)' in value
    assert re.findall(r'^FAIL:.*\((test_[^\)]+)\)',value,re.M)==[known]
cases=read(WORK/'references/ACCEPTANCE_CASES.json')['cases']
assert len(cases)==24
latest=(OUT/'postflight-tests.log').read_text()
for case in cases:
    assert re.search(r'^test_'+re.escape(case['id'])+r' \(.*\) \.\.\. ok$',latest,re.M),case['id']
manifest=read(WORK/'RECOVERY_CHANGED_FILES.json')
assert all(sha(WORK/'paper-trader'/p)==h for p,h in manifest['source_manifest'].items())
assert sha(WORK/'artifacts/recovery.patch')==manifest['patch']['sha256']
render=read(OUT/'producer-render-results.json')
assert all(row['status']=='passed' for row in render['scopes']) and len(render['scopes'])==3
resources=read(OUT/'context-resource-comparison.json')
assert resources['before']['items_sha256']==resources['after']['items_sha256']
result={'schema':'paper_trader.recovery_validation.v1','sealed_at':datetime.now(timezone.utc).isoformat(),
        'local_status':'passed','implementation_scope':'F01-F06 and bounded publication input recovery',
        'python':python,'last_change_retest':postflight,'unique_python_tests':110,
        'overlap_note':'The final 58 retests overlap the prior 109; one new postflight test gives 110 unique tests.',
        'node':{'passed':44,'failed':0,'path':'artifacts/recovery/node-tests.log','sha256':sha(OUT/'node-tests.log')},
        'http_api_auth_assets':'passed within Python checks; in-process synthetic TestClient',
        'ui_contract':'passed',
        'acceptance_cases':[{'id':c['id'],'status':'passed','evidence':'artifacts/recovery/postflight-tests.log'} for c in cases],
        'baseline_111':{'baseline_passed':110,'candidate_passed':110,'baseline_failed':1,'candidate_failed':1,
                        'exact_preexisting_failure':known,'expectations_changed':False,
                        'note':'Compared before final bounded postflight edit; affected publication/lifecycle functions retested in final 58.'},
        'producer_file_reread_publication_ui':{'status':'passed','scopes':render['scopes'],
              'evidence':['artifacts/recovery/producer-publication-receipts.json','artifacts/recovery/producer-render-results.json'],
              'limitation':'Synthetic recommendation calculation and intercepted recommendation DB adapter; actual file serialization and evidence SQLite/publication/renderer.'},
        'package':read(OUT/'package-verification.json'),
        'source_manifest_sha256':sha(WORK/'RECOVERY_CHANGED_FILES.json'),
        'resources':'artifacts/recovery/context-resource-comparison.json',
        'environment':{'python':resources['environment'],'node':'24.15.0','python_312':'grammar passed; runtime not run'},
        'unfinished_operation':{'independent_qa':'pending_operator','browser':'pending_operator_existing_sandbox_restriction_no_attempt_or_bypass',
                              'deployment':'not_performed_for_recovery','natural_execution':'not_observed_for_recovery','financial_success':'not_claimed'},
        'remaining_input_limits':['No verified production trading-session calendar/provider age contract in current policy.',
                                  'Prediction writer three redacted paths remain unattributed; guard retained.',
                                  'Context query reduction proven offline; production timeout resolution unverified.'],
        'earlier_local_failures':['Initial synthetic SQL fixture placeholder error corrected.',
                                  'Final cache seal initially failed HTML token checks; corrected and retested, pre-seal logs retained.']}
(OUT/'validation-results.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
print('PASS: recorded validations, 24 unchanged cases and candidate source/patch hashes sealed')
