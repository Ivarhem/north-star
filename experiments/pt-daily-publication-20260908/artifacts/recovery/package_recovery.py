"""Package only recovery source changes; never read/copy databases or production."""
import ast
import difflib
import hashlib
import json
import shutil
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path

WORK = Path(__file__).resolve().parents[2]
ROOT = WORK / 'paper-trader'
BASE = WORK / 'artifacts/recovery-baseline/paper-trader'
OUT = WORK / 'artifacts/recovery'
def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def write(path, data): path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n')

baseline = json.loads((WORK/'references/RECOVERY_DEPLOYED_BASELINE.json').read_text())['files']
added = ['tests/test_publication_recovery.py', 'tests/test_recovery_ui.mjs',
         'tests/test_writer_receipts.py', 'tools/agents/lib/writer_receipts.py',
         'tools/agents/lib/article_publication.py', 'docs/article_publication_policy.md',
         'tests/test_article_publication.py', 'tests/test_article_publication_ui.mjs']
assert len(baseline) == 290
assert all(sha(BASE/p) == h for p,h in baseline.items()), 'Frozen deployed baseline changed'
candidate = {p: sha(ROOT/p) for p in sorted(set(baseline) | set(added))}
changes = []
patch = []
for p, after in candidate.items():
    before = baseline.get(p)
    if before == after: continue
    data = (ROOT/p).read_bytes()
    if p.endswith('.py'): ast.parse(data.decode(), filename=p, feature_version=(3,12))
    changes.append({'path':p, 'operation':'modify' if before else 'add',
                    'baseline_sha256':before, 'implemented_sha256':after, 'bytes':len(data)})
    patch.append(f'diff --git a/{p} b/{p}\n')
    if before is None: patch.append('new file mode 100644\n')
    patch.extend(difflib.unified_diff((BASE/p).read_text().splitlines(keepends=True) if before else [],
                                    data.decode().splitlines(keepends=True),
                                    fromfile=f'a/{p}' if before else '/dev/null', tofile=f'b/{p}'))
patch_path = WORK/'artifacts/recovery.patch'
patch_path.write_text(''.join(patch))
with tempfile.TemporaryDirectory(prefix='patch-check-',dir=OUT) as name:
    scratch = Path(name)
    for row in changes:
        if row['baseline_sha256']:
            target = scratch/row['path']; target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(BASE/row['path'], target)
    def apply(*args):
        subprocess.run(['git','-C',str(scratch),'apply',*args,str(patch_path)],check=True,capture_output=True,text=True)
    apply('--check'); apply()
    assert all(sha(scratch/r['path']) == r['implemented_sha256'] for r in changes)
    apply('--reverse','--check'); apply('--reverse')
    assert all(sha(scratch/r['path']) == r['baseline_sha256'] if r['baseline_sha256'] else not (scratch/r['path']).exists() for r in changes)
protected = json.loads((WORK/'artifacts/ui-semantics-org-audit-20260909/hashes-before.json').read_text())['top_level']
protected = {p:h for p,h in protected.items() if p not in {'status.json','README.md'}}
assert all(sha(WORK/p) == h for p,h in protected.items()), 'Historical report changed'
manifest = {'schema':'paper_trader.recovery_release.v1','created_at':datetime.now(timezone.utc).isoformat(),
            'baseline_ref':'references/RECOVERY_DEPLOYED_BASELINE.json','baseline_files':len(baseline),
            'candidate_files':len(candidate),'application_files':changes,'source_manifest':candidate,
            'unchanged_baseline_files':{p:h for p,h in baseline.items() if candidate[p] == h},
            'patch':{'path':'artifacts/recovery.patch','sha256':sha(patch_path),'bytes':patch_path.stat().st_size},
            'verification':{'patch_apply_and_reverse_hashes':'passed','changed_python_312_grammar':'passed',
                            'baseline_hashes':'passed','historical_reports_unchanged':protected},
            'excluded':'Databases, runtime artifacts, caches, credentials and complete source copies are not packaged.'}
write(WORK/'RECOVERY_CHANGED_FILES.json', manifest)
write(OUT/'package-verification.json', {'changed_count':len(changes),'candidate_files':len(candidate),
      'unchanged_baseline_count':len(manifest['unchanged_baseline_files']),
      'patch_apply_and_reverse':'passed','python_312_grammar':'passed','historical_reports':'unchanged',
      'manifest_sha256':sha(WORK/'RECOVERY_CHANGED_FILES.json'),'patch_sha256':sha(patch_path)})
print(json.dumps({'changed':len(changes),'candidate':len(candidate),'apply_and_reverse':'passed'}))
