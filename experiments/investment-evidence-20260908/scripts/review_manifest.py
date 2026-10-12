#!/usr/bin/env python3
"""Build a source-only deployment manifest and diff; never touch live services."""
import difflib
import hashlib
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / 'paper-trader'
FILES = [
    'app/main.py', 'app/evidence_routes.py',
    'scripts/check_monitor_ui_contract.py', 'scripts/run_aftermarket_review_cron.sh',
    'scripts/smoke_investment_evidence.py', 'scripts/browser_investment_evidence.mjs',
    'static/monitor.html', 'static/monitor-mobile-live.html', 'static/monitor.js',
    'static/investment-evidence.js', 'static/investment-evidence.css',
    'tools/agents/investment_evidence_agent.py', 'tools/agents/lib/investment_evidence.py',
    'tests/test_investment_evidence.py', 'tests/test_investment_evidence_routes.py',
    'tests/test_investment_evidence_ui.mjs',
    'tests/test_investment_evidence_review.py',
]
baseline = json.loads((ROOT / 'SOURCE_BASELINE.json').read_text())['files']
sha = lambda b: hashlib.sha256(b).hexdigest()
unexpected = [p for p, h in baseline.items() if p not in FILES and (not (APP / p).exists() or sha((APP / p).read_bytes()) != h)]
if unexpected:
    raise SystemExit('Unlisted baseline changes: ' + ', '.join(unexpected))
entries, diffs = [], []
for name in FILES:
    data = (APP / name).read_bytes()
    old_hash = baseline.get(name)
    if old_hash:
        original = subprocess.check_output(['git', '-C', str(APP), 'show', 'HEAD:' + name])
        if sha(original) != old_hash:
            raise SystemExit('Snapshot HEAD differs from supplied baseline for ' + name)
    else:
        original = b''
    entries.append({'path': name, 'operation': 'modify' if old_hash else 'add', 'baseline_sha256': old_hash,
                    'implemented_sha256': sha(data), 'bytes': len(data)})
    diffs.extend(difflib.unified_diff(original.decode().splitlines(True), data.decode().splitlines(True),
                 fromfile='a/' + name if old_hash else '/dev/null', tofile='b/' + name))
manifest = {'schema': 'investment_evidence.changed_files.v1',
            'snapshot_git_head': subprocess.check_output(['git', '-C', str(APP), 'rev-parse', 'HEAD'], text=True).strip(),
            'source_baseline': 'SOURCE_BASELINE.json', 'baseline_integrity': 'all_unlisted_baseline_files_unchanged',
            'application_files': entries,
            'excluded_from_deployment': ['artifacts/', 'references/', 'state/', '*.sqlite3', 'status.json', '.git/'],
            'warning': 'Apply only exact hash-matching files after operator live dirty-worktree backup; never replace entire repo.'}
(ROOT / 'CHANGED_FILES.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n')
(ROOT / 'artifacts/implementation.patch').write_text(''.join(diffs))
print(json.dumps({'manifest_files': len(entries), 'unlisted_baseline_changes': unexpected}))
