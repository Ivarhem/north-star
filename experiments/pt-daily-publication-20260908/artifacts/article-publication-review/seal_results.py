"""Seal existing local evidence; no network, production or full-source export."""
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path

WORK=Path(__file__).resolve().parents[2]
OUT=Path(__file__).parent
def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def read(path): return json.loads(path.read_text())
def write(path,value): path.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n')

manifest=read(WORK/'RECOVERY_CHANGED_FILES.json')
prior=read(OUT/'RECOVERY_CHANGED_FILES.json')
assert manifest['baseline_files']==290 and manifest['candidate_files']==298
assert all(sha(WORK/'paper-trader'/p)==h for p,h in manifest['source_manifest'].items())
assert sha(WORK/'artifacts/recovery.patch')==manifest['patch']['sha256']
delta=[dict(path=p,operation='modify' if p in prior['source_manifest'] else 'add',
            before_sha256=prior['source_manifest'].get(p),after_sha256=h,
            bytes=(WORK/'paper-trader'/p).stat().st_size)
       for p,h in manifest['source_manifest'].items() if prior['source_manifest'].get(p)!=h]
assert len(delta)==13
write(OUT/'delta-manifest.json',{'baseline':'archived writer candidate 294; not the original deployed 290',
      'baseline_manifest_sha256':sha(OUT/'RECOVERY_CHANGED_FILES.json'),
      'current_manifest_sha256':sha(WORK/'RECOVERY_CHANGED_FILES.json'),
      'application_files':delta,'unchanged_prior_count':sum(manifest['source_manifest'][p]==h for p,h in prior['source_manifest'].items())})

tests={};unique=set()
for filename,count in [('affected-tests-final.log',102),('final-boundary-tests.log',50),('article-seal-tests.log',8)]:
    text=(OUT/filename).read_text()
    assert re.search(r'Ran '+str(count)+r' tests\b',text) and text.rstrip().endswith('OK'),filename
    unique.update(re.findall(r'^(test_\w+) \(([^)]+)\)',text,re.M))
    tests[filename]={'passed':count,'sha256':sha(OUT/filename)}
assert len(unique)==103,len(unique)
node=(OUT/'node-tests-final.log').read_text()
assert 'pass 36' in node and 'fail 0' in node
assert (OUT/'ui-contract.log').read_text().strip()=='OK: monitor UI contract'
assert not (OUT/'browser-syntax.log').read_text().strip()
frozen=['RECOVERY_IMPLEMENTATION_REPORT.md','RECOVERY_CHANGED_FILES.json','RECOVERY_PROGRESS.json','recovery.patch','validation-results.json','package-verification.json']
result={'schema':'paper_trader.article_publication_review.v1',
        'review':'pt_recovery_article_publication_20260909_01','sealed_at':datetime.now(timezone.utc).isoformat(),
        'local_status':'passed','release_ready':False,
        'environment':{'python':'3.14.7 supplied Mac QA','node':'24.15.0 supplied','new_dependencies':False,
                       'network_model_production_calls':0,'ubuntu_python312_runtime':'pending_operator'},
        'python':tests,'unique_python_tests':103,'overlap_note':'102 affected plus one new boundary test; 50 and 8 reruns overlap.',
        'node':{'passed':36,'failed':0,'sha256':sha(OUT/'node-tests-final.log')},
        'ui_contract':'passed','browser_harness_syntax':'passed',
        'browser':{'performed':False,'reason':'Existing worker sandbox restriction preserved; no install/bypass/attempt.',
                   'operator_checks':31,'prior_operator_29':'earlier frozen recovery candidate only'},
        'acceptance_cases':read(OUT/'validation-results.json')['acceptance_cases'],
        'acceptance_note':'24 original meaning contracts exercised by the daily tests in current affected/boundary runs; calendars remain synthetic.',
        'prior_qa':read(OUT/'validation-results.json')['prior_qa'],
        'known_111_failure':{'rerun_this_review':False,'source':'previous operator baseline/candidate comparison',
                            'test':'test_trade_gate_never_promotes_committee_support','difference':'watch/research_watch; trade_eligible=False preserved'},
        'package':read(WORK/'artifacts/recovery/package-verification.json'),
        'delta_file_count':len(delta),'resources':read(OUT/'resource-results.json'),
        'synthetic_fixture_hashes':{p:sha(OUT/p) for p in ['view.json','expired-view.json','history-view.json','receipts.json','build_fixture.py']},
        'default_policy_config_sha256':sha(WORK/'paper-trader/configs/research_pipeline.yaml'),
        'observed_contracts':['default physical config -> producer mirror files -> reread -> core publication -> CLI reuse -> query -> actual renderer',
             '1 admitted / 2 excluded / unknown optional prices / whole attempt partial',
             'all used articles pass; missing/expired/future/naive/conflicting/no-article records excluded',
             'current subset only; excluded history retained; readonly expiry; failure before pointer commit; last-good and idempotence',
             'confirmed zero input distinct from all excluded and unknown policy; price expiry independent',
             'recommendation protections, gainer price validity, writer receipts and HTTP/asset contracts preserved'],
        'earlier_failed_runs_preserved':{
             'initial-daily-tests.log':'obsolete empty default policy expectation and projection ordering; corrected',
             'affected-analysis-tests.log':'current vs immutable history and actual 24h expiry contract assertions; exclusions still asserted',
             'node-tests.log':'scope selection and explicit history state; actual renderer rerun36 passed'},
        'operator_pending':['Ubuntu Python3.12 runtime independent QA','actual browser31 and visual review',
             'cumulative recovery deployment','nonempty current valid article subset in a natural cycle',
             'writer receipt operational permissions/overhead and continued last-good observation'],
        'remaining_conditions':['no verified exchange calendar or default quote-age policy supplied; unverified prices remain limited',
             'article editorial policy is not provider accuracy/cause/investment/return proof',
             'no API3b/research/repository modularization started'],
        'archived_writer_report_hashes':{p:sha(OUT/p) for p in frozen}}
write(OUT/'results.json',result)
write(WORK/'artifacts/recovery/validation-results.json',result)
print(json.dumps({'local_status':'passed','unique_python':len(unique),'node':36,'delta':len(delta),'candidate':298}))
