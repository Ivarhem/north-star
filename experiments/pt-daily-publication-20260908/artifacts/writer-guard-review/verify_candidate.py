"""Verify final source/patch and recorded bounded test results; no runtime calls."""
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
WORK=Path(__file__).resolve().parents[2]
OUT=Path(__file__).parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text())
manifest=read(WORK/'RECOVERY_CHANGED_FILES.json')
assert all(sha(WORK/'paper-trader'/p)==h for p,h in manifest['source_manifest'].items())
assert sha(WORK/manifest['patch']['path'])==manifest['patch']['sha256']
for name,count in [('affected-tests-final.log',83),('writer-tests-final.log',10),('asset-seal-tests.log',10)]:
    log=(OUT/name).read_text()
    assert f'Ran {count} tests' in log and log.rstrip().endswith('OK'),name
node=(OUT/'ui-tests-final.log').read_text()
assert 'pass 21' in node and 'fail 0' in node
assert (OUT/'ui-contract.log').read_text().strip()=='OK: monitor UI contract'
prior=read(OUT/'RECOVERY_CHANGED_FILES.json')['source_manifest']
delta={'baseline':'recovery-qa-01 candidate (292 files)',
       'files':[{'path':p,'operation':'modify' if p in prior else 'add','before_sha256':prior.get(p),'after_sha256':h}
                for p,h in manifest['source_manifest'].items() if prior.get(p)!=h]}
(OUT/'delta-manifest.json').write_text(json.dumps(delta,indent=2)+'\n')
result=read(OUT/'results.json')
assert all(sha(OUT/p)==h for p,h in result['archived_previous_reports'].items())
result.update(sealed_at=datetime.now(timezone.utc).isoformat(),
              package=read(WORK/'artifacts/recovery/package-verification.json'),
              manifest_sha256=sha(WORK/'RECOVERY_CHANGED_FILES.json'),
              final_asset_seal={'passed':10,'log':'artifacts/writer-guard-review/asset-seal-tests.log'},
              final_log_sha256={p.name:sha(p) for p in [OUT/'affected-tests-final.log',OUT/'writer-tests-final.log',OUT/'ui-tests-final.log',OUT/'asset-seal-tests.log',OUT/'ui-contract.log']})
for target in [OUT/'results.json',WORK/'artifacts/recovery/validation-results.json']:
    target.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
print('PASS: final 294 source hashes, patch, prior archives and bounded test receipts')
