import fcntl
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from datetime import timedelta
from unittest.mock import patch
import yaml

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
from lib import models
from lib.common import redact, stamp, write


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class LoopTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(dir=HERE, prefix='.test-')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        shutil.copytree(ROOT / 'bin', self.root / 'bin')
        (self.root / 'loops').mkdir()
        for name in ('lib', 'L1-pt-observe', 'L0-weekly-review'):
            folder = self.root / 'loops' / name
            shutil.copytree(HERE / name, folder,
                            ignore=shutil.ignore_patterns('__pycache__', 'runs', 'ledger.jsonl', 'state.json', '.lock'))
            if name != 'lib':
                (folder / 'runs').mkdir()
                (folder / 'ledger.jsonl').touch()
                write(folder / 'state.json', dict(halted=False, consecutive_failures=0, acts_without_outcome=0))
        shutil.copy(HERE / 'registry.yaml', self.root / 'loops/registry.yaml')
        shutil.copy(HERE / 'objective.yaml', self.root / 'loops/objective.yaml')
        (self.root / 'loops/outbox').mkdir()
        (self.root / 'metrics').mkdir()
        (self.root / 'metrics/operating.jsonl').touch()
        self.home = self.root / 'loops/L1-pt-observe'
        self.rows = [json.loads(line) for line in (self.home / 'tests/fixtures/league-journal.jsonl').read_text().splitlines()]
        # Preserve the supplied sample; shift journal times only in the temporary fixture.
        for row in self.rows:
            row['run'] = (stamp(row['run']) + timedelta(days=1)).isoformat()
        self.input = self.root / 'loops/input.jsonl'
        self.fixture(self.rows)
        self.env = dict(os.environ, POLESTAR_ROOT=str(self.root))

    def fixture(self, rows):
        self.input.write_text(''.join(json.dumps(r) + '\n' for r in rows))

    def execute(self, loop='L1-pt-observe', day='2026-10-13', *extra):
        return subprocess.run([str(self.root / 'bin/polestar-run'), loop, '--date', day,
                               '--no-models', '--input-file', str(self.input), *extra],
                              env=self.env, text=True, capture_output=True, timeout=15)

    def ledger(self, loop='L1-pt-observe'):
        return [json.loads(s) for s in (self.root / 'loops' / loop / 'ledger.jsonl').read_text().splitlines()]

    def check(self):
        return json.loads((self.home / 'runs/2026-10-13/check.json').read_text())

    def knobs(self, **changes):
        spec = yaml.safe_load((self.home / 'spec.yaml').read_text())
        spec['knobs'].update(changes)
        (self.home / 'spec.yaml').write_text(yaml.safe_dump(spec))

    def anomaly(self, code):
        result = self.execute()
        self.assertEqual(result.returncode, 0, result.stderr)
        rows = self.ledger()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['status'], 'escalated')
        self.assertIn(code, [a['code'] for a in self.check()['anomalies']])
        files = list((self.root / 'loops/outbox').glob('*.json'))
        self.assertEqual(len(files), 1)
        return json.loads(files[0].read_text())

    def test_normal_fixture(self):
        result = self.execute()
        self.assertEqual(result.returncode, 0, result.stderr)
        row, = self.ledger()
        self.assertEqual(row['status'], 'ok')
        self.assertEqual(self.check()['anomalies'], [])
        latest = self.rows[-1]['msg']
        for arm in latest['league']['arms']:
            self.assertEqual(row['metric_delta']['arms'][arm['id']], dict(fills=arm['fills'], net_return_pct=arm['metrics']['net_return_pct'], max_drawdown_pct=arm['metrics']['max_drawdown_pct']))
        self.assertEqual(len((self.root / 'metrics/operating.jsonl').read_text().splitlines()), 1)
        self.assertTrue(row['started'].endswith('+09:00'))
        self.assertTrue(row['ended'].endswith('+09:00'))
        self.assertLessEqual((self.home / 'state.json').stat().st_size, 1024)
        self.assertEqual([s['name'] for s in row['steps']], ['collect', 'check', 'analyze', 'verify'])

    def test_no_new_session_and_manual(self):
        self.execute()
        self.execute('L1-pt-observe', '2026-10-13', '--manual')
        row = self.ledger()[-1]
        self.assertEqual((row['status'], row['reason']), ('skipped', 'no_new_session'))
        self.assertIsNone(row['metric_delta'])
        self.assertFalse(row['unattended'])

    def test_zero_fills_streak(self):
        source = self.home / 'tests/fixtures/zero-fills-streak.jsonl'
        self.input.write_text(source.read_text())
        box = self.anomaly('zero_fills_streak')
        self.assertEqual(box['level'], 'D1')

    def test_ledger_mismatch(self):
        self.rows[-1]['msg']['league']['arms'][0]['metrics']['equity'] = '1'
        self.fixture(self.rows)
        self.anomaly('ledger_mismatch')

    def test_return_mismatch(self):
        self.rows[-1]['msg']['league']['arms'][0]['metrics']['net_return_pct'] = '9'
        self.fixture(self.rows)
        self.anomaly('ledger_mismatch')

    def test_league_failure(self):
        self.rows[-1]['msg']['last_failure'] = {'reason': 'synthetic failure'}
        self.fixture(self.rows)
        self.anomaly('league_failure')

    def test_input_missing(self):
        self.fixture([])
        self.anomaly('input_missing')

    def test_input_stale(self):
        self.fixture(self.rows[:-1])
        self.anomaly('input_stale')

    def test_previous_day_only_is_input_stale_d1(self):
        # First observe successfully, then omit the following day's daily journal.
        self.assertEqual(self.execute().returncode, 0)
        self.assertEqual(self.ledger()[-1]['status'], 'ok')
        self.assertEqual(self.execute('L1-pt-observe', '2026-10-14').returncode, 0)
        row = self.ledger()[-1]
        self.assertEqual((row['status'], row['reason']), ('escalated', 'input_stale'))
        self.assertEqual(row['escalation'], {'level': 'D1', 'code': 'input_stale'})
        check = json.loads((self.home / 'runs/2026-10-14/check.json').read_text())
        self.assertFalse(check['new_session'])
        self.assertEqual([(a['code'], a['level']) for a in check['anomalies']], [('input_stale', 'D1')])
        box, = (self.root / 'loops/outbox').glob('*.json')
        self.assertEqual(json.loads(box.read_text())['code'], 'input_stale')

    def test_mode_violation(self):
        self.rows[-1]['msg']['real_trading'] = True
        self.fixture(self.rows)
        self.anomaly('mode_violation')

    def test_session_regression_and_config_change(self):
        self.rows[-1]['msg']['trial']['valid_sessions'] = 0
        self.rows[-1]['msg']['league']['session_count'] = 0
        self.rows[-1]['msg']['config_hash'] = 'different'
        self.fixture(self.rows)
        self.anomaly('session_regression')
        detail = ' '.join(a['detail'] for a in self.check()['anomalies'])
        for field in ('valid_sessions', 'session_count', 'config_hash'):
            self.assertIn(field, detail)

    def test_review_due(self):
        self.rows[-1]['msg']['trial']['valid_sessions'] = 40
        self.fixture(self.rows)
        self.assertEqual(self.anomaly('review_due')['level'], 'D2')

    def test_consecutive_failure_halt(self):
        self.input.write_text('{broken\n')
        for _ in range(3):
            self.assertEqual(self.execute().returncode, 1)
        state = json.loads((self.home / 'state.json').read_text())
        self.assertTrue(state['halted'])
        self.assertEqual(state['consecutive_failures'], 3)
        box, = (self.root / 'loops/outbox').glob('*.json')
        self.assertEqual(json.loads(box.read_text())['detail'],
                         {'consecutive_failures': 3, 'acts_without_outcome': 0})
        self.assertEqual(self.execute().returncode, 0)
        self.assertEqual(len(self.ledger()), 4)
        row = self.ledger()[-1]
        self.assertEqual((row['status'], row['reason'], row['steps']), ('skipped', 'halted', []))
        self.assertEqual(json.loads((self.home / 'state.json').read_text())['consecutive_failures'], 3)
        self.assertEqual(len(list((self.root / 'loops/outbox').glob('*.json'))), 1)

    def test_lock_and_unknown_loop(self):
        with (self.home / '.lock').open('w') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            self.assertEqual(self.execute().returncode, 3)
        self.assertEqual(self.ledger(), [])
        self.assertEqual(self.execute('unregistered').returncode, 2)

    def test_runtime_limit(self):
        self.knobs(max_runtime_min=0)
        self.assertEqual(self.execute().returncode, 1)
        row, = self.ledger()
        self.assertEqual(row['reason'], 'max_runtime_min')
        self.assertTrue(all(s['skipped'] for s in row['steps']))

    def test_timeout_kills_child_and_records_once(self):
        (self.home / 'collect.py').write_text('import time\ntime.sleep(5)\n')
        self.knobs(max_runtime_min=0.003)
        self.assertEqual(self.execute().returncode, 1)
        row, = self.ledger()
        self.assertEqual(row['status'], 'failed')
        self.assertGreater(row['steps'][0]['seconds'], 0)

    def test_no_outcome_limit(self):
        spec = yaml.safe_load((self.home / 'spec.yaml').read_text())
        spec['steps'] = spec['steps'][:1]
        (self.home / 'spec.yaml').write_text(yaml.safe_dump(spec))
        self.execute()
        self.execute()
        self.assertFalse(json.loads((self.home / 'state.json').read_text())['halted'])
        self.execute()
        state = json.loads((self.home / 'state.json').read_text())
        self.assertTrue(state['halted'])
        self.assertEqual(state['acts_without_outcome'], 3)
        self.assertEqual(self.ledger()[-1]['escalation']['code'], 'max_acts_without_outcome')

    def test_retention_only_direct_date_directories(self):
        runs = self.home / 'runs'
        for name in ('2000-01-01', 'keep', '2000-99-99'):
            (runs / name).mkdir(exist_ok=True)
        (runs / 'keep/2000-01-01').mkdir()
        (runs / '2000-01-02').symlink_to(runs / 'keep', target_is_directory=True)
        self.execute()
        self.assertFalse((runs / '2000-01-01').exists())
        for name in ('keep/2000-01-01', '2000-99-99', '2000-01-02'):
            self.assertTrue((runs / name).exists())

    def aggregate_objective(self, content, asof='2026-10-19T09:00:00+09:00', days=28,
                            grace_days=10):
        home = self.root / 'loops/L0-weekly-review'
        path = self.root / 'loops/objective.yaml'
        if content is not None:
            path.write_text(content)
        else:
            path.unlink(missing_ok=True)
        spec = yaml.safe_load((home / 'spec.yaml').read_text())
        spec['knobs']['objective_revisit_days'] = days
        spec['knobs']['monthly_input_grace_days'] = grace_days
        (home / 'spec.yaml').write_text(yaml.safe_dump(spec))
        module = load_module('aggregate_objective_test', home / 'aggregate.py')
        module.aggregate(home, home / 'runs/test', asof)
        if content is not None:
            self.assertEqual(path.read_text(), content)
        return json.loads((home / 'runs/test/aggregate.json').read_text())['objective']

    def objective_spec(self):
        return dict(status='set', decided_at='2026-10-21', revisit_after=None,
                    source='synthetic owner decision', long_term_direction='synthetic direction',
                    stage1=dict(metric='monthly_net_cashflow_krw',
                                baseline=dict(mean_krw=-842588, median_krw=-905217,
                                              surplus_months=2, months=11,
                                              through='2026-07-29', source='synthetic baseline'),
                                target=dict(threshold_krw=0, consecutive_months=3),
                                window={'from': '2026-11', 'to': '2027-01'},
                                input='loops/inputs/monthly-cashflow.jsonl'),
                    auxiliary=['monthly_income_krw', 'loan_balance_krw'])

    def monthly_row(self, month, net=0, **changes):
        row = dict(month=month, income_krw=2000000 + net, expense_krw=2000000,
                   loan_repayment_krw=300000, loan_balance_krw=None, unit_input='만원',
                   recorded_at='2026-12-01T12:00:00+09:00', source='synthetic monthly total')
        row.update(changes)
        return row

    def monthly_input(self, rows):
        path = self.root / 'loops/inputs/monthly-cashflow.jsonl'
        path.parent.mkdir(exist_ok=True)
        path.write_text(''.join((row if isinstance(row, str) else json.dumps(row)) + '\n'
                                for row in rows))
        return path

    def objective_progress(self, rows, asof='2026-12-05T00:00:00+09:00', **knobs):
        self.monthly_input(rows)
        return self.aggregate_objective(yaml.safe_dump(self.objective_spec()), asof, **knobs)['progress']

    def test_objective_unset(self):
        content = 'status: unset\ndecided_at: null\nrevisit_after: null\nsource: null\n'
        result = self.aggregate_objective(content)
        self.assertEqual(result, dict(yaml.safe_load(content), revisit_days=28, decision_due=True,
                                      decision_due_reason='unset', progress=None))

    def test_objective_set_complete(self):
        content = yaml.safe_dump(self.objective_spec()).replace("'2026-10-21'", '2026-10-21').replace(
            "'2026-07-29'", '2026-07-29')
        result = self.aggregate_objective(content)
        self.assertFalse(result['decision_due'])
        self.assertEqual(result['decision_due_reason'], 'set')
        self.assertEqual(result['decided_at'], '2026-10-21')
        self.assertEqual(result['stage1']['baseline']['through'], '2026-07-29')
        self.assertEqual(result['auxiliary'], ['monthly_income_krw', 'loan_balance_krw'])
        self.assertEqual(result['revisit_days'], 28)

    def test_objective_set_incomplete(self):
        for fields in ('', 'stage1: null'):
            with self.subTest(fields=fields):
                result = self.aggregate_objective('status: set\n' + fields)
                self.assertTrue(result['decision_due'])
                self.assertEqual(result['decision_due_reason'], 'set_incomplete')

    def test_objective_deferred_before_revisit(self):
        result = self.aggregate_objective('status: deferred\nrevisit_after: 2026-10-20\n')
        self.assertFalse(result['decision_due'])
        self.assertEqual(result['decision_due_reason'], 'deferred_until_2026-10-20')

    def test_objective_deferred_revisit_day_kst(self):
        for asof, due in [('2026-10-18T15:00:00Z', False),
                          ('2026-10-19T08:59:59+09:00', False),
                          ('2026-10-19T00:00:00Z', True),
                          ('2026-10-20T00:00:00+09:00', True)]:
            with self.subTest(asof=asof):
                result = self.aggregate_objective('status: deferred\nrevisit_after: 2026-10-19\n', asof)
                self.assertIs(result['decision_due'], due)
                self.assertEqual(result['decision_due_reason'],
                                 'revisit_due' if due else 'deferred_until_2026-10-19')

    def test_objective_deferred_default_revisit(self):
        content = 'status: deferred\ndecided_at: 2026-09-22\nrevisit_after: null\n'
        for days, due, reason in ((28, False, 'deferred_until_2026-10-20'), (27, True, 'revisit_due')):
            with self.subTest(days=days):
                result = self.aggregate_objective(content, days=days)
                self.assertEqual(result['revisit_days'], days)
                self.assertEqual(result['decision_due'], due)
                self.assertEqual(result['decision_due_reason'], reason)

    def test_objective_deferred_without_date(self):
        result = self.aggregate_objective('status: deferred\n')
        self.assertTrue(result['decision_due'])
        self.assertEqual(result['decision_due_reason'], 'deferred_without_date')

    def test_objective_missing(self):
        self.assertIsNone(self.aggregate_objective(None))

    def test_objective_invalid(self):
        cases = [
            ('status: unknown', 'invalid_status'),
            ('status: [unset]', 'invalid_status'),
            ('status: [', 'invalid_yaml'),
            ('[]', 'invalid_mapping'), ('', 'invalid_mapping'),
            ('status: unset\ndecided_at: 2026-02-30', 'invalid_yaml'),
            ('status: unset\ndecided_at: "20261019"', 'invalid_decided_at'),
            ('status: deferred\ndecided_at: "bad"', 'invalid_decided_at'),
            ('status: deferred\nrevisit_after: "2026-1-01"', 'invalid_revisit_after'),
            ('status: unset\nextra: null', 'invalid_key'),
            ('status: unset\ndeadline: 2027-01-01', 'invalid_key'),
            ('status: unset\ntarget_monthly_nonlabor_net_cashflow_krw: 100', 'invalid_key'),
        ]
        for source in ('123', 'true', '[]', '{}', '!!binary YQ=='):
            cases.append(('status: unset\nsource: ' + source, 'invalid_source'))
        for content, code in cases:
            with self.subTest(content=content):
                result = self.aggregate_objective(content)
                self.assertEqual(set(result), {'error', 'decision_due', 'decision_due_reason'})
                self.assertEqual(result, dict(error=code, decision_due=True,
                                              decision_due_reason='invalid_objective'))

    def test_objective_nonserializable(self):
        module = load_module('objective_serialization_test',
                             self.root / 'loops/L0-weekly-review/aggregate.py')
        for days in ({28}, b'28'):
            with self.subTest(days=days):
                result = module.objective(self.root / 'loops/objective.yaml',
                                          stamp('2026-10-19T00:00:00+09:00'), days, 10)
                self.assertEqual(set(result), {'error', 'decision_due', 'decision_due_reason'})
                self.assertEqual(result, dict(error='invalid_format', decision_due=True,
                                              decision_due_reason='invalid_objective'))

    def test_objective_stage1_validation(self):
        changes = [
            ('stage1', []), ('stage1', 'monthly'), ('metric', 'income_krw'),
            ('target', None), ('target', []), ('window', None), ('window', []),
            ('threshold_krw', True), ('threshold_krw', False), ('threshold_krw', '0'),
            ('threshold_krw', 0.5), ('consecutive_months', 0),
            ('consecutive_months', True), ('consecutive_months', 1.5),
            ('consecutive_months', '3'), ('from', '2026-1'), ('from', '2026-13'),
            ('to', '2026-10'), ('to', None), ('input', '/tmp/monthly.jsonl'),
            ('input', '../monthly.jsonl'), ('input', 'loops/../monthly.jsonl'),
            ('input', 'loops-other/monthly.jsonl'), ('input', 'loops'), ('input', None),
        ]
        for field, value in changes:
            with self.subTest(field=field, value=value):
                spec = self.objective_spec()
                if field == 'stage1':
                    spec[field] = value
                elif field in ('threshold_krw', 'consecutive_months'):
                    spec['stage1']['target'][field] = value
                elif field in ('from', 'to'):
                    spec['stage1']['window'][field] = value
                else:
                    spec['stage1'][field] = value
                result = self.aggregate_objective(yaml.safe_dump(spec))
                self.assertTrue(result['decision_due'])
                self.assertEqual(result['decision_due_reason'], 'invalid_objective')
                self.assertIn('error', result)

    def test_objective_input_symlink_cannot_leave_loops(self):
        outside = self.root / 'outside-monthly.jsonl'
        outside.write_text(json.dumps(self.monthly_row('2026-11')) + '\n')
        inputs = self.root / 'loops/inputs'
        inputs.mkdir()
        (inputs / 'monthly-cashflow.jsonl').symlink_to(outside)
        result = self.aggregate_objective(yaml.safe_dump(self.objective_spec()))
        self.assertTrue(result['decision_due'])
        self.assertEqual(result['decision_due_reason'], 'invalid_objective')

    def test_objective_progress_missing_and_empty_input(self):
        for exists in (False, True):
            with self.subTest(exists=exists):
                if exists:
                    self.monthly_input([])
                result = self.aggregate_objective(yaml.safe_dump(self.objective_spec()))
                self.assertFalse(result['decision_due'])
                self.assertEqual(result['progress'], dict(
                    months=[dict(month=month, net_krw=None, meets=None)
                            for month in ('2026-11', '2026-12', '2027-01')],
                    consecutive_met=0, state='awaiting_input', final=False, overdue_months=[],
                    input_overdue=False, input_errors=[], auxiliary=[]))

    def test_objective_progress_on_track_includes_loan_once(self):
        progress = self.objective_progress([self.monthly_row('2026-11', 100000)])
        self.assertEqual(progress['months'][0], dict(month='2026-11', net_krw=100000, meets=True))
        self.assertEqual(progress['months'][1], dict(month='2026-12', net_krw=None, meets=None))
        self.assertEqual((progress['consecutive_met'], progress['state']), (1, 'on_track'))
        self.assertIs(progress['final'], False)
        self.assertIs(progress['input_overdue'], False)
        self.assertEqual(progress['input_errors'], [])

    def test_objective_progress_missed(self):
        progress = self.objective_progress([self.monthly_row('2026-11', -1)])
        self.assertEqual(progress['months'][0], dict(month='2026-11', net_krw=-1, meets=False))
        self.assertEqual((progress['consecutive_met'], progress['state']), (0, 'missed'))
        self.assertIs(progress['final'], True)
        self.assertIs(progress['input_overdue'], False)

    def test_objective_progress_achieved(self):
        progress = self.objective_progress([self.monthly_row(month, net) for month, net in
                                           [('2026-11', 0), ('2026-12', 1), ('2027-01', 10000)]],
                                          '2027-02-11T00:00:00+09:00')
        self.assertEqual((progress['consecutive_met'], progress['state']), (3, 'achieved'))
        self.assertIs(progress['final'], True)
        self.assertIs(progress['input_overdue'], False)
        self.assertEqual(progress['overdue_months'], [])
        self.assertTrue(all(month['meets'] for month in progress['months']))

    def test_objective_progress_consecutive_starts_at_window_start(self):
        cases = [(['2026-12', '2027-01'], 0), (['2026-11', '2027-01'], 1)]
        for months, consecutive in cases:
            with self.subTest(months=months):
                progress = self.objective_progress([self.monthly_row(month) for month in months],
                                                  '2026-12-05T00:00:00+09:00')
                self.assertEqual(progress['consecutive_met'], consecutive)
                self.assertEqual(progress['state'], 'on_track')

    def test_objective_progress_nonzero_threshold(self):
        spec = self.objective_spec()
        spec['stage1']['target']['threshold_krw'] = -10000
        self.monthly_input([self.monthly_row('2026-11', -10000)])
        result = self.aggregate_objective(yaml.safe_dump(spec), '2026-12-05T00:00:00+09:00')
        self.assertEqual(result['progress']['months'][0]['meets'], True)
        self.assertEqual(result['progress']['state'], 'on_track')

    def test_objective_progress_last_valid_correction_wins(self):
        progress = self.objective_progress([
            self.monthly_row('2026-11', -50000),
            self.monthly_row('2026-11', 0, recorded_at='2026-11-30T01:00:00Z'),
            self.monthly_row('2026-11', -50000, income_krw=True),
        ])
        self.assertEqual(progress['months'][0]['net_krw'], 0)
        self.assertEqual((progress['consecutive_met'], progress['state']), (1, 'on_track'))
        self.assertEqual(progress['input_errors'], [3])

    def test_objective_progress_invalid_input_rows(self):
        invalid = ['{broken', '[]', 'null', 'true']
        for field, value in [('month', '2026-13'), ('month', '202611'),
                             ('income_krw', True), ('income_krw', 1.5),
                             ('expense_krw', False), ('expense_krw', '2000000'),
                             ('loan_repayment_krw', True), ('loan_repayment_krw', None),
                             ('loan_balance_krw', False), ('loan_balance_krw', 1.5),
                             ('unit_input', '원'), ('unit_input', 10000),
                             ('recorded_at', '2026-12-01'), ('recorded_at', 'invalid'),
                             ('recorded_at', None), ('source', 1), ('source', None)]:
            row = self.monthly_row('2026-11')
            row[field] = value
            invalid.append(row)
        for field in self.monthly_row('2026-11'):
            row = self.monthly_row('2026-11')
            del row[field]
            invalid.append(row)
        progress = self.objective_progress(invalid + [self.monthly_row('2026-11')])
        self.assertEqual(progress['input_errors'], list(range(1, len(invalid) + 1)))
        self.assertEqual(progress['months'][0]['net_krw'], 0)
        self.assertEqual(progress['state'], 'on_track')

    def test_objective_progress_auxiliary_recent_recorded_months(self):
        progress = self.objective_progress([
            self.monthly_row('2026-10', income_krw=100, loan_balance_krw=1000),
            self.monthly_row('2026-07', income_krw=50, loan_balance_krw=1500),
            self.monthly_row('2026-09', income_krw=90, loan_balance_krw=1100),
            self.monthly_row('2026-08', income_krw=80, loan_balance_krw=1200),
            self.monthly_row('2026-09', income_krw=95, loan_balance_krw=None),
        ])
        self.assertEqual(progress['state'], 'awaiting_input')
        self.assertEqual(progress['auxiliary'], [
            dict(month='2026-08', income_krw=80, loan_balance_krw=1200),
            dict(month='2026-09', income_krw=95, loan_balance_krw=None),
            dict(month='2026-10', income_krw=100, loan_balance_krw=1000),
        ])

    def test_objective_progress_grace_boundary_in_kst(self):
        for asof, overdue in [('2026-12-10T14:59:59Z', False),
                              ('2026-12-10T15:00:00Z', False),
                              ('2026-12-10T23:59:59Z', False),
                              ('2026-12-11T00:00:00Z', True)]:
            with self.subTest(asof=asof):
                progress = self.objective_progress([], asof)
                self.assertEqual(progress['state'], 'awaiting_input')
                self.assertIs(progress['final'], False)
                self.assertIs(progress['input_overdue'], overdue)
                self.assertEqual(progress['overdue_months'],
                                 ['2026-11'] if overdue else [])

    def test_objective_progress_nondefault_grace_knob(self):
        spec = yaml.safe_load((HERE / 'L0-weekly-review/spec.yaml').read_text())
        self.assertEqual(spec['knobs']['monthly_input_grace_days'], 10)
        for asof, overdue in [('2026-12-03T23:59:59+09:00', False),
                              ('2026-12-04T00:00:00+09:00', False),
                              ('2026-12-04T08:59:59+09:00', False),
                              ('2026-12-04T09:00:00+09:00', True)]:
            with self.subTest(asof=asof):
                progress = self.objective_progress([], asof, grace_days=3)
                self.assertEqual(progress['state'], 'awaiting_input')
                self.assertIs(progress['final'], False)
                self.assertIs(progress['input_overdue'], overdue)
                self.assertEqual(progress['overdue_months'], ['2026-11'] if overdue else [])

    def test_objective_progress_missed_and_input_overdue_coexist(self):
        progress = self.objective_progress([self.monthly_row('2026-12', -1)],
                                          '2027-02-11T09:00:00+09:00')
        self.assertEqual(progress['state'], 'missed')
        self.assertIs(progress['final'], True)
        self.assertIs(progress['input_overdue'], True)
        self.assertEqual(progress['overdue_months'], ['2026-11', '2027-01'])
        self.assertEqual(progress['months'][1]['meets'], False)
        result = self.aggregate_objective(yaml.safe_dump(self.objective_spec()),
                                          '2027-02-11T09:00:00+09:00')
        self.assertFalse(result['decision_due'])
        self.assertEqual(result['decision_due_reason'], 'set')

    def test_objective_progress_on_track_and_input_overdue_coexist(self):
        progress = self.objective_progress([self.monthly_row('2026-11')],
                                          '2027-01-11T09:00:00+09:00')
        self.assertEqual(progress['state'], 'on_track')
        self.assertIs(progress['final'], False)
        self.assertIs(progress['input_overdue'], True)
        self.assertEqual(progress['overdue_months'], ['2026-12'])

    def test_l0_real_objective_no_models(self):
        content = (HERE / 'objective.yaml').read_text()
        self.assertEqual((self.root / 'loops/objective.yaml').read_text(), content)
        result = self.execute('L0-weekly-review', '2026-10-21')
        self.assertEqual(result.returncode, 0, result.stderr)
        aggregate = json.loads((self.root / 'loops/L0-weekly-review/runs/2026-10-21/aggregate.json').read_text())
        objective = aggregate['objective']
        self.assertEqual((objective['status'], objective['decision_due_reason']), ('set', 'set'))
        self.assertIs(objective['decision_due'], False)
        self.assertEqual(objective['stage1']['target'], dict(threshold_krw=0, consecutive_months=3))
        self.assertEqual(objective['progress']['state'], 'awaiting_input')
        self.assertEqual((self.root / 'loops/objective.yaml').read_text(), content)

    def test_objective_prompt_rules(self):
        prompt = (HERE / 'L0-weekly-review/prompts/propose.md').read_text()
        for text in ('objective.decision_due', '## 결정 요청 1', 'false이면 목표 결정 요청을 만들지 않는다',
                     '이 판단을 스스로 다시 하지 않는다', 'invalid_objective', '목표 파일 형식 오류, 확인 필요',
                     '직접 입력', '월 재무 점검 후 결정', '(3) 보류', '추천은 근거와 함께 하나만',
                     '각 선택의 결과에', '일 뒤까지 다시 묻지 않는다', 'objective.revisit_days', 'deferred_without_date',
                     '같은 결정 요청을 반복하지 말고',
                     '보류 날짜가 기록되지 않음. objective.yaml 의 decided_at 또는 revisit_after 확인 필요'):
            self.assertIn(text, prompt)

    def test_objective_progress_prompt_rules(self):
        prompt = (HERE / 'L0-weekly-review/prompts/propose.md').read_text()
        for text in ('objective.decision_due가 false이고 objective.progress가 있으면',
                     '"목표 지표 변화"', 'stage1.target', 'stage1.window',
                     'progress.months', 'progress.consecutive_met',
                     '창 안 입력이 하나도 없으면 상태만 적고 수치를 만들지 않는다',
                     'progress.state가 missed이면 progress.months에서 meets가 false인 월이 어느 달인지 적는다',
                     'progress.final이 true인 missed·achieved는 해당 창의 최종 목표 상태다',
                     '목표 상태(progress.state)와 입력 지연 알림(progress.input_overdue)을 둘 다 적는다',
                     'objective.progress.input_overdue가 true이면 progress.overdue_months의 각 월',
                     '"<월> 월 숫자 입력이 없음"이라는 알림 문장 한 줄',
                     '입력 지연 알림으로 목표 상태를 대체하지 않는다',
                     '같은 내용을 결정 요청으로 만들지 않는다',
                     '모의운용 성과를 목표 진행으로 쓰지 않는다'):
            self.assertIn(text, prompt)
        self.assertNotIn('progress.state가 input_overdue', prompt)

    def test_l0_aggregate_nulls_and_rate(self):
        ledger = [dict(run_id=str(i), started=f'2026-10-{9+i:02}T17:00:00+09:00', ended='2026-10-12T17:30:00+09:00', status=status, unattended=unattended,
                       escalation=escalation, metric_delta=None) for i, (status, unattended, escalation) in enumerate([
                           ('ok', True, None), ('skipped', True, None), ('failed', True, {'level': 'D1'}), ('ok', False, None)])]
        (self.home / 'ledger.jsonl').write_text(''.join(json.dumps(r) + '\n' for r in ledger))
        self.assertEqual(self.execute('L0-weekly-review').returncode, 0)
        aggregate = json.loads((self.root / 'loops/L0-weekly-review/runs/2026-10-13/aggregate.json').read_text())
        self.assertEqual(aggregate['objective']['status'], 'set')
        self.assertIs(aggregate['objective']['decision_due'], False)
        self.assertEqual(aggregate['objective']['decision_due_reason'], 'set')
        l1, l0 = aggregate['loops']['L1-pt-observe'], aggregate['loops']['L0-weekly-review']
        self.assertEqual(l1['runs'], 4)
        self.assertEqual(l1['scheduled_runs'], 0)
        self.assertEqual(l1['unattended_completed'], 0)
        self.assertIsNone(l1['unattended_completion_rate'])
        self.assertEqual(l1['escalations'], {'D1': 1, 'D2': 0})
        self.assertIsNone(l1['tokens'])
        self.assertIsNone(l1['verify_disagreement_rate'])
        self.assertIsNone(l1['model_calls'])
        self.assertIsNone(l0['runs'])
        self.assertEqual(l0['scheduled_runs'], 0)
        self.assertEqual(l0['unattended_completed'], 0)
        self.assertIsNone(l0['unattended_completion_rate'])
        self.assertIsNone(l0['metric_delta'])
        self.assertEqual(self.ledger('L0-weekly-review')[0]['status'], 'skipped')
        self.assertEqual(self.ledger(), ledger)

    def completion_result(self, rows, end='2026-10-19T09:00:00+09:00', days=7,
                          observation_time='09:00:00'):
        home = self.root / 'loops/L0-weekly-review'
        spec = yaml.safe_load((home / 'spec.yaml').read_text())
        spec['knobs']['aggregate_days'] = days
        spec['knobs']['observation_time'] = observation_time
        (home / 'spec.yaml').write_text(yaml.safe_dump(spec))
        (self.home / 'ledger.jsonl').write_text(''.join(json.dumps(r) + '\n' for r in rows))
        module = load_module('completion_test', home / 'aggregate.py')
        module.aggregate(home, home / 'runs/test', end)
        return json.loads((home / 'runs/test/aggregate.json').read_text())['loops']

    def week_rows(self):
        rows = [dict(run_id='manual', started='2026-10-13T06:10:00+09:00',
                     ended='2026-10-13T06:11:00+09:00', status='ok', unattended=False)]
        for day in range(13, 19):
            at = f'2026-10-{day}T17:45:00+09:00'
            rows.append(dict(run_id=str(day), started=at, ended=at, unattended=True,
                             status='ok' if day < 17 else 'skipped',
                             reason=None if day < 17 else 'no_new_session'))
        return rows

    def assert_completion(self, data, scheduled, excluded, completed, rate):
        self.assertEqual(data['scheduled_runs'], scheduled)
        self.assertEqual(data['excluded_no_session'], excluded)
        self.assertEqual(data['denominator'], scheduled - excluded)
        self.assertGreaterEqual(data['denominator'], 0)
        self.assertLessEqual(data['unattended_completed'], data['denominator'])
        self.assertEqual(data['unattended_completed'], completed)
        self.assertEqual(data['unattended_completion_rate'], rate)
        self.assertNotIn('expected_runs', data)
        self.assertEqual(data['completion_definition'], '무인 완료율 = 무인으로 측정까지 끝난 회차(ok, escalated) / (타이머 등록 후 예정 회차 - 장 없는 날 skipped(no_new_session) 회차). 수동 회차 제외. 2026-10-19 사용자 결정')

    def test_completion_first_week_and_l0_end_slot_excluded(self):
        result = self.completion_result(self.week_rows())
        self.assert_completion(result['L1-pt-observe'], 6, 2, 4, 1.0)
        self.assert_completion(result['L0-weekly-review'], 0, 0, 0, None)

    def test_completion_l0_previous_week_escalated(self):
        home = self.root / 'loops/L0-weekly-review'
        row = dict(run_id='weekly', started='2026-10-19T09:00:00+09:00',
                   ended='2026-10-19T09:01:00+09:00', status='escalated',
                   unattended=True)
        (home / 'ledger.jsonl').write_text(json.dumps(row) + '\n')
        current = self.completion_result([])
        self.assert_completion(current['L0-weekly-review'], 0, 0, 0, None)
        result = self.completion_result([], end='2026-10-26T09:00:00+09:00')
        self.assert_completion(result['L0-weekly-review'], 1, 0, 1, 1.0)

    def test_aggregate_window_anchors_to_latest_observation_time(self):
        cases = [
            ('2026-10-26T09:00:00+09:00', '09:00:00', '2026-10-26T09:00:00+09:00'),
            ('2026-11-09T09:00:02.7+09:00', '09:00:00', '2026-11-09T09:00:00+09:00'),
            ('2026-10-26T08:00:00+09:00', '09:00:00', '2026-10-25T09:00:00+09:00'),
            ('2026-10-25T23:00:00Z', '09:00:00', '2026-10-25T09:00:00+09:00'),
            ('2026-10-26T00:00:00.54Z', '09:00:00', '2026-10-26T09:00:00+09:00'),
            ('2026-10-26T09:00:03+09:00', '10:15:30', '2026-10-25T10:15:30+09:00'),
            ('2026-10-26T10:15:31+09:00', '10:15:30', '2026-10-26T10:15:30+09:00'),
        ]
        for asof, observation_time, end in cases:
            with self.subTest(asof=asof, observation_time=observation_time):
                self.completion_result([], end=asof, days=3, observation_time=observation_time)
                data = json.loads((self.root / 'loops/L0-weekly-review/runs/test/aggregate.json').read_text())
                self.assertEqual(data['asof'], stamp(asof).isoformat())
                self.assertEqual(data['end'], end)
                self.assertEqual(data['start'], (stamp(end) - timedelta(days=3)).isoformat())

    def test_completion_l0_delayed_weekly_start(self):
        home = self.root / 'loops/L0-weekly-review'
        for day in ('2026-10-26', '2026-11-02', '2026-11-09'):
            end = stamp(day + 'T09:00:00+09:00')
            started = end - timedelta(days=7) + timedelta(seconds=.34)
            row = dict(run_id='weekly', started=started.isoformat(),
                       ended=(started + timedelta(minutes=1)).isoformat(),
                       status='escalated', unattended=True)
            (home / 'ledger.jsonl').write_text(json.dumps(row) + '\n')
            for delay in (.54, 3):
                with self.subTest(day=day, delay=delay):
                    result = self.completion_result([], end=(end + timedelta(seconds=delay)).isoformat())
                    self.assert_completion(result['L0-weekly-review'], 1, 0, 1, 1.0)

    def test_completion_l1_delayed_asof_matches_previous_window(self):
        home = self.root / 'loops/L0-weekly-review'
        module = load_module('completion_previous_window', home / 'aggregate.py')
        config = yaml.safe_load((self.root / 'loops/registry.yaml').read_text())['loops']['L1-pt-observe']
        rows = self.week_rows()
        for day, scheduled, completed in [('2026-10-19', 6, 4), ('2026-10-26', 7, 5)]:
            if day == '2026-10-26':
                rows = [dict(row, **{field: (stamp(row[field]) + timedelta(days=7)).isoformat()
                                    for field in ('started', 'ended')}) for row in rows]
                rows.append(dict(rows[1], run_id='19', started='2026-10-19T17:45:00+09:00',
                                 ended='2026-10-19T17:45:00+09:00'))
            end = stamp(day + 'T09:00:00+09:00')
            anchored = self.completion_result(rows, end=end.isoformat())['L1-pt-observe']
            for delay in (.54, 3):
                with self.subTest(day=day, delay=delay):
                    asof = end + timedelta(seconds=delay)
                    result = self.completion_result(rows, end=asof.isoformat())['L1-pt-observe']
                    previous = module.completion(self.home / 'ledger.jsonl', config,
                                                 asof - timedelta(days=7), asof)
                    self.assertEqual({key: result[key] for key in previous}, previous)
                    self.assertEqual(result, anchored)
                    self.assert_completion(result, scheduled, 2, completed, 1.0)

    def test_aggregate_counts_and_operating_use_anchored_half_open_window(self):
        times = ['2026-10-19T08:59:59+09:00', '2026-10-19T09:00:00+09:00',
                 '2026-10-26T08:59:59+09:00', '2026-10-26T09:00:00+09:00',
                 '2026-10-26T09:00:01+09:00']
        rows = [dict(run_id=str(i), started=at, ended=at, unattended=True,
                     status='escalated', escalation={'level': 'D1' if i == 1 else 'D2'},
                     metric_delta={'sample': i}) for i, at in enumerate(times)]
        measures = [dict(ts=at, loop='L1-pt-observe', run_id=str(i),
                         model_calls=i + 1, tokens=10 * (i + 1), runtime_seconds=i + .5,
                         verify_disagreed=i == 1) for i, at in enumerate(times)]
        (self.root / 'metrics/operating.jsonl').write_text(''.join(json.dumps(r) + '\n' for r in measures))
        result = self.completion_result(rows, end='2026-10-26T09:00:03+09:00')['L1-pt-observe']
        self.assertEqual(result['runs'], 2)
        self.assertEqual(result['statuses'], {'escalated': 2})
        self.assertEqual(result['escalations'], {'D1': 1, 'D2': 1})
        self.assertEqual(result['model_calls'], 5)
        self.assertEqual(result['tokens'], 50)
        self.assertEqual(result['runtime_seconds'], 4)
        self.assertEqual(result['verify_disagreement_rate'], .5)
        self.assertEqual(result['metric_delta'], {'sample': 2})
        # A matching run does not admit an operating measurement at/after the anchor.
        for ts in times[-2:]:
            with self.subTest(ts=ts):
                measures[2]['ts'] = ts
                (self.root / 'metrics/operating.jsonl').write_text(
                    ''.join(json.dumps(r) + '\n' for r in measures))
                result = self.completion_result(rows, end='2026-10-26T09:00:03+09:00')['L1-pt-observe']
                self.assertEqual(result['runs'], 2)
                for field in ('model_calls', 'tokens', 'runtime_seconds', 'verify_disagreement_rate'):
                    self.assertIsNone(result[field])

    def test_completion_missed_day(self):
        rows = [r for r in self.week_rows() if r['run_id'] != '16']
        self.assert_completion(self.completion_result(rows)['L1-pt-observe'], 6, 2, 3, .75)

    def test_completion_statuses(self):
        for status, reason, completed in [('failed', None, 3), ('escalated', None, 4),
                ('skipped', 'halted', 3), ('ok', 'halted', 4),
                ('skipped', 'report_not_generated', 4)]:
            with self.subTest(status=status, reason=reason):
                rows = self.week_rows()
                rows[3].update(status=status, reason=reason)
                self.assert_completion(self.completion_result(rows)['L1-pt-observe'],
                                       6, 2, completed, completed / 4)

    def test_completion_registration_manual_and_kst_duplicates(self):
        rows = self.week_rows()
        for status, reason in [('ok', None), ('skipped', 'no_new_session')]:
            rows.append(dict(rows[0], unattended=True, status=status, reason=reason))
            rows.append(dict(rows[1], started='2026-10-19T08:00:00+09:00',
                             ended='2026-10-19T08:01:00+09:00', unattended=False,
                             status=status, reason=reason))
        rows.extend([dict(rows[1], started='2026-10-13T08:45:00Z'),
                     dict(rows[-3], started='2026-10-17T08:45:00Z',
                          status='skipped', reason='no_new_session', unattended=True)])
        self.assert_completion(self.completion_result(rows)['L1-pt-observe'], 6, 2, 4, 1.0)

    def test_completion_window_uses_started_and_exclusive_end(self):
        rows = self.week_rows()
        rows[1]['started'] = '2026-10-12T08:59:59+09:00'
        rows[2]['started'] = '2026-10-19T09:00:01+09:00'
        rows[3]['ended'] = '2026-10-19T10:00:00+09:00'
        rows[4]['started'] = '2026-10-19T09:00:00+09:00'
        self.assert_completion(self.completion_result(rows)['L1-pt-observe'], 6, 2, 1, .25)
        rows = [dict(rows[4], started='2026-10-16T09:00:00+09:00')]
        self.assert_completion(self.completion_result(rows, days=3)['L1-pt-observe'], 3, 0, 1, 1/3)

    def test_completion_empty_ledger_and_before_registration(self):
        self.assert_completion(self.completion_result([])['L1-pt-observe'], 6, 0, 0, 0.0)
        result = self.completion_result([], end='2026-10-13T08:50:00+09:00')
        self.assert_completion(result['L1-pt-observe'], 0, 0, 0, None)

    def test_completion_slot_end_boundary(self):
        for end, scheduled, completed, rate in [
                ('2026-10-13T17:44:59+09:00', 0, 0, None),
                ('2026-10-13T17:45:00+09:00', 0, 0, None),
                ('2026-10-13T17:45:01+09:00', 0, 0, None),
                ('2026-10-14T08:59:59+09:00', 0, 0, None),
                ('2026-10-14T09:00:00+09:00', 1, 1, 1.0),
                ('2026-10-14T09:00:01+09:00', 1, 1, 1.0)]:
            with self.subTest(end=end):
                result = self.completion_result(self.week_rows(), end=end)
                self.assert_completion(result['L1-pt-observe'], scheduled, 0, completed, rate)

    def test_completion_same_day_priority(self):
        for status, excluded, completed in [('ok', 2, 4), ('failed', 3, 3)]:
            for reverse in (False, True):
                with self.subTest(status=status, reverse=reverse):
                    rows = self.week_rows()
                    rows[3]['status'] = status
                    rows.append(dict(rows[3], status='skipped', reason='no_new_session'))
                    if reverse:
                        rows.reverse()
                    result = self.completion_result(rows)['L1-pt-observe']
                    self.assert_completion(result, 6, excluded, completed,
                                           completed / (6 - excluded))

    def test_completion_runs_on_date_without_window_slot_are_ignored(self):
        for status, reason in [('ok', None), ('skipped', 'no_new_session')]:
            with self.subTest(status=status):
                outside = dict(self.week_rows()[1], started='2026-10-19T08:00:00+09:00',
                               ended='2026-10-19T08:01:00+09:00', status=status, reason=reason)
                result = self.completion_result(self.week_rows() + [outside])
                self.assert_completion(result['L1-pt-observe'], 6, 2, 4, 1.0)
                empty = self.completion_result([outside], days=.1)
                self.assert_completion(empty['L1-pt-observe'], 0, 0, 0, None)

    def test_completion_started_at_end_counts_only_in_next_window(self):
        # The date has a slot in this window: exclusion must come from started == end.
        boundary = '2026-10-15T18:00:00+09:00'
        row = dict(self.week_rows()[1], started=boundary, ended=boundary)
        current = self.completion_result([row], end=boundary, days=1, observation_time='18:00:00')
        self.assert_completion(current['L1-pt-observe'], 1, 0, 0, 0.0)
        # The next weekly window includes the boundary date's slot.
        boundary = '2026-10-19T09:00:00+09:00'
        row = dict(row, started=boundary, ended=boundary)
        self.assert_completion(self.completion_result([row])['L1-pt-observe'], 6, 0, 0, 0.0)
        following = self.completion_result([row], end='2026-10-26T09:00:00+09:00')
        self.assert_completion(following['L1-pt-observe'], 7, 0, 1, 1/7)

    def test_completion_uses_kst_date_across_utc_midnight(self):
        rows = self.week_rows()
        rows[2]['status'] = 'failed'
        rows.append(dict(rows[1], started='2026-10-13T16:00:00Z'))
        self.assert_completion(self.completion_result(rows)['L1-pt-observe'], 6, 2, 4, 1.0)

    def test_completion_start_minus_second_before_registration_is_ignored(self):
        before = dict(self.week_rows()[1], started='2026-10-12T08:59:59+09:00')
        result = self.completion_result([before])
        self.assert_completion(result['L1-pt-observe'], 6, 0, 0, 0.0)

    def test_completion_all_slots_excluded_has_zero_denominator(self):
        rows = [dict(row, status='skipped', reason='no_new_session')
                for row in self.week_rows()[1:]]
        self.assert_completion(self.completion_result(rows)['L1-pt-observe'], 6, 6, 0, None)

    def test_aggregate_only_incomplete_runs(self):
        row = dict(run_id='failed', started='2026-10-12T17:00:00+09:00',
                   ended='2026-10-12T17:30:00+09:00', status='failed', unattended=True)
        (self.home / 'ledger.jsonl').write_text(json.dumps(row) + '\n')
        self.assertEqual(self.execute('L0-weekly-review').returncode, 0)
        data = json.loads((self.root / 'loops/L0-weekly-review/runs/2026-10-13/aggregate.json').read_text())['loops']['L1-pt-observe']
        self.assertEqual(data['unattended_completed'], 0)
        self.assertIsNone(data['unattended_completion_rate'])

    def test_spec_description_and_baseline_limits(self):
        fields = {'id', 'purpose', 'owner', 'cadence', 'inputs', 'allowed_actions',
                  'success_metric', 'health_metrics', 'escalate_when', 'stop_when', 'review'}
        for loop in ('L1-pt-observe', 'L0-weekly-review'):
            spec = yaml.safe_load((self.root / 'loops' / loop / 'spec.yaml').read_text())
            self.assertTrue(fields <= spec.keys())
            self.assertEqual(spec['id'], loop)
            self.assertNotIn('schedule', spec)
            self.assertEqual(spec['knobs']['max_acts_without_outcome'], 3)

    def test_aggregate_sums_and_outbox(self):
        self.execute()
        ledger_path = self.home / 'ledger.jsonl'
        ledger = self.ledger()[0]
        ledger['ended'] = '2026-10-13T17:30:00+09:00'
        ledger_path.write_text(json.dumps(ledger) + '\n')
        operating_path = self.root / 'metrics/operating.jsonl'
        operating = json.loads(operating_path.read_text())
        operating.update(ts=ledger['ended'], model_calls=2, tokens=19,
                         runtime_seconds=3.5, verify_disagreed=True)
        operating_path.write_text(json.dumps(operating) + '\n')
        self.execute('L0-weekly-review', '2026-10-14')
        data = json.loads((self.root / 'loops/L0-weekly-review/runs/2026-10-14/aggregate.json').read_text())
        l1 = data['loops']['L1-pt-observe']
        self.assertEqual(l1['model_calls'], 2)
        self.assertEqual(l1['tokens'], 19)
        self.assertEqual(l1['runtime_seconds'], 3.5)
        self.assertEqual(l1['verify_disagreement_rate'], 1)
        self.assertEqual(l1['metric_delta'], ledger['metric_delta'])
        self.assertNotIn('pending_outbox', data)
        spec = yaml.safe_load((self.home / 'spec.yaml').read_text())
        self.assertEqual(l1['spec'], {k: spec[k] for k in ('purpose', 'success_metric', 'knobs')})

    def test_journal_byte_array(self):
        collect = load_module('collect_test', self.home / 'collect.py')
        row = self.rows[-1]
        from lib.common import stamp
        microseconds = int(stamp(row['run']).timestamp() * 1_000_000)
        output = json.dumps({'MESSAGE': list(json.dumps(row['msg']).encode()), '__REALTIME_TIMESTAMP': str(microseconds)})
        with patch.object(collect, 'process', return_value=(0, output)) as call:
            collect.collect(self.home, self.home / 'runs/byte-test', '2026-10-13T17:30:00+09:00')
        self.assertEqual(json.loads((self.home / 'runs/byte-test/input.json').read_text()), row['msg'])
        self.assertIn('journalctl', call.call_args.args[0])
        self.assertIn('--all', call.call_args.args[0])

    def test_journal_parser_string_and_bytes(self):
        collect = load_module('collect_parser', self.home / 'collect.py')
        from lib.common import stamp
        row = self.rows[-1]
        moment = stamp(row['run'])
        message = json.dumps(dict(row['msg'], note='합성' * 5000), ensure_ascii=False)
        for value in (message, list(message.encode('utf-8'))):
            with self.subTest(kind=type(value).__name__):
                line = json.dumps(dict(MESSAGE=value, SYSLOG_IDENTIFIER='python',
                                       __REALTIME_TIMESTAMP=str(int(moment.timestamp() * 1_000_000))))
                self.assertEqual(collect.parse_journal_line(line, moment.tzinfo),
                                 (moment, json.loads(message)))

    def test_journal_collection_skips_invalid_json_messages(self):
        collect = load_module('collect_test', self.home / 'collect.py')
        entries = []
        for row in self.rows:
            timestamp = str(int(stamp(row['run']).timestamp() * 1_000_000))
            for message in ('{not json', json.dumps(row['msg']), "{'not': 'json'}"):
                entries.append(json.dumps(dict(MESSAGE=message, SYSLOG_IDENTIFIER='python',
                                               __REALTIME_TIMESTAMP=timestamp)))
        run = self.home / 'runs/invalid-json-test'
        with patch.object(collect, 'process', return_value=(0, '\n'.join(entries))):
            collect.collect(self.home, run, '2026-10-13T17:30:00+09:00')
        self.assertEqual(json.loads((run / 'input.json').read_text()), self.rows[-1]['msg'])
        sessions = json.loads((run / 'sessions.json').read_text())
        self.assertEqual([session['run'] for session in sessions],
                         [row['run'] for row in self.rows])

    def test_journal_parser_python_null_fails(self):
        collect = load_module('collect_parser', self.home / 'collect.py')
        with self.assertRaisesRegex(RuntimeError, '^journal_message_truncated$'):
            collect.parse_journal_line('{"MESSAGE": null, "SYSLOG_IDENTIFIER": "python"}', None)

    def test_journal_parser_skips_systemd_and_non_messages(self):
        collect = load_module('collect_parser', self.home / 'collect.py')
        for identifier, message in [('systemd', 'Starting paper league...'),
                                    ('systemd', 'Finished paper league.'),
                                    ('systemd', None), ('other', None),
                                    ('python', 42), ('python', {}), ('python', False)]:
            with self.subTest(identifier=identifier, message=message):
                line = json.dumps(dict(SYSLOG_IDENTIFIER=identifier, MESSAGE=message))
                self.assertIsNone(collect.parse_journal_line(line, None))

    def test_journal_collection_null_fails_without_output(self):
        collect = load_module('collect_test', self.home / 'collect.py')
        output = '{"MESSAGE": null, "SYSLOG_IDENTIFIER": "python"}'
        run = self.home / 'runs/null-test'
        with patch.object(collect, 'process', return_value=(0, output)):
            with self.assertRaisesRegex(RuntimeError, '^journal_message_truncated$'):
                collect.collect(self.home, run, '2026-10-13T17:30:00+09:00')
        self.assertFalse(run.exists())

    def test_state_boundary_streak(self):
        rows = [json.loads(line) for line in (self.home / 'tests/fixtures/zero-fills-streak.jsonl').read_text().splitlines()]
        for row in rows:
            self.fixture([row])
            self.execute('L1-pt-observe', row['run'][:10])
        self.assertIn('zero_fills_streak', [a['code'] for a in self.check()['anomalies']])

    def test_persisted_regression_on_older_input(self):
        self.execute()
        self.fixture(self.rows[:-1])
        self.execute()
        self.assertIn('session_regression', [a['code'] for a in self.check()['anomalies']])

    def test_escalation_evidence_survives_rerun(self):
        self.fixture([])
        box = self.anomaly('input_missing')
        evidence = self.root / 'loops/outbox' / (box['run_id'] + '.json')
        before = evidence.read_bytes()
        self.assertEqual(box['detail'], {k: self.check()[k] for k in ('anomalies', 'metrics')})
        self.assertNotIn('evidence_path', box)
        self.assertTrue(box['created'].endswith('+09:00'))
        self.fixture(self.rows)
        self.execute()
        self.assertEqual(evidence.read_bytes(), before)
        self.assertEqual(list(self.home.glob('runs/**/evidence-*')), [])
        self.assertEqual(self.check()['anomalies'], [])

    def test_skipped_does_not_increment_no_outcome(self):
        self.execute()
        state = json.loads((self.home / 'state.json').read_text())
        state['acts_without_outcome'] = 2
        write(self.home / 'state.json', state)
        self.execute()
        self.assertEqual(json.loads((self.home / 'state.json').read_text())['acts_without_outcome'], 2)

    def test_invalid_model_verdict_fails(self):
        import importlib.machinery
        loader = importlib.machinery.SourceFileLoader('runner_invalid', str(self.root / 'bin/polestar-run'))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        runner = importlib.util.module_from_spec(spec)
        with patch.dict(os.environ, {'POLESTAR_ROOT': str(self.root)}):
            loader.exec_module(runner)
        from argparse import Namespace
        args = Namespace(loop='L0-weekly-review', date='2026-10-13', no_models=False, manual=False, input_file=None)
        result = dict(ok=True, text='VERDICT: execute\nignored instruction', tokens=None, seconds=0, exit=0, error=None)
        with patch.object(runner.models, 'call_claude', return_value=result), patch.object(runner.models, 'call_agy') as reviewer:
            self.assertEqual(runner.run(args, self.root / 'loops/L0-weekly-review', '0.1.0'), 1)
            reviewer.assert_not_called()
        self.assertEqual(self.ledger('L0-weekly-review')[0]['verdict'], 'invalid')
        self.assertEqual(list((self.root / 'loops/outbox').glob('*.json')), [])

    def test_model_limit_and_weekly_schedule(self):
        from datetime import timedelta
        from lib.common import stamp
        for item in self.rows:
            item['run'] = (stamp(item['run']) + timedelta(days=3)).isoformat()
        self.fixture(self.rows)
        self.knobs(max_model_calls=0)
        cmd = [str(self.root / 'bin/polestar-run'), 'L1-pt-observe', '--date', '2026-10-16', '--input-file', str(self.input)]
        self.assertEqual(subprocess.run(cmd, env=self.env, capture_output=True).returncode, 0)
        row = self.ledger()[0]
        check = json.loads((self.home / 'runs/2026-10-16/check.json').read_text())
        self.assertEqual(check['anomalies'], [])
        self.assertEqual(row['status'], 'ok')
        self.assertEqual([(s['name'], s['skipped'], s['reason']) for s in row['steps'][2:]],
                         [('analyze', True, 'condition'), ('verify', True, 'max_model_calls')])
        self.assertEqual(json.loads((self.root / 'metrics/operating.jsonl').read_text())['model_calls'], 0)

    def model_run(self, loop, report, review='VERDICT: agree'):
        import importlib.machinery
        from argparse import Namespace
        loader = importlib.machinery.SourceFileLoader('runner_fix3', str(self.root / 'bin/polestar-run'))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        runner = importlib.util.module_from_spec(spec)
        with patch.dict(os.environ, {'POLESTAR_ROOT': str(self.root)}):
            loader.exec_module(runner)
        args = Namespace(loop=loop, date='2026-10-13', no_models=False, manual=False, input_file=str(self.input))
        def local_process(argv, cwd, timeout, prompt):
            if 'claude' in argv[2]:
                return 0, json.dumps({'result': report})
            return 0, json.dumps({'status': 'SUCCESS', 'response': review})
        with patch.object(runner.models, 'process', side_effect=local_process):
            return runner.run(args, self.root / 'loops' / loop, '0.1.0')

    def test_decision_request_heading_suffixes_and_limit(self):
        report = 'VERDICT: report_ready\n## 결정 요청 1: 유지?\n## 결정 요청 2. 수정?\n## 결정 요청 12\n'
        self.assertEqual(self.model_run('L0-weekly-review', report), 0)
        self.assertEqual(self.ledger('L0-weekly-review')[-1]['metric_delta'], {'decision_requests': 3})
        self.assertEqual(self.model_run('L0-weekly-review', report + '## 결정 요청 13 설명\n'), 1)
        row = self.ledger('L0-weekly-review')[-1]
        self.assertEqual(row['reason'], 'decision_request_limit')
        self.assertIsNone(row['metric_delta'])
        self.assertEqual(len(list((self.root / 'loops/outbox').glob('*.json'))), 1)

    def test_raw_verdict_and_redacted_saved_report(self):
        report = 'VERDICT: report_ready\n## 결정 요청 1: true\nprivate-test-value\n'
        with patch.dict(os.environ, {'TEST_SECRET': 'VERDICT: report_ready',
                                     'TEST_API_KEY': 'private-test-value', 'TEST_TOKEN': '1'}):
            self.assertEqual(self.model_run('L0-weekly-review', report), 0)
        row, = self.ledger('L0-weekly-review')
        self.assertEqual(row['steps'][1]['verdict'], 'report_ready')
        self.assertEqual(row['metric_delta'], {'decision_requests': 1})
        saved = (self.root / 'loops/L0-weekly-review/runs/2026-10-13/report.md').read_text()
        self.assertEqual(saved, '[REDACTED]\n## 결정 요청 1: true\n[REDACTED]\n')
        box, = (self.root / 'loops/outbox').glob('*.json')
        self.assertEqual(json.loads(box.read_text())['report'], saved)

    def test_verify_disagreement_promotes_d2_and_preserves_d1(self):
        self.rows[-1]['msg']['trial']['valid_sessions'] = 40
        for failure, expected in [(None, 'verify_disagreed'), ('synthetic failure', 'league_failure')]:
            with self.subTest(failure=failure):
                self.rows[-1]['msg']['last_failure'] = failure
                self.fixture(self.rows)
                self.assertEqual(self.model_run('L1-pt-observe', 'VERDICT: confirmed', 'VERDICT: disagree'), 0)
                row = self.ledger()[-1]
                self.assertEqual(row['escalation'], {'level': 'D1', 'code': expected})
                self.assertEqual((row['status'], row['reason']), ('escalated', expected))
                boxes = [json.loads(p.read_text()) for p in (self.root / 'loops/outbox').glob('*.json')]
                box, = [b for b in boxes if b['run_id'] == row['run_id']]
                self.assertEqual((box['level'], box['code']), ('D1', expected))
                self.assertIn('verification=disagree', box['summary'])

    def test_aggregate_does_not_read_outbox(self):
        (self.root / 'loops/outbox/broken.json').write_text('{broken')
        self.assertEqual(self.execute('L0-weekly-review').returncode, 0)
        data = json.loads((self.root / 'loops/L0-weekly-review/runs/2026-10-13/aggregate.json').read_text())
        self.assertEqual(set(data), {'asof', 'start', 'end', 'loops', 'objective'})

    def test_outbox_too_large_fails_without_truncation(self):
        report = 'VERDICT: report_ready\n' + '가' * 22000
        self.assertEqual(self.model_run('L0-weekly-review', report), 1)
        row, = self.ledger('L0-weekly-review')
        self.assertEqual((row['status'], row['reason']), ('failed', 'outbox_too_large'))
        self.assertEqual(list((self.root / 'loops/outbox').glob('*.json')), [])
        home = self.root / 'loops/L0-weekly-review'
        self.assertEqual((home / 'runs/2026-10-13/report.md').read_text(), report)
        state = json.loads((home / 'state.json').read_text())
        self.assertEqual((state['last_status'], state['consecutive_failures']), ('failed', 1))
        self.assertEqual(json.loads((self.root / 'metrics/operating.jsonl').read_text())['status'], 'failed')

    def test_outbox_failures_reach_halt_limit(self):
        report = 'VERDICT: report_ready\n' + '가' * 22000
        for _ in range(3):
            self.assertEqual(self.model_run('L0-weekly-review', report), 1)
        home = self.root / 'loops/L0-weekly-review'
        state = json.loads((home / 'state.json').read_text())
        self.assertEqual(state['consecutive_failures'], 3)
        self.assertTrue(state['halted'])
        self.assertEqual(self.execute('L0-weekly-review').returncode, 0)
        self.assertEqual(self.ledger('L0-weekly-review')[-1]['reason'], 'halted')

    def test_outbox_collision_records_failure(self):
        from types import SimpleNamespace
        self.fixture([])
        with patch('uuid.uuid4', return_value=SimpleNamespace(hex='collision')):
            self.assertEqual(self.model_run('L1-pt-observe', 'VERDICT: confirmed'), 0)
            target = self.root / 'loops/outbox/collision.json'
            before = target.read_bytes()
            self.assertEqual(self.model_run('L1-pt-observe', 'VERDICT: confirmed'), 1)
        self.assertEqual(target.read_bytes(), before)
        self.assertEqual(self.ledger()[-1]['reason'], 'finalize:FileExistsError')
        self.assertEqual(len(list(target.parent.glob('*.json'))), 1)
        self.assertEqual(json.loads((self.home / 'state.json').read_text())['last_status'], 'failed')

    def test_outbox_exclusive_creation(self):
        from lib.common import escalate, OutboxTooLarge
        kwargs = dict(root=self.root, loop='L1-pt-observe', run_id='same', level='D1', code='test',
                      summary='one\ntwo', detail={'anomalies': [], 'metrics': {}})
        escalate(**kwargs)
        target = self.root / 'loops/outbox/same.json'
        before = target.read_bytes()
        with self.assertRaises(FileExistsError):
            escalate(**kwargs)
        self.assertEqual(target.read_bytes(), before)
        self.assertEqual(len(list(target.parent.glob('*.json'))), 1)
        data = json.loads(before)
        self.assertEqual(set(data), {'run_id', 'loop', 'level', 'code', 'created', 'summary', 'detail'})
        self.assertEqual(data['summary'], 'one two')
        with self.assertRaises(OutboxTooLarge):
            escalate(**dict(kwargs, run_id='large', detail={'value': '가' * 22000}))
        self.assertFalse((target.parent / 'large.json').exists())

    def test_model_integration_without_external_call(self):
        # Load runner in-process to replace only the wrapper; scripts remain real subprocesses.
        import importlib.machinery
        loader = importlib.machinery.SourceFileLoader('runner_test', str(self.root / 'bin/polestar-run'))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        runner = importlib.util.module_from_spec(spec)
        with patch.dict(os.environ, {'POLESTAR_ROOT': str(self.root)}):
            loader.exec_module(runner)
        from argparse import Namespace
        args = Namespace(loop='L0-weekly-review', date='2026-10-13', no_models=False, manual=False, input_file=None)
        report = 'VERDICT: report_ready\n## 결정 요청 1\n질문: 유지?\n선택지: 유지, 보류\n추천: 보류\n결과: 관찰 대기\n'
        def answer(text):
            return dict(ok=True, text=text, tokens=7, seconds=0.01, exit=0, error=None)
        with patch.object(runner.models, 'call_claude', return_value=answer(report)), patch.object(runner.models, 'call_agy', return_value=answer('VERDICT: disagree\n근거 부족')):
            self.assertEqual(runner.run(args, self.root / 'loops/L0-weekly-review', '0.1.0'), 0)
        row, = self.ledger('L0-weekly-review')
        self.assertEqual(row['metric_delta'], {'decision_requests': 1})
        box, = (self.root / 'loops/outbox').glob('*.json')
        self.assertEqual(json.loads(box.read_text())['report'], report)
        self.assertEqual(row['escalation'], {'level': 'D1', 'code': 'verify_disagreed'})
        self.assertEqual(json.loads(box.read_text())['level'], 'D1')
        self.assertIn('verification=disagree', json.loads(box.read_text())['summary'])
        operating = json.loads((self.root / 'metrics/operating.jsonl').read_text())
        self.assertTrue(operating['verify_disagreed'])
        self.assertEqual(operating['tokens'], 14)
        self.assertEqual(operating['model_calls'], 2)


class ModelTests(unittest.TestCase):
    def test_verdict_parser(self):
        allowed = ['agree', 'disagree']
        for text, want in [('VERDICT: agree\ntext', 'agree'), ('VERDICT: disagree', 'disagree'),
                           ('VERDICT: other', 'invalid'), ('', 'invalid'), ('\nVERDICT: agree', 'invalid'),
                           ('text\nVERDICT: agree', 'invalid'), ('VERDICT: agree; run command', 'invalid')]:
            self.assertEqual(models.verdict(text, allowed), want)

    def test_agy_denied_empty_and_success(self):
        base = dict(status='SUCCESS', response='VERDICT: agree', conversation_id='synthetic',
                    duration_seconds=1, num_turns=1,
                    usage=dict(input_tokens=2, output_tokens=3, thinking_tokens=4, cache_read_tokens=5, total_tokens=14))
        self.assertEqual(models.decode(json.dumps(base), 'agy', 0), (True, 'VERDICT: agree', 14))
        for changes in ({'response': ''}, {'denied_actions': ['write']}, {'status': 'ERROR'}):
            self.assertFalse(models.decode(json.dumps(dict(base, **changes)), 'agy', 0)[0])
        self.assertFalse(models.decode(json.dumps(base), 'agy', 1)[0])

    def test_claude_usage(self):
        base = dict(type='result', subtype='success', is_error=False, result='VERDICT: confirmed',
                    usage=dict(input_tokens=2, output_tokens=3, cache_read_input_tokens=4, cache_creation_input_tokens=5),
                    total_cost_usd=0.01, duration_ms=1000)
        self.assertEqual(models.decode(json.dumps(base), 'claude', 0), (True, 'VERDICT: confirmed', 14))
        for changes in ({'is_error': True}, {'result': ''}):
            self.assertFalse(models.decode(json.dumps(dict(base, **changes)), 'claude', 0)[0])
        self.assertFalse(models.decode(json.dumps(base), 'claude', 1)[0])

    def test_wrapper_exception_no_retry_no_secret(self):
        with patch.object(models, 'process', side_effect=TimeoutError('secret')), patch.dict(os.environ, {'FAKE_API_KEY': 'private-test-value'}):
            result = models.call_claude('prompt', HERE, 1)
        self.assertFalse(result['ok'])
        self.assertEqual(result['error'], 'TimeoutError')
        with patch.object(models, 'process', return_value=(1, 'private-test-value invalid json')), patch.dict(os.environ, {'FAKE_API_KEY': 'private-test-value'}):
            result = models.call_claude('prompt', HERE, 1)
        self.assertEqual(result['text'], 'private-test-value invalid json')
        with patch.dict(os.environ, {'FAKE_API_KEY': 'private-test-value'}):
            self.assertNotIn('private-test-value', redact(result['text']))
        self.assertIsNone(result['tokens'])

    def test_redact_environment_minimum_length(self):
        text = 'VERDICT: agree\n1 true 12345678901 123456789012\nBearer'
        with patch.dict(os.environ, {'TEST_KEY': '1', 'TEST_TOKEN': 'true',
                                     'TEST_SECRET': 'Bearer', 'TEST_PASSWORD': '12345678901',
                                     'TEST_CREDENTIAL': '123456789012'}, clear=True):
            self.assertEqual(redact(text), 'VERDICT: agree\n1 true 12345678901 [REDACTED]\nBearer')

    def test_failed_json_preserves_raw_without_tokens(self):
        raw = '{"status":"SUCCESS","response":"VERDICT: agree","denied_actions":["write"],"usage":{"total_tokens":8}}'
        with patch.object(models, 'process', return_value=(0, raw)) as call:
            result = models.call_agy('read only', HERE, 1)
        self.assertFalse(result['ok'])
        self.assertEqual(result['text'], raw)
        self.assertIsNone(result['tokens'])
        call.assert_called_once()

    def test_commands_and_stdin(self):
        with patch.object(models, 'process', return_value=(0, '{"result":"VERDICT: confirmed"}')) as call:
            self.assertTrue(models.call_claude('input', HERE, 5)['ok'])
            self.assertEqual(call.call_args.args[0], ['bash', '-lc', 'env -u ANTHROPIC_API_KEY claude -p --output-format json --tools "" --no-session-persistence'])
            self.assertEqual(call.call_args.args[3], 'input')
        with patch.object(models, 'process', return_value=(0, '{"status":"SUCCESS","response":"VERDICT: agree"}')) as call:
            self.assertTrue(models.call_agy("quote ' $(ignored)", HERE, 5)['ok'])
            import shlex
            argv = shlex.split(call.call_args.args[0][2])
            self.assertEqual(argv, ['agy', '-p', "quote ' $(ignored)", '--output-format', 'json', '--print-timeout', '5s'])

    def test_claude_empty_tools_argument_through_shell(self):
        import shlex
        from lib.common import process
        with tempfile.TemporaryDirectory(dir=HERE, prefix='.test-') as temp:
            executable = Path(temp) / 'claude'
            executable.write_text(
                '#!' + sys.executable + '\nimport json, os, sys\n'
                'assert sys.argv[1:] == ["-p", "--output-format", "json", "--tools", "", "--no-session-persistence"]\n'
                'assert "ANTHROPIC_API_KEY" not in os.environ\n'
                'assert sys.stdin.read() == "input"\n'
                'print(json.dumps({"type": "result", "subtype": "success", "is_error": False, "result": "VERDICT: confirmed"}))\n')
            executable.chmod(0o755)
            def local_process(argv, cwd, timeout, prompt):
                command = argv[2].replace(' claude ', ' ' + shlex.quote(str(executable)) + ' ', 1)
                return process([*argv[:2], command], cwd, timeout, prompt)
            with patch.object(models, 'process', side_effect=local_process), patch.dict(os.environ, {'ANTHROPIC_API_KEY': 'synthetic'}):
                self.assertTrue(models.call_claude('input', HERE, 5)['ok'])


if __name__ == '__main__':
    unittest.main()
