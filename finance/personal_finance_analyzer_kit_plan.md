# Personal Finance Analyzer Kit Plan

Small revenue/automation candidate based on the BankSalad workflow. Keep this useful to Bayman first; only package it if it proves repeatable.

## One-week prototype

Goal: turn the current local-only analyzer into a reusable, privacy-conscious kit for Korean personal finance exports.

## Minimum useful package

- `finance/analyze_banksalad_export.py`: aggregate cashflow analyzer
- `finance/cluster_banksalad_merchants.py`: merchant grouping helper
- `finance/banksalad_column_mapping_notes.md`: format/header troubleshooting notes
- `finance/banksalad_baseline_template.md`: monthly baseline output template
- `finance/recurring_charge_review_prompt.md`: subscription/leakage review checklist
- `finance/debt_fixed_obligation_review.md`: debt/fixed-obligation separation template
- `finance/analyzer_kit_public_readiness.md`: internal publish/readiness checklist
- `finance/PUBLIC_QUICKSTART.md`: fake-data-only quickstart draft

## Packaging checklist

1. Add a sample anonymized CSV with fake rows that exercises income, spending, transfers, recurring subscriptions, and debt rows. Done: `finance/sample_banksalad_export.csv`.
2. Add one command that runs analyzer + merchant clustering against the sample. Done: `sh finance/run_sample_finance_kit.sh`.
3. Add README instructions that emphasize local-only processing and no raw data upload. Done: `finance/README.md`.
4. Add a short limitations section: BankSalad export formats vary, merchant names are noisy, finance/card rows need human review. Done: `finance/README.md`.
5. Keep monetization optional: publish as a free/local script first, then consider a paid setup/template pack only if people ask.

## Verification

- 2026-05-20: `sh finance/run_sample_finance_kit.sh` passed with fake sample data and wrote aggregate reports under `finance/reports/sample/`.
- 2026-05-20: `python3 -m py_compile finance/analyze_banksalad_export.py finance/cluster_banksalad_merchants.py finance/target_gap_calculator.py` passed.
- 2026-05-20: `sh finance/test_banksalad_analyzer.sh` passed.
- 2026-05-20: public quickstart package files were copied to a clean temp directory; `sh finance/run_sample_finance_kit.sh` passed there with fake sample data.

## Stop condition

Do not turn this into a product until Bayman's own monthly baseline and recurring-charge review are clean enough to be a credible demo.

## Current packaging decision

As of 2026-05-20, keep this as an internal kit plus fake-data demo. Public/reusable packaging is technically viable, but the next useful work is Bayman's private aggregate review, not more polish on distribution.
