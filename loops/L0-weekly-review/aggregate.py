import json
import sys
from collections import Counter
from datetime import timedelta
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import yaml
from lib.common import read, stamp, write


def records(path, field, start, end):
    if not path.exists():
        return []
    return [row for line in path.read_text().splitlines() if line.strip()
            for row in [json.loads(line)] if start <= stamp(row[field]) <= end]


def total(rows, field):
    values = [row.get(field) for row in rows]
    return sum(values) if values and all(v is not None for v in values) else None


def aggregate(folder, run, asof):
    root = folder.parents[1]
    knobs = yaml.safe_load((folder / 'spec.yaml').read_text())['knobs']
    end = stamp(asof)
    start = end - timedelta(days=knobs['aggregate_days'])
    registry = yaml.safe_load((root / 'loops/registry.yaml').read_text())['loops']
    operating = records(root / 'metrics/operating.jsonl', 'ts', start, end)
    result = dict(start=start.isoformat(), end=end.isoformat(), loops={})
    for loop in registry:
        home = root / 'loops' / loop
        ledger = records(home / 'ledger.jsonl', 'ended', start, end)
        measures = [r for r in operating if r['loop'] == loop and r['run_id'] in {x['run_id'] for x in ledger}]
        complete = len(measures) == len(ledger)
        disagreements = [r['verify_disagreed'] for r in measures if r.get('verify_disagreed') is not None]
        changes = [r for r in ledger if r.get('metric_delta') is not None]
        state = read(home / 'state.json', {})
        spec = yaml.safe_load((home / 'spec.yaml').read_text())
        expected = registry[loop]['expected_runs_per_7d'] * knobs['aggregate_days'] / 7
        completed = len({stamp(r['started']).date() for r in ledger
                         if r['unattended'] is True and r['status'] != 'failed'
                         and r.get('reason') != 'halted'}) if ledger else None
        result['loops'][loop] = dict(
            spec={key: spec[key] for key in ('purpose', 'success_metric', 'knobs')},
            runs=len(ledger) if ledger else None,
            expected_runs=expected,
            unattended_completed=completed,
            statuses=dict(Counter(r['status'] for r in ledger)) if ledger else None,
            unattended_completion_rate=min(completed / expected, 1.0) if completed is not None and expected > 0 else None,
            escalations={level: sum((r.get('escalation') or {}).get('level') == level for r in ledger) if ledger else None for level in ('D1', 'D2')},
            verify_disagreement_rate=sum(disagreements) / len(disagreements) if disagreements and complete else None,
            model_calls=total(measures, 'model_calls') if complete else None,
            tokens=total(measures, 'tokens') if complete else None,
            runtime_seconds=total(measures, 'runtime_seconds') if complete else None,
            metric_delta=max(changes, key=lambda r: stamp(r['ended']))['metric_delta'] if changes else None,
            halted=state.get('halted'))
    write(run / 'aggregate.json', result)


if __name__ == '__main__':
    aggregate(Path(__file__).parent, Path(sys.argv[1]), sys.argv[2])
