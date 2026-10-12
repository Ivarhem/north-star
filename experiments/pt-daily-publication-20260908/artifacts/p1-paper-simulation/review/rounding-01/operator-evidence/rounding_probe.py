#!/usr/bin/env python3
"""Read-only, synthetic unit-contract probe for a fixed P1 candidate.

Prepared for later operator execution; does not run on import.
Run: python3 rounding_probe.py --terminal-dir /fixed/candidate/terminal

Imports only paper_risk, paper_execution, paper_portfolio and their pure domain
helper from the selected candidate. It deliberately bypasses the package's
__init__, service composition, storage, provider calls and publication. It does
not establish a production-reachable exploit or an integration-test result.
No bytecode, database, artifact or product writes are performed. Stdout contains
only synthetic state, outcome/failure details and the expected invariant.
"""
from __future__ import annotations

import argparse
import copy
from decimal import Decimal
import importlib
import json
from pathlib import Path
import sys
import types


def load_pure_modules(terminal_dir):
    sys.dont_write_bytecode = True
    namespace = '_operator_p1_rounding_candidate'
    package = types.ModuleType(namespace)
    package.__path__ = [str(terminal_dir)]
    sys.modules[namespace] = package
    return tuple(importlib.import_module(namespace + '.' + module) for module in (
        'paper_risk', 'paper_execution', 'paper_portfolio'))


def fixture():
    # Field names and state shape come from risk.validate/reservation/assess,
    # execution.fill, portfolio.apply_fill, and simulation.run's initialization.
    # This synthetic declaration is not a verified publication or a live config.
    declaration = {
        'evaluation_id': 'operator_rounding_only', 'mode': 'paper', 'synthetic': True,
        'declared_at': '2026-01-03T11:58:00+00:00',
        'start_at': '2026-01-03T11:59:00+00:00',
        'end_at': '2026-01-03T23:59:00+00:00',
        'strategy_version': 'synthetic_unit_only', 'research_policy': {},
        'currency': 'SYNTH', 'symbol': 'SYNTH_ASSET', 'market': 'SYNTH',
        'initial_cash': '1.000004', 'max_exposure': '10', 'max_loss': '10',
        'max_position_shares': 100, 'max_orders': 10,
        'fee_buy': '0', 'fee_sell': '0', 'slippage_bps': '0',
        'max_fill_shares': 3, 'volume_fraction': '1', 'order_ttl_seconds': 28800,
        'valuation_times': ['2026-01-03T16:00:00+00:00'],
        'benchmark': 'same_asset_buy_hold_before_fees',
        'cost_version': 'synthetic_cost_v1', 'fill_version': 'synthetic_fill_v1',
        'cost_method': 'weighted_average_including_buy_fees',
        'rounding': 'six_decimals_half_up',
        'exit_rule': 'explicit_reduce_only', 'transfer_policy': 'synthetic_deposits_only',
    }
    order = {
        'intent_id': 'synthetic_intent_only', 'intent_at': '2026-01-03T12:00:00+00:00',
        'side': 'buy', 'quantity': 4, 'remaining': 4,
        'reference_price': '0.250001', 'expires_at': '2026-01-03T20:00:00+00:00',
        'status': 'open', 'fills': [],
    }
    state = {
        'declaration': declaration, 'cash': '1.000004', 'quantity': 0,
        'cost_basis': '0.000000', 'realized': '0.000000', 'fees': '0.000000',
        'deposits': '0.000000', 'orders': [order], 'stopped': False,
    }
    point = {
        'id': 'synthetic_point_only', 'ended_at': '2026-01-03T16:00:00+00:00',
        'collected_at': '2026-01-03T16:00:01+00:00',
        'price': '0.3333346', 'volume': '100',
    }
    return state, order, point, '2026-01-03T16:00:02+00:00'


def probe(risk, execution, portfolio):
    state, order, point, as_of = fixture()
    risk.validate(state['declaration'])
    before = copy.deepcopy(state)
    initial_reserved = risk.reserved(before)
    if initial_reserved > Decimal(before['cash']):
        raise ValueError('fixture_initial_reservation_exceeds_cash')
    report = {
        'scope': 'synthetic_unit_contract_reproduction_service_not_participating',
        'expected_condition': (
            'A returned buy fill must fit available cash using the exact stored '
            'price and fee later consumed by accounting; rounded accounting must '
            'not make cash negative or assert. A smaller safe fill or explicit '
            'rejection is acceptable.'
        ),
        'input': {
            'cash': before['cash'], 'requested_quantity': order['remaining'],
            'raw_price': point['price'], 'fee': state['declaration']['fee_buy'],
            'reserved_before': str(initial_reserved), 'max_fill_shares': 3,
        },
    }
    try:
        outcome = execution.fill(state, order, [point], as_of)
    except ValueError as exc:
        report.update(observation='explicit_input_rejection', reason=str(exc))
        return report, 0
    report['outcome'] = {k: outcome.get(k) for k in ('state', 'reason')}
    if 'fill' not in outcome:
        report['observation'] = 'no_fill_returned_no_rounding_violation_observed'
        return report, 0
    fill = outcome['fill']
    cash_before = Decimal(before['cash'])
    stored_cost = Decimal(str(fill['price'])) * fill['quantity'] + Decimal(str(fill['fee']))
    report['returned_fill'] = {k: fill[k] for k in ('quantity', 'price', 'fee')}
    report['stored_cost'] = str(stored_cost)
    report['stored_cost_exceeds_cash'] = stored_cost > cash_before
    try:
        portfolio.apply_fill(state, fill)
        report['accounting_outcome'] = 'returned'
    except (AssertionError, ValueError) as exc:
        report['accounting_outcome'] = type(exc).__name__
        report['failure_reason'] = str(exc) or 'cash_or_quantity_invariant_assertion'
    report['after_in_memory_only'] = {k: state[k] for k in (
        'cash', 'quantity', 'cost_basis', 'realized', 'fees')}
    violated = (
        stored_cost > cash_before or Decimal(state['cash']) < 0
        or report['accounting_outcome'] != 'returned'
    )
    report['observation'] = 'unit_contract_violated' if violated else 'unit_contract_satisfied_for_this_fixture'
    return report, 1 if violated else 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--terminal-dir', type=Path, required=True)
    args = parser.parse_args()
    try:
        risk, execution, portfolio = load_pure_modules(args.terminal_dir)
        report, code = probe(risk, execution, portfolio)
    except Exception as exc:
        report = {
            'scope': 'synthetic_unit_contract_reproduction_service_not_participating',
            'observation': 'probe_error_not_a_product_verdict',
            'failure_type': type(exc).__name__, 'failure_reason': str(exc),
            'expected_condition': 'Selected fixed candidate must expose the reviewed pure module contracts.',
        }
        code = 2
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return code


if __name__ == '__main__':
    raise SystemExit(main())
