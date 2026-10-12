#!/usr/bin/env bash
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
python3 "$root/finance/validate_north_star_status.py" | grep -q '"status": "pass"'
python3 "$root/finance/test_north_star_parked.py"
grep -q "proposal_expiry_hold" "$root/finance/NEXT_ACTION.md"
grep -q "recommendation→approval→evaluation→follow_up" "$root/finance/NEXT_ACTION.md"
grep -q "not app count" "$root/finance/micro_product_portfolio_GUIDE.md"
echo "north-star portfolio hold contract passed"
