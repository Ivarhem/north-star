"""Independent reference-price seed boundaries; no database or provider needed."""
import copy
import subprocess
import sys
import unittest

from terminal.observation_model import calculate
from terminal.observation_sources import verified_points


def decision():
    return dict(decision_id='d', record_id='r', publication_id='p', symbol='TEST',
                decided_at='2026-09-01T08:00:00Z', entry_price=100,
                entry_known_at='2026-09-01T07:00:00Z', currency='KRW',
                basis={'price_basis': 'close'}, paper_policy={'round_trip_cost_bps': 20})


def point(price=110):
    return dict(price=price, ended_at='2026-09-02T07:00:00Z', id='o',
                source_ref='synthetic:observation', raw_hash='test-hash')


class ObservationUnits(unittest.TestCase):
    def test_units_load_without_storage_publication_or_transport(self):
        code = """
import sys
from terminal.observation_model import calculate, make_decisions
from terminal.observation_sources import verified_points
assert verified_points([], {}, '2026-09-01T08:00:00Z') == ([], [])
for name in ('sqlite3', 'terminal.auto_performance', 'terminal.analysis_store',
             'terminal.paper_store', 'terminal.publication', 'terminal.query',
             'terminal.kis_transport', 'terminal.acquisition', 'terminal.execution'):
    assert name not in sys.modules, name
"""
        subprocess.run([sys.executable, '-B', '-c', code], check=True, timeout=10)

    def test_missing_observation_is_waiting_not_zero(self):
        result = calculate(decision(), [], [], False)
        self.assertEqual(result['state'], 'waiting')
        self.assertIsNone(result['net_return_pct'])
        self.assertIsNone(result['observed_at'])

    def test_cost_and_zero_price_change_are_distinct_from_unknown(self):
        self.assertAlmostEqual(calculate(decision(), [], [point()], False)['net_return_pct'], 9.8)
        result = calculate(decision(), [], [point(100)], False)
        self.assertEqual(result['state'], 'observed')
        self.assertAlmostEqual(result['net_return_pct'], -0.2)

    def test_revisions_and_incomparable_basis_block(self):
        cases = [([{'price': 99}], [point()], False, False),
                 ([], [point()], True, False), ([], [point()], False, True),
                 ([], [point(110), point(111)], False, False)]
        for entries, future, basis_changed, metadata_changed in cases:
            with self.subTest(entries=entries, basis=basis_changed, metadata=metadata_changed):
                result = calculate(decision(), entries, future, basis_changed, metadata_changed)
                self.assertEqual(result['state'], 'blocked')
                self.assertIsNone(result['net_return_pct'])

    def test_evaluation_does_not_mutate_inputs(self):
        d, entries, future = decision(), [{'price': 100}], [point()]
        before = copy.deepcopy((d, entries, future))
        calculate(d, entries, future, False)
        self.assertEqual((d, entries, future), before)

    def test_source_verification_remains_fail_closed(self):
        source = dict(kind='daily_bar', provider='fixture', raw={}, raw_hash='forged')
        before = copy.deepcopy(source)
        points, reasons = verified_points([source], {
            'price_contracts': {'fixture': {'usage': 'eod_research'}}}, '2026-09-01T08:00:00Z')
        self.assertEqual(points, [])
        self.assertEqual(reasons, ['source_hash_mismatch'])
        self.assertEqual(source, before)


if __name__ == '__main__':
    unittest.main()
