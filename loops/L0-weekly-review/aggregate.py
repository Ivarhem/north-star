import json
import sys
from collections import Counter
from datetime import date, datetime, time, timedelta
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import yaml
from lib.common import TZ, read, stamp, write


def records(path, field, start, end, *, end_exclusive=False):
    if not path.exists():
        return []
    return [row for line in path.read_text().splitlines() if line.strip()
            for row in [json.loads(line)]
            if start <= stamp(row[field]) and
            (stamp(row[field]) < end if end_exclusive else stamp(row[field]) <= end)]


def total(rows, field):
    values = [row.get(field) for row in rows]
    return sum(values) if values and all(v is not None for v in values) else None


def objective(path, asof, revisit_days):
    try:
        if not path.exists():
            return None
        try:
            value = yaml.safe_load(path.read_text())
        except (yaml.YAMLError, ValueError):
            raise ValueError('invalid_yaml') from None
        if not isinstance(value, dict):
            raise ValueError('invalid_mapping')
        if value.keys() - {'target_monthly_nonlabor_net_cashflow_krw', 'deadline',
                           'status', 'decided_at', 'revisit_after', 'source'}:
            raise ValueError('invalid_key')
        target = value.get('target_monthly_nonlabor_net_cashflow_krw')
        if target is not None and (type(target) is not int or target <= 0):
            raise ValueError('invalid_target')
        if value.get('source') is not None and not isinstance(value['source'], str):
            raise ValueError('invalid_source')
        if value.get('status') not in ('unset', 'deferred', 'set'):
            raise ValueError('invalid_status')
        dates = {}
        for field in ('deadline', 'decided_at', 'revisit_after'):
            raw = value.get(field)
            if raw is None:
                dates[field] = None
                continue
            text = raw.isoformat() if type(raw) is date else str(raw)
            try:
                parsed = date.fromisoformat(text)
                if parsed.isoformat() != text:
                    raise ValueError()
            except ValueError:
                raise ValueError('invalid_' + field) from None
            dates[field] = parsed
            value[field] = text
        status = value['status']
        due, reason = True, 'unset'
        if status == 'set':
            due = any(value.get(field) is None for field in
                      ('target_monthly_nonlabor_net_cashflow_krw', 'deadline'))
            reason = 'set_incomplete' if due else 'set'
        elif status == 'deferred':
            revisit = dates['revisit_after']
            if revisit is None and dates['decided_at'] is not None:
                revisit = dates['decided_at'] + timedelta(days=revisit_days)
            due = revisit is None or asof.date() >= revisit
            reason = ('deferred_without_date' if revisit is None else
                      'revisit_due' if due else 'deferred_until_' + revisit.isoformat())
        result = dict(value, revisit_days=revisit_days, decision_due=due, decision_due_reason=reason)
        try:
            json.dumps(result)
        except (TypeError, ValueError, OverflowError, RecursionError):
            raise ValueError('invalid_format') from None
        return result
    except (yaml.YAMLError, ValueError, TypeError, OverflowError, OSError, RecursionError) as error:
        code = (str(error) if type(error) is ValueError else
                'invalid_yaml' if isinstance(error, yaml.YAMLError) else 'invalid_format')
        return dict(error=code, decision_due=True, decision_due_reason='invalid_objective')


COMPLETION_DEFINITION = "무인 완료율 = 무인으로 측정까지 끝난 회차(ok, escalated) / (타이머 등록 후 예정 회차 - 장 없는 날 skipped(no_new_session) 회차). 수동 회차 제외. 2026-10-19 사용자 결정"


def completion(path, config, start, end):
    lower = max(start, stamp(str(config['registered_at'])))
    slot = config['slot']
    day = lower.date()
    slot_days = set()
    while day <= end.date():
        at = datetime.combine(day, time.fromisoformat(slot['time']), TZ)
        if day.weekday() in slot['weekdays'] and lower <= at < end:
            slot_days.add(day)
        day += timedelta(days=1)
    rows = records(path, 'started', lower, end, end_exclusive=True)
    excluded, completed = set(), set()
    for row in rows:
        if row['unattended'] is not True:
            continue
        day = stamp(row['started']).date()
        if day not in slot_days:
            continue
        if row['status'] in ('ok', 'escalated') or (
                row['status'] == 'skipped' and row.get('reason') not in ('no_new_session', 'halted')):
            completed.add(day)
        elif row['status'] == 'skipped' and row.get('reason') == 'no_new_session':
            excluded.add(day)
    excluded -= completed
    scheduled = len(slot_days)
    denominator = scheduled - len(excluded)
    return dict(scheduled_runs=scheduled, excluded_no_session=len(excluded),
                denominator=denominator, unattended_completed=len(completed),
                unattended_completion_rate=len(completed) / denominator if denominator else None,
                completion_definition=COMPLETION_DEFINITION)


def aggregate(folder, run, asof):
    root = folder.parents[1]
    knobs = yaml.safe_load((folder / 'spec.yaml').read_text())['knobs']
    end = stamp(asof)
    start = end - timedelta(days=knobs['aggregate_days'])
    registry = yaml.safe_load((root / 'loops/registry.yaml').read_text())['loops']
    operating = records(root / 'metrics/operating.jsonl', 'ts', start, end)
    result = dict(start=start.isoformat(), end=end.isoformat(), loops={})
    result['objective'] = objective(root / 'loops/objective.yaml', end, knobs['objective_revisit_days'])
    for loop in registry:
        home = root / 'loops' / loop
        ledger = records(home / 'ledger.jsonl', 'ended', start, end)
        measures = [r for r in operating if r['loop'] == loop and r['run_id'] in {x['run_id'] for x in ledger}]
        complete = len(measures) == len(ledger)
        disagreements = [r['verify_disagreed'] for r in measures if r.get('verify_disagreed') is not None]
        changes = [r for r in ledger if r.get('metric_delta') is not None]
        state = read(home / 'state.json', {})
        spec = yaml.safe_load((home / 'spec.yaml').read_text())
        result['loops'][loop] = dict(
            spec={key: spec[key] for key in ('purpose', 'success_metric', 'knobs')},
            runs=len(ledger) if ledger else None,
            **completion(home / 'ledger.jsonl', registry[loop], start, end),
            statuses=dict(Counter(r['status'] for r in ledger)) if ledger else None,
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
