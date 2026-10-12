#!/usr/bin/env python3
"""Calculate KRW monthly target and gap for the USD 10k economic-freedom goal.

Usage:
  python3 finance/target_gap_calculator.py --fx 1380 --current 2500000
  python3 finance/target_gap_calculator.py --fx 1380 --current 2500000 --usd-target 10500
  python3 finance/target_gap_calculator.py --fx 1380 --current 2500000 --annual-raise-pct 5 --raise-years 1
  python3 finance/target_gap_calculator.py --fx 1380 --current 0 --scenario-current 2500000 --scenario-current 5000000
"""
from __future__ import annotations

import argparse
from decimal import Decimal, ROUND_HALF_UP


def won(x: Decimal) -> str:
    return f"₩{int(x.quantize(Decimal('1'), rounding=ROUND_HALF_UP)):,}"


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--fx", required=True, type=Decimal, help="USD/KRW exchange rate to use")
    p.add_argument("--current", required=True, type=Decimal, help="Current monthly recurring/passive income in KRW")
    p.add_argument("--usd-target", default=Decimal("10000"), type=Decimal, help="Monthly USD spending-power target")
    p.add_argument(
        "--scenario-current",
        action="append",
        default=[],
        type=Decimal,
        help="Additional monthly recurring/passive income scenario in KRW; can be repeated",
    )
    p.add_argument(
        "--annual-raise-pct",
        default=Decimal("0"),
        type=Decimal,
        help="Annual percentage raise to apply to the USD target, e.g. 5",
    )
    p.add_argument(
        "--raise-years",
        default=0,
        type=int,
        help="Number of annual raises to apply to the USD target",
    )
    args = p.parse_args()

    if args.raise_years < 0:
        p.error("--raise-years must be zero or greater")

    raise_multiplier = (Decimal("1") + args.annual_raise_pct / Decimal("100")) ** args.raise_years
    effective_usd_target = args.usd_target * raise_multiplier
    target_krw = effective_usd_target * args.fx
    gap = target_krw - args.current
    coverage = (args.current / target_krw * Decimal("100")) if target_krw else Decimal("0")

    print(f"USD target: ${effective_usd_target:,.0f}/mo")
    if args.raise_years:
        print(f"Annual raise applied: {args.annual_raise_pct.normalize()}% x {args.raise_years} year(s)")
    print(f"FX used: {args.fx:,.2f} KRW/USD")
    print(f"KRW target: {won(target_krw)}/mo")
    print(f"Current recurring/passive income: {won(args.current)}/mo")
    print(f"Gap: {won(gap)}/mo")
    print(f"Coverage: {coverage.quantize(Decimal('0.1'))}%")
    if args.scenario_current:
        print()
        print("Scenarios:")
        print("| Current recurring/passive income | Gap | Coverage |")
        print("|---:|---:|---:|")
        for scenario_current in args.scenario_current:
            scenario_gap = target_krw - scenario_current
            scenario_coverage = (scenario_current / target_krw * Decimal("100")) if target_krw else Decimal("0")
            print(
                f"| {won(scenario_current)}/mo | {won(scenario_gap)}/mo | "
                f"{scenario_coverage.quantize(Decimal('0.1'))}% |"
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
