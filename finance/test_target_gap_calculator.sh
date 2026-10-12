#!/usr/bin/env bash
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$repo_root"

base_output="$(python3 finance/target_gap_calculator.py --fx 1400 --current 2500000)"
case "$base_output" in
  *'USD target: $10,000/mo'* ) ;;
  * ) echo "missing base USD target" >&2; exit 1 ;;
esac
case "$base_output" in
  *"KRW target: ₩14,000,000/mo"* ) ;;
  * ) echo "wrong base KRW target" >&2; exit 1 ;;
esac
case "$base_output" in
  *"Gap: ₩11,500,000/mo"* ) ;;
  * ) echo "wrong base gap" >&2; exit 1 ;;
esac

raise_output="$(python3 finance/target_gap_calculator.py --fx 1400 --current 2500000 --annual-raise-pct 5 --raise-years 1)"
case "$raise_output" in
  *'USD target: $10,500/mo'* ) ;;
  * ) echo "missing raised USD target" >&2; exit 1 ;;
esac
case "$raise_output" in
  *"Annual raise applied: 5% x 1 year(s)"* ) ;;
  * ) echo "missing annual raise line" >&2; exit 1 ;;
esac
case "$raise_output" in
  *"KRW target: ₩14,700,000/mo"* ) ;;
  * ) echo "wrong raised KRW target" >&2; exit 1 ;;
esac
case "$raise_output" in
  *"Gap: ₩12,200,000/mo"* ) ;;
  * ) echo "wrong raised gap" >&2; exit 1 ;;
esac

if python3 finance/target_gap_calculator.py --fx 1400 --current 0 --raise-years -1 >/tmp/target_gap_calculator.err 2>&1; then
  echo "negative raise years unexpectedly passed" >&2
  exit 1
fi
if ! grep -q -- "--raise-years must be zero or greater" /tmp/target_gap_calculator.err; then
  echo "negative raise-years error was not specific" >&2
  cat /tmp/target_gap_calculator.err >&2
  exit 1
fi

scenario_output="$(python3 finance/target_gap_calculator.py --fx 1400 --current 0 --scenario-current 2500000 --scenario-current 5000000)"
case "$scenario_output" in
  *"| ₩2,500,000/mo | ₩11,500,000/mo | 17.9% |"* ) ;;
  * ) echo "missing 2.5m scenario row" >&2; exit 1 ;;
esac
case "$scenario_output" in
  *"| ₩5,000,000/mo | ₩9,000,000/mo | 35.7% |"* ) ;;
  * ) echo "missing 5m scenario row" >&2; exit 1 ;;
esac

echo "target_gap_calculator smoke test passed"
