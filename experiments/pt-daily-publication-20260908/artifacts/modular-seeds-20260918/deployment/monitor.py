"""Read-only operating evidence; no provider/model calls or trading actions."""
import argparse
from collections import Counter
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import time


def performance_summary(document):
    rows = document.get('rows', [])
    observed = [r for r in rows if r.get('state') == 'observed'
                and type(r.get('net_return_pct')) in (int, float)
                and math.isfinite(r['net_return_pct'])]
    def cohort(items):
        return {'observed_count': len(items), 'mean_reference_return_pct':
                sum(r['net_return_pct'] for r in items) / len(items) if items else None}
    return {'state': document.get('state'), 'total_decisions': document.get('total_decisions'),
            'visible_rows': len(rows), 'state_counts': dict(Counter(r.get('state', 'unknown') for r in rows)),
            'all_visible': cohort(observed),
            'selected': cohort([r for r in observed if r.get('selection', {}).get('selected') is True]),
            'discovery_shadow': cohort([r for r in observed if r.get('selection', {}).get('discovery_shadow_selected') is True]),
            'sample_scope': 'bounded published rows; repeated snapshots are not new samples',
            'investment_profit': None}


def collect(root, state):
    sys.path.insert(0, str(root))
    from terminal import query
    started = time.monotonic()
    now = datetime.now(timezone.utc).isoformat()
    result = {'schema': 'pt.operating_monitor.v1', 'observed_at': now, 'release': str(root),
              'errors': [], 'cash_cost': None, 'owner_minutes': None,
              'economic_verdict': 'insufficient_evidence',
              'cost_verdict': 'billing_and_owner_time_unconfirmed',
              'collector_provider_calls': 0, 'collector_model_calls': 0}
    try:
        props = ['ActiveState', 'Result', 'ExecMainStatus', 'CPUUsageNSec', 'MemoryPeak',
                 'ExecMainStartTimestamp', 'ExecMainExitTimestamp']
        proc = subprocess.run(['systemctl', 'show', 'paper-trader-terminal-cycle.service'] +
                              [f'--property={p}' for p in props], check=True,
                              capture_output=True, text=True, timeout=5)
        result['cycle_service'] = dict(line.split('=', 1) for line in proc.stdout.splitlines() if '=' in line)
        result['resource_counter_scope'] = 'latest systemd invocation; do not sum snapshots'
    except (OSError, subprocess.SubprocessError):
        result['errors'].append('systemd_metadata_unavailable')
    try:
        data = json.loads((state / 'terminal_execution/status.json').read_text())
        last = data.get('last_attempt') or {}
        fields = ('execution_id', 'pipeline_run_id', 'state', 'semantic_status', 'started_at',
                  'completed_at', 'execution_started', 'cleanup_verified', 'lock_released', 'returncode')
        result['last_attempt'] = {k: last.get(k) for k in fields}
        good = data.get('last_completed_execution') or {}
        result['last_completed_execution'] = {k: good.get(k) for k in fields}
    except (OSError, ValueError, TypeError):
        result['errors'].append('execution_receipt_unavailable')
    try:
        db = state / 'terminal/read.sqlite3'
        with query.connection(db) as conn:
            # Explicit query failures remain errors rather than an empty success.
            docs = [json.loads(row[0]) for row in conn.execute('SELECT payload FROM performance ORDER BY id LIMIT 100')]
        result['performance'] = {d['id']: performance_summary(d) for d in docs if isinstance(d, dict) and 'id' in d}
        overview = query.overview(db, now)
        coverage = (overview['scopes'].get('recommendations', {}).get('current') or {}).get('universe_coverage') or {}
        result['provider_usage'] = {'run_id': coverage.get('run_id'), 'as_of': coverage.get('as_of'),
            'basis': 'current recommendation generation, not necessarily latest execution',
            'markets': {market: {key: values.get(key) for key in
                        ('network_requested', 'cache_hits', 'failed', 'deferred', 'selected', 'latest_analyzed')}
                        for market, values in coverage.get('markets', {}).items()}}
        result['scopes'] = {k: {'state': v.get('state'), 'visible_records': len(v.get('records', [])),
                               'expired_count': v.get('expired_count'),
                               'last_attempt': {f: (v.get('last_attempt') or {}).get(f)
                                                for f in ('run_id', 'outcome', 'attempted_at')},
                               'publication_at': (v.get('current') or {}).get('published_at')}
                            for k, v in overview['scopes'].items()}
    except (OSError, sqlite3.Error, ValueError, KeyError, TypeError):
        result['errors'].append('published_evidence_unavailable')
    result['collector_elapsed_seconds'] = round(time.monotonic() - started, 6)
    result['collection_state'] = 'partial' if result['errors'] else 'collected'
    return result


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix='.monitor-', dir=path.parent)
    try:
        with os.fdopen(fd, 'w') as stream:
            json.dump(value, stream, ensure_ascii=False, allow_nan=False)
            stream.write('\n'); stream.flush(); os.fsync(stream.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--state', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    value = collect(args.root.resolve(), args.state.resolve())
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    write(args.output / 'samples' / (stamp + '.json'), value)
    write(args.output / 'latest.json', value)
    # Bounded retention of this collector's aggregate samples only, never product records.
    cutoff = time.time() - 35 * 86400
    for sample in (args.output / 'samples').glob('*.json'):
        if sample.is_file() and not sample.is_symlink() and sample.stat().st_mtime < cutoff:
            sample.unlink()
    print(json.dumps({'collection_state': value['collection_state'], 'errors': value['errors']}))
    return 0 if not value['errors'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
