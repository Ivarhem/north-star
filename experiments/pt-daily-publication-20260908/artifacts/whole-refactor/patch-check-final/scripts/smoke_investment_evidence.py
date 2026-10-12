#!/usr/bin/env python3
"""Offline synthetic smoke; all generated files stay in the supplied output dir."""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'tests')]
from test_investment_evidence import sample_inputs, AT
from tools.agents.lib.investment_evidence import run, read_view

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--output', type=Path, default=ROOT.parent / 'artifacts/smoke')
args = parser.parse_args()
args.output.mkdir(parents=True, exist_ok=True)
db = args.output / 'synthetic-evidence-review01.sqlite3'
inputs = sample_inputs()
receipts = [run(db, lambda: inputs, AT) for _ in range(9)]
packet = read_view(db, at=AT)
assert receipts[0]['state'] in ('updated', 'checked_no_change')
assert all(r['state'] == 'checked_no_change' for r in receipts[1:])
assert len(packet['snapshot']['sources']) == 1
packet['fixture_notice'] = 'SYNTHETIC CONTRACT TEST ONLY — NOT CURRENT MARKET ANALYSIS'
(args.output / 'view.json').write_text(json.dumps(packet, ensure_ascii=False, indent=2))
(args.output / 'receipts.json').write_text(json.dumps(receipts, ensure_ascii=False, indent=2))
for scope, payload in inputs.items():
    from tools.agents.lib.investment_evidence import INPUTS
    (args.output / (INPUTS[scope][0] + '.json')).write_text(json.dumps(payload, ensure_ascii=False))
print(json.dumps({'state': 'synthetic_smoke_passed', 'calls': 9, 'snapshots': len(packet['history']), 'model_calls': 0}))
