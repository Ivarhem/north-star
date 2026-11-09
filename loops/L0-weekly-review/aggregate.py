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


def month_date(value):
    if not isinstance(value, str):
        raise ValueError('invalid_month')
    parsed = date.fromisoformat(value + '-01')
    if parsed.isoformat()[:7] != value:
        raise ValueError('invalid_month')
    return parsed


def next_month(day):
    return date(day.year + day.month // 12, day.month % 12 + 1, 1)


def validate_stage1(stage, root):
    if not isinstance(stage, dict):
        raise ValueError('invalid_stage1')
    if stage.get('metric') != 'monthly_net_cashflow_krw':
        raise ValueError('invalid_metric')
    target = stage.get('target')
    if not isinstance(target, dict) or type(target.get('threshold_krw')) is not int:
        raise ValueError('invalid_threshold')
    count = target.get('consecutive_months')
    if type(count) is not int or count < 1:
        raise ValueError('invalid_consecutive_months')
    window = stage.get('window')
    if not isinstance(window, dict):
        raise ValueError('invalid_window')
    first, last = month_date(window.get('from')), month_date(window.get('to'))
    if first > last:
        raise ValueError('invalid_window')
    source = stage.get('input')
    if not isinstance(source, str) or '\0' in source:
        raise ValueError('invalid_input')
    relative = Path(source)
    if (relative.is_absolute() or len(relative.parts) < 2 or relative.parts[0] != 'loops'
            or '..' in relative.parts
            or not (root / relative).resolve().is_relative_to((root / 'loops').resolve())):
        raise ValueError('invalid_input')
    baseline = stage.get('baseline')
    if isinstance(baseline, dict) and type(baseline.get('through')) is date:
        baseline['through'] = baseline['through'].isoformat()


def monthly_progress(stage, root, asof, grace_days):
    source = root / stage['input']
    rows, errors = {}, []
    fields = {'month', 'income_krw', 'expense_krw', 'loan_repayment_krw',
              'loan_balance_krw', 'unit_input', 'recorded_at', 'source'}
    lines = source.read_bytes().splitlines() if source.exists() else []
    for number, line in enumerate(lines, 1):
        try:
            row = json.loads(line.decode('utf-8'))
            if not isinstance(row, dict) or fields - row.keys():
                raise ValueError('invalid_row')
            month_date(row['month'])
            if any(type(row[key]) is not int for key in ('income_krw', 'expense_krw', 'loan_repayment_krw')):
                raise ValueError('invalid_amount')
            if row['loan_balance_krw'] is not None and type(row['loan_balance_krw']) is not int:
                raise ValueError('invalid_balance')
            if row['unit_input'] != '만원' or not isinstance(row['source'], str):
                raise ValueError('invalid_source')
            recorded = row['recorded_at']
            if not isinstance(recorded, str) or len(recorded) <= 10:
                raise ValueError('invalid_recorded_at')
            datetime.fromisoformat(recorded)
            rows[row['month']] = row
        except (ValueError, TypeError, OverflowError, RecursionError):
            errors.append(number)
    months, overdue = [], []
    day, last = month_date(stage['window']['from']), month_date(stage['window']['to'])
    today = asof.astimezone(TZ).date()
    while day <= last:
        month = day.isoformat()[:7]
        row = rows.get(month)
        net = row['income_krw'] - row['expense_krw'] if row is not None else None
        months.append(dict(month=month, net_krw=net,
                           meets=net >= stage['target']['threshold_krw'] if net is not None else None))
        following = next_month(day)
        if row is None and today > following + timedelta(days=grace_days - 1):
            overdue.append(month)
        day = following
    consecutive = 0
    for month in months:
        if month['meets'] is not True:
            break
        consecutive += 1
    if any(month['meets'] is False for month in months):
        state = 'missed'
    elif consecutive == len(months) and consecutive >= stage['target']['consecutive_months']:
        state = 'achieved'
    elif all(month['meets'] is None for month in months):
        state = 'awaiting_input'
    else:
        state = 'on_track'
    auxiliary = [dict(month=month, income_krw=rows[month]['income_krw'],
                      loan_balance_krw=rows[month]['loan_balance_krw']) for month in sorted(rows)[-3:]]
    return dict(months=months, consecutive_met=consecutive, state=state,
                final=state in ('missed', 'achieved'), overdue_months=overdue,
                input_overdue=bool(overdue), input_errors=errors, auxiliary=auxiliary)


def objective(path, asof, revisit_days, monthly_input_grace_days):
    try:
        if not path.exists():
            return None
        try:
            value = yaml.safe_load(path.read_text())
        except (yaml.YAMLError, ValueError):
            raise ValueError('invalid_yaml') from None
        if not isinstance(value, dict):
            raise ValueError('invalid_mapping')
        if value.keys() - {'status', 'decided_at', 'revisit_after', 'source',
                           'long_term_direction', 'stage1', 'auxiliary'}:
            raise ValueError('invalid_key')
        if value.get('source') is not None and not isinstance(value['source'], str):
            raise ValueError('invalid_source')
        if value.get('status') not in ('unset', 'deferred', 'set'):
            raise ValueError('invalid_status')
        dates = {}
        for field in ('decided_at', 'revisit_after'):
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
        stage = value.get('stage1')
        if stage is not None:
            validate_stage1(stage, path.parent.parent)
        due, reason = True, 'unset'
        if status == 'set':
            due = stage is None
            reason = 'set_incomplete' if due else 'set'
        elif status == 'deferred':
            revisit = dates['revisit_after']
            if revisit is None and dates['decided_at'] is not None:
                revisit = dates['decided_at'] + timedelta(days=revisit_days)
            due = revisit is None or asof.date() >= revisit
            reason = ('deferred_without_date' if revisit is None else
                      'revisit_due' if due else 'deferred_until_' + revisit.isoformat())
        result = dict(value, revisit_days=revisit_days, decision_due=due, decision_due_reason=reason)
        result['progress'] = (monthly_progress(stage, path.parent.parent, asof, monthly_input_grace_days)
                              if status == 'set' and stage is not None else None)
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
    asof = stamp(asof)
    end = datetime.combine(asof.date(), time.fromisoformat(knobs['observation_time']), TZ)
    if end > asof:
        end -= timedelta(days=1)
    start = end - timedelta(days=knobs['aggregate_days'])
    registry = yaml.safe_load((root / 'loops/registry.yaml').read_text())['loops']
    operating = records(root / 'metrics/operating.jsonl', 'ts', start, end, end_exclusive=True)
    result = dict(asof=asof.isoformat(), start=start.isoformat(), end=end.isoformat(), loops={})
    result['objective'] = objective(root / 'loops/objective.yaml', end, knobs['objective_revisit_days'],
                                    knobs['monthly_input_grace_days'])
    for loop in registry:
        home = root / 'loops' / loop
        ledger = records(home / 'ledger.jsonl', 'ended', start, end, end_exclusive=True)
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
