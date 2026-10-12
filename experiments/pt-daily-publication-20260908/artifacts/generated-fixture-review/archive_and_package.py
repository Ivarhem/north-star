"""Preserve Q02 reports and package only the one-test correction cumulatively."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
WORK=Path(__file__).resolve().parents[2]
OUT=Path(__file__).parent
Q02=Path('/Users/ivarhem/backups/polestar-pt-daily-publication-20260908/recovery-qa-02')
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
archive=OUT/'before'
prior=json.loads(((archive if archive.exists() else WORK)/'RECOVERY_CHANGED_FILES.json').read_text())
qa=json.loads((Q02/'RECOVERY_CHANGED_FILES.json').read_text())
assert prior['source_manifest']==qa['source_manifest']
assert all(sha(Q02/'paper-trader'/p)==h for p,h in qa['source_manifest'].items())
changed=[p for p,h in prior['source_manifest'].items() if sha(WORK/'paper-trader'/p)!=h]
assert changed==['tests/test_investment_evidence_ui.mjs'],changed
archive.mkdir(exist_ok=True)
names=['RECOVERY_IMPLEMENTATION_REPORT.md','RECOVERY_PROGRESS.json','RECOVERY_CHANGED_FILES.json',
       'README.md','artifacts/recovery.patch','artifacts/recovery/validation-results.json',
       'artifacts/recovery/package-verification.json','artifacts/recovery/OPERATOR.md']
for name in names:
    target=archive/name;target.parent.mkdir(parents=True,exist_ok=True)
    if not target.exists(): shutil.copyfile(WORK/name,target)
qa_out=OUT/'q02-evidence';qa_out.mkdir(exist_ok=True)
evidence={}
for p in ['RECOVERY_CHANGED_FILES.json','artifacts/operator-node-ui.log','artifacts/operator-qa-result.json','artifacts/operator-browser/browser-report.json']:
    target=qa_out/p;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(Q02/p,target)
    evidence[p]=sha(Q02/p)
subprocess.run([sys.executable,str(WORK/'artifacts/recovery/package_recovery.py')],check=True,cwd=WORK)
after=json.loads((WORK/'RECOVERY_CHANGED_FILES.json').read_text())
assert len(after['source_manifest'])==298 and len(after['application_files'])==37
delta={'baseline':'Q02 source manifest; one test only',
       'operator_receipt_manifest_sha256':json.loads((Q02/'artifacts/operator-qa-result.json').read_text())['manifest_sha256'],
       'observed_q02_manifest_sha256':sha(Q02/'RECOVERY_CHANGED_FILES.json'),
       'manifest_hash_note':'Receipt reports 18fe411f…; local Q02 manifest bytes are 44da6e4c…. Q02 actual298 source hashes equal the pre-edit workspace manifest. Cause of metadata hash discrepancy not inferred; operator should verify final seal.',
       'q02_evidence_sha256':evidence,'candidate_manifest_sha256':sha(WORK/'RECOVERY_CHANGED_FILES.json'),
       'application_files':[{'path':p,'before_sha256':prior['source_manifest'][p],
                             'after_sha256':after['source_manifest'][p]} for p in changed],
       'other_source_files_unchanged':297,'runtime_changed':False,
       'prior_files_sha256':{p:sha(archive/p) for p in names}}
(OUT/'delta-manifest.json').write_text(json.dumps(delta,ensure_ascii=False,indent=2)+'\n')
print('PASS: one test delta,297 source files unchanged,Q02 archived,cumulative298/37 packaged')
