# 2026-W19 Economic Freedom Actions

Date: 2026-05-04

## Recommended focus

1. **Money-flow baseline** — get latest BankSalad CSV/XLSX export and run `finance/analyze_banksalad_export.py` locally. This unlocks monthly income/spend/transfer separation and recurring charge review.
2. **Target gap baseline** — after export baseline, fill `finance/2026-05_monthly_review.md` and run `finance/target_gap_calculator.py` with chosen USD/KRW and current recurring/passive income.
3. **Optional low-friction revenue seed** — once the analyzer works on real data, turn the local-first BankSalad workflow into a small reusable “private finance export analyzer” template; only spend time if it also improves Bayman’s own baseline.

## Current blocker

Waiting for latest BankSalad export. Do not request raw rows in chat unless debugging requires it and Bayman explicitly approves; header-only is enough for parser fixes.
