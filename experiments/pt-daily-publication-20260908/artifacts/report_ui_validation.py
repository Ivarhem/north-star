"""Record actual local evidence and explicitly unperformed browser/operating checks."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import re
import sys

BASE=Path(__file__).resolve().parent.parent
ROOT=BASE/'paper-trader'
sha=lambda path:hashlib.sha256(path.read_bytes()).hexdigest()
read=lambda name:json.loads((BASE/name).read_text())
now=datetime.now(timezone.utc).isoformat()
fixture=read('artifacts/ui-fixture/manifest.json')
baseline=read('references/UI_BASELINE.json')['files']
original=read('SOURCE_BASELINE.json')['files']
ui=read('UI_CHANGED_FILES.json')
cumulative=read('CHANGED_FILES.json')
for manifest in (ui,cumulative):
    for row in manifest['application_files']:assert sha(ROOT/row['path'])==row['implemented_sha256'],row['path']
    for row in manifest['unchanged_baseline_files']:assert sha(ROOT/row['path'])==row['sha256'],row['path']
protected={name:value for name,value in baseline.items() if name.startswith(('app/','tools/','configs/'))}
assert all(sha(ROOT/name)==value for name,value in protected.items())
before_html=(BASE/'artifacts/phase2-checkpoint/paper-trader/static/monitor.html').read_text()
after_html=(ROOT/'static/monitor.html').read_text()
ids=lambda s:set(re.findall(r'\bid="([^"]+)"',s))
assert ids(before_html)<=ids(after_html)
assert (ROOT/'static/monitor-mobile-live.html').read_text()==after_html
node=(BASE/'artifacts/ui-node.log').read_text()
assert 'ℹ fail 0' in node
node_count=int(re.search(r'ℹ tests (\d+)',node)[1])
for name,count in [('ui-http-loading.log',14),('ui-assets-http.log',10)]:
    content=(BASE/'artifacts'/name).read_text();assert f'Ran {count} tests' in content and content.rstrip().endswith('OK'),name
review_http=(BASE/'artifacts/ui-review-http.log').read_text()
assert 'Ran 16 tests' in review_http and review_http.rstrip().endswith('OK')
assert 'OK: monitor UI contract' in (BASE/'artifacts/ui-static-contract.log').read_text()
for name in ('ui-baseline-regressions.log','ui-candidate-regressions.log'):
    content=(BASE/'artifacts'/name).read_text()
    assert 'Ran 111 tests' in content and 'FAILED (failures=1)' in content
    assert re.findall(r'^FAIL: (.+)$', content, re.M)==['unittest.case.FunctionTestCase (test_trade_gate_never_promotes_committee_support)']
assert read('artifacts/acceptance-results.json')['passed']==24
browser=read('artifacts/ui-browser-probe/browser-report.json')
assert browser['status']=='not_verified' and 'SIGTRAP' in browser['error']
operator=read('artifacts/ui-review-01/operator-browser-after/browser-report.json')
operator_before=read('artifacts/ui-review-01/operator-browser-before/browser-report.json')
assert len(operator['checks'])==28 and sum(c['status']=='fail' for c in operator['checks'])==13
assert operator_before['baseline'] and operator_before['fixture_manifest']['files']==operator['fixture_manifest']['files']
env={'python':sys.version,'node':'v24.15.0','platform':platform.platform(),
     'host':'Mac.ivarhem','account':'ivarhem','workspace':str(BASE)}
assets=['monitor.js','investment-evidence.js','monitor-navigation.js','style.css','investment-evidence.css','monitor-readability.css']
sizes=[]
for asset in assets:
    before=BASE/'artifacts/phase2-checkpoint/paper-trader/static'/asset
    after=ROOT/'static'/asset
    sizes.append({'path':'static/'+asset,'before_bytes':before.stat().st_size if before.exists() else 0,
                  'after_bytes':after.stat().st_size,'before_sha256':sha(before) if before.exists() else None,'after_sha256':sha(after)})
resources={'at':now,'environment':env,'measurement':'same-fixture source-byte comparison; browser timing unavailable',
    'fixture_files':fixture['files'],'assets':sizes,
    'total_asset_bytes_before':sum(r['before_bytes'] for r in sizes),'total_asset_bytes_after':sum(r['after_bytes'] for r in sizes),
    'browser_request_count_before':None,'browser_request_count_after':None,'navigation_latency_before_ms':None,'navigation_latency_after_ms':None,
    'browser_cpu_or_memory':None,'reason':'Chromium SIGTRAP before CDP session/render. No browser requests or performance samples collected.',
    'scope_switch_dom_test':{'scopes':3,'loaded_view_requests':1,'new_analysis_calls':0},
    'synthetic_fixture_model_calls':fixture['model_calls'],'external_calls':0,
    'database_storage_ui_change':None,'database_storage_basis':'Full browser journey unmeasured. UI adds no DB writer/schema changes; all app/tools/config hashes unchanged from phase2.',
    'production_performance':None,'phase2_comparison_preserved':'artifacts/resource-comparison.json'}
resources['operator_prior_candidate']={'report':'artifacts/ui-review-01/operator-browser-after/browser-report.json',
    'requests':operator['intercepted_requests'],'baseline_requests':operator_before['intercepted_requests'],
    'comparable_request_benchmark':False,'reason':'Baseline and candidate execute different assertions/scenarios; corrected candidate not rendered.',
    'fixture_files':operator['fixture_manifest']['files'],'screen_geometry':operator['diagnostics']}
(BASE/'artifacts/ui-resource-comparison.json').write_text(json.dumps(resources,ensure_ascii=False,indent=2)+'\n')
contracts=[
 ('UI-01','local_contract_verified_browser_pending','Four groups and three scopes route; CSS 2x2 at mobile. Visible 390px selection pending.'),
 ('UI-02','local_contract_verified_browser_pending','Rich original values deep equal; formulas and sources available in one structural disclosure. Actual click visibility pending.'),
 ('UI-03','browser_not_verified','390x844 long Korean/ticker/URL and numbers: operator harness prepared; no render obtained.'),
 ('UI-04','browser_not_verified','1440x900 hierarchy/line width/table comparison awaits browser.'),
 ('UI-05','browser_not_verified','320px and 200 percent equivalent CSS viewport harness; actual zoom/overlap unverified.'),
 ('UI-06','local_contract_verified_browser_pending','Named navigation buttons, aria-pressed, native details, focus restoration coded; trusted keyboard verification pending.'),
 ('UI-07','browser_not_verified','15-16px body/13px supporting styles and contrast pairs; computed actual background and sizes unmeasured.'),
 ('UI-08','local_contract_verified','Explicit usable empty scope gives normal zero; empty performance folds metrics; null price never zero.'),
 ('UI-09','local_contract_verified','Rejected API/static preserve prior input; settled partial load, error/retry, no unending loading; loading/HTTP regressions pass.'),
 ('UI-10','local_contract_verified','Current failure and original prior result remain separate; scope run identity and unknown next-run preserved.'),
 ('UI-11','local_contract_verified_browser_pending','Schema-valid producer creates 2 records in every scope, 2 sources, original times/formulas; related return preserves market/filter/scope.'),
 ('UI-12','local_contract_verified','Protected backend/config hashes unchanged, 24 acceptance, 111 baseline/candidate same known failure, auth/static/URLs preserved.'),
 ('UI-13','local_contract_verified_browser_pending','All 18 destinations reachable in executed navigation DOM contract; every baseline id retained; real interactions pending.'),
 ('UI-14','corrected_browser_pending_prior_evidence_recorded','Prior operator actual render: 15 pass/13 fail with screenshots preserved. Worker remains blocked; corrected candidate images and browser assertions await operator rerun.')]
result={'at':now,'authority':'owner_chatgpt_20260908_pt_ui_readability_priority','environment':env,
    'implementation_scope':'phase2 preserved + bounded UI priority only','ui_baseline_manifest_sha256':sha(BASE/'references/UI_BASELINE.json'),
    'fixture_manifest_sha256':sha(BASE/'artifacts/ui-fixture/manifest.json'),'fixture':fixture,
    'cases':[{'id':i,'status':s,'evidence':e,'candidate':'corrected candidate; previous operator results recorded separately'} for i,s,e in contracts],
    'local_validation':{'node_tests':node_count,'node_passed':node_count,'node_failed':0,
        'phase2_acceptance_passed':24,'baseline_tests':111,'candidate_tests':111,'known_failure_each':1,
        'known_failure':'test_trade_gate_never_promotes_committee_support: watch vs research_watch; trade_eligible=False unchanged',
        'edge_and_existing_loading_passed':14,'existing_and_new_asset_http_passed':10,'static_monitor_contract':'passed',
        'protected_phase2_files_hash_unchanged':len(protected),'all_baseline_html_ids_retained':True,
        'browser_harness_syntax':'passed','python312_grammar':'passed','python312_runtime':False},
    'browser_render_verified':False,'all_ui_acceptance_verified':False,'screenshots':[],
    'browser_blocker':browser,'browser_harness':'paper-trader/scripts/browser_ui_priority.mjs',
    'review_id':'pt_ui_browser_fix_20260908_01',
    'operator_previous_candidate':{'rendered':True,'passed':15,'failed':13,'total':28,
        'report':'artifacts/ui-review-01/operator-browser-after/browser-report.json',
        'source_manifest':'artifacts/ui-review-01/UI_CHANGED_FILES.json',
        'screenshots':['artifacts/ui-review-01/operator-browser-after/'+n for n in operator['captures']],
        'baseline_pass_is_new_acceptance_proof':False},
    'corrected_candidate_browser':{'rendered':False,'release_ready':False,'reason':'Worker blocked; operator rerun required. Prior candidate observations cannot validate changed bytes.'},
    'bounded_corrections':{'typography':'44px important navigation; 13px important badge/eyebrow and 15px summary; rendered sizes pending',
        'scope_controls':'one visible canonical control; hidden legacy aliases retain programmatic behavior',
        'status':'normal state one paragraph plus disclosure; material limitations and per-result source/analysis clocks retained',
        'harness':'JSON argument serialization; fresh document+fixtures and explicit render wait for each state scenario',
        'dirty_state_reproduced':True,'isolated_normal_zero_and_two_retained_cards_passed':True,
        'zero_or_publication_product_logic_changed':False,'combined_edge_loading_asset_http_passed':16},
    'operator_required':['actual before/after rich UI screenshots','390/1440/320 geometry, 200% zoom','computed contrast and keyboard/focus','Ubuntu Python 3.12','operating auth/static/deployment','natural daily execution'],
    'packaging':read('artifacts/package-validation.json'),
    'production_deployed':False,'scheduled_ingestion_verified':False,'natural_execution_observed':False,
    'long_running_evaluation_verified':False,'user_demand_verified':False,'monetization_verified':False,'financial_success_verified':False}
(BASE/'artifacts/ui-acceptance-results.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
summary={'phase2_checkpoint_summary':'artifacts/phase2-checkpoint/validation-summary.json',
         'ui_and_cumulative_final':'artifacts/ui-acceptance-results.json','node_passed':node_count,
         'phase2_acceptance_passed':24,'baseline_and_changed_tests':111,'known_failure_only':True,
         'application_files':len(cumulative['application_files']),'ui_only_files':len(ui['application_files']),
         'protected_phase2_files_unchanged':len(protected),'browser_rendering_performed':False,
         'production_deployment_performed':False,'natural_execution_observed':False,'financial_success_verified':False}
summary.update(review_id='pt_ui_browser_fix_20260908_01',operator_prior_browser_checks={'pass':15,'fail':13},corrected_candidate_browser_verified=False,release_ready=False)
(BASE/'artifacts/validation-summary.json').write_text(json.dumps(summary,indent=2)+'\n')
print(json.dumps(summary))
