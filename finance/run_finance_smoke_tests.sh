#!/usr/bin/env bash
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$repo_root"

bash finance/test_banksalad_analyzer.sh
bash finance/test_subscription_fast_answer_helper.sh
bash finance/test_noisy_bucket_answer_helper.sh
bash finance/test_debt_fixed_obligation_answer_helper.sh
bash finance/test_target_gap_calculator.sh
bash finance/test_local_service_healthcheck_demo.sh
bash finance/test_north_star_status.sh
python3 -m py_compile \
  finance/analyze_banksalad_export.py \
  finance/cluster_banksalad_merchants.py \
  finance/noisy_bucket_answer_helper.py \
  finance/debt_fixed_obligation_answer_helper.py \
  finance/subscription_fast_answer_helper.py \
  finance/target_gap_calculator.py \
  finance/validate_north_star_status.py

echo "finance smoke tests passed"
