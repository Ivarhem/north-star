# Public Finance Kit Manifest

Purpose: define the files that can be copied into a public or reusable local-first BankSalad analyzer kit without including Bayman's private finance artifacts.

## Include

Core scripts:

- `finance/analyze_banksalad_export.py`
- `finance/cluster_banksalad_merchants.py`
- `finance/target_gap_calculator.py`

Sample and verification:

- `finance/sample_banksalad_export.csv`
- `finance/run_sample_finance_kit.sh`
- `finance/test_banksalad_analyzer.sh`
- `finance/requirements.txt`

User-facing docs and templates:

- `finance/PUBLIC_QUICKSTART.md`
- `finance/README.md`
- `finance/banksalad_baseline_template.md`
- `finance/recurring_charge_review_prompt.md`
- `finance/debt_fixed_obligation_review.md`
- `finance/merchant_normalization_rules.md`
- `finance/merchant_normalization_rules.json`
- `finance/banksalad_column_mapping_notes.md`
- `finance/monthly_review_checklist.md`

Internal readiness notes may be included only when sharing the kit as a work-in-progress:

- `finance/analyzer_kit_public_readiness.md`
- `finance/personal_finance_analyzer_kit_plan.md`

## Exclude

Always exclude private or derived personal artifacts:

- `finance/exports/`
- `finance/raw/`
- `finance/reports/`
- `finance/20*_monthly_review.md`
- `finance/20*_review_packet.md`
- `finance/20*_weekly_actions.md`
- `finance/NEXT_ACTION.md`
- `finance/__pycache__/`

Also exclude workspace memory/config files outside `finance/` unless Bayman explicitly chooses to share them.

## Preflight

Before publishing or copying this kit:

1. Run `bash finance/test_banksalad_analyzer.sh`.
2. Run `bash finance/run_sample_finance_kit.sh` in a clean temp copy.
3. Confirm `git check-ignore` ignores private exports/reports and does not ignore `finance/sample_banksalad_export.csv`.
