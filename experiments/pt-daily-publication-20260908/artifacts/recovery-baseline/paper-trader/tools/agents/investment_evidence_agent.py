#!/usr/bin/env python3
"""Independent aftermarket stage; compact precomputed inputs only."""
import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from tools.agents.lib.investment_evidence import add_correction, dumps, read_inputs, run


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-db', type=Path, default=Path(os.getenv('DATABASE_PATH', ROOT / 'paper_trader.db')))
    parser.add_argument('--mirrors', type=Path, default=ROOT / 'state/latest')
    parser.add_argument('--store', type=Path, default=ROOT / 'state/investment_evidence.sqlite3')
    parser.add_argument('--correction-target')
    parser.add_argument('--correction-note')
    parser.add_argument('--correction-author')
    args = parser.parse_args()
    if args.correction_target:
        add_correction(args.store, args.correction_target, args.correction_note, args.correction_author)
        print(dumps({'state': 'correction_recorded'}))
        return 0
    receipt = run(args.store, lambda: read_inputs(args.source_db, args.mirrors))
    print(dumps(receipt))
    return 1 if receipt['state'] in ('failed', 'partial') else 0


if __name__ == '__main__':
    raise SystemExit(main())
