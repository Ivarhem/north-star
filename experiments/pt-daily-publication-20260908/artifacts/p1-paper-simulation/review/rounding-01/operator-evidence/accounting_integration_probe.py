#!/usr/bin/env python3
"""Independent synthetic accounting comparison, prepared but not executed.

Usage: python3 accounting_integration_probe.py --candidate-root /fixed/candidate
Uses the reviewed SimulationFixture API and the independent sibling JSON oracle.
All databases must be inside TemporaryDirectory. Network and subprocess creation
are denied. API/fixture incompatibility produces probe_error, never a guessed API.
"""
import argparse
import copy
from datetime import datetime
from decimal import Decimal
import importlib
import json
from pathlib import Path
import sys
import tempfile
from urllib.parse import unquote, urlsplit


FIELDS = {
    'cash': 'cash', 'quantity': 'quantity', 'cost_basis': 'remaining_cost',
    'realized_pnl': 'realized_pnl_cumulative', 'unrealized_pnl': 'unrealized_pnl',
    'equity': 'equity', 'total_pnl': 'total_pnl', 'net_return_pct': 'net_return_percent',
}


def install_guard(temp_root):
    def audit(event, args):
        if event.startswith('socket.') or event in ('subprocess.Popen', 'os.system', 'os.posix_spawn'):
            raise PermissionError('probe_forbids_network_and_subprocesses')
        if event == 'sqlite3.connect':
            name = str(args[0])
            if name == ':memory:':
                return
            target = unquote(urlsplit(name).path) if name.startswith('file:') else name
            try:
                Path(target).resolve().relative_to(temp_root)
            except ValueError:
                raise PermissionError('probe_forbids_database_outside_temporary_directory') from None
    sys.addaudithook(audit)


def require(condition, reason):
    if not condition:
        raise RuntimeError(reason)


def snapshot(doc):
    require(isinstance(doc, dict) and doc.get('kind') == 'paper_simulation'
            and doc.get('mode') == 'paper' and doc.get('synthetic') is True,
            'fixture_document_contract_changed')
    return {key: copy.deepcopy(doc[key]) for key in ('metrics', 'last_attempt', 'orders')}


def run_probe(candidate, oracle, temp_root):
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(candidate))
    install_guard(temp_root)
    module = importlib.import_module('tests_terminal.paper_simulation_fixture')
    require(Path(module.__file__).resolve() == candidate / 'tests_terminal/paper_simulation_fixture.py',
            'fixture_import_did_not_resolve_to_selected_candidate')
    fixture = module.SimulationFixture(temp_root)
    for name in ('accounting', 'run', 'source', 'current'):
        require(callable(getattr(fixture, name, None)), 'fixture_api_missing_' + name)
    captured = []
    original_run = fixture.run

    def record(*args, **kwargs):
        doc = original_run(*args, **kwargs)
        item = snapshot(doc)
        item.update(operation=args[0] if args else kwargs['operation'],
                    slot=kwargs.get('slot'), queried=snapshot(fixture.current()))
        captured.append(item)
        return doc

    fixture.run = record
    final = snapshot(fixture.accounting())
    fills = [item for item in captured if item['operation'] == 'fill']
    marks = {item['slot']: item for item in captured if item['operation'] == 'mark'}
    require(len(fills) == 2, 'fixture_accounting_fill_sequence_changed')
    for item, side in zip(fills, ('buy', 'sell')):
        oid = item['last_attempt'].get('intent_id')
        order = next((order for order in item['orders'] if order.get('intent_id') == oid), None)
        require(order is not None and order.get('side') == side, 'fixture_accounting_side_sequence_changed')

    comparisons = []
    mismatches = []

    def compare(label, metrics, step):
        require(isinstance(metrics, dict), 'fixture_metrics_contract_changed')
        expected = oracle['steps'][step]
        observed = {}
        for actual_key, expected_key in FIELDS.items():
            require(actual_key in metrics, 'fixture_metric_missing_' + actual_key)
            value = metrics[actual_key]
            observed[actual_key] = value
            valid = value is not None and not isinstance(value, bool)
            if valid:
                valid = Decimal(str(value)).is_finite() and Decimal(str(value)) == Decimal(expected[expected_key])
            if not valid:
                mismatches.append({'stage': label, 'field': actual_key,
                                   'expected': expected[expected_key], 'actual': value})
        comparisons.append({'stage': label, 'metrics': observed})

    checks = [('buy_fill', fills[0], 1), ('partial_disposal_fill', fills[1], 2)]
    for day, step in ((10, 1), (11, 2), (12, 3)):
        slot = f'2026-09-{day:02}T06:30:00+00:00'
        require(slot in marks, 'fixture_valuation_schedule_changed')
        checks.append((f'mark_{day}', marks[slot], step))
    for label, item, step in checks:
        compare(label, item['metrics'], step)
        compare(label + '_query', item['queried']['metrics'], step)
    compare('accounting_return', final['metrics'], 3)

    # Existing source(day, price) and run(order/fill) APIs support a next-day
    # terminal sale. No extra mark slot, altered declaration or new API is added.
    close_at = '2026-09-13T08:10:00+00:00'
    if datetime.fromisoformat(fixture.declaration['end_at']) < datetime.fromisoformat(close_at):
        close = {'status': 'not_available', 'reason': 'fixture_evaluation_ends_before_next_day_close'}
    else:
        placed = fixture.run('order', '2026-09-12T08:10:00+00:00', side='sell', quantity=6)
        oid = placed['last_attempt'].get('intent_id')
        require(oid is not None, 'fixture_terminal_sell_not_accepted_' + str(placed['last_attempt'].get('reason')))
        candidate_id = fixture.source(13, 108)
        closed = fixture.run('fill', close_at, intent_id=oid, price_candidate_id=candidate_id)
        compare('terminal_sell', snapshot(closed)['metrics'], 4)
        compare('terminal_sell_query', snapshot(fixture.current())['metrics'], 4)
        close = {'status': 'compared', 'assumed_fill_price': '108', 'quantity': 6, 'fee': '1'}

    return {
        'scope': 'synthetic_fixture_to_published_query_independent_accounting_oracle',
        'observation': 'accounting_mismatch' if mismatches else 'accounting_matches_for_compared_stages',
        'expected_condition': 'Published paper cash, position, cost, PnL, equity and return equal the independent fixed assumptions.',
        'comparisons': comparisons, 'mismatches': mismatches, 'terminal_close': close,
        'limitations': ['Synthetic results do not establish profitability.',
                       'Partial disposal here is not a partial-fill recovery test.',
                       'This probe does not validate risk coverage, UI or all recovery paths.'],
    }, 1 if mismatches else 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--candidate-root', type=Path, required=True)
    args = parser.parse_args()
    try:
        candidate = args.candidate_root.resolve(strict=True)
        oracle = json.loads(Path(__file__).with_name('p1-accounting-oracle.json').read_text())
        require(oracle['schema'] == 'paper_trader.operator_accounting_oracle.v1', 'oracle_schema_changed')
        with tempfile.TemporaryDirectory(prefix='pt-p1-accounting-operator-') as directory:
            report, code = run_probe(candidate, oracle, Path(directory).resolve())
    except Exception as exc:
        report = {'observation': 'probe_error_not_a_product_verdict',
                  'failure_type': type(exc).__name__, 'failure_reason': str(exc),
                  'expected_condition': 'Selected fixed candidate must support the reviewed synthetic fixture API.'}
        code = 2
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return code


if __name__ == '__main__':
    raise SystemExit(main())
